#!/usr/bin/env python3
"""Counts over the committed matched-pair key, as a small JSON.

`results/mmp_key.json.gz` is 1.1 MB compressed and 45 MB expanded. The paper's
table generator must not pay that on every build, and `MMP_KEY.md` is prose, so
the numbers the manuscript quotes come from here: one pass over the key, a few
counts, written to `results/mmp_key_summary.json`.

Derived entirely from the committed key. It measures nothing new and decides
nothing; re-running it on the same key must reproduce it byte for byte.

Usage::

    python scripts/mmp_key_summary.py --key results/mmp_key.json.gz \\
        --json results/mmp_key_summary.json
"""
from __future__ import annotations

import argparse
import gzip
import json
import statistics as st
from pathlib import Path


def summarise(key: dict) -> dict:
    out: dict = {"endpoints": {}}
    total_pairs = 0
    total_entries = 0
    mols: set[str] = set()
    for name, ep in sorted(key["endpoints"].items()):
        pk = ep["pair_key"]
        smis = {e[f"smiles_{s}"] for e in pk for s in ("i", "j")}
        sizes = [len(e[f"rationale_{s}"]) for e in pk for s in ("i", "j")]
        deltas = [e["abs_delta"] for e in pk if e.get("abs_delta") is not None]
        out["endpoints"][name] = {
            "n_pair_key": len(pk),
            "n_molecules": len(smis),
            "rationale_atoms_median": st.median(sizes) if sizes else None,
            "abs_delta_median": st.median(deltas) if deltas else None,
        }
        total_entries += len(pk)
        mols |= smis
    # The pair count the key was built from, as the key itself records it.
    for field in ("n_pairs", "n_matched_pairs", "pairs"):
        if isinstance(key.get(field), int):
            total_pairs = key[field]
            break
    out["n_endpoints"] = len(out["endpoints"])
    out["n_pair_key_total"] = total_entries
    out["n_molecules_total"] = len(mols)
    if total_pairs:
        out["n_matched_pairs"] = total_pairs
    out["key"] = key.get("key_version") or key.get("version")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--key", type=Path, default=Path("results/mmp_key.json.gz"))
    ap.add_argument("--json", type=Path,
                    default=Path("results/mmp_key_summary.json"))
    args = ap.parse_args(argv)
    opener = gzip.open if args.key.suffix == ".gz" else open
    with opener(args.key, "rt", encoding="utf-8") as fh:
        key = json.load(fh)
    out = summarise(key)
    out["source"] = str(args.key)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{out['n_pair_key_total']} pair-key entries over "
          f"{out['n_endpoints']} endpoints, "
          f"{out['n_molecules_total']} distinct molecules "
          f"-> {args.json}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
