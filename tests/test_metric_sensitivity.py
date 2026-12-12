"""A claim about "faithfulness" must hold for the metrics it quantifies over.

The manuscript pooled one quantity -- MolSanity's own occlusion faithfulness
under the zero-baseline operator -- found nothing, and wrote that no
faithfulness metric in the experiment carries reliable information about which
attributor is correct, and that no pooled figure survives leave-one-arm-out.

Both sentences are refuted by the same records, pooled the same way. Nothing
checked, because the pooling code only ever saw one metric.

These tests fail if a universal claim is reintroduced while the grid
contradicts it, and they fail on the real committed artifacts so the guard
cannot drift away from the data it guards.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper" / "figs"))

from molsanity.benchmark.sensitivity import (  # noqa: E402
    METRICS, SPLITS, contradicts_universal_null, grid)

AUDIT = ROOT / "results" / "artifacts" / "audit"


def _grid():
    if not AUDIT.is_dir():
        pytest.skip("results/artifacts/audit not in this checkout")
    import msdata as D
    CLS, _ = D.load_results()
    g = grid(CLS, D.MOLECULAR_GT, root=AUDIT)
    if not g:
        pytest.skip("no pooled cells available")
    return g


def test_the_grid_covers_every_metric_and_both_splits():
    """A corner of the grid was reported as though it were the grid."""
    g = _grid()
    covered = {(e.metric, e.split) for e in g}
    missing = {(m, s) for m in METRICS for s in SPLITS} - covered
    assert not missing, f"metric/split combinations never pooled: {sorted(missing)}"


def test_at_least_one_metric_does_track_correctness():
    """The refutation itself, pinned to the data.

    If a future run makes every entry non-significant then the manuscript's
    universal null becomes defensible and this test should be revisited
    deliberately -- not left passing by accident.
    """
    g = _grid()
    survivors = contradicts_universal_null(g)
    assert survivors, (
        "no entry survives, which would make the universal null defensible; "
        "if that is now true, the manuscript's claim must be re-examined "
        "rather than this test deleted")
    names = {(e.metric, e.split) for e in survivors}
    assert ("fidelity_plus", "scaffold") in names, (
        "Fidelity+ under scaffold shift was the entry that refuted the "
        "published claim; losing it silently would hide the correction")


def test_the_two_occlusion_operators_are_not_interchangeable():
    """LIMITATIONS.md promised this comparison; the manuscript never ran it.

    The zero-baseline and training-mean operators are both defensible choices
    of "what does removing this atom mean". If they agreed, the choice would
    not matter. They do not agree, so every occlusion result is conditional on
    an operator the manuscript never names in its claims.
    """
    g = _grid()
    by = {(e.metric, e.split): e for e in g}
    for split in SPLITS:
        a = by.get(("occ_spearman", split))
        b = by.get(("occ_spearman_imputed", split))
        if a is None or b is None:
            pytest.skip("one operator missing from this run")
        if a.rho * b.rho < 0:
            return  # they disagree in sign somewhere: the point is made
    pytest.fail(
        "the operators agree in sign on both splits; if that is now true the "
        "operator-sensitivity caveat can be weakened, but check the "
        "magnitudes before doing so")


def test_a_published_universal_claim_has_a_counterexample_recorded():
    """Guards the prose, not just the numbers.

    body.tex asserted that *no* faithfulness metric carries reliable
    information. Any sentence of that shape needs the grid behind it, so this
    records which entries would falsify it.
    """
    g = _grid()
    sig = [e for e in g if e.significant]
    assert sig, "expected at least one significant entry in the grid"
    for e in sig:
        assert e.n_cells >= 8, f"{e.metric}/{e.split} pooled only {e.n_cells} cells"


def _records():
    if not AUDIT.is_dir():
        pytest.skip("results/artifacts/audit not in this checkout")
    from molsanity.audit.abstention import load_all_records
    return load_all_records(AUDIT)


def test_the_regime_contrast_is_reported_against_the_right_unit():
    """The abstract quoted a pooled gap as though it were a within-cell effect.

    "Localisation degrades on confidently-wrong predictions (0.769 to 0.681)
    while their measured faithfulness improves" is a difference of means over
    every molecule in the matrix. Cells differ in calibration and in how many
    confident errors they produce at all, so the gap can be composition. It
    mostly is: computed inside cells that have enough molecules on both sides,
    the median difference is a tenth of the pooled one and does not reach
    significance.
    """
    from molsanity.benchmark.sensitivity import regime_contrast

    c = regime_contrast(_records(), "gt_auroc")
    assert c.n_cells >= 20, f"only {c.n_cells} cells testable; check the filter"
    assert abs(c.median_delta) < abs(c.pooled_delta) / 3, (
        "the within-cell effect is now comparable to the pooled gap, so the "
        "pooled framing may be defensible again -- re-examine the claim "
        "rather than deleting this test")
    assert not c.survives, (
        "the paired test now reaches significance; the abstract's regime "
        "sentence could be restored, deliberately")


def test_no_regime_claim_rests_on_an_unpaired_comparison():
    """Both halves of the sentence, not just the one that looked worse."""
    from molsanity.benchmark.sensitivity import regime_contrast

    recs = _records()
    for metric in ("gt_auroc", "occ_spearman"):
        c = regime_contrast(recs, metric)
        assert c.share_between_cell > 0.5, (
            f"{metric}: only {100 * c.share_between_cell:.0f}% of the pooled "
            "gap is composition; the within-cell effect has grown")
