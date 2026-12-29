#!/usr/bin/env python3
"""Build the submission package: a flat source archive and four data files.

Written for BMC / Journal of Cheminformatics, where the manuscript was
submitted and rejected. The target is now JCIM, and the parts of this that were
BMC-specific are called out below rather than quietly re-labelled, because
JCIM's own requirements on two of them are **not established** from its author
guidelines -- see ``paper/SUBMISSION.md``, which marks every requirement
verified or not.

First, the manuscript. The BMC form took an *editable* file: a Word document,
or LaTeX with figures compressed into a .zip which the publisher compiles. A
PDF was not a manuscript upload there, so ``latex_sources`` emits the sources
and figures a compile service needs. Whether JCIM accepts a PDF at initial
submission is open; the archive is built either way, because it costs nothing
and an archive that does not compile is worth knowing about.

Second, the supplementary. Five raw ``.md`` files is not a supplementary set
at either venue: BMC wanted them numbered ``Additional file N``, listed with
name/format/title/description and cited in order; ACS wants a section labelled
Supporting Information, placed before the acknowledgements, with a brief
nonsentence description of each file including its extension (that one is
verified, and the manuscript now follows it). Neither states a file-naming
convention, so the generated names are kept. Both ask for data in a
machine-readable format -- spreadsheets rather than PDFs -- so the split here
is narrative to PDF, tables to CSV:

    Additional file 1  .pdf   supplementary notes and the small summary tables
    Additional file 2  .csv   per-cell audit matrix (the ground-truth rows)
    Additional file 3  .csv   across-seed mean/sd per cell
    Additional file 4  .csv   head-to-head benchmark incl. framework metrics

Everything is derived from results/, so the package cannot describe a different
run from the manuscript.

    python3 make_additional_files.py
"""
from __future__ import annotations

import csv
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
RESULTS = REPO / "results"
OUT = HERE / "submission"

#: Engines the archive is checked against, pdfLaTeX first because that is the
#: one the publisher runs. Both are wanted, but a machine with only one
#: installed should still produce the archive and say what it could not check,
#: rather than dying on ``FileNotFoundError`` halfway through -- which is what
#: it did, leaving the staged tree half-written and two supplementary tests
#: failing on an archive that had never been generated.
ENGINES = ("pdflatex", "xelatex")


def available_engines() -> list[str]:
    got = [e for e in ENGINES if shutil.which(e)]
    if not got:
        raise SystemExit(
            "no LaTeX engine found: install one of " + ", ".join(ENGINES))
    return got

# (number, extension, title, description, source report)
# Order is the order they are cited in the manuscript.
FILES = [
    (1, "pdf", "Supplementary notes and summary tables",
     "Ground-truth benchmark summary per dataset and split; the rationale-use "
     "partition testing the Faber objection; and the abstention "
     "coverage--reliability analysis, including the operating point that the "
     "10% below-chance target is not reachable at any coverage.",
     None),
    (2, "csv", "Per-cell audit matrix",
     "One row per (dataset, backbone, attributor, split, seed) combination: "
     "ground-truth localisation and AUPRC where node labels exist, occlusion "
     "faithfulness, motif coherence, Fidelity+/-, sparsity, calibration error "
     "and the predictive metrics. This is the main sweep: the cells audited "
     "under the scaffold and random split rules, and the source of the "
     "manuscript's cell-level figures and tables. It is not a complete "
     "inventory of every experiment reported. The later targeted arms, among "
     "them the matched-model comparison, the native edge attributions, the "
     "MAGE benchmark, the fingerprint-split arm and the OpenADMET probe, "
     "write their own artifacts under results/ in the repository and are not "
     "rows of this file.", "RESULTS.md"),
    (3, "csv", "Across-seed variance per cell",
     "Mean, standard deviation, minimum and maximum over the three seeds for "
     "every cell run under more than one seed. The spread here is the check on "
     "the single-seed selection tests of Table 5.", "SEED_VARIANCE.md"),
    (4, "csv", "Head-to-head benchmark including framework metrics",
     "Every audited cell scored on MolSanity's axes alongside the "
     "field-standard Fidelity+/-, sparsity, the GraphFramEx characterisation "
     "score and the PyG/DIG unfaithfulness metric, computed on the same "
     "molecules.", "BENCHMARK.md"),
]


def md_tables(text: str):
    """Every pipe table in a markdown report, as (heading, header, rows).

    Reports interleave prose, headings and tables, and a table's meaning comes
    from the heading above it -- SEED_VARIANCE has one table per metric under
    "## GT AUROC", "## occlusion rho" and so on. Dropping the heading would
    merge them into an unlabelled block.
    """
    tables, heading, subheading, header, rows = [], "", "", None, []

    def flush():
        nonlocal header, rows
        if header and rows:
            tables.append((heading, subheading, header, rows))
        header, rows = None, []

    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#"):
            flush()
            heading = s.lstrip("#").strip()
            subheading = ""
            continue
        # A bold line between a heading and a table is the table's context:
        # BENCHMARK writes "**BA-2Motifs - GINE - random split** (metric: x)"
        # above each paired comparison, and the identifiers appear nowhere in
        # the table itself. Dropping it left 334 rows with no dataset,
        # backbone or split, which is what shipped.
        if s.startswith("**") and "**" in s[2:]:
            flush()
            subheading = s
            continue
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s[1:-1].split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue                      # the |---| alignment row
            if header is None:
                header = cells
            else:
                rows.append(cells)
            continue
        if not s:
            continue
        flush()
    flush()
    return tables


#: Placeholders the reports print for "this metric does not exist on this cell".
#: They read correctly on a page and parse as text in a spreadsheet, which is
#: the opposite of what a machine-readable file needs, so they become empty.
NOT_APPLICABLE = {"—", "–", "-", "n/a", "N/A", "NA", "––"}


def _cell(v: str) -> str:
    v = v.strip()
    return "" if v in NOT_APPLICABLE else v


SPLIT_WORDS = ("random", "scaffold", "fingerprint", "motif")


def subheading_context(sub: str) -> dict:
    """Identifiers carried by a bold sub-heading above a table.

    BENCHMARK writes them as "**<dataset> . <backbone> . <split> split**
    (metric: <metric>)", separated by middle dots. They are the only record
    of which experiment a paired comparison came from, so they have to reach
    the CSV as columns rather than stay in prose.
    """
    out: dict[str, str] = {}
    m = re.search(r"\*\*(.+?)\*\*", sub)
    if not m:
        return out
    parts = [x.strip() for x in re.split(r"[\u00b7\u2219\u22c5]", m.group(1))
             if x.strip()]
    for part in parts:
        low = part.lower()
        word = low.replace(" split", "").strip()
        if word in SPLIT_WORDS:
            out["split"] = word
        elif "dataset" not in out:
            out["dataset"] = part
        elif "backbone" not in out:
            out["backbone"] = part
    mm = re.search(r"\(metric:\s*([^)]+)\)", sub)
    if mm:
        out["metric"] = mm.group(1).strip()
    return out


def write_csv(path: Path, report: str) -> int:
    """One CSV per report, over the union of every table's columns.

    A report emits several tables and they do not share a schema. Mapping each
    onto the single widest header silently dropped any column whose name was
    not in it, and the loss was total where the schemas differ most: all five
    columns of BENCHMARK's 22 paired-comparison tables -- method A, method B,
    n, median delta, p-value -- and rmse/mae/r2 for every regression row in
    RESULTS. The rows were present and empty, which is worse than absent.

    The union keeps every column, in first-seen order, and a row is blank
    where its table has no such column. The `section` column says which table
    a row came from, so a reader can filter back to one schema.
    """
    tables = md_tables((RESULTS / report).read_text())
    if not tables:
        raise SystemExit(f"no tables found in {report}")
    cols: list[str] = []
    for _heading, _sub, header, _rows in tables:
        for c in header:
            if c not in cols:
                cols.append(c)
    # Columns that exist only in a sub-heading still belong in the output.
    for _heading, sub, _header, _rows in tables:
        for c in subheading_context(sub):
            if c not in cols:
                cols.append(c)
    n = 0
    # utf-8-sig: the reports carry en dashes and multiplication signs, and
    # Excel reads a plain UTF-8 CSV as Latin-1 without the BOM.
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["section"] + cols)
        for heading, sub, header, rows in tables:
            idx = {c: i for i, c in enumerate(header)}
            ctx = subheading_context(sub)
            for r in rows:
                out = []
                for c in cols:
                    if c in idx and idx[c] < len(r):
                        out.append(_cell(r[idx[c]]))
                    else:
                        # Fall back to the table's own context before blank.
                        out.append(_cell(ctx[c]) if c in ctx else "")
                w.writerow([heading] + out)
                n += 1
    # Nothing may be dropped: every source column must appear in the output.
    missing = [c for _h, _s, header, _r in tables for c in header
               if c not in cols]
    if missing:
        raise SystemExit(f"{report}: columns lost from the CSV: {sorted(set(missing))}")

    # Every row must be traceable to the experiment it came from. A table
    # whose own header lacks these columns has to get them from its
    # sub-heading; if it does neither, the row is untraceable and the file is
    # not fit to ship.
    untraceable = []
    for heading, sub, header, rows in tables:
        ctx = subheading_context(sub)
        for key in ("dataset", "backbone", "split"):
            if key in cols and key not in header and key not in ctx:
                untraceable.append(f"{heading!r}: no {key}")
                break
    if untraceable:
        raise SystemExit(
            f"{report}: rows cannot be traced to an experiment: "
            f"{sorted(set(untraceable))}")
    return n


UNICODE_TEX = {
    # Characters the report generators emit that a text serif has no glyph for.
    # The star marking the ground-truth-best attributor rendered as an empty
    # box in the first build of this file, which is the kind of defect nobody
    # notices until a reviewer opens the PDF.
    "\u2b50": r"$\star$", "\u2605": r"$\star$", "\u2606": r"$\star$",
    "\u2713": r"$\checkmark$", "\u2717": r"$\times$",
    "\u03c1": r"$\rho$", "\u03c3": r"$\sigma$", "\u0394": r"$\Delta$",
    "\u2248": r"$\approx$", "\u2264": r"$\leq$", "\u2265": r"$\geq$",
    "\u2192": r"$\rightarrow$", "\u2190": r"$\leftarrow$",
    "\u00b1": r"$\pm$", "\u00d7": r"$\times$", "\u2212": "-",
    "\u00b7": r"$\cdot$", "\u2014": "---", "\u2013": "--",
    "\u2018": "`", "\u2019": "'", "\u201c": "``", "\u201d": "''",
}


def tex_escape(s: str) -> str:
    """Markdown inline -> LaTeX, escaping first so markup cannot be eaten."""
    for a, b in (("\\", "\x00"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"),
                 ("#", r"\#"), ("_", "\x01"), ("{", r"\{"), ("}", r"\}"),
                 ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}")):
        s = s.replace(a, b)
    # Emphasis is restored from the placeholders, so a literal underscore in a
    # column name survives while _italics_ still become italics. The first
    # build printed the markers verbatim: "_Faithfulness-only selection test_".
    s = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", s)
    # Single-asterisk emphasis after double, or the greedy bold rule would eat
    # it. The reports use both: "the *ground truth* says is best" printed its
    # asterisks in the first build.
    s = re.sub(r"(?<!\*)\*(?!\s)([^*]+?)(?<!\s)\*(?!\*)", r"\\emph{\1}", s)
    s = re.sub(r"(?<![A-Za-z0-9])\x01(\S(?:.*?\S)?)\x01(?![A-Za-z0-9])",
               r"\\emph{\1}", s)
    s = re.sub(r"`(.+?)`", lambda m: r"\texttt{" + m.group(1) + "}", s)
    s = s.replace("\x01", r"\_").replace("\x00", r"\textbackslash{}")
    for ch, tex in UNICODE_TEX.items():
        s = s.replace(ch, tex)
    return s


def md_to_tex(text: str, drop_title: bool = True) -> list[str]:
    """One report's markdown as LaTeX, preserving the order of prose and tables."""
    out, buf, lines, i = [], [], text.splitlines(), 0

    def flush():
        if buf:
            out.append(tex_escape(" ".join(buf)))
            out.append("")
            buf.clear()

    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("#"):
            flush()
            level, title = len(s) - len(s.lstrip("#")), s.lstrip("#").strip()
            if not (drop_title and level == 1):
                out.append(rf"\subsection*{{{tex_escape(title)}}}")
            i += 1
            continue
        if s.startswith("|") and s.endswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip()[1:-1].split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                out += tex_table(rows)
            continue
        if s.startswith("- ") or s.startswith("* "):
            flush()
            out.append(r"\begin{itemize}\itemsep2pt\parskip0pt")
            while i < len(lines) and lines[i].strip()[:2] in ("- ", "* "):
                out.append(r"\item " + tex_escape(lines[i].strip()[2:]))
                i += 1
            out.append(r"\end{itemize}")
            continue
        if s.startswith(">"):
            flush()
            # Consecutive quote lines are one paragraph. Emitting a quote
            # environment per line set each at its own \parskip, which read as
            # a double-spaced list rather than a block quotation.
            quoted = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quoted.append(lines[i].strip().lstrip("> ").strip())
                i += 1
            out.append(r"\begin{quote}\small " +
                       tex_escape(" ".join(q for q in quoted if q)) +
                       r"\end{quote}")
            continue
        if set(s) == {"-"} and len(s) >= 3:
            flush()
            out.append(r"\medskip\hrule\medskip")
            i += 1
            continue
        if not s:
            flush()
            i += 1
            continue
        buf.append(s)
        i += 1
    flush()
    return out


def tex_table(rows: list[list[str]]) -> list[str]:
    """A markdown table as LaTeX that stays inside the text block.

    Wide tables ran off the page in the first build -- the selection table lost
    its last two columns entirely. \\fitbox shrinks a box only when it is wider
    than the line, so narrow tables keep the body font and wide ones are scaled
    just enough to fit rather than uniformly squashed.
    """
    ncol = max(len(r) for r in rows)
    rows = [(r + [""] * ncol)[:ncol] for r in rows]
    # First column is a label, the rest are numbers.
    spec = "l" + "r" * (ncol - 1)
    body = [r"\fitbox{%", r"\footnotesize\setlength{\tabcolsep}{5pt}",
            rf"\begin{{tabular}}{{{spec}}}", r"\toprule",
            " & ".join(rf"\textbf{{{tex_escape(c)}}}" for c in rows[0]) +
            r" \\ \midrule"]
    for r in rows[1:]:
        body.append(" & ".join(tex_escape(c) for c in r) + r" \\")
    body += [r"\bottomrule", r"\end{tabular}}", r"\medskip", ""]
    return body


def si_pdf(path: Path) -> None:
    """Additional file 1: the narrative reports, typeset."""
    parts = [
        r"\documentclass[10pt,a4paper]{article}",
        # Same engine branch as main.tex, and for the same reason: fontspec is
        # XeTeX/LuaTeX only, so hard-coding it made this file uncompilable
        # under the engine the publisher actually runs. tgpagella is the Type 1
        # build of the same typeface, and lmtt replaces the T1 EC typewriter,
        # which has no Type 1 build and ships as bitmap Type 3 glyphs.
        r"\usepackage{iftex}",
        r"\ifPDFTeX",
        r"  \usepackage[utf8]{inputenc}\usepackage[T1]{fontenc}",
        r"  \usepackage{tgpagella}\usepackage{textcomp}",
        r"  \renewcommand{\ttdefault}{lmtt}\renewcommand{\sfdefault}{lmss}",
        r"\else",
        r"  \usepackage{fontspec}\setmainfont{TeX Gyre Pagella}",
        r"\fi",
        r"\usepackage{amssymb,amsmath}",
        r"\usepackage[margin=2.2cm]{geometry}",
        r"\usepackage{booktabs,array,graphicx,xcolor,hyperref}",
        r"\hypersetup{colorlinks=true,linkcolor=black,urlcolor=[HTML]{264E78}}",
        r"\setlength{\parskip}{5pt}\setlength{\parindent}{0pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\newsavebox{\fitb}",
        r"\newcommand{\fitbox}[1]{\sbox{\fitb}{#1}%",
        r"  \ifdim\wd\fitb>\linewidth",
        r"    \noindent\resizebox{\linewidth}{!}{\usebox{\fitb}}%",
        r"  \else\noindent\usebox{\fitb}\fi}",
        r"\title{\vspace{-1.8cm}\bfseries Additional file 1:\\"
        r"Supplementary notes and summary tables}",
        r"\author{\normalsize MolSanity: A Reliability Audit for Feature "
        r"Attributions on Molecular Graph Neural Networks}",
        r"\date{}",
        r"\begin{document}\maketitle\thispagestyle{empty}",
        r"\noindent Every table in this file is generated from committed "
        r"artifacts by \texttt{paper/make\_additional\_files.py}. Those "
        r"artifacts come from the manuscript's main sweep together with the "
        r"targeted arms run separately after it, not from a single run. "
        r"Additional files 2--4 carry per-cell data in machine-readable "
        r"form; Additional file 2 covers the main sweep alone.",
        r"\tableofcontents\clearpage",
    ]
    sections = [("BENCHMARK_GT.md", "Ground-truth benchmark by dataset and split"),
                ("RATIONALE_USE.md", "Does the model read the ground truth?"),
                ("ABSTENTION.md", "When not to trust an attribution")]
    for i, (report, label) in enumerate(sections, start=1):
        parts.append(rf"\section*{{S{i}\quad {tex_escape(label)}}}")
        parts.append(rf"\addcontentsline{{toc}}{{section}}"
                     rf"{{S{i}\quad {tex_escape(label)}}}")
        parts += md_to_tex((RESULTS / report).read_text())
        # No forced page break between sections: two of the three are under a
        # page, and clearing after each left most of a sheet blank.

    # Reviewer 2 observed that this section duplicated the manuscript's own
    # Supporting Information list. The manuscript already says what each file
    # contains, so what is left here is the one thing it does not carry: the
    # column names, so the CSVs can be read without opening them first.
    n = len(sections) + 1
    parts.append(rf"\section*{{S{n}\quad Columns of the machine-readable files}}")
    parts.append(rf"\addcontentsline{{toc}}{{section}}"
                 rf"{{S{n}\quad Columns of the machine-readable files}}")
    parts.append(
        r"The manuscript's Supporting Information list says what each of "
        r"Additional files 2--4 contains; this section gives only their "
        r"columns.")
    parts.append(r"\begin{itemize}\itemsep3pt")
    for num, ext, title, desc, src in FILES:
        if ext != "csv":
            continue
        cols = []
        for _h, _s, header, _r in md_tables((RESULTS / src).read_text()):
            for c in header:
                if c not in cols:
                    cols.append(c)
        parts.append(rf"\item \texttt{{Additional\_file\_{num}.csv}}: "
                     rf"\texttt{{section}}, "
                     + ", ".join(rf"\texttt{{{tex_escape(c)}}}" for c in cols)
                     + ".")
    parts.append(r"\end{itemize}")
    parts.append(
        r"Each file carries the union of the columns of the tables inside it, "
        r"with \texttt{section} naming the table a row came from; a cell is "
        r"empty where the metric does not exist for that row, rather than "
        r"carrying a dash, so the files parse directly as data.")
    parts.append(r"\end{document}")

    tex = OUT / f"{path.stem}.tex"
    tex.write_text("\n".join(parts) + "\n")
    r = None
    engine = available_engines()[0]
    for _ in range(3):                     # three passes: the ToC needs two
        r = subprocess.run([engine, "-interaction=nonstopmode",
                            "-halt-on-error", tex.name],
                           cwd=OUT, capture_output=True, text=True)
    if not (OUT / f"{path.stem}.pdf").exists():
        sys.stdout.write(r.stdout[-3000:])
        raise SystemExit("Additional file 1 did not compile")
    log = (OUT / f"{path.stem}.log").read_text(errors="ignore")
    bad = re.findall(r"Missing character: There is no (\S+)", log)
    if bad:
        raise SystemExit(
            "Additional file 1 has characters the font cannot set: "
            + ", ".join(sorted(set(bad))) + " -- add them to UNICODE_TEX")
    over = len(re.findall(r"Overfull \\hbox \((\d{3,})", log))
    if over:
        print(f"    note: {over} overfull boxes in the SI (>=100pt)")
    for junk in OUT.glob(f"{path.stem}.*"):
        if junk.suffix not in (".pdf", ".tex"):
            junk.unlink()


def latex_sources(zip_path: Path) -> int:
    """The editable manuscript upload: every source file, flat, zipped.

    Flat on purpose. Publisher compile services extract into a single working
    directory and are not reliable about nested paths, so the staged copies
    have their ``figs/`` and ``generated/`` prefixes stripped from every
    \\input and \\includegraphics. The repository keeps its subdirectories;
    only the archive is flattened, and the rewrite is verified by compiling
    the extracted archive rather than trusted.

    Only figures the manuscript actually includes are shipped: the repository
    builds one (fig_coverage) that no float references, and an unused file in
    a submission archive is a question a reviewer should not have to ask.
    """
    stage = OUT / "_latex"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    # preamble.tex is shared by the manuscript and the Supporting Information,
    # so neither builds without it; si.tex and si_body.tex are the SI itself,
    # which the submission needs as editable source for the same reason the
    # manuscript does. Shipping the manuscript without the preamble produced an
    # archive that could not be compiled at all, which is what the test that
    # caught this is for.
    names = ["main.tex", "preamble.tex", "body.tex", "abstract.tex"]
    names += [n for n in ("si.tex", "si_body.tex") if (HERE / n).exists()]
    src = {name: (HERE / name).read_text() for name in names}
    used_figs, used_inputs = set(), set()
    for text in src.values():
        used_figs |= {Path(m).name for m in re.findall(
            r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", text)}
        used_inputs |= {Path(m).name for m in re.findall(
            r"\\(?:input|include)\{([^}]+)\}", text)}

    def flatten(text: str) -> str:
        text = re.sub(r"(\\(?:input|include)\{)[^}]*/([^}]+\})", r"\1\2", text)
        return re.sub(r"(\\includegraphics(?:\[[^\]]*\])?\{)[^}]*/([^}]+\})",
                      r"\1\2", text)

    for name, text in src.items():
        (stage / name).write_text(flatten(text))
    for f in sorted((HERE / "generated").glob("*.tex")):
        if f.stem in used_inputs or f.name in used_inputs:
            shutil.copy2(f, stage / f.name)
    shipped = 0
    for f in sorted((HERE / "figs").glob("*.pdf")):
        if f.name in used_figs or f.stem in used_figs:
            shutil.copy2(f, stage / f.name)
            shipped += 1
    missing = {Path(x).name for x in used_figs} - {
        p.name for p in stage.iterdir()} - {
        p.stem for p in stage.iterdir()}
    if missing:
        raise SystemExit(f"figures referenced but not built: {sorted(missing)}")

    (stage / "README.txt").write_text(
        "MolSanity -- LaTeX sources for peer review.\n\n"
        "Compile with either engine, twice for cross-references:\n"
        "    pdflatex main.tex && pdflatex main.tex\n"
        "    xelatex  main.tex && xelatex  main.tex\n\n"
        "main.tex selects its font path with iftex: pdfTeX gets tgpagella\n"
        "(Type 1 TeX Gyre Pagella), XeTeX gets fontspec/unicode-math with the\n"
        "OpenType build. Both produce the same document. Both packages ship\n"
        "with TeX Live.\n\n"
        "All files are in one directory, with no subfolders to resolve.\n"
        "tab_*.tex and macros.tex hold every number and table quoted in the\n"
        "manuscript; they are generated from the committed results by\n"
        "paper/figs/make_tables.py and are included here so the sources build\n"
        "standalone. The bibliography is inline (thebibliography), so there is\n"
        "no .bib file and no BibTeX pass.\n")

    # Compile the staged tree exactly as a publisher would: a flat directory,
    # nothing else on the path. pdfLaTeX first and always -- the Journal of
    # Cheminformatics submission system ran pdfLaTeX and rejected an earlier
    # archive with "fontspec requires either XeTeX or LuaTeX". Whether JCIM,
    # the current target, even takes a source archive is not established from
    # its author guidelines, so pdfLaTeX is kept as the engine the archive has
    # to satisfy: it is the one requirement we have actually seen enforced.
    # XeLaTeX is checked too, because main.tex claims to build under both and
    # an untested claim is not one.
    pages = {}
    rendered: dict[str, str] = {}
    engines = available_engines()
    for skipped in [e for e in ENGINES if e not in engines]:
        print(f"  NOT CHECKED: {skipped} is not installed on this machine, so "
              f"the claim that the archive builds under it is untested here")
    for engine in engines:
        for f in list(stage.glob("main.*")) + list(stage.glob("si.*")):
            if f.suffix != ".tex":
                f.unlink()
        # The Supporting Information is compiled first and twice. main.tex
        # reads si.aux through xr-hyper to print S numbers for its pointers
        # into the SI, so a flat archive that builds only main.tex leaves every
        # one of those references undefined. That is what happened the first
        # time the SI was split out, and the archive check caught it.
        if (stage / "si.tex").exists():
            for _ in range(2):
                subprocess.run([engine, "-interaction=nonstopmode", "si.tex"],
                               cwd=stage, capture_output=True, text=True)
        # Three passes, not two: with this many floats and cross-references
        # the second still ends on "Label(s) may have changed", which means a
        # submission system that runs a fixed two passes would typeset stale
        # references.
        for _ in range(3):
            r = subprocess.run([engine, "-interaction=nonstopmode", "main.tex"],
                               cwd=stage, capture_output=True, text=True)
        log = (stage / "main.log").read_text(errors="ignore")
        for pattern, what in ((r"^! ", "errors"),
                              (r"Undefined control sequence", "undefined macros"),
                              (r"LaTeX Warning: Citation .* undefined", "undefined citations"),
                              (r"LaTeX Warning: Reference .* undefined", "undefined references"),
                              (r"File .* not found|Cannot find image", "missing files"),
                              (r"Missing character", "glyphs the font cannot set"),
                              (r"Label\(s\) may have changed", "stale cross-references"),
                              (r"newunicodechar Warning: Redefining",
                               "duplicate Unicode definitions (route them "
                               "through \\umap so inputenc overrides cleanly)")):
            if re.search(pattern, log, re.M):
                sys.stdout.write(r.stdout[-2500:])
                raise SystemExit(
                    f"the flattened source archive has {what} under {engine}")
        # pdfTeX writes "(29 pages, 1834424 bytes)", XeTeX "(29 pages)".
        m = re.search(r"Output written on main\.pdf \((\d+) pages?[,)]", log)
        pages[engine] = int(m.group(1)) if m else 0
        # Keep this engine's PDF text for the content comparison below. The
        # next engine's run deletes main.pdf, so it has to be read now.
        if (stage / "main.pdf").exists():
            try:
                rendered[engine] = subprocess.run(
                    ["pdftotext", str(stage / "main.pdf"), "-"],
                    capture_output=True, text=True, timeout=300).stdout
            except (FileNotFoundError, subprocess.TimeoutExpired):
                pass
    # A page apart is expected; more than that is not. The engines set the
    # document in different builds of the same typeface -- XeTeX in OpenType
    # Pagella through fontspec, pdfTeX in Type 1 tgpagella -- and their metrics
    # differ slightly, so once the text ends near a page boundary the two land
    # on opposite sides of it. That happened when the homogeneity test was
    # added: pdflatex 29 pages, xelatex 30. The two builds were compared by
    # extracting their text and normalising away hyphenation, and they carry
    # the same content; the only differences are how each encodes math glyphs
    # and where one float sits. The battery above is what catches a genuinely
    # broken build, and such a build differs by far more than one page, so the
    # tolerance costs nothing the checks above were providing.
    # With one engine installed there is nothing to disagree; the comparison
    # is skipped rather than passed, and the line above has already said so.
    # What the two engines must agree on is the CONTENT, not the pagination.
    #
    # This check used to compare page counts with a one-page tolerance, on the
    # reasoning that the two builds set the same typeface in different formats
    # (XeTeX in OpenType Pagella through fontspec, pdfTeX in Type 1 tgpagella),
    # so a document whose text ends near a page boundary lands on opposite
    # sides of it. That reasoning is sound and the tolerance was calibrated on
    # a 29-page manuscript. At 44 pages there are more boundaries to straddle,
    # and splitting the Supporting Information out moved a long table, after
    # which the builds differed by two pages with identical content: 199,568
    # against 199,622 characters of extracted text, a similarity of 0.996, the
    # whole difference being how each engine encodes math glyphs.
    #
    # Widening the tolerance would have been the easy repair and the wrong one,
    # because the page count was never the thing worth checking. Comparing the
    # rendered text is strictly stronger: a build that silently dropped a
    # section would pass a page-count test if the pages happened to balance,
    # and cannot pass this one. The page counts are still reported, as
    # information rather than as a gate.
    if len(rendered) > 1:
        import difflib

        def flat(s: str) -> str:
            return re.sub(r"\s+", " ", s.replace("-\n", ""))

        names = sorted(rendered)
        a, b = flat(rendered[names[0]]), flat(rendered[names[1]])
        ratio = difflib.SequenceMatcher(None, a, b).quick_ratio()
        if ratio < 0.99:
            raise SystemExit(
                f"the two engines render different content: similarity "
                f"{ratio:.4f} between {names[0]} and {names[1]} "
                f"({len(a)} vs {len(b)} characters)")
        print(f"  engines agree on content: similarity {ratio:.4f} "
              f"({names[0]} {pages.get(names[0])} pages, "
              f"{names[1]} {pages.get(names[1])} pages)")
    elif len(pages) > 1 and max(pages.values()) - min(pages.values()) > 1:
        # No pdftotext available to compare content; fall back to the old gate.
        raise SystemExit(f"the two engines disagree on length: {pages}")
    for junk in list(stage.glob("main.*")):
        if junk.suffix != ".tex":
            junk.unlink()

    if zip_path.exists():
        zip_path.unlink()          # zip appends; a stale archive would merge
    shutil.make_archive(str(zip_path.with_suffix("")), "zip", stage)
    shutil.rmtree(stage)
    # Report what each engine actually produced. Returning one number and
    # printing it as though both agreed would state something false in the
    # one line a reader checks before uploading.
    return pages


def main() -> int:
    if not RESULTS.exists():
        raise SystemExit("results/ not found")
    OUT.mkdir(exist_ok=True)
    for f in OUT.glob("Additional_file_*"):
        f.unlink()
    for n, ext, _title, _desc, src in FILES:
        target = OUT / f"Additional_file_{n}.{ext}"
        if ext == "csv":
            rows = write_csv(target, src)
            print(f"  {target.name}: {rows} rows from {src}")
        else:
            si_pdf(target)
            print(f"  {target.name}: {target.stat().st_size // 1024} KB")
    # The Supporting Information document itself. Every \siref{} pointer in
    # the manuscript resolves into this file, roughly forty of them, and it
    # was not in the submission folder at all: the folder carried the four
    # supplementary data files and the source zip, so a submission built from
    # it would have shipped a manuscript whose cross-references point at a
    # document the publisher never received.
    si_src = HERE / "si.pdf"
    if si_src.exists():
        si_dst = OUT / "Supporting_Information.pdf"
        si_dst.write_bytes(si_src.read_bytes())
        print(f"  {si_dst.name}: {si_dst.stat().st_size // 1024} KB "
              f"(the document the manuscript's S-references resolve into)")
    else:
        raise SystemExit(
            "paper/si.pdf is absent, so the submission bundle would ship "
            "without the Supporting Information that the manuscript's "
            "S-references resolve into. Run `make -C paper pdf` first.")

    pages = latex_sources(OUT / "molsanity_latex_sources.zip")
    where = ", ".join(f"{n} pages under {e}" for e, n in sorted(pages.items()))
    print(f"  molsanity_latex_sources.zip: manuscript upload, compiles flat "
          f"to {where}")
    over = [f.name for f in OUT.iterdir()
            if f.is_file() and f.stat().st_size > 20 * 1024 * 1024]
    if over:
        raise SystemExit(f"over the 20 MB per-file limit: {over}")

    # paper/submission/ is gitignored, so the files a reviewer or an author
    # actually holds are not versioned and a stale copy cannot be told from a
    # current one by looking at it. The digests go into the repository, where
    # they are versioned, so any exported file can be checked against the
    # revision it claims to come from. Written last, over whatever is in the
    # directory now.
    digests = []
    for f in sorted(OUT.iterdir()):
        if not f.is_file() or f.name == "SHA256SUMS.txt":
            continue
        digests.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}")
    (OUT / "SHA256SUMS.txt").write_text("\n".join(digests) + "\n",
                                        encoding="utf-8")
    manifest = HERE.parent / "results" / "submission_checksums.txt"
    manifest.write_text(
        "# sha256 of each file in paper/submission/, which is gitignored.\n"
        "# Regenerate with paper/make_additional_files.py and compare to tell\n"
        "# a current export from a stale one.\n"
        + "\n".join(digests) + "\n", encoding="utf-8")
    print(f"  SHA256SUMS.txt: {len(digests)} files digested "
          f"(also results/submission_checksums.txt)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
