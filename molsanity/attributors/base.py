"""Uniform attribution schema + shared explainer plumbing.

Every attributor returns node/edge attributions in this common form so the audit
and benchmark layers are attributor-agnostic. Motif-level attributions are
derived downstream from node attributions + an RDKit motif decomposition.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import torch


def minmax_normalise(node_attr: np.ndarray) -> np.ndarray:
    """Min-max normalise |attribution| into [0, 1]; all-equal maps to zeros.

    The single canonical normaliser used for GT AUROC, rendering, and the
    Attribution helper below, so the same convention is applied everywhere.
    """
    a = np.abs(np.asarray(node_attr, dtype=np.float64))
    rng = a.max() - a.min() if a.size else 0.0
    if rng <= 0:
        return np.zeros_like(a)
    return (a - a.min()) / rng


@dataclass
class Attribution:
    """Per-molecule attribution in a common schema."""

    graph_id: int
    node_attr: np.ndarray  # shape [num_nodes], non-negative magnitude
    edge_attr: np.ndarray | None = None  # shape [num_edges], magnitude
    #: Signed attributions, where the attributor produces them. ``None`` means
    #: the method has no direction to report (a subgraph search returns a
    #: membership mask, not a contribution), which is different from a
    #: direction of zero and must not be imputed as one.
    node_attr_signed: np.ndarray | None = None
    edge_attr_signed: np.ndarray | None = None
    method: str = ""
    target: int | None = None  # class explained
    meta: dict = field(default_factory=dict)

    def normalised_node_attr(self) -> np.ndarray:
        """Min-max normalised node attribution in [0, 1] (for GT AUROC etc.)."""
        return minmax_normalise(self.node_attr)

    @property
    def has_direction(self) -> bool:
        """Whether this attributor reported which way a feature pushes."""
        return self.node_attr_signed is not None


class _ExplainerWrapper(torch.nn.Module):
    """Adapt backbone.forward(x, edge_index, edge_attr, batch) to the
    (x, edge_index, **kwargs) signature PyG's Explainer expects."""

    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, x, edge_index, edge_attr=None, batch=None, **kwargs):
        if batch is None:
            batch = torch.zeros(x.size(0), dtype=torch.long, device=x.device)
        return self.model(x, edge_index, edge_attr, batch)


def frozen_predictor(model):
    """Run an explainer without letting it leave the model altered.

    PyG's explainers instrument the model to inject edge masks: they set
    ``explain = True`` on every ``MessagePassing`` module and attach an
    ``_edge_mask``. ``GraphMaskExplainer`` never undoes this, and its training
    loop also leaves the model in training mode. Both persist after the call,
    so every later forward pass -- including the ``pred`` recorded for the
    next molecule -- runs through a perturbed network.

    The damage was real and measurable. On the replication arm's GINE cells
    the five other attributors all record an identical prediction vector at
    0.997 accuracy, while GraphMask's cells, on the same frozen checkpoint,
    record a different vector at 0.53. Because the explained target defaults
    to the predicted class, those attributions were computed for the wrong
    class on roughly half the molecules.

    This context manager snapshots the training mode and every module's
    ``explain`` flag and ``_edge_mask``, and restores them on the way out,
    whatever the explainer did in between. An attributor is then a pure
    function of (model, molecule) rather than something whose effect depends
    on how many molecules preceded it.
    """
    import contextlib

    from torch_geometric.nn import MessagePassing

    @contextlib.contextmanager
    def _ctx():
        was_training = model.training
        saved = []
        for mod in model.modules():
            if isinstance(mod, MessagePassing):
                saved.append((mod,
                              getattr(mod, "explain", None),
                              getattr(mod, "_edge_mask", None)))
        try:
            yield model
        finally:
            for mod, explain, edge_mask in saved:
                # ``explain`` is a property with a setter in current PyG; fall
                # back to the instance dict if that ever changes, since the
                # point is to leave the module exactly as it was found.
                try:
                    mod.explain = explain
                except Exception:  # noqa: BLE001
                    mod.__dict__["explain"] = explain
                mod._edge_mask = edge_mask
            model.train(was_training)

    return _ctx()


def _unpack_masks(explanation, num_nodes: int):
    """A PyG Explanation's node/edge masks as numpy arrays, magnitude and signed.

    Returns ``(node_magnitude, edge_magnitude, node_signed, edge_signed)``.
    The arity is fixed by ``_arrays.unpack_masks``, which is tested directly.

    Magnitude first, because every audit statistic computed so far is defined
    on it and those numbers must not move: the manuscript's figures, tables and
    committed records are all magnitude-based, and silently redefining the
    primary quantity would invalidate them without anything failing.

    The signed arrays are new. Previously ``.abs()`` was applied here, so an
    attributor that marked a motif strongly inhibitory was indistinguishable
    from one that marked it strongly promoting -- the direction a feature
    pushes the prediction was discarded before any statistic saw it, which is
    why Section 3's ``a^+_v = max(a_v, 0)`` was a no-op. Keeping both means the
    existing axis is unchanged and the directional one becomes available,
    rather than one replacing the other.

    Summing a multi-dimensional node mask over features is done on the signed
    values, so cancellation between features is preserved; the magnitude is the
    absolute value of each feature's contribution summed, as before.
    """
    from ._arrays import unpack_masks

    def _np(t):
        return None if t is None else t.detach().cpu().numpy()

    return unpack_masks(_np(explanation.get("node_mask")),
                        _np(explanation.get("edge_mask")), num_nodes)


class BaseExplainerAttributor:
    """Shared attribution flow over a PyG ``Explainer``.

    Subclasses supply ``_build_explainer()`` and (optionally) ``_extra_meta()``;
    the eval/device/pred/target logic and schema packaging live here once.
    """

    method: str = ""

    def __init__(self, model, task: str = "graph-classification"):
        self.model = model
        self.task = task
        self._explainer = self._build_explainer()

    def _build_explainer(self):  # pragma: no cover - overridden
        raise NotImplementedError

    def _extra_meta(self) -> dict:
        return {}

    # Base seed for per-molecule attribution reproducibility. Stochastic
    # explainers (e.g. GNNExplainer's random mask init) must not depend on the
    # ambient RNG state — otherwise a fresh-train run and a checkpoint-reload run
    # would give different explanations. We reseed per molecule so an explanation
    # depends only on (molecule, method). Deterministic methods are unaffected.
    attribution_seed: int = 10_000

    def attribute(self, data, target: int | None = None) -> Attribution:
        self.model.eval()
        device = next(self.model.parameters()).device
        data = data.to(device)
        batch = torch.zeros(data.num_nodes, dtype=torch.long, device=device)
        with torch.no_grad():
            out = self.model(data.x, data.edge_index, data.edge_attr, batch)
        pred = int(out.argmax(dim=1)) if self.task == "graph-classification" else 0
        tgt = target if target is not None else pred

        # Gradient-family explainers (Saliency/InputXGradient/GuidedBackprop, and
        # IG's interpolation) differentiate w.r.t. the input, so the leaf tensor
        # must be float — integer-encoded node/edge features (MoleculeNet, TDC)
        # cannot carry a gradient. The model already casts to float internally
        # (cast_inputs), so feeding float here is identity for the forward pass
        # and a no-op for already-float features (MUTAG/SynthMotifs unchanged).
        x_in = data.x.float()
        edge_attr_in = data.edge_attr.float() if data.edge_attr is not None else None

        gid = int(getattr(data, "graph_id", 0))
        torch.manual_seed(self.attribution_seed + (gid if gid >= 0 else 0))
        with frozen_predictor(self.model):
            explanation = self._explainer(
                x=x_in, edge_index=data.edge_index,
                target=torch.tensor([tgt], device=device),
                edge_attr=edge_attr_in, batch=batch,
            )
        node_attr, edge_attr, node_signed, edge_signed = _unpack_masks(
            explanation, data.num_nodes)
        from ._arrays import reports_direction
        _directional = reports_direction(self.method)
        meta = {"pred": pred, **self._extra_meta()}
        # PyG-native unfaithfulness (KL between full vs top-k masked prediction) —
        # a DIG/GraphFramEx-comparable faithfulness metric, captured inline.
        try:
            from torch_geometric.explain.metric import unfaithfulness

            meta["unfaithfulness"] = float(unfaithfulness(self._explainer, explanation))
        except Exception:
            pass
        return Attribution(
            graph_id=int(getattr(data, "graph_id", -1)),
            node_attr=node_attr, edge_attr=edge_attr,
            # Only methods that actually produce signed output carry a
            # direction; for the rest the signed array equals the
            # magnitude and reporting it would assert a measurement the
            # method never made.
            node_attr_signed=node_signed if _directional else None,
            edge_attr_signed=edge_signed if _directional else None,
            method=self.method, target=tgt, meta=meta,
        )
