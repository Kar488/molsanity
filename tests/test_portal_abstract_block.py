"""The hand-typed four-sentence portal abstract must match the macros.

`paper/SUBMISSION.md` carries a short abstract drafted for a submission
portal's "3-4 sentences" field. Unlike the plain-text abstract above it --
which is generated from `abstract.tex` and policed by
`make_submission_abstract.py --check` -- this block is typed by hand, and the
file says so.

It has now been wrong twice, both times because a new seed landed and the
block was not retyped:

- it once said "3 of 7 comparisons" and "no coefficient reaches p < 0.05",
  which the third seeds falsified;
- it then said "3 of 9" and "1 of 9" after the fourth seed moved the crossed
  design to 12 comparisons, and separately described the Crippen test as an
  "exactly additive signed oracle" on which attributions "recover magnitude
  but not direction". The exact oracle validates the scoring code; the
  1-of-16 result is the learned GINE model against Crippen's atom
  contributions, which is a different claim and a weaker one.

This is the text a reader sees before the PDF, so "count it again before
pasting" is not a control. Each number is checked against the generated
macro that produced its counterpart in the manuscript.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SUBMISSION = ROOT / "paper" / "SUBMISSION.md"
MACROS = ROOT / "paper" / "generated" / "macros.tex"

pytestmark = pytest.mark.skipif(
    not (SUBMISSION.is_file() and MACROS.is_file()),
    reason="submission metadata or generated macros absent")


def _macros() -> dict[str, str]:
    return dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", MACROS.read_text()))


def _block() -> str:
    """The quoted draft under the 'four-sentence' option.

    Located by its own closing sentence rather than by line number, so that
    editing the prose around it does not silently make this test read the
    wrong text -- or no text, which would pass vacuously.
    """
    text = SUBMISSION.read_text()
    marker = "That is four sentences."
    assert marker in text, "the four-sentence portal draft's trailing note is gone"
    head = text[:text.index(marker)].rstrip()
    # The last contiguous run of quoted lines before the note is the draft.
    run: list[str] = []
    for ln in reversed(head.splitlines()):
        if ln.startswith("> "):
            run.append(ln[2:])
        elif run:
            break
    assert run, "no quoted portal block found before the four-sentence note"
    return " ".join(reversed(run))


def test_the_portal_block_was_found_and_is_substantial():
    """Guards the locator: a vacuous match would pass every test below."""
    b = _block()
    assert len(b) > 400, f"portal block looks truncated ({len(b)} chars)"
    assert "MolSanity" in b


@pytest.mark.parametrize("phrase_tmpl, macros", [
    # crossed design: inverting comparisons, and how many reach significance
    ("{crossAllFiveNInverting} of {crossAllFiveNComparisons} comparisons",
     ("crossAllFiveNInverting", "crossAllFiveNComparisons")),
    ("{crossAllFiveNSignificant} of {crossAllFiveNComparisons} comparisons",
     ("crossAllFiveNSignificant", "crossAllFiveNComparisons")),
    # selection test
    ("{nSelMismatch} of {nSelectionTests} selection tests",
     ("nSelMismatch", "nSelectionTests")),
    # Crippen sign, both backbones
    ("{dirNAboveChance} of {dirNEdges} GINE comparisons",
     ("dirNAboveChance", "dirNEdges")),
    ("{dirGpsNAboveChance} of {dirGpsNEdges} graph-transformer comparisons",
     ("dirGpsNAboveChance", "dirGpsNEdges")),
])
def test_each_count_matches_the_generated_macro(phrase_tmpl, macros):
    m = _macros()
    for name in macros:
        assert name in m, f"macro {name} is not generated any more"
    expected = phrase_tmpl.format(**{k: m[k] for k in macros})
    block = _block()
    assert expected in block, (
        f"the portal draft does not say {expected!r}. It is hand-typed, so a "
        f"re-run that moves a count leaves it stale, and it is the text a "
        f"reader sees before the PDF.")


def test_the_crippen_test_is_not_called_an_oracle():
    """The exact oracle validates the scoring code; this result does not use it.

    Conflating the two upgrades a claim about a learned model into a claim
    about an exactly additive ground truth.
    """
    block = _block()
    for banned in ("signed oracle", "additive signed", "exactly additive"):
        assert banned not in block, (
            f"the portal draft calls the Crippen comparison an {banned!r}; the "
            f"exact oracle validates the scoring code, while this number is "
            f"the learned model against Crippen's atom contributions")


def test_the_sign_claim_is_not_overstated():
    block = _block()
    assert "magnitude but not direction" not in block, (
        "'recover magnitude but not direction' claims no directional "
        "information is recovered; the measurement is that sign agreement "
        "rarely beats a constant-sign baseline, which is weaker")


def test_it_is_still_four_sentences():
    """The field it is written for asks for three to four."""
    block = _block()
    # Sentence enders, ignoring the decimal points in figures like 0.05.
    n = len(re.findall(r"(?<!\d)\.(?:\s|$)", block))
    assert n == 4, f"the portal draft is {n} sentences, not four"
