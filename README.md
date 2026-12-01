# inkready

Turn a photo or a drawing into a print-ready colouring page on your own machine. You get a black-and-white PNG at 300 DPI, an SVG of the same outlines, and a PDF sized for a book trim. Nothing is uploaded, and no model is downloaded.

It is aimed at teachers, parents, and people making KDP or Etsy printables who would otherwise pay a monthly fee for a website that does this. A class set of children's photos never has to leave the computer.

The package name on PyPI is `inkready` (not published yet; see [Releasing](CONTRIBUTING.md#releasing)). The import name is `inkready`. Python 3.11 or newer.

## Install

From a checkout:

```bash
pip install .
inkready --version
```

For development, `pip install -e ".[dev]"` also installs pytest and ruff. See [CONTRIBUTING.md](CONTRIBUTING.md).

Once a maintainer publishes a release, the install is `pip install inkready`.

### Why these dependencies

- **Pillow** reads the photo (including phone EXIF rotation), writes the PNG with a real 300 DPI tag, and is the image object the library hands back.
- **NumPy** holds the label map and the page bitmap.
- **opencv-python-headless** does the actual conversion: edge-preserving smoothing, colour quantisation, morphology, and contours. The headless build has no GUI libraries, so it installs on a server and in CI. OpenCV rather than scikit-image because mean-shift, k-means, and connected components are what the pipeline is built on, and they are already fast C++ there. There is no separate tracer binary and nothing to compile.

## One picture

```bash
inkready convert photo.jpg -o out/
```

That writes:

| File | What it is |
| --- | --- |
| `out/photo.png` | Black-and-white line art. The pixel size fits the safe area of the trim at 300 DPI, so the PNG itself is a sensible print. |
| `out/photo.svg` | The same outlines as vectors, in inches, for editing or for a shop that wants paths. |
| `out/photo.pdf` | One page at the trim size. US Letter (`8.5x11`) unless you change it. |

```bash
inkready convert sketch.png -o out/ --mode illustration --detail high
inkready convert photo.jpg -o out/ --trim 6x9 --bleed --margin 0.5 --gutter 0.5
inkready convert photo.jpg -o out/ --thickness 3 --detail low --no-pdf
```

`--bleed` with no number means 0.125 in, which is KDP's bleed. See [Trim, bleed, and margins](#trim-bleed-and-margins).

## A book

```bash
inkready batch pages/ -o book.pdf --blank-backs --trim 8.5x11
```

Images in the folder (not subfolders) are sorted in natural order, so `page2.png` comes before `page10.png`. Each becomes a page. `--blank-backs` inserts an empty verso after every colouring page, which is how most colouring books are bound: the drawing is on the right, the back is blank. Page numbers count colouring pages only and sit in the bottom margin, inside the trim.

`examples/outputs/sample-book.pdf` is a six-page book made this way from the three samples (drawing, blank, drawing, blank, drawing, blank). The flower sketch is run in illustration mode; `batch` itself uses one mode for the whole folder.

## Before and after

These inputs were drawn for this repository. They are not stock photos. Medium detail, 2 pt photo outlines, US Letter, 0.5 in margin. The files in `examples/outputs` are the command's real output.

### Photo

A flat scene with a little grain. Photo mode keeps the closed shapes and drops the grain.

| Original | Colouring page |
| --- | --- |
| ![Garden, original](examples/inputs/garden.png) | ![Garden line art](examples/outputs/garden.png) |

| Original | Colouring page |
| --- | --- |
| ![Cat, original](examples/inputs/cat.png) | ![Cat line art](examples/outputs/cat.png) |

### Illustration

A pencil-style drawing with paper grain and a few dark specks. Illustration mode thresholds the strokes, deletes the specks, and closes small gaps.

| Original | Colouring page |
| --- | --- |
| ![Flower sketch](examples/inputs/flower-sketch.png) | ![Flower line art](examples/outputs/flower-sketch.png) |

## Options

| Flag | Default | |
| --- | --- | --- |
| `--mode photo` | `photo` | Flatten the picture into regions and stroke the boundary of each region. |
| `--mode illustration` | | Clean a drawing that is already lines: flatten the paper, threshold, delete specks, close gaps. |
| `--detail low\|medium\|high` | `medium` | How many interior shapes to keep. Low is a bold page for young children. High keeps smaller parts and will also keep more of a busy background. |
| `--thickness` | 2 pt for photos, 0.6 pt for drawings | Photos are redrawn at this stroke weight. Drawings are thickened by this much; `0` leaves the cleaned strokes alone. |
| `--trim` | `8.5x11` | `8.5x11`, `8.5x8.5`, `6x9`, `letter`, `square`, or `WIDTHxHEIGHT` in inches, for example `5.5x8.5`. |
| `--bleed` | off | `--bleed` is 0.125 in. `--bleed 0.1` sets another amount, up to 1 in. |
| `--margin` | `0.5` | Inches of safe space inside the trim, on the top, bottom, and outside. |
| `--gutter` | same as `--margin` | Inside margin. Raise it for a thick book. |
| `--dpi` | `300` | KDP interiors are 300. Allowed range is 72–1200. |
| `--blank-backs` | off | `batch` only. |
| `--no-numbers` | numbers on | `batch` only. |
| `--no-png` `--no-svg` `--no-pdf` | all on | `convert` only. |

Detail and thickness are the two knobs that change the drawing. Trim, bleed, margin, and gutter only change the page it sits on.

## Library

```python
from inkready import convert, batch, render_line_art

convert("photo.jpg", "out/", mode="photo", detail="medium", trim="6x9", bleed=0.125)

art = render_line_art("sketch.png", mode="illustration", thickness=0)
art.save_png("line.png")   # 300 DPI tag included
art.save_svg("line.svg")

batch("pages/", "book.pdf", blank_backs=True, page_numbers=True)
```

`render_line_art` returns a `LineArt` with a Pillow image (mode `L`, only black and white), the SVG text, and the pixel size. `convert` and `batch` are what the commands call. Bad input raises `InkreadyError`.

## How a photo becomes a colouring page

A raw edge detector is the wrong tool. It draws texture, it leaves gaps, and the line weight changes with the contrast. The photo path does this instead:

1. Smooth the picture with a bilateral filter and mean-shift, so grain and soft shadows collapse into flat regions.
2. Posterise those regions in Lab, and merge colours that are nearly the same, so a sky gradient does not become a stack of stripes.
3. Trace the crack between neighbouring regions once. Each shared edge is a single centreline, not a double contour.
4. Drop tiny loops and short spurs, simplify the paths, and stroke every remaining path at the same point size.

What you can colour is the inside of a closed outline. Hair, fur, foliage, and other fine texture still become busy at high detail; use `low` or start from a simpler picture. A face becomes the boundaries of the flattened colours, not a hand-drawn portrait. This is not a generative model and it will not invent a clean character from a cluttered snapshot.

Illustration mode is the other path, for ink or pencil on paper. It estimates the paper tone, keeps pixels that are darker than the paper (and anything solidly dark, so a filled pupil stays filled), deletes specks, and closes small gaps. Run a photograph through it and you get a threshold, not a colouring page.

## Trim, bleed, and margins

Colouring pages usually do **not** need bleed. The drawing sits inside the margin, and the edge of the sheet is white. Leave `--bleed` off unless the file you upload has to be a bleed-sized PDF. When bleed is on, the drawing still stays in the safe area. The extra strip is white, which is what you want: the lines are not what the trimmer cuts through.

KDP's interior bleed is not a frame around all four sides. The trimmer takes 0.125 in off the top, the bottom, and the outside. It does not take it off the gutter. The PDF page is therefore:

- width = trim width + bleed
- height = trim height + 2 × bleed

For 0.125 in bleed that is the size in [KDP's trim, bleed, and margin guide](https://kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6):

| Trim | Flag | Page with `--bleed` |
| --- | --- | --- |
| 6 × 9 in | `--trim 6x9` | 6.125 × 9.25 in |
| 8.5 × 11 in | `--trim 8.5x11` or `letter` | 8.625 × 11.25 in |
| 8.5 × 8.5 in | `--trim 8.5x8.5` or `square` | 8.625 × 8.75 in |

`6x9` and `8.5x11` are both real KDP paperback trims. `6x9` is the common US size; `8.5x11` and `8.5x8.5` are large trims, with a lower maximum page count. Any other size KDP lists, such as `5.5x8.5`, can be passed as `WIDTHxHEIGHT`.

Page 1 is a right-hand page: the gutter is on the left and the outside bleed is on the right. Even pages mirror that. With `--blank-backs`, every colouring page is a right-hand page.

KDP's minimum margins, from the same guide (outside margins are larger when the file has bleed):

| Page count | Inside (gutter) | Outside, no bleed | Outside, with bleed |
| --- | --- | --- | --- |
| 24–150 | 0.375 in | 0.25 in | 0.375 in |
| 151–300 | 0.5 in | 0.25 in | 0.375 in |
| 301–500 | 0.625 in | 0.25 in | 0.375 in |
| 501–700 | 0.75 in | 0.25 in | 0.375 in |
| 701–828 | 0.875 in | 0.25 in | 0.375 in |

The default `--margin 0.5` and `--gutter 0.5` clears the gutter minimum through 300 pages and the outside minimum with or without bleed. For a longer book, raise `--gutter` and leave the outside margin alone. KDP measures those minimums from the trim edge, and the page number is placed in that bottom band so it is not in the bleed and not on the drawing.

Further reading from KDP, not from this project:

- [Set Trim Size, Bleed, and Margins](https://kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6)
- [Paperback Submission Guidelines](https://kdp.amazon.com/en_US/help/topic/G201857950) (bleed is 0.125 in on three sides; the PDF is 0.125 in wider and 0.25 in taller than the trim)
- [Format Your Paperback](https://kdp.amazon.com/en_US/help/topic/G201834190)

The media box is the exact point size (6.125 in is 441 pt). The bitmap inside it is 300 DPI, rounded to a pixel, which is well under a hundredth of an inch.

## What this is not

- Not a website, and not an account. `convert` and `batch` make no network calls.
- Not a generative model. It will not redraw a photo in someone else's style.
- Not yet published to PyPI. The release workflow is ready for a maintainer; see [CONTRIBUTING.md](CONTRIBUTING.md#releasing).

## Development

[CONTRIBUTING.md](CONTRIBUTING.md) covers the local setup, how to regenerate the samples, and the PyPI trusted-publisher steps. [CHANGELOG.md](CHANGELOG.md) is the release history. [ROADMAP.md](ROADMAP.md) lists small issues that are a reasonable place to start, including A4, a gutter warning, and smoother SVG curves.

Licence: [MIT](LICENSE).
