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


def grid() -> tuple[list[str], list[str], dict]:
    """The (benchmark x backbone) validity grid, written by make_tables.py."""
    import json
    f = HERE.parent / "generated" / "gate_grid.json"
    if not f.exists():
        sys.exit(f"{f} is absent; run paper/figs/make_tables.py first")
    d = json.loads(f.read_text())
    bbs = d["backbones"]
    # Only benchmarks measured on every backbone. A ragged grid at 3.25 in
    # reads as missing data rather than as partial coverage, and the point
    # being made is a comparison ACROSS backbones, which an incomplete row
    # cannot support.
    rows = sorted(k for k, v in d["grid"].items() if len(v) == len(bbs))
    return rows, bbs, d["grid"]


def build() -> plt.Figure:
    M = macros()
    rows, bbs, g = grid()
    vals = [g[r][b] for r in rows for b in bbs]

    with mpl.rc_context(RC):
        fig = plt.figure(figsize=(MAX_W, MAX_H))
        fig.patch.set_facecolor("white")
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")

        ax.text(0.035, 0.985, "MolSanity", ha="left", va="top",
                fontsize=9.5, fontweight="bold", color=INK)
        ax.text(0.035, 0.845,
                "does the benchmark's answer key describe the model?",
                ha="left", va="top", fontsize=7.0, color=MUTED)

        # The grid. Colour carries the value and the number repeats it, so the
        # panel survives greyscale printing and a reader who cannot see hue.
        x0, y0, cw, ch = 0.235, 0.700, 0.1455, 0.112
        for j, b in enumerate(bbs):
            ax.text(x0 + (j + 0.5) * cw, y0 + 0.022, b, ha="center",
                    va="bottom", fontsize=5.8, color=MUTED)
        for i, r in enumerate(rows):
            y = y0 - i * ch
            ax.text(x0 - 0.015, y - ch / 2, r, ha="right", va="center",
                    fontsize=6.2, color=INK)
            for j, b in enumerate(bbs):
                v = g[r][b]
                ax.add_patch(FancyBboxPatch(
                    (x0 + j * cw + 0.004, y - ch + 0.006),
                    cw - 0.008, ch - 0.012,
                    boxstyle="round,pad=0,rounding_size=0.012",
                    linewidth=0, facecolor=tint(TONE[0], 0.07 + 0.78 * v / 100),
                    transform=ax.transAxes))
                # White type only where the tint is dark enough to carry it;
                # at 55 the mid tones took white and lost contrast.
                ax.text(x0 + (j + 0.5) * cw, y - ch / 2, f"{v:.0f}",
                        ha="center", va="center", fontsize=6.4,
                        fontweight="bold",
                        color="#ffffff" if v >= 68 else INK)

        base = y0 - len(rows) * ch
        ax.plot([0.035, 0.965], [base - 0.040, base - 0.040], lw=0.6,
                color=RULE, solid_capstyle="butt")
        ax.text(0.035, base - 0.082,
                "% of molecules whose key moves the prediction more than "
                "the rest does",
                ha="left", va="top", fontsize=6.0, color=MUTED)
        ax.text(0.035, base - 0.185,
                f"Same key, same molecules: {M['pctGateCellMin']}\u2013"
                f"{M['pctGateCellMax']}%, by architecture alone.",
                ha="left", va="top", fontsize=7.0, color=INK)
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
    for p in (eps, tif, pdf):
        print(f"  wrote {p} ({p.stat().st_size // 1024} KB)")
    print(f"  canvas: {MAX_W} x {MAX_H} in, the ACS maximum display area")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
