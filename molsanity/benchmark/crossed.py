"""The crossed design: can an attributor effect be told from a backbone effect?

The main sweep cannot answer this. It audits every attributor on one backbone
(GINE) and one attributor on every backbone (Integrated Gradients), so the two
factors are never varied together -- a cross, not a grid. Every attributor
comparison in the sweep is therefore made at a single backbone, and the paper's
own claim that reliability is a property of the (dataset, backbone, attributor,
split) cell is a claim about exactly the interaction the sweep holds fixed.

This module reads a smaller design that does vary both: the same dataset, the
same split, the same molecules and the same seeds, with every attributor run on
two backbones. The question it answers is narrow and specific -- does the
*ranking* of attributors by ground-truth localisation survive a change of
backbone? -- and the answer is the thing a practitioner needs, because an
attributor recommendation that does not transport is not a recommendation.

Nothing here pools across arms or across seeds: a rank correlation between two
backbones is computed within a seed, and the seeds are reported separately,
because two seeds cannot support an estimate of their own spread.
"""
from __future__ import annotations

import json
import math
import statistics as st
from functools import lru_cache
from pathlib import Path
from typing import Iterable, NamedTuple

CROSSED_ROOT = Path("results") / "artifacts" / "crossed"
#: Where replications of the design live: ``crossed`` (the first arm) and
#: ``crossed_<arm>`` for each replication. Discovered rather than listed, so a
#: new arm is reported by copying its artifacts in -- the alternative, a
#: hard-coded list, is how the first arm came to be quoted as though it were
#: the whole design.
CROSSED_ROOT_GLOB = "crossed*"


class Arm(NamedTuple):
    """One (backbone, attributor, seed) cell of the crossed design."""

    dataset: str
    backbone: str
    attributor: str
    split: str
    seed: int | None
    n_molecules: int
    metrics: dict


class Transport(NamedTuple):
    """How well an attributor ranking transports between two backbones."""

    metric: str
    seed: int | None
    backbone_a: str
    backbone_b: str
    rho: float
    p: float
    n_attributors: int
    best_a: str
    best_b: str
    values_a: dict
    values_b: dict

    @property
    def same_best(self) -> bool:
        return self.best_a == self.best_b

    @property
    def inverts(self) -> bool:
        """The ranking does not merely fail to transport -- it reverses."""
        return self.rho == self.rho and self.rho < 0


def load_arms(root: Path | str = CROSSED_ROOT,
              metrics: Iterable[str] = ("gt_auroc", "occ_spearman",
                                        "gt_auroc_signed", "gt_topk"),
              ) -> list[Arm]:
    """Per-cell means of the crossed run, one row per (cell, seed).

    Seeds are kept apart rather than averaged. Averaging them would hide the
    thing most worth seeing: whether the two seeds agree about which
    attributor is best, which on this design they largely do not.
    """
    from ..audit.paths import iter_record_files

    metrics = tuple(metrics)
    out: list[Arm] = []
    for rf in iter_record_files(Path(root)):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        try:
            recs = json.loads(rf.path.read_text())
        except Exception:  # noqa: BLE001 - a partial write must not kill a report
            continue
        recs = [r for r in recs if isinstance(r, dict)]
        vals = {}
        for field in metrics:
            got = [r[field] for r in recs
                   if isinstance(r.get(field), (int, float))
                   and math.isfinite(r[field])]
            vals[field] = st.mean(got) if got else None
            # Standard error beside the mean. Without it a ranking cannot be
            # told from a tie-break: on one arm here four attributors sit
            # within 0.004 of each other, inside a single standard error, and
            # "the same attributor is best on both backbones" is then a
            # statement about the fourth decimal.
            vals[f"{field}__sem"] = (
                st.stdev(got) / len(got) ** 0.5 if len(got) > 1 else None)
        out.append(Arm(*parts, rf.seed, len(recs), vals))
    return sorted(out, key=lambda a: (a.seed is not None, a.seed, a.backbone,
                                      a.attributor))


def discover_crossed_roots(parent: Path | str = Path("results") / "artifacts",
                           ) -> list[Path]:
    """Every crossed-design artifact directory that actually holds records."""
    from ..audit.paths import iter_record_files

    out = []
    for d in sorted(Path(parent).glob(CROSSED_ROOT_GLOB)):
        if d.is_dir() and any(True for _ in iter_record_files(d)):
            out.append(d)
    return out


def crossed_arms_by_dataset(parent: Path | str = Path("results") / "artifacts",
                            **kw) -> dict[str, list[Arm]]:
    """All replications of the crossed design, grouped by the arm they ran on.

    Keyed by dataset because that is what distinguishes one replication from
    another: same two backbones, same attributors, same seeds, different
    molecules. Grouping by directory instead would silently merge two arms
    that happened to be copied into one place, and a rank correlation across
    arms answers no question anybody asked.
    """
    groups: dict[str, list[Arm]] = {}
    for root in discover_crossed_roots(parent):
        for a in load_arms(root, **kw):
            groups.setdefault(a.dataset, []).append(a)
    return {k: groups[k] for k in sorted(groups)}


#: Largest comparison for which the permutation distribution is enumerated
#: outright. 8! = 40320 correlations is a fraction of a second; beyond that
#: the asymptotic p-value is used and the caller is told so.
# 10! = 3.6M permutations, enumerated in about half a minute and cached for
# the process. 11! would be forty times that and 12! four hundred, so the
# within-backbone coupling at n=12 has no exact p-value and is labelled as
# asymptotic wherever it is reported.
_EXACT_MAX_N = 10


@lru_cache(maxsize=None)
def _rho_distribution(n: int) -> tuple[tuple[float, int], ...]:
    r"""The exact null distribution of Spearman's rho for *n* paired ranks.

    Binned on the integer $\sum d_i^2$ rather than on rho, because the
    floating-point route mis-bins the ties: many permutations share a rho, a
    ``>=`` comparison on floats splits a tie group, and the resulting tail
    count was wrong by a factor of nearly two when this was first computed
    that way. Integer keys are exact by construction and, unlike the
    ``Fraction`` arithmetic this replaced, cheap enough to reach n=10 --
    Fractions in the inner loop made anything past n=8 unaffordable, which is
    why this function used to refuse n=10 and the coupling p-values at that
    size came from the t-approximation the tables disavow.
    """
    import itertools
    from collections import Counter

    base = range(n)
    denom = n * (n * n - 1)
    counts: Counter = Counter()
    for perm in itertools.permutations(base):
        counts[sum((a - b) ** 2 for a, b in zip(base, perm))] += 1
    # rho = 1 - 6*d2/denom, computed once per distinct d2 rather than once per
    # permutation, so the division cannot split a tie group.
    return tuple(sorted((1.0 - 6.0 * d2 / denom, c)
                        for d2, c in counts.items()))


def exact_spearman_p(rho: float, n: int) -> float | None:
    """Two-sided exact permutation p-value for Spearman's rho.

    ``None`` when *n* is too large to enumerate, so the caller can fall back
    rather than silently receive an approximation under an exact name.
    """
    if n < 2 or n > _EXACT_MAX_N:
        return None
    dist = _rho_distribution(n)
    total = sum(c for _, c in dist)
    tol = 1e-9
    tail = sum(c for v, c in dist if abs(v) >= abs(rho) - tol)
    return tail / total


def exact_spearman_critical(n: int, alpha: float = 0.05) -> float | None:
    """Smallest $|\\rho|$ that reaches *alpha* two-sided at this *n*.

    The honest summary of a small comparison's power. With six attributors
    nothing below $|\\rho| = 0.886$ can reach $p < 0.05$ however cleanly it
    separates, so a non-significant coefficient here is a statement about the
    design's resolution and not about the effect.
    """
    if n < 2 or n > _EXACT_MAX_N:
        return None
    dist = _rho_distribution(n)
    total = sum(c for _, c in dist)
    for v in sorted({abs(v) for v, _ in dist}):
        if sum(c for w, c in dist if abs(w) >= v - 1e-9) / total <= alpha:
            return v
    return None


def top_cluster(arms: Iterable[Arm], metric: str = "gt_auroc",
                ) -> dict:
    """Per (backbone, seed), how many attributors are tied at the top.

    An attributor counts as tied with the best when the two means are not
    separated by two standard errors of their difference. This exists because
    "the same attributor is best on both backbones" can be true and mean
    nothing: on the replication arm four attributors sit within 0.004 of each
    other on one backbone, so which of them comes first is noise -- and
    indeed it does not survive a change of seed.

    Measuring against the *best* cell's own standard error would not catch
    this. A cell saturated near 1.0 has a tiny standard error precisely
    because it is saturated, so the criterion tightens exactly where the
    ranking is least meaningful. The standard error of the difference does
    not have that defect.

    Returned as ``{(backbone, seed): (n_tied, n_attributors, spread, best)}``
    where ``spread`` is the range over the tied group.
    """
    out: dict = {}
    arms = [a for a in arms if a.metrics.get(metric) is not None]
    for key in sorted({(a.backbone, a.seed) for a in arms},
                      key=lambda k: (k[0], k[1] is None, k[1])):
        sub = [a for a in arms if (a.backbone, a.seed) == key]
        best = max(sub, key=lambda a: a.metrics[metric])
        top = best.metrics[metric]
        top_sem = best.metrics.get(f"{metric}__sem") or 0.0
        tied = []
        for a in sub:
            sem = a.metrics.get(f"{metric}__sem") or 0.0
            se_diff = (top_sem ** 2 + sem ** 2) ** 0.5
            if top - a.metrics[metric] <= 2 * se_diff:
                tied.append(a)
        vals = [a.metrics[metric] for a in tied]
        out[key] = (len(tied), len(sub), max(vals) - min(vals),
                    best.attributor)
    return out


def transport(arms: Iterable[Arm], metric: str = "gt_auroc",
              ) -> list[Transport]:
    """Per seed, the rank correlation between the two backbones' orderings.

    Only attributors present on *both* backbones at that seed are used, so a
    missing or failed cell narrows the comparison rather than biasing it.

    The p-value is EXACT where the comparison is small enough to enumerate.
    ``scipy.stats.spearmanr`` returns a t-approximation, which at the six
    attributors this design compares is not trustworthy: it put the two
    strongest coefficients here at $p=0.042$, while enumerating all $6!=720$
    rank permutations puts them at $0.058$. Reporting the approximation would
    have let the paper call two results significant that are not, in a section
    whose whole subject is claims outrunning their evidence.
    """
    from scipy.stats import spearmanr

    arms = [a for a in arms if a.metrics.get(metric) is not None]
    backbones = sorted({a.backbone for a in arms})
    if len(backbones) != 2:
        return []
    a_bb, b_bb = backbones
    out: list[Transport] = []
    for seed in sorted({a.seed for a in arms},
                       key=lambda s: (s is None, s)):
        at_a = {a.attributor: a.metrics[metric] for a in arms
                if a.seed == seed and a.backbone == a_bb}
        at_b = {a.attributor: a.metrics[metric] for a in arms
                if a.seed == seed and a.backbone == b_bb}
        shared = sorted(set(at_a) & set(at_b))
        if len(shared) < 3:
            continue
        r = spearmanr([at_a[k] for k in shared], [at_b[k] for k in shared])
        p = exact_spearman_p(float(r.correlation), len(shared))
        if p is None:
            p = float(r.pvalue)
        out.append(Transport(
            metric, seed, a_bb, b_bb, float(r.correlation), p,
            len(shared),
            max(shared, key=lambda k: at_a[k]),
            max(shared, key=lambda k: at_b[k]),
            {k: at_a[k] for k in shared}, {k: at_b[k] for k in shared}))
    return out


def within_backbone_coupling(arms: Iterable[Arm], x: str = "occ_spearman",
                             y: str = "gt_auroc") -> dict:
    """Faithfulness--correctness correlation computed inside each backbone.

    Reported because a pooled correlation over a crossed design mixes the two
    factors back together: if the backbones differ in level on either axis, a
    pooled coefficient can be produced or destroyed by that offset alone.

    Returns ``{backbone: (rho, p, n, p_is_exact)}``. The p-value is the exact
    permutation one where ``n`` allows it and scipy's asymptotic one
    otherwise, with the flag saying which: the crossed tables disavow the
    t-approximation for their n=5 coefficients, so a coupling p-value from
    that same approximation cannot be reported beside them unlabelled.
    """
    from scipy.stats import spearmanr

    arms = [a for a in arms
            if a.metrics.get(x) is not None and a.metrics.get(y) is not None]
    out = {}
    for bb in sorted({a.backbone for a in arms}):
        sub = [a for a in arms if a.backbone == bb]
        if len(sub) < 4:
            continue
        r = spearmanr([a.metrics[x] for a in sub], [a.metrics[y] for a in sub])
        rho = float(r.correlation)
        exact = exact_spearman_p(rho, len(sub))
        out[bb] = (rho,
                   float(r.pvalue) if exact is None else exact,
                   len(sub),
                   exact is not None)
    return out


def prediction_consensus(root: Path | str = CROSSED_ROOT,
                         suspect: str = "GraphMask") -> dict:
    """Do all attributors in a cell explain the *same* model's predictions?

    They must: within one (dataset, backbone, split, seed) the checkpoint is
    identical, the molecules are identical, and the explained class defaults to
    the predicted one. An attributor whose recorded predictions differ from the
    rest was therefore not explaining the frozen checkpoint. That is exactly
    what a PyTorch Geometric explainer that leaves its ``explain`` flag set
    produces, and it is why this function exists: the manuscript needs the
    measured extent of the defect, not an assertion that it occurred.

    Returns ``{(dataset, backbone, split, seed): {"n_consensus": int,
    "suspect": "agree" | "disagree" | None}}``, where ``n_consensus`` is the
    number of distinct prediction vectors among the *other* attributors -- 1
    when they all agree, which is the expected case and the premise that makes
    the comparison meaningful at all.
    """
    from ..audit.paths import iter_record_files

    by_cell: dict[tuple, dict[str, tuple]] = {}
    for rf in iter_record_files(Path(root)):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        dataset, backbone, attributor, split = parts
        try:
            recs = json.loads(rf.path.read_text())
        except Exception:  # noqa: BLE001
            continue
        vec = tuple((r.get("graph_id"), r.get("pred")) for r in recs)
        if not vec or any(p is None for _g, p in vec):
            continue
        key = (dataset, backbone, split, rf.seed)
        by_cell.setdefault(key, {})[attributor] = vec

    out = {}
    for key, by_attr in sorted(by_cell.items(), key=lambda kv: str(kv[0])):
        others = {a: v for a, v in by_attr.items() if a != suspect}
        if not others:
            continue
        distinct = set(others.values())
        got = by_attr.get(suspect)
        out[key] = {
            "n_consensus": len(distinct),
            "n_other_attributors": len(others),
            "suspect": None if got is None
            else ("agree" if got in distinct else "disagree"),
        }
    return out


def suspect_disagreement(consensus: dict) -> tuple[int, int]:
    """``(n_disagreeing, n_comparable)`` over the cells where the test applies.

    A cell counts as comparable only when the other attributors agree among
    themselves (``n_consensus == 1``) and the suspect attributor ran there.
    Without the first condition a disagreement says nothing about the suspect.
    """
    comparable = [c for c in consensus.values()
                  if c["n_consensus"] == 1 and c["suspect"] is not None]
    return (sum(1 for c in comparable if c["suspect"] == "disagree"),
            len(comparable))


def predictive_quality(root: Path | str = CROSSED_ROOT) -> dict:
    """Test AUC per (backbone, seed), read from the crossed run's own matrix.

    Needed to answer the first objection to a non-transporting ranking: that
    one backbone simply fits the task worse and its attributions inherit the
    damage. Parsed from the run's committed ``RESULTS.md`` rather than quoted,
    so the figures in the manuscript and the figures in the artifact cannot
    drift apart.
    """
    path = Path(root) / "RESULTS.md"
    if not path.exists():
        return {}
    out: dict[tuple, float] = {}
    header: list[str] | None = None
    for line in path.read_text().splitlines():
        if not line.startswith("|"):
            continue
        parts = [c.strip() for c in line.strip("|").split("|")]
        if "backbone" in parts and "auc" in parts:
            header = parts
            continue
        if header is None or len(parts) != len(header) or set(parts[0]) <= {"-"}:
            continue
        row = dict(zip(header, parts))
        try:
            key = (row["backbone"], int(row["seed"]))
            out.setdefault(key, float(row["auc"]))
        except (KeyError, ValueError):
            continue
    return out


def format_transport(ts: Iterable[Transport]) -> str:
    lines = ["| metric | seed | rho | p | n | best on A | best on B | same |",
             "| --- | ---: | ---: | ---: | ---: | --- | --- | --- |"]
    for t in ts:
        lines.append(
            f"| {t.metric} | {t.seed} | {t.rho:+.3f} | {t.p:.4f} | "
            f"{t.n_attributors} | {t.best_a} | {t.best_b} | "
            f"{'yes' if t.same_best else 'no'} |")
    return "\n".join(lines)


__all__ = ["CROSSED_ROOT", "CROSSED_ROOT_GLOB", "Arm", "Transport",
           "load_arms", "transport", "discover_crossed_roots",
           "crossed_arms_by_dataset",
           "predictive_quality", "prediction_consensus",
           "suspect_disagreement",
           "within_backbone_coupling", "format_transport"]
