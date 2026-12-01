"""Trim sizes and KDP page geometry.

KDP trims the outside, top, and bottom by 0.125 in and does not trim the
gutter. A bleed interior is therefore ``trim width + bleed`` by
``trim height + 2 * bleed``, not a uniform expansion on every side.
See https://kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from inkready.errors import InkreadyError

# Canonical names plus a few aliases makers actually type.
PRESET_TRIMS: dict[str, tuple[float, float]] = {
    "8.5x11": (8.5, 11.0),
    "letter": (8.5, 11.0),
    "8.5x8.5": (8.5, 8.5),
    "square": (8.5, 8.5),
    "6x9": (6.0, 9.0),
}

_TRIM_RE = re.compile(r"^(\d+(?:\.\d+)?)[x×](\d+(?:\.\d+)?)$")

MIN_SIDE_IN = 1.0
MAX_SIDE_IN = 20.0
MIN_DPI = 72
MAX_DPI = 1200


@dataclass(frozen=True)
class Trim:
    """A finished book size in inches, before bleed."""

    width_in: float
    height_in: float
    name: str | None = None

    def __str__(self) -> str:
        if self.name and self.name in PRESET_TRIMS:
            return self.name
        return f"{self.width_in:g}x{self.height_in:g}"


def parse_trim(value: str | Trim) -> Trim:
    """Parse ``8.5x11``, ``letter``, ``square``, ``6x9``, or ``WxH`` inches."""
    if isinstance(value, Trim):
        return value
    key = value.strip().lower().replace(" ", "")
    if not key:
        raise InkreadyError("trim size is empty")
    if key in PRESET_TRIMS:
        width, height = PRESET_TRIMS[key]
        return Trim(width, height, key)
    match = _TRIM_RE.fullmatch(key)
    if match is None:
        known = ", ".join(("8.5x11", "8.5x8.5", "6x9", "letter", "square"))
        raise InkreadyError(
            f"could not parse trim {value!r}. Use WIDTHxHEIGHT in inches "
            f"(for example 5.5x8.5) or one of: {known}."
        )
    width = float(match.group(1))
    height = float(match.group(2))
    if not (MIN_SIDE_IN <= width <= MAX_SIDE_IN and MIN_SIDE_IN <= height <= MAX_SIDE_IN):
        raise InkreadyError(
            f"trim sides must be between {MIN_SIDE_IN:g} and {MAX_SIDE_IN:g} inches"
        )
    return Trim(width, height, None)


def inches_to_px(inches: float, dpi: int) -> int:
    return int(round(inches * dpi))


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h


@dataclass(frozen=True)
class PageLayout:
    """Pixel layout of one interior page.

    ``outside_on_right`` is true for recto pages (PDF page 1, 3, 5, …), which
    is where KDP puts the outside bleed. Verso pages mirror it.
    """

    trim: Trim
    bleed_in: float
    margin_in: float
    gutter_in: float
    dpi: int

    def __post_init__(self) -> None:
        if self.bleed_in < 0 or self.bleed_in > 1:
            raise InkreadyError("bleed must be between 0 and 1 inch")
        if self.margin_in < 0 or self.gutter_in < 0:
            raise InkreadyError("margins cannot be negative")
        if not (MIN_DPI <= self.dpi <= MAX_DPI):
            raise InkreadyError(f"dpi must be between {MIN_DPI} and {MAX_DPI}")

    @property
    def page_width_in(self) -> float:
        extra = self.bleed_in if self.bleed_in > 0 else 0.0
        return self.trim.width_in + extra

    @property
    def page_height_in(self) -> float:
        extra = 2 * self.bleed_in if self.bleed_in > 0 else 0.0
        return self.trim.height_in + extra

    @property
    def page_width_pt(self) -> float:
        return self.page_width_in * 72.0

    @property
    def page_height_pt(self) -> float:
        return self.page_height_in * 72.0

    @property
    def page_width_px(self) -> int:
        return inches_to_px(self.page_width_in, self.dpi)

    @property
    def page_height_px(self) -> int:
        return inches_to_px(self.page_height_in, self.dpi)

    @property
    def bleed_px(self) -> int:
        if self.bleed_in <= 0:
            return 0
        return inches_to_px(self.bleed_in, self.dpi)

    def trim_box(self, *, outside_on_right: bool) -> Box:
        bleed = self.bleed_px
        if bleed == 0:
            return Box(0, 0, self.page_width_px, self.page_height_px)
        x = 0 if outside_on_right else bleed
        width = self.page_width_px - bleed
        height = self.page_height_px - 2 * bleed
        if width <= 0 or height <= 0:
            raise InkreadyError("bleed is larger than the page")
        return Box(x, bleed, width, height)

    def content_box(self, *, outside_on_right: bool) -> Box:
        """Safe area inside the trim. Art is fitted and centred in this box."""
        trim = self.trim_box(outside_on_right=outside_on_right)
        margin = inches_to_px(self.margin_in, self.dpi)
        gutter = inches_to_px(self.gutter_in, self.dpi)
        if outside_on_right:
            left, right = gutter, margin
        else:
            left, right = margin, gutter
        width = trim.w - left - right
        height = trim.h - 2 * margin
        if width < 32 or height < 32:
            raise InkreadyError(
                "margins leave no room for the drawing. Reduce --margin or "
                "--gutter, or choose a larger trim."
            )
        return Box(trim.x + left, trim.y + margin, width, height)

    def bottom_margin_band(self, *, outside_on_right: bool) -> Box:
        """The strip inside the trim, below the content box, where a folio sits."""
        trim = self.trim_box(outside_on_right=outside_on_right)
        content = self.content_box(outside_on_right=outside_on_right)
        return Box(trim.x, content.bottom, trim.w, trim.bottom - content.bottom)


def fit_inside(src_w: int, src_h: int, box_w: int, box_h: int) -> tuple[int, int]:
    """Largest size with the source aspect ratio that fits in the box."""
    if src_w <= 0 or src_h <= 0:
        raise InkreadyError("image has no pixels")
    if box_w <= 0 or box_h <= 0:
        raise InkreadyError("content box has no pixels")
    scale = min(box_w / src_w, box_h / src_h)
    width = max(1, min(box_w, int(round(src_w * scale))))
    height = max(1, min(box_h, int(round(src_h * scale))))
    return width, height
