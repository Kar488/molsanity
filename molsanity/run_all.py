"""Single entrypoint: staged, resumable audit matrix.

    python -m molsanity.run_all --config configs/smoke.yaml

Runs each (dataset × backbone × attributor) cell through: load → train →
attribute → audit → figure → RESULTS.md row. Each cell is wrapped so one failure
never aborts the run; failures are logged to ``logs/`` and marked in the ledger.
Re-invoking resumes: trained checkpoints and stage ``.done`` markers are reused.
"""
from __future__ import annotations

import argparse
import json
import shutil
import time
import traceback
from dataclasses import asdict
from pathlib import Path

import yaml

from .audit import paths as audit_paths
from .pipeline import RunLedger, stage
from .reporting import results_row, update_progress_md, update_results_md
from .utils import (MODEL_SELECTION_VERSION, RunManifest, get_logger, hash_config,
                    set_global_seed, setup_logging)


def _timestamp() -> str:
    # Wall clock is allowed here at the top-level entrypoint (not in hot paths).
    return time.strftime("%Y%m%d_%H%M%S", time.gmtime())


def _load_config(path: str) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _disputed_bound(fp) -> str:
    """How far the reliance rate can move if every disputed evaluation goes.

    The median resolves a disputed evaluation without showing that the arms
    scored the same predictor, so the honest statement is a bound rather than
    a point estimate. Dropping all of them moves the rate furthest when they
    all sat on one side, which gives the two endpoints below.
    """
    uses = fp["n_uses_rationale"]
    total = uses + fp["n_ignores_rationale"]
    d = fp["n_disputed_reliance"]
    if not total or not d or d > uses or d >= total:
        return "not computable on this run."
    rate = 100.0 * uses / total
    lo = 100.0 * (uses - d) / (total - d)
    hi = 100.0 * uses / (total - d)
    return (f"the rate is {rate:.1f}% over all {total} evaluations, and "
            f"between {lo:.1f}% and {hi:.1f}% over the {total - d} that are "
            f"undisputed, a swing of at most {hi - lo:.1f} points.")


def _rationale_md(fp: dict) -> str:
    """RATIONALE_USE.md — the number that answers Faber et al. (KDD 2021).

    Their objection is that a low ground-truth AUROC may mean the model solved
    the task another way, so the attribution is describing the model correctly.
    Occluding the ground-truth substructure settles it per molecule.
    """
    def f(x, nd=3):
        try:
            v = float(x)
            return "n/a" if v != v else f"{v:.{nd}f}"
        except (TypeError, ValueError):
            return "n/a"

    return "\n".join([
        "# RATIONALE_USE.md — does the model actually read the ground truth?",
        "",
        "Faber et al. (KDD 2021) argue that scoring attributions against a known",
        "rationale misleads when the trained model did not use that rationale: a",
        "low GT AUROC would then be a fact about the model, not the explanation.",
        "This is testable. Occlude the ground-truth substructure; if the",
        "prediction collapses, the model *is* using it.",
        "",
        f"- molecule-model evaluations where the model reads the ground "
        f"truth: **{fp['n_uses_rationale']}**",
        f"- molecule-model evaluations where it does not (Faber applies): "
        f"**{fp['n_ignores_rationale']}**",
        f"- distinct molecules behind those evaluations: "
        f"**{fp.get('n_distinct_molecules', 'n/a')}**",
        f"- mean GT AUROC when the model reads it: "
        f"**{f(fp['mean_gt_auroc_when_used'])}** "
        f"(over {fp['n_records_when_used']} attribution records)",
        f"- mean GT AUROC when it does not: "
        f"**{f(fp['mean_gt_auroc_when_ignored'])}** "
        f"(over {fp['n_records_when_ignored']} attribution records)",
        "",
        "The unit above is a molecule-model evaluation, not a molecule.",
        "Reliance depends on the model and the mask, not on the attributor, so",
        "however many attributors scored a molecule under one model it counts",
        "once, at the median reliance over its records. The same molecule seen",
        "by a different backbone, split or seed is a separate evaluation, which",
        "is why the evaluation count exceeds the distinct-molecule count.",
        "GT AUROC is a property of an",
        f"attribution, so the two means are over records. "
        f"{fp['n_inert_datasets_excluded']} dataset(s) are excluded because",
        "occlusion does not move the prediction there, which makes reliance a",
        f"ratio of noise to noise; on {fp['n_disputed_reliance']} "
        f"evaluation(s)",
        "the arms disagree about reliance despite sharing a model and a mask,",
        "which means an arm was scored against a different predictor.",
        "",
        "Those disputed evaluations are resolved at the median, which does not",
        "establish that the arms scored the same predictor. Dropping them",
        "entirely bounds what they can be worth: " + _disputed_bound(fp),
        "",
        "## The number that answers the objection",
        "",
        f"**{fp['n_anti_aligned_despite_model_using_it']}** attributions "
        f"({f(fp['frac_anti_aligned_despite_model_using_it'])} of the "
        f"{fp['n_records_when_used']} measured on molecules the model",
        "demonstrably reads the ground truth from) are anti-aligned with it.",
        "On those, no appeal to an alternative rationale",
        "explains the result: the attribution misdescribes a model that is",
        "provably using the substructure the attribution ranks lowest.",
        "",
    ])


def effective_budget(budget: dict | None, attributor: str) -> dict:
    """The budget as it applies to one attributor, with overrides resolved.

    Attributors differ by three orders of magnitude in cost: measured on 30-node
    SynthMotifs graphs, Integrated Gradients is milliseconds per molecule and
    SubgraphX is 28-38 seconds. A single ``max_eval_molecules`` is therefore the
    wrong shape -- a cap that is free for one is a twenty-hour job for the other
    -- so ``max_eval_molecules_<Attributor>`` overrides it for that attributor
    alone.

    Resolving the override *here*, rather than inside the cell, is what keeps
    the cache intact. The stage hash is taken over this dict, so a cell sees
    only the cap that applies to it: adding an override for SubgraphX leaves
    every other cell's hash byte-identical and its ``.done`` marker valid.
    """
    budget = dict(budget or {})
    prefix = "max_eval_molecules_"
    override = budget.pop(f"{prefix}{attributor}", None)
    for key in [k for k in budget if k.startswith(prefix)]:
        del budget[key]
    if override is not None:
        budget["max_eval_molecules"] = override
    return budget


# Settings that change how the work is scheduled, never what is computed. They
# must not reach the stage hash: parallelism is proven to give bit-identical
# results, so switching it on should not discard a run's worth of cached cells
# -- and if it ever did change a result, the fix is the bug, not the hash.
EXECUTION_ONLY_KEYS = frozenset({"attribution_workers"})


def hashable_budget(budget: dict | None) -> dict:
    """The budget with execution-only settings removed, for the stage hash."""
    return {k: v for k, v in (budget or {}).items()
            if k not in EXECUTION_ONLY_KEYS}


# Bumped whenever the scaffold-split *implementation* changes the partition it
# produces. The stage hash covers config, not code, so without this a corrected
# split silently reuses cells computed under the old one. Scoped to scaffold
# cells so the random arm stays cached.
#   v2 (2026-08-03): scaffolds are read from each graph's own SMILES via
#   ``mol_from_data``. v1 always went through ``graph_to_mol``, decoding every
#   dataset with MUTAG's atom vocabulary, which made MoleculeNet scaffolds
#   near-unique and leaked 30-56% of true scaffolds from train into test.
# 3: the GraphXAI arms carried no SMILES, so their Bemis-Murcko scaffolds were
# undefined and every scaffold split came back DEGENERATE (0.0% grouped). The
# fix attaches the archive's SMILES; every scaffold cell must recompute, and
# the random arm is untouched by construction.
SCAFFOLD_SPLIT_VERSION = 3
#: Bumped when the motif holdout's partition logic changes. Cells audited under
#: an older rule must not be reused: the holdout decides which instances carry
#: an unseen rationale, so a corrected rule silently re-labels the shift regime
#: the attributions were measured in. Same contract as the scaffold version.
MOTIF_SPLIT_VERSION = 1
#: Bumped when the fingerprint-clustering partition changes -- the fingerprint
#: settings, the Butina cutoff or the assignment rule. Same contract as the
#: scaffold version: a cell audited under an older clustering was measured in a
#: different shift regime and must not be served from cache.
FINGERPRINT_SPLIT_VERSION = 1

# Bump whenever the set of statistics a cell computes changes. The .done
# marker hashes the *config*, and adding a metric does not change the config,
# so without this a resumed sweep serves cells from cache that never computed
# the new columns -- and reports "done, 0 failed" while doing it. The result
# is a table that looks complete with blanks where the new metrics should be,
# and nothing anywhere fails. Verified: a second run into the same directory
# took a cache hit on every cell.
#   1: the original audit statistics.
#   2 (2026-12-13): gt_auroc_signed, localisation ranked by the signed
#   attribution, and gt_topk, the fixed-budget overlap that does not depend on
#   output resolution. Every cell must recompute.
#   3 (2026-12-14): gt_topk_tied renamed to gt_topk_n_tied. It is a count of
#   atoms tied at the selection threshold, not a tie-corrected score, and the
#   old name invited reading it as one. Records written under version 2 carry
#   the old key, so the version is bumped rather than left to a silent miss.
#   4 (2026-12-14): the signed ground truth and attribution direction scores.
#   5 (2026-12-14): n_attr_positive, n_attr_negative and attr_single_signed.
#   The share of single-signed attribution maps had been INFERRED from the
#   score -- a map landing exactly on its chance baseline or the complement
#   was taken to be single-signed. That is sufficient but not exclusive: a
#   mixed-sign map whose agreeing atoms carry exactly the majority mass ties
#   the same baseline. The counts settle it by measurement, so every cell
#   that reports direction must recompute.
#   6 (2026-12-14): attr_all_zero, and attr_single_signed narrowed. Version 5
#   defined attr_single_signed as (n_pos == 0 or n_neg == 0), which is TRUE
#   for a map that is zero on every scored atom. Such a map carries no sign
#   rather than one sign, it is a different failure, and the published share
#   excludes it -- so the version-5 flag disagreed with
#   molsanity.benchmark.sign_recount on exactly the case the manuscript
#   distinguishes, and would have moved a published figure from 56% to 61% on
#   regeneration. No committed record carries either field, so nothing
#   published used the broken definition; the bump exists so that nothing can.
#   7 (2026-12-20): the deleting-occlusion series -- occ_spearman_deleted,
#   occ_top1_agreement_deleted, fidelity_{plus,minus,ratio}_deleted,
#   sparsity_deleted, characterization_deleted. Seven statistics that no
#   committed record carries, which is exactly the case this version number
#   exists for: without the bump a resume would reuse every cell written
#   before they existed, leave the columns NaN, and report the run complete.
#   The fields are additive -- the zeroing series is untouched and remains the
#   default -- so a cell re-run under version 7 reproduces its version-6
#   numbers and adds to them. Nothing published moves.
AUDIT_SCHEMA_VERSION = 7


def stage_config(cell: dict, split_kind: str, cfg: dict, seed: int) -> dict:
    """The dict whose hash decides whether a cell's ``.done`` marker is valid.

    The single definition of that rule. The Colab preflight used to rebuild it
    by hand and drifted from this one, reporting 195 valid cell-runs as "config
    changed" — the most alarming thing a resume can say, and it was false. Both
    callers now go through here so they cannot disagree again.

    ``audit_schema`` is included so that adding a statistic invalidates every
    cell. Without it a resume reuses cells computed before the statistic
    existed, leaves its column blank, and reports the run complete.

    ``split_fracs`` is included for the same reason one level down: the kind
    of split is in the key but its proportions were not, so varying the train
    fraction -- the sensitivity analysis the reviewers want -- would have
    reused cells from the original ratio and reported them as a new result.
    """
    eff = effective_budget(cfg.get("budget"), cell["attributor"])
    out = {"cell": cell, "split": split_kind, "budget": hashable_budget(eff),
           "model": cfg["model"], "train": cfg["train"], "seed": seed,
           "audit_schema": AUDIT_SCHEMA_VERSION,
           # Whether the deleting occlusion operator was computed. The schema
           # version already invalidates every pre-version-7 cell, but that
           # fires once; this fires every time the flag is flipped, so a run
           # that turns the operator on does not reuse cells from a run that
           # had it off and report their blank columns as computed.
           "occlusion_deleting": bool(cfg.get("occlusion_deleting", False)),
           # The model-selection rule decides *which* trained model a cell
           # audits. Without it here, a resume reuses cells whose attributions
           # were computed against a model the current rule would not have
           # kept -- the audit_schema problem one level down, in the predictor
           # rather than the statistics.
           "model_selection": MODEL_SELECTION_VERSION}
    # The partition's *shape*, not just its name. "split" above is the kind
    # ("scaffold"/"random"), so without this a run at frac_train 0.8 reuses
    # every cell computed at 0.6 -- which is exactly the sensitivity analysis
    # the reviewers asked for, silently answered with the original ratio.
    sp = cfg.get("split") or {}
    out["split_fracs"] = tuple(
        round(float(sp[k]), 6) for k in ("frac_train", "frac_val", "frac_test")
        if isinstance(sp.get(k), (int, float)))
    if split_kind == "scaffold":
        out["split_version"] = SCAFFOLD_SPLIT_VERSION
    if split_kind == "motif":
        out["split_version"] = MOTIF_SPLIT_VERSION
    if split_kind == "fingerprint":
        out["split_version"] = FINGERPRINT_SPLIT_VERSION
    return out


def _audit_cache_key(cell_id: str, seed: int, attributor_name: str,
                     train_res) -> dict:
    """Identity of the (cell, model) pair a partial audit belongs to.

    A per-molecule record is a function of the molecule and of the checkpoint
    that explained it, so a partial audit may only be resumed against the same
    checkpoints it was started with. Both are named: ``ckpt_path`` is the model
    under audit, and ``early_ckpt_path`` is the one the ``stability`` field is
    measured against, so a record computed without an early checkpoint is not
    reused once one exists. The checkpoint filenames already carry their own
    config hash, which is what makes them worth keying on.
    """
    return {
        "cell_id": cell_id,
        "seed": int(seed),
        "attributor": attributor_name,
        "ckpt": Path(train_res.ckpt_path).name if train_res.ckpt_path else None,
        "early_ckpt": (Path(train_res.early_ckpt_path).name
                       if train_res.early_ckpt_path else None),
        "schema": AUDIT_SCHEMA_VERSION,
    }


def run_cell(cell: dict, cfg: dict, split_kind: str, log, ts: str) -> dict:
    """Run one audit cell end to end. Returns a dict with agg + train + row."""
    import torch

    from . import data as dataio
    from .attributors import build_attributor
    from .audit import aggregate_records, audit_molecule, cross_checkpoint_stability
    from .audit.motifs import decompose
    from .models import build_backbone, train_model
    from .viz import ground_truth_validation_figure, molecule_attribution_svg

    dataset_name = cell["dataset"]
    backbone = cell["backbone"]
    attributor_name = cell["attributor"]
    cell_id = f"{dataset_name}__{backbone}__{attributor_name}__{split_kind}"

    loaded = dataio.load_dataset(dataset_name)  # raises DatasetBlocked -> skipped
    dataset = loaded.dataset
    task = loaded.spec.task
    n_out = 1 if task == "graph-regression" else int(loaded.spec.extras.get("num_classes", 2))

    # For classification, pass labels so the scaffold split runs its class-coverage
    # repair (imbalanced datasets otherwise yield single-class folds). The repair is
    # best-effort, not a guarantee -- see _ensure_class_coverage for the two cases it
    # cannot fix, and tests/test_split_class_coverage.py for what holds on this sweep.
    labels = None
    if task == "graph-classification":
        labels = [int(dataset[i].y.view(-1)[0]) for i in range(len(dataset))]
    split = dataio.make_split(
        dataset, kind=split_kind,
        frac_train=cfg["split"]["frac_train"], frac_val=cfg["split"]["frac_val"],
        seed=cfg["seed"], labels=labels,
    )

    budget = cfg.get("budget", {})
    model_cfg = {**cfg["model"], "task": task, "out_channels": n_out}
    train_cfg = {**cfg["train"], "epochs": budget.get("epochs", 100)}
    epochs = train_cfg["epochs"]
    early_epoch = max(1, epochs // 5)  # early checkpoint for stability

    model, train_res = train_model(
        dataset, split, model_cfg, train_cfg,
        ckpt_dir=Path("artifacts/checkpoints") / dataset_name, seed=cfg["seed"],
        backbone=backbone, save_intermediate_epoch=early_epoch,
    )
    temperature = train_res.temperature

    # PGExplainer is parametric and needs the training graphs to fit its mask MLP.
    train_graphs = [dataset[i] for i in split.train] if attributor_name == "PGExplainer" else None
    # Manifold-respecting occlusion baseline, computed on the TRAINING split
    # only so the counterfactual carries no information from the audited
    # molecules. Zeroing a node's features takes the graph off the data
    # manifold; replacing them with the training mean keeps a removed node
    # looking like a plausible but uninformative one. Both are recorded, so the
    # off-manifold caveat is measurable rather than only stated.
    from .audit.occlusion import dataset_feature_mean

    occ_baseline = dataset_feature_mean(dataset, split.train)

    # The deleting occlusion operator, off by default. Zeroing a node's
    # features leaves it passing messages and occupying a slot in the pooled
    # readout, so on a benchmark whose label is carried by topology the
    # operator barely moves the prediction and every metric derived from it is
    # measuring almost nothing (results/OCCLUSION_OPERATOR.md). Deleting also
    # severs the node's incident edges. It is recorded ALONGSIDE the zeroing
    # series, never in place of it: every number published from this work was
    # computed with zeroing, and a silent switch would make the committed
    # records and the new ones incomparable without saying so.
    occ_deleting = bool(cfg.get("occlusion_deleting", False))

    attributor = build_attributor(
        attributor_name, model, task=task, ig_steps=budget.get("ig_steps", 25),
        train_graphs=train_graphs, pg_epochs=budget.get("pg_epochs", 30),
        sgx_max_nodes=budget.get("sgx_max_nodes", 8),
        sgx_rollouts=budget.get("sgx_rollouts", 20),
        # The attention attributor checks here, with one forward pass, whether
        # this backbone emits coefficients at all, and raises
        # NotImplementedError if not -- so a cell on GCN/GINE/MPNN is recorded
        # as skipped with a reason before any molecule is audited, rather than
        # failing partway through. Ignored by every other attributor.
        probe_graph=dataset[0],
        seed=cfg["seed"],
    )
    # SubgraphX rebuilds the graph on every rollout, so it needs to know the
    # edge-feature width to regenerate edge_attr for a perturbed edge set.
    if hasattr(attributor, "edge_dim"):
        probe = dataset[0]
        attributor.edge_dim = (probe.edge_attr.size(1)
                               if probe.edge_attr is not None else 1)

    # Early-checkpoint model + attributor for cross-checkpoint stability.
    early_model = None
    early_attr = None
    if train_res.early_ckpt_path and Path(train_res.early_ckpt_path).exists():
        early_model = build_backbone(backbone, dataset[0], model_cfg)
        payload = torch.load(train_res.early_ckpt_path, map_location="cpu", weights_only=False)
        early_model.load_state_dict(payload["state_dict"])
        early_model.eval()
        early_attr = build_attributor(
            attributor_name, early_model, task=task,
            ig_steps=budget.get("ig_steps", 25),
            train_graphs=train_graphs, pg_epochs=budget.get("pg_epochs", 30),
            probe_graph=dataset[0],
            seed=cfg["seed"],
        )

    eval_idx = list(split.test)
    # The per-attributor cap has already been resolved into this budget by
    # effective_budget(), so that a cell's stage hash reflects only the cap that
    # applies to it and adding an override for one attributor does not
    # invalidate every other cell's cache.
    cap = budget.get("max_eval_molecules")
    if cap:
        eval_idx = eval_idx[:cap]
    log.info("[cell %s] auditing %d molecules%s", cell_id, len(eval_idx),
             f" (capped from {len(split.test)})" if cap and len(split.test) > cap
             else "")

    # The whole per-molecule body is independent, not just attribution, so the
    # whole body is what gets parallelised. Measured on a live run, an
    # Integrated Gradients cell spends 0.6-0.7 s per molecule of which the
    # attribution is milliseconds: the cost is occlusion faithfulness (a
    # forward pass per motif) and cross-checkpoint stability (a second
    # attribution against the early checkpoint).
    from .audit.parallel import parallel_audit, resolve_workers, to_cpu_for_fork

    n_workers = resolve_workers(budget.get("attribution_workers"), len(eval_idx))

    def serial_audit():
        """The path that has always worked. Also the fallback.

        A cell that prints nothing for twenty minutes is indistinguishable from
        a crash, so the heartbeat is by elapsed time rather than every Nth
        molecule: cheap attributors stay quiet and slow ones report often
        enough to be trusted.
        """
        out, first = [], None
        heartbeat_s = 60.0
        t_cell = time.time()
        t_beat = t_cell
        for n_done, i in enumerate(eval_idx, 1):
            g = dataset[i]
            g.graph_id = i
            attribution = attributor.attribute(g)
            now = time.time()
            if now - t_beat >= heartbeat_s:
                rate = (now - t_cell) / n_done
                log.info("[cell %s] %d/%d molecules (%.1fs each, ~%.0f min left)",
                         cell_id, n_done, len(eval_idx), rate,
                         rate * (len(eval_idx) - n_done) / 60)
                t_beat = now
            if first is None:
                first = attribution
            # Motif decomposition depends only on the molecule; compute once and
            # share it between the coherence/occlusion audit and the stability check.
            decomp = decompose(g)
            rec = audit_molecule(model, g, attribution, dataset_name,
                                 temperature=temperature, decomp=decomp, task=task,
                                 occ_baseline=occ_baseline,
                                 occ_deleting=occ_deleting)
            if early_attr is not None:
                try:
                    rec.stability = cross_checkpoint_stability(
                        early_attr, g, decomp, attribution.node_attr)
                except Exception:
                    pass
            out.append(rec)
        return out, first

    records, first_attribution = [], None
    # The pool is fork-based by design: the model and the attributor are
    # inherited copy-on-write because DIG's explainer does not pickle. Windows
    # has no fork, and finding that out *after* model.to("cpu") left the cell
    # auditing serially on the CPU with an idle accelerator -- the worst of both,
    # since the handover to CPU is only worth paying for if a pool actually
    # starts. Check the start method first and, where there is none, stay on
    # whatever device the model is already on.
    import multiprocessing as _mp

    if n_workers > 1 and "fork" not in _mp.get_all_start_methods():
        log.warning(
            "[cell %s] no fork start method on this platform, so the worker "
            "pool cannot start; auditing serially on %s instead of moving to "
            "CPU for a pool that will not exist",
            cell_id, next(model.parameters()).device)
        n_workers = 1
    if n_workers > 1:
        # CUDA cannot survive fork, and the GPU was not helping: the cost is
        # Python dispatch, not arithmetic. Every module has to be off the
        # accelerator before the fork, including ones the attributor owns.
        model.to("cpu")
        to_cpu_for_fork(model, attributor, early_attr)
        occ_cpu = occ_baseline.to("cpu") if occ_baseline is not None else None
        log.info("[cell %s] auditing on %d worker processes (CPU)",
                 cell_id, n_workers)
        t_par = time.time()
        try:
            records, first_attribution = parallel_audit(
                attributor=attributor, dataset=dataset, indices=eval_idx,
                workers=n_workers, model=model, dataset_name=dataset_name,
                temperature=temperature, task=task, occ_baseline=occ_cpu,
                occ_deleting=occ_deleting, early_attr=early_attr,
                cache_dir=audit_paths.cell_seed_dir(
                    cell_id, cfg["seed"]) / ".partial",
                cache_key=_audit_cache_key(cell_id, cfg["seed"], attributor_name,
                                           train_res))
            dt = time.time() - t_par
            log.info("[cell %s] %d molecules in %.1f min (%.2fs each, %d workers)",
                     cell_id, len(eval_idx), dt / 60,
                     dt / max(1, len(eval_idx)), n_workers)
        except Exception as exc:  # noqa: BLE001
            # Parallelism is an optimisation, so its failure must cost time and
            # nothing else. Falling back keeps the cell -- and the run -- alive
            # on the path that has always worked, and says so loudly rather
            # than reporting a slow cell as if nothing happened.
            log.warning("[cell %s] worker pool failed (%s: %s) — falling back "
                        "to the serial path for this cell",
                        cell_id, type(exc).__name__, exc)
            occ_baseline = occ_cpu
            records, first_attribution = serial_audit()
    else:
        records, first_attribution = serial_audit()

    agg = aggregate_records(records, seed=cfg["seed"])

    # --- Figures (GT validation + one case-study molecule) ---
    fig_dir = Path("artifacts") / "figures" / cell_id
    fig_info = ground_truth_validation_figure(
        records, fig_dir / "gt_validation",
        title=f"{dataset_name} · {backbone} · {attributor_name} ({split_kind} split)",
    )
    if eval_idx and first_attribution is not None:
        g0 = dataset[eval_idx[0]]
        g0.graph_id = eval_idx[0]
        gt0 = dataio.ground_truth_mask(dataset_name, g0)  # reuse loop's attribution
        molecule_attribution_svg(
            g0, first_attribution.node_attr, fig_dir / "case_molecule.svg", gt_mask=gt0,
        )

    row = results_row(cell, agg, train_res.__dict__, split_kind)

    # Persist per-cell audit records + aggregate, under the seed that produced
    # them. Writing these to a seed-less path meant each seed overwrote the
    # last, which is why the paired per-molecule tests could only ever be
    # single-seed. See molsanity/audit/paths.py.
    rec_dir = audit_paths.cell_seed_dir(cell_id, cfg["seed"])
    rec_dir.mkdir(parents=True, exist_ok=True)
    (rec_dir / "records.json").write_text(
        json.dumps([asdict(r) for r in records], indent=2, default=str)
    )
    (rec_dir / "aggregate.json").write_text(json.dumps(agg, indent=2, default=str), encoding="utf-8")
    # The per-molecule cache exists only to survive an interrupted audit. Once
    # records.json is on disk the cell is complete, and leaving the partials
    # behind would put a second, half-readable copy of every record in the
    # artifact tree.
    shutil.rmtree(rec_dir / ".partial", ignore_errors=True)

    return {"agg": agg, "train": train_res.__dict__, "row": row, "fig": fig_info,
            "n_eval": len(eval_idx), "capped": bool(cap)}


def preflight(cfg, log) -> list[str]:
    """Check the installed stack against the attributors the config asks for.

    A dependency can be importable and still be wrong. The first full sweep ran
    for six hours and returned 204 failed Integrated Gradients cells because
    installing DIG for SubgraphX had quietly downgraded Captum to the 0.2.0 it
    pins, and Captum 0.2 is incompatible with the PyG ``CaptumExplainer`` this
    project uses. Nothing detected it: every cell failed, was logged, and the
    run continued exactly as designed.

    Returns a list of warnings, logged loudly at the start of the run. This
    does not abort — a broken optional attributor should still leave the rest
    of the matrix runnable, which is the whole point of the graceful-failure
    policy — but it must not be discovered afterwards.
    """
    wanted = {c.get("attributor") for c in cfg.get("cells", [])}
    warnings: list[str] = []

    if wanted & {"IntegratedGradients", "Saliency", "InputXGradient",
                 "GuidedBackprop", "Deconvolution"}:
        try:
            import captum

            major, minor = (int(v) for v in captum.__version__.split(".")[:2])
            if (major, minor) < (0, 7):
                warnings.append(
                    f"captum {captum.__version__} is too old for PyG's "
                    "CaptumExplainer. Every IntegratedGradients cell will fail "
                    "with 'IndexError: index 1 is out of bounds'. This is what "
                    "'pip install dive-into-graphs' does if run without "
                    "--no-deps. Fix: pip install -U 'captum>=0.7'.")
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"captum unavailable ({exc}); gradient attributors "
                            "will be skipped.")

    if "SubgraphX" in wanted:
        try:
            from .attributors.subgraphx import _import_subgraphx

            _import_subgraphx()
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"SubgraphX unavailable ({type(exc).__name__}: "
                            f"{exc}); its cells will be skipped and logged.")

    if "GraphMask" in wanted:
        # GraphMask fits one gate per message-passing layer and reads each
        # layer's width from in_channels/out_channels. GINEConv does not
        # define them, so the adapter annotates them; if a future PyG changes
        # where the explainer looks, the cells must fail loudly here rather
        # than train gates of the wrong width and return a quiet explanation.
        try:
            from torch_geometric.explain import GraphMaskExplainer  # noqa: F401
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"GraphMask unavailable ({type(exc).__name__}: "
                            f"{exc}); its cells will be skipped and logged.")

    for w in warnings:
        log.warning("PREFLIGHT: %s", w)
    if not warnings:
        log.info("Preflight: attributor dependencies OK.")
    return warnings


def main(argv=None):
    parser = argparse.ArgumentParser(description="MolSanity audit matrix runner")
    parser.add_argument("--config", required=True)
    parser.add_argument("--budget", default=None, help="override: epochs,ig_steps")
    args = parser.parse_args(argv)

    ts = _timestamp()
    log = setup_logging(timestamp=ts)
    cfg = _load_config(args.config)
    set_global_seed(cfg.get("seed", 0))

    config_name = Path(args.config).name
    log.info("=== MolSanity run: %s (seed=%d) ===", config_name, cfg.get("seed", 0))

    RunManifest(
        seed=cfg.get("seed", 0), config_hash=hash_config(cfg), timestamp=ts,
        extra={"config_name": config_name},
    ).write(Path("artifacts") / "run_manifest.json")

    split_kinds = [cfg["split"]["kind"]] + list(cfg.get("extra_splits", []))
    ledger = RunLedger()
    blockers: list[str] = list(preflight(cfg, log))
    rows: list[dict] = []

    from .data import DatasetBlocked

    # A run may repeat the whole matrix under several seeds so that split and
    # initialisation variance is measured rather than assumed away.
    seeds = [int(v) for v in (cfg.get("seeds") or [cfg.get("seed", 0)])]
    multi_seed = len(seeds) > 1
    log.info("Seeds: %s", seeds)

    for cell in cfg["cells"]:
        # A cell may pin its own split(s) (e.g. a random-split reference row);
        # otherwise it runs on the config's split list.
        cell_splits = cell.get("splits") or ([cell["split"]] if cell.get("split") else split_kinds)
        for split_kind in cell_splits:
            for seed in seeds:
                cfg_seed = {**cfg, "seed": seed}
                set_global_seed(seed)
                base_id = (f"{cell['dataset']}__{cell['backbone']}"
                           f"__{cell['attributor']}__{split_kind}")
                # Single-seed configs keep the old stage identifier, so cells
                # cached by an earlier run stay cached instead of silently
                # re-running.
                cell_id = f"{base_id}__seed{seed}" if multi_seed else base_id
                eff = effective_budget(cfg.get("budget"), cell["attributor"])
                cfg_seed = {**cfg_seed, "budget": eff}
                stage_cfg = stage_config(cell, split_kind, cfg, seed)
                try:
                    res = stage(
                        f"cell_{cell_id}", stage_cfg,
                        lambda _out, c=cell, s=split_kind, cs=cfg_seed:
                            run_cell(c, cs, s, log, ts),
                    )
                    # Rebuild the row from the stored agg + train payload so newly
                    # added columns (e.g. test AUC) populate for cached cells too.
                    row = results_row(cell, res.payload["agg"],
                                      res.payload["train"], split_kind)
                    row["seed"] = seed
                    rows.append(row)
                    if row.get("task") == "graph-regression":
                        headline = f"rmse={row.get('rmse'):.3f} r2={res.payload['train'].get('test_r2'):.3f}"
                    else:
                        headline = f"acc={row['acc']:.2f} gt_auroc={row.get('gt_auroc')}"
                    detail = (f"{headline} n={res.payload['n_eval']}"
                              + (" (capped)" if res.payload.get("capped") else "")
                              + (" [cached]" if res.cached else ""))
                    ledger.record({**cell, "split": split_kind, "seed": seed}, "done", detail)
                    log.info("[cell %s] DONE — %s", cell_id, detail)
                except (DatasetBlocked, NotImplementedError) as exc:
                    ledger.record({**cell, "split": split_kind, "seed": seed}, "skipped", str(exc))
                    blockers.append(f"{cell_id}: {exc}")
                    log.warning("[cell %s] SKIPPED — %s", cell_id, exc)
                except Exception as exc:  # noqa: BLE001 — graceful per-cell failure
                    tb = traceback.format_exc()
                    err_path = Path("logs") / f"error_{cell_id}_{ts}.log"
                    err_path.parent.mkdir(parents=True, exist_ok=True)
                    err_path.write_text(tb, encoding="utf-8")
                    ledger.record({**cell, "split": split_kind, "seed": seed}, "failed", f"{exc} (see {err_path})")
                    blockers.append(f"{cell_id}: FAILED {exc}")
                    log.error("[cell %s] FAILED — %s (traceback -> %s)", cell_id, exc, err_path)

                # Update reports after EVERY cell (rolling, resumable).
                if rows:
                    update_results_md(rows)
                update_progress_md(ledger, config_name, ts, blockers)

    # Across-seed spread, so a reported effect can be compared against the
    # variance of re-running the same cell.
    try:
        from .benchmark.seed_variance import write_seed_variance_md

        sv = write_seed_variance_md(rows)
        log.info("Wrote SEED_VARIANCE.md (%d multi-seed cells)", sv["n_cells"])
    except Exception as exc:  # noqa: BLE001
        log.warning("Seed-variance report failed: %s", exc)

    # Do this run's blocks actually compare the same thing? Every within-block
    # comparison below -- the benchmark table's winner, the selection test, the
    # Faber partition -- assumes the attributor arms of a cell family share
    # their molecules and their model. Twice they have not, and both times the
    # defect was found by hand, months late, because nothing checked. Checking
    # is cheap and reads only the records, so it runs on every sweep. A failure
    # does not abort: the records are still worth keeping, and which arm to
    # re-run is a decision for whoever reads the log.
    try:
        from .audit.consensus_gate import consensus_gate, format_report
        from .audit.paths import AUDIT_ROOT

        cg = consensus_gate(AUDIT_ROOT)
        Path("CONSENSUS_GATE.md").write_text(
            "# Are the arms of each block comparable?\n\n```\n"
            + format_report(cg) + "\n```\n")
        if cg.passed:
            log.info("Consensus gate: PASS (%d arms in %d families)",
                     cg.n_arms, cg.n_families)
        else:
            for line in format_report(cg).splitlines():
                log.warning("%s", line)
            log.warning("Consensus gate: %d arm(s) are NOT comparable with "
                        "their block; their within-block numbers below are "
                        "not trustworthy", len(cg.flagged))
    except Exception as exc:  # noqa: BLE001
        log.warning("Consensus gate failed: %s", exc)

    # When should an attribution not be trusted? Coverage-reliability curves
    # over the pooled per-molecule records, plus the partition that answers the
    # Faber objection directly.
    try:
        from .audit.abstention import load_all_records, write_abstention_md
        from .audit.rationale import faber_partition

        all_recs = load_all_records()
        ab = write_abstention_md(all_recs)
        log.info("Wrote ABSTENTION.md (%d signals ranked over %d records)",
                 ab["n_signals"], len(all_recs))

        fp = faber_partition(all_recs)
        Path("RATIONALE_USE.md").write_text(_rationale_md(fp), encoding="utf-8")
        log.info("Wrote RATIONALE_USE.md (%d molecules where the model reads "
                 "the ground truth, %d anti-aligned despite that)",
                 fp["n_uses_rationale"],
                 fp["n_anti_aligned_despite_model_using_it"])
    except Exception as exc:  # noqa: BLE001
        log.warning("Abstention/rationale reports failed: %s", exc)

    # Head-to-head benchmark table over everything audited so far.
    try:
        from .benchmark import write_benchmark_md

        info = write_benchmark_md(seed=cfg["seed"])
        log.info("Wrote BENCHMARK.md (%s cells)", info.get("n_cells"))
    except Exception as exc:  # noqa: BLE001
        log.warning("Benchmark table generation failed: %s", exc)

    # Faithfulness-only-vs-ground-truth selection test (in-distribution vs shift).
    # Only writes if the referenced GT cells have been audited; skips quietly.
    try:
        from .benchmark.faithfulness_vs_truth import write_report

        write_report(seed=cfg["seed"])
        log.info("Wrote BENCHMARK_GT.md (faithfulness-vs-ground-truth)")
    except Exception as exc:  # noqa: BLE001
        log.warning("BENCHMARK_GT generation failed: %s", exc)

    # Cross-matrix publication figures (GT bar, faithfulness/stability ECDFs, regimes).
    try:
        from .viz import make_summary_figures

        made = make_summary_figures()
        log.info("Wrote %d summary figure(s)", len(made))
    except Exception as exc:  # noqa: BLE001
        log.warning("Summary figure generation failed: %s", exc)

    # Capstone figure: faithfulness-vs-truth dissociation across the two regimes.
    try:
        from .viz.dissociation import make_dissociation_figure

        make_dissociation_figure("artifacts/figures/_summary/dissociation")
        log.info("Wrote dissociation figure")
    except Exception as exc:  # noqa: BLE001
        log.warning("Dissociation figure generation failed: %s", exc)

    # Mirror every figure into the tracked, browsable figures/ folder + INDEX.md.
    try:
        from .viz.collect import collect_figures

        info = collect_figures()
        log.info("Collected figures -> figures/ (%d files, %d cells)",
                 info["scanned"], info["n_cells"])
    except Exception as exc:  # noqa: BLE001
        log.warning("Figure collection failed: %s", exc)

    counts = ledger.counts()
    log.info("=== Run complete: %s ===", counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
