"""Pooled claims must answer the question a reader is asking.

The manuscript pooled 47 cells with a fixed-effect Spearman and read it as a
statement about arms in general. The cells are not independent -- roughly nine
share each arm's molecules, ground truth and checkpoints -- and a fixed-effect
pool cannot describe a new arm even in principle.

These tests pin the three quantities that can: the between-arm variance, the
prediction interval for an unaudited arm, and the power of the homogeneity
test whose non-significance the manuscript reported.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper" / "figs"))

from molsanity.benchmark.meta import (  # noqa: E402
    cluster_bootstrap_spearman, per_arm, q_power, random_effects)
from molsanity.benchmark.sensitivity import paired_cells  # noqa: E402


def _paired(metric):
    try:
        import msdata as D
    except Exception:  # noqa: BLE001
        pytest.skip("paper results not available")
    CLS, _ = D.load_results()
    p = paired_cells(CLS, metric, D.MOLECULAR_GT)
    if len(p) < 8:
        pytest.skip("too few paired cells")
    return p


def test_homogeneous_arms_give_no_between_arm_variance():
    """Sanity on the estimator before trusting it on the real data."""
    re = random_effects([0.40, 0.40, 0.40, 0.40, 0.40], [10] * 5)
    assert re.tau2 == pytest.approx(0.0, abs=1e-9)
    assert re.i2 == pytest.approx(0.0, abs=1e-9)
    assert re.pooled_rho == pytest.approx(0.40, abs=1e-6)


def test_the_homogeneity_test_is_underpowered_at_this_design():
    """p = 0.074 was reported as if it bore on homogeneity. It cannot.

    With five arms of roughly nine cells, Cochran's Q detects the heterogeneity
    actually present well under half the time, so a non-significant result is
    uninformative rather than reassuring.
    """
    paired = _paired("occ_spearman")
    names, rhos, ns = per_arm(paired, "scaffold")
    re = random_effects(rhos, ns)
    power = q_power(re.k, sum(ns) / len(ns), re.tau2)
    assert power < 0.5, (
        f"Q power is now {power:.2f}; above 0.8 a non-significant Q would "
        "genuinely support homogeneity and the caveat could be dropped")


def test_a_new_arm_cannot_be_predicted_from_these_five():
    """The formal version of "index the claim to the cell".

    The prediction interval is what "will this transfer" means. Here it spans
    almost the whole range of the statistic, under every metric and split.
    """
    for metric in ("occ_spearman", "fidelity_plus"):
        paired = _paired(metric)
        for split in ("random", "scaffold"):
            names, rhos, ns = per_arm(paired, split)
            if len(rhos) < 3:
                continue
            re = random_effects(rhos, ns)
            assert re.prediction_spans_zero, (
                f"{metric}/{split}: the prediction interval no longer spans "
                "zero, so a directional claim about a new arm may now be "
                "supportable -- make it deliberately")


def test_the_fidelity_plus_result_survives_clustering_on_arms():
    """It is not an artifact of treating cells within an arm as independent.

    Resampling whole arms respects the shared molecules, ground truth and
    checkpoints. The result holds, which is why the blanket null has to go
    even though the random-effects mean still spans zero.
    """
    paired = _paired("fidelity_plus")
    names, _r, _n = per_arm(paired, "scaffold")
    groups = {a: [(paired[k]["scaffold"][1], paired[k]["scaffold"][0])
                  for k in paired if k[0] == a] for a in names}
    point, ci, p = cluster_bootstrap_spearman(groups)
    assert point > 0.2, f"point estimate fell to {point:+.3f}"
    assert p < 0.05, (
        f"cluster-robust p is now {p:.3f}; the Fidelity+ finding would no "
        "longer survive non-independence and the correction needs revisiting")
