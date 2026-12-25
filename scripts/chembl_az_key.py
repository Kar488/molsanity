"""Build a matched-pair key from the AstraZeneca ChEMBL assays, and report it.

This is the gate before any training. The question is not whether ChEMBL has
data -- it plainly does -- but whether these compounds form enough matched
pairs, with a large enough measured change, to label atoms at all. An endpoint
that cannot clear this costs nothing further; one that clears it earns a
recoverability probe, which is the expensive step.

Reuses ``scripts/mmp_key.py``'s own ``build`` so a new endpoint is held to
exactly the pairing rules every reported endpoint was held to: same acyclic
single cut, same variable-fraction cap, same large-change quantile. Nothing
here is a bespoke pipeline for the new data.

Transforms come from ``results/CHEMBL_AZ_TRANSFORM_DECISION.md``, which was
committed before this script ran.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import importlib.util
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

#: file stem -> (column, endpoint name used in the key, log10?)
SOURCES = {
    "CHEMBL3301363": ("AZ LogD7.4", "AZ LogD7.4", False),
    "CHEMBL3301364": ("AZ Solubility", "AZ Solubility", True),
    "CHEMBL3301370": ("AZ HLM CLint", "AZ HLM CLint", True),
}


def _mmp_key_module():
    spec = importlib.util.spec_from_file_location(
        "_mmpkey", REPO / "scripts" / "mmp_key.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rows_from(src: Path) -> list[dict]:
    """One row per compound, in the shape mmp_key.build expects."""
    out: list[dict] = []
    for stem, (column, endpoint, use_log) in SOURCES.items():
        path = src / f"{stem}.csv"
        if not path.is_file():
            print(f"  {path} absent, skipping")
            continue
        n_bad = 0
        for rec in csv.DictReader(path.open()):
            smi = rec.get("SMILES")
            try:
                v = float(rec[column])
            except (TypeError, ValueError, KeyError):
                n_bad += 1
                continue
            if use_log:
                if v <= 0:
                    n_bad += 1
                    continue
                v = math.log10(v)
            out.append({"smiles": smi, "split": "train",
                        "values": {endpoint: v}})
        print(f"  {endpoint:16} {path.name}  rows={len(out)}  bad={n_bad}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    mmp = _mmp_key_module()
    # build() labels atoms for the endpoints named in the module's own
    # ENDPOINTS list, not for whatever a row happens to carry, so the list has
    # to name these three. Everything else about the pairing -- the cut rule,
    # the variable-fraction cap, the large-change quantile -- is left exactly
    # as every reported endpoint had it.
    mmp.ENDPOINTS = [ep for _, ep, _ in SOURCES.values()]
    print(f"endpoints: {mmp.ENDPOINTS}")
    rows = rows_from(args.src)
    print(f"building pairs over {len(rows)} compound rows "
          f"(this is the slow step)")
    key = mmp.build(rows)

    eps = key.get("endpoints", {})
    print("\nper endpoint:")
    summary = {}
    for ep in sorted(eps):
        v = eps[ep]
        n_pairs = v.get("n_pairs") if isinstance(v, dict) else None
        n_lab = v.get("n_labelled_atoms") if isinstance(v, dict) else None
        summary[ep] = v if isinstance(v, dict) else {"raw": v}
        print(f"  {ep:16} {json.dumps(v)[:160]}")
    pk = key.get("pair_key", {})
    print(f"\npair_key entries: {len(pk)}")

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        blob = json.dumps(key, indent=1, sort_keys=True) + "\n"
        if args.json.suffix == ".gz":
            with gzip.open(args.json, "wt", encoding="utf-8") as fh:
                fh.write(blob)
        else:
            args.json.write_text(blob, encoding="utf-8")
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
