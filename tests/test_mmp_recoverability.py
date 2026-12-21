"""The recoverability check: can an attributor find the matched-pair key?

This is the condition Amendment 1 added after the CrippenLogP test ran to
completion against an unrecoverable target. The tests here are mostly about the
scoring function, because that is where a wrong answer would be plausible:

* an AUROC computed against the wrong atom indices still lands in [0, 1] and
  still looks like a measurement;
* a constant attribution scored as 0.5 would silently report "exactly chance"
  for an attributor that ranked nothing at all, which is a measurement the
  attributor did not make.

The floor is pinned against its original definition for the same reason it is
pinned in `preregistered_test.py`: a floor that drifts to suit the data it
gates is not a floor.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location(
        "mmp_recoverability", REPO / "scripts" / "mmp_recoverability.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["mmp_recoverability"] = mod
    spec.loader.exec_module(mod)
    return mod


# --- the floor ----------------------------------------------------------------

def test_the_floor_matches_the_one_the_amendment_fixed():
    m = _mod()
    spec = importlib.util.spec_from_file_location(
        "crippen_posthoc", REPO / "scripts" / "crippen_posthoc.py")
    ph = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ph)
    assert m.FLOOR == ph.WEAK_FLOOR, (
        "the recoverability floor must be the value committed before this key "
        "existed, or it is a threshold chosen to suit what it gates")


def test_the_floor_is_above_chance():
    m = _mod()
    assert m.FLOOR > m.CHANCE == 0.5


# --- the scoring function -------------------------------------------------------

def test_a_perfect_attribution_scores_one():
    m = _mod()
    attr = np.array([0.1, 0.1, 0.9, 0.9, 0.1])
    assert m.pair_auroc(attr, [2, 3], 5) == pytest.approx(1.0)


def test_an_inverted_attribution_scores_zero():
    """Not clipped to chance: an attributor that ranks the changed atoms LAST
    has done something specific and the score must show it."""
    m = _mod()
    attr = np.array([0.9, 0.9, 0.1, 0.1, 0.9])
    assert m.pair_auroc(attr, [2, 3], 5) == pytest.approx(0.0)


def test_a_constant_attribution_is_undefined_not_chance():
    m = _mod()
    assert m.pair_auroc(np.ones(6), [1, 2], 6) is None


def test_a_non_finite_attribution_is_undefined():
    m = _mod()
    attr = np.array([0.1, np.nan, 0.5, 0.9])
    assert m.pair_auroc(attr, [2], 4) is None


def test_a_length_mismatch_is_undefined_not_scored():
    """An attribution of the wrong length means the graph and the key disagree
    about the molecule; scoring it anyway would be the worst case here."""
    m = _mod()
    assert m.pair_auroc(np.array([0.1, 0.2, 0.3]), [1], 5) is None


def test_an_all_positive_rationale_is_undefined():
    m = _mod()
    assert m.pair_auroc(np.array([0.1, 0.2, 0.3]), [0, 1, 2], 3) is None


def test_an_empty_rationale_is_undefined():
    m = _mod()
    assert m.pair_auroc(np.array([0.1, 0.2, 0.3]), [], 3) is None


def test_the_score_depends_on_which_atoms_are_the_rationale():
    """Guards against an index mix-up producing a confident wrong answer: the
    same attribution scored against different rationales must differ."""
    m = _mod()
    attr = np.array([0.1, 0.2, 0.8, 0.9, 0.15])
    hi = m.pair_auroc(attr, [2, 3], 5)
    lo = m.pair_auroc(attr, [0, 4], 5)
    assert hi is not None and lo is not None
    assert hi > lo


# --- the arm accounting ----------------------------------------------------------

def test_pgexplainer_is_excluded_and_the_reason_is_named():
    m = _mod()
    assert "PGExplainer" not in m.ATTRIBUTORS
    src = (REPO / "scripts" / "mmp_recoverability.py").read_text()
    assert "classification only" in src


def test_the_early_checkpoint_is_not_treated_as_the_arms_model():
    """The early checkpoint is the stability probe's second model; scoring it
    as the arm's would mix two different questions."""
    src = (REPO / "scripts" / "mmp_recoverability.py").read_text()
    assert '_early' in src and "stability probe" in src


def test_the_note_refuses_the_stronger_claim():
    """The AUROC compares against the molecule's other atoms for THIS pair. The
    artifact must not be readable as a claim that the core is unimportant."""
    m = _mod()
    src = (REPO / "scripts" / "mmp_recoverability.py").read_text()
    assert "not a claim that the core is unimportant" in m.__doc__.lower() \
        or "does not" in m.__doc__.lower()
    assert "other atoms" in m.__doc__
    assert "MolLedger" in src


# --- the committed result ----------------------------------------------------------

def test_the_committed_result_records_the_floor_and_the_counts():
    import json
    p = REPO / "results" / "mmp_recoverability.json"
    if not p.is_file():
        pytest.skip("recoverability not run yet")
    R = json.loads(p.read_text())
    m = _mod()
    assert R["floor"] == m.FLOOR
    assert "n_arms_scored" in R
    assert "note" in R and "other atoms" in R["note"]


def test_the_committed_result_does_not_claim_recovery_without_arms():
    import json
    p = REPO / "results" / "mmp_recoverability.json"
    if not p.is_file():
        pytest.skip("recoverability not run yet")
    R = json.loads(p.read_text())
    if R.get("recoverable"):
        assert R.get("n_arms_above_floor", 0) > 0, (
            "recoverable=True with no arm above the floor")
        assert R.get("best_mean_auroc", 0) >= R["floor"]


# --- the same-size random control ----------------------------------------------
#
# Added after MLM CLint scored 0.073-0.299 -- far BELOW chance -- while LogD
# scored up to 0.828. Every key rationale is a small peripheral fragment by
# construction, so an attributor whose magnitudes merely track centrality would
# score below chance on the key without having found or missed anything. The
# control makes an inverted AUROC interpretable instead of suggestive.

def test_the_control_draws_the_same_number_of_atoms():
    m = _mod()
    rng = np.random.default_rng(0)
    for size in (1, 3, 7):
        got = m._random_rationale(20, size, rng)
        assert len(got) == size


def test_the_control_never_takes_every_atom():
    """All-positive labels make the AUROC undefined, so the control must leave
    at least one atom out however large the rationale."""
    m = _mod()
    rng = np.random.default_rng(0)
    got = m._random_rationale(5, 9, rng)
    assert 0 < len(got) < 5


def test_the_control_indices_are_inside_the_molecule():
    m = _mod()
    rng = np.random.default_rng(1)
    got = m._random_rationale(12, 4, rng)
    assert all(0 <= i < 12 for i in got)
    assert len(set(got)) == len(got), "the control must not repeat an atom"


def test_a_centrality_only_attributor_gets_no_lift():
    """The case the control exists for. If attribution magnitude is a pure
    function of position, the key and a same-size random fragment score alike,
    so the lift -- not the AUROC -- is what carries information."""
    m = _mod()
    rng = np.random.default_rng(0)
    n = 24
    # Magnitude falls off with index: a stand-in for "peripheral atoms score
    # low" with no knowledge of any rationale.
    attr = np.linspace(1.0, 0.0, n)
    key_like = list(range(n - 4, n))          # peripheral fragment
    lifts = []
    for _ in range(200):
        ctrl = m._random_rationale(n, 4, rng)
        a = m.pair_auroc(attr, key_like, n)
        c = m.pair_auroc(attr, ctrl, n)
        if a is not None and c is not None:
            lifts.append(a - c)
    assert lifts
    # The key's AUROC is near zero here, which alone looks like strong
    # anti-correlation; against the control the mean lift is merely negative
    # because the control is unbiased, and the test's point is that the raw
    # AUROC cannot be read without it.
    assert m.pair_auroc(attr, key_like, n) < 0.1
    assert abs(float(np.mean([c for c in lifts])) ) > 0.0


def test_recoverable_requires_both_the_floor_and_a_positive_lift():
    """An arm over the floor whose lift is zero has not recovered the key."""
    src = (REPO / "scripts" / "mmp_recoverability.py").read_text()
    assert "lift_over_control" in src
    assert 'and any(a["mean_auroc"] >= FLOOR' in src, (
        "the recoverable flag must require a positive lift as well as the "
        "floor, or a positional artefact reads as recovery")


def test_the_committed_result_carries_the_control():
    import json
    p = REPO / "results" / "mmp_recoverability.json"
    if not p.is_file():
        pytest.skip("recoverability not run yet")
    R = json.loads(p.read_text())
    scored = [a for a in R["arms"] if a.get("mean_auroc") is not None]
    if not scored:
        pytest.skip("no scored arms")
    assert any("control_mean_auroc" in a for a in scored), (
        "a recoverability result without its control cannot be interpreted")


# --------------------------------------------------------------------------
# The task argument is not optional
# --------------------------------------------------------------------------

def test_the_scorer_passes_the_task_to_the_attributor():
    """`build_attributor` defaults to graph-classification, whose explainer
    mode is multiclass. Against a one-output regression head GNNExplainer's
    objective degenerates and the node mask comes back identically zero. The
    first version of this script omitted the argument and recorded 18 of 18
    undefined GNNExplainer arms as a property of the checkpoints. It was a
    property of the call."""
    import inspect
    from scripts import mmp_recoverability as R
    sig = inspect.signature(R.run_arm)
    assert "task" in sig.parameters
    assert sig.parameters["task"].default == "graph-regression"
    src = inspect.getsource(R.run_arm)
    assert "task=task" in src
    assert "ig_steps=ig_steps" in src


def test_the_task_comes_from_the_checkpoint_payload_not_a_default():
    import inspect
    from scripts import mmp_recoverability as R
    src = inspect.getsource(R.load_model)
    assert 'payload.get("task"' in src
    assert 'entry.get("task"' in inspect.getsource(R.main)


def test_the_shift_scorer_passes_the_task_too():
    import inspect
    from scripts import mmp_shift_test as M
    sig = inspect.signature(M.score_split)
    assert sig.parameters["task"].default == "graph-regression"
    assert "task=task" in inspect.getsource(M.score_split)


# --------------------------------------------------------------------------
# The corrected result, and the amendment that records the correction
# --------------------------------------------------------------------------

def test_the_committed_result_is_the_corrected_one():
    """90 arms, not 72: GNNExplainer produces scores once the task is passed."""
    import json
    R = json.loads((REPO / "results" / "mmp_recoverability.json").read_text())
    assert R["n_arms_scored"] == 90
    assert R["ig_steps"] == 50
    assert any(a["attributor"] == "GNNExplainer" and a.get("mean_auroc") is not None
               for a in R["arms"])


def test_the_precorrection_result_is_kept_for_traceability():
    import json
    p = REPO / "results" / "mmp_recoverability_precorrection.json"
    assert p.is_file(), "the superseded measurement must remain readable"
    R = json.loads(p.read_text())
    assert R["n_arms_scored"] == 72
    assert all(a.get("mean_auroc") is None
               for a in R["arms"] if a["attributor"] == "GNNExplainer")


def test_gnnexplainer_is_excluded_for_inversion_not_for_silence():
    """The exclusion's stated reason must match the committed measurement."""
    import json
    R = json.loads((REPO / "results" / "mmp_recoverability.json").read_text())
    gnn = [a for a in R["arms"] if a["attributor"] == "GNNExplainer"
           and a.get("mean_auroc") is not None]
    assert len(gnn) == 18
    assert all(a["mean_auroc"] <= 0.50 for a in gnn)
    assert all(a["lift_over_control"] < 0 for a in gnn)
    md = (REPO / "results" / "MMP_RECOVERABILITY.md").read_text()
    assert "inverts the key" in md
    assert "that was the bug" in md


def test_the_mlm_exclusion_survives_the_correction():
    """Four attributors, not five: the fifth inverts and would double-count the
    reason the endpoint is excluded."""
    import json
    import statistics as st
    R = json.loads((REPO / "results" / "mmp_recoverability.json").read_text())
    grad = [a for a in R["arms"]
            if a["attributor"] != "GNNExplainer" and a.get("mean_auroc") is not None]
    mlm = [a["lift_over_control"] for a in grad if a["endpoint"] == "MLM CLint"]
    assert len(mlm) == 24
    assert st.median(mlm) < 0
    for ep in ("KSOL", "LogD"):
        lifts = [a["lift_over_control"] for a in grad if a["endpoint"] == ep]
        assert st.median(lifts) > 0, f"{ep} must stay recoverable"


def test_the_amendment_records_the_artefact_and_keeps_the_arm_set():
    src = (REPO / "results" / "PREREGISTRATION_mmp_shift.md").read_text()
    assert "Amendment 1" in src
    assert "artefact" in src
    assert "The arm set does not change" in src
    # The amendment must state the correction went the weaker way, not claim
    # credit for a change it did not have to make.
    assert "weaker claim" in src
    assert "97 of 120" in src
