"""Fetch the AstraZeneca single-protocol ADME assays from ChEMBL.

Why these three. The matched-pair key needs compounds measured on ONE
protocol, because a pair differing by a single substituent is only a
controlled comparison if both halves were measured the same way. ChEMBL's bulk
volume is the wrong thing to count for that: a 5,000-activity sample of LogD
spreads over 590 assays whose largest holds 153 compounds. The usable shape is
the large single-protocol deposition, and the AstraZeneca ADME release is one.

Each of these is comparable in size to the OpenADMET endpoints this project
already probed, which is the bar they have to clear to be worth training on.

This only downloads and reshapes. Whether a usable key can be built from the
result, and whether that key is recoverable by any attributor, are the next
two questions and are answered by mmp_key.py and mmp_recoverability.py
respectively -- the same instruments used on every endpoint already reported,
so a new endpoint gets no easier test than the old ones did.

Writes one CSV per assay into a directory given on the command line, in the
column shape scripts/mmp_key.py's loader expects (SMILES plus one named
endpoint column), so no new parsing path is introduced.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://www.ebi.ac.uk"

#: assay id -> (endpoint column name, what it measures)
ASSAYS = {
    "CHEMBL3301363": ("AZ LogD7.4", "octan-1-ol/water (pH 7.4) distribution"),
    "CHEMBL3301364": ("AZ Solubility", "solubility in pH 7.4 buffer"),
    "CHEMBL3301370": ("AZ HLM CLint", "intrinsic clearance, human liver "
                                      "microsomes"),
}


def fetch(assay: str, pause: float = 0.2) -> list[dict]:
    """Every activity for one assay, following the API's own pagination."""
    url = (f"{BASE}/chembl/api/data/activity?assay_chembl_id={assay}"
           f"&format=json&limit=1000")
    out: list[dict] = []
    while url:
        for attempt in range(4):
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    page = json.load(r)
                break
            except (urllib.error.URLError, TimeoutError) as exc:
                if attempt == 3:
                    raise
                print(f"    retry {attempt + 1} after {type(exc).__name__}")
                time.sleep(2 ** attempt)
        out.extend(page["activities"])
        nxt = page["page_meta"].get("next")
        url = BASE + nxt if nxt else None
        time.sleep(pause)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True,
                    help="directory to write the CSVs into")
    # The CSVs are too large and too licence-encumbered to commit, so the
    # compound counts the manuscript quotes from them had no artifact behind
    # them and were typed by hand -- the same gap that let three numbers in the
    # congeneric-search paragraph go four to ten times wrong. This writes the
    # counts alone, which are facts about the query rather than the data, so
    # paper/figs/make_tables.py can generate them instead.
    ap.add_argument("--manifest", type=Path, default=None,
                    help="write per-assay usable-compound counts as JSON")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict] = {"version": 1, "assays": {}}

    for assay, (column, what) in ASSAYS.items():
        print(f"{assay}  {column}  ({what})")
        acts = fetch(assay)
        rows, dropped = [], 0
        seen: dict[str, float] = {}
        for a in acts:
            smi, val = a.get("canonical_smiles"), a.get("standard_value")
            if not smi or val is None:
                dropped += 1
                continue
            # A censored measurement ("<", ">") is not a value we can take a
            # difference of, and a matched pair is entirely about differences.
            if a.get("standard_relation") not in (None, "=", ""):
                dropped += 1
                continue
            try:
                v = float(val)
            except (TypeError, ValueError):
                dropped += 1
                continue
            # One compound can appear twice in a deposition. Averaging would
            # invent a value no instrument reported, so the first is kept and
            # the duplicate counted.
            if smi in seen:
                dropped += 1
                continue
            seen[smi] = v
            rows.append({"SMILES": smi, column: v})

        path = args.out / f"{assay}.csv"
        with path.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["SMILES", column])
            w.writeheader()
            w.writerows(rows)
        print(f"    {len(acts)} activities -> {len(rows)} usable rows "
              f"({dropped} dropped), wrote {path}")
        manifest["assays"][assay] = {
            "label": column, "endpoint": what,
            "activities": len(acts), "usable_compounds": len(rows),
            "dropped": dropped,
        }

    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
