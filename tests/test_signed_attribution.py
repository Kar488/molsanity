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
