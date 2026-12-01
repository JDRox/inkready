import re
import zlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from inkready import batch, convert
from inkready.cli import main
from inkready.errors import InkreadyError
from inkready.geometry import PageLayout, parse_trim
from inkready.pdfdoc import _pack_bitmap, write_line_art_pdf
from inkready.render import compose_page, list_images


def _tiny() -> Image.Image:
    image = Image.new("RGB", (80, 60), (240, 244, 248))
    draw = ImageDraw.Draw(image)
    draw.ellipse((10, 10, 50, 50), fill=(180, 40, 40))
    return image


def test_pdf_media_box_is_exact_and_lossless(tmp_path: Path):
    layout = PageLayout(parse_trim("6x9"), bleed_in=0.125, margin_in=0.4, gutter_in=0.4, dpi=72)
    page = np.full((layout.page_height_px, layout.page_width_px), 255, np.uint8)
    page[0, :] = 0
    page[-1, :] = 0
    destination = tmp_path / "page.pdf"
    write_line_art_pdf(destination, [(page, layout.page_width_pt, layout.page_height_pt)])
    data = destination.read_bytes()
    assert b"/DCTDecode" not in data
    assert b"/FlateDecode" in data
    boxes = re.findall(
        rb"/MediaBox \[0 0 ([0-9.]+) ([0-9.]+)\]",
        data,
    )
    assert len(boxes) == 1
    assert float(boxes[0][0]) == pytest.approx(441.0)
    assert float(boxes[0][1]) == pytest.approx(666.0)
    assert b"0 0 666.0000 0 0 cm" in data

    stream = re.search(
        rb"/Filter /FlateDecode /Length \d+ >>\nstream\n(.*?)\nendstream",
        data,
        re.S,
    )
    assert stream is not None
    decoded = zlib.decompress(stream.group(1))
    assert decoded == _pack_bitmap(page)


def test_multi_page_pdf_counts_blank_backs(tmp_path: Path):
    folder = tmp_path / "in"
    folder.mkdir()
    _tiny().save(folder / "b10.png")
    _tiny().save(folder / "b2.png")
    _tiny().save(folder / "b1.png")
    assert [path.name for path in list_images(folder)] == ["b1.png", "b2.png", "b10.png"]

    result = batch(
        folder,
        tmp_path / "book.pdf",
        trim="2x3",
        margin=0.25,
        detail="low",
        blank_backs=True,
    )
    assert result.coloring_pages == 3
    assert result.pdf_pages == 6
    data = (tmp_path / "book.pdf").read_bytes()
    assert len(re.findall(rb"/Type /Page\b", data)) == 6


def test_compose_page_puts_the_number_in_the_bottom_margin():
    layout = PageLayout(parse_trim("8.5x11"), bleed_in=0, margin_in=0.5, gutter_in=0.5, dpi=72)
    art = Image.new("L", (40, 30), 255)
    page = compose_page(art, layout, outside_on_right=True, number=4)
    band = layout.bottom_margin_band(outside_on_right=True)
    assert (page[band.y : band.bottom, band.x : band.right] == 0).any()
    # The only ink on this page is the folio, so the top half stays white.
    assert (page[: page.shape[0] // 2] == 0).sum() == 0


def test_convert_writes_png_svg_and_pdf(tmp_path: Path):
    source = tmp_path / "blob.png"
    _tiny().save(source)
    result = convert(
        source,
        tmp_path / "out",
        trim="2x3",
        margin=0.3,
        detail="low",
        thickness=1.5,
    )
    assert result.png_path is not None and result.png_path.exists()
    assert result.svg_path is not None and result.svg_path.read_text(encoding="utf-8").startswith(
        "<?xml"
    )
    assert result.pdf_path is not None
    with Image.open(result.png_path) as png:
        assert png.mode == "L"
        assert png.info["dpi"][0] == pytest.approx(300, abs=0.01)
        assert png.info["dpi"][1] == pytest.approx(300, abs=0.01)
    pdf = result.pdf_path.read_bytes()
    assert b"/MediaBox [0 0 144.0000 216.0000]" in pdf


def test_cli_convert_and_errors(tmp_path: Path):
    source = tmp_path / "blob.png"
    _tiny().save(source)
    code = main(
        [
            "convert",
            str(source),
            "-o",
            str(tmp_path / "out"),
            "--trim",
            "2x3",
            "--margin",
            "0.3",
            "--detail",
            "low",
            "--no-pdf",
        ]
    )
    assert code == 0
    assert (tmp_path / "out" / "blob.png").exists()
    assert (tmp_path / "out" / "blob.svg").exists()
    assert not (tmp_path / "out" / "blob.pdf").exists()

    assert main(["convert", str(tmp_path / "missing.png"), "-o", str(tmp_path)]) == 2
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0


def test_empty_batch_is_an_error(tmp_path: Path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(InkreadyError):
        batch(empty, tmp_path / "book.pdf", trim="2x3", margin=0.2)
