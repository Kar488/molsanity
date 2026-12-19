"""Did recomputing the suspect's cells against the frozen predictor fix it?

The defect is measured by :func:`prediction_consensus`; these tests pin the
machinery that measures the *repair*, and the properties that keep that
measurement honest. The overlay may only replace cells an arm already has, the
two readings must be reported together, and a rank must not be flattered by a
tie.
"""
from __future__ import annotations

import json

import pytest

from molsanity.benchmark.crossed import (_rank_of, _record_files, load_arms,
                                         prediction_consensus, revalidation,
                                         suspect_disagreement)


def _cell(root, dataset, backbone, attributor, split, seed, recs):
    d = root / f"{dataset}__{backbone}__{attributor}__{split}" / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(json.dumps(recs))


def _rec(i, pred, occ, gt):
    return {"graph_id": i, "pred": pred, "occ_spearman": occ, "gt_auroc": gt}


def _arm(root, suspect_occ=0.9, suspect_pred=(1, 1)):
    """A two-backbone arm where the suspect leads on faithfulness."""
    for bb in ("GINE", "GPS"):
        for a, occ, gt in (("IntegratedGradients", 0.5, 0.8),
                           ("Saliency", 0.4, 0.3),
                           ("GuidedBackprop", 0.3, 0.2)):
            _cell(root, "D", bb, a, "scaffold", 0,
                  [_rec(0, 1, occ, gt), _rec(1, 0, occ, gt)])
        _cell(root, "D", bb, "GraphMask", "scaffold", 0,
              [_rec(0, suspect_pred[0], suspect_occ, 0.1),
               _rec(1, suspect_pred[1], suspect_occ, 0.1)])


# --- the overlay itself -------------------------------------------------

def test_an_overlay_replaces_a_cell_the_arm_already_has(tmp_path):
    arm, over = tmp_path / "arm", tmp_path / "over"
    _cell(arm, "D", "GINE", "GraphMask", "scaffold", 0, [_rec(0, 1, 0.9, 0.1)])
    _cell(over, "D", "GINE", "GraphMask", "scaffold", 0, [_rec(0, 0, 0.2, 0.1)])
    (got,) = load_arms(arm, overlay=over)
    assert got.metrics["occ_spearman"] == pytest.approx(0.2)


def test_an_overlay_cannot_add_a_cell_the_arm_does_not_have(tmp_path):
    # Otherwise a revalidation could quietly enlarge the comparison it is
    # meant to correct, and the "before" and "after" readings would not be
    # over the same cells.
    arm, over = tmp_path / "arm", tmp_path / "over"
    _cell(arm, "D", "GINE", "GraphMask", "scaffold", 0, [_rec(0, 1, 0.9, 0.1)])
    _cell(over, "D", "GPS", "GraphMask", "scaffold", 0, [_rec(0, 1, 0.2, 0.1)])
    assert [(a.backbone, a.seed) for a in load_arms(arm, overlay=over)] \
        == [("GINE", 0)]


def test_an_overlay_does_not_touch_the_other_cells(tmp_path):
    arm, over = tmp_path / "arm", tmp_path / "over"
    _arm(arm)
    _cell(over, "D", "GINE", "GraphMask", "scaffold", 0,
          [_rec(0, 1, 0.1, 0.1), _rec(1, 0, 0.1, 0.1)])
    before = {(a.backbone, a.attributor): a.metrics["occ_spearman"]
              for a in load_arms(arm)}
    after = {(a.backbone, a.attributor): a.metrics["occ_spearman"]
             for a in load_arms(arm, overlay=over)}
    changed = [k for k in before if before[k] != after[k]]
    assert changed == [("GINE", "GraphMask")]


def test_a_missing_overlay_is_the_arm_unchanged(tmp_path):
    arm = tmp_path / "arm"
    _arm(arm)
    assert load_arms(arm) == load_arms(arm, overlay=tmp_path / "nope")


def test_record_files_are_ordered_whether_or_not_a_seed_is_present(tmp_path):
    # A flat (pre-seed-aware) cell sorts beside seeded ones instead of raising
    # on a None comparison, which is how a legacy arm reaches the reader.
    _cell(tmp_path, "D", "GINE", "Saliency", "scaffold", 1, [_rec(0, 1, 1, 1)])
    _cell(tmp_path, "D", "GINE", "Saliency", "scaffold", 0, [_rec(0, 1, 1, 1)])
    flat = tmp_path / "D__GINE__GraphMask__scaffold"
    flat.mkdir(parents=True, exist_ok=True)
    (flat / "records.json").write_text(json.dumps([_rec(0, 1, 1, 1)]))
    got = [(r.cell_id, r.seed) for r in _record_files(tmp_path)]
    assert got == [("D__GINE__GraphMask__scaffold", None),
                   ("D__GINE__Saliency__scaffold", 0),
                   ("D__GINE__Saliency__scaffold", 1)]


def test_the_consensus_measurement_accepts_the_same_overlay(tmp_path):
    arm, over = tmp_path / "arm", tmp_path / "over"
    _arm(arm, suspect_pred=(0, 1))          # disagrees on both backbones
    assert suspect_disagreement(prediction_consensus(arm)) == (2, 2)
    _cell(over, "D", "GINE", "GraphMask", "scaffold", 0,
          [_rec(0, 1, 0.2, 0.1), _rec(1, 0, 0.2, 0.1)])
    # Only the overlaid cell is repaired: the GPS cell still disagrees, which
    # is what makes this a per-cell correction rather than a global reset.
    assert suspect_disagreement(
        prediction_consensus(arm, overlay=over)) == (1, 2)


# --- ranks --------------------------------------------------------------

def test_a_rank_is_one_based_and_best_first(tmp_path):
    _arm(tmp_path / "arm")
    arms = [a for a in load_arms(tmp_path / "arm") if a.backbone == "GINE"]
    assert _rank_of(arms, "GraphMask", "occ_spearman") == 1
    assert _rank_of(arms, "GuidedBackprop", "occ_spearman") == 4


def test_a_tie_takes_the_best_rank_its_value_can_reach(tmp_path):
    arm = tmp_path / "arm"
    _arm(arm, suspect_occ=0.5)              # ties IntegratedGradients
    arms = [a for a in load_arms(arm) if a.backbone == "GINE"]
    assert _rank_of(arms, "GraphMask", "occ_spearman") == 1
    assert _rank_of(arms, "IntegratedGradients", "occ_spearman") == 1


def test_an_absent_attributor_has_no_rank(tmp_path):
    _arm(tmp_path / "arm")
    arms = load_arms(tmp_path / "arm")
    assert _rank_of(arms, "PGExplainer", "occ_spearman") is None


# --- the report ---------------------------------------------------------

def test_the_report_carries_both_readings(tmp_path):
    parent, reval = tmp_path / "artifacts", tmp_path / "reval"
    _arm(parent / "crossed", suspect_pred=(0, 1))
    _cell(reval / "crossed", "D", "GINE", "GraphMask", "scaffold", 0,
          [_rec(0, 1, 0.2, 0.1), _rec(1, 0, 0.2, 0.1)])
    got = revalidation(reval, parent)
    assert got["before"] == (2, 2)
    assert got["after"] == (1, 2)       # only the overlaid cell is repaired
    cell = got["arms"]["crossed"]["cells"][("GINE", 0)]
    assert cell["before"]["occ_spearman"] == pytest.approx(0.9)
    assert cell["after"]["occ_spearman"] == pytest.approx(0.2)
    assert (cell["rank_before"], cell["rank_after"]) == (1, 4)
    assert cell["n_peers"] == 4


def test_the_datasets_are_read_from_the_records_not_the_directory_name(
        tmp_path):
    # A caption has only the dataset to go on, so the arm-directory-to-dataset
    # mapping must come from the cells rather than from a name beside it.
    from molsanity.benchmark.crossed import revalidated_datasets

    parent, reval = tmp_path / "artifacts", tmp_path / "reval"
    _arm(parent / "some_arm")
    _cell(reval / "some_arm", "D", "GINE", "GraphMask", "scaffold", 0,
          [_rec(0, 1, 0.2, 0.1), _rec(1, 0, 0.2, 0.1)])
    assert revalidated_datasets(reval, parent) == frozenset({"D"})


def test_a_revalidation_of_an_arm_that_is_not_there_is_skipped(tmp_path):
    parent, reval = tmp_path / "artifacts", tmp_path / "reval"
    parent.mkdir()
    _cell(reval / "nosucharm", "D", "GINE", "GraphMask", "scaffold", 0,
          [_rec(0, 1, 0.2, 0.1)])
    assert revalidation(reval, parent)["arms"] == {}


def test_no_revalidation_directory_reports_nothing_rather_than_failing(
        tmp_path):
    got = revalidation(tmp_path / "absent", tmp_path)
    assert got == {"arms": {}, "before": [0, 0], "after": [0, 0],
                   "before_recomputed": [0, 0],
                   "after_recomputed": [0, 0]}


def test_the_committed_revalidation_reproduces_the_published_figures():
    """The numbers the manuscript quotes, recomputed from the artifacts."""
    import pathlib

    if not (pathlib.Path("results") / "artifacts" / "gm_revalidation").is_dir():
        pytest.skip("no revalidation committed in this checkout")
    got = revalidation()
    assert got["arms"], "a committed revalidation that reads as empty"
    # The repair is the claim: every comparable cell joins the consensus.
    assert got["after"][0] == 0
    assert got["after"][1] == got["before"][1] > 0
    # And the defect was real, so the two readings must differ somewhere.
    assert got["before"][0] > 0
    for arm in got["arms"].values():
        # Every cell of the arm is reported, but only the ones an overlay
        # actually replaced count as recomputed. An arm can hold more -- a
        # seed added later and run under the guard from the start needs no
        # recomputation, and counting it would overstate the repair.
        recomputed = [c for c in arm["cells"].values() if c["recomputed"]]
        assert arm["n_cells"] == len(recomputed)
        assert len(arm["cells"]) >= len(recomputed)
        for cell in arm["cells"].values():
            assert cell["rank_before"] is not None
            assert cell["rank_after"] is not None
        # A cell nothing replaced must read as unchanged, or the "before" and
        # "after" columns would differ for a reason that is not the guard.
        for cell in arm["cells"].values():
            if not cell["recomputed"]:
                assert cell["before"] == cell["after"]
                assert cell["rank_before"] == cell["rank_after"]


# --- the per-molecule diff ----------------------------------------------

def test_a_molecule_with_no_ground_truth_is_not_counted_as_changed(tmp_path):
    """Two NaNs are the same reading, not a change.

    ``NaN != NaN``, so a plain ``!=`` comparison counted every molecule that
    carries no ground-truth mask as having changed. On an arm where half the
    molecules have none that inflated ``attribution_changed`` to the point of
    breaking the correspondence with ``pred_changed``, and the manuscript
    withdrew a finding the data support. The diff must compare by value.
    """
    parent, reval = tmp_path / "artifacts", tmp_path / "reval"
    _arm(parent / "crossed")
    nan = float("nan")
    # Molecule 1 has no mask in either reading; molecule 0 genuinely moves.
    _cell(parent / "crossed", "D", "GINE", "GraphMask", "scaffold", 0,
          [_rec(0, 1, 0.9, 0.10), _rec(1, 1, 0.9, nan)])
    _cell(reval / "crossed", "D", "GINE", "GraphMask", "scaffold", 0,
          [_rec(0, 1, 0.2, 0.44), _rec(1, 1, 0.2, nan)])

    diff = revalidation(reval, parent)["arms"]["crossed"]["cells"][("GINE", 0)]["diff"]
    assert diff["n_molecules"] == 2
    assert diff["attribution_changed"] == 1   # not 2
    assert diff["faithfulness_changed"] == 2  # occ moved for both


def test_an_identical_cell_reads_as_wholly_unchanged(tmp_path):
    """The NaN fix must not make a bit-identical cell look different."""
    parent, reval = tmp_path / "artifacts", tmp_path / "reval"
    _arm(parent / "crossed")
    nan = float("nan")
    recs = [_rec(0, 1, 0.9, nan), _rec(1, 0, 0.9, 0.2)]
    _cell(parent / "crossed", "D", "GINE", "GraphMask", "scaffold", 0, recs)
    _cell(reval / "crossed", "D", "GINE", "GraphMask", "scaffold", 0, recs)

    diff = revalidation(reval, parent)["arms"]["crossed"]["cells"][("GINE", 0)]["diff"]
    assert diff["attribution_changed"] == 0
    assert diff["faithfulness_changed"] == 0
    assert diff["pred_changed"] == 0


def test_the_recomputed_count_macro_counts_only_recomputed_cells():
    """\\gmRevalNCells sits under "we have now recomputed all N".

    It was built from every cell of each revalidated arm, so a seed landed
    later -- run under the guard already and never recomputed -- inflated it
    and made that sentence false. Pinned at the macro, because the sentence is
    what a reader sees.
    """
    import pathlib
    import re

    macros = pathlib.Path("paper") / "generated" / "macros.tex"
    if not macros.exists():
        pytest.skip("run paper/figs/make_tables.py first")
    m = re.search(r"\\newcommand\{\\gmRevalNCells\}\{(\d+)\}",
                  macros.read_text())
    if not m:
        pytest.skip("no revalidation in this run")
    got = revalidation()
    recomputed = sum(1 for a in got["arms"].values()
                     for c in a["cells"].values() if c["recomputed"])
    assert int(m.group(1)) == recomputed
    # And it must be the overlay's own file count, independently.
    assert recomputed == sum(a["n_cells"] for a in got["arms"].values())


def test_the_prose_counts_of_the_per_molecule_diff_are_the_committed_ones():
    """LIMITATIONS quotes a widest change count; pin it to the records.

    This test exists because that page carried 39 of 40 long after the bug
    that produced it was fixed. ``_same_value`` stopped counting two NaNs as
    a difference, which took the widest count from 39 back to 19, but the
    prose kept the pre-fix number and drew a conclusion from it -- that the
    attribution moved more widely than the prediction, so their clean
    correspondence held only on MUTAG. Both halves were wrong. Pinned at the
    artifacts rather than at a macro, because the sentence is hand-written.
    """
    import pathlib
    import re

    if not (pathlib.Path("results") / "artifacts" / "gm_revalidation").is_dir():
        pytest.skip("no revalidation committed in this checkout")
    diffs = [c["diff"] for a in revalidation()["arms"].values()
             for c in a["cells"].values() if c["recomputed"]]
    assert diffs, "a committed revalidation with no per-molecule diff"
    widest = max(d["attribution_changed"] for d in diffs)
    # The number the page now quotes, and the one it used to.
    assert widest == 19, widest
    assert widest != 39, "the NaN-inflated count is back"

    page = (pathlib.Path("LIMITATIONS.md")).read_text()
    body = page.split("prediction-consensus test is a lower bound", 1)
    assert len(body) == 2, "the bullet this pins has been renamed"
    # Only the live claim, not the correction note that quotes what it
    # replaced. The note is meant to keep saying 39; the claim is not.
    live = body[1].split("**Correction (", 1)[0]
    assert "39" not in live, \
        "the NaN-inflated count is back in the live claim"
    quoted = re.search(r"0 to (\d+) of 40", live)
    assert quoted and int(quoted.group(1)) == widest, \
        f"LIMITATIONS quotes {quoted and quoted.group(1)}, records say {widest}"


def test_the_attribution_and_prediction_changes_are_the_same_molecules():
    """Not merely the same count -- the same ``graph_id``s, in every cell.

    The manuscript says "where the predicted class survived, the map survived
    with it". Equal counts would not establish that; equal sets do. If this
    ever fails, that sentence and the LIMITATIONS bullet both overstate.
    """
    import pathlib

    from molsanity.benchmark.crossed import (ATTRIBUTION_ONLY_FIELDS,
                                             REVALIDATION_ROOT, _same_value)

    if not REVALIDATION_ROOT.is_dir():
        pytest.skip("no revalidation committed in this checkout")
    n_cells = 0
    for sub in sorted(p for p in REVALIDATION_ROOT.iterdir() if p.is_dir()):
        arm = pathlib.Path("results") / "artifacts" / sub.name
        if not arm.is_dir():
            continue
        for new_f in _record_files(sub):
            old_f = next((r for r in _record_files(arm)
                          if (r.cell_id, r.seed) == (new_f.cell_id, new_f.seed)),
                         None)
            if old_f is None:
                continue
            old = json.loads(old_f.path.read_text())
            new = json.loads(new_f.path.read_text())
            attr, pred = set(), set()
            for x, y in zip(old, new):
                gid = x.get("graph_id")
                if any(not _same_value(x.get(f), y.get(f))
                       for f in ATTRIBUTION_ONLY_FIELDS):
                    attr.add(gid)
                if not _same_value(x.get("pred"), y.get("pred")):
                    pred.add(gid)
            assert attr == pred, (
                f"{new_f.cell_id} seed {new_f.seed}: attribution moved in "
                f"{sorted(attr - pred)} where the prediction did not, and "
                f"vice versa in {sorted(pred - attr)}")
            n_cells += 1
    assert n_cells == 8, n_cells
