"""Glyph coverage, missing-glyph (tofu), encoding, and font-health auditor."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple
import unicodedata

from .parser import FontInfo
from .unicode_utils import classify_codepoints, detect_pua_codepoints, is_control_codepoint, is_pua_codepoint

TEXT_EXTENSIONS: Set[str] = {
    ".txt",
    ".md",
    ".html",
    ".htm",
    ".json",
    ".csv",
    ".tsv",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".css",
    ".py",
    ".xml",
    ".svg",
    ".yaml",
    ".yml",
}

_COMPLEX_SCRIPT_BLOCKS: Set[str] = {
    "Arabic",
    "Devanagari",
    "Bengali",
    "Gurmukhi",
    "Gujarati",
    "Oriya",
    "Tamil",
    "Telugu",
    "Kannada",
    "Malayalam",
    "Sinhala",
    "Thai",
    "Tibetan",
    "Myanmar",
    "Brahmic / Historic Scripts (SMP)",
}


@dataclass
class MissingGlyphFinding:
    codepoint: int
    hex_code: str
    char: str
    name: str
    occurrences: int
    sample_locations: List[str] = field(default_factory=list)


@dataclass
class FontHealthWarning:
    font_filename: str
    severity: str  # "warning" | "info"
    code: str
    message: str


@dataclass
class AuditReport:
    fonts_checked: List[str]
    files_scanned: int
    total_chars_checked: int
    unique_chars_checked: int
    covered_unique_chars: int
    missing_glyphs: List[MissingGlyphFinding] = field(default_factory=list)
    replacement_char_count: int = 0
    dotted_circle_count: int = 0
    pua_chars_in_text: List[str] = field(default_factory=list)
    font_warnings: List[FontHealthWarning] = field(default_factory=list)

    @property
    def has_failures(self) -> bool:
        return bool(self.missing_glyphs or self.replacement_char_count > 0)

    def to_dict(self) -> Dict[str, object]:
        return {
            "fonts_checked": self.fonts_checked,
            "files_scanned": self.files_scanned,
            "total_chars_checked": self.total_chars_checked,
            "unique_chars_checked": self.unique_chars_checked,
            "covered_unique_chars": self.covered_unique_chars,
            "coverage_pct": round(
                (self.covered_unique_chars / self.unique_chars_checked * 100.0)
                if self.unique_chars_checked
                else 100.0,
                2,
            ),
            "has_failures": self.has_failures,
            "replacement_char_count": self.replacement_char_count,
            "dotted_circle_count": self.dotted_circle_count,
            "pua_chars_in_text": self.pua_chars_in_text,
            "missing_glyphs": [asdict(m) for m in self.missing_glyphs],
            "font_warnings": [asdict(w) for w in self.font_warnings],
        }


def analyze_font_health(font: FontInfo) -> List[FontHealthWarning]:
    """Inspect a single FontInfo for common web-rendering pitfalls."""
    warnings: List[FontHealthWarning] = []

    if font.file_size_bytes > 350_000 and font.sfnt_flavor in ("truetype", "opentype"):
        kb = round(font.file_size_bytes / 1024)
        warnings.append(
            FontHealthWarning(
                font_filename=font.filename,
                severity="warning",
                code="UNCOMPRESSED_LARGE_FONT",
                message=f"{font.filename} is {kb} KB uncompressed {font.sfnt_flavor}. Convert to WOFF2 for faster mobile loads.",
            )
        )

    if "OS/2" not in font.tables:
        warnings.append(
            FontHealthWarning(
                font_filename=font.filename,
                severity="warning",
                code="MISSING_OS2_TABLE",
                message="Font lacks an OS/2 metrics table; fallback metric overrides will fall back to hhea/defaults.",
            )
        )

    pua_in_font = detect_pua_codepoints(font.codepoints)
    if pua_in_font:
        warnings.append(
            FontHealthWarning(
                font_filename=font.filename,
                severity="info",
                code="CONTAINS_PUA_GLYPHS",
                message=f"Font maps {len(pua_in_font)} Private Use Area (PUA) codepoints; PUA text will render as boxes on devices without this exact font.",
            )
        )

    blocks = {str(item["block"]) for item in classify_codepoints(font.codepoints)}
    complex_blocks = sorted(blocks & _COMPLEX_SCRIPT_BLOCKS)
    if complex_blocks and not font.has_shaping_tables:
        warnings.append(
            FontHealthWarning(
                font_filename=font.filename,
                severity="warning",
                code="MISSING_OPENTYPE_SHAPING",
                message=f"Font covers complex script(s) ({', '.join(complex_blocks)}) but has no GSUB/GPOS shaping tables.",
            )
        )

    return warnings


def audit_sources(
    fonts: Sequence[FontInfo],
    *,
    text: Optional[str] = None,
    paths: Optional[Sequence[str | Path]] = None,
    ignore_ascii: bool = False,
) -> AuditReport:
    """Audit text or files/directories against the union of provided fonts."""
    combined_cps: Set[int] = set()
    font_warnings: List[FontHealthWarning] = []
    for f in fonts:
        combined_cps.update(f.codepoints)
        font_warnings.extend(analyze_font_health(f))

    files_to_scan: List[Tuple[str, str]] = []
    if text is not None:
        files_to_scan.append(("<inline-text>", text))

    for raw_path in paths or ():
        p = Path(raw_path)
        if p.is_file():
            content = p.read_text(encoding="utf-8", errors="replace")
            files_to_scan.append((str(p), content))
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in TEXT_EXTENSIONS:
                    if ".git" in child.parts or "node_modules" in child.parts or "dist" in child.parts:
                        continue
                    content = child.read_text(encoding="utf-8", errors="replace")
                    files_to_scan.append((str(child), content))

    total_chars = 0
    unique_cps: Set[int] = set()
    missing_counts: Dict[int, int] = {}
    missing_locs: Dict[int, List[str]] = {}
    replacement_count = 0
    dotted_circle_count = 0
    pua_found: Set[int] = set()

    for label, content in files_to_scan:
        for line_no, line in enumerate(content.splitlines(), start=1):
            for ch in line:
                cp = ord(ch)
                if is_control_codepoint(cp) or ch.isspace():
                    continue
                if ignore_ascii and cp < 128:
                    continue
                total_chars += 1
                unique_cps.add(cp)

                if cp == 0xFFFD:
                    replacement_count += 1
                elif cp == 0x25CC:
                    dotted_circle_count += 1

                if is_pua_codepoint(cp):
                    pua_found.add(cp)

                if cp not in combined_cps:
                    missing_counts[cp] = missing_counts.get(cp, 0) + 1
                    locs = missing_locs.setdefault(cp, [])
                    loc = f"{label}:{line_no}"
                    if loc not in locs and len(locs) < 5:
                        locs.append(loc)

    findings: List[MissingGlyphFinding] = []
    for cp, count in sorted(missing_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        ch = chr(cp)
        findings.append(
            MissingGlyphFinding(
                codepoint=cp,
                hex_code=f"U+{cp:04X}",
                char=ch,
                name=unicodedata.name(ch, "<unknown>"),
                occurrences=count,
                sample_locations=missing_locs.get(cp, []),
            )
        )

    return AuditReport(
        fonts_checked=[f.filename for f in fonts],
        files_scanned=len(files_to_scan),
        total_chars_checked=total_chars,
        unique_chars_checked=len(unique_cps),
        covered_unique_chars=len(unique_cps) - len(missing_counts),
        missing_glyphs=findings,
        replacement_char_count=replacement_count,
        dotted_circle_count=dotted_circle_count,
        pua_chars_in_text=[f"U+{cp:04X}" for cp in sorted(pua_found)],
        font_warnings=font_warnings,
    )
