"""The reviewer reports must not be committed, and the audit must stay a paraphrase.

Peer review is confidential by convention and this repository is public.
`paper/REVIEWS.md` tracks what each review comment asked for and whether it has
been answered, which needs the substance of the comments but not their wording,
and not the names of the people who wrote them.

That distinction is easy to lose: the obvious way to make the audit more useful
is to paste the reports in beside it, and nothing in the build would complain.
These tests make the repository complain instead.

The needles here are deliberately generic -- a publisher's mail domain, a
submission-ID line -- so that the guard does not itself commit the thing it is
guarding against. The editor is checked for structurally, by the absence of an
attribution line, for the same reason.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
REVIEWS = REPO / "paper" / "REVIEWS.md"

# Directories that hold no prose and would make the sweep slow or noisy.
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "artifacts", "results",
             "node_modules", ".venv", "venv", "data", "inflight"}

TEXT_SUFFIXES = {".md", ".tex", ".txt", ".py", ".yaml", ".yml", ".json",
                 ".bib", ".cfg", ".toml", ".rst"}


def _text_files() -> list[Path]:
    out = []
    for p in REPO.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(REPO).parts):
            continue
        out.append(p)
    return out


def test_the_audit_says_it_is_a_paraphrase():
    """Without the notice, a later reader cannot tell a paraphrase from a quote."""
    assert REVIEWS.exists(), "paper/REVIEWS.md is missing"
    text = REVIEWS.read_text()
    assert "deliberately a paraphrase" in text
    assert "not** committed" in text or "not committed" in text


def test_the_audit_names_no_editor():
    """Checked structurally so this test need not carry the name itself."""
    text = REVIEWS.read_text()
    assert "editor:" not in text.lower(), (
        "REVIEWS.md carries an editor attribution line; the handling editor "
        "did not agree to be named in a public repository")


def test_no_file_carries_the_publishers_editorial_address():
    """A pasted decision letter brings its From: header with it.

    The needle is assembled at run time so that this guard is not itself a
    file in the repository containing the address it forbids -- which it was,
    on the first run, and the test duly failed on itself.
    """
    needle = "@" + "springer" + "nature" + ".com"
    offenders = [p.relative_to(REPO) for p in _text_files()
                 if needle in p.read_text(errors="replace")]
    assert not offenders, (
        f"the decision letter looks committed in: {offenders}. The reports "
        "are deliberately kept out of this repository; see paper/REVIEWS.md")


def test_no_file_carries_a_submission_id():
    """The other header a pasted letter brings, and an identifier of the author."""
    pattern = re.compile(r"Submission ID\s*[:=]?\s*[0-9a-f]{8}-[0-9a-f]{4}",
                         re.IGNORECASE)
    offenders = [p.relative_to(REPO) for p in _text_files()
                 if pattern.search(p.read_text(errors="replace"))]
    assert not offenders, f"a submission ID is committed in: {offenders}"


def test_the_audit_still_tracks_every_comment():
    """Redaction must not have cost the file its job.

    The point of removing the quotations was to keep the tracking while
    dropping the wording. If the status markers went with them, the redaction
    broke the thing it was protecting.
    """
    text = REVIEWS.read_text()
    for marker in ("DONE", "PARTLY", "OPEN"):
        assert marker in text
    assert re.search(r"R1\.\d", text), "Reviewer 1's comments are not tracked"
    assert "Reviewer 2" in text, "Reviewer 2's comments are not tracked"
    # The tally is what gets read first; it must still add up to the total.
    # Four outcome columns since 2026-12-21: REPORTED joined DONE/PARTLY/OPEN
    # so that R1.1 -- answered by withdrawing the claim rather than by
    # producing evidence -- sits in a column instead of a footnote. Every
    # comment belongs to exactly one column, which is what this check is for.
    row = re.search(r"\|\s*\*\*Total \((\d+)\)\*\*\s*"
                    + r"((?:\|\s*\*\*\d+\*\*\s*)+)\|", text)
    assert row, "the tally row is gone or no longer machine-readable"
    total = int(row.group(1))
    cols = [int(n) for n in re.findall(r"\*\*(\d+)\*\*", row.group(2))]
    assert len(cols) >= 3, (
        f"the tally has only {len(cols)} outcome columns; DONE, PARTLY and "
        "OPEN are the minimum")
    assert sum(cols) == total, (
        f"the tally does not add up: {'+'.join(map(str, cols))} != {total}. "
        "Every reviewer comment must sit in exactly one outcome column.")


@pytest.mark.parametrize("pronoun", ["he", "his", "him", "she", "her", "hers"])
def test_the_audit_does_not_guess_a_reviewers_gender(pronoun):
    """Neither reviewer stated their pronouns, so the file uses *they*."""
    text = REVIEWS.read_text()
    assert not re.search(rf"\b{pronoun}\b", text, re.IGNORECASE), (
        f"REVIEWS.md says '{pronoun}' of a reviewer whose pronouns are unknown")
