"""Figure widths, measured, against what the submission file claims about them.

`paper/SUBMISSION.md` said: "Every figure in this manuscript is drawn at 7.0 in
wide = 504 points, i.e. exactly the double-column maximum ... No figure needs
resizing." Both halves were false. The figures were drawn at 7.1 in, and
`\\textwidth` in this build is 510.2 pt, so every full-width figure rendered
6.2 pt *over* ACS's stated double-column maximum of 504 pt while the file
claimed it sat exactly at it. Nothing checked, because nothing measured.

These tests measure. They deliberately do **not** assert ACS compliance: whether
the 240 / 300-504 pt bands bind the initial-submission PDF at all, as opposed to
graphics supplied for production, is not established from ACS's own pages, and a
test must not invent a requirement in order to look strict. What they assert is
the thing that is genuinely wrong when it is wrong -- that the numbers written
down in `SUBMISSION.md` are the numbers the build produces, and that no figure
breaks the one limit that is unambiguous (the 660 pt depth).
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
MAIN = PAPER / "main.tex"
BODY = PAPER / "body.tex"
SUBMISSION = PAPER / "SUBMISSION.md"

#: ACS's stated bands, quoted in SUBMISSION.md from the JCIM author guidelines.
#: Here only to be reported against, never to be enforced -- see the docstring.
SINGLE_MAX = 240.0
DOUBLE_MIN, DOUBLE_MAX = 300.0, 504.0
DEPTH_MAX = 660.0

#: ACS's "points" are PostScript points: the guidelines gloss 240 points as
#: "3.33 in." and 504 as "7 in.", i.e. 72 to the inch. TeX's point is 72.27 to
#: the inch. Comparing a TeX length with an ACS figure without converting is
#: wrong by 0.37%, which here is the same order as the overage being measured.
BP_PER_IN = 72.0
TEXPT_PER_IN = 72.27


def _geometry() -> tuple[float, float]:
    """(textwidth, columnwidth) in **ACS points**, from the build's own log.

    Read, not modelled. The first version of this function computed the text
    block from main.tex's geometry options -- 8.5 in minus two 0.72 in margins
    = 508.3 pt -- and disagreed with TeX by 1.9 pt, because geometry does not
    simply subtract the margins. A test that derives a number a different way
    from the thing it is checking will sooner or later be wrong about which of
    the two is broken, so this takes TeX's answer. main.tex writes both
    lengths to the log via \\showthe.
    """
    log = PAPER / "main.log"
    if not log.exists():
        pytest.skip("paper/main.log is absent; build the PDF first")
    text = log.read_text(errors="replace")
    tw = re.search(r"^\* \\textwidth=([0-9.]+)pt", text, re.M)
    cs = re.search(r"^\* \\columnsep=([0-9.]+)pt", text, re.M)
    if not tw or not cs:
        pytest.skip("main.log does not report \\textwidth and \\columnsep")
    textwidth, colsep = float(tw.group(1)), float(cs.group(1))
    colwidth = (textwidth - colsep) / 2
    # Returned in ACS points, which is the unit every band here is stated in.
    k = BP_PER_IN / TEXPT_PER_IN
    return textwidth * k, colwidth * k


def _included() -> dict[str, float]:
    """{figure filename: the fraction of \\textwidth it is rendered at}.

    A figure set at \\columnwidth or \\linewidth inside a one-column float is
    recorded as the column fraction, which the caller converts.
    """
    out: dict[str, float] = {}
    for src in (MAIN, BODY):
        if not src.exists():
            continue
        for m in re.finditer(
                r"\\includegraphics\[([^\]]*)\]\{([^}]*\.pdf)\}",
                src.read_text()):
            opts, path = m.group(1), m.group(2)
            name = Path(path).name
            frac = re.search(r"width=([0-9.]*)\\(textwidth|columnwidth|linewidth)",
                             opts)
            if not frac:
                continue
            scale = float(frac.group(1)) if frac.group(1) else 1.0
            # columnwidth/linewidth in a single-column float is the column, not
            # the text block; both are recorded negative to mark that, so the
            # caller cannot mix the two up silently.
            out[name] = scale if frac.group(2) == "textwidth" else -scale
    if not out:
        pytest.skip("no figures included by width in the manuscript sources")
    return out


def _rendered_widths() -> dict[str, float]:
    tw, cw = _geometry()
    return {n: (f * tw if f > 0 else -f * cw) for n, f in _included().items()}


def test_every_included_figure_exists():
    for name in _included():
        assert (PAPER / "figs" / name).exists(), (
            f"{name} is included by the manuscript but is not in paper/figs/")


def test_no_figure_exceeds_the_depth_limit():
    """The one band with no ambiguity: 660 pt including the caption."""
    if not (PAPER / "figs").is_dir():
        pytest.skip("no figures on disk")
    too_tall = {}
    for name in _included():
        f = PAPER / "figs" / name
        if not f.exists():
            continue
        out = subprocess.run(["pdfinfo", str(f)], capture_output=True,
                             text=True)
        if out.returncode != 0:
            pytest.skip("pdfinfo is unavailable")
        m = re.search(r"Page size:\s+([0-9.]+) x ([0-9.]+)", out.stdout)
        if not m:
            continue
        w, h = float(m.group(1)), float(m.group(2))
        # Rendered depth scales with the rendered width.
        rendered = _rendered_widths()[name]
        if h * (rendered / w) > DEPTH_MAX:
            too_tall[name] = h * (rendered / w)
    assert not too_tall, (
        f"figure(s) deeper than ACS's {DEPTH_MAX:.0f} pt limit before the "
        f"caption is even counted: {too_tall}")


def test_the_submission_file_states_the_widths_this_build_produces():
    """The failure that actually happened: a confident number nobody measured."""
    if not SUBMISSION.exists():
        pytest.skip("no SUBMISSION.md")
    tw, cw = _geometry()
    text = SUBMISSION.read_text()
    for label, value in (("textwidth", tw), ("columnwidth", cw)):
        # The file must quote this build's figure to one decimal place, in ACS
        # points, however it spells the unit ("508.3 ACS points", "508.3 pt").
        pattern = re.escape(f"{value:.1f}") + r"\s*(ACS\s+)?(points|pt)\b"
        assert re.search(pattern, text), (
            f"SUBMISSION.md does not state the {label} this build produces "
            f"({value:.1f} ACS points). It previously claimed 504 points for a "
            "build whose full-width figures render at 508.3; whatever the file "
            "says about figure widths has to be the measured number.")


def test_the_submission_file_does_not_claim_a_compliance_it_does_not_have():
    if not SUBMISSION.exists():
        pytest.skip("no SUBMISSION.md")
    tw, cw = _geometry()
    text = SUBMISSION.read_text()
    complies = tw <= DOUBLE_MAX and cw <= SINGLE_MAX
    if complies:
        return
    # The file is allowed to *quote* the retracted claim -- it does, under a
    # heading saying it was wrong -- so looking for the sentence alone would
    # fail on the retraction itself, which is how this test first behaved.
    # What must be present is the retraction.
    assert "was wrong and said so with confidence" in text, (
        f"this build renders full-width figures at {tw:.1f} pt against a "
        f"{DOUBLE_MAX:.0f} pt maximum and single-column at {cw:.1f} pt against "
        f"{SINGLE_MAX:.0f} pt, but SUBMISSION.md does not retract the claim "
        "that no figure needs resizing.")
    assert "not established" in text, (
        "the overage is stated but the file no longer says that whether these "
        "bands bind the initial submission at all is not established; without "
        "that, the section reads as a known violation rather than an open "
        "question.")


def test_the_toc_graphic_requirement_is_recorded_as_outstanding():
    """A required deliverable the paper does not yet have must stay visible."""
    if not SUBMISSION.exists():
        pytest.skip("no SUBMISSION.md")
    text = SUBMISSION.read_text()
    assert "A graphic must be included with each manuscript" in text, (
        "SUBMISSION.md no longer quotes ACS's TOC-graphic requirement. It is "
        "required for every manuscript, the paper does not have one, and an "
        "earlier version of the file recorded it as 'not established' for "
        "Articles -- do not let it go quiet again.")
    assert "fig_lead.pdf` is not a candidate" in text or \
           "fig_lead.pdf` is the candidate" not in text, (
        "SUBMISSION.md still proposes fig_lead.pdf as the TOC graphic. ACS "
        "says to avoid a graphic that already appears in the text, and that "
        "figure is in the text.")
