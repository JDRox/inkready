import pytest

from inkready.errors import InkreadyError
from inkready.geometry import PageLayout, fit_inside, parse_trim


def test_preset_trims():
    letter = parse_trim("8.5x11")
    assert (letter.width_in, letter.height_in) == (8.5, 11.0)
    assert parse_trim("letter").width_in == letter.width_in
    assert parse_trim("letter").height_in == letter.height_in
    assert parse_trim("SQUARE").width_in == 8.5
    assert parse_trim("6 x 9").height_in == 9.0


def test_custom_trim_and_rejects():
    custom = parse_trim("5.5x8.5")
    assert custom.width_in == 5.5
    assert custom.height_in == 8.5
    with pytest.raises(InkreadyError):
        parse_trim("huge")
    with pytest.raises(InkreadyError):
        parse_trim("0.2x4")
    with pytest.raises(InkreadyError):
        parse_trim("30x10")


def test_kdp_bleed_page_size_is_exact_in_points():
    layout = PageLayout(parse_trim("6x9"), bleed_in=0.125, margin_in=0.5, gutter_in=0.5, dpi=300)
    assert layout.page_width_in == pytest.approx(6.125)
    assert layout.page_height_in == pytest.approx(9.25)
    assert layout.page_width_pt == pytest.approx(441.0)
    assert layout.page_height_pt == pytest.approx(666.0)

    no_bleed = PageLayout(parse_trim("8.5x11"), bleed_in=0, margin_in=0.5, gutter_in=0.5, dpi=300)
    assert no_bleed.page_width_pt == pytest.approx(612.0)
    assert no_bleed.page_height_pt == pytest.approx(792.0)


def test_bleed_is_outside_top_and_bottom_only():
    layout = PageLayout(parse_trim("6x9"), bleed_in=0.125, margin_in=0.5, gutter_in=0.75, dpi=300)
    recto = layout.trim_box(outside_on_right=True)
    verso = layout.trim_box(outside_on_right=False)
    assert recto.x == 0
    assert verso.x == layout.bleed_px
    assert recto.y == layout.bleed_px
    assert recto.right == layout.page_width_px - layout.bleed_px
    assert verso.right == layout.page_width_px
    assert recto.bottom == layout.page_height_px - layout.bleed_px

    content = layout.content_box(outside_on_right=True)
    assert content.x >= recto.x
    assert content.right <= recto.right
    assert content.y >= recto.y
    assert content.bottom <= recto.bottom
    # Gutter is the left inset on a recto page, and larger than the outside margin.
    assert content.x - recto.x > recto.right - content.right


def test_impossible_margin_is_an_error():
    layout = PageLayout(parse_trim("6x9"), bleed_in=0, margin_in=4, gutter_in=4, dpi=300)
    with pytest.raises(InkreadyError):
        layout.content_box(outside_on_right=True)


def test_fit_preserves_aspect():
    width, height = fit_inside(400, 200, 100, 100)
    assert (width, height) == (100, 50)
    width, height = fit_inside(200, 400, 100, 100)
    assert (width, height) == (50, 100)
