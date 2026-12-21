"""The manuscript's back matter must match what this journal actually accepted.

The guidelines page says what JCIM *asks* for. The accepted-manuscript version
of M-JEPA (same corresponding author, same journal, same year) says what JCIM
*took*, and where the two disagree the second is the stronger evidence.
`paper/SUBMISSION.md` records that structure; these tests hold the manuscript
to it.

The failure this guards against is not a missing section -- it is a stale
checklist. SUBMISSION.md listed `Corresponding Authors`, `Author Contributions`
and `Funding and Competing Interests` as missing from the manuscript for three
days after all three had been added, because nothing checked. A submission
checklist that is wrong in the safe direction wastes an afternoon; one that is
wrong in the other direction is a desk rejection.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
BODY = REPO / "paper" / "body.tex"

# The order the accepted M-JEPA manuscript puts these in. Acknowledgements is
# deliberately NOT here: M-JEPA has no such section, ours carries the
# generative-AI disclosure the guidelines ask for, and SUBMISSION.md records
# that asymmetry as safe in our direction.
ACCEPTED_ORDER = [
    "Data and Software Availability",
    "Supporting Information",
    "Corresponding Authors",
    "Author Contributions",
    "Funding and Competing Interests",
]


def _sections() -> list[str]:
    return re.findall(r"^\\section\{([^}]*)\}", BODY.read_text(), re.M)


@pytest.mark.skipif(not BODY.is_file(), reason="manuscript body absent")
@pytest.mark.parametrize("name", ACCEPTED_ORDER)
def test_the_section_the_accepted_manuscript_carries_is_present(name):
    assert name in _sections(), (
        f"the accepted JCIM manuscript from this author carries a "
        f"'{name}' section and this one does not; see "
        f"paper/SUBMISSION.md, 'What JCIM accepted from this author'")


@pytest.mark.skipif(not BODY.is_file(), reason="manuscript body absent")
def test_the_back_matter_runs_in_the_order_that_was_accepted():
    """Availability before Supporting Information is ACS's own order, not ours."""
    sections = _sections()
    got = [s for s in sections if s in ACCEPTED_ORDER]
    assert got == ACCEPTED_ORDER, (
        f"back matter order is {got}, the accepted manuscript's is "
        f"{ACCEPTED_ORDER}")


@pytest.mark.skipif(not BODY.is_file(), reason="manuscript body absent")
def test_the_availability_section_uses_acss_heading_not_ours():
    """'Data and code availability' is our wording; ACS's is 'Data and Software
    Availability', and that is what the accepted manuscript carries."""
    text = BODY.read_text()
    assert "\\section{Data and Software Availability}" in text
    assert "\\section{Data and code availability}" not in text


@pytest.mark.skipif(not BODY.is_file(), reason="manuscript body absent")
def test_every_author_has_an_orcid_and_an_email_in_the_corresponding_block():
    """M-JEPA's block is name, affiliation, ORCID, email, per author.

    A title-page ORCID is not what was accepted: the accepted manuscript
    repeats it in the back matter, which is the form a desk check reads.
    """
    text = BODY.read_text()
    start = text.index("\\section{Corresponding Authors}")
    nxt = text.index("\\section{", start + 10)
    block = text[start:nxt]

    names = re.findall(r"\\textbf\{([^}]+)\}", block)
    assert len(names) >= 2, f"expected an entry per author, found {names}"
    assert len(re.findall(r"orcid\.org/", block)) >= len(names), (
        "every author in the block needs an ORCID")
    assert len(re.findall(r"mailto:", block)) >= len(names), (
        "every author in the block needs an email")
    # One `in block` check passed however many authors the block held, so a
    # second author with no affiliation line would not have been noticed.
    # Check each author's own entry instead.
    for name in names:
        entry = block.split(name, 1)[1].split("\\noindent", 1)[0]
        assert "La Trobe University" in entry, (
            f"{name}'s entry carries no affiliation")

    # K.I. moved to UTS after the work was done, so La Trobe stays as the
    # affiliation and UTS is a present address. Both must be there: dropping
    # La Trobe misstates where the work happened, dropping UTS leaves the
    # journal with an address that will stop forwarding.
    ki = block.split("Karthik Iyer", 1)[1].split("\\noindent", 1)[0]
    assert "Present address" in ki and "University of Technology Sydney" in ki, (
        "Karthik Iyer's entry should carry La Trobe as the affiliation and "
        "UTS as a present address")


@pytest.mark.skipif(not BODY.is_file(), reason="manuscript body absent")
def test_the_funding_statement_covers_funding_and_competing_interests_both():
    """M-JEPA's single sentence covers both; a section naming only one is a gap."""
    text = BODY.read_text()
    start = text.index("\\section{Funding and Competing Interests}")
    block = text[start:start + 600].lower()
    assert "funding" in block
    assert "competing" in block


@pytest.mark.skipif(not BODY.is_file(), reason="manuscript body absent")
def test_the_generative_ai_disclosure_survives_in_acknowledgements():
    """Ours keeps a disclosure the accepted manuscript does not have.

    That asymmetry is deliberate and recorded: the guidelines page asks for the
    disclosure in Acknowledgments, and having one where the exemplar has none
    is safe in our direction. This test exists so the section is not "tidied"
    toward the exemplar by someone reading only the comparison table.
    """
    text = BODY.read_text()
    assert "\\section{Acknowledgements}" in text
    assert "Generative AI disclosure" in text
