"""The third pre-registered test must execute its document, not resemble it.

`results/PREREGISTRATION_mmp_shift.md` fixes a signal, a candidate, a target, a
unit, a direction, a threshold, an arm count and a validity gate. These tests
pin each of those to the code, and pin the three ways the two earlier tests went
wrong: a narrative that does not branch on the value it describes, a
measurability condition that lets the shift half decide which arms test it, and
a null reported as an absence when the gate never established that the target
was measurable at all.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from scripts import mmp_shift_test as M
from scripts import mmp_recoverability as R

PREREG = Path("results/PREREGISTRATION_mmp_shift.md")


# --------------------------------------------------------------------------
# The registered constants
# --------------------------------------------------------------------------

def test_the_signal_is_the_one_the_document_fixed():
    assert M.SIGNAL == "fidelity_ratio"


def test_the_candidate_is_the_one_the_document_fixed():
    assert M.CANDIDATE == "faith_drop_only"


def test_the_floor_is_the_floor_the_earlier_documents_committed():
    """Not a new number. If these drift the floor was fitted to this key."""
    from scripts.crippen_posthoc import WEAK_FLOOR
    assert M.FLOOR == R.FLOOR == WEAK_FLOOR == 0.60


def test_alpha_and_the_arm_floor_match_the_document():
    assert M.ALPHA == 0.05
    assert M.MIN_ARMS == 12
    assert M.MIN_MEASURABLE_PER_ENDPOINT == 12


def test_the_control_split_is_random_and_the_shift_split_is_scaffold():
    assert M.CONTROL_SPLIT == "random"
    assert M.SHIFT_SPLIT == "scaffold"


def test_the_pair_budget_matches_the_recoverability_check():
    """60 pairs per arm, so the target and the recoverability numbers are
    measurements of comparable size rather than two different budgets."""
    A = json.loads(Path("results/mmp_recoverability.json").read_text())
    assert M.MAX_PAIRS == A["max_pairs_per_arm"] == 60


def test_the_prereg_is_committed_and_names_this_target():
    src = PREREG.read_text()
    assert "pair-level key AUROC" in src
    assert "fidelity_ratio" in src
    assert "MLM CLint is excluded" in src


# --------------------------------------------------------------------------
# The target is the same quantity the recoverability check measured
# --------------------------------------------------------------------------

def test_the_scorer_reuses_the_recoverability_metric_rather_than_copying_it():
    """A second implementation of pair AUROC could drift from the one the
    pre-registration names. The names must be the same objects."""
    assert M.pair_auroc is R.pair_auroc
    assert M._random_rationale is R._random_rationale


def test_a_perfect_ranking_scores_one_and_an_inverted_one_scores_zero():
    attr = np.array([9.0, 8.0, 1.0, 0.0])
    assert M.pair_auroc(attr, [0, 1], 4) == pytest.approx(1.0)
    assert M.pair_auroc(attr, [2, 3], 4) == pytest.approx(0.0)


def test_a_constant_attribution_is_undefined_not_half():
    assert M.pair_auroc(np.zeros(5), [0], 5) is None


# --------------------------------------------------------------------------
# The drop, and its direction
# --------------------------------------------------------------------------

def _arm(**kw):
    row = {"endpoint": "KSOL", "dataset": "OpenADMET-KSOL",
           "backbone": "GINE", "attributor": "Saliency",
           "auroc_random": 0.70, "auroc_scaffold": 0.60,
           "control_random": 0.50, "control_scaffold": 0.50,
           "fidelity_random": 0.40, "fidelity_scaffold": 0.30,
           "n_random": 100, "n_scaffold": 100,
           "n_undefined_random": 0, "n_undefined_scaffold": 0,
           "n_seeds_random": 3, "n_seeds_scaffold": 3, "errors": []}
    row.update(kw)
    row["target_drop"] = (
        None if row["auroc_random"] is None or row["auroc_scaffold"] is None
        else row["auroc_random"] - row["auroc_scaffold"])
    row[M.CANDIDATE] = (
        None if row["fidelity_random"] is None or row["fidelity_scaffold"] is None
        else row["fidelity_random"] - row["fidelity_scaffold"])
    row["control_lift_random"] = (
        None if row["auroc_random"] is None or row["control_random"] is None
        else row["auroc_random"] - row["control_random"])
    row["target_measurable"] = (
        None if row["auroc_random"] is None else row["auroc_random"] >= M.FLOOR)
    row["usable"] = (row["target_drop"] is not None
                     and row[M.CANDIDATE] is not None)
    if "_measurable_override" in kw:
        row["target_measurable"] = kw["_measurable_override"]
    return row


def test_the_drop_is_control_minus_shift_so_degradation_is_positive():
    a = _arm(auroc_random=0.80, auroc_scaffold=0.55)
    assert a["target_drop"] == pytest.approx(0.25)


def test_an_arm_that_improves_under_shift_has_a_negative_drop():
    a = _arm(auroc_random=0.55, auroc_scaffold=0.80)
    assert a["target_drop"] < 0


def test_an_arm_missing_either_split_is_not_usable():
    assert _arm(auroc_scaffold=None)["usable"] is False
    assert _arm(fidelity_random=None)["usable"] is False


# --------------------------------------------------------------------------
# Measurability reads the control split only
# --------------------------------------------------------------------------

def test_measurability_reads_the_control_split_and_ignores_the_shift_split():
    """Letting the shift half decide which arms test it would let the quantity
    under test pick its own jury. Amendment 1 exists to stop that."""
    high_control = _arm(auroc_random=0.90, auroc_scaffold=0.10)
    low_control = _arm(auroc_random=0.10, auroc_scaffold=0.90)
    assert high_control["target_measurable"] is True
    assert low_control["target_measurable"] is False


def test_an_arm_exactly_on_the_floor_is_measurable():
    assert _arm(auroc_random=M.FLOOR)["target_measurable"] is True


# --------------------------------------------------------------------------
# The validity gate
# --------------------------------------------------------------------------

def _arms(n, endpoint="KSOL", **kw):
    return [_arm(endpoint=endpoint, attributor=f"A{i}", **kw)
            for i in range(n)]


def test_the_gate_is_evaluated_per_endpoint_and_one_failure_fails_it():
    arms = _arms(12, "KSOL") + _arms(12, "LogD", auroc_random=0.10)
    g = M._gate(arms)
    assert g["per_endpoint"]["KSOL"]["passes"] is True
    assert g["per_endpoint"]["LogD"]["passes"] is False
    assert g["passes"] is False


def test_too_few_measurable_arms_on_one_endpoint_fails_the_gate():
    arms = _arms(11, "KSOL")
    g = M._gate(arms)
    assert g["per_endpoint"]["KSOL"]["n_target_measurable"] == 11
    assert g["per_endpoint"]["KSOL"]["passes_measurable"] is False


def test_a_high_auroc_that_does_not_beat_its_control_fails_the_gate():
    """An AUROC above the floor whose same-size random control is just as high
    is a statement about where attribution mass sits, not about the key."""
    arms = _arms(12, "KSOL", control_random=0.70)
    g = M._gate(arms)
    assert g["per_endpoint"]["KSOL"]["passes_measurable"] is True
    assert g["per_endpoint"]["KSOL"]["passes_control_lift"] is False
    assert g["passes"] is False


def test_an_arm_missing_a_split_fails_the_both_splits_condition():
    arms = _arms(12, "KSOL") + [_arm(endpoint="KSOL", auroc_scaffold=None)]
    g = M._gate(arms)
    assert g["per_endpoint"]["KSOL"]["passes_both_splits"] is False


def test_an_empty_arm_list_does_not_pass_the_gate_by_vacuity():
    assert M._gate([])["passes"] is False


# --------------------------------------------------------------------------
# The outcome, and what each outcome is allowed to say
# --------------------------------------------------------------------------

def _meta():
    return {"run": "/x", "landed": "/y", "key": "/z", "config": "/c",
            "max_pairs_per_arm": M.MAX_PAIRS, "seeds": [0, 1, 2]}


def _correlated(n, endpoint="KSOL", sign=1.0, drop=0.0):
    out = []
    for i in range(n):
        f = 0.01 * i
        out.append(_arm(endpoint=endpoint, attributor=f"A{i}",
                        fidelity_random=0.4 + f, fidelity_scaffold=0.4,
                        auroc_random=0.70,
                        auroc_scaffold=0.70 - sign * f - drop))
    return out


def test_fewer_than_twelve_usable_arms_quotes_no_coefficient():
    A = M.analyse(_correlated(8), _meta())
    assert A["outcome"] == "underpowered_not_tested"
    assert "rho" not in A
    v = M._verdict(A).replace("\n", " ")
    assert "UNDERPOWERED, NOT TESTED" in v
    assert "None is quoted" in v


def test_a_positive_relationship_that_clears_the_gate_is_confirmed():
    A = M.analyse(_correlated(14, "KSOL") + _correlated(14, "LogD"), _meta())
    assert A["validity_gate"]["passes"] is True
    assert A["rho"] > 0
    assert A["outcome"] == "confirmed"
    assert "CONFIRMED" in M._verdict(A)


def test_a_negative_relationship_is_not_confirmed_and_says_so_weakly():
    A = M.analyse(_correlated(14, "KSOL", sign=-1.0)
                  + _correlated(14, "LogD", sign=-1.0), _meta())
    assert A["rho"] < 0
    assert A["outcome"] == "not_confirmed"
    v = M._verdict(A)
    assert "NOT CONFIRMED" in v
    assert "not evidence that\nthe effect is absent" in v or \
        "not evidence that the effect is absent" in v.replace("\n", " ")


def test_a_null_does_not_withdraw_the_synthetic_confirmation():
    """Fixed in advance by the document, so the verdict must say it."""
    A = M.analyse(_correlated(14, "KSOL", sign=-1.0)
                  + _correlated(14, "LogD", sign=-1.0), _meta())
    assert "synthetic" in M._verdict(A)


def test_a_failed_gate_is_void_not_null_even_with_a_positive_coefficient():
    """The CrippenLogP lesson. A coefficient over an unmeasurable target is
    uninformative in both directions -- it is not a null result."""
    arms = (_correlated(14, "KSOL") + _correlated(14, "LogD"))
    for a in arms:
        if a["endpoint"] == "LogD":
            a["target_measurable"] = False
    A = M.analyse(arms, _meta())
    assert A["outcome"] == "void"
    v = M._verdict(A)
    assert "VOID" in v and "LogD" in v
    assert "uninformative in both directions" in v


def test_the_one_tailed_p_is_positive_direction_only():
    pos = M.analyse(_correlated(14, "KSOL") + _correlated(14, "LogD"), _meta())
    neg = M.analyse(_correlated(14, "KSOL", sign=-1.0)
                    + _correlated(14, "LogD", sign=-1.0), _meta())
    assert pos["p_one_tailed"] < 0.5
    assert neg["p_one_tailed"] > 0.5
    assert pos["p_one_tailed"] == pytest.approx(pos["p_two_tailed"] / 2)


def test_rank_variance_is_rho_squared_not_a_hand_typed_percentage():
    A = M.analyse(_correlated(14, "KSOL") + _correlated(14, "LogD"), _meta())
    assert A["rank_variance_explained"] == pytest.approx(A["rho"] ** 2)


# --------------------------------------------------------------------------
# The narrative branches on values
# --------------------------------------------------------------------------

def test_the_verdict_quotes_the_coefficient_it_was_given():
    A = M.analyse(_correlated(14, "KSOL") + _correlated(14, "LogD"), _meta())
    assert f"{A['rho']:+.3f}" in M._verdict(A)
    assert f"n = {A['n']}" in M._verdict(A)


def test_the_verdict_never_calls_a_confirmed_result_a_failure_to_replicate():
    A = M.analyse(_correlated(14, "KSOL") + _correlated(14, "LogD"), _meta())
    assert "failure to replicate" not in M._verdict(A)


def test_the_verdict_never_calls_a_null_a_confirmation():
    A = M.analyse(_correlated(14, "KSOL", sign=-1.0)
                  + _correlated(14, "LogD", sign=-1.0), _meta())
    assert "CONFIRMED" not in M._verdict(A).replace("NOT CONFIRMED", "")


def test_the_report_names_the_measured_exclusions_rather_than_dropping_them():
    A = M.analyse(_correlated(14, "KSOL") + _correlated(14, "LogD"), _meta())
    md = M.report(A)
    assert "MLM CLint" in md and "-0.050" in md
    assert "GNNExplainer" in md
    assert "measured exclusion" in md


def test_the_report_states_what_the_key_does_not_license():
    A = M.analyse(_correlated(14, "KSOL") + _correlated(14, "LogD"), _meta())
    md = M.report(A)
    assert "caused one measured difference" in md


# --------------------------------------------------------------------------
# Checkpoint identity
# --------------------------------------------------------------------------

def test_the_scorer_derives_the_checkpoint_name_and_never_retrains():
    """Searching the directory mixes the two splits -- the exact defect the
    pre-registration discloses in the recoverability check. Training here would
    produce a model the audited cells never saw."""
    src = Path("scripts/mmp_shift_test.py").read_text()
    assert "hash_config" in src
    assert "split_digest" in src
    assert "MODEL_SELECTION_VERSION" in src
    assert "train_model" not in src


def test_the_scorer_takes_the_head_width_from_the_checkpoint_payload():
    """The regression head is 1-wide; cfg["task"] defaults to classification
    and every load failed on a size mismatch until this was fixed."""
    src = Path("scripts/mmp_shift_test.py").read_text()
    assert 'payload.get("task")' in src


def test_the_signal_is_read_from_the_aggregate_mean_not_the_summary_dict():
    src = Path("scripts/mmp_shift_test.py").read_text()
    assert 'entry.get("mean")' in src


def test_landed_fidelity_pools_the_seeds_of_one_cell(tmp_path):
    cell = tmp_path / "D__GINE__Saliency__random"
    for i, v in enumerate([0.2, 0.4, 0.6]):
        d = cell / f"seed-{i}"
        d.mkdir(parents=True)
        (d / "aggregate.json").write_text(json.dumps(
            {M.SIGNAL: {"name": M.SIGNAL, "mean": v, "n": 10}}))
    got = M.landed_fidelity(tmp_path, "D", "GINE", "Saliency", "random")
    assert got["n_seeds"] == 3
    assert got["mean"] == pytest.approx(0.4)


def test_a_missing_cell_yields_no_fidelity_rather_than_zero(tmp_path):
    got = M.landed_fidelity(tmp_path, "D", "GINE", "Saliency", "random")
    assert got["mean"] is None and got["n_seeds"] == 0


# --------------------------------------------------------------------------
# An exclusion is asserted only when it happened
# --------------------------------------------------------------------------

def test_the_report_does_not_claim_an_exclusion_that_did_not_happen():
    """The validation run on MLM CLint alone printed "MLM CLint is absent"
    over a table of MLM CLint arms. Correct table, false sentence -- the same
    defect `crippen_posthoc.report` had. The sentence now branches."""
    arms = _correlated(14, "MLM CLint") + _correlated(14, "LogD")
    md = M.report(M.analyse(arms, _meta()))
    assert "MLM CLint is absent" not in md
    assert "present in these arms" in md
    assert "not the registered test" in md


def test_the_report_claims_the_exclusion_when_it_did_happen():
    arms = _correlated(14, "KSOL") + _correlated(14, "LogD")
    md = M.report(M.analyse(arms, _meta()))
    assert "MLM CLint is absent" in md
    assert "present in these arms" not in md


def test_the_gnnexplainer_sentence_is_also_conditional():
    arms = _correlated(14, "KSOL") + _correlated(14, "LogD")
    for a in arms[:4]:
        a["attributor"] = "GNNExplainer"
    md = M.report(M.analyse(arms, _meta()))
    assert "GNNExplainer is absent" not in md


# --------------------------------------------------------------------------
# Amendment 2: the partial look at the target is disclosed, and changes nothing
# --------------------------------------------------------------------------

def _prereg() -> str:
    return PREREG.read_text()


def test_the_partial_look_at_the_target_is_disclosed():
    src = _prereg()
    assert "Amendment 2" in src
    assert "8 of the 40 arms" in src
    # The values seen must be in the document, not merely described.
    for v in ("0.829", "0.662", "0.615", "0.518", "0.416", "0.508"):
        assert v in src, f"the disclosure must state {v}, not paraphrase it"


def test_the_disclosure_states_the_candidate_was_not_read():
    src = _prereg()
    assert "does **not** touch the candidate" in src
    assert "no coefficient could have been computed" in src


def test_the_floor_is_not_lowered_after_seeing_the_control_split():
    """The whole point. The forecast says LogD may fail the gate at 0.60, and
    the floor stays at 0.60 regardless."""
    assert M.FLOOR == 0.60
    src = _prereg()
    assert "the floor stays at 0.60" in src
    assert "researcher degree of freedom" in src


def test_the_void_forecast_is_recorded_before_the_result():
    src = _prereg()
    assert "may be VOID" in src
    assert "foreseen and accepted at the stated floor" in src
