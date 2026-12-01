# Roadmap

inkready 0.1 converts one picture or a folder into line art and a print-sized PDF, on your machine, with no account and no model download. The items below are deliberately small enough to start without redesigning the pipeline.

Ideas welcome as issues. Please look at the open list before opening a duplicate.

## Good first issues

1. **A4 and A5 presets.** Accept `a4` and `a5` in `parse_trim` (`src/inkready/geometry.py`) as 210×297 mm and 148×210 mm, converted to inches. Add a row to the trim table in the README and a test that the A4 page is 595.28×841.89 points with bleed off. Millimetres only need to be correct to 0.01 in.

2. **Gutter warning from page count.** Add `--pages N` to `batch`. When it is set, compare `--gutter` with the KDP minimum for that page count (0.375 in up to 150 pages, then 0.5, 0.625, 0.75, 0.875) and print one warning line if the gutter is smaller. Do not refuse to write the PDF: home printing is still valid. Table and source: [Set Trim Size, Bleed, and Margins](https://kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6).

3. **Outer-corner page numbers.** `--numbers outer` places the folio in the outside corner of the bottom margin, on the right for recto pages and the left for verso pages. Bottom-center stays the default. The number must remain inside the trim, never in the bleed. `compose_page` in `src/inkready/render.py` is the place.

4. **Smoother SVG curves.** `simplify_polylines` emits straight segments. Fit cubic Béziers through each polyline, keeping corners where the turn is sharp, and write `C` commands in `polylines_to_svg`. A petal should use a handful of curves instead of dozens of `L` segments. Add a test that a circle's SVG contains `C` and that the path still closes.

5. **`--quiet`.** `batch` and `convert` print one line per file. `--quiet` prints nothing on success and still prints errors to stderr. The library functions should stay silent either way.

6. **Parallel batch, stable order.** Convert images on a process pool (`concurrent.futures`), then assemble the PDF in natural filename order. One worker's failure should name the file and leave no partial PDF. A test with three tiny images is enough; do not assert timing.

## Larger, after those

- **Per-file mode in a book.** `batch` uses one mode for every file. A sidecar text file, or illustration-mode when the image is already near black-and-white, would let a mixed book be one command. `examples/render_outputs.py` does this by hand today.
- **Deskew.** A phone photo of a drawing is often rotated a degree or two. Detect the dominant line angle in illustration mode and rotate before thresholding.
- **Vector text and a real vector PDF.** Page numbers are rasterized with Hershey text. Embedding them as PDF text, and stroking the SVG paths into the page instead of a bitmap, would stay sharp above 300 DPI.
- **Colour-by-number.** Put a small number at the centroid of each large closed region, plus a legend. This needs regions, not only the cracks between them, and it is easy to make unreadable. Prototype on the garden sample before adding a flag.
- **Local preview UI.** A small browser page served from localhost, still with no upload to anywhere else. Not a hosted service.

## Explicitly out of scope

- Accounts, telemetry, and phone-home version checks.
- Calling a hosted model or downloading weights. The point of the tool is that a class set of photos never leaves the machine.
- Scraping stock photos or shipping someone else's pictures as samples.
