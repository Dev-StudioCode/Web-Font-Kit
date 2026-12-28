"""Unicode block classification, PUA detection, and CSS unicode-range utilities."""

from __future__ import annotations

from collections import Counter
import re
from typing import Dict, Iterable, List, Optional, Set, Tuple

# Curated major Unicode blocks (BMP + SMP) for human-readable font coverage summaries.
_UNICODE_BLOCKS: List[Tuple[int, int, str]] = [
    (0x0020, 0x007F, "Basic Latin"),
    (0x0080, 0x00FF, "Latin-1 Supplement"),
    (0x0100, 0x017F, "Latin Extended-A"),
    (0x0180, 0x024F, "Latin Extended-B"),
    (0x0250, 0x02AF, "IPA Extensions"),
    (0x0300, 0x036F, "Combining Diacritical Marks"),
    (0x0370, 0x03FF, "Greek and Coptic"),
    (0x0400, 0x04FF, "Cyrillic"),
    (0x0590, 0x05FF, "Hebrew"),
    (0x0600, 0x06FF, "Arabic"),
    (0x0900, 0x097F, "Devanagari"),
    (0x0980, 0x09FF, "Bengali"),
    (0x0A00, 0x0A7F, "Gurmukhi"),
    (0x0A80, 0x0AFF, "Gujarati"),
    (0x0B00, 0x0B7F, "Oriya"),
    (0x0B80, 0x0BFF, "Tamil"),
    (0x0C00, 0x0C7F, "Telugu"),
    (0x0C80, 0x0CFF, "Kannada"),
    (0x0D00, 0x0D7F, "Malayalam"),
    (0x0D80, 0x0DFF, "Sinhala"),
    (0x0E00, 0x0E7F, "Thai"),
    (0x0F00, 0x0FFF, "Tibetan"),
    (0x1000, 0x109F, "Myanmar"),
    (0x1100, 0x11FF, "Hangul Jamo"),
    (0x1E00, 0x1EFF, "Latin Extended Additional"),
    (0x2000, 0x206F, "General Punctuation"),
    (0x20A0, 0x20CF, "Currency Symbols"),
    (0x2190, 0x21FF, "Arrows"),
    (0x2200, 0x22FF, "Mathematical Operators"),
    (0x2500, 0x257F, "Box Drawing"),
    (0x25A0, 0x25FF, "Geometric Shapes"),
    (0x2600, 0x26FF, "Miscellaneous Symbols"),
    (0x2700, 0x27BF, "Dingbats"),
    (0x3000, 0x303F, "CJK Symbols and Punctuation"),
    (0x3040, 0x309F, "Hiragana"),
    (0x30A0, 0x30FF, "Katakana"),
    (0x4E00, 0x9FFF, "CJK Unified Ideographs"),
    (0xAC00, 0xD7AF, "Hangul Syllables"),
    (0xE000, 0xF8FF, "Private Use Area (BMP)"),
    (0xFE00, 0xFE0F, "Variation Selectors"),
    (0x11000, 0x113FF, "Brahmic / Historic Scripts (SMP)"),
    (0x1F300, 0x1F5FF, "Misc Symbols and Pictographs"),
    (0x1F600, 0x1F64F, "Emoticons"),
    (0x1F680, 0x1F6FF, "Transport and Map Symbols"),
    (0x1F900, 0x1F9FF, "Supplemental Symbols and Pictographs"),
    (0xF0000, 0xFFFFD, "Supplementary Private Use Area-A"),
    (0x100000, 0x10FFFD, "Supplementary Private Use Area-B"),
]


def is_control_codepoint(cp: int) -> bool:
    return (0x0000 <= cp <= 0x001F) or (0x007F <= cp <= 0x009F)


def is_pua_codepoint(cp: int) -> bool:
    return (
        (0xE000 <= cp <= 0xF8FF)
        or (0xF0000 <= cp <= 0xFFFFD)
        or (0x100000 <= cp <= 0x10FFFD)
    )


def detect_pua_codepoints(codepoints: Iterable[int]) -> List[int]:
    return sorted(cp for cp in codepoints if is_pua_codepoint(cp))


def compact_codepoint_ranges(
    codepoints: Iterable[int],
    *,
    exclude_controls: bool = True,
    max_ranges: Optional[int] = None,
) -> List[Tuple[int, int]]:
    """Convert codepoints into sorted, merged inclusive (start, end) ranges."""
    cps = sorted(
        {
            cp
            for cp in codepoints
            if 0 <= cp <= 0x10FFFF and not (exclude_controls and is_control_codepoint(cp))
        }
    )
    if not cps:
        return []

    ranges: List[Tuple[int, int]] = []
    start = prev = cps[0]
    for cp in cps[1:]:
        if cp == prev + 1:
            prev = cp
        else:
            ranges.append((start, prev))
            start = prev = cp
    ranges.append((start, prev))

    # If a font has hundreds of fragmented ranges, merge only tiny gaps so CSS stays compact.
    if max_ranges is not None and len(ranges) > max_ranges:
        gap = 1
        while len(ranges) > max_ranges and gap <= 16:
            merged: List[Tuple[int, int]] = [ranges[0]]
            for s, e in ranges[1:]:
                ps, pe = merged[-1]
                if s - pe - 1 <= gap:
                    merged[-1] = (ps, e)
                else:
                    merged.append((s, e))
            ranges = merged
            gap *= 2

    return ranges


def format_unicode_range(
    codepoints: Iterable[int],
    *,
    exclude_controls: bool = True,
    max_ranges: Optional[int] = 120,
) -> str:
    """Format codepoints into a valid CSS @font-face unicode-range string."""
    ranges = compact_codepoint_ranges(
        codepoints, exclude_controls=exclude_controls, max_ranges=max_ranges
    )
    parts: List[str] = []
    for start, end in ranges:
        if start == end:
            parts.append(f"U+{start:04X}")
        else:
            parts.append(f"U+{start:04X}-{end:04X}")
    return ", ".join(parts)


def block_name_for_codepoint(cp: int) -> str:
    for start, end, name in _UNICODE_BLOCKS:
        if start <= cp <= end:
            return name
    if cp <= 0xFFFF:
        return "Other BMP"
    return "Other Non-BMP (SMP/SIP)"


def classify_codepoints(codepoints: Iterable[int]) -> List[Dict[str, object]]:
    """Return sorted summary of Unicode blocks covered by the given codepoints."""
    counts: Counter[str] = Counter()
    for cp in codepoints:
        if is_control_codepoint(cp):
            continue
        counts[block_name_for_codepoint(cp)] += 1
    return [
        {"block": name, "count": count}
        for name, count in counts.most_common()
    ]


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return slug or "custom-font"
