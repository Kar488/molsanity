"""Measure what a model-blind baseline scores on each answer key (R1.2).

Review asked for comparison against simple structural and random baselines. The
audit had none, which leaves every localisation score in the paper
uninterpretable in a specific way: a reader cannot tell whether 0.73 AUROC means
the attributor found the labelled substructure, or means the labelled
substructure sits on high-degree atoms that a degree counter would have found
without a network.

This script answers that for every dataset in the sweep whose key is loadable,
using the three baselines in ``molsanity.attributors.baselines``. None consults
the model, so no checkpoint is needed and nothing is trained: the result is a
property of the dataset and its key alone.

Read it as a floor, not as a competitor. An attributor scoring below a baseline
has not been shown to read the model. An attributor scoring above it has cleared
only this bar, which is the weakest of the ones in this paper.

A key that a baseline already answers is also one of the four suitability tests
the paper proposes, and this is the implementation of that test. On such a key a
high attributor score is not evidence the attributor works, so the output marks
those keys explicitly rather than leaving the comparison to the reader.

Usage::

    python scripts/baseline_floor.py --json results/baseline_floor.json
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

import numpy as np

BASELINE_FLOOR_VERSION = 1

REPO = Path(__file__).resolve().parent.parent

#: Datasets whose per-atom key this script tries. Names only: each is attempted
#: and recorded as blocked on failure, because several keys need optional
#: dependencies that are absent in CI and that must not abort the sweep.
CANDIDATES = [
    "SynthMotifs", "MolMotif", "MolMotifHard", "MUTAG",
    "Benzene", "FluorideCarbonyl", "AlkaneCarbonyl",
    "AZ-SoM", "CrippenLogP",
]

#: A key a baseline answers this well is doing the baseline's work, not the
#: attributor's. Chosen before looking at any result, and reported alongside the
#: raw numbers so the threshold can be disagreed with.
ANSWERED_BY_BASELINE = 0.70


def _auroc(scores, labels):
    y = np.asarray(labels).astype(int).reshape(-1)
    s = np.asarray(scores, dtype=float).reshape(-1)
    if y.size != s.size or y.size == 0 or y.min() == y.max():
        return None
    if not np.isfinite(s).all():
        return None
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, s))


def score_dataset(name: str, limit: int | None, seed: int) -> dict:
    from molsanity.attributors import BASELINE_NAMES, build_attributor
    from molsanity.data.datasets import load_dataset

    ld = load_dataset(name)
    dataset = getattr(ld, "dataset", ld)
    n = len(dataset) if limit is None else min(limit, len(dataset))

    out: dict = {"dataset": name, "n_graphs_seen": n, "baselines": {}}
    per_baseline: dict[str, tuple[list, list]] = {
        b: ([], []) for b in sorted(BASELINE_NAMES)}
    labelled_atoms = total_atoms = graphs_with_key = 0

    for b in sorted(BASELINE_NAMES):
        attr = build_attributor(b, None, seed=seed)
        for i in range(n):
            g = dataset[i]
            gt = getattr(g, "node_gt", None)
            if gt is None:
                continue
            y = gt.detach().cpu().numpy().reshape(-1)
            if y.max() <= 0:          # nothing labelled: no test to take
                continue
            a = attr.attribute(g)
            per_baseline[b][0].append(a.node_attr.reshape(-1))
            per_baseline[b][1].append(y)
        # Key geometry, counted once rather than per baseline.
        if b == sorted(BASELINE_NAMES)[0]:
            for i in range(n):
                g = dataset[i]
                gt = getattr(g, "node_gt", None)
                if gt is None:
                    continue
                y = gt.detach().cpu().numpy().reshape(-1)
                total_atoms += y.size
                labelled_atoms += int((y > 0).sum())
                graphs_with_key += int(y.max() > 0)

    out["graphs_with_a_usable_key"] = graphs_with_key
    out["labelled_atoms"] = labelled_atoms
    out["total_atoms"] = total_atoms
    out["labelled_fraction"] = (labelled_atoms / total_atoms
                                if total_atoms else None)

    for b, (s, y) in per_baseline.items():
        if not s:
            out["baselines"][b] = {"auroc": None, "n_graphs": 0,
                                   "note": "no graph carried a usable key"}
            continue
        out["baselines"][b] = {
            "auroc": _auroc(np.concatenate(s), np.concatenate(y)),
            "n_graphs": len(s),
        }
    aurocs = [v["auroc"] for v in out["baselines"].values()
              if v.get("auroc") is not None]
    out["best_baseline_auroc"] = max(aurocs) if aurocs else None
    out["key_answered_by_baseline"] = bool(
        aurocs and max(aurocs) >= ANSWERED_BY_BASELINE)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--datasets", default=None,
                    help="comma-separated subset of the candidate list")
    args = ap.parse_args(argv)

    names = args.datasets.split(",") if args.datasets else CANDIDATES
    report = {"version": BASELINE_FLOOR_VERSION,
              "answered_by_baseline_threshold": ANSWERED_BY_BASELINE,
              "seed": args.seed, "datasets": []}

    for name in names:
        try:
            row = score_dataset(name, args.limit, args.seed)
            print(f"{name:<16} best={row['best_baseline_auroc']} "
                  f"answered={row['key_answered_by_baseline']} "
                  f"({row['graphs_with_a_usable_key']} graphs with a key)",
                  file=sys.stderr)
        except Exception as exc:
            row = {"dataset": name, "error": f"{type(exc).__name__}: {exc}",
                   "traceback": traceback.format_exc(limit=3)}
            print(f"{name:<16} BLOCKED {type(exc).__name__}: {exc}",
                  file=sys.stderr)
        report["datasets"].append(row)

    ok = [d for d in report["datasets"] if "error" not in d]
    report["n_datasets_scored"] = len(ok)
    report["n_keys_answered_by_baseline"] = sum(
        1 for d in ok if d.get("key_answered_by_baseline"))

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
