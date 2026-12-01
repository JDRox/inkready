"""Draw the sample inputs committed under ``examples/inputs``.

These pictures are original artwork made for this repository (no third-party
photographs). They are released with the project under the MIT licence.
Run from the repository root:

    python examples/generate_inputs.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples" / "inputs"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    garden = _garden()
    cat = _cat()
    flower = _flower_sketch()
    garden.save(OUT / "garden.png", optimize=True)
    cat.save(OUT / "cat.png", optimize=True)
    flower.save(OUT / "flower-sketch.png", optimize=True)
    print(f"wrote {OUT / 'garden.png'} {garden.size}")
    print(f"wrote {OUT / 'cat.png'} {cat.size}")
    print(f"wrote {OUT / 'flower-sketch.png'} {flower.size}")


def _garden() -> Image.Image:
    width, height = 1400, 980
    image = Image.new("RGB", (width, height), "#8ecae6")
    draw = ImageDraw.Draw(image)
    # Sky gradient, light enough that posterising keeps one or two bands.
    sky = np.zeros((height, width, 3), np.uint8)
    for y in range(height):
        t = y / (height - 1)
        sky[y, :, 0] = int(120 + 90 * t)
        sky[y, :, 1] = int(190 + 40 * t)
        sky[y, :, 2] = int(230 + 15 * t)
    image = Image.fromarray(sky, mode="RGB")
    draw = ImageDraw.Draw(image)

    draw.ellipse((90, 70, 250, 230), fill="#ffd166")
    # Clouds: overlapping flat ellipses so the outline reads as one puff.
    for origin in ((360, 90), (760, 60), (1080, 120)):
        x, y = origin
        draw.ellipse((x, y + 20, x + 150, y + 90), fill="#f8fbff")
        draw.ellipse((x + 50, y, x + 190, y + 80), fill="#f8fbff")
        draw.ellipse((x + 110, y + 24, x + 250, y + 96), fill="#f8fbff")

    draw.polygon(
        [
            (0, 560),
            (180, 470),
            (420, 540),
            (700, 430),
            (980, 530),
            (1200, 450),
            (1400, 520),
            (1400, 980),
            (0, 980),
        ],
        fill="#90be6d",
    )
    draw.polygon(
        [
            (0, 700),
            (240, 620),
            (480, 710),
            (820, 600),
            (1100, 690),
            (1400, 630),
            (1400, 980),
            (0, 980),
        ],
        fill="#588157",
    )
    draw.polygon([(620, 760), (780, 980), (500, 980)], fill="#c4a484")

    # House
    draw.polygon([(430, 560), (610, 430), (790, 560)], fill="#bc4749")
    draw.rectangle((470, 560, 750, 820), fill="#f6e7c1")
    draw.rectangle((560, 660, 660, 820), fill="#6f4e37")
    draw.ellipse((600, 730, 618, 748), fill="#ffd166")
    draw.rectangle((500, 600, 580, 680), fill="#8ecae6")
    draw.rectangle((640, 600, 720, 680), fill="#8ecae6")
    draw.rectangle((720, 470, 760, 560), fill="#bc4749")

    # Tree
    draw.rectangle((980, 560, 1030, 800), fill="#6f4e37")
    draw.ellipse((900, 430, 1110, 640), fill="#2d6a4f")
    draw.ellipse((860, 500, 1040, 700), fill="#40916c")
    draw.ellipse((980, 480, 1160, 680), fill="#1b4332")

    # Flowers along the front hill.
    blooms = [
        (160, 780, "#e63946"),
        (250, 820, "#f4a261"),
        (1180, 790, "#e63946"),
        (1280, 840, "#9b5de5"),
        (340, 860, "#f4a261"),
    ]
    for x, y, colour in blooms:
        # Brown stems, distinct from the grass, so the outline survives posterising.
        draw.line((x + 22, y + 18, x + 22, y + 110), fill="#6f4e37", width=10)
        draw.ellipse((x, y, x + 46, y + 46), fill=colour)
        draw.ellipse((x + 16, y + 14, x + 30, y + 28), fill="#ffd166")

    return _grain(image, sigma=7.0, blur=0.6, seed=1)


def _cat() -> Image.Image:
    width, height = 1000, 1200
    image = Image.new("RGB", (width, height), "#f3e6d4")
    draw = ImageDraw.Draw(image)

    # Tail, drawn first so the body covers the root.
    draw.polygon([(700, 780), (860, 620), (910, 700), (760, 900)], fill="#e07a3d")
    draw.ellipse((820, 560, 960, 720), fill="#e07a3d")

    # Body and haunches.
    draw.ellipse((230, 620, 760, 1080), fill="#f4a261")
    draw.ellipse((250, 820, 450, 1120), fill="#f4a261")
    draw.ellipse((540, 820, 750, 1120), fill="#f4a261")
    # Belly.
    draw.ellipse((360, 780, 640, 1060), fill="#f8d7b0")

    # Stripes.
    for box in (
        (300, 700, 430, 760),
        (480, 690, 620, 750),
        (360, 800, 500, 850),
    ):
        draw.ellipse(box, fill="#d4733b")

    # Head.
    draw.polygon([(300, 430), (250, 250), (420, 360)], fill="#f4a261")
    draw.polygon([(700, 430), (760, 250), (590, 360)], fill="#f4a261")
    draw.polygon([(330, 340), (300, 280), (400, 360)], fill="#f7b7a3")
    draw.polygon([(670, 340), (710, 280), (610, 360)], fill="#f7b7a3")
    draw.ellipse((280, 340, 740, 760), fill="#f4a261")

    # Muzzle and cheeks.
    draw.ellipse((390, 560, 630, 740), fill="#f8d7b0")
    # Eyes.
    draw.ellipse((360, 470, 470, 580), fill="#f8f4ef")
    draw.ellipse((550, 470, 660, 580), fill="#f8f4ef")
    draw.ellipse((400, 500, 450, 560), fill="#2b2b2b")
    draw.ellipse((585, 500, 635, 560), fill="#2b2b2b")
    draw.ellipse((418, 512, 432, 526), fill="#ffffff")
    draw.ellipse((600, 512, 614, 526), fill="#ffffff")
    # Nose and mouth as shapes, not hairlines.
    draw.polygon([(500, 590), (470, 630), (530, 630)], fill="#e07a7a")
    draw.ellipse((455, 640, 505, 690), fill="#2b2b2b")
    draw.ellipse((515, 640, 565, 690), fill="#2b2b2b")

    # Paws.
    draw.ellipse((300, 1040, 460, 1160), fill="#f4a261")
    draw.ellipse((540, 1040, 700, 1160), fill="#f4a261")

    return _grain(image, sigma=6.0, blur=0.5, seed=2)


def _flower_sketch() -> Image.Image:
    """A pencil drawing: gray strokes, paper grain, and a few dark specks."""
    width, height = 1000, 1300
    paper = np.full((height, width), 242, np.uint8)
    image = Image.fromarray(paper, mode="L").convert("RGB")
    draw = ImageDraw.Draw(image)
    ink = (55, 55, 58)
    light = (90, 90, 94)

    # Petals as thick outlines.
    petals = [
        (340, 250, 660, 520),
        (300, 330, 560, 620),
        (440, 330, 710, 620),
        (360, 180, 640, 470),
        (390, 300, 620, 560),
    ]
    for box in petals:
        draw.ellipse(box, outline=ink, width=7)
    draw.ellipse((450, 380, 550, 480), outline=ink, width=6)
    for dot in ((475, 410), (500, 400), (520, 425), (490, 440), (510, 445)):
        draw.ellipse((dot[0], dot[1], dot[0] + 8, dot[1] + 8), fill=light)

    # Stem with a deliberate 3 px gap the closer should bridge.
    draw.line((500, 500, 500, 760), fill=ink, width=8)
    draw.line((500, 763, 490, 1080), fill=ink, width=8)

    # Leaves.
    draw.line((500, 780, 300, 680), fill=ink, width=6)
    draw.arc((220, 600, 520, 820), start=200, end=20, fill=ink, width=6)
    draw.arc((250, 640, 520, 860), start=200, end=350, fill=ink, width=5)
    draw.line((495, 900, 760, 820), fill=ink, width=6)
    draw.arc((500, 740, 820, 980), start=250, end=40, fill=ink, width=6)
    draw.arc((520, 800, 800, 1000), start=200, end=20, fill=ink, width=5)

    # Pot.
    draw.polygon([(390, 1080), (610, 1080), (650, 1240), (350, 1240)], outline=ink, width=8)
    draw.rectangle((360, 1040, 640, 1100), outline=ink, width=8)
    draw.arc((420, 1140, 580, 1220), start=20, end=160, fill=light, width=4)

    array = np.asarray(image).astype(np.int16)
    rng = np.random.default_rng(3)
    grain = rng.normal(0, 8, array.shape[:2])
    array = array + grain[:, :, None]
    array = np.clip(array, 0, 255).astype(np.uint8)
    image = Image.fromarray(array, mode="RGB")
    image = image.filter(ImageFilter.GaussianBlur(radius=0.4))

    # Dust the scan should delete: isolated dark pixels, not strokes.
    draw = ImageDraw.Draw(image)
    specks = [(40, 40), (80, 900), (920, 80), (860, 1200), (120, 400), (700, 150), (200, 1100)]
    for x, y in specks:
        draw.point((x, y), fill=(0, 0, 0))
        draw.point((x + 1, y), fill=(10, 10, 10))
    return image


def _grain(image: Image.Image, sigma: float, blur: float, seed: int) -> Image.Image:
    array = np.asarray(image).astype(np.int16)
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, sigma, array.shape)
    array = np.clip(array + noise, 0, 255).astype(np.uint8)
    out = Image.fromarray(array, mode="RGB")
    if blur > 0:
        out = out.filter(ImageFilter.GaussianBlur(radius=blur))
    return out


if __name__ == "__main__":
    main()
