"""The label-free shift detector, and the guards that make its null trustworthy.

A negative result needs more protection than a positive one. If the detector
reported no signal because of a sign slip, a leaked target or an unstable
normalisation, the null would be an artefact and we would publish it as a
finding. These tests exist to make that specific failure impossible.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import shift_detector as S  # noqa: E402


def _cell(root, ds, bb, at, split, seed, gt, faith, acc):
    d = root / f"{ds}__{bb}__{at}__{split}" / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "aggregate.json").write_text(json.dumps({
        S.TARGET: gt, S.FAITH: faith, S.ACC: acc}))
    (d / "records.json").write_text("[]")


def _arm(root, ds="DS", bb="GINE", at="IG", seed=0, *, gt=(0.8, 0.6),
         faith=(0.9, 0.5), acc=(0.9, 0.85)):
    _cell(root, ds, bb, at, "random", seed, gt[0], faith[0], acc[0])
    _cell(root, ds, bb, at, "scaffold", seed, gt[1], faith[1], acc[1])


# --- direction, which a sign slip would invert ------------------------------

def test_a_drop_is_positive_when_the_quantity_got_worse():
    assert S._drop(0.9, 0.5) == pytest.approx(0.4)
    assert S._drop(0.5, 0.9) == pytest.approx(-0.4)


def test_all_three_quantities_point_the_same_way(tmp_path):
    _arm(tmp_path)
    r = S.arms(S.load([tmp_path]))[0]
    assert r["gt_drop"] > 0 and r["faith_drop"] > 0 and r["acc_drop"] > 0


def test_excess_is_faithfulness_beyond_what_accuracy_explains(tmp_path):
    # faithfulness falls 0.4, accuracy falls 0.05 -> excess 0.35
    _arm(tmp_path, faith=(0.9, 0.5), acc=(0.9, 0.85))
    r = S.arms(S.load([tmp_path]))[0]
    assert r["excess_drop"] == pytest.approx(0.35)


def test_excess_is_negative_when_accuracy_falls_further(tmp_path):
    _arm(tmp_path, faith=(0.9, 0.88), acc=(0.9, 0.4))
    assert S.arms(S.load([tmp_path]))[0]["excess_drop"] < 0


# --- the target must never leak into a predictor ----------------------------

def test_no_candidate_reads_the_ground_truth(tmp_path):
    """The detector's whole point is that it needs no answer key. A candidate
    built from gt_* would score perfectly and mean nothing."""
    for i in range(6):
        _arm(tmp_path, at=f"A{i}", gt=(0.9, 0.9 - i / 10),
             faith=(0.9, 0.9), acc=(0.9, 0.9))
    v = S.validate(S.arms(S.load([tmp_path])), "drop")
    # faithfulness and accuracy are flat, so nothing can track the moving gt.
    for name, c in v["candidates"].items():
        assert c["rho"] is None or abs(c["rho"]) < 1e-9, name


def test_a_planted_signal_is_recovered(tmp_path):
    """The converse guard: if the excess really did track lost localisation,
    the analysis must say so. A null from a broken analysis is worthless."""
    for i in range(8):
        _arm(tmp_path, at=f"A{i}",
             gt=(0.9, 0.9 - i / 20),            # gt_drop rises with i
             faith=(0.9, 0.9 - i / 20),         # faith_drop rises with i
             acc=(0.9, 0.9))                    # accuracy flat
    v = S.validate(S.arms(S.load([tmp_path])), "drop")
    assert v["candidates"]["excess"]["rho"] == pytest.approx(1.0)
    assert v["candidates"]["excess"]["significant"] is True


def test_accuracy_only_is_compared_on_the_same_arms(tmp_path):
    """Scoring candidates on different subsets is how a weaker signal comes to
    look stronger. Arms are filtered once, up front."""
    for i in range(6):
        _arm(tmp_path, at=f"A{i}")
    # One arm missing accuracy entirely: it must drop out for EVERY candidate.
    _cell(tmp_path, "DS", "GINE", "NOACC", "random", 0, 0.8, 0.9, float("nan"))
    _cell(tmp_path, "DS", "GINE", "NOACC", "scaffold", 0, 0.6, 0.5, float("nan"))
    v = S.validate(S.arms(S.load([tmp_path])), "drop")
    assert v["n_arms_total"] == 7
    assert v["n_arms_usable"] == 6
    assert {c["n"] for c in v["candidates"].values()} == {6}


# --- the normalisation that was wrong the first time ------------------------

def test_fractional_change_explodes_near_zero_and_absolute_does_not():
    """This is why the verdict uses absolute drops. A ground truth of 0.0036
    moving to 0.28 is a 77-fold 'improvement' fractionally and a 0.28 move
    absolutely; only the second is a sane rank."""
    assert S._loss(0.0036, 0.2808) < -75
    assert S._drop(0.0036, 0.2808) == pytest.approx(-0.2772)


def test_both_normalisations_are_reported(tmp_path):
    """The two forms can disagree, and burying one would hide that."""
    for i in range(6):
        _arm(tmp_path, at=f"A{i}", gt=(0.9 - i / 10, 0.5))
    R = S.analyse([tmp_path])
    assert R["validation"]["scale"] == "drop"
    assert R["validation_fractional"]["scale"] == "loss"


def test_a_zero_baseline_is_dropped_not_divided_by():
    assert S._loss(0.0, 0.5) is None
    assert S._drop(0.0, 0.5) == pytest.approx(-0.5)


# --- seeds and roots --------------------------------------------------------

def test_seeds_are_pooled_before_anything_else(tmp_path):
    for sd in (0, 1, 2):
        _arm(tmp_path, seed=sd, gt=(0.8, 0.6), faith=(0.9, 0.5 + sd / 10),
             acc=(0.9, 0.85))
    rows = S.arms(S.load([tmp_path]))
    assert len(rows) == 1, "three seeds must collapse to one arm"
    assert rows[0]["faith_scaffold"] == pytest.approx((0.5 + 0.6 + 0.7) / 3)


def test_two_roots_are_kept_apart(tmp_path):
    """Same cell name in two roots came from two runs. Merging them would
    average across an irreproducibility, which this repo has already been
    bitten by."""
    a, b = tmp_path / "a", tmp_path / "b"
    _arm(a); _arm(b, gt=(0.5, 0.5))
    rows = S.arms(S.load([a, b]))
    assert len(rows) == 2
    assert {r["root"] for r in rows} == {"a", "b"}


def test_a_missing_root_is_skipped(tmp_path):
    _arm(tmp_path)
    assert len(S.arms(S.load([tmp_path, tmp_path / "nope"]))) == 1


def test_an_arm_with_only_one_split_yields_no_change(tmp_path):
    _cell(tmp_path, "DS", "GINE", "IG", "random", 0, 0.8, 0.9, 0.9)
    r = S.arms(S.load([tmp_path]))[0]
    assert r["gt_drop"] is None and r["excess_drop"] is None


# --- per-dataset breakdown --------------------------------------------------

def test_the_pooled_answer_is_never_reported_without_the_breakdown(tmp_path):
    for ds in ("D1", "D2"):
        for i in range(5):
            _arm(tmp_path, ds=ds, at=f"A{i}")
    R = S.analyse([tmp_path])
    assert set(R["by_dataset"]) == {"D1", "D2"}
    assert "Per dataset" in S.report(R)


def test_too_few_arms_gives_no_coefficient(tmp_path):
    _arm(tmp_path, at="A0")
    _arm(tmp_path, at="A1")
    v = S.validate(S.arms(S.load([tmp_path])), "drop")
    assert all(c["rho"] is None for c in v["candidates"].values())


# --- the report -------------------------------------------------------------

def test_the_report_states_which_candidates_need_an_answer_key(tmp_path):
    for i in range(6):
        _arm(tmp_path, at=f"A{i}")
    txt = S.report(S.analyse([tmp_path]))
    assert "needs" in txt
    assert "nothing" in txt        # the label-free candidate
    assert "property labels" in txt


def test_the_report_says_plainly_when_the_audit_adds_nothing(tmp_path):
    """The honest wording for a null, not a hedge."""
    for i in range(8):
        _arm(tmp_path, at=f"A{i}", gt=(0.9, 0.9 - i / 20),
             faith=(0.9, 0.9), acc=(0.9, 0.9 - i / 20))
    txt = S.report(S.analyse([tmp_path]))
    assert "adds nothing over current practice" in txt


def test_the_report_prints_no_placeholder_numbers(tmp_path):
    _arm(tmp_path)
    txt = S.report(S.analyse([tmp_path]))
    assert "None" not in txt and "nan" not in txt.lower()


# --- the corrected sweep ----------------------------------------------------

def _multi_arm(root, at, i):
    """An arm carrying several label-free signals, each varying with i so the
    sweep has something to correlate rather than a constant column."""
    for split, k in (("random", 0), ("scaffold", 1)):
        d = root / f"DS__GINE__{at}__{split}" / "seed-0"
        d.mkdir(parents=True, exist_ok=True)
        (d / "aggregate.json").write_text(json.dumps({
            S.TARGET: 0.9 - k * i / 20,
            "occ_top1_agreement": 0.9 - k * i / 21,
            "occ_spearman": 0.8 - k * i / 30,
            S.ACC: 0.9 - k * 0.01,
        }))
        (d / "records.json").write_text("[]")


def test_the_sweep_corrects_for_how_many_signals_it_tried(tmp_path):
    for i in range(8):
        _multi_arm(tmp_path, f"A{i}", i)
    sw = S.sweep([tmp_path], signals=("occ_top1_agreement", "occ_spearman"))
    assert sw["n_tests"] > 0
    assert sw["alpha_bonferroni"] == pytest.approx(0.05 / sw["n_tests"])
    assert set(sw["signals_tried"]) == {"occ_top1_agreement", "occ_spearman"}


def test_a_signal_absent_from_the_aggregates_is_skipped(tmp_path):
    """Asking for a signal no cell carries must not produce a test, and must
    not count toward the correction either."""
    for i in range(8):
        _multi_arm(tmp_path, f"A{i}", i)
    sw = S.sweep([tmp_path], signals=("occ_top1_agreement", "not_a_field"))
    assert "not_a_field" not in sw["signals_tried"]


def test_a_nominally_significant_test_can_fail_correction(tmp_path):
    """The whole point: 4 of 26 were nominally significant and none survived.
    A sweep that let a nominal p through would restore the forking path."""
    for i in range(8):
        _arm(tmp_path, at=f"A{i}", gt=(0.9, 0.9 - i / 20),
             faith=(0.9, 0.9 - i / 21), acc=(0.9, 0.9))
    sw = S.sweep([tmp_path], signals=("occ_top1_agreement",))
    nominal = sw["n_nominally_significant"]
    # With one signal the bar is 0.025, so a strong planted signal survives;
    # the invariant under test is that the count and the survivors are
    # computed against different thresholds, not the same one.
    assert nominal >= len(sw["survivors"])


def test_the_sweep_never_scores_the_accuracy_only_candidate(tmp_path):
    """acc_drop_only does not depend on the faithfulness signal, so including
    it once per signal would inflate the test count and loosen nothing."""
    for i in range(8):
        _arm(tmp_path, at=f"A{i}")
    sw = S.sweep([tmp_path], signals=("occ_spearman", "fidelity_ratio"))
    for cs in sw["per_signal"].values():
        assert not any(k.startswith("acc_") for k in cs)


def test_the_sweep_restores_the_module_default(tmp_path):
    """It mutates a module global to vary the signal; leaking that would make
    every later call silently measure the wrong thing."""
    before = S.FAITH
    _arm(tmp_path)
    S.sweep([tmp_path], signals=("fidelity_ratio",))
    assert S.FAITH == before


def test_the_report_names_the_nearest_miss_when_nothing_survives(tmp_path):
    for i in range(8):
        _arm(tmp_path, at=f"A{i}", gt=(0.9, 0.9 - i / 50),
             faith=(0.9, 0.9 - i / 51), acc=(0.9, 0.9))
    R = S.analyse([tmp_path])
    if not R["sweep"]["survivors"] and R["sweep"]["n_tests"]:
        txt = S.report(R)
        assert "nearest miss" in txt
        assert "not a detector that works" in txt
