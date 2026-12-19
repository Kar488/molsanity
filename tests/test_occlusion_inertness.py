"""Is the occlusion operator awake, and were the arms comparing the same thing?

Two preconditions sit under every occlusion-derived number in the manuscript,
and neither was being checked.

1. **The operator has to move the prediction.** Occlusion zeroes node features
   and leaves ``edge_index`` intact, so a model that classifies from topology
   alone never notices. Where that happens, occ_spearman, the fidelities and
   the rationale reliance the validity gate filters on are ratios of noise to
   noise -- not low scores, *no* scores.

2. **The arms of a block have to share their molecules and their model.** A
   bolded winner, a selection test and a rank-transport table all compare
   attributors on the same audited molecules under one frozen checkpoint.

``molsanity.benchmark.crossed.prediction_consensus`` already tests the second
for a single named suspect, and was only ever run with GraphMask. These tests
pin both preconditions, as measurements over the committed records rather than
assertions, and pin the two implementations of the first to each other.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper" / "figs"))

import msdata as D  # noqa: E402

from molsanity.audit import rationale as R  # noqa: E402

RECORDS = ROOT / "results" / "artifacts" / "audit"
needs_records = pytest.mark.skipif(
    not RECORDS.exists(), reason="committed audit records are not present")


def _cell(ds="D", bb="GINE", at="IntegratedGradients", sp="random"):
    return (ds, bb, at, sp)


def _rows(n, fid_plus, fid_minus, start=0, **extra):
    return [{"graph_id": start + i, "fidelity_plus": fid_plus,
             "fidelity_minus": fid_minus, **extra} for i in range(n)]


# --------------------------------------------------------------- inertness
def test_a_dataset_whose_prediction_does_not_move_is_inert():
    recs = {_cell("Topo"): _rows(20, 0.01, 0.005),
            _cell("Mol"): _rows(20, 0.4, 0.3)}
    assert D.inert_datasets(recs) == frozenset({"Topo"})


def test_the_response_is_the_total_movement_not_the_net():
    """Fid+ and Fid- can cancel; a responsive dataset must not look inert."""
    recs = {_cell("Mol"): _rows(10, 0.5, -0.5)}
    assert D.occlusion_response(recs)["Mol"] == pytest.approx(1.0)
    assert D.inert_datasets(recs) == frozenset()


def test_the_threshold_is_a_strict_comparison_at_the_boundary():
    recs = {_cell("At"): _rows(10, D.INERT_RESPONSE, 0.0)}
    assert D.inert_datasets(recs) == frozenset()


def test_missing_and_nan_fidelities_are_skipped_not_counted_as_zero():
    recs = {_cell("Mol"): (_rows(5, float("nan"), float("nan"))
                           + _rows(5, 0.4, 0.4, start=5)
                           + [{"graph_id": 99}])}
    assert D.occlusion_response(recs)["Mol"] == pytest.approx(0.8)
    assert D.inert_datasets(recs) == frozenset()


def test_a_dataset_with_no_usable_record_is_absent_rather_than_inert():
    recs = {_cell("Empty"): [{"graph_id": 0}]}
    assert "Empty" not in D.occlusion_response(recs)
    assert D.inert_datasets(recs) == frozenset()


def test_the_package_and_the_paper_agree_on_the_threshold():
    assert R.INERT_RESPONSE == D.INERT_RESPONSE


def test_the_reliance_threshold_matches_the_package_rule():
    """The paper must partition on the same number the package calls 'uses'."""
    src = (ROOT / "molsanity" / "audit" / "rationale.py").read_text()
    assert f"reliance > {D.RELIANCE_USES}" in src
    assert f'np.median(e["rel"])) > {D.RELIANCE_USES}' in src


@needs_records
def test_the_two_inertness_probes_agree_on_the_committed_records():
    """Two probes, two partitions of the molecule, one verdict.

    msdata sums the fidelity magnitudes: remove the atoms the *attribution*
    ranks highest, then remove the rest. The validity gate recovers the
    movement from reliance: remove the *ground-truth* atoms, then the rest.
    Those are different partitions, so the totals are different numbers on a
    responsive dataset and must not be quoted as one quantity. What has to
    agree is the verdict -- a model that notices neither partition notices
    nothing -- so both must name the same inert datasets, and both must be far
    below the threshold there.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "vg", ROOT / "scripts" / "validity_gate.py")
    vg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vg)

    cells = vg.load_cells(RECORDS)
    gate = vg.occlusion_response(cells)
    paper = D.occlusion_response()
    gate_inert = frozenset(ds for ds, v in gate.items()
                           if v < vg.INERT_RESPONSE)
    assert D.inert_datasets() >= gate_inert
    for ds in gate_inert:
        # both partitions move the prediction by essentially nothing
        assert paper[ds] < vg.INERT_RESPONSE, ds
        assert gate[ds] < vg.INERT_RESPONSE, ds
        assert paper[ds] == pytest.approx(gate[ds], abs=0.01), ds
    for ds, v in gate.items():
        if ds in gate_inert:
            continue
        assert paper[ds] > vg.INERT_RESPONSE, ds


@needs_records
def test_no_molecular_dataset_is_inert():
    """The positive control: the operator works everywhere it should.

    If this fails, the finding is not "two synthetic benchmarks are inert" but
    something far larger, and the manuscript's occlusion half is in question.
    """
    inert = D.inert_datasets()
    resp = D.occlusion_response()
    assert inert, "expected the known inert benchmarks to still be detected"
    assert min(v for ds, v in resp.items() if ds not in inert) > 10 * max(
        resp[ds] for ds in inert)


# ----------------------------------------------------------- Faber partition
def test_a_molecule_is_counted_once_however_many_arms_scored_it():
    recs = {_cell(at=a): [{"graph_id": 1, "rationale_reliance": 0.9,
                           "gt_auroc": 0.8, "fidelity_plus": 0.4,
                           "fidelity_minus": 0.4}]
            for a in ("IntegratedGradients", "Saliency", "GNNExplainer")}
    tagged = [{**r, "cell": "__".join(k), "seed": None}
              for k, rows in recs.items() for r in rows]
    fp = R.faber_partition(tagged)
    assert fp["n_uses_rationale"] == 1
    assert fp["n_molecules"] == 1
    # but the attribution records are all three
    assert fp["n_records_when_used"] == 3


def test_one_divergent_arm_cannot_flip_the_verdict():
    """Reliance cannot depend on the attributor, so a lone outlier is wrong."""
    rels = [0.9, 0.9, 0.9, -0.9]
    tagged = [{"graph_id": 1, "rationale_reliance": rel, "gt_auroc": 0.8,
               "fidelity_plus": 0.4, "fidelity_minus": 0.4,
               "cell": f"D__GINE__A{i}__random", "seed": None}
              for i, rel in enumerate(rels)]
    fp = R.faber_partition(tagged)
    assert fp["n_uses_rationale"] == 1
    assert fp["n_ignores_rationale"] == 0
    assert fp["n_disputed_reliance"] == 1


def test_an_inert_dataset_is_excluded_from_the_partition():
    tagged = (
        [{"graph_id": i, "rationale_reliance": 0.9, "gt_auroc": 0.8,
          "fidelity_plus": 0.005, "fidelity_minus": 0.005,
          "cell": "Topo__GINE__IG__random", "seed": None} for i in range(10)]
        + [{"graph_id": i, "rationale_reliance": 0.9, "gt_auroc": 0.8,
            "fidelity_plus": 0.4, "fidelity_minus": 0.4,
            "cell": "Mol__GINE__IG__random", "seed": None} for i in range(10)])
    fp = R.faber_partition(tagged)
    assert fp["n_molecules"] == 10
    assert fp["n_inert_datasets_excluded"] == 1
    assert R.faber_partition(tagged, exclude_inert=False)["n_molecules"] == 20


def test_the_two_units_are_reported_separately():
    """Molecules partition; attributions are judged. Both must be visible."""
    tagged = [{"graph_id": g, "rationale_reliance": 0.9 if g else -0.9,
               "gt_auroc": 0.3, "fidelity_plus": 0.4, "fidelity_minus": 0.4,
               "cell": f"D__GINE__A{i}__random", "seed": None}
              for g in (0, 1) for i in range(2)]
    fp = R.faber_partition(tagged)
    assert (fp["n_uses_rationale"], fp["n_ignores_rationale"]) == (1, 1)
    assert (fp["n_records_when_used"], fp["n_records_when_ignored"]) == (2, 2)
    # anti-aligned is over records, and every record here is anti-aligned
    assert fp["n_anti_aligned_despite_model_using_it"] == 2
    assert fp["frac_anti_aligned_despite_model_using_it"] == pytest.approx(1.0)


def test_molecules_of_different_cells_are_not_merged_by_graph_id():
    tagged = [{"graph_id": 1, "rationale_reliance": 0.9, "gt_auroc": 0.8,
               "fidelity_plus": 0.4, "fidelity_minus": 0.4,
               "cell": f"{ds}__GINE__IG__random", "seed": None}
              for ds in ("A", "B")]
    assert R.faber_partition(tagged)["n_molecules"] == 2


def test_a_record_without_a_cell_tag_is_not_collapsed_onto_another():
    tagged = [{"graph_id": 1, "rationale_reliance": 0.9, "gt_auroc": 0.8,
               "fidelity_plus": 0.4, "fidelity_minus": 0.4} for _ in range(3)]
    assert R.faber_partition(tagged)["n_molecules"] == 3


@needs_records
def test_the_package_and_the_paper_report_the_same_partition():
    tagged = []
    for p in sorted(RECORDS.glob("*/records.json")):
        cell = p.parent.name
        if len(cell.split("__")) != 4:
            continue
        for r in json.loads(p.read_text()):
            tagged.append({**r, "cell": cell, "seed": None})
    fp = R.faber_partition(tagged)

    macros = (ROOT / "paper" / "generated" / "macros.tex").read_text()

    def macro(name):
        for line in macros.splitlines():
            if line.startswith(f"\\newcommand{{\\{name}}}{{"):
                return line.split("{", 2)[2].rstrip("}").replace(",", "")
        raise AssertionError(f"macro {name} is not defined")

    assert int(macro("nFaberUses")) == fp["n_uses_rationale"]
    assert int(macro("nFaberIgnores")) == fp["n_ignores_rationale"]
    assert int(macro("nFaberMolecules")) == fp["n_molecules"]
    assert int(macro("nFaberUsesRecords")) == fp["n_records_when_used"]
    assert int(macro("nFaberAntiDespiteUse")) == \
        fp["n_anti_aligned_despite_model_using_it"]
    assert float(macro("faberGtUses")) == pytest.approx(
        fp["mean_gt_auroc_when_used"], abs=5e-4)
    assert int(macro("nFaberDisputedMolecules")) == fp["n_disputed_reliance"]


# ------------------------------------------------------- comparable arms
def test_an_arm_auditing_other_molecules_is_flagged():
    recs = {_cell(at="A"): _rows(5, 0.4, 0.4),
            _cell(at="B"): _rows(5, 0.4, 0.4),
            _cell(at="C"): _rows(5, 0.4, 0.4, start=3)}
    odd = D.odd_sample_arms(recs)
    assert list(odd) == [("D", "GINE", "C", "random")]
    assert odd[("D", "GINE", "C", "random")] == 3


def test_arms_that_share_their_molecules_are_not_flagged():
    recs = {_cell(at=a): _rows(5, 0.4, 0.4) for a in "ABC"}
    assert D.odd_sample_arms(recs) == {}


def test_a_family_without_a_majority_sample_is_left_alone():
    """Two arms, two samples: there is no majority to call the odd one out."""
    recs = {_cell(at="A"): _rows(5, 0.4, 0.4),
            _cell(at="B"): _rows(5, 0.4, 0.4, start=5)}
    assert D.odd_sample_arms(recs) == {}


def test_a_divergent_predictor_is_detected_from_the_recorded_predictions():
    recs = {
        _cell(at="A"): [{"graph_id": 1, "pred": 1, "confidence": 0.9}],
        _cell(at="B"): [{"graph_id": 1, "pred": 1, "confidence": 0.9}],
        _cell(at="C"): [{"graph_id": 1, "pred": 0, "confidence": 0.4}],
    }
    pc = D.prediction_consensus(recs)
    assert pc[("D", "GINE", "random", "C")]["pred_differs"] == 1
    assert pc[("D", "GINE", "random", "A")]["pred_differs"] == 0
    assert list(D.divergent_arms(recs)) == [("D", "GINE", "random", "C")]


def test_float_noise_between_agreeing_arms_is_not_a_divergence():
    recs = {
        _cell(at="A"): [{"graph_id": 1, "pred": 1, "confidence": 0.8}],
        _cell(at="B"): [{"graph_id": 1, "pred": 1, "confidence": 0.8}],
        _cell(at="C"): [{"graph_id": 1, "pred": 1,
                         "confidence": 0.8 + 1e-8}],
    }
    assert D.divergent_arms(recs) == {}
    assert all(v["conf_differs"] == 0
               for v in D.prediction_consensus(recs).values())


@needs_records
def test_the_committed_records_agree_with_the_independent_consensus_check():
    """Two implementations, written separately, must flag the same arms.

    ``molsanity.benchmark.crossed.prediction_consensus`` compares whole
    prediction vectors against a named suspect; msdata's compares per molecule
    against the other arms' majority. Run over every attributor, they must name
    the same arms -- and the premise must hold, i.e. the other arms agree among
    themselves (``n_consensus == 1``).
    """
    from molsanity.benchmark.crossed import prediction_consensus as pc_crossed

    mine = {(k[0], k[1], k[3], k[2]) for k in D.divergent_arms()}
    theirs = set()
    for at in sorted({k[2] for k in D.load_records()}):
        for key, row in pc_crossed(RECORDS, suspect=at).items():
            if row.get("suspect") == "disagree":
                assert row["n_consensus"] == 1, (key, at)
                theirs.add((key[0], key[1], at, key[2]))
    assert mine == theirs


@needs_records
def test_the_flagged_arms_are_marked_in_the_flagship_table():
    """Nothing may be quietly dropped: a flagged arm is printed and marked."""
    odd = D.odd_sample_arms()
    if not odd:
        pytest.skip("no odd-sample arm in the committed records")
    tex = "".join((ROOT / "paper" / "generated" / p).read_text()
                  for p in ("tab_tier1_1.tex", "tab_tier1_2.tex",
                            "tab_tier1_3.tex", "tab_tier1_4.tex"))
    assert "\\textsuperscript{s}" in tex
    assert tex.count("\\textsuperscript{s}") >= len(odd)
    assert "audited a different" in tex, "the caption must say what the mark is"
    for (ds, bb, at, sp) in odd:
        assert f"{ds}/{bb}/{sp}" in tex, (ds, bb, sp)


@needs_records
def test_no_occlusion_winner_is_bolded_inside_an_inert_block():
    """The bold would rank noise; the values stay, the emphasis goes.

    Read from the generated table, which is what the manuscript compiles.
    """
    inert = D.inert_datasets()
    if not inert:
        pytest.skip("no inert dataset in the committed records")
    for part in ("tab_tier1_1.tex", "tab_tier1_2.tex", "tab_tier1_3.tex",
                 "tab_tier1_4.tex"):
        p = ROOT / "paper" / "generated" / part
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            if not line.startswith(tuple(f"{ds} &" for ds in inert)):
                continue
            cols = line.split("&")
            # occ rho, Fid+, Fid- are columns 10, 11, 12 (1-indexed)
            for idx in (9, 10, 11):
                assert "\\textbf" not in cols[idx], line
                assert "\\textsuperscript{\\ddag}" in cols[idx], line
