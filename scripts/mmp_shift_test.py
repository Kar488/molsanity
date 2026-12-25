#!/usr/bin/env python3
"""The pre-registered test on the matched-pair key, scored per split.

Executes `results/PREREGISTRATION_mmp_shift.md` exactly. That document fixes

* **signal** `fidelity_ratio`, and only `fidelity_ratio`;
* **candidate** `faith_drop_only` -- the absolute drop in cell-mean
  `fidelity_ratio` from the random split to the scaffold split;
* **target** the absolute drop in **pair-level key AUROC** over the same two
  splits, computed as `scripts/mmp_recoverability.py` computes it;
* **unit** one (endpoint, backbone, attributor), seeds pooled before the drop;
* **direction** positive, one-tailed Spearman, p < 0.05.

## Why this script exists at all

`scripts/preregistered_test.py` reads its target from the cell aggregates,
where `gt_auroc` already sits. There is no pair-level key AUROC in any
aggregate: the key did not exist when those cells ran, and nothing in the
pipeline scores against it. So the target has to be computed here, from the
arm's own checkpoints, once per split.

`MMP_RECOVERABILITY.md` cannot stand in for it. That check loaded **every**
checkpoint in the dataset's directory without distinguishing which split each
was trained on, so its numbers mix the two halves of the contrast this test
needs. The pre-registration discloses exactly that.

## How a checkpoint is matched to its split

Not by filename -- the name is `{backbone}_{hash}.pt` and the hash is opaque.
The identity is recomputed from the pipeline's own definition
(`molsanity.models.train`: `hash_config` over model/train config, split kind,
`split_digest(split)`, seed, backbone and `MODEL_SELECTION_VERSION`), by
rebuilding the split with `dataio.make_split` under the same seed. A missing
checkpoint is an **error**, never a retrain: training here would produce a
model the audited cells never saw.

Usage::

    python scripts/mmp_shift_test.py --run /home/user/msruns/mmp_shift \\
        --landed results/artifacts/mmp_shift \\
        --json results/mmp_shift_test.json --md results/MMP_SHIFT_TEST.md
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import yaml
from rdkit import RDLogger
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from molsanity.attributors import build_attributor  # noqa: E402
from molsanity.models.backbones import build_backbone  # noqa: E402
from molsanity.models.train import MODEL_SELECTION_VERSION, split_digest  # noqa: E402
from molsanity.utils import hash_config  # noqa: E402
from scripts.mmp_recoverability import (  # noqa: E402
    CHANCE, DATASETS, FLOOR, pair_auroc, _random_rationale,
)

RDLogger.DisableLog("rdApp.*")

#: The pre-registered signal. One, fixed, no substitution on failure.
SIGNAL = "fidelity_ratio"

#: The pre-registered candidate.
CANDIDATE = "faith_drop_only"

#: The control split, whose key AUROC decides measurability. The shift half
#: never decides which arms test it.
CONTROL_SPLIT = "random"
SHIFT_SPLIT = "scaffold"

#: Validity gate: arms per endpoint that must be target-measurable.
MIN_MEASURABLE_PER_ENDPOINT = 12

#: Below this many completing arms no coefficient is quoted at all.
MIN_ARMS = 12

#: The alpha fixed in advance.
ALPHA = 0.05

#: Pairs per arm. The same budget the recoverability check used, so the two
#: measurements are comparable; recorded in the output either way.
MAX_PAIRS = 60


def load_key(path: Path, endpoint: str) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        K = json.load(fh)
    ep = K["endpoints"].get(endpoint)
    if not ep:
        raise KeyError(f"{endpoint!r} not in key; have {sorted(K['endpoints'])}")
    return ep["pair_key"]


def checkpoint_for(run: Path, dataset_name: str, backbone: str,
                   split_kind: str, seed: int, cfg: dict):
    """Return (path, model_cfg, sample) for one (split, seed) checkpoint.

    The path is derived, not searched: the same `hash_config` call the trainer
    makes, over the same inputs, including the digest of the partition this
    seed and split produce. If the file is absent the arm is reported as an
    error -- never retrained, because a model trained here is not the model the
    audited cells used.
    """
    from molsanity import data as dataio

    loaded = dataio.load_dataset(dataset_name)
    dataset = loaded.dataset
    task = loaded.spec.task
    n_out = 1 if task == "graph-regression" else int(
        loaded.spec.extras.get("num_classes", 2))
    labels = None
    if task == "graph-classification":
        labels = [int(dataset[i].y.view(-1)[0]) for i in range(len(dataset))]
    split = dataio.make_split(
        dataset, kind=split_kind,
        frac_train=cfg["split"]["frac_train"], frac_val=cfg["split"]["frac_val"],
        seed=seed, labels=labels)
    model_cfg = {**cfg["model"], "task": task, "out_channels": n_out}
    train_cfg = {**cfg["train"], "epochs": cfg.get("budget", {}).get("epochs", 100)}
    cfg_hash = hash_config(
        {"model": model_cfg, "train": train_cfg, "split": split.kind,
         "partition": split_digest(split), "seed": seed, "backbone": backbone,
         "model_selection": MODEL_SELECTION_VERSION})
    path = (run / "artifacts" / "checkpoints" / dataset_name
            / f"{backbone.lower()}_{cfg_hash}.pt")
    return path, model_cfg, dataset[0]


def load_model(path: Path, backbone: str, model_cfg: dict, sample):
    payload = torch.load(path, map_location="cpu", weights_only=False)
    cfg = dict(model_cfg)
    if payload.get("task"):
        cfg["task"] = payload["task"]
    model = build_backbone(backbone, sample, cfg)
    model.load_state_dict(payload["state_dict"])
    model.eval()
    return model, payload


def score_split(pairs: list[dict], model, attributor_name: str,
                max_pairs: int, seed: int = 0,
                task: str = "graph-regression", ig_steps: int = 50) -> dict:
    """Pair-level key AUROC for one checkpoint, with the same-size control.

    Identical in substance to `mmp_recoverability.run_arm`: the shared
    `pair_auroc` and `_random_rationale` are imported from it rather than
    copied, so the target cannot drift from the quantity the recoverability
    check measured and the pre-registration names.

    ``task`` must be passed. ``build_attributor`` defaults to
    ``graph-classification``, whose explainer mode is multiclass; against a
    one-output regression head GNNExplainer's objective degenerates and the
    node mask is identically zero. Omitting it is what made the recoverability
    check report 18 of 18 undefined GNNExplainer arms.
    """
    from torch_geometric.utils import from_smiles

    attributor = build_attributor(attributor_name, model, task=task,
                                  ig_steps=ig_steps)
    rng = np.random.default_rng(seed)
    scores: list[float] = []
    control: list[float] = []
    n_undefined = 0
    cache: dict[str, object] = {}
    for entry in pairs[:max_pairs]:
        for side in ("i", "j"):
            smi = entry[f"smiles_{side}"]
            rationale = entry[f"rationale_{side}"]
            if smi not in cache:
                g = from_smiles(smi)
                if g.x is None or g.num_nodes == 0 or g.edge_index.numel() == 0:
                    cache[smi] = None
                else:
                    g.batch = torch.zeros(g.num_nodes, dtype=torch.long)
                    try:
                        cache[smi] = attributor.attribute(g).node_attr
                    except Exception:  # noqa: BLE001
                        cache[smi] = None
            attr = cache[smi]
            if attr is None:
                n_undefined += 1
                continue
            a = np.asarray(attr)
            auc = pair_auroc(a, rationale, len(a))
            if auc is None:
                n_undefined += 1
                continue
            scores.append(auc)
            cauc = pair_auroc(
                a, _random_rationale(len(a), len(rationale), rng), len(a))
            if cauc is not None:
                control.append(cauc)
    return {"scores": scores, "control": control, "n_undefined": n_undefined}


def landed_fidelity(landed: Path, dataset_name: str, backbone: str,
                    attributor: str, split_kind: str) -> dict:
    """Cell-mean `fidelity_ratio` for one cell, pooled over the arm's seeds."""
    cell = landed / f"{dataset_name}__{backbone}__{attributor}__{split_kind}"
    vals, seeds = [], []
    if cell.is_dir():
        for sd in sorted(cell.glob("seed-*")):
            agg = sd / "aggregate.json"
            if not agg.is_file():
                continue
            A = json.loads(agg.read_text(encoding="utf-8"))
            # An aggregate entry is a summary dict, not a scalar: the cell-mean
            # is its "mean" field. Reading the dict as a number is the bug this
            # comment exists to stop being reintroduced.
            entry = A.get(SIGNAL)
            v = entry.get("mean") if isinstance(entry, dict) else entry
            if v is not None and np.isfinite(v):
                vals.append(float(v))
                seeds.append(sd.name)
    return {"mean": st.mean(vals) if vals else None, "n_seeds": len(vals),
            "seeds": seeds}


def build_arms(run: Path, landed: Path, key: Path, cfg: dict,
               max_pairs: int, log=print) -> list[dict]:
    """One row per (endpoint, backbone, attributor), both splits scored."""
    endpoint_of = {v: k for k, v in DATASETS.items()}
    datasets = sorted({c["dataset"] for c in cfg["cells"]})
    backbones = sorted({c["backbone"] for c in cfg["cells"]})
    attributors = sorted({c["attributor"] for c in cfg["cells"]})

    keys = {}
    for ds in datasets:
        ep = endpoint_of.get(ds)
        if ep is None:
            raise KeyError(f"no endpoint known for dataset {ds!r}")
        keys[ds] = (ep, load_key(key, ep))

    arms: list[dict] = []
    seeds = cfg.get("seeds", [cfg.get("seed", 0)])
    ig_steps = cfg.get("budget", {}).get("ig_steps", 25)
    for ds in datasets:
        endpoint, pairs = keys[ds]
        for backbone in backbones:
            # Per (split, seed): resolve and load once, reuse for every
            # attributor. Scoring is per attributor; the model is not.
            models: dict[tuple[str, int], object] = {}
            errors: dict[tuple[str, int], str] = {}
            for split_kind in (CONTROL_SPLIT, SHIFT_SPLIT):
                for seed in seeds:
                    try:
                        path, model_cfg, sample = checkpoint_for(
                            run, ds, backbone, split_kind, seed, cfg)
                        if not path.is_file():
                            errors[(split_kind, seed)] = f"absent: {path.name}"
                            continue
                        mdl, payload = load_model(
                            path, backbone, model_cfg, sample)
                        models[(split_kind, seed)] = (
                            mdl, payload.get("task", "graph-regression"))
                    except Exception as exc:  # noqa: BLE001
                        errors[(split_kind, seed)] = f"{type(exc).__name__}: {exc}"
            for attributor in attributors:
                row = {"endpoint": endpoint, "dataset": ds,
                       "backbone": backbone, "attributor": attributor,
                       "errors": sorted(f"{k[0]}/seed-{k[1]}: {v}"
                                        for k, v in errors.items())}
                for split_kind in (CONTROL_SPLIT, SHIFT_SPLIT):
                    pooled, ctrl, undef = [], [], 0
                    for seed in seeds:
                        got = models.get((split_kind, seed))
                        if got is None:
                            continue
                        model, task = got
                        try:
                            r = score_split(pairs, model, attributor,
                                            max_pairs, seed=seed, task=task,
                                            ig_steps=ig_steps)
                        except Exception as exc:  # noqa: BLE001
                            row.setdefault("score_errors", []).append(
                                f"{split_kind}/seed-{seed}: "
                                f"{type(exc).__name__}: {exc}")
                            continue
                        pooled += r["scores"]
                        ctrl += r["control"]
                        undef += r["n_undefined"]
                    row[f"auroc_{split_kind}"] = (
                        st.mean(pooled) if pooled else None)
                    row[f"n_{split_kind}"] = len(pooled)
                    row[f"n_undefined_{split_kind}"] = undef
                    row[f"control_{split_kind}"] = (
                        st.mean(ctrl) if ctrl else None)
                    fid = landed_fidelity(landed, ds, backbone, attributor,
                                          split_kind)
                    row[f"fidelity_{split_kind}"] = fid["mean"]
                    row[f"n_seeds_{split_kind}"] = fid["n_seeds"]
                a_c, a_s = row["auroc_random"], row["auroc_scaffold"]
                f_c, f_s = row["fidelity_random"], row["fidelity_scaffold"]
                # Absolute drops, control minus shift, exactly as registered.
                row["target_drop"] = (None if a_c is None or a_s is None
                                      else a_c - a_s)
                row[CANDIDATE] = (None if f_c is None or f_s is None
                                  else f_c - f_s)
                row["control_lift_random"] = (
                    None if a_c is None or row["control_random"] is None
                    else a_c - row["control_random"])
                # Measurability is read off the CONTROL split alone.
                row["target_measurable"] = (
                    None if a_c is None else a_c >= FLOOR)
                row["usable"] = (row["target_drop"] is not None
                                 and row[CANDIDATE] is not None)
                arms.append(row)
                log(f"{endpoint:10s} {backbone:12s} {attributor:20s} "
                    + (f"AUROC {a_c:.3f}->{a_s:.3f} "
                       f"drop {row['target_drop']:+.3f} "
                       if a_c is not None and a_s is not None
                       else "AUROC --           ")
                    + (f"faith {row[CANDIDATE]:+.4f}"
                       if row[CANDIDATE] is not None else "faith --"))
    return arms


def _gate(arms: list[dict]) -> dict:
    """The validity gate, per endpoint, exactly as pre-registered."""
    per_ep: dict[str, dict] = {}
    for ep in sorted({a["endpoint"] for a in arms}):
        rows = [a for a in arms if a["endpoint"] == ep]
        measurable = [a for a in rows if a.get("target_measurable")]
        lifts = [a["control_lift_random"] for a in rows
                 if a.get("control_lift_random") is not None]
        both = [a for a in rows
                if a.get("auroc_random") is not None
                and a.get("auroc_scaffold") is not None]
        per_ep[ep] = {
            "n_arms": len(rows),
            "n_target_measurable": len(measurable),
            "median_control_lift_random": st.median(lifts) if lifts else None,
            "n_both_splits": len(both),
            "passes_measurable": len(measurable) >= MIN_MEASURABLE_PER_ENDPOINT,
            "passes_control_lift": bool(lifts) and st.median(lifts) > 0,
            "passes_both_splits": len(both) == len(rows),
        }
        per_ep[ep]["passes"] = all(
            per_ep[ep][k] for k in
            ("passes_measurable", "passes_control_lift", "passes_both_splits"))
    return {"per_endpoint": per_ep,
            "passes": bool(per_ep) and all(v["passes"] for v in per_ep.values())}


def analyse(arms: list[dict], meta: dict) -> dict:
    usable = [a for a in arms if a["usable"]]
    gate = _gate(arms)
    out: dict = {
        **meta,
        "preregistration": "results/PREREGISTRATION_mmp_shift.md",
        "signal": SIGNAL, "candidate": CANDIDATE,
        "target": "absolute drop in pair-level matched-pair key AUROC",
        "control_split": CONTROL_SPLIT, "shift_split": SHIFT_SPLIT,
        "alpha": ALPHA, "floor": FLOOR, "chance": CHANCE,
        "min_arms": MIN_ARMS,
        "min_measurable_per_endpoint": MIN_MEASURABLE_PER_ENDPOINT,
        "n_arms_total": len(arms),
        "n_arms_usable": len(usable),
        "validity_gate": gate,
        "arms": arms,
    }
    if len(usable) < MIN_ARMS:
        out["outcome"] = "underpowered_not_tested"
        out["validity"] = "too_few_arms"
        return out
    x = [a[CANDIDATE] for a in usable]
    y = [a["target_drop"] for a in usable]
    rho, p_two = stats.spearmanr(x, y)
    rho = float(rho)
    # One-tailed in the positive direction, as registered.
    p_one = p_two / 2 if rho > 0 else 1 - p_two / 2
    out.update({"rho": rho, "p_two_tailed": float(p_two),
                "p_one_tailed": float(p_one), "n": len(usable),
                "rank_variance_explained": rho ** 2})
    if not gate["passes"]:
        out["outcome"] = "void"
        out["validity"] = "void_validity_gate_failed"
    elif p_one < ALPHA and rho > 0:
        out["outcome"] = "confirmed"
        out["validity"] = "gate_passed"
    else:
        out["outcome"] = "not_confirmed"
        out["validity"] = "gate_passed"
    return out


def _verdict(A: dict) -> str:
    """Every sentence below branches on a value in A. None is written by hand."""
    o = A["outcome"]
    if o == "underpowered_not_tested":
        return (f"**UNDERPOWERED, NOT TESTED.** {A['n_arms_usable']} arms "
                f"completed, below the {MIN_ARMS} the pre-registration fixed "
                f"as the floor below which no coefficient is quoted. None is "
                f"quoted.")
    rho, p, n = A["rho"], A["p_one_tailed"], A["n"]
    if o == "void":
        failed = [ep for ep, v in A["validity_gate"]["per_endpoint"].items()
                  if not v["passes"]]
        return (f"**VOID.** The validity gate failed on {', '.join(failed)}. "
                f"The pre-registration fixes that a failed gate makes the run "
                f"void rather than null: the target was not measurable on the "
                f"control split, so the coefficient computed on it "
                f"(rho = {rho:+.3f}, one-tailed p = {p:.4g}, n = {n}) is "
                f"uninformative in both directions and is reported only so "
                f"that it is not computed again later and reported as new.")
    if o == "confirmed":
        return (f"**CONFIRMED.** rho = {rho:+.3f}, one-tailed p = {p:.4g}, "
                f"n = {n} arms. The pre-registered signal predicts lost "
                f"localisation of a measurement-derived key on real molecules, "
                f"accounting for {100 * A['rank_variance_explained']:.1f}% of "
                f"rank variance. The scope is these "
                f"{len(A['validity_gate']['per_endpoint'])} endpoints; the "
                f"document claims no generalisation beyond them.")
    return (f"**NOT CONFIRMED.** rho = {rho:+.3f}, one-tailed p = {p:.4g}, "
            f"n = {n} arms, against a pre-registered threshold of "
            f"p < {ALPHA}. The pre-registration states in advance that this "
            f"test has power 0.46 against the effect it looks for, so a null "
            f"is more likely a miss than an absence. It is reported as a "
            f"failure to replicate on real molecules. It is not evidence that "
            f"the effect is absent, and it does not withdraw the synthetic "
            f"confirmation.")


def report(A: dict) -> str:
    L = ["# Pre-registered test 3: the matched-pair key under scaffold shift",
         "",
         f"Executes `{A['preregistration']}`. Signal `{A['signal']}`, candidate "
         f"`{A['candidate']}`, target the absolute drop in pair-level key "
         f"AUROC, one-tailed Spearman in the positive direction, "
         f"p < {A['alpha']}.",
         "", "## Outcome", "", _verdict(A), "", "## Validity gate", "",
         f"| endpoint | arms | target-measurable (>= {A['floor']}, control "
         f"split) | median control lift | both splits | passes |",
         "| --- | --- | --- | --- | --- | --- |"]
    for ep, v in A["validity_gate"]["per_endpoint"].items():
        lift = v["median_control_lift_random"]
        L.append(f"| {ep} | {v['n_arms']} | {v['n_target_measurable']} "
                 f"/ {A['min_measurable_per_endpoint']} required | "
                 + (f"{lift:+.3f}" if lift is not None else "--")
                 + f" | {v['n_both_splits']}/{v['n_arms']} | "
                 + ("yes" if v["passes"] else "**no**") + " |")
    L += ["", "## Arms", "",
          "| endpoint | backbone | attributor | AUROC control | AUROC shift | "
          "target drop | faith drop | measurable |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for a in A["arms"]:
        def f(v, spec="{:.3f}"):
            return "--" if v is None else spec.format(v)
        L.append(f"| {a['endpoint']} | {a['backbone']} | {a['attributor']} | "
                 f"{f(a['auroc_random'])} | {f(a['auroc_scaffold'])} | "
                 f"{f(a['target_drop'], '{:+.3f}')} | "
                 f"{f(a[CANDIDATE], '{:+.4f}')} | "
                 + ("yes" if a["target_measurable"] else "no") + " |")
    L += ["", "## What this is not", "",
          "The key labels the atoms that *caused one measured difference*, not "
          "the atoms that matter to the property in general: a matched pair's "
          "unchanged core may be essential and merely constant."]
    # Each exclusion sentence is written only when that thing is actually
    # absent from these arms. Asserting an exclusion that did not happen is
    # how `crippen_posthoc.report` came to print true tables under false
    # sentences; the condition is a branch on the data, not an assumption.
    present_eps = {a["endpoint"] for a in A["arms"]}
    present_attr = {a["attributor"] for a in A["arms"]}
    if "MLM CLint" not in present_eps:
        L.append(
            "MLM CLint is absent because `results/MMP_RECOVERABILITY.md` "
            "measured its median control lift at -0.050 and the "
            "pre-registration excluded it in advance; it is a measured "
            "exclusion, not a silent drop.")
    else:
        lift = A["validity_gate"]["per_endpoint"].get(
            "MLM CLint", {}).get("median_control_lift_random")
        L.append(
            "MLM CLint is **present in these arms**, which the "
            "pre-registration excluded from the test proper; its median "
            "control lift here is "
            + (f"{lift:+.3f}" if lift is not None else "undefined")
            + ". This report is therefore not the registered test.")
    if "GNNExplainer" not in present_attr:
        L.append(
            "GNNExplainer is absent because its node mask is identically zero "
            "on these regression checkpoints, so it ranks nothing.")
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--landed", type=Path,
                    default=Path("results/artifacts/mmp_shift"))
    ap.add_argument("--key", type=Path,
                    default=Path("results/mmp_key.json.gz"))
    ap.add_argument("--config", type=Path, default=None,
                    help="defaults to <run>/<run name>.yaml")
    ap.add_argument("--max-pairs", type=int, default=MAX_PAIRS)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--md", type=Path, default=None)
    args = ap.parse_args(argv)

    run = args.run.resolve()
    landed = args.landed.resolve()
    key = args.key.resolve()
    out_json = args.json.resolve() if args.json else None
    out_md = args.md.resolve() if args.md else None
    cfg_path = (args.config or (run / f"{run.name}.yaml")).resolve()
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))

    # Dataset loading resolves `data/` against the working directory, so the
    # scoring must happen where the run happened -- same symlink, same files,
    # same checksums.
    os.chdir(run)
    arms = build_arms(run, landed, key, cfg, args.max_pairs)
    A = analyse(arms, {"run": str(run), "landed": str(landed),
                       "key": str(key), "config": str(cfg_path),
                       "max_pairs_per_arm": args.max_pairs,
                       "seeds": cfg.get("seeds", [cfg.get("seed", 0)])})
    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(A, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md = report(A)
    if out_md:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(md + "\n", encoding="utf-8")
    print()
    print(_verdict(A))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
