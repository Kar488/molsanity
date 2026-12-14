"""The crossed design must answer the question the main sweep cannot.

The sweep varies the attributor only on GINE and the backbone only on
Integrated Gradients, so an attributor effect and a backbone effect are never
varied together and no decomposition over the two is identifiable from it. The
manuscript's claim that reliability is a property of the cell is a claim about
that interaction, so it needs a design that crosses the two factors.

These tests pin the reading of that design: seeds kept apart rather than
averaged, attributors compared only where both backbones have them, and the
faithfulness--correctness coupling computed inside each backbone rather than
pooled across a design whose two halves may sit at different levels.
"""
from __future__ import annotations

import json

import pytest

pytest.importorskip("scipy")

from molsanity.benchmark.crossed import (  # noqa: E402
    load_arms, transport, within_backbone_coupling)


def _write(root, cell_id, seed, values):
    """One cell's records, one record per value, under the seeded layout."""
    d = root / cell_id / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(json.dumps(
        [{"gt_auroc": v, "occ_spearman": 1.0 - v} for v in values]))


def _design(root, per_cell):
    for (bb, at, seed), vals in per_cell.items():
        _write(root, f"MUTAG__{bb}__{at}__scaffold", seed, vals)


def test_seeds_are_not_silently_averaged(tmp_path):
    """Averaging the seeds would hide seed-to-seed disagreement.

    Two seeds cannot support an estimate of their own spread, so the honest
    reading reports them separately. If `load_arms` collapsed them, a cell
    whose two seeds disagree completely would read as a single middling
    number and the disagreement -- the most important thing on a two-seed
    design -- would not be visible at all.
    """
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9, 0.9],
        ("GINE", "IntegratedGradients", 1): [0.1, 0.1],
    })
    arms = load_arms(tmp_path)
    assert len(arms) == 2
    assert sorted(a.seed for a in arms) == [0, 1]
    assert sorted(round(a.metrics["gt_auroc"], 3) for a in arms) == [0.1, 0.9]


def test_an_inverted_ranking_is_reported_as_inverted(tmp_path):
    """The finding the design exists to detect.

    If the attributor ranking reverses between backbones, an attributor
    recommendation made on one backbone is actively misleading on the other --
    a stronger statement than "the ranking is noisy", and one the sweep could
    not have made.
    """
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9],
        ("GINE", "Saliency", 0): [0.6],
        ("GINE", "GNNExplainer", 0): [0.3],
        ("GPS", "IntegratedGradients", 0): [0.2],
        ("GPS", "Saliency", 0): [0.5],
        ("GPS", "GNNExplainer", 0): [0.8],
    })
    ts = transport(load_arms(tmp_path), "gt_auroc")
    assert len(ts) == 1
    t = ts[0]
    assert t.rho == pytest.approx(-1.0)
    assert t.inverts
    assert not t.same_best
    assert t.best_a == "IntegratedGradients"
    assert t.best_b == "GNNExplainer"


def test_only_attributors_present_on_both_backbones_are_compared(tmp_path):
    """A missing cell must narrow the comparison, not bias it.

    Ranking four attributors on one backbone against three on the other would
    either crash or silently pair the wrong ones. Either way the resulting
    coefficient would be meaningless while looking exactly like a result.
    """
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9],
        ("GINE", "Saliency", 0): [0.6],
        ("GINE", "GNNExplainer", 0): [0.3],
        ("GINE", "GuidedBackprop", 0): [0.4],
        ("GPS", "IntegratedGradients", 0): [0.2],
        ("GPS", "Saliency", 0): [0.5],
        ("GPS", "GNNExplainer", 0): [0.8],
    })
    t = transport(load_arms(tmp_path), "gt_auroc")[0]
    assert t.n_attributors == 3
    assert "GuidedBackprop" not in t.values_a
    assert set(t.values_a) == set(t.values_b)


def test_too_few_shared_attributors_yields_no_claim(tmp_path):
    """Two points always give a perfect rank correlation. It means nothing."""
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9],
        ("GINE", "Saliency", 0): [0.6],
        ("GPS", "IntegratedGradients", 0): [0.2],
        ("GPS", "Saliency", 0): [0.5],
    })
    assert transport(load_arms(tmp_path), "gt_auroc") == []


def test_a_one_backbone_design_supports_no_transport_claim(tmp_path):
    """Which is exactly the main sweep's situation, and why this module exists."""
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9],
        ("GINE", "Saliency", 0): [0.6],
        ("GINE", "GNNExplainer", 0): [0.3],
    })
    assert transport(load_arms(tmp_path), "gt_auroc") == []


def test_coupling_is_computed_inside_each_backbone(tmp_path):
    """Pooling across backbones can manufacture or destroy the coupling.

    Here each backbone's faithfulness and correctness are perfectly
    anti-correlated by construction (``occ_spearman = 1 - gt_auroc``), but the
    two backbones sit at different levels on both axes. A coefficient pooled
    over all eight cells mixes the within-backbone relationship with that
    offset; computed per backbone it recovers the true one.
    """
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.90],
        ("GINE", "Saliency", 0): [0.80],
        ("GINE", "GNNExplainer", 0): [0.70],
        ("GINE", "GuidedBackprop", 0): [0.60],
        ("GPS", "IntegratedGradients", 0): [0.40],
        ("GPS", "Saliency", 0): [0.30],
        ("GPS", "GNNExplainer", 0): [0.20],
        ("GPS", "GuidedBackprop", 0): [0.10],
    })
    cup = within_backbone_coupling(load_arms(tmp_path))
    assert set(cup) == {"GINE", "GPS"}
    for bb, (rho, _p, n) in cup.items():
        assert n == 4
        assert rho == pytest.approx(-1.0), bb


def test_records_without_the_metric_do_not_become_zero(tmp_path):
    """A cell with no ground truth must be absent, not scored at chance.

    The failure this guards against put GraphMask at a plausible-looking
    number twice; a metric that is missing must read as missing.
    """
    d = tmp_path / "MUTAG__GINE__PGExplainer__scaffold" / "seed-0"
    d.mkdir(parents=True)
    (d / "records.json").write_text(json.dumps(
        [{"occ_spearman": 0.4}, {"occ_spearman": 0.2}]))
    arm = load_arms(tmp_path)[0]
    assert arm.metrics["gt_auroc"] is None
    assert arm.metrics["occ_spearman"] == pytest.approx(0.3)
    assert transport(load_arms(tmp_path), "gt_auroc") == []
