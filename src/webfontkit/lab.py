"""Interactive desktop & mobile Tofu & Rendering Lab HTML generator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict


def render_lab_html(manifest: Dict[str, object]) -> str:
    """Render a self-contained, responsive verification lab for any Web Font Kit."""
    manifest_json = json.dumps(manifest)
    return _LAB_TEMPLATE.replace("__INITIAL_MANIFEST__", manifest_json)


def write_lab_html(output_dir: Path, manifest: Dict[str, object]) -> Path:
    """Write dist/index.html for the built Web Font Kit."""
    lab_path = output_dir / "index.html"
    lab_path.write_text(render_lab_html(manifest), encoding="utf-8")
    return lab_path


_LAB_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Web Font Kit — Tofu &amp; Rendering Lab</title>
  <link rel="stylesheet" href="./webfontkit.css" />
  <style>
    :root {
      color-scheme: light dark;
      --bg: #f6f7f9;
      --surface: #ffffff;
      --surface-2: #eef1f5;
      --ink: #14181f;
      --muted: #5b6472;
      --border: #d7dde6;
      --accent: #2563eb;
      --ok-bg: #dcfce7;
      --ok-ink: #166534;
      --warn-bg: #fef3c7;
      --warn-ink: #92400e;
      --bad-bg: #fee2e2;
      --bad-ink: #991b1b;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --bg: #0d1016;
        --surface: #151a23;
        --surface-2: #1d2430;
        --ink: #eef2f7;
        --muted: #98a3b3;
        --border: #2a3342;
        --accent: #60a5fa;
        --ok-bg: #133524;
        --ok-ink: #86efac;
        --warn-bg: #3b2a10;
        --warn-ink: #fcd34d;
        --bad-bg: #3f1519;
        --bad-ink: #fca5a5;
      }
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 1.25rem 1rem 3rem;
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.55;
    }
    main { max-width: 1040px; margin: 0 auto; display: grid; gap: 1rem; }
    header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 0.75rem; }
    h1 { margin: 0; font-size: 1.45rem; letter-spacing: -0.02em; }
    .sub { margin: 0.2rem 0 0; color: var(--muted); font-size: 0.92rem; }
    .badge {
      display: inline-flex; align-items: center; gap: 0.35rem;
      padding: 0.25rem 0.6rem; border-radius: 999px; font-size: 0.8rem; font-weight: 600;
      background: var(--surface-2); border: 1px solid var(--border);
    }
    .badge.ok { background: var(--ok-bg); color: var(--ok-ink); border-color: transparent; }
    .badge.warn { background: var(--warn-bg); color: var(--warn-ink); border-color: transparent; }
    .badge.bad { background: var(--bad-bg); color: var(--bad-ink); border-color: transparent; }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1rem 1.15rem;
    }
    .card h2 {
      margin: 0 0 0.75rem;
      font-size: 0.88rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
    }
    .controls {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 0.85rem;
      align-items: end;
    }
    label.ctrl { display: flex; flex-direction: column; gap: 0.3rem; font-size: 0.84rem; color: var(--muted); }
    select, input[type="range"], textarea {
      font: inherit;
      color: var(--ink);
      background: var(--surface-2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.45rem 0.6rem;
    }
    textarea { width: 100%; min-height: 92px; resize: vertical; line-height: 1.6; }
    .toggles { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.75rem; }
    .chip {
      display: inline-flex; align-items: center; gap: 0.35rem;
      padding: 0.25rem 0.55rem; border-radius: 8px;
      background: var(--surface-2); border: 1px solid var(--border);
      font-size: 0.8rem; cursor: pointer; user-select: none;
    }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 1rem; }
    .sample-box {
      padding: 0.9rem;
      border-radius: 8px;
      background: var(--surface-2);
      border: 1px solid var(--border);
      min-height: 110px;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      font-size: var(--lab-size, 22px);
      font-weight: var(--lab-weight, 400);
      line-height: 1.75;
    }
    .system-raw { font-family: "Times New Roman", Times, serif; }
    .xray { display: flex; flex-wrap: wrap; gap: 0.3rem; margin-top: 0.75rem; }
    .glyph-pill {
      display: inline-flex; flex-direction: column; align-items: center;
      padding: 0.22rem 0.4rem; border-radius: 6px; font-size: 0.72rem;
      border: 1px solid var(--border); background: var(--surface-2);
    }
    .glyph-pill .ch { font-size: 1.15rem; line-height: 1.25; }
    .glyph-pill.covered { background: var(--ok-bg); color: var(--ok-ink); border-color: transparent; }
    .glyph-pill.fallback { background: var(--warn-bg); color: var(--warn-ink); border-color: transparent; }
    .glyph-pill.broken { background: var(--bad-bg); color: var(--bad-ink); border-color: transparent; }
    .dropzone {
      border: 2px dashed var(--border); border-radius: 10px; padding: 0.85rem;
      text-align: center; color: var(--muted); font-size: 0.88rem; cursor: pointer;
    }
    .dropzone.active { border-color: var(--accent); color: var(--ink); }
    pre {
      margin: 0; padding: 0.75rem; border-radius: 8px; background: var(--surface-2);
      border: 1px solid var(--border); overflow-x: auto; font-size: 0.82rem;
    }
    .row-between { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; margin-bottom: 0.4rem; }
    button.btn {
      padding: 0.35rem 0.7rem; border-radius: 7px; border: 1px solid var(--border);
      background: var(--surface-2); color: var(--ink); font-size: 0.8rem; cursor: pointer;
    }
    button.btn:hover { border-color: var(--accent); }
    .meta-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 0.65rem; font-size: 0.86rem; }
    .meta-item { background: var(--surface-2); border-radius: 8px; padding: 0.55rem 0.75rem; }
    .meta-item strong { display: block; font-size: 0.76rem; color: var(--muted); text-transform: uppercase; }
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <h1>Web Font Kit — Tofu &amp; Rendering Lab</h1>
        <p class="sub">Cross-device font verification, character coverage X-ray, OpenType shaping check, and zero-local-font simulation.</p>
      </div>
      <span id="loadBadge" class="badge">Checking font status…</span>
    </header>

    <section class="card">
      <h2>Controls &amp; Quick Drop-In Sandbox</h2>
      <div class="controls">
        <label class="ctrl">
          Packaged Font
          <select id="fontSelect"></select>
        </label>
        <label class="ctrl">
          Size: <span id="sizeVal">24px</span>
          <input id="sizeRange" type="range" min="14" max="56" value="24" />
        </label>
        <label class="ctrl">
          Weight: <span id="weightVal">400</span>
          <input id="weightRange" type="range" min="100" max="900" step="50" value="400" />
        </label>
      </div>

      <div class="toggles" id="featureToggles">
        <label class="chip"><input type="checkbox" data-feat="liga" checked /> Standard Ligatures (<code>liga</code>)</label>
        <label class="chip"><input type="checkbox" data-feat="calt" checked /> Contextual Alternates (<code>calt</code>)</label>
        <label class="chip"><input type="checkbox" data-feat="kern" checked /> Kerning (<code>kern</code>)</label>
        <label class="chip"><input type="checkbox" data-feat="tnum" /> Tabular Numbers (<code>tnum</code>)</label>
        <label class="chip"><input type="checkbox" data-feat="smcp" /> Small Caps (<code>smcp</code>)</label>
      </div>

      <div id="dropzone" class="dropzone" style="margin-top:0.85rem;">
        Drop any local <code>.ttf</code>, <code>.otf</code>, or <code>.woff2</code> file here (or click) to test it instantly in browser memory.
        <input id="fileInput" type="file" accept=".ttf,.otf,.woff2,.woff" hidden />
      </div>
    </section>

    <section class="card">
      <h2>Live Sample Input</h2>
      <textarea id="sampleInput" aria-label="Sample text for font verification"></textarea>
    </section>

    <section class="grid-2">
      <div class="card">
        <h2>With Web Font Kit (Isolated <code>@font-face</code>)</h2>
        <div id="kitPreview" class="sample-box"></div>
      </div>
      <div class="card">
        <h2>Without Web Font Kit (Raw System Fallback)</h2>
        <div id="rawPreview" class="sample-box system-raw"></div>
      </div>
    </section>

    <section class="card">
      <div class="row-between">
        <h2 style="margin:0;">Character Coverage X-Ray</h2>
        <span id="xraySummary" class="badge"></span>
      </div>
      <p class="sub">Green = rendered by packaged font <code>unicode-range</code> · Amber = outside kit range (system fallback) · Red = corrupt/replacement char</p>
      <div id="xrayGrid" class="xray"></div>
    </section>

    <section class="card">
      <h2>Font Diagnostics &amp; Integration Snippets</h2>
      <div id="metaGrid" class="meta-grid" style="margin-bottom:0.85rem;"></div>
      <div class="row-between">
        <strong style="font-size:0.85rem;">HTML &lt;link&gt; + CSS Usage</strong>
        <button id="copyBtn" class="btn" type="button">Copy Snippet</button>
      </div>
      <pre id="snippetBox"></pre>
    </section>
  </main>

  <script>
    const INITIAL_MANIFEST = __INITIAL_MANIFEST__;
    let activeManifest = INITIAL_MANIFEST;
    let customFontState = null;

    const fontSelect = document.getElementById("fontSelect");
    const sizeRange = document.getElementById("sizeRange");
    const weightRange = document.getElementById("weightRange");
    const sizeVal = document.getElementById("sizeVal");
    const weightVal = document.getElementById("weightVal");
    const sampleInput = document.getElementById("sampleInput");
    const kitPreview = document.getElementById("kitPreview");
    const rawPreview = document.getElementById("rawPreview");
    const xrayGrid = document.getElementById("xrayGrid");
    const xraySummary = document.getElementById("xraySummary");
    const loadBadge = document.getElementById("loadBadge");
    const metaGrid = document.getElementById("metaGrid");
    const snippetBox = document.getElementById("snippetBox");
    const copyBtn = document.getElementById("copyBtn");
    const dropzone = document.getElementById("dropzone");
    const fileInput = document.getElementById("fileInput");

    function parseUnicodeRanges(rangeStr) {
      if (!rangeStr) return null;
      return rangeStr.split(",").map((part) => {
        const clean = part.trim().replace(/^U\+/i, "");
        if (clean.includes("-")) {
          const [a, b] = clean.split("-");
          return [parseInt(a, 16), parseInt(b, 16)];
        }
        const v = parseInt(clean, 16);
        return [v, v];
      }).filter(([a, b]) => !Number.isNaN(a) && !Number.isNaN(b));
    }

    function inRanges(cp, ranges) {
      if (!ranges) return true;
      for (const [lo, hi] of ranges) {
        if (cp >= lo && cp <= hi) return true;
      }
      return false;
    }

    function buildDefaultSample(fontRec) {
      const ascii = "Sphinx of black quartz, judge my vow. 0123456789 -> != === fi fl";
      const cps = (fontRec && fontRec.sample_codepoints) || [];
      const nonAscii = cps.filter((c) => c > 127).slice(0, 36).map((c) => String.fromCodePoint(c)).join(" ");
      return nonAscii ? `${ascii}\n${nonAscii}` : ascii;
    }

    function populateFonts() {
      fontSelect.innerHTML = "";
      (activeManifest.fonts || []).forEach((f, idx) => {
        const opt = document.createElement("option");
        opt.value = String(idx);
        opt.textContent = `${f.source_family} (${f.subfamily}) — ${f.codepoint_count} glyphs`;
        fontSelect.appendChild(opt);
      });
      if (customFontState) {
        const opt = document.createElement("option");
        opt.value = "__custom__";
        opt.textContent = `[Dropped] ${customFontState.name}`;
        fontSelect.appendChild(opt);
        fontSelect.value = "__custom__";
      }
      const selected = currentFontRecord();
      if (!sampleInput.value.trim()) {
        sampleInput.value = buildDefaultSample(selected);
      }
      renderAll();
    }

    function currentFontRecord() {
      if (fontSelect.value === "__custom__" && customFontState) {
        return {
          source_family: customFontState.name,
          web_family: customFontState.family,
          fallback_family: "sans-serif",
          subfamily: "Dropped File",
          codepoint_count: "Browser FontFace",
          unicode_range: "",
          woff2_file: null,
          fallback_file: customFontState.fileName,
          fallback_bytes: customFontState.bytes,
          gsub_features: [],
          gpos_features: [],
          metrics: { size_adjust_pct: 100, ascent_override_pct: 100, descent_override_pct: 20 }
        };
      }
      const idx = Number(fontSelect.value || 0);
      return (activeManifest.fonts || [])[idx] || null;
    }

    function activeFeaturesCss() {
      const checks = document.querySelectorAll("#featureToggles input[data-feat]");
      return Array.from(checks).map((el) => `"${el.dataset.feat}" ${el.checked ? 1 : 0}`).join(", ");
    }

    function renderAll() {
      const rec = currentFontRecord();
      const text = sampleInput.value;
      document.documentElement.style.setProperty("--lab-size", sizeRange.value + "px");
      document.documentElement.style.setProperty("--lab-weight", weightRange.value);
      sizeVal.textContent = sizeRange.value + "px";
      weightVal.textContent = weightRange.value;

      const featCss = activeFeaturesCss();
      kitPreview.style.fontFeatureSettings = featCss;
      rawPreview.style.fontFeatureSettings = featCss;
      kitPreview.textContent = text;
      rawPreview.textContent = text;

      if (rec) {
        kitPreview.style.fontFamily = `"${rec.web_family}", "${rec.fallback_family}", sans-serif`;
      }

      renderXray(text, rec);
      renderMeta(rec);
      checkFontStatus(rec);
    }

    function renderXray(text, rec) {
      const ranges = rec ? parseUnicodeRanges(rec.unicode_range) : null;
      const chars = Array.from(text).filter((ch) => !/\s/.test(ch)).slice(0, 140);
      xrayGrid.innerHTML = "";
      let covered = 0, fallback = 0, broken = 0;

      for (const ch of chars) {
        const cp = ch.codePointAt(0);
        const pill = document.createElement("span");
        pill.className = "glyph-pill";
        const hex = "U+" + cp.toString(16).toUpperCase().padStart(4, "0");

        if (cp === 0xFFFD || cp === 0x25CC) {
          pill.classList.add("broken");
          broken++;
        } else if (inRanges(cp, ranges)) {
          pill.classList.add("covered");
          covered++;
        } else {
          pill.classList.add("fallback");
          fallback++;
        }

        const spanCh = document.createElement("span");
        spanCh.className = "ch";
        spanCh.style.fontFamily = kitPreview.style.fontFamily;
        spanCh.textContent = ch;

        const spanHex = document.createElement("span");
        spanHex.textContent = hex;

        pill.title = `${ch} (${hex})`;
        pill.appendChild(spanCh);
        pill.appendChild(spanHex);
        xrayGrid.appendChild(pill);
      }

      xraySummary.textContent = `${covered} covered · ${fallback} fallback · ${broken} broken`;
      xraySummary.className = "badge " + (broken > 0 ? "bad" : fallback > 0 ? "warn" : "ok");
    }

    function renderMeta(rec) {
      if (!rec) return;
      const sizeBytes = rec.woff2_bytes || rec.fallback_bytes || 0;
      const sizeLabel = sizeBytes ? `${(sizeBytes / 1024).toFixed(1)} KB` : "N/A";
      const features = [...new Set([...(rec.gsub_features || []), ...(rec.gpos_features || [])])];
      metaGrid.innerHTML = `
        <div class="meta-item"><strong>Web Family</strong>${rec.web_family}</div>
        <div class="meta-item"><strong>Active Payload</strong>${rec.woff2_file ? "WOFF2 + Fallback" : "TTF/OTF"} (${sizeLabel})</div>
        <div class="meta-item"><strong>CLS Size Adjust</strong>${rec.metrics ? rec.metrics.size_adjust_pct + "%" : "100%"}</div>
        <div class="meta-item"><strong>OpenType Features</strong>${features.length ? features.slice(0, 12).join(", ") : "None detected"}</div>
      `;

      snippetBox.textContent =
`<!-- 1. Include once in <head> -->
<link rel="stylesheet" href="./webfontkit.css" />

<!-- 2. Use the isolated stack or .wfk-text class -->
<style>
  .custom-copy { font-family: var(--wfk-stack); }
</style>
<p class="wfk-text">Your text renders identically on desktop and mobile.</p>`;
    }

    async function checkFontStatus(rec) {
      if (!rec || !document.fonts) return;
      const t0 = performance.now();
      try {
        await document.fonts.load(`16px "${rec.web_family}"`);
        const loaded = Array.from(document.fonts).some(
          (f) => f.family.replace(/["']/g, "") === rec.web_family && f.status === "loaded"
        );
        const ms = Math.round(performance.now() - t0);
        if (loaded) {
          loadBadge.textContent = `Loaded "${rec.web_family}" (${ms} ms)`;
          loadBadge.className = "badge ok";
        } else {
          loadBadge.textContent = `Waiting for matching glyphs (${rec.web_family})`;
          loadBadge.className = "badge warn";
        }
      } catch (err) {
        loadBadge.textContent = `Load error: ${err.message}`;
        loadBadge.className = "badge bad";
      }
    }

    async function loadDroppedFont(file) {
      const buf = await file.arrayBuffer();
      const family = "WFK-Dropped-" + Date.now();
      const face = new FontFace(family, buf);
      await face.load();
      document.fonts.add(face);
      customFontState = { name: file.name, family, fileName: file.name, bytes: file.size };
      populateFonts();
    }

    dropzone.addEventListener("click", () => fileInput.click());
    dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("active"); });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("active"));
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("active");
      if (e.dataTransfer.files[0]) loadDroppedFont(e.dataTransfer.files[0]);
    });
    fileInput.addEventListener("change", () => {
      if (fileInput.files[0]) loadDroppedFont(fileInput.files[0]);
    });

    [fontSelect, sizeRange, weightRange, sampleInput].forEach((el) =>
      el.addEventListener("input", renderAll)
    );
    document.querySelectorAll("#featureToggles input").forEach((el) =>
      el.addEventListener("change", renderAll)
    );
    copyBtn.addEventListener("click", async () => {
      await navigator.clipboard.writeText(snippetBox.textContent);
      copyBtn.textContent = "Copied!";
      setTimeout(() => (copyBtn.textContent = "Copy Snippet"), 1400);
    });

    populateFonts();
  </script>
</body>
</html>
"""
