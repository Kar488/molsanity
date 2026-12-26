"""molsanity.attributors — uniform adapter over canonical attribution methods.

Every adapter here needs torch, so importing them eagerly makes this package
unimportable without the deep-learning stack -- and takes ``_arrays`` down
with it, which is pure numpy and exists precisely so the magnitude/sign
decision can be tested anywhere. The same eager-import problem made the paper
rebuild job fail for five weeks; see molsanity/audit/__init__.py. PEP 562
again: the adapters load on first use.
"""
from . import _arrays  # noqa: F401  (torch-free, safe to import eagerly)

_LAZY = {
    "Attribution": ".base", "minmax_normalise": ".base",
    "CaptumAttributor": ".captum_methods",
    "GNNExplainerAttributor": ".gnn_explainer",
    "IntegratedGradientsAttributor": ".integrated_gradients",
    "PGExplainerAttributor": ".pg_explainer",
    "SubgraphXAttributor": ".subgraphx",
    "GraphMaskAttributor": ".graph_mask",
    "SubgraphXUnavailable": ".subgraphx",
    "AttentionAttributor": ".attention",
    "AttentionUnavailable": ".attention",
}


def __getattr__(name):
    mod = _LAZY.get(name)
    if mod is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from importlib import import_module
    return getattr(import_module(mod, __name__), name)


def __dir__():
    return sorted(set(globals()) | set(_LAZY))

# Gradient-family methods share the Captum adapter (parameterised by name).
_CAPTUM_METHODS = {"IntegratedGradients", "Saliency", "InputXGradient",
                   "GuidedBackprop", "Deconvolution"}


def build_attributor(name, model, **kwargs):
    if name in _CAPTUM_METHODS:
        ig_steps = kwargs.pop("ig_steps", 25)
        task = kwargs.pop("task", "graph-classification")
        from .captum_methods import CaptumAttributor
        return CaptumAttributor(model, method=name, task=task, ig_steps=ig_steps)
    if name == "GNNExplainer":
        task = kwargs.pop("task", "graph-classification")
        epochs = kwargs.pop("epochs", 100)
        kwargs.pop("ig_steps", None)
        from .gnn_explainer import GNNExplainerAttributor
        return GNNExplainerAttributor(model, task=task, epochs=epochs)
    if name == "PGExplainer":
        task = kwargs.pop("task", "graph-classification")
        kwargs.pop("ig_steps", None)
        from .pg_explainer import PGExplainerAttributor
        return PGExplainerAttributor(
            model, task=task,
            train_graphs=kwargs.pop("train_graphs", None),
            epochs=kwargs.pop("pg_epochs", 30),
            seed=kwargs.pop("seed", 0),
        )
    if name == "GraphMask":
        task = kwargs.pop("task", "graph-classification")
        kwargs.pop("ig_steps", None)
        from .graph_mask import GraphMaskAttributor
        return GraphMaskAttributor(
            model, task=task,
            epochs=kwargs.pop("gm_epochs", 50),
            num_layers=kwargs.pop("gm_layers", None),
            seed=kwargs.pop("seed", 0),
        )
    if name == "Attention":
        # `probe_graph` lets the adapter refuse at construction on a backbone
        # with no attention, before any molecule is audited. Without one it
        # cannot check, and the refusal would arrive partway through the cell.
        task = kwargs.pop("task", "graph-classification")
        kwargs.pop("ig_steps", None)
        from .attention import AttentionAttributor
        return AttentionAttributor(
            model, task=task,
            reduce=kwargs.pop("attn_reduce", "max"),
            probe_graph=kwargs.pop("probe_graph", None),
        )
    if name == "SubgraphX":
        # Raises SubgraphXUnavailable at first use if DIG's compiled
        # dependencies are missing; run_all catches it and skips the cell.
        task = kwargs.pop("task", "graph-classification")
        kwargs.pop("ig_steps", None)
        from .subgraphx import SubgraphXAttributor
        return SubgraphXAttributor(
            model, task=task,
            max_nodes=kwargs.pop("sgx_max_nodes", 8),
            rollouts=kwargs.pop("sgx_rollouts", 20),
            seed=kwargs.pop("seed", 0),
        )
    if name == "MAGE":
        # The authors' Myerson--Taylor implementation, driven from a checkout.
        # Raises ImportError at construction if the checkout is absent, so a
        # cell is skipped with a reason rather than failing partway through.
        task = kwargs.pop("task", "graph-classification")
        kwargs.pop("ig_steps", None)
        from .mage import MageAttributor
        return MageAttributor(
            model, task=task,
            num_motifs=kwargs.pop("mage_motifs", 1),
            beta=kwargs.pop("mage_beta", 0.1),
            num_samples=kwargs.pop("mage_samples", 200),
            seed=kwargs.pop("seed", 0),
        )
    if name in BASELINE_NAMES:
        # Model-blind reference points. They take the model for interface
        # symmetry and never consult it, which is what makes them a floor: an
        # attributor that cannot beat them has not been shown to read anything.
        from .baselines import BASELINES
        return BASELINES[name](
            model, task=kwargs.pop("task", "graph-classification"),
            seed=kwargs.pop("seed", 0))
    raise KeyError(f"Unknown attributor '{name}'. Known: {ATTRIBUTORS}.")


#: Model-blind baselines, kept in a named set so a table can separate "methods"
#: from "reference points" without matching on strings at the call site.
BASELINE_NAMES = frozenset({"Random", "Degree", "RingMembership"})

ATTRIBUTORS = sorted(_CAPTUM_METHODS | {"GNNExplainer", "PGExplainer",
                                        "SubgraphX", "GraphMask", "Attention",
                                        "MAGE"}
                     | set(BASELINE_NAMES))

#: Attributors that do not apply to every backbone. "Attention" reads
#: coefficients the architecture has to produce in the first place: measured on
#: this package's backbones, GAT and AttentiveFP do and GCN, GINE and MPNN do
#: not. Listed here so a config or a report can say why a cell is missing
#: instead of leaving a hole, and so a column mean over such an attributor is
#: never mistaken for a mean over the whole matrix.
BACKBONE_RESTRICTED = {"Attention": "requires attention-emitting layers"}

__all__ = [
    "Attribution", "minmax_normalise", "CaptumAttributor",
    "IntegratedGradientsAttributor", "GNNExplainerAttributor",
    "PGExplainerAttributor", "SubgraphXAttributor", "SubgraphXUnavailable",
    "GraphMaskAttributor", "AttentionAttributor", "AttentionUnavailable",
    "build_attributor", "ATTRIBUTORS", "BACKBONE_RESTRICTED",
    "BASELINE_NAMES",
]
