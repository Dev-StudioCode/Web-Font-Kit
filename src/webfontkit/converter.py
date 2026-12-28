"""Optional WOFF2 compression and shaping-safe subsetting powered by fontTools + brotli."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
from typing import Optional


@dataclass
class ConversionResult:
    source_path: Path
    fallback_path: Optional[Path]
    woff2_path: Optional[Path]
    woff2_created: bool
    subset_applied: bool
    note: str = ""


def woff2_supported() -> bool:
    """Return True if fontTools and brotli are installed for WOFF2 encoding."""
    try:
        import brotli  # noqa: F401
        import fontTools.ttLib  # noqa: F401

        return True
    except ImportError:
        return False


def package_font_files(
    source_path: Path,
    dest_dir: Path,
    output_stem: str,
    *,
    subset_unicodes: Optional[str] = None,
    subset_text: Optional[str] = None,
    keep_fallback: bool = True,
) -> ConversionResult:
    """Copy fallback TTF/OTF and generate shaping-safe WOFF2 when supported."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    ext = source_path.suffix.lower()
    fallback_dest = dest_dir / f"{output_stem}{ext}"
    woff2_dest = dest_dir / f"{output_stem}.woff2"

    if ext == ".woff2":
        shutil.copy2(source_path, woff2_dest)
        return ConversionResult(
            source_path=source_path,
            fallback_path=None,
            woff2_path=woff2_dest,
            woff2_created=True,
            subset_applied=False,
            note="Source is already WOFF2.",
        )

    if keep_fallback:
        shutil.copy2(source_path, fallback_dest)
    else:
        fallback_dest = None

    if not woff2_supported():
        return ConversionResult(
            source_path=source_path,
            fallback_path=fallback_dest,
            woff2_path=None,
            woff2_created=False,
            subset_applied=False,
            note="WOFF2 skipped (install optional deps: pip install fonttools brotli).",
        )

    from fontTools import subset as ft_subset  # type: ignore
    from fontTools.ttLib import TTFont  # type: ignore

    if subset_unicodes or subset_text:
        options = ft_subset.Options()
        # Preserve ALL GSUB/GPOS shaping features & scripts so ligatures and complex scripts never break.
        options.layout_features = ["*"]
        options.layout_scripts = ["*"]
        options.notdef_glyph = True
        options.notdef_outline = True
        options.recommended_glyphs = True
        options.flavor = "woff2"

        font = ft_subset.load_font(str(source_path), options)
        subsetter = ft_subset.Subsetter(options=options)
        unicodes = ft_subset.parse_unicodes(subset_unicodes) if subset_unicodes else []
        subsetter.populate(unicodes=unicodes, text=subset_text or "")
        subsetter.subset(font)
        ft_subset.save_font(font, str(woff2_dest), options)
        return ConversionResult(
            source_path=source_path,
            fallback_path=fallback_dest,
            woff2_path=woff2_dest,
            woff2_created=True,
            subset_applied=True,
            note="Generated shaping-safe subset WOFF2.",
        )

    tt = TTFont(str(source_path))
    tt.flavor = "woff2"
    tt.save(str(woff2_dest))
    return ConversionResult(
        source_path=source_path,
        fallback_path=fallback_dest,
        woff2_path=woff2_dest,
        woff2_created=True,
        subset_applied=False,
        note="Converted full font to WOFF2.",
    )
