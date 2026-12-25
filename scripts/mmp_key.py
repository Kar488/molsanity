#!/usr/bin/env python3
"""Build a per-atom ground-truth key from matched molecular pairs.

`scripts/mmp_scope.py` established the yield. This builds the thing itself: for
each endpoint, a per-molecule set of atom labels derived from laboratory
measurements rather than from a formula.

## Why the atom indices are computed here and not taken from `rdMMPA`

`rdMMPA.FragmentMol` returns fragments as SMILES with `[*:1]` attachment
points. SMILES carry no atom indices, and recovering them by substructure match
is ambiguous whenever a fragment occurs more than once. This module therefore
breaks the bonds itself, which gives the atom index sets directly and makes the
mapping exact rather than inferred.

## The labelling rule, and the assumption it refuses to make

The obvious rule -- changed atoms positive, core atoms negative -- embeds a
claim that does not follow from the chemistry. In a matched pair the changed
atoms *caused* the measured difference; it does **not** follow that the
constant core is irrelevant to the property. The core may be essential and
simply not varied. Labelling it negative asserts something no measurement in
the pair supports.

So this key labels only atoms that were **actually tested**:

* **positive** -- the atom sat in the variable fragment of at least one pair
  whose measured change on this endpoint was large;
* **negative** -- the atom sat in the variable fragment of at least one pair on
  this endpoint, and in no such pair was the change large. It was varied, and
  varying it did not move the property;
* **unlabelled** -- the atom was never in a variable fragment for this
  endpoint. Nothing was measured about it, so it is excluded from scoring
  rather than counted as a negative.

That third category is the point. A key that silently converts "never tested"
into "not important" is how an answer key comes to look valid while being
unrecoverable, which is exactly what happened to CrippenLogP: the test ran to
completion against a target no attributor could recover. Excluding untested
atoms costs coverage and buys a label that means what it says.

An atom implicated by one pair and exonerated by another is positive: evidence
that varying it moved the endpoint is not cancelled by a pair in which it did
not. `CONFLICT_POLICY` records this and `n_conflicts` reports how often it
happened, because a key whose labels mostly rest on conflicts is a weak key
however it resolves them.

## "Large"

`LARGE_CHANGE_QUANTILE` of the endpoint's own `|delta|` distribution over its
qualifying pairs. Distribution-free on purpose: KSOL and the clearance
endpoints span orders of magnitude, so a standard deviation on the raw scale is
dominated by a tail and a log transform would be a modelling choice smuggled
into a ground-truth definition. A quantile needs neither.

Usage::

    python scripts/mmp_key.py --out artifacts/mmp_key
"""
from __future__ import annotations

import argparse
import gzip
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")

DATA = Path("/home/user/msdata/openadmet")

ENDPOINTS = ["LogD", "KSOL", "HLM CLint", "MLM CLint",
             "Caco-2 Permeability Papp A>B", "Caco-2 Permeability Efflux",
             "MPPB", "MBPB", "MGMB"]

#: Bounds carried over from the scope unchanged, so the key is built on exactly
#: the pair population that was measured. Changing them here would make the
#: scope's yield figures describe a different thing.
MAX_VARIABLE_FRACTION = 1 / 3
MAX_VARIABLE_FRAGMENT_ATOMS = 13
MIN_CORE_ATOMS = 8

#: What counts as the endpoint having moved. See the module docstring.
LARGE_CHANGE_QUANTILE = 0.75

#: How a conflicted atom is resolved -- an atom that sat in the variable
#: fragment of both large-change and small-change pairs.
#:
#: The obvious rule -- `positive_wins`, under which an atom implicated by any
#: large-change pair is positive -- was tried first and **degenerates**. An
#: atom varied across dozens of pairs will almost always appear in at least one
#: such pair, so almost every tested atom
#: becomes positive: on LogD that rule produced roughly 18 conflicted atoms per
#: keyed molecule, more atoms than most of these molecules have, and the
#: negative class survived only on atoms that happened never to be conflicted.
#: A key whose labels are decided by that much conflict is not measuring what
#: it claims to.
#:
#: Replaced by a RATE rule. Large-change pairs are the top
#: `1 - LARGE_CHANGE_QUANTILE` of each endpoint's own delta distribution, so an
#: atom carrying no signal should sit at that base rate by construction. An
#: atom is positive when its own large-change rate is clearly enriched above
#: that base, negative when clearly depleted, and **unlabelled when neither** --
#: which is the honest label for a genuinely conflicted atom, and keeps it out
#: of the scoring rather than forcing it into a class.
#:
#: This definition was chosen after observing the first rule degenerate, which
#: is a researcher degree of freedom and is disclosed as one. It is legitimate
#: here because it is a property of the KEY and no attribution has been scored
#: against it: nothing about any attributor, any coefficient or any detector has
#: been computed. It is fixed and committed before any such test, which is the
#: same discipline Amendment 1 imposed after CrippenLogP.
CONFLICT_POLICY = "rate_with_ambiguous_class"

#: Positive when at least this fraction of an atom's pairs were large-change.
#: Twice the 0.25 base rate.
POSITIVE_RATE = 0.50

#: Negative when at most this fraction were. Well below the base rate, so a
#: negative means "varied repeatedly and moved the endpoint less often than
#: chance", not merely "not positive".
NEGATIVE_RATE = 0.10

#: An atom needs this many pairs before either rate is believable. Below it a
#: single large-change pair would set the rate to 1.0.
MIN_ATOM_PAIRS = 4

#: A molecule contributes to an endpoint's key only if this many of its atoms
#: carry a label; below that the AUROC on it is dominated by which atoms
#: happened to be tested.
MIN_LABELLED_ATOMS = 4

#: Both classes must be present or the per-molecule AUROC is undefined.
MIN_PER_CLASS = 1


def load() -> list[dict]:
    import pandas as pd

    rows: list[dict] = []
    for name in ("train", "test"):
        path = DATA / f"expansion_data_{name}.csv"
        if not path.is_file():
            raise FileNotFoundError(f"{path} is absent")
        for rec in pd.read_csv(path).to_dict("records"):
            smi = rec.get("SMILES")
            if not isinstance(smi, str) or not smi:
                continue
            rows.append({
                "smiles": smi,
                "split": name,
                "values": {e: float(rec[e]) for e in ENDPOINTS
                           if e in rec and rec[e] == rec[e]},
            })
    return rows


def cuts(smiles: str) -> list[tuple[str, frozenset[int], int]]:
    """Every single acyclic cut of one molecule.

    Returns (core key, variable atom indices, core atom count). The core key is
    the canonical SMILES of the core side with its attachment point marked, so
    two molecules sharing a core produce the same string.
    """
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return []
    n_heavy = mol.GetNumHeavyAtoms()
    out: list[tuple[str, frozenset[int], int]] = []
    for bond in mol.GetBonds():
        if bond.GetBondType() != Chem.BondType.SINGLE or bond.IsInRing():
            continue
        a, b = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        # dummyLabels is not optional. By default FragmentOnBonds labels one
        # attachment dummy with an isotope taken from the atom index it
        # replaced, so the core SMILES of two molecules that genuinely share a
        # core differ ([1*]C versus [7*]C) and the cores fail to match. The
        # first run of this script found 24,460 pairs where the scope had
        # measured 72,527 -- the keys matched only when the attachment atom
        # happened to carry the same index in both molecules.
        frag = Chem.FragmentOnBonds(mol, [bond.GetIdx()], addDummies=True,
                                    dummyLabels=[(0, 0)])
        try:
            pieces = Chem.GetMolFrags(frag, asMols=True, sanitizeFrags=False)
            idx_groups = Chem.GetMolFrags(frag)
        except Exception:  # noqa: BLE001
            continue
        if len(pieces) != 2:
            continue
        # FragmentOnBonds appends dummy atoms, so an index beyond the original
        # atom count is an attachment marker and not part of the molecule.
        groups = [frozenset(i for i in g if i < n_heavy) for g in idx_groups]
        if any(not g for g in groups):
            continue
        big, small = sorted(groups, key=len, reverse=True)
        if len(big) < MIN_CORE_ATOMS:
            continue
        if len(small) > MAX_VARIABLE_FRAGMENT_ATOMS:
            continue
        if len(small) / n_heavy > MAX_VARIABLE_FRACTION:
            continue
        # Canonical SMILES of the core side, dummy retained as the attachment.
        core_piece = pieces[0] if groups[0] == big else pieces[1]
        try:
            key = Chem.MolToSmiles(core_piece)
        except Exception:  # noqa: BLE001
            continue
        if not key:
            continue
        out.append((key, small, len(big)))
        del a, b
    return out


def build(rows: list[dict]) -> dict:
    """Index by core, pair within core, then label atoms per endpoint."""
    index: dict[str, list[tuple[int, frozenset[int]]]] = defaultdict(list)
    for i, row in enumerate(rows):
        mol = Chem.MolFromSmiles(row["smiles"])
        row["heavy"] = 0 if mol is None else mol.GetNumHeavyAtoms()
        for key, var, _core_n in cuts(row["smiles"]):
            index[key].append((i, var))

    # One row per unordered molecule pair, keeping the cut with the smallest
    # variable part, as in the scope.
    best: dict[tuple[int, int], dict] = {}
    for key, members in index.items():
        if len(members) < 2:
            continue
        for x in range(len(members)):
            for y in range(x + 1, len(members)):
                ia, va = members[x]
                ib, vb = members[y]
                if ia == ib or va == vb:
                    continue
                pk = (ia, ib) if ia < ib else (ib, ia)
                frac = max(len(va) / max(rows[ia]["heavy"], 1),
                           len(vb) / max(rows[ib]["heavy"], 1))
                cand = {"i": ia, "j": ib, "core": key,
                        "var_i": va, "var_j": vb, "frac": frac}
                if ia > ib:
                    cand["var_i"], cand["var_j"] = vb, va
                prev = best.get(pk)
                if prev is None or frac < prev["frac"]:
                    best[pk] = cand
    prs = list(best.values())

    # Per endpoint: the large-change threshold, then the atom labels.
    key_out: dict[str, dict] = {}
    for e in ENDPOINTS:
        usable = []
        for p in prs:
            vi = rows[p["i"]]["values"].get(e)
            vj = rows[p["j"]]["values"].get(e)
            if vi is None or vj is None:
                continue
            usable.append((p, abs(vi - vj)))
        if not usable:
            key_out[e] = {"n_pairs": 0, "molecules": {}}
            continue
        deltas = sorted(d for _, d in usable)
        cut_at = deltas[min(len(deltas) - 1,
                            int(LARGE_CHANGE_QUANTILE * len(deltas)))]

        # Per (molecule, atom): how many pairs varied it, and how many of those
        # moved the endpoint a lot. The rate of the second over the first is
        # what the label is read from.
        n_pairs_at: dict[int, dict[int, int]] = defaultdict(
            lambda: defaultdict(int))
        n_large_at: dict[int, dict[int, int]] = defaultdict(
            lambda: defaultdict(int))
        n_large = 0
        for p, d in usable:
            large = d >= cut_at
            n_large += int(large)
            for mol_i, var in ((p["i"], p["var_i"]), (p["j"], p["var_j"])):
                for atom in var:
                    n_pairs_at[mol_i][atom] += 1
                    if large:
                        n_large_at[mol_i][atom] += 1
        tested = {m: set(d) for m, d in n_pairs_at.items()}

        molecules: dict[str, dict] = {}
        n_ambiguous = 0
        n_too_few_pairs = 0
        for mol_i, tested_atoms in tested.items():
            positives: set[int] = set()
            negatives: set[int] = set()
            for atom in tested_atoms:
                n = n_pairs_at[mol_i][atom]
                if n < MIN_ATOM_PAIRS:
                    n_too_few_pairs += 1
                    continue
                rate = n_large_at[mol_i][atom] / n
                if rate >= POSITIVE_RATE:
                    positives.add(atom)
                elif rate <= NEGATIVE_RATE:
                    negatives.add(atom)
                else:
                    # Varied often enough to judge, and the judgement is "not
                    # clear". Excluded, not forced into a class.
                    n_ambiguous += 1
            if len(positives) + len(negatives) < MIN_LABELLED_ATOMS:
                continue
            if (len(positives) < MIN_PER_CLASS
                    or len(negatives) < MIN_PER_CLASS):
                continue
            molecules[rows[mol_i]["smiles"]] = {
                "split": rows[mol_i]["split"],
                "positive_atoms": sorted(positives),
                "negative_atoms": sorted(negatives),
                "n_heavy": rows[mol_i]["heavy"],
            }
        # The pair-level key. This is the unit the chemistry actually supports:
        # a pair says "swapping THIS substituent moved the endpoint", and the
        # changed atoms are that pair's rationale. Aggregating those statements
        # into a per-molecule atom mask is what collapses (see below), so the
        # pair is kept as the unit and emitted in full.
        pair_key = []
        for p, d in usable:
            if d < cut_at:
                continue
            pair_key.append({
                "smiles_i": rows[p["i"]]["smiles"],
                "smiles_j": rows[p["j"]]["smiles"],
                "split_i": rows[p["i"]]["split"],
                "split_j": rows[p["j"]]["split"],
                "rationale_i": sorted(p["var_i"]),
                "rationale_j": sorted(p["var_j"]),
                "abs_delta": d,
                "core": p["core"],
            })

        key_out[e] = {
            "n_pairs": len(usable),
            "pair_key": pair_key,
            "n_pair_key": len(pair_key),
            "n_large_change_pairs": n_large,
            "large_change_threshold": cut_at,
            "abs_delta_median": st.median(deltas),
            "n_molecules": len(molecules),
            "n_atoms_ambiguous": n_ambiguous,
            "n_atoms_too_few_pairs": n_too_few_pairs,
            "n_atoms_positive": sum(
                len(v["positive_atoms"]) for v in molecules.values()),
            "n_atoms_negative": sum(
                len(v["negative_atoms"]) for v in molecules.values()),
            "molecules": molecules,
        }
    return {
        "max_variable_fraction": MAX_VARIABLE_FRACTION,
        "max_variable_fragment_atoms": MAX_VARIABLE_FRAGMENT_ATOMS,
        "min_core_atoms": MIN_CORE_ATOMS,
        "large_change_quantile": LARGE_CHANGE_QUANTILE,
        "conflict_policy": CONFLICT_POLICY,
        "positive_rate": POSITIVE_RATE,
        "negative_rate": NEGATIVE_RATE,
        "min_atom_pairs": MIN_ATOM_PAIRS,
        "min_labelled_atoms": MIN_LABELLED_ATOMS,
        "n_molecules_total": len(rows),
        "n_pairs": len(prs),
        "endpoints": key_out,
    }


def report(K: dict) -> str:
    L = ["# Matched-pair atom key", "",
         "Per-atom ground truth derived from laboratory measurements on "
         "matched molecular pairs. Atoms never varied on an endpoint are "
         "**unlabelled**, not negative: nothing was measured about them, and a "
         "key that converts untested into unimportant is how an answer key "
         "comes to look valid while being unrecoverable.", "",
         f"* Molecules read: **{K['n_molecules_total']}**",
         f"* Matched pairs: **{K['n_pairs']}**",
         f"* Large change: top "
         f"**{1 - K['large_change_quantile']:.0%}** of each endpoint's own "
         f"|delta| distribution", "",
         f"* Labels: positive at a large-change rate >= "
         f"**{K['positive_rate']:.0%}**, negative at <= "
         f"**{K['negative_rate']:.0%}**, against a base rate of "
         f"**{1 - K['large_change_quantile']:.0%}**; atoms between the two are "
         f"ambiguous and excluded, as are atoms varied in fewer than "
         f"**{K['min_atom_pairs']}** pairs", "",
         "", "## The key, at pair level", "",
         "One entry per large-change pair: the two molecules and, for each, "
         "the atoms whose swap moved the endpoint. This is the unit the "
         "chemistry supports.", "",
         "| endpoint | usable pairs | pair-level key entries | "
         "molecules aggregated | pos atoms | neg atoms | ambiguous atoms |",
         "|---|---|---|---|---|---|---|"]
    for e, v in K["endpoints"].items():
        if not v["n_pairs"]:
            L.append(f"| {e} | 0 | -- | 0 | -- | -- | -- |")
            continue
        L.append(f"| {e} | {v['n_pairs']} | **{v['n_pair_key']}** | "
                 f"{v['n_molecules']} | {v['n_atoms_positive']} | "
                 f"{v['n_atoms_negative']} | {v['n_atoms_ambiguous']} |")
    L.append("")
    tot = sum(v.get("n_molecules", 0) for v in K["endpoints"].values())
    pk = sum(v.get("n_pair_key", 0) for v in K["endpoints"].values())
    L.append(f"**Pair-level key: {pk} entries across "
             f"{sum(1 for v in K['endpoints'].values() if v.get('n_pair_key'))}"
             f" endpoints.** Per-molecule aggregation yields only {tot} "
             f"molecule-endpoint keys and is reported as measured and "
             f"rejected, not as the key.")
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--markdown", type=Path, default=None)
    args = ap.parse_args(argv)
    K = build(load())
    text = report(K)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        blob = json.dumps(K, indent=2, sort_keys=True) + "\n"
        # The pair key is tens of megabytes of SMILES; a .gz suffix writes it
        # compressed rather than adding that to an already large repository.
        if args.json.suffix == ".gz":
            with gzip.open(args.json, "wt", encoding="utf-8") as fh:
                fh.write(blob)
        else:
            args.json.write_text(blob, encoding="utf-8")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
