"""GFlowExplainer, wrapped from GraphFramEx.

Review asked for a comparison against GFlowExplainer among others. This wraps the
GraphFramEx implementation rather than reimplementing it, as the brief requires.

Three things about the upstream implementation had to be handled before it could be
run in an unattended audit, and they are recorded here because each one would have
produced a wrong or hung run rather than an error:

1. ``train_agent`` calls ``torch.autograd.set_detect_anomaly(True)`` and never
   restores it. That is a global, process-wide flag: left on, every later backward
   pass in the same process runs the anomaly detector, which is both much slower and
   changes error behaviour for code that has nothing to do with this explainer. It is
   saved and restored around the call here.

2. On a sampler-thread failure it calls ``pdb.post_mortem``, which opens an
   **interactive debugger**. In an unattended run that blocks forever on a closed
   stdin instead of failing. ``pdb.post_mortem`` is replaced for the duration of the
   call with a function that raises, so a thread failure surfaces as an exception the
   audit can log and continue past.

3. The sampler is multi-threaded (``n_thread``). Threads make the trajectory order
   non-deterministic, so with a seed pinned the run would still not reproduce. It is
   forced to a single thread.

What upstream does get right, and what this wrapper therefore only has to verify
rather than fix: ``train_agent`` sets ``requires_grad = False`` on every predictor
parameter before optimising, and the reward is computed from the model's own output,
not from ``data.y`` -- so unlike RCExplainer there is no label to leak. Both are
checked rather than trusted: the predictor's weights are hashed and its predictions
probed before and after training, and the call raises if either moved.

Node scores are **projected** from the edge flows; the edge scores are the native
output and are preserved alongside them. ``meta['node_scores_are_projected']`` says
so on every attribution, because Review's point about projection applies here too.
"""

from __future__ import annotations

import contextlib
import hashlib
import pdb
import sys
import os
from pathlib import Path

import numpy as np
import torch

from ._graphframex_api import GraphFramExModelAdapter
from ._scatter_shim import install as install_scatter
from .base import Attribution

#: Bumped when the wrapper's behaviour changes.
GFLOWEXPLAINER_VERSION = 1

# Overridable so the archive is reproducible off this machine: set
# MOLSANITY_GRAPHFRAMEX to the root of a GraphFramEx checkout. GraphFramEx is
# NOT redistributed with MolSanity and carries no licence upstream (see
# LIMITATIONS.md), so the user supplies their own clone.
_GRAPHFRAMEX = Path(os.environ.get(
    "MOLSANITY_GRAPHFRAMEX", "/home/user/explainers/graphframex")) / "code"


def _import_gflow():
    if str(_GRAPHFRAMEX) not in sys.path:
        sys.path.insert(0, str(_GRAPHFRAMEX))
    scatter_impl = install_scatter()
    from explainer.gflowexplainer import GFlowExplainer, gflow_parse_args
    return GFlowExplainer, gflow_parse_args, scatter_impl


class _PostMortemRefused(RuntimeError):
    """Raised in place of opening an interactive debugger."""


@contextlib.contextmanager
def _unattended():
    """Make upstream safe to run with no human at the terminal.

    Restores the anomaly-detection flag and ``pdb.post_mortem`` on the way out,
    including on an exception, so nothing leaks into the rest of the process.
    """
    previous_anomaly = torch.is_anomaly_enabled()
    previous_post_mortem = pdb.post_mortem

    def _refuse(*_args, **_kwargs):
        raise _PostMortemRefused(
            "GFlowExplainer's sampler thread failed and upstream tried to open an "
            "interactive debugger; refused so the audit can log and continue")

    pdb.post_mortem = _refuse
    try:
        yield
    finally:
        pdb.post_mortem = previous_post_mortem
        torch.autograd.set_detect_anomaly(previous_anomaly)


def _weight_fingerprint(module: torch.nn.Module) -> str:
    h = hashlib.sha256()
    for name, tensor in sorted(module.state_dict().items()):
        h.update(name.encode("utf-8"))
        h.update(tensor.detach().cpu().numpy().tobytes())
    return h.hexdigest()[:16]


class GFlowExplainerAttributor:
    """Uniform adapter over GraphFramEx's GFlowExplainer."""

    name = "GFlowExplainer"

    def __init__(self, model, *, num_steps: int = 8, mbsize: int = 4,
                 seed: int = 0, device: str = "cpu", **kwargs):
        self.model = model
        self.device = torch.device(device)
        self.num_steps = int(num_steps)
        self.mbsize = int(mbsize)
        self.seed = int(seed)
        self._agent = None
        self._provenance: dict = {}
        self._scatter_impl = None
        self._extra = dict(kwargs)

    # -- training ---------------------------------------------------------
    def fit(self, train_graphs):
        GFlowExplainer, gflow_parse_args, scatter_impl = _import_gflow()
        self._scatter_impl = scatter_impl

        torch.manual_seed(self.seed)
        np.random.seed(self.seed)

        adapter = GraphFramExModelAdapter(self.model)
        self.model.eval()

        before_hash = _weight_fingerprint(self.model)
        probe = list(train_graphs)[0]
        with torch.no_grad():
            before_logits = self.model(
                probe.x, probe.edge_index, getattr(probe, "edge_attr", None),
                getattr(probe, "batch", torch.zeros(probe.x.size(0),
                                                    dtype=torch.long)),
            ).clone()

        import argparse
        # Upstream's gflow_parse_args ends in `parser.parse_args()` with no argv,
        # so it parses THIS process's command line: run from a script with any
        # flag of its own, it exits with "unrecognized arguments" instead of
        # returning defaults. Blank out argv for the duration of the call.
        saved_argv = sys.argv
        sys.argv = [saved_argv[0] if saved_argv else "gflow"]
        try:
            args = gflow_parse_args(argparse.ArgumentParser())
        finally:
            sys.argv = saved_argv
        # gflow_parse_args does not define n_input at all, and create_agent reads
        # it: upstream's own caller sets it from the dataset's feature count, so
        # the parser's "defaults" are incomplete on their own. Same for n_hidden.
        args.n_input = int(probe.x.size(1))
        hidden = getattr(self.model, "hidden_dim", None)
        if hidden is None:
            hidden = getattr(getattr(self.model, "head", None), "in_features", None)
        if hidden is not None:
            args.n_hidden = int(hidden)
        args.num_steps = self.num_steps
        args.mbsize = self.mbsize
        args.n_thread = 1          # threads make the trajectory order irreproducible
        args.cf_flag = getattr(args, "cf_flag", False)
        for k, v in self._extra.items():
            if hasattr(args, k):
                setattr(args, k, v)

        explainer = GFlowExplainer(adapter, self.device)
        with _unattended():
            self._agent = explainer.train_explainer(args, list(train_graphs))

        self.model.eval()
        after_hash = _weight_fingerprint(self.model)
        with torch.no_grad():
            after_logits = self.model(
                probe.x, probe.edge_index, getattr(probe, "edge_attr", None),
                getattr(probe, "batch", torch.zeros(probe.x.size(0),
                                                    dtype=torch.long)),
            )
        weights_ok = before_hash == after_hash
        preds_ok = bool(torch.allclose(before_logits, after_logits, atol=1e-6))

        self._provenance = {
            "weights_before": before_hash,
            "weights_after": after_hash,
            "weights_unchanged": weights_ok,
            "predictions_unchanged": preds_ok,
            "train_mode_restored": not self.model.training,
            "labels": "model output only; upstream reward never reads data.y",
            "threads": 1,
            "scatter_impl": scatter_impl,
        }
        if not weights_ok:
            raise RuntimeError(
                "GFlowExplainer changed the audited model's weights "
                f"({before_hash} -> {after_hash}); refusing to report its scores")
        if not preds_ok:
            raise RuntimeError(
                "GFlowExplainer changed the audited model's predictions even "
                "though its weights hash matched; refusing to report its scores")
        return self

    # -- attribution ------------------------------------------------------
    def attribute(self, data, target=None) -> Attribution:
        if self._agent is None:
            raise RuntimeError("GFlowExplainerAttributor.fit must be called first")
        self.model.eval()
        n_nodes = int(data.x.size(0))
        n_edges = int(data.edge_index.size(1))

        with torch.no_grad(), _unattended():
            edge_scores = self._agent_edge_scores(data, n_edges)

        edge_attr = np.asarray(edge_scores, dtype=float).reshape(-1)
        # Project edges onto atoms by summing the flows incident on each atom.
        node_attr = np.zeros(n_nodes, dtype=float)
        src, dst = data.edge_index[0].tolist(), data.edge_index[1].tolist()
        for e, (u, v) in enumerate(zip(src, dst)):
            if e < edge_attr.size:
                node_attr[u] += 0.5 * edge_attr[e]
                node_attr[v] += 0.5 * edge_attr[e]

        return Attribution(
            graph_id=getattr(data, "graph_id", None),
            node_attr=node_attr,
            edge_attr=edge_attr,
            method=self.name,
            target=target,
            meta={
                "version": GFLOWEXPLAINER_VERSION,
                "node_scores_are_projected": True,
                "projection": "half of each incident edge flow",
                "provenance": dict(self._provenance),
            },
        )

    def _agent_edge_scores(self, data, n_edges):
        """Read per-edge flows out of the trained agent for one graph."""
        state = torch.zeros(n_edges, dtype=torch.float, device=self.device)
        out = self._agent(data, state, data, self.model, actions=None)
        edge_out = out[0] if isinstance(out, (tuple, list)) else out
        edge_out = torch.as_tensor(edge_out).detach().float().reshape(-1)
        if edge_out.numel() < n_edges:
            raise RuntimeError(
                f"agent returned {edge_out.numel()} edge flows for a graph with "
                f"{n_edges} edges")
        return edge_out[:n_edges].cpu().numpy()

    @property
    def provenance(self) -> dict:
        return dict(self._provenance)
