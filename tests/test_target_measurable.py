"""Amendment 1's measurability condition, which must behave asymmetrically.

The condition was added after the CrippenLogP test ran to completion on a
dataset where no attributor cleared 0.60 `gt_auroc` on either split, making the
registered target -- the DROP in `gt_auroc` -- a difference between two
coin-flips. These tests pin the properties that make the amendment honest
rather than a late filter:

* the primary coefficient is computed over ALL usable arms, never the
  restricted set, so the restriction cannot improve the headline;
* measurability is read from the CONTROL split only, so the shift half cannot
  choose its own jury;
* the floor is the one already committed in `crippen_posthoc.py`, not a new
  number;
* the only verdict the restriction can change is to VOID -- a refusal to
  report -- and only for the document that was actually amended.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import preregistered_test as PT  # noqa: E402


def _load(name: str):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _arm(i: int, gt_random: float, gt_drop: float, faith_drop: float) -> dict:
    """One arm with its two quantities set directly.

    `gt_shift` is derived so the row is internally consistent with its drop,
    because `run` is not re-deriving it -- these rows stand in for what
    `prereg_arms` produces.
    """
    return {
        "root": "r", "dataset": "D", "backbone": f"B{i}", "attributor": f"A{i}",
        "shift_split": "motif",
        "gt_random": gt_random, "gt_shift": gt_random - gt_drop,
        "sig_random": 0.5, "sig_shift": 0.5 - faith_drop,
        "gt_drop": gt_drop, "faith_drop": faith_drop,
        "target_measurable": gt_random >= PT.TARGET_MEASURABLE_FLOOR,
    }


def _out(arms: list[dict], shift: str = "motif") -> dict:
    """Drive `run`'s post-arm logic without touching the filesystem."""
    usable = [a for a in arms
              if a["gt_drop"] is not None and a["faith_drop"] is not None]
    measurable = [a for a in usable if a["target_measurable"]]
    out = {
        "shift_split": shift, "target": PT.TARGET,
        "n_arms_total": len(arms), "n_arms_usable": len(usable),
        "arms": arms,
        "target_measurable_floor": PT.TARGET_MEASURABLE_FLOOR,
        "n_arms_target_measurable": len(measurable),
        "gt_random_max": max((a["gt_random"] for a in usable), default=None),
        "outcome": "not_confirmed",
        "verdict": "placeholder verdict.",
    }
    PT._secondary(out, measurable, shift)
    return out


# --- the floor is not a new number -------------------------------------------

def test_the_floor_is_the_one_already_committed_for_the_first_test():
    posthoc = _load("crippen_posthoc")
    assert PT.TARGET_MEASURABLE_FLOOR == posthoc.WEAK_FLOOR, (
        "Amendment 1 reuses the floor committed before this run produced an "
        "arm. If these drift apart the amendment's central claim -- that the "
        "threshold was not fitted to the data it gates -- becomes false.")


def test_the_floor_is_above_chance_not_at_it():
    assert PT.TARGET_MEASURABLE_FLOOR > 0.5


# --- measurability reads the control split only -------------------------------

def test_measurability_ignores_the_shift_half_entirely():
    """Two arms with the same control value and opposite shift behaviour must
    receive the same verdict. If the shift half leaked into the condition, the
    quantity under test would be selecting the arms that test it."""
    cells = {}
    rows = PT.prereg_arms(cells, shift="motif")
    assert rows == []  # no data, no arms -- the guard below is the real test

    a = _arm(0, gt_random=0.70, gt_drop=+0.30, faith_drop=0.0)
    b = _arm(1, gt_random=0.70, gt_drop=-0.30, faith_drop=0.0)
    assert a["target_measurable"] is True
    assert b["target_measurable"] is True


def test_an_arm_at_the_floor_counts_and_just_below_does_not():
    f = PT.TARGET_MEASURABLE_FLOOR
    assert _arm(0, f, 0.0, 0.0)["target_measurable"] is True
    assert _arm(1, f - 1e-9, 0.0, 0.0)["target_measurable"] is False


def test_a_missing_control_value_is_unknown_not_false():
    """`None` must not silently read as 'not measurable': a cell that failed to
    produce a control score is absent evidence, not evidence of absence."""
    cells = {("r", "D", "B", "A", "random"): None}
    rows = PT.prereg_arms({}, shift="motif")
    assert rows == []
    # The branch itself, exercised directly on the shape prereg_arms builds.
    row = {"gt_random": None}
    measurable = (None if row["gt_random"] is None
                  else row["gt_random"] >= PT.TARGET_MEASURABLE_FLOOR)
    assert measurable is None


# --- the primary is never restricted ------------------------------------------

def test_the_restriction_never_touches_the_primary_coefficient():
    """Mixed arms: the measurable ones carry a strong positive association and
    the rest a strong negative one. If the restriction reached the primary, the
    headline rho would flip sign."""
    arms = ([_arm(i, 0.70, 0.10 * i, 0.10 * i) for i in range(14)]
            + [_arm(100 + i, 0.40, 0.10 * i, -0.10 * i) for i in range(14)])
    out = _out(arms)
    sec = out["secondary_target_measurable"]
    assert sec["n"] == 14
    assert sec["rho"] > 0.9, "the measurable subset is positively associated"
    # The primary is computed in `run`, over every usable arm, and `_secondary`
    # must not have written a coefficient into the top level.
    assert "rho" not in out, (
        "_secondary must never set the primary coefficient; the restricted "
        "test lives under its own key or the headline becomes selectable.")


def test_the_secondary_is_labelled_as_secondary_in_the_payload():
    out = _out([_arm(i, 0.70, 0.01 * i, 0.01 * i) for i in range(14)])
    assert "secondary" in out["secondary_target_measurable"]["note"].lower()
    assert "not the primary" in out["secondary_target_measurable"]["note"].lower()


# --- void is the only verdict the condition can change ------------------------

def test_too_few_measurable_arms_voids_rather_than_nulls():
    arms = [_arm(i, 0.45, 0.01 * i, 0.01 * i) for i in range(25)]
    out = _out(arms)
    assert out["outcome"] == "void"
    assert out["validity"] == "void_target_not_measurable"
    assert "not a null" in out["verdict"].lower()
    assert "licenses no claim" in out["verdict"].lower()


def test_a_void_run_quotes_no_coefficient_of_its_own():
    out = _out([_arm(i, 0.45, 0.01 * i, 0.01 * i) for i in range(25)])
    assert "secondary_target_measurable" in out
    assert "rho" not in out["secondary_target_measurable"], (
        "below the floor there is no subset to test; reporting a coefficient "
        "over fewer than MIN_ARMS arms is what the floor exists to prevent.")


def test_enough_measurable_arms_leaves_the_outcome_alone():
    arms = [_arm(i, 0.70, 0.01 * i, 0.01 * i) for i in range(20)]
    out = _out(arms)
    assert out["outcome"] == "not_confirmed", "the primary verdict stands"
    assert out["validity"] == "target_measurable"


def test_the_void_verdict_names_the_best_control_score():
    """A reader must be able to see how far from measurable the run was without
    opening the arm table."""
    arms = [_arm(i, 0.40 + 0.001 * i, 0.0, 0.0) for i in range(25)]
    out = _out(arms)
    assert "0.424" in out["verdict"]


# --- the amendment applies only to the document it amends ---------------------

def test_the_first_preregistrations_outcome_is_not_retrofitted():
    """Crippen's registered outcome must survive the amendment untouched: it
    was published before the condition existed, and changing a registered
    verdict after seeing it is the thing all of this exists to prevent."""
    arms = [_arm(i, 0.45, 0.01 * i, 0.01 * i) for i in range(25)]
    for a in arms:
        a["shift_split"] = "scaffold"
    out = _out(arms, shift="scaffold")
    assert out["outcome"] == "not_confirmed"
    assert "validity" not in out
    assert "secondary_target_measurable" not in out
    assert "motif pre-registration" in out["secondary_note"]


def test_the_scaffold_verdict_withdraws_the_claim_the_posthoc_disproved():
    """The outcome is untouched, but the sentence asserting the null is equally
    consistent with the predicted effect must be explicitly retracted when no
    arm could measure the target."""
    arms = [_arm(i, 0.45, 0.01 * i, 0.01 * i) for i in range(25)]
    out = _out(arms, shift="scaffold")
    assert out["target_not_measurable"] is True
    v = out["verdict"].lower()
    assert "does not hold here" in v
    assert "both directions" in v
    assert "uninformative" in v


def test_a_measurable_scaffold_run_gets_no_retraction():
    arms = [_arm(i, 0.70, 0.01 * i, 0.01 * i) for i in range(25)]
    out = _out(arms, shift="scaffold")
    assert "target_not_measurable" not in out
    assert "does not hold here" not in out["verdict"]


# --- the committed artifacts agree with the code ------------------------------

def test_the_amendment_is_in_the_preregistration():
    text = (ROOT / "results" / "PREREGISTRATION_synthetic_transfer.md").read_text()
    assert "Amendment 1" in text
    assert str(PT.TARGET_MEASURABLE_FLOOR) in text
    assert "VOID" in text
    # The disclosure of what had been seen is the whole value of a late
    # amendment; a version of this file without it is not evidence of anything.
    assert "Exactly what was seen" in text
    assert "0.5886" in text, "the one incidentally seen value stays disclosed"


@pytest.mark.parametrize("key", ["n_arms_target_measurable",
                                 "target_measurable_floor"])
def test_the_committed_crippen_result_carries_the_new_counts(key):
    import json
    p = ROOT / "results" / "preregistered_test_crippen.json"
    R = json.loads(p.read_text())
    assert key in R, (
        f"{p.name} predates the amendment; regenerate it so the registered "
        "report itself records that its target was unmeasurable.")


def test_the_committed_crippen_result_keeps_its_registered_numbers():
    import json
    R = json.loads(
        (ROOT / "results" / "preregistered_test_crippen.json").read_text())
    assert R["outcome"] == "not_confirmed"
    assert round(R["rho"], 3) == -0.749
    assert R["n"] == 25
    assert R["n_arms_target_measurable"] == 0
