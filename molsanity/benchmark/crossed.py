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
import re
import statistics as st
from functools import lru_cache
from pathlib import Path
from typing import Iterable, NamedTuple, Sequence

#: The repository's ``results/`` directory, resolved from this file rather
#: than from the working directory.
#:
#: These defaults used to be ``_RESULTS / ...``, which is only correct
#: while the process happens to be started from the repository root. The
#: documented build command is ``make -C paper``, which is not: run that way,
#: every reader below silently found nothing, ``revalidation()`` returned no
#: arms, and ``make_tables.py`` wrote a ``macros.tex`` with the whole GraphMask
#: revalidation family missing -- so the manuscript's own build produced
#: sentences with no numbers in them, and only the flattened-archive compile
#: caught it. A default path must not depend on where the process was
#: launched.
_RESULTS = Path(__file__).resolve().parents[2] / "results"

CROSSED_ROOT = _RESULTS / "artifacts" / "crossed"
#: Where replications of the design live: ``crossed`` (the first arm) and
#: ``crossed_<arm>`` for each replication. Discovered rather than listed, so a
#: new arm is reported by copying its artifacts in -- the alternative, a
#: hard-coded list, is how the first arm came to be quoted as though it were
#: the whole design.
CROSSED_ROOT_GLOB = "crossed*"
#: A root holding this file is a control, not a replication, and is skipped by
#: :func:`discover_crossed_roots`. Needed the moment the first reproduction arm
#: landed: it re-runs cells the published arm already has, on the same dataset,
#: so discovery grouped it under MUTAG alongside the originals and every
#: coefficient on that arm would have been computed over each cell twice. The
#: marker travels with the artifacts, so the exclusion cannot be lost by
#: renaming a directory or by copying it somewhere else.
CONTROL_MARKER = "REPRODUCTION_CONTROL"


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


def _record_files(root: Path | str, overlay: Path | str | None = None) -> list:
    """Record files under ``root``, with ``overlay``'s cells taking precedence.

    An overlay carries recomputed cells for a *subset* of (cell, seed): it lets
    an arm be read as if those cells had been computed under a later fix,
    without copying the unaffected cells or editing the committed arm. This
    exists for one concrete job -- reading the crossed arms with GraphMask's
    cells recomputed against the frozen predictor -- and the restriction that
    makes it safe is that an overlay may only *replace* a cell the arm already
    has. A cell the arm does not have is ignored rather than added, so an
    overlay cannot quietly enlarge a comparison.
    """
    from ..audit.paths import iter_record_files

    base = {(rf.cell_id, rf.seed): rf for rf in iter_record_files(Path(root))}
    if overlay is not None:
        for rf in iter_record_files(Path(overlay)):
            key = (rf.cell_id, rf.seed)
            if key in base:
                base[key] = rf
    return [base[k] for k in
            sorted(base, key=lambda k: (k[0], -1 if k[1] is None else k[1]))]


def load_arms(root: Path | str = CROSSED_ROOT,
              metrics: Iterable[str] = ("gt_auroc", "occ_spearman",
                                        "gt_auroc_signed", "gt_topk"),
              overlay: Path | str | None = None,
              ) -> list[Arm]:
    """Per-cell means of the crossed run, one row per (cell, seed).

    Seeds are kept apart rather than averaged. Averaging them would hide the
    thing most worth seeing: whether the two seeds agree about which
    attributor is best, which on this design they largely do not.

    ``overlay`` replaces individual cells with recomputed ones; see
    :func:`_record_files`.
    """
    metrics = tuple(metrics)
    out: list[Arm] = []
    for rf in _record_files(root, overlay):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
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


def discover_crossed_roots(parent: Path | str = _RESULTS / "artifacts",
                           ) -> list[Path]:
    """Every crossed-design artifact directory that actually holds records.

    Roots marked with :data:`CONTROL_MARKER` are left out: they hold re-runs of
    cells a published arm already has, so including them would count those
    cells twice.
    """
    from ..audit.paths import iter_record_files

    out = []
    for d in sorted(Path(parent).glob(CROSSED_ROOT_GLOB)):
        if not d.is_dir() or (d / CONTROL_MARKER).exists():
            continue
        if any(True for _ in iter_record_files(d)):
            out.append(d)
    return out


def control_roots(parent: Path | str = _RESULTS / "artifacts",
                  pattern: str = CROSSED_ROOT_GLOB) -> list[Path]:
    """The roots :func:`discover_crossed_roots` skips, so they can be audited.

    An exclusion nobody can enumerate is indistinguishable from a bug, and a
    control that no test reads is indistinguishable from dead weight.
    """
    return [d for d in sorted(Path(parent).glob(pattern))
            if d.is_dir() and (d / CONTROL_MARKER).exists()]


def crossed_arms_by_dataset(parent: Path | str = _RESULTS / "artifacts",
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

#: Resamples for the Monte Carlo permutation test used above
#: ``_EXACT_MAX_N``. The alternative there used to be scipy's asymptotic
#: p-value, which this work disavows elsewhere for being anticonservative at
#: small n -- so quoting it for the couplings while refusing it for the
#: transport coefficients was an inconsistency the paper had to label rather
#: than resolve. A permutation test makes no distributional assumption; the
#: only thing lost against enumeration is resolution, and that is quantified
#: and reported as a Monte Carlo standard error rather than hidden.
#: At 200,000 resamples the standard error near p = 0.05 is about 0.0005.
_MC_RESAMPLES = 200_000
#: Fixed so the p-values are reproducible: a seed that changed between runs
#: would move a reported number with no change in the data.
_MC_SEED = 20261217


def permutation_spearman_p_from_values(
        xs: Sequence[float], ys: Sequence[float],
        n_resamples: int = _MC_RESAMPLES,
        seed: int = _MC_SEED) -> tuple[float, float] | None:
    """Monte Carlo two-sided permutation p-value for Spearman's rho.

    Returns ``(p, mc_standard_error)``, or ``None`` if a ranking is constant.
    Use where :func:`exact_spearman_p_from_values` returns ``None`` because
    *n* is past the enumerable range.

    The estimator is ``(1 + #{|rho*| >= |rho|}) / (1 + B)``. The added one is
    not a rounding convenience: without it the test can return exactly zero,
    which is a probability no permutation test is entitled to report, and the
    plus-one form is the one that keeps the test valid at its nominal level.

    Ties are handled by construction -- the null is built by permuting the
    observed ranks, so whatever ties they carry are carried into every
    resample, exactly as :func:`_tied_rho_distribution` does by enumeration.
    """
    import numpy as np

    n = len(xs)
    if n != len(ys) or n < 2:
        return None
    rx = np.asarray(average_ranks(xs), dtype=float)
    ry = np.asarray(average_ranks(ys), dtype=float)
    if len(set(rx.tolist())) < 2 or len(set(ry.tolist())) < 2:
        return None

    def _std(v):
        return (v - v.mean()) / v.std()

    zx, zy = _std(rx), _std(ry)
    rho = float(zx @ zy / n)
    rng = np.random.default_rng(seed)
    # Chunked so the permutation matrix never has to fit in memory whole.
    hits = 0
    done = 0
    target = abs(rho) - 1e-12
    while done < n_resamples:
        b = min(50_000, n_resamples - done)
        perms = rng.random((b, n)).argsort(axis=1)
        rhos = (zy[perms] @ zx) / n
        hits += int(np.count_nonzero(np.abs(rhos) >= target))
        done += b
    return (1.0 + hits) / (1.0 + n_resamples), \
        float(np.sqrt(max(hits, 1) / (n_resamples ** 2)))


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


def average_ranks(vals: Sequence[float]) -> tuple[float, ...]:
    """1-based ranks, ties sharing the mean of the ranks they span.

    The same convention ``scipy.stats.spearmanr`` uses, so the observed rho
    this module reports and the null distribution it is compared against are
    built from one definition of a rank.
    """
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    out = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            out[order[k]] = r
        i = j + 1
    return tuple(out)


def has_ties(ranks: Sequence[float]) -> bool:
    """Whether a rank vector contains a tie, i.e. an average rank repeated."""
    return len(set(ranks)) != len(ranks)


#: Retained because the report generator imported the private name before this
#: was part of the public surface.
_has_ties = has_ties


@lru_cache(maxsize=None)
def _tied_rho_distribution(rx: tuple[float, ...], ry: tuple[float, ...],
                           ) -> tuple[tuple[float, int], ...]:
    r"""The exact null for rho when one or both rankings contain a tie.

    :func:`_rho_distribution` is the null for two *tie-free* rankings, and it
    is the wrong null as soon as a tie appears: tied average ranks change both
    the reachable range of rho and the spacing of the values inside it, so the
    tie-free tail count is simply the wrong count. It is NOT reliably wrong in
    the safe direction -- at n=5 either sign of error occurs, depending where
    the observed coefficient falls on the thinned grid, which is why nothing
    here assumes a direction. The comparison this matters for is real -- on one
    replication cell two attributors sit at an identical cell-mean
    ``gt_auroc`` -- and the captions advertise these as exact, so the null has
    to follow the data rather than an idealised permutation.

    Both rank vectors are fixed here and the null permutes the pairing, which
    is what the exchangeability assumption actually licenses. Because the two
    multisets are constant across permutations, so are their means and
    standard deviations, and rho is an affine function of the cross product
    $\sum r^x_i r^y_{\pi(i)}$ alone -- so only that sum is accumulated, and
    rho is formed once per distinct value. All $n!$ index permutations are
    enumerated with weight one, which is correct in the presence of ties: a
    repeated value is reachable by several permutations and should carry the
    multiplicity those permutations give it.
    """
    import itertools
    from collections import Counter

    n = len(ry)
    counts: Counter = Counter()
    for perm in itertools.permutations(range(n)):
        counts[round(sum(a * ry[i] for a, i in zip(rx, perm)), 9)] += 1
    mx = sum(rx) / n
    my = sum(ry) / n
    sx = (sum((v - mx) ** 2 for v in rx) / n) ** 0.5
    sy = (sum((v - my) ** 2 for v in ry) / n) ** 0.5
    if sx == 0 or sy == 0:          # a constant ranking has no correlation
        return ()
    return tuple(sorted(((s / n - mx * my) / (sx * sy), c)
                        for s, c in counts.items()))


def exact_spearman_p_from_values(xs: Sequence[float], ys: Sequence[float],
                                 ) -> tuple[float, bool] | None:
    """Observed rho and its exact two-sided p-value, computed from the data.

    Returns ``(p, had_ties)``, or ``None`` when *n* is outside the enumerable
    range or a ranking is constant. Tie-free input takes the cached
    :func:`_rho_distribution` route and is identical to
    :func:`exact_spearman_p`; tied input takes the data-specific null.
    """
    n = len(xs)
    if n != len(ys) or n < 2 or n > _EXACT_MAX_N:
        return None
    rx, ry = average_ranks(xs), average_ranks(ys)
    if len(set(rx)) < 2 or len(set(ry)) < 2:
        return None
    from scipy.stats import spearmanr
    rho = float(spearmanr(list(xs), list(ys)).correlation)
    if not (_has_ties(rx) or _has_ties(ry)):
        p = exact_spearman_p(rho, n)
        return None if p is None else (p, False)
    dist = _tied_rho_distribution(rx, ry)
    if not dist:
        return None
    total = sum(c for _, c in dist)
    tail = sum(c for v, c in dist if abs(v) >= abs(rho) - 1e-9)
    return tail / total, True


def exact_spearman_p(rho: float, n: int) -> float | None:
    """Two-sided exact permutation p-value for Spearman's rho.

    Assumes two tie-free rankings; :func:`exact_spearman_p_from_values` is the
    entry point that checks. ``None`` when *n* is too large to enumerate, so
    the caller can fall back rather than silently receive an approximation
    under an exact name.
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

    This is the threshold for two TIE-FREE rankings, which is the right
    statement about the design and the wrong one about any particular
    comparison that contains a tie. It is NOT reliably optimistic there, which
    is how an earlier version of this docstring had it: tied average ranks
    shrink the reachable range of rho, and the threshold computed from the
    tied ranks themselves comes out *lower* in both cases this design contains
    -- 0.9747 against 1.000 on the tied transport comparison at n=5 and 0.6444
    against 0.6485 on the tied coupling at n=10. At n=5 the consequence is
    sharper than "optimistic": the tie-free threshold is a perfect
    coefficient, which those ranks cannot attain at all, so quoting it says
    the comparison can never be significant when in fact its own extreme
    reaches p=0.033. Use :func:`exact_spearman_critical_from_values` for a
    comparison whose ranks are in hand; :func:`tie_audit` and
    :func:`coupling_tie_audit` report which ones are tied.
    """
    if n < 2 or n > _EXACT_MAX_N:
        return None
    dist = _rho_distribution(n)
    total = sum(c for _, c in dist)
    for v in sorted({abs(v) for v, _ in dist}):
        if sum(c for w, c in dist if abs(w) >= v - 1e-9) / total <= alpha:
            return v
    return None


def exact_spearman_critical_from_values(xs: Sequence[float],
                                        ys: Sequence[float],
                                        alpha: float = 0.05,
                                        ) -> tuple[float, float, bool] | None:
    r"""The resolution limit of *this* comparison, tie pattern and all.

    Returns ``(critical, reachable, had_ties)``: the smallest $|\rho|$ that
    reaches *alpha* under the null the observed rank vectors actually
    generate, and the largest $|\rho|$ those vectors can produce at all.
    ``None`` outside the enumerable range or on a constant ranking.

    :func:`exact_spearman_critical` answers the same question for two
    *tie-free* rankings. Quoting it next to a tied comparison states a
    threshold the comparison is not being measured against, and the nature of
    the error is not what it looks like: on both tied comparisons in this
    design the tie-aware threshold is *lower* than the tie-free one, so the
    tie-free figure is the stricter number, not the laxer one. At $n=5$ it is
    stricter than the ranks can reach at all -- a perfect coefficient, which a
    tied vector cannot attain -- so the tie-free reading says the comparison
    can never be significant while its own extreme reaches $p=0.033$.
    ``reachable`` is reported alongside for exactly that: a threshold above it
    is unreachable rather than merely demanding, which is a different thing to
    tell a reader. Nothing here assumes a direction; both numbers are
    returned.
    """
    n = len(xs)
    if n != len(ys) or n < 2 or n > _EXACT_MAX_N:
        return None
    rx, ry = average_ranks(xs), average_ranks(ys)
    if len(set(rx)) < 2 or len(set(ry)) < 2:
        return None
    tied = has_ties(rx) or has_ties(ry)
    dist = _tied_rho_distribution(rx, ry) if tied else _rho_distribution(n)
    if not dist:
        return None
    total = sum(c for _, c in dist)
    reachable = max(abs(v) for v, _ in dist)
    for v in sorted({abs(v) for v, _ in dist}):
        if sum(c for w, c in dist if abs(w) >= v - 1e-9) / total <= alpha:
            return v, reachable, tied
    return None


def tie_audit(arms: Iterable[Arm], metric: str = "gt_auroc",
              drop: str | None = None) -> dict:
    """Which transport comparisons contain a tie, and what the tie costs.

    Scope: the *transport* comparisons only, one per (dataset, seed). The
    within-backbone couplings are audited by :func:`coupling_tie_audit`; they
    were left out of the first version of this and one of them is tied.

    A caption that advertises an exact permutation test has to be able to say
    whether the null it used was the right one. Reported per comparison as
    ``{"n": int, "n_tied": int, "worst": (dataset, seed, p_tie_free,
    p_tie_aware) | None}`` where ``worst`` is the tied comparison whose
    p-value moves furthest once the tie is respected.

    Measured rather than assumed, and reported in both readings because the
    correction has no guaranteed direction: the tie that prompted this is a
    genuine one -- two attributors at an identical cell-mean score on one
    replication cell -- and the move it produces is small, but a reader cannot
    know that from a caption that does not mention it.
    """
    arms = [a for a in arms if drop is None or a.attributor != drop]
    n = n_tied = 0
    worst: tuple | None = None
    for root_ds in sorted({a.dataset for a in arms}):
        sub = [a for a in arms if a.dataset == root_ds]
        for t in transport(sub, metric):
            n += 1
            ks = sorted(t.values_a)
            rx = average_ranks([t.values_a[k] for k in ks])
            ry = average_ranks([t.values_b[k] for k in ks])
            if not (_has_ties(rx) or _has_ties(ry)):
                continue
            n_tied += 1
            free = exact_spearman_p(t.rho, t.n_attributors)
            if free is None:
                continue
            move = abs(t.p - free)
            if worst is None or move > abs(worst[2] - worst[3]):
                worst = (root_ds, t.seed, free, t.p)
    return {"n": n, "n_tied": n_tied, "worst": worst}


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
        xs = [at_a[k] for k in shared]
        ys = [at_b[k] for k in shared]
        r = spearmanr(xs, ys)
        got = exact_spearman_p_from_values(xs, ys)
        p = float(r.pvalue) if got is None else got[0]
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
    enumerated permutation one where ``n`` allows it, and a Monte Carlo
    permutation p-value otherwise; ``p_is_exact`` says which. Neither is the
    t-approximation, which this module disavows for its n=5 coefficients and
    therefore must not quote for a coupling reported beside them. That is
    what it used to do, labelled: the third seeds took every coupling to
    n=15, so *every* coupling in the paper was carrying an approximation the
    paper refuses elsewhere, and labelling it is not the same as not
    depending on it. :func:`coupling_p_detail` reports the resolution of the
    Monte Carlo ones so the cost of not enumerating is quantified.
    """
    from scipy.stats import spearmanr

    arms = [a for a in arms
            if a.metrics.get(x) is not None and a.metrics.get(y) is not None]
    out = {}
    for bb in sorted({a.backbone for a in arms}):
        sub = [a for a in arms if a.backbone == bb]
        if len(sub) < 4:
            continue
        xs = [a.metrics[x] for a in sub]
        ys = [a.metrics[y] for a in sub]
        rho = float(spearmanr(xs, ys).correlation)
        got = exact_spearman_p_from_values(xs, ys)
        if got is not None:
            out[bb] = (rho, got[0], len(sub), True)
            continue
        mc = permutation_spearman_p_from_values(xs, ys)
        if mc is None:                       # a constant ranking: no test
            continue
        out[bb] = (rho, mc[0], len(sub), False)
    return out


def coupling_p_detail(arms: Iterable[Arm], x: str = "occ_spearman",
                      y: str = "gt_auroc") -> dict:
    """How each coupling's p-value was obtained, and at what resolution.

    Returns ``{backbone: {"method": "enumerated"|"montecarlo", "n": int,
    "n_resamples": int|None, "mc_se": float|None}}``. Reported so the prose
    can state the precision of a Monte Carlo p rather than present it as if
    it were enumerated.
    """
    arms = [a for a in arms
            if a.metrics.get(x) is not None and a.metrics.get(y) is not None]
    out = {}
    for bb in sorted({a.backbone for a in arms}):
        sub = [a for a in arms if a.backbone == bb]
        if len(sub) < 4:
            continue
        xs = [a.metrics[x] for a in sub]
        ys = [a.metrics[y] for a in sub]
        if exact_spearman_p_from_values(xs, ys) is not None:
            out[bb] = {"method": "enumerated", "n": len(sub),
                       "n_resamples": None, "mc_se": None}
            continue
        mc = permutation_spearman_p_from_values(xs, ys)
        if mc is None:
            continue
        out[bb] = {"method": "montecarlo", "n": len(sub),
                   "n_resamples": _MC_RESAMPLES, "mc_se": mc[1]}
    return out


def coupling_tie_audit(arms: Iterable[Arm], x: str = "occ_spearman",
                       y: str = "gt_auroc", drop: str | None = None) -> dict:
    """The tie audit :func:`tie_audit` does not cover: the couplings.

    Returns ``{"n": int, "n_tied": int, "tied": [(backbone, n, critical,
    reachable), ...]}`` over the same (backbone) couplings
    :func:`within_backbone_coupling` reports, with the resolution limit
    computed from each tied comparison's own null rather than from the
    tie-free one. Couplings too large to enumerate contribute to ``n`` and
    can still be tied, so ``critical`` is ``None`` for those.

    This exists because the first tie audit iterated ``transport()`` alone,
    reported "1 of 7 comparisons is tied", and the footnote under a coupling
    table went on quoting the tie-free threshold beside a coupling that is
    itself tied -- by the same pair of attributors, on the same arm.
    """
    arms = [a for a in arms
            if (drop is None or a.attributor != drop)
            and a.metrics.get(x) is not None and a.metrics.get(y) is not None]
    n = n_tied = 0
    tied: list[tuple] = []
    for bb in sorted({a.backbone for a in arms}):
        sub = [a for a in arms if a.backbone == bb]
        if len(sub) < 4:
            continue
        n += 1
        xs = [a.metrics[x] for a in sub]
        ys = [a.metrics[y] for a in sub]
        if not (has_ties(average_ranks(xs)) or has_ties(average_ranks(ys))):
            continue
        n_tied += 1
        got = exact_spearman_critical_from_values(xs, ys)
        tied.append((bb, len(sub),
                     None if got is None else got[0],
                     None if got is None else got[1]))
    return {"n": n, "n_tied": n_tied, "tied": tied}


def prediction_consensus(root: Path | str = CROSSED_ROOT,
                         suspect: str = "GraphMask",
                         overlay: Path | str | None = None) -> dict:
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

    ``overlay`` replaces individual cells with recomputed ones; see
    :func:`_record_files`. Passing the recomputed cells is how the *fix* is
    checked by the same measurement that found the defect.
    """
    by_cell: dict[tuple, dict[str, tuple]] = {}
    for rf in _record_files(root, overlay):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        dataset, backbone, attributor, split = parts
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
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


#: Recomputed cells live beside the arms rather than inside them, under a name
#: the crossed-arm glob does not match, so a revalidation is never counted as
#: another arm of the design.
REVALIDATION_ROOT = _RESULTS / "artifacts" / "gm_revalidation"

#: Per-molecule fields that are functions of the attribution vector and the
#: fixed ground-truth mask alone -- no forward pass. If every one of these is
#: unchanged while a faithfulness field moves, the explanation was identical
#: and only its *measurement* was wrong, which is a sharper statement about an
#: instrumentation defect than "the numbers moved".
ATTRIBUTION_ONLY_FIELDS = ("atom_gini", "top20_mass", "sparsity",
                           "motif_top1_share", "gt_auroc", "gt_auprc",
                           "gt_topk", "n_atoms", "n_motifs")


def _same_value(a, b) -> bool:
    """Equality that treats two NaNs as the same unmeasured value.

    ``float('nan') != float('nan')``, so a molecule whose metric is undefined
    in BOTH readings counts as changed under plain ``!=``. On an arm where
    half the molecules carry no ground-truth mask that silently doubled the
    reported change count: 19 molecules whose attribution actually moved were
    reported as 39, and the manuscript withdrew a finding the data support on
    the strength of it.
    """
    if isinstance(a, float) and isinstance(b, float):
        if math.isnan(a) and math.isnan(b):
            return True
    return a == b


def _field_diff(before: list, after: list, fields: Iterable[str]) -> int | None:
    """Molecules where any of ``fields`` differs, or None if not comparable.

    Compared by ``graph_id`` in order: two runs over the same cell must visit
    the same molecules, and if they did not, no count is meaningful. A field
    absent from both readings counts as unchanged, so a schema that gained
    columns between the two runs does not read as every molecule moving.
    """
    if len(before) != len(after):
        return None
    if [r.get("graph_id") for r in before] != [r.get("graph_id") for r in after]:
        return None
    fields = tuple(fields)
    return sum(1 for x, y in zip(before, after)
               if any(not _same_value(x.get(f), y.get(f)) for f in fields))


def revalidation(reval_root: Path | str = REVALIDATION_ROOT,
                 parent: Path | str = _RESULTS / "artifacts",
                 suspect: str = "GraphMask",
                 metric: str = "gt_auroc",
                 rank_by: str = "occ_spearman") -> dict:
    """What recomputing the suspect's cells against the frozen predictor did.

    ``reval_root`` holds one subdirectory per revalidated arm, named after the
    arm it belongs to, laid out like the arm itself. Each arm is read twice --
    as committed, and with its recomputed cells overlaid -- and the two
    readings are compared by the measurements the manuscript rests on: whether
    the suspect's recorded predictions join the consensus, what its own
    ``rank_by`` and ``metric`` scores become, and whether the transport
    coefficients move.

    Returning both readings rather than only the corrected one is the point.
    The defect and its repair are each a measured quantity here, and a repair
    reported without the thing it repaired is an assertion.
    """
    reval_root = Path(reval_root)
    out: dict = {"arms": {}, "before": [0, 0], "after": [0, 0],
                 "before_recomputed": [0, 0], "after_recomputed": [0, 0]}
    if not reval_root.is_dir():
        return out
    for sub in sorted(p for p in reval_root.iterdir() if p.is_dir()):
        arm = Path(parent) / sub.name
        if not arm.is_dir():
            continue
        before = load_arms(arm)
        after = load_arms(arm, overlay=sub)
        c_before = prediction_consensus(arm, suspect)
        c_after = prediction_consensus(arm, suspect, overlay=sub)
        d_b, n_b = suspect_disagreement(c_before)
        d_a, n_a = suspect_disagreement(c_after)
        out["before"][0] += d_b
        out["before"][1] += n_b
        out["after"][0] += d_a
        out["after"][1] += n_a

        # Per-molecule differences, read from the two records files directly.
        # The cell means say the numbers moved; these say *what* moved.
        diffs: dict = {}
        datasets: set[str] = set()
        for rf_new in _record_files(sub):
            parts = rf_new.cell_id.split("__")
            if len(parts) != 4 or parts[2] != suspect:
                continue
            datasets.add(parts[0])
            rf_old = next((r for r in _record_files(arm)
                           if (r.cell_id, r.seed) == (rf_new.cell_id,
                                                      rf_new.seed)), None)
            if rf_old is None:
                continue
            try:
                old = json.loads(rf_old.path.read_text(encoding="utf-8"))
                new = json.loads(rf_new.path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            diffs[(parts[1], rf_new.seed)] = {
                "n_molecules": len(new),
                "attribution_changed": _field_diff(old, new,
                                                   ATTRIBUTION_ONLY_FIELDS),
                "pred_changed": _field_diff(old, new, ("pred",)),
                "faithfulness_changed": _field_diff(old, new,
                                                    ("occ_spearman",)),
            }

        cells: dict = {}
        for a in before:
            if a.attributor != suspect:
                continue
            key = (a.backbone, a.seed)
            peers_b = [x for x in before
                       if x.backbone == a.backbone and x.seed == a.seed]
            peers_a = [x for x in after
                       if x.backbone == a.backbone and x.seed == a.seed]
            b_after = next((x for x in peers_a if x.attributor == suspect), None)
            cells[key] = {
                "before": {m: a.metrics.get(m) for m in (rank_by, metric)},
                "after": {m: (b_after.metrics.get(m) if b_after else None)
                          for m in (rank_by, metric)},
                "rank_before": _rank_of(peers_b, suspect, rank_by),
                "rank_after": _rank_of(peers_a, suspect, rank_by),
                "n_peers": len(peers_b),
                "diff": diffs.get(key, {}),
                # Whether an overlay replaced THIS cell. Every cell of the arm
                # is reported, because a reader comparing the two readings
                # needs the unchanged ones too -- but a cell with no overlay
                # has before == after trivially, and counting it as part of
                # the repair would overstate what was recomputed. It matters
                # as soon as an arm gains a seed that was run under the guard
                # from the start: such a cell needed no recomputation and is
                # not evidence that recomputation works.
                "recomputed": key in diffs,
            }
        # The same two counts restricted to the cells an overlay actually
        # replaced. The unrestricted ones run over every comparable cell of
        # the arm, which is right for "how far did the defect reach" and wrong
        # for the sentence that reads "over the N recomputed cells, GraphMask
        # disagreed in B before and A after". Today the two coincide, because
        # every disagreement happens to fall inside the recomputed set -- so
        # nothing on the page is wrong, and nothing would have told us when
        # that stopped being true. This is the same drift that silently took
        # the recomputed-cell count from 8 to 10.
        _rk = set(diffs)
        d_br, n_br = suspect_disagreement(
            {k: v for k, v in c_before.items() if (k[1], k[3]) in _rk})
        d_ar, n_ar = suspect_disagreement(
            {k: v for k, v in c_after.items() if (k[1], k[3]) in _rk})
        out["before_recomputed"][0] += d_br
        out["before_recomputed"][1] += n_br
        out["after_recomputed"][0] += d_ar
        out["after_recomputed"][1] += n_ar

        out["arms"][sub.name] = {
            "n_cells": sum(1 for _ in _record_files(sub)),
            "disagree_before_recomputed": (d_br, n_br),
            "disagree_after_recomputed": (d_ar, n_ar),
            "datasets": sorted(datasets),
            "disagree_before": (d_b, n_b),
            "disagree_after": (d_a, n_a),
            "cells": cells,
            "transport_before": transport(before, metric),
            "transport_after": transport(after, metric),
            "coupling_before": within_backbone_coupling(before, rank_by, metric),
            "coupling_after": within_backbone_coupling(after, rank_by, metric),
        }
    for k in ("before", "after", "before_recomputed", "after_recomputed"):
        out[k] = tuple(out[k])
    return out


@lru_cache(maxsize=4)
def revalidated_datasets(reval_root: Path | str = REVALIDATION_ROOT,
                         parent: Path | str = _RESULTS / "artifacts",
                         ) -> frozenset:
    """Datasets whose suspect cells have been recomputed under the guard.

    Captions need this and have only the dataset to go on, so the mapping from
    arm directory to dataset is read from the records rather than hard-coded
    beside a directory name that can be renamed.
    """
    return frozenset(
        d for a in revalidation(reval_root, parent)["arms"].values()
        for d in a.get("datasets", ()))


def schema_provenance(parent: Path | str = _RESULTS / "artifacts",
                      pattern: str = CROSSED_ROOT_GLOB) -> dict:
    """Which generation of the audit code wrote each seed of each arm.

    Records carry no schema version, so the generation is identified by the
    set of fields present -- which is enough, because the schema changed by
    adding and renaming fields. Returns ``{arm: {"seeds": {seed: n_fields},
    "uniform": bool, "added": [...], "removed": [...], "newest": [seeds],
    "oldest": [seeds]}}`` with ``added``/``removed`` the difference from the
    oldest generation present to the newest.

    This exists because a seed landed on the primary arm months after the
    others and the manuscript described it as "a third run of the identical
    configuration with nothing changed but the seed". The configuration claim
    is true to the line. The code claim was not: the later run wrote six
    ``dir_*`` fields the earlier ones do not have and renamed a seventh. The
    paper already treats exactly this confound as disqualifying for the
    revalidation arm, and had no way to notice it had the same problem on the
    arm whose conclusion turns on it. Measuring it here means a future seed
    cannot be landed without the discrepancy appearing in a generated number.
    """
    out: dict[str, dict] = {}
    for root in sorted(Path(parent).glob(pattern)):
        # Controls are re-runs of cells a published arm already has, so they
        # are not arms of the design and must not be counted among them. The
        # first one to land turned "2 of the 3 arms were written entirely
        # under one schema" into "3 of the 3", in a sentence that goes on to
        # say this one was not.
        if not root.is_dir() or (root / CONTROL_MARKER).exists():
            continue
        per_seed: dict = {}
        for path in sorted(Path(root).glob("*/seed-*/records.json")):
            try:
                recs = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not recs:
                continue
            try:
                seed = int(path.parent.name.split("-")[1])
            except (IndexError, ValueError):
                continue
            per_seed.setdefault(seed, set()).update(frozenset(recs[0].keys()))
        if not per_seed:
            continue
        sizes = {s: len(f) for s, f in sorted(per_seed.items())}
        oldest = min(sizes.values())
        newest = max(sizes.values())
        old_f: set = set.intersection(
            *[f for s, f in per_seed.items() if sizes[s] == oldest])
        new_f: set = set.intersection(
            *[f for s, f in per_seed.items() if sizes[s] == newest])
        out[Path(root).name] = {
            "seeds": sizes,
            "uniform": oldest == newest,
            "added": sorted(new_f - old_f),
            "removed": sorted(old_f - new_f),
            "oldest": sorted(s for s, n in sizes.items() if n == oldest),
            "newest": sorted(s for s, n in sizes.items() if n == newest),
        }
    return out


def reproduction_diff(committed: Path | str, recomputed: Path | str,
                      fields: Iterable[str] | None = None) -> dict:
    """Field-by-field diff of two runs of the same cells, molecule by molecule.

    ``committed`` and ``recomputed`` are two arm roots holding the same
    ``<cell>/seed-<n>/records.json`` layout. Returns ``{"n_cells", "n_records",
    "n_fields", "n_differing", "fields": {field: n_differing_records},
    "cells": {(cell, seed): n_differing_records}, "missing": [...]}`` over the
    fields both runs have in common, or over ``fields`` if given.

    This is the control for :func:`schema_provenance`. Knowing that a later
    seed was written by later code says nothing on its own about whether the
    code moved any reported number; recomputing a seed that already exists,
    under the same configuration and today's code, measures it. NaNs compare
    equal here, for the reason :func:`_same_value` gives.

    Raises ``FileNotFoundError`` if no cell under ``recomputed`` lines up with
    one under ``committed``. That case used to return every count at zero with
    an empty ``missing``, which reads exactly like a perfect reproduction --
    and the first real use of this function hit it, because a staged run keeps
    its records under ``artifacts/audit/`` while a committed arm root holds
    them directly. A function whose answer to "nothing to compare" and
    "everything matched" is the same string of zeros cannot be used to make a
    claim about reproducibility, so it refuses instead.
    """
    committed, recomputed = Path(committed), Path(recomputed)
    cells: dict = {}
    per_field: dict = {}
    missing: list = []
    n_records = 0
    common: set | None = None
    for path in sorted(recomputed.glob("*/seed-*/records.json")):
        rel = path.relative_to(recomputed)
        old_path = committed / rel
        if not old_path.exists():
            missing.append(str(rel))
            continue
        old = json.loads(old_path.read_text(encoding="utf-8"))
        new = json.loads(path.read_text(encoding="utf-8"))
        if not old or not new or len(old) != len(new):
            missing.append(f"{rel} (length {len(old)} vs {len(new)})")
            continue
        keys = set(old[0]) & set(new[0])
        if fields is not None:
            keys &= set(fields)
        common = keys if common is None else (common & keys)
        seed = int(path.parent.name.split("-")[1])
        n_cell = 0
        for f in sorted(keys):
            d = sum(1 for a, b in zip(old, new)
                    if not _same_value(a.get(f), b.get(f)))
            if d:
                per_field[f] = per_field.get(f, 0) + d
            n_cell += d
        cells[(path.parent.parent.name, seed)] = n_cell
        n_records += len(old)
    if not cells:
        raise FileNotFoundError(
            f"no cell under {recomputed} lines up with one under {committed}: "
            f"{len(list(recomputed.glob('*/seed-*/records.json')))} record "
            f"file(s) found under the recomputed root, "
            f"{len(missing)} of them with no committed counterpart. A staged "
            "run keeps its records under artifacts/audit/<cell>/seed-<n>/, "
            "so that is usually the root to pass, not artifacts/.")
    return {"n_cells": len(cells), "n_records": n_records,
            "n_fields": len(common or ()), "n_differing": sum(cells.values()),
            "fields": dict(sorted(per_field.items())), "cells": cells,
            "missing": missing}


def _rank_of(arms: Iterable[Arm], attributor: str, metric: str) -> int | None:
    """1-based rank of ``attributor`` by ``metric``, best first.

    Ties are not broken: a tied attributor takes the best rank its value can
    reach, so a rank reported here never flatters by a hair's breadth.
    """
    vals = [(a.attributor, a.metrics.get(metric)) for a in arms]
    vals = [(n, v) for n, v in vals if isinstance(v, (int, float))]
    mine = dict(vals).get(attributor)
    if mine is None:
        return None
    return 1 + sum(1 for _n, v in vals if v > mine)


def predictive_quality(root: Path | str = CROSSED_ROOT) -> dict:
    """Test AUC per (backbone, seed), read from the crossed run's own matrix.

    Needed to answer the first objection to a non-transporting ranking: that
    one backbone simply fits the task worse and its attributions inherit the
    damage. Parsed from the run's committed ``RESULTS.md`` rather than quoted,
    so the figures in the manuscript and the figures in the artifact cannot
    drift apart.

    ``RESULTS.md`` and ``RESULTS_seed<N>.md`` in the arm root are read, not
    just ``RESULTS.md``. A seed added to an arm later arrives as its own run
    with its own report, and reading only the original file left that seed
    with no test AUC at all -- silently, because an unemitted
    ``crossAuc...Stwo`` macro is just a macro the prose does not mention.

    The pattern is exact rather than ``RESULTS*.md``: under a glob any stray
    file in an arm directory -- a backup, a partial re-land, a
    ``RESULTS_OLD.md`` -- sorts into the sequence and can supply the AUC for a
    (backbone, seed) that the real report also carries, with no error. Two
    files that disagree about the same key now raise, because the arm's test
    AUC is the number the manuscript uses to answer "one backbone just fits
    worse", and a silently shadowed one is worse than none.
    """
    out: dict[tuple, float] = {}
    root = Path(root)
    paths = [p for p in sorted(root.glob("RESULTS*.md"))
             if p.name == "RESULTS.md"
             or re.fullmatch(r"RESULTS_seed\d+\.md", p.name)]
    for path in paths:
        header: list[str] | None = None
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.startswith("|"):
                continue
            parts = [c.strip() for c in line.strip("|").split("|")]
            if "backbone" in parts and "auc" in parts:
                header = parts
                continue
            if (header is None or len(parts) != len(header)
                    or set(parts[0]) <= {"-"}):
                continue
            row = dict(zip(header, parts))
            try:
                key = (row["backbone"], int(row["seed"]))
                val = float(row["auc"])
            except (KeyError, ValueError):
                continue
            if key in out and out[key] != val:
                raise ValueError(
                    f"{root}: two reports disagree on the test AUC for "
                    f"{key}: {out[key]} and {val} (from {path.name}). The "
                    f"arm's own reports have to agree before either is "
                    f"quoted; remove or rename the stale one.")
            out.setdefault(key, val)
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


__all__ = ["CROSSED_ROOT", "CROSSED_ROOT_GLOB", "CONTROL_MARKER",
           "REVALIDATION_ROOT",
           "ATTRIBUTION_ONLY_FIELDS", "Arm", "Transport",
           "load_arms", "transport", "discover_crossed_roots",
           "control_roots", "crossed_arms_by_dataset",
           "average_ranks", "has_ties",
           "exact_spearman_p", "exact_spearman_p_from_values",
           "exact_spearman_critical", "exact_spearman_critical_from_values",
           "tie_audit", "coupling_tie_audit", "top_cluster",
           "predictive_quality", "prediction_consensus",
           "suspect_disagreement",
           "revalidation", "revalidated_datasets",
           "schema_provenance", "reproduction_diff",
           "within_backbone_coupling", "format_transport"]
