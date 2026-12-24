"""The four answer-key checks, each tested on a key engineered to fail it.

A check that has never been shown to fire is not a check. Every test below
builds a key that fails exactly one of the four and asserts that the report
says so, plus a key that passes and must not be flagged.
"""
from __future__ import annotations

import numpy as np
import pytest

from molsanity.audit.suitability import (
    STRUCTURAL_BASELINES,
    check_readable,
    check_resolution,
    check_structural_baselines,
    suitability_report,
)


class _G:
    """A minimal stand-in for a PyG graph: num_nodes and edge_index."""

    def __init__(self, n: int, edges: list[tuple[int, int]]):
        self.num_nodes = n
        both = [(a, b) for a, b in edges] + [(b, a) for a, b in edges]
        self.edge_index = np.array([[a for a, _ in both],
                                    [b for _, b in both]], dtype=int)


def _ring_with_tail(n_ring: int = 6, n_tail: int = 3) -> _G:
    edges = [(i, (i + 1) % n_ring) for i in range(n_ring)]
    prev = 0
    for k in range(n_ring, n_ring + n_tail):
        edges.append((prev, k))
        prev = k
    return _G(n_ring + n_tail, edges)


def _tail_mask(g: _G, n_ring: int = 6) -> np.ndarray:
    m = np.zeros(g.num_nodes, dtype=int)
    m[n_ring:] = 1
    return m


# ------------------------------------------------------------------- check 1

def test_check_one_counts_a_degenerate_mask_rather_than_dropping_it():
    """An all-zero mask is an undefined AUROC, not a zero score."""
    g = _ring_with_tail()
    good = _tail_mask(g)
    r = check_readable([g, g, g], [good, np.zeros(g.num_nodes, dtype=int),
                                   np.ones(g.num_nodes, dtype=int)])
    assert r["graphs"] == 3
    assert r["usable"] == 1
    assert r["all_zero_mask"] == 1
    assert r["all_one_mask"] == 1


def test_check_one_catches_a_misaligned_mask():
    """The failure mode that silently scores the wrong atoms."""
    g = _ring_with_tail()
    r = check_readable([g], [np.ones(g.num_nodes + 4, dtype=int)])
    assert r["wrong_length"] == 1
    assert r["usable"] == 0


def test_check_one_catches_a_non_binary_mask():
    g = _ring_with_tail()
    m = np.zeros(g.num_nodes, dtype=int)
    m[0] = 3
    assert check_readable([g], [m])["non_binary"] == 1


# ------------------------------------------------------------------- check 2

def test_check_two_reports_that_nothing_resolves():
    """A corpus can be large and name no atom; that must read as such."""
    g = _ring_with_tail()
    r = check_resolution([g, g], [np.zeros(g.num_nodes, dtype=int)] * 2)
    assert r["resolved_graphs"] == 0
    assert "resolves" in r["note"]


def test_check_two_measures_how_specific_the_key_is():
    g = _ring_with_tail()
    r = check_resolution([g], [_tail_mask(g)], max_atoms=3)
    assert r["resolved_graphs"] == 1
    assert r["median_atoms_labelled"] == 3.0
    assert r["within_threshold"] == 1


# ------------------------------------------------------------------- check 3

def test_check_three_absent_is_unknown_and_says_so():
    """Not running the model check must never read as having passed it."""
    g = _ring_with_tail()
    rep = suitability_report("t", [g], [_tail_mask(g)], model=None).to_dict()
    mu = rep["check_3_model_use"]
    assert mu["attempted"] is False
    assert "UNKNOWN" in mu["note"]


# ------------------------------------------------------------------- check 4

def test_check_four_fires_on_a_key_a_trivial_ranking_answers():
    """A key marking the far end of a long tail is answered by geometry alone.

    The tail is long and only its outermost atoms are labelled: a shorter tail
    puts its first atom at ring-like eccentricity and the separation is real
    but modest, which is a fact about that graph rather than about the check.
    """
    g = _ring_with_tail(n_ring=6, n_tail=6)
    m = np.zeros(g.num_nodes, dtype=int)
    m[-2:] = 1  # the two outermost atoms
    r = check_structural_baselines([g] * 30, [m] * 30)
    per = r["baselines"]["peripherality"]
    cen = r["baselines"]["centrality"]
    # Well clear of chance, with the exact value limited by ties in
    # eccentricity rather than by the check. The bar is set where it is to
    # test that the check fires, not to pin a particular graph's arithmetic.
    assert per["mean_auroc"] > 0.8
    assert per["excludes_chance"]
    assert per["mean_auroc"] > cen["mean_auroc"]
    # Inverse rankings must sum to 1, or the AUROC is folding their signs.
    assert per["mean_auroc"] + cen["mean_auroc"] == pytest.approx(1.0, abs=1e-9)


def test_check_four_control_lands_at_chance_and_is_reported():
    g = _ring_with_tail()
    r = check_structural_baselines([g] * 300, [_tail_mask(g)] * 300)
    assert r["baselines"]["random"]["mean_auroc"] == pytest.approx(0.5, abs=0.05)
    assert r["control_at_chance"] is True
    assert "note" not in r


def test_every_structural_baseline_is_non_negative():
    """A signed baseline would be folded by the magnitude-ranking AUROC."""
    from molsanity.audit.suitability import _structural_scores

    g = _ring_with_tail()
    rng = np.random.default_rng(0)
    for b in STRUCTURAL_BASELINES:
        s = _structural_scores(g, b, rng)
        assert s.shape == (g.num_nodes,), b
        assert (s >= 0).all(), b


def test_check_four_survives_disconnected_fragments():
    """Salt forms appear as separate components and must not raise."""
    g = _G(5, [(0, 1), (1, 2)])
    m = np.array([0, 0, 0, 1, 1])
    r = check_structural_baselines([g] * 5, [m] * 5)
    assert r["baselines"]["peripherality"]["n"] == 5


# ------------------------------------------------------------- the whole suite

def test_the_report_refuses_to_pass_a_key_nothing_can_be_scored_against():
    g = _ring_with_tail()
    rep = suitability_report("empty", [g], [np.zeros(g.num_nodes, dtype=int)])
    assert any("failed suitability check" in n for n in rep.notes)


def test_the_report_returns_measurements_not_verdicts():
    """Thresholds drawn from four keys would be invented, not derived.

    If a future change adds a pass/fail field, this fails and the change has
    to be argued for explicitly rather than slipped in.
    """
    g = _ring_with_tail()
    d = suitability_report("t", [g] * 5, [_tail_mask(g)] * 5).to_dict()
    flat = repr(d).lower()
    for banned in ("'pass'", "'fail'", "passed': true", "verdict"):
        assert banned not in flat, banned
    assert d["suitability_version"] >= 1
