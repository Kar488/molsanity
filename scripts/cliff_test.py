"""Compute Pre-registration 6's result.

Written before the sweep finishes, so it cannot be shaped by the answer.
Implements `results/PREREGISTRATION_cliff.md` as amended; decides nothing.

Reports three things, in the order the pre-registration fixes them:

1. **Primary.** One-tailed Spearman between the drop in `fidelity_ratio` and
   the drop in `gt_auroc`, random-trained to scaffold-trained, over arms.
2. **Secondary, pre-declared.** The *level* of `gt_auroc` with a 95% interval.
   Pre-registration 5 needed this number and only computed it post hoc;
   declaring it in advance means it cannot be presented as a discovery.
3. **Ordering accuracy per arm**, which Amendment 1 makes a primary diagnostic.
   The selection rule only enriches the retained set in proportion to how far
   the model's ordering sits above chance. An arm at chance carries no evidence
   about attribution faithfulness, and is counted and reported as such rather
   than pooled in silently.

Plus declared failure mode 1: the gap distribution of retained pairs against
the full set, so a reader can judge whether conditioning selected an easier
subset.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

_spec = importlib.util.spec_from_file_location(
    "preregistered_test", os.path.join(HERE, "preregistered_test.py"))
_pr = importlib.util.module_from_spec(_spec)
sys.modules["preregistered_test"] = _pr
_spec.loader.exec_module(_pr)

SIGNAL = "fidelity_ratio"
TARGET_METRIC = "gt_auroc"
ALPHA = _pr.ALPHA
PREDICTED_RHO = _pr.PREDICTED_RHO
MIN_ARMS = 12
CHANCE = 0.5
# Amendment 1: an arm whose ordering accuracy is not clearly above chance
# provides no enrichment. 0.55 is a declared floor for "clearly above", chosen
# as a round margin over chance before any arm's accuracy was known.
ORDERING_FLOOR = 0.55


def _mean(agg, metric):
    m = agg.get(metric)
    if isinstance(m, dict):
        v = m.get("mean")
        if v is not None and v == v:
            return float(v)
    return None


def load_cells(run_dir):
    cells = {}
    for f in sorted(glob.glob(os.path.join(run_dir, "*.json"))):
        b = os.path.basename(f)
        if "config" in b or "eval_set" in b:
            continue
        with open(f) as fh:
            d = json.load(fh)
        arm = (d["target"], d["backbone"], d["attributor"])
        cells.setdefault(arm, {})[d["split"]] = d
    return cells


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--markdown")
    args = ap.parse_args(argv)

    cells = load_cells(args.run_dir)
    xs, ys = [], []
    missing_split = undefined = 0
    levels, acc, gaps_all, gaps_kept, below_floor = [], [], [], [], 0

    for _arm, bysplit in sorted(cells.items()):
        if "random" not in bysplit or "scaffold" not in bysplit:
            missing_split += 1
            continue
        r, s = bysplit["random"], bysplit["scaffold"]
        # Diagnostics are collected from every arm with both splits, including
        # arms excluded from the primary test, so the denominators differ and
        # both are reported.
        for d in (r, s):
            sel = d.get("selection") or {}
            tot, kept = sel.get("pairs_total"), sel.get("pairs_retained")
            if tot:
                acc.append(kept / tot)
            if sel.get("median_gap_all") is not None:
                gaps_all.append(sel["median_gap_all"])
            if sel.get("median_gap_retained") is not None:
                gaps_kept.append(sel["median_gap_retained"])
            lv = _mean(d.get("aggregate", {}), TARGET_METRIC)
            if lv is not None:
                levels.append(lv)

        rs, ss = (_mean(r.get("aggregate", {}), SIGNAL),
                  _mean(s.get("aggregate", {}), SIGNAL))
        rt, stt = (_mean(r.get("aggregate", {}), TARGET_METRIC),
                   _mean(s.get("aggregate", {}), TARGET_METRIC))
        if None in (rs, ss, rt, stt):
            undefined += 1
            continue
        a_r = (r.get("selection") or {}).get("pairs_retained")
        t_r = (r.get("selection") or {}).get("pairs_total")
        if t_r and (a_r / t_r) < ORDERING_FLOOR:
            below_floor += 1
        xs.append(rs - ss)          # candidate: drop in the signal
        ys.append(rt - stt)         # target: drop in localisation

    n = len(xs)
    rho = p1 = pwr = None
    if n >= MIN_ARMS:
        from scipy.stats import spearmanr
        rho, p2 = spearmanr(xs, ys)
        rho = float(rho)
        # Halve only for a positive rho. A negative rho is evidence AGAINST the
        # pre-registered direction, and halving its two-tailed p would report a
        # wrong-signed effect as near-significant.
        p1 = (float(p2) / 2.0) if rho > 0 else (1.0 - float(p2) / 2.0)
        pwr = _pr.power(PREDICTED_RHO, n, ALPHA)
        outcome = "confirmed" if (rho > 0 and p1 < ALPHA) else "not_confirmed"
    else:
        outcome = "inconclusive"

    def ci(vals):
        if len(vals) < 2:
            return (None, None)
        se = st.stdev(vals) / math.sqrt(len(vals))
        m = st.mean(vals)
        return (m - 1.96 * se, m + 1.96 * se)

    lv_lo, lv_hi = ci(levels)
    out = {
        "preregistration": "results/PREREGISTRATION_cliff.md",
        "outcome": outcome, "signal": SIGNAL, "target_metric": TARGET_METRIC,
        "n_arms": n, "cell_runs_found": sum(len(v) for v in cells.values()),
        "arms_missing_a_split": missing_split,
        "arms_with_undefined_metric": undefined,
        "rho": rho, "p_one_tailed": p1, "achieved_power": pwr,
        "alpha": ALPHA, "predicted_rho": PREDICTED_RHO,
        "secondary_level": {
            "n_cell_runs": len(levels),
            "mean": st.mean(levels) if levels else None,
            "median": st.median(levels) if levels else None,
            "ci95_lo": lv_lo, "ci95_hi": lv_hi,
            "above_chance": sum(1 for v in levels if v > CHANCE),
            "excludes_chance": (None if lv_lo is None
                                else not (lv_lo <= CHANCE <= lv_hi)),
        },
        "ordering_accuracy": {
            "n_cell_runs": len(acc),
            "mean": st.mean(acc) if acc else None,
            "min": min(acc) if acc else None,
            "max": max(acc) if acc else None,
            "floor": ORDERING_FLOOR,
            "arms_below_floor": below_floor,
        },
        "selection_bias_check": {
            "median_gap_all": st.mean(gaps_all) if gaps_all else None,
            "median_gap_retained": st.mean(gaps_kept) if gaps_kept else None,
        },
    }
    with open(args.json, "w") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)

    L = [f"# Pre-registration 6 result: {outcome.upper()}", "",
         f"- signal: `{SIGNAL}` (drop, random-trained to scaffold-trained)",
         f"- target: `{TARGET_METRIC}` (drop over the same two models)",
         f"- arms: {n}",
         f"- cell-runs found: {out['cell_runs_found']}",
         f"- arms missing a split: {missing_split}",
         f"- arms with an undefined metric: {undefined}"]
    if rho is not None:
        L += [f"- Spearman rho: {rho:.4f}",
              f"- p (one-tailed, positive): {p1:.6f}",
              f"- achieved power against rho={PREDICTED_RHO}: {pwr:.3f}"]
    s2 = out["secondary_level"]
    if s2["mean"] is not None:
        L += ["", "## Secondary, pre-declared: the LEVEL of localisation", "",
              f"- mean `{TARGET_METRIC}` {s2['mean']:.3f}, 95% CI "
              f"[{s2['ci95_lo']:.3f}, {s2['ci95_hi']:.3f}] over "
              f"{s2['n_cell_runs']} cell-runs",
              f"- above chance in {s2['above_chance']} of {s2['n_cell_runs']}",
              f"- the interval **{'excludes' if s2['excludes_chance'] else 'includes'}** chance"]
    oa = out["ordering_accuracy"]
    if oa["mean"] is not None:
        L += ["", "## Ordering accuracy (Amendment 1: a primary diagnostic)",
              "",
              f"- mean {oa['mean']:.3f} over {oa['n_cell_runs']} cell-runs, "
              f"range {oa['min']:.3f} to {oa['max']:.3f}",
              f"- arms below the declared floor of {ORDERING_FLOOR}: "
              f"{oa['arms_below_floor']} of {n}",
              "",
              "An arm at chance ordering provides no enrichment, so its "
              "localisation figure carries no evidence about attribution "
              "faithfulness. Where accuracy is at chance the "
              "Pre-registration 5 ambiguity has returned."]
    sb = out["selection_bias_check"]
    if sb["median_gap_all"] is not None:
        L += ["", "## Declared failure mode 1: did conditioning select an "
              "easier subset?", "",
              f"- mean of per-cell median gap, all pairs: "
              f"{sb['median_gap_all']:.3f}",
              f"- mean of per-cell median gap, retained pairs: "
              f"{sb['median_gap_retained']:.3f}"]
    L += ["", "`refuted` is not an available outcome; see Amendment 2 of "
          "Pre-registration 1."]
    text = "\n".join(L) + "\n"
    if args.markdown:
        with open(args.markdown, "w") as fh:
            fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
