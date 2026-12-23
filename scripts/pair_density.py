"""Measure pair density for a candidate corpus, before committing to it.

`results/CHEMBL_AZ_PROBE.md` found that record count is the wrong thing to
screen a matched-pair corpus on. What decides whether a key can label atoms is
how congeneric the compounds are -- how many matched pairs each compound
takes part in. The project's own key yields about twelve pairs per compound;
an AstraZeneca corporate-collection release yields about one, and labels
almost nothing despite a comparable compound count.

This script measures that number. It is deliberately cheap: it runs the same
single-acyclic-cut enumeration the real key builder uses
(`scripts/mmp_key.py`'s `cuts`), counts pairs, and stops. No values, no
thresholds, no training. Running it on a candidate costs minutes and can save
a day.

The bands below are calibrated on the two corpora whose outcome is known,
counting UNIQUE MOLECULE PAIRS (the key's own ``n_pairs`` counts pairs per
cut, so it runs higher and its ratios are not comparable to these):

  OpenADMET      7.05 pairs/compound -> 24 labelled molecules on LogD
  AstraZeneca    1.53               ->  2 labelled molecules

So the dividing line sits between those, not at the round number first
guessed here. Density is necessary and not sufficient: the pairs must also
disagree enough in the measured value to mark an atom, which is why anything
above the floor still has to have a key built and its labelled molecules
counted.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def _cuts_fn():
    spec = importlib.util.spec_from_file_location(
        "_mmpkey", REPO / "scripts" / "mmp_key.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.cuts


def density(smiles: list[str], cuts) -> dict:
    """Pairs, compounds, and the ratio that decides whether to go on."""
    index: dict[str, list[tuple[int, frozenset[int]]]] = defaultdict(list)
    parsed = 0
    for i, smi in enumerate(smiles):
        got = cuts(smi)
        if got:
            parsed += 1
        for key, var, _core_n in got:
            index[key].append((i, var))

    pairs: set[tuple[int, int]] = set()
    for members in index.values():
        if len(members) < 2:
            continue
        for x in range(len(members)):
            for y in range(x + 1, len(members)):
                ia, _ = members[x]
                ib, _ = members[y]
                if ia != ib:
                    pairs.add((ia, ib) if ia < ib else (ib, ia))

    n = len(smiles)
    return {"compounds": n, "cuttable": parsed, "cores": len(index),
            "pairs": len(pairs),
            "pairs_per_compound": round(len(pairs) / max(n, 1), 2)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", type=Path, help="candidate corpus")
    ap.add_argument("--column", default="SMILES")
    ap.add_argument("--label", default=None)
    args = ap.parse_args(argv)

    smiles: list[str] = []
    seen: set[str] = set()
    with args.csv.open() as fh:
        for rec in csv.DictReader(fh):
            s = rec.get(args.column)
            if isinstance(s, str) and s and s not in seen:
                seen.add(s)
                smiles.append(s)

    d = density(smiles, _cuts_fn())
    name = args.label or args.csv.name
    print(f"{name}")
    for k in ("compounds", "cuttable", "cores", "pairs", "pairs_per_compound"):
        print(f"  {k:20} {d[k]}")
    ppc = d["pairs_per_compound"]
    # Calibrated, not guessed: see the module docstring.
    verdict = ("below the AstraZeneca corpus, which labelled 2 molecules"
               if ppc < 1.5 else
               "between the two known corpora -- build a key and count"
               if ppc < 5 else
               "at or above OpenADMET, which labelled 24 -- worth a key")
    print(f"  verdict              {verdict}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
