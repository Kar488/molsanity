"""Every number the prose quotes must be defined, and defined once.

The manuscript quotes its numbers through generated ``\\newcommand`` macros so
that nothing is hand-typed. The failure mode of that design is quiet: an
undefined control sequence does not produce a wrong number, it produces a LaTeX
error or --- worse, with the wrong preamble --- nothing at all, and the
sentence reads as though the figure were never there. A macro name carrying a
digit fails the same way, because a LaTeX control sequence is letters only, so
``\\crossAucGINES0`` defines ``\\crossAucGINES`` followed by a literal 0.

These checks run without a TeX installation, which is the point: the container
that runs the tests has none, so a build-log check would simply be skipped.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

PAPER = Path(__file__).resolve().parents[1] / "paper"
GENERATED = PAPER / "generated" / "macros.tex"
PROSE = ("body.tex", "abstract.tex")

#: Defined by LaTeX, the document class, or packages rather than by us.
BUILTIN = {
    "Delta", "Pr", "geq", "leq", "bibitem", "big", "Big", "bigg", "clearpage",
    "newpage", "dagger", "delta", "eqref", "itemsep", "mathbf", "parskip",
    "setlength", "newlength", "sim", "text", "textsf", "tfrac", "pi", "sigma",
    "mu", "lambda", "beta", "gamma", "epsilon", "varepsilon", "phi", "psi",
    "omega", "Omega", "addlinespace", "adjustbox", "captionsetup", "resizebox",
    "ding", "itshape", "rotmaxh", "rotmaxw", "dimexpr", "paperheight",
    "paperwidth", "v", "o", "l", "i", "j", "t", "u", "c", "d", "b", "H", "r",
    "L", "O", "AA", "aa", "ss", "oe", "ae", "copyrightnotice",
    "textbf", "emph", "section", "subsection", "paragraph", "label", "ref",
    "nameref", "cite", "citep", "citet", "input", "includegraphics", "caption",
    "centering", "textwidth", "begin", "end", "item", "footnote", "texttt",
    "textit", "times", "rho", "tau", "theta", "alpha", "approx", "sum", "max",
    "min", "arg", "mathbb", "mathcal", "mathrm", "quad", "qquad", "setminus",
    "odot", "in", "subseteq", "dots", "ldots", "cdots", "le", "ge", "neq",
    "to", "leftarrow", "rightarrow", "star", "hat", "bar", "overline", "tilde",
    "boldsymbol", "checkmark", "textcolor", "scriptsize", "footnotesize",
    "small", "large", "Large", "raggedright", "toprule", "midrule",
    "bottomrule", "multicolumn", "renewcommand", "arraystretch", "newcommand",
    "textsuperscript", "ifHasCompute", "fi", "else", "relax", "noindent",
    "hfill", "vspace", "hspace", "par", "linewidth", "columnwidth", "textsc",
    "url", "href", "and", "author", "title", "date", "maketitle", "ensuremath",
    "mathsf", "operatorname", "left", "right", "frac", "sqrt", "log", "exp",
    "colon", "mid", "cup", "cap", "emptyset", "forall", "exists", "lnot",
    "land", "lor", "implies", "iff", "mapsto", "circ", "cdot", "pm", "mp",
    "ast", "dag", "ddag", "S", "P", "copyright", "pounds", "degree",
}

MACRO_USE = re.compile(r"\\([A-Za-z]+)")
MACRO_DEF = re.compile(r"\\(?:newcommand|providecommand|renewcommand)\s*\{\\([A-Za-z]+)\}")
#: \newif\ifHasX declares \ifHasX, \HasXtrue and \HasXfalse.
NEWIF_DEF = re.compile(r"\\newif\s*\\(if[A-Za-z]+)")
NEWLEN_DEF = re.compile(r"\\newlength\s*\{\\([A-Za-z]+)\}")
#: Names the generator knows how to emit. A macro here but absent from
#: macros.tex was skipped by a run-dependent branch, which the prose guards
#: with an \ifHas... flag; that is legitimate, unlike a typo or a name LaTeX
#: cannot represent.
GEN_ADD = re.compile(r"""add(?:_flag)?\(\s*["']([A-Za-z]+)["']""")
#: The same, for an f-string whose name is assembled from a variable, e.g.
#: ``add(f"crossCupFive{bb}CritRho", ...)``. These were invisible to the
#: literal pattern above, so a conditional macro built this way read as a typo
#: the moment the run stopped emitting it -- which is exactly when the check
#: is supposed to stay quiet. The braces become a wildcard.
GEN_ADD_F = re.compile(
    r"""add(?:_flag)?\(\s*f["']((?:[A-Za-z]|\{[^"'{}]*\})+)["']""")


def _defined() -> set[str]:
    out: set[str] = set()
    for f in (GENERATED, PAPER / "main.tex"):
        if not f.exists():
            continue
        txt = f.read_text()
        out |= set(MACRO_DEF.findall(txt))
        out |= set(NEWLEN_DEF.findall(txt))
        for flag in NEWIF_DEF.findall(txt):
            out.add(flag)
            out.add(flag[2:] + "true")
            out.add(flag[2:] + "false")
    return out


def _generator_patterns() -> list[re.Pattern]:
    """Regexes for macro names the generator assembles from f-strings."""
    gen = PAPER / "figs" / "make_tables.py"
    if not gen.exists():
        return []
    out = []
    for tmpl in set(GEN_ADD_F.findall(gen.read_text())):
        body = re.sub(r"\{[^{}]*\}", "[A-Za-z]+", re.sub(
            r"([A-Za-z]+)", lambda m: re.escape(m.group(1)), tmpl))
        for stem in (body, "if" + body):
            out.append(re.compile(r"\A" + stem + r"\Z"))
    return out


def _generator_knows() -> set[str]:
    gen = PAPER / "figs" / "make_tables.py"
    if not gen.exists():
        return set()
    names = set(GEN_ADD.findall(gen.read_text()))
    return names | {"if" + n for n in names} | {n[2:] for n in names
                                                if n.startswith("if")}


def _prose() -> str:
    return "\n".join((PAPER / f).read_text() for f in PROSE
                     if (PAPER / f).exists())


@pytest.mark.skipif(not GENERATED.exists(),
                    reason="run paper/figs/make_tables.py first")
def test_every_macro_the_prose_uses_is_known():
    """Defined, or at least a name the generator can emit.

    A macro the generator never emits is a typo or a stale reference: the
    number it was meant to carry can never appear, in this run or any other.
    One the generator emits only under a condition this run did not meet is
    fine, because the prose guards those with an \\ifHas flag and TeX does not
    expand a skipped branch.
    """
    known = _defined() | BUILTIN | _generator_knows()
    pats = _generator_patterns()
    unknown = sorted(m for m in set(MACRO_USE.findall(_prose()))
                     if m not in known and not any(p.match(m) for p in pats))
    assert not unknown, (
        "the prose uses macros no part of the build defines or emits: "
        + ", ".join("\\" + m for m in unknown))


@pytest.mark.skipif(not GENERATED.exists(),
                    reason="run paper/figs/make_tables.py first")
def test_unguarded_prose_macros_are_actually_defined():
    """A number quoted outside any conditional must exist in this run.

    Macros inside an \\ifHas... branch may be absent; everything else may not,
    and a missing one leaves a sentence asserting something with no figure in
    it.
    """
    defined = _defined() | BUILTIN
    guarded = 0
    unguarded_missing = []
    # A conditional spans lines, so depth is tracked rather than tested per
    # line -- the first version of this check scanned line by line and flagged
    # four macros that sit inside an \ifHasAbstainOp block.
    depth = 0
    for raw in _prose().splitlines():
        opens = len(re.findall(r"\\if[A-Za-z]+", raw))
        closes = len(re.findall(r"\\fi\b", raw))
        inside = depth > 0 or opens > 0
        depth = max(0, depth + opens - closes)
        if inside:
            guarded += 1
            continue
        for name in MACRO_USE.findall(raw):
            if name not in defined:
                unguarded_missing.append((name, raw.strip()[:70]))
    assert guarded, "no conditional branches found; the scan is not working"
    assert not unguarded_missing, (
        "quoted outside a conditional but undefined: "
        + "; ".join(f"\\{n} in {ln!r}" for n, ln in unguarded_missing[:8]))


@pytest.mark.skipif(not GENERATED.exists(),
                    reason="run paper/figs/make_tables.py first")
def test_no_generated_macro_name_contains_a_digit():
    """A LaTeX control sequence is letters only.

    ``\\newcommand{\\crossAucGINES0}`` does not define what it looks like it
    defines; the number then goes missing from the PDF without any error in
    the prose that quotes it.
    """
    bad = re.findall(r"\\newcommand\s*\{\\([A-Za-z]*[0-9][A-Za-z0-9]*)\}",
                     GENERATED.read_text())
    assert not bad, f"macro names with digits: {sorted(set(bad))}"


@pytest.mark.skipif(not GENERATED.exists(),
                    reason="run paper/figs/make_tables.py first")
def test_no_macro_is_defined_twice():
    """A second definition silently wins, so two sections can disagree."""
    names = MACRO_DEF.findall(GENERATED.read_text())
    dupes = sorted({x for x in names if names.count(x) > 1})
    assert not dupes, f"defined more than once: {dupes}"


@pytest.mark.skipif(not GENERATED.exists(),
                    reason="run paper/figs/make_tables.py first")
def test_generated_tables_only_use_defined_macros():
    """The tables quote numbers too, and their captions quote macros."""
    defined = _defined()
    missing: dict[str, list[str]] = {}
    for f in sorted((PAPER / "generated").glob("tab_*.tex")):
        used = set(MACRO_USE.findall(f.read_text()))
        gone = sorted(used - defined - BUILTIN - _generator_knows())
        if gone:
            missing[f.name] = gone
    assert not missing, f"undefined in generated tables: {missing}"
