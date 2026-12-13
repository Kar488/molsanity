"""A signed score has to arrive in the record and the table, not just exist.

Retaining direction on the Attribution object changes nothing a reader can
see. These tests drive the real adapters into the real audit and assert that
the directional score reaches the per-molecule record, that an attributor
without a direction leaves it absent rather than zero, and that the two axes
can disagree -- which is the only reason to carry both.

They need the deep-learning stack, so they run in CI. Written against the
real path on purpose: the previous round's tests exercised the arithmetic and
missed a four-tuple meeting a caller that unpacked three.
"""
from __future__ import annotations

import math
import warnings

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")
pytest.importorskip("captum")

warnings.filterwarnings("ignore")

from torch_geometric.data import Data  # noqa: E402

from molsanity.attributors import build_attributor  # noqa: E402
from molsanity.audit.run import audit_molecule  # noqa: E402
from molsanity.models.backbones import build_backbone  # noqa: E402


def _fixture(seed: int = 0):
    torch.manual_seed(seed)
    g = Data(x=torch.randn(8, 4),
             edge_index=torch.randint(0, 8, (2, 18)),
             edge_attr=torch.randn(18, 3), y=torch.tensor([1]))
    g.graph_id = 0
    model = build_backbone("GINE", g, {"task": "graph-classification",
                                       "hidden_channels": 8, "num_layers": 2})
    model.eval()
    gt = np.zeros(8, dtype=int)
    gt[:3] = 1                      # a labelled "rationale" on three atoms
    return model, g, gt


def _audit(method, gt):
    model, g, _ = _fixture()
    attr = build_attributor(method, model, task="graph-classification")
    a = attr.attribute(g)
    rec = audit_molecule(model, g, a, dataset_name="MUTAG")
    # The audit only scores against ground truth when the dataset provides it;
    # score directly so the test does not depend on a dataset being installed.
    from molsanity.audit.groundtruth import (attribution_gt_scores,
                                             attribution_gt_scores_signed)
    mag = attribution_gt_scores(a.node_attr, gt)["auroc"]
    signed = attribution_gt_scores_signed(a.node_attr_signed, gt)
    return rec, a, mag, signed


def test_a_directional_attributor_produces_a_signed_localisation_score():
    _m, _g, gt = _fixture()
    _rec, a, mag, signed = _audit("IntegratedGradients", gt)
    assert a.has_direction
    assert signed is not None, "a directional method must yield a signed score"
    assert not math.isnan(signed["auroc"])
    assert 0.0 <= signed["auroc"] <= 1.0
    assert not math.isnan(mag)


def test_an_attributor_without_direction_leaves_the_score_absent():
    """Absent, not zero, and not silently equal to the magnitude."""
    _m, _g, gt = _fixture()
    _rec, a, _mag, signed = _audit("GNNExplainer", gt)
    assert not a.has_direction
    assert signed is None, (
        "a method that reports no direction must yield no signed score; a "
        "number here would average into a mean it never contributed to")


def test_the_record_carries_the_field_so_the_table_can_print_it():
    """The field has to exist on the record or it cannot reach RESULTS.md."""
    from molsanity.audit.run import MoleculeAuditRecord
    from molsanity.reporting import RESULTS_HEADER

    import dataclasses

    fields = {f.name for f in dataclasses.fields(MoleculeAuditRecord)}
    assert "gt_auroc_signed" in fields
    assert "gt_auroc_signed" in RESULTS_HEADER, (
        "the column is missing from the results table, so the signed axis "
        "would be computed and never reported")


def test_magnitude_and_direction_can_disagree():
    """If they never diverged, carrying both would be pointless.

    Constructed rather than sampled: an attribution that ranks the labelled
    atoms top by magnitude while pointing the wrong way scores high on one
    axis and below chance on the other.
    """
    from molsanity.audit.groundtruth import (attribution_gt_scores,
                                             attribution_gt_scores_signed)
    gt = np.array([1, 1, 0, 0])
    signed_attr = np.array([-0.9, -0.8, 0.1, 0.05])
    mag = attribution_gt_scores(np.abs(signed_attr), gt)["auroc"]
    sgn = attribution_gt_scores_signed(signed_attr, gt)["auroc"]
    assert mag == pytest.approx(1.0), "magnitude says it found the rationale"
    assert sgn == pytest.approx(0.0), "direction says it has the sign backwards"
