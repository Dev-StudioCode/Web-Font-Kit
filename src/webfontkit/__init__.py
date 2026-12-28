"""Web Font Kit — universal web font packaging, auditing, and verification."""

__version__ = "0.1.0"

from .audit import AuditReport, audit_sources
from .builder import BuildResult, build_kit
from .metrics import FallbackMetrics, compute_fallback_metrics
from .parser import FontInfo, FontParseError, VariableAxis, inspect_font
from .server import serve_kit

__all__ = [
    "__version__",
    "AuditReport",
    "BuildResult",
    "FallbackMetrics",
    "FontInfo",
    "FontParseError",
    "VariableAxis",
    "audit_sources",
    "build_kit",
    "compute_fallback_metrics",
    "inspect_font",
    "serve_kit",
]
