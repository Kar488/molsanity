"""Four checks on an answer key, run before any attributor is scored.

Analytical chemistry does not run samples on an instrument until a system
suitability test has shown the instrument fit to measure. Attribution
benchmarking has no equivalent, and this module is ours.

Each check below exists because a key in this project failed it and the
failure was discovered only after the experiment that it invalidated. They are
collected here so that a new key can be checked in one call rather than by
remembering four separate scripts.

Checks 1, 2 and 4 need only the graphs and their masks. Check 3 needs a trained
model, and it is the one that a readable, correctly aligned, experimentally
grounded key can still fail.

No check returns a pass/fail verdict against a threshold. We have four keys,
and thresholds drawn from four observations would be invented rather than
derived. Every check returns the measurement and the comparison that makes it
readable; deciding what is acceptable is the caller's, and should be declared
before the key is built.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

#: Bumped when a check changes what it measures, so a stored report cannot be
#: compared across incompatible definitions.
SUITABILITY_VERSION = 1

#: Label-free atom rankings used by check 4. Each must be non-negative: the
#: audit's AUROC ranks by magnitude, so a signed score and its negation would
#: score identically.
STRUCTURAL_BASELINES = ("in_ring", "degree", "centrality", "peripherality",
                        "random")


@dataclass
class KeyReport:
    """The four checks' measurements for one key."""

    name: str
    version: int = SUITABILITY_VERSION
    readable: dict = field(default_factory=dict)
    resolution: dict = field(default_factory=dict)
    model_use: dict = field(default_factory=dict)
    structural: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "suitability_version": self.version,
            "check_1_readable": self.readable,
            "check_2_resolution": self.resolution,
            "check_3_model_use": self.model_use,
            "check_4_structural_baselines": self.structural,
            "notes": self.notes,
        }


# ----------------------------------------------------------- check 1: readable

def check_readable(graphs, masks) -> dict:
    """Is every mask a usable binary label over the right atoms?

    A mask that is out of range, the wrong length, all-zero or all-one is not
    a hard key: it is an undefined AUROC, and an arm carrying one is dropped
    silently rather than scored. Counting them is the difference between "no
    signal" and "never measured".
    """
    n_graphs = 0
    wrong_length = 0
    out_of_range = 0
    all_zero = 0
    all_one = 0
    usable = 0
    sizes = []
    for g, m in zip(graphs, masks):
        n_graphs += 1
        if m is None:
            wrong_length += 1
            continue
        arr = np.asarray(m).reshape(-1)
        n = int(getattr(g, "num_nodes", len(arr)))
        if arr.shape[0] != n:
            wrong_length += 1
            continue
        if ((arr != 0) & (arr != 1)).any():
            out_of_range += 1
            continue
        s = int(arr.sum())
        if s == 0:
            all_zero += 1
            continue
        if s == n:
            all_one += 1
            continue
        usable += 1
        sizes.append(s / n)
    return {
        "graphs": n_graphs,
        "usable": usable,
        "wrong_length": wrong_length,
        "non_binary": out_of_range,
        "all_zero_mask": all_zero,
        "all_one_mask": all_one,
        "mean_frac_atoms_labelled": float(np.mean(sizes)) if sizes else None,
    }


# --------------------------------------------------------- check 2: resolution

def check_resolution(graphs, masks, max_atoms: int | None = None) -> dict:
    """Does the key name specific atoms, or a large fraction of the molecule?

    A key that marks half the molecule is not wrong, but it cannot distinguish
    an attributor that found the cause from one that found the scaffold. A
    congeneric corpus can be large and still resolve no atom at all; that is a
    property of the corpus and is countable before any model is trained.
    """
    counts = []
    for g, m in zip(graphs, masks):
        if m is None:
            continue
        arr = np.asarray(m).reshape(-1)
        n = int(getattr(g, "num_nodes", len(arr)))
        if arr.shape[0] != n:
            continue
        s = int(arr.sum())
        if 0 < s < n:
            counts.append(s)
    if not counts:
        return {"resolved_graphs": 0, "median_atoms_labelled": None,
                "note": "no graph carries a usable mask: the key resolves "
                        "no atom and nothing can be scored against it"}
    out = {
        "resolved_graphs": len(counts),
        "median_atoms_labelled": float(np.median(counts)),
        "mean_atoms_labelled": float(np.mean(counts)),
        "max_atoms_labelled": int(max(counts)),
    }
    if max_atoms is not None:
        out["threshold"] = int(max_atoms)
        out["within_threshold"] = int(sum(1 for c in counts if c <= max_atoms))
    return out


# ---------------------------------------------------------- check 3: model use

def check_model_use(model, graphs, masks, target: int = 0,
                    task: str = "graph-classification",
                    limit: int | None = None) -> dict:
    """Does the model's prediction depend on the atoms the key marks?

    This is the check a readable, aligned, experimentally grounded key can
    still fail, and the one whose failure invalidated a fully powered test in
    this project. It occludes the labelled atoms and the complement and
    compares how far the prediction moves. No attributor is involved: a key
    that fails here cannot test an attributor at all, because a faithful
    attribution would correctly decline to point at the labelled atoms.
    """
    from .rationale import rationale_use

    reliances = []
    uses = 0
    scored = 0
    for i, (g, m) in enumerate(zip(graphs, masks)):
        if limit is not None and scored >= limit:
            break
        if m is None:
            continue
        arr = np.asarray(m).reshape(-1)
        if arr.shape[0] != int(getattr(g, "num_nodes", -1)):
            continue
        if not (0 < arr.sum() < arr.shape[0]):
            continue
        try:
            ru = rationale_use(model, g, arr, target=int(target), task=task)
        except Exception:  # one molecule must never abort the check
            continue
        r = ru.get("reliance")
        if r is None or r != r:
            continue
        scored += 1
        reliances.append(float(r))
        if ru.get("uses_rationale"):
            uses += 1
    if not reliances:
        return {"scored": 0, "note": "no molecule could be scored"}
    return {
        "scored": scored,
        "mean_reliance": float(np.mean(reliances)),
        "median_reliance": float(np.median(reliances)),
        "uses_rationale": uses,
        "uses_rationale_frac": uses / scored,
    }


# ------------------------------------------------- check 4: structural baseline

def _structural_scores(graph, which: str, rng: np.random.Generator) -> np.ndarray:
    """A label-free per-atom ranking, built from the graph alone."""
    import networkx as nx

    n = int(graph.num_nodes)
    if which == "random":
        return rng.random(n)
    ei = np.asarray(graph.edge_index)
    g = nx.Graph()
    g.add_nodes_from(range(n))
    g.add_edges_from((int(a), int(b)) for a, b in zip(ei[0], ei[1]))
    if which == "degree":
        return np.array([float(g.degree(i)) for i in range(n)])
    if which == "in_ring":
        ring: set[int] = set()
        for cycle in nx.cycle_basis(g):
            ring.update(cycle)
        return np.array([1.0 if i in ring else 0.0 for i in range(n)])
    ecc = np.zeros(n, dtype=float)
    for comp in nx.connected_components(g):
        sub = g.subgraph(comp)
        if sub.number_of_nodes() < 2:
            continue
        for node, e in nx.eccentricity(sub).items():
            ecc[node] = float(e)
    if which == "peripherality":
        return ecc
    if which == "centrality":
        return float(ecc.max()) - ecc
    raise ValueError(which)


def check_structural_baselines(graphs, masks, seed: int = 0) -> dict:
    """Does a trivial ranking of the atoms already answer the key?

    A key whose labelled atoms all sit where a structural ranking puts them
    hands a score to any attributor sharing that bias and penalises any that
    does not, for reasons unrelated to faithfulness.

    A baseline far from chance is a reason to be careful, **not** a licence to
    discount a low score: in this project a synthetic key more peripheral than
    either experimental key was still localised well above chance, so geometry
    can depress a score without being sufficient to. ``random`` is a control
    and must land at chance, or the measurement is not readable at all.
    """
    from .groundtruth import attribution_gt_scores

    rng = np.random.default_rng(seed)
    per: dict[str, list[float]] = {b: [] for b in STRUCTURAL_BASELINES}
    for g, m in zip(graphs, masks):
        if m is None:
            continue
        arr = np.asarray(m).reshape(-1).astype(int)
        if arr.shape[0] != int(getattr(g, "num_nodes", -1)):
            continue
        if not (0 < arr.sum() < arr.shape[0]):
            continue
        for b in STRUCTURAL_BASELINES:
            try:
                s = attribution_gt_scores(_structural_scores(g, b, rng), arr)
            except Exception:
                continue
            if s["auroc"] == s["auroc"]:
                per[b].append(s["auroc"])
    out = {"seed": seed, "baselines": {}}
    for b in STRUCTURAL_BASELINES:
        xs = per[b]
        if not xs:
            out["baselines"][b] = {"n": 0}
            continue
        mean = float(np.mean(xs))
        if len(xs) > 1:
            se = float(np.std(xs, ddof=1)) / (len(xs) ** 0.5)
            lo, hi = mean - 1.96 * se, mean + 1.96 * se
        else:
            lo = hi = float("nan")
        out["baselines"][b] = {
            "mean_auroc": mean, "ci_lo": lo, "ci_hi": hi, "n": len(xs),
            "excludes_chance": bool(len(xs) > 1 and (hi < 0.5 or lo > 0.5)),
        }
    ctrl = out["baselines"].get("random", {})
    out["control_at_chance"] = bool(
        ctrl.get("n", 0) > 1 and abs(ctrl["mean_auroc"] - 0.5) < 0.05)
    if not out["control_at_chance"] and ctrl.get("n", 0) > 1:
        out["note"] = ("the random control is off chance, so these baselines "
                       "are not readable and must not be reasoned from")
    return out


# ------------------------------------------------------------------- the suite

def suitability_report(name: str, graphs, masks, model=None, target: int = 0,
                       task: str = "graph-classification",
                       max_atoms: int | None = None,
                       model_use_limit: int | None = None,
                       seed: int = 0) -> KeyReport:
    """Run every applicable check and return the measurements.

    ``model`` is optional. Without it, checks 1, 2 and 4 still run and the
    report records that check 3 was not attempted -- which is different from
    check 3 having passed, and is recorded as such.
    """
    rep = KeyReport(name=name)
    rep.readable = check_readable(graphs, masks)
    rep.resolution = check_resolution(graphs, masks, max_atoms=max_atoms)
    rep.structural = check_structural_baselines(graphs, masks, seed=seed)
    if model is None:
        rep.model_use = {
            "attempted": False,
            "note": "no model supplied; whether the model's target depends on "
                    "the labelled atoms is UNKNOWN, not established",
        }
    else:
        rep.model_use = dict(check_model_use(
            model, graphs, masks, target=target, task=task,
            limit=model_use_limit), attempted=True)
    if rep.readable.get("usable", 0) == 0:
        rep.notes.append(
            "no graph carries a usable mask: nothing downstream of this key "
            "can be scored, and a null from it is a failed suitability check "
            "rather than a result about attributions")
    return rep
