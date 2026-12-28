"""Command-line interface for Web Font Kit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import List, Optional, Sequence

from . import __version__
from .audit import analyze_font_health, audit_sources
from .builder import build_kit, collect_font_files
from .converter import woff2_supported
from .lab import write_lab_html
from .metrics import compute_fallback_metrics
from .parser import FontParseError, inspect_font
from .server import serve_kit
from .unicode_utils import classify_codepoints, format_unicode_range


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="webfontkit",
        description="Universal web font inspector, tofu/glyph auditor, zero-CLS CSS builder, and cross-device lab.",
    )
    parser.add_argument("--version", action="version", version=f"webfontkit {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # inspect
    p_inspect = sub.add_parser("inspect", help="Inspect TTF/OTF/WOFF2 metadata, Unicode blocks, and OpenType features.")
    p_inspect.add_argument("fonts", nargs="+", help="Font file(s) or directory.")
    p_inspect.add_argument("--json", action="store_true", help="Output JSON.")

    # audit
    p_audit = sub.add_parser("audit", help="Audit files/directories/text for missing glyphs (tofu), PUA, and encoding issues.")
    p_audit.add_argument("targets", nargs="*", help="Files or directories to scan.")
    p_audit.add_argument("-f", "--font", dest="fonts", action="append", required=True, help="Font file or directory (repeatable).")
    p_audit.add_argument("--text", help="Inline text string to audit instead of/in addition to files.")
    p_audit.add_argument("--ignore-ascii", action="store_true", help="Only audit non-ASCII characters.")
    p_audit.add_argument("--strict", action="store_true", help="Exit with code 2 if missing glyphs or replacement chars are found.")
    p_audit.add_argument("--json", action="store_true", help="Output JSON report.")

    # build
    p_build = sub.add_parser("build", help="Build drop-in CSS, WOFF2/TTF payload, CORS configs, and Tofu Lab.")
    p_build.add_argument("fonts", nargs="*", default=["fonts"], help="Font file(s) or directory (default: ./fonts).")
    p_build.add_argument("-o", "--out", default="dist", help="Output directory (default: dist).")
    p_build.add_argument("--display", default="swap", choices=["swap", "optional", "fallback", "block", "auto"], help="CSS font-display strategy.")
    p_build.add_argument("--fallback", default="sans-serif", choices=["sans-serif", "serif", "monospace"], help="System fallback category for CLS metric calibration.")
    p_build.add_argument("--no-unicode-range", action="store_true", help="Omit unicode-range from @font-face rules.")
    p_build.add_argument("--no-cls-fallback", action="store_true", help="Omit size-adjust/ascent-override fallback @font-face rules.")
    p_build.add_argument("--no-lab", action="store_true", help="Skip generating index.html Tofu & Rendering Lab.")
    p_build.add_argument("--subset-unicodes", help="Optional shaping-safe subset Unicode spec (requires fonttools).")
    p_build.add_argument("--subset-text", help="Optional text string to subset to (requires fonttools).")

    # serve
    p_serve = sub.add_parser("serve", help="Start a local CORS + font MIME-type server for desktop and mobile testing.")
    p_serve.add_argument("directory", nargs="?", default="dist", help="Directory to serve (default: dist).")
    p_serve.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0).")
    p_serve.add_argument("--port", type=int, default=8765, help="Port number (default: 8765).")

    return parser


def _cmd_inspect(args: argparse.Namespace) -> int:
    font_paths = collect_font_files(args.fonts)
    if not font_paths:
        print("Error: No .ttf, .otf, or .woff2 font files found.", file=sys.stderr)
        return 1

    results = []
    for p in font_paths:
        info = inspect_font(p)
        blocks = classify_codepoints(info.codepoints)
        metrics = compute_fallback_metrics(info)
        warnings = analyze_font_health(info)
        u_range = format_unicode_range(info.codepoints)
        if args.json:
            payload = info.to_summary_dict()
            payload["unicode_blocks"] = blocks
            payload["unicode_range"] = u_range
            payload["cls_metrics"] = metrics.to_dict()
            payload["warnings"] = [w.__dict__ for w in warnings]
            results.append(payload)
        else:
            print(f"=== {info.full_name} ({info.filename}) ===")
            print(f"  Format / Size : {info.sfnt_flavor} · {info.file_size_bytes / 1024:.1f} KB · {info.num_glyphs} glyphs")
            print(f"  CSS Weight    : {info.css_weight} | Style: {info.css_style} | Variable: {info.is_variable}")
            print(f"  Codepoints    : {len(info.codepoints)} mapped")
            if blocks:
                top_blocks = ", ".join(f"{b['block']} ({b['count']})" for b in blocks[:5])
                print(f"  Top Blocks    : {top_blocks}")
            if info.gsub_features or info.gpos_features:
                feats = sorted(set(info.gsub_features + info.gpos_features))
                print(f"  OpenType      : {', '.join(feats[:14])}")
            print(f"  CLS Metrics   : size-adjust {metrics.size_adjust_pct}% · ascent {metrics.ascent_override_pct}% · descent {metrics.descent_override_pct}%")
            for w in warnings:
                print(f"  [{w.severity.upper()}] {w.message}")
            print()

    if args.json:
        print(json.dumps(results, indent=2))
    return 0


def _cmd_audit(args: argparse.Namespace) -> int:
    font_paths = collect_font_files(args.fonts)
    if not font_paths:
        print("Error: No font files found for --font.", file=sys.stderr)
        return 1
    fonts = [inspect_font(p) for p in font_paths]
    if not args.targets and args.text is None:
        print("Error: Provide target files/directories or --text to audit.", file=sys.stderr)
        return 1

    report = audit_sources(
        fonts,
        text=args.text,
        paths=args.targets,
        ignore_ascii=args.ignore_ascii,
    )
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"Audited {report.files_scanned} source(s) against {', '.join(report.fonts_checked)}")
        print(
            f"Unique chars: {report.covered_unique_chars}/{report.unique_chars_checked} covered "
            f"({report.total_chars_checked} total chars scanned)"
        )
        if report.replacement_char_count:
            print(f"[FAIL] Found {report.replacement_char_count} U+FFFD replacement char(s) (corrupted UTF-8).")
        if report.dotted_circle_count:
            print(f"[WARN] Found {report.dotted_circle_count} U+25CC dotted circle char(s).")
        if report.pua_chars_in_text:
            print(f"[WARN] Found {len(report.pua_chars_in_text)} Private Use Area codepoints in text: {', '.join(report.pua_chars_in_text[:10])}")
        if report.missing_glyphs:
            print(f"[FAIL] {len(report.missing_glyphs)} missing glyph(s) would render as tofu boxes:")
            for m in report.missing_glyphs[:20]:
                locs = ", ".join(m.sample_locations[:2])
                print(f"  - {m.hex_code} ({m.name}) x{m.occurrences} [{locs}]")
        else:
            print("[OK] Zero missing glyphs detected.")
        for w in report.font_warnings:
            print(f"[{w.severity.upper()}] {w.font_filename}: {w.message}")

    if args.strict and report.has_failures:
        return 2
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    result = build_kit(
        args.fonts,
        output_dir=args.out,
        font_display=args.display,
        use_unicode_range=not args.no_unicode_range,
        include_cls_fallback=not args.no_cls_fallback,
        fallback_category=args.fallback,
        subset_unicodes=args.subset_unicodes,
        subset_text=args.subset_text,
        lab_renderer=None if args.no_lab else write_lab_html,
    )
    print(f"Built Web Font Kit in: {result.output_dir.resolve()}")
    print(f"  CSS     : {result.css_path}")
    print(f"  Manifest: {result.manifest_path}")
    print(f"  CORS    : {result.cors_dir}")
    if result.lab_path:
        print(f"  Lab UI  : {result.lab_path}")
    for rec in result.fonts:
        payload = rec.woff2_file or rec.fallback_file or "none"
        print(f"  - {rec.source_family} ({rec.subfamily}): {rec.codepoint_count} codepoints -> {payload}")
    if not woff2_supported():
        print("Tip: Install optional 'fonttools' + 'brotli' for automatic WOFF2 compression (40-60% smaller files).")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    serve_kit(args.directory, host=args.host, port=args.port)
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            return _cmd_inspect(args)
        if args.command == "audit":
            return _cmd_audit(args)
        if args.command == "build":
            return _cmd_build(args)
        if args.command == "serve":
            return _cmd_serve(args)
    except (FontParseError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
