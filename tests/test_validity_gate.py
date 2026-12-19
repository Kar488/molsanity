"""Tests for the validity gate (scripts/validity_gate.py).

The gate decides which molecules a ground-truth score is allowed to be computed
on, so the threshold and the exact null are load-bearing for every number in
`results/VALIDITY_GATE.md`. They are tested here against the package rule they
are supposed to mirror.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location(
    "validity_gate", ROOT / "scripts" / "validity_gate.py")
vg = importlib.util.module_from_spec(_spec)
sys.modules["validity_gate"] = vg
_spec.loader.exec_module(vg)


def test_threshold_matches_the_package_rule():
    """The gate must use the same cut as molsanity.audit.rationale.

    If the package ever moves `uses_rationale`, this fails rather than letting
    the report and the paper's Faber partition drift apart silently.
    """
    src = (ROOT / "molsanity" / "audit" / "rationale.py").read_text()
    assert f"reliance > {vg.RELIANCE_THRESHOLD}" in src, (
        "scripts/validity_gate.py and molsanity/audit/rationale.py disagree "
        "about what counts as the model using the rationale")


def _write_cell(root: Path, name: str, reliances, gt=0.8):
    d = root / name
    d.mkdir(parents=True)
    recs = [{"graph_id": i, "rationale_reliance": r, "gt_auroc": gt}
            for i, r in enumerate(reliances)]
    (d / "records.json").write_text(json.dumps(recs))


def test_partitions_on_the_threshold_not_on_zero(tmp_path):
    # 0.4 is positive but does not beat the rest of the molecule, so it fails
    # the gate while still counting toward the weak rate.
    _write_cell(tmp_path, "D__GINE__IntegratedGradients__random",
                [0.9, 0.6, 0.4, 0.1, -0.5])
    cells = vg.load_cells(tmp_path)
    (cell,) = cells.values()
    assert [r["rationale_reliance"] for r in cell["valid"]] == [0.9, 0.6]
    assert [r["rationale_reliance"] for r in cell["invalid"]] == [0.4, 0.1, -0.5]
    assert cell["weak"] == 4  # everything above 0.0
    assert cell["unknown"] == 0


def test_missing_and_nan_reliance_is_unknown_not_a_pass(tmp_path):
    _write_cell(tmp_path, "D__GINE__Saliency__random",
                [0.9, None, float("nan")])
    (cell,) = vg.load_cells(tmp_path).values()
    assert len(cell["valid"]) == 1
    assert cell["invalid"] == []
    assert cell["unknown"] == 2


def test_molecules_without_a_ground_truth_score_are_not_counted(tmp_path):
    d = tmp_path / "D__GINE__Saliency__random"
    d.mkdir(parents=True)
    (d / "records.json").write_text(json.dumps([
        {"rationale_reliance": 0.9, "gt_auroc": 0.8},
        {"rationale_reliance": 0.9, "gt_auroc": None},
    ]))
    (cell,) = vg.load_cells(tmp_path).values()
    assert len(cell["valid"]) == 1 and cell["unknown"] == 0


def test_cell_directories_that_are_not_four_part_names_are_skipped(tmp_path):
    _write_cell(tmp_path, "not-a-cell", [0.9])
    assert vg.load_cells(tmp_path) == {}


@pytest.mark.parametrize("diffs,expected", [
    ([], 1.0),
    ([0.0, 0.0], 1.0),
    ([-1.0], 1.0),          # n=1: both sign assignments are as extreme
    ([-1.0, -1.0], 0.5),    # 2 of 4 assignments reach |sum| >= 2
    ([-1.0, -1.0, -1.0], 0.25),
])
def test_exact_signflip_p_enumerates_the_null(diffs, expected):
    assert vg.exact_signflip_p(diffs) == pytest.approx(expected)


def test_exact_signflip_p_is_two_sided_and_symmetric():
    d = [-0.5, -0.3, 0.1, -0.4]
    assert vg.exact_signflip_p(d) == pytest.approx(
        vg.exact_signflip_p([-x for x in d]))


def test_exact_signflip_p_ignores_exact_ties():
    assert vg.exact_signflip_p([-1.0, 0.0, 0.0]) == vg.exact_signflip_p([-1.0])


def _cell(tmp_path, dataset, backbone, attributor, split, reliances):
    d = tmp_path / f"{dataset}__{backbone}__{attributor}__{split}"
    d.mkdir(parents=True)
    (d / "records.json").write_text(json.dumps(
        [{"graph_id": i, "rationale_reliance": r, "gt_auroc": 0.8,
          "occ_spearman": 0.5} for i, r in enumerate(reliances)]))


def test_survival_deduplicates_molecules_across_attributor_arms(tmp_path):
    """The same molecule audited by seven attributors is one molecule.

    Reliance does not depend on the attributor, so counting raw appearances
    would multiply every benchmark total by the number of arms.
    """
    rels = [0.9, 0.9, 0.1, 0.1, -0.2]
    for a in ("IntegratedGradients", "Saliency", "GNNExplainer", "PGExplainer"):
        _cell(tmp_path, "D", "GINE", a, "random", rels)
    per_dataset, per_backbone, *_ = vg.survival(vg.load_cells(tmp_path))
    assert per_dataset["D"] == {"valid": 2, "invalid": 3, "weak": 4}
    assert per_backbone["GINE"] == {"valid": 2, "invalid": 3, "weak": 4}


def test_survival_counts_the_same_molecule_once_per_model(tmp_path):
    # Validity is a property of (molecule, model): the same graph_id under a
    # different backbone or split is a separate measurement, not a duplicate.
    for bb in ("GINE", "GAT"):
        for sp in ("random", "scaffold"):
            _cell(tmp_path, "D", bb, "IntegratedGradients", sp, [0.9, 0.1])
    per_dataset, per_backbone, *_ = vg.survival(vg.load_cells(tmp_path))
    assert per_dataset["D"]["valid"] == 4   # 2 backbones x 2 splits x 1 passing
    assert per_backbone["GAT"]["valid"] == 2


def test_survival_separates_thin_coverage_from_gate_damage(tmp_path):
    # Group A has four arms and keeps them; group B only ever had three, so it
    # was never rankable and the gate must not be blamed for it.
    for a in ("A", "B", "C", "D"):
        _cell(tmp_path, "D", "GINE", a, "random", [0.9] * 10)
    for a in ("A", "B", "C"):
        _cell(tmp_path, "D", "GAT", a, "random", [0.9] * 10)
    _, _, arms, groups, *_ = vg.survival(vg.load_cells(tmp_path))
    assert arms["D"] == {"total": 7, "kept": 7}
    assert groups["D"]["rankable_before"] == {("GINE", "random")}
    assert groups["D"]["kept"] == {("GINE", "random")}


def test_survival_marks_a_group_the_gate_destroys(tmp_path):
    # Four arms before, but only two molecules survive in each: not rankable.
    for a in ("A", "B", "C", "D"):
        _cell(tmp_path, "D", "GINE", a, "random", [0.9, 0.9] + [0.1] * 8)
    _, _, arms, groups, *_ = vg.survival(vg.load_cells(tmp_path))
    assert arms["D"]["kept"] == 0
    assert groups["D"]["rankable_before"] == {("GINE", "random")}
    assert groups["D"]["kept"] == set()


@pytest.mark.parametrize("xs,ys,expected", [
    ([1, 2, 3], [1, 2, 3], 1.0),
    ([1, 2, 3], [3, 2, 1], -1.0),
    ([1, 2, 3, 4], [1, 2, 2, 4], 0.9486833),   # average ranks for the tie
])
def test_spearman(xs, ys, expected):
    assert vg._spearman(xs, ys) == pytest.approx(expected)


def test_threshold_agreement_reports_disagreement_rather_than_assuming_it_away():
    # Strong order A > B > C; weak order A > C > B. The sentence must not
    # claim the two rules agree.
    per_dataset = {
        "A": {"valid": 90, "invalid": 10, "weak": 99},
        "B": {"valid": 50, "invalid": 50, "weak": 55},
        "C": {"valid": 10, "invalid": 90, "weak": 80},
    }
    text = vg._threshold_agreement(per_dataset)
    assert "not identically" in text and "rho" in text
    assert "identically, so" not in text


def test_threshold_agreement_reports_agreement_when_the_orders_match():
    per_dataset = {
        "A": {"valid": 90, "invalid": 10, "weak": 99},
        "B": {"valid": 50, "invalid": 50, "weak": 60},
        "C": {"valid": 10, "invalid": 90, "weak": 20},
    }
    assert "identically" in vg._threshold_agreement(per_dataset)


def _cell_full(tmp_path, dataset, backbone, attributor, split, rows):
    d = tmp_path / f"{dataset}__{backbone}__{attributor}__{split}"
    d.mkdir(parents=True)
    (d / "records.json").write_text(json.dumps(rows))


def test_occlusion_response_recovers_total_movement_exactly():
    """|d_gt| + |d_rest| == |delta_gt| / |reliance|, by the definition of reliance.

    Checked against values built from a known d_gt and d_rest rather than
    against the formula restated, so a sign or inversion error is caught.
    """
    import tempfile
    for d_gt, d_rest in ((0.4, 0.1), (-0.3, 0.2), (0.05, 0.45)):
        total = abs(d_gt) + abs(d_rest)
        rel = d_gt / total
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _cell_full(root, "D", "GINE", "IG", "random", [
                {"graph_id": 0, "gt_auroc": 0.8,
                 "rationale_delta_gt": d_gt, "rationale_reliance": rel}])
            got = vg.occlusion_response(vg.load_cells(root))["D"]
        assert got == pytest.approx(total)


def test_occlusion_response_flags_an_inert_dataset(tmp_path):
    # Movement of 0.02 total: the gate's ratio is noise over noise.
    _cell_full(tmp_path, "Inert", "GINE", "IG", "random", [
        {"graph_id": i, "gt_auroc": 0.8, "rationale_delta_gt": 0.008,
         "rationale_reliance": 0.4} for i in range(10)])
    _cell_full(tmp_path, "Live", "GINE", "IG", "random", [
        {"graph_id": i, "gt_auroc": 0.8, "rationale_delta_gt": 0.4,
         "rationale_reliance": 0.8} for i in range(10)])
    resp = vg.occlusion_response(vg.load_cells(tmp_path))
    assert resp["Inert"] < vg.INERT_RESPONSE <= resp["Live"]


def test_occlusion_response_skips_zero_reliance_rather_than_dividing_by_it(tmp_path):
    _cell_full(tmp_path, "D", "GINE", "IG", "random", [
        {"graph_id": 0, "gt_auroc": 0.8, "rationale_delta_gt": 0.0,
         "rationale_reliance": 0.0},
        {"graph_id": 1, "gt_auroc": 0.8, "rationale_delta_gt": 0.4,
         "rationale_reliance": 0.5}])
    assert vg.occlusion_response(vg.load_cells(tmp_path))["D"] == pytest.approx(0.8)


def _mc_rows(reliances):
    return [{"graph_id": i, "gt_auroc": 0.8, "rationale_reliance": r}
            for i, r in enumerate(reliances)]


def test_mcnemar_counts_only_discordant_pairs(tmp_path):
    # Molecules 0,1 pass under A only; 2 passes under B only; 3 passes under
    # both and 4 under neither -- the concordant pairs must not count.
    _cell_full(tmp_path, "D", "A", "IG", "random",
               _mc_rows([0.9, 0.9, 0.1, 0.9, 0.1]))
    _cell_full(tmp_path, "D", "B", "IG", "random",
               _mc_rows([0.1, 0.1, 0.9, 0.9, 0.1]))
    n, only_a, only_b, p = vg.mcnemar_backbones(vg.load_cells(tmp_path),
                                                {"D"}, "A", "B")
    assert (n, only_a, only_b) == (5, 2, 1)
    assert p == pytest.approx(1.0)  # 2 vs 1 is not evidence of anything


def test_mcnemar_is_significant_when_one_backbone_dominates(tmp_path):
    _cell_full(tmp_path, "D", "A", "IG", "random", _mc_rows([0.9] * 20))
    _cell_full(tmp_path, "D", "B", "IG", "random", _mc_rows([0.1] * 20))
    n, only_a, only_b, p = vg.mcnemar_backbones(vg.load_cells(tmp_path),
                                                {"D"}, "A", "B")
    assert (only_a, only_b) == (20, 0)
    assert p == pytest.approx(2 / 2 ** 20)


def test_mcnemar_returns_none_without_shared_molecules(tmp_path):
    _cell_full(tmp_path, "D", "A", "IG", "random", _mc_rows([0.9]))
    assert vg.mcnemar_backbones(vg.load_cells(tmp_path), {"D"}, "A", "B") is None


def test_backbone_totals_cover_the_same_molecules(tmp_path):
    """The per-backbone table must not compare different coverage.

    GINE here has an extra dataset; restricting to the shared one is what
    makes the comparison like-for-like.
    """
    for bb in ("GINE", "GAT"):
        _cell_full(tmp_path, "Shared", bb, "IG", "random", _mc_rows([0.9, 0.1]))
    _cell_full(tmp_path, "GineOnly", "GINE", "IG", "random", _mc_rows([0.9] * 50))
    _, per_backbone, _, _, common, _ = vg.survival(vg.load_cells(tmp_path))
    assert common == ["Shared"]
    totals = {b: c["valid"] + c["invalid"] for b, c in per_backbone.items()}
    assert totals == {"GINE": 2, "GAT": 2}


def test_backbone_by_dataset_keeps_datasets_separate(tmp_path):
    """The per-dataset breakdown is what catches an aggregation artefact.

    A pooled backbone ranking can invert within each dataset, so the counts
    must stay separated rather than being summed.
    """
    _cell_full(tmp_path, "D1", "A", "IG", "random", _mc_rows([0.9, 0.9, 0.1]))
    _cell_full(tmp_path, "D1", "B", "IG", "random", _mc_rows([0.1, 0.1, 0.1]))
    _cell_full(tmp_path, "D2", "A", "IG", "random", _mc_rows([0.1, 0.1, 0.1]))
    _cell_full(tmp_path, "D2", "B", "IG", "random", _mc_rows([0.9, 0.9, 0.9]))
    tab = vg.backbone_by_dataset(vg.load_cells(tmp_path), {"D1", "D2"}, {"A", "B"})
    assert tab["D1"]["A"] == [2, 3] and tab["D1"]["B"] == [0, 3]
    assert tab["D2"]["A"] == [0, 3] and tab["D2"]["B"] == [3, 3]


def test_backbone_by_dataset_deduplicates_across_arms(tmp_path):
    for a in ("IG", "Saliency", "GNNExplainer"):
        _cell_full(tmp_path, "D", "A", a, "random", _mc_rows([0.9, 0.1]))
    tab = vg.backbone_by_dataset(vg.load_cells(tmp_path), {"D"}, {"A"})
    assert tab["D"]["A"] == [1, 2]


def test_selection_needs_four_arms_and_min_valid(tmp_path):
    # Three attributors is not a ranking: no row should be produced.
    for a in ("IntegratedGradients", "Saliency", "GNNExplainer"):
        _write_cell(tmp_path, f"D__GINE__{a}__random", [0.9] * 10)
    assert vg.selection_on(vg.load_cells(tmp_path), "occ_spearman", False) == []


def test_selection_costs_the_right_arm(tmp_path):
    # The metric ranks A top, but B has the better ground-truth score, so the
    # cost is exactly what picking A gives up.
    specs = {"A": (0.9, 0.60), "B": (0.1, 0.95), "C": (0.5, 0.70),
             "D": (0.2, 0.65)}
    for a, (metric, gt) in specs.items():
        d = tmp_path / f"D__GINE__{a}__random"
        d.mkdir(parents=True)
        (d / "records.json").write_text(json.dumps([
            {"rationale_reliance": 0.9, "gt_auroc": gt, "occ_spearman": metric}
            for _ in range(10)]))
    (row,) = vg.selection_on(vg.load_cells(tmp_path), "occ_spearman", False)
    assert row["picked"] == "A" and row["best"] == "B"
    assert row["cost"] == pytest.approx(0.35)


def test_gate_drops_a_cell_that_cannot_clear_min_valid(tmp_path):
    # Four arms, but only two molecules per arm pass the gate.
    for a in ("A", "B", "C", "D"):
        d = tmp_path / f"D__GINE__{a}__random"
        d.mkdir(parents=True)
        (d / "records.json").write_text(json.dumps(
            [{"rationale_reliance": 0.9, "gt_auroc": 0.8, "occ_spearman": 0.5}] * 2
            + [{"rationale_reliance": 0.1, "gt_auroc": 0.8, "occ_spearman": 0.5}] * 8))
    cells = vg.load_cells(tmp_path)
    assert len(vg.selection_on(cells, "occ_spearman", False)) == 1
    assert vg.selection_on(cells, "occ_spearman", True) == []
