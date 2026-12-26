"""Does the split rules' ordering hold at other train/validation/test ratios? (R1.4)

Review asked for sensitivity analysis over different split ratios, not only over
split rules. Every number in the manuscript comes from one ratio --- 80/10/10 ---
and a conclusion that holds only at the ratio it was computed at is a conclusion
about that ratio.

This sweep re-splits each dataset at several ratios under each rule and remeasures
the quantities the split rules are compared on: how much of the test set has a
near neighbour in training, under both ECFP4 and the independent MACCS measure,
and whether the rule degenerates. Nothing is trained. The question is whether the
*ordering* between rules, and the leakage levels themselves, are stable when the
test set grows.

Two things worth predicting before reading the output, so the result is not read
backwards. A larger test set means a smaller training set, so leakage should fall
for every rule simply because there are fewer training molecules to be near ---
that is arithmetic, not a property of the rule. What is informative is whether the
*gap between rules* moves, and whether any rule degenerates at a ratio the
manuscript does not use.

Reuses ``scripts/split_rule_comparison.py``'s fingerprint and neighbour helpers
rather than reimplementing them, so the measurement here is the same measurement
reported there.

Usage::

    python scripts/split_ratio_sweep.py --json results/split_ratio_sweep.json
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

SPLIT_RATIO_SWEEP_VERSION = 1

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

#: (frac_train, frac_val). Test takes the remainder. The first is the ratio every
#: number in the manuscript was computed at; the rest widen the test set.
RATIOS: list[tuple[float, float]] = [
    (0.8, 0.1),
    (0.7, 0.15),
    (0.6, 0.2),
    (0.5, 0.25),
]

RULES = ("random", "scaffold", "fingerprint")

#: Representative benchmarks: two planted, one proxy, one real-property set.
#: Kept small because every cell recomputes fingerprints over the whole dataset.
DATASETS = ("MolMotif", "MolMotifHard", "CrippenLogP", "ESOL")


def main(argv=None) -> int:
    from scripts.split_rule_comparison import (MACCS_THRESHOLD, NN_THRESHOLD,
                                               _maccs_keys, _nn_similarity)

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--datasets", nargs="*", default=list(DATASETS))
    args = ap.parse_args(argv)

    from molsanity.data.datasets import load_dataset
    from molsanity.data.splits import make_split

    try:
        from molsanity.data.chem import morgan_fingerprints as _morgan
    except ImportError:  # the helper lives under a different name
        _morgan = None

    rows = []
    for name in args.datasets:
        try:
            ld = load_dataset(name)
            ds = getattr(ld, "dataset", ld)

            if _morgan is not None:
                ecfp = _morgan(ds)
            else:
                from rdkit.Chem import AllChem

                from molsanity.data.chem import mol_from_data
                ecfp = []
                for i in range(len(ds)):
                    mol, source = mol_from_data(ds[i])
                    ecfp.append(None if mol is None or source == "none"
                                else AllChem.GetMorganFingerprintAsBitVect(
                                    mol, 2, nBits=2048))
            maccs = _maccs_keys(ds)

            for frac_train, frac_val in RATIOS:
                for rule in RULES:
                    try:
                        sp = make_split(ds, kind=rule, frac_train=frac_train,
                                        frac_val=frac_val, seed=0)
                        tr, te = list(sp.train), list(sp.test)
                        e_sims, e_bad = _nn_similarity(ecfp, tr, te)
                        m_sims, m_bad = _nn_similarity(maccs, tr, te)
                        row = {
                            "dataset": name, "rule": rule,
                            "frac_train": frac_train, "frac_val": frac_val,
                            "frac_test": round(1 - frac_train - frac_val, 3),
                            "n_train": len(tr), "n_test": len(te),
                            "degenerate": bool(getattr(sp, "degenerate", False)),
                            "ecfp4_scored": len(e_sims),
                            "ecfp4_leak": (sum(s >= NN_THRESHOLD for s in e_sims)
                                           / len(e_sims)) if e_sims else None,
                            "maccs_scored": len(m_sims),
                            "maccs_leak": (sum(s >= MACCS_THRESHOLD
                                               for s in m_sims)
                                           / len(m_sims)) if m_sims else None,
                        }
                        rows.append(row)
                        print(f"{name:<14}{rule:<12}train={frac_train:.2f} "
                              f"ecfp4={row['ecfp4_leak']} "
                              f"maccs={row['maccs_leak']} "
                              f"degenerate={row['degenerate']}",
                              file=sys.stderr)
                    except Exception as exc:
                        rows.append({"dataset": name, "rule": rule,
                                     "frac_train": frac_train,
                                     "error": f"{type(exc).__name__}: {exc}"})
                        print(f"{name} {rule} {frac_train}: {exc}",
                              file=sys.stderr)
        except Exception as exc:
            rows.append({"dataset": name, "error": f"{type(exc).__name__}: {exc}"})
            traceback.print_exc()

    # Does the rule ordering survive? Compare fingerprint against scaffold at
    # each ratio, under each measure.
    ordering = []
    for name in args.datasets:
        for frac_train, _ in RATIOS:
            def pick(rule):
                for r in rows:
                    if (r.get("dataset") == name and r.get("rule") == rule
                            and r.get("frac_train") == frac_train
                            and "error" not in r):
                        return r
                return None
            fp, sc = pick("fingerprint"), pick("scaffold")
            if not fp or not sc:
                continue
            for meas in ("ecfp4_leak", "maccs_leak"):
                if fp.get(meas) is None or sc.get(meas) is None:
                    continue
                ordering.append({
                    "dataset": name, "frac_train": frac_train, "measure": meas,
                    "advantage": sc[meas] - fp[meas],
                    "fingerprint_leaks_less": sc[meas] > fp[meas],
                })

    def stability(meas):
        rel = [o for o in ordering if o["measure"] == meas]
        by_ds: dict[str, set] = {}
        for o in rel:
            by_ds.setdefault(o["dataset"], set()).add(o["fingerprint_leaks_less"])
        return {
            "n_comparisons": len(rel),
            "fingerprint_leaks_less": sum(1 for o in rel
                                          if o["fingerprint_leaks_less"]),
            "datasets_with_consistent_ordering_across_ratios":
                sum(1 for v in by_ds.values() if len(v) == 1),
            "datasets_compared": len(by_ds),
        }

    report = {
        "version": SPLIT_RATIO_SWEEP_VERSION,
        "ratios": [{"frac_train": a, "frac_val": b} for a, b in RATIOS],
        "manuscript_ratio": {"frac_train": 0.8, "frac_val": 0.1},
        "rules": list(RULES),
        "n_degenerate_cells": sum(1 for r in rows if r.get("degenerate")),
        "n_failed_cells": sum(1 for r in rows if "error" in r),
        "ecfp4": stability("ecfp4_leak"),
        "maccs": stability("maccs_leak"),
        "ordering": ordering,
        "rows": rows,
    }

    print(f"\nECFP4: {report['ecfp4']}", file=sys.stderr)
    print(f"MACCS: {report['maccs']}", file=sys.stderr)
    print(f"degenerate cells: {report['n_degenerate_cells']}; "
          f"failed: {report['n_failed_cells']}", file=sys.stderr)

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
