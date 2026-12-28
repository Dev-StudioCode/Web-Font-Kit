"""End-to-end unit tests for Web Font Kit using synthetic SFNT font binaries."""

from __future__ import annotations

import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from webfontkit.audit import audit_sources  # noqa: E402
from webfontkit.builder import build_kit  # noqa: E402
from webfontkit.cli import main as cli_main  # noqa: E402
from webfontkit.lab import write_lab_html  # noqa: E402
from webfontkit.metrics import compute_fallback_metrics  # noqa: E402
from webfontkit.parser import inspect_font  # noqa: E402
from webfontkit.server import _CorsFontHandler  # noqa: E402
from webfontkit.unicode_utils import (  # noqa: E402
    classify_codepoints,
    detect_pua_codepoints,
    format_unicode_range,
)


def _pad4(data: bytes) -> bytes:
    rem = len(data) % 4
    return data if rem == 0 else data + b"\x00" * (4 - rem)


def build_synthetic_ttf(
    *,
    family: str = "Demo Sans",
    subfamily: str = "Regular",
    bmp_ranges: tuple[tuple[int, int], ...] = ((0x0020, 0x007E),),
    smp_ranges: tuple[tuple[int, int], ...] = ((0x1F600, 0x1F604),),
    variable_wght: tuple[float, float, float] | None = (100.0, 400.0, 900.0),
    gsub_features: tuple[str, ...] = ("liga", "calt"),
) -> bytes:
    """Construct a valid minimal SFNT/TrueType binary in memory for testing."""
    tables: dict[str, bytes] = {}

    # head (54 bytes, unitsPerEm=1000 at offset 18)
    head = bytearray(54)
    struct.pack_into(">I", head, 0, 0x00010000)
    struct.pack_into(">H", head, 18, 1000)
    tables["head"] = bytes(head)

    # maxp (6 bytes, numGlyphs=256)
    tables["maxp"] = struct.pack(">IH", 0x00005000, 256)

    # hhea (36 bytes, ascent=800, descent=-200, lineGap=100)
    hhea = bytearray(36)
    struct.pack_into(">Ihhh", hhea, 0, 0x00010000, 800, -200, 100)
    tables["hhea"] = bytes(hhea)

    # OS/2 (96 bytes, version=4, avgCharWidth=485, weight=400)
    os2 = bytearray(96)
    struct.pack_into(">HhH", os2, 0, 4, 485, 400)
    struct.pack_into(">H", os2, 62, 0x0040)  # REGULAR
    struct.pack_into(">hhhHH", os2, 68, 820, -210, 90, 950, 250)
    struct.pack_into(">hh", os2, 86, 520, 720)
    tables["OS/2"] = bytes(os2)

    # name table (Windows UTF-16BE English records for IDs 1, 2, 4)
    records = [
        (1, family),
        (2, subfamily),
        (4, f"{family} {subfamily}".strip()),
    ]
    string_blob = bytearray()
    name_records = bytearray()
    for nid, text in records:
        encoded = text.encode("utf-16-be")
        name_records += struct.pack(
            ">HHHHHH", 3, 1, 0x0409, nid, len(encoded), len(string_blob)
        )
        string_blob += encoded
    storage_off = 6 + len(name_records)
    tables["name"] = (
        struct.pack(">HHH", 0, len(records), storage_off)
        + bytes(name_records)
        + bytes(string_blob)
    )

    # cmap table: Format 4 (BMP) + Format 12 (Full Unicode)
    fmt4_ranges = list(bmp_ranges) + [(0xFFFF, 0xFFFF)]
    seg_count = len(fmt4_ranges)
    seg_count_x2 = seg_count * 2
    end_codes = b"".join(struct.pack(">H", e) for _s, e in fmt4_ranges)
    start_codes = b"".join(struct.pack(">H", s) for s, _e in fmt4_ranges)
    deltas = []
    for s, e in fmt4_ranges:
        if s == 0xFFFF:
            deltas.append(1)
        else:
            deltas.append((1 - s) & 0xFFFF)
    id_deltas = b"".join(struct.pack(">H", d) for d in deltas)
    id_range_off = b"\x00\x00" * seg_count
    fmt4_body = (
        struct.pack(">HHHH", 0, 0, seg_count_x2, 0)  # placeholder search fields
        + struct.pack(">HH", 0, 0)
        + end_codes
        + b"\x00\x00"
        + start_codes
        + id_deltas
        + id_range_off
    )
    # Build clean Format 4 header (14 bytes + arrays)
    fmt4_len = 14 + len(end_codes) + 2 + len(start_codes) + len(id_deltas) + len(id_range_off)
    fmt4 = (
        struct.pack(">HHHHHHH", 4, fmt4_len, 0, seg_count_x2, 0, 0, 0)
        + end_codes
        + b"\x00\x00"
        + start_codes
        + id_deltas
        + id_range_off
    )

    all_groups = sorted(list(bmp_ranges) + list(smp_ranges))
    fmt12_len = 16 + len(all_groups) * 12
    fmt12_groups = bytearray()
    gid = 1
    for s, e in all_groups:
        fmt12_groups += struct.pack(">III", s, e, gid)
        gid += e - s + 1
    fmt12 = struct.pack(">HHIII", 12, 0, fmt12_len, 0, len(all_groups)) + bytes(fmt12_groups)

    cmap_hdr_size = 4 + 2 * 8
    fmt4_off = cmap_hdr_size
    fmt12_off = cmap_hdr_size + len(fmt4)
    tables["cmap"] = (
        struct.pack(">HH", 0, 2)
        + struct.pack(">HHI", 3, 1, fmt4_off)
        + struct.pack(">HHI", 3, 10, fmt12_off)
        + fmt4
        + fmt12
    )

    # fvar (optional variable weight axis)
    if variable_wght is not None:
        mn, df, mx = variable_wght
        fvar_hdr = struct.pack(">HHHHHHHH", 1, 0, 16, 2, 1, 20, 0, 0)
        axis_rec = struct.pack(
            ">4siiiHH",
            b"wght",
            int(mn * 65536),
            int(df * 65536),
            int(mx * 65536),
            0,
            256,
        )
        tables["fvar"] = fvar_hdr + axis_rec

    # GSUB (minimal ScriptList + FeatureList)
    if gsub_features:
        script_list = struct.pack(">H", 1) + b"latn" + struct.pack(">H", 0)
        feat_list = struct.pack(">H", len(gsub_features)) + b"".join(
            tag.encode("latin-1")[:4].ljust(4, b" ") + struct.pack(">H", 0)
            for tag in gsub_features
        )
        s_off = 10
        f_off = s_off + len(script_list)
        tables["GSUB"] = (
            struct.pack(">HHHHH", 1, 0, s_off, f_off, f_off + len(feat_list))
            + script_list
            + feat_list
        )

    # Assemble SFNT container
    num_tables = len(tables)
    dir_size = 12 + num_tables * 16
    offset = dir_size
    directory = bytearray()
    body = bytearray()
    for tag in sorted(tables.keys()):
        raw = tables[tag]
        padded = _pad4(raw)
        directory += struct.pack(">4sIII", tag.encode("latin-1"), 0, offset, len(raw))
        body += padded
        offset += len(padded)

    sfnt_header = struct.pack(">IHHHH", 0x00010000, num_tables, 0, 0, 0)
    return sfnt_header + bytes(directory) + bytes(body)


class WebFontKitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.font_path = self.root / "DemoSans.ttf"
        self.font_path.write_bytes(build_synthetic_ttf())

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_parser_reads_metadata_cmap_fvar_and_gsub(self) -> None:
        info = inspect_font(self.font_path)
        self.assertEqual(info.family, "Demo Sans")
        self.assertEqual(info.subfamily, "Regular")
        self.assertEqual(info.css_weight, "100 900")
        self.assertTrue(info.is_variable)
        self.assertIn(ord("A"), info.codepoints)
        self.assertIn(0x1F600, info.codepoints)
        self.assertNotIn(0x03B1, info.codepoints)  # Greek alpha not included
        self.assertEqual(info.gsub_scripts, ["latn"])
        self.assertEqual(info.gsub_features, ["liga", "calt"])

    def test_unicode_range_blocks_and_pua(self) -> None:
        cps = {0x0020, 0x0021, 0x0041, 0x0042, 0x0043, 0xE001, 0x1F600}
        u_range = format_unicode_range(cps)
        self.assertEqual(u_range, "U+0020-0021, U+0041-0043, U+E001, U+1F600")
        self.assertEqual(detect_pua_codepoints(cps), [0xE001])
        blocks = classify_codepoints(cps)
        block_names = {b["block"] for b in blocks}
        self.assertIn("Basic Latin", block_names)
        self.assertIn("Private Use Area (BMP)", block_names)

    def test_cls_fallback_metrics_calculation(self) -> None:
        info = inspect_font(self.font_path)
        metrics = compute_fallback_metrics(info, fallback_category="sans-serif")
        self.assertEqual(metrics.base_local_font, "Arial")
        self.assertGreater(metrics.size_adjust_pct, 100.0)
        self.assertGreater(metrics.ascent_override_pct, 50.0)
        self.assertGreater(metrics.descent_override_pct, 10.0)

    def test_audit_catches_missing_glyphs_and_replacement_chars(self) -> None:
        info = inspect_font(self.font_path)
        sample_file = self.root / "page.html"
        # Includes ASCII (covered), emoji U+1F600 (covered), Greek alpha (missing), U+FFFD (broken)
        sample_file.write_text("<p>Hello 😀 α \ufffd</p>", encoding="utf-8")

        report = audit_sources([info], paths=[sample_file])
        self.assertTrue(report.has_failures)
        self.assertEqual(report.replacement_char_count, 1)
        missing_hex = {m.hex_code for m in report.missing_glyphs}
        self.assertIn("U+03B1", missing_hex)
        self.assertNotIn("U+1F600", missing_hex)

    def test_build_kit_generates_css_manifest_cors_and_lab(self) -> None:
        out_dir = self.root / "dist"
        res = build_kit([self.font_path], output_dir=out_dir, lab_renderer=write_lab_html)
        self.assertTrue(res.css_path.is_file())
        self.assertTrue(res.manifest_path.is_file())
        self.assertTrue((res.cors_dir / "_headers").is_file())
        self.assertTrue((res.cors_dir / "vercel.headers.json").is_file())
        self.assertTrue((res.cors_dir / "nginx-fonts.conf").is_file())
        self.assertIsNotNone(res.lab_path)
        self.assertTrue(res.lab_path.is_file())  # type: ignore[union-attr]

        css = res.css_path.read_text(encoding="utf-8")
        self.assertIn('font-family: "WFK Demo Sans";', css)
        self.assertIn("unicode-range: U+0020-007E, U+1F600-1F604;", css)
        self.assertIn("size-adjust:", css)
        self.assertIn("--wfk-stack:", css)

        manifest = json.loads(res.manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "webfontkit/v1")
        self.assertEqual(manifest["fonts"][0]["source_family"], "Demo Sans")

        html = res.lab_path.read_text(encoding="utf-8")  # type: ignore[union-attr]
        self.assertIn("Web Font Kit", html)
        self.assertIn("Demo Sans", html)

    def test_cli_inspect_audit_and_build(self) -> None:
        rc = cli_main(["inspect", str(self.font_path), "--json"])
        self.assertEqual(rc, 0)

        out_dir = self.root / "cli_dist"
        rc_build = cli_main(["build", str(self.font_path), "--out", str(out_dir)])
        self.assertEqual(rc_build, 0)
        self.assertTrue((out_dir / "index.html").is_file())

        rc_strict_pass = cli_main(
            ["audit", "--font", str(self.font_path), "--text", "Hello 😀", "--strict"]
        )
        self.assertEqual(rc_strict_pass, 0)

        rc_strict_fail = cli_main(
            ["audit", "--font", str(self.font_path), "--text", "Hello Ω", "--strict"]
        )
        self.assertEqual(rc_strict_fail, 2)

    def test_pua_and_complex_script_shaping_warnings(self) -> None:
        no_shaping_font = self.root / "NoShaping.ttf"
        no_shaping_font.write_bytes(
            build_synthetic_ttf(
                family="NoShape",
                bmp_ranges=((0x0900, 0x0939), (0xE000, 0xE005)),
                smp_ranges=(),
                variable_wght=None,
                gsub_features=(),
            )
        )
        info = inspect_font(no_shaping_font)
        report = audit_sources([info], text="\u0915\ue001")
        codes = {w.code for w in report.font_warnings}
        self.assertIn("MISSING_OPENTYPE_SHAPING", codes)
        self.assertIn("CONTAINS_PUA_GLYPHS", codes)
        self.assertEqual(report.pua_chars_in_text, ["U+E001"])

    def test_cors_server_mime_types(self) -> None:
        self.assertEqual(_CorsFontHandler.extensions_map[".woff2"], "font/woff2")
        self.assertEqual(_CorsFontHandler.extensions_map[".ttf"], "font/ttf")
        self.assertEqual(_CorsFontHandler.extensions_map[".otf"], "font/otf")


if __name__ == "__main__":
    unittest.main()
