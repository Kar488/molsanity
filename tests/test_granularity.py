"""Correctness must be comparable across attributors of different resolution.

GT AUROC rewards a ranking. A subgraph search returns a binary membership
mask and a sigmoid importance returns a narrow band, so neither can express a
fine ordering and ties pull the score toward chance whatever the method found.
On the committed records, 30% of SubgraphX molecules and 36% of GNNExplainer
molecules land in [0.4, 0.6] against 1-4% for the gradient family -- so the
seven-way comparison that drives the selection test puts coarse output against
fine output and reads the difference as quality.

Top-k overlap asks a question a binary mask can answer.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from molsanity.audit.groundtruth import attribution_gt_scores, attribution_gt_topk

ROOT = Path(__file__).resolve().parents[1]


def test_a_binary_mask_that_selects_the_rationale_scores_perfectly():
    """AUROC penalises it for not ranking within the mask; top-k does not."""
    gt = np.array([1, 1, 0, 0, 0, 0])
    binary = np.array([1.0, 1.0, 0.0, 0.0, 0.0, 0.0])
    assert attribution_gt_topk(binary, gt)["overlap"] == pytest.approx(1.0)


def test_a_wholly_tied_attribution_scores_its_chance_rate():
    """It carries no information, so it must score as if it carried none."""
    gt = np.array([1, 1, 0, 0])
    flat = np.array([0.5, 0.5, 0.5, 0.5])
    out = attribution_gt_topk(flat, gt)
    assert out["overlap"] == pytest.approx(out["chance"])
    assert out["n_tied_at_threshold"] == 4, (
        "the count must still show how much of the score was expectation")


def test_auroc_is_not_unfair_to_a_correct_binary_mask():
    """Records what top-k does NOT establish.

    A binary mask that selects exactly the rationale scores 1.0 on AUROC as
    well, so the empirical compression toward chance is not evidence that
    AUROC structurally penalises coarse output. It penalises coarse output
    that is only partly right, because ties inside the selected set cannot be
    ordered. Top-k is therefore a second, fixed-budget view, not a correction
    of an unfair measure, and the manuscript must not claim otherwise.
    """
    gt = np.array([1, 1, 0, 0, 0, 0])
    coarse = np.array([1.0, 1.0, 0.0, 0.0, 0.0, 0.0])
    assert attribution_gt_scores(coarse, gt)["auroc"] == pytest.approx(1.0)
    assert attribution_gt_topk(coarse, gt)["overlap"] == pytest.approx(1.0)

    # Partly right: here the two measures genuinely diverge.
    partly = np.array([1.0, 0.0, 1.0, 0.0, 0.0, 0.0])
    assert attribution_gt_scores(partly, gt)["auroc"] < 0.9
    assert attribution_gt_topk(partly, gt)["overlap"] == pytest.approx(0.5)


def test_top_k_is_invariant_to_atom_order():
    """The defect: a tied attribution scored 1.0 or 0.0 by atom numbering."""
    import itertools

    flat = np.array([0.5, 0.5, 0.5, 0.5])
    assert attribution_gt_topk(flat, np.array([1, 1, 0, 0]))["overlap"] == pytest.approx(0.5)
    assert attribution_gt_topk(flat, np.array([0, 0, 1, 1]))["overlap"] == pytest.approx(0.5)

    a = np.array([0.9, 0.5, 0.5, 0.1])
    gt = np.array([1, 1, 0, 0])
    scores = {round(attribution_gt_topk(a[list(p)], gt[list(p)])["overlap"], 9)
              for p in itertools.permutations(range(4))}
    assert len(scores) == 1, f"score depends on atom order: {scores}"


def test_the_committed_records_show_the_compression():
    """The motivating fact, pinned to the data rather than to a memory of it."""
    root = ROOT / "results" / "artifacts" / "audit"
    if not root.is_dir():
        pytest.skip("audit records not in this checkout")
    mid = {}
    for p in root.rglob("records.json"):
        name = p.parent.name if p.parent.name.count("__") == 3 else p.parent.parent.name
        attr = name.split("__")[2]
        vals = [r["gt_auroc"] for r in json.loads(p.read_text())
                if isinstance(r.get("gt_auroc"), (int, float))
                and r["gt_auroc"] == r["gt_auroc"]]
        if vals:
            mid.setdefault(attr, []).extend(vals)
    if "SubgraphX" not in mid or "Saliency" not in mid:
        pytest.skip("needed attributors absent")
    frac = {a: float(((np.array(v) >= 0.4) & (np.array(v) <= 0.6)).mean())
            for a, v in mid.items()}
    assert frac["SubgraphX"] > 4 * frac["Saliency"], (
        f"SubgraphX {frac['SubgraphX']:.3f} vs Saliency {frac['Saliency']:.3f}; "
        "the compression has gone, so the granularity caveat can be revisited")
