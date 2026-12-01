"""Library API: line art, one-page PDFs, and multi-page books."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from inkready.errors import InkreadyError
from inkready.geometry import PageLayout, Trim, fit_inside, parse_trim
from inkready.pdfdoc import write_line_art_pdf
from inkready.pipeline import illustration_line_art, load_rgb, photo_line_art
from inkready.presets import parse_detail, parse_mode, resolve_thickness

_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp", ".gif"}
_STEM_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass
class LineArt:
    """A black-on-white colouring image and the SVG that matches it."""

    image: Image.Image
    svg: str
    width_px: int
    height_px: int
    dpi: int
    mode: str

    def save_png(self, path: str | Path) -> Path:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        self.image.save(destination, format="PNG", dpi=(self.dpi, self.dpi), optimize=True)
        return destination

    def save_svg(self, path: str | Path) -> Path:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(self.svg, encoding="utf-8")
        return destination


@dataclass(frozen=True)
class ConvertResult:
    png_path: Path | None
    svg_path: Path | None
    pdf_path: Path | None
    width_px: int
    height_px: int
    dpi: int
    page_width_in: float
    page_height_in: float


@dataclass(frozen=True)
class BatchResult:
    pdf_path: Path
    images: tuple[Path, ...]
    coloring_pages: int
    pdf_pages: int
    page_width_in: float
    page_height_in: float


def render_line_art(
    source: Image.Image | str | Path,
    *,
    mode: str = "photo",
    detail: str = "medium",
    thickness: float | None = None,
    trim: str | Trim = "8.5x11",
    bleed: float = 0.0,
    margin: float = 0.5,
    gutter: float | None = None,
    dpi: int = 300,
    width_px: int | None = None,
    height_px: int | None = None,
) -> LineArt:
    """Build line art sized to the trim's safe area, or to an explicit pixel size.

    When ``width_px`` and ``height_px`` are omitted, the drawing is fitted
    inside the content box of ``trim`` (a recto page) at ``dpi``.
    """
    mode_name = parse_mode(mode)
    detail_name = parse_detail(detail)
    thickness_pt = resolve_thickness(mode_name, thickness)
    image = load_rgb(source if isinstance(source, Image.Image) else str(source))
    layout = _layout(trim, bleed, margin, gutter, dpi)
    if width_px is None or height_px is None:
        box = layout.content_box(outside_on_right=True)
        width_px, height_px = fit_inside(image.width, image.height, box.w, box.h)
    if width_px < 8 or height_px < 8:
        raise InkreadyError("output size is too small")

    if mode_name == "photo":
        bitmap, svg = photo_line_art(
            image,
            detail=detail_name,
            thickness_pt=thickness_pt,
            width_px=width_px,
            height_px=height_px,
            dpi=dpi,
        )
    else:
        bitmap, svg = illustration_line_art(
            image,
            detail=detail_name,
            thickness_pt=thickness_pt,
            width_px=width_px,
            height_px=height_px,
            dpi=dpi,
        )
    return LineArt(
        image=bitmap,
        svg=svg,
        width_px=width_px,
        height_px=height_px,
        dpi=dpi,
        mode=mode_name,
    )


def convert(
    source: Image.Image | str | Path,
    output_dir: str | Path,
    *,
    mode: str = "photo",
    detail: str = "medium",
    thickness: float | None = None,
    trim: str | Trim = "8.5x11",
    bleed: float = 0.0,
    margin: float = 0.5,
    gutter: float | None = None,
    dpi: int = 300,
    png: bool = True,
    svg: bool = True,
    pdf: bool = True,
) -> ConvertResult:
    """Write a line-art PNG, an SVG, and an optional one-page PDF.

    The PDF is a recto (right-hand) page. The PNG and SVG are the drawing
    itself at ``dpi``, sized to fit the safe area, not the full sheet.
    """
    if not (png or svg or pdf):
        raise InkreadyError("nothing to write: png, svg, and pdf are all disabled")
    destination = Path(output_dir)
    if destination.exists() and not destination.is_dir():
        raise InkreadyError(f"output path is not a directory: {destination}")
    destination.mkdir(parents=True, exist_ok=True)

    art = render_line_art(
        source,
        mode=mode,
        detail=detail,
        thickness=thickness,
        trim=trim,
        bleed=bleed,
        margin=margin,
        gutter=gutter,
        dpi=dpi,
    )
    stem = _stem(source)
    layout = _layout(trim, bleed, margin, gutter, dpi)
    png_path = art.save_png(destination / f"{stem}.png") if png else None
    svg_path = art.save_svg(destination / f"{stem}.svg") if svg else None
    pdf_path = None
    if pdf:
        page = compose_page(art.image, layout, outside_on_right=True, number=None)
        pdf_path = destination / f"{stem}.pdf"
        write_line_art_pdf(pdf_path, [(page, layout.page_width_pt, layout.page_height_pt)])
    return ConvertResult(
        png_path=png_path,
        svg_path=svg_path,
        pdf_path=pdf_path,
        width_px=art.width_px,
        height_px=art.height_px,
        dpi=art.dpi,
        page_width_in=layout.page_width_in,
        page_height_in=layout.page_height_in,
    )


def batch(
    source_dir: str | Path,
    output_pdf: str | Path,
    *,
    mode: str = "photo",
    detail: str = "medium",
    thickness: float | None = None,
    trim: str | Trim = "8.5x11",
    bleed: float = 0.0,
    margin: float = 0.5,
    gutter: float | None = None,
    dpi: int = 300,
    blank_backs: bool = False,
    page_numbers: bool = True,
) -> BatchResult:
    """Build one PDF, in filename order, with optional blank verso pages.

    Page numbers count colouring pages only. With ``blank_backs``, every
    colouring page is a recto and the following page is blank, which matches
    a single-sided colouring book.
    """
    folder = Path(source_dir)
    if not folder.is_dir():
        raise InkreadyError(f"not a directory: {folder}")
    images = list_images(folder)
    if not images:
        raise InkreadyError(f"no images found in {folder}")

    layout = _layout(trim, bleed, margin, gutter, dpi)
    pages: list[tuple[np.ndarray, float, float]] = []
    blank = np.full((layout.page_height_px, layout.page_width_px), 255, np.uint8)
    for index, path in enumerate(images):
        art = render_line_art(
            path,
            mode=mode,
            detail=detail,
            thickness=thickness,
            trim=trim,
            bleed=bleed,
            margin=margin,
            gutter=gutter,
            dpi=dpi,
        )
        # Single-sided books put every drawing on a recto. Double-sided books alternate.
        outside_on_right = True if blank_backs else (index % 2 == 0)
        number = (index + 1) if page_numbers else None
        page = compose_page(
            art.image,
            layout,
            outside_on_right=outside_on_right,
            number=number,
        )
        pages.append((page, layout.page_width_pt, layout.page_height_pt))
        if blank_backs:
            pages.append((blank, layout.page_width_pt, layout.page_height_pt))

    destination = Path(output_pdf)
    if destination.exists() and destination.is_dir():
        raise InkreadyError(f"output PDF path is a directory: {destination}")
    write_line_art_pdf(destination, pages)
    return BatchResult(
        pdf_path=destination,
        images=tuple(images),
        coloring_pages=len(images),
        pdf_pages=len(pages),
        page_width_in=layout.page_width_in,
        page_height_in=layout.page_height_in,
    )


def compose_page(
    art: Image.Image,
    layout: PageLayout,
    *,
    outside_on_right: bool,
    number: int | None,
) -> np.ndarray:
    """Paste line art into the safe area of a white page and optionally number it."""
    page = np.full((layout.page_height_px, layout.page_width_px), 255, np.uint8)
    box = layout.content_box(outside_on_right=outside_on_right)
    array = np.asarray(art, dtype=np.uint8)
    if array.ndim == 3:
        array = cv2.cvtColor(array, cv2.COLOR_RGB2GRAY)
    art_h, art_w = array.shape[:2]
    if art_w > box.w or art_h > box.h:
        raise InkreadyError("line art is larger than the safe area")
    offset_x = box.x + (box.w - art_w) // 2
    offset_y = box.y + (box.h - art_h) // 2
    page[offset_y : offset_y + art_h, offset_x : offset_x + art_w] = array
    if number is not None:
        _draw_page_number(page, layout, number, outside_on_right=outside_on_right)
    return np.where(page < 180, 0, 255).astype(np.uint8)


def list_images(folder: Path) -> list[Path]:
    found = [
        path
        for path in folder.iterdir()
        if path.is_file()
        and path.suffix.lower() in _IMAGE_SUFFIXES
        and not path.name.startswith(".")
    ]
    return sorted(found, key=_natural_key)


def _natural_key(path: Path) -> list[int | str]:
    parts = re.split(r"(\d+)", path.name.lower())
    key: list[int | str] = []
    for part in parts:
        if part.isdigit():
            key.append(int(part))
        else:
            key.append(part)
    return key


def _layout(
    trim: str | Trim,
    bleed: float,
    margin: float,
    gutter: float | None,
    dpi: int,
) -> PageLayout:
    return PageLayout(
        trim=parse_trim(trim),
        bleed_in=float(bleed),
        margin_in=float(margin),
        gutter_in=float(margin if gutter is None else gutter),
        dpi=int(dpi),
    )


def _stem(source: Image.Image | str | Path) -> str:
    raw = "coloring" if isinstance(source, Image.Image) else Path(source).stem
    cleaned = _STEM_RE.sub("-", raw).strip(".-")
    return cleaned or "coloring"


def _draw_page_number(
    page: np.ndarray,
    layout: PageLayout,
    number: int,
    *,
    outside_on_right: bool,
) -> None:
    band = layout.bottom_margin_band(outside_on_right=outside_on_right)
    if band.h < 12 or band.w < 12:
        return
    text = str(number)
    font = cv2.FONT_HERSHEY_SIMPLEX
    target = max(10, int(round(0.12 * layout.dpi)))
    (_width, height), _baseline = cv2.getTextSize(text, font, 1.0, 1)
    if height <= 0:
        return
    scale = target / height
    thickness = max(1, int(round(scale * 1.4)))
    (text_w, text_h), baseline = cv2.getTextSize(text, font, scale, thickness)
    if text_h + baseline + 4 > band.h or text_w + 4 > band.w:
        return
    x = band.x + (band.w - text_w) // 2
    # Baseline sits optically centred in the bottom margin, inside the trim.
    y = band.y + (band.h + text_h) // 2
    y = min(y, band.y + band.h - baseline - 1)
    cv2.putText(
        page,
        text,
        (int(x), int(y)),
        font,
        scale,
        0,
        thickness,
        lineType=cv2.LINE_AA,
    )
