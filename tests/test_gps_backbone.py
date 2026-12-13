"""A Graph Transformer among the backbones.

The five existing backbones all pass messages only along bonds, so every
claim about architecture family in the manuscript rests on one family. GPS
pairs local message passing with full self-attention over the molecule, which
is the defining difference: every atom can attend to every other, not only to
its neighbours.
"""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

import warnings  # noqa: E402

warnings.filterwarnings("ignore")

from torch_geometric.data import Batch, Data  # noqa: E402

from molsanity.models.backbones import _BACKBONES, build_backbone  # noqa: E402


def _graph(n: int = 8, seed: int = 0):
    torch.manual_seed(seed)
    return Data(x=torch.randn(n, 4), edge_index=torch.randint(0, n, (2, 2 * n)),
                edge_attr=torch.randn(2 * n, 3))


def _model(**cfg):
    g = _graph()
    base = {"task": "graph-classification", "hidden_channels": 8,
            "num_layers": 2}
    base.update(cfg)
    m = build_backbone("GPS", g, base)
    m.eval()
    return m, g


def test_gps_is_registered():
    assert "GPS" in _BACKBONES


def test_it_honours_node_mask():
    """Occlusion and Integrated Gradients both multiply features by this mask.

    A backbone that ignored it would report faithfulness scores computed
    against a model that never saw the occlusion, and nothing would fail.
    """
    m, g = _model()
    b = Batch.from_data_list([g, g])
    out = m(b.x, b.edge_index, b.edge_attr, b.batch)
    mask = torch.ones(b.x.size(0), 1)
    mask[0] = 0.0
    masked = m(b.x, b.edge_index, b.edge_attr, b.batch, node_mask=mask)
    assert not torch.allclose(out, masked), "node_mask had no effect"


def test_attention_does_not_leak_between_molecules_in_a_batch():
    """Global attention must be scoped per graph.

    If it were not, a molecule's logits would depend on which other molecules
    shared its batch, and every per-molecule audit record would silently
    depend on batching order.
    """
    m, g1 = _model()
    g2 = _graph(n=6, seed=1)
    alone = m(g1.x, g1.edge_index, g1.edge_attr,
              torch.zeros(g1.num_nodes, dtype=torch.long))
    b = Batch.from_data_list([g1, g2])
    together = m(b.x, b.edge_index, b.edge_attr, b.batch)[0]
    assert torch.allclose(alone[0], together, atol=1e-5), (
        "the same molecule gave different logits alongside another one, so "
        "attention is crossing graph boundaries")


def test_it_runs_with_a_head_count_that_does_not_divide_the_width():
    """Widths come from config and need not be divisible by the head count."""
    m, g = _model(hidden_channels=6)
    b = Batch.from_data_list([g])
    assert m(b.x, b.edge_index, b.edge_attr, b.batch).shape == (1, 2)
