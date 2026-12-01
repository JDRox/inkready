"""Turn region boundaries and ink masks into stroked or filled SVG paths.

Photo outlines are the cracks between neighbouring segmentation labels, traced
once so a shared edge becomes a single centreline rather than a double contour.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

_SVG_HEADER = '<?xml version="1.0" encoding="UTF-8"?>'


@dataclass(frozen=True)
class Polyline:
    """An outline in pixel-corner coordinates (x right, y down)."""

    points: np.ndarray  # (N, 2) float64
    closed: bool

    def length(self) -> float:
        if len(self.points) < 2:
            return 0.0
        delta = np.diff(self.points, axis=0)
        total = float(np.hypot(delta[:, 0], delta[:, 1]).sum())
        if self.closed:
            closing = self.points[0] - self.points[-1]
            total += float(np.hypot(closing[0], closing[1]))
        return total


def trace_boundaries(labels: np.ndarray) -> list[Polyline]:
    """Trace the cracks where 4-connected neighbours have different labels.

    Coordinates lie on the pixel grid, from ``0`` to ``width`` and ``0`` to
    ``height`` inclusive. Junctions (three or more regions meeting) split the
    trace so each returned polyline is a simple chain.
    """
    if labels.ndim != 2:
        raise ValueError("labels must be a 2-D array")
    height, width = labels.shape
    if height < 2 or width < 2:
        return []

    adjacency: dict[tuple[int, int], list[tuple[int, int]]] = {}

    def add_edge(start: tuple[int, int], end: tuple[int, int]) -> None:
        adjacency.setdefault(start, []).append(end)
        adjacency.setdefault(end, []).append(start)

    vertical = np.not_equal(labels[:, 1:], labels[:, :-1])
    ys, xs = np.nonzero(vertical)
    for y, x in zip(ys.tolist(), xs.tolist(), strict=True):
        add_edge((x + 1, y), (x + 1, y + 1))

    horizontal = np.not_equal(labels[1:, :], labels[:-1, :])
    ys, xs = np.nonzero(horizontal)
    for y, x in zip(ys.tolist(), xs.tolist(), strict=True):
        add_edge((x, y + 1), (x + 1, y + 1))

    if not adjacency:
        return []

    degree = {node: len(neighbours) for node, neighbours in adjacency.items()}
    unused: dict[tuple[int, int], set[tuple[int, int]]] = {
        node: set(neighbours) for node, neighbours in adjacency.items()
    }

    def consume(start: tuple[int, int], end: tuple[int, int]) -> None:
        unused[start].discard(end)
        unused[end].discard(start)

    def walk(start: tuple[int, int], nxt: tuple[int, int]) -> Polyline:
        consume(start, nxt)
        points = [start, nxt]
        current = nxt
        closed = False
        while current != start:
            if degree[current] != 2:
                break
            remaining = unused[current]
            if not remaining:
                break
            nxt = next(iter(remaining))
            consume(current, nxt)
            points.append(nxt)
            current = nxt
            if current == start:
                closed = True
                break
        array = np.asarray(points, dtype=np.float64)
        if closed and len(array) > 1 and np.array_equal(array[0], array[-1]):
            array = array[:-1]
        return Polyline(array, closed)

    paths: list[Polyline] = []
    for node, node_degree in degree.items():
        if node_degree == 2:
            continue
        while unused[node]:
            nxt = next(iter(unused[node]))
            paths.append(walk(node, nxt))

    for node, remaining in unused.items():
        while remaining:
            nxt = next(iter(remaining))
            paths.append(walk(node, nxt))

    return [path for path in paths if len(path.points) >= 2]


def simplify_polylines(
    paths: list[Polyline],
    epsilon: float,
    min_length: float,
    min_loop_area: float,
) -> list[Polyline]:
    """Douglas–Peucker simplify, then drop spurs and tiny closed specks."""
    kept: list[Polyline] = []
    for path in paths:
        if path.length() < min_length:
            continue
        contour = path.points.reshape(-1, 1, 2).astype(np.float32)
        approx = cv2.approxPolyDP(contour, epsilon, path.closed)
        points = approx.reshape(-1, 2).astype(np.float64)
        closed = path.closed and len(points) >= 3
        if len(points) < 2:
            continue
        simplified = Polyline(points, closed)
        # Douglas–Peucker can shrink a noisy spur below the length cutoff.
        if simplified.length() < min_length and not closed:
            continue
        if closed:
            area = abs(float(cv2.contourArea(points.astype(np.float32))))
            if area < min_loop_area:
                continue
        kept.append(simplified)
    return kept


def scale_polylines(
    paths: list[Polyline], src_w: int, src_h: int, dst_w: int, dst_h: int
) -> list[Polyline]:
    if src_w <= 0 or src_h <= 0:
        return []
    scale_x = dst_w / src_w
    scale_y = dst_h / src_h
    scaled: list[Polyline] = []
    for path in paths:
        points = path.points.copy()
        points[:, 0] *= scale_x
        points[:, 1] *= scale_y
        scaled.append(Polyline(points, path.closed))
    return scaled


def rasterize_polylines(
    paths: list[Polyline], width: int, height: int, stroke_px: int
) -> np.ndarray:
    """Draw uniform black strokes on white. Result is strictly 0 or 255."""
    canvas = np.full((height, width), 255, np.uint8)
    thickness = max(1, int(stroke_px))
    for path in paths:
        pts = np.round(path.points).astype(np.int32).reshape(-1, 1, 2)
        if len(pts) < 2:
            continue
        cv2.polylines(
            canvas,
            [pts],
            isClosed=path.closed,
            color=0,
            thickness=thickness,
            lineType=cv2.LINE_AA,
        )
    binary = np.where(canvas < 170, 0, 255).astype(np.uint8)
    return _seal_and_despeckle(binary, min_area=max(4, thickness * thickness // 2))


def polylines_to_svg(
    paths: list[Polyline],
    width: int,
    height: int,
    stroke_px: int,
    *,
    dpi: int,
) -> str:
    """Stroked outlines. ``viewBox`` matches the PNG; width/height are inches."""
    commands: list[str] = []
    for path in paths:
        pts = np.round(path.points).astype(int)
        if len(pts) < 2:
            continue
        pieces = [f"M{pts[0, 0]} {pts[0, 1]}"]
        pieces.extend(f"L{int(x)} {int(y)}" for x, y in pts[1:])
        if path.closed:
            pieces.append("Z")
        commands.append(" ".join(pieces))
    return _svg_document(
        width,
        height,
        dpi,
        (
            f'<path d="{" ".join(commands)}" fill="none" stroke="#000000" '
            f'stroke-width="{int(stroke_px)}" stroke-linecap="round" '
            f'stroke-linejoin="round"/>'
        ),
    )


def ink_mask_to_svg(white_bg: np.ndarray, *, dpi: int, epsilon: float) -> str:
    """Filled compound paths tracing a cleaned drawing (illustration mode)."""
    height, width = white_bg.shape[:2]
    mask = np.where(white_bg < 128, 255, 0).astype(np.uint8)
    contours, hierarchy = cv2.findContours(mask.copy(), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_TC89_L1)
    paths: list[str] = []
    if hierarchy is not None and len(contours) > 0:
        hier = hierarchy[0]
        for index, contour in enumerate(contours):
            if hier[index][3] != -1:
                continue
            if cv2.contourArea(contour) < 4:
                continue
            subpaths = [_contour_path(contour, epsilon)]
            child = int(hier[index][2])
            while child != -1:
                subpaths.append(_contour_path(contours[child], epsilon))
                child = int(hier[child][0])
            paths.append(f'<path d="{" ".join(s for s in subpaths if s)}"/>')
    body = (
        '<g fill="#000000" fill-rule="evenodd" stroke="none">\n    '
        + "\n    ".join(paths)
        + "\n  </g>"
    )
    return _svg_document(width, height, dpi, body)


def _contour_path(contour: np.ndarray, epsilon: float) -> str:
    approx = cv2.approxPolyDP(contour, epsilon, True).reshape(-1, 2)
    if len(approx) < 3:
        return ""
    pieces = [f"M{int(approx[0, 0])} {int(approx[0, 1])}"]
    pieces.extend(f"L{int(x)} {int(y)}" for x, y in approx[1:])
    pieces.append("Z")
    return " ".join(pieces)


def _svg_document(width: int, height: int, dpi: int, body: str) -> str:
    width_in = width / dpi
    height_in = height / dpi
    return (
        f"{_SVG_HEADER}\n"
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width_in:.4f}in" height="{height_in:.4f}in" '
        f'viewBox="0 0 {width} {height}">\n'
        f'  <rect width="100%" height="100%" fill="#ffffff"/>\n'
        f"  {body}\n"
        f"</svg>\n"
    )


def _seal_and_despeckle(white_bg: np.ndarray, min_area: int) -> np.ndarray:
    """Close 1 px gaps at junctions, then drop remaining dust."""
    ink = np.where(white_bg < 128, 255, 0).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, kernel)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    if count > 1:
        small = [
            index for index in range(1, count) if int(stats[index, cv2.CC_STAT_AREA]) < min_area
        ]
        if small:
            drop = np.isin(labels, small)
            ink[drop] = 0
    return np.where(ink > 0, 0, 255).astype(np.uint8)
