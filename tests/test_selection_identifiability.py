"""The selection test presupposes the ground truth ranks one attributor best.

"A faithfulness-only ranking picks an attributor other than the
ground-truth-best one in 26 of 30 tests" counts argmax events. An argmax is
only a fact if the leader is separated from the field. Across three seeds it
usually is not: in most cells the leading attributor's worst seed falls below
the runner-up's best, so there is no ground-truth-best to miss and a
"mismatch" is a coin landing between tied methods.

These tests pin that, and pin the chance baseline the headline should be read
against.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper" / "figs"))

from molsanity.benchmark.selection import (  # noqa: E402
    Spread, chance_match_rate, identifiability, load_spreads)


def _gine_rows():
    sp = load_spreads(ROOT / "results" / "SEED_VARIANCE.md")
    gt = sp.get("GT AUROC", {})
    if not gt:
        pytest.skip("SEED_VARIANCE.md not in this checkout")
    try:
        import msdata as D
        arms = D.MOLECULAR_GT
    except Exception:  # noqa: BLE001
        arms = None
    rows = [r for r in identifiability(gt, arms) if r.backbone == "GINE"]
    if not rows:
        pytest.skip("no GINE ground-truth cells")
    return rows


def test_most_cells_do_not_identify_a_ground_truth_best_attributor():
    """The precondition of the headline, measured.

    If this ever passes a majority, the selection count becomes a statement
    about identified winners and the ceiling caveat can be weakened -- which
    should be a decision, not a silent change.
    """
    rows = _gine_rows()
    identified = [r for r in rows if r.identified]
    assert len(identified) < len(rows) / 2, (
        f"{len(identified)} of {len(rows)} cells now identify a best "
        "attributor; re-examine whether the ceiling exclusion still applies")


def test_a_cell_with_overlapping_leaders_is_flagged_not_scored():
    """Separation is decided by ranges, not by means."""
    spreads = {
        ("Toy", "GINE", "A", "random"): Spread(0.90, 0.05, 0.84, 0.96),
        ("Toy", "GINE", "B", "random"): Spread(0.88, 0.05, 0.82, 0.95),
        ("Sep", "GINE", "A", "random"): Spread(0.90, 0.01, 0.89, 0.91),
        ("Sep", "GINE", "B", "random"): Spread(0.50, 0.01, 0.49, 0.51),
    }
    by_arm = {r.arm: r for r in identifiability(spreads)}
    assert not by_arm["Toy"].identified, "overlapping ranges must not be scored"
    assert by_arm["Sep"].identified, "separated ranges must be scored"


def test_the_match_count_is_reported_against_its_chance_baseline():
    """4 matches in 30 tests against 4.3 expected by uniform choice.

    "No better than chance" and "actively misleading" are different claims and
    the manuscript's framing implied the second.
    """
    expected = chance_match_rate(7, 30)
    assert expected == pytest.approx(30 / 7)
    assert abs(4 - expected) < 1.0, (
        "the observed match count is no longer near chance; the stronger "
        "framing may be available, deliberately")


def test_the_seed_files_do_not_support_a_per_seed_selection_test():
    """min/max give three values per cell, not three seeds.

    Which seed produced which value is not recorded, so aligning them across
    attributors assumes an ordering the artifacts do not carry. A genuine
    per-seed test needs the per-molecule records the old layout overwrote.
    """
    s = Spread(mean=0.5, sd=0.1, lo=0.4, hi=0.7)
    vals = s.values()
    assert vals == sorted(vals) and len(vals) == 3
    assert sum(vals) == pytest.approx(3 * s.mean), (
        "the three values must reconstruct the mean; their seed identity is "
        "still not recoverable from them")


def _costs():
    try:
        import msdata as D
    except Exception:  # noqa: BLE001
        pytest.skip("paper results not available")
    from molsanity.benchmark.selection import selection_cost
    CLS, _ = D.load_results()
    out = []
    for field in ("occ_spearman", "fid+"):
        out += [c for c in selection_cost(CLS, field, D.MOLECULAR_GT)
                if c.backbone == "GINE"]
    if not out:
        pytest.skip("no GINE ground-truth cells")
    return out


def test_cost_separates_mismatches_a_count_cannot():
    """Why the cost replaces the count as the thing to lead with.

    A first-place comparison scores every miss alike. The forgone localisation
    does not: a third of the mismatches here give up less than their own
    across-seed uncertainty, while the largest gives up 0.727 with an
    uncertainty of 0.091. The count collapses that into one number.
    """
    costs = _costs()
    mismatches = [c for c in costs if not c.matched]
    assert mismatches, "expected mismatches in the committed results"
    within_noise = [c for c in mismatches if c.gap <= c.gap_sd]
    real = [c for c in mismatches if c.gap > c.gap_sd]
    assert within_noise, (
        "every mismatch now exceeds its uncertainty, so the count is no "
        "longer brittle -- re-examine whether it can lead again")
    assert real, "expected at least one mismatch larger than its uncertainty"
    assert max(c.gap for c in real) > 10 * min(c.gap for c in within_noise), (
        "the spread of costs has narrowed; the argument for reporting "
        "magnitude over argmax rests on that spread")


def test_the_cost_is_concentrated_on_the_proxy_arm():
    """The headline's weight sits where the labels are weakest.

    MUTAG's ground truth is a SMARTS nitro pattern, not an annotation. If the
    cost of choosing on faithfulness is carried mostly by that arm, then the
    finding is about a proxy benchmark and must say so.
    """
    from molsanity.benchmark.selection import cost_by_arm

    by_arm = cost_by_arm(_costs())
    if "MUTAG" not in by_arm:
        pytest.skip("MUTAG not in this run")
    others = [v for a, v in by_arm.items() if a != "MUTAG"]
    assert by_arm["MUTAG"] > max(others), (
        "MUTAG no longer carries the largest median cost; the proxy-arm "
        "caveat can be weakened, deliberately")
