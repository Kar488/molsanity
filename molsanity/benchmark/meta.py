"""Pooling across arms when the arms may not share an effect.

The manuscript pooled 47 cells with a fixed-effect Spearman correlation and
read the result as though it described arms in general. Two things make that
the wrong model.

The cells are not independent. Nine or so share each arm's molecules, ground
truth and checkpoints, so the i.i.d. p-value is anticonservative; it is a
lower bound on the true one, not an estimate of it.

And the question the paper actually asks is not "what is the average
coefficient here" but "what should I expect on a dataset I have not audited".
A fixed-effect pool cannot answer that even in principle: it estimates one
common effect and reports how precisely it is known. If arms genuinely differ,
the quantity a reader needs is the spread of effects, not the precision of
their mean.

This module provides the three pieces that answer it honestly:

* a random-effects pool (DerSimonian-Laird) on Fisher-transformed per-arm
  coefficients, which separates between-arm variance from within-arm noise;
* the **prediction interval** for a new arm, which is what "does this
  transfer" means, and which is wide here;
* Cochran's Q with its power, because a non-significant Q at five arms is
  uninformative rather than evidence of homogeneity -- the manuscript reported
  Q = 8.53, p = 0.074 and correctly declined to claim heterogeneity, but a
  reader cannot tell from that whether the test could have detected any.

Plus a cluster bootstrap over arms, so the pooled p-value can be quoted
without pretending the cells are independent.
"""
from __future__ import annotations

import math
import random
import statistics as st
from typing import Iterable, NamedTuple, Sequence

Z_975 = 1.959963984540054


def fisher_z(r: float) -> float:
    r = max(-0.999999, min(0.999999, r))
    return 0.5 * math.log((1 + r) / (1 - r))


def inv_fisher_z(z: float) -> float:
    return math.tanh(z)


class RandomEffects(NamedTuple):
    """A random-effects pool and, more importantly, its prediction interval."""

    k: int                      # arms
    tau2: float                 # between-arm variance, Fisher-z scale
    pooled_rho: float
    ci: tuple[float, float]     # confidence interval for the mean effect
    prediction: tuple[float, float]   # interval for a NEW arm
    q: float
    q_df: int
    q_p: float
    i2: float

    @property
    def prediction_spans_zero(self) -> bool:
        lo, hi = self.prediction
        return lo <= 0.0 <= hi


def _chi2_sf(x: float, df: int) -> float:
    from scipy.stats import chi2
    return float(chi2.sf(x, df))


def random_effects(rhos: Sequence[float], ns: Sequence[int]) -> RandomEffects:
    """DerSimonian-Laird over per-arm correlations.

    ``ns`` are the cells per arm; the Fisher-z sampling variance is 1/(n-3).
    Arms with n <= 3 carry no information and are dropped by the caller.
    """
    z = [fisher_z(r) for r in rhos]
    v = [1.0 / (n - 3) for n in ns]
    w = [1.0 / vi for vi in v]
    sw = sum(w)
    zbar = sum(wi * zi for wi, zi in zip(w, z)) / sw
    q = sum(wi * (zi - zbar) ** 2 for wi, zi in zip(w, z))
    k = len(z)
    df = k - 1
    c = sw - sum(wi * wi for wi in w) / sw
    tau2 = max(0.0, (q - df) / c) if c > 0 else 0.0

    wr = [1.0 / (vi + tau2) for vi in v]
    swr = sum(wr)
    zmu = sum(wi * zi for wi, zi in zip(wr, z)) / swr
    se = math.sqrt(1.0 / swr)
    ci = (inv_fisher_z(zmu - Z_975 * se), inv_fisher_z(zmu + Z_975 * se))

    # Prediction interval for a new arm: the mean's uncertainty plus the
    # between-arm spread, on t with k-2 df (Higgins-Thompson-Spiegelhalter).
    if k >= 3:
        from scipy.stats import t as T
        crit = float(T.ppf(0.975, k - 2))
        half = crit * math.sqrt(tau2 + se * se)
        pred = (inv_fisher_z(zmu - half), inv_fisher_z(zmu + half))
    else:
        pred = (float("nan"), float("nan"))

    i2 = max(0.0, (q - df) / q) if q > 0 else 0.0
    return RandomEffects(k, tau2, inv_fisher_z(zmu), ci, pred, q, df,
                         _chi2_sf(q, df) if df > 0 else float("nan"), i2)


def q_power(k: int, n_per_arm: float, tau2: float, alpha: float = 0.05,
            n_sim: int = 4000, seed: int = 0) -> float:
    """Simulated power of Cochran's Q at this design and this heterogeneity.

    A non-significant Q is only evidence of homogeneity if the test could have
    found heterogeneity. At five arms of nine cells it mostly cannot, which is
    why the manuscript's p = 0.074 supports neither reading.
    """
    if k < 3 or n_per_arm <= 3:
        return float("nan")
    rng = random.Random(seed)
    v = 1.0 / (n_per_arm - 3)
    df = k - 1
    from scipy.stats import chi2
    crit = float(chi2.ppf(1 - alpha, df))
    hits = 0
    for _ in range(n_sim):
        z = [rng.gauss(0.0, math.sqrt(tau2 + v)) for _ in range(k)]
        w = [1.0 / v] * k
        zbar = sum(z) / k
        q = sum(wi * (zi - zbar) ** 2 for wi, zi in zip(w, z))
        hits += q > crit
    return hits / n_sim


def cluster_bootstrap_spearman(groups: dict, n_boot: int = 4000,
                               seed: int = 0) -> tuple[float, tuple, float]:
    """Spearman over pooled cells, resampling whole arms rather than cells.

    ``groups`` maps arm -> list of (x, y) pairs. Resampling arms respects the
    fact that cells within an arm share molecules, ground truth and
    checkpoints. Returns (point estimate, 95% interval, two-sided p for
    rho = 0 by interval inversion).
    """
    from scipy.stats import spearmanr

    names = sorted(groups)
    flat = [p for a in names for p in groups[a]]
    if len(flat) < 8:
        return float("nan"), (float("nan"), float("nan")), float("nan")
    point = float(spearmanr([p[0] for p in flat], [p[1] for p in flat]).statistic)

    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        pairs = []
        for _ in names:
            pairs.extend(groups[names[rng.randrange(len(names))]])
        if len(pairs) < 8:
            continue
        xs = [p[0] for p in pairs]
        ys = [p[1] for p in pairs]
        if len(set(xs)) < 3 or len(set(ys)) < 3:
            continue
        boots.append(float(spearmanr(xs, ys).statistic))
    if len(boots) < 100:
        return point, (float("nan"), float("nan")), float("nan")
    boots.sort()
    lo = boots[int(0.025 * len(boots))]
    hi = boots[min(len(boots) - 1, int(0.975 * len(boots)))]
    # Two-sided p by the proportion of resamples on the other side of zero.
    share = sum(1 for b in boots if (b <= 0) == (point > 0)) / len(boots)
    return point, (lo, hi), min(1.0, 2 * share)


def per_arm(paired: dict, split: str) -> tuple[list[str], list[float], list[int]]:
    """Per-arm Spearman and cell count, from the paired-cell mapping."""
    from scipy.stats import spearmanr

    arms = sorted({k[0] for k in paired})
    names, rhos, ns = [], [], []
    for a in arms:
        sub = [k for k in paired if k[0] == a]
        if len(sub) <= 3:
            continue
        r = spearmanr([paired[k][split][1] for k in sub],
                      [paired[k][split][0] for k in sub]).statistic
        if r != r:
            continue
        names.append(a)
        rhos.append(float(r))
        ns.append(len(sub))
    return names, rhos, ns


__all__ = ["fisher_z", "inv_fisher_z", "RandomEffects", "random_effects",
           "q_power", "cluster_bootstrap_spearman", "per_arm"]
