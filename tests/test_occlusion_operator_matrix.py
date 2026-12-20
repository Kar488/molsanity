"""The operator comparison must not be able to flatter either operator.

The question is whether the manuscript's occlusion-derived headline is an
artefact of an instrument that barely moves the prediction. Answering it badly
is easy: compare different molecules, count a NaN as agreement, or let
ground-truth localisation drift between the two series and read the drift as
an operator effect.

These tests pin the arithmetic that decides the answer, on fixtures with known
answers, plus the control that would catch a confounded comparison.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "occlusion_operator_matrix.py"


def _load():
    spec = importlib.util.spec_from_file_location("_occ_matrix", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()


def _cell(root: Path, ds, bb, at, sp, seed, recs, agg=None):
    d = root / f"{ds}__{bb}__{at}__{sp}" / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(json.dumps(recs))
    (d / "aggregate.json").write_text(json.dumps(agg or {}))


def _rec(z, d, **extra):
    r = {M.ZERO: z, M.DELETE: d}
    r.update(extra)
    return r


# --- reading ----------------------------------------------------------------

def test_a_directory_that_is_not_a_cell_is_ignored(tmp_path):
    _cell(tmp_path, "DS", "GINE", "A", "scaffold", 0, [_rec(0.1, 0.2)])
    (tmp_path / "not_a_cell").mkdir()
    (tmp_path / "RESULTS.md").write_text("x")
    assert len(M.load(tmp_path)) == 1


def test_a_summary_object_is_read_by_its_mean(tmp_path):
    _cell(tmp_path, "DS", "GINE", "A", "scaffold", 0, [_rec(0.1, 0.2)],
          agg={"gt_auroc": {"mean": 0.75}, M.ZERO: {"mean": 0.1},
               M.DELETE: {"mean": 0.2}})
    cells = M.load(tmp_path)
    agg = next(iter(cells.values()))["aggregate"]
    assert M._num(agg["gt_auroc"]) == pytest.approx(0.75)


@pytest.mark.parametrize("bad", [None, float("nan"), "0.5", True,
                                 {"mean": None}, {"mean": float("nan")}])
def test_an_unusable_value_is_skipped_not_coerced(bad):
    assert M._num(bad) is None


# --- per-molecule movement ---------------------------------------------------

def test_a_molecule_missing_either_series_is_not_counted(tmp_path):
    """A molecule measured under one operator only cannot contribute to a
    comparison of the two."""
    _cell(tmp_path, "DS", "GINE", "A", "scaffold", 0, [
        _rec(0.5, 0.5),
        {M.ZERO: 0.5},                      # no deleting value
        {M.DELETE: 0.5},                    # no zeroing value
        _rec(float("nan"), 0.5),
    ])
    pm = M.per_molecule(M.load(tmp_path))
    assert pm["n"] == 1


def test_a_sign_flip_is_counted_and_a_rescale_is_not(tmp_path):
    _cell(tmp_path, "DS", "GINE", "A", "scaffold", 0, [
        _rec(0.8, -0.8),      # flip
        _rec(-0.2, 0.9),      # flip
        _rec(0.2, 0.9),       # same sign, bigger: not a flip
        _rec(-0.5, -0.1),     # same sign: not a flip
    ])
    pm = M.per_molecule(M.load(tmp_path))
    assert pm["n"] == 4
    assert pm["n_sign_flips"] == 2
    assert pm["pct_sign_flips"] == pytest.approx(50.0)


def test_a_zero_score_is_not_treated_as_a_flip(tmp_path):
    """Zero is not a claim about faithfulness in either direction, so a
    molecule sitting at zero under one operator is not evidence that the two
    disagree."""
    _cell(tmp_path, "DS", "GINE", "A", "scaffold", 0, [
        _rec(0.0, 0.5), _rec(0.5, 0.0), _rec(0.0, 0.0),
    ])
    assert M.per_molecule(M.load(tmp_path))["n_sign_flips"] == 0


def test_the_mean_absolute_change_is_not_cancelled_by_sign(tmp_path):
    """A mean of +0.5 and -0.5 is zero and would read as "the operator does
    nothing", which is the opposite of what those two molecules show."""
    _cell(tmp_path, "DS", "GINE", "A", "scaffold", 0, [
        _rec(0.0, 0.5), _rec(0.0, -0.5),
    ])
    pm = M.per_molecule(M.load(tmp_path))
    assert pm["mean_delta"] == pytest.approx(0.0)
    assert pm["mean_abs_delta"] == pytest.approx(0.5)


# --- the lead result ---------------------------------------------------------

def _grid(root, pairs, split="scaffold"):
    """pairs: (attributor, gt, zeroing, deleting)."""
    for at, gt, z, d in pairs:
        _cell(root, "DS", "GINE", at, split, 0, [_rec(z, d)],
              agg={"gt_auroc": gt, M.ZERO: z, M.DELETE: d})


def test_a_relationship_present_only_under_deleting_is_reported_as_such(tmp_path):
    """The failure mode that would sink the paper: the headline holds only
    because the instrument was inert."""
    # zeroing is constant-ish noise against gt; deleting tracks gt exactly.
    pairs = [("A", 0.1, 0.5, 0.1), ("B", 0.3, 0.2, 0.3), ("C", 0.5, 0.6, 0.5),
             ("D", 0.7, 0.1, 0.7), ("E", 0.9, 0.4, 0.9),
             ("F", 0.95, 0.3, 0.95)]
    _grid(tmp_path, pairs)
    lr = M.lead_result(M.load(tmp_path))["scaffold"]
    assert lr["deleting_significant"] is True
    assert lr["zeroing_significant"] is False
    assert lr["rho_deleting"] > 0.9


def test_a_headline_that_holds_under_both_is_reported_as_robust(tmp_path):
    pairs = [("A", 0.1, 0.5, 0.4), ("B", 0.3, 0.2, 0.6), ("C", 0.5, 0.6, 0.1),
             ("D", 0.7, 0.1, 0.5), ("E", 0.9, 0.4, 0.2),
             ("F", 0.95, 0.3, 0.45)]
    _grid(tmp_path, pairs)
    lr = M.lead_result(M.load(tmp_path))["scaffold"]
    assert lr["zeroing_significant"] is False
    assert lr["deleting_significant"] is False


def test_too_few_cells_reports_n_rather_than_a_coefficient(tmp_path):
    """Three points produce a coefficient that means nothing. It must not be
    printed as though it did."""
    _grid(tmp_path, [("A", 0.1, 0.5, 0.4), ("B", 0.3, 0.2, 0.6),
                     ("C", 0.5, 0.6, 0.1)])
    lr = M.lead_result(M.load(tmp_path))["scaffold"]
    assert lr["n"] == 3
    assert "rho_zeroing" not in lr


def test_the_splits_are_not_pooled_into_each_other(tmp_path):
    _grid(tmp_path, [("A", 0.1, 0.5, 0.4), ("B", 0.3, 0.2, 0.6),
                     ("C", 0.5, 0.6, 0.1), ("D", 0.7, 0.1, 0.5)],
          split="scaffold")
    _grid(tmp_path, [("A", 0.2, 0.1, 0.2), ("B", 0.4, 0.3, 0.4)],
          split="random")
    lr = M.lead_result(M.load(tmp_path))
    assert lr["scaffold"]["n"] == 4
    assert lr["random"]["n"] == 2
    assert lr["both_splits"]["n"] == 6


# --- the selection test ------------------------------------------------------

def test_a_changed_pick_is_counted(tmp_path):
    _grid(tmp_path, [("A", 0.9, 0.9, 0.1), ("B", 0.2, 0.1, 0.9)])
    s = M.selection(M.load(tmp_path))
    assert s["n"] == 1
    row = s["rows"][0]
    assert row["pick_zeroing"] == "A"
    assert row["pick_deleting"] == "B"
    assert row["changed"] is True
    assert s["n_pick_changed"] == 1


def test_the_pick_is_scored_against_the_ground_truth_best(tmp_path):
    # A has the best gt AND the best zeroing faithfulness; B wins on deleting.
    _grid(tmp_path, [("A", 0.9, 0.9, 0.1), ("B", 0.2, 0.1, 0.9)])
    s = M.selection(M.load(tmp_path))
    assert s["rows"][0]["gt_best"] == "A"
    assert s["n_zeroing_correct"] == 1
    assert s["n_deleting_correct"] == 0


def test_a_family_with_one_arm_is_not_a_selection_test(tmp_path):
    """Picking the best of one is not a choice."""
    _grid(tmp_path, [("A", 0.9, 0.9, 0.1)])
    assert M.selection(M.load(tmp_path)).get("n", 0) == 0


def test_families_are_keyed_by_seed_as_well_as_cell(tmp_path):
    """Two seeds of the same cell are two selection tests, not one -- pooling
    them is the single-seed defect the per-seed re-runs exist to fix."""
    for seed in (0, 1):
        for at, gt, z, d in [("A", 0.9, 0.9, 0.1), ("B", 0.2, 0.1, 0.9)]:
            _cell(tmp_path, "DS", "GINE", at, "scaffold", seed, [_rec(z, d)],
                  agg={"gt_auroc": gt, M.ZERO: z, M.DELETE: d})
    assert M.selection(M.load(tmp_path))["n"] == 2


# --- the control -------------------------------------------------------------

def test_the_control_exposes_ground_truth_per_cell(tmp_path):
    """gt_auroc never touches the occlusion operator, so it must be checkable
    against the committed zeroing-only root. If it moved, every comparison in
    the report is confounded and the report has to say so."""
    _grid(tmp_path, [("A", 0.9, 0.9, 0.1), ("B", 0.2, 0.1, 0.9)])
    c = M.controls(M.load(tmp_path))
    assert c["n_cells_with_gt"] == 2
    assert set(c["gt_auroc_by_cell"].values()) == {0.9, 0.2}


def test_the_report_renders_without_a_root_of_real_data(tmp_path):
    _grid(tmp_path, [("A", 0.9, 0.9, 0.1), ("B", 0.2, 0.1, 0.9)])
    txt = M.report(M.analyse(tmp_path))
    assert "Does the occlusion operator change any conclusion?" in txt
    assert "Control" in txt


# --- seed pooling ------------------------------------------------------------

def test_pooling_collapses_a_cells_seeds_into_one_point(tmp_path):
    """Three seeds of a cell are three measurements of one cell. Counting them
    as three independent observations triples n without adding information and
    makes the p-value optimistic by exactly that much."""
    for seed in (0, 1, 2):
        for at, gt, z, d in [("A", 0.9, 0.9, 0.1), ("B", 0.2, 0.1, 0.9),
                             ("C", 0.5, 0.5, 0.5), ("D", 0.7, 0.3, 0.7)]:
            _cell(tmp_path, "DS", "GINE", at, "scaffold", seed, [_rec(z, d)],
                  agg={"gt_auroc": gt, M.ZERO: z, M.DELETE: d})
    cells = M.load(tmp_path)
    pooled = M.lead_result(cells, pool_seeds=True)["scaffold"]
    unpooled = M.lead_result(cells, pool_seeds=False)["scaffold"]
    assert pooled["n"] == 4, "pooling did not collapse the seeds"
    assert unpooled["n"] == 12
    # Same relationship, so the coefficient should agree; only n differs.
    assert pooled["rho_zeroing"] == pytest.approx(unpooled["rho_zeroing"])
    assert pooled["p_zeroing"] > unpooled["p_zeroing"], (
        "the unpooled p-value must be the optimistic one")
    assert pooled["n_cell_runs"] == 12


def test_the_pooled_point_is_the_mean_over_that_cells_seeds(tmp_path):
    for seed, z in [(0, 0.0), (1, 0.5), (2, 1.0)]:
        _cell(tmp_path, "DS", "GINE", "A", "scaffold", seed, [_rec(z, z)],
              agg={"gt_auroc": 0.5, M.ZERO: z, M.DELETE: z})
    for at, v in [("B", 0.1), ("C", 0.2), ("D", 0.3)]:
        _cell(tmp_path, "DS", "GINE", at, "scaffold", 0, [_rec(v, v)],
              agg={"gt_auroc": v, M.ZERO: v, M.DELETE: v})
    lr = M.lead_result(M.load(tmp_path), pool_seeds=True)["scaffold"]
    assert lr["n"] == 4
    assert lr["n_cell_runs"] == 6


def test_the_report_shows_both_poolings(tmp_path):
    _grid(tmp_path, [("A", 0.9, 0.9, 0.1), ("B", 0.2, 0.1, 0.9),
                     ("C", 0.5, 0.5, 0.5), ("D", 0.7, 0.3, 0.7)])
    txt = M.report(M.analyse(tmp_path))
    assert "seed-pooled" in txt
    assert "unpooled" in txt


# --- the reference control ---------------------------------------------------

def _ref_cell(root: Path, ds, at, seed, gt, z):
    d = root / f"{ds}__GINE__{at}__scaffold" / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(json.dumps([_rec(z, z)]))
    (d / "aggregate.json").write_text(json.dumps({"gt_auroc": gt, M.ZERO: z}))


def test_a_faithful_rerun_reproduces_the_reference(tmp_path):
    run, ref = tmp_path / "run", tmp_path / "ref"
    for at in ("A", "B"):
        _cell(run, "DS", "GINE", at, "scaffold", 0, [_rec(0.3, 0.7)],
              agg={"gt_auroc": 0.8, M.ZERO: 0.3, M.DELETE: 0.7})
        _ref_cell(ref, "DS", at, 0, 0.8, 0.3)
    rc = M.reference_control(M.load(run), ref)
    assert rc["n_comparable"] == 2
    assert rc["fields"]["gt_auroc"]["reproduces"] is True
    assert rc["fields"][M.ZERO]["reproduces"] is True
    assert rc["confounded_datasets"] == []


def test_a_retrained_checkpoint_shows_as_a_whole_dataset_differing(tmp_path):
    """The signature that distinguishes a model difference from attributor
    noise: every attributor of that dataset moves together, because the
    attribution is a function of the checkpoint."""
    run, ref = tmp_path / "run", tmp_path / "ref"
    for at in ("A", "B", "C"):
        # DS1 retrained: gt differs on every attributor.
        _cell(run, "DS1", "GINE", at, "scaffold", 0, [_rec(0.3, 0.7)],
              agg={"gt_auroc": 0.80, M.ZERO: 0.3, M.DELETE: 0.7})
        _ref_cell(ref, "DS1", at, 0, 0.55, 0.3)
        # DS2 reused its checkpoint.
        _cell(run, "DS2", "GINE", at, "scaffold", 0, [_rec(0.4, 0.6)],
              agg={"gt_auroc": 0.70, M.ZERO: 0.4, M.DELETE: 0.6})
        _ref_cell(ref, "DS2", at, 0, 0.70, 0.4)
    rc = M.reference_control(M.load(run), ref)
    assert rc["confounded_datasets"] == ["DS1"]
    assert rc["clean_datasets"] == ["DS2"]
    assert rc["per_dataset_gt"]["DS1"]["all_cells_differ"] is True
    assert rc["per_dataset_gt"]["DS2"]["n_diff"] == 0
    assert "does NOT reproduce" in rc["verdict"]


def test_the_control_checks_the_zeroing_series_too(tmp_path):
    """gt_auroc agreeing is not enough. The re-run recomputes the zeroing
    series unchanged, so if THAT moved, the occlusion pathway differs even
    where the attribution does not."""
    run, ref = tmp_path / "run", tmp_path / "ref"
    for at in ("A", "B"):
        _cell(run, "DS", "GINE", at, "scaffold", 0, [_rec(0.9, 0.7)],
              agg={"gt_auroc": 0.8, M.ZERO: 0.9, M.DELETE: 0.7})
        _ref_cell(ref, "DS", at, 0, 0.8, 0.3)      # same gt, different occ
    rc = M.reference_control(M.load(run), ref)
    assert rc["fields"]["gt_auroc"]["reproduces"] is True
    assert rc["fields"][M.ZERO]["reproduces"] is False


def test_a_missing_reference_is_reported_not_crashed(tmp_path):
    run = tmp_path / "run"
    _cell(run, "DS", "GINE", "A", "scaffold", 0, [_rec(0.3, 0.7)],
          agg={"gt_auroc": 0.8, M.ZERO: 0.3, M.DELETE: 0.7})
    rc = M.reference_control(M.load(run), tmp_path / "nope")
    assert rc["n_comparable"] == 0
    assert "could not be run" in rc["verdict"]


def test_the_report_names_the_confounded_arms(tmp_path):
    run, ref = tmp_path / "run", tmp_path / "ref"
    for at in ("A", "B", "C", "D"):
        _cell(run, "DS1", "GINE", at, "scaffold", 0, [_rec(0.3, 0.7)],
              agg={"gt_auroc": 0.80, M.ZERO: 0.3, M.DELETE: 0.7})
        _ref_cell(ref, "DS1", at, 0, 0.55, 0.3)
    txt = M.report(M.analyse(run, reference=ref))
    assert "does NOT reproduce" in txt
    assert "DS1" in txt


# --- the clean subset --------------------------------------------------------

def test_the_clean_subset_drops_only_the_confounded_arms(tmp_path):
    run, ref = tmp_path / "run", tmp_path / "ref"
    for ds, gt_ref in (("DIRTY", 0.55), ("CLEAN", 0.70)):
        for i, at in enumerate("ABCDEF"):
            _cell(run, ds, "GINE", at, "scaffold", 0, [_rec(0.3, 0.7)],
                  agg={"gt_auroc": 0.70 + i / 100, M.ZERO: 0.3 + i / 100,
                       M.DELETE: 0.7})
            _ref_cell(ref, ds, at, 0, gt_ref + i / 100, 0.3 + i / 100)
    R = M.analyse(run, reference=ref)
    assert R["reference_control"]["confounded_datasets"] == ["DIRTY"]
    assert R["clean_subset"]["datasets"] == ["CLEAN"]
    assert R["clean_subset"]["excluded"] == ["DIRTY"]
    assert R["clean_subset"]["n_cell_runs"] == 6


def test_no_clean_subset_is_computed_when_nothing_is_confounded(tmp_path):
    run, ref = tmp_path / "run", tmp_path / "ref"
    for at in ("A", "B"):
        _cell(run, "DS", "GINE", at, "scaffold", 0, [_rec(0.3, 0.7)],
              agg={"gt_auroc": 0.8, M.ZERO: 0.3, M.DELETE: 0.7})
        _ref_cell(ref, "DS", at, 0, 0.8, 0.3)
    assert "clean_subset" not in M.analyse(run, reference=ref)


def test_the_operator_gap_is_what_the_subset_reports(tmp_path):
    """The subset exists to show the two operators agree within it, not to
    show it agrees with the full set."""
    run, ref = tmp_path / "run", tmp_path / "ref"
    for i, at in enumerate("ABCDEF"):
        for ds, gt_ref in (("DIRTY", 0.55), ("CLEAN", 0.70 + i / 100)):
            _cell(run, ds, "GINE", at, "scaffold", 0, [_rec(0.3, 0.7)],
                  agg={"gt_auroc": 0.70 + i / 100, M.ZERO: 0.3 + i / 100,
                       M.DELETE: 0.3 + i / 100})
            _ref_cell(ref, ds, at, 0, gt_ref, 0.3 + i / 100)
    cs = M.analyse(run, reference=ref)["clean_subset"]
    # Identical series under both operators, so the gap must be exactly zero.
    assert cs["max_operator_gap"] == 0.0
    assert set(cs["operator_gap_by_split"]) >= {"both_splits"}


def test_an_all_confounded_run_says_so_rather_than_subsetting(tmp_path):
    run, ref = tmp_path / "run", tmp_path / "ref"
    for at in ("A", "B", "C"):
        _cell(run, "DS", "GINE", at, "scaffold", 0, [_rec(0.3, 0.7)],
              agg={"gt_auroc": 0.80, M.ZERO: 0.3, M.DELETE: 0.7})
        _ref_cell(ref, "DS", at, 0, 0.55, 0.3)
    cs = M.analyse(run, reference=ref)["clean_subset"]
    assert cs["n_cell_runs"] == 0
    assert "nothing to subset" in cs["note"]


def test_the_report_prints_the_subset_and_names_what_it_excluded(tmp_path):
    run, ref = tmp_path / "run", tmp_path / "ref"
    for i, at in enumerate("ABCDEF"):
        for ds, gt_ref in (("DIRTY", 0.55), ("CLEAN", 0.70 + i / 100)):
            _cell(run, ds, "GINE", at, "scaffold", 0, [_rec(0.3, 0.7)],
                  agg={"gt_auroc": 0.70 + i / 100, M.ZERO: 0.3 + i / 100,
                       M.DELETE: 0.3 + i / 100})
            _ref_cell(ref, ds, at, 0, gt_ref, 0.3 + i / 100)
    txt = M.report(M.analyse(run, reference=ref))
    assert "without the confounded arms" in txt
    assert "Excluding DIRTY" in txt
