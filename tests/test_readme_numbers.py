"""The repository's front page must quote the run the manuscript reports.

README.md's headline section carried numbers from `configs/matrix.yaml`, an
early reduced-budget run. The parenthetical said so, which was honest, but the
paper disowns that run --- it is the one earlier sweeps carried failed rows
forward from --- and a reader landing on the repository therefore met figures
that contradict the manuscript. Some had drifted far: GNNExplainer's
ground-truth localisation on MUTAG/GINE in distribution read 0.49 where the
sweep gives 0.858, and Saliency and InputXGradient were described as *faithful*
at occlusion 0.38/0.40 where in distribution both are anti-faithful at about
-0.2.

A README cannot expand a LaTeX macro, so its numbers will always be typed by
hand. This is the next best thing: every number the headline section quotes is
checked against the macro that generated the manuscript's copy of it.

Add a row to PINNED when the README quotes a new value. Do not loosen a row to
make it pass -- a mismatch means one of the two moved, and the generated side
is usually the one to trust.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
MACROS = ROOT / "paper" / "generated" / "macros.tex"

#: (macro name, how the README writes it). The second element is the exact
#: substring that must appear, so a bare value is not enough to pass.
PINNED = [
    ("mutShiftGBPOcc", "occlusion Spearman\n  **{v}**"),
    ("mutShiftGBPGt", "GT AUROC **{v}**"),
    ("mutShiftGNNEGt", "(**{v}**)"),
    ("mutShiftGNNEOcc", "faithfulness ({v})"),
    ("mutIndGNNEGt", "ground truth at **{v}**"),
    ("mutIndSalGt", "**{v}** and"),
    ("mutIndIxGGt", "and **{v}**"),
    ("transportSwingBestValue", "**{v} on AttentiveFP"),
    ("transportSwingWorstValue", "{v} on GINE, where it is last of six**"),
    ("transportGtTopOneAgree", "picks the same leader {v} times"),
    ("nTransportGtComparisons", "times of {v}"),
    ("transportGtChancePct", "the {v}% of choosing at random"),
    ("transportGtChanceP", "(p = {v})"),
]


def _macro(name: str) -> str:
    text = MACROS.read_text()
    m = re.search(r"\\newcommand\{\\" + name + r"\}\{(.*?)\}\s*$", text, re.M)
    assert m, f"{name} is not a generated macro"
    return m.group(1)


@pytest.mark.parametrize("name,template", PINNED, ids=[p[0] for p in PINNED])
def test_the_readme_quotes_the_manuscripts_value(name, template):
    value = _macro(name)
    wanted = template.format(v=value)
    assert wanted in README.read_text(), (
        f"README.md should contain {wanted!r}: {name} is {value} in the "
        f"generated macros. If the macro moved, update the README; if the "
        f"README was rephrased, update this row.")


def test_the_readme_no_longer_sources_its_headline_from_the_superseded_run():
    text = README.read_text()
    head = text.split("## Headline result", 1)
    assert len(head) == 2, "the headline section was renamed"
    head = head[1].split("\n## ", 1)[0]
    assert "reduced-budget run — all in" not in head, (
        "the headline section is sourced from configs/matrix.yaml again")
    assert "the sweep\nthe manuscript reports" in head, (
        "the headline section should say which run its numbers come from")


def test_the_readme_does_not_call_an_anti_faithful_attributor_faithful():
    """The old text called Saliency and InputXGradient "faithful" on a cell
    where both score about -0.2. A sign error in the front page's own example
    is worse than a stale decimal."""
    text = README.read_text()
    assert "are *faithful*" not in text, (
        "the headline section is back to describing the in-distribution "
        "MUTAG/GINE cell's anti-faithful attributors as faithful")
    for stale in ("occlusion Spearman ≈ 0.38 / 0.40",
                  "GNNExplainer (0.49)",
                  "GINE\n  0.54 → MPNN 0.36"):
        assert stale not in text, f"a superseded number returned: {stale!r}"


def test_the_crossed_design_bullet_still_matches():
    """This bullet was already current; keep it that way."""
    text = README.read_text()
    for name in ("crossDataset", "crossRepDataset", "crossThirdDataset"):
        assert _macro(name) in text, (
            f"the crossed-design bullet no longer names {_macro(name)}")


# --------------------------------------------------------------------------- #
# The per-metric reversal, which the README used to report as a mean
# --------------------------------------------------------------------------- #
PER_METRIC = ["Occspearman", "Fidelityplus", "Characterization"]


def _bare(macro_value: str) -> str:
    """Macros wrap negatives as \\ensuremath{-0.643}; the README writes -0.643."""
    v = macro_value.replace("\\ensuremath{", "").replace("}", "").strip()
    return v.replace("-", "\u2212")  # the README uses a minus sign, not a hyphen


@pytest.mark.parametrize("metric", PER_METRIC)
def test_the_readme_quotes_each_metrics_reversal(metric):
    text = README.read_text()
    for prefix in ("mutIndRho", "mutShiftRho"):
        v = _bare(_macro(prefix + metric))
        assert v in text, (
            f"README.md no longer quotes {prefix}{metric} = {v}; it reported "
            "the mean of the three metrics instead, and the shift mean it gave "
            "was wrong by 0.07")


def test_the_readme_does_not_average_the_three_metrics_again():
    text = README.read_text()
    assert "mean ρ(faithfulness, GT) falls from **+0.20**" not in text, \
        "the averaged form is back"
    assert text.count("+0.36 ± 0.19") <= 1, (
        "the unverifiable across-seed spread is quoted as a result again; it "
        "survives once, in the note recording that it was removed")
