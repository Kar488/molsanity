"""Re-derive the congeneric-corpus search from ChEMBL, reproducibly.

The manuscript claims, in the paragraph arguing that congeneric corpora are
abundant rather than scarce, that "sampling three protein targets returned 551,
481 and 413 single-protocol assays, the largest of 574 compounds", and that the
largest "screens at 34 matched pairs per compound". Those numbers were obtained
by a manual search on 2026-12-23. No script produced them, and the source CSV
was never committed, so nothing in the repository could regenerate or check
them -- which is exactly the failure mode the project's first hard rule exists
to prevent, and it is how an unrelated compound count in the same paragraph came
to disagree with itself by 22.

This script replaces the manual search with a recorded query. It is honest about
what it can and cannot settle:

* **Assay counts per target** are exact. ChEMBL reports a total directly, so
  these either reproduce the manuscript or contradict it, and the script says
  which.
* **The largest assay by compound count** needs every binding activity for a
  target, which is tens of thousands of records. The scan is paginated and
  capped; when the cap is hit the result is a lower bound on the maximum, and
  the output marks it ``capped`` rather than quietly reporting a maximum it did
  not establish.
* **Pairs per compound** is computed by the key builder's own cut enumeration,
  reused from ``scripts/pair_density.py``, so the density figure is produced by
  the same code path as every other density in the paper.

"Single-protocol" in the manuscript means one ChEMBL assay, which is by
construction one protocol on one target; the count is therefore a count of
binding assays (``assay_type=B``).

Network use is read-only against the public ChEMBL REST API and needs no
credential.

Usage::

    python scripts/congeneric_search.py --json results/congeneric_search.json \
                                        --markdown
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

CONGENERIC_SEARCH_VERSION = 1

REPO = Path(__file__).resolve().parent.parent
API = "https://www.ebi.ac.uk/chembl/api/data"

# The three targets the manuscript says were sampled, with the counts it
# asserts, so a disagreement is visible in the output rather than inferred.
TARGETS = [
    {"name": "EGFR", "chembl_id": "CHEMBL203", "claimed_assays": 551,
     "claimed_largest_compounds": 225},
    {"name": "VEGFR2", "chembl_id": "CHEMBL279", "claimed_assays": 481,
     "claimed_largest_compounds": 209},
    {"name": "PI3Kalpha", "chembl_id": "CHEMBL4005", "claimed_assays": 413,
     "claimed_largest_compounds": 574},
]

# The assay the manuscript names as the largest, carried separately so its
# density is checked even when the per-target scan is capped.
NAMED_ASSAY = "CHEMBL3706088"
CLAIMED_NAMED_COMPOUNDS = 574
CLAIMED_NAMED_DENSITY = 34.0

PAGE = 1000
DEFAULT_MAX_REQUESTS = 120


def _cuts_fn():
    """Borrow the cut enumeration pair_density.py already resolves."""
    spec = importlib.util.spec_from_file_location(
        "_pair_density", REPO / "scripts" / "pair_density.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _get(path: str, params: dict, retries: int = 4) -> dict:
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    last = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=120) as fh:
                return json.loads(fh.read().decode())
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"ChEMBL request failed after {retries} tries: {url}: {last}")


def count_assays(target_id: str) -> int:
    """Exact count of binding assays on a target."""
    d = _get("assay", {"target_chembl_id": target_id, "assay_type": "B",
                       "format": "json", "limit": 1})
    return int(d["page_meta"]["total_count"])


def largest_assay(target_id: str, max_requests: int) -> dict:
    """Scan binding activities, tallying distinct compounds per assay.

    Returns the assay with the most distinct compounds seen, and whether the
    request cap stopped the scan before the data ran out. A capped scan gives a
    lower bound, not a maximum, and the caller must not round that off.
    """
    per_assay: dict[str, set[str]] = defaultdict(set)
    offset, requests, total = 0, 0, None
    while requests < max_requests:
        d = _get("activity", {
            "target_chembl_id": target_id, "assay_type": "B",
            "only": "assay_chembl_id,molecule_chembl_id",
            "format": "json", "limit": PAGE, "offset": offset})
        requests += 1
        total = int(d["page_meta"]["total_count"])
        rows = d.get("activities", [])
        if not rows:
            break
        for r in rows:
            a, mol = r.get("assay_chembl_id"), r.get("molecule_chembl_id")
            if a and mol:
                per_assay[a].add(mol)
        offset += len(rows)
        if offset >= total:
            break
    capped = total is not None and offset < total
    if not per_assay:
        return {"assay_chembl_id": None, "n_compounds": 0, "capped": capped,
                "activities_scanned": offset, "activities_total": total}
    best = max(per_assay, key=lambda k: len(per_assay[k]))
    return {"assay_chembl_id": best, "n_compounds": len(per_assay[best]),
            "n_assays_seen": len(per_assay), "capped": capped,
            "activities_scanned": offset, "activities_total": total}


def assay_smiles(assay_id: str, max_requests: int = 40) -> list[str]:
    """Distinct canonical SMILES measured in one assay, in first-seen order."""
    out, seen, offset, requests = [], set(), 0, 0
    while requests < max_requests:
        d = _get("activity", {
            "assay_chembl_id": assay_id,
            "only": "canonical_smiles,molecule_chembl_id",
            "format": "json", "limit": PAGE, "offset": offset})
        requests += 1
        total = int(d["page_meta"]["total_count"])
        rows = d.get("activities", [])
        if not rows:
            break
        for r in rows:
            s = r.get("canonical_smiles")
            if isinstance(s, str) and s and s not in seen:
                seen.add(s)
                out.append(s)
        offset += len(rows)
        if offset >= total:
            break
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--max-requests", type=int, default=DEFAULT_MAX_REQUESTS,
                    help="per-target activity page cap for the largest-assay scan")
    args = ap.parse_args(argv)

    pd = _cuts_fn()
    cuts = pd._cuts_fn()

    report: dict = {
        "version": CONGENERIC_SEARCH_VERSION,
        "api": API,
        "targets": [],
        "named_assay": {},
    }

    for t in TARGETS:
        n = count_assays(t["chembl_id"])
        row = {"name": t["name"], "chembl_id": t["chembl_id"],
               "n_binding_assays": n,
               "claimed_assays": t["claimed_assays"],
               "assays_match_manuscript": n == t["claimed_assays"]}
        print(f"{t['name']}: {n} binding assays "
              f"(manuscript says {t['claimed_assays']})", file=sys.stderr)
        row["largest_assay"] = largest_assay(t["chembl_id"], args.max_requests)
        row["claimed_largest_compounds"] = t["claimed_largest_compounds"]
        report["targets"].append(row)

    smi = assay_smiles(NAMED_ASSAY)
    dens = pd.density(smi, cuts) if smi else {}
    report["named_assay"] = {
        "assay_chembl_id": NAMED_ASSAY,
        "n_compounds": len(smi),
        "claimed_compounds": CLAIMED_NAMED_COMPOUNDS,
        "compounds_match_manuscript": len(smi) == CLAIMED_NAMED_COMPOUNDS,
        "density": dens,
        "claimed_density": CLAIMED_NAMED_DENSITY,
    }

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    if args.markdown:
        print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
