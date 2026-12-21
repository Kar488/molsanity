"""Does the per-checkpoint selection test ask the right question?

``scripts/selection_rerun.py`` re-asks the manuscript's selection question once
per (dataset, backbone, split, **seed**) instead of once per cell. The ways it
could be wrong are specific, and each gets a test: a chance guard that silently
never fires because the predictor AUC failed to parse; a guard that throws away
a family's healthy seeds along with its bad one; "agreement" that a one-seed
family can satisfy vacuously; and a significance count that credits a rank test
rejecting with no difference on the median molecule.

The committed report is pinned byte-for-byte, so a change to the records or to
the arithmetic has to be re-stated rather than absorbed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "paper" / "figs"))

selection_rerun = pytest.importorskip("selection_rerun")
from selection_rerun import (AUC_FLOOR, GAP_FLOOR, agreement,  # noqa: E402
                            benjamini_hochberg, format_report, load_seeded_records,
                            main, per_seed_report, read_per_seed_auc,
                            seed_selection_test, summary)

SELECTION = REPO / "results" / "artifacts" / "selection"
REPORT = REPO / "results" / "SELECTION_RERUN.md"

ATTRS = ("GuidedBackprop", "IntegratedGradients", "Saliency")


def _recs(gt, faith, n=20):
    """One attributor's records: constant ``gt_auroc`` and faithfulness."""
    return [{"graph_id": i, "gt_auroc": gt, "occ_spearman": faith,
             "fidelity_plus": faith, "characterization": faith}
            for i in range(n)]


def _family(gt_and_faith):
    return {a: _recs(gt, faith) for a, (gt, faith) in gt_and_faith.items()}


def _write(root, dataset, backbone, split, seed, by_attr):
    for attr, recs in by_attr.items():
        d = root / f"{dataset}__{backbone}__{attr}__{split}" / f"seed-{seed}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "records.json").write_text(json.dumps(recs))


def _results_md(rows):
    """A minimal RESULTS.md matrix carrying one (cell, seed) AUC per row."""
    head = "| dataset | backbone | attributor | split | seed | auc |"
    sep = "| --- | --- | --- | --- | --- | --- |"
    body = [f"| {d} | {b} | {a} | {s} | {seed} | {auc} |"
            for d, b, a, s, seed, auc in rows]
    return "\n".join(["# r", "", head, sep, *body, ""])


# --- the unit the test is asked at -----------------------------------------

def test_one_seed_is_one_test_and_nothing_is_averaged_across_seeds(tmp_path):
    # Seed 0 ranks GuidedBackprop best on ground truth; seed 1 ranks Saliency
    # best. Pooling would average them into a single verdict; this asks twice.
    _write(tmp_path, "D", "GINE", "scaffold", 0,
           _family({"GuidedBackprop": (0.9, 0.9), "Saliency": (0.1, 0.1)}))
    _write(tmp_path, "D", "GINE", "scaffold", 1,
           _family({"GuidedBackprop": (0.1, 0.1), "Saliency": (0.9, 0.9)}))
    (tmp_path / "RESULTS.md").write_text(_results_md(
        [("D", "GINE", a, "scaffold", s, 0.9)
         for a in ("GuidedBackprop", "Saliency") for s in (0, 1)]))

    rep = per_seed_report(tmp_path)
    assert set(rep) == {("D", "GINE", "scaffold", 0.0),
                        ("D", "GINE", "scaffold", 1.0)}
    assert rep[("D", "GINE", "scaffold", 0.0)]["gt_best"] == "GuidedBackprop"
    assert rep[("D", "GINE", "scaffold", 1.0)]["gt_best"] == "Saliency"


def test_a_cell_with_one_attributor_is_not_a_selection_test():
    assert seed_selection_test({"Saliency": _recs(0.9, 0.9)}, 0.9) is None


def test_an_attributor_with_no_ground_truth_is_dropped():
    cells = {"Saliency": _recs(float("nan"), 0.9),
             "GuidedBackprop": _recs(0.8, 0.1)}
    # Only one attributor has a usable gt_auroc, so there is nothing to rank.
    assert seed_selection_test(cells, 0.9) is None


# --- the chance guard, per seed --------------------------------------------

def test_a_sub_chance_seed_is_excluded_and_its_siblings_are_not(tmp_path):
    for seed, auc in ((0, 0.9), (1, 0.9), (2, 0.3)):
        _write(tmp_path, "D", "GINE", "scaffold", seed,
               _family({"GuidedBackprop": (0.9, 0.9), "Saliency": (0.1, 0.1)}))
    (tmp_path / "RESULTS.md").write_text(_results_md(
        [("D", "GINE", a, "scaffold", s, auc)
         for a in ("GuidedBackprop", "Saliency")
         for s, auc in ((0, 0.9), (1, 0.9), (2, 0.3))]))

    rep = per_seed_report(tmp_path)
    assert "excluded" in rep[("D", "GINE", "scaffold", 2.0)]
    # The point of asking per seed: a family with one bad checkpoint still has
    # two perfectly askable ones. Pooling on the worst seed loses all three.
    assert [("excluded" in rep[("D", "GINE", "scaffold", float(s))])
            for s in (0, 1)] == [False, False]


def test_the_guard_reads_a_real_auc_and_is_not_vacuous(tmp_path):
    # A guard that never fires because the AUC never parsed would pass every
    # other test in this file. So: the parse is asserted directly.
    _write(tmp_path, "D", "GINE", "scaffold", 0,
           _family({"GuidedBackprop": (0.9, 0.9), "Saliency": (0.1, 0.1)}))
    (tmp_path / "RESULTS.md").write_text(_results_md(
        [("D", "GINE", a, "scaffold", 0, 0.42) for a in ATTRS[:2]]))
    assert read_per_seed_auc(tmp_path) == {("D", "GINE", "scaffold", 0.0): 0.42}
    assert "excluded" in per_seed_report(tmp_path)[("D", "GINE", "scaffold", 0.0)]


def test_the_committed_root_parses_one_auc_per_family():
    aucs = read_per_seed_auc(SELECTION)
    recs = load_seeded_records(SELECTION)
    families = {(d, b, s, seed) for d, b, _a, s, seed in recs}
    assert families <= set(aucs), "a family whose predictor AUC did not parse"
    assert len(aucs) == len(families) == 30


def test_every_arm_of_a_seed_agrees_on_the_predictor_auc():
    """The AUC is a property of the checkpoint, so taking the first row that
    mentions a (cell, seed) is only safe if every row agrees. Checked, rather
    than assumed, because ``read_per_seed_auc`` uses ``setdefault``."""
    import msdata as D
    txt = (SELECTION / "RESULTS.md").read_text()
    seen: dict[tuple, set] = {}
    for header, rows in D._md_tables(txt):
        if not {"dataset", "backbone", "split", "seed", "auc"} <= set(header):
            continue
        for r in D._to_recs(header, rows):
            if r.get("auc") is None:
                continue
            key = (r["dataset"], r["backbone"], r["split"], r["seed"])
            seen.setdefault(key, set()).add(round(float(r["auc"]), 6))
    disagreeing = {k: v for k, v in seen.items() if len(v) > 1}
    assert not disagreeing, disagreeing


# --- agreement across seeds -------------------------------------------------

def test_a_family_with_one_tested_seed_cannot_agree(tmp_path):
    _write(tmp_path, "D", "GINE", "scaffold", 0,
           _family({"GuidedBackprop": (0.9, 0.9), "Saliency": (0.1, 0.1)}))
    (tmp_path / "RESULTS.md").write_text(_results_md(
        [("D", "GINE", a, "scaffold", 0, 0.9) for a in ATTRS[:2]]))
    (row,) = agreement(per_seed_report(tmp_path))
    assert (row["n_tested"], row["agree"]) == (1, False)


def test_identical_seeds_agree(tmp_path):
    for seed in (0, 1, 2):
        _write(tmp_path, "D", "GINE", "scaffold", seed,
               _family({"GuidedBackprop": (0.9, 0.9), "Saliency": (0.1, 0.1)}))
    (tmp_path / "RESULTS.md").write_text(_results_md(
        [("D", "GINE", a, "scaffold", s, 0.9)
         for a in ("GuidedBackprop", "Saliency") for s in (0, 1, 2)]))
    (row,) = agreement(per_seed_report(tmp_path))
    assert row["agree"] and row["gt_best"] == ["GuidedBackprop"]
    assert row["n_mismatch"] == 0


def test_a_family_that_changes_its_mind_does_not_agree(tmp_path):
    _write(tmp_path, "D", "GINE", "scaffold", 0,
           _family({"GuidedBackprop": (0.9, 0.9), "Saliency": (0.1, 0.1)}))
    _write(tmp_path, "D", "GINE", "scaffold", 1,
           _family({"GuidedBackprop": (0.1, 0.9), "Saliency": (0.9, 0.1)}))
    (tmp_path / "RESULTS.md").write_text(_results_md(
        [("D", "GINE", a, "scaffold", s, 0.9)
         for a in ("GuidedBackprop", "Saliency") for s in (0, 1)]))
    (row,) = agreement(per_seed_report(tmp_path))
    assert not row["agree"]
    # The pick never moved -- the ground truth did. That is the finding, and
    # it is the reason agreement is checked on gt_best as well as the pick.
    assert row["picks"]["occ_spearman"] == ["GuidedBackprop"]
    assert row["gt_best"] == ["GuidedBackprop", "Saliency"]


def test_an_excluded_seed_is_named_not_merged(tmp_path):
    for seed, auc in ((0, 0.9), (1, 0.2)):
        _write(tmp_path, "D", "GINE", "scaffold", seed,
               _family({"GuidedBackprop": (0.9, 0.9), "Saliency": (0.1, 0.1)}))
    (tmp_path / "RESULTS.md").write_text(_results_md(
        [("D", "GINE", a, "scaffold", s, auc)
         for a in ("GuidedBackprop", "Saliency")
         for s, auc in ((0, 0.9), (1, 0.2))]))
    (row,) = agreement(per_seed_report(tmp_path))
    assert (row["n_seeds"], row["n_tested"], row["excluded_seeds"]) \
        == (2, 1, [1.0])


# --- significance arithmetic -----------------------------------------------

def test_benjamini_hochberg_matches_the_textbook_case():
    # Five p-values, alpha 0.05: sorted thresholds are .01 .02 .03 .04 .05.
    # 0.001 and 0.008 clear theirs; 0.039 does not clear 0.03, so k stops at 2.
    assert benjamini_hochberg([0.001, 0.008, 0.039, 0.041, 0.9]) == pytest.approx(0.02)
    assert benjamini_hochberg([0.2, 0.3, 0.4]) == 0.0
    assert benjamini_hochberg([]) == 0.0
    assert benjamini_hochberg([float("nan"), 0.001]) == pytest.approx(0.05)


def test_benjamini_hochberg_takes_the_largest_k_not_the_first_failure():
    # n=4, so the thresholds are .0125 .025 .0375 .05. The second p-value
    # (0.03) misses its 0.025, but the third and fourth clear theirs, and BH
    # takes the LARGEST k that clears, not the last before a failure.
    # Stopping at the first failure would return 0.0125 and drop three
    # rejections the procedure makes.
    assert benjamini_hochberg([0.001, 0.03, 0.035, 0.05]) == pytest.approx(0.05)


def test_a_rank_test_with_no_median_difference_is_counted_apart():
    """71 of the re-run's 78 mismatches reject at BH 0.05, but 19 of those have
    a median paired gap of exactly 0. Reporting 71 as the cost of a wrong
    selection would credit a rank rejection with a difference it did not
    measure, so the two counts are kept separate."""
    s = summary(per_seed_report(SELECTION), agreement(per_seed_report(SELECTION)))
    assert s["n_significant_zero_gap"] > 0
    assert s["n_costly"] <= s["n_significant"] - s["n_significant_zero_gap"]


# --- the committed re-run ---------------------------------------------------

def test_the_committed_rerun_reproduces_its_published_numbers():
    rep = per_seed_report(SELECTION)
    s = summary(rep, agreement(rep))
    assert (s["n_families"], s["n_tested"], s["n_excluded"]) == (30, 30, 0)
    assert (s["n_selections"], s["n_mismatch"]) == (90, 78)
    # Re-stated 2026-12-21, not absorbed. The MUTAG and MolMotif cells of the
    # selection arm were replaced by the reproduction run (the committed ones
    # were proven irreproducible), so every per-molecule record those rank
    # tests read is different. What did NOT move is everything that is a
    # property of the design rather than of the numbers: 30 families, all 30
    # tested, 0 excluded by the chance guard, 90 selections, 78 mismatches,
    # 10 multi-seed families and 0 of them agreeing. What moved:
    #   n_significant          71 -> 75
    #   n_significant_zero_gap 19 -> 15
    #   n_costly               51 -> 56
    #   n_gt_best_stable        2 -> 4
    #   pick_stable_by_metric  fidelity_plus 1 -> 2, characterization 2 -> 3
    # The direction is the same in every case and none of it changes the
    # paper's claim, which is that selection disagrees with ground truth far
    # more often than it agrees: 78 of 90 before and after.
    assert s["n_significant"] == 75
    assert s["n_significant_zero_gap"] == 15
    assert s["n_costly"] == 56
    assert (s["n_multiseed_families"], s["n_agree"]) == (10, 0)
    assert s["n_gt_best_stable"] == 4
    assert s["pick_stable_by_metric"] == {"occ_spearman": 2,
                                          "fidelity_plus": 2,
                                          "characterization": 3}


def test_no_checkpoint_in_the_rerun_is_at_or_below_chance():
    """The guard excludes nothing here, which is a measurement and not a
    reason to drop it: the pre-guard pass of this same re-run had a
    MUTAG/GINE/scaffold seed 2 at test AUC 0.240 (see LIMITATIONS.md).

    Re-stated 2026-12-21: the reproduction run replaced the MUTAG and MolMotif
    checkpoints, so the weakest family's AUC moved 0.752 -> 0.636. It is the
    same family that was 0.240 before the guard existed -- MUTAG/GINE/scaffold
    seed 2 -- so the weak point of this arm has not moved, only its value. It
    is still comfortably above the floor and still excludes nothing.
    """
    aucs = read_per_seed_auc(SELECTION)
    assert min(aucs.values()) > AUC_FLOOR
    assert min(aucs.values()) == pytest.approx(0.636, abs=5e-4)
    weakest = min(aucs, key=aucs.get)
    assert weakest[:3] == ("MUTAG", "GINE", "scaffold"), weakest


def test_every_family_of_the_rerun_has_three_seeds():
    recs = load_seeded_records(SELECTION)
    by_cell: dict[tuple, set] = {}
    for d, b, a, s, seed in recs:
        by_cell.setdefault((d, b, a, s), set()).add(seed)
    assert len(by_cell) == 70
    assert {frozenset(v) for v in by_cell.values()} == {frozenset({0.0, 1.0, 2.0})}


@pytest.mark.skipif(not REPORT.exists(), reason="report not generated")
def test_the_committed_report_is_what_the_code_produces():
    from selection_rerun import (attributor_insensitivity, format_comparison,
                                 format_insensitivity, gating_comparison)
    rep = per_seed_report(SELECTION)
    text = format_report(rep, agreement(rep))
    text += "\n\n" + format_comparison(gating_comparison(SELECTION))
    text += "\n\n" + format_insensitivity(attributor_insensitivity(SELECTION))
    expected = ("# The selection test, asked once per checkpoint\n\n```\n"
                + text + "\n```\n")
    assert REPORT.read_text() == expected, (
        "results/SELECTION_RERUN.md is stale -- regenerate it with "
        "`make selection-rerun`")


# --- the CLI ----------------------------------------------------------------

def test_a_missing_root_is_reported_not_crashed(tmp_path, capsys):
    assert main([str(tmp_path / "nope")]) == 2
    assert "no such records root" in capsys.readouterr().out


def test_json_output_lists_every_family(capsys):
    assert main([str(SELECTION), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload["families"]) == 30
    assert len(payload["agreement"]) == 10


def test_the_gap_floor_is_documented_where_it_is_used():
    assert 0 < GAP_FLOOR < 1
    assert "GAP_FLOOR" in Path(selection_rerun.__file__).read_text()


def test_the_gating_comparison_is_paired_and_reports_what_it_empties():
    """Beat 4 of the paper. Three properties, each a way it could mislead:
    the comparison must be PAIRED (an unpaired gain could come entirely from
    the gate discarding hard cells), the emptied cells must be named rather
    than dropped, and the threshold must be the package's published one rather
    than anything tuned here."""
    from selection_rerun import RELIANCE_THRESHOLD, gating_comparison
    c = gating_comparison(SELECTION)
    assert c["reliance_threshold"] == RELIANCE_THRESHOLD == 0.5
    assert c["n_paired"] == 8
    assert (c["n_stable_ungated"], c["n_stable_gated"]) == (2, 6)
    assert (c["n_improved"], c["n_worsened"]) == (5, 1)
    # Improvement and worsening must account for every change; the rest are
    # cells that were already stable or are unstable either way.
    assert (c["n_improved"] + c["n_worsened"] + c["n_stable_both"]
            + c["n_unstable_both"]) == c["n_paired"]
    assert c["emptied_by_gate"] == ["MolMotif/GINE/random",
                                    "MolMotif/GINE/scaffold"]
    # Underpowered on this design, and the report must say so rather than
    # presenting a direction as a result.
    assert c["mcnemar_p"] == pytest.approx(0.219, abs=5e-4)
    assert c["significant"] is False


def test_an_emptied_cell_is_named_with_the_number_that_emptied_it():
    from selection_rerun import emptied_survival
    surv = emptied_survival(SELECTION)
    assert set(surv) == {"MolMotif/GINE/random", "MolMotif/GINE/scaffold"}
    # The scaffold cell retains no molecule at all whose key the model reads,
    # which is a benchmark cell with no usable ground truth rather than a
    # casualty of the gate.
    assert surv["MolMotif/GINE/scaffold"] == 0.0
    assert 0 < surv["MolMotif/GINE/random"] < 0.2


def test_gating_keeps_the_molecule_set_identical_across_arms():
    """The gate must not reintroduce the defect consensus_gate exists to catch.
    Reliance is a property of (model, molecule), so every arm of a (cell, seed)
    must agree about it -- checked here rather than assumed, because the gated
    comparison would silently acquire per-arm denominators if it did not hold."""
    import math as _m
    from selection_rerun import load_seeded_records
    recs = load_seeded_records(SELECTION)
    fam: dict = {}
    for (ds, bb, at, sp, seed), rows in recs.items():
        fam.setdefault((ds, bb, sp, seed), {})[at] = {
            r["graph_id"]: r.get("rationale_reliance") for r in rows}
    compared = 0
    for arms in fam.values():
        names = sorted(arms)
        base = arms[names[0]]
        for a in names[1:]:
            for g, v in arms[a].items():
                if g not in base:
                    continue
                compared += 1
                b = base[g]
                if v is None or b is None:
                    assert v is b
                elif _m.isnan(v) or _m.isnan(b):
                    assert _m.isnan(v) and _m.isnan(b)
                else:
                    assert abs(v - b) < 1e-9
    assert compared > 30_000


# --- does the verdict depend on which attributors were affordable? ----------

def test_dropping_an_attributor_actually_removes_it_from_the_pool():
    """The guard on every test below: if ``drop`` were ignored, the
    insensitivity result would be three copies of the same run and would look
    reassuring for the wrong reason."""
    full = per_seed_report(SELECTION)
    cut = per_seed_report(SELECTION, drop=frozenset({"SubgraphX"}))
    names_full = {a for r in full.values() for a in r["attributors"]}
    names_cut = {a for r in cut.values() for a in r["attributors"]}
    assert "SubgraphX" in names_full
    assert "SubgraphX" not in names_cut
    assert names_cut == names_full - {"SubgraphX"}


def test_the_gating_result_does_not_depend_on_the_attributor_pool():
    """Why this test exists: SubgraphX was left out of the backbone extension
    for cost, and PGExplainer cannot run on AttentiveFP at all, so the
    extension's AttentiveFP cells carry five arms where the others carry six.
    Those omissions are only harmless if the verdict is the same without them."""
    from selection_rerun import attributor_insensitivity
    ins = attributor_insensitivity(SELECTION)
    assert ins["n_subsets"] == 3
    assert [r["n_attributors"] for r in ins["runs"]] == [7, 6, 5]
    assert [r["dropped"] for r in ins["runs"]] == [
        [], ["SubgraphX"], ["PGExplainer", "SubgraphX"]]
    for r in ins["runs"]:
        assert (r["n_paired"], r["n_stable_ungated"], r["n_stable_gated"]) \
            == (8, 2, 6)
        assert (r["n_improved"], r["n_worsened"]) == (5, 1)
        assert r["mcnemar_p"] == pytest.approx(0.219, abs=5e-4)
    assert ins["invariant"] is True


def test_the_insensitivity_report_says_plainly_when_it_is_not_invariant():
    """A false ``invariant`` must read as a problem, not as a footnote."""
    from selection_rerun import format_insensitivity
    broken = {"n_subsets": 2, "invariant": False, "runs": [
        {"dropped": [], "n_attributors": 7, "n_paired": 8,
         "n_stable_ungated": 2, "n_stable_gated": 6, "n_improved": 5,
         "n_worsened": 1, "mcnemar_p": 0.219},
        {"dropped": ["SubgraphX"], "n_attributors": 6, "n_paired": 8,
         "n_stable_ungated": 2, "n_stable_gated": 3, "n_improved": 2,
         "n_worsened": 1, "mcnemar_p": 1.0}]}
    text = format_insensitivity(broken)
    assert "NOT invariant" in text
    assert "SubgraphX" in text
