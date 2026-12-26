"""Backbone comparison at checkpoint level, on shared same-prediction molecules (R1.6).

The first attempt correlated five per-backbone averages and claimed accuracy
explains localisation. The second matched cells on accuracy and claimed the
backbone effect survives. Both were wrong, and in the second case for three
reasons found on independent check: every surviving pair used IntegratedGradients,
the matching was on means over three seeds rather than on checkpoints, and nothing
held the predicted class fixed, so "the same molecules" did not mean the same
prediction was being explained.

All three are fixable from committed records, with no retraining.
``scripts/checkpoint_provenance.py`` recovered 930 seeded records under
``results/artifacts/`` --- five backbones, five datasets, both split rules, three
seeds --- each carrying **its own** accuracy in ``aggregate.json`` and
**per-molecule** rows in ``records.json`` with ``graph_id``, ``pred``, ``label``
and that molecule's ``gt_auroc``.

So this script:

* matches on **per-checkpoint** accuracy, never on a mean across seeds;
* pairs backbones within a fixed (dataset, split, seed, attributor), so the seed
  --- and therefore the trained checkpoint --- is identical on both sides;
* joins the two sides **per molecule on graph_id** and keeps only molecules where
  both models predict the same class, so the comparison is of explanations of the
  same prediction, and reports how many molecules that drops;
* reports the **attributor composition** of the surviving pairs, which the
  previous version did not, so a panel that collapses to one method is visible
  rather than implied.

The accuracy tolerance is 0.02 and is fixed before the numbers are computed; a
looser 0.05 is reported as a sensitivity check. No p-value is attached: pairs
drawn from the same datasets and seeds are not independent, and the point of this
script is to stop overstating.

Usage::

    python scripts/backbone_matched_v2.py --json results/backbone_matched_v2.json
"""

from __future__ import annotations

import argparse
import json
import math
import statistics as st
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

BACKBONE_MATCHED_V2_VERSION = 1

REPO = Path(__file__).resolve().parents[1]
ROOTS = ("selection", "selection_backbones")
ACC_TOL = 0.02
LOOSE_TOL = 0.05


def _ece(records: list[dict], n_bins: int = 10) -> float | None:
    """Expected calibration error for one checkpoint, from its own molecules.

    ``aggregate.json``'s ``calibration_linkage`` is not a calibration metric --- it
    correlates confidence against reliability metrics --- so matching on it would
    not be matching on calibration. The per-molecule rows do carry ``confidence``
    and ``correct``, which is what ECE is defined on, so it is computed here
    rather than borrowed from a field that sounds like it.
    """
    pts = [(r["confidence"], bool(r["correct"])) for r in records
           if r.get("confidence") is not None and r.get("correct") is not None
           and math.isfinite(r["confidence"])]
    if not pts:
        return None
    total = len(pts)
    ece = 0.0
    for b in range(n_bins):
        lo, hi = b / n_bins, (b + 1) / n_bins
        # Upper-inclusive on the last bin so confidence 1.0 is not discarded.
        chunk = [(c, ok) for c, ok in pts
                 if (lo < c <= hi) or (b == 0 and c <= hi)]
        if not chunk:
            continue
        conf = sum(c for c, _ in chunk) / len(chunk)
        acc = sum(1 for _, ok in chunk if ok) / len(chunk)
        ece += (len(chunk) / total) * abs(conf - acc)
    return ece


def load_cells() -> dict[tuple, dict]:
    """(dataset, backbone, attributor, split, seed) -> accuracy + per-molecule rows."""
    out: dict[tuple, dict] = {}
    for root_name in ROOTS:
        root = REPO / "results" / "artifacts" / root_name
        if not root.exists():
            continue
        for cell in sorted(root.iterdir()):
            if not cell.is_dir():
                continue
            parts = cell.name.split("__")
            if len(parts) != 4:
                continue
            dataset, backbone, attributor, split = parts
            for seed_dir in sorted(cell.glob("seed-*")):
                try:
                    seed = int(seed_dir.name.split("-")[1])
                except (IndexError, ValueError):
                    continue
                agg_p, rec_p = seed_dir / "aggregate.json", seed_dir / "records.json"
                if not (agg_p.exists() and rec_p.exists()):
                    continue
                try:
                    agg = json.loads(agg_p.read_text(encoding="utf-8"))
                    recs = json.loads(rec_p.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if agg.get("accuracy") is None:
                    continue
                by_graph = {r["graph_id"]: r for r in recs
                            if r.get("graph_id") is not None}
                out[(dataset, backbone, attributor, split, seed)] = {
                    "accuracy": agg["accuracy"],
                    "ece": _ece(recs),
                    "calibration_linkage": agg.get("calibration_linkage"),
                    "gt_auroc": agg.get("gt_auroc"),
                    "molecules": by_graph,
                }
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--tol", type=float, default=ACC_TOL)
    ap.add_argument("--loose-tol", type=float, default=LOOSE_TOL)
    ap.add_argument("--ece-tol", type=float, default=0.05,
                    help="also require per-checkpoint ECE to agree within this")
    args = ap.parse_args(argv)

    cells = load_cells()
    print(f"{len(cells)} cells with per-seed accuracy and per-molecule records",
          file=sys.stderr)

    # Sanity check the recovery: a model's accuracy must not depend on which
    # attributor was run against it. If it does, the join is wrong.
    acc_by_model: dict[tuple, set] = defaultdict(set)
    for (ds, bb, attr, sp, sd), v in cells.items():
        acc_by_model[(ds, bb, sp, sd)].add(round(v["accuracy"], 6))
    inconsistent = {k: sorted(v) for k, v in acc_by_model.items() if len(v) > 1}

    groups: dict[tuple, list] = defaultdict(list)
    for (ds, bb, attr, sp, sd) in cells:
        groups[(ds, sp, sd, attr)].append(bb)

    def build(tol: float, same_pred_only: bool, ece_tol: float | None = None):
        pairs = []
        for (ds, sp, sd, attr), bbs in groups.items():
            for a, b in combinations(sorted(bbs), 2):
                ca = cells[(ds, a, attr, sp, sd)]
                cb = cells[(ds, b, attr, sp, sd)]
                dacc = abs(ca["accuracy"] - cb["accuracy"])
                if dacc > tol:
                    continue
                dece = None
                if ca.get("ece") is not None and cb.get("ece") is not None:
                    dece = abs(ca["ece"] - cb["ece"])
                if ece_tol is not None:
                    if dece is None or dece > ece_tol:
                        continue
                shared = set(ca["molecules"]) & set(cb["molecules"])
                if not shared:
                    continue
                same_pred = [g for g in shared
                             if ca["molecules"][g].get("pred")
                             == cb["molecules"][g].get("pred")]
                use = same_pred if same_pred_only else sorted(shared)
                vals_a = [ca["molecules"][g].get("gt_auroc") for g in use]
                vals_b = [cb["molecules"][g].get("gt_auroc") for g in use]
                # None is not the only missing value here: a per-molecule
                # gt_auroc is NaN wherever that molecule's key has only one
                # class, and NaN propagates silently through a mean while
                # comparisons against it return False. Filtering only None
                # produced a nan median beside a plausible-looking percentage.
                keep = [(x, y) for x, y in zip(vals_a, vals_b)
                        if x is not None and y is not None
                        and math.isfinite(x) and math.isfinite(y)]
                if not keep:
                    continue
                ma = sum(x for x, _ in keep) / len(keep)
                mb = sum(y for _, y in keep) / len(keep)
                pairs.append({
                    "dataset": ds, "split": sp, "seed": sd, "attributor": attr,
                    "backbone_a": a, "backbone_b": b,
                    "acc_a": ca["accuracy"], "acc_b": cb["accuracy"],
                    "abs_acc_gap": dacc,
                    "ece_a": ca.get("ece"), "ece_b": cb.get("ece"),
                    "abs_ece_gap": dece,
                    "n_shared": len(shared), "n_same_pred": len(same_pred),
                    "n_scored": len(keep),
                    "frac_dropped_for_differing_prediction":
                        1 - len(same_pred) / len(shared) if shared else None,
                    "mean_gt_a": ma, "mean_gt_b": mb,
                    "abs_gt_gap": abs(ma - mb),
                })
        return pairs

    def summarise(pairs):
        if not pairs:
            return {"n_pairs": 0}
        gaps = [p["abs_gt_gap"] for p in pairs]
        drops = [p["frac_dropped_for_differing_prediction"] for p in pairs
                 if p["frac_dropped_for_differing_prediction"] is not None]
        return {
            "n_pairs": len(pairs),
            "attributors": dict(Counter(p["attributor"] for p in pairs)),
            "n_attributors": len({p["attributor"] for p in pairs}),
            "datasets": dict(Counter(p["dataset"] for p in pairs)),
            "median_abs_gt_gap": st.median(gaps),
            "mean_abs_gt_gap": sum(gaps) / len(gaps),
            "max_abs_gt_gap": max(gaps),
            "frac_gap_over_0_10": sum(1 for g in gaps if g > 0.10) / len(gaps),
            "median_abs_acc_gap": st.median(p["abs_acc_gap"] for p in pairs),
            "median_abs_ece_gap": (
                st.median([p["abs_ece_gap"] for p in pairs
                           if p.get("abs_ece_gap") is not None])
                if any(p.get("abs_ece_gap") is not None for p in pairs) else None),
            "median_frac_dropped_for_differing_prediction":
                st.median(drops) if drops else None,
        }

    matched = build(args.tol, same_pred_only=True)
    matched_cal = build(args.tol, same_pred_only=True, ece_tol=args.ece_tol)
    matched_all_mols = build(args.tol, same_pred_only=False)
    loose = build(args.loose_tol, same_pred_only=True)
    unmatched = build(1.0, same_pred_only=True)

    report = {
        "version": BACKBONE_MATCHED_V2_VERSION,
        "supersedes": "results/backbone_matched.json",
        "n_cells": len(cells),
        "acc_tol": args.tol, "loose_acc_tol": args.loose_tol,
        "accuracy_inconsistent_across_attributors": inconsistent,
        "matched_same_prediction": summarise(matched),
        "matched_on_accuracy_and_calibration": summarise(matched_cal),
        "ece_tol": args.ece_tol,
        "matched_all_shared_molecules": summarise(matched_all_mols),
        "matched_loose": summarise(loose),
        "unmatched": summarise(unmatched),
        "pairs": matched,
    }

    for label, blk in (("unmatched", report["unmatched"]),
                       ("matched (same pred)", report["matched_same_prediction"]),
                       ("matched acc+ECE",
                        report["matched_on_accuracy_and_calibration"]),
                       ("matched (all shared)",
                        report["matched_all_shared_molecules"]),
                       ("matched loose", report["matched_loose"])):
        if blk.get("n_pairs"):
            print(f"{label:<22}n={blk['n_pairs']:<5}attributors="
                  f"{blk['n_attributors']:<3}median |gap|="
                  f"{blk['median_abs_gt_gap']:.3f}  >0.10 in "
                  f"{blk['frac_gap_over_0_10']:.0%}  dropped for differing pred="
                  f"{blk['median_frac_dropped_for_differing_prediction']}",
                  file=sys.stderr)
        else:
            print(f"{label:<22}no pairs", file=sys.stderr)
    if inconsistent:
        print(f"WARNING: accuracy varies across attributors for "
              f"{len(inconsistent)} models -- the join is suspect",
              file=sys.stderr)

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
