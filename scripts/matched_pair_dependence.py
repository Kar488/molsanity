#!/usr/bin/env python
"""Uncertainty on the matched-backbone gap, at three units of resampling.

The matched comparison reports a median absolute difference in localisation
AUROC between two backbones of similar predictive quality. The interval around
that median depends entirely on what is treated as independent, and the
manuscript has used two answers so far.

Resampling comparisons treats six attributors sharing one pair of checkpoints as
six independent observations. That is plainly too narrow.

Resampling model pairs fixes that, and is what the manuscript reported. It is
still not right, because a single trained model appears in several pairs: with
five backbones there are ten ordered pairs per (dataset, split, seed) cohort and
each model sits in four of them. Resampling pairs treats those as independent
when they share a checkpoint, and a checkpoint that happens to attribute oddly
moves every pair it belongs to.

The unit that is actually exchangeable here is the trained model, identified by
(dataset, split, seed, backbone). This script computes all three so the
difference is visible rather than asserted, using a cluster bootstrap over
models: resample models with replacement, keep the comparisons whose both
endpoints survive, recompute the median.

Writes results/matched_dependence.json. Run from the repository root.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MATCHED_DEPENDENCE_VERSION = 1

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def _model(pair, side: str) -> tuple:
    return (pair["dataset"], pair["split"], pair["seed"],
            pair[f"backbone_{side}"])


def _median(xs):
    import numpy as _np
    return float(_np.median(xs)) if len(xs) else float("nan")


def _ci(samples, lo=2.5, hi=97.5):
    import numpy as _np
    arr = _np.asarray([s for s in samples if s == s], dtype=float)
    if arr.size == 0:
        return None, None
    return (float(_np.percentile(arr, lo)), float(_np.percentile(arr, hi)))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--artifact", default="results/backbone_matched_v2.json")
    ap.add_argument("--stratum",
                default="matched_on_accuracy_and_calibration",
                    help="which matched stratum the pairs belong to; the "
                         "pairs list in the artifact is that stratum")
    ap.add_argument("--n-boot", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="results/matched_dependence.json")
    args = ap.parse_args()

    import numpy as np

    blob = json.loads((REPO / args.artifact).read_text())
    pairs = [p for p in blob["pairs"]
             if p.get("abs_gt_gap") is not None
             and p["abs_gt_gap"] == p["abs_gt_gap"]]

    # The artifact's pairs list is the same-prediction stratum. The stratum the
    # manuscript headlines is the one matched on accuracy and calibration, so
    # it is reconstructed here from the tolerances the artifact records. The
    # reconstruction is checked against the stratum summary below rather than
    # trusted, because a silent mismatch would put an interval from one
    # population next to a median from another.
    if args.stratum == "matched_on_accuracy_and_calibration":
        at, et = blob["acc_tol"], blob["ece_tol"]
        pairs = [p for p in pairs
                 if p["abs_acc_gap"] <= at and p["abs_ece_gap"] <= et]
        want = blob[args.stratum]["median_abs_gt_gap"]
        got = _median([p["abs_gt_gap"] for p in pairs])
        assert abs(got - want) < 1e-9, (
            f"reconstructed stratum median {got} does not match the "
            f"artifact's {want}; the filter is wrong")
    if not pairs:
        print("no usable pairs", file=sys.stderr)
        return 1

    gaps = np.asarray([p["abs_gt_gap"] for p in pairs], dtype=float)
    point = _median(gaps)

    models = sorted({_model(p, "a") for p in pairs}
                    | {_model(p, "b") for p in pairs})
    model_pairs = sorted({(p["dataset"], p["split"], p["seed"],
                           p["backbone_a"], p["backbone_b"]) for p in pairs})

    # How much sharing there is, which is the whole reason this matters.
    appearances: dict[tuple, int] = {}
    for p in pairs:
        for side in ("a", "b"):
            m = _model(p, side)
            appearances[m] = appearances.get(m, 0) + 1
    counts = sorted(appearances.values())
    median_appearances = counts[len(counts) // 2] if counts else 0

    rng = np.random.default_rng(args.seed)

    # 1. Resampling comparisons: the narrow, wrong answer.
    boot_comp = [_median(rng.choice(gaps, gaps.size, replace=True))
                 for _ in range(args.n_boot)]

    # 2. Resampling model pairs: what the manuscript reported.
    by_mp: dict[tuple, list[float]] = {}
    for p in pairs:
        key = (p["dataset"], p["split"], p["seed"],
               p["backbone_a"], p["backbone_b"])
        by_mp.setdefault(key, []).append(float(p["abs_gt_gap"]))
    mp_keys = list(by_mp)
    boot_mp = []
    for _ in range(args.n_boot):
        pick = rng.integers(0, len(mp_keys), len(mp_keys))
        vals = [v for i in pick for v in by_mp[mp_keys[i]]]
        boot_mp.append(_median(vals))

    # 3. Cluster bootstrap over models: resample trained models, keep the
    #    comparisons whose both endpoints survive. A model drawn twice
    #    contributes its comparisons twice, which is what gives the cluster
    #    its weight.
    idx_by_model: dict[tuple, int] = {m: i for i, m in enumerate(models)}
    pair_ends = [(idx_by_model[_model(p, "a")], idx_by_model[_model(p, "b")],
                  float(p["abs_gt_gap"])) for p in pairs]
    boot_model, empty = [], 0
    for _ in range(args.n_boot):
        pick = rng.integers(0, len(models), len(models))
        mult = np.bincount(pick, minlength=len(models))
        vals = []
        for ia, ib, g in pair_ends:
            w = int(mult[ia]) * int(mult[ib])
            if w:
                vals.extend([g] * w)
        if vals:
            boot_model.append(_median(vals))
        else:
            empty += 1

    rows = [
        ("comparisons", len(pairs), boot_comp,
         "six attributors sharing one pair of checkpoints counted as six "
         "independent observations"),
        ("model pairs", len(model_pairs), boot_mp,
         "a pair of checkpoints counted once, but a model counted in every "
         "pair it belongs to"),
        ("models", len(models), boot_model,
         "the trained model resampled as the cluster, so a model's "
         "comparisons move together"),
    ]

    out = {
        "version": MATCHED_DEPENDENCE_VERSION,
        "artifact": args.artifact,
        "stratum": args.stratum,
        "n_boot": args.n_boot,
        "seed": args.seed,
        "median_abs_gt_gap": point,
        "n_comparisons": len(pairs),
        "n_model_pairs": len(model_pairs),
        "n_models": len(models),
        "median_comparisons_per_model": median_appearances,
        "max_comparisons_per_model": max(counts) if counts else 0,
        "n_empty_model_resamples": empty,
        "units": [],
        "_why": ("The same median under three resampling units. The unit "
                 "decides the width, and the trained model is the one that "
                 "actually repeats across comparisons: a model appears in "
                 "several pairs and under several attributors, so neither "
                 "comparisons nor model pairs are exchangeable."),
    }
    print(f"median |gap| = {point:.4f} over {len(pairs)} comparisons, "
          f"{len(model_pairs)} model pairs, {len(models)} models")
    print(f"each model appears in {median_appearances} comparisons at the "
          f"median, up to {max(counts) if counts else 0}")
    for name, n, boots, note in rows:
        lo, hi = _ci(boots)
        width = (hi - lo) if (lo is not None and hi is not None) else None
        out["units"].append({"unit": name, "n_units": n,
                             "ci_lo": lo, "ci_hi": hi, "width": width,
                             "note": note})
        print(f"  resampling {name:14s} n={n:4d}  "
              f"95% CI [{lo:.4f}, {hi:.4f}]  width {width:.4f}")

    dest = REPO / args.out
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"-> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
