"""The direction figure has to render, from records, without the real run.

No test in this repo rendered a *manuscript* figure. The cost of that showed
up immediately: the first draft of this figure referenced a colour constant
that is defined inside another figure's body rather than imported, which
Python reports only when that line executes -- i.e. during the overnight
figure build, after the run it depends on has finished.

So this renders the real function over synthetic records and asserts a file
came out, plus the two properties the figure exists to have: it draws the
chance baseline next to every agreement value, and it declines to render at
all when nothing was scored (rather than producing an empty, publishable-
looking panel).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("matplotlib")
pytest.importorskip("scipy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper" / "figs"))


def _write(root: Path, cell_id: str, seed: int, recs: list[dict]):
    d = root / "artifacts" / "crippen" / cell_id / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(json.dumps(recs))


def _rec(agree, chance, auroc):
    return {"dir_weighted_sign_agreement": agree,
            "dir_weighted_chance": chance,
            "dir_sign_agreement": agree, "dir_chance": chance,
            "dir_signed_spearman": 0.1, "dir_n_scored": 11,
            "gt_auroc": auroc, "occ_spearman": 0.3}


@pytest.fixture()
def arm(tmp_path):
    for split, bump in (("scaffold", 0.0), ("random", 0.06)):
        for att, (agree, auroc) in {
                "IntegratedGradients": (0.78, 0.72),
                "InputXGradient": (0.64, 0.58),
                "GuidedBackprop": (0.55, 0.44)}.items():
            for seed in (0, 1):
                _write(tmp_path, f"CrippenLogP__GINE__{att}__{split}", seed,
                       [_rec(agree + bump, 0.60, auroc)] * 3)
    # One attributor with no direction at all, which must not break the figure.
    _write(tmp_path, "CrippenLogP__GINE__GNNExplainer__scaffold", 0,
           [{"gt_auroc": 0.61, "dir_n_scored": 0}] * 3)
    return tmp_path


def test_the_direction_figure_renders_from_records(arm, monkeypatch):
    import make_figures as F

    monkeypatch.setattr(F.D, "RES", arm, raising=False)
    out = arm / "fig_direction.pdf"
    F.fig_direction(out)
    assert out.exists() and out.stat().st_size > 1000


def test_every_agreement_marker_is_drawn_with_its_baseline(arm, monkeypatch):
    """The gap is the finding, so the baseline cannot be optional."""
    import matplotlib.pyplot as plt

    import make_figures as F

    monkeypatch.setattr(F.D, "RES", arm, raising=False)
    captured = {"lines": 0, "baselines": 0}
    real_plot = plt.Axes.plot
    real_scatter = plt.Axes.scatter

    def plot(self, *a, **kw):
        captured["lines"] += 1
        return real_plot(self, *a, **kw)

    def scatter(self, *a, **kw):
        if kw.get("marker") == "|":
            captured["baselines"] += 1
        return real_scatter(self, *a, **kw)

    monkeypatch.setattr(plt.Axes, "plot", plot)
    monkeypatch.setattr(plt.Axes, "scatter", scatter)
    F.fig_direction(arm / "f.pdf")
    # 3 attributors x 2 splits x 2 seeds = 12 scored cells.
    assert captured["baselines"] == 12
    assert captured["lines"] >= 12


def test_an_unscored_arm_produces_no_figure(tmp_path, monkeypatch):
    import make_figures as F

    _write(tmp_path, "CrippenLogP__GINE__GNNExplainer__scaffold", 0,
           [{"gt_auroc": 0.61, "dir_n_scored": 0}] * 3)
    monkeypatch.setattr(F.D, "RES", tmp_path, raising=False)
    out = tmp_path / "fig_direction.pdf"
    F.fig_direction(out)
    assert not out.exists(), (
        "an arm where nothing was scored must yield no figure, not an empty "
        "panel that looks like a measured null")
