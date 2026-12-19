"""Which embedding PGExplainer is handed, and why it is not PyG's default.

PyG's ``PGExplainer._get_embeddings`` returns ``get_embeddings(...)[-1]``: the
output of whichever ``MessagePassing`` module fired last. For a backbone whose
message passing ends at the atoms that is the right tensor. For a backbone
whose last ``MessagePassing`` module runs *after* readout it is a single
graph-level row, and ``_get_inputs``, which does ``embedding[edge_index[0]]``,
raises ``IndexError: index 1 is out of bounds for dimension 0 with size 1``.
AttentiveFP is such a backbone: its molecule-level GRU step is message passing
on a super-node, so all 30 AttentiveFP x PGExplainer cells of the backbone
sweep failed.

The wrapper now selects the last *per-node* output instead. That claim has two
halves and both are load-bearing, so both are tested:

1. It repairs AttentiveFP -- the explainer runs and returns a mask.
2. It changes **nothing** for every other backbone. This is what decides
   whether the already-published GINE results have to be recomputed: the
   selected tensor is the same object PyG would have picked, so the
   attributions are bit-identical and no re-run is owed. A test that only
   checked (1) would let a silent change to GINE through.
"""
from __future__ import annotations

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

import warnings  # noqa: E402

warnings.filterwarnings("ignore")

from torch_geometric.data import Data  # noqa: E402
from torch_geometric.utils import get_embeddings  # noqa: E402

import molsanity.attributors.pg_explainer as pg  # noqa: E402
from molsanity.models.backbones import build_backbone  # noqa: E402

#: Backbones whose last MessagePassing module is per-node. For these the fix
#: must be a no-op, byte for byte.
PER_NODE_BACKBONES = ("GINE", "GCN", "GAT", "MPNN")
#: Backbones whose last MessagePassing module runs after readout.
POST_READOUT_BACKBONES = ("AttentiveFP",)


def _chain(n: int = 7, seed: int = 0) -> Data:
    """A connected path graph, so every node carries at least one edge."""
    g = torch.Generator().manual_seed(seed)
    ei = torch.stack([torch.arange(n - 1), torch.arange(1, n)])
    ei = torch.cat([ei, ei.flip(0)], dim=1)
    d = Data(x=torch.rand(n, 5, generator=g), edge_index=ei,
             edge_attr=torch.rand(ei.size(1), 3, generator=g))
    d.graph_id = 0
    return d


def _layer_outputs(name: str, graph: Data):
    torch.manual_seed(0)
    model = build_backbone(name, graph, {}).eval()
    batch = torch.zeros(graph.num_nodes, dtype=torch.long)
    return model, get_embeddings(model, graph.x, graph.edge_index,
                                 edge_attr=graph.edge_attr, batch=batch)


# --- the selection itself ---------------------------------------------------

def test_the_selection_is_the_identity_on_per_node_backbones():
    """The claim the published numbers rest on: for these backbones the fix
    returns the very tensor PyG would have returned, so nothing recomputes."""
    g = _chain()
    for name in PER_NODE_BACKBONES:
        _, embs = _layer_outputs(name, g)
        assert embs, name
        picked = pg._node_embedding(embs, g.num_nodes)
        assert picked.shape == embs[-1].shape, name
        assert torch.equal(picked, embs[-1]), name
        # And it really is per-node, not a graph row that happens to match.
        assert picked.size(0) == g.num_nodes, name


def test_attentivefp_emits_graph_level_rows_after_its_node_rows():
    """The mechanism, pinned. If a PyG release moves AttentiveFP's readout out
    of MessagePassing this test fails and the workaround can be dropped."""
    g = _chain()
    _, embs = _layer_outputs("AttentiveFP", g)
    rows = [e.size(0) for e in embs]
    assert g.num_nodes in rows and 1 in rows, rows
    # The offending part: the LAST one is graph-level, which is what PyG takes.
    assert embs[-1].size(0) == 1, rows
    picked = pg._node_embedding(embs, g.num_nodes)
    assert picked.size(0) == g.num_nodes
    assert not torch.equal(picked, embs[-1])


def test_no_per_node_embedding_is_an_error_not_a_wrong_answer():
    """Silently falling back to a graph row would produce attributions that
    look fine and mean nothing."""
    with pytest.raises(RuntimeError, match="per-node embedding"):
        pg._node_embedding([torch.zeros(1, 4), torch.zeros(3, 4)], num_nodes=7)
    with pytest.raises(RuntimeError, match="no MessagePassing layers at all"):
        pg._node_embedding([], num_nodes=7)


def test_a_later_node_layer_wins_over_an_earlier_one():
    """``[-1]`` of the per-node outputs, not ``[0]``: PGExplainer wants the
    deepest node representation, as it does on an all-node backbone."""
    first, last = torch.zeros(4, 2), torch.ones(4, 2)
    got = pg._node_embedding([first, torch.zeros(1, 2), last, torch.zeros(1, 2)],
                             num_nodes=4)
    assert torch.equal(got, last)


# --- end to end -------------------------------------------------------------

@pytest.mark.heavy
def test_pgexplainer_runs_on_attentivefp_and_is_unchanged_elsewhere():
    """The whole point, measured on real attributions rather than on shapes.

    Stock PyG is driven through the same wrapper by swapping the algorithm
    factory, so the comparison isolates the embedding selection and nothing
    else -- same seeds, same model weights, same training graphs.
    """
    from torch_geometric.explain import PGExplainer

    def stock(epochs, lr):
        return PGExplainer(epochs=epochs, lr=lr)

    train = [_chain(6 + i % 3, seed=i) for i in range(3)]
    original = pg._node_embedding_algorithm

    def attribute(name, factory):
        pg._node_embedding_algorithm = factory
        try:
            torch.manual_seed(0)
            model = build_backbone(name, train[0], {}).eval()
            attributor = pg.PGExplainerAttributor(
                model, train_graphs=train, epochs=1, seed=0)
            return attributor.attribute(_chain()).node_attr
        finally:
            pg._node_embedding_algorithm = original

    # Unchanged where the last layer is already per-node.
    for name in PER_NODE_BACKBONES[:2]:   # two suffice; the shape test covers all
        before = attribute(name, stock)
        after = attribute(name, original)
        assert np.array_equal(before, after), name

    # Repaired where it is not: stock raises, the wrapper does not.
    with pytest.raises(IndexError):
        attribute("AttentiveFP", stock)
    got = attribute("AttentiveFP", original)
    assert got.shape == (7,)
    assert np.isfinite(got).all()
    assert got.sum() > 0, "an all-zero mask would mean the explainer did nothing"
