"""The sign recount must separate three cases the detector conflates or misses.

The published single-signed share was *detected* from the score rather than
counted: a map landing on its constant-sign baseline was taken to carry one
sign. These tests pin the counting side of that comparison -- in particular
that an all-zero map is not quietly folded into the single-signed count, since
it is a different failure and the detector never flags it at all.
"""
from __future__ import annotations

import json

import pytest

from molsanity.benchmark.sign_recount import (compare_with_detector,
                                              load_sign_recount,
                                              summarise_sign_counts)


def test_the_three_branches_partition_the_molecules():
    counts = {"IntegratedGradients|scaffold|0": [[0, 0], [5, 0], [0, 7],
                                                 [3, 4]]}
    s = summarise_sign_counts(counts)["IntegratedGradients"]
    assert s["n"] == 4
    assert s["all_zero"] == 1
    assert s["one_sign"] == 2
    assert s["mixed"] == 1
    assert s["all_zero"] + s["one_sign"] + s["mixed"] == s["n"]


def test_an_all_zero_map_is_not_counted_as_single_signed():
    # It carries no sign at all, and on this arm the detector does not flag
    # it: its weighted agreement is 0 (NOT undefined -- the detector scores
    # it and keeps it in the denominator) while its baseline is the larger
    # contribution-mass share and the complement of that is strictly positive
    # unless a molecule's mass is unanimous. Folding it into the single-signed
    # count would make the recount disagree with the detector for a reason
    # that has nothing to do with mixed-sign ties.
    s = summarise_sign_counts({"A|random|0": [[0, 0], [0, 0]]})["A"]
    assert s["one_sign"] == 0
    assert s["all_zero"] == 2
    assert s["one_sign_share"] == 0.0
    # The union is reported separately, because *that* is the quantity the
    # detected share is meant to bound.
    assert s["no_sign_structure"] == 2
    assert s["no_sign_structure_share"] == 1.0


def test_cells_of_the_same_attributor_are_pooled_across_split_and_seed():
    counts = {"A|scaffold|0": [[1, 0]], "A|scaffold|1": [[0, 1]],
              "A|random|0": [[1, 1]], "A|random|1": [[2, 3]]}
    s = summarise_sign_counts(counts)["A"]
    assert s["n"] == 4
    assert s["one_sign"] == 2
    assert s["one_sign_share"] == 0.5


def test_attributors_are_kept_apart():
    counts = {"A|random|0": [[1, 0]], "B|random|0": [[1, 1]]}
    s = summarise_sign_counts(counts)
    assert set(s) == {"A", "B"}
    assert s["A"]["one_sign_share"] == 1.0
    assert s["B"]["one_sign_share"] == 0.0


def test_an_empty_cell_does_not_divide_by_zero():
    s = summarise_sign_counts({"A|random|0": []})["A"]
    assert s["n"] == 0
    assert s["one_sign_share"] is None
    assert s["no_sign_structure_share"] is None


def test_the_comparison_reports_the_direction_of_any_disagreement():
    summary = summarise_sign_counts(
        {"A|random|0": [[0, 0], [1, 0], [2, 2]],
         "B|random|0": [[1, 0], [1, 0], [3, 3]]})
    # A: detector flags 1 of 3, counting finds 1 single-signed -> agreement,
    # with one further all-zero map the detector cannot see.
    # B: detector flags 3 of 3 but only 2 carry one sign -> it over-counted.
    cmp = compare_with_detector(summary, {"A": (1, 3), "B": (3, 3)})
    assert cmp["A"]["detector_minus_counted"] == 0
    assert cmp["A"]["counted_all_zero"] == 1
    assert cmp["B"]["detector_minus_counted"] == 1


def test_the_comparison_skips_attributors_the_detector_never_saw():
    summary = summarise_sign_counts({"A|random|0": [[1, 0]]})
    assert compare_with_detector(summary, {}) == {}


def test_a_stale_summary_in_the_artifact_cannot_reach_a_figure(tmp_path):
    (tmp_path / "sign_recount.json").write_text(json.dumps({
        "counts": {"A|random|0": [[1, 0], [1, 1]]},
        "summary": {"A": {"one_sign": 99, "n": 99}},
        "provenance": {"config": "x"},
    }))
    got = load_sign_recount(tmp_path)
    assert got is not None
    assert got["summary"]["A"]["one_sign"] == 1
    assert got["summary"]["A"]["n"] == 2
    assert got["provenance"]["config"] == "x"


@pytest.mark.parametrize("blob", ["{}", '{"counts": {}}', "not json"])
def test_a_missing_or_empty_artifact_reads_as_absent(tmp_path, blob):
    assert load_sign_recount(tmp_path) is None
    (tmp_path / "sign_recount.json").write_text(blob)
    assert load_sign_recount(tmp_path) is None


# ------------------------------------------------- the comparison's own holes ---
def test_a_shortfall_is_reported_as_well_as_an_excess():
    """A summariser bug inflating one_sign must not read as agreement.

    Only the overcount direction was covered, so an inflated count produced a
    negative delta that ``max(deltas)`` printed while the prose template still
    said "the largest excess ... is X".
    """
    summary = summarise_sign_counts({"A|random|0": [[1, 1], [2, 2], [3, 3]]})
    cmp = compare_with_detector(summary, {"A": (2, 3)})
    assert cmp["A"]["counted_one_sign"] == 0
    assert cmp["A"]["detector_minus_counted"] == 2


def test_a_population_mismatch_is_flagged_not_absorbed():
    """A net zero across different denominators means nothing.

    The two sides apply independent filters, so on an arm with a second
    backbone or a per-attributor evaluation override they can score different
    numbers of maps. The caller has to be able to see that.
    """
    summary = summarise_sign_counts({"A|random|0": [[1, 0], [1, 1]]})
    same = compare_with_detector(summary, {"A": (1, 2)})
    assert same["A"]["populations_match"] is True
    off = compare_with_detector(summary, {"A": (1, 7)})
    assert off["A"]["populations_match"] is False
    # The delta still reads zero, which is exactly why it cannot be quoted
    # without the flag.
    assert off["A"]["detector_minus_counted"] == 0


def test_the_distinct_molecule_count_is_not_the_map_count():
    """Two seeds of a seed-independent split audit the same molecules."""
    from molsanity.benchmark.sign_recount import distinct_molecules

    mols = {"A|scaffold|0": [1, 2, 3], "A|scaffold|1": [1, 2, 3],
            "A|random|0": [4, 5, 6], "A|random|1": [4, 5, 6]}
    # Eight maps, six molecules: each split's two seeds repeat.
    assert sum(len(v) for v in mols.values()) == 12
    assert distinct_molecules(mols) == 6
    assert distinct_molecules({}) is None
    assert distinct_molecules({"A|scaffold|0": None}) is None


def test_the_three_branches_match_the_audit_s_own_per_molecule_flags():
    """The record flag and the summariser must not define this differently.

    They did: ``attr_single_signed`` used ``or``, so an all-zero map was
    reported single-signed, and a regeneration summarised through that flag
    would have moved a published share by five points.
    """
    import numpy as np

    from molsanity.audit.groundtruth import attribution_direction_scores as f

    gt = np.array([0.3, -0.2, 0.5, -0.4, 0.1, 0.6])
    cases = {
        "all_zero": np.zeros(6),
        "one_sign": np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6]),
        "mixed": np.array([0.1, -0.2, 0.3, -0.4, 0.5, 0.6]),
    }
    for branch, attr in cases.items():
        got = f(attr, gt)
        summ = summarise_sign_counts(
            {"A|random|0": [[got["n_attr_positive"],
                             got["n_attr_negative"]]]})["A"]
        assert summ[branch] == 1, f"{branch} misclassified by the summariser"
        assert got["attr_all_zero"] is (branch == "all_zero")
        assert got["attr_single_signed"] is (branch == "one_sign")


def test_a_malformed_pair_does_not_pass_silently():
    """Counts come from an artifact on disk, so the shape is not guaranteed."""
    with pytest.raises((ValueError, IndexError, TypeError)):
        summarise_sign_counts({"A|random|0": [[1]]})
    with pytest.raises(ValueError):
        summarise_sign_counts({"A|random|0": [[-3, 0]]})
    with pytest.raises(ValueError):
        summarise_sign_counts({"A|random|0": [[1, 2, 3]]})


# ------------------------------------------------- was the test falsifiable? ---
def test_a_mixed_sign_tie_is_detected_when_one_exists():
    """+5 and -1 sum to 6, the baseline mass, without being a constant set."""
    from molsanity.benchmark.direction import mixed_sign_tie_is_reachable

    assert mixed_sign_tie_is_reachable([5.0, 1.0, -1.0, -3.0]) is True


def test_equal_masses_do_not_count_as_a_mixed_tie():
    """Both constant sets reach the target; neither is mixed.

    This is the case a one-sided formulation gets wrong: dropping a majority
    atom leaves the *other* constant set reaching the target, which looks like
    a mixed set but is not one.
    """
    from molsanity.benchmark.direction import mixed_sign_tie_is_reachable

    # masses 3 + 1 up against 4 down: the only subsets summing to 4 are
    # {+3,+1} and {-4}.
    assert mixed_sign_tie_is_reachable([3.0, 1.0, -4.0]) is False


def test_a_molecule_with_one_side_admits_no_mixed_tie():
    from molsanity.benchmark.direction import mixed_sign_tie_is_reachable

    assert mixed_sign_tie_is_reachable([1.0, 2.0, 3.0]) is False
    assert mixed_sign_tie_is_reachable([-1.0, -2.0, -3.0]) is False


def test_too_few_atoms_cannot_make_a_mixed_set():
    from molsanity.benchmark.direction import mixed_sign_tie_is_reachable

    assert mixed_sign_tie_is_reachable([1.0, -1.0]) is False
    assert mixed_sign_tie_is_reachable([]) is False
