"""Does the comparability gate catch what it is supposed to, and nothing else?

The gate exists because two defects got into committed tables: an arm scored
against a different model, and an arm scored on different molecules. Both are
silent in every metric. These tests pin the gate's verdicts against the roots
in this repository, and -- more importantly -- pin the ways it could be wrong:
flagging a well-behaved run, comparing across seeds, letting an overlay enlarge
a comparison, or depending on the order the files happened to be read in.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from molsanity.audit.consensus_gate import (CONF_TOLERANCE, consensus_gate,
                                           format_report, main)

REPO = Path(__file__).resolve().parents[1]
COMMITTED = REPO / "results" / "artifacts" / "audit"
CROSSED = REPO / "results" / "artifacts" / "crossed"
REVAL = REPO / "results" / "artifacts" / "gm_revalidation" / "crossed"


def _cell(root, dataset, backbone, attributor, split, seed, recs):
    d = root / f"{dataset}__{backbone}__{attributor}__{split}" / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(json.dumps(recs))


def _rec(i, pred=1, conf=0.8):
    return {"graph_id": i, "pred": pred, "confidence": conf}


def _family(root, *, seed=0, odd=None, n=5):
    """Four arms on the same molecules and model; ``odd`` overrides one."""
    for a in ("IntegratedGradients", "Saliency", "GuidedBackprop", "GNNExplainer"):
        _cell(root, "D", "GINE", a, "scaffold", seed,
              [_rec(i) for i in range(n)])
    if odd is not None:
        _cell(root, "D", "GINE", "PGExplainer", "scaffold", seed, odd)


# --- the two things it is for -------------------------------------------

def test_an_arm_scored_against_a_different_model_is_flagged(tmp_path):
    _family(tmp_path, odd=[_rec(i, pred=0, conf=0.3) for i in range(5)])
    (flagged,) = consensus_gate(tmp_path).flagged
    assert flagged.attributor == "PGExplainer"
    assert flagged.odd_predictor and not flagged.odd_sample
    assert (flagged.pred_differs, flagged.comparable) == (5, 5)


def test_an_arm_scored_on_different_molecules_is_flagged(tmp_path):
    _family(tmp_path, odd=[_rec(i) for i in range(3, 8)])
    (flagged,) = consensus_gate(tmp_path).flagged
    assert flagged.attributor == "PGExplainer"
    assert flagged.odd_sample and not flagged.odd_predictor
    # 3 of its 5 molecules are in the family's set, 2 are not.
    assert (flagged.n_outside_majority, flagged.n_molecules) == (3, 5)


def test_an_arm_missing_some_of_the_blocks_molecules_is_flagged(tmp_path):
    # The quiet direction: an arm whose sample is a strict subset shares every
    # molecule it has, so a one-sided check sees nothing wrong. Its mean is
    # still over a different sample from the rest of the block.
    _family(tmp_path, odd=[_rec(i) for i in range(3)])
    (flagged,) = consensus_gate(tmp_path).flagged
    assert flagged.attributor == "PGExplainer"
    assert flagged.odd_sample and not flagged.odd_predictor
    assert (flagged.n_outside_majority, flagged.n_missing_from_majority) == (0, 2)
    assert "2 of the family's molecules missing" in format_report(
        consensus_gate(tmp_path))


def test_a_clean_family_passes(tmp_path):
    _family(tmp_path, odd=[_rec(i) for i in range(5)])
    report = consensus_gate(tmp_path)
    assert report.passed and report.n_arms == 5
    assert "PASS" in format_report(report)


# --- the ways it could be wrong -----------------------------------------

def test_float_noise_between_agreeing_arms_is_not_a_divergence(tmp_path):
    # The same checkpoint in a different batch composition moves the float32
    # confidence slightly. A gate that called that a defect would flag
    # everything, which is the same as flagging nothing.
    _family(tmp_path, odd=[_rec(i, conf=0.8 + 3e-7) for i in range(5)])
    assert consensus_gate(tmp_path).passed


def test_seeds_are_not_compared_against_each_other(tmp_path):
    # A different seed is a different checkpoint, so two seeds of one cell
    # SHOULD disagree about the predicted class. Pooling them would flag every
    # arm of a healthy multi-seed run.
    _family(tmp_path, seed=0, odd=[_rec(i, pred=1, conf=0.8) for i in range(5)])
    _family(tmp_path, seed=1, odd=[_rec(i, pred=0, conf=0.2) for i in range(5)])
    for a in ("IntegratedGradients", "Saliency", "GuidedBackprop", "GNNExplainer"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 1,
              [_rec(i, pred=0, conf=0.2) for i in range(5)])
    report = consensus_gate(tmp_path)
    assert report.passed
    assert report.n_families == 2 and report.n_arms == 10


def test_two_datasets_are_not_merged_by_graph_id(tmp_path):
    # graph_id is an index within a dataset, so molecule 3 of one dataset is
    # not molecule 3 of another.
    for ds in ("D", "E"):
        for a in ("IntegratedGradients", "Saliency", "GuidedBackprop"):
            _cell(tmp_path, ds, "GINE", a, "scaffold", 0,
                  [_rec(i, pred=0 if ds == "E" else 1) for i in range(5)])
    report = consensus_gate(tmp_path)
    assert report.passed and report.n_families == 2


def test_a_family_of_two_arms_names_no_culprit(tmp_path):
    # With two arms a disagreement is symmetric: calling either the majority
    # would make the verdict depend on which was read first. The disagreement
    # is still reported (see the two-arm tests below) -- what must not happen
    # is an arm being named as the odd one out.
    for a, pred in (("IntegratedGradients", 1), ("Saliency", 0)):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0,
              [_rec(i, pred=pred) for i in range(5)])
    report = consensus_gate(tmp_path)
    assert report.n_arms == 0 and report.n_families_too_small == 1
    assert report.verdicts == () and report.flagged == ()


def test_a_tie_in_the_molecule_sets_is_broken_deterministically(tmp_path):
    # Two arms on one set, two on another: the verdict must not depend on
    # dictionary order, so the larger set wins the tie.
    for a in ("IntegratedGradients", "Saliency"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0, [_rec(i) for i in range(5)])
    for a in ("GuidedBackprop", "GNNExplainer"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0, [_rec(i) for i in range(6)])
    flagged = {v.attributor for v in consensus_gate(tmp_path).flagged}
    assert flagged == {"IntegratedGradients", "Saliency"}


def test_only_shared_molecules_are_compared(tmp_path):
    # An arm that audited a superset must not be charged with a model
    # disagreement on molecules nobody else scored.
    for a in ("IntegratedGradients", "Saliency", "GuidedBackprop"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0, [_rec(i) for i in range(5)])
    _cell(tmp_path, "D", "GINE", "GNNExplainer", "scaffold", 0,
          [_rec(i) for i in range(5)] + [_rec(9, pred=0, conf=0.1)])
    (flagged,) = consensus_gate(tmp_path).flagged
    assert flagged.odd_sample and not flagged.odd_predictor
    assert flagged.comparable == 5


# --- the overlay ---------------------------------------------------------

def test_an_overlay_replaces_a_cell_and_can_clear_the_flag(tmp_path):
    arm, over = tmp_path / "arm", tmp_path / "over"
    _family(arm, odd=[_rec(i, pred=0, conf=0.3) for i in range(5)])
    assert consensus_gate(arm).flagged
    _cell(over, "D", "GINE", "PGExplainer", "scaffold", 0,
          [_rec(i) for i in range(5)])
    assert consensus_gate(arm, overlay=over).passed


def test_an_overlay_cannot_add_a_cell_the_root_does_not_have(tmp_path):
    # Otherwise a repair could quietly enlarge the comparison it is meant to
    # correct, and the before/after readings would not be over the same cells.
    arm, over = tmp_path / "arm", tmp_path / "over"
    _family(arm, odd=[_rec(i) for i in range(5)])
    _cell(over, "D", "GINE", "SubgraphX", "scaffold", 0, [_rec(i) for i in range(5)])
    assert consensus_gate(arm, overlay=over).n_arms == 5


# --- the roots in this repository ----------------------------------------

@pytest.mark.skipif(not COMMITTED.is_dir(), reason="committed records absent")
def test_the_committed_records_show_exactly_the_two_known_defects():
    flagged = consensus_gate(COMMITTED).flagged
    assert {(v.dataset, v.attributor) for v in flagged} == {
        ("Benzene", "PGExplainer"), ("FluorideCarbonyl", "SubgraphX")}
    for v in flagged:
        # Both arms audited their own 200 molecules, sharing 55 with the block.
        assert v.n_molecules == 200 and v.comparable == 55


@pytest.mark.skipif(not (CROSSED.is_dir() and REVAL.is_dir()),
                    reason="crossed arm or its repair absent")
def test_the_graphmask_repair_clears_every_arm_it_covers():
    # The repair was published as an overlay, so the defective records are
    # still on disk: the root fails and the repaired reading passes. This is
    # the paper's repair claim, checked rather than asserted.
    before = consensus_gate(CROSSED)
    assert {v.attributor for v in before.flagged} == {"GraphMask"}
    assert consensus_gate(CROSSED, overlay=REVAL).passed


@pytest.mark.skipif(not COMMITTED.is_dir(), reason="committed records absent")
def test_the_verdict_does_not_depend_on_the_tolerance():
    import molsanity.audit.consensus_gate as mod

    was = mod.CONF_TOLERANCE
    try:
        verdicts = []
        for tol in (1e-6, 1e-5, 1e-4, 1e-3):
            mod.CONF_TOLERANCE = tol
            verdicts.append(sorted((v.dataset, v.attributor)
                                   for v in consensus_gate(COMMITTED).flagged))
        assert len(set(map(tuple, verdicts))) == 1
    finally:
        mod.CONF_TOLERANCE = was


@pytest.mark.skipif(not COMMITTED.is_dir(), reason="committed records absent")
def test_agreeing_arms_sit_far_below_the_tolerance():
    # The headroom quoted in the module docstring and in RESULTS.md, measured
    # rather than claimed: if a future run narrows it, this fails and the
    # threshold gets revisited instead of silently becoming a coin toss.
    ok, bad = [], []
    for root in sorted(COMMITTED.parent.iterdir()):
        if not root.is_dir():
            continue
        for v in consensus_gate(root).verdicts:
            (ok if v.comparable_with_siblings else bad).append(v.max_conf_gap)
    assert ok, "no agreeing arms found; the roots moved"
    assert max(ok) < CONF_TOLERANCE / 100
    if bad:
        assert min(bad) > CONF_TOLERANCE * 100


# --- two-arm families ----------------------------------------------------

def test_two_arms_that_disagree_are_reported_without_a_culprit(tmp_path):
    for a, pred in (("IntegratedGradients", 1), ("Saliency", 0)):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0,
              [_rec(i, pred=pred, conf=0.8 if pred else 0.3) for i in range(5)])
    # Make the predicted class informative: a constant pred proves nothing.
    _cell(tmp_path, "D", "GINE", "IntegratedGradients", "scaffold", 0,
          [_rec(0, pred=0, conf=0.8)] + [_rec(i, pred=1, conf=0.8)
                                         for i in range(1, 5)])
    report = consensus_gate(tmp_path)
    assert report.n_arms == 0                   # no arm can be named
    (pair,) = report.disagreeing_pairs
    assert pair.arms == ("IntegratedGradients", "Saliency")
    assert not pair.agrees and pair.checkable
    assert not report.passed                    # the gate still fails
    assert "not identifiable from two arms" in format_report(report)


def test_two_agreeing_arms_pass(tmp_path):
    for a in ("IntegratedGradients", "Saliency"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0,
              [_rec(0, pred=0, conf=0.3)] + [_rec(i, pred=1, conf=0.8)
                                             for i in range(1, 5)])
    report = consensus_gate(tmp_path)
    assert report.passed and len(report.pairs) == 1
    assert report.pairs[0].agrees and report.pairs[0].checkable


def test_a_regression_pair_is_un_checkable_not_agreeing(tmp_path):
    # A regression cell records confidence NaN -- which is not None, so a plain
    # null check lets it through -- and `pred` as a constant placeholder. Two
    # such arms match on every molecule whatever model produced them, so
    # calling that agreement would be the gate flattering itself.
    nan = float("nan")
    for a in ("IntegratedGradients", "GNNExplainer"):
        _cell(tmp_path, "ESOLish", "GINE", a, "scaffold", 0,
              [{"graph_id": i, "pred": 0, "confidence": nan} for i in range(5)])
    (pair,) = consensus_gate(tmp_path).pairs
    assert not pair.checkable and pair.comparable == 0
    assert consensus_gate(tmp_path).passed       # un-checkable is not a failure


def test_a_nan_confidence_does_not_count_as_agreement_with_three_arms(tmp_path):
    # The same hole on the main path: NaN compares False against everything, so
    # an arm reporting NaN must be treated as having no confidence rather than
    # as matching its siblings.
    nan = float("nan")
    for a in ("IntegratedGradients", "Saliency", "GuidedBackprop"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0,
              [{"graph_id": i, "pred": 1, "confidence": nan} for i in range(5)])
    (v, _, _) = consensus_gate(tmp_path).verdicts
    assert v.comparable == 0 and v.max_conf_gap == 0.0


def test_a_single_arm_family_is_counted_apart_from_a_pair(tmp_path):
    _cell(tmp_path, "D", "GINE", "IntegratedGradients", "scaffold", 0,
          [_rec(i) for i in range(5)])
    for a in ("IntegratedGradients", "Saliency"):
        _cell(tmp_path, "E", "GINE", a, "scaffold", 0, [_rec(i) for i in range(5)])
    report = consensus_gate(tmp_path)
    assert report.n_families_single_arm == 1
    assert len(report.pairs) == 1
    assert report.n_families_too_small == 2


# --- the census ----------------------------------------------------------

def test_the_census_skips_directories_that_are_not_records_roots(tmp_path):
    from molsanity.audit.consensus_gate import census

    _family(tmp_path / "real", odd=[_rec(i) for i in range(5)])
    (tmp_path / "checkpoints").mkdir()
    _cell(tmp_path / "overlay", "D", "GINE", "PGExplainer", "scaffold", 0,
          [_rec(i) for i in range(5)])     # one arm per family: nothing to check
    names = [n for n, _s, _p in census(tmp_path)]
    assert names == ["real"]


@pytest.mark.skipif(not COMMITTED.is_dir(), reason="committed records absent")
def test_the_committed_census_report_is_current():
    # The report, RESULTS.md and the manuscript's macros all quote the same
    # census. Regenerating it here is how a stale committed report is caught
    # instead of being read as a current one.
    from molsanity.audit.consensus_gate import census, format_census

    report = REPO / "results" / "CONSENSUS_GATE.md"
    if not report.is_file():
        pytest.skip("census report not generated yet")
    assert report.read_text() == format_census(census(COMMITTED.parent))


@pytest.mark.skipif(not COMMITTED.is_dir(), reason="committed records absent")
def test_the_published_overlays_point_at_directories_that_exist():
    # A typo in the overlay map would silently turn a repaired root back into a
    # failing one, which is exactly the kind of silent change this gate is for.
    from molsanity.audit.consensus_gate import PUBLISHED_OVERLAYS

    base = COMMITTED.parent
    for root, overlay in PUBLISHED_OVERLAYS.items():
        assert (base / root).is_dir(), root
        assert (base / overlay).is_dir(), overlay


# --- the CLI -------------------------------------------------------------

def test_strict_exits_non_zero_only_on_a_failure(tmp_path, capsys):
    _family(tmp_path, odd=[_rec(i, pred=0, conf=0.3) for i in range(5)])
    assert main([str(tmp_path)]) == 0           # reports without failing
    assert main([str(tmp_path), "--strict"]) == 1
    capsys.readouterr()


def test_the_json_output_lists_every_arm(tmp_path, capsys):
    _family(tmp_path, odd=[_rec(i) for i in range(5)])
    assert main([str(tmp_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] and len(payload["arms"]) == 5
    assert {a["attributor"] for a in payload["arms"]} == {
        "IntegratedGradients", "Saliency", "GuidedBackprop", "GNNExplainer",
        "PGExplainer"}


def test_a_missing_root_is_reported_not_crashed(tmp_path, capsys):
    assert main([str(tmp_path / "nope"), "--strict"]) == 0
    assert "0 arms" in capsys.readouterr().out
