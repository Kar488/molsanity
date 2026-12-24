"""Build the activity-cliff per-atom key fixed by Pre-registration 6.

Every threshold here is quoted from `results/PREREGISTRATION_cliff.md`, which
was committed at a7334a3 before this file existed. Nothing in this script may
introduce a threshold the pre-registration does not name.

The key is stored PER PAIR. A compound appearing in several pairs gets several
records, each naming only the atoms that distinguish it from that partner.
Unioning them would inflate the key, which the feasibility probe did and the
pre-registration explicitly rules out for the test.

Usage:
    python -I scripts/cliff_key.py --data-dir <benchmark_data> \
        --out results/cliff_key.json.gz
"""
from __future__ import annotations

import argparse
import csv
import gzip
import importlib.util
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))

_spec = importlib.util.spec_from_file_location(
    "mmp_key", os.path.join(HERE, "mmp_key.py"))
_mmp = importlib.util.module_from_spec(_spec)
sys.modules["mmp_key"] = _mmp
_spec.loader.exec_module(_mmp)

# ---- fixed by Pre-registration 6; do not tune -------------------------------
TARGETS = ["CHEMBL234_Ki", "CHEMBL214_Ki", "CHEMBL233_Ki",
           "CHEMBL244_Ki", "CHEMBL264_Ki"]
MIN_LOG_GAP = 1.0          # tenfold, the conventional cliff threshold
MAX_DIFF_ATOMS = 3         # a point change, not a substituent
Y_COLUMN = "y [pEC50/pKi]"
# MIN_CORE_ATOMS comes from mmp_key itself (8) and is not restated here, so the
# two cannot drift apart.
# -----------------------------------------------------------------------------


def load_target(path: str) -> list[dict]:
    rows, bad = [], 0
    with open(path) as fh:
        for r in csv.DictReader(fh):
            smi = (r.get("smiles") or "").strip()
            try:
                y = float(r[Y_COLUMN])
            except (KeyError, ValueError, TypeError):
                bad += 1
                continue
            if smi:
                rows.append({"smiles": smi, "y": y})
    return rows, bad


def build_pairs(rows: list[dict]) -> tuple[list[dict], dict]:
    by_core: dict[tuple[str, int], list] = defaultdict(list)
    unparseable = 0
    for r in rows:
        try:
            cs = _mmp.cuts(r["smiles"])
        except Exception:                       # noqa: BLE001
            unparseable += 1
            continue
        for core, atoms, ncore in cs:
            by_core[(core, ncore)].append((r, atoms))

    pairs: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    stats = {"unparseable": unparseable, "candidate_pairs": 0,
             "rejected_small_gap": 0, "rejected_too_broad": 0,
             "duplicate_pair_core": 0}

    for (core, _n), members in by_core.items():
        if len(members) < 2:
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                (ra, aa), (rb, ab) = members[i], members[j]
                if ra["smiles"] == rb["smiles"]:
                    continue
                stats["candidate_pairs"] += 1
                gap = abs(ra["y"] - rb["y"])
                if gap < MIN_LOG_GAP:
                    stats["rejected_small_gap"] += 1
                    continue
                if len(aa) > MAX_DIFF_ATOMS or len(ab) > MAX_DIFF_ATOMS:
                    stats["rejected_too_broad"] += 1
                    continue
                # One record per (compound-pair, core). The same two compounds
                # can share more than one core; keep the first so a pair is not
                # counted twice in the test's denominator.
                lo, hi = sorted((ra["smiles"], rb["smiles"]))
                tag = (lo, hi, core)
                if tag in seen:
                    stats["duplicate_pair_core"] += 1
                    continue
                seen.add(tag)
                # more_potent is recorded explicitly: the model selection rule
                # needs a direction, and deriving it later from y invites a
                # sign slip.
                pairs.append({
                    "core": core,
                    "gap": gap,
                    "a": {"smiles": ra["smiles"], "y": ra["y"],
                          "atoms": sorted(aa)},
                    "b": {"smiles": rb["smiles"], "y": rb["y"],
                          "atoms": sorted(ab)},
                    "more_potent": "a" if ra["y"] > rb["y"] else "b",
                })
    return pairs, stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    key = {"preregistration": "results/PREREGISTRATION_cliff.md",
           "min_log_gap": MIN_LOG_GAP,
           "max_diff_atoms": MAX_DIFF_ATOMS,
           "min_core_atoms": _mmp.MIN_CORE_ATOMS,
           "targets": {}}
    total_pairs = total_cmpds = 0
    print(f"{'target':20s} {'cmpds':>6s} {'pairs':>7s} {'distinct':>9s} "
          f"{'med gap':>8s}")
    for t in TARGETS:
        path = os.path.join(args.data_dir, f"{t}.csv")
        if not os.path.exists(path):
            print(f"{t:20s} MISSING -- logged and skipped, not fatal")
            key["targets"][t] = {"error": "file not found"}
            continue
        rows, bad_y = load_target(path)
        pairs, stats = build_pairs(rows)
        cmpds = {p[side]["smiles"] for p in pairs for side in ("a", "b")}
        gaps = sorted(p["gap"] for p in pairs)
        key["targets"][t] = {
            "n_compounds": len(rows), "unusable_y": bad_y,
            "n_pairs": len(pairs), "n_distinct_compounds": len(cmpds),
            "median_gap": gaps[len(gaps) // 2] if gaps else None,
            "max_gap": gaps[-1] if gaps else None,
            "stats": stats, "pairs": pairs,
        }
        total_pairs += len(pairs)
        total_cmpds += len(cmpds)
        print(f"{t:20s} {len(rows):6d} {len(pairs):7d} {len(cmpds):9d} "
              f"{(gaps[len(gaps)//2] if gaps else 0):8.2f}")

    key["total_pairs"] = total_pairs
    key["total_distinct_compounds_summed"] = total_cmpds
    opener = gzip.open if args.out.endswith(".gz") else open
    with opener(args.out, "wt") as fh:
        json.dump(key, fh, indent=1, sort_keys=True)
    print(f"\n{total_pairs} pairs over {len(TARGETS)} targets -> {args.out}")
    if total_pairs == 0:
        print("NO PAIRS. Recorded as a negative result; the thresholds stand "
              "as pre-registered and are not relaxed to produce a key.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
