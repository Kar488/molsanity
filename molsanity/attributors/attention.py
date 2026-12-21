"""Attention-as-explanation: the model's own coefficients, read off directly.

Every other attributor MolSanity audits computes something the model does not
itself produce --- a gradient, a fitted mask, a search over subgraphs. This one
computes nothing. It reads the attention coefficients the network already
assigns to its own edges and calls them the explanation. In molecular machine
learning that is not a strawman: attention weights from AttentiveFP and GAT-style
encoders are routinely shown as chemical interpretation, in figures where a
coloured molecule is the evidence offered for what the model learned.

Whether that practice is sound is contested outside chemistry --- attention has
been argued both not to be explanation and not necessarily not to be --- and the
argument there was conducted on text classifiers against human rationales. This
package can put the same question to a molecular model against a rationale that
is exact by construction, which is what the rest of the audit is for. The result
is reportable either way: attention that localises the known substructure as well
as the fitted-mask explainers would say the shortcut is defensible on this task,
and attention that does not would say a widespread figure convention is showing
readers something other than what they think.

Two properties make it unlike the others in the matrix, and both are stated here
because they constrain what may be concluded.

**It is edge-native and needs no optimisation.** The coefficients exist after a
single forward pass, so this attributor is deterministic given the checkpoint and
costs one prediction per molecule --- orders of magnitude cheaper than
GNNExplainer, GraphMask or SubgraphX. It carries no seed dependence at all,
which makes its cross-checkpoint stability score a measurement of the *model's*
variability with nothing from the attributor mixed in. No other column in the
matrix separates those two sources.

**It does not apply to most of the backbones.** Attention coefficients are
emitted only by layers that compute them: measured on this package's own
backbones, GAT and AttentiveFP do and GCN, GINE and MPNN do not. The attributor
therefore refuses at construction on an architecture that has none, raising
``NotImplementedError`` so that ``run_all`` records the cell as skipped with a
reason rather than as a failure. The refusal is decided by running the model once
with PyG's own hook and seeing whether any coefficients arrive, not by matching
class names: a layer can be an attention layer by name and emit nothing the hook
can see, and the only thing that matters here is whether the coefficients are
actually there.

A consequence worth being explicit about: because the attributor exists for two
of five backbones, any comparison that includes it is unbalanced, and a column
mean over this attributor is a mean over attention architectures rather than over
the matrix. The audit records the restriction with each cell.

One mechanical detail, verified rather than assumed. ``GATConv`` adds self-loops
before computing attention, so it returns more coefficients than the graph has
edges --- 55 for a 38-edge molecule on a 17-atom graph. PyG truncates to the
original edge count, which is correct only if the loops are appended rather than
prepended; ``torch_geometric.utils.add_self_loops`` was checked to append, so the
retained coefficients are the real bonds. This adapter additionally refuses any
collected coefficient tensor shorter than the edge count, because a short tensor
would be silently stacked against a mis-aligned one.
"""
from __future__ import annotations

from .base import BaseExplainerAttributor, _ExplainerWrapper

#: How multi-head and multi-layer coefficients are combined into one number per
#: edge. ``"max"`` is PyG's default and is kept: it answers "did any head, in any
#: layer, attend to this bond", which is the reading a published attention figure
#: implies. ``"mean"`` would dilute a single sharply-attending head across the
#: others and is the less faithful summary of what is shown to readers.
REDUCE = "max"


def unalignable(collected, n_edges: int) -> list[tuple]:
    """Shapes among ``collected`` that cannot be aligned to ``n_edges`` bonds.

    A coefficient tensor may be *longer* than the edge count --- ``GATConv``
    appends self-loops, and PyG truncates them off --- but one that is shorter
    covers only part of the graph. PyG would stack it against the others and
    either raise a shape error or, worse, broadcast. Separated out from the
    refusal so the rule can be tested without constructing a model that
    misbehaves.
    """
    return [tuple(a.shape) for a in collected if int(a.shape[0]) < n_edges]


class AttentionUnavailable(NotImplementedError):
    """Raised when a backbone emits no attention coefficients.

    Deliberately a ``NotImplementedError``: ``run_all`` catches that and records
    the cell as *skipped* with this message, which is what an attributor that
    does not apply to an architecture is. A ``RuntimeError`` would be recorded
    as a failure and would land in the blocker list as though something broke.
    """


class AttentionAttributor(BaseExplainerAttributor):
    """PyG's ``AttentionExplainer`` under the uniform attribution schema.

    Refuses at construction on a backbone with no attention, so the cell is
    skipped before any molecule is audited rather than failing partway through
    a sweep.
    """

    method = "Attention"

    def __init__(self, model, task: str = "graph-classification",
                 reduce: str = REDUCE, probe_graph=None):
        self.reduce = reduce
        #: Number of message-passing layers that emitted coefficients, and how
        #: many exist. Recorded per cell, because "3 of 4 layers attend" is a
        #: different explanation from "4 of 4" and the difference is invisible
        #: in the mask.
        self.n_attn_layers = None
        self.n_mp_layers = None
        if probe_graph is not None:
            self._require_attention(model, probe_graph)
        super().__init__(model, task=task)

    def _require_attention(self, model, graph) -> None:
        """Run the model once and refuse if no coefficients arrive.

        Decided by observation rather than by layer class, for the reason in the
        module docstring. The probe is a single forward pass under ``no_grad``.
        """
        import torch
        from torch_geometric.nn.conv.message_passing import MessagePassing

        collected: list = []

        def hook(module, msg_kwargs, out):
            if "alpha" in msg_kwargs[0]:
                collected.append(msg_kwargs[0]["alpha"].detach())
            elif getattr(module, "_alpha", None) is not None:
                collected.append(module._alpha.detach())

        mp = [m for m in model.modules() if isinstance(m, MessagePassing)]
        handles = [m.register_message_forward_hook(hook)
                   for m in mp if m.explain is not False]
        was_training = model.training
        model.eval()
        try:
            device = next(model.parameters()).device
            g = graph.to(device)
            batch = torch.zeros(g.num_nodes, dtype=torch.long, device=device)
            with torch.no_grad():
                model(g.x.float(), g.edge_index,
                      g.edge_attr.float() if getattr(g, "edge_attr", None) is not None
                      else None,
                      batch)
        finally:
            for h in handles:
                h.remove()
            if was_training:
                model.train()

        self.n_mp_layers = len(mp)
        self.n_attn_layers = len(collected)
        if not collected:
            raise AttentionUnavailable(
                f"backbone {type(model).__name__} emits no attention "
                f"coefficients ({len(mp)} message-passing layers, none "
                "attending), so attention-as-explanation does not apply to it"
            )
        n_edges = int(graph.edge_index.size(1))
        short = unalignable(collected, n_edges)
        if short:
            # A tensor shorter than the edge count cannot be aligned to edges,
            # and PyG would stack it against the others anyway. Refusing is the
            # only option that does not invent an alignment.
            raise AttentionUnavailable(
                f"backbone {type(model).__name__} emitted attention "
                f"coefficients shorter than its {n_edges} edges {short}; they "
                "cannot be aligned to bonds, so no explanation is read from them"
            )

    def _build_explainer(self):
        from torch_geometric.explain import AttentionExplainer, Explainer

        mode = ("multiclass_classification" if self.task == "graph-classification"
                else "regression")
        return Explainer(
            model=_ExplainerWrapper(self.model),
            algorithm=AttentionExplainer(reduce=self.reduce),
            explanation_type="model",
            # The algorithm returns Explanation(edge_mask=...) and nothing else.
            # Asking for a node mask would get one post-processed from an input
            # this algorithm never computes, which is the defect documented in
            # the GraphMask adapter.
            edge_mask_type="object",
            model_config=dict(mode=mode, task_level="graph", return_type="raw"),
        )

    def attribute(self, data, target: int | None = None):
        """Node attributions summed from the attention on incident bonds.

        The same aggregation the GraphMask and PGExplainer adapters use, so the
        three edge-native methods are scored on identical footing and a
        difference between them is a difference in the coefficients rather than
        in how they were projected onto atoms.
        """
        import numpy as np
        import torch

        from .base import Attribution, frozen_predictor

        self.model.eval()
        device = next(self.model.parameters()).device
        data = data.to(device)
        batch = torch.zeros(data.num_nodes, dtype=torch.long, device=device)
        with torch.no_grad():
            out = self.model(data.x, data.edge_index, data.edge_attr, batch)
        pred = int(out.argmax(dim=1)) if self.task == "graph-classification" else 0
        tgt = target if target is not None else pred

        gid = int(getattr(data, "graph_id", 0))
        # No seeding: this attributor fits nothing and samples nothing, so the
        # explanation is a function of (checkpoint, molecule) alone. Seeding
        # here would imply a stochastic component that does not exist.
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
            for k in range(min(ei.shape[1], em.shape[0])):
                node_attr[ei[0, k]] += em[k]
                node_attr[ei[1, k]] += em[k]
        return Attribution(
            graph_id=gid, node_attr=node_attr,
            edge_attr=em.astype(np.float64) if em is not None else None,
            # Attention is a non-negative weight, not a signed contribution:
            # it says where the model looked, never whether what it found
            # pushed the prediction up or down.
            node_attr_signed=None, edge_attr_signed=None,
            method=self.method, target=tgt,
            meta={"pred": pred, **self._extra_meta()},
        )

    def _extra_meta(self) -> dict:
        return {"reduce": self.reduce,
                "n_attn_layers": self.n_attn_layers,
                "n_mp_layers": self.n_mp_layers}


__all__ = ["AttentionAttributor", "AttentionUnavailable", "REDUCE",
           "unalignable"]
