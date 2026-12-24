"""Audit the activity-cliff key before it is used to score anything.

Pre-registration 5's key nearly went into service misread: its labelled atoms
mirrored background composition and most annotation groups were disconnected,
which at face value said the indices did not align. They did, for a reason
specific to that key. The lesson kept here is that a key is checked before use,
not after a result looks wrong.

Four structural checks must pass exactly (any failure is fatal, not a warning):
every atom index addresses a real atom; a point change is a connected set; the
two members of a pair are not the same molecule; every SMILES parses.

The fifth check is diagnostic rather than pass/fail. If labelled atoms were
misaligned, their element distribution would look like a random draw from the
molecule -- that is, like background. A distribution that differs from
background in a chemically coherent direction is evidence the indices are
right.
"""
from __future__ import annotations

import argparse
import gzip
import json

from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")


def audit(path: str) -> dict:
    K = json.load(gzip.open(path, "rt") if path.endswith(".gz") else open(path))
    out = {"records": 0, "unparseable": 0, "out_of_range": 0,
           "disconnected": 0, "identical_members": 0,
           "labelled_elements": {}, "background_elements": {}}
    for _t, d in K["targets"].items():
        for p in d.get("pairs", []):
            if p["a"]["smiles"] == p["b"]["smiles"]:
                out["identical_members"] += 1
            for side in ("a", "b"):
                out["records"] += 1
                m = Chem.MolFromSmiles(p[side]["smiles"])
                if m is None:
                    out["unparseable"] += 1
                    continue
                idx = p[side]["atoms"]
                if any(i < 0 or i >= m.GetNumAtoms() for i in idx):
                    out["out_of_range"] += 1
                    continue
                if len(idx) > 1:
                    bonds = sum(1 for b in m.GetBonds()
                                if b.GetBeginAtomIdx() in idx
                                and b.GetEndAtomIdx() in idx)
                    if bonds < len(idx) - 1:
                        out["disconnected"] += 1
                for i in idx:
                    s = m.GetAtomWithIdx(i).GetSymbol()
                    out["labelled_elements"][s] = \
                        out["labelled_elements"].get(s, 0) + 1
                for a in m.GetAtoms():
                    s = a.GetSymbol()
                    out["background_elements"][s] = \
                        out["background_elements"].get(s, 0) + 1
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--key", default="results/cliff_key.json.gz")
    ap.add_argument("--json")
    args = ap.parse_args(argv)
    r = audit(args.key)

    print(f"records checked: {r['records']}")
    fatal = {k: r[k] for k in
             ("unparseable", "out_of_range", "identical_members")}
    for k, v in fatal.items():
        print(f"  {k:20s}: {v}")
    print(f"  {'disconnected':20s}: {r['disconnected']}")

    tl = sum(r["labelled_elements"].values())
    tb = sum(r["background_elements"].values())
    print("\nelement composition, labelled vs background:")
    for s in sorted(r["labelled_elements"], key=lambda x: -r["labelled_elements"][x])[:8]:
        print(f"  {s:2s} labelled {r['labelled_elements'][s]/tl*100:5.1f}%   "
              f"background {r['background_elements'].get(s, 0)/tb*100:5.1f}%")

    if args.json:
        with open(args.json, "w") as fh:
            json.dump(r, fh, indent=2, sort_keys=True)

    bad = [k for k, v in fatal.items() if v]
    if bad or r["disconnected"]:
        print(f"\nAUDIT FAILED: {bad or 'disconnected atom sets'}")
        return 1
    print("\nAUDIT PASSED: indices align, point changes are connected, "
          "no pair is degenerate.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
