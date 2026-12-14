"""An attributor must leave the model exactly as it found it.

PyG's explainers instrument the model to inject edge masks: they set
``explain = True`` on every ``MessagePassing`` module and attach an
``_edge_mask``. ``GraphMaskExplainer`` never undoes this, and its training
loop also leaves the model in training mode. Both persist after the call, so
every later forward pass runs through a perturbed network -- including the
``pred`` the audit records, which defaults to the explained target.

The damage was measurable in committed artifacts: on the replication arm's
GINE cells the five other attributors record an identical prediction vector
at 0.997 accuracy, while GraphMask's cells on the same frozen checkpoint
record a different vector at 0.53.
"""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")


def _tiny_model_and_graph():
    from torch_geometric.data import Data

    from molsanity.models import build_backbone

    g = Data(
        x=torch.randn(6, 4),
        edge_index=torch.tensor([[0, 1, 1, 2, 2, 3, 3, 4, 4, 5],
                                 [1, 0, 2, 1, 3, 2, 4, 3, 5, 4]]),
        edge_attr=torch.randn(10, 3),
        y=torch.tensor([1]),
    )
    model = build_backbone("GINE", g, {"hidden_channels": 16, "num_layers": 2,
                                       "dropout": 0.2, "pool": "mean"})
    return model, g


def _state(model):
    from torch_geometric.nn import MessagePassing

    return [(getattr(m, "explain", None), getattr(m, "_edge_mask", None))
            for m in model.modules() if isinstance(m, MessagePassing)]


def _eval_logits(model, g):
    model.eval()
    with torch.no_grad():
        out = model(g.x, g.edge_index, g.edge_attr,
                    torch.zeros(g.num_nodes, dtype=torch.long))
    return [float(v) for v in out.flatten()]


@pytest.mark.parametrize("name,kwargs", [
    ("GraphMask", {"gm_layers": 2, "gm_epochs": 2}),
    ("GNNExplainer", {"epochs": 3}),
    ("IntegratedGradients", {"ig_steps": 3}),
    ("Saliency", {}),
])
def test_attribution_does_not_alter_the_predictor(name, kwargs):
    from molsanity.attributors import build_attributor

    torch.manual_seed(0)
    model, g = _tiny_model_and_graph()

    before_logits = _eval_logits(model, g)
    before_state = _state(model)
    before_training = model.training

    attributor = build_attributor(name, model, **kwargs)
    attributor.attribute(g)

    after_logits = _eval_logits(model, g)
    assert after_logits == pytest.approx(before_logits, abs=1e-9), (
        f"{name} changed what the model predicts; the audit records `pred` "
        "from the model after attribution, so this corrupts every later "
        "molecule's record")
    assert _state(model) == before_state, (
        f"{name} left MessagePassing instrumentation attached")
    assert model.training == before_training, (
        f"{name} left the model in training mode; with dropout live the "
        "prediction becomes stochastic")


def test_the_guard_restores_state_even_when_the_explainer_raises():
    """Restoration is in a finally block, not on the happy path only."""
    from torch_geometric.nn import MessagePassing

    from molsanity.attributors.base import frozen_predictor

    model, _g = _tiny_model_and_graph()
    model.eval()
    before = _state(model)
    before_training = model.training

    with pytest.raises(RuntimeError):
        with frozen_predictor(model):
            for m in model.modules():
                if isinstance(m, MessagePassing):
                    m.explain = True
            model.train()
            raise RuntimeError("explainer blew up")

    assert _state(model) == before
    assert model.training == before_training


def test_every_attributor_records_the_frozen_model_s_prediction():
    """The defect's observable signature, as the audit would see it.

    Within a cell every attributor sees the same frozen checkpoint, so every
    attributor must record the same ``pred`` for the same molecule. In the
    committed crossed-design artifacts the five gradient- and
    perturbation-family methods do, exactly, in every cell -- and GraphMask
    does not, because its explainer left the model instrumented and the
    recorded prediction came from the perturbed network.

    This pins the invariant directly: whatever the explainer does internally,
    the prediction it reports is the frozen model's own.
    """
    from molsanity.attributors import build_attributor

    torch.manual_seed(0)
    model, g = _tiny_model_and_graph()
    model.eval()
    with torch.no_grad():
        logits = model(g.x, g.edge_index, g.edge_attr,
                       torch.zeros(g.num_nodes, dtype=torch.long))
    frozen = int(logits.argmax(dim=1))

    for name, kwargs in (("IntegratedGradients", {"ig_steps": 3}),
                         ("Saliency", {}),
                         ("GraphMask", {"gm_layers": 2, "gm_epochs": 2})):
        torch.manual_seed(0)
        m, _ = _tiny_model_and_graph()
        m.load_state_dict(model.state_dict())
        m.eval()
        got = build_attributor(name, m, **kwargs).attribute(g).meta["pred"]
        assert int(got) == frozen, (
            f"{name} recorded pred={got} where the frozen checkpoint predicts "
            f"{frozen}; the audit stores this value as the molecule's "
            "prediction and explains that class")
