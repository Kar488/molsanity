"""The cross-backbone attributor comparison must not be able to flatter itself.

The claim this analysis supports is a negative one: which attributor leads is
a property of the backbone, not of the attributor. A negative claim is easy to
manufacture by accident -- drop an arm here, compare panels of different sizes
there, let one reversing method carry the whole effect -- and none of those
mistakes would show up in the printed numbers.

These tests pin the refusals and the controls rather than the arithmetic:

* panels of different sizes are never compared;
* the two record roots may not overlap;
* the attributor set is derived from the data, not asserted;
* the same-backbone-different-seed control really varies the seed; and
* on the committed data, the control beats the crossed comparison on both
  metrics and in every leave-one-attributor-out subset.

The last of these is the one that would catch the result quietly reversing if
the underlying records are ever recomputed.
"""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "attributor_transport.py"


def _load():
    spec = importlib.util.spec_from_file_location("_attr_transport", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AT = _load()

# --- fixtures --------------------------------------------------------------

ATTRS = ["A", "B", "C"]


def _write(root: Path, ds: str, bb: str, at: str, sp: str, seed: int,
           gt: float, occ: float = 0.0) -> None:
    d = root / f"{ds}__{bb}__{at}__{sp}" / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "aggregate.json").write_text(json.dumps({
        "gt_auroc": {"name": "gt_auroc", "mean": gt, "n": 10},
        "occ_spearman": {"name": "occ_spearman", "mean": occ, "n": 10},
    }))


def _cells(root: Path) -> dict:
    return AT.load_cells(root)


# --- the value reader ------------------------------------------------------

def test_the_metric_is_read_from_the_summary_mean():
    agg = {"gt_auroc": {"name": "gt_auroc", "mean": 0.75, "median": 0.9}}
    assert AT._value(agg, "gt_auroc") == pytest.approx(0.75)


def test_a_bare_number_is_still_read():
    assert AT._value({"gt_auroc": 0.5}, "gt_auroc") == pytest.approx(0.5)


@pytest.mark.parametrize("bad", [
    None,
    {"gt_auroc": None},
    {"gt_auroc": {"name": "gt_auroc"}},            # summary with no mean
    {"gt_auroc": {"mean": float("nan")}},
    {"gt_auroc": float("nan")},
    {"gt_auroc": "0.5"},                            # a string is not a number
    {"gt_auroc": True},                             # nor is a bool
])
def test_an_unusable_metric_is_skipped_not_coerced(bad):
    agg = {} if bad is None else bad
    assert AT._value(agg, "gt_auroc") is None


# --- loading ---------------------------------------------------------------

def test_overlapping_roots_are_refused(tmp_path, monkeypatch):
    """The two roots are meant to be disjoint in backbone. If they ever stop
    being, one root's value would silently win the merge."""
    a, b = tmp_path / "a", tmp_path / "b"
    _write(a, "DS", "GINE", "A", "scaffold", 0, 0.5)
    _write(b, "DS", "GINE", "A", "scaffold", 0, 0.9)
    monkeypatch.setattr(AT, "GINE_ROOT", a)
    monkeypatch.setattr(AT, "BB_ROOT", b)
    with pytest.raises(ValueError, match="overlap"):
        AT.load_all()


def test_a_directory_that_is_not_a_cell_is_ignored(tmp_path):
    _write(tmp_path, "DS", "GINE", "A", "scaffold", 0, 0.5)
    (tmp_path / "not_a_cell").mkdir()
    (tmp_path / "RESULTS.md").write_text("x")
    assert len(_cells(tmp_path)) == 1


# --- the attributor set ----------------------------------------------------

def test_the_common_set_is_the_intersection_not_the_union(tmp_path):
    """SubgraphX ran on GINE only. It must drop out of the crossed
    comparison by derivation, not because a constant says so."""
    for at in ["A", "B", "Extra"]:
        _write(tmp_path, "DS", "GINE", at, "scaffold", 0, 0.5)
    for at in ["A", "B"]:
        _write(tmp_path, "DS", "GCN", at, "scaffold", 0, 0.5)
    cells = _cells(tmp_path)
    assert AT.common_attributors(cells) == ["A", "B"]
    assert AT.dropped_attributors(cells, ["A", "B"]) == {"GINE": ["Extra"]}


def test_a_missing_reference_backbone_is_an_error(tmp_path):
    _write(tmp_path, "DS", "GCN", "A", "scaffold", 0, 0.5)
    with pytest.raises(ValueError, match="reference backbone"):
        AT.common_attributors(_cells(tmp_path))


# --- panels ----------------------------------------------------------------

def test_a_panel_missing_an_attributor_is_dropped_whole(tmp_path):
    """A ranking over two of three arms is not the same object as a ranking
    over three, and comparing them would compare different things."""
    for at in ATTRS:
        _write(tmp_path, "DS", "GINE", at, "scaffold", 0, 0.5)
    for at in ATTRS[:2]:                       # GCN is missing C
        _write(tmp_path, "DS", "GCN", at, "scaffold", 0, 0.5)
    pan = AT.panel(_cells(tmp_path), ATTRS, "gt_auroc")
    assert ("DS", "scaffold", 0, "GINE") in pan
    assert ("DS", "scaffold", 0, "GCN") not in pan


def test_a_null_metric_removes_the_whole_panel_not_just_the_arm(tmp_path):
    for at in ATTRS:
        _write(tmp_path, "DS", "GINE", at, "scaffold", 0, 0.5)
    bad = tmp_path / "DS__GINE__C__scaffold" / "seed-0" / "aggregate.json"
    bad.write_text(json.dumps({"gt_auroc": {"mean": None}}))
    pan = AT.panel(_cells(tmp_path), ATTRS, "gt_auroc")
    assert pan == {}


# --- transport -------------------------------------------------------------

def _two_backbones(tmp_path, gine: list[float], other: list[float],
                   seed: int = 0) -> dict:
    for at, v in zip(ATTRS, gine):
        _write(tmp_path, "DS", "GINE", at, "scaffold", seed, v)
    for at, v in zip(ATTRS, other):
        _write(tmp_path, "DS", "GCN", at, "scaffold", seed, v)
    return _cells(tmp_path)


def test_an_identical_ranking_transports_perfectly(tmp_path):
    cells = _two_backbones(tmp_path, [0.9, 0.6, 0.3], [0.8, 0.5, 0.2])
    t = AT.transport(cells, ATTRS, "gt_auroc")
    assert t["n"] == 1
    assert t["mean_rho"] == pytest.approx(1.0)
    assert t["n_top1_agree"] == 1


def test_a_reversed_ranking_is_reported_as_reversed(tmp_path):
    cells = _two_backbones(tmp_path, [0.9, 0.6, 0.3], [0.2, 0.5, 0.8])
    t = AT.transport(cells, ATTRS, "gt_auroc")
    assert t["mean_rho"] == pytest.approx(-1.0)
    assert t["n_top1_agree"] == 0
    assert t["rows"][0]["ref_best"] != t["rows"][0]["backbone_best"]


def test_a_flat_panel_is_excluded_rather_than_correlated(tmp_path):
    """Six attributors spread over a thousandth of AUROC carry no ordering.
    Correlating them contributes an arbitrary sign, so they are counted out."""
    flat = AT.MIN_SPREAD / 10
    cells = _two_backbones(tmp_path, [0.9, 0.6, 0.3],
                           [0.5, 0.5 + flat, 0.5 + 2 * flat])
    t = AT.transport(cells, ATTRS, "gt_auroc")
    assert t["n"] == 0
    assert t["n_flat"] == 1


def test_the_reference_backbone_is_not_compared_against_itself(tmp_path):
    cells = _two_backbones(tmp_path, [0.9, 0.6, 0.3], [0.8, 0.5, 0.2])
    t = AT.transport(cells, ATTRS, "gt_auroc")
    assert {r["backbone"] for r in t["rows"]} == {"GCN"}


# --- the control -----------------------------------------------------------

def test_the_control_varies_the_seed_and_not_the_backbone(tmp_path):
    for seed, vals in [(0, [0.9, 0.6, 0.3]), (1, [0.3, 0.6, 0.9])]:
        for at, v in zip(ATTRS, vals):
            _write(tmp_path, "DS", "GINE", at, "scaffold", seed, v)
    w = AT.within_backbone(_cells(tmp_path), ATTRS, "gt_auroc")
    assert w["n"] == 1                      # one seed PAIR, not two backbones
    assert w["mean_rho"] == pytest.approx(-1.0)
    assert w["n_top1_agree"] == 0


def test_the_control_pairs_every_seed_with_every_other(tmp_path):
    for seed in (0, 1, 2):
        for at, v in zip(ATTRS, [0.9, 0.6, 0.3]):
            _write(tmp_path, "DS", "GINE", at, "scaffold", seed, v)
    w = AT.within_backbone(_cells(tmp_path), ATTRS, "gt_auroc")
    assert w["n"] == 3                      # 3 choose 2


# --- the chance baseline ---------------------------------------------------

def test_agreement_at_the_uniform_rate_is_not_distinguishable_from_chance():
    ch = AT.chance_top1(6, 20, 120)         # exactly 1/6
    assert ch["pct_chance"] == pytest.approx(100 / 6)
    assert not ch["distinguishable_from_chance"]


def test_agreement_far_above_the_uniform_rate_is_distinguishable():
    ch = AT.chance_top1(6, 90, 120)
    assert ch["distinguishable_from_chance"]
    assert ch["p_value"] < 0.001


# --- the committed data ----------------------------------------------------

@pytest.fixture(scope="module")
def live():
    if not (AT.GINE_ROOT.is_dir() and AT.BB_ROOT.is_dir()):
        pytest.skip("the selection roots are not present in this checkout")
    return AT.analyse()


def test_the_crossed_design_spans_five_backbones_and_six_attributors(live):
    assert len(live["backbones"]) == 5
    assert AT.REFERENCE in live["backbones"]
    assert len(live["common"]) == 6
    # SubgraphX is the GINE-only arm, and it must be named as excluded rather
    # than quietly absent.
    assert live["dropped"].get("GINE") == ["SubgraphX"]


@pytest.mark.parametrize("metric", AT.METRICS)
def test_the_control_beats_the_crossed_comparison(live, metric):
    """The claim. If changing the seed agreed no more often than changing the
    architecture, the result would be seed noise and not a backbone effect."""
    cross = live["transport"][metric]
    ctrl = live["within"][metric]
    assert cross["n"] > 0 and ctrl["n"] > 0
    assert ctrl["pct_top1_agree"] > cross["pct_top1_agree"]


@pytest.mark.parametrize("metric", AT.METRICS)
def test_the_crossed_agreement_is_not_distinguishable_from_chance(live, metric):
    assert not live["chance"][metric]["distinguishable_from_chance"]


@pytest.mark.parametrize("metric", AT.METRICS)
def test_no_single_attributor_carries_the_effect(live, metric):
    """PGExplainer reverses hardest and runs through a modified embedding
    selection on AttentiveFP, so the whole effect being that one arm is the
    first thing a reader will suspect."""
    lo = live["leave_one_out"][metric]
    assert len(lo["runs"]) == len(live["common"])
    # The load-bearing invariant, and it holds on every metric in every
    # subset: a same-backbone control agrees more than a crossed comparison.
    assert lo["invariant_control_exceeds_cross"]

    # The weaker invariant -- that the crossed agreement stays at chance
    # whichever attributor is dropped -- holds on occ_spearman but NOT on
    # gt_auroc, since the 2026-12-21 reproduction replaced the MUTAG and
    # MolMotif cells of the selection arm. Dropping IntegratedGradients or
    # PGExplainer lifts crossed top-1 agreement to 28.3% against a 20.0%
    # chance rate over the remaining five attributors. That is where one
    # would expect it -- removing the attributors that transport worst leaves
    # a set that transports better -- but it is a real exception, so the test
    # records which subsets hold rather than asserting a claim that does not.
    # The manuscript's sentence is guarded on the same flag and states the
    # weaker version when it is false; see TransportGtLooPartial.
    at_chance = [r for r in lo["runs"] if r["cross_at_chance"]]
    if metric == "gt_auroc":
        broke = [r["dropped"] for r in lo["runs"] if not r["cross_at_chance"]]
        assert sorted(broke) == ["IntegratedGradients", "PGExplainer"], broke
        assert len(at_chance) == 4
        assert not lo["invariant_cross_at_chance"]
        # Even where it breaks, it breaks by a margin the paper must not call
        # a transport effect: nowhere near the control's agreement.
        for r in lo["runs"]:
            assert r["cross_pct_top1"] < r["within_pct_top1"]
    else:
        assert lo["invariant_cross_at_chance"]
        assert len(at_chance) == len(lo["runs"])


def test_the_leader_is_not_the_same_on_every_backbone(live):
    """The practical statement the paragraph makes: ranking on one
    architecture does not tell a reader what to use on another."""
    assert live["pooled"]["gt_auroc"]["n_distinct_winners"] > 1


def test_every_pooled_cell_rests_on_the_whole_grid(live):
    """5 datasets x 2 splits x 3 seeds. A cell short of that would be a mean
    over a different population than its neighbours in the same table."""
    for at, row in live["pooled"]["gt_auroc"]["cell"].items():
        for bb, c in row.items():
            assert c["n"] == 30, f"{at} x {bb} rests on {c['n']} cell-runs"
