"""Web Font Kit — universal web font packaging, auditing, and verification."""

__version__ = "0.1.0"

from .parser import FontInfo, FontParseError, VariableAxis, inspect_font

__all__ = [
    "__version__",
    "FontInfo",
    "FontParseError",
    "VariableAxis",
    "inspect_font",
]
