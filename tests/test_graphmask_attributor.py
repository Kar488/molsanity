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


def _model_and_graph(num_layers: int = 3, weight_seed: int = 0):
    # The seed is a parameter: a caller comparing two *different* models must
    # be able to get them, and an unconditional manual_seed(0) here silently
    # handed back the same weights twice.
    torch.manual_seed(weight_seed)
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


def test_its_attributions_depend_on_the_model():
    """The defect that produced a result shaped like a finding.

    PyG's GraphMaskExplainer also returns a node_mask, and that mask is
    model-independent: two backbones with different weights give bit-identical
    node masks while their edge masks differ correctly. Reading it made every
    GraphMask cell score 0.524 on both GINE and GPS and both seeds, which read
    as "the faithfulness-trained explainer sits at chance" and was an adapter
    reading the wrong array.

    An explainer whose output does not change when the model changes is
    explaining nothing.
    """
    import numpy as np

    outs = []
    for weight_seed in (0, 99):
        m, g = _model_and_graph(weight_seed=weight_seed)
        a = build_attributor("GraphMask", m, task="graph-classification",
                             gm_epochs=3).attribute(g)
        outs.append(a.node_attr)
    assert not np.allclose(outs[0], outs[1]), (
        "two models with different weights gave identical attributions; the "
        "adapter is reading an array that does not depend on the model")


def test_the_attributions_are_not_all_tied():
    """The second defect that produced a result shaped like a finding.

    PyG's own inference readout binarises each gate with
    ``clipped_s > (min + max) / 2`` after clamping to ``[0, 1]``. GraphMask's
    objective closes gates, so every logit lands below the clamp's lower cut,
    every edge clamps to exactly ``0``, ``min == max``, and the strict ``>``
    is false for all of them: the edge mask comes back identically zero. Node
    attributions were then uniformly ``0.0`` with a Gini of ``0.0000`` -- on
    both backbones, both seeds, and at 40, 150 and 400 epochs, which is how it
    was established that this is not under-training.

    An attribution in which every atom is tied ranks nothing, and scores a
    tie-corrected AUROC of exactly chance on every molecule. That is
    indistinguishable from the paper's headline claim, which is why it is
    asserted against here rather than left to be noticed.
    """
    m, g = _model_and_graph()
    a = build_attributor("GraphMask", m, task="graph-classification",
                         gm_epochs=3).attribute(g)
    assert np.any(a.node_attr != 0), "every atom scored zero"
    assert len(np.unique(np.round(a.node_attr, 8))) > 1, (
        "every atom received the same score; the readout has collapsed the "
        "gates and the attribution ranks nothing")


def test_closed_gates_still_produce_a_usable_ranking():
    """Pins the readout at the point upstream loses the information.

    Fed gate logits that are distinct but uniformly negative -- the regime
    GraphMask's own loss drives them to -- upstream returns all zeros while
    the readout used here preserves their order. Asserted directly on
    ``_hard_concrete`` so a regression names the cause, not just the symptom.
    """
    from molsanity.attributors.graph_mask import _build_algorithm

    alg = _build_algorithm(num_layers=2, epochs=3)
    logits = torch.tensor([-9.6, -8.4, -5.1, -4.8, -7.2])

    upstream, _ = super(type(alg), alg)._hard_concrete(logits, training=False)
    assert torch.unique(upstream).numel() == 1, (
        "upstream no longer collapses closed gates; re-check whether this "
        "override is still needed")

    ours, _ = alg._hard_concrete(logits, training=False)
    assert torch.unique(ours).numel() == logits.numel()
    # Order preserved: a less-closed gate must outrank a more-closed one.
    assert torch.equal(torch.argsort(ours), torch.argsort(logits))
    assert ((ours > 0) & (ours < 1)).all()


def test_training_still_uses_pygs_own_sampler():
    """The override must change the readout only, not how gates are fitted.

    If the ``training=True`` path stopped routing to PyG, this would no longer
    be GraphMask -- it would be a reimplementation, which is exactly what the
    brief forbids and what wrapping the canonical code is meant to avoid.
    """
    from molsanity.attributors.graph_mask import _build_algorithm

    alg = _build_algorithm(num_layers=2, epochs=3)
    torch.manual_seed(0)
    logits = torch.randn(6)

    torch.manual_seed(7)
    ours, pen_ours = alg._hard_concrete(logits, training=True)
    torch.manual_seed(7)
    upstream, pen_up = super(type(alg), alg)._hard_concrete(logits,
                                                            training=True)
    assert torch.equal(ours, upstream)
    assert torch.equal(pen_ours, pen_up)


def test_the_same_check_for_every_attributor_that_wraps_pyg():
    """Generalised, because this class of defect is not GraphMask-specific."""
    import numpy as np

    for name in ("IntegratedGradients", "GNNExplainer", "GraphMask"):
        outs = []
        for weight_seed in (0, 99):
            m, g = _model_and_graph(weight_seed=weight_seed)
            kw = {"gm_epochs": 3} if name == "GraphMask" else {}
            outs.append(build_attributor(name, m, task="graph-classification",
                                         **kw).attribute(g).node_attr)
        assert not np.allclose(outs[0], outs[1]), (
            f"{name} ignores the model's weights")
