"""Photo and illustration line-art extraction.

Photo mode flattens texture (mean shift), posterises to a handful of colours,
and strokes the boundary between regions at one consistent weight. That is
what makes a colouring page: closed shapes, no speckle, no raw Canny noise.

Illustration mode is for ink or pencil that is already a drawing. It flattens
the paper tone, thresholds the strokes, deletes specks, and closes small gaps.
"""

from __future__ import annotations

import math

import cv2
import numpy as np
from PIL import Image, ImageOps

from inkready.errors import InkreadyError
from inkready.presets import (
    ILLUSTRATION_DETAILS,
    PHOTO_DETAILS,
    IllustrationDetail,
    PhotoDetail,
    stroke_px,
)
from inkready.vectorize import (
    Polyline,
    ink_mask_to_svg,
    polylines_to_svg,
    rasterize_polylines,
    scale_polylines,
    simplify_polylines,
    trace_boundaries,
)


def load_rgb(source: Image.Image | str) -> Image.Image:
    """Open an image as RGB, honour EXIF orientation, composite alpha on white."""
    if isinstance(source, Image.Image):
        image = source.copy()
        image.load()
    else:
        try:
            with Image.open(source) as opened:
                image = ImageOps.exif_transpose(opened)
                if image is None:
                    image = opened.copy()
                image.load()
        except (OSError, FileNotFoundError) as exc:
            raise InkreadyError(f"could not read image {source}: {exc}") from exc
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def photo_line_art(
    image: Image.Image,
    *,
    detail: str,
    thickness_pt: float,
    width_px: int,
    height_px: int,
    dpi: int,
) -> tuple[Image.Image, str]:
    config = PHOTO_DETAILS[detail]
    rgb = np.asarray(image, dtype=np.uint8)
    paths, src_w, src_h = _photo_paths(rgb, config)
    paths = scale_polylines(paths, src_w, src_h, width_px, height_px)
    stroke = stroke_px(thickness_pt, dpi)
    bitmap = rasterize_polylines(paths, width_px, height_px, stroke)
    svg = polylines_to_svg(paths, width_px, height_px, stroke, dpi=dpi)
    return Image.fromarray(bitmap, mode="L"), svg


def illustration_line_art(
    image: Image.Image,
    *,
    detail: str,
    thickness_pt: float,
    width_px: int,
    height_px: int,
    dpi: int,
) -> tuple[Image.Image, str]:
    config = ILLUSTRATION_DETAILS[detail]
    rgb = np.asarray(image, dtype=np.uint8)
    bitmap = _illustration_bitmap(rgb, config, thickness_pt, width_px, height_px, dpi)
    svg = ink_mask_to_svg(bitmap, dpi=dpi, epsilon=config.simplify_eps)
    return Image.fromarray(bitmap, mode="L"), svg


def _photo_paths(rgb: np.ndarray, config: PhotoDetail) -> tuple[list[Polyline], int, int]:
    work = _resize_max(rgb, config.max_side)
    # A short bilateral pass knocks down sensor grain before region flattening.
    work = cv2.bilateralFilter(work, d=7, sigmaColor=28, sigmaSpace=28)
    shifted = cv2.pyrMeanShiftFiltering(
        work,
        sp=config.mean_shift_sp,
        sr=config.mean_shift_sr,
        maxLevel=config.mean_shift_level,
    )
    labels = _posterize_labels(shifted, config.colors, config.merge_distance)
    labels = _majority(labels, config.majority_k)
    paths = trace_boundaries(labels)
    paths = simplify_polylines(
        paths, config.simplify_eps, config.min_path_len, config.min_loop_area
    )
    height, width = labels.shape
    return paths, width, height


def _posterize_labels(rgb: np.ndarray, colors: int, merge_distance: float) -> np.ndarray:
    """k-means in Lab so region boundaries follow perceived colour, not RGB distance.

    Centres closer than ``merge_distance`` are fused. That keeps a smooth sky
    from splitting into stripes while leaving a red roof and a green hill apart.
    """
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    samples = np.ascontiguousarray(lab.reshape(-1, 3), dtype=np.float32)
    unique = len(np.unique(lab.reshape(-1, 3), axis=0))
    k = max(1, min(int(colors), unique))
    if k == 1:
        return np.zeros(lab.shape[:2], np.int32)
    cv2.setRNGSeed(42)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 24, 0.8)
    _compact, clustered, centers = cv2.kmeans(samples, k, None, criteria, 4, cv2.KMEANS_PP_CENTERS)
    labels = clustered.reshape(lab.shape[:2])
    if merge_distance > 0 and k > 1:
        labels = _merge_close_labels(labels, centers, merge_distance)
    return labels.astype(np.int32)


def _merge_close_labels(labels: np.ndarray, centers: np.ndarray, min_dist: float) -> np.ndarray:
    count = len(centers)
    parent = list(range(count))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for i in range(count):
        for j in range(i + 1, count):
            distance = float(np.linalg.norm(centers[i] - centers[j]))
            if distance < min_dist:
                parent[find(j)] = find(i)
    mapping = np.array([find(i) for i in range(count)], dtype=np.int32)
    return mapping[labels]


def _majority(labels: np.ndarray, ksize: int) -> np.ndarray:
    """Replace isolated labels with the most common label in a ksize window."""
    if ksize < 3:
        return labels
    if ksize % 2 == 0:
        ksize += 1
    count = int(labels.max()) + 1
    if count <= 1:
        return labels
    votes = np.zeros((count, labels.shape[0], labels.shape[1]), np.uint16)
    for index in range(count):
        mask = (labels == index).astype(np.uint8)
        votes[index] = cv2.boxFilter(mask, ddepth=cv2.CV_16U, ksize=(ksize, ksize), normalize=False)
    return np.argmax(votes, axis=0).astype(np.int32)


def _resize_max(rgb: np.ndarray, max_side: int) -> np.ndarray:
    height, width = rgb.shape[:2]
    longest = max(height, width)
    if longest <= max_side:
        return rgb
    scale = max_side / longest
    resized = (
        max(1, int(round(width * scale))),
        max(1, int(round(height * scale))),
    )
    return cv2.resize(rgb, resized, interpolation=cv2.INTER_AREA)


def _illustration_bitmap(
    rgb: np.ndarray,
    config: IllustrationDetail,
    thickness_pt: float,
    width_px: int,
    height_px: int,
    dpi: int,
) -> np.ndarray:
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    if float(np.median(gray)) < 110:
        gray = cv2.bitwise_not(gray)
    interpolation = (
        cv2.INTER_AREA
        if gray.shape[1] >= width_px and gray.shape[0] >= height_px
        else cv2.INTER_CUBIC
    )
    gray = cv2.resize(gray, (width_px, height_px), interpolation=interpolation)
    denoise = _odd_px(0.01, dpi, minimum=3)
    gray = cv2.medianBlur(gray, denoise)

    window = _odd_px(config.window_in, dpi, minimum=3)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (window, window))
    paper = cv2.dilate(gray, kernel)
    darker = gray.astype(np.int16) < (paper.astype(np.int16) - config.contrast)
    solid = gray < config.solid_level
    ink = np.where(darker | solid, 255, 0).astype(np.uint8)

    speck_radius = config.speck_in * dpi / 2.0
    min_area = max(4, int(round(math.pi * speck_radius * speck_radius)))
    ink = _drop_small_ink(ink, min_area)

    close = _odd_px(config.close_in, dpi, minimum=1)
    if close >= 3:
        close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close, close))
        ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, close_kernel)

    radius = int(round(thickness_pt * dpi / 72.0 / 2.0))
    if radius > 0:
        thicken = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 2 + 1, radius * 2 + 1))
        ink = cv2.dilate(ink, thicken)

    return np.where(ink > 0, 0, 255).astype(np.uint8)


def _drop_small_ink(ink: np.ndarray, min_area: int) -> np.ndarray:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    if count <= 1:
        return ink
    kept = ink.copy()
    for index in range(1, count):
        if int(stats[index, cv2.CC_STAT_AREA]) < min_area:
            kept[labels == index] = 0
    return kept


def _odd_px(inches: float, dpi: int, minimum: int) -> int:
    pixels = max(minimum, int(round(inches * dpi)))
    if pixels % 2 == 0:
        pixels += 1
    return pixels
