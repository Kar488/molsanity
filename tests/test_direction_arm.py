"""The direction arm's reader, tested on records it writes itself.

The statistics are small; the ways they mislead are not. Each test here pins
one of them:

* a mean sign agreement with no baseline beside it is uninterpretable, so the
  reader must carry both and the edge must be their difference;
* an attributor that reports no direction must be listed as such, never
  entered at zero, or it drags an average it never contributed to;
* the two splits and the two seeds stay apart.
"""
from __future__ import annotations

import json

import pytest

pytest.importorskip("scipy")

from molsanity.benchmark.direction import (  # noqa: E402
    direction_vs_location, edge_over_chance, format_direction,
    load_direction_cells, shift_effect)


def _write(root, cell_id, seed, recs):
    # Cells sit directly under the arm's root: the same layout the committed
    # crossed artifacts use, so this fixture exercises the real path.
    d = root / cell_id / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(json.dumps(recs))


def _rec(agree, chance, auroc=0.5, n_scored=10, rho=0.1):
    return {"dir_weighted_sign_agreement": agree, "dir_weighted_chance": chance,
            "dir_sign_agreement": agree, "dir_chance": chance,
            "dir_signed_spearman": rho, "dir_n_scored": n_scored,
            "gt_auroc": auroc, "occ_spearman": 0.2}


@pytest.fixture()
def arm(tmp_path):
    root = tmp_path / "crippen"
    # Two directional attributors and one that reports no direction.
    _write(root, "CrippenLogP__GINE__IntegratedGradients__scaffold", 0,
           [_rec(0.80, 0.60, auroc=0.70)] * 4)
    _write(root, "CrippenLogP__GINE__InputXGradient__scaffold", 0,
           [_rec(0.62, 0.60, auroc=0.55)] * 4)
    _write(root, "CrippenLogP__GINE__Deconvolution__scaffold", 0,
           [_rec(0.50, 0.60, auroc=0.40)] * 4)
    _write(root, "CrippenLogP__GINE__GNNExplainer__scaffold", 0,
           [{"gt_auroc": 0.65, "dir_n_scored": 0}] * 4)
    # The same cells on the random split, uniformly better.
    _write(root, "CrippenLogP__GINE__IntegratedGradients__random", 0,
           [_rec(0.90, 0.60, auroc=0.80)] * 4)
    _write(root, "CrippenLogP__GINE__InputXGradient__random", 0,
           [_rec(0.70, 0.60, auroc=0.60)] * 4)
    _write(root, "CrippenLogP__GINE__Deconvolution__random", 0,
           [_rec(0.58, 0.60, auroc=0.45)] * 4)
    return root


def test_the_edge_is_agreement_minus_its_own_chance_baseline(arm):
    cells = {(c.attributor, c.split): c for c in load_direction_cells(arm)}
    c = cells[("IntegratedGradients", "scaffold")]
    assert c.edge == pytest.approx(0.20)
    assert cells[("Deconvolution", "scaffold")].edge == pytest.approx(-0.10), (
        "an attributor below its own chance baseline must report a negative "
        "edge, not be floored at zero")


def test_an_attributor_without_direction_is_listed_not_scored(arm):
    cells = load_direction_cells(arm)
    gnn = [c for c in cells if c.attributor == "GNNExplainer"]
    assert gnn and all(not c.has_direction for c in gnn)
    assert all(c.edge is None for c in gnn)

    e = edge_over_chance(cells)
    assert "GNNExplainer" in e["without_direction"]
    for table in e["with_direction"].values():
        assert "GNNExplainer" not in table, (
            "a method that reports no direction entered the scored table; at "
            "any value it would be read as a measurement it never made")


def test_splits_and_seeds_are_not_pooled(arm):
    e = edge_over_chance(load_direction_cells(arm))
    keys = set(e["with_direction"])
    # The backbone is part of the key too, so a second one cannot overwrite
    # the first; see the two-backbone tests at the end of this file.
    assert {("GINE", "scaffold", 0), ("GINE", "random", 0)} == keys


def test_direction_tracks_location_when_it_is_built_to(arm):
    """The fixture is monotone by construction, so the reader must see it."""
    out = direction_vs_location(load_direction_cells(arm))
    rho, _p, n = out[("GINE", "scaffold", 0)]
    assert n == 3
    assert rho == pytest.approx(1.0), (
        "the fixture orders the three attributors identically on location and "
        "direction; anything but +1 means the pairing is wrong")


def test_the_shift_effect_pairs_each_attributor_with_itself(arm):
    eff = shift_effect(load_direction_cells(arm))
    assert eff[("GINE", "IntegratedGradients", 0)][2] == pytest.approx(-0.10)
    assert eff[("GINE", "Deconvolution", 0)][2] == pytest.approx(-0.08)
    assert ("GINE", "GNNExplainer", 0) not in eff


def test_a_cell_present_on_one_split_only_is_dropped_from_the_shift(arm):
    _write(arm, "CrippenLogP__GINE__Saliency__scaffold", 0,
           [_rec(0.75, 0.60)] * 4)
    eff = shift_effect(load_direction_cells(arm))
    assert ("GINE", "Saliency", 0) not in eff, (
        "an unpaired cell must narrow the comparison, not be differenced "
        "against another attributor's random-split value")


def test_the_markdown_table_marks_the_undirected_rows_rather_than_zeroing_them(arm):
    md = format_direction(load_direction_cells(arm))
    row = [ln for ln in md.splitlines() if "GNNExplainer" in ln]
    assert len(row) == 1
    assert "0.000" not in row[0] and "—" in row[0]
    assert "0.650" in row[0], "its location score should still be shown"


def test_single_sign_share_counts_only_genuinely_single_signed_molecules(
        tmp_path):
    """The detector must not fire on an attribution that does vary its sign.

    ``single_sign_share`` infers "every atom got the same sign" from the
    weighted agreement landing exactly on the chance baseline or its
    complement. That inference is what the paper's mechanism paragraph rests
    on, so it is checked on records whose answer is constructed, not on the
    arm's own output.
    """
    from molsanity.benchmark.direction import single_sign_share

    # chance = 0.7 (majority mass positive). A constant-positive attribution
    # scores exactly 0.7; a constant-negative one exactly 0.3; an attribution
    # that varies lands somewhere else.
    recs = [
        {"dir_weighted_sign_agreement": 0.7, "dir_weighted_chance": 0.7,
         "dir_n_scored": 20},                               # all +, counted
        {"dir_weighted_sign_agreement": 0.3, "dir_weighted_chance": 0.7,
         "dir_n_scored": 20},                               # all -, counted
        {"dir_weighted_sign_agreement": 0.55, "dir_weighted_chance": 0.7,
         "dir_n_scored": 20},                               # mixed, not counted
        {"dir_weighted_sign_agreement": 0.7, "dir_weighted_chance": 0.7,
         "dir_n_scored": 2},                                # too small, skipped
    ]
    root = tmp_path / "crippen"
    _write(root, "CrippenLogP__GINE__IntegratedGradients__scaffold", 0, recs)

    got = single_sign_share(root, min_scored=5)
    assert got == {"IntegratedGradients": (2, 3)}, got


def test_single_sign_share_is_empty_without_an_arm(tmp_path):
    from molsanity.benchmark.direction import single_sign_share

    assert single_sign_share(tmp_path) == {}


# --------------------------------------------------------------------------- #
# Two backbones must stay apart.
#
# The arm shipped as GINE-only. Every grouping below was keyed by
# (split, seed) or (attributor, seed), so a second backbone's cells would have
# silently overwritten the first's, or been pooled into one coefficient that
# mixes an attributor effect with a backbone effect -- the exact error
# sec:crossed exists to avoid, one level down. These pin the separation.
# --------------------------------------------------------------------------- #

def _two_backbone_arm(tmp_path):
    root = tmp_path / "crippen"
    for bb, edge in (("GINE", 0.80), ("GPS", 0.30)):
        for att in ("IntegratedGradients", "InputXGradient", "GuidedBackprop"):
            for split, seed in (("scaffold", 0), ("random", 0)):
                _write(root, f"CrippenLogP__{bb}__{att}__{split}", seed,
                       [_rec(edge, 0.60, auroc=0.70)] * 4)
    return root


def test_two_backbones_do_not_overwrite_each_other(tmp_path):
    from molsanity.benchmark.direction import edge_over_chance

    cells = load_direction_cells(_two_backbone_arm(tmp_path))
    assert {c.backbone for c in cells} == {"GINE", "GPS"}
    e = edge_over_chance(cells)["with_direction"]
    backbones = {k[0] for k in e}
    assert backbones == {"GINE", "GPS"}, (
        "edge_over_chance must key on the backbone; without it the second "
        f"backbone replaces the first. Got keys: {sorted(e)}")
    # Both backbones' numbers survive, and they are the ones written.
    gine = e[("GINE", "scaffold", 0)]["IntegratedGradients"][0]
    gps = e[("GPS", "scaffold", 0)]["IntegratedGradients"][0]
    assert gine == pytest.approx(0.20)
    assert gps == pytest.approx(-0.30)


def test_location_vs_direction_is_computed_within_a_backbone(tmp_path):
    cells = load_direction_cells(_two_backbone_arm(tmp_path))
    dv = direction_vs_location(cells)
    assert dv, "expected at least one block"
    for key in dv:
        assert len(key) == 3 and key[0] in {"GINE", "GPS"}, (
            f"block key {key} does not name a backbone, so the coefficient "
            "pools two architectures into one number")
    # Three attributors per (backbone, split, seed) block, not six pooled.
    assert all(k == 3 for (_r, _p, k) in dv.values())


def test_shift_effect_pairs_within_a_backbone(tmp_path):
    cells = load_direction_cells(_two_backbone_arm(tmp_path))
    eff = shift_effect(cells)
    assert eff
    for key in eff:
        assert len(key) == 3 and key[0] in {"GINE", "GPS"}, (
            f"{key} does not name a backbone, so a scaffold-vs-random "
            "difference could be taken across two architectures")


# --- backfilling the direction columns into a committed RESULTS.md ---------
#
# The direction columns were added to the regression table after this arm had
# already been run, so the committed rows were written without them. The
# backfill re-reads each cell's own aggregate.json rather than hand-editing
# the table, and these tests pin the two properties that matter: it fills the
# direction columns from the artifact, and it touches nothing else.

def _arm_with_results_md(root):
    """An arm with one cell, its aggregate, and a RESULTS.md row for it."""
    from molsanity.reporting import update_results_md

    cell = "Crip__GINE__IG__scaffold"
    _write(root, cell, 0, [_rec(0.40, 0.70)])
    (root / cell / "seed-0" / "aggregate.json").write_text(json.dumps({
        "dir_weighted_sign_agreement": {"mean": 0.40},
        "dir_weighted_chance": {"mean": 0.70},
        "dir_signed_spearman": {"mean": -0.25},
    }))
    update_results_md([{
        "task": "graph-regression", "dataset": "Crip", "backbone": "GINE",
        "attributor": "IG", "split": "scaffold", "seed": 0, "n_mol": 20,
        "rmse": 1.25, "mae": 0.9, "r2": 0.7, "occ_spearman": 0.31,
    }], root / "RESULTS.md")
    return root / "RESULTS.md"


def test_the_backfill_fills_direction_from_the_logged_aggregate(tmp_path):
    from molsanity.benchmark.direction import backfill_direction_columns
    from molsanity.reporting import _parse_existing_rows

    path = _arm_with_results_md(tmp_path)
    assert backfill_direction_columns(tmp_path) == 1

    row = _parse_existing_rows(path)[("Crip", "GINE", "IG", "scaffold", 0)]
    assert float(row["dir_agree"]) == pytest.approx(0.40)
    assert float(row["dir_chance"]) == pytest.approx(0.70)
    assert float(row["dir_rho"]) == pytest.approx(-0.25)
    # The agreement is BELOW its chance baseline, which is the whole point of
    # writing the two side by side: 0.40 alone looks like a poor score, and
    # only the pair shows it is worse than a constant-sign guess.
    assert float(row["dir_agree"]) < float(row["dir_chance"])


def test_the_backfill_leaves_every_other_column_alone(tmp_path):
    from molsanity.benchmark.direction import backfill_direction_columns
    from molsanity.reporting import _parse_existing_rows

    path = _arm_with_results_md(tmp_path)
    before = _parse_existing_rows(path)
    backfill_direction_columns(tmp_path)
    after = _parse_existing_rows(path)

    assert set(before) == set(after), "the backfill dropped or added a row"
    key = ("Crip", "GINE", "IG", "scaffold", 0)
    for col in ("rmse", "mae", "r2", "occ_spearman", "n_mol"):
        assert after[key][col] == before[key][col], f"{col} was altered"


def test_the_backfill_is_idempotent(tmp_path):
    from molsanity.benchmark.direction import backfill_direction_columns
    from molsanity.reporting import _parse_existing_rows

    path = _arm_with_results_md(tmp_path)
    backfill_direction_columns(tmp_path)
    once = path.read_text()
    backfill_direction_columns(tmp_path)
    assert path.read_text() == once, "a second backfill changed the file"
    assert len(_parse_existing_rows(path)) == 1


def test_the_backfill_does_nothing_without_a_results_file(tmp_path):
    from molsanity.benchmark.direction import backfill_direction_columns

    _write(tmp_path, "Crip__GINE__IG__scaffold", 0, [_rec(0.4, 0.7)])
    assert backfill_direction_columns(tmp_path) == 0
    assert not (tmp_path / "RESULTS.md").exists()
