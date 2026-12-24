"""Guards on the post hoc key-geometry probe.

The probe's first version reported `centrality` and `peripherality` at the
same AUROC, which is impossible for two rankings that are each other's
inverse. The cause was that the audit's AUROC ranks by magnitude, so negating
a score vector changes nothing. These tests fix both that invariant and the
control that makes the probe interpretable at all.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _probe():
    spec = importlib.util.spec_from_file_location(
        "key_geometry", ROOT / "scripts" / "key_geometry.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["key_geometry"] = mod
    spec.loader.exec_module(mod)
    return mod


def _ring_with_tail(n_ring: int = 6, n_tail: int = 3):
    """A benzene-like ring with a short chain hanging off atom 0."""
    kg = _probe()
    edges = [(i, (i + 1) % n_ring) for i in range(n_ring)]
    prev = 0
    for k in range(n_ring, n_ring + n_tail):
        edges.append((prev, k))
        prev = k
    return kg, kg._graph(n_ring + n_tail, edges)


def test_centrality_and_peripherality_are_genuine_inverses():
    """Their AUROCs against the same mask must sum to 1.

    This is the invariant the first version of the probe violated. If a future
    change reintroduces a signed score vector, the audit's magnitude-based
    AUROC will collapse the two baselines again and this fails.
    """
    from molsanity.audit.groundtruth import attribution_gt_scores

    kg, g = _ring_with_tail()
    rng = np.random.default_rng(0)
    mask = np.zeros(g.number_of_nodes(), dtype=int)
    mask[-2:] = 1  # the far end of the tail: unambiguously peripheral

    cen = attribution_gt_scores(kg._atom_scores(g, "centrality", rng), mask)
    per = attribution_gt_scores(kg._atom_scores(g, "peripherality", rng), mask)
    assert cen["auroc"] + per["auroc"] == pytest.approx(1.0, abs=1e-9)
    # And the direction must be the obvious one, or the names are backwards.
    assert per["auroc"] > cen["auroc"]


def test_every_baseline_is_non_negative():
    """A negative score would be silently folded by ``minmax_normalise``."""
    kg, g = _ring_with_tail()
    rng = np.random.default_rng(0)
    for name in kg.BASELINES:
        s = kg._atom_scores(g, name, rng)
        assert s.shape == (g.number_of_nodes(),), name
        assert (s >= 0).all(), f"{name} produced a negative score"


def test_in_ring_baseline_identifies_the_ring():
    kg, g = _ring_with_tail(n_ring=6, n_tail=3)
    rng = np.random.default_rng(0)
    s = kg._atom_scores(g, "in_ring", rng)
    assert list(s[:6]) == [1.0] * 6
    assert list(s[6:]) == [0.0] * 3


def test_the_random_control_is_a_control_not_a_baseline():
    """Averaged over many molecules the random ranking must sit at chance.

    Without this the probe cannot be read: a structural baseline below chance
    only means something if an uninformative ranking does not also land there.
    """
    from molsanity.audit.groundtruth import attribution_gt_scores

    kg, g = _ring_with_tail()
    rng = np.random.default_rng(0)
    mask = np.zeros(g.number_of_nodes(), dtype=int)
    mask[-2:] = 1
    aurocs = [attribution_gt_scores(kg._atom_scores(g, "random", rng),
                                    mask)["auroc"] for _ in range(400)]
    assert np.mean(aurocs) == pytest.approx(0.5, abs=0.05)


def test_disconnected_fragments_do_not_crash_the_eccentricity_baselines():
    """Salt forms and counterions appear as separate components."""
    kg = _probe()
    g = kg._graph(5, [(0, 1), (1, 2)])  # atoms 3 and 4 isolated
    rng = np.random.default_rng(0)
    for name in ("centrality", "peripherality"):
        s = kg._atom_scores(g, name, rng)
        assert np.isfinite(s).all(), name


def test_the_probe_records_that_it_is_post_hoc():
    """A post hoc probe that does not say so invites being read as a test."""
    src = (ROOT / "scripts" / "key_geometry.py").read_text()
    assert "POST HOC" in src
    assert "not_a_hypothesis_test" in src
    report = ROOT / "results" / "KEY_GEOMETRY.md"
    if report.exists():
        text = report.read_text()
        assert "Post hoc" in text
        assert "not a hypothesis" in text


def test_the_report_does_not_use_geometry_to_excuse_a_low_score():
    """The probe's conclusion is partly a refutation and must read as one.

    MUTAG's key is more peripheral than either real key and attributions still
    localise it, so geometry is not sufficient to depress a score. If the
    report ever loses that caveat it becomes an excuse instead of a finding.
    """
    report = ROOT / "results" / "KEY_GEOMETRY.md"
    if not report.exists():
        pytest.skip("probe has not been run in this tree")
    text = report.read_text()
    assert "not a licence to" in text
    assert "not sufficient" in text
