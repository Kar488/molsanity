"""The one-sided selection test (R2), and the shortcut it must not take.

R2 asked for the paired selection tests to be one-sided. The manuscript used to
answer by keeping them two-sided and telling the reader to halve every $p$,
asserting that no conclusion turned on the difference. Both halves of that
answer are now computed instead of asserted, and these tests pin the two things
that made the old answer wrong.

The first is a statistical fact: halving a two-sided $p$ yields the one-sided
value only when the observed effect runs in the hypothesised direction. When it
runs the other way the one-sided $p$ is $1 - p/2$ and rises toward 1, so the
instruction to halve inverts the verdict. ``paired_wilcoxon`` therefore asks
scipy for the one-sided value directly and must never derive it by halving.

The second is a fact about these data: one selection does cross 0.05 between the
two sidednesses, both raw and after the Benjamini--Hochberg correction, so the
old claim that nothing turned on the choice was false. The manuscript now
reports that crossing. These tests make a regression in either direction fail.
"""
from __future__ import annotations

import math
import re
import subprocess
from pathlib import Path

import numpy as np
import pytest

from molsanity.audit.stats import paired_wilcoxon

ROOT = Path(__file__).resolve().parents[1]
MACROS = ROOT / "paper" / "generated" / "macros.tex"
BODY = ROOT / "paper" / "body.tex"
PDF = ROOT / "paper" / "main.pdf"


# --- the statistic itself --------------------------------------------------


def test_the_one_sided_value_is_returned_at_all():
    """A directional claim needs a directional p, so it has to be in the dict."""
    res = paired_wilcoxon([2.0, 3, 4, 5, 6, 7], [1.0, 1, 1, 1, 1, 1])
    assert "pvalue_greater" in res, "paired_wilcoxon no longer reports a one-sided p"
    assert res["pvalue_greater"] == res["pvalue_greater"], "one-sided p came back NaN"


def test_halving_is_right_when_the_effect_runs_the_hypothesised_way():
    """a strictly above b: the one-sided p is exactly half the two-sided one."""
    res = paired_wilcoxon([2.0, 3, 4, 5, 6, 7], [1.0, 1, 1, 1, 1, 1])
    assert math.isclose(res["pvalue_greater"], res["pvalue"] / 2, rel_tol=1e-9)


def test_halving_is_wrong_when_the_effect_runs_the_other_way():
    """This is the case the old 'halve every p' instruction got wrong.

    With b above a, the one-sided p for 'a exceeds b' must rise toward 1, not
    fall to p/2. If this ever starts matching p/2, something is deriving the
    one-sided value arithmetically instead of testing for it.
    """
    res = paired_wilcoxon([1.0, 1, 1, 1, 1, 1], [2.0, 3, 4, 5, 6, 7])
    # The exact signed-rank distribution is discrete, so the one-sided value is
    # not literally 1 - p/2; on this fixture every difference is negative and
    # scipy returns 1.0 exactly. What must hold is the qualitative fact the old
    # instruction violated: the one-sided p goes UP, not down to p/2.
    assert res["pvalue_greater"] >= 1 - res["pvalue"] / 2 - 1e-9, (
        "one-sided p fell below the normal-approximation value against the "
        f"observed direction, got {res['pvalue_greater']}"
    )
    assert res["pvalue_greater"] > 0.9, (
        "one-sided p should approach 1 against the observed direction, got "
        f"{res['pvalue_greater']}"
    )
    assert not math.isclose(res["pvalue_greater"], res["pvalue"] / 2, rel_tol=1e-3), (
        "the one-sided p equals half the two-sided one against the observed "
        "direction -- it is being halved, not computed"
    )


def test_the_one_sided_value_is_not_computed_by_halving():
    """Belt and braces on the source: no `/ 2` shortcut in either implementation.

    Searched over code only. Both docstrings explain the trap in prose -- "the
    one-sided p is 1 - p/2" -- and that sentence is the point of the function,
    not a violation of it.
    """
    import ast

    for mod in (ROOT / "molsanity" / "audit" / "stats.py",
                ROOT / "paper" / "figs" / "msdata.py"):
        src = mod.read_text()
        fn = next(n for n in ast.walk(ast.parse(src))
                  if isinstance(n, ast.FunctionDef) and n.name == "paired_wilcoxon")
        # Drop the docstring, then unparse so comments are gone too.
        stmts = fn.body[1:] if (fn.body and isinstance(fn.body[0], ast.Expr)
                                and isinstance(fn.body[0].value, ast.Constant)
                                and isinstance(fn.body[0].value.value, str)) else fn.body
        code = "\n".join(ast.unparse(s) for s in stmts)
        assert "alternative='greater'" in code.replace('"', "'"), (
            f"{mod.name} does not ask scipy for the one-sided test"
        )
        assert not re.search(r"pvalue\s*/\s*2|\bp\s*/\s*2\b", code), (
            f"{mod.name} appears to halve a two-sided p to get the one-sided one"
        )


def test_a_degenerate_pairing_reports_nan_rather_than_a_number():
    """All-tied differences are not a one-sided result of any sidedness."""
    res = paired_wilcoxon([1.0, 1, 1, 1, 1, 1], [1.0, 1, 1, 1, 1, 1])
    assert math.isnan(res["pvalue_greater"])


def test_ties_do_not_decide_the_direction():
    """A tie-heavy sample still has a direction, and the median does not show it.

    Three of the real selection tests have a paired median of exactly zero with
    a significant two-sided p: almost every molecule ties and the handful that
    do not lean one way. Inferring the direction from the median would call
    these reversed. The signed-rank test does not.
    """
    a = [1.0] * 12 + [2.0, 2.0, 2.0]
    b = [1.0] * 12 + [1.0, 1.0, 1.0]
    res = paired_wilcoxon(a, b)
    assert res["median_diff"] == 0.0, "fixture no longer has a zero median"
    assert math.isclose(res["pvalue_greater"], res["pvalue"] / 2, rel_tol=1e-9), (
        "a zero median with a positive signed-rank sum must still be the "
        "hypothesised direction"
    )


# --- how it reaches the manuscript -----------------------------------------


def _macros() -> dict[str, str]:
    if not MACROS.exists():
        pytest.skip("macros.tex not generated")
    out = {}
    for m in re.finditer(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*?)\}\s*$",
                         MACROS.read_text(), re.M):
        out[m.group(1)] = m.group(2)
    return out


def _flag(name: str) -> bool | None:
    if not MACROS.exists():
        pytest.skip("macros.tex not generated")
    src = MACROS.read_text()
    if f"\\{name}true" in src:
        return True
    if f"\\{name}false" in src:
        return False
    return None


def test_the_selection_test_carries_both_sidednesses():
    """Every selection the table prints must have both p-values available."""
    import sys
    sys.path.insert(0, str(ROOT / "paper" / "figs"))
    import msdata as D  # noqa: E402

    sel = None
    for ds, bb in (("MUTAG", "GINE"), ("MolMotif", "GINE")):
        sel = D.selection_test(ds, bb, "random")
        if sel is not None and not sel.get("excluded"):
            break
    if sel is None or sel.get("excluded"):
        pytest.skip("no landed selection cell to read")
    for x in sel["selections"]:
        assert "paired_gt_pvalue_onesided" in x, (
            "selection_test no longer carries the one-sided p"
        )
        if x["paired_gt_pvalue"] is not None:
            assert x["paired_gt_pvalue_onesided"] is not None, (
                "a selection has a two-sided p but no one-sided one"
            )


def test_the_sidedness_macros_are_generated():
    mac = _macros()
    for name in ("nSidedTests", "nSidedHalves", "nSidedRawMoves",
                 "nSidedFdrMoves", "nSidedFdrSigTwo", "nSidedFdrSigOne"):
        assert name in mac, f"{name} is not generated"
    assert _flag("SidedChangesSomething") is not None
    assert _flag("SidedAllHalve") is not None


def test_the_counts_are_internally_consistent():
    """The halving count cannot exceed the test count, and the flag must agree."""
    mac = _macros()
    n = int(mac["nSidedTests"])
    halves = int(mac["nSidedHalves"])
    assert 0 <= halves <= n
    assert _flag("SidedAllHalve") == (halves == n), (
        "the SidedAllHalve flag disagrees with the counts it summarises"
    )
    moves = int(mac["nSidedFdrMoves"])
    assert _flag("SidedChangesSomething") == (moves > 0), (
        "the SidedChangesSomething flag disagrees with nSidedFdrMoves"
    )
    assert abs(int(mac["nSidedFdrSigOne"]) - int(mac["nSidedFdrSigTwo"])) <= moves, (
        "more significant verdicts differ between the two families than "
        "nSidedFdrMoves counts"
    )


def test_the_prose_does_not_tell_the_reader_to_halve_anything():
    """The instruction that was wrong must not come back."""
    src = BODY.read_text()
    para = src[src.index("\\paragraph{One- or two-sided}"):]
    para = para[:para.index("\\subsection{Implementation}")]
    assert "can halve every" not in para, (
        "the paragraph again instructs the reader to halve the p-values"
    )
    assert "no conclusion in this paper turns on the difference" not in para.lower(), (
        "the paragraph again asserts that nothing turns on the sidedness; "
        "that claim is now computed and, on these data, false"
    )
    assert "roughly halve" not in para, "an uncomputed 'roughly halve' is back"


def test_the_prose_states_that_halving_can_be_wrong():
    """The mechanism has to be stated, not just the count."""
    src = BODY.read_text()
    para = src[src.index("\\paragraph{One- or two-sided}"):]
    para = para[:para.index("\\subsection{Implementation}")]
    assert "runs in the hypothesised direction" in para
    assert "rises toward 1" in para, (
        "the paragraph does not say what happens when the effect runs the "
        "other way, which is the whole reason halving is unsafe"
    )
    assert "property of these data" in para, (
        "the paragraph does not distinguish 'halving happened to be right "
        "here' from 'halving is right'"
    )


def test_the_prose_quotes_macros_not_typed_numbers():
    src = BODY.read_text()
    para = src[src.index("\\paragraph{One- or two-sided}"):]
    para = para[:para.index("\\subsection{Implementation}")]
    for name in ("\\nSidedTests", "\\nSidedHalves", "\\nSidedFdrSigTwo",
                 "\\nSidedFdrSigOne"):
        assert name in para, f"{name} is not quoted in the paragraph"
    # 0.05 is the threshold, not a result; any other decimal must be a macro.
    decimals = [d for d in re.findall(r"(?<![\\A-Za-z0-9])\d+\.\d+", para)
                if d != "0.05"]
    assert not decimals, f"hand-typed statistics in the paragraph: {decimals}"


def test_both_branches_of_the_sidedness_claim_exist():
    """The paragraph must read correctly whichever way the flag goes."""
    src = BODY.read_text()
    para = src[src.index("\\paragraph{One- or two-sided}"):]
    para = para[:para.index("\\subsection{Implementation}")]
    assert "\\ifSidedChangesSomething" in para
    assert "\\else" in para, "the no-difference branch is missing"
    assert para.count("\\fi") >= 1


@pytest.mark.skipif(not PDF.exists(), reason="main.pdf not built")
def test_the_rendered_paper_carries_the_branch_its_flag_selects():
    try:
        txt = subprocess.run(["pdftotext", str(PDF), "-"], capture_output=True,
                             text=True, timeout=180, check=True).stdout
    except (FileNotFoundError, subprocess.SubprocessError):
        pytest.skip("pdftotext unavailable")
    txt = " ".join(txt.split())
    moves = _flag("SidedChangesSomething")
    if moves:
        assert "The choice is not inconsequential" in txt, (
            "the flag says a verdict moves but the PDF does not say so"
        )
        assert "no conclusion here turns on the choice" not in txt, (
            "the PDF carries the no-difference branch while the flag is true"
        )
    else:
        assert "no conclusion here turns on the choice" in txt
        assert "The choice is not inconsequential" not in txt


@pytest.mark.skipif(not PDF.exists(), reason="main.pdf not built")
def test_the_selection_table_prints_the_one_sided_column():
    gen = ROOT / "paper" / "generated" / "tab_selection.tex"
    if not gen.exists():
        pytest.skip("tab_selection.tex not generated")
    src = gen.read_text()
    assert "q_{1}" in src, "the one-sided column header is missing"
    # The column spec must have grown by one, or a row will overflow it.
    spec = re.search(r"\\begin\{tabular\}\{([a-z]+)\}", src)
    assert spec, "no tabular spec found"
    header = [h for h in src.splitlines() if "\\textbf{cell}" in h]
    assert header, "no header row found"
    assert len(spec.group(1)) == header[0].count("&") + 1, (
        "the column spec and the header row disagree on the column count"
    )


# --- the family the correction is actually applied over --------------------


def test_the_fdr_family_is_the_tested_rows_not_every_row():
    """A selection with no p-value is not a test, and must not enlarge the family.

    `benjamini_hochberg` already excluded such rows -- its docstring says a test
    that could not be computed is not a test that was performed -- but the
    caption and two body passages described the family as every selection in
    the table. The q-values were right and their description was wrong, which
    inflates nothing in the arithmetic and misstates the correction to a reader
    checking it.
    """
    mac = _macros()
    assert "nSelFamily" in mac, "the real FDR family size is not generated"
    family = int(mac["nSelFamily"])
    total = int(mac["nSelectionTests"])
    assert 0 < family <= total, (
        f"the FDR family ({family}) must be a subset of the selections ({total})"
    )
    # Every selection with a p-value is a mismatch, so the two must agree.
    assert family == int(mac["nSelMismatch"]), (
        f"the FDR family is {family} but {mac['nSelMismatch']} selections are "
        "mismatches; a p-value is computed exactly on the mismatches, so a "
        "divergence means one of the two counts is wrong"
    )


def test_no_passage_claims_the_family_is_every_selection():
    """The wrong formulation must not come back in either place it lived."""
    src = BODY.read_text()
    for bad in (r"false discovery rate over all $\nSelectionTests{}$",
                r"over the family of $\nSelectionTests{}$ tests"):
        assert bad not in src, (
            f"a passage again describes the FDR family as {bad!r}; the family "
            "is \\nSelFamily{}, the selections that were actually tested"
        )


@pytest.mark.skipif(not PDF.exists(), reason="main.pdf not built")
def test_the_caption_says_why_the_family_is_smaller_than_the_table():
    gen = ROOT / "paper" / "generated" / "tab_selection.tex"
    if not gen.exists():
        pytest.skip("tab_selection.tex not generated")
    cap = gen.read_text()
    assert "FAMILYSIZE" not in cap, (
        "the caption's family-size placeholder was never substituted"
    )
    assert "that were tested at all" in cap, (
        "the caption no longer distinguishes the tested rows from all rows"
    )
    assert "nothing to compare" in cap, (
        "the caption no longer says why some rows carry no p-value"
    )
