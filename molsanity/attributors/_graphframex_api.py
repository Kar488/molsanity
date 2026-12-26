"""Present MolSanity backbones under the model API GraphFramEx explainers use.

Several of the explainers Review asked for -- RCExplainer, GFlowExplainer,
GraphCFE -- are distributed through GraphFramEx, which does not call a model's
``forward``. It calls a richer interface that GraphFramEx's own reference model
implements:

``get_graph_rep(x, edge_index, edge_attr, batch)``
    the pooled graph representation, *before* the classifier head.
``get_emb(x, edge_index, edge_attr, batch)``
    per-node embeddings after message passing.
``edge_emb(edge_attr)``
    per-edge embeddings, used only when an explainer is configured to consume
    edge features.

MolSanity's backbones expose only ``forward(x, edge_index, edge_attr, batch)``,
and they are deliberately not changed here: that signature is what every
incumbent attributor is written against, and a method added to five backbone
classes to satisfy one third-party explainer would put the explainer's
assumptions inside this project's models.

The adapter instead *discovers* the two representations by running the model once
with forward hooks and classifying the captured tensors by shape. This is the
reason it works across architectures that do not share a structure: four of this
project's backbones are built from ``node_encoder``/``convs``/``bns``/``head``
while AttentiveFP wraps a PyG model whose internals differ entirely, and neither
layout is hard-coded.

Discovery rule, and what it assumes:

* a tensor of shape ``[num_nodes, d]`` is a node embedding, and the *last* such
  tensor produced before pooling is taken as the final one;
* a tensor of shape ``[num_graphs, d]`` is a graph representation, and the
  *first* such tensor is taken, because that is the pooled vector the head then
  consumes -- later ones are the head's own hidden layers.

The assumption that breaks this is a model where ``num_nodes == num_graphs``,
which for a single graph means a one-atom molecule. Those are rejected rather
than guessed at, because silently swapping a node embedding for a graph
representation would corrupt an explainer's objective without erroring.
"""

from __future__ import annotations

import torch

#: Bumped when the discovery rule changes, since an explainer trained against
#: one notion of "graph representation" is not comparable with another.
GRAPHFRAMEX_API_VERSION = 1


class GraphFramExModelAdapter(torch.nn.Module):
    """Wrap a MolSanity backbone in GraphFramEx's model interface.

    The wrapped model is used, not copied: parameters are shared, so an
    explainer that backpropagates into the model sees the real one.
    """

    def __init__(self, model: torch.nn.Module, num_classes: int | None = None):
        super().__init__()
        self.model = model
        self._num_classes = num_classes

    # -- plain prediction -------------------------------------------------
    def forward(self, x=None, edge_index=None, edge_attr=None, batch=None,
                data=None, **kwargs):
        """Accept either positional tensors or a ``Data`` object.

        GraphFramEx is not consistent about this: its explainers call
        ``get_graph_rep(x, edge_index, edge_attr, batch)`` with tensors, while
        ``filter_correct_data_batch`` calls ``model(g)`` with a whole graph.
        Both are supported here rather than in a fork of their code.
        """
        if data is None and x is not None and hasattr(x, "edge_index"):
            data, x = x, None
        if data is not None:
            x = data.x
            edge_index = data.edge_index
            edge_attr = getattr(data, "edge_attr", None)
            batch = getattr(data, "batch", None)
        if x is None or edge_index is None:
            raise TypeError("forward needs x and edge_index, or a Data object")
        if batch is None:
            batch = x.new_zeros(x.size(0), dtype=torch.long)
        return self.model(x, edge_index, edge_attr, batch)

    def get_pred(self, *args, **kwargs):
        return self.forward(*args, **kwargs)

    def get_pred_label(self, pred):
        return pred.argmax(dim=-1)

    # -- representation capture -------------------------------------------
    def _capture(self, x, edge_index, edge_attr, batch):
        """Run the model once, recording every 2-D activation by shape."""
        if batch is None:
            batch = x.new_zeros(x.size(0), dtype=torch.long)
        n_nodes = int(x.size(0))
        n_graphs = int(batch.max().item()) + 1 if batch.numel() else 1
        if n_nodes == n_graphs:
            raise ValueError(
                "cannot distinguish node embeddings from the graph "
                f"representation when num_nodes == num_graphs ({n_nodes}); "
                "this happens on single-atom molecules, which GraphFramEx's "
                "explainers are not run on here rather than being guessed at.")

        node_reps: list[torch.Tensor] = []
        graph_reps_in: list[torch.Tensor] = []
        graph_reps_out: list[torch.Tensor] = []

        def _classify(t, into_graph, into_node):
            if not isinstance(t, torch.Tensor) or t.dim() != 2:
                return
            if t.size(0) == n_nodes:
                into_node.append(t)
            elif t.size(0) == n_graphs:
                into_graph.append(t)

        def pre_hook(_module, inputs):
            # Inputs matter because pooling is usually a *function*
            # (``global_mean_pool``), not a module, so no forward hook ever
            # fires for the pooled tensor. The classifier head's input is that
            # tensor. Relying on outputs alone picks up the head's logits
            # instead, which on a model whose head happens to be as wide as its
            # hidden size looks right and is not.
            for t in inputs:
                _classify(t, graph_reps_in, [])

        def hook(_module, _inputs, output):
            out = output[0] if isinstance(output, (tuple, list)) else output
            _classify(out, graph_reps_out, node_reps)

        handles = []
        for m in self.model.modules():
            if m is self.model:
                continue
            handles.append(m.register_forward_pre_hook(pre_hook))
            handles.append(m.register_forward_hook(hook))
        try:
            logits = self.model(x, edge_index, edge_attr, batch)
        finally:
            for h in handles:
                h.remove()
        # Prefer a captured *input*: that is the pooled vector the head
        # consumes. Outputs are the fallback for a model that pools inside a
        # module.
        graph_reps = graph_reps_in or graph_reps_out
        return logits, node_reps, graph_reps

    def get_emb(self, x, edge_index, edge_attr=None, batch=None, **kwargs):
        _, node_reps, _ = self._capture(x, edge_index, edge_attr, batch)
        if not node_reps:
            raise ValueError("no per-node activation was captured; this "
                             "backbone does not expose node embeddings")
        return node_reps[-1]

    def get_graph_rep(self, x, edge_index, edge_attr=None, batch=None,
                      **kwargs):
        _, _, graph_reps = self._capture(x, edge_index, edge_attr, batch)
        if not graph_reps:
            raise ValueError("no pooled activation was captured; this backbone "
                             "does not expose a graph representation")
        return graph_reps[0]

    def edge_emb(self, edge_attr):
        """Embed edge features with the backbone's own edge encoder.

        Only reached when an explainer is configured with ``use_edge_attr``.
        Backbones without an edge encoder raise rather than return the raw
        features, because an explainer sized for an embedding would otherwise
        receive a differently-shaped tensor and fail far from the cause.
        """
        enc = getattr(self.model, "edge_encoder", None)
        if enc is None:
            raise ValueError("this backbone has no edge encoder; run the "
                             "explainer with use_edge_attr=False")
        return enc(edge_attr)

    @property
    def num_classes(self) -> int:
        if self._num_classes is not None:
            return self._num_classes
        raise AttributeError("num_classes was not supplied")
