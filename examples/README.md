# Examples

`inputs/` holds original pictures drawn for this repository (PIL drawings plus a little grain). No third-party photograph is included. They are published under the same MIT licence as the rest of the project.

`outputs/` is what inkready 0.1.0 writes from those inputs: medium detail, 300 DPI, US Letter trim, 0.5 in margin, no bleed. `sample-book.pdf` is the three pages in order (garden, cat, flower sketch), each followed by a blank back, with colouring-page numbers. The flower is run in illustration mode; the other two are photos. `batch` itself uses one mode for the whole folder, which is why the book is built from the library in `render_outputs.py`.

Regenerate both directories from a checkout:

```bash
python examples/generate_inputs.py
python examples/render_outputs.py
```

The outputs currently in git were produced with Python 3.12, Pillow 13.0.0, opencv-python-headless 5.1.0, and numpy 2.5.5. Another OpenCV release can move a line by a pixel. Look at the pages, do not diff them bit for bit.
