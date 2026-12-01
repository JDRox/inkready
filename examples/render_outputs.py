"""Rebuild the committed before/after outputs.

Run from the repository root, with inkready installed::

    python examples/generate_inputs.py
    python examples/render_outputs.py

Inputs are original drawings made for this repository. Outputs are whatever
the installed inkready produces from them, at medium detail and 300 DPI on a
US Letter trim with a 0.5 in margin and no bleed.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from inkready import convert
from inkready.geometry import PageLayout, parse_trim
from inkready.pdfdoc import write_line_art_pdf
from inkready.render import compose_page, render_line_art

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "examples" / "inputs"
OUTPUTS = ROOT / "examples" / "outputs"

JOBS = (
    ("garden.png", "photo"),
    ("cat.png", "photo"),
    ("flower-sketch.png", "illustration"),
)


def main() -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    for name, mode in JOBS:
        result = convert(
            INPUTS / name,
            OUTPUTS,
            mode=mode,
            detail="medium",
            trim="8.5x11",
            margin=0.5,
            dpi=300,
        )
        print(f"wrote {result.png_path} {result.svg_path} {result.pdf_path}")
    _write_sample_book()


def _write_sample_book() -> None:
    """One mode per page: photos as photos, the sketch as an illustration."""
    layout = PageLayout(
        trim=parse_trim("8.5x11"),
        bleed_in=0.0,
        margin_in=0.5,
        gutter_in=0.5,
        dpi=300,
    )
    blank = np.full((layout.page_height_px, layout.page_width_px), 255, np.uint8)
    pages: list[tuple[np.ndarray, float, float]] = []
    for number, (name, mode) in enumerate(JOBS, start=1):
        art = render_line_art(
            INPUTS / name,
            mode=mode,
            detail="medium",
            trim="8.5x11",
            margin=0.5,
            dpi=300,
        )
        page = compose_page(art.image, layout, outside_on_right=True, number=number)
        pages.append((page, layout.page_width_pt, layout.page_height_pt))
        pages.append((blank, layout.page_width_pt, layout.page_height_pt))
    destination = OUTPUTS / "sample-book.pdf"
    write_line_art_pdf(destination, pages)
    print(f"wrote {destination} ({len(pages)} pages)")


if __name__ == "__main__":
    main()
