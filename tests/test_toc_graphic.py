"""The ACS Table of Contents graphic: required, and required to be correct.

ACS's "Guidelines for Table of Contents/Abstract Graphics" (updated
2024-02-28) says "A graphic must be included with each manuscript", caps the
display area at 3.25 x 1.75 in, requires a sans serif face at 8 pt (6 pt floor)
and TIF at 300 dpi or EPS in RGB, and says to avoid a graphic that already
appears in the text.

An earlier reading of the author-guidelines page concluded the graphic was
required only for Viewpoints, Reviews and Perspectives and recorded it as "not
established" for Articles. That was wrong -- the requirement is in the separate
specification document, not on that page -- and the paper had no TOC graphic as
a result. These tests keep the graphic present, the right size, and in step
with the manuscript's own numbers, which is the part most likely to rot: the
three counts it displays are read from the generated macros, so a rebuilt
``macros.tex`` must not leave the graphic quoting last month's figures.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIGS = ROOT / "paper" / "figs"
GEN = FIGS / "make_toc_graphic.py"
MACROS = ROOT / "paper" / "generated" / "macros.tex"
MAIN = ROOT / "paper" / "main.tex"

MAX_W_IN, MAX_H_IN = 3.25, 1.75
BP_PER_IN = 72.0
#: The macros the graphic displays, in the order it displays them.
# Retargeted twice on 2026-12-23. The graphic was three "X of Y" ratios on a
# text card, then the validity grid, and is now two molecule panels: one
# structure highlighted by the benchmark's key and by what the model actually
# reads. Each redraw changed the names quoted. The rot being guarded has not
# changed: a graphic showing numbers the manuscript has moved past. This is
# the macro the footer states; the per-molecule figures are checked against
# the JSON the panels were rendered from.
QUOTED = ["pctGateValid", "nGateDatasets"]


def _require(path: Path) -> Path:
    if not path.exists():
        pytest.skip(f"{path.name} has not been generated; "
                    "run paper/figs/make_toc_graphic.py")
    return path


def test_the_generator_exists():
    assert GEN.exists(), (
        "paper/figs/make_toc_graphic.py is gone. ACS requires a TOC graphic "
        "with every manuscript; without the generator there is nothing to "
        "rebuild it from when the numbers move.")


def test_the_graphic_is_submitted_in_the_formats_acs_accepts():
    """"TIF at 300 dpi for color ... EPS in RGB document color mode"."""
    for ext in ("eps", "tif"):
        assert (FIGS / f"fig_toc_graphic.{ext}").exists(), (
            f"fig_toc_graphic.{ext} is missing; ACS accepts only TIF and EPS "
            "for the TOC graphic, so a PDF alone cannot be submitted.")


def test_the_tif_is_rgb_at_300_dpi_and_the_right_size():
    tif = _require(FIGS / "fig_toc_graphic.tif")
    PIL = pytest.importorskip("PIL.Image")
    with PIL.open(tif) as im:
        assert im.mode == "RGB", (
            f"the TIF is {im.mode}; ACS asks for RGB, and an alpha channel in "
            "a print deliverable is at best ignored.")
        dpi = im.info.get("dpi")
        assert dpi and round(dpi[0]) == 300 and round(dpi[1]) == 300, (
            f"the TIF reports {dpi} dpi; ACS asks for 300 dpi for colour.")
        w_in, h_in = im.size[0] / dpi[0], im.size[1] / dpi[1]
    assert w_in <= MAX_W_IN + 1e-6 and h_in <= MAX_H_IN + 1e-6, (
        f"the graphic is {w_in:.3f} x {h_in:.3f} in, over the "
        f"{MAX_W_IN} x {MAX_H_IN} in ACS caps at.")


def test_the_pdf_canvas_is_the_declared_size():
    """Not cropped to the ink: ACS wants it at the actual display size."""
    pdf = _require(FIGS / "fig_toc_graphic.pdf")
    out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True)
    if out.returncode != 0:
        pytest.skip("pdfinfo is unavailable")
    m = re.search(r"Page size:\s+([0-9.]+) x ([0-9.]+)", out.stdout)
    assert m, "pdfinfo reported no page size"
    w, h = float(m.group(1)), float(m.group(2))
    assert abs(w - MAX_W_IN * BP_PER_IN) < 1.0, (
        f"the PDF canvas is {w:.1f} pt wide, not {MAX_W_IN * BP_PER_IN:.0f}. "
        "The house style sets savefig.bbox='tight', which crops to the ink; "
        "this graphic must override it.")
    assert abs(h - MAX_H_IN * BP_PER_IN) < 1.0, (
        f"the PDF canvas is {h:.1f} pt tall, not {MAX_H_IN * BP_PER_IN:.0f}.")


def test_the_numbers_shown_are_the_manuscript_s_numbers():
    """The rot this is really guarding: a graphic quoting stale counts."""
    _require(MACROS)
    macros = MACROS.read_text()
    values = {}
    for name in QUOTED:
        m = re.search(r"\\newcommand\{\\" + name + r"\}\{([\d.]+)\}", macros)
        assert m, (
            f"\\{name} is not a numeric macro in macros.tex, but "
            "make_toc_graphic.py quotes it; re-run make_tables.py or update "
            "the graphic.")
        values[name] = m.group(1)

    pytest.importorskip("matplotlib")
    sys_path_added = str(FIGS)
    import sys
    if sys_path_added not in sys.path:
        sys.path.insert(0, sys_path_added)
    import make_toc_graphic as T  # noqa: E402

    fig = T.build()
    try:
        shown = {t.get_text() for ax in fig.axes for t in ax.texts}
    finally:
        import matplotlib.pyplot as plt
        plt.close(fig)

    # The manuscript-wide figures the subtitle states. One molecule is an
    # anecdote; these are what license the headline's "not always", so if
    # they stop appearing the graphic is claiming more than it shows.
    for name in QUOTED:
        v = values[name]
        assert any(v in s for s in shown), (
            f"the graphic does not state {v!r} from \\{name}; re-run "
            "paper/figs/make_toc_graphic.py after rebuilding the macros.")

    # The per-molecule figures, against the JSON the panels were rendered
    # from. These are the claim the picture makes, so a drift here would mean
    # the drawing and its caption describe different molecules.
    import json
    mol = json.loads((MACROS.parent / "toc_molecule.json").read_text())
    for field in ("confidence_pct", "left_without_key_pct",
                  "left_without_rest_pct"):
        v = f"{mol[field]:.0f}%"
        assert any(v in s for s in shown), (
            f"the graphic does not state {v!r} for {field}; re-run "
            "paper/figs/make_toc_molecule.py then make_toc_graphic.py.")

    # The picture's whole point is that the two groups disagree, and in one
    # direction: deleting the labelled group must cost the model LESS than
    # deleting the remainder. If a future checkpoint or selection rule
    # reversed that, the caption would still read as prose while the graphic
    # argued the opposite.
    assert mol["rest_group_drop"] > mol["key_group_drop"], (
        "the chosen molecule no longer shows the remainder mattering more "
        f"than the labelled group ({mol['rest_group_drop']} vs "
        f"{mol['key_group_drop']}); the graphic's claim has inverted")
    assert mol["key_atoms"] and mol["model_atoms"], (
        "one of the two highlight sets is empty; a panel would render as a "
        "plain structure and the comparison would be invisible")

    # The two highlight sets must be disjoint, or the panels are drawing the
    # same atoms twice and the contrast is a fiction.
    assert not (set(mol["key_atoms"]) & set(mol["model_atoms"])), (
        "the highlight sets overlap; the two panels would mark the same "
        "atoms and the comparison would be meaningless")


def test_it_does_not_reuse_a_figure_from_the_text():
    """"Avoid choosing a graphic that already appears within the text".

    Checks the generator's *code*, not its prose. A plain substring search over
    the file fails on the module docstring, which names ``fig_lead.pdf``
    precisely to record that it is the figure this graphic must not be -- so
    the first version of this test failed on the sentence explaining why it
    passes. Comments and docstrings are stripped with ``ast`` first.
    """
    import ast

    tree = ast.parse(GEN.read_text())
    # Identify docstrings by NODE, not by value: ast.get_docstring() returns
    # the cleaned (dedented) text, which does not compare equal to the raw
    # Constant in the tree, so matching on the string silently kept every
    # docstring in -- which is how the first fix for this test failed too.
    doc_nodes = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef,
                          ast.AsyncFunctionDef)):
            first = n.body[0] if n.body else None
            if (isinstance(first, ast.Expr)
                    and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                doc_nodes.add(id(first.value))
    literals = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) not in doc_nodes:
                literals.append(node.value)
        elif isinstance(node, ast.Name):
            literals.append(node.id)
        elif isinstance(node, ast.Attribute):
            literals.append(node.attr)
    code = "\n".join(literals)

    body = ROOT / "paper" / "body.tex"
    if not body.exists():
        pytest.skip("no body.tex to read the manuscript's figures from")
    included = {Path(m.group(1)).stem for m in re.finditer(
        r"\\includegraphics\[[^\]]*\]\{([^}]*\.pdf)\}", body.read_text())}
    assert included, "body.tex includes no figures; nothing to compare against"
    for stem in included:
        assert stem not in code, (
            f"make_toc_graphic.py loads {stem}, which is a figure in the "
            "text; ACS asks that the TOC graphic not already appear there.")


def test_the_manuscript_carries_the_required_label():
    if not MAIN.exists():
        pytest.skip("no main.tex")
    src = MAIN.read_text()
    # The graphic is the authors' own artwork, not the generated figure:
    # ACS prohibits AI-generated TOC artwork, so make_toc_graphic.py no
    # longer feeds the manuscript.
    assert "toc_graphic_author" in src, (
        "main.tex does not include the TOC graphic. ACS asks for it on the "
        "last page of the submitted manuscript.")
    assert "fig_toc_graphic" not in src, (
        "main.tex still includes the generated TOC graphic, which ACS "
        "prohibits as AI-generated artwork.")
    assert "For Table of Contents Only" in src, (
        'ACS asks that the graphic be labelled "For Table of Contents Only" '
        "on that page.")
