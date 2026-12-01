"""The pictures linked from the README are real line art, not placeholders."""

import re
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from inkready import render_line_art

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "examples" / "outputs"


@pytest.mark.parametrize("name", ["garden", "cat", "flower-sketch"])
def test_readme_output_is_bilevel_line_art(name: str):
    with Image.open(OUTPUTS / f"{name}.png") as image:
        assert image.mode == "L"
        assert image.info["dpi"][0] == pytest.approx(300, abs=0.1)
        array = np.asarray(image)
    assert set(np.unique(array).tolist()) <= {0, 255}
    ink = float((array == 0).mean())
    assert 0.015 < ink < 0.08
    svg = (OUTPUTS / f"{name}.svg").read_text(encoding="utf-8")
    assert svg.startswith("<?xml")
    assert "<path" in svg
    assert 'width="' in svg and "in" in svg
    pdf = (OUTPUTS / f"{name}.pdf").read_bytes()
    assert b"/MediaBox [0 0 612.0000 792.0000]" in pdf
    assert b"/DCTDecode" not in pdf


def test_sample_book_is_six_letter_pages():
    data = (OUTPUTS / "sample-book.pdf").read_bytes()
    assert len(re.findall(rb"/Type /Page\b", data)) == 6
    assert data.count(b"/MediaBox [0 0 612.0000 792.0000]") == 6


def test_garden_sample_converts_cleanly():
    art = render_line_art(
        ROOT / "examples" / "inputs" / "garden.png",
        detail="low",
        trim="8.5x11",
    )
    array = np.asarray(art.image)
    assert array.shape[1] == 2250
    ink = float((array == 0).mean())
    assert 0.01 < ink < 0.08
    assert "stroke" in art.svg
