"""A case where the right answer is known, so the plumbing can be falsified.

The direction arm reports that attributions do not recover the sign of
per-atom Crippen contributions, and that the two gradient x input methods are
*anti*-correlated with it. That is the shape a sign-flip bug would also make,
anywhere along the path: in the attributor adapter, in ``node_attr_signed``,
in the comparison in ``attribution_direction_scores``, or in the aggregate.

So the path is exercised here on a model whose per-atom decomposition is known
in closed form. The graph-level output is a sum of per-atom terms that are
linear in the node features, which makes the true signed contribution of atom
*i* exactly computable, and makes integrated gradients with a zero baseline
exact rather than approximate. A correct pipeline must score near 1 on this.
If these tests pass and the arm still reports below-chance agreement, the
failure is in the attributors or the trained model, not in the measurement.
"""
from __future__ import annotations

import numpy as np
import pytest

torch = pytest.importorskip("torch")


class _AdditiveLinear(torch.nn.Module):
    """``f(G) = sum_i w . x_i``: a readout over a per-atom linear term.

    Every atom's contribution to the output is ``w . x_i`` and nothing else --
    no message passing, so no atom's features can reach another's term. The
    signed ground truth for this model is therefore exact, not a proxy.
    """

    def __init__(self, w):
        super().__init__()
        self.w = torch.nn.Parameter(torch.as_tensor(w, dtype=torch.float32),
                                    requires_grad=False)

    def atom_contributions(self, x):
        return (x * self.w).sum(dim=-1)

    def forward(self, x, edge_index=None, batch=None, edge_attr=None):
        return self.atom_contributions(x).sum().reshape(1, 1)


def _inputs(n_atoms: int = 7, n_feat: int = 4, seed: int = 0):
    rng = np.random.default_rng(seed)
    # Mixed-sign weights and features, so the true contributions are of both
    # signs and a constant-sign attribution cannot score well by accident.
    w = rng.normal(size=n_feat)
    x = rng.normal(size=(n_atoms, n_feat))
    model = _AdditiveLinear(w)
    xt = torch.tensor(x, dtype=torch.float32, requires_grad=True)
    truth = model.atom_contributions(xt).detach().numpy()
    assert (truth > 0).any() and (truth < 0).any(), "fixture must be mixed-sign"
    return model, xt, truth


def _integrated_gradients(model, x, steps: int = 64):
    """IG against a zero baseline, summed over features to a per-atom score.

    On a function linear in ``x`` this is exact: the path integral of a
    constant gradient is the gradient itself, so the per-atom score equals
    ``w . x_i``, the atom's true contribution.
    """
    total = torch.zeros_like(x)
    for k in range(1, steps + 1):
        point = (x * (k / steps)).detach().requires_grad_(True)
        out = model(point)
        grad, = torch.autograd.grad(out.sum(), point)
        total = total + grad
    return ((total / steps) * x).sum(dim=-1).detach().numpy()


def test_the_fixture_model_is_exactly_decomposable():
    """Guard the premise: the per-atom terms must sum to the output."""
    model, x, truth = _inputs()
    assert float(model(x).item()) == pytest.approx(float(truth.sum()), abs=1e-5)


def test_integrated_gradients_recovers_the_known_contributions():
    """Sanity on the attribution itself, before it reaches the metric."""
    model, x, truth = _inputs()
    ig = _integrated_gradients(model, x)
    assert np.allclose(ig, truth, atol=1e-4), (
        "IG is exact on a linear function; if it is not recovered here the "
        "fixture is wrong, not the arm")


def test_the_direction_metric_scores_a_known_correct_attribution_near_one():
    """The measurement end: a correct signed attribution must score ~1."""
    from molsanity.audit.groundtruth import attribution_direction_scores

    model, x, truth = _inputs()
    ig = _integrated_gradients(model, x)
    sc = attribution_direction_scores(ig, truth)
    assert sc is not None
    assert sc["sign_agreement"] == pytest.approx(1.0)
    assert sc["weighted_sign_agreement"] == pytest.approx(1.0)
    assert sc["signed_spearman"] == pytest.approx(1.0)
    # And it must beat the constant-sign baseline, which is the whole point
    # of reporting an edge rather than a raw rate.
    assert sc["weighted_sign_agreement"] > sc["weighted_chance"]


def test_the_direction_metric_catches_an_inverted_attribution():
    """The failing direction must be detectable, not merely unscored.

    If the metric could not distinguish a flipped attribution from a correct
    one, the arm's negative result would be unreadable.
    """
    from molsanity.audit.groundtruth import attribution_direction_scores

    model, x, truth = _inputs()
    flipped = -_integrated_gradients(model, x)
    sc = attribution_direction_scores(flipped, truth)
    assert sc is not None
    assert sc["sign_agreement"] == pytest.approx(0.0)
    assert sc["weighted_sign_agreement"] == pytest.approx(0.0)
    assert sc["signed_spearman"] == pytest.approx(-1.0)
    assert sc["weighted_sign_agreement"] < sc["weighted_chance"]


def test_a_constant_sign_attribution_scores_exactly_its_chance_baseline():
    """The null the edge is measured against, checked rather than assumed.

    An attribution that gives every atom the same sign recovers nothing. It
    must land on the chance baseline, so that its edge is zero -- otherwise
    the baseline is not the thing the arm claims it is.
    """
    from molsanity.audit.groundtruth import attribution_direction_scores

    _model, _x, truth = _inputs()
    majority = 1.0 if (truth > 0).sum() >= (truth < 0).sum() else -1.0
    sc = attribution_direction_scores(
        np.full_like(truth, majority), truth)
    assert sc is not None
    assert sc["weighted_sign_agreement"] == pytest.approx(
        sc["weighted_chance"], abs=1e-12)
    assert sc["sign_agreement"] == pytest.approx(sc["chance"], abs=1e-12)


def test_a_constant_sign_attribution_pointing_the_wrong_way_is_penalised():
    """The OTHER branch, which produces this arm's largest negative edges.

    The baseline is ``max(w_pos, 1 - w_pos)`` -- the better of the two
    constant-sign strategies. A constant-sign attribution therefore lands on
    it only when its constant matches the mass-majority direction. When it
    does not, the molecule scores ``1 - chance`` and the edge is
    ``1 - 2*chance``, which at the chance this arm exhibits is near -0.4.

    This branch was untested while the manuscript asserted that a
    single-signed attribution "scores its own chance baseline by
    construction", which is true only of the branch the test above covers.
    """
    from molsanity.audit.groundtruth import attribution_direction_scores

    _model, _x, truth = _inputs()
    w = np.abs(truth)
    w_pos = w[truth > 0].sum() / w.sum()
    majority = 1.0 if w_pos >= 0.5 else -1.0

    right = attribution_direction_scores(np.full_like(truth, majority), truth)
    wrong = attribution_direction_scores(np.full_like(truth, -majority), truth)
    assert right is not None and wrong is not None

    chance = right["weighted_chance"]
    # Both see the same null -- the baseline does not depend on the
    # attribution, which is what makes the edge comparable across cells.
    assert wrong["weighted_chance"] == pytest.approx(chance, abs=1e-12)

    # The wrong constant scores the complement, not the baseline.
    assert wrong["weighted_sign_agreement"] == pytest.approx(
        1.0 - chance, abs=1e-12)
    edge = wrong["weighted_sign_agreement"] - chance
    assert edge == pytest.approx(1.0 - 2.0 * chance, abs=1e-12)
    assert edge < 0, "a wrong constant must be penalised, not scored at chance"
    # And it is strictly worse than the right constant, whose edge is zero.
    assert edge < right["weighted_sign_agreement"] - chance


def test_zero_contribution_atoms_are_excluded_not_counted_wrong():
    """An atom with no direction cannot be got right or wrong."""
    from molsanity.audit.groundtruth import attribution_direction_scores

    truth = np.array([2.0, -1.0, 0.0, 0.0, 3.0])
    attr = np.array([1.0, -5.0, -9.0, 7.0, 0.5])  # correct on every non-zero
    sc = attribution_direction_scores(attr, truth)
    assert sc is not None
    assert sc["n_scored"] == 3
    assert sc["sign_agreement"] == pytest.approx(1.0)


# --------------------------------------------------------------------------- #
# The same control, but through the real attributor adapters.
#
# The tests above validate the metric against a hand-computed IG. They cannot
# catch a sign flip inside the Captum/PyG adapter, which is where the
# attribution the arm actually scores is produced. These drive the shipped
# `build_attributor` path on the same known decomposition.
# --------------------------------------------------------------------------- #

def _additive_pyg_model(w):
    """``f(G) = sum_i w . x_i``, wired so PyG's explainers can attribute it.

    PyG applies its edge mask inside message passing, so a model with no
    MessagePassing module makes every gradient-family explainer fail with
    "one of the differentiated Tensors appears to not have been used". The
    layer here passes identically zero messages: the edge mask stays in the
    autograd graph, and the per-atom decomposition stays exactly ``w . x_i``.
    """
    import torch as _t
    from torch_geometric.nn import MessagePassing
    from torch_geometric.utils import scatter

    class ZeroMP(MessagePassing):
        def __init__(self):
            super().__init__(aggr="add")

        def forward(self, x, edge_index, edge_attr):
            return self.propagate(edge_index, x=x, edge_attr=edge_attr)

        def message(self, x_j, edge_attr):
            return 0.0 * x_j

    class Additive(_t.nn.Module):
        def __init__(self, w):
            super().__init__()
            self.w = _t.nn.Parameter(_t.as_tensor(w, dtype=_t.float32),
                                     requires_grad=False)
            self.mp = ZeroMP()

        def forward(self, x, edge_index, edge_attr, batch, node_mask=None):
            if node_mask is not None:
                x = x * node_mask
            x = x.float()
            x = x + self.mp(x, edge_index, edge_attr)
            c = (x * self.w).sum(dim=-1)
            if batch is None:
                batch = _t.zeros(x.size(0), dtype=_t.long, device=x.device)
            return scatter(c, batch, reduce="sum").reshape(-1, 1)

    return Additive(w)


def _control_graph(n_atoms: int = 7, n_feat: int = 4, seed: int = 0):
    from torch_geometric.data import Data

    rng = np.random.default_rng(seed)
    w = rng.normal(size=n_feat)
    x = rng.normal(size=(n_atoms, n_feat))
    truth = (x * w).sum(axis=-1)
    assert (truth > 0).any() and (truth < 0).any()
    ei = torch.tensor([[i, (i + 1) % n_atoms] for i in range(n_atoms)],
                      dtype=torch.long).t().contiguous()
    data = Data(x=torch.tensor(x, dtype=torch.float32), edge_index=ei,
                edge_attr=torch.ones(ei.size(1), 3))
    data.graph_id = 0
    return _additive_pyg_model(w), data, truth


def test_the_control_model_is_exactly_decomposable_through_pyg():
    model, data, truth = _control_graph()
    with torch.no_grad():
        out = float(model(data.x, data.edge_index, data.edge_attr, None).item())
    assert out == pytest.approx(float(truth.sum()), abs=1e-5)


@pytest.mark.parametrize("method", ["IntegratedGradients", "InputXGradient"])
def test_the_shipped_adapter_recovers_the_known_signs(method):
    """The decisive check on the arm's negative result.

    These two methods multiply the gradient by the input, so on an additive
    linear model they are exact. Through the real adapter they must reproduce
    the per-atom contributions and score a perfect edge over chance. If this
    ever fails, the arm's "attributions are anti-correlated with the true
    sign" finding is a bug report about this repository and not a result.
    """
    from molsanity.attributors import build_attributor
    from molsanity.audit.groundtruth import attribution_direction_scores

    model, data, truth = _control_graph()
    attr = build_attributor(method, model, task="graph-regression").attribute(data)
    assert attr.node_attr_signed is not None, f"{method} should report a sign"
    assert np.allclose(attr.node_attr_signed, truth, atol=1e-3), (
        "the adapter did not reproduce the known decomposition: "
        f"{np.round(attr.node_attr_signed, 4)} vs {np.round(truth, 4)}")

    sc = attribution_direction_scores(attr.node_attr_signed, truth)
    assert sc["weighted_sign_agreement"] == pytest.approx(1.0)
    assert sc["signed_spearman"] == pytest.approx(1.0)
    assert sc["weighted_sign_agreement"] > sc["weighted_chance"]


@pytest.mark.parametrize("method", ["Deconvolution", "GuidedBackprop"])
def test_bare_gradient_methods_carry_no_per_atom_direction_here(method):
    """Documented, because it explains part of the arm's result.

    Deconvolution and guided backpropagation return a modified gradient and
    do not multiply by the input. On a model whose output is linear in the
    node features the gradient is the same vector at every atom, so these
    methods assign every atom an identical score: a constant-sign attribution
    that recovers nothing, which is precisely the degenerate case the chance
    baseline exists to expose. This is a property of the methods on an
    additive target, not a defect in the adapter.
    """
    from molsanity.attributors import build_attributor

    model, data, _truth = _control_graph()
    attr = build_attributor(method, model, task="graph-regression").attribute(data)
    assert attr.node_attr_signed is not None
    vals = np.asarray(attr.node_attr_signed)
    assert np.allclose(vals, vals[0]), (
        f"{method} is expected to be constant across atoms on an additive "
        f"linear model, got {np.round(vals, 4)}")


def test_saliency_is_not_scored_for_direction():
    """Saliency returns magnitudes, so it has no sign to be judged on."""
    from molsanity.attributors import build_attributor

    model, data, _truth = _control_graph()
    attr = build_attributor("Saliency", model, task="graph-regression").attribute(data)
    assert attr.node_attr_signed is None
