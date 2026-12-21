"""The attention attributor, and the two ways it could lie quietly.

Attention-as-explanation is the cheapest attributor in the package and the one
whose failure mode is hardest to see, because it always returns something. Two
defects would be invisible in the output:

1. **A degenerate mask.** The GraphMask adapter documents an explainer whose
   readout returned an identically zero edge mask, which aggregated to a Gini of
   0.0000 with every atom tied and looked exactly like a real finding. A mask
   with one distinct value per molecule is not an explanation; these tests
   require the mask to vary.

2. **A silent mis-alignment.** ``GATConv`` adds self-loops before computing
   attention, so it returns more coefficients than the graph has edges. PyG
   truncates to the edge count, which is correct only because
   ``add_self_loops`` appends. These tests pin that assumption, and pin the
   adapter's refusal to read coefficients that are too short to align at all.

The third thing pinned here is the refusal itself: the attributor must decline
on a backbone with no attention, as a skip and not a failure, and must decide
that by observation rather than by layer class name.
"""
from __future__ import annotations

import inspect

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

from molsanity.attributors import (ATTRIBUTORS, BACKBONE_RESTRICTED,  # noqa: E402
                                   build_attributor)
from molsanity.attributors.attention import (REDUCE, AttentionAttributor,  # noqa: E402
                                             AttentionUnavailable)

ATTENTION_BACKBONES = ("GAT", "AttentiveFP")
PLAIN_BACKBONES = ("GCN", "GINE", "MPNN")

MODEL_CFG = {"hidden_channels": 32, "num_layers": 3, "dropout": 0.0,
             "pool": "mean", "task": "classification", "out_channels": 2}


@pytest.fixture(scope="module")
def graph():
    """One real molecule with edge features, so edge_attr is exercised."""
    from molsanity.data import load_dataset
    return load_dataset("MUTAG").dataset[0]


def _model(name, graph):
    from molsanity.models import build_backbone
    m = build_backbone(name, graph, MODEL_CFG)
    m.eval()
    return m


# --- the refusal -----------------------------------------------------------


@pytest.mark.parametrize("backbone", PLAIN_BACKBONES)
def test_it_refuses_on_a_backbone_with_no_attention(backbone, graph):
    with pytest.raises(AttentionUnavailable) as exc:
        AttentionAttributor(_model(backbone, graph), probe_graph=graph)
    msg = str(exc.value)
    assert backbone.lower() in msg.lower() or "attention" in msg.lower()
    assert "message-passing layers" in msg, (
        "the refusal should say how many layers were inspected, so a reader "
        "can tell 'no attention' from 'no layers found'"
    )


def test_the_refusal_is_recorded_as_a_skip_not_a_failure():
    """run_all catches NotImplementedError as 'skipped'; RuntimeError as 'failed'.

    An attributor that does not apply to an architecture is a skip. If this
    ever becomes a bare RuntimeError the cell starts appearing in the blocker
    list as though something broke.
    """
    assert issubclass(AttentionUnavailable, NotImplementedError)


def test_the_refusal_is_decided_by_observation_not_by_class_name():
    """A layer can be an attention layer by name and emit nothing readable."""
    src = inspect.getsource(AttentionAttributor._require_attention)
    assert "register_message_forward_hook" in src, (
        "the check no longer runs the model; it must observe coefficients"
    )
    for name in ("GATConv", "TransformerConv", "GATv2Conv", "AttentiveFP"):
        assert name not in src, (
            f"{name} is matched by name; the check must be by observation"
        )


def test_without_a_probe_graph_it_cannot_refuse_and_does_not_pretend_to(graph):
    """Constructing without a probe is allowed, but then nothing was checked."""
    a = AttentionAttributor(_model("GAT", graph), probe_graph=None)
    assert a.n_attn_layers is None, (
        "n_attn_layers is set without a probe, implying a check that did not run"
    )


# --- the mask --------------------------------------------------------------


@pytest.mark.parametrize("backbone", ATTENTION_BACKBONES)
def test_it_produces_an_aligned_edge_mask(backbone, graph):
    a = AttentionAttributor(_model(backbone, graph), probe_graph=graph)
    res = a.attribute(graph)
    assert res.edge_attr is not None, "no edge mask returned"
    assert res.edge_attr.shape == (int(graph.edge_index.size(1)),), (
        f"edge mask has shape {res.edge_attr.shape} for "
        f"{int(graph.edge_index.size(1))} edges -- it is not aligned to bonds"
    )
    assert res.node_attr.shape == (int(graph.num_nodes),)
    assert np.isfinite(res.edge_attr).all()
    assert np.isfinite(res.node_attr).all()


@pytest.mark.parametrize("backbone", ATTENTION_BACKBONES)
def test_the_mask_is_not_degenerate(backbone, graph):
    """More than one distinct value, or it is not ranking anything.

    This is the GraphMask defect: a readout that returns a constant looks like
    a finding ("the method localises nothing") and is a bug.
    """
    a = AttentionAttributor(_model(backbone, graph), probe_graph=graph)
    em = a.attribute(graph).edge_attr
    assert len(np.unique(np.round(em, 12))) > 1, (
        f"{backbone} attention mask has a single distinct value; it ranks "
        "nothing and must not be read as an explanation"
    )


def test_a_two_atom_molecule_gives_a_constant_mask_and_that_is_correct(graph):
    """Measured on MolMotif: exactly one of 120 molecules has a constant mask,
    and it is a 2-atom, 2-edge graph where the softmax has nothing to choose
    between. A constant mask there is arithmetic, not the GraphMask defect, so
    the non-degeneracy test above must not be read as a claim about every
    molecule. Pinned so the distinction survives.
    """
    from torch_geometric.data import Data

    n_edge_feat = (graph.edge_attr.size(1)
                   if getattr(graph, "edge_attr", None) is not None else 1)
    tiny = Data(
        x=torch.ones(2, graph.x.size(1)),
        edge_index=torch.tensor([[0, 1], [1, 0]]),
        edge_attr=torch.ones(2, n_edge_feat),
    )
    a = AttentionAttributor(_model("GAT", graph), probe_graph=graph)
    em = a.attribute(tiny).edge_attr
    assert em.shape == (2,)
    assert len(np.unique(np.round(em, 10))) == 1, (
        "a 2-atom graph should give equal attention to its one bond in both "
        "directions; if it does not, the alignment has changed"
    )


@pytest.mark.parametrize("backbone", ATTENTION_BACKBONES)
def test_it_is_deterministic(backbone, graph):
    """It fits nothing and samples nothing, so repeats must be identical."""
    a = AttentionAttributor(_model(backbone, graph), probe_graph=graph)
    first = a.attribute(graph)
    second = a.attribute(graph)
    assert np.array_equal(first.node_attr, second.node_attr)
    assert np.array_equal(first.edge_attr, second.edge_attr)


def test_it_does_not_seed_the_global_rng(graph):
    """Seeding would imply a stochastic component that does not exist.

    The other adapters reseed per molecule because they fit or sample. This one
    must not, both because it would be a lie about the method and because
    reseeding inside an audit loop perturbs whatever runs next.
    """
    src = inspect.getsource(AttentionAttributor.attribute)
    assert "manual_seed" not in src, (
        "the attention attributor seeds the RNG; it has nothing to seed"
    )


def test_attention_is_unsigned(graph):
    """It says where the model looked, never in which direction it pushed."""
    a = AttentionAttributor(_model("GAT", graph), probe_graph=graph)
    res = a.attribute(graph)
    assert res.node_attr_signed is None
    assert res.edge_attr_signed is None


def test_node_attributions_come_from_incident_edges(graph):
    """Summed onto both endpoints, the same projection the other edge-native
    adapters use, so a difference between them is a difference in coefficients.
    """
    a = AttentionAttributor(_model("GAT", graph), probe_graph=graph)
    res = a.attribute(graph)
    ei = graph.edge_index.cpu().numpy()
    expected = np.zeros(int(graph.num_nodes))
    for k in range(ei.shape[1]):
        expected[ei[0, k]] += res.edge_attr[k]
        expected[ei[1, k]] += res.edge_attr[k]
    assert np.allclose(res.node_attr, expected), (
        "node attributions are not the incident-edge sum of the edge mask"
    )


# --- the self-loop assumption the alignment rests on -----------------------


def test_self_loops_are_appended_not_prepended():
    """PyG truncates attention to the edge count; that is only correct if the
    loops it added sit after the real edges. If upstream ever prepends them,
    every attention mask in this package silently becomes self-loop attention
    assigned to the wrong bonds.
    """
    from torch_geometric.utils import add_self_loops

    ei = torch.tensor([[0, 1, 2], [1, 2, 0]])
    out, _ = add_self_loops(ei, num_nodes=3)
    assert torch.equal(out[:, :ei.size(1)], ei), (
        "add_self_loops no longer appends; the attention mask alignment in "
        "attention.py is invalid"
    )


def test_gat_really_does_emit_more_coefficients_than_edges(graph):
    """The condition the truncation exists for, measured rather than assumed.

    If GAT ever stops adding self-loops this test fails, which is the signal
    that the truncation is now a no-op and the docstring is stale.
    """
    from torch_geometric.nn.conv.message_passing import MessagePassing

    m = _model("GAT", graph)
    seen = []

    def hook(module, msg_kwargs, out):
        if "alpha" in msg_kwargs[0]:
            seen.append(msg_kwargs[0]["alpha"].detach())

    handles = [mod.register_message_forward_hook(hook)
               for mod in m.modules()
               if isinstance(mod, MessagePassing) and mod.explain is not False]
    batch = torch.zeros(graph.num_nodes, dtype=torch.long)
    with torch.no_grad():
        m(graph.x.float(), graph.edge_index,
          graph.edge_attr.float() if graph.edge_attr is not None else None, batch)
    for h in handles:
        h.remove()
    assert seen, "GAT emitted no coefficients at all"
    n_edges = int(graph.edge_index.size(1))
    assert seen[0].size(0) == n_edges + int(graph.num_nodes), (
        f"expected {n_edges} edges + {int(graph.num_nodes)} self-loops, got "
        f"{seen[0].size(0)} coefficients"
    )


def test_coefficients_shorter_than_the_edge_count_are_unalignable():
    """A short tensor covers part of the graph and must not be guessed at.

    Tested on the rule rather than through a deliberately broken model: a model
    rigged to emit short coefficients fails inside PyG's own forward pass
    before the guard is reached, so that route tests PyG, not this.
    """
    from molsanity.attributors.attention import unalignable

    short = torch.zeros(10)
    exact = torch.zeros(38)
    longer = torch.zeros(55)          # GATConv with self-loops
    multihead = torch.zeros(55, 4)    # and with heads

    assert unalignable([short], 38) == [(10,)]
    assert unalignable([exact, longer, multihead], 38) == [], (
        "a tensor at or above the edge count is alignable; only short ones "
        "are not"
    )
    assert unalignable([exact, short], 38) == [(10,)], (
        "one short tensor among good ones must still be reported"
    )
    assert unalignable([], 38) == []


def test_the_adapter_applies_the_alignment_rule(graph):
    """The guard must actually call it, or the helper is dead code."""
    src = inspect.getsource(AttentionAttributor._require_attention)
    assert "unalignable(collected, n_edges)" in src
    assert "shorter than" in src, "the refusal no longer names the cause"


# --- how it reaches the pipeline -------------------------------------------


def test_it_is_registered_and_declared_restricted():
    assert "Attention" in ATTRIBUTORS
    assert "Attention" in BACKBONE_RESTRICTED, (
        "an attributor that does not apply to every backbone must be declared "
        "so, or a column mean over it is mistaken for a mean over the matrix"
    )


def test_build_attributor_dispatches_with_the_kwargs_run_cell_passes(graph):
    """Exactly the call run_all.run_cell makes, so a signature drift fails here."""
    a = build_attributor(
        "Attention", _model("GAT", graph), task="graph-classification",
        ig_steps=25, train_graphs=None, pg_epochs=30,
        sgx_max_nodes=8, sgx_rollouts=20, probe_graph=graph, seed=0,
    )
    assert isinstance(a, AttentionAttributor)
    assert a.reduce == REDUCE


def test_run_cell_passes_a_probe_graph():
    """Without it the refusal cannot happen before the cell starts."""
    import molsanity.run_all as R
    src = inspect.getsource(R.run_cell)
    assert src.count("probe_graph=dataset[0]") == 2, (
        "both the main and the early-checkpoint attributor must get a probe "
        "graph, or the early one fails after the main one has been built"
    )


def test_the_restriction_is_recorded_in_the_cell_metadata(graph):
    """A reader of one record must be able to see the layer counts."""
    a = AttentionAttributor(_model("AttentiveFP", graph), probe_graph=graph)
    meta = a.attribute(graph).meta
    assert meta["n_attn_layers"] >= 1
    assert meta["n_mp_layers"] >= meta["n_attn_layers"]
    assert meta["reduce"] == REDUCE


def test_the_reduce_default_is_max_and_says_why():
    """'mean' would dilute a single sharply-attending head; the choice is a
    claim about what a published attention figure shows, and is argued in the
    module rather than left as a default.
    """
    import molsanity.attributors.attention as mod
    assert REDUCE == "max"
    src = inspect.getsource(mod)
    assert "mean" in src and "dilute" in src, (
        "the reduce choice is no longer justified in the module"
    )


def test_the_module_states_that_it_applies_to_a_subset_of_backbones():
    """The unbalanced-comparison caveat has to be written down, not inferred."""
    import molsanity.attributors.attention as mod
    doc = mod.__doc__ or ""
    assert "unbalanced" in doc, (
        "the docstring no longer warns that a comparison including this "
        "attributor covers only the attention backbones"
    )
