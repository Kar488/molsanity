"""Can an activity-cliff corpus resolve a per-atom key?

This is a FEASIBILITY PROBE, not a key and not a test. It asks the one question
that killed the two previous real-molecule routes, before any effort is spent:
how many compounds get an atom resolved?

Why a cliff corpus might succeed where matched pairs on measured endpoints
failed. The earlier matched-pair key was *difference-based*: it inferred an
atom's role by requiring its effect to carry a consistent sign across every
context it appeared in. That is a near-additivity assumption, true of
lipophilicity and false of binding potency, and it is what voided the key.

A cliff pair makes no such demand. For one pair (A, B) differing at a single
position with a large potency difference, the differing atoms are causal *for
that pair*, because a matched pair holds everything else constant. No
portability across contexts is required, so the failure mode cannot arise.

It also addresses the failure that produced the site-of-metabolism null. There
the key was readable but the model did not use it: clearance can be predicted
from global properties without attending to the labile atom. A cliff pair
forecloses that. Two compounds differing at one position with a large activity
gap CANNOT both be predicted correctly from global descriptors alone -- a model
that ignores the differing atom must get at least one of them wrong. So the
test can be conditioned on the model resolving the pair, and on those pairs the
model demonstrably used the atom.

Usage:
    python -I scripts/cliff_probe.py --data-dir <MoleculeACE benchmark_data> \
        [--targets 6] [--json results/cliff_probe.json]
"""
from __future__ import annotations

import argparse
import csv
import glob
import importlib.util
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))

# Reuse the fragmentation already validated in this project rather than writing
# a second, differently-behaved one.
_spec = importlib.util.spec_from_file_location(
    "mmp_key", os.path.join(HERE, "mmp_key.py"))
_mmp = importlib.util.module_from_spec(_spec)
sys.modules["mmp_key"] = _mmp
_spec.loader.exec_module(_mmp)

# A cliff, as MoleculeACE defines it, is a large potency difference between
# similar compounds. We require the pair to be a true matched pair (one cut,
# shared core) AND the gap to be substantial. 1.0 log unit = 10x, the
# conventional threshold; stated here rather than tuned later.
MIN_LOG_GAP = 1.0


def load_target(path: str) -> list[dict]:
    rows = []
    with open(path) as fh:
        for r in csv.DictReader(fh):
            try:
                y = float(r["y [pEC50/pKi]"])
            except (KeyError, ValueError, TypeError):
                continue
            smi = (r.get("smiles") or "").strip()
            if smi:
                rows.append({"smiles": smi, "y": y,
                             "cliff": r.get("cliff_mol") in ("1", "True", "true")})
    return rows


def probe(rows: list[dict]) -> dict:
    """Group compounds by shared core and find cliff pairs with a resolved atom."""
    by_core: dict[tuple[str, int], list[tuple[dict, frozenset]]] = defaultdict(list)
    unparseable = 0
    for r in rows:
        try:
            cs = _mmp.cuts(r["smiles"])
        except Exception:                      # noqa: BLE001
            unparseable += 1
            continue
        if not cs:
            continue
        for core, atoms, ncore in cs:
            by_core[(core, ncore)].append((r, atoms))

    resolved: dict[str, set[int]] = defaultdict(set)
    pairs = 0
    gaps = []
    for (_core, _n), members in by_core.items():
        if len(members) < 2:
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                (ra, aa), (rb, ab) = members[i], members[j]
                if ra["smiles"] == rb["smiles"]:
                    continue
                gap = abs(ra["y"] - rb["y"])
                if gap < MIN_LOG_GAP:
                    continue
                # The atoms that differ are the ones outside the shared core.
                # Both members get their own differing atoms labelled.
                pairs += 1
                gaps.append(gap)
                resolved[ra["smiles"]] |= set(aa)
                resolved[rb["smiles"]] |= set(ab)

    n_cliff = sum(1 for r in rows if r["cliff"])
    return {
        "compounds": len(rows),
        "unparseable": unparseable,
        "flagged_cliff": n_cliff,
        "cliff_pairs_with_shared_core": pairs,
        "compounds_with_resolved_atoms": len(resolved),
        "labelled_atoms": sum(len(v) for v in resolved.values()),
        "median_gap": sorted(gaps)[len(gaps) // 2] if gaps else None,
        "max_gap": max(gaps) if gaps else None,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--targets", type=int, default=6,
                    help="how many targets to probe (largest first)")
    ap.add_argument("--json")
    args = ap.parse_args(argv)

    files = [f for f in sorted(glob.glob(os.path.join(args.data_dir, "*.csv")))
             if "metadata" not in f]
    sized = sorted(((os.path.getsize(f), f) for f in files), reverse=True)

    out = {"min_log_gap": MIN_LOG_GAP, "targets": {}}
    print(f"{'target':24s} {'cmpds':>6s} {'cliff':>6s} {'pairs':>7s} "
          f"{'resolved':>9s} {'atoms':>7s}")
    for _sz, f in sized[:args.targets]:
        name = os.path.basename(f).replace(".csv", "")
        res = probe(load_target(f))
        out["targets"][name] = res
        print(f"{name:24s} {res['compounds']:6d} {res['flagged_cliff']:6d} "
              f"{res['cliff_pairs_with_shared_core']:7d} "
              f"{res['compounds_with_resolved_atoms']:9d} "
              f"{res['labelled_atoms']:7d}")

    tot_r = sum(t["compounds_with_resolved_atoms"] for t in out["targets"].values())
    tot_a = sum(t["labelled_atoms"] for t in out["targets"].values())
    out["total_resolved"] = tot_r
    out["total_labelled_atoms"] = tot_a
    print(f"\n{tot_r} compounds with a resolved atom, {tot_a} labelled atoms, "
          f"over {len(out['targets'])} targets")
    # Calibration against what is already known, so the number means something:
    print("for comparison -- OpenADMET LogD matched-pair key labelled 24 "
          "molecules, the AstraZeneca key 2, the PI3K-alpha potency key 0, "
          "and the site-of-metabolism key 95")

    if args.json:
        with open(args.json, "w") as fh:
            json.dump(out, fh, indent=2, sort_keys=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
