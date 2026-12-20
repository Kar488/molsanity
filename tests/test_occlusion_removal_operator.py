"""The deleting occlusion operator: does removing an atom remove it?

``removal="zero"`` blanks a node's input features and leaves the graph alone.
The node keeps passing messages and keeps its slot in the pooled readout,
because ``node_mask`` multiplies the input features and nothing else. On a
benchmark whose label is carried by topology that changes almost nothing the
model reads --- measured at 0.020--0.034 total movement on BA-2Motifs and
ShapeGGen against 0.34--1.07 where the operator works --- so every statistic
derived from those Deltas is uninterpretable rather than merely small.

That is a quiet failure. It does not raise; it returns a column of near-zeros
that reads as "no attributor is faithful on this dataset".

``removal="delete"`` severs the removed node's incident edges as well. These
tests pin three things: that ``"zero"`` really is inert when the model reads
only structure, that ``"delete"`` is not, and that ``"delete"`` changes nothing
when the model reads only features --- so it is a strictly better operator and
not merely a different one.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

from molsanity.audit.occlusion import _batched_masked_logits


class _Topology(torch.nn.Module):
    """A model that reads the graph and ignores every feature.

    Its logit is the surviving edge count. No molecular backbone is this
    extreme, but BA-2Motifs is built so that the label *is* a motif's
    topology, and this is that case in its pure form. Zeroing features cannot
    reach it; deleting edges must.
    """

    def forward(self, x, edge_index, edge_attr, batch, node_mask=None):
        n_graphs = int(batch.max()) + 1 if batch.numel() else 1
        out = torch.zeros(n_graphs, 2)
        if edge_index.numel():
            src_graph = batch[edge_index[0]]
            for g in range(n_graphs):
                out[g, 1] = (src_graph == g).sum().float()
        return out

    def parameters(self, recurse=True):          # device probe in the caller
        yield torch.zeros(1)


class _Features(torch.nn.Module):
    """The opposite model: sums node features, ignores the graph entirely."""

    def forward(self, x, edge_index, edge_attr, batch, node_mask=None):
        if node_mask is not None:
            x = x * node_mask
        n_graphs = int(batch.max()) + 1 if batch.numel() else 1
        out = torch.zeros(n_graphs, 2)
        for g in range(n_graphs):
            out[g, 1] = x[batch == g].sum()
        return out

    def parameters(self, recurse=True):
        yield torch.zeros(1)


class _Data:
    def __init__(self, x, edge_index):
        self.x = x
        self.edge_index = edge_index
        self.edge_attr = None
        self.num_nodes = x.size(0)


def _ring(n=6):
    """A ring, so every node carries exactly two edges and removal always bites."""
    src = list(range(n)) + [(i + 1) % n for i in range(n)]
    dst = [(i + 1) % n for i in range(n)] + list(range(n))
    return _Data(torch.ones(n, 3), torch.tensor([src, dst], dtype=torch.long))


def _masks(n, remove_sets):
    m = np.ones((len(remove_sets), n), dtype=np.float32)
    for i, atoms in enumerate(remove_sets):
        m[i, list(atoms)] = 0.0
    return m


def test_zeroing_is_inert_when_the_model_reads_only_structure():
    """The defect, reproduced: the operator returns no signal, not a low one."""
    data = _ring()
    masks = _masks(6, [(), (0,), (0, 1), (0, 1, 2)])
    out = _batched_masked_logits(_Topology(), data, masks, removal="zero")
    movement = np.abs(out[1:, 1] - out[0, 1])
    assert movement.max() == 0.0, (
        "zeroing features moved a topology-only model, so this test no longer "
        "reproduces the inert-operator case it exists to pin")


def test_deleting_edges_is_not_inert_on_the_same_model():
    """The fix: the same removals now register, monotonically."""
    data = _ring()
    masks = _masks(6, [(), (0,), (0, 1), (0, 1, 2)])
    out = _batched_masked_logits(_Topology(), data, masks, removal="delete")
    movement = np.abs(out[1:, 1] - out[0, 1])
    assert movement.min() > 0.0, "deleting edges still moved nothing"
    # Removing more atoms removes at least as many edges, never fewer.
    assert list(movement) == sorted(movement), movement


def test_deleting_changes_nothing_when_the_model_reads_only_features():
    """So "delete" is strictly better, not merely different.

    If the deleting operator also perturbed feature-driven predictions it
    would not be a repair, it would be a second operator measuring a third
    thing, and the published numbers could not be compared to it at all.
    """
    data = _ring()
    masks = _masks(6, [(), (0,), (0, 1), (0, 1, 2)])
    zero = _batched_masked_logits(_Features(), data, masks, removal="zero")
    dele = _batched_masked_logits(_Features(), data, masks, removal="delete")
    assert np.allclose(zero, dele), (zero, dele)


def test_an_edge_survives_only_if_both_its_endpoints_do():
    """A half-deleted edge would be a directed graph nothing downstream expects."""
    # Path 0-1-2: removing node 1 must take both of its edges, leaving none.
    data = _Data(torch.ones(3, 3),
                 torch.tensor([[0, 1, 1, 2], [1, 0, 2, 1]], dtype=torch.long))
    out = _batched_masked_logits(_Topology(), data, _masks(3, [(), (1,)]),
                                 removal="delete")
    assert out[0, 1] == 4.0, out          # all four directed edges
    assert out[1, 1] == 0.0, out          # node 1 gone -> nothing left


def test_removing_a_leaf_takes_only_its_own_edges():
    data = _Data(torch.ones(3, 3),
                 torch.tensor([[0, 1, 1, 2], [1, 0, 2, 1]], dtype=torch.long))
    out = _batched_masked_logits(_Topology(), data, _masks(3, [(), (0,)]),
                                 removal="delete")
    assert out[1, 1] == 2.0, out          # the 1-2 pair survives


def test_the_default_is_still_zero_so_no_published_number_moves():
    """Every committed record was computed with the old operator.

    The deleting operator is an addition. If it silently became the default,
    the manuscript's occlusion numbers would change meaning without any line
    of the manuscript changing, which is the exact failure this codebase
    guards against elsewhere.
    """
    data = _ring()
    masks = _masks(6, [(), (0,), (0, 1)])
    default = _batched_masked_logits(_Topology(), data, masks)
    explicit = _batched_masked_logits(_Topology(), data, masks, removal="zero")
    assert np.array_equal(default, explicit)


def test_an_unknown_removal_mode_is_refused_rather_than_ignored():
    data = _ring()
    with pytest.raises(ValueError, match="removal must be"):
        _batched_masked_logits(_Topology(), data, _masks(6, [()]),
                               removal="edge-ish")


@pytest.mark.parametrize("mode", ["zero", "delete"])
def test_a_real_backbone_runs_under_both_operators(mode):
    """Shape and finiteness on a real GINE, which the stubs cannot establish."""
    from molsanity.models.backbones import build_backbone

    torch.manual_seed(0)
    n = 7
    src = list(range(n - 1)) + list(range(1, n))
    dst = list(range(1, n)) + list(range(n - 1))
    data = _Data(torch.randn(n, 8), torch.tensor([src, dst], dtype=torch.long))
    data.edge_attr = torch.randn(len(src), 4)
    model = build_backbone("GINE", data, {"hidden_channels": 16,
                                          "num_layers": 2})

    out = _batched_masked_logits(model, data, _masks(n, [(), (0,), (1, 2)]),
                                 removal=mode)
    assert out.shape == (3, 2)
    assert np.isfinite(out).all()
