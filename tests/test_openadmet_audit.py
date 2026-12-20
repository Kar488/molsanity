"""The no-answer-key arm's analysis.

The checks that matter here are not the arithmetic but the guards: an arm
whose whole premise is "there is no ground truth" must fail loudly if a
ground truth appears, and a loss comparison must not quietly report a
direction it did not measure.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import openadmet_audit as A  # noqa: E402


def _cell(root, ds, at, split, seed, agg):
    d = root / f"{ds}__GINE__{at}__{split}" / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "aggregate.json").write_text(json.dumps(agg))
    (d / "records.json").write_text("[]")


def _agg(occ=0.5, top1=0.8, deleted=None, **extra):
    a = {"gt_auroc": float("nan"), "gt_auprc": float("nan"),
         "gt_auroc_signed": float("nan"), "gt_topk": float("nan"),
         A.ZERO: occ, "occ_top1_agreement": top1,
         A.DELETE: occ if deleted is None else deleted,
         "fidelity_plus": 0.1, "fidelity_minus": 0.2, "atom_gini": 0.3,
         "top20_mass": 0.4, "salient_cc_frac": 0.5, "motif_top1_share": 0.6,
         "sparsity": 0.7, "stability": 0.8}
    a.update(extra)
    return a


def _results_md(root, rows):
    head = ("| dataset | backbone | attributor | split | seed | n_mol | rmse "
            "| mae | r2 |")
    lines = ["# R", "", head, "| --- " * 9 + "|"]
    for ds, at, sp, sd, rmse, r2 in rows:
        lines.append(f"| {ds} | GINE | {at} | {sp} | {sd} | 200 | {rmse} "
                     f"| 0.4 | {r2} |")
    (root / "RESULTS.md").write_text("\n".join(lines) + "\n")


# --- the guard that the whole arm rests on -----------------------------------

def test_nan_ground_truth_reads_as_absent(tmp_path):
    _cell(tmp_path, "DS", "IG", "random", 0, _agg())
    k = A.no_answer_key(A.load(tmp_path))
    assert k["answer_key_absent"] is True
    assert "as required" in k["verdict"]


def test_a_real_ground_truth_value_fails_the_arm_loudly(tmp_path):
    """If a rationale were ever invented, every claim in the file is void.
    The check must not be silent about it."""
    _cell(tmp_path, "DS", "IG", "random", 0, _agg(gt_auroc=0.73))
    k = A.no_answer_key(A.load(tmp_path))
    assert k["answer_key_absent"] is False
    assert "GROUND TRUTH PRESENT" in k["verdict"]
    assert "gt_auroc" in k["gt_fields_populated"]


def test_every_ground_truth_field_is_checked_not_just_auroc(tmp_path):
    _cell(tmp_path, "DS", "IG", "random", 0, _agg(gt_topk=0.5))
    k = A.no_answer_key(A.load(tmp_path))
    assert k["answer_key_absent"] is False
    assert "gt_topk" in k["gt_fields_populated"]


def test_the_keyless_axes_are_counted(tmp_path):
    _cell(tmp_path, "DS", "IG", "random", 0, _agg())
    _cell(tmp_path, "DS", "IG", "random", 1, _agg())
    k = A.no_answer_key(A.load(tmp_path))
    assert k["keyless_axes_populated"]["occ_spearman"] == 2
    assert k["keyless_axes_populated"]["stability"] == 2


# --- performance parsing ------------------------------------------------------

def test_regression_metrics_come_from_the_runs_own_table(tmp_path):
    _cell(tmp_path, "DS", "IG", "random", 0, _agg())
    _results_md(tmp_path, [("DS", "IG", "random", 0, 0.61, 0.46)])
    perf = A.load_performance(tmp_path)
    assert perf[("DS", "GINE", "IG", "random", 0)]["r2"] == pytest.approx(0.46)


def test_a_missing_results_table_is_not_fatal(tmp_path):
    _cell(tmp_path, "DS", "IG", "random", 0, _agg())
    assert A.load_performance(tmp_path) == {}
    R = A.analyse(tmp_path, None)
    assert R["n_with_performance"] == 0


def test_an_unrelated_table_is_not_mistaken_for_the_results_table(tmp_path):
    """RESULTS.md carries several tables. Only the one with rmse describes
    model performance, and adopting another would silently mis-key rows."""
    _cell(tmp_path, "DS", "IG", "random", 0, _agg())
    (tmp_path / "RESULTS.md").write_text(
        "| dataset | mean total movement |\n| --- | --- |\n| DS | 0.5 |\n")
    assert A.load_performance(tmp_path) == {}


# --- the shift comparison -----------------------------------------------------

def _two_split_arm(tmp_path, top1_random, top1_scaffold, r2_r, r2_s):
    rows = []
    for sp, t1, r2 in (("random", top1_random, r2_r),
                       ("scaffold", top1_scaffold, r2_s)):
        for at in ("IG", "Saliency"):
            for sd in (0, 1):
                _cell(tmp_path, "DS", at, sp, sd, _agg(top1=t1))
                rows.append(("DS", at, sp, sd, 0.6, r2))
    _results_md(tmp_path, rows)


def test_faithfulness_falling_further_than_accuracy_is_detected(tmp_path):
    _two_split_arm(tmp_path, 0.90, 0.20, 0.50, 0.45)
    row = A.analyse(tmp_path, None)["shift"]["DS"]
    assert row["faithfulness_falls_further"] is True
    assert row["loss_ratio"] > 1


def test_faithfulness_holding_up_is_reported_as_such(tmp_path):
    """A negative result is a result. The report must not claim a collapse
    that did not happen."""
    _two_split_arm(tmp_path, 0.90, 0.92, 0.50, 0.40)
    R = A.analyse(tmp_path, None)
    assert R["shift"]["DS"]["faithfulness_falls_further"] is False
    assert "does not fall further" in A.report(R)


def test_both_losses_point_the_same_way(tmp_path):
    """r2 is a score and faithfulness is a score, so both are converted to
    losses. A sign slip here would invert the headline."""
    _two_split_arm(tmp_path, 0.80, 0.40, 0.60, 0.30)
    row = A.analyse(tmp_path, None)["shift"]["DS"]
    assert row["accuracy_loss_frac"] == pytest.approx(0.5)
    assert row["faithfulness_loss_frac"] == pytest.approx(0.5)
    assert row["faithfulness_falls_further"] is False


# --- transport ---------------------------------------------------------------

def test_transport_needs_four_shared_attributors(tmp_path):
    run, bench = tmp_path / "run", tmp_path / "bench"
    for at in ("IG", "Saliency", "GB"):
        _cell(run, "DS", at, "random", 0, _agg())
        _cell(bench, "B", at, "random", 0, _agg(gt_auroc=0.7))
    assert A.transport(A.load(run), bench)["available"] is False


def test_transport_reports_whether_the_top_pick_carries_over(tmp_path):
    run, bench = tmp_path / "run", tmp_path / "bench"
    ats = ("IG", "Saliency", "GB", "IxG", "GNNE")
    for i, at in enumerate(ats):
        # Benchmark likes IG best; real data likes GNNE best (reversed).
        _cell(run, "DS", at, "random", 0, _agg(occ=0.1 * i))
        _cell(bench, "B", at, "random", 0,
              _agg(gt_auroc=0.9 - 0.1 * i))
    t = A.transport(A.load(run), bench)
    assert t["available"] is True
    c = t["comparisons"][0]
    assert c["best_on_benchmark"] == "IG"
    assert c["best_on_real"] == "GNNE"
    assert c["agree"] is False
    assert c["rho"] == pytest.approx(-1.0)


def test_a_missing_benchmark_root_is_reported_not_crashed(tmp_path):
    _cell(tmp_path, "DS", "IG", "random", 0, _agg())
    t = A.transport(A.load(tmp_path), tmp_path / "nope")
    assert t["available"] is False
    assert "not computed" in t["note"]


# --- the operator replication -------------------------------------------------

def test_a_changed_pick_between_operators_is_counted(tmp_path):
    ats = ("IG", "Saliency", "GB", "IxG")
    for i, at in enumerate(ats):
        _cell(tmp_path, "DS", at, "random", 0,
              _agg(occ=0.1 * i, deleted=0.4 - 0.1 * i))
    o = A.operator(A.load(tmp_path))
    assert o["n_families"] == 1
    assert o["n_pick_changes"] == 1
    assert o["per_family"][0]["best_zeroing"] == "IxG"
    assert o["per_family"][0]["best_deleting"] == "IG"


def test_identical_operators_change_nothing(tmp_path):
    for i, at in enumerate(("IG", "Saliency", "GB", "IxG")):
        _cell(tmp_path, "DS", at, "random", 0, _agg(occ=0.1 * i))
    o = A.operator(A.load(tmp_path))
    assert o["n_pick_changes"] == 0
    assert o["mean_abs_change"] == pytest.approx(0.0)
    assert o["n_sign_flips"] == 0


def test_sign_flips_ignore_cells_sitting_at_zero(tmp_path):
    """A score of exactly zero has no sign to flip; counting it would
    manufacture disagreement out of a tie."""
    _cell(tmp_path, "DS", "IG", "random", 0, _agg(occ=0.0, deleted=0.5))
    _cell(tmp_path, "DS", "Saliency", "random", 0, _agg(occ=0.5, deleted=-0.5))
    o = A.operator(A.load(tmp_path))
    assert o["n_sign_flips"] == 1


# --- the report ---------------------------------------------------------------

def test_the_report_runs_on_a_complete_arm(tmp_path):
    run, bench = tmp_path / "run", tmp_path / "bench"
    ats = ("IG", "Saliency", "GB", "IxG", "GNNE")
    rows = []
    for sp, t1, r2 in (("random", 0.9, 0.5), ("scaffold", 0.2, 0.45)):
        for i, at in enumerate(ats):
            _cell(run, "DS", at, sp, 0, _agg(occ=0.1 * i, top1=t1))
            rows.append(("DS", at, sp, 0, 0.6, r2))
    _results_md(run, rows)
    for i, at in enumerate(ats):
        _cell(bench, "B", at, "random", 0, _agg(gt_auroc=0.9 - 0.1 * i))
    txt = A.report(A.analyse(run, bench))
    assert "no cell carries a ground-truth score" in txt
    assert "falls further than accuracy on 1 of 1" in txt
    assert "| DS | random |" in txt


def test_the_report_does_not_print_a_placeholder_number(tmp_path):
    """An em dash is the right output for an absent value; the string 'None'
    or a raw nan in a table would read as a measurement."""
    _cell(tmp_path, "DS", "IG", "random", 0, _agg())
    txt = A.report(A.analyse(tmp_path, None))
    assert "None" not in txt
    assert "nan" not in txt.lower()
