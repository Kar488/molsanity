#!/usr/bin/env python3
"""Does a consensus of attributors beat choosing one of them?

The audit's negative result is that no faithfulness metric picks the
ground-truth-best attributor: on the committed cells, ranking by the occlusion
Spearman picks correctly in 2 of 10 arm-splits and ranking by Fidelity+ in 0 of
10, even though Fidelity+ *correlates* with correctness at +0.450 under shift.
A metric can be right about large quality gaps and blind among the leaders,
and selection only cares about the leaders.

This asks the question that sidesteps selection entirely: if you cannot tell
which attributor to trust, does averaging them do better than picking one?

The consensus is a **rank average**.  Each attributor's per-atom magnitudes are
min-max normalised (as everywhere else in the audit) and then converted to
within-molecule ranks before averaging, because the methods' raw scales are not
comparable -- an Integrated Gradients magnitude and a GNNExplainer mask
probability do not live on the same axis, and averaging them directly would let
whichever has the wider range dominate the mean.  Ranks discard scale and keep
order, which is all the ground-truth AUROC reads anyway.

What is reported, per cell, is the mean ground-truth AUROC of:

* each individual attributor,
* the consensus,
* the *best* individual, which is the thing a perfect oracle selector would
  find and therefore the bar the consensus has to clear to be worth using,
* the *mean* individual, which is what you get by picking at random.

Beating the mean is easy and means little.  Beating or matching the best is the
result that would let the paper recommend something instead of only warning.

Leave-one-out is reported for the same reason the selection analysis needs it:
if the consensus only works because one member carries it, that is a fact about
that member, not about consensus.

Usage
-----
    python scripts/consensus_experiment.py \
        --dataset MolMotif --backbone GINE --split scaffold --seed 0 \
        --limit 40 --out results/CONSENSUS.json

Checkpoints are loaded, not retrained, when ``--ckpt-dir`` holds the one this
(config, seed, split) implies; ``train_model`` decides that by content hash, so
a mismatch retrains rather than silently using the wrong weights.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

log = logging.getLogger("consensus")

#: Set from --allow-results-write. Guards train_model against depositing a
#: freshly trained checkpoint among the committed ones on a hash miss.
ALLOW_RESULTS_WRITE = False

#: The attributors averaged by default.  SubgraphX is excluded because it costs
#: ~15 s/molecule against well under a second for these, which would make the
#: experiment cost more than the finding is worth; PGExplainer is included
#: despite being the weakest method on most arms, because dropping it on that
#: basis would be choosing members by the answer.
DEFAULT_METHODS = (
    "IntegratedGradients",
    "Saliency",
    "InputXGradient",
    "GuidedBackprop",
    "GNNExplainer",
    "PGExplainer",
)


def _ranks(values: np.ndarray) -> np.ndarray:
    """Average-tie ranks in [0, 1], so every molecule contributes equally."""
    v = np.asarray(values, dtype=float)
    n = v.size
    if n == 0:
        return v
    if n == 1:
        return np.zeros(1)
    order = v.argsort(kind="stable")
    out = np.empty(n, dtype=float)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and v[order[j + 1]] == v[order[i]]:
            j += 1
        out[order[i:j + 1]] = (i + j) / 2.0
        i = j + 1
    return out / (n - 1)


def consensus_attr(per_method: dict[str, np.ndarray],
                   members: tuple[str, ...]) -> np.ndarray | None:
    """Rank-average the given members' per-atom magnitudes."""
    stack = [_ranks(per_method[m]) for m in members if m in per_method]
    if not stack:
        return None
    return np.mean(np.vstack(stack), axis=0)


def run_cell(dataset_name: str, backbone: str, split_kind: str, seed: int,
             cfg: dict, methods: tuple[str, ...], limit: int,
             ckpt_dir: Path) -> dict:
    from molsanity import data as dataio
    from molsanity.attributors import build_attributor
    from molsanity.audit.groundtruth import attribution_gt_scores
    from molsanity.data.groundtruth import ground_truth_mask, has_ground_truth
    from molsanity.models import train_model

    if not has_ground_truth(dataset_name):
        raise SystemExit(f"{dataset_name} has no ground truth; nothing to score against")

    # train_model *writes* into ckpt_dir when the hash it computes is not
    # already there. Pointed at results/artifacts/checkpoints that silently
    # deposits a new checkpoint among the committed ones, which is how this
    # script first went wrong: a stray key in model_cfg changed the hash, a
    # fresh model was trained, and the committed directory grew a file nobody
    # asked for. Refuse rather than repeat it.
    if "results" in Path(ckpt_dir).resolve().parts and not ALLOW_RESULTS_WRITE:
        raise SystemExit(
            f"--ckpt-dir {ckpt_dir} is inside results/, which holds the "
            "committed checkpoints. train_model writes there on a hash miss. "
            "Point it at a scratch directory, or pass --allow-results-write if "
            "you have checked the hash matches.")

    loaded = dataio.load_dataset(dataset_name)
    dataset = loaded.dataset
    task = loaded.spec.task
    n_out = 1 if task == "graph-regression" else int(
        loaded.spec.extras.get("num_classes", 2))

    labels = None
    if task == "graph-classification":
        labels = [int(dataset[i].y.view(-1)[0]) for i in range(len(dataset))]
    split = dataio.make_split(
        dataset, kind=split_kind, frac_train=cfg["split"]["frac_train"],
        frac_val=cfg["split"]["frac_val"], seed=seed, labels=labels)

    budget = cfg.get("budget", {})
    # Built exactly as run_cell builds it -- no extra keys. The checkpoint name
    # is a content hash of this dict, so adding so much as a redundant "name"
    # here produces a different hash, misses the committed checkpoint, and
    # silently retrains a *different* model than the paper's cells used.
    model_cfg = {**cfg["model"], "task": task, "out_channels": n_out}
    train_cfg = {**cfg["train"], "epochs": budget.get("epochs", 100)}
    model, train_res = train_model(
        dataset, split, model_cfg, train_cfg,
        ckpt_dir=ckpt_dir / dataset_name, seed=seed, backbone=backbone,
        save_intermediate_epoch=max(1, train_cfg["epochs"] // 5))
    log.info("model ready (checkpoint %s)", Path(train_res.ckpt_path).name
             if train_res.ckpt_path else "<none>")

    indices = list(split.test)[:limit]
    train_graphs = [dataset[i] for i in split.train]

    attributors = {}
    for name in methods:
        try:
            attributors[name] = build_attributor(
                name, model, task=task, ig_steps=budget.get("ig_steps", 25),
                train_graphs=train_graphs if name == "PGExplainer" else None,
                pg_epochs=budget.get("pg_epochs", 30), seed=seed)
        except Exception as exc:  # noqa: BLE001 - one bad method must not abort
            log.warning("%s unavailable: %s", name, exc)

    # per method -> list of GT AUROCs, plus the consensus and its leave-one-outs
    scores: dict[str, list[float]] = {m: [] for m in attributors}
    scores["CONSENSUS"] = []
    for m in attributors:
        scores[f"CONSENSUS-minus-{m}"] = []
    n_scored = 0

    for idx in indices:
        graph = dataset[idx]
        gt = ground_truth_mask(dataset_name, graph)
        if gt is None:
            continue
        gt_arr = (np.asarray(gt) > 0).astype(int)
        if gt_arr.sum() == 0 or gt_arr.sum() == gt_arr.size:
            continue  # AUROC undefined; the audit skips these too

        # The attributors seed per molecule from ``graph_id`` (see
        # audit/parallel.py), so it must be set the same way here or the
        # stochastic methods would explain these molecules under a different
        # seed than the committed cells did.
        graph.graph_id = int(idx)

        per_method: dict[str, np.ndarray] = {}
        for name, attributor in attributors.items():
            try:
                attribution = attributor.attribute(graph)
            except Exception as exc:  # noqa: BLE001
                log.debug("%s failed on graph %s: %s", name, idx, exc)
                continue
            per_method[name] = np.asarray(
                attribution.normalised_node_attr(), dtype=float)

        if len(per_method) < 2:
            continue

        for name, attr in per_method.items():
            scores[name].append(attribution_gt_scores(attr, gt)["auroc"])

        members = tuple(sorted(per_method))
        cons = consensus_attr(per_method, members)
        scores["CONSENSUS"].append(attribution_gt_scores(cons, gt)["auroc"])
        for dropped in members:
            rest = tuple(m for m in members if m != dropped)
            if not rest:
                continue
            sub = consensus_attr(per_method, rest)
            scores[f"CONSENSUS-minus-{dropped}"].append(
                attribution_gt_scores(sub, gt)["auroc"])
        n_scored += 1

    def _mean(key: str) -> float | None:
        vals = [v for v in scores.get(key, []) if v == v]  # drop NaNs
        return float(np.mean(vals)) if vals else None

    individual = {m: _mean(m) for m in attributors if _mean(m) is not None}
    best_name = max(individual, key=individual.get) if individual else None
    return {
        "dataset": dataset_name, "backbone": backbone, "split": split_kind,
        "seed": seed, "n_scored": n_scored, "n_requested": len(indices),
        "methods": sorted(attributors),
        "individual": individual,
        "best_individual": best_name,
        "best_individual_gt": individual.get(best_name) if best_name else None,
        "mean_individual_gt": (float(np.mean(list(individual.values())))
                               if individual else None),
        "consensus_gt": _mean("CONSENSUS"),
        "consensus_leave_one_out": {
            m: _mean(f"CONSENSUS-minus-{m}") for m in attributors
            if _mean(f"CONSENSUS-minus-{m}") is not None},
    }


def main() -> int:
    import yaml

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="configs/full.yaml",
                    help="the config whose model/train/split blocks are used; "
                         "must match the one that produced --ckpt-dir or the "
                         "model is retrained")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--backbone", default="GINE")
    ap.add_argument("--split", default="scaffold", choices=("scaffold", "random"))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=40,
                    help="molecules from the test split to score")
    ap.add_argument("--methods", default=",".join(DEFAULT_METHODS))
    ap.add_argument("--ckpt-dir", default="artifacts/consensus_ckpts",
                    help="where train_model looks for, and on a miss WRITES, the "
                         "checkpoint; must not be inside results/")
    ap.add_argument("--allow-results-write", action="store_true",
                    help="permit --ckpt-dir inside results/ (writes there on a miss)")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    global ALLOW_RESULTS_WRITE
    ALLOW_RESULTS_WRITE = args.allow_results_write
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    methods = tuple(m.strip() for m in args.methods.split(",") if m.strip())

    result = run_cell(args.dataset, args.backbone, args.split, args.seed, cfg,
                      methods, args.limit, Path(args.ckpt_dir))

    cons, best = result["consensus_gt"], result["best_individual_gt"]
    print(f"\n{result['dataset']} / {result['backbone']} / {result['split']} "
          f"/ seed {result['seed']} — {result['n_scored']} molecules scored")
    for name, value in sorted(result["individual"].items(),
                              key=lambda kv: -kv[1]):
        print(f"   {name:22s} {value:.3f}")
    print(f"   {'CONSENSUS':22s} {cons:.3f}" if cons is not None else
          "   CONSENSUS              n/a")
    if cons is not None and best is not None:
        verdict = ("beats the best individual" if cons > best + 1e-9 else
                   "matches the best individual" if abs(cons - best) <= 1e-9 else
                   "loses to the best individual")
        print(f"\n   consensus {cons:.3f} vs best individual {best:.3f} "
              f"({result['best_individual']}): {verdict}")
        print(f"   consensus {cons:.3f} vs mean individual "
              f"{result['mean_individual_gt']:.3f} (= picking at random)")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
