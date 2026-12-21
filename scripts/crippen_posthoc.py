#!/usr/bin/env python3
"""Post-hoc examination of the pre-registered CrippenLogP test.

Separate from ``preregistered_test.py`` on purpose. That script computes the
one thing the pre-registration fixed in advance and must stay unable to
compute anything else; this one computes what the registered test was not
designed to catch, and everything it reports is **post hoc and not
pre-registered**. Keeping them in one file would make the registered result
look like the output of a search.

Two questions, both raised by the registered result rather than by the design:

1. *Was the target measurable at all?* The pre-registration asserted that
   CrippenLogP "carries exact per-atom ground truth" and set no gate on
   whether any attributor could recover it. If ground-truth AUROC sits at
   chance on every arm, its change under shift is a wobble in noise, and a
   correlation against it cannot validate or refute anything.

2. *Is the association an arm-level effect or a backbone-level one?* Five
   attributors share each backbone, so a backbone that moves both quantities
   together produces an arm-level coefficient that is really one observation
   repeated five times.

Neither answer can change the registered outcome, and this script does not
report one. Declaring a test void after seeing a coefficient you dislike is
exactly the flexibility a pre-registration exists to remove.

Usage::

    python scripts/crippen_posthoc.py results/preregistered_test_crippen.json \\
        --markdown results/POSTHOC_crippen_test.md
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

from scipy.stats import spearmanr

# The target is a ranking statistic, so 0.5 is chance. A margin is needed
# because an AUROC a hair over 0.5 is not evidence of localisation either;
# 0.60 is the conventional "weak but present" floor and is used here only to
# count arms, never to select them.
CHANCE = 0.5
WEAK_FLOOR = 0.60


def analyse(result: dict) -> dict:
    arms = result["arms"]
    gt_halves = [a["gt_random"] for a in arms] + [a["gt_shift"] for a in arms]
    drops = [a["gt_drop"] for a in arms]
    faith = [a["faith_drop"] for a in arms]
    backbones = sorted({a["backbone"] for a in arms})

    out: dict = {
        "status": "POST HOC -- NOT PRE-REGISTERED",
        "source": result.get("roots"),
        "n_arms": len(arms),
        "registered_outcome": result.get("outcome"),
        "registered_rho": result.get("rho"),
        "registered_p_one_tailed": result.get("p_one_tailed"),
    }

    # 1. Was the target measurable?
    out["target"] = {
        "gt_auroc_min": min(gt_halves),
        "gt_auroc_median": st.median(gt_halves),
        "gt_auroc_max": max(gt_halves),
        "n_arm_halves": len(gt_halves),
        "n_arms_above_weak_floor": sum(
            1 for a in arms
            if max(a["gt_random"], a["gt_shift"]) > WEAK_FLOOR),
        "n_arms_above_chance_both_splits": sum(
            1 for a in arms
            if min(a["gt_random"], a["gt_shift"]) > CHANCE),
        "abs_gt_drop_median": st.median([abs(x) for x in drops]),
        "abs_gt_drop_max": max(abs(x) for x in drops),
        "weak_floor": WEAK_FLOOR,
    }

    # 2. Two-tailed, and the sign. The registered test is one-tailed in the
    # positive direction; a two-tailed p is a different test and is reported
    # here only to size the observed association, not to claim significance
    # the design did not license.
    rho2, p2 = spearmanr(faith, drops)
    out["two_tailed"] = {
        "rho": float(rho2), "p": float(p2), "n": len(arms),
        "note": ("Not the registered test. The registered test is one-tailed "
                 "in the positive direction and its p is reported by "
                 "preregistered_test.py."),
    }

    # 3. Arm effect or backbone effect?
    per_bb = {}
    for b in backbones:
        idx = [i for i, a in enumerate(arms) if a["backbone"] == b]
        r, _ = spearmanr([faith[i] for i in idx], [drops[i] for i in idx])
        per_bb[b] = {
            "n": len(idx),
            "mean_gt_drop": st.mean([drops[i] for i in idx]),
            "mean_faith_drop": st.mean([faith[i] for i in idx]),
            "within_rho": None if r != r else float(r),
        }
    cf: list[float] = []
    cd: list[float] = []
    for b in backbones:
        idx = [i for i, a in enumerate(arms) if a["backbone"] == b]
        mf = st.mean([faith[i] for i in idx])
        md = st.mean([drops[i] for i in idx])
        cf += [faith[i] - mf for i in idx]
        cd += [drops[i] - md for i in idx]
    rc, pc = spearmanr(cf, cd)
    out["backbone"] = {
        "per_backbone": per_bb,
        "centred_rho": float(rc), "centred_p": float(pc), "centred_n": len(cf),
    }
    return out


def report(A: dict) -> str:
    t = A["target"]
    b = A["backbone"]
    L: list[str] = []
    L.append("# Post-hoc examination of the pre-registered CrippenLogP test")
    L.append("")
    L.append("> **Everything in this file is post hoc and was not "
             "pre-registered.** It does not change the registered outcome, "
             "which stands as `scripts/preregistered_test.py` reported it: "
             f"**{A['registered_outcome']}**, rho = {A['registered_rho']:+.3f}, "
             f"one-tailed p = {A['registered_p_one_tailed']:.4f}, "
             f"n = {A['n_arms']}. A test is not void because its coefficient "
             "is unwelcome.")
    L.append("")
    L.append("## 1. The target never rose above chance")
    L.append("")
    L.append("Ground-truth AUROC, over all "
             f"{t['n_arm_halves']} arm-halves (25 arms x 2 splits):")
    L.append("")
    L.append("| quantity | value |")
    L.append("|---|---|")
    L.append(f"| minimum | {t['gt_auroc_min']:.3f} |")
    L.append(f"| median | {t['gt_auroc_median']:.3f} |")
    L.append(f"| maximum | {t['gt_auroc_max']:.3f} |")
    L.append(f"| arms above {t['weak_floor']:.2f} on either split | "
             f"**{t['n_arms_above_weak_floor']} of {A['n_arms']}** |")
    L.append(f"| arms above chance on both splits | "
             f"{t['n_arms_above_chance_both_splits']} of {A['n_arms']} |")
    L.append(f"| median absolute drop under shift | "
             f"{t['abs_gt_drop_median']:.4f} |")
    L.append(f"| largest absolute drop under shift | "
             f"{t['abs_gt_drop_max']:.4f} |")
    L.append("")
    L.append("No attributor on any backbone localises Crippen atom "
             "contributions better than chance. The pre-registered target is "
             "the *change* in this quantity under scaffold shift, so the test "
             "correlated its signal against a "
             f"+/-{t['abs_gt_drop_median']:.3f} wobble in a quantity that "
             "sits at chance throughout. That is a defect of the test set for "
             "this purpose, and the pre-registration did not gate for it: it "
             "asserted that CrippenLogP 'carries exact per-atom ground truth' "
             "and never asked whether anything could recover it. The second "
             "pre-registration (`PREREGISTRATION_synthetic_transfer.md`) does "
             "carry such a gate, written before this was known.")
    L.append("")
    L.append("## 2. The observed association is strongly negative")
    L.append("")
    tt = A["two_tailed"]
    L.append(f"Two-tailed Spearman: rho = {tt['rho']:+.3f}, p = {tt['p']:.3g}, "
             f"n = {tt['n']}. {tt['note']}")
    L.append("")
    L.append("The registered direction was positive, so the one-tailed p is "
             "1.0 and the registered outcome is not-confirmed. But the "
             "association is not absent: it is large and runs the other way. "
             "Two readings are available and this data cannot separate them. "
             "Either the signal genuinely anticipates *better* ground-truth "
             "localisation under shift, which contradicts the mechanism "
             "proposed for it; or, given section 1, both quantities are being "
             "driven by the same arithmetic on the same chance-level "
             "attribution rankings and the coefficient measures that coupling "
             "rather than anything about reliability.")
    L.append("")
    L.append("## 3. Most of it is a backbone effect, but not all")
    L.append("")
    L.append("| backbone | n | mean gt drop | mean faith drop | within-backbone rho |")
    L.append("|---|---|---|---|---|")
    for name, row in b["per_backbone"].items():
        wr = "n/a" if row["within_rho"] is None else f"{row['within_rho']:+.3f}"
        L.append(f"| {name} | {row['n']} | {row['mean_gt_drop']:+.4f} | "
                 f"{row['mean_faith_drop']:+.4f} | {wr} |")
    L.append("")
    L.append("The backbone means move in opposite directions: backbones whose "
             "ground-truth localisation falls under shift are the ones whose "
             "fidelity signal rises. Five attributors share each backbone, so "
             "an arm-level coefficient counts each backbone's behaviour five "
             "times, and with five backbones the effective sample is far "
             "smaller than 25.")
    L.append("")
    L.append("Centring both quantities within each backbone and recomputing: "
             f"rho = {b['centred_rho']:+.3f}, p = {b['centred_p']:.3g}, "
             f"n = {b['centred_n']}. The association survives, so it is not "
             "purely a backbone artefact -- but section 1 still applies to "
             "the residual, and a within-backbone coefficient over five "
             "attributors is not independent evidence of anything.")
    L.append("")
    L.append("## What this licenses")
    L.append("")
    L.append("Nothing more than the registered outcome already said: no "
             "label-free detector is validated. It adds one thing the "
             "registered test could not say, which is that **this test set "
             "cannot settle the question in either direction**, because the "
             "quantity it was meant to predict is not measurable on it. The "
             "appropriate response is a test set where ground-truth "
             "localisation is demonstrably recoverable, which is what the "
             "second pre-registration's validity gate is for -- not a "
             "re-analysis of these arms.")
    L.append("")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("result", help="JSON written by preregistered_test.py")
    ap.add_argument("--markdown")
    ap.add_argument("--json")
    args = ap.parse_args(argv)

    A = analyse(json.loads(Path(args.result).read_text()))
    text = report(A)
    if args.markdown:
        Path(args.markdown).write_text(text + "\n")
    if args.json:
        Path(args.json).write_text(json.dumps(A, indent=2) + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
