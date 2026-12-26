"""Tests for the third-party explainer adapters (R1.2).

These cover the two pieces of glue that a wrong result would travel through
silently: the ``scatter_max`` shim, whose argmax RCExplainer uses to pick
actions, and the GraphFramEx model adapter, which discovers node and graph
representations by shape rather than by a hard-coded layout.

They deliberately do not require the third-party checkouts: the adapters are
this project's code and must be testable without them, so that CI fails on a
regression here rather than only when a checkout happens to be present.
"""

from __future__ import annotations

import pytest
import torch

from molsanity.attributors._graphframex_api import (
    GRAPHFRAMEX_API_VERSION, GraphFramExModelAdapter)
from molsanity.attributors._scatter_shim import (
    _reference, check_against_reference, scatter_max)


class TestScatterShim:
    def test_matches_brute_force_reference(self):
        # Includes ties and empty groups, where a scatter implementation is
        # most likely to diverge from torch_scatter.
        assert check_against_reference(trials=300, seed=1) == 300

    def test_tie_breaking_prefers_lowest_index(self):
        src = torch.tensor([1.0, 1.0, 1.0])
        index = torch.tensor([0, 0, 0])
        values, argmax = scatter_max(src, index)
        assert values.tolist() == [1.0]
        assert argmax.tolist() == [0], "torch_scatter breaks ties on the lowest index"

    def test_empty_group_gets_zero_and_sentinel(self):
        src = torch.tensor([2.0, 3.0])
        index = torch.tensor([0, 0])
        values, argmax = scatter_max(src, index, dim_size=3)
        assert values.tolist() == [3.0, 0.0, 0.0]
        # Sentinel is src.numel(), as torch_scatter uses for "no element".
        assert argmax.tolist() == [1, 2, 2]

    def test_negative_values_are_not_confused_with_empty(self):
        # The implementation fills empty groups from -inf, so a genuinely
        # negative maximum must survive.
        src = torch.tensor([-5.0, -2.0])
        index = torch.tensor([0, 1])
        values, argmax = scatter_max(src, index)
        assert values.tolist() == [-5.0, -2.0]
        assert argmax.tolist() == [0, 1]

    def test_reference_agrees_on_a_known_case(self):
        src = torch.tensor([0.0, 5.0, 3.0])
        index = torch.tensor([1, 1, 0])
        vals, args = _reference(src, index, 2)
        assert vals == [3.0, 5.0]
        assert args == [2, 1]

    @pytest.mark.parametrize("src,index", [
        (torch.zeros(2, 2), torch.tensor([0, 1])),
        (torch.zeros(2), torch.zeros(2, 2, dtype=torch.long)),
    ])
    def test_refuses_shapes_it_does_not_implement(self, src, index):
        # Silence would be worse than failure: a wrong argmax trains a
        # different policy without erroring.
        with pytest.raises(NotImplementedError):
            scatter_max(src, index)

    def test_length_mismatch_is_rejected(self):
        with pytest.raises(ValueError):
            scatter_max(torch.zeros(3), torch.zeros(2, dtype=torch.long))


class _TinyModel(torch.nn.Module):
    """A model with the shape signature the adapter discovers by."""

    def __init__(self, dim=4, n_classes=2):
        super().__init__()
        self.enc = torch.nn.Linear(dim, dim)
        self.head = torch.nn.Linear(dim, n_classes)

    def forward(self, x, edge_index, edge_attr=None, batch=None):
        from torch_geometric.nn import global_mean_pool
        h = self.enc(x)
        if batch is None:
            batch = x.new_zeros(x.size(0), dtype=torch.long)
        return self.head(global_mean_pool(h, batch))


class TestGraphFramExAdapter:
    def _graph(self, n=5, dim=4):
        x = torch.randn(n, dim)
        ei = torch.tensor([[i, (i + 1) % n] for i in range(n)]).t().contiguous()
        return x, ei, torch.zeros(n, dtype=torch.long)

    def test_discovers_node_and_graph_representations(self):
        x, ei, batch = self._graph()
        a = GraphFramExModelAdapter(_TinyModel(), num_classes=2)
        assert a.get_emb(x, ei, None, batch).shape == (5, 4)
        assert a.get_graph_rep(x, ei, None, batch).shape == (1, 4)
        assert a(x, ei, None, batch).shape == (1, 2)

    def test_accepts_a_data_object_as_well_as_tensors(self):
        from torch_geometric.data import Data
        x, ei, batch = self._graph()
        a = GraphFramExModelAdapter(_TinyModel(), num_classes=2)
        d = Data(x=x, edge_index=ei)
        d.batch = batch
        # GraphFramEx calls both ways; both must work.
        assert torch.allclose(a(d), a(x, ei, None, batch))

    def test_refuses_when_nodes_and_graphs_are_indistinguishable(self):
        # One atom in one graph: a [1, d] tensor could be either, and guessing
        # would corrupt an explainer's objective without erroring.
        x = torch.randn(1, 4)
        ei = torch.zeros(2, 0, dtype=torch.long)
        a = GraphFramExModelAdapter(_TinyModel(), num_classes=2)
        with pytest.raises(ValueError, match="num_nodes == num_graphs"):
            a.get_emb(x, ei, None, torch.zeros(1, dtype=torch.long))

    def test_hooks_are_always_removed(self):
        x, ei, batch = self._graph()
        model = _TinyModel()
        a = GraphFramExModelAdapter(model, num_classes=2)
        a.get_emb(x, ei, None, batch)
        # A leaked hook would silently slow and corrupt every later forward.
        assert all(not m._forward_hooks for m in model.modules())

    def test_edge_emb_refuses_without_an_edge_encoder(self):
        a = GraphFramExModelAdapter(_TinyModel(), num_classes=2)
        with pytest.raises(ValueError, match="no edge encoder"):
            a.edge_emb(torch.randn(3, 2))

    def test_version_is_recorded(self):
        assert isinstance(GRAPHFRAMEX_API_VERSION, int)
