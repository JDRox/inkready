"""Local colouring-page conversion for print.

``inkready`` turns a photo or an existing drawing into black-and-white line
art, an SVG of those outlines, and a PDF sized for a book trim. Nothing is
uploaded and no model is downloaded.
"""

from inkready.errors import InkreadyError
from inkready.geometry import PRESET_TRIMS, Trim, parse_trim
from inkready.render import (
    BatchResult,
    ConvertResult,
    LineArt,
    batch,
    convert,
    render_line_art,
)

__version__ = "0.1.0"

__all__ = [
    "BatchResult",
    "ConvertResult",
    "InkreadyError",
    "LineArt",
    "PRESET_TRIMS",
    "Trim",
    "__version__",
    "batch",
    "convert",
    "parse_trim",
    "render_line_art",
]
