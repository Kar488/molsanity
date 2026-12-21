"""The split-rule comparison: what it measures, and what it must not claim.

The script answers a review objection with a measurement, so the things worth
pinning are the ones that would let the measurement flatter the answer: the
threshold it judges leakage by, the control it judges against, the datasets it
is allowed to include, and the limits its report has to state.
"""
from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from molsanity.data import splits as S
from scripts import split_rule_comparison as C

RESULT = Path("results/split_rule_comparison.json")
REPORT = Path("results/SPLIT_RULES.md")


# --- what it measures -------------------------------------------------------

def test_the_leakage_threshold_is_the_clustering_cutoff():
    """One threshold for both, so the fingerprint rule is judged by the
    standard it sets. If these drift apart, the rule gets to define a series one
    way and be scored for leakage another way."""
    assert C.NN_THRESHOLD == pytest.approx(1.0 - S.FP_CUTOFF)
    assert C.NN_THRESHOLD == 0.65


def test_random_is_included_as_the_control():
    """Without it, the two grouped rules are only compared with each other and
    there is no scale for 'how much separation is any separation at all'."""
    assert "random" in C.RULES
    assert set(C.RULES) == {"random", "scaffold", "fingerprint"}


def test_only_real_molecules_are_compared():
    """A Murcko scaffold or a Morgan fingerprint of a generated graph is
    meaningless; including such a dataset would produce numbers that look like
    measurements and are not."""
    for bad in ("BA-2Motifs", "SynthMotifs", "SynthMotifsXL", "ShapeGGen",
                "ShapeGGenT0", "ShapeGGenT1", "ShapeGGenT2", "ShapeGGenT3"):
        assert bad not in C.DATASETS, f"{bad} is a generated graph set"
    assert "OpenADMET-KSOL" in C.DATASETS
    assert "ESOL" in C.DATASETS


def test_the_split_fractions_match_the_runs_they_would_feed():
    """The comparison is only informative about the pipeline's folds if it uses
    the pipeline's fractions."""
    cfg = Path("configs/mmp_shift.yaml").read_text()
    assert f"frac_train: {C.FRAC_TRAIN}" in cfg
    assert f"frac_val: {C.FRAC_VAL}" in cfg


def test_nearest_neighbour_is_measured_against_train_only():
    """Against train, not against train+val: val is used for model selection,
    so a val analogue is a different (and lesser) problem, and pooling them
    would understate the training-set leakage this column is about."""
    src = inspect.getsource(C._nn_similarity)
    assert "train_idx" in src and "test_idx" in src
    call = inspect.getsource(C.measure)
    assert "_nn_similarity(fps, sp.train, sp.test)" in call, (
        "the neighbour search must be given train and test, not a pooled fold")


def test_an_unreadable_test_molecule_is_not_scored_as_a_zero():
    """A molecule with no fingerprint has no nearest neighbour. Counting it as
    similarity 0 would make an unparseable dataset look maximally separated."""
    src = inspect.getsource(C._nn_similarity)
    assert "unreadable += 1" in src
    assert "continue" in src


def test_one_failing_rule_does_not_lose_the_dataset():
    src = inspect.getsource(C.measure)
    assert "except Exception" in src
    assert '"error"' in src


# --- what the report must say -----------------------------------------------

def _fake(fp_share, scaf_share, degenerate=False):
    def rule(share, groups=10, grouped=0.5, degen=False):
        return {"n_groups": groups, "frac_grouped": grouped,
                "degenerate": degen, "n_train": 6, "n_val": 1, "n_test": 3,
                "nn_scored": 3, "nn_unscored_unreadable": 0,
                "nn_median": 0.4, "nn_mean": 0.4, "nn_p90": 0.5,
                "frac_test_with_train_analogue": share}
    return {"generated": "x", "nn_threshold": C.NN_THRESHOLD,
            "frac_train": 0.6, "frac_val": 0.1, "seed": 0,
            "rules": list(C.RULES),
            "datasets": [{"dataset": "D", "n_molecules": 10,
                          "task": "graph-regression",
                          "n_unreadable_fingerprints": 0,
                          "rules": {"random": rule(0.9),
                                    "scaffold": rule(scaf_share,
                                                     degen=degenerate),
                                    "fingerprint": rule(fp_share)},
                          "seconds": 1.0}]}


def test_the_report_counts_datasets_rather_than_averaging_shares():
    """Averaging a share over datasets that differ in size by more than an
    order of magnitude gives the largest dataset's answer under a name that
    sounds like everyone's."""
    md = C.report(_fake(0.02, 0.13))
    assert "Counted over 1 datasets" in md
    assert "fingerprint rule leaves fewer" in md


def test_the_report_states_which_rule_won_from_the_values():
    """Branching, not boilerplate: a report that says the same thing whichever
    way the numbers fall is not reporting them."""
    a = C.report(_fake(0.02, 0.13))   # fingerprint separates better
    b = C.report(_fake(0.13, 0.02))   # scaffold separates better
    assert a != b
    assert "| D | -0.110 |" in a or "| D | −0.110 |" in a
    assert "| D | +0.110 |" in b


def test_the_report_names_degenerate_groupings_only_when_there_are_some():
    clean = C.report(_fake(0.02, 0.13, degenerate=False))
    assert "No grouping on any dataset here was degenerate." in clean
    dirty = C.report(_fake(0.02, 0.13, degenerate=True))
    assert "- **D**, `scaffold`" in dirty
    assert "No grouping on any dataset here was degenerate." not in dirty


def test_the_report_refuses_to_claim_an_audit_was_run_across_the_new_split():
    """The measurement is of partitions. Nothing has been attributed across a
    fingerprint split yet, and the report has to say so until something has."""
    md = C.report(_fake(0.02, 0.13))
    assert "No audit cell has been run under the fingerprint split yet" in md
    assert "measures the partitions, not what the attributions do" in md


def test_the_report_carries_the_cutoff_caveats():
    md = C.report(_fake(0.02, 0.13))
    assert "convention, not a fit" in md
    assert "identical" in md and "size-dependent" in md


def test_the_report_does_not_say_harder_means_right():
    md = C.report(_fake(0.02, 0.13))
    assert "A harder test set is not automatically the right test set" in md
    assert "neither is retired" in md


# --- the committed result ----------------------------------------------------

@pytest.mark.skipif(not RESULT.exists(), reason="comparison has not been run")
def test_the_committed_result_was_produced_by_this_script():
    res = json.loads(RESULT.read_text())
    assert res["nn_threshold"] == C.NN_THRESHOLD
    assert res["rules"] == list(C.RULES)
    assert res["frac_train"] == C.FRAC_TRAIN and res["frac_val"] == C.FRAC_VAL
    names = [d["dataset"] for d in res["datasets"]]
    assert names == list(C.DATASETS), (
        "the committed result covers a different dataset list than the script")


@pytest.mark.skipif(not RESULT.exists() or not REPORT.exists(),
                    reason="comparison has not been run")
def test_the_committed_report_is_current():
    res = json.loads(RESULT.read_text())
    assert REPORT.read_text() == C.report(res), (
        "SPLIT_RULES.md is stale; re-run scripts/split_rule_comparison.py")
