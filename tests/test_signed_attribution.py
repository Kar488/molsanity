"""Direction is retained alongside magnitude, not instead of it.

Every audit statistic computed so far is defined on the magnitude, and the
manuscript's figures, tables and 31785 committed records are magnitude based.
Redefining the primary quantity would invalidate them with nothing failing, so
the signed arrays are additive: the existing axis is untouched and a
directional one becomes available.

That distinction decides what has to be re-run. Adding the axis does not
invalidate the committed sweep. Computing anything *on* the new axis does,
because the records store summary statistics rather than the attributions.
"""
from __future__ import annotations

import numpy as np
import pytest

from molsanity.attributors._arrays import magnitude_and_sign


def test_magnitude_is_unchanged_by_retaining_sign():
    """The committed numbers must not move. This is the guard for that."""
    raw = [[0.5, -0.5], [-0.2, 0.0], [0.3, 0.1]]
    mag, _signed = magnitude_and_sign(raw)
    assert np.allclose(mag, [1.0, 0.2, 0.4]), (
        "magnitude is each feature's absolute contribution summed, as before")
    assert (mag >= 0).all()


def test_sign_survives_feature_summation():
    """Two features pulling opposite ways must cancel on the signed axis."""
    mag, signed = magnitude_and_sign([[0.5, -0.5], [-0.2, 0.0], [0.3, 0.1]])
    assert np.allclose(signed, [0.0, -0.2, 0.4])
    assert signed[0] == 0.0 and mag[0] == 1.0, (
        "node 0 is strongly attributed and nets to zero direction; the axes "
        "must disagree here or the signed one adds nothing")


def test_a_one_dimensional_mask_keeps_its_sign():
    """Edge masks have no feature dimension; they must not be absolutised."""
    mag, signed = magnitude_and_sign([0.4, -0.6, 0.1])
    assert np.allclose(mag, [0.4, 0.6, 0.1])
    assert np.allclose(signed, [0.4, -0.6, 0.1])


def test_absolutising_before_summing_cannot_be_undone():
    """Why this had to be fixed at extraction rather than downstream.

    Two different signed vectors give the same magnitude, so no downstream
    statistic could have recovered the direction from what was stored.
    """
    a, _ = magnitude_and_sign([[0.5, -0.5]])
    b, _ = magnitude_and_sign([[0.5, 0.5]])
    assert np.allclose(a, b)
    _, sa = magnitude_and_sign([[0.5, -0.5]])
    _, sb = magnitude_and_sign([[0.5, 0.5]])
    assert not np.allclose(sa, sb)


def test_an_attributor_with_no_direction_reports_none_rather_than_zero():
    """SubgraphX returns a membership mask. Absent is not the same as zero."""
    pytest.importorskip("torch")
    from molsanity.attributors.base import Attribution

    a = Attribution(graph_id=0, node_attr=np.array([1.0, 0.0]))
    assert not a.has_direction
    assert a.node_attr_signed is None


# --- the contract the glue got wrong -------------------------------------

def test_unpack_masks_returns_exactly_four_values():
    """The bug that would have crashed the rerun.

    A four-tuple met a caller unpacking three. Every gradient-family and
    GNNExplainer cell would have raised ValueError on its first attribution.
    Nothing caught it because the tests exercised the arithmetic directly and
    never the contract between the two.
    """
    from molsanity.attributors._arrays import unpack_masks

    out = unpack_masks([[0.5, -0.5], [0.1, 0.1]], [0.3, -0.2], num_nodes=2)
    assert len(out) == 4, f"arity changed to {len(out)}; the caller unpacks 4"
    node_mag, edge_mag, node_signed, edge_signed = out
    assert np.allclose(node_mag, [1.0, 0.2])
    assert np.allclose(node_signed, [0.0, 0.2])
    assert np.allclose(edge_mag, [0.3, 0.2])
    assert np.allclose(edge_signed, [0.3, -0.2])


def test_a_mask_that_was_never_produced_stays_none():
    """Absent is not zero.

    Returning zeros for a missing mask would put the attributor on the signed
    axis reporting "no direction", which is a measurement it never made.
    """
    from molsanity.attributors._arrays import unpack_masks

    node_mag, edge_mag, node_signed, edge_signed = unpack_masks(
        None, None, num_nodes=3)
    assert np.allclose(node_mag, [0.0, 0.0, 0.0]), "magnitude keeps its shape"
    assert node_signed is None and edge_signed is None
    assert edge_mag is None


def test_pgexplainer_does_not_claim_a_direction_it_did_not_measure():
    """Its mask ranks bonds by importance; it does not say up or down.

    Keeping the raw values and calling them signed would assert a direction
    the method never computed, and a missing mask would have been reported as
    a measured zero.
    """
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "molsanity" / "attributors"
           / "pg_explainer.py").read_text()
    assert "node_attr_signed=None" in src, (
        "PGExplainer reports a direction again; its edge mask must be shown "
        "to carry one before that claim is made")
