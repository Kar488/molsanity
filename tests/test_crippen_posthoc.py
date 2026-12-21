"""The post-hoc note must not be able to overturn the registered test.

These tests exist because a post-hoc analysis written in response to an
unwelcome coefficient is the most dangerous file in the repository. The risks
are specific and each has a test here: that it quietly restates the registered
outcome as something else, that its two-tailed coefficient gets reported as
though it were the pre-registered result, that the chance-level finding is
asserted rather than measured, and that the "at chance" verdict could fire on
a dataset where localisation is plainly present.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def _mod():
    spec = importlib.util.spec_from_file_location(
        "crippen_posthoc", REPO / "scripts" / "crippen_posthoc.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _arm(bb, at, gt_r, gt_s, sig_r, sig_s):
    return {
        "dataset": "D", "backbone": bb, "attributor": at, "root": "r",
        "shift_split": "scaffold",
        "gt_random": gt_r, "gt_shift": gt_s, "gt_drop": gt_r - gt_s,
        "sig_random": sig_r, "sig_shift": sig_s, "faith_drop": sig_r - sig_s,
    }


def _result(arms, outcome="not_confirmed", rho=-0.5, p=1.0,
            shift="scaffold"):
    """A result as `preregistered_test.run` returns it.

    `shift` is not decoration: `report` and `report_transfer` each refuse a
    result from the other test, because each states an argument about one
    specific dataset and would otherwise print it over any numbers handed to
    it. Fixtures therefore have to say which test they stand in for.
    """
    return {"arms": arms, "outcome": outcome, "rho": rho,
            "p_one_tailed": p, "roots": ["x"], "shift_split": shift,
            "preregistration": (
                "results/PREREGISTRATION_synthetic_transfer.md"
                if shift == "motif" else
                "results/PREREGISTRATION_shapeggen.md")}


def _spread(n, gt_base):
    """n arms over 5 backbones, ground truth centred on ``gt_base``.

    The ramp is deliberately small: it has to vary enough for a rank
    correlation to be defined while staying inside a band around ``gt_base``,
    so that a fixture meant to sit at chance does not drift over the floor as
    ``n`` grows. An earlier version ramped by 0.01 per arm and reached 0.68 by
    the 25th, which made the at-chance fixture clear the floor eight times.
    """
    out = []
    for i in range(n):
        bb = f"bb{i % 5}"
        gt = gt_base + 0.002 * i
        out.append(_arm(bb, f"at{i}", gt, gt - 0.02, 0.3, 0.3 + 0.002 * i))
    return out


def test_the_registered_outcome_is_repeated_not_recomputed():
    m = _mod()
    # A result whose stated outcome disagrees with its own coefficient: the
    # note must echo what the registered test said, not re-derive a verdict.
    A = m.analyse(_result(_spread(25, 0.44), outcome="not_confirmed",
                          rho=+0.9, p=0.001))
    assert A["registered_outcome"] == "not_confirmed"
    assert A["registered_rho"] == pytest.approx(0.9)
    assert A["registered_p_one_tailed"] == pytest.approx(0.001)
    # and it never emits an outcome of its own
    assert "outcome" not in A


def test_every_report_says_it_is_not_pre_registered():
    m = _mod()
    A = m.analyse(_result(_spread(25, 0.44)))
    assert "NOT PRE-REGISTERED" in A["status"]
    text = m.report(A)
    head = text.split("## 1.")[0]
    assert "post hoc" in head.lower()
    assert "not pre-registered" in head.lower()
    # the registered numbers appear before any post-hoc number
    assert head.index("registered outcome") < text.index("Two-tailed")


def test_the_two_tailed_coefficient_is_labelled_as_not_the_registered_test():
    m = _mod()
    A = m.analyse(_result(_spread(25, 0.44)))
    assert "Not the registered test" in A["two_tailed"]["note"]
    assert "two_tailed" in A and "p" in A["two_tailed"]
    # the registered one-tailed p is not overwritten by it
    assert A["registered_p_one_tailed"] != A["two_tailed"]["p"]


def test_at_chance_is_measured_and_can_be_false():
    m = _mod()
    # Localisation plainly present: every arm well above the floor.
    good = [_arm(f"bb{i % 5}", f"at{i}", 0.90, 0.88, 0.3, 0.31)
            for i in range(25)]
    A = m.analyse(_result(good))
    assert A["target"]["n_arms_above_weak_floor"] == 25
    assert A["target"]["gt_auroc_min"] == pytest.approx(0.88)

    # Localisation at chance: no arm clears the floor.
    A2 = m.analyse(_result(_spread(25, 0.44)))
    assert A2["target"]["n_arms_above_weak_floor"] == 0
    assert A2["target"]["gt_auroc_max"] < m.WEAK_FLOOR


def test_the_floor_is_above_chance_not_equal_to_it():
    m = _mod()
    # An AUROC a hair over 0.5 is not evidence of localisation, so the
    # counting floor must sit above chance.
    assert m.WEAK_FLOOR > m.CHANCE


def test_the_backbone_breakdown_covers_every_arm():
    m = _mod()
    A = m.analyse(_result(_spread(25, 0.44)))
    per = A["backbone"]["per_backbone"]
    assert sum(r["n"] for r in per.values()) == 25
    assert A["backbone"]["centred_n"] == 25


def test_a_pure_backbone_effect_vanishes_under_centring():
    m = _mod()
    # Each backbone sits at its own level; within a backbone the two
    # quantities are unrelated. Centring must remove the apparent effect.
    arms = []
    for b in range(5):
        for a in range(5):
            arms.append(_arm(f"bb{b}", f"at{a}",
                             0.40 + 0.02 * b, 0.40 + 0.02 * b - 0.05 * b,
                             0.30, 0.30 + 0.05 * b))
    A = m.analyse(_result(arms))
    # raw association is strong, centred one is undefined-or-nil because the
    # within-backbone spread is zero
    assert abs(A["backbone"]["centred_rho"]) < 0.2 or \
        A["backbone"]["centred_rho"] != A["backbone"]["centred_rho"]


def test_the_report_names_the_second_preregistrations_gate():
    m = _mod()
    text = m.report(m.analyse(_result(_spread(25, 0.44))))
    assert "PREREGISTRATION_synthetic_transfer" in text
    assert "validity gate" in text


def test_the_report_refuses_to_call_the_test_void():
    m = _mod()
    text = m.report(m.analyse(_result(_spread(25, 0.44)))).lower()
    assert "not void because its coefficient is unwelcome" in text
    # it must not claim the registered outcome is withdrawn or overturned
    for bad in ("outcome is void", "test is void", "we withdraw the result",
                "overturns the registered"):
        assert bad not in text


def test_the_committed_note_matches_the_committed_result():
    """The shipped markdown must be regenerable from the shipped JSON."""
    m = _mod()
    res = REPO / "results" / "preregistered_test_crippen.json"
    note = REPO / "results" / "POSTHOC_crippen_test.md"
    if not res.exists() or not note.exists():
        pytest.skip("the out-of-sample run has not landed")
    import json
    fresh = m.report(m.analyse(json.loads(res.read_text())))
    assert fresh.strip() == note.read_text().strip()


# --- the narrative must follow the numbers ----------------------------------
#
# `report` is an argument about one result: a chance-level target, a negative
# coefficient, a not-confirmed outcome. Run on the synthetic transfer result it
# printed "The target never rose above chance" over a median of 0.705 and "The
# observed association is strongly negative" over rho = +0.286. The numbers in
# the tables were right and every sentence around them was false. The output was
# discarded rather than committed, and these tests exist so that a generator
# cannot assert a conclusion its data does not support.

def test_the_crippen_report_refuses_the_other_test():
    m = _mod()
    with pytest.raises(ValueError, match="CrippenLogP argument"):
        m.report(m.analyse(_result(_spread(25, 0.70), shift="motif")))


def test_the_transfer_report_refuses_the_crippen_test():
    m = _mod()
    with pytest.raises(ValueError, match="motif test"):
        m.report_transfer(m.analyse(_result(_spread(25, 0.44))))


def test_a_result_naming_neither_test_is_refused_by_both():
    """An unlabelled result must not silently take either narrative."""
    m = _mod()
    A = m.analyse(_result(_spread(25, 0.70), shift=None))
    for fn in (m.report, m.report_transfer):
        with pytest.raises(ValueError):
            fn(A)


def test_the_transfer_report_calls_a_measurable_target_measurable():
    m = _mod()
    text = m.report_transfer(m.analyse(
        _result(_spread(30, 0.70), shift="motif", outcome="confirmed",
                rho=0.3, p=0.001)))
    assert "difference between a result and a dead test" in text
    assert "never rose above chance" not in text


def test_the_transfer_report_does_not_call_a_dead_target_alive():
    """Same generator, a target at chance: the sentence must change."""
    m = _mod()
    text = m.report_transfer(m.analyse(
        _result(_spread(25, 0.44), shift="motif", outcome="confirmed",
                rho=0.3, p=0.001)))
    assert "difference between a result and a dead test" not in text
    assert "too few arms to read as a measurement" in text


def test_the_transfer_report_names_the_observed_direction():
    m = _mod()
    pos = m.report_transfer(m.analyse(
        _result(_spread(30, 0.70), shift="motif", rho=0.3, p=0.001)))
    neg = m.report_transfer(m.analyse(
        _result(_spread(30, 0.70), shift="motif", rho=-0.3, p=1.0)))
    assert "observed coefficient is positive" in pos
    assert "observed coefficient is negative" in neg


def test_the_transfer_report_only_claims_survival_when_centring_survives():
    """The backbone verdict is a branch on the centred p and sign, not prose."""
    m = _mod()
    import json as _json
    A = m.analyse(_json.loads(
        (REPO / "results" / "preregistered_test_synthetic.json").read_text())
    ) if (REPO / "results" / "preregistered_test_synthetic.json").exists() else None
    if A is None:
        pytest.skip("the synthetic transfer run has not landed")
    text = m.report_transfer(A)
    survives = (A["backbone"]["centred_p"] < 0.05
                and A["backbone"]["centred_rho"] * A["registered_rho"] > 0)
    if survives:
        assert "survives centring with the same sign" in text
    else:
        assert "does not survive centring" in text


def test_the_transfer_report_keeps_the_synthetic_caveat():
    m = _mod()
    text = m.report_transfer(m.analyse(
        _result(_spread(30, 0.70), shift="motif", outcome="confirmed",
                rho=0.3, p=0.001)))
    assert "not chemistry" in text
    assert "transport" in text
    assert "weak" in text


def test_the_committed_transfer_note_matches_the_committed_result():
    import json as _json
    m = _mod()
    res = REPO / "results" / "preregistered_test_synthetic.json"
    note = REPO / "results" / "POSTHOC_synthetic_transfer.md"
    if not res.exists() or not note.exists():
        pytest.skip("the synthetic transfer run has not landed")
    fresh = m.report_transfer(m.analyse(_json.loads(res.read_text())))
    assert fresh.strip() == note.read_text().strip()
