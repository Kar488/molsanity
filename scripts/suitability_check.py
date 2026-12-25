#!/usr/bin/env python3
"""Run the four answer-key suitability checks on a dataset's node ground truth.

    python -I scripts/suitability_check.py --dataset MUTAG
    python -I scripts/suitability_check.py --som-csv /path/to/som.csv

Checks 1, 2 and 4 need only the graphs and their masks, so this runs without a
trained model and reports check 3 as not attempted rather than as passed. The
checks are defined in ``molsanity/audit/suitability.py``; this is the thin CLI
over them, so a new key can be checked before any model is trained and before
any attributor is scored.

Nothing here returns a verdict. Acceptance criteria belong in a
pre-registration written before the key is built, not in a tool that sees the
key's numbers first.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--dataset", help="a registered dataset with node GT")
    src.add_argument("--som-csv", help="the AstraZeneca site-of-metabolism CSV")
    ap.add_argument("--max-atoms", type=int, default=None,
                    help="report how many graphs label at most this many atoms")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--json", default=None, help="write the report here")
    args = ap.parse_args()

    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")

    from molsanity.audit.suitability import suitability_report

    if args.som_csv:
        from molsanity.data.som import load_som_graphs
        graphs, _stats = load_som_graphs(Path(args.som_csv))
        masks = [getattr(g, "node_gt", None) for g in graphs]
        name = "AZ-SoM"
    else:
        from molsanity.data.datasets import load_dataset
        from molsanity.data.groundtruth import ground_truth_mask
        name = args.dataset
        loaded = load_dataset(name)
        graphs = list(loaded.dataset)
        masks = [ground_truth_mask(name, g) for g in graphs]

    rep = suitability_report(name, graphs, masks, model=None,
                             max_atoms=args.max_atoms, seed=args.seed)
    out = rep.to_dict()
    text = json.dumps(out, indent=2, default=float)
    if args.json:
        Path(args.json).write_text(text + "\n", encoding="utf-8")
    print(text)

    # A short human summary after the JSON, naming only what was measured.
    r1, r2, r4 = out["check_1_readable"], out["check_2_resolution"], \
        out["check_4_structural_baselines"]
    print(f"\n{name}: {r1['usable']} of {r1['graphs']} graphs carry a usable "
          f"mask; median {r2.get('median_atoms_labelled')} atoms labelled.")
    if not r4.get("control_at_chance", False):
        print("  the random control is off chance -- baselines not readable")
    else:
        worst = min((v for v in r4["baselines"].values() if v.get("n")),
                    key=lambda v: v["mean_auroc"])
        best = max((v for v in r4["baselines"].values() if v.get("n")),
                   key=lambda v: v["mean_auroc"])
        print(f"  structural baselines span {worst['mean_auroc']:.3f} to "
              f"{best['mean_auroc']:.3f} (random "
              f"{r4['baselines']['random']['mean_auroc']:.3f}).")
    print("  check 3 (does the model's target depend on these atoms?) was not "
          "attempted: no model supplied. That is unknown, not passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
