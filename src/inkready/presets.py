"""Detail levels for photo segmentation and illustration cleanup.

``detail`` trades regions for smoothness. Low is a bold colouring page with
few interior lines. High keeps smaller shapes and is easier to over-trace on
busy photographs.
"""

from __future__ import annotations

from dataclasses import dataclass

from inkready.errors import InkreadyError

PHOTO_THICKNESS_PT = 2.0
ILLUSTRATION_THICKNESS_PT = 0.6


@dataclass(frozen=True)
class PhotoDetail:
    name: str
    max_side: int
    mean_shift_sp: float
    mean_shift_sr: float
    mean_shift_level: int
    colors: int
    # Merge posterised colours closer than this in Lab, so a sky gradient
    # does not become a stack of bands.
    merge_distance: float
    majority_k: int
    simplify_eps: float
    min_path_len: float
    min_loop_area: float


@dataclass(frozen=True)
class IllustrationDetail:
    name: str
    # Local paper estimate, in inches. Larger ignores soft shading.
    window_in: float
    # How far below the local paper a pixel must be to count as ink.
    contrast: int
    # Pixels darker than this are always ink, so solid fills stay filled.
    solid_level: int
    # Specks smaller than a disk of this diameter (inches) are removed.
    speck_in: float
    # Gap-closing radius, in inches.
    close_in: float
    simplify_eps: float


PHOTO_DETAILS: dict[str, PhotoDetail] = {
    "low": PhotoDetail(
        name="low",
        max_side=900,
        mean_shift_sp=18,
        mean_shift_sr=40,
        mean_shift_level=1,
        colors=6,
        merge_distance=26,
        majority_k=7,
        simplify_eps=2.4,
        min_path_len=22,
        min_loop_area=120,
    ),
    "medium": PhotoDetail(
        name="medium",
        max_side=1200,
        mean_shift_sp=12,
        mean_shift_sr=24,
        mean_shift_level=1,
        colors=9,
        merge_distance=18,
        majority_k=5,
        simplify_eps=1.5,
        min_path_len=12,
        min_loop_area=48,
    ),
    "high": PhotoDetail(
        name="high",
        max_side=1600,
        mean_shift_sp=8,
        mean_shift_sr=14,
        mean_shift_level=1,
        colors=14,
        merge_distance=16,
        majority_k=5,
        simplify_eps=0.9,
        min_path_len=8,
        min_loop_area=24,
    ),
}

ILLUSTRATION_DETAILS: dict[str, IllustrationDetail] = {
    "low": IllustrationDetail(
        name="low",
        window_in=0.22,
        contrast=36,
        solid_level=70,
        speck_in=0.055,
        close_in=0.018,
        simplify_eps=1.3,
    ),
    "medium": IllustrationDetail(
        name="medium",
        window_in=0.14,
        contrast=26,
        solid_level=60,
        speck_in=0.04,
        close_in=0.01,
        simplify_eps=0.9,
    ),
    "high": IllustrationDetail(
        name="high",
        window_in=0.08,
        contrast=16,
        solid_level=45,
        speck_in=0.02,
        close_in=0.004,
        simplify_eps=0.6,
    ),
}


def parse_detail(value: str) -> str:
    key = value.strip().lower()
    if key not in PHOTO_DETAILS:
        raise InkreadyError("detail must be low, medium, or high")
    return key


def parse_mode(value: str) -> str:
    key = value.strip().lower()
    if key not in ("photo", "illustration"):
        raise InkreadyError("mode must be 'photo' or 'illustration'")
    return key


def resolve_thickness(mode: str, thickness: float | None) -> float:
    """Line weight in printer's points.

    Photo mode redraws every outline at this weight. Illustration mode adds
    this much diameter to the cleaned ink (0 leaves the cleaned strokes alone).
    """
    if thickness is None:
        return PHOTO_THICKNESS_PT if mode == "photo" else ILLUSTRATION_THICKNESS_PT
    if mode == "photo":
        if not (0.4 <= thickness <= 12):
            raise InkreadyError("photo line thickness must be between 0.4 and 12 points")
    elif not (0 <= thickness <= 12):
        raise InkreadyError("illustration line thickness must be between 0 and 12 points")
    return float(thickness)


def stroke_px(thickness_pt: float, dpi: int) -> int:
    return max(1, int(round(thickness_pt * dpi / 72.0)))
