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
        from torch_geometric.explain import Explainer, GraphMaskExplainer

        # The gates are fitted, so the fit must not depend on how many
        # molecules were explained before this one -- the defect that made
        # SubgraphX order-dependent until it was seeded per molecule.
        torch.manual_seed(self.seed)
        mode = ("multiclass_classification" if self.task == "graph-classification"
                else "regression")
        return Explainer(
            model=_ExplainerWrapper(self.model),
            algorithm=GraphMaskExplainer(self.num_layers, epochs=self.epochs,
                                         log=False),
            explanation_type="model",
            # No node_mask_type: the node mask this algorithm returns does not
            # depend on the model, so asking for one invites reading it.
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
        explanation = self._explainer(
            x=data.x.float(), edge_index=data.edge_index,
            target=torch.tensor([tgt], device=device),
            edge_attr=(data.edge_attr.float()
                       if getattr(data, "edge_attr", None) is not None else None),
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
