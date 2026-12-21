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


def test_there_is_an_independent_check_on_a_different_representation():
    """Without it the comparison scores the fingerprint rule on the quantity it
    optimises, with its own kernel and its own threshold, and a win there means
    nothing. MACCS keys are substructure questions, not circular environments."""
    assert C.MACCS_THRESHOLD == 0.85
    src = inspect.getsource(C._maccs_keys)
    assert "MACCSkeys" in src and "GenMACCSKeys" in src
    # It must not reach for the circular-fingerprint generator at all.
    assert "rdFingerprintGenerator" not in src
    assert "GetMorganGenerator" not in src
    # Both measures are computed for every rule, not only for the new one.
    m = inspect.getsource(C.measure)
    assert "_nn_similarity(maccs, sp.train, sp.test)" in m


def test_the_independent_threshold_is_not_derived_from_the_clustering_one():
    """If MACCS_THRESHOLD were defined as a function of FP_CUTOFF the check
    would inherit the circularity it exists to break."""
    src = inspect.getsource(C)
    head = src.split("MACCS_THRESHOLD = ")[1].split("\n")[0]
    assert "FP_CUTOFF" not in head and "NN_THRESHOLD" not in head
    assert C.MACCS_THRESHOLD != C.NN_THRESHOLD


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

def _rule(share, maccs, groups=10, grouped=0.5, degen=False):
    return {"n_groups": groups, "frac_grouped": grouped,
            "degenerate": degen, "n_train": 6, "n_val": 1, "n_test": 3,
            "nn_scored": 3, "nn_unscored_unreadable": 0,
            "nn_median": 0.4, "nn_mean": 0.4, "nn_p90": 0.5,
            "frac_test_with_train_analogue": share,
            "maccs_scored": 3, "maccs_nn_median": 0.7,
            "frac_test_with_train_analogue_maccs": maccs}


def _fake(fp_share, scaf_share, degenerate=False, fp_maccs=None,
          scaf_maccs=None, n_datasets=1):
    """A result over ``n_datasets`` identical datasets named D1..Dn.

    ``fp_maccs``/``scaf_maccs`` default to the ECFP4 shares so the common case
    needs no extra arguments; pass them to make the independent measure
    disagree with the circular one. ``n_datasets`` matters because the verdict
    is a sign test: one dataset can never reach significance, by design.
    """
    fp_maccs = fp_share if fp_maccs is None else fp_maccs
    scaf_maccs = scaf_share if scaf_maccs is None else scaf_maccs
    names = ["D"] if n_datasets == 1 else [f"D{i+1}" for i in range(n_datasets)]
    return {"generated": "x", "nn_threshold": C.NN_THRESHOLD,
            "maccs_threshold": C.MACCS_THRESHOLD,
            "frac_train": 0.6, "frac_val": 0.1, "seed": 0,
            "rules": list(C.RULES),
            "datasets": [{"dataset": nm, "n_molecules": 10,
                          "task": "graph-regression",
                          "n_unreadable_fingerprints": 0,
                          "rules": {"random": _rule(0.9, 0.9),
                                    "scaffold": _rule(scaf_share, scaf_maccs,
                                                      degen=degenerate),
                                    "fingerprint": _rule(fp_share, fp_maccs)},
                          "seconds": 1.0} for nm in names]}


def test_the_report_counts_datasets_rather_than_averaging_shares():
    """Averaging a share over datasets that differ in size by more than an
    order of magnitude gives the largest dataset's answer under a name that
    sounds like everyone's."""
    md = C.report(_fake(0.02, 0.13))
    assert "Counted over 1 datasets rather than averaged" in md


def test_the_report_declares_the_ecfp4_column_circular():
    """The reviewer would find this; the report has to find it first."""
    md = C.report(_fake(0.02, 0.13))
    assert "The ECFP4 column is circular" in md
    assert "scored on the quantity it optimises" in md
    assert "must not be read as an independent result" in md
    assert "Read the `maccs` column, not the ECFP4 one" in md


def test_a_bare_majority_is_not_reported_as_a_result():
    """The defect this test exists for. The real run came back 8 wins to 7 on
    the independent measure, and a verdict that branched on `>` called that
    'the ordering survives'. A sign test cannot distinguish it from a coin."""
    assert C._sign_test(8, 7) > 0.05
    assert C._sign_test(15, 0) < 0.05
    assert C._sign_test(1, 0) == 1.0, "one dataset can never be significant"
    assert C._sign_test(0, 0) == 1.0
    # Symmetric: the test says nothing about which side won.
    assert C._sign_test(12, 3) == C._sign_test(3, 12)


def test_the_verdict_follows_the_independent_measure_not_the_circular_one():
    """Three branches, decided by a sign test on MACCS. The case that matters
    is the third: ECFP4 favouring the fingerprint rule while MACCS does not
    must produce a retraction, not a win."""
    survives = C.report(_fake(0.02, 0.13, n_datasets=15))
    assert "**The ordering survives the independent measure**" in survives
    assert "more often than chance would give" in survives

    reverses = C.report(_fake(0.02, 0.13, fp_maccs=0.30, scaf_maccs=0.10,
                              n_datasets=15))
    assert "**The ordering reverses under the independent measure**" in reverses
    assert "measuring the clustering and not the separation" in reverses
    assert "must not be presented as the harder regime" in reverses
    assert "survives the independent measure" not in reverses

    # A single dataset leaning the fingerprint rule's way is not enough.
    thin = C.report(_fake(0.02, 0.13, n_datasets=1))
    assert "**The independent measure does not separate the two rules.**" in thin
    assert "attributable to the shared kernel" in thin
    assert "may not be reported as the harder regime in general" in thin
    assert "survives the independent measure" not in thin


def test_the_report_prints_both_deltas_side_by_side():
    """So a reader can see the circular and the independent measure disagree,
    rather than being told the conclusion."""
    md = C.report(_fake(0.02, 0.13, fp_maccs=0.30, scaf_maccs=0.10))
    assert "| D | -0.110 | +0.200 |" in md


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
    assert "Both thresholds are conventions" in md
    assert "The *ordering* between rules is what this report claims" in md


def test_the_report_does_not_treat_distance_as_proof():
    """The paper's own premise: a similarity threshold is not a statement about
    which substructure drives the endpoint."""
    md = C.report(_fake(0.02, 0.13))
    assert "A near-neighbour is not proof of leakage" in md
    assert "measures attributions rather than trusting distances" in md


def test_the_report_does_not_say_harder_means_right():
    md = C.report(_fake(0.02, 0.13))
    assert "A harder test set is not automatically the right test set" in md
    assert "neither is retired" in md


# --- the committed result ----------------------------------------------------

@pytest.mark.skipif(not RESULT.exists(), reason="comparison has not been run")
def test_the_committed_result_was_produced_by_this_script():
    res = json.loads(RESULT.read_text())
    assert res["nn_threshold"] == C.NN_THRESHOLD
    assert res["maccs_threshold"] == C.MACCS_THRESHOLD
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
