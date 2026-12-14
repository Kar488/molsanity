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
    # It carries no sign at all, and the detector cannot see it: weighted
    # agreement is undefined on it, so it ties no baseline. Folding it into
    # the single-signed count would make the recount disagree with the
    # detector for a reason that has nothing to do with mixed-sign ties.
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
