"""Matched attribution comparison across split rules (R1.4).

Review asked for more than an *implemented* alternative split: for a matched
attribution comparison on representative benchmarks. This is that comparison.

The cells were produced by the audit's own pipeline on the GPU machine
(`molsanity-gpu/repo/artifacts/cell_<dataset>__<backbone>__<attributor>__<split>__seed<n>/payload.json`),
which is why this script takes an artifacts directory rather than recomputing:
re-running the sweep would spend hours reproducing results that already exist,
and the brief is explicit about reusing saved results.

Each cell is paired with the cell that shares its (dataset, backbone, attributor,
seed) and differs only in the split rule, so every comparison holds the method and
the model family fixed and varies the partition.

**The one thing this comparison cannot do**, and it is stated here because it
bounds every number the script prints: the two split rules select *different test
molecules*. That is what a split rule is. So a difference between the arms
confounds "how hard the partition is" with "which molecules were scored", and no
pairing can separate them -- the same molecule is generally not in both test sets.
The result is therefore evidence about whether the fingerprint rule *changes
measured attribution quality*, not evidence that it makes attribution harder or
easier on a fixed set of molecules.

Usage::

    python scripts/fingerprint_attribution.py --artifacts <dir> --json out.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics as st
import sys
from pathlib import Path

#: Bumped when pairing or the reported statistics change.
FINGERPRINT_ATTRIBUTION_VERSION = 1

METRICS = ("gt_auroc", "gt_auprc", "gt_topk", "dir_agree", "fid_plus",
           "fid_minus")


def _sign_test(deltas, negative_is_lower=True) -> dict:
    """Exact two-sided sign test on the non-zero differences."""
    nz = [d for d in deltas if d != 0]
    n = len(nz)
    k = sum(1 for d in nz if d < 0)
    if n == 0:
        return {"n": 0, "n_lower": 0, "p_value": None}
    tail = min(k, n - k)
    p = 2 * sum(math.comb(n, i) for i in range(tail + 1)) / (2 ** n)
    return {"n": n, "n_lower": k, "p_value": min(p, 1.0)}


def collect(artifacts: Path) -> list[dict]:
    rows = []
    for entry in sorted(os.listdir(artifacts)):
        if not entry.startswith("cell_"):
            continue
        payload = artifacts / entry / "payload.json"
        if not payload.exists():
            continue
        parts = entry[5:].split("__")
        if len(parts) < 5:
            continue
        try:
            d = json.loads(payload.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        r = d.get("row") or {}
        rows.append({
            "dataset": parts[0], "backbone": parts[1], "attributor": parts[2],
            "split": parts[3], "seed": int(re.sub(r"[^0-9]", "", parts[4]) or 0),
            "gt_auroc": r.get("gt_auroc"), "gt_auprc": r.get("gt_auprc"),
            "gt_topk": r.get("gt_topk"), "dir_agree": r.get("dir_agree"),
            "fid_plus": r.get("fid+"), "fid_minus": r.get("fid-"),
            "acc": r.get("acc"), "ece": r.get("ece"), "n_mol": r.get("n_mol"),
        })
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--artifacts", type=Path, required=True)
    ap.add_argument("--json", type=Path, required=True)
    ap.add_argument("--arm", default="fingerprint")
    ap.add_argument("--reference", default="random")
    args = ap.parse_args(argv)

    rows = collect(args.artifacts)

    def key(r):
        return (r["dataset"], r["backbone"], r["attributor"], r["seed"])

    arm = {key(r): r for r in rows if r["split"] == args.arm}
    ref = {key(r): r for r in rows if r["split"] == args.reference}
    pairs = sorted(set(arm) & set(ref))

    out = {"version": FINGERPRINT_ATTRIBUTION_VERSION,
           "artifacts": str(args.artifacts), "arm": args.arm,
           "reference": args.reference,
           "n_arm_cells": len(arm), "n_reference_cells": len(ref),
           "n_matched_pairs": len(pairs),
           "pairing": "dataset, backbone, attributor and seed held fixed; "
                      "split rule varied",
           "confound": "the two rules select DIFFERENT test molecules, so a "
                       "difference confounds partition difficulty with which "
                       "molecules were scored; pairing cannot separate them",
           "independence": "cells share datasets, backbones and attributors "
                           "across seeds, so they are not independent "
                           "experiments and the sign-test p is optimistic",
           "metrics": {}}

    for m in METRICS:
        d = [(arm[k][m] - ref[k][m], k) for k in pairs
             if arm[k].get(m) is not None and ref[k].get(m) is not None
             and math.isfinite(arm[k][m]) and math.isfinite(ref[k][m])]
        vals = [v for v, _ in d]
        if not vals:
            out["metrics"][m] = {"n": 0}
            continue
        ranked = sorted(d)
        out["metrics"][m] = {
            "n": len(vals),
            "median_delta": st.median(vals),
            "mean_delta": st.mean(vals),
            "sd_delta": st.pstdev(vals) if len(vals) > 1 else None,
            "n_arm_lower": sum(1 for v in vals if v < 0),
            "sign_test": _sign_test(vals),
            "largest_drops": [{"delta": v, "cell": list(k)} for v, k in ranked[:3]],
            "largest_gains": [{"delta": v, "cell": list(k)} for v, k in ranked[-3:]],
            "by_dataset": {
                ds: {"n": len([v for v, k in d if k[0] == ds]),
                     "median_delta": st.median([v for v, k in d if k[0] == ds])}
                for ds in sorted({k[0] for _, k in d})},
        }

    args.json.write_text(json.dumps(out, indent=2, default=str) + "\n",
                         encoding="utf-8")
    g = out["metrics"].get("gt_auroc", {})
    print(f"{len(pairs)} matched pairs; gt_auroc median delta "
          f"{g.get('median_delta')}, arm lower in {g.get('n_arm_lower')} of "
          f"{g.get('n')}, sign-test p={g.get('sign_test', {}).get('p_value')}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
