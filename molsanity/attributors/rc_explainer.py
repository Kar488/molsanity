"""RCExplainer attributor, wrapping the GraphFramEx distribution.

RCExplainer (Bajaj et al., "Robust Counterfactual Explanations on Graph Neural
Networks", NeurIPS 2021) is one of the explainers Review asked for. It is not a
saliency method: it learns a *policy* that adds edges one at a time, and the
explanation is the order in which edges are chosen. That makes it the only
method in this audit's pool whose native output is a ranking over bonds produced
by a search, which is why it is worth the integration cost even though it is
expensive.

Two consequences shape this wrapper.

**It must be trained before it can explain.** The policy is fitted on graphs the
underlying GNN classifies correctly, so the explainer is a second model with its
own optimisation, not a read-off. The trained policy is cached per (dataset,
backbone, seed) because refitting it for every molecule would be both wasteful
and incomparable across molecules. Training is on the *training* partition only;
feeding it held-out graphs would leak the molecules the audit then scores.

**Its native output is an edge ranking.** This project's ground-truth and
occlusion statistics consume per-atom scores, and this audit has now measured
what projecting bond scores onto atoms costs -- it turns an above-chance result
below chance in a quarter of the cells tested. So the edge ranking is reported
natively in ``edge_attr`` and the projection onto atoms is reported separately in
``node_attr``, flagged in ``meta`` as a projection rather than a native score, so
no table can silently compare it with a method that scores atoms directly.
"""

from __future__ import annotations

import sys
import os
from pathlib import Path

import numpy as np
import torch

from ._graphframex_api import GraphFramExModelAdapter
from .base import Attribution

GRAPHFRAMEX_REPO_ENV = "MOLSANITY_GRAPHFRAMEX_REPO"
# Overridable so the archive is reproducible off this machine: set
# MOLSANITY_GRAPHFRAMEX to the root of a GraphFramEx checkout. GraphFramEx is
# NOT redistributed with MolSanity and carries no licence upstream (see
# LIMITATIONS.md), so the user supplies their own clone.
DEFAULT_GRAPHFRAMEX_REPO = Path(os.environ.get(
    "MOLSANITY_GRAPHFRAMEX", "/home/user/explainers/graphframex"))

#: Bumped when training or the edge-to-node projection changes.
RCEXPLAINER_VERSION = 2  # 2: inference relabelled with the prediction too


class RCExplainerUnavailable(RuntimeError):
    """Raised when the GraphFramEx checkout or a dependency is missing."""


def _import_rcexplainer(repo: Path | None = None):
    import os

    root = Path(os.environ[GRAPHFRAMEX_REPO_ENV]) \
        if os.environ.get(GRAPHFRAMEX_REPO_ENV) \
        else (repo or DEFAULT_GRAPHFRAMEX_REPO)
    code = root / "code"
    if not (code / "explainer" / "rcexplainer.py").exists():
        raise RCExplainerUnavailable(
            f"GraphFramEx checkout not found at {root}. Clone "
            f"https://github.com/GraphFramEx/graphframex there, or set "
            f"${GRAPHFRAMEX_REPO_ENV}.")
    # Appended, not prepended: the checkout contains top-level modules with
    # generic names and must never shadow this project's own.
    if str(code) not in sys.path:
        sys.path.append(str(code))
    # RCExplainer imports scatter_max from torch_scatter, a compiled extension
    # PyG stopped requiring at 2.3 and which is not built here. The shim is
    # verified against a brute-force reference before it is installed, and which
    # of the two was used is recorded in every attribution's meta.
    from ._scatter_shim import install as _install_scatter
    scatter_impl = _install_scatter()

    try:
        from explainer.explainer_utils.rcexplainer.rc_train import (  # type: ignore
            test_policy)
        from explainer.rcexplainer import (  # type: ignore
            RCExplainer_Batch, train_rcexplainer)
    except ModuleNotFoundError as exc:
        raise RCExplainerUnavailable(
            f"GraphFramEx's RCExplainer needs {exc.name}, which is not "
            f"installed.") from exc
    return RCExplainer_Batch, train_rcexplainer, test_policy, scatter_impl


class RCExplainerAttributor:
    """Robust counterfactual edge ranking, via GraphFramEx's distribution."""

    name = "RCExplainer"

    def __init__(self, model, task: str = "graph-classification",
                 train_graphs=None, num_classes: int = 2,
                 hidden_size: int | None = None, batch_size: int = 16,
                 lr: float = 0.01, weight_decay: float = 1e-5,
                 topk_ratio: float = 1.0, max_train_graphs: int = 200,
                 device: str = "cpu", seed: int = 0,
                 repo: Path | None = None):
        if train_graphs is None:
            raise RCExplainerUnavailable(
                "RCExplainer must be fitted before it can explain, so it needs "
                "`train_graphs` from the TRAINING partition. Passing held-out "
                "graphs would leak the molecules the audit then scores.")
        (self._cls, self._train, self._test_policy,
         self._scatter_impl) = _import_rcexplainer(repo)
        self.model = model
        self.task = task
        self.device = device
        self.seed = seed
        self.num_classes = num_classes
        self.batch_size = batch_size
        self.max_train_graphs = max_train_graphs

        self.adapter = GraphFramExModelAdapter(model, num_classes=num_classes)
        self.adapter.eval()

        # Infer the representation width from the model rather than trusting a
        # config: the policy's layer sizes must match the graph representation
        # it consumes, and a mismatch would fail deep inside the policy.
        if hidden_size is None:
            probe = train_graphs[0]
            with torch.no_grad():
                rep = self.adapter.get_graph_rep(
                    probe.x, probe.edge_index,
                    getattr(probe, "edge_attr", None),
                    torch.zeros(probe.x.size(0), dtype=torch.long))
            hidden_size = int(rep.size(-1))
        self.hidden_size = hidden_size

        self.policy = self._fit(train_graphs, lr, weight_decay, topk_ratio)

    class _IndexableGraphs:
        """A list of graphs that indexes like a PyG dataset.

        ``filter_correct_data_batch`` drops the graphs the GNN gets wrong by
        writing ``dataset[graph_mask]`` with a boolean tensor, which a plain
        list cannot do. Rather than require callers to hand over a PyG dataset
        -- which would stop this attributor working on any molecule list the
        audit assembles -- the list is wrapped so that integer, slice, list and
        tensor indexing all behave as the explainer expects.
        """

        def __init__(self, graphs):
            self._graphs = list(graphs)

        def __len__(self):
            return len(self._graphs)

        def __iter__(self):
            return iter(self._graphs)

        def __getitem__(self, key):
            if isinstance(key, (int, np.integer)):
                return self._graphs[int(key)]
            if isinstance(key, slice):
                return type(self)(self._graphs[key])
            if torch.is_tensor(key):
                if key.dtype == torch.bool:
                    idx = torch.nonzero(key, as_tuple=False).ravel().tolist()
                else:
                    idx = key.ravel().tolist()
                return type(self)([self._graphs[int(i)] for i in idx])
            if isinstance(key, (list, tuple, np.ndarray)):
                keys = list(key)
                if keys and isinstance(keys[0], (bool, np.bool_)):
                    return type(self)([g for g, k in zip(self._graphs, keys)
                                       if k])
                return type(self)([self._graphs[int(i)] for i in keys])
            raise TypeError(f"cannot index graphs with {type(key)!r}")

    @staticmethod
    def _weight_fingerprint(model: torch.nn.Module) -> str:
        """A hash of every predictor parameter, for before/after comparison."""
        import hashlib

        h = hashlib.sha256()
        for name, p in sorted(model.state_dict().items()):
            h.update(name.encode("utf-8"))
            h.update(p.detach().cpu().numpy().tobytes())
        return h.hexdigest()[:16]

    def _relabel_with_predictions(self, graphs):
        """Replace each graph's ``y`` with the model's own predicted class.

        Upstream uses the ground-truth label twice: to pick which per-class head
        scores an edge (``graph.y[ava_action_batch]``) and inside the reward. An
        explainer that is told the right answer is not explaining the model, it
        is explaining the dataset -- and this audit's whole subject is the gap
        between those two things, so using it here would be self-defeating.

        The graphs are cloned, so the caller's dataset is untouched.
        """
        out = []
        with torch.no_grad():
            for g in graphs:
                c = g.clone()
                batch = torch.zeros(c.num_nodes, dtype=torch.long)
                logits = self.model(c.x, c.edge_index,
                                    getattr(c, "edge_attr", None), batch)
                pred = int(logits.argmax(dim=-1).item())
                c.y = torch.tensor([pred], dtype=torch.long)
                out.append(c)
        return out

    def _fit(self, train_graphs, lr, weight_decay, topk_ratio):
        from torch_geometric.loader import DataLoader

        torch.manual_seed(self.seed)
        graphs = list(train_graphs)[: self.max_train_graphs]
        graphs = self._relabel_with_predictions(graphs)
        n_val = max(1, len(graphs) // 10)
        train_split = self._IndexableGraphs(graphs[:-n_val])
        test_split = self._IndexableGraphs(graphs[-n_val:])
        loader = {
            "train": DataLoader(list(train_split),
                                batch_size=self.batch_size, shuffle=True),
            "test": DataLoader(list(test_split), batch_size=1,
                               shuffle=False),
        }
        # Freeze the audited predictor BEFORE the explainer is built.
        #
        # RCExplainer_Batch assigns `self.model = model`, which registers the
        # predictor as a submodule, and `get_optimizer` defaults to
        # `scope='all'` -> `self.parameters()`. Upstream therefore hands the
        # audited model's weights to Adam: training the explainer would update
        # the very model the audit is measuring, and with weight_decay set it
        # would drift even where gradients are small. Nothing downstream would
        # report this -- the attributions would simply describe a different
        # model than the checkpoint.
        for prm in self.model.parameters():
            prm.requires_grad_(False)
        before = self._weight_fingerprint(self.model)
        with torch.no_grad():
            probe = graphs[0]
            pred_before = self.model(
                probe.x, probe.edge_index, getattr(probe, "edge_attr", None),
                torch.zeros(probe.num_nodes, dtype=torch.long)).clone()

        explainer = self._cls(self.adapter, self.device, self.num_classes,
                              hidden_size=self.hidden_size)

        # Belt as well as braces: restrict the optimizer to the explainer's own
        # generators, which is upstream's own non-'all' branch. `train_rcexplainer`
        # calls get_optimizer() with no scope, so the instance's method is bound
        # to force it.
        _get_optimizer = explainer.get_optimizer

        def _restricted(lr=lr, weight_decay=weight_decay, scope="explainer"):
            return _get_optimizer(lr=lr, weight_decay=weight_decay,
                                  scope=scope)

        explainer.get_optimizer = _restricted
        n_opt = sum(p.numel() for p in
                    (list(explainer.edge_action_rep_generator.parameters())
                     + list(explainer.edge_action_prob_generator.parameters())))

        policy = self._train(explainer, train_split, test_split, loader,
                             self.batch_size, lr, weight_decay, topk_ratio)

        # Verify, do not assume. If a single predictor weight moved, every
        # attribution from this policy describes a model that is not the
        # checkpoint, so the run must fail rather than report.
        after = self._weight_fingerprint(self.model)
        if after != before:
            raise RuntimeError(
                "RCExplainer training changed the audited model's weights "
                f"({before} -> {after}). The attributions would describe a "
                "different model than the checkpoint.")
        # Restore eval mode before comparing. `train_policy` calls
        # `rc_explainer.train()`, and because the predictor is a SUBMODULE of
        # the explainer that call flips the audited model into training mode:
        # dropout becomes live and BatchNorm would update its running
        # statistics. This is a third contamination path beyond the optimizer
        # and the labels, and the prediction check below is what caught it --
        # weights and buffers were bit-identical and the predictions still
        # moved.
        self.model.eval()
        with torch.no_grad():
            pred_after = self.model(
                probe.x, probe.edge_index, getattr(probe, "edge_attr", None),
                torch.zeros(probe.num_nodes, dtype=torch.long))
        if not torch.equal(pred_before, pred_after):
            raise RuntimeError(
                "RCExplainer training changed the audited model's predictions "
                "even though its weights hash matched; refusing to report.")
        if self.model.training:
            raise RuntimeError("the audited model is still in training mode")
        self.provenance = {"weights_before": before, "weights_after": after,
                           "train_mode_restored": True,
                           "weights_unchanged": True,
                           "predictions_unchanged": True,
                           "optimized_parameters": int(n_opt),
                           "labels": "model predictions, not ground truth"}
        return policy

    def attribute(self, data, target: int | None = None) -> Attribution:
        # Guaranteed again here: test_policy calls rc_explainer.eval(), which
        # would also flip the predictor, but nothing upstream guarantees the
        # order, and a dropout-active forward would silently randomise scores.
        self.model.eval()
        d = data.clone()
        if getattr(d, "batch", None) is None:
            d.batch = torch.zeros(d.num_nodes, dtype=torch.long)
        # Relabel at INFERENCE as well as during training. `_run_batch` reads
        # `graph.y[ava_action_batch]` to choose which per-class head scores an
        # edge, so a policy handed the ground-truth label explains the label and
        # not the prediction -- on exactly the molecules where the model is
        # wrong, which are the molecules this audit most needs to be right
        # about. Fixing only the training path, as the first version did, left
        # the leak in place for every explanation.
        with torch.no_grad():
            logits = self.model(d.x, d.edge_index,
                                getattr(d, "edge_attr", None), d.batch)
        predicted = int(logits.argmax(dim=-1).item())
        d.y = torch.tensor([predicted], dtype=torch.long)
        ranking = self._test_policy(self.policy, self.adapter, d, self.device)
        ranking = np.asarray(ranking.detach().cpu(), dtype=float).ravel()
        # The policy returns the step at which each edge was added; earlier is
        # more important, so the mask inverts the rank, exactly as GraphFramEx
        # does when it hands the result to its own metrics.
        edge_score = 1.0 - ranking / max(len(ranking), 1)

        n = int(d.num_nodes)
        ei = d.edge_index.detach().cpu().numpy()
        node_score = np.zeros(n, dtype=float)
        counts = np.zeros(n, dtype=float)
        for k in range(ei.shape[1]):
            for v in (ei[0, k], ei[1, k]):
                node_score[v] += edge_score[k] if k < edge_score.shape[0] else 0.0
                counts[v] += 1.0
        node_score = np.divide(node_score, np.maximum(counts, 1.0))

        return Attribution(
            graph_id=int(getattr(data, "graph_id", -1)),
            node_attr=node_score,
            edge_attr=edge_score,
            method=self.name,
            target=predicted if target is None else target,
            meta={"rcexplainer_version": RCEXPLAINER_VERSION,
                  "hidden_size": self.hidden_size,
                  "n_train_graphs": self.max_train_graphs,
                  # Stated so no table compares this with a native atom score.
                  "node_scores_are_projected": True,
                  "projection": "mean of incident edge scores",
                  "explained_class": predicted,
                  "inference_labels": "model prediction, not ground truth",
                  "scatter_impl": self._scatter_impl,
                  **getattr(self, "provenance", {})},
        )
