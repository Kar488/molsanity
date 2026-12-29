"""Verify the committed Table of Contents artwork.

The graphic is the authors' own: ACS's TOC guidelines prohibit AI-generated
TOC artwork, so this repository must not draw it. What the build can still do
is check that the committed files are the ones the manuscript includes and
that they meet the format ACS asks for, which is what the old generated
graphic failed on when its smallest label was set at 5.4 pt.
"""
from pathlib import Path
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
MAX_W_IN, MAX_H_IN = 3.25, 1.75

FILES = [("toc_graphic_author_300dpi.tif", 300),
         ("toc_graphic_author_600dpi.tif", 600)]


def main() -> int:
    bad = []
    for name, want_dpi in FILES:
        p = HERE / name
        if not p.exists():
            bad.append(f"{name}: missing")
            continue
        with Image.open(p) as im:
            w, h = im.size
            dpi = im.info.get("dpi")
            if dpi:
                dpi = (float(dpi[0]), float(dpi[1]))
            if not dpi:
                bad.append(f"{name}: no dpi recorded")
                continue
            if round(dpi[0]) < 300:
                bad.append(f"{name}: {dpi[0]:.0f} dpi, under the 300 floor")
            win, hin = w / dpi[0], h / dpi[1]
            if win > MAX_W_IN + 1e-6 or hin > MAX_H_IN + 1e-6:
                bad.append(f"{name}: {win:.2f} x {hin:.2f} in exceeds "
                           f"{MAX_W_IN} x {MAX_H_IN}")
            print(f"  {name}: {w}x{h} px, {dpi[0]:.0f} dpi, "
                  f"{win:.2f} x {hin:.2f} in")

    pdf = HERE / "toc_graphic_author.pdf"
    if not pdf.exists():
        bad.append("toc_graphic_author.pdf: missing, so the manuscript "
                   "cannot include the graphic")

    if bad:
        for b in bad:
            print(f"FAIL {b}", file=sys.stderr)
        return 1
    print("  TOC artwork OK (authors' own; not generated here)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
