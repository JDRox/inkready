"""Minimal multi-page PDF writer for 1-bit line art.

Pillow's PDF encoder compresses grayscale with JPEG, which fringes line art
and also rounds the page size to the pixel grid. This writer sets the media
box in exact points and embeds a Group-4-style bilevel image with Flate.
"""

from __future__ import annotations

import zlib
from pathlib import Path

import numpy as np


def write_line_art_pdf(
    path: str | Path,
    pages: list[tuple[np.ndarray, float, float]],
) -> None:
    """Write ``pages`` of ``(image, width_pt, height_pt)``.

    ``image`` is uint8, 0 for ink and 255 for paper, origin at the top left.
    """
    if not pages:
        raise ValueError("PDF needs at least one page")

    # Object numbers: 1 catalog, 2 pages tree, then three objects per page.
    page_count = len(pages)
    page_ids = [3 + index * 3 for index in range(page_count)]

    objects: list[bytes] = [b""]  # index 0 unused; objects are 1-based
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects.append(f"<< /Type /Pages /Count {page_count} /Kids [{kids}] >>".encode())

    for (image, width_pt, height_pt), page_id in zip(pages, page_ids, strict=True):
        content_id = page_id + 1
        image_id = page_id + 2
        packed = _pack_bitmap(image)
        compressed = zlib.compress(packed, level=9)
        height, width = image.shape[:2]
        # Image samples are top-row first. With a positive height this matches
        # the way PDF consumers used here place the first row at the top of
        # the page. A negative height flips the drawing upside down.
        content = (f"q {width_pt:.4f} 0 0 {height_pt:.4f} 0 0 cm /Im0 Do Q\n").encode()
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R "
                f"/MediaBox [0 0 {width_pt:.4f} {height_pt:.4f}] "
                f"/Contents {content_id} 0 R "
                f"/Resources << /XObject << /Im0 {image_id} 0 R >> >> >>"
            ).encode()
        )
        objects.append(f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"endstream")
        objects.append(
            (
                f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} "
                f"/ColorSpace /DeviceGray /BitsPerComponent 1 /Filter /FlateDecode "
                f"/Length {len(compressed)} >>\nstream\n"
            ).encode()
            + compressed
            + b"\nendstream"
        )

    _write_objects(Path(path), objects)


def _pack_bitmap(image: np.ndarray) -> bytes:
    """Pack a white-background image into PDF 1-bit samples, top row first.

    DeviceGray uses 0 for black and 1 for white. Rows are padded to bytes.
    """
    if image.ndim != 2:
        raise ValueError("PDF page image must be grayscale")
    bits = np.where(image > 127, 1, 0).astype(np.uint8)
    _height, width = bits.shape
    pad = (8 - (width % 8)) % 8
    if pad:
        bits = np.pad(bits, ((0, 0), (0, pad)), constant_values=1)
    return np.packbits(bits, axis=1).tobytes()


def _write_objects(path: Path, objects: list[bytes]) -> None:
    parts: list[bytes] = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets = [0]
    for number, body in enumerate(objects[1:], start=1):
        offsets.append(sum(len(part) for part in parts))
        parts.append(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref_at = sum(len(part) for part in parts)
    size = len(objects)
    xref = [f"xref\n0 {size}\n".encode(), b"0000000000 65535 f \n"]
    for offset in offsets[1:]:
        xref.append(f"{offset:010d} 00000 n \n".encode())
    trailer = f"trailer << /Size {size} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(parts + xref + [trailer]))
