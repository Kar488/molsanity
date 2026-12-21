"""The reviewer-response tally must match the rows it summarises.

`paper/REVIEWS.md` carries a per-comment verdict for every reviewer point and a
summary table at the end. The table is written by hand and the rows are edited
as work lands, so the two drift: on 2026-12-21 the table still recorded the
introduction restructure as open and the fingerprint split as partly done, both
of which had landed days and hours earlier respectively. A stale tally in the
document that tracks what has been answered is worse than no tally, because it
is the thing a reader checks instead of reading 250 lines of rows.

This test recounts the verdicts from the rows and fails if the table disagrees.
It is deliberately strict about the total as well as the per-section counts, so
that adding a comment without tallying it also fails.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pytest

REVIEWS = Path(__file__).resolve().parents[1] / "paper" / "REVIEWS.md"
VERDICTS = ("DONE", "PARTLY", "OPEN")

pytestmark = pytest.mark.skipif(not REVIEWS.exists(), reason="REVIEWS.md missing")


def _counted() -> dict[str, Counter]:
    """Verdicts counted from the per-comment rows, by section."""
    lines = REVIEWS.read_text().splitlines()
    out: dict[str, Counter] = {}

    # Reviewer 1: one verdict per "### R1.x — ... — **VERDICT**" heading.
    r1 = Counter()
    for line in lines:
        if line.startswith("### R1."):
            m = re.search(r"\*\*([A-Z][A-Z ]*?)(?:,|\*\*)", line)
            if m and m.group(1).strip() in VERDICTS:
                r1[m.group(1).strip()] += 1
    out["Reviewer 1"] = r1

    # Reviewer 2: table rows and bullet items, per "###" section.
    start = next(i for i, l in enumerate(lines) if l.startswith("## Reviewer 2"))
    end = next(i for i, l in enumerate(lines) if l.startswith("## Tally"))
    sec = None
    buf: list[str] = []

    def flush():
        """A bullet may wrap over several lines; its verdict can be on any."""
        if sec is None or not buf:
            return
        text = " ".join(buf)
        m = re.search(r"\b(DONE|PARTLY|OPEN)\b", text)
        if m:
            out[sec][m.group(1)] += 1
        buf.clear()

    for line in lines[start:end]:
        if line.startswith("### "):
            flush()
            sec = line[4:].strip()
            out.setdefault(sec, Counter())
        elif sec is None:
            continue
        elif line.startswith("- ") or line.startswith("- **"):
            flush()
            buf.append(line)
        elif buf and line.startswith("  "):
            buf.append(line)
        elif line.startswith("|") and line.count("|") >= 3 and "---" not in line:
            flush()
            m = re.search(r"\*\*(DONE|PARTLY|OPEN)\*\*", line)
            if m:
                out[sec][m.group(1)] += 1
        else:
            flush()
    flush()
    return {k: v for k, v in out.items() if sum(v.values())}


def _tallied() -> tuple[dict[str, tuple[int, int, int]], tuple[int, int, int]]:
    """The summary table's own numbers."""
    txt = REVIEWS.read_text()
    block = txt[txt.index("## Tally"):]
    rows, total = {}, None
    for line in block.splitlines():
        m = re.match(r"\|\s*\*{0,2}(.+?)\*{0,2}\s*\|\s*\*{0,2}(\d+)\*{0,2}\s*\|"
                     r"\s*\*{0,2}(\d+)\*{0,2}\s*\|\s*\*{0,2}(\d+)\*{0,2}\s*\|", line)
        if not m:
            continue
        label, d, p, o = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
        if label.lower().startswith("total"):
            total = (d, p, o)
        else:
            rows[label] = (d, p, o)
    return rows, total


def test_the_total_matches_the_counted_verdicts():
    counted = _counted()
    _, total = _tallied()
    assert total is not None, "the Tally table has no Total row"
    agg = Counter()
    for c in counted.values():
        agg.update(c)
    got = (agg["DONE"], agg["PARTLY"], agg["OPEN"])
    assert got == total, (
        f"the Tally total says DONE/PARTLY/OPEN = {total} but the rows above "
        f"count {got}.\nPer section: "
        + "; ".join(f"{k}={dict(v)}" for k, v in counted.items())
        + "\nUpdate the Tally table in paper/REVIEWS.md to match the rows."
    )


def test_the_total_row_states_the_right_number_of_comments():
    txt = REVIEWS.read_text()
    block = txt[txt.index("## Tally"):]
    m = re.search(r"\*\*Total \((\d+)\)\*\*", block)
    assert m, "the Total row no longer declares a comment count"
    declared = int(m.group(1))
    _, total = _tallied()
    counted_in_columns = sum(total)
    # R1.1 is "REPORTED, not fixed" and sits in no column; the document says so.
    assert declared - counted_in_columns in (0, 1), (
        f"the Total row declares {declared} comments but the columns hold "
        f"{counted_in_columns}; a gap larger than the one uncategorised R1.1 "
        "comment means a comment is tallied in no column and unexplained"
    )
    if declared != counted_in_columns:
        assert "REPORTED, not fixed" in txt, (
            "the tally leaves a comment out of every column without saying "
            "which one or why"
        )


def test_no_section_row_disagrees_with_its_own_count():
    """Catches a single section drifting even when the total happens to match."""
    counted = _counted()
    rows, _ = _tallied()
    problems = []
    for label, nums in rows.items():
        key = re.sub(r"\s*\(\d+\)\s*$", "", label).strip()
        key = re.sub(r"^R2:\s*", "", key).strip()
        match = next((k for k in counted
                      if k.lower() == key.lower()
                      or k.lower().startswith(key.lower())), None)
        if match is None:
            problems.append(f"tally row {label!r} matches no section above")
            continue
        c = counted[match]
        got = (c["DONE"], c["PARTLY"], c["OPEN"])
        if got != nums:
            problems.append(f"{label}: table says {nums}, rows count {got}")
    assert not problems, "\n  ".join(["tally rows disagree:"] + problems)


def test_every_reviewer_comment_carries_a_verdict():
    """A comment with no verdict is invisible to the tally and to a reader."""
    lines = REVIEWS.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("## Reviewer 2"))
    end = next(i for i, l in enumerate(lines) if l.startswith("## Tally"))
    missing = []
    for line in lines[start:end]:
        if not line.startswith("|") or line.count("|") < 3 or "---" in line:
            continue
        if line.strip().startswith("| Comment") or "| Status" in line:
            continue
        if not re.search(r"\*\*(DONE|PARTLY|OPEN|NOT DONE)\*\*", line):
            missing.append(line.strip()[:90])
    assert not missing, (
        "reviewer comments with no verdict:\n  " + "\n  ".join(missing)
    )
