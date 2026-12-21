"""The matched-pair atom key.

The thing most worth pinning is the atom-index mapping: every label in the key
is an atom index into a molecule, so an off-by-one or a dummy-atom leak would
produce a key that looks entirely plausible and is wrong everywhere. Unlike the
two bugs below, that failure would NOT announce itself with an impossible
number.

The two bugs that did announce themselves, and are pinned here:

* `FragmentOnBonds` isotope-labels one attachment dummy from the atom index it
  replaced, so the core SMILES of molecules that genuinely share a core differ
  (`[1*]C` against `[7*]C`) and the cores fail to match. First run: 24,460
  pairs where the scope had measured 72,527.
* the conflict count was `positives & (tested - positives)`, empty by
  construction, so every endpoint reported 0 conflicts. The true count turned
  out to be around 18 per keyed molecule, which is what condemned the first
  labelling rule.
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from rdkit import Chem

REPO = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location(
        "mmp_key", REPO / "scripts" / "mmp_key.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["mmp_key"] = mod
    spec.loader.exec_module(mod)
    return mod


SERIES = ["CCOc1ccc(C(=O)NC)cc1",
          "CCCOc1ccc(C(=O)NC)cc1",
          "COc1ccc(C(=O)NC)cc1",
          "CC(C)Oc1ccc(C(=O)NC)cc1"]


def _rows(smiles, values=True):
    out = []
    for i, s in enumerate(smiles):
        m = Chem.MolFromSmiles(s)
        out.append({"smiles": s, "split": "train",
                    "heavy": m.GetNumHeavyAtoms(),
                    "values": {"LogD": float(i)} if values else {}})
    return out


# --- the atom indices are the key, so they are checked hardest ---------------

def test_every_rationale_index_is_inside_its_molecule():
    m = _mod()
    for smi in SERIES:
        n = Chem.MolFromSmiles(smi).GetNumHeavyAtoms()
        for _core, var, _cn in m.cuts(smi):
            assert var, "an empty variable fragment is not a cut"
            assert all(0 <= i < n for i in var), (
                f"index outside {smi} ({n} heavy atoms): {sorted(var)}")


def test_no_dummy_atom_leaks_into_a_rationale():
    """FragmentOnBonds appends dummies past the original atom count; any index
    at or beyond it is an attachment marker, not a real atom."""
    m = _mod()
    for smi in SERIES:
        n = Chem.MolFromSmiles(smi).GetNumHeavyAtoms()
        for _core, var, _cn in m.cuts(smi):
            assert max(var) < n


def test_the_two_sides_of_a_cut_partition_the_molecule():
    """Core size plus variable size must equal the molecule: an atom cannot be
    in both sides or in neither."""
    m = _mod()
    for smi in SERIES:
        n = Chem.MolFromSmiles(smi).GetNumHeavyAtoms()
        for _core, var, core_n in m.cuts(smi):
            assert core_n + len(var) == n


def test_the_rationale_atoms_are_the_substituent_not_the_scaffold():
    """On ethoxy-vs-methoxy the varying atoms must be the alkyl carbons, never
    the amide or the ring. Checked by element and by ring membership rather
    than by index, so it survives a canonicalisation change."""
    m = _mod()
    smi = "CCOc1ccc(C(=O)NC)cc1"
    mol = Chem.MolFromSmiles(smi)
    # The smallest cut that leaves a >=8-atom core: the ethyl group.
    smallest = min(m.cuts(smi), key=lambda c: len(c[1]))
    atoms = [mol.GetAtomWithIdx(i) for i in smallest[1]]
    assert all(not a.IsInRing() for a in atoms), (
        "a ring atom cannot be the varying substituent of the smallest cut")
    assert all(a.GetSymbol() == "C" for a in atoms)


# --- the dummy-label bug ------------------------------------------------------

def test_molecules_sharing_a_core_produce_the_same_core_key():
    """The regression for the isotope bug. Two molecules differing only in an
    alkoxy chain must agree on at least one core key."""
    m = _mod()
    a = {k for k, _v, _c in m.cuts("CCOc1ccc(C(=O)NC)cc1")}
    b = {k for k, _v, _c in m.cuts("CCCOc1ccc(C(=O)NC)cc1")}
    assert a & b, (
        "no shared core key; FragmentOnBonds must be called with "
        "dummyLabels=[(0, 0)] or the attachment isotope makes identical cores "
        "compare unequal")


def test_no_core_key_carries_an_isotope_label():
    m = _mod()
    for smi in SERIES:
        for core, _v, _c in m.cuts(smi):
            assert "[1*]" not in core and "[2*]" not in core, core


def test_the_whole_series_pairs_up():
    m = _mod()
    K = m.build(_rows(SERIES))
    assert K["n_pairs"] >= len(SERIES) - 1, (
        f"a congeneric series of {len(SERIES)} produced {K['n_pairs']} pairs")


# --- the labelling rule --------------------------------------------------------

def test_the_rate_thresholds_straddle_the_base_rate():
    """Positive must be enrichment and negative must be depletion relative to
    the base rate the large-change quantile creates, or the labels mean
    nothing."""
    m = _mod()
    base = 1 - m.LARGE_CHANGE_QUANTILE
    assert m.NEGATIVE_RATE < base < m.POSITIVE_RATE


def test_an_ambiguous_atom_is_excluded_from_both_classes():
    m = _mod()
    K = m.build(_rows(SERIES))
    for v in K["endpoints"].values():
        for mol in v.get("molecules", {}).values():
            overlap = set(mol["positive_atoms"]) & set(mol["negative_atoms"])
            assert not overlap, f"atom in both classes: {sorted(overlap)}"


def test_a_keyed_molecule_has_both_classes():
    """A per-molecule AUROC is undefined with one class present."""
    m = _mod()
    K = m.build(_rows(SERIES))
    for v in K["endpoints"].values():
        for mol in v.get("molecules", {}).values():
            assert mol["positive_atoms"] and mol["negative_atoms"]


def test_the_policy_records_that_the_first_rule_was_rejected():
    """The degenerate rule must stay documented, not be silently replaced."""
    m = _mod()
    src = (REPO / "scripts" / "mmp_key.py").read_text()
    assert m.CONFLICT_POLICY == "rate_with_ambiguous_class"
    assert "degenerate" in src.lower()
    assert "positive_wins" in src, (
        "the rejected rule must remain named in the file that replaced it")


# --- the pair-level key ---------------------------------------------------------

def test_the_pair_key_keeps_only_large_change_pairs():
    m = _mod()
    K = m.build(_rows(SERIES))
    for v in K["endpoints"].values():
        for entry in v.get("pair_key", []):
            assert entry["abs_delta"] >= v["large_change_threshold"]


def test_each_pair_entry_carries_a_rationale_for_both_molecules():
    m = _mod()
    K = m.build(_rows(SERIES))
    seen = 0
    for v in K["endpoints"].values():
        for entry in v.get("pair_key", []):
            seen += 1
            assert entry["rationale_i"] and entry["rationale_j"]
            for side in ("i", "j"):
                n = Chem.MolFromSmiles(
                    entry[f"smiles_{side}"]).GetNumHeavyAtoms()
                assert all(0 <= a < n for a in entry[f"rationale_{side}"])
    assert seen, "fixture produced no pair-key entries"


def test_the_two_sides_of_a_pair_are_different_molecules():
    m = _mod()
    K = m.build(_rows(SERIES))
    for v in K["endpoints"].values():
        for entry in v.get("pair_key", []):
            assert entry["smiles_i"] != entry["smiles_j"]


def test_a_pair_needs_both_molecules_measured():
    m = _mod()
    K = m.build(_rows(SERIES, values=False))
    assert all(v["n_pairs"] == 0 for v in K["endpoints"].values())


# --- the committed key ------------------------------------------------------------

def _committed():
    p = REPO / "results" / "mmp_key.json.gz"
    if not p.is_file():
        pytest.skip("key not built yet")
    with gzip.open(p, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def test_the_committed_key_is_pair_level_and_large():
    K = _committed()
    total = sum(v.get("n_pair_key", 0) for v in K["endpoints"].values())
    assert total > 10_000, f"pair-level key has only {total} entries"


def test_the_committed_key_reports_the_rejected_aggregation_too():
    """The collapse is a finding and must stay in the artifact, so nobody
    rediscovers it by building a test on the per-molecule masks."""
    K = _committed()
    agg = sum(v.get("n_molecules", 0) for v in K["endpoints"].values())
    pair = sum(v.get("n_pair_key", 0) for v in K["endpoints"].values())
    assert agg < pair / 100, (
        "the per-molecule aggregation is expected to collapse; if it no longer "
        "does, MMP_KEY.md's account of why the pair is the unit is stale")


def test_the_committed_note_states_what_is_not_established():
    p = REPO / "results" / "MMP_KEY.md"
    if not p.is_file():
        pytest.skip("key report not written yet")
    t = p.read_text()
    assert "recoverab" in t.lower()
    assert "CrippenLogP was" in t, (
        "the note must say the key being large is not the key being "
        "recoverable, which is the lesson of the first test")
    assert "measured and rejected" in t


# --------------------------------------------------------------------------
# The small summary the paper reads instead of the 45 MB key
# --------------------------------------------------------------------------

def test_the_key_summary_matches_the_committed_key():
    """The manuscript quotes the summary, so it must not drift from the key.
    Recomputing it from the committed key must reproduce the counts."""
    import gzip
    import json
    from pathlib import Path

    from scripts.mmp_key_summary import summarise

    repo = Path(__file__).resolve().parents[1]
    committed = json.loads((repo / "results" / "mmp_key_summary.json").read_text())
    with gzip.open(repo / "results" / "mmp_key.json.gz", "rt",
                   encoding="utf-8") as fh:
        got = summarise(json.load(fh))
    assert got["n_pair_key_total"] == committed["n_pair_key_total"]
    assert got["n_endpoints"] == committed["n_endpoints"]
    assert got["n_molecules_total"] == committed["n_molecules_total"]
    for ep, v in got["endpoints"].items():
        assert committed["endpoints"][ep]["n_pair_key"] == v["n_pair_key"]


def test_the_summary_counts_every_endpoint_the_key_holds():
    import json
    from pathlib import Path
    repo = Path(__file__).resolve().parents[1]
    S = json.loads((repo / "results" / "mmp_key_summary.json").read_text())
    assert S["n_endpoints"] == len(S["endpoints"]) == 9
    assert sum(v["n_pair_key"] for v in S["endpoints"].values()) == \
        S["n_pair_key_total"]


def test_the_summary_decides_nothing():
    """It is a count over a committed artifact, not a measurement. It must not
    carry a floor, a threshold or a verdict."""
    src = (__import__("pathlib").Path(__file__).resolve().parents[1]
           / "scripts" / "mmp_key_summary.py").read_text()
    for token in ("FLOOR", "recoverable", "outcome", "rho", "p_one_tailed"):
        assert token not in src, f"{token} does not belong in a counting script"
