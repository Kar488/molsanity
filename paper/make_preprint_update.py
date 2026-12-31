#!/usr/bin/env python3
"""Build paste-ready update sheets for the two preprint deposits.

The deposits carry an older version of this work: when this was written the
ChemRxiv record still held the superseded abstract and a two-sentence AI
disclosure. Updating a deposit means retyping several fields into a web form,
which is exactly where a stale paragraph survives unnoticed.

So the fields are extracted from `paper/SUBMISSION.md` rather than copied by
hand. That file's abstract is itself checked against the manuscript by
`make_submission_abstract.py --check`, so a field that drifts from the paper
fails a test before it reaches a form.

Writes `paper/CHEMRXIV_UPDATE.md` and `paper/RESEARCHSQUARE_UPDATE.md`,
ordered to match the deposit forms top to bottom.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUB = HERE / "SUBMISSION.md"

CHEMRXIV_DOI = "10.26434/chemrxiv.15007184/v2"
RS_DOI = "10.21203/rs.3.rs-10621100/v1"


def section(text: str, heading: str) -> str:
    """The body of one '## ' section, up to the next heading of any level."""
    i = text.index(heading)
    j = i + len(heading)
    nxt = re.search(r"^#{2,3} ", text[j:], re.M)
    return text[j:j + nxt.start()] if nxt else text[j:]


def quoted(body: str) -> str:
    """The blockquote inside a section: the lines that start with '> '.

    Stops at the first blank line after the quote has started, so a section
    holding commentary after its quote yields only the quote.
    """
    out: list[str] = []
    for line in body.splitlines():
        if line.startswith(">"):
            out.append(line[1:].lstrip())
        elif out and not line.strip():
            break
    if not out:
        raise SystemExit("no blockquote found in section")
    return "\n".join(out).strip()


def unwrap(text: str) -> str:
    """Join hard-wrapped lines into paragraphs fit for a web form.

    The source is wrapped at column 79, and three of its wraps fall straight
    after a hyphen inside a compound: molecule-model, feature-masking,
    activity-cliff. Pasting the wrapped text into a single-line form field
    turns each newline into a space and the compounds into "molecule- model".
    That is what reached the deposit the first time. A line ending in a hyphen
    is therefore joined with no space; every other line joins with one.
    """
    out = []
    for para in text.split("\n\n"):
        lines = [l.strip() for l in para.splitlines() if l.strip()]
        if not lines:
            continue
        acc = lines[0]
        for nxt in lines[1:]:
            acc = acc + nxt if acc.endswith("-") else acc + " " + nxt
        out.append(acc)
    return "\n\n".join(out)


def prose(body: str) -> str:
    """A section's plain paragraphs, with the markdown stripped."""
    out = [l for l in body.splitlines() if not l.startswith(("|", ">", "#"))]
    return "\n".join(out).strip()


def main() -> int:
    if not SUB.exists():
        print(f"missing {SUB}", file=sys.stderr)
        return 1
    t = SUB.read_text(encoding="utf-8")

    abstract = unwrap(prose(section(t, "## Abstract (plain text)")))
    keywords = prose(section(t, "## Keywords")).split("\n\n")[0].strip()
    # Research Square's field is explicitly comma-separated; the sheet's own
    # list uses semicolons, which would be pasted in verbatim and read as one
    # long keyword.
    keywords_commas = ", ".join(
        k.strip() for k in keywords.replace(";", ",").split(",") if k.strip())
    acks = unwrap(quoted(section(t, "## Acknowledgements (paste-ready)")))
    data = unwrap(quoted(
        section(t, "## Data availability *(JCIM)* — paste-ready")))
    version_note = unwrap(
        quoted(section(t, "**Version note, paste-ready:**")))

    # ChemRxiv's validator raises "Missing Supplement Caption" for every
    # supplementary item without a caption title and caption text, so each
    # one needs both. The four additional files already carry a title and a
    # description in the packaging script's FILES table; taking them from
    # there means a caption cannot drift from the file it describes.
    sys.path.insert(0, str(HERE))
    from make_additional_files import FILES as _AF

    def _clean(s: str) -> str:
        return s.replace("--", "\u2013").replace("  ", " ").strip()

    caps = [(
        "Supporting_Information.pdf", "Supporting Information",
        "Methods, derivations, extended tables, sensitivity analyses and the "
        "full audited-cell inventories. Every S-numbered section and table "
        "referenced in the manuscript appears in this document.",
    )]
    for n, ext, title, desc, _src in _AF:
        caps.append((f"Additional_file_{n}.{ext}", title, _clean(desc)))

    capblocks = "\n\n".join(
        f"**{fn}**\n\n- *Caption title:* {title}\n- *Caption text:* {desc}"
        for fn, title, desc in caps)

    files = [
        ("Main document", "paper/main.pdf",
         "The 37-page build. Replaces the current main document."),
        ("Supplementary", "paper/submission/Supporting_Information.pdf",
         "41 pages. NEW: the previous deposit did not carry it, and every "
         "S-numbered reference in the manuscript resolves into it."),
        ("Supplementary", "paper/submission/Additional_file_1.pdf",
         "Supplementary notes and summary tables, 4 pages."),
        ("Supplementary", "paper/submission/Additional_file_2.csv",
         "Per-cell audit matrix."),
        ("Supplementary", "paper/submission/Additional_file_3.csv",
         "Across-seed variance."),
        ("Supplementary", "paper/submission/Additional_file_4.csv",
         "Head-to-head benchmark."),
    ]
    filetab = "\n".join(f"| {a} | `{b}` | {c} |" for a, b, c in files)

    common = f"""
## 1. Title

MolSanity: A Reliability Audit for Feature Attributions on Molecular Graph
Neural Networks

(Unchanged. Do not retype it; a stray edit here breaks the match between the
deposit and the manuscript.)

## 2. Authors

K. Iyer; N. Sabar

**Check the affiliation.** Both deposits list both authors at La Trobe
University. The manuscript carries a UTS present address for K.I. If that
should appear here too, this is the moment.

## 3. Abstract — REPLACE ENTIRELY

The deposit holds the superseded abstract. Select all and replace with:

{abstract}

## 4. Keywords

{keywords}

Research Square's field says "separated by commas". Paste this form there:

{keywords_commas}

The semicolon list above is the manuscript's own. ChemRxiv takes them as separate tags; enter them
one at a time if the field behaves that way.

## 5. Funder Information — leave it empty

The validator raises "Missing Funder information" when no funder is listed.
It cannot be satisfied for this paper: the field is a lookup against a funder
registry, so there is no entry for "none" and typing it returns no options.

Cancel the dialog and leave the warning standing. It is a warning, not an
error, and a deposit posts with warnings outstanding. Do not list an
institution in place of a funder: La Trobe did not fund this work, and naming
it there would assert a grant that does not exist.

The funding position is already stated in the manuscript itself, under
Funding and Competing Interests, so a reader is not left guessing:

This research received no external funding and the authors declare no
competing financial interests.

## 6. Data Availability Statement — REPLACE

{data}

## 7. Acknowledgements, including the AI disclosure — REPLACE

The deposit's AI disclosure is a two-sentence version. The manuscript's is
longer and says plainly what the assistant did and did not do. Replace the
whole acknowledgements block with:

{acks}

## 8. Files to upload

| Form field | File | Notes |
| --- | --- | --- |
{filetab}

Rebuild before uploading, or the files will not match the text above:

```
make -C paper pdf && make -C paper submission-files
```

The packaging step refuses to run if `si.pdf` is absent, so a bundle missing
the Supporting Information cannot be produced by accident.

### Graphical abstract

Upload `paper/figs/toc_graphic_author_300dpi.tif` (975 x 525 px at 300 dpi,
RGB, LZW compressed, exactly the 3.25 x 1.75 in ACS maximum display area).
A 600 dpi copy is committed beside it as `toc_graphic_author_600dpi.tif` if a
higher resolution is ever asked for. The same graphic is the manuscript's own
table-of-contents image, so the deposit and the paper show one picture.

This artwork is the authors' own, drawn by K.I.; it is not produced by the
repository's code, because ACS prohibits AI-generated TOC artwork. The build
checks its format only. Do not substitute the older generated
`fig_toc_graphic.*`, which is superseded.

**Not the PNG.** ChemRxiv's picker refused PNG in practice when this was tried
on 2026-12-28, and Research Square's picker may behave the same way. TIFF is
accepted. Avoid JPEG whatever the picker allows: this graphic is line art and
lettering, and JPEG will ring around the edges.

- *Caption:* The atoms a benchmark labels as the reference and the atoms a
  trained model depends on need not be the same, which is what MolSanity's
  four suitability checks are for.
- *Credit:* leave empty. The figure is the authors' own; the field is for
  third-party image attribution.

The two accessibility fields are not optional in practice: a graphical
abstract carries the paper's central claim, and without them a screen reader
conveys none of it.

- *Alt text:* A schematic molecule with two different atom sets highlighted,
  beside MolSanity's four numbered suitability checks leading to a benchmark
  assessment.

- *Long description:* On the left, a schematic molecule is drawn: a
  chlorine-substituted benzene ring joined through an amide to a second
  benzene ring bearing a nitro group. Two regions are shaded in different
  colours. The nitro group is shaded amber and labelled "Reference labels",
  the atoms a benchmark names as the answer. The chlorophenyl ring, the amide
  nitrogen and the carbonyl oxygen are shaded teal and labelled "Model
  dependence", the atoms the trained model actually relies on. The two sets
  do not coincide. A note beneath reads "Schematic illustration". An arrow
  leads to the centre, headed "MolSanity", where four checks are listed, each
  with a small graph icon: 1, mask validity, drawn as a graph with a tick; 2,
  atom specificity, with a few nodes picked out in amber; 3, model reliance,
  marked with an asterisk, with nodes outlined in teal; and 4, structural
  shortcuts, where dark nodes point to amber ones. A bracket gathers the four
  checks and a further arrow leads to the words "Benchmark assessment". A
  footnote reads "*Requires trained model", marking the one check of the four
  that cannot be run without one.

### Supplement captions

Every supplementary item needs both a caption title and caption text, or the
validator raises "Missing Supplement Caption" once per item.

{capblocks}

## 9. Version note

{version_note}
"""

    chem = f"""# ChemRxiv — paste-ready update

Generated by `paper/make_preprint_update.py`. Do not edit by hand: rerun it.

**Deposit:** `{CHEMRXIV_DOI}` (current). Posting this makes it `/v3`.

Work top to bottom; the numbering matches the order the fields appear in the
editor.
{common}
## 10. After posting

1. The DOI becomes `{CHEMRXIV_DOI.replace('/v2', '/v3')}`. Write the real one
   into `paper/SUBMISSION.md` and `.zenodo.json`.
2. Then, and only then, re-cut the archive tag. See
   §Archiving and the Zenodo deposit in `paper/SUBMISSION.md`.

Always cite this DOI with its version path. The bare
`10.26434/chemrxiv.15007184` does not resolve, and neither do the dotted
`.v1`/`.v2` forms.
"""

    rs = f"""# Research Square — paste-ready update

Generated by `paper/make_preprint_update.py`. Do not edit by hand: rerun it.

**Deposit:** `{RS_DOI}`, posted 2 November 2026, CC BY 4.0, filed as a Method
Article. Posting this makes it `/v2`.

## 0. Why this is the deposit to update

ChemRxiv declined the update on 31 December 2026, on the ground that the
manuscript had already appeared on Research Square and that ChemRxiv posts
only new content. No ChemRxiv v3 exists. Research Square is therefore the only
preprint that can be brought up to date, and its posting is the one a reader
or reviewer is most likely to find.

Research Square is BMC's preprint server and BMC posts "In Review" preprints
automatically, so this deposit is most likely a by-product of the earlier
journal submission rather than one the authors made deliberately. That
submission has been declined, and Research Square does not withdraw such
postings on rejection; the stale review status lapses on its own.

**The flow has fourteen steps and pre-fills the existing data.** Every
required section has to be opened, reviewed and saved, including the ones that
already look right. Replacing the manuscript file alone does not resubmit.
Work down the sections below in order, then use Submit Revision at step 14.

### The form's fourteen steps, and where each is answered below

The form's numbering is its own; the sections of this sheet are numbered
separately. Use this map. Steps with no asterisk on the form are optional.

| Form step | What to do | Section here |
| --- | --- | --- |
| 1. Manuscript file | Delete the old PDF, upload `paper/main.pdf` | §8 |
| 2. Title | Already correct. Save and continue without retyping | §1 |
| 3. Article type | Leave as filed (Method Article). Changing it serves nothing | — |
| 4. Area of study | Optional. Cheminformatics / computational chemistry | — |
| 5. Author information | Check the affiliations | §2 |
| 6. Abstract | Select all, replace | §3 |
| 7. Keywords | **Commas, not semicolons** — this form says so | §4 |
| 8. Figure files | Leave empty: every figure is already in the PDF | — |
| 9. Supplementary files | Remove the old set, upload the six listed | §8 |
| 10. Primary institution | La Trobe University, where the work was done | — |
| 11. Funding information | Leave empty; see why | §5 |
| 12. Ethics declarations | Not applicable: no human or animal subjects, public data only | — |
| 13. Competing interests | None | — |
| 14. Submit | Only after every section above shows a green check | — |

**This form has no graphical-abstract field, no data-availability field and no
acknowledgements field.** Research Square takes those from the manuscript
itself, and all three are already in `main.pdf`. Sections 6 and 7 below are
kept for reference and for ChemRxiv; there is nothing to paste from them here.
{common}
## 10. After posting

The DOI becomes `{RS_DOI.replace('/v1', '/v2')}`. Write the real one into
`paper/SUBMISSION.md` and `.zenodo.json` before re-cutting the archive tag.

Cite it with the version path: bare `10.21203/rs.3.rs-10621100` returns 404.
"""

    for name, body in (("CHEMRXIV_UPDATE.md", chem),
                       ("RESEARCHSQUARE_UPDATE.md", rs)):
        (HERE / name).write_text(body.lstrip() + "\n", encoding="utf-8")
        print(f"  wrote paper/{name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
