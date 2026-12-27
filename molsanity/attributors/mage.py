"""MAGE attributor, wrapping the authors' Myerson--Taylor implementation.

MAGE is the Myerson--Taylor Structure-Aware Graph Explainer (Bui, Nguyen,
Nguyen and Ying, ICML 2024, PMLR 235:4854--4883). Review asked for it by name,
and an earlier triage in this project excluded it on the basis of a *different*
repository that merely shares the acronym; that exclusion was withdrawn after
reading the published paper, which states that MAGE is post hoc and black-box
("only require querying the model's output") and per-instance ("for a given
graph input"). It therefore fits this audit's attributor contract, and the
official implementation at https://github.com/ngocbh/MAGE is driven here rather
than reimplemented.

What MAGE computes is not a per-atom saliency. It decomposes the model's payoff
into *node values and the interaction values among nodes*, using the
Myerson--Taylor interaction index, which unlike Shapley--Taylor respects the
graph's connectivity: a coalition's worth is the sum over its connected
components, so a disconnected set of atoms is not credited as though it were a
fragment. It then searches for connected motifs under that decomposition.

Two conversions are needed to reach this audit's schema, and both are lossy in
ways stated where MAGE results are reported.

The first is from an interaction *matrix* to a per-node vector. The audit's
ground-truth and occlusion statistics consume one score per atom. Taking only
the diagonal would discard exactly the interaction structure that is MAGE's
contribution, so each atom is credited with its own value plus half of every
interaction it participates in. That is the allocation under which the
per-atom scores sum to the total payoff, which is the Shapley--Taylor
efficiency axiom; it is a choice, not the only one, and it means a pair of
atoms that matter only jointly are each credited with half of their joint
effect rather than neither being credited alone.

The second is that ``explain`` also returns a discrete motif set, which this
wrapper records in ``meta`` rather than using as the score, so that MAGE is
compared on a continuous ranking like the rest of the pool instead of being
handicapped by a hard mask the rank statistics cannot order within.

Cost is the real constraint, and it is why MAGE is not in the default pool. The
paper notes the space of connected subgraphs is "still exponential in |V|" and
samples it by Monte Carlo; with ``num_samples`` at the authors' default this
runs on the order of a minute per molecule on CPU, comparable to SubgraphX.
"""

from __future__ import annotations

import contextlib
import sys
import os
from pathlib import Path

import numpy as np
import torch

from .base import Attribution

#: Where the authors' repository is cloned. Kept out of the package so the
#: dependency is explicit and absent installs fail loudly rather than silently
#: falling back to something that is not MAGE.
MAGE_REPO_ENV = "MOLSANITY_MAGE_REPO"
# Overridable so the archive is reproducible off this machine: set
# MOLSANITY_MAGE_REPO to the root of a MAGE checkout. MAGE is NOT redistributed
# with MolSanity and carries no licence upstream (see LIMITATIONS.md), so the
# user supplies their own clone.
DEFAULT_MAGE_REPO = Path(os.environ.get(
    "MOLSANITY_MAGE_REPO", "/home/user/explainers/MAGE"))

#: Bumped when the conversion from interaction matrix to per-node score
#: changes, so results computed under different allocations are not pooled.
MAGE_VERSION = 2  # 2: the symmetric-interaction double-count fixed


def _import_mage(repo: Path | None = None):
    """Import the authors' ``Mage`` and PyG masker, without installing them.

    The repository is a research checkout rather than a package: it has no
    ``setup.py`` and its modules import each other by top-level name
    (``from mage.indices import ...``), so it only imports with its root on
    ``sys.path``. It is appended rather than prepended so that a module in the
    checkout cannot shadow one of this project's own.
    """
    import os
    import types

    root = Path(os.environ.get(MAGE_REPO_ENV, "")) if os.environ.get(
        MAGE_REPO_ENV) else (repo or DEFAULT_MAGE_REPO)
    if not (root / "mage" / "mage.py").exists():
        raise ImportError(
            f"MAGE checkout not found at {root}. Clone "
            f"https://github.com/ngocbh/MAGE there, or set "
            f"${MAGE_REPO_ENV}.")
    if str(root) not in sys.path:
        sys.path.append(str(root))

    # PyG renamed ``torch_geometric.utils.subgraph`` to ``._subgraph`` at 2.5
    # and kept both helpers exported from ``torch_geometric.utils``. MAGE
    # imports the old path. Aliasing a shim into ``sys.modules`` keeps the
    # authors' checkout unmodified, so what runs is their published code and a
    # fresh clone needs no patching; editing their tree would make the result
    # untraceable to the paper.
    import torch_geometric.utils as _tgu
    if "torch_geometric.utils.subgraph" not in sys.modules:
        try:
            import torch_geometric.utils.subgraph  # type: ignore # noqa: F401
        except ModuleNotFoundError:
            _shim = types.ModuleType("torch_geometric.utils.subgraph")
            for _name in ("k_hop_subgraph", "get_num_hops", "subgraph",
                          "bipartite_subgraph"):
                if hasattr(_tgu, _name):
                    setattr(_shim, _name, getattr(_tgu, _name))
            sys.modules["torch_geometric.utils.subgraph"] = _shim

    # ``mage.maskers.__init__`` imports an ImageMasker that needs torchvision
    # and scikit-image, for explaining image classifiers. The molecular path
    # never constructs it, and installing torchvision here risks moving the
    # torch pin underneath every other attributor -- the same hazard that cost
    # this project all of its Integrated Gradients cells when DIG's captum pin
    # was honoured. So only that one module is stubbed, before the package
    # imports it; everything actually used is the authors' own code.
    if "mage.maskers.image_masker" not in sys.modules:
        try:
            import torchvision  # type: ignore # noqa: F401
        except ModuleNotFoundError:
            _img = types.ModuleType("mage.maskers.image_masker")

            class _ImageMaskerUnavailable:  # pragma: no cover - never built
                def __init__(self, *a, **k):
                    raise ImportError(
                        "MAGE's ImageMasker needs torchvision, which this "
                        "environment deliberately does not install; it is not "
                        "used for molecular graphs.")

            _img.ImageMasker = _ImageMaskerUnavailable
            sys.modules["mage.maskers.image_masker"] = _img

    from mage.mage import Mage  # type: ignore
    from mage.maskers import PyGDataMasker  # type: ignore
    return Mage, PyGDataMasker


@contextlib.contextmanager
def _free_milp_solver(time_limit: float = 30.0):
    """Route MAGE's motif search from MOSEK to an installed free solver.

    The authors' ``motif_search`` calls ``prob.solve(solver=cp.MOSEK, ...)``,
    with GUROBI and CPLEX offered as commented alternatives -- three commercial
    solvers, none of them licensed here. The program itself is a mixed-integer
    *linear* program: the objective is ``Maximize(sum(u))``, every constraint is
    linear, and the integrality is in two boolean variables. A MILP's optimum is
    a property of the program and not of the solver, so substituting HiGHS
    changes the time to reach it and the numerical tolerance, not what is being
    optimised. That is the reason this is a legitimate substitution and not a
    silent change of method, and it is the one deviation from the authors'
    configuration -- recorded in each attribution's ``meta`` so no result can be
    read as having used theirs.

    Patching is scoped to the call rather than applied globally, and restores
    the original on exit, so nothing else in the process sees a changed cvxpy.
    """
    import cvxpy as cp

    installed = set(cp.installed_solvers())
    for cand in ("HIGHS", "SCIP", "GLPK_MI", "CBC"):
        if cand in installed:
            chosen = cand
            break
    else:
        raise ImportError(
            "MAGE's motif search needs a mixed-integer solver. None of HIGHS, "
            "SCIP, GLPK_MI or CBC is installed, and the authors' default "
            "(MOSEK) is commercial. Install highspy.")

    original = cp.Problem.solve

    def _solve(self, *args, **kwargs):
        if kwargs.get("solver") in {getattr(cp, "MOSEK", "MOSEK"),
                                   getattr(cp, "GUROBI", "GUROBI"),
                                   getattr(cp, "CPLEX", "CPLEX")}:
            kwargs.pop("mosek_params", None)
            kwargs["solver"] = chosen
            if chosen == "HIGHS":
                kwargs.setdefault("time_limit", time_limit)
        return original(self, *args, **kwargs)

    cp.Problem.solve = _solve
    try:
        yield chosen
    finally:
        cp.Problem.solve = original


class _DataCallAdapter(torch.nn.Module):
    """Present a MolSanity backbone under the calling convention MAGE uses.

    MAGE's reward function calls ``model(data=data)`` and reads logits off the
    result; MolSanity backbones take ``(x, edge_index, edge_attr, batch)``
    positionally. This adapter is the whole of the impedance match, and it is a
    wrapper rather than a change to the backbones because the backbones' own
    signature is what every other attributor in the pool is written against.

    It also supplies ``batch`` when MAGE hands over a masked single graph with
    none, and tolerates the empty graph MAGE probes for its normalisation
    baseline.
    """

    def __init__(self, model: torch.nn.Module):
        super().__init__()
        self.model = model

    def forward(self, data=None, **kwargs):
        if data is None:
            raise TypeError("MAGE calls model(data=...); got no data")
        x = data.x
        batch = getattr(data, "batch", None)
        if batch is None:
            batch = x.new_zeros(x.size(0), dtype=torch.long)
        return self.model(x, data.edge_index,
                          getattr(data, "edge_attr", None), batch)


class MageAttributor:
    """Myerson--Taylor interaction attributions, via the authors' code."""

    name = "MAGE"

    def __init__(self, model, task: str = "graph-classification",
                 num_motifs: int = 1, beta: float = 0.1,
                 num_samples: int = 200, ord: int = 2,
                 method: str = "myt", repo: Path | None = None,
                 device: str = "cpu", seed: int = 0):
        self.model = model
        self.task = task
        self.num_motifs = num_motifs
        self.beta = beta
        self.num_samples = num_samples
        self.ord = ord
        self.method = method
        self.device = device
        self.seed = seed
        self._Mage, self._Masker = _import_mage(repo)

    def attribute(self, data, target: int | None = None) -> Attribution:
        model = _DataCallAdapter(self.model).to(self.device)
        model.eval()
        masker = self._Masker(method="split")
        explainer = self._Mage(model, masker, payoff_type="norm_prob",
                               random_state=self.seed, device=self.device)

        with _free_milp_solver() as solver:
            motifs, info = explainer.explain(
                data, num_motifs=self.num_motifs, beta=self.beta,
                num_samples=self.num_samples, ord=self.ord,
                method=self.method,
                target_class="max" if target is None else int(target))

        indices = np.asarray(info["indices"], dtype=float)
        n = int(data.x.size(0))

        # Allocate the interaction matrix onto atoms: own value plus half of
        # each interaction. Under this split the per-atom scores sum to the
        # total payoff. See the module docstring for what it costs.
        allocation = None
        if indices.ndim == 2 and indices.shape[0] >= n:
            m = indices[:n, :n]
            own = np.diag(m).copy()
            off = m - np.diag(np.diag(m))
            # MAGE returns a SYMMETRIC interaction matrix: each pair's value is
            # stored at both (i, j) and (j, i). So ``off.sum(axis=1)[i]``
            # already counts every partner of i exactly once, and half of that
            # is i's share under the efficiency split. Adding the column sum as
            # well -- as the first version of this wrapper did -- counts the
            # same interaction twice and hands each atom the WHOLE interaction
            # mass instead of half, breaking the property the split was chosen
            # for. Symmetry is checked rather than assumed, because an
            # implementation that stored only the upper triangle would need the
            # row and column sums added.
            symmetric = np.allclose(off, off.T, atol=1e-10)
            if symmetric:
                signed = own + 0.5 * off.sum(axis=1)
                allocation = "own + half of each symmetric interaction"
            else:
                signed = own + 0.5 * (off.sum(axis=1) + off.sum(axis=0))
                allocation = "own + half of row and column sums (asymmetric)"
        else:  # a 1-D index vector (ord=1) needs no allocation
            signed = np.asarray(indices, dtype=float).ravel()[:n]
        if signed.shape[0] < n:  # masker dropped isolated atoms
            signed = np.concatenate(
                [signed, np.zeros(n - signed.shape[0], dtype=float)])

        motif_nodes = sorted({int(v) for mt in (motifs or []) for v in mt}) \
            if motifs is not None else []

        return Attribution(
            graph_id=int(getattr(data, "graph_id", -1)),
            node_attr=np.abs(signed),
            node_attr_signed=signed,
            edge_attr=None,
            method=self.name,
            target=target,
            meta={"mage_version": MAGE_VERSION,
                  "num_samples": self.num_samples,
                  "ord": self.ord,
                  "allocation": allocation,
                  "interaction_method": self.method,
                  # The authors use MOSEK; see _free_milp_solver.
                  "milp_solver": solver,
                  # The discrete motif MAGE selected, recorded but not scored.
                  "motif_nodes": motif_nodes,
                  "num_queries": info.get("related_preds", {}).get(
                      "num_queries"),
                  "running_time": info.get("related_preds", {}).get(
                      "running_time")},
        )
