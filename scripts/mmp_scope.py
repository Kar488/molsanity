#!/usr/bin/env python3
"""Scope a matched-molecular-pair answer key before committing compute to one.

The question this answers is narrow and was asked before any modelling: **does
the OpenADMET expansion set contain enough matched molecular pairs, on enough
endpoints, with large enough measured deltas, to serve as an atom-level ground
truth?**

Why it matters. Every ground-truth axis in this repository rests on a key that
was *asserted* -- planted motifs in generated graphs, or a formula (CrippenLogP)
declaring which atoms contribute. The CrippenLogP pre-registered test ran to
completion and could not be read, because no attributor recovered that key at
all: the target was a difference between two coin-flips. A matched pair is a
different kind of key. Two molecules differ by one substituent; both were
measured in a laboratory; if the endpoint moves, the changed atoms *caused* the
move. The label is an experimental fact rather than a modelling assumption.

This script computes only counts and distributions. It trains nothing, scores
nothing, and takes no position on whether the resulting key is good. It exists
so that the decision to build the key is made against measured yield instead of
optimism, and so that a decision *not* to build it is equally evidenced.

Definitions, fixed here rather than tuned later:

* A **pair** is two molecules that share an identical core after one acyclic
  single-bond cut and differ in the attached fragment. One cut, not several:
  multi-cut pairs change more than one site and the causal attribution of a
  delta to "the changed atoms" gets weaker with every extra cut.
* The pair is **usable on an endpoint** when both molecules carry a measured
  value for it.
* The **variable fraction** of a molecule in a pair is the heavy-atom count of
  its variable fragment over its own heavy-atom count; a pair's variable
  fraction is the larger of its two. `MAX_VARIABLE_FRACTION` bounds it, so that
  the shared core really is most of both molecules.

  This bound is the one that matters, and a vacuous version of it is worse than
  none. Taking the *larger* piece of a one-cut fragmentation as the core makes
  the variable part at most half by construction, so a 50% bound filters
  nothing at all -- the first run of this script reported an identical count
  before and after applying it, which is how that was noticed. Worse, with no
  effective bound a tiny core such as a lone benzene ring matches thousands of
  molecules, and "both of these contain a phenyl" is reported as a matched
  pair. `MAX_VARIABLE_FRAGMENT_ATOMS` caps the substituent in absolute terms
  for the same reason.

Usage::

    python scripts/mmp_scope.py                 # text report
    python scripts/mmp_scope.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import rdMMPA

RDLogger.DisableLog("rdApp.*")

#: Where the OpenADMET expansion CSVs live. Not downloaded here: these are the
#: same files the `openadmet` arm already audits, so the scope is measured on
#: exactly the data a real run would use.
DATA = Path("/home/user/msdata/openadmet")

#: One cut only. See the module docstring.
MAX_CUTS = 1

#: A matched pair whose variable part is more than this fraction of its own
#: molecule is not a substituent change. One third is the conventional MMP
#: choice and makes the shared core at least twice the varying part.
MAX_VARIABLE_FRACTION = 1 / 3

#: Absolute cap on the varying fragment, mmpdb's default. Needed as well as the
#: fraction: on a large molecule a third is still a whole second scaffold.
MAX_VARIABLE_FRAGMENT_ATOMS = 13

#: Minimum heavy atoms in the shared core. Without it a one-atom or single-ring
#: core matches thousands of unrelated molecules and the "pair" means nothing.
MIN_CORE_ATOMS = 8

#: Endpoint columns, in the CSVs' own spelling.
ENDPOINTS = ["LogD", "KSOL", "HLM CLint", "MLM CLint",
             "Caco-2 Permeability Papp A>B", "Caco-2 Permeability Efflux",
             "MPPB", "MBPB", "MGMB"]

#: Deltas are reported against these thresholds. They are not a filter applied
#: here and no claim is made that they are the right ones; they exist so the
#: yield can be read at several strictnesses rather than at one chosen later.
DELTA_QUANTILES = (0.5, 0.75, 0.9)


def load() -> list[dict]:
    """Every molecule with its measured endpoints, train and test pooled.

    Pooled deliberately: this is a question about what the chemistry contains,
    not about a split. Any key built from it would be split afterwards by the
    same rule the rest of the pipeline uses.
    """
    import pandas as pd

    rows: list[dict] = []
    for name in ("train", "test"):
        path = DATA / f"expansion_data_{name}.csv"
        if not path.is_file():
            raise FileNotFoundError(f"{path} is absent")
        df = pd.read_csv(path)
        for rec in df.to_dict("records"):
            smi = rec.get("SMILES")
            if not isinstance(smi, str) or not smi:
                continue
            rows.append({
                "smiles": smi,
                "split": name,
                "values": {e: rec[e] for e in ENDPOINTS
                           if e in rec and rec[e] == rec[e]},
            })
    return rows


def _heavy(smiles: str) -> int:
    m = Chem.MolFromSmiles(smiles)
    return 0 if m is None else m.GetNumHeavyAtoms()


def fragment(rows: list[dict]) -> dict[str, list[tuple[int, str]]]:
    """Index molecules by shared core.

    Returns core SMILES -> [(row index, variable fragment SMILES)]. A molecule
    contributes one entry per distinct cut, so it can appear under many cores;
    that is the point, since each core is a different question about which
    substituent varies.
    """
    index: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for i, row in enumerate(rows):
        mol = Chem.MolFromSmiles(row["smiles"])
        if mol is None:
            continue
        row["heavy"] = mol.GetNumHeavyAtoms()
        try:
            frags = rdMMPA.FragmentMol(mol, maxCuts=MAX_CUTS,
                                       resultsAsMols=False)
        except Exception:  # noqa: BLE001
            continue
        for core, chains in frags:
            # With maxCuts=1 RDKit returns core='' and puts BOTH pieces in
            # `chains`, dot-separated: ('', 'CCO[*:1].CNC(=O)c1ccc([*:1])cc1').
            # An earlier version of this function read the empty core as the
            # variable part and silently discarded every fragmentation, which
            # reported 0 pairs on 7,608 lead-optimisation molecules -- a number
            # that is obviously wrong rather than subtly wrong, which is the
            # only reason it was caught. Split the chains instead and let the
            # larger piece be the core.
            pieces = [p for p in chains.split(".") if p]
            if len(pieces) != 2:
                continue
            pieces.sort(key=_heavy, reverse=True)
            key, var = pieces
            if not key or not var:
                continue
            if _heavy(key) < MIN_CORE_ATOMS:
                continue
            index[key].append((i, var))
    return index


def pairs(rows: list[dict],
          index: dict[str, list[tuple[int, str]]]) -> list[dict]:
    """Every distinct molecule pair sharing a core, with its variable parts.

    Deduplicated on the unordered molecule pair: two molecules can share more
    than one core, and counting that twice would inflate the yield this script
    exists to measure honestly.
    """
    # Keyed by the unordered molecule pair, keeping the cut with the SMALLEST
    # variable fraction rather than whichever core happened to be visited
    # first. Two molecules often share several cores; a pair is a matched pair
    # if some valid cut makes it one, and taking an arbitrary cut made the
    # variable-fraction bound depend on dict iteration order.
    best: dict[tuple[int, int], dict] = {}
    for core, members in index.items():
        if len(members) < 2:
            continue
        for a in range(len(members)):
            for b in range(a + 1, len(members)):
                ia, va = members[a]
                ib, vb = members[b]
                if ia == ib or va == vb:
                    continue
                key = (ia, ib) if ia < ib else (ib, ia)
                ha, hb = _heavy(va), _heavy(vb)
                # Each molecule's variable part measured against ITS OWN size,
                # then the worse of the two. Measuring the larger fragment
                # against the larger molecule lets a big fragment on a small
                # molecule pass by borrowing the other molecule's size.
                fa = ha / rows[ia]["heavy"] if rows[ia].get("heavy") else 1.0
                fb = hb / rows[ib]["heavy"] if rows[ib].get("heavy") else 1.0
                cand = {
                    "i": ia, "j": ib, "core": core,
                    "var_i": va, "var_j": vb,
                    "variable_fraction": max(fa, fb),
                    "max_var_atoms": max(ha, hb),
                    "core_atoms": _heavy(core),
                }
                prev = best.get(key)
                if (prev is None
                        or cand["variable_fraction"]
                        < prev["variable_fraction"]):
                    best[key] = cand
    return list(best.values())


def scope(rows: list[dict], prs: list[dict]) -> dict:
    kept = [p for p in prs
            if p["variable_fraction"] <= MAX_VARIABLE_FRACTION
            and p["max_var_atoms"] <= MAX_VARIABLE_FRAGMENT_ATOMS]
    per_endpoint: dict[str, dict] = {}
    for e in ENDPOINTS:
        deltas = []
        for p in kept:
            vi = rows[p["i"]]["values"].get(e)
            vj = rows[p["j"]]["values"].get(e)
            if vi is None or vj is None:
                continue
            deltas.append(abs(float(vi) - float(vj)))
        d = sorted(deltas)
        entry: dict = {"n_pairs": len(d)}
        if d:
            entry["abs_delta_median"] = st.median(d)
            entry["abs_delta_max"] = d[-1]
            for q in DELTA_QUANTILES:
                k = min(len(d) - 1, int(q * len(d)))
                entry[f"abs_delta_q{int(q * 100)}"] = d[k]
            # How many pairs clear each quantile of the endpoint's own spread.
            vals = [float(v) for r in rows
                    if (v := r["values"].get(e)) is not None]
            entry["endpoint_sd"] = st.pstdev(vals) if len(vals) > 1 else None
            if entry["endpoint_sd"]:
                for mult in (0.5, 1.0):
                    entry[f"n_pairs_over_{mult}sd"] = sum(
                        1 for x in d if x > mult * entry["endpoint_sd"])
        per_endpoint[e] = entry
    frac = sorted(p["variable_fraction"] for p in prs)
    return {
        "n_molecules": len(rows),
        "n_molecules_with_any_endpoint": sum(1 for r in rows if r["values"]),
        "n_cores_with_two_or_more": sum(
            1 for v in _INDEX.values() if len(v) >= 2) if _INDEX else None,
        "n_pairs_total": len(prs),
        "n_pairs_kept": len(kept),
        "n_distinct_molecules_in_kept_pairs": len(
            {p["i"] for p in kept} | {p["j"] for p in kept}),
        "core_atoms_median": st.median([p["core_atoms"] for p in kept])
            if kept else None,
        "max_variable_fraction": MAX_VARIABLE_FRACTION,
        "max_variable_fragment_atoms": MAX_VARIABLE_FRAGMENT_ATOMS,
        "min_core_atoms": MIN_CORE_ATOMS,
        "max_cuts": MAX_CUTS,
        "variable_fraction_median": st.median(frac) if frac else None,
        "per_endpoint": per_endpoint,
        "n_pairs_usable_any_endpoint": sum(
            1 for p in kept
            if any(rows[p["i"]]["values"].get(e) is not None
                   and rows[p["j"]]["values"].get(e) is not None
                   for e in ENDPOINTS)),
    }


_INDEX: dict = {}


def report(S: dict) -> str:
    L = ["# Matched-molecular-pair scope on the OpenADMET expansion set", "",
         "Counts only. Nothing here is a result about attribution quality; it "
         "is the yield a matched-pair answer key could be built from, measured "
         "before any compute was committed to building one.", "",
         f"* Molecules: **{S['n_molecules']}** "
         f"({S['n_molecules_with_any_endpoint']} with at least one measured "
         f"endpoint)",
         f"* Pairs sharing a core after {S['max_cuts']} cut: "
         f"**{S['n_pairs_total']}**",
         f"* After bounding the variable part at "
         f"{S['max_variable_fraction']:.0%} of its own molecule and "
         f"{S['max_variable_fragment_atoms']} heavy atoms, with a core of at "
         f"least {S['min_core_atoms']}: **{S['n_pairs_kept']}** over "
         f"**{S['n_distinct_molecules_in_kept_pairs']}** distinct molecules "
         f"(median core {S['core_atoms_median']:.0f} heavy atoms)",
         f"* Of those, usable on at least one endpoint (both molecules "
         f"measured): **{S['n_pairs_usable_any_endpoint']}**", "",
         "## Pairs per endpoint", "",
         "| endpoint | usable pairs | median abs delta | 90th pct | "
         "endpoint SD | pairs > 1 SD |",
         "|---|---|---|---|---|---|"]
    for e, v in S["per_endpoint"].items():
        if not v["n_pairs"]:
            L.append(f"| {e} | 0 | -- | -- | -- | -- |")
            continue
        sd = v.get("endpoint_sd")
        L.append(
            f"| {e} | {v['n_pairs']} | {v['abs_delta_median']:.3g} | "
            f"{v.get('abs_delta_q90', float('nan')):.3g} | "
            + (f"{sd:.3g} | " if sd else "-- | ")
            + (f"{v.get('n_pairs_over_1.0sd', 0)} |" if sd else "-- |"))
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    global _INDEX
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--markdown", type=Path, default=None)
    args = ap.parse_args(argv)

    rows = load()
    _INDEX = fragment(rows)
    prs = pairs(rows, _INDEX)
    S = scope(rows, prs)
    text = report(S)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(S, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
