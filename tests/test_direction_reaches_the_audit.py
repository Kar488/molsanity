"""Direction has to arrive in the per-molecule record, not just be computable.

``attribution_direction_scores`` existing changes nothing a reader can see.
These tests drive real attributors over a real molecule carrying a real signed
target through the real ``audit_molecule``, and assert the direction fields
land on the record -- and, as importantly, that they stay absent on an arm
with no signed target and for an attributor with no direction.

Written against the path rather than the arithmetic on purpose. Every defect
this project has had in this area was a contract mismatch between two working
components: a four-tuple meeting a three-way unpack, a count named like a
score, a signed channel computed and never carried.
"""
from __future__ import annotations

import math
import warnings

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")
pytest.importorskip("captum")
pytest.importorskip("rdkit")

warnings.filterwarnings("ignore")

from molsanity.attributors import build_attributor  # noqa: E402
from molsanity.audit.run import audit_molecule  # noqa: E402
from molsanity.data.crippen import signed_ground_truth  # noqa: E402
from molsanity.models.backbones import build_backbone  # noqa: E402

# Ibuprofen: a carboxylic acid on an alkylated ring, so the per-atom Crippen
# contributions are of both signs and not concentrated on one atom.
SMILES = "CC(C)Cc1ccc(cc1)C(C)C(=O)O"

#: Every direction field on the record, so a field added later is not silently
#: left unexercised by this file.
DIRECTION_FIELDS = ("dir_sign_agreement", "dir_weighted_sign_agreement",
                    "dir_signed_spearman", "dir_chance",
                    "dir_weighted_chance", "dir_n_scored")


def _graph(seed: int = 0):
    """A real molecule with the signed per-atom target the arm attaches."""
    from rdkit import Chem
    from torch_geometric.utils import from_smiles

    g = from_smiles(SMILES)
    g.x = g.x.float()
    g.edge_attr = g.edge_attr.float()
    mol = Chem.MolFromSmiles(SMILES)
    sgt = signed_ground_truth(mol)
    assert sgt["signs_mixed"], "fixture must have both signs or it tests nothing"
    g.node_gt_signed = torch.tensor(sgt["values"], dtype=torch.float32)
    g.y = torch.tensor([sgt["total"]], dtype=torch.float32)
    g.graph_id = 0

    torch.manual_seed(seed)
    model = build_backbone("GINE", g, {"task": "graph-regression",
                                       "hidden_channels": 8, "num_layers": 2})
    model.eval()
    return model, g


def _audit(method: str, dataset_name: str = "CrippenLogP"):
    model, g = _graph()
    a = build_attributor(method, model, task="graph-regression").attribute(g)
    return audit_molecule(model, g, a, dataset_name=dataset_name,
                          task="graph-regression"), a


def test_a_directional_attributor_lands_direction_scores_on_the_record():
    rec, a = _audit("IntegratedGradients")
    assert a.has_direction
    assert rec.dir_n_scored > 0, (
        "no atom was scored for direction; the signed target did not reach "
        "the audit, whatever the arithmetic does in isolation")
    for f in ("dir_sign_agreement", "dir_weighted_sign_agreement",
              "dir_chance", "dir_weighted_chance"):
        v = getattr(rec, f)
        assert not math.isnan(v), f"{f} is NaN on a directional attributor"
        assert 0.0 <= v <= 1.0, f"{f}={v} is outside [0, 1]"


def test_sign_agreement_is_reported_next_to_its_own_chance_baseline():
    """The rate alone is unreadable: a one-sign molecule pays for nothing."""
    rec, _a = _audit("InputXGradient")
    assert 0.5 <= rec.dir_chance <= 1.0, (
        "chance is the majority sign share, so it cannot be below a half")
    assert not math.isnan(rec.dir_weighted_chance)


def test_an_attributor_without_direction_leaves_the_fields_absent():
    """Absent, not a half, and not quietly scored off the magnitude."""
    rec, a = _audit("GNNExplainer")
    assert not a.has_direction
    assert rec.dir_n_scored == 0
    for f in DIRECTION_FIELDS[:-1]:
        assert math.isnan(getattr(rec, f)), (
            f"{f} carries a number for a method that reports no direction; it "
            "would average into a mean it never contributed to")


def test_an_arm_without_a_signed_target_scores_no_direction():
    """The location mask must never be pressed into service as a sign."""
    rec, a = _audit("IntegratedGradients", dataset_name="MUTAG")
    assert a.has_direction
    assert rec.dir_n_scored == 0
    assert math.isnan(rec.dir_sign_agreement), (
        "direction was scored on an arm with no signed target, which can only "
        "have happened by treating a non-negative mask as a signed vector")


def test_the_direction_fields_survive_aggregation_as_scores():
    """They have to reach the aggregate, or no table can print them."""
    from molsanity.audit.run import aggregate_records

    recs = [_audit("IntegratedGradients")[0] for _ in range(2)]
    agg = aggregate_records(recs)
    for f in DIRECTION_FIELDS[:-1]:
        assert f in agg, f"{f} is computed per molecule and then dropped"
        assert not math.isnan(agg[f]["mean"])


def test_the_atom_count_is_a_count_and_is_not_aggregated():
    from molsanity.audit.run import aggregate_records

    rec, _a = _audit("IntegratedGradients")
    assert isinstance(rec.dir_n_scored, int)
    assert "dir_n_scored" not in aggregate_records([rec]), (
        "dir_n_scored is how many atoms had a direction to recover, not how "
        "well any of them were recovered")
