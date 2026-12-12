"""The manuscript's notation describes a quantity the code never produces.

Section 3 defines the motif score over ``a^+_v = max(a_v, 0)`` and uses
``a^+`` again for the salient set, the Gini coefficient and the top-20% mass.
That notation says attributions are signed and the positive part is taken.

They are not signed. ``_unpack_masks`` takes ``.abs()`` of the node mask and
sums over the feature dimension before anything downstream sees it, so every
attribution reaching the audit is already non-negative and ``max(a, 0)`` is
the identity. Four separate downstream clips restate it.

The consequences are not only notational. The regression negative result is
attributed to clipping the attribution, which cannot be what happened; the
mis-specification was on the occlusion side, where a signed prediction shift
was compared against a magnitude-ranked attribution. And an attributor that
correctly marks a motif as strongly inhibitory is scored identically to one
that marks it strongly promoting, so "inhibitory" is not a thing this audit
can currently observe at all.

These tests fix the fact in place so the correction cannot drift, and will
fail the moment signed attributions are actually retained -- at which point
the notation becomes true and the prose should change back.
"""
from __future__ import annotations

import numpy as np
import pytest

from molsanity.audit.motifs import MotifDecomposition, motif_scores


def _decomp(motifs):
    try:
        return MotifDecomposition(motifs=motifs)
    except TypeError:
        d = MotifDecomposition.__new__(MotifDecomposition)
        object.__setattr__(d, "motifs", motifs)
        return d


def test_taking_the_positive_part_is_a_no_op_on_what_the_pipeline_produces():
    """``max(a, 0)`` cannot change a vector that is already non-negative."""
    a = np.array([0.0, 0.2, 0.9, 0.35])
    assert np.array_equal(np.clip(a, 0, None), a)
    d = _decomp([[0, 1], [2, 3]])
    assert np.allclose(motif_scores(a, d), motif_scores(np.clip(a, 0, None), d))


def test_a_signed_attribution_would_change_the_motif_score():
    """Shows the notation is not merely redundant: it describes another result.

    If signs were retained, an inhibitory motif would score negative and rank
    below an irrelevant one. Today both arrive as magnitudes and rank together,
    so the distinction the notation implies is unobservable.
    """
    signed = np.array([0.6, -0.6, 0.05, 0.05])
    d = _decomp([[0, 1], [2, 3]])
    signed_scores = motif_scores(signed, d)
    magnitude_scores = motif_scores(np.abs(signed), d)
    assert signed_scores[0] == pytest.approx(0.0)
    assert magnitude_scores[0] == pytest.approx(1.2)
    assert signed_scores[0] < signed_scores[1], "inhibitory motif ranks below noise"
    assert magnitude_scores[0] > magnitude_scores[1], "magnitudes rank it top"


def test_the_extraction_step_discards_sign():
    """Pins the line the correction is about. Needs torch, so CI enforces it."""
    pytest.importorskip("torch")
    import inspect

    from molsanity.attributors import base

    src = inspect.getsource(base._unpack_masks)
    assert ".abs()" in src, (
        "sign is no longer discarded at extraction; the a^+ notation in "
        "Section 3 may now be accurate and the correction should be revisited")
