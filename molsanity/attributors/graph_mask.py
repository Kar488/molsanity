"""GraphMask attributor: an explainer whose objective *is* faithfulness.

Every attributor MolSanity audits so far is either a gradient of the model's
output or a mask learned to preserve it loosely. GraphMask (Schlichtkrull et
al., ICLR 2021) learns a per-layer differentiable edge gate trained to drop as
many messages as possible while leaving the prediction unchanged -- an
information-bottleneck objective in which faithfulness is the loss, not a
property measured afterwards.

That makes it the adversarial case for this paper's thesis. If a method
optimised directly for faithfulness also localises the chemistry well, then
faithfulness and correctness are not as decoupled as the matrix suggests and
the claim weakens. If it does not -- if the method that maximises faithfulness
by construction still misses the rationale -- the claim is considerably
stronger, because the failure can no longer be blamed on the attributor not
trying to be faithful.

Either outcome is reportable, which is why it is worth running. Wrapped from
``torch_geometric.explain`` rather than reimplemented, like every other
attributor here.

One deviation, forced and documented. PyG's ``GraphMaskExplainer`` trains its
gates correctly but destroys them when it reads them back out. At inference
``_hard_concrete`` maps each gate logit ``z`` to ``sigmoid(z + 2) * 1.4 - 0.2``,
clamps to ``[0, 1]``, and then binarises with ``clipped_s > (min + max) / 2`` --
a *strict* comparison against the midpoint of the clamped values' own range.
GraphMask's objective closes gates: on every backbone and dataset measured here
the logits sit near ``-5`` to ``-10``, so every edge clamps to exactly ``0``,
``min == max == 0``, and ``0 > 0`` is false for every edge. The returned edge
mask is identically zero -- on each of 2 backbones x 2 seeds, and at 40, 150 and
400 epochs, so it is not under-training. Aggregated to nodes it gives a Gini of
0.0000 with every atom tied, which looks exactly like a real finding ("the
faithfulness-optimal explainer localises nothing") and is not one.

The gate values themselves are intact: 32 distinct logits per layer before the
clamp, 1 after. ``_ContinuousGateGraphMask`` therefore overrides the *readout
only* -- at inference it returns the gate probability ``sigmoid(z + 2)``
directly, leaving PyG's training path, loss, penalty schedule and per-layer
averaging untouched. The cost is that the mask is the gate's retention
probability rather than its thresholded keep/drop decision; for ranking atoms,
which is all the audit does with it, that is the more informative of the two and
the only one that is not constant.
"""
from __future__ import annotations

from .base import BaseExplainerAttributor, _ExplainerWrapper


class GraphMaskAttributor(BaseExplainerAttributor):
    """PyG's GraphMaskExplainer under the uniform attribution schema.

    ``num_layers`` must match the backbone's message-passing depth: GraphMask
    fits one gate per layer, so a mismatch trains gates for layers that do not
    exist. It is read from the model where possible rather than assumed.
    """

    method = "GraphMask"

    def __init__(self, model, task: str = "graph-classification",
                 epochs: int = 50, num_layers: int | None = None,
                 seed: int = 0):
        self.epochs = epochs
        self.seed = seed
        self.num_layers = (num_layers if num_layers is not None
                           else _infer_num_layers(model))
        super().__init__(model, task=task)

    def _build_explainer(self):
        import torch

        _annotate_channel_dims(self.model)
        from torch_geometric.explain import Explainer

        # The gates are fitted, so the fit must not depend on how many
        # molecules were explained before this one -- the defect that made
        # SubgraphX order-dependent until it was seeded per molecule.
        torch.manual_seed(self.seed)
        mode = ("multiclass_classification" if self.task == "graph-classification"
                else "regression")
        return Explainer(
            model=_ExplainerWrapper(self.model),
            algorithm=_build_algorithm(self.num_layers, self.epochs),
            explanation_type="model",
            # No node_mask_type: the node mask this algorithm returns is the
            # randn-initialised feature mask passed through post-processing. It
            # is identical across different models, so asking for one only
            # invites reading it.
            edge_mask_type="object",
            model_config=dict(mode=mode, task_level="graph", return_type="raw"),
        )

    def attribute(self, data, target: int | None = None):
        """Node attributions aggregated from the trained edge gates.

        The base flow reads ``node_mask``; this algorithm's is not a function
        of the model, so the edge mask is the only output that carries what
        GraphMask learned. Incident-edge importance is summed onto both
        endpoints, matching how the PGExplainer adapter treats an edge-native
        method, so the two are scored on the same footing.
        """
        import numpy as np
        import torch

        from .base import Attribution

        self.model.eval()
        device = next(self.model.parameters()).device
        data = data.to(device)
        batch = torch.zeros(data.num_nodes, dtype=torch.long, device=device)
        with torch.no_grad():
            out = self.model(data.x, data.edge_index, data.edge_attr, batch)
        pred = int(out.argmax(dim=1)) if self.task == "graph-classification" else 0
        tgt = target if target is not None else pred

        gid = int(getattr(data, "graph_id", 0))
        # Seeded per molecule, so a gate fit cannot depend on how many
        # molecules were explained before this one.
        torch.manual_seed(self.attribution_seed + (gid if gid >= 0 else 0))
        from .base import frozen_predictor
        with frozen_predictor(self.model):
            explanation = self._explainer(
                x=data.x.float(), edge_index=data.edge_index,
                target=torch.tensor([tgt], device=device),
                edge_attr=(data.edge_attr.float()
                           if getattr(data, "edge_attr", None) is not None
                           else None),
                batch=batch,
            )
        n = int(data.num_nodes)
        edge_mask = explanation.get("edge_mask")
        node_attr = np.zeros(n, dtype=np.float64)
        em = None
        if edge_mask is not None:
            em = edge_mask.detach().abs().cpu().numpy()
            ei = data.edge_index.cpu().numpy()
            for k in range(ei.shape[1]):
                node_attr[ei[0, k]] += em[k]
                node_attr[ei[1, k]] += em[k]
        return Attribution(
            graph_id=gid, node_attr=node_attr,
            edge_attr=em.astype(np.float64) if em is not None else None,
            # A keep-or-drop gate, not a signed contribution.
            node_attr_signed=None, edge_attr_signed=None,
            method=self.method, target=tgt,
            meta={"pred": pred, **self._extra_meta()},
        )

    def _extra_meta(self) -> dict:
        return {"epochs": self.epochs, "num_layers": self.num_layers}


def _build_algorithm(num_layers: int, epochs: int):
    """PyG's GraphMaskExplainer with a non-degenerate inference readout.

    Subclassed rather than monkey-patched so that nothing else in the process
    sees a modified PyG, and so that the override is visible at the call site.
    """
    import torch
    from torch_geometric.explain import GraphMaskExplainer

    class _ContinuousGateGraphMask(GraphMaskExplainer):
        """Reads the gate probability instead of its midpoint-thresholded form.

        Only the ``training=False`` branch is replaced. Training calls
        ``_hard_concrete`` with ``training=True`` and is routed to PyG's
        implementation unchanged, so the gates are fitted exactly as upstream
        fits them; this changes what is read off the fitted gates, not how they
        are fitted. See the module docstring for why upstream's own readout
        returns an all-zero mask.
        """

        def _hard_concrete(self, input_element, summarize_penalty=True,
                           beta=1 / 3, gamma=-0.2, zeta=1.2, loc_bias=2,
                           min_val=0, max_val=1, training=True):
            if training:
                return super()._hard_concrete(
                    input_element, summarize_penalty, beta, gamma, zeta,
                    loc_bias, min_val, max_val, training)
            gate = torch.sigmoid(input_element + loc_bias)
            penalty = torch.zeros_like(input_element)
            if summarize_penalty:
                penalty = penalty.mean()
            return gate, penalty

    return _ContinuousGateGraphMask(num_layers, epochs=epochs, log=False)


def _infer_num_layers(model) -> int:
    """Message-passing depth of the backbone, or 3 if it cannot be determined.

    Asked of the model rather than hard-coded, because a wrong depth trains
    gates for layers that are never used and the explanation degrades quietly
    rather than failing.
    """
    from torch_geometric.nn import MessagePassing

    n = sum(1 for m in model.modules() if isinstance(m, MessagePassing))
    if n:
        return n
    for attr in ("num_layers", "n_layers"):
        v = getattr(model, attr, None)
        if isinstance(v, int) and v > 0:
            return v
    convs = getattr(model, "convs", None)
    if convs is not None:
        try:
            return len(convs)
        except TypeError:
            pass
    return 3


__all__ = ["GraphMaskAttributor"]


def _annotate_channel_dims(model) -> None:
    """Give message-passing layers the ``in_channels``/``out_channels`` PyG reads.

    ``GraphMaskExplainer`` sizes one gate per message-passing layer from those
    attributes. ``GINEConv`` -- the primary backbone here -- does not define
    them, because it wraps an arbitrary ``nn`` module, so the explainer raises
    ``AttributeError`` before training starts.

    The dimensions are read off the wrapped module's first and last Linear
    rather than assumed, because a wrong size would not fail: the gates would
    be built for the wrong width and the explanation would degrade quietly,
    which is the failure this whole revision exists to stop. Layers that
    already declare their dimensions are left alone, and a layer whose widths
    cannot be determined is left alone too, so PyG raises its own error rather
    than being handed a guess.
    """
    import torch
    from torch_geometric.nn import MessagePassing

    for mod in model.modules():
        if not isinstance(mod, MessagePassing):
            continue
        if hasattr(mod, "in_channels") and hasattr(mod, "out_channels"):
            continue
        inner = getattr(mod, "nn", None)
        if inner is None:
            continue
        lins = [m for m in inner.modules() if isinstance(m, torch.nn.Linear)]
        if not lins:
            continue
        mod.in_channels = lins[0].in_features
        mod.out_channels = lins[-1].out_features
