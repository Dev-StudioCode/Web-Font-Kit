"""Production Web Font Kit builder: generates CSS, manifest, font files, and CORS configs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

from .audit import analyze_font_health
from .converter import ConversionResult, package_font_files
from .metrics import FallbackMetrics, compute_fallback_metrics
from .parser import FontInfo, inspect_font
from .unicode_utils import classify_codepoints, format_unicode_range, slugify

SUPPORTED_FONT_EXTENSIONS = {".ttf", ".otf", ".woff2"}


@dataclass
class PackagedFontRecord:
    slug: str
    web_family: str
    fallback_family: str
    source_family: str
    subfamily: str
    css_weight: str
    css_style: str
    is_variable: bool
    unicode_range: str
    codepoint_count: int
    unicode_blocks: List[Dict[str, object]]
    gsub_features: List[str]
    gpos_features: List[str]
    woff2_file: Optional[str]
    woff2_bytes: Optional[int]
    fallback_file: Optional[str]
    fallback_bytes: Optional[int]
    fallback_format: Optional[str]
    metrics: Dict[str, object]
    warnings: List[Dict[str, object]]
    sample_codepoints: List[int]


@dataclass
class BuildResult:
    output_dir: Path
    css_path: Path
    manifest_path: Path
    cors_dir: Path
    lab_path: Optional[Path]
    fonts: List[PackagedFontRecord] = field(default_factory=list)


def collect_font_files(inputs: Sequence[str | Path]) -> List[Path]:
    """Expand files and directories into sorted font file paths."""
    found: List[Path] = []
    seen: set[Path] = set()
    for raw in inputs:
        p = Path(raw)
        if p.is_file() and p.suffix.lower() in SUPPORTED_FONT_EXTENSIONS:
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(rp)
        elif p.is_dir():
            for child in sorted(p.iterdir()):
                if child.is_file() and child.suffix.lower() in SUPPORTED_FONT_EXTENSIONS:
                    rp = child.resolve()
                    if rp not in seen:
                        seen.add(rp)
                        found.append(rp)
    return found


def build_kit(
    font_inputs: Sequence[str | Path],
    output_dir: str | Path = "dist",
    *,
    font_display: str = "swap",
    use_unicode_range: bool = True,
    include_cls_fallback: bool = True,
    fallback_category: str = "sans-serif",
    subset_unicodes: Optional[str] = None,
    subset_text: Optional[str] = None,
    keep_fallback: bool = True,
    lab_renderer: Optional[Callable[[Path, Dict[str, object]], Path]] = None,
) -> BuildResult:
    """Build a self-contained, drop-in Web Font Kit in output_dir."""
    font_paths = collect_font_files(font_inputs)
    if not font_paths:
        raise FileNotFoundError(
            "No .ttf, .otf, or .woff2 font files found in the specified input(s)."
        )

    out = Path(output_dir)
    fonts_dir = out / "fonts"
    cors_dir = out / "cors"
    out.mkdir(parents=True, exist_ok=True)
    fonts_dir.mkdir(parents=True, exist_ok=True)
    cors_dir.mkdir(parents=True, exist_ok=True)

    records: List[PackagedFontRecord] = []
    used_stems: set[str] = set()

    for font_path in font_paths:
        info = inspect_font(font_path)
        base_stem = slugify(f"{info.family}-{info.subfamily}")
        stem = base_stem
        counter = 2
        while stem in used_stems:
            stem = f"{base_stem}-{counter}"
            counter += 1
        used_stems.add(stem)

        conv: ConversionResult = package_font_files(
            font_path,
            fonts_dir,
            stem,
            subset_unicodes=subset_unicodes,
            subset_text=subset_text,
            keep_fallback=keep_fallback,
        )

        # Re-inspect packaged output if subsetting changed coverage
        active_info = info
        if conv.subset_applied and conv.woff2_path:
            try:
                active_info = inspect_font(conv.woff2_path)
            except Exception:
                active_info = info

        u_range = format_unicode_range(active_info.codepoints) if use_unicode_range else ""
        cls_metrics: FallbackMetrics = compute_fallback_metrics(
            active_info, fallback_category=fallback_category
        )
        warnings = [asdict(w) for w in analyze_font_health(info)]

        fb_fmt: Optional[str] = None
        if conv.fallback_path:
            ext = conv.fallback_path.suffix.lower()
            fb_fmt = "opentype" if ext == ".otf" else "truetype"

        sample_cps = [cp for cp in sorted(active_info.codepoints) if cp >= 0x20][:64]

        records.append(
            PackagedFontRecord(
                slug=stem,
                web_family=f"WFK {info.family}",
                fallback_family=f"WFK {info.family} Fallback",
                source_family=info.family,
                subfamily=info.subfamily,
                css_weight=info.css_weight,
                css_style=info.css_style,
                is_variable=info.is_variable,
                unicode_range=u_range,
                codepoint_count=len(active_info.codepoints),
                unicode_blocks=classify_codepoints(active_info.codepoints)[:12],
                gsub_features=info.gsub_features,
                gpos_features=info.gpos_features,
                woff2_file=f"fonts/{conv.woff2_path.name}" if conv.woff2_path else None,
                woff2_bytes=conv.woff2_path.stat().st_size if conv.woff2_path else None,
                fallback_file=f"fonts/{conv.fallback_path.name}" if conv.fallback_path else None,
                fallback_bytes=conv.fallback_path.stat().st_size if conv.fallback_path else None,
                fallback_format=fb_fmt,
                metrics=cls_metrics.to_dict(),
                warnings=warnings,
                sample_codepoints=sample_cps,
            )
        )

    css_text = _render_css(
        records,
        font_display=font_display,
        include_cls_fallback=include_cls_fallback,
        fallback_category=fallback_category,
    )
    css_path = out / "webfontkit.css"
    css_path.write_text(css_text, encoding="utf-8")

    manifest_data: Dict[str, object] = {
        "schema": "webfontkit/v1",
        "font_display": font_display,
        "fallback_category": fallback_category,
        "css_file": "webfontkit.css",
        "fonts": [asdict(r) for r in records],
    }
    manifest_path = out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")

    _write_cors_configs(cors_dir)

    lab_path = lab_renderer(out, manifest_data) if lab_renderer else None

    return BuildResult(
        output_dir=out,
        css_path=css_path,
        manifest_path=manifest_path,
        cors_dir=cors_dir,
        lab_path=lab_path,
        fonts=records,
    )


def _render_css(
    records: List[PackagedFontRecord],
    *,
    font_display: str,
    include_cls_fallback: bool,
    fallback_category: str,
) -> str:
    lines: List[str] = [
        "/*!",
        " * Generated by Web Font Kit (webfontkit)",
        " * Drop-in cross-browser @font-face rules with unicode-range isolation & zero-CLS fallbacks.",
        " */",
        "",
    ]

    seen_fallbacks: set[str] = set()
    unique_web_families: List[str] = []
    unique_fb_families: List[str] = []

    for rec in records:
        if rec.web_family not in unique_web_families:
            unique_web_families.append(rec.web_family)
        if rec.fallback_family not in unique_fb_families:
            unique_fb_families.append(rec.fallback_family)

        src_parts: List[str] = []
        if rec.woff2_file:
            src_parts.append(f'url("./{rec.woff2_file}") format("woff2")')
        if rec.fallback_file and rec.fallback_format:
            src_parts.append(f'url("./{rec.fallback_file}") format("{rec.fallback_format}")')

        lines.append(f"/* {rec.source_family} ({rec.subfamily}) — {rec.codepoint_count} codepoints */")
        lines.append("@font-face {")
        lines.append(f'  font-family: "{rec.web_family}";')
        lines.append(f"  src: {', '.join(src_parts)};")
        lines.append(f"  font-style: {rec.css_style};")
        lines.append(f"  font-weight: {rec.css_weight};")
        lines.append(f"  font-display: {font_display};")
        if rec.unicode_range:
            lines.append(f"  unicode-range: {rec.unicode_range};")
        lines.append("}")
        lines.append("")

        if include_cls_fallback and rec.fallback_family not in seen_fallbacks:
            seen_fallbacks.add(rec.fallback_family)
            m = rec.metrics
            lines.append(f"@font-face {{")
            lines.append(f'  font-family: "{rec.fallback_family}";')
            lines.append(f'  src: local("{m["base_local_font"]}");')
            lines.append(f"  size-adjust: {m['size_adjust_pct']:.2f}%;")
            lines.append(f"  ascent-override: {m['ascent_override_pct']:.2f}%;")
            lines.append(f"  descent-override: {m['descent_override_pct']:.2f}%;")
            lines.append(f"  line-gap-override: {m['line_gap_override_pct']:.2f}%;")
            lines.append("}")
            lines.append("")

    quoted_web = ", ".join(f'"{f}"' for f in unique_web_families)
    quoted_fb = ", ".join(f'"{f}"' for f in unique_fb_families) if include_cls_fallback else ""
    stack = ", ".join(part for part in (quoted_web, quoted_fb, fallback_category) if part)

    lines.append(":root {")
    lines.append(f"  --wfk-stack: {stack};")
    for rec in records:
        lines.append(
            f'  --wfk-{rec.slug}: "{rec.web_family}", "{rec.fallback_family}", {fallback_category};'
        )
    lines.append("}")
    lines.append("")
    lines.append(".wfk-text {")
    lines.append("  font-family: var(--wfk-stack);")
    lines.append("}")
    for rec in records:
        lines.append(f".wfk-{rec.slug} {{")
        lines.append(f"  font-family: var(--wfk-{rec.slug});")
        lines.append("}")
    lines.append("")

    return "\n".join(lines)


def _write_cors_configs(cors_dir: Path) -> None:
    (cors_dir / "_headers").write_text(
        "# Cloudflare Pages / Netlify font CORS & caching headers\n"
        "/fonts/*\n"
        "  Access-Control-Allow-Origin: *\n"
        "  Access-Control-Allow-Methods: GET, HEAD, OPTIONS\n"
        "  Cache-Control: public, max-age=31536000, immutable\n",
        encoding="utf-8",
    )

    vercel_headers = {
        "headers": [
            {
                "source": "/fonts/(.*)",
                "headers": [
                    {"key": "Access-Control-Allow-Origin", "value": "*"},
                    {
                        "key": "Cache-Control",
                        "value": "public, max-age=31536000, immutable",
                    },
                ],
            }
        ]
    }
    (cors_dir / "vercel.headers.json").write_text(
        json.dumps(vercel_headers, indent=2) + "\n", encoding="utf-8"
    )

    (cors_dir / "nginx-fonts.conf").write_text(
        "# Include inside your Nginx server {} block\n"
        "location ~* \\.(woff2|woff|ttf|otf)$ {\n"
        "    add_header Access-Control-Allow-Origin \"*\" always;\n"
        "    add_header Cache-Control \"public, max-age=31536000, immutable\";\n"
        "    types {\n"
        "        font/woff2 woff2;\n"
        "        font/woff  woff;\n"
        "        font/ttf   ttf;\n"
        "        font/otf   otf;\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
