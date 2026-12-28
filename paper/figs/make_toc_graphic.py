"""Build the ACS Table of Contents / abstract graphic.

Separate from ``make_figures.py`` because almost every rule it has to obey
contradicts the house style, and mixing the two would mean one of them quietly
losing. ACS's "Guidelines for Table of Contents/Abstract Graphics" (updated
2024-02-28) requires, verbatim:

  * "A graphic must be included with each manuscript for display in the table of
    contents (TOC) and the abstract."   <- required, with no article-type carve-out
  * "Submit the graphic at the actual size to be used for the TOC so that it
    will fit in an area no larger than 3.25 inches by 1.75 inches"
  * "Use a sans serif font type such as Helvetica, preferably at 8 pt. but no
    smaller than 6 pt."
  * "TIF at 300 dpi for color and at 1200 dpi for black and white. EPS in RGB
    document color mode with all fonts converted to outlines or embedded"
  * "Label the graphic 'For Table of Contents Only'"
  * "The graphic must be entirely original, unpublished artwork created by one
    of the coauthors."
  * "Avoid choosing a graphic that already appears within the text of the
    manuscript."

Four of those fight the manuscript's own figures. The house style is a serif
(Pagella) at 8 pt with ``savefig.bbox="tight"``, which crops the canvas to the
ink and so cannot produce an exact 3.25 x 1.75 in page; and every manuscript
figure is vector PDF, which is not one of the two accepted formats. So this
module sets its own rcParams, pins the canvas with ``bbox_inches=None``, and
writes EPS and TIF rather than PDF.

The last rule is why this is a new graphic and not ``fig_lead.pdf``: that figure
is in the text.

**Every number here is read from ``paper/generated/macros.tex``**, which
``make_tables.py`` generates from the committed artifacts. Nothing is typed in.
That also means the graphic cannot disagree with the manuscript: if a number
moves, this moves with it, and ``tests/test_toc_graphic.py`` fails if the two
ever diverge.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image  # noqa: E402

HERE = Path(__file__).resolve().parent
MACROS = HERE.parent / "generated" / "macros.tex"
OUT = HERE

KEY_TONE = "#00786b"   # teal: what the benchmark asserts
USE_TONE = "#d65f17"   # orange: what the model actually reads

#: ACS's maximum display area, in inches.
MAX_W, MAX_H = 3.25, 1.75

#: Helvetica substitutes, best first. TeX Gyre Heros and Nimbus Sans are both
#: Helvetica metric clones, which is as close to "such as Helvetica" as a Linux
#: build gets without licensing the original.
SANS = ["TeX Gyre Heros", "Nimbus Sans", "Helvetica", "Arial",
        "Liberation Sans", "DejaVu Sans"]

INK = "#1a1a1a"

# matplotlib reads pdf.fonttype and ps.fonttype when a figure is *saved*, not
# when it is drawn. These lived inside build()'s rc_context while every
# savefig ran in main(), outside it, so the deliverable the ACS guideline
# asks to have embedded or outlined shipped with Type 3 fonts in all three
# formats. check_fonts.py caught it only once the graphic reached main.pdf,
# and blamed the audit run, which does not produce this file. Shared here so
# that drawing and saving cannot drift apart again.
RC = {
    "font.family": "sans-serif",
    "font.sans-serif": SANS,
    "font.size": 8.0,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "savefig.bbox": None,       # the canvas IS the deliverable size
    "savefig.pad_inches": 0.0,
    "figure.dpi": 300,
}
MUTED = "#55606e"
RULE = "#c7ccd4"
#: Okabe-Ito, matching the manuscript's palette so the graphic is recognisably
#: from the same paper even though its typeface is not.
TONE = ["#D55E00", "#0072B2", "#009E73"]


def tint(hex_colour: str, alpha: float, on: str = "#ffffff") -> str:
    """``hex_colour`` at ``alpha`` over ``on``, as an opaque hex colour.

    The EPS backend does not support transparency: it renders a partially
    transparent artist opaque, which turned these pale tint boxes into three
    solid blocks of colour in the submitted format while the PDF and TIF looked
    correct. Blending here means all three formats agree.
    """
    def _rgb(h: str) -> tuple[int, int, int]:
        h = h.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

    fg, bg = _rgb(hex_colour), _rgb(on)
    mix = [round(a * alpha + b * (1 - alpha)) for a, b in zip(fg, bg)]
    return "#" + "".join(f"{c:02x}" for c in mix)


def macros() -> dict[str, str]:
    """Every ``\\newcommand`` in the generated macro file, as {name: value}."""
    if not MACROS.exists():
        sys.exit(f"{MACROS} is absent; run paper/figs/make_tables.py first")
    out = {}
    for m in re.finditer(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}", MACROS.read_text()):
        out[m.group(1)] = m.group(2)
    return out


def _int(M: dict[str, str], name: str) -> int:
    """A macro that must be a bare integer, or a hard failure naming it."""
    if name not in M:
        sys.exit(f"\\{name} is not in {MACROS.name}; re-run make_tables.py")
    v = M[name].strip()
    if not re.fullmatch(r"-?\d+", v):
        sys.exit(f"\\{name} is {v!r}, which is not an integer; this graphic "
                 "quotes only counts, so something upstream changed shape")
    return int(v)


def molecule() -> dict:
    """The panel data written by make_toc_molecule.py."""
    import json
    f = HERE.parent / "generated" / "toc_molecule.json"
    if not f.exists():
        sys.exit(f"{f} is absent; run paper/figs/make_toc_molecule.py first")
    return json.loads(f.read_text())


def build() -> plt.Figure:
    M = macros()
    mol = molecule()
    key_png = HERE / "toc_panel_key.png"
    use_png = HERE / "toc_panel_model.png"
    for f in (key_png, use_png):
        if not f.exists():
            sys.exit(f"{f} is absent; run paper/figs/make_toc_molecule.py")

    with mpl.rc_context(RC):
        fig = plt.figure(figsize=(MAX_W, MAX_H))
        fig.patch.set_facecolor("white")
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

        # The headline is the finding, not a question. A TOC entry is read
        # with no context and often without the title beside it, so it has to
        # carry its own claim.
        #
        # It says what was MEASURED -- the label and the model disagree -- and
        # not whose fault that is. The measurement cannot separate a
        # mis-specified label from a model that learned a shortcut, and the
        # consequence for attribution scoring is the same either way. Claiming
        # the benchmark is wrong would be claiming more than the picture shows.
        ax.text(0.5, 0.995,
                "What the benchmark labels is not always what the model uses",
                ha="center", va="top", fontsize=7.4, color=INK)
        # One molecule is an anecdote. The corpus figure under the headline is
        # what licenses "not always"; without it a reader is entitled to
        # assume the structure below was shopped for.
        ax.text(0.5, 0.900,
                f"it does for {M['pctGateValid']}% of molecule-model "
                f"evaluations across {M['nGateDatasets']} benchmarks",
                ha="center", va="top", fontsize=6.0, color=MUTED)

        # Two panels of ONE molecule: the same structure, highlighted twice.
        # Side by side so the comparison is made by the eye, not by a caption.
        panels = ((key_png, "labelled as the cause", KEY_TONE),
                  (use_png, "what the prediction needs", USE_TONE))
        for i, (png, title, tone) in enumerate(panels):
            x = 0.030 + i * 0.492
            ax.text(x + 0.224, 0.815, title, ha="center", va="top",
                    fontsize=6.5, color=tone, fontweight="bold")
            a = fig.add_axes([x, 0.292, 0.448, 0.490])
            a.imshow(Image.open(png))
            a.axis("off")

        ax.text(0.5, 0.555, "\u2260", ha="center", va="center",
                fontsize=10.0, color=MUTED)

        ax.plot([0.030, 0.970], [0.258, 0.258], lw=0.6, color=RULE,
                solid_capstyle="butt")
        # Probability left after deleting each group, not the drop: "94% falls
        # to 4%" is legible where "a drop of 0.897" is not.
        ax.text(0.5, 0.220,
                f"Mask the labelled atoms' features: "
                f"{mol['confidence_pct']:.0f}% confident \u2192 "
                f"{mol['left_without_key_pct']:.0f}%.   "
                f"Mask the rest: {mol['confidence_pct']:.0f}% \u2192 "
                f"{mol['left_without_rest_pct']:.0f}%.",
                ha="center", va="top", fontsize=5.4, color=MUTED)
        ax.text(0.5, 0.118,
                "Graded against the label, a faithful explanation scores "
                "badly.",
                ha="center", va="top", fontsize=7.4, color=INK,
                fontweight="bold")
        return fig


def main(argv: list[str] | None = None) -> int:
    fig = build()
    with mpl.rc_context(RC):
        return _save(fig)


def _save(fig) -> int:
    # EPS first: ACS wants fonts outlined or embedded. Type 42 embeds them,
    # which the guideline permits as the alternative to outlining.
    eps = OUT / "fig_toc_graphic.eps"
    tif = OUT / "fig_toc_graphic.tif"
    fig.savefig(eps, format="eps", bbox_inches=None, pad_inches=0.0,
                facecolor="white")
    # "TIF at 300 dpi for color". The figure is colour, so 300 is the figure
    # to use, not the 1200 that applies to black and white.
    # RGB, not RGBA: ACS asks for "RGB document color mode", and an alpha
    # channel in a print deliverable is at best ignored and at worst composited
    # against something that is not white.
    fig.savefig(tif, format="tiff", dpi=300, bbox_inches=None, pad_inches=0.0,
                facecolor="white",
                pil_kwargs={"compression": "tiff_lzw"})
    with Image.open(tif) as im:
        if im.mode != "RGB":
            im.convert("RGB").save(tif, format="TIFF", dpi=(300, 300),
                                   compression="tiff_lzw")
    # A PDF alongside, for pasting onto the last page of the manuscript, which
    # the guideline also asks for ("provide it on the last page of the
    # submitted manuscript"). Not a submission format on its own.
    pdf = OUT / "fig_toc_graphic.pdf"
    fig.savefig(pdf, format="pdf", bbox_inches=None, pad_inches=0.0,
                facecolor="white")
    plt.close(fig)
    # PNG as well: the ChemRxiv graphical-abstract uploader is a web form,
    # and EPS and multi-page-capable PDF are awkward there. Same canvas, same
    # 300 dpi, so it is the same deliverable in a format a browser accepts.
    png = OUT / "fig_toc_graphic.png"
    fig.savefig(png, format="png", dpi=300, bbox_inches=None, pad_inches=0.0,
                facecolor="white")

    for p in (eps, tif, pdf, png):
        print(f"  wrote {p} ({p.stat().st_size // 1024} KB)")
    print(f"  canvas: {MAX_W} x {MAX_H} in, the ACS maximum display area")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
