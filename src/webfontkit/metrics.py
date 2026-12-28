"""Zero-CLS fallback font metric calculator for CSS @font-face overrides."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict

from .parser import FontInfo

# Reference normalized average character widths (xAvgCharWidth / unitsPerEm)
# for standard cross-platform local fallback fonts.
_SYSTEM_FALLBACK_WIDTH_RATIOS: Dict[str, float] = {
    "Arial": 0.441,
    "Times New Roman": 0.415,
    "Courier New": 0.600,
    "Roboto": 0.460,
    "Segoe UI": 0.465,
}


@dataclass
class FallbackMetrics:
    """CSS @font-face descriptor overrides to match fallback font dimensions."""

    base_local_font: str
    size_adjust_pct: float
    ascent_override_pct: float
    descent_override_pct: float
    line_gap_override_pct: float

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)

    def to_css_declarations(self) -> str:
        lines = [
            f"  size-adjust: {self.size_adjust_pct:.2f}%;",
            f"  ascent-override: {self.ascent_override_pct:.2f}%;",
            f"  descent-override: {self.descent_override_pct:.2f}%;",
            f"  line-gap-override: {self.line_gap_override_pct:.2f}%;",
        ]
        return "\n".join(lines)


def compute_fallback_metrics(
    font: FontInfo,
    *,
    fallback_category: str = "sans-serif",
) -> FallbackMetrics:
    """Calculate CSS size-adjust and vertical metric overrides to minimize layout shift."""
    if fallback_category == "serif":
        local_name = "Times New Roman"
    elif fallback_category == "monospace":
        local_name = "Courier New"
    else:
        local_name = "Arial"

    upem = max(font.units_per_em, 1)

    # Prefer OS/2 typographic metrics, falling back to hhea, then win metrics.
    ascent = font.typo_ascent
    descent = font.typo_descent
    line_gap = font.typo_line_gap

    if ascent is None or descent is None:
        ascent = font.hhea_ascent if font.hhea_ascent is not None else (font.win_ascent or int(upem * 0.8))
        descent = font.hhea_descent if font.hhea_descent is not None else -(font.win_descent or int(upem * 0.2))
        line_gap = font.hhea_line_gap if font.hhea_line_gap is not None else 0

    if line_gap is None:
        line_gap = 0

    size_adjust = 1.0
    if font.avg_char_width and font.avg_char_width > 0:
        ref_ratio = _SYSTEM_FALLBACK_WIDTH_RATIOS.get(local_name, 0.441)
        font_ratio = font.avg_char_width / upem
        if ref_ratio > 0 and font_ratio > 0:
            raw_adjust = font_ratio / ref_ratio
            size_adjust = max(0.60, min(1.50, raw_adjust))

    ascent_pct = (max(0, ascent) / (upem * size_adjust)) * 100.0
    descent_pct = (abs(descent) / (upem * size_adjust)) * 100.0
    line_gap_pct = (max(0, line_gap) / (upem * size_adjust)) * 100.0

    return FallbackMetrics(
        base_local_font=local_name,
        size_adjust_pct=round(size_adjust * 100.0, 2),
        ascent_override_pct=round(ascent_pct, 2),
        descent_override_pct=round(descent_pct, 2),
        line_gap_override_pct=round(line_gap_pct, 2),
    )
