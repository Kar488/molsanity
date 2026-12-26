"""The response matrix must not lose sections, and must not carry duplicate headings.

This exists because of a real regression. An edit to `paper/RESPONSE_MATRIX.md`
located a section with ``text.index("## R1.6 ...")`` and replaced everything from
there to the next known heading. Two sections shared that exact title, so the
lookup matched the first, and the slice silently deleted **five** sections
(R2.9d, R2.9c, R1.3, R1.2, R1.4) along with the intended one: 408 lines became
229. Nothing failed, nothing warned, and the commit that did it described itself
as correcting three results.

Two invariants follow, and they are the cheap half of the lesson:

* every reviewer item that has been worked keeps a section, so a destructive
  edit shows up as a failing test rather than as a quieter document;
* no two sections share a heading, so a positional lookup cannot match the wrong
  one in the first place.

The expensive half -- edit documents by parsing them into blocks rather than by
slicing between string offsets -- is not testable here, and is recorded in the
file's own history.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

MATRIX = Path(__file__).resolve().parents[1] / "paper" / "RESPONSE_MATRIX.md"

#: Items with committed work. Adding an item here is how a newly answered
#: reviewer concern becomes protected; removing one needs a reason in the commit.
REQUIRED_ITEMS = ["R1.2", "R1.3", "R1.4", "R1.5", "R1.6", "R2.9"]

#: The count at the restoration commit. A drop below this means sections were
#: lost; growth is expected and fine.
MIN_SECTIONS = 11


def _headings() -> list[str]:
    return re.findall(r"(?m)^## (.*)$", MATRIX.read_text(encoding="utf-8"))


def test_the_matrix_exists_and_is_not_truncated():
    assert MATRIX.exists(), f"{MATRIX} is missing"
    assert len(_headings()) >= MIN_SECTIONS, (
        f"only {len(_headings())} sections, expected at least {MIN_SECTIONS}: "
        f"sections were probably deleted by an edit")


@pytest.mark.parametrize("item", REQUIRED_ITEMS)
def test_every_worked_reviewer_item_still_has_a_section(item):
    heads = _headings()
    assert any(h.startswith(item) for h in heads), (
        f"no section for {item}; present: {heads}")


def test_no_two_sections_share_a_heading():
    heads = _headings()
    dupes = {h for h in heads if heads.count(h) > 1}
    assert not dupes, (
        f"duplicate section heading(s) {sorted(dupes)}. Two sections with one "
        f"title are what let a positional lookup match the wrong section and "
        f"delete the text between them.")


def test_the_matrix_says_what_is_unresolved():
    # A matrix that only records successes is not a response matrix. Every
    # delivery of this document has to be able to show the reviewer what is
    # still open.
    body = MATRIX.read_text(encoding="utf-8").lower()
    assert "unresolved" in body
    assert "not yet started" in body or "not started" in body
