"""Reference baselines: what a localisation score looks like with no model.

Review asked for comparison against simple structural and random baselines. The
audit had none, which leaves every score in the paper uninterpretable in one
specific way: a reader cannot tell whether 0.73 AUROC means the attributor found
the motif, or means the motif happens to sit on high-degree atoms that any
structural heuristic would have picked out.

Three baselines, all deliberately model-blind. None of them looks at the trained
network at all: they take the graph and nothing else. That is the point. An
attributor that cannot beat them has not been shown to read the model.

``Random``
    Uniform noise per atom. Fixes the floor empirically rather than assuming
    AUROC 0.5: with few labelled atoms per molecule and scores pooled across
    molecules, the realised floor need not land exactly on the nominal one, and
    the paper should quote the measured value.

``Degree``
    The atom's degree. The cheapest structural confound, and the one that
    matters most for planted-motif benchmarks, where an injected house or cycle
    changes local connectivity by construction.

``RingMembership``
    1.0 for an atom in any ring, else 0.0, computed from the graph's own cycle
    structure rather than from RDKit, so it works on datasets with no SMILES.
    Many chemically motivated answer keys are ring systems, so a key that a ring
    detector already answers is not testing attribution.

Each is seeded and deterministic. ``Random`` derives its seed from the graph id
as well as the run seed, so two molecules in one cell do not receive the same
noise, and re-running a cell reproduces it exactly.
"""

from __future__ import annotations

import numpy as np

from .base import Attribution


class _ModelBlindBaseline:
    """Common plumbing: baselines accept a model and then ignore it."""

    #: Subclasses set this; it lands in ``Attribution.method``.
    name = "Baseline"

    def __init__(self, model=None, task: str = "graph-classification",
                 seed: int = 0, **_ignored):
        # The model is accepted so the adapter is drop-in with every other
        # attributor, and kept only so a reader of a record can see which cell
        # it came from. It is never consulted.
        self._task = task
        self._seed = int(seed)

    def _scores(self, data) -> np.ndarray:  # pragma: no cover - abstract
        raise NotImplementedError

    def attribute(self, data, target: int | None = None) -> Attribution:
        scores = np.asarray(self._scores(data), dtype=float).reshape(-1)
        n = int(data.num_nodes)
        if scores.shape[0] != n:
            raise ValueError(
                f"{self.name}: produced {scores.shape[0]} scores for {n} atoms")
        return Attribution(
            graph_id=int(getattr(data, "graph_id", -1)),
            node_attr=np.abs(scores),
            # A baseline has no notion of direction: a degree is not a
            # contribution with a sign. Reporting None rather than zero keeps it
            # out of the signed analyses instead of entering them as neutral.
            node_attr_signed=None,
            edge_attr=None,
            edge_attr_signed=None,
            method=self.name,
            target=target,
            meta={"model_blind": True, "seed": self._seed},
        )


class RandomBaseline(_ModelBlindBaseline):
    """Uniform noise, seeded per (run seed, molecule).

    The per-molecule part is not optional, and getting it wrong is not a subtle
    error. The first version keyed off ``data.graph_id``, defaulting to -1 when
    absent. SynthMotifs graphs carry no ``graph_id``, so all 1000 received the
    identical noise vector; because the injected motif sits at fixed node
    indices, one unlucky draw became a systematic pooled AUROC of 0.280 --- a
    random baseline reported as well below chance, which is exactly the kind of
    number that looks like a finding.

    So the identifier is taken from ``graph_id`` when the dataset provides one
    and from a per-instance call counter otherwise. The counter is deterministic
    given call order, which both the audit and the floor script fix, and it
    cannot silently collapse to a constant.
    """

    name = "Random"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._calls = 0

    def _scores(self, data) -> np.ndarray:
        gid = getattr(data, "graph_id", None)
        key = int(gid) if gid is not None else self._calls
        self._calls += 1
        rng = np.random.default_rng((self._seed + 1) * 1_000_003 + key)
        return rng.random(int(data.num_nodes))


class DegreeBaseline(_ModelBlindBaseline):
    """Node degree, counting each incident edge once per direction as stored."""

    name = "Degree"

    def _scores(self, data) -> np.ndarray:
        n = int(data.num_nodes)
        deg = np.zeros(n, dtype=float)
        ei = data.edge_index.detach().cpu().numpy()
        for node in ei[0]:
            deg[int(node)] += 1.0
        return deg


class RingMembershipBaseline(_ModelBlindBaseline):
    """1.0 for atoms on a cycle, 0.0 otherwise, from the graph alone.

    Computed with networkx's cycle basis over the undirected graph rather than
    from RDKit, so it applies to the synthetic datasets too, which have no
    SMILES to parse.
    """

    name = "RingMembership"

    def _scores(self, data) -> np.ndarray:
        import networkx as nx

        n = int(data.num_nodes)
        g = nx.Graph()
        g.add_nodes_from(range(n))
        ei = data.edge_index.detach().cpu().numpy()
        g.add_edges_from(zip(ei[0].tolist(), ei[1].tolist()))
        g.remove_edges_from(nx.selfloop_edges(g))
        out = np.zeros(n, dtype=float)
        for cycle in nx.cycle_basis(g):
            for node in cycle:
                out[int(node)] = 1.0
        return out


#: Name -> class, for build_attributor.
BASELINES = {
    RandomBaseline.name: RandomBaseline,
    DegreeBaseline.name: DegreeBaseline,
    RingMembershipBaseline.name: RingMembershipBaseline,
}
