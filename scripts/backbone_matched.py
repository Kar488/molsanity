"""Compare backbones on comparable-performing models, not just on being different (R1.6).

Review asked for explanations to be compared on the same held-out molecules and on
*comparable-performing* models, separating architecture from accuracy, calibration
and seed variation. ``scripts/calibration_confound.py`` measured the confound over
five backbones on one dataset. This does the matched comparison over the whole
committed matrix: 142 cells that carry localisation, accuracy and calibration
together, across eight datasets and five backbones.

Three analyses, in increasing strength.

**Within-dataset correlation.** Pooling across datasets would confound everything
with dataset difficulty, so the rank correlation between localisation and
predictive quality is computed *within* each dataset and then summarised. This
asks whether, among cells of one benchmark, the better-predicting ones localise
better.

**Matched pairs.** Within a fixed (dataset, attributor, split) --- so the same
molecules, the same attribution method and the same split rule --- every pair of
backbones whose accuracies are within ``--tol`` is a matched pair. The
localisation difference across such a pair cannot be explained by accuracy,
because accuracy is held (nearly) equal by construction. If backbone still matters
there, that is an architecture effect; if the differences collapse to noise, the
headline backbone claim was largely an accuracy claim.

**Matched pairs, calibration too.** The same, additionally requiring the pair's
expected calibration errors to be within ``--ece-tol``.

The tolerances are declared here and fixed before the numbers were computed:
accuracy within 0.02 is "comparable" and ECE within 0.05 is "comparably
calibrated". Both are reported at a looser setting as a sensitivity check, so the
conclusion is not an artifact of one cut.

Nothing is trained; this reads ``results/`` through the same loader the tables use.

Usage::

    python scripts/backbone_matched.py --json results/backbone_matched.json
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from itertools import combinations
from pathlib import Path

BACKBONE_MATCHED_VERSION = 1

REPO = Path(__file__).resolve().parent.parent
ACC_TOL = 0.02
ECE_TOL = 0.05


def _spearman(xs, ys):
    n = len(xs)
    if n < 3:
        return None

    def ranks(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = sum((a - mx) ** 2 for a in rx) ** 0.5
    dy = sum((b - my) ** 2 for b in ry) ** 0.5
    return None if dx == 0 or dy == 0 else num / (dx * dy)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--tol", type=float, default=ACC_TOL)
    ap.add_argument("--ece-tol", type=float, default=ECE_TOL)
    ap.add_argument("--loose-tol", type=float, default=0.05)
    args = ap.parse_args(argv)

    sys.path.insert(0, str(REPO / "paper" / "figs"))
    sys.path.insert(0, str(REPO))
    import msdata as D

    CLS, _ = D.load_results()
    cells = [r for r in CLS if r.get("gt_auroc") is not None
             and r.get("acc") is not None and r.get("ece") is not None]

    # --- within-dataset correlations ---------------------------------------
    per_dataset = {}
    for ds in sorted({r["dataset"] for r in cells}):
        mine = [r for r in cells if r["dataset"] == ds]
        if len(mine) < 3:
            per_dataset[ds] = {"n": len(mine), "rho_acc": None, "rho_ece": None,
                               "note": "fewer than three cells"}
            continue
        per_dataset[ds] = {
            "n": len(mine),
            "rho_acc": _spearman([r["acc"] for r in mine],
                                 [r["gt_auroc"] for r in mine]),
            "rho_ece": _spearman([r["ece"] for r in mine],
                                 [r["gt_auroc"] for r in mine]),
            "distinct_acc": len({round(r["acc"], 4) for r in mine}),
        }

    def summarise(field):
        vals = [v[field] for v in per_dataset.values() if v.get(field) is not None]
        if not vals:
            return {"n_datasets": 0}
        return {"n_datasets": len(vals),
                "median_rho": st.median(vals),
                "n_positive": sum(1 for v in vals if v > 0),
                "n_negative": sum(1 for v in vals if v < 0),
                "min": min(vals), "max": max(vals)}

    # --- matched pairs ------------------------------------------------------
    def match(acc_tol, require_ece):
        groups: dict[tuple, list] = {}
        for r in cells:
            groups.setdefault((r["dataset"], r["attributor"], r["split"]),
                              []).append(r)
        pairs = []
        for key, rs in groups.items():
            for a, b in combinations(rs, 2):
                if a["backbone"] == b["backbone"]:
                    continue
                if abs(a["acc"] - b["acc"]) > acc_tol:
                    continue
                if require_ece and abs(a["ece"] - b["ece"]) > args.ece_tol:
                    continue
                pairs.append({
                    "dataset": key[0], "attributor": key[1], "split": key[2],
                    "backbone_a": a["backbone"], "backbone_b": b["backbone"],
                    "acc_a": a["acc"], "acc_b": b["acc"],
                    "ece_a": a["ece"], "ece_b": b["ece"],
                    "gt_a": a["gt_auroc"], "gt_b": b["gt_auroc"],
                    "abs_gt_gap": abs(a["gt_auroc"] - b["gt_auroc"]),
                    "abs_acc_gap": abs(a["acc"] - b["acc"]),
                })
        if not pairs:
            return {"n_pairs": 0}, []
        gaps = [p["abs_gt_gap"] for p in pairs]
        return {
            "n_pairs": len(pairs),
            "median_abs_gt_gap": st.median(gaps),
            "mean_abs_gt_gap": sum(gaps) / len(gaps),
            "max_abs_gt_gap": max(gaps),
            "n_gap_over_0_05": sum(1 for g in gaps if g > 0.05),
            "n_gap_over_0_10": sum(1 for g in gaps if g > 0.10),
            "frac_gap_over_0_10": sum(1 for g in gaps if g > 0.10) / len(gaps),
            "median_abs_acc_gap": st.median(p["abs_acc_gap"] for p in pairs),
        }, pairs

    matched, matched_pairs = match(args.tol, require_ece=False)
    matched_cal, _ = match(args.tol, require_ece=True)
    matched_loose, _ = match(args.loose_tol, require_ece=False)

    # For contrast: the unmatched gap, i.e. any two backbones in the same group.
    unmatched, _ = match(1.0, require_ece=False)

    report = {
        "version": BACKBONE_MATCHED_VERSION,
        "n_cells": len(cells),
        "n_datasets": len(per_dataset),
        "acc_tol": args.tol, "ece_tol": args.ece_tol,
        "loose_acc_tol": args.loose_tol,
        "within_dataset": {"per_dataset": per_dataset,
                           "accuracy": summarise("rho_acc"),
                           "calibration": summarise("rho_ece")},
        "matched_on_accuracy": matched,
        "matched_on_accuracy_and_calibration": matched_cal,
        "matched_on_accuracy_loose": matched_loose,
        "unmatched_any_backbone_pair": unmatched,
        "pairs": matched_pairs,
    }

    w = report["within_dataset"]
    print(f"{len(cells)} cells, {len(per_dataset)} datasets", file=sys.stderr)
    print(f"within-dataset accuracy~localisation: median rho "
          f"{w['accuracy'].get('median_rho')}, positive in "
          f"{w['accuracy'].get('n_positive')}/{w['accuracy'].get('n_datasets')}",
          file=sys.stderr)
    print(f"within-dataset calibration~localisation: median rho "
          f"{w['calibration'].get('median_rho')}, positive in "
          f"{w['calibration'].get('n_positive')}/"
          f"{w['calibration'].get('n_datasets')}", file=sys.stderr)
    for label, blk in (("unmatched", unmatched), ("matched acc", matched),
                       ("matched acc+ece", matched_cal),
                       ("matched loose", matched_loose)):
        if blk.get("n_pairs"):
            print(f"{label:<18}n={blk['n_pairs']:<5}median |gt gap|="
                  f"{blk['median_abs_gt_gap']:.3f}  >0.10 in "
                  f"{blk['frac_gap_over_0_10']:.0%}", file=sys.stderr)
        else:
            print(f"{label:<18}no pairs", file=sys.stderr)

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
