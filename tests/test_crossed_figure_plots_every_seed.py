"""Panel (b) of the metric-sensitivity figure must plot every landed seed.

This is a regression test for the worst defect this project has shipped. The
seed loop was written as ``zip(sorted(seeds), ("o", "s"))`` back when the arm
had two seeds. When a third seed landed -- the one whose coefficient is
positive, i.e. the replicate that *disconfirms* the panel's own caption --
``zip`` silently truncated and the figure was published without it, under a
caption that read "the cloud slopes downward at both seeds".

Nothing failed. No test caught it. The figure looked finished.

So the property is pinned here directly: whatever seeds the arm holds on
disk, the panel draws every one of them, and if it ever cannot, it stops the
build rather than quietly dropping the inconvenient one.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("matplotlib")
pytest.importorskip("scipy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper" / "figs"))

ATTRIBUTORS = ("IntegratedGradients", "InputXGradient", "GuidedBackprop",
               "Saliency", "GNNExplainer", "GraphMask")


def _arms(seeds):
    """A crossed arm: two backbones x six attributors x ``seeds``.

    The AUROCs are arbitrary but distinct, so every seed yields a defined
    rank correlation and a drawable cloud. The point of the test is which
    seeds reach the canvas, not what their coefficients are.
    """
    from molsanity.benchmark.crossed import Arm

    out = []
    for seed in seeds:
        for bb, base in (("GINE", 0.60), ("GPS", 0.55)):
            for i, att in enumerate(ATTRIBUTORS):
                out.append(Arm(
                    dataset="MUTAG", backbone=bb, attributor=att,
                    split="scaffold", seed=seed, n_molecules=40,
                    metrics={"gt_auroc": base + 0.03 * i + 0.004 * seed,
                             "occ_spearman": 0.1 + 0.01 * i,
                             "fidelity_plus": 0.2 + 0.01 * i}))
    return out


@pytest.fixture()
def patched(monkeypatch):
    """Panel (a)'s grid and the revalidation lookup, stubbed out.

    Both are read from the real artifact tree by the figure. Panel (a) is not
    what is under test and the real grid is slow, so it is replaced with one
    pooled row; the revalidation lookup is replaced with an empty one so the
    pre-guard labelling does not depend on which cells happen to be committed.
    """
    from molsanity.benchmark import crossed as C
    from molsanity.benchmark import sensitivity as S

    monkeypatch.setattr(S, "grid", lambda *a, **k: [S.Pooled(
        metric="occ_spearman", split="scaffold", rho=-0.12, p=0.4,
        n_cells=47, n_arms=5, seeds="across-seed mean",
        loo={"BA2Motifs": (-0.1, 0.5)})])
    monkeypatch.setattr(C, "revalidation", lambda *a, **k: {"arms": {}})
    return C


def _scatter_calls(monkeypatch, out: Path) -> list[dict]:
    """Render the figure, returning the kwargs of every scatter it drew."""
    import matplotlib.pyplot as plt

    import make_figures as F

    calls: list[dict] = []
    real = plt.Axes.scatter

    def scatter(self, *a, **kw):
        # The axes is kept so a test can tell panel (b)'s calls from panel
        # (a)'s, which also draws open markers for a different reason.
        calls.append(dict(kw, _ax=self))
        return real(self, *a, **kw)

    monkeypatch.setattr(plt.Axes, "scatter", scatter)
    F.fig_metric_sensitivity(out)
    return calls


def _seed_labels(monkeypatch, out: Path) -> list[str]:
    """Render the figure, returning every scatter label it drew."""
    return [kw["label"] for kw in _scatter_calls(monkeypatch, out)
            if kw.get("label")]


@pytest.mark.parametrize("seeds", [(0, 1), (0, 1, 2), (0, 1, 2, 3, 7)])
def test_every_seed_on_disk_reaches_the_panel(seeds, patched, monkeypatch,
                                              tmp_path):
    monkeypatch.setattr(patched, "load_arms",
                        lambda *a, **k: _arms(seeds))
    calls = _scatter_calls(monkeypatch, tmp_path / "f.pdf")
    labels = [kw["label"] for kw in calls if kw.get("label")]
    for seed in seeds:
        assert any(f"seed {seed}" in lab and "GraphMask" not in lab
                   for lab in labels), (
            f"seed {seed} is on disk but was not drawn; the panel would "
            f"show {len(seeds) - 1} of {len(seeds)} replicates")
    # And the exclusion stays visible rather than silent: GraphMask's cells
    # are drawn hollow, once per seed, not dropped. The legend names the
    # exclusion once rather than per seed -- Reviewer 2 objected to the
    # editorial text it used to carry -- so the property is checked on the
    # drawn markers, not on the labels.
    panel_b = {kw["_ax"] for kw in calls
               if str(kw.get("label", "")).startswith("seed ")}
    assert len(panel_b) == 1, "could not identify panel (b) from the labels"
    hollow = [kw for kw in calls
              if kw.get("facecolors") == "none" and kw["_ax"] in panel_b]
    assert len(hollow) == len(seeds), (
        f"GraphMask drawn for {len(hollow)} of {len(seeds)} seeds; a seed's "
        f"excluded cells vanished instead of being marked")
    assert len({kw.get("marker") for kw in hollow}) == len(seeds), (
        "GraphMask's hollow markers must stay one per seed, so a reader can "
        "tell which excluded cells belong to which replicate")
    assert sum(1 for kw in hollow if kw.get("label")) == 1, (
        "the exclusion should be named once in the legend, not per seed")


def test_more_seeds_than_markers_stops_the_build(patched, monkeypatch,
                                                 tmp_path):
    """Running out of markers must raise, not truncate.

    The original defect was not that two markers were too few -- it was that
    too few markers produced a publishable figure instead of an error.
    """
    monkeypatch.setattr(patched, "load_arms",
                       lambda *a, **k: _arms(tuple(range(12))))
    with pytest.raises(SystemExit) as e:
        _seed_labels(monkeypatch, tmp_path / "f.pdf")
    assert "markers" in str(e.value) and "dropping seeds" in str(e.value)


def test_the_committed_figure_plots_the_committed_seeds(monkeypatch):
    """The same property, against the real arm rather than a stub.

    The parametrised test above pins the loop; this pins the figure actually
    in the manuscript, so that landing a seed without rebuilding the figure
    fails here rather than in review.
    """
    from molsanity.benchmark.crossed import load_arms

    arms = load_arms(ROOT / "results" / "artifacts" / "crossed")
    if not arms:
        pytest.skip("no committed crossed arm")
    landed = sorted({a.seed for a in arms})
    assert len(landed) >= 2, "the crossed arm should hold more than one seed"

    import pikepdf  # noqa: F401  (import check only; text comes from pdftotext)
    import shutil
    import subprocess
    pdf = ROOT / "paper" / "figs" / "fig_metric_sensitivity.pdf"
    if not pdf.exists() or not shutil.which("pdftotext"):
        pytest.skip("no built figure or no pdftotext")
    txt = subprocess.run(["pdftotext", str(pdf), "-"], check=True,
                         capture_output=True, text=True).stdout
    for seed in landed:
        assert f"seed {seed}" in txt, (
            f"seed {seed} is committed under results/artifacts/crossed but "
            f"does not appear in the built figure; rebuild the figures")
