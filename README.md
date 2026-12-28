# Web Font Kit

**Drop in any `.ttf`, `.otf`, or `.woff2` font — get a production-ready, tofu-proof, shaping-safe, zero-CLS web font package and cross-device verification lab in one command.**

Works out of the box with **Python 3.10+ standard library only** (zero required dependencies), with optional `fonttools` + `brotli` support for automatic `.woff2` compression and shaping-safe subsetting.

---

## Why Web Font Kit? (What breaks on real websites)

Developers and designers repeatedly hit the same silent font failures across desktop and mobile:

1. **Missing-Glyph "Tofu" Boxes (`▯`) on Visitor Devices** — A font works on your laptop because it’s installed locally, while visitors on mobile or other PCs see boxes (`▯`) or broken system fallback.
2. **"Works on My Machine" Local Font Masking** — Standard `@font-face` snippets often fail silently or fall back to local OS fonts during development, hiding broken paths until production.
3. **Font Hijacking & Bloated Downloads** — Without exact `unicode-range` descriptors, adding a specialty/symbol/script font overrides unrelated UI text or forces browsers to download huge fonts on pages that don't use them.
4. **Broken Ligatures & Complex Script Shaping** — Many converters and subsetters strip OpenType `GSUB`/`GPOS` tables (`liga`, `calt`, `kern`, `mark`, `mkmk`, script conjuncts), silently destroying typography.
5. **Layout Shift (CLS) & Invisible Text (FOIT)** — Uncalibrated fallback fonts jump when the web font swaps in.
6. **CORS & MIME-Type Failures in Production** — Cross-origin font URLs fail silently without `Access-Control-Allow-Origin: *` and `font/woff2` / `font/ttf` MIME headers.

Web Font Kit solves all six in one standardized pipeline.

---

## 60-Second Quickstart

Drop any `.ttf`, `.otf`, or `.woff2` file(s) into `./fonts/` (or point directly to any font path on your machine):

```powershell
# 1. Inspect any font (metadata, Unicode blocks, variable axes, OpenType features, CLS metrics)
python webfontkit.py inspect path/to/YourFont.ttf

# 2. Audit your website/content for missing glyphs (▯), U+FFFD corruption, or PUA traps
python webfontkit.py audit ./src --font path/to/YourFont.ttf --strict

# 3. Build the drop-in kit (CSS + fonts + manifest + CORS configs + interactive Tofu Lab)
python webfontkit.py build path/to/YourFont.ttf --out dist

# 4. Serve locally with CORS & font MIME headers to test on Desktop AND Mobile Wi-Fi
python webfontkit.py serve dist --port 8765
```

### Optional: Enable `.woff2` Compression (40–60% Smaller Files)
```powershell
pip install -e ".[woff2]"
# or: pip install fonttools brotli
```
Once installed, `webfontkit build` automatically compresses `.ttf`/`.otf` into `.woff2` while keeping `.ttf`/`.otf` as a fallback and preserving all `GSUB`/`GPOS` OpenType shaping tables.

---

## What `webfontkit build` Generates

```text
dist/
├── webfontkit.css        # @font-face (unicode-range scoped) + zero-CLS fallback @font-face + --wfk-stack
├── manifest.json         # Machine-readable coverage, metrics, OpenType features, and warnings
├── index.html            # Interactive Tofu & Rendering Lab (Desktop + Mobile + Drag-and-Drop tester)
├── fonts/                # Packaged .woff2 and/or .ttf/.otf font binaries
└── cors/                 # Ready-to-use server configs to prevent CORS font failures
    ├── _headers          # Cloudflare Pages / Netlify
    ├── vercel.headers.json
    └── nginx-fonts.conf
```

---

## Using the Built Kit in Any Stack

### Plain HTML / Static Sites
```html
<link rel="stylesheet" href="./dist/webfontkit.css" />
<p class="wfk-text">Your text renders identically on desktop and mobile.</p>
```

### Custom CSS Stack (Scoped by `unicode-range`)
```css
body {
  font-family: "Inter", var(--wfk-stack);
}
```
Because `webfontkit.css` calculates exact `unicode-range` values from the font's `cmap` table, your primary UI font handles the text it knows, and the packaged web font automatically activates only for the codepoints it covers.

### React / Vite / Next.js / Streamlit / Django / Flask
Copy `dist/webfontkit.css` and `dist/fonts/` into your framework's static assets folder (`public/`, `static/`, `app/static/`), import `webfontkit.css`, and reference `var(--wfk-stack)` or `.wfk-text`.

---

## Interactive Tofu & Rendering Lab (`dist/index.html`)

Running `python webfontkit.py serve dist` gives you both a `http://localhost:8765/` link and your local LAN Wi-Fi URL (`http://192.168.x.x:8765/`) so you can verify rendering immediately on your phone:

- **Zero-Local-Font Isolation:** Uses scoped `@font-face` family names (`WFK ...`) so locally installed OS fonts cannot mask broken webfont setups.
- **Character Coverage X-Ray:** Paste any text and inspect every codepoint (`U+XXXX`) as **Covered** (green), **Fallback** (amber), or **Broken / `U+FFFD` / `U+25CC`** (red).
- **Side-by-Side Comparison:** Web Font Kit vs. raw system fallback (`Times New Roman`).
- **Live Controls:** Font size, variable font weight slider (`100–900`), and OpenType feature toggles (`liga`, `calt`, `kern`, `tnum`, `smcp`).
- **Drag & Drop Sandbox:** Drop any `.ttf`, `.otf`, or `.woff2` directly into the browser to test it instantly.

---

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

## License

MIT — Copyright (c) 2026 Dev-StudioCode. See [LICENSE](LICENSE). Confirm licensing terms for any third-party font files you bundle into your own `dist/` output.
