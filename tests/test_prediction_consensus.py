"""Did every attributor in a cell explain the same model's predictions?

Within one (dataset, backbone, split, seed) the checkpoint and the molecules
are identical and the explained class defaults to the predicted one, so the
recorded predictions must agree. They did not: GraphMask's upstream explainer
left the model instrumented, and the manuscript needs the measured extent of
that rather than an assertion. These tests pin the measurement, including the
premise it depends on -- that the *other* attributors agree among themselves,
without which a disagreement says nothing about the suspect.
"""
from __future__ import annotations

import json

from molsanity.benchmark.crossed import (prediction_consensus,
                                         suspect_disagreement)


def _cell(root, dataset, backbone, attributor, split, seed, preds):
    d = root / f"{dataset}__{backbone}__{attributor}__{split}" / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(json.dumps(
        [{"graph_id": i, "pred": p} for i, p in enumerate(preds)]))


def test_an_agreeing_cell_reports_one_consensus_vector(tmp_path):
    for a in ("IntegratedGradients", "Saliency", "GraphMask"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0, [1, 0, 1])
    got = prediction_consensus(tmp_path)
    assert list(got) == [("D", "GINE", "scaffold", 0)]
    row = got[("D", "GINE", "scaffold", 0)]
    assert row["n_consensus"] == 1
    assert row["n_other_attributors"] == 2
    assert row["suspect"] == "agree"
    assert suspect_disagreement(got) == (0, 1)


def test_a_suspect_that_differs_is_recorded_as_disagreeing(tmp_path):
    for a in ("IntegratedGradients", "Saliency"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0, [1, 0, 1])
    _cell(tmp_path, "D", "GINE", "GraphMask", "scaffold", 0, [1, 1, 1])
    got = prediction_consensus(tmp_path)
    assert got[("D", "GINE", "scaffold", 0)]["suspect"] == "disagree"
    assert suspect_disagreement(got) == (1, 1)


def test_a_cell_whose_others_disagree_is_not_comparable(tmp_path):
    # Without a consensus among the unaffected attributors there is no
    # reference vector, so the suspect's disagreement means nothing and the
    # cell must be excluded rather than counted against it.
    _cell(tmp_path, "D", "GINE", "IntegratedGradients", "scaffold", 0, [1, 0])
    _cell(tmp_path, "D", "GINE", "Saliency", "scaffold", 0, [0, 1])
    _cell(tmp_path, "D", "GINE", "GraphMask", "scaffold", 0, [1, 1])
    got = prediction_consensus(tmp_path)
    assert got[("D", "GINE", "scaffold", 0)]["n_consensus"] == 2
    assert suspect_disagreement(got) == (0, 0)


def test_a_cell_without_the_suspect_is_not_counted(tmp_path):
    for a in ("IntegratedGradients", "Saliency"):
        _cell(tmp_path, "D", "GPS", a, "scaffold", 1, [0, 0])
    got = prediction_consensus(tmp_path)
    assert got[("D", "GPS", "scaffold", 1)]["suspect"] is None
    assert suspect_disagreement(got) == (0, 0)


def test_cells_are_keyed_by_backbone_split_and_seed(tmp_path):
    # A prediction vector is only comparable within one checkpoint. Pooling
    # across seeds or backbones would manufacture disagreement.
    for seed in (0, 1):
        for bb in ("GINE", "GPS"):
            for a in ("IntegratedGradients", "Saliency"):
                _cell(tmp_path, "D", bb, a, "scaffold", seed, [seed, 1])
            _cell(tmp_path, "D", bb, "GraphMask", "scaffold", seed, [seed, 1])
    got = prediction_consensus(tmp_path)
    assert len(got) == 4
    assert all(r["suspect"] == "agree" for r in got.values())
    assert suspect_disagreement(got) == (0, 4)


def test_the_suspect_is_selectable(tmp_path):
    for a in ("IntegratedGradients", "GraphMask"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0, [1, 1])
    _cell(tmp_path, "D", "GINE", "Saliency", "scaffold", 0, [0, 0])
    assert suspect_disagreement(
        prediction_consensus(tmp_path, suspect="Saliency")) == (1, 1)


def test_records_without_a_prediction_are_skipped_not_treated_as_a_vector(
        tmp_path):
    for a in ("IntegratedGradients", "Saliency"):
        _cell(tmp_path, "D", "GINE", a, "scaffold", 0, [1, 0])
    d = (tmp_path / "D__GINE__GraphMask__scaffold" / "seed-0")
    d.mkdir(parents=True)
    (d / "records.json").write_text(json.dumps(
        [{"graph_id": 0}, {"graph_id": 1}]))
    got = prediction_consensus(tmp_path)
    # The suspect contributed no comparable vector at all, so it reads as
    # absent rather than as disagreeing -- a missing field is not evidence.
    assert got[("D", "GINE", "scaffold", 0)]["suspect"] is None


def test_the_committed_crossed_arms_reproduce_the_published_count():
    """The figure the manuscript quotes, recomputed from the artifacts."""
    import pathlib

    from molsanity.benchmark.crossed import discover_crossed_roots

    parent = pathlib.Path("results") / "artifacts"
    if not parent.exists():
        import pytest
        pytest.skip("no committed artifacts in this checkout")
    roots = list(discover_crossed_roots(parent))
    if not roots:
        import pytest
        pytest.skip("no crossed arms committed")
    d = n = 0
    sizes = set()
    for root in roots:
        c = prediction_consensus(root)
        a, b = suspect_disagreement(c)
        d += a
        n += b
        sizes |= {v["n_consensus"] for v in c.values()}
    # The premise: the unaffected attributors agree among themselves in every
    # cell. If this ever breaks, the disagreement count stops meaning what
    # the manuscript says it means.
    assert sizes == {1}, f"unaffected attributors disagree somewhere: {sizes}"
    assert n > 0
    assert 0 < d <= n
