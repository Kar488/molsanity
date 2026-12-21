"""The matched-pair scope, and the two bugs that made its first two runs wrong.

Both were silent in the sense that the script completed and printed a table.
Neither was silent in the sense that the number was obviously impossible, which
is the only reason they were caught:

* run 1 reported **0 pairs** over 7,608 lead-optimisation molecules, because
  `rdMMPA.FragmentMol` with one cut returns an empty core and puts both pieces
  in the chains string, and the code read the empty core as the variable part;
* run 2 reported an **identical count before and after** applying the
  variable-fraction bound, because taking the larger piece as the core makes the
  variable part at most half by construction, so a 50% bound excludes nothing --
  and with no effective bound a lone benzene ring is a shared "core" and "both
  of these contain a phenyl" is a matched pair.

A scope that overstates yield by an order of magnitude would have licensed
committing compute to a programme on a false premise, so these are pinned.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location(
        "mmp_scope", REPO / "scripts" / "mmp_scope.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["mmp_scope"] = mod
    spec.loader.exec_module(mod)
    return mod


def _rows(smiles: list[str], value: float | None = 1.0) -> list[dict]:
    return [{"smiles": s, "split": "train",
             "values": ({"LogD": value + i} if value is not None else {})}
            for i, s in enumerate(smiles)]


# A congeneric series: one shared scaffold, four different small substituents.
SERIES = ["CCOc1ccc(C(=O)NC)cc1",
          "CCCOc1ccc(C(=O)NC)cc1",
          "COc1ccc(C(=O)NC)cc1",
          "CC(C)Oc1ccc(C(=O)NC)cc1"]


def test_a_congeneric_series_yields_pairs_at_all():
    """The regression for run 1. Four molecules sharing a scaffold must pair."""
    m = _mod()
    rows = _rows(SERIES)
    idx = m.fragment(rows)
    prs = m.pairs(rows, idx)
    assert prs, (
        "one-cut fragmentation produced no pairs on a congeneric series; "
        "FragmentMol returns ('', 'A.B') for maxCuts=1 and both pieces must be "
        "taken from the chains string")


def test_every_molecule_in_the_series_participates():
    m = _mod()
    rows = _rows(SERIES)
    prs = m.pairs(rows, m.fragment(rows))
    touched = {p["i"] for p in prs} | {p["j"] for p in prs}
    assert touched == set(range(len(SERIES)))


def test_pairs_are_deduplicated_on_the_molecule_pair():
    """Two molecules can share several cores; counting each is inflation."""
    m = _mod()
    rows = _rows(SERIES)
    prs = m.pairs(rows, m.fragment(rows))
    keys = [(min(p["i"], p["j"]), max(p["i"], p["j"])) for p in prs]
    assert len(keys) == len(set(keys))


def test_a_molecule_is_never_paired_with_itself():
    m = _mod()
    rows = _rows(SERIES)
    assert all(p["i"] != p["j"] for p in m.pairs(rows, m.fragment(rows)))


# --- the bound must actually bound -------------------------------------------

def test_the_variable_fraction_bound_is_not_vacuous():
    """The regression for run 2.

    Two molecules sharing only a naphthalene scaffold, carrying large and
    chemically unrelated substituents (a hexyl chain against a benzyl): the
    shared core clears the core floor, but the varying part is over a third of
    each molecule, so the pair must be rejected. A fixture of near-identical
    substituents cannot test this, because the best cut then leaves a tiny
    variable part and the bound is never reached.
    """
    m = _mod()
    rows = _rows(["CCCCCCc1ccc2ccccc2c1", "c1ccccc1Cc1ccc2ccccc2c1"])
    prs = m.pairs(rows, m.fragment(rows))
    assert prs, "fixture produced no pairs at all"
    assert max(p["variable_fraction"] for p in prs) > m.MAX_VARIABLE_FRACTION
    kept = [p for p in prs
            if p["variable_fraction"] <= m.MAX_VARIABLE_FRACTION
            and p["max_var_atoms"] <= m.MAX_VARIABLE_FRAGMENT_ATOMS]
    assert len(kept) < len(prs), "the bound excluded nothing"


def test_the_best_cut_is_kept_not_an_arbitrary_one():
    """Two molecules sharing several cores must be scored by their best cut, so
    the yield does not depend on dict iteration order."""
    m = _mod()
    rows = _rows(["CCCCCCc1ccc2ccccc2c1", "CCCCCCCc1ccc2ccccc2c1"])
    idx = m.fragment(rows)
    prs = m.pairs(rows, idx)
    assert len(prs) == 1, "one molecule pair must yield one row"
    # Every core these two share, scored independently; the kept row must carry
    # the minimum, not whichever came first.
    fracs = []
    for core, members in idx.items():
        ids = {i for i, _ in members}
        if ids != {0, 1}:
            continue
        by = {i: v for i, v in members}
        fa = m._heavy(by[0]) / rows[0]["heavy"]
        fb = m._heavy(by[1]) / rows[1]["heavy"]
        if by[0] != by[1]:
            fracs.append(max(fa, fb))
    assert fracs
    assert prs[0]["variable_fraction"] == pytest.approx(min(fracs))


def test_the_bound_is_measured_against_each_molecules_own_size():
    """A big fragment on a small molecule must not pass by borrowing the other
    molecule's size. The fraction is the worse of the two, not the larger
    fragment over the larger molecule."""
    m = _mod()
    rows = _rows(SERIES)
    for p in m.pairs(rows, m.fragment(rows)):
        fa = m._heavy(p["var_i"]) / rows[p["i"]]["heavy"]
        fb = m._heavy(p["var_j"]) / rows[p["j"]]["heavy"]
        assert p["variable_fraction"] == pytest.approx(max(fa, fb))


def test_a_tiny_core_is_not_a_matched_pair():
    """Two unrelated molecules that merely share a phenyl must not pair."""
    m = _mod()
    rows = _rows(["c1ccccc1CCCCCCCCN", "c1ccccc1OCCCCCCCC(=O)O"])
    prs = [p for p in m.pairs(rows, m.fragment(rows))
           if p["core_atoms"] < m.MIN_CORE_ATOMS]
    assert not prs, "cores below MIN_CORE_ATOMS must be dropped at indexing"


def test_the_core_floor_is_above_a_single_ring():
    floor = _mod().MIN_CORE_ATOMS
    assert floor > 6, "a floor of 6 or less admits a bare benzene ring as core"


# --- the endpoint accounting --------------------------------------------------

def test_a_pair_needs_both_molecules_measured():
    m = _mod()
    rows = _rows(SERIES)
    rows[1]["values"] = {}          # one molecule loses its measurement
    prs = m.pairs(rows, m.fragment(rows))
    m._INDEX = m.fragment(rows)
    S = m.scope(rows, prs)
    involving = sum(1 for p in prs if 1 in (p["i"], p["j"])
                    and p["variable_fraction"] <= m.MAX_VARIABLE_FRACTION
                    and p["max_var_atoms"] <= m.MAX_VARIABLE_FRAGMENT_ATOMS)
    kept = sum(1 for p in prs
               if p["variable_fraction"] <= m.MAX_VARIABLE_FRACTION
               and p["max_var_atoms"] <= m.MAX_VARIABLE_FRAGMENT_ATOMS)
    assert S["per_endpoint"]["LogD"]["n_pairs"] == kept - involving


def test_the_report_states_what_the_bounds_were():
    """A yield figure without its filter is not interpretable."""
    m = _mod()
    rows = _rows(SERIES)
    m._INDEX = m.fragment(rows)
    text = m.report(m.scope(rows, m.pairs(rows, m._INDEX)))
    assert "heavy atoms" in text
    assert "core of at least" in text


# --- the committed scope ------------------------------------------------------

def test_the_committed_scope_declares_its_limits():
    p = REPO / "results" / "MMP_SCOPE.md"
    if not p.is_file():
        pytest.skip("scope not generated yet")
    t = p.read_text()
    # The scope must not read as a green light on its own. The label question
    # is the whole risk and must be on the page with it.
    assert "atoms that caused this difference" in t
    assert "recoverability" in t
    assert "MolLedger" in t


def test_the_committed_scope_matches_the_committed_json():
    import json
    md = REPO / "results" / "MMP_SCOPE.md"
    js = REPO / "results" / "mmp_scope.json"
    if not (md.is_file() and js.is_file()):
        pytest.skip("scope not generated yet")
    S = json.loads(js.read_text())
    assert str(S["n_pairs_kept"]) in md.read_text()
    assert S["n_pairs_kept"] < S["n_pairs_total"], (
        "the bounds removed nothing, which is the run-2 defect")
