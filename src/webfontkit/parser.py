"""Pure-Python SFNT (TTF/OTF) binary font inspector with optional fontTools WOFF2 support."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
import struct
from typing import Dict, List, Optional, Set, Tuple

_SFNT_MAGICS = {
    b"\x00\x01\x00\x00": "truetype",
    b"true": "truetype",
    b"typ1": "truetype",
    b"OTTO": "opentype",
}


class FontParseError(ValueError):
    """Raised when a font file cannot be parsed."""


@dataclass
class VariableAxis:
    """Represents a variable font design axis from the fvar table."""

    tag: str
    min_value: float
    default_value: float
    max_value: float


@dataclass
class FontInfo:
    """Structured metadata and Unicode/OpenType capabilities extracted from a font."""

    path: str
    filename: str
    sfnt_flavor: str
    file_size_bytes: int
    family: str
    subfamily: str
    full_name: str
    version: str
    license_text: str
    license_url: str
    weight: int
    is_italic: bool
    is_oblique: bool
    units_per_em: int
    num_glyphs: int
    typo_ascent: Optional[int]
    typo_descent: Optional[int]
    typo_line_gap: Optional[int]
    win_ascent: Optional[int]
    win_descent: Optional[int]
    hhea_ascent: Optional[int]
    hhea_descent: Optional[int]
    hhea_line_gap: Optional[int]
    x_height: Optional[int]
    cap_height: Optional[int]
    avg_char_width: Optional[int]
    codepoints: Set[int] = field(default_factory=set)
    variable_axes: List[VariableAxis] = field(default_factory=list)
    gsub_scripts: List[str] = field(default_factory=list)
    gsub_features: List[str] = field(default_factory=list)
    gpos_scripts: List[str] = field(default_factory=list)
    gpos_features: List[str] = field(default_factory=list)
    tables: List[str] = field(default_factory=list)

    @property
    def is_variable(self) -> bool:
        return len(self.variable_axes) > 0

    @property
    def has_shaping_tables(self) -> bool:
        return bool(self.gsub_features or self.gpos_features)

    @property
    def css_style(self) -> str:
        if self.is_italic:
            return "italic"
        if self.is_oblique:
            return "oblique"
        return "normal"

    @property
    def css_weight(self) -> str:
        for axis in self.variable_axes:
            if axis.tag == "wght":
                lo = int(round(axis.min_value))
                hi = int(round(axis.max_value))
                if lo != hi:
                    return f"{lo} {hi}"
        return str(self.weight)

    def to_summary_dict(self) -> Dict[str, object]:
        data = asdict(self)
        cp_sorted = sorted(self.codepoints)
        data["codepoint_count"] = len(cp_sorted)
        data["min_codepoint"] = f"U+{cp_sorted[0]:04X}" if cp_sorted else None
        data["max_codepoint"] = f"U+{cp_sorted[-1]:04X}" if cp_sorted else None
        data.pop("codepoints", None)
        data["is_variable"] = self.is_variable
        data["css_style"] = self.css_style
        data["css_weight"] = self.css_weight
        return data


def inspect_font(font_path: str | Path) -> FontInfo:
    """Inspect a TTF, OTF, or (with fontTools) WOFF2 font file."""
    path = Path(font_path)
    if not path.is_file():
        raise FontParseError(f"Font file not found: {path}")

    raw = path.read_bytes()
    if len(raw) < 12:
        raise FontParseError(f"File too small to be a valid font: {path}")

    magic = raw[:4]
    if magic == b"wOF2":
        return _inspect_via_fonttools(path, raw, "woff2")
    if magic == b"wOFF":
        return _inspect_via_fonttools(path, raw, "woff")
    if magic == b"ttcf":
        return _parse_ttc_first_font(path, raw)
    if magic not in _SFNT_MAGICS:
        raise FontParseError(f"Unsupported font container magic {magic!r} in {path.name}")

    return _parse_sfnt_bytes(path, raw, len(raw), _SFNT_MAGICS[magic])


def _parse_ttc_first_font(path: Path, raw: bytes) -> FontInfo:
    """Parse the first SFNT offset inside a TrueType Collection (.ttc)."""
    if len(raw) < 16:
        raise FontParseError(f"Invalid TTC header in {path.name}")
    num_fonts = struct.unpack_from(">I", raw, 8)[0]
    if num_fonts < 1:
        raise FontParseError(f"Empty TTC container in {path.name}")
    first_offset = struct.unpack_from(">I", raw, 12)[0]
    if first_offset + 12 > len(raw):
        raise FontParseError(f"Corrupt TTC offset in {path.name}")
    magic = raw[first_offset : first_offset + 4]
    if magic not in _SFNT_MAGICS:
        raise FontParseError(f"Unsupported SFNT magic inside TTC {path.name}")
    return _parse_sfnt_bytes(path, raw, len(raw), _SFNT_MAGICS[magic], sfnt_offset=first_offset)


def _inspect_via_fonttools(path: Path, raw: bytes, flavor: str) -> FontInfo:
    """Use fontTools when inspecting compressed WOFF/WOFF2 fonts."""
    try:
        from fontTools.ttLib import TTFont  # type: ignore
    except ImportError as exc:
        raise FontParseError(
            f"{path.name} is a {flavor.upper()} file. Install fonttools + brotli "
            "(pip install fonttools brotli) to inspect compressed web fonts directly, "
            "or pass the source .ttf/.otf file."
        ) from exc

    import io

    tt = TTFont(io.BytesIO(raw))
    buf = io.BytesIO()
    tt.flavor = None
    tt.save(buf)
    sfnt_bytes = buf.getvalue()
    return _parse_sfnt_bytes(path, sfnt_bytes, len(raw), flavor)


def _parse_sfnt_bytes(
    path: Path,
    raw: bytes,
    file_size_bytes: int,
    flavor: str,
    sfnt_offset: int = 0,
) -> FontInfo:
    num_tables = struct.unpack_from(">H", raw, sfnt_offset + 4)[0]
    dir_start = sfnt_offset + 12
    if dir_start + num_tables * 16 > len(raw):
        raise FontParseError(f"Corrupt SFNT table directory in {path.name}")

    tables: Dict[str, Tuple[int, int]] = {}
    for idx in range(num_tables):
        tag_bytes, _checksum, offset, length = struct.unpack_from(">4sIII", raw, dir_start + idx * 16)
        tag = tag_bytes.decode("latin-1")
        if offset + length <= len(raw):
            tables[tag] = (offset, length)

    units_per_em = 1000
    if "head" in tables:
        off, length = tables["head"]
        if length >= 20:
            units_per_em = struct.unpack_from(">H", raw, off + 18)[0] or 1000

    num_glyphs = 0
    if "maxp" in tables:
        off, length = tables["maxp"]
        if length >= 6:
            num_glyphs = struct.unpack_from(">H", raw, off + 4)[0]

    names = _parse_name_table(raw, *tables["name"]) if "name" in tables else {}
    family = names.get(16) or names.get(1) or path.stem
    subfamily = names.get(17) or names.get(2) or "Regular"
    full_name = names.get(4) or f"{family} {subfamily}".strip()
    version = names.get(5) or ""
    license_text = names.get(13) or ""
    license_url = names.get(14) or ""

    hhea_ascent = hhea_descent = hhea_line_gap = None
    if "hhea" in tables:
        off, length = tables["hhea"]
        if length >= 10:
            hhea_ascent, hhea_descent, hhea_line_gap = struct.unpack_from(">hhh", raw, off + 4)

    weight = 400
    is_italic = "italic" in subfamily.lower()
    is_oblique = "oblique" in subfamily.lower()
    typo_ascent = typo_descent = typo_line_gap = None
    win_ascent = win_descent = None
    x_height = cap_height = None
    avg_char_width = None

    if "OS/2" in tables:
        off, length = tables["OS/2"]
        if length >= 78:
            os2_version, avg_w, weight_class = struct.unpack_from(">HhH", raw, off)
            weight = weight_class or 400
            avg_char_width = avg_w if avg_w > 0 else None
            fs_selection = struct.unpack_from(">H", raw, off + 62)[0]
            if fs_selection & 0x01:
                is_italic = True
            if fs_selection & 0x200:
                is_oblique = True
            typo_ascent, typo_descent, typo_line_gap, win_ascent, win_descent = struct.unpack_from(
                ">hhhHH", raw, off + 68
            )
            if os2_version >= 2 and length >= 92:
                x_height, cap_height = struct.unpack_from(">hh", raw, off + 86)

    codepoints = _parse_cmap_table(raw, *tables["cmap"]) if "cmap" in tables else set()
    variable_axes = _parse_fvar_table(raw, *tables["fvar"]) if "fvar" in tables else []
    gsub_scripts, gsub_features = (
        _parse_opentype_layout_header(raw, *tables["GSUB"]) if "GSUB" in tables else ([], [])
    )
    gpos_scripts, gpos_features = (
        _parse_opentype_layout_header(raw, *tables["GPOS"]) if "GPOS" in tables else ([], [])
    )

    return FontInfo(
        path=str(path.resolve()),
        filename=path.name,
        sfnt_flavor=flavor,
        file_size_bytes=file_size_bytes,
        family=family,
        subfamily=subfamily,
        full_name=full_name,
        version=version,
        license_text=license_text,
        license_url=license_url,
        weight=weight,
        is_italic=is_italic,
        is_oblique=is_oblique,
        units_per_em=units_per_em,
        num_glyphs=num_glyphs,
        typo_ascent=typo_ascent,
        typo_descent=typo_descent,
        typo_line_gap=typo_line_gap,
        win_ascent=win_ascent,
        win_descent=win_descent,
        hhea_ascent=hhea_ascent,
        hhea_descent=hhea_descent,
        hhea_line_gap=hhea_line_gap,
        x_height=x_height,
        cap_height=cap_height,
        avg_char_width=avg_char_width,
        codepoints=codepoints,
        variable_axes=variable_axes,
        gsub_scripts=gsub_scripts,
        gsub_features=gsub_features,
        gpos_scripts=gpos_scripts,
        gpos_features=gpos_features,
        tables=sorted(tables.keys()),
    )


def _parse_name_table(raw: bytes, offset: int, length: int) -> Dict[int, str]:
    if length < 6:
        return {}
    _fmt, count, storage_offset = struct.unpack_from(">HHH", raw, offset)
    storage_base = offset + storage_offset
    out: Dict[int, str] = {}
    priorities: Dict[int, int] = {}

    for idx in range(count):
        rec_off = offset + 6 + idx * 12
        if rec_off + 12 > offset + length:
            break
        pid, eid, lid, nid, slen, soff = struct.unpack_from(">HHHHHH", raw, rec_off)
        if nid not in (1, 2, 4, 5, 13, 14, 16, 17):
            continue
        start = storage_base + soff
        end = start + slen
        if end > offset + length or slen == 0:
            continue
        chunk = raw[start:end]

        # Prefer Windows English (pid=3, eid=1/10, lid=0x0409) > Unicode > MacRoman
        score = 1
        if pid == 3 and eid in (1, 10):
            score = 4 if lid == 0x0409 else 3
            decoded = chunk.decode("utf-16-be", errors="ignore").strip("\x00 ").strip()
        elif pid == 0:
            score = 2
            decoded = chunk.decode("utf-16-be", errors="ignore").strip("\x00 ").strip()
        elif pid == 1 and eid == 0:
            score = 1
            decoded = chunk.decode("mac_roman", errors="ignore").strip("\x00 ").strip()
        else:
            continue

        if decoded and score > priorities.get(nid, 0):
            out[nid] = decoded
            priorities[nid] = score
    return out


def _parse_cmap_table(raw: bytes, offset: int, length: int) -> Set[int]:
    if length < 4:
        return set()
    _version, num_tables = struct.unpack_from(">HH", raw, offset)
    subtables: List[Tuple[int, int, int]] = []
    for idx in range(num_tables):
        rec_off = offset + 4 + idx * 8
        if rec_off + 8 > offset + length:
            break
        pid, eid, sub_off = struct.unpack_from(">HHI", raw, rec_off)
        abs_off = offset + sub_off
        if abs_off + 4 <= offset + length:
            subtables.append((pid, eid, abs_off))

    best: Set[int] = set()
    for _pid, _eid, sub_off in subtables:
        fmt = struct.unpack_from(">H", raw, sub_off)[0]
        cps: Set[int] = set()
        if fmt == 12 and sub_off + 16 <= offset + length:
            cps = _parse_cmap_format12(raw, sub_off, offset + length)
        elif fmt == 4 and sub_off + 14 <= offset + length:
            cps = _parse_cmap_format4(raw, sub_off, offset + length)
        elif fmt == 6 and sub_off + 10 <= offset + length:
            cps = _parse_cmap_format6(raw, sub_off, offset + length)
        elif fmt == 0 and sub_off + 262 <= offset + length:
            cps = _parse_cmap_format0(raw, sub_off)
        if len(cps) > len(best):
            best = cps
    return best


def _parse_cmap_format4(raw: bytes, sub_off: int, limit: int) -> Set[int]:
    _fmt, sub_len, _lang, seg_count_x2 = struct.unpack_from(">HHHH", raw, sub_off)
    seg_count = seg_count_x2 // 2
    end_codes_off = sub_off + 14
    start_codes_off = end_codes_off + seg_count_x2 + 2
    id_deltas_off = start_codes_off + seg_count_x2
    id_range_off = id_deltas_off + seg_count_x2
    if id_range_off + seg_count_x2 > min(limit, sub_off + sub_len):
        return set()

    cps: Set[int] = set()
    for i in range(seg_count):
        end_c = struct.unpack_from(">H", raw, end_codes_off + i * 2)[0]
        start_c = struct.unpack_from(">H", raw, start_codes_off + i * 2)[0]
        id_delta = struct.unpack_from(">h", raw, id_deltas_off + i * 2)[0]
        id_ro = struct.unpack_from(">H", raw, id_range_off + i * 2)[0]
        if start_c == 0xFFFF and end_c == 0xFFFF:
            continue
        if id_ro == 0:
            for c in range(start_c, end_c + 1):
                if (c + id_delta) & 0xFFFF != 0:
                    cps.add(c)
        else:
            ro_pos = id_range_off + i * 2
            for c in range(start_c, end_c + 1):
                glyph_ptr = ro_pos + id_ro + (c - start_c) * 2
                if glyph_ptr + 2 <= limit:
                    gid = struct.unpack_from(">H", raw, glyph_ptr)[0]
                    if gid != 0:
                        cps.add(c)
    return cps


def _parse_cmap_format12(raw: bytes, sub_off: int, limit: int) -> Set[int]:
    _fmt, _res, sub_len, _lang, num_groups = struct.unpack_from(">HHIII", raw, sub_off)
    groups_off = sub_off + 16
    end_bound = min(limit, sub_off + sub_len)
    cps: Set[int] = set()
    for i in range(num_groups):
        rec = groups_off + i * 12
        if rec + 12 > end_bound:
            break
        start_c, end_c, start_gid = struct.unpack_from(">III", raw, rec)
        if end_c < start_c or end_c > 0x10FFFF:
            continue
        # Guard against malformed huge ranges
        if end_c - start_c > 200_000:
            continue
        for idx, c in enumerate(range(start_c, end_c + 1)):
            if start_gid + idx != 0:
                cps.add(c)
    return cps


def _parse_cmap_format6(raw: bytes, sub_off: int, limit: int) -> Set[int]:
    _fmt, _len, _lang, first_code, entry_count = struct.unpack_from(">HHHHH", raw, sub_off)
    if sub_off + 10 + entry_count * 2 > limit:
        return set()
    cps: Set[int] = set()
    for i in range(entry_count):
        gid = struct.unpack_from(">H", raw, sub_off + 10 + i * 2)[0]
        if gid != 0:
            cps.add(first_code + i)
    return cps


def _parse_cmap_format0(raw: bytes, sub_off: int) -> Set[int]:
    glyph_ids = raw[sub_off + 6 : sub_off + 262]
    return {idx for idx, gid in enumerate(glyph_ids) if gid != 0}


def _parse_fixed_16_16(val: int) -> float:
    return round(val / 65536.0, 4)


def _parse_fvar_table(raw: bytes, offset: int, length: int) -> List[VariableAxis]:
    if length < 16:
        return []
    _major, _minor, axes_off, _reserved, axis_count, axis_size = struct.unpack_from(
        ">HHHHHH", raw, offset
    )
    if axis_size < 20:
        return []
    axes: List[VariableAxis] = []
    for i in range(axis_count):
        rec = offset + axes_off + i * axis_size
        if rec + 20 > offset + length:
            break
        tag_b, min_v, def_v, max_v = struct.unpack_from(">4siii", raw, rec)
        axes.append(
            VariableAxis(
                tag=tag_b.decode("latin-1"),
                min_value=_parse_fixed_16_16(min_v),
                default_value=_parse_fixed_16_16(def_v),
                max_value=_parse_fixed_16_16(max_v),
            )
        )
    return axes


def _parse_opentype_layout_header(
    raw: bytes, offset: int, length: int
) -> Tuple[List[str], List[str]]:
    if length < 10:
        return ([], [])
    _major, _minor, script_list_off, feature_list_off, _lookup_off = struct.unpack_from(
        ">HHHHH", raw, offset
    )
    scripts: List[str] = []
    if script_list_off and offset + script_list_off + 2 <= offset + length:
        s_base = offset + script_list_off
        s_count = struct.unpack_from(">H", raw, s_base)[0]
        seen_s: Set[str] = set()
        for i in range(s_count):
            rec = s_base + 2 + i * 6
            if rec + 6 > offset + length:
                break
            tag = raw[rec : rec + 4].decode("latin-1")
            if tag not in seen_s:
                seen_s.add(tag)
                scripts.append(tag)

    features: List[str] = []
    if feature_list_off and offset + feature_list_off + 2 <= offset + length:
        f_base = offset + feature_list_off
        f_count = struct.unpack_from(">H", raw, f_base)[0]
        seen_f: Set[str] = set()
        for i in range(f_count):
            rec = f_base + 2 + i * 6
            if rec + 6 > offset + length:
                break
            tag = raw[rec : rec + 4].decode("latin-1")
            if tag not in seen_f:
                seen_f.add(tag)
                features.append(tag)

    return (scripts, features)
