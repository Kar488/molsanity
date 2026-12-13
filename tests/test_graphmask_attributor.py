"""The adversarial case: an explainer whose training objective is faithfulness.

Every attributor audited so far either differentiates the model's output or
learns a mask loosely constrained to preserve it. GraphMask trains a per-layer
differentiable edge gate to drop as many messages as possible while leaving
the prediction unchanged, so faithfulness is its loss rather than something
measured afterwards.

That makes it the test the thesis needs. If a method optimised directly for
faithfulness localises the chemistry well, faithfulness and correctness are
less decoupled than the matrix suggests. If it does not, the claim is
stronger, because the failure cannot be blamed on the attributor not trying.
"""
from __future__ import annotations

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

import warnings  # noqa: E402

warnings.filterwarnings("ignore")

from torch_geometric.data import Data  # noqa: E402

from molsanity.attributors import ATTRIBUTORS, build_attributor  # noqa: E402
from molsanity.models.backbones import build_backbone  # noqa: E402


def _model_and_graph(num_layers: int = 3):
    torch.manual_seed(0)
    g = Data(x=torch.randn(8, 4), edge_index=torch.randint(0, 8, (2, 18)),
             edge_attr=torch.randn(18, 3), y=torch.tensor([1]))
    g.graph_id = 0
    m = build_backbone("GINE", g, {"task": "graph-classification",
                                   "hidden_channels": 8,
                                   "num_layers": num_layers})
    m.eval()
    return m, g


def test_graphmask_is_registered_in_the_attributor_set():
    assert "GraphMask" in ATTRIBUTORS


def test_it_runs_against_gine_whose_convs_hide_their_widths():
    """GINEConv defines no in_channels, and PyG's explainer reads it.

    Without the annotation the explainer raises AttributeError before training
    starts, so the primary backbone could not be audited with it at all.
    """
    m, g = _model_and_graph()
    a = build_attributor("GraphMask", m, task="graph-classification",
                         gm_epochs=3).attribute(g)
    assert a.node_attr.shape == (8,)
    assert np.isfinite(a.node_attr).all()


def test_the_layer_count_is_read_from_the_model_not_assumed():
    """One gate is fitted per message-passing layer; a wrong count degrades
    the explanation quietly rather than failing."""
    from molsanity.attributors.graph_mask import _infer_num_layers

    for n in (2, 3, 4):
        m, _g = _model_and_graph(num_layers=n)
        assert _infer_num_layers(m) == n


def test_widths_are_read_off_the_wrapped_module_not_guessed():
    from molsanity.attributors.graph_mask import _annotate_channel_dims
    from torch_geometric.nn import MessagePassing

    m, _g = _model_and_graph()
    _annotate_channel_dims(m)
    convs = [c for c in m.modules() if isinstance(c, MessagePassing)]
    assert convs, "expected message-passing layers"
    for c in convs:
        lins = [l for l in c.nn.modules() if isinstance(l, torch.nn.Linear)]
        assert c.in_channels == lins[0].in_features
        assert c.out_channels == lins[-1].out_features


def test_it_reports_no_direction():
    """Its gate is a keep/drop importance, not a signed contribution."""
    m, g = _model_and_graph()
    a = build_attributor("GraphMask", m, task="graph-classification",
                         gm_epochs=3).attribute(g)
    assert not a.has_direction
    assert a.node_attr_signed is None
