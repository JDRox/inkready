"""Command-line interface for ``inkready``."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from inkready import __version__
from inkready.errors import InkreadyError
from inkready.render import batch, convert

_EPILOG = """\
examples:
  inkready convert photo.jpg -o out/
  inkready convert sketch.png -o out/ --mode illustration --detail high
  inkready convert photo.jpg -o out/ --trim 6x9 --bleed --margin 0.5
  inkready batch pages/ -o book.pdf --blank-backs --trim 8.5x11
"""


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        if args.command == "convert":
            return _convert(args)
        if args.command == "batch":
            return _batch(args)
    except InkreadyError as exc:
        print(f"inkready: {exc}", file=sys.stderr)
        return 2
    parser.error(f"unknown command {args.command}")
    return 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="inkready",
        description=(
            "Turn photos and illustrations into print-ready colouring pages, "
            "entirely on your machine."
        ),
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"inkready {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    convert_parser = sub.add_parser(
        "convert",
        help="Convert one image to PNG, SVG, and an optional PDF page",
        description=(
            "Write a 300 DPI black-and-white PNG, a matching SVG, and a "
            "one-page PDF at the chosen trim."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    convert_parser.add_argument("input", help="Photo or drawing (JPEG, PNG, WEBP, TIFF, BMP)")
    convert_parser.add_argument(
        "-o",
        "--output",
        required=True,
        help="Directory for the PNG, SVG, and PDF",
    )
    _add_common(convert_parser)
    convert_parser.add_argument("--no-png", action="store_true", help="Do not write a PNG")
    convert_parser.add_argument("--no-svg", action="store_true", help="Do not write an SVG")
    convert_parser.add_argument("--no-pdf", action="store_true", help="Do not write a PDF page")

    batch_parser = sub.add_parser(
        "batch",
        help="Build a numbered multi-page PDF from a folder of images",
        description=(
            "Convert every image in a folder, in natural filename order, "
            "into one PDF. Blank backs make a single-sided colouring book."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    batch_parser.add_argument("input_dir", help="Folder of images (not searched recursively)")
    batch_parser.add_argument("-o", "--output", required=True, help="Output PDF path")
    _add_common(batch_parser)
    batch_parser.add_argument(
        "--blank-backs",
        action="store_true",
        help="Insert a blank verso after each colouring page",
    )
    batch_parser.add_argument(
        "--no-numbers",
        action="store_true",
        help="Do not print a page number in the bottom margin",
    )
    return parser


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--mode",
        choices=("photo", "illustration"),
        default="photo",
        help=(
            "photo: outlines of flattened regions. "
            "illustration: clean an existing drawing. Default: photo"
        ),
    )
    parser.add_argument(
        "--detail",
        choices=("low", "medium", "high"),
        default="medium",
        help="How many interior shapes to keep. Default: medium",
    )
    parser.add_argument(
        "--thickness",
        type=float,
        default=None,
        help=(
            "Line weight in points. Photo mode redraws outlines at this weight "
            "(default 2). Illustration mode thickens the cleaned ink by this "
            "diameter (default 0.6; 0 keeps the cleaned strokes)."
        ),
    )
    parser.add_argument(
        "--trim",
        default="8.5x11",
        help=(
            "Trim size: 8.5x11, 8.5x8.5, 6x9, letter, square, "
            "or WIDTHxHEIGHT in inches. Default: 8.5x11"
        ),
    )
    parser.add_argument(
        "--bleed",
        nargs="?",
        const=0.125,
        default=0.0,
        type=float,
        help=(
            "KDP-style bleed in inches (outside, top, and bottom; none on the gutter). "
            "Use --bleed for 0.125. Default: 0"
        ),
    )
    parser.add_argument(
        "--margin",
        type=float,
        default=0.5,
        help=(
            "Safe margin inside the trim, in inches, on the top, bottom, and outside. Default: 0.5"
        ),
    )
    parser.add_argument(
        "--gutter",
        type=float,
        default=None,
        help="Inside (gutter) margin in inches. Defaults to --margin. Raise it for long books.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help="Raster resolution. KDP interiors are 300. Default: 300",
    )


def _convert(args: argparse.Namespace) -> int:
    result = convert(
        args.input,
        args.output,
        mode=args.mode,
        detail=args.detail,
        thickness=args.thickness,
        trim=args.trim,
        bleed=args.bleed,
        margin=args.margin,
        gutter=args.gutter,
        dpi=args.dpi,
        png=not args.no_png,
        svg=not args.no_svg,
        pdf=not args.no_pdf,
    )
    if result.png_path is not None:
        print(
            f"wrote {result.png_path} ({result.width_px}x{result.height_px} px, {result.dpi} dpi)"
        )
    if result.svg_path is not None:
        print(f"wrote {result.svg_path}")
    if result.pdf_path is not None:
        print(
            f"wrote {result.pdf_path} ({result.page_width_in:.3f} x {result.page_height_in:.3f} in)"
        )
    return 0


def _batch(args: argparse.Namespace) -> int:
    result = batch(
        args.input_dir,
        args.output,
        mode=args.mode,
        detail=args.detail,
        thickness=args.thickness,
        trim=args.trim,
        bleed=args.bleed,
        margin=args.margin,
        gutter=args.gutter,
        dpi=args.dpi,
        blank_backs=args.blank_backs,
        page_numbers=not args.no_numbers,
    )
    backs = ", blank backs" if args.blank_backs else ""
    print(
        f"wrote {result.pdf_path} ({result.coloring_pages} colouring pages, "
        f"{result.pdf_pages} PDF pages{backs}, "
        f"{result.page_width_in:.3f} x {result.page_height_in:.3f} in)"
    )
    return 0
