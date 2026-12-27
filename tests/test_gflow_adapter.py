"""Tests for the parts of the GFlowExplainer wrapper that can be checked cheaply.

The explainer's own training loop is far too slow to run in a test (see
LIMITATIONS.md: two training graphs did not finish in 28 minutes on the CI-sized
box), so these tests cover the wrapper's safety machinery rather than its scores.
That machinery is the part that would otherwise fail silently or hang.
"""

from __future__ import annotations

import pdb

import pytest
import torch

from molsanity.attributors.gflow_explainer import (
    GFLOWEXPLAINER_VERSION, _PostMortemRefused, _unattended)


def test_unattended_restores_anomaly_flag_and_post_mortem():
    """Upstream turns anomaly detection on globally and never turns it off."""
    before_flag = torch.is_anomaly_enabled()
    before_pm = pdb.post_mortem
    with _unattended():
        assert pdb.post_mortem is not before_pm
    assert torch.is_anomaly_enabled() == before_flag
    assert pdb.post_mortem is before_pm


def test_unattended_restores_on_exception():
    before_flag = torch.is_anomaly_enabled()
    before_pm = pdb.post_mortem
    with pytest.raises(ValueError):
        with _unattended():
            torch.autograd.set_detect_anomaly(True)
            raise ValueError("boom")
    assert torch.is_anomaly_enabled() == before_flag
    assert pdb.post_mortem is before_pm


def test_post_mortem_raises_instead_of_opening_a_debugger():
    """An unattended run must fail, not block on a closed stdin."""
    with _unattended():
        with pytest.raises(_PostMortemRefused):
            pdb.post_mortem(None)


def test_anomaly_flag_is_restored_even_if_upstream_sets_it():
    """The flag upstream sets inside the call does not escape the context."""
    assert not torch.is_anomaly_enabled(), "test needs the flag off to start"
    with _unattended():
        torch.autograd.set_detect_anomaly(True)
        assert torch.is_anomaly_enabled()
    assert not torch.is_anomaly_enabled()


def test_version_is_recorded():
    assert isinstance(GFLOWEXPLAINER_VERSION, int)
    assert GFLOWEXPLAINER_VERSION >= 1
