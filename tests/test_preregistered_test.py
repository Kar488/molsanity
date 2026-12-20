"""The pre-registered out-of-sample test, and the guards on its honesty.

This script decides whether a published claim is confirmed or left as an
untested lead, so the dangerous failures are not crashes but silent licence:
a one-tailed p that is really two-tailed, a sign that credits the wrong
direction, an arm count that slips under the declared minimum without saying
so, a flag that lets the signal be swapped after the fact, or a null reported
as a refutation when the test had 0.37 power. Each of those has a test here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import preregistered_test as P  # noqa: E402


def _cell(root, ds, bb, at, split, seed, gt, sig):
    d = root / f"{ds}__{bb}__{at}__{split}" / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "aggregate.json").write_text(json.dumps({
        P.TARGET: gt, P.SIGNAL: sig}))
    (d / "records.json").write_text("[]")


def _arm(root, at="IG", ds="CrippenLogP", bb="GINE", seed=0, *,
         gt=(0.8, 0.6), sig=(0.9, 0.5)):
    _cell(root, ds, bb, at, "random", seed, gt[0], sig[0])
    _cell(root, ds, bb, at, "scaffold", seed, gt[1], sig[1])


def _n_arms(root, n, *, planted=True):
    """n arms whose faith_drop and gt_drop rise together (or not)."""
    for i in range(n):
        g = i / (2 * n)
        s = g if planted else (n - i) / (2 * n)
        _arm(root, at=f"A{i}", gt=(0.9, 0.9 - g), sig=(0.9, 0.9 - s))


# --- the shape of the test is fixed, not chosen -----------------------------

def test_the_signal_and_target_are_the_pre_registered_ones():
    assert P.SIGNAL == "fidelity_ratio"
    assert P.TARGET == "gt_auroc"
    assert P.MIN_ARMS == 12
    assert P.ALPHA == 0.05


def test_the_cli_exposes_no_way_to_change_what_is_tested(capsys):
    """Every such flag is a degree of freedom the pre-registration spent."""
    with pytest.raises(SystemExit):
        P.main(["--signal", "occ_spearman", "whatever"])
    err = capsys.readouterr().err
    assert "unrecognized arguments" in err or "--signal" in err


# --- the one-tailed p must actually be one-tailed ---------------------------

def test_a_positive_correlation_gets_half_the_two_tailed_p():
    xs = [1, 2, 3, 4, 5, 6, 7, 8]
    ys = [1, 3, 2, 4, 6, 5, 8, 7]
    r1, p1, n = P.one_tailed_greater(xs, ys)
    r2, p2 = spearmanr(xs, ys)
    assert r1 == pytest.approx(r2)
    assert p1 == pytest.approx(p2 / 2, rel=1e-6)
    assert n == 8


def test_a_negative_correlation_is_not_rewarded_by_the_one_tail():
    """A wrong-signed result must get a p near 1, not a small one. Taking
    |rho| or halving the p regardless would turn a refutation into a finding."""
    xs = [1, 2, 3, 4, 5, 6, 7, 8]
    ys = [8, 7, 6, 5, 4, 3, 2, 1]
    r, p, _ = P.one_tailed_greater(xs, ys)
    assert r < 0
    assert p > 0.95


def test_too_few_points_is_no_coefficient_rather_than_a_wrong_one():
    assert P.one_tailed_greater([1, 2], [1, 2]) == (None, None, 2)


# --- pooling and drops ------------------------------------------------------

def test_seeds_are_pooled_into_one_arm(tmp_path):
    for seed in (0, 1, 2):
        _arm(tmp_path, seed=seed, gt=(0.8, 0.6), sig=(0.9, 0.5))
    rows = P.prereg_arms(P.load([tmp_path]))
    assert len(rows) == 1
    assert rows[0]["gt_random"] == pytest.approx(0.8)


def test_the_drop_is_random_minus_scaffold(tmp_path):
    _arm(tmp_path, gt=(0.8, 0.6), sig=(0.9, 0.5))
    r = P.prereg_arms(P.load([tmp_path]))[0]
    assert r["gt_drop"] == pytest.approx(0.2)
    assert r["faith_drop"] == pytest.approx(0.4)


def test_an_improvement_under_shift_gives_a_negative_drop(tmp_path):
    _arm(tmp_path, gt=(0.6, 0.8), sig=(0.5, 0.9))
    r = P.prereg_arms(P.load([tmp_path]))[0]
    assert r["gt_drop"] < 0 and r["faith_drop"] < 0


def test_accuracy_is_never_required(tmp_path):
    """CrippenLogP is a regression task and carries no accuracy. Requiring it
    the way shift_detector.validate does would discard every arm in silence."""
    _n_arms(tmp_path, 14)
    R = P.run([tmp_path])
    assert R["n_arms_usable"] == 14
    assert R["outcome"] != "inconclusive"


# --- the three declared outcomes --------------------------------------------

def test_a_planted_positive_signal_is_confirmed(tmp_path):
    _n_arms(tmp_path, 14, planted=True)
    R = P.run([tmp_path])
    assert R["outcome"] == "confirmed"
    assert R["rho"] == pytest.approx(1.0)
    assert R["p_one_tailed"] < 0.05


def test_a_planted_negative_signal_is_not_confirmed_rather_than_refuted(
        tmp_path):
    """Amendment 2: at the arm counts available this test has ~0.37 power, so
    a null cannot distinguish 'no effect' from 'the predicted effect, unseen'.
    Reporting one as a refutation is the overclaim this test exists to block."""
    _n_arms(tmp_path, 14, planted=False)
    R = P.run([tmp_path])
    assert R["outcome"] == "not_confirmed"
    assert R["rho"] < 0


def test_no_outcome_is_ever_reported_as_a_refutation(tmp_path):
    """`refuted` is not in this test's outcome space at all. A future edit
    that reintroduces it has to delete this test to do so."""
    for planted in (True, False):
        d = tmp_path / f"p{planted}"
        d.mkdir()
        _n_arms(d, 14, planted=planted)
        R = P.run([d])
        assert R["outcome"] in ("confirmed", "not_confirmed", "inconclusive")
        assert "refut" not in R["verdict"].lower()


def test_a_null_does_not_call_the_earlier_signal_a_fluke(tmp_path):
    _n_arms(tmp_path, 14, planted=False)
    v = P.run([tmp_path])["verdict"]
    assert "fluke" in v and "does not show" in v
    assert "untested lead" in v
    # The verdict may say the candidate is NOT withdrawn; it must not say the
    # candidate IS withdrawn, which is what the original document licensed.
    assert "is withdrawn" not in v and "candidate is withdrawn" not in v


# --- power, which is what makes a null readable -----------------------------

def test_power_is_computed_for_the_predicted_effect_not_the_observed_one(
        tmp_path):
    """Computing power from the effect the data happened to show is the
    circular version of this calculation and says nothing."""
    _n_arms(tmp_path, 14, planted=True)   # observed rho is 1.0
    R = P.run([tmp_path])
    assert R["predicted_rho"] == P.PREDICTED_RHO
    assert R["power_achieved"] == pytest.approx(
        P.power(P.PREDICTED_RHO, R["n"]), rel=1e-9)
    assert R["power_achieved"] < 0.5          # 14 arms is not much


def test_power_rises_with_arms_and_with_effect_size():
    assert P.power(0.247, 12) < P.power(0.247, 30) < P.power(0.247, 155)
    assert P.power(0.2, 30) < P.power(0.6, 30)


def test_the_pre_registered_design_is_underpowered_as_amendment_two_states():
    """The numbers Amendment 2 publishes. If the formula drifts, the
    amendment's table becomes a fabricated figure, which is the worst
    failure available here."""
    assert P.power(0.247, 12) == pytest.approx(0.19, abs=0.01)
    assert P.power(0.247, 30) == pytest.approx(0.37, abs=0.01)
    assert P.arms_for_power(0.247) == pytest.approx(101, abs=1)
    assert P.detectable_rho(30) == pytest.approx(0.445, abs=0.005)


def test_a_null_report_states_what_it_could_have_detected(tmp_path):
    _n_arms(tmp_path, 14, planted=False)
    text = P.report(P.run([tmp_path]))
    assert "Power to detect the predicted" in text
    assert "80% power" in text


def test_a_confirmation_also_states_power(tmp_path):
    """Printed on every outcome, so it cannot read as an excuse added after
    an unwelcome one."""
    _n_arms(tmp_path, 14, planted=True)
    assert "Power to detect the predicted" in P.report(P.run([tmp_path]))


def test_below_the_minimum_is_inconclusive_not_negative(tmp_path):
    """The pre-registration says fewer than 12 arms is 'not tested', because
    failing to detect rho ~ 0.25 at n < 12 says nothing. Reporting it as a
    negative would be the cheapest possible way to manufacture our conclusion."""
    _n_arms(tmp_path, P.MIN_ARMS - 1, planted=False)
    R = P.run([tmp_path])
    assert R["outcome"] == "inconclusive"
    assert "below the pre-registered minimum" in R["verdict"]
    assert "rho" not in R


def test_the_minimum_counts_usable_arms_not_formed_arms(tmp_path):
    """An arm with only one split forms but cannot yield a drop. Counting it
    toward the 12 would let a half-finished run pass the power floor."""
    _n_arms(tmp_path, P.MIN_ARMS - 1, planted=True)
    for i in range(4):  # random split only
        _cell(tmp_path, "CrippenLogP", "GINE", f"H{i}", "random", 0, 0.9, 0.9)
    R = P.run([tmp_path])
    assert R["n_arms_total"] > R["n_arms_usable"]
    assert R["outcome"] == "inconclusive"


# --- the report must not overstate ------------------------------------------

def test_a_confirmation_states_the_effect_size_as_rank_variance(tmp_path):
    _n_arms(tmp_path, 14, planted=True)
    text = P.report(P.run([tmp_path]))
    assert "rank variance" in text
    assert "not" in text and "decision rule" in text


def test_the_report_names_the_pre_registration_it_implements(tmp_path):
    _n_arms(tmp_path, 14)
    text = P.report(P.run([tmp_path]))
    assert "PREREGISTRATION_shapeggen.md" in text


def test_every_arm_is_printed_so_the_coefficient_can_be_recomputed(tmp_path):
    _n_arms(tmp_path, 13)
    text = P.report(P.run([tmp_path]))
    for i in range(13):
        assert f"A{i} " in text or f"| A{i} |" in text


def test_outputs_are_written_where_asked(tmp_path):
    _n_arms(tmp_path, 14)
    j, m = tmp_path / "out" / "r.json", tmp_path / "out" / "r.md"
    assert P.main([str(tmp_path), "--json", str(j), "--markdown", str(m)]) == 0
    assert json.loads(j.read_text())["outcome"] == "confirmed"
    assert "Pre-registered out-of-sample test" in m.read_text()


# --- two pre-registrations, one script --------------------------------------

def _n_arms_motif(root, n, *, planted=True):
    for i in range(n):
        g = i / (2 * n)
        s = g if planted else (n - i) / (2 * n)
        _cell(root, "ShapeGGenT0", "GINE", f"A{i}", "random", 0, 0.9, 0.9)
        _cell(root, "ShapeGGenT0", "GINE", f"A{i}", "motif", 0, 0.9 - g, 0.9 - s)


def test_the_motif_shift_split_is_read_when_asked_for(tmp_path):
    _n_arms_motif(tmp_path, 14, planted=True)
    R = P.run([tmp_path], shift="motif")
    assert R["shift_split"] == "motif"
    assert R["n_arms_usable"] == 14
    assert R["outcome"] == "confirmed"


def test_the_default_shift_split_finds_no_motif_cells(tmp_path):
    """Reading the wrong shift split must yield nothing rather than silently
    pairing `random` against a split that is not there."""
    _n_arms_motif(tmp_path, 14)
    R = P.run([tmp_path])                       # default: scaffold
    assert R["n_arms_usable"] == 0
    assert R["outcome"] == "inconclusive"


def test_each_shift_split_names_its_own_pre_registration(tmp_path):
    _n_arms_motif(tmp_path, 14)
    assert "synthetic_transfer" in P.run([tmp_path], shift="motif")[
        "preregistration"]
    other = tmp_path / "s"
    other.mkdir()
    _n_arms(other, 14)
    assert "shapeggen" in P.run([other])["preregistration"]


def test_an_unknown_shift_split_is_refused():
    with pytest.raises(ValueError, match="shift must be one of"):
        P.prereg_arms({}, shift="whatever")


def test_the_cli_accepts_only_the_two_named_shift_splits(capsys):
    with pytest.raises(SystemExit):
        P.main(["--shift", "fingerprint", "whatever"])
    assert "invalid choice" in capsys.readouterr().err


def test_the_report_names_which_shift_split_was_read(tmp_path):
    _n_arms_motif(tmp_path, 14)
    text = P.report(P.run([tmp_path], shift="motif"))
    assert "`motif` versus `random`" in text
