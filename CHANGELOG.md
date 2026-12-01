# Changelog

All notable changes to inkready are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-01

First release.

- `inkready convert` writes a 300 DPI black-and-white PNG, a matching SVG, and a one-page PDF.
- `inkready batch` builds a numbered multi-page PDF, with optional blank backs.
- Photo mode flattens a picture into regions and strokes the boundaries at a chosen point size.
- Illustration mode cleans an existing drawing: paper flattening, speckle removal, gap closing, optional thickening.
- Trim presets `8.5x11`, `8.5x8.5`, and `6x9`, plus any custom `WIDTHxHEIGHT` in inches.
- Optional KDP-style bleed (outside, top, and bottom only) and separate gutter and outside margins.
- Python API: `convert`, `batch`, and `render_line_art`.
