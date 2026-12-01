import numpy as np
import pytest
from PIL import Image, ImageDraw

from inkready import render_line_art
from inkready.errors import InkreadyError
from inkready.presets import parse_detail, resolve_thickness


def _circle() -> Image.Image:
    image = Image.new("RGB", (180, 180), (232, 238, 246))
    draw = ImageDraw.Draw(image)
    draw.ellipse((40, 40, 140, 140), fill=(36, 96, 210))
    return image


def test_photo_circle_is_a_closed_outline_not_an_edge_map():
    art = render_line_art(
        _circle(),
        mode="photo",
        detail="medium",
        thickness=2,
        width_px=180,
        height_px=180,
        dpi=300,
    )
    array = np.asarray(art.image)
    assert array.shape == (180, 180)
    assert set(np.unique(array).tolist()) <= {0, 255}
    assert array[90, 90] == 255
    assert array[8, 8] == 255
    ys, xs = np.nonzero(array == 0)
    assert len(xs) > 80
    radius = np.hypot(xs - 90, ys - 90)
    assert np.median(radius) == pytest.approx(50, abs=10)
    assert 0.01 < (array == 0).mean() < 0.2
    assert 'stroke="#000000"' in art.svg
    assert "viewBox" in art.svg
    assert art.svg.startswith("<?xml")


def test_photo_render_is_deterministic():
    first = np.asarray(render_line_art(_circle(), width_px=120, height_px=120, detail="low").image)
    second = np.asarray(render_line_art(_circle(), width_px=120, height_px=120, detail="low").image)
    assert np.array_equal(first, second)


def test_thicker_strokes_cover_more_ink():
    thin = np.asarray(render_line_art(_circle(), width_px=160, height_px=160, thickness=1).image)
    thick = np.asarray(render_line_art(_circle(), width_px=160, height_px=160, thickness=4).image)
    assert (thick == 0).sum() > (thin == 0).sum()


def test_illustration_removes_specks_and_keeps_the_line():
    canvas = np.full((200, 200, 3), 236, np.uint8)
    canvas[28:34, 30:170] = (30, 30, 30)
    canvas[10, 10] = 0
    canvas[12, 180] = 0
    canvas[190, 40] = 0
    art = render_line_art(
        Image.fromarray(canvas),
        mode="illustration",
        detail="medium",
        thickness=0,
        width_px=200,
        height_px=200,
        dpi=300,
    )
    array = np.asarray(art.image)
    assert array[10, 10] == 255
    assert array[190, 40] == 255
    assert (array[22:42, 80:120] == 0).any()
    assert 'fill="#000000"' in art.svg
    assert array[8, 8] == 255


def test_detail_and_thickness_validation():
    assert parse_detail("HIGH") == "high"
    with pytest.raises(InkreadyError):
        parse_detail("ultra")
    assert resolve_thickness("photo", None) == 2.0
    assert resolve_thickness("illustration", None) == 0.6
    with pytest.raises(InkreadyError):
        resolve_thickness("photo", 0.1)
    with pytest.raises(InkreadyError):
        render_line_art(_circle(), mode="sketch", width_px=40, height_px=40)
