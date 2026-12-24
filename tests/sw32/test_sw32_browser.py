#!/usr/bin/env python3
"""Offline Playwright verification for SW-32 (SethiMacro charts & controls).

Uses explicit local substitutes for cdn.tailwindcss.com (minimal utility CSS)
and cdn.plot.ly/plotly-2.24.1.min.js (SVG layout-recording stub). Zero live
network requests are permitted.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

BASE_SHA = "a3079e0196cfd2ca05afdd69acc8982d3f4608f9"
REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = Path(__file__).resolve().parent / "results"

# Minimal offline substitute for Tailwind CDN covering utility classes used in sethimacro.html.
# Explicitly NOT real Tailwind output; used strictly for offline geometry/control verification.
TAILWIND_STUB_JS = r"""
(() => {
  const css = `
    *, *::before, *::after { box-sizing: border-box; }
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #f9fafb; color: #111827; line-height: 1.5; }
    h1, h2, h3, h4, p, ul { margin: 0; }
    button { font-family: inherit; cursor: pointer; }
    img, svg { display: block; max-width: 100%; }
    .hidden { display: none !important; }
    .block { display: block; }
    .inline-flex { display: inline-flex; }
    .flex { display: flex; }
    .flex-col { flex-direction: column; }
    .flex-row { flex-direction: row; }
    .flex-wrap { flex-wrap: wrap; }
    .flex-1 { flex: 1 1 0%; }
    .flex-grow { flex-grow: 1; }
    .shrink-0, .flex-shrink-0 { flex-shrink: 0; }
    .min-w-0 { min-width: 0; }
    .min-h-screen { min-height: 100vh; }
    .grid { display: grid; }
    .grid-cols-1 { grid-template-columns: repeat(1, minmax(0, 1fr)); }
    .grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .grid-rows-2 { grid-template-rows: repeat(2, minmax(0, 1fr)); }
    .items-start { align-items: flex-start; }
    .items-center { align-items: center; }
    .items-end { align-items: flex-end; }
    .items-baseline { align-items: baseline; }
    .justify-between { justify-content: space-between; }
    .justify-center { justify-content: center; }
    .justify-start { justify-content: flex-start; }
    .justify-end { justify-content: flex-end; }
    .self-start { align-self: flex-start; }
    .relative { position: relative; }
    .absolute { position: absolute; }
    .fixed { position: fixed; }
    .inset-0 { inset: 0; }
    .z-0 { z-index: 0; } .z-10 { z-index: 10; } .z-20 { z-index: 20; } .z-50 { z-index: 50; }
    .overflow-hidden { overflow: hidden; }
    .w-full { width: 100%; } .w-auto { width: auto; } .w-16 { width: 4rem; } .w-6 { width: 1.5rem; } .w-5 { width: 1.25rem; } .w-4 { width: 1rem; } .w-3\\.5 { width: 0.875rem; } .w-2\\.5 { width: 0.625rem; } .w-1\\.5 { width: 0.375rem; }
    .h-full { height: 100%; } .h-52 { height: 13rem; } .h-16 { height: 4rem; } .h-8 { height: 2rem; } .h-6 { height: 1.5rem; } .h-5 { height: 1.25rem; } .h-4 { height: 1rem; } .h-3\\.5 { height: 0.875rem; } .h-2\\.5 { height: 0.625rem; } .h-1\\.5 { height: 0.375rem; }
    .max-w-\\[1600px\\] { max-width: 1600px; } .max-w-\\[1400px\\] { max-width: 1400px; } .max-w-7xl { max-width: 80rem; } .max-w-4xl { max-width: 56rem; } .max-w-xl { max-width: 36rem; } .max-w-lg { max-width: 32rem; } .max-w-md { max-width: 28rem; }
    .mx-auto { margin-left: auto; margin-right: auto; }
    .mt-auto { margin-top: auto; }
    .mt-1 { margin-top: 0.25rem; } .mt-2 { margin-top: 0.5rem; } .mt-3 { margin-top: 0.75rem; } .mt-4 { margin-top: 1rem; } .mt-6 { margin-top: 1.5rem; } .mt-8 { margin-top: 2rem; }
    .mb-0 { margin-bottom: 0; } .mb-0\\.5 { margin-bottom: 0.125rem; } .mb-1 { margin-bottom: 0.25rem; } .mb-1\\.5 { margin-bottom: 0.375rem; } .mb-2 { margin-bottom: 0.5rem; } .mb-3 { margin-bottom: 0.75rem; } .mb-4 { margin-bottom: 1rem; } .mb-5 { margin-bottom: 1.25rem; } .mb-6 { margin-bottom: 1.5rem; } .mb-8 { margin-bottom: 2rem; } .mb-9 { margin-bottom: 2.25rem; }
    .my-2 { margin-top: 0.5rem; margin-bottom: 0.5rem; } .mr-3 { margin-right: 0.75rem; } .mx-2 { margin-left: 0.5rem; margin-right: 0.5rem; }
    .p-2\\.5 { padding: 0.625rem; } .p-3 { padding: 0.75rem; } .p-3\\.5 { padding: 0.875rem; } .p-4 { padding: 1rem; } .p-5 { padding: 1.25rem; } .p-6 { padding: 1.5rem; } .p-8 { padding: 2rem; }
    .px-1\\.5 { padding-left: 0.375rem; padding-right: 0.375rem; } .px-2 { padding-left: 0.5rem; padding-right: 0.5rem; } .px-2\\.5 { padding-left: 0.625rem; padding-right: 0.625rem; } .px-3 { padding-left: 0.75rem; padding-right: 0.75rem; } .px-4 { padding-left: 1rem; padding-right: 1rem; } .px-5 { padding-left: 1.25rem; padding-right: 1.25rem; } .px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
    .py-0\\.5 { padding-top: 0.125rem; padding-bottom: 0.125rem; } .py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; } .py-1\\.5 { padding-top: 0.375rem; padding-bottom: 0.375rem; } .py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; } .py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; } .py-4 { padding-top: 1rem; padding-bottom: 1rem; } .py-8 { padding-top: 2rem; padding-bottom: 2rem; }
    .pt-3 { padding-top: 0.75rem; } .pt-4 { padding-top: 1rem; } .pt-5 { padding-top: 1.25rem; } .pt-8 { padding-top: 2rem; } .pt-12 { padding-top: 3rem; }
    .pb-0 { padding-bottom: 0; } .pb-3 { padding-bottom: 0.75rem; } .pb-5 { padding-bottom: 1.25rem; } .pb-6 { padding-bottom: 1.5rem; } .pb-8 { padding-bottom: 2rem; } .pb-9 { padding-bottom: 2.25rem; }
    .gap-1\\.5 { gap: 0.375rem; } .gap-2 { gap: 0.5rem; } .gap-3 { gap: 0.75rem; } .gap-4 { gap: 1rem; }
    .space-x-2 > * + * { margin-left: 0.5rem; } .space-x-4 > * + * { margin-left: 1rem; } .space-x-6 > * + * { margin-left: 1.5rem; } .space-y-4 > * + * { margin-top: 1rem; }
    .rounded-md { border-radius: 0.375rem; } .rounded-lg { border-radius: 0.5rem; } .rounded-xl { border-radius: 0.75rem; } .rounded-2xl { border-radius: 1rem; } .rounded-full { border-radius: 9999px; }
    .border { border: 1px solid #e5e7eb; } .border-t { border-top: 1px solid #e5e7eb; } .border-y { border-top: 1px solid #e5e7eb; border-bottom: 1px solid #e5e7eb; } .border-t-4 { border-top-width: 4px; border-top-style: solid; }
    .border-gray-100 { border-color: #f3f4f6; } .border-gray-200 { border-color: #e5e7eb; } .border-gray-300 { border-color: #d1d5db; } .border-gray-800 { border-color: #1f2937; }
    .border-blue-100 { border-color: #dbeafe; } .border-blue-200 { border-color: #bfdbfe; } .border-amber-200 { border-color: #fde68a; } .border-emerald-200 { border-color: #a7f3d0; } .border-purple-200 { border-color: #e9d5ff; }
    .bg-white { background: #fff; } .bg-gray-50 { background: #f9fafb; } .bg-gray-100 { background: #f3f4f6; } .bg-gray-900 { background: #111827; }
    .bg-blue-50 { background: #eff6ff; } .bg-blue-600 { background: #2563eb; } .bg-amber-50 { background: #fffbeb; } .bg-emerald-50 { background: #ecfdf5; } .bg-emerald-500 { background: #10b981; }
    .bg-indigo-600 { background: #4f46e5; }
    .text-white { color: #fff; } .text-gray-400 { color: #9ca3af; } .text-gray-500 { color: #6b7280; } .text-gray-600 { color: #4b5563; } .text-gray-700 { color: #374151; } .text-gray-800 { color: #1f2937; } .text-gray-900 { color: #111827; }
    .text-blue-600 { color: #2563eb; } .text-blue-700 { color: #1d4ed8; } .text-blue-800 { color: #1e40af; } .text-blue-900 { color: #1e3a8a; }
    .text-amber-700 { color: #b45309; } .text-emerald-700 { color: #047857; } .text-indigo-900 { color: #312e81; } .text-red-600 { color: #dc2626; } .text-green-600 { color: #16a34a; }
    .text-\\[9px\\] { font-size: 9px; } .text-\\[10px\\] { font-size: 10px; } .text-\\[11px\\] { font-size: 11px; }
    .text-xs { font-size: 0.75rem; } .text-sm { font-size: 0.875rem; } .text-base, .text-md { font-size: 1rem; } .text-lg { font-size: 1.125rem; } .text-xl { font-size: 1.25rem; } .text-2xl { font-size: 1.5rem; }
    .font-medium { font-weight: 500; } .font-semibold { font-weight: 600; } .font-bold { font-weight: 700; } .font-black { font-weight: 900; }
    .uppercase { text-transform: uppercase; } .tracking-tight { letter-spacing: -0.025em; } .tracking-wider { letter-spacing: 0.05em; } .tracking-widest { letter-spacing: 0.1em; }
    .leading-relaxed { line-height: 1.625; } .leading-tight { line-height: 1.25; }
    .text-center { text-align: center; } .text-right { text-align: right; }
    .whitespace-nowrap { white-space: nowrap; } .truncate { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .opacity-0 { opacity: 0; } .opacity-30 { opacity: 0.3; } .opacity-100 { opacity: 1; }
    .pointer-events-none { pointer-events: none; }
    .shadow-sm { box-shadow: 0 1px 2px 0 rgb(0 0 0 / 0.05); }
    .bg-black\\/60, .bg-gray-900\\/60 { background: rgb(17 24 39 / 0.6); }
    .bg-blue-50\\/40 { background: rgb(239 246 255 / 0.4); } .bg-blue-50\\/80 { background: rgb(239 246 255 / 0.8); } .bg-gray-50\\/70 { background: rgb(249 250 251 / 0.7); }
    .z-\\[150\\] { z-index: 150; } .z-\\[200\\] { z-index: 200; }
    .scroll-mt-24 { scroll-margin-top: 6rem; }
    .right-\\[50\\%\\] { right: 50%; } .left-\\[50\\%\\] { left: 50%; } .top-3\\.5 { top: 0.875rem; } .top-4 { top: 1rem; } .right-4 { right: 1rem; }
    .w-\\[50vw\\] { width: 50vw; } .w-\\[200vw\\] { width: 200vw; } .pr-16 { padding-right: 4rem; } .pl-16 { padding-left: 4rem; }
    .border-r { border-right: 1px solid #e5e7eb; } .border-b { border-bottom: 1px solid #e5e7eb; }
    .transition, .transition-all, .transition-opacity { transition: none; }
    @media (min-width: 640px) {
      .sm\\:flex-row { flex-direction: row; }
      .sm\\:items-center { align-items: center; }
      .sm\\:items-end { align-items: flex-end; }
      .sm\\:justify-between { justify-content: space-between; }
      .sm\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .sm\\:p-5 { padding: 1.25rem; }
      .sm\\:h-56 { height: 14rem; }
      .sm\\:text-xs { font-size: 0.75rem; }
    }
    @media (min-width: 768px) {
      .md\\:flex-row { flex-direction: row; }
      .md\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .md\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .md\\:px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
      .md\\:px-10 { padding-left: 2.5rem; padding-right: 2.5rem; }
      .md\\:p-6 { padding: 1.5rem; }
      .md\\:mb-0 { margin-bottom: 0; }
      .md\\:mt-0 { margin-top: 0; }
    }
    @media (min-width: 1024px) {
      .lg\\:flex-row { flex-direction: row; }
      .lg\\:items-start { align-items: flex-start; }
      .lg\\:items-center { align-items: center; }
      .lg\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .lg\\:grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
      .lg\\:px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
    }
    @media (min-width: 1280px) {
      .xl\\:flex-row { flex-direction: row; }
      .xl\\:items-start { align-items: flex-start; }
      .xl\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .xl\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
      .xl\\:grid-cols-6 { grid-template-columns: repeat(6, minmax(0, 1fr)); }
      .xl\\:p-4 { padding: 1rem; }
      .xl\\:p-5 { padding: 1.25rem; }
      .xl\\:text-2xl { font-size: 1.5rem; }
    }
  `;
  const style = document.createElement('style');
  style.setAttribute('data-sw32-stub', 'tailwind-substitute');
  style.textContent = css;
  document.head.appendChild(style);
})();
"""

# Deterministic Plotly substitute that honours layout.margin & legend placement and
# exposes exact plot-area and legend bounding boxes in DOM attributes for measurement.
PLOTLY_STUB_JS = r"""
(() => {
  window.__plotlyCalls = [];
  const SVG_NS = 'http://www.w3.org/2000/svg';
  const makeEl = (tag, attrs = {}) => {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    return el;
  };
  const renderStub = (target, traces, layout, config) => {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (!el) return;
    window.__plotlyCalls.push({
      id: el.id,
      traces: traces.map(t => ({ name: t.name || '', x: Array.isArray(t.x) ? t.x : [], y: Array.isArray(t.y) ? t.y : [], type: t.type || 'scatter' })),
      layout: JSON.parse(JSON.stringify(layout || {})),
      config: JSON.parse(JSON.stringify(config || {}))
    });
    const rect = el.getBoundingClientRect();
    const width = Math.max(120, Math.round(rect.width || el.clientWidth || 320));
    const height = Math.max(100, Math.round(rect.height || el.clientHeight || 250));
    const m = Object.assign({ t: 80, r: 80, l: 80, b: 80 }, (layout && layout.margin) || {});
    const plotW = Math.max(20, width - m.l - m.r);
    const plotH = Math.max(20, height - m.t - m.b);
    const svg = makeEl('svg', {
      width, height, viewBox: `0 0 ${width} ${height}`,
      'data-sw32-stub': 'plotly-substitute',
      'data-margin-l': m.l, 'data-margin-r': m.r, 'data-margin-t': m.t, 'data-margin-b': m.b,
      style: 'display:block;width:100%;height:100%;'
    });
    svg.appendChild(makeEl('rect', {
      class: 'sw32-plot-frame',
      x: m.l, y: m.t, width: plotW, height: plotH,
      fill: '#f8fafc', stroke: '#cbd5e1', 'stroke-width': 1
    }));
    const showLegend = layout && layout.showlegend !== false;
    if (showLegend) {
      const leg = layout.legend || {};
      const legY = typeof leg.y === 'number' ? leg.y : 1;
      const anchorBottom = leg.yanchor === 'bottom';
      const legTop = anchorBottom
        ? m.t - (legY - 1) * plotH - 18
        : m.t - (legY - 1) * plotH;
      const legH = 18;
      const legBottom = legTop + legH;
      const legRect = makeEl('rect', {
        class: 'sw32-legend-box',
        x: m.l, y: legTop, width: plotW, height: legH,
        fill: 'rgba(37,99,235,0.08)', stroke: 'rgba(37,99,235,0.35)', 'stroke-width': 1,
        'data-legend-top': legTop, 'data-legend-bottom': legBottom,
        'data-legend-xanchor': leg.xanchor || 'left'
      });
      svg.appendChild(legRect);
      const label = makeEl('text', {
        x: leg.xanchor === 'center' ? m.l + plotW / 2 : m.l + 4,
        y: legTop + 13,
        'text-anchor': leg.xanchor === 'center' ? 'middle' : 'start',
        'font-size': 10, fill: '#374151'
      });
      label.textContent = traces.map(t => t.name || 'Series').join(' · ');
      svg.appendChild(label);
    }
    const vals = traces.flatMap(t => (Array.isArray(t.y) ? t.y.filter(v => typeof v === 'number' && Number.isFinite(v)) : []));
    const minY = vals.length ? Math.min(...vals) : 0;
    const maxY = vals.length ? Math.max(...vals) : 1;
    const spanY = maxY - minY || 1;
    traces.forEach((t, ti) => {
      const pts = Array.isArray(t.y) ? t.y : [];
      if (!pts.length) return;
      const stroke = (t.line && t.line.color) || (t.marker && typeof t.marker.color === 'string' && t.marker.color) || ['#2563eb', '#dc2626', '#10b981', '#f59e0b'][ti % 4];
      const d = pts.map((val, idx) => {
        const px = m.l + (pts.length > 1 ? (idx / (pts.length - 1)) * plotW : plotW / 2);
        const py = typeof val === 'number' && Number.isFinite(val)
          ? m.t + plotH - ((val - minY) / spanY) * plotH
          : m.t + plotH / 2;
        return `${idx === 0 ? 'M' : 'L'}${px.toFixed(1)},${py.toFixed(1)}`;
      }).join(' ');
      svg.appendChild(makeEl('path', { d, fill: 'none', stroke, 'stroke-width': 2 }));
    });
    el.innerHTML = '';
    el.appendChild(svg);
    el.dataset.sw32Rendered = '1';
  };
  window.Plotly = {
    newPlot: renderStub,
    purge: (el) => { const node = typeof el === 'string' ? document.getElementById(el) : el; if (node) node.innerHTML = ''; },
    Plots: { resize: () => {} }
  };
})();
"""


def load_fixture_json(kind: str) -> dict[str, Any]:
    script = (
        "const f = require('./tests/sw32/fixtures.cjs');"
        f"const data = f.build{kind}Fixture();"
        "process.stdout.write(JSON.stringify({ data, snapshots: f.buildSnapshotRows(data, 2) }));"
    )
    out = subprocess.check_output(["node", "-e", script], cwd=REPO_ROOT, text=True)
    return json.loads(out)


def prepare_html(mode: str, workdir: Path) -> None:
    if mode == "baseline":
        html = subprocess.check_output(["git", "show", f"{BASE_SHA}:sethimacro.html"], cwd=REPO_ROOT, text=True)
    else:
        html = (REPO_ROOT / "sethimacro.html").read_text(encoding="utf-8")
    (workdir / "sethimacro.html").write_text(html, encoding="utf-8")
    for name in ["sethiway-header.css", "sethiway-members.js", "sethiway-history.js", "tool-navigation.js", "logo.png"]:
        src = REPO_ROOT / name
        if src.exists():
            target = workdir / name
            if name.endswith(".png"):
                target.write_bytes(src.read_bytes())
            else:
                target.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")


def start_server(directory: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)
        def log_message(self, format, *args):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def make_router(fixture_bundle: dict[str, Any], scenario: str, request_log: list[str]):
    data = fixture_bundle["data"]
    snapshots = fixture_bundle["snapshots"]
    endpoint_map = {
        "pillar-jobs": data["jobs"],
        "pillar-rates": data["rates"],
        "pillar-gdp": data["gdp"],
        "pillar-fx": data["fx"],
        "quant-signals": data["sig"],
        "calendar-timeline": data["cal"],
        "pillar-yield-curve": data["yieldCurveData"],
        "pillar-commodities": data["commData"],
        "macro-ai": data["ai"],
    }

    def handle(route):
        url = route.request.url
        if url.startswith("http://127.0.0.1"):
            route.continue_()
            return
        if "cdn.tailwindcss.com" in url:
            route.fulfill(status=200, content_type="application/javascript", body=TAILWIND_STUB_JS)
            return
        if "cdn.plot.ly" in url:
            route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB_JS)
            return
        if "sethimacro_public_snapshots" in url:
            request_log.append(f"snapshot:{url}")
            if "snapshot_key=eq.macro-ai" in url:
                body = [{"payload": data["ai"], "generated_at": snapshots[0]["generated_at"]}]
            elif scenario == "cached_only":
                body = snapshots
            elif scenario == "missing":
                body = []
            else:
                body = []
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
            return
        if "sethimacro.sethiway.com/api/" in url:
            key = url.rsplit("/", 1)[-1].split("?", 1)[0]
            request_log.append(f"api:{key}")
            if scenario == "cached_only":
                route.fulfill(status=503, content_type="application/json", body='{"error":"offline"}')
                return
            if key in endpoint_map:
                route.fulfill(status=200, content_type="application/json", body=json.dumps(endpoint_map[key]))
                return
        route.abort()

    return handle


def wait_for_dashboard(page) -> None:
    page.wait_for_function(
        "() => document.getElementById('macro-dashboard-content')?.classList.contains('opacity-100')",
        timeout=10000,
    )
    page.wait_for_timeout(150)


def measure_layout(page) -> dict[str, Any]:
    return page.evaluate(
        r"""() => {
      const pillars = ['job-market', 'inflation-rates', 'gdp-output', 'currencies', 'pillar-commodities'];
      const headerAlignment = pillars.map(id => {
        const sec = document.getElementById(id);
        const h2 = sec?.querySelector('h2');
        const panel = sec?.querySelector('[id^="ai-"]')?.parentElement;
        if (!h2 || !panel) return { id, missing: true };
        const hr = h2.getBoundingClientRect();
        const pr = panel.getBoundingClientRect();
        return {
          id,
          stacked: hr.bottom <= pr.top + 1,
          h2CenterY: Math.round((hr.top + hr.bottom) / 2 * 10) / 10,
          panelCenterY: Math.round((pr.top + pr.bottom) / 2 * 10) / 10,
          centerDeltaPx: Math.round(Math.abs(((hr.top + hr.bottom) / 2) - ((pr.top + pr.bottom) / 2)) * 10) / 10,
          h2Bottom: Math.round(hr.bottom * 10) / 10,
          panelTop: Math.round(pr.top * 10) / 10
        };
      });

      const greyBoxCount = [...document.querySelectorAll('[id$="-metric-strip"] .bg-gray-50, [id$="-metric-strip"] .border-gray-200')].length;

      const chartRect = (id) => {
        const el = document.getElementById(id);
        const svg = el?.querySelector('svg');
        const frame = svg?.querySelector('.sw32-plot-frame');
        const leg = svg?.querySelector('.sw32-legend-box');
        if (!el || !svg || !frame) return null;
        const fr = frame.getBoundingClientRect();
        const sr = svg.getBoundingClientRect();
        const lr = leg ? leg.getBoundingClientRect() : null;
        return {
          id,
          top: Math.round(fr.top * 10) / 10,
          bottom: Math.round(fr.bottom * 10) / 10,
          height: Math.round(fr.height * 10) / 10,
          width: Math.round(fr.width * 10) / 10,
          marginL: Number(svg.dataset.marginL),
          marginR: Number(svg.dataset.marginR),
          marginT: Number(svg.dataset.marginT),
          marginB: Number(svg.dataset.marginB),
          legendClipped: lr ? (lr.top < sr.top - 0.5 || lr.bottom > fr.top + 0.5) : false,
          legendTopRel: lr ? Math.round((lr.top - sr.top) * 10) / 10 : null
        };
      };

      const pairDiff = (aId, bId) => {
        const a = chartRect(aId), b = chartRect(bId);
        if (!a || !b) return { pair: [aId, bId], missing: true };
        return {
          pair: [aId, bId],
          topDeltaPx: Math.round(Math.abs(a.top - b.top) * 10) / 10,
          bottomDeltaPx: Math.round(Math.abs(a.bottom - b.bottom) * 10) / 10,
          heightDeltaPx: Math.round(Math.abs(a.height - b.height) * 10) / 10,
          marginMatch: a.marginL === b.marginL && a.marginR === b.marginR && a.marginT === b.marginT && a.marginB === b.marginB,
          a, b
        };
      };

      return {
        innerWidth: window.innerWidth,
        scrollWidth: document.documentElement.scrollWidth,
        overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
        greyBoxCount,
        headerAlignment,
        pairs: [
          pairDiff('chart-unemp', 'chart-wages'),
          pairDiff('chart-jolts', 'chart-nfp'),
          pairDiff('chart-cb-rates', 'chart-spreads'),
          pairDiff('chart-spreads', 'chart-inflation'),
          pairDiff('chart-real-yields', 'chart-yield-spread')
        ]
      };
    }"""
    )


def run(mode: str, executable_path: str | None) -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    workdir = RESULTS_DIR / f"_site_{mode}"
    workdir.mkdir(parents=True, exist_ok=True)
    prepare_html(mode, workdir)
    server, port = start_server(workdir)
    url = f"http://127.0.0.1:{port}/sethimacro.html"

    full_fixture = load_fixture_json("Macro")
    missing_fixture = load_fixture_json("Missing")

    report: dict[str, Any] = {
        "mode": mode,
        "baseSha": BASE_SHA,
        "offlineSubstitutes": {
            "css": "Minimal local Tailwind utility stub (NOT real Tailwind CDN)",
            "charts": "Deterministic SVG plot/margin/legend stub (NOT real Plotly 2.24.1)"
        },
        "viewports": {},
        "checks": []
    }

    def record(name: str, ok: bool, detail: Any = None) -> None:
        report["checks"].append({"name": name, "ok": ok, "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'}: {name}" + (f" ({detail})" if detail is not None else ""))

    launch_args = {"headless": True}
    if executable_path:
        launch_args["executable_path"] = executable_path
    elif Path("/usr/bin/google-chrome").exists():
        launch_args["executable_path"] = "/usr/bin/google-chrome"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_args)

            # 1. Geometry & Read more checks at 320, 390, 1280, 1440 px
            for width, height in [(320, 700), (390, 844), (1280, 800), (1440, 900)]:
                context = browser.new_context(viewport={"width": width, "height": height})
                page = context.new_page()
                errors: list[str] = []
                req_log: list[str] = []
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.route("**/*", make_router(full_fixture, "live", req_log))
                page.goto(url, wait_until="domcontentloaded")
                wait_for_dashboard(page)

                before = measure_layout(page)
                # Expand Read more on all 5 pillars
                for btn in page.locator('button[onclick^="toggleMacroInsight"]').all():
                    btn.click()
                page.wait_for_timeout(80)
                after_expand = measure_layout(page)

                report["viewports"][f"{width}x{height}"] = {
                    "beforeExpand": before,
                    "afterExpand": after_expand,
                    "pageErrors": errors,
                }

                record(f"{width}px no page errors", len(errors) == 0, errors or None)
                record(f"{width}px no horizontal overflow (stub CSS)", before["overflowPx"] == 0, f"{before['overflowPx']}px")
                record(f"{width}px zero small grey boxes in metric strips", before["greyBoxCount"] == 0, f"count={before['greyBoxCount']}")

                if width < 1024:
                    all_stacked = all(h.get("stacked") for h in after_expand["headerAlignment"])
                    record(f"{width}px pillar headings stack cleanly above panels", all_stacked, [h["stacked"] for h in after_expand["headerAlignment"]])
                else:
                    max_delta_before = max(h.get("centerDeltaPx", 999) for h in before["headerAlignment"])
                    max_delta_after = max(h.get("centerDeltaPx", 999) for h in after_expand["headerAlignment"])
                    record(f"{width}px headings vertically centred (collapsed)", max_delta_before <= 2.0, f"maxDelta={max_delta_before}px")
                    record(f"{width}px headings vertically centred (after Read more)", max_delta_after <= 2.0, f"maxDelta={max_delta_after}px")
                    unemp_pair = before["pairs"][0]
                    jolts_pair = before["pairs"][1]
                    record(
                        f"{width}px Unemp vs Wages plot alignment",
                        not unemp_pair.get("missing") and unemp_pair["topDeltaPx"] <= 1 and unemp_pair["bottomDeltaPx"] <= 1 and unemp_pair["marginMatch"],
                        {"topDelta": unemp_pair.get("topDeltaPx"), "bottomDelta": unemp_pair.get("bottomDeltaPx"), "marginMatch": unemp_pair.get("marginMatch")},
                    )
                    record(
                        f"{width}px JOLTS vs NFP plot alignment",
                        not jolts_pair.get("missing") and jolts_pair["topDeltaPx"] <= 1 and jolts_pair["bottomDeltaPx"] <= 1 and jolts_pair["marginMatch"],
                        {"topDelta": jolts_pair.get("topDeltaPx"), "bottomDelta": jolts_pair.get("bottomDeltaPx"), "marginMatch": jolts_pair.get("marginMatch")},
                    )
                    clipped = [pair["a"]["id"] for pair in before["pairs"] if pair.get("a", {}).get("legendClipped")] + [
                        pair["b"]["id"] for pair in before["pairs"] if pair.get("b", {}).get("legendClipped")
                    ]
                    record(f"{width}px no clipped Plotly legends", len(clipped) == 0, sorted(set(clipped)) or None)

                context.close()

            # 2. Period switching + keyboard access (1280x800 laptop)
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            req_log = []
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.route("**/*", make_router(full_fixture, "live", req_log))
            page.goto(url, wait_until="domcontentloaded")
            wait_for_dashboard(page)
            before_reqs = len(req_log)

            btn_1y = page.locator('#job-market button[data-period="1Y"]')
            has_controls = btn_1y.count() == 1
            if has_controls:
                btn_1y.focus()
                page.keyboard.press("Enter")
                page.wait_for_timeout(80)
                pressed_1y = btn_1y.get_attribute("aria-pressed") == "true"
                unemp_1y = page.evaluate("() => window.__plotlyCalls.filter(c => c.id === 'chart-unemp').at(-1)?.traces[0].x.length")
                btn_all = page.locator('#job-market button[data-period="ALL"]')
                btn_all.focus()
                page.keyboard.press("Space")
                page.wait_for_timeout(80)
                unemp_all = page.evaluate("() => window.__plotlyCalls.filter(c => c.id === 'chart-unemp').at(-1)?.traces[0].x.length")
                inf_3y = page.locator('#inflation-rates button[data-period="3Y"]')
                inf_3y.click()
                page.wait_for_timeout(80)
                cpi_3y = page.evaluate("() => window.__plotlyCalls.filter(c => c.id === 'chart-inflation').at(-1)?.traces[0].x.length")
                no_extra_reqs = len(req_log) == before_reqs
                record("Keyboard period switching (Labour 1Y/All, Inflation 3Y, 0 live requests)", pressed_1y and (12 <= unemp_1y <= 13) and unemp_1y < unemp_all and (36 <= cpi_3y <= 37) and no_extra_reqs, {"unemp1Y": unemp_1y, "unempAll": unemp_all, "cpi3Y": cpi_3y, "extraReqs": len(req_log) - before_reqs})

                # Info modal open via Enter + Escape close + focus return
                info_btn = page.locator('#chart-unemp').locator('..').locator('..').locator('button[onclick*="modal-unemp"]')
                info_btn.focus()
                page.keyboard.press("Enter")
                modal_open = not page.locator('#modal-unemp').evaluate("el => el.classList.contains('hidden')")
                page.keyboard.press("Escape")
                modal_closed = page.locator('#modal-unemp').evaluate("el => el.classList.contains('hidden')")
                focus_returned = page.evaluate("() => document.activeElement?.getAttribute('onclick')?.includes('modal-unemp') || false")
                record("Info modal keyboard Enter/Escape & focus restore", modal_open and modal_closed and focus_returned, {"open": modal_open, "closed": modal_closed, "focusReturned": focus_returned})
            else:
                record("Labour & Inflation period controls present", False, "No data-period buttons found")
                record("Info modal keyboard Enter/Escape & focus restore", False, "Skipped on missing control markup")
            ctx.close()

            # 3. Missing data scenario (390x844 phone)
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.route("**/*", make_router(missing_fixture, "missing", []))
            page.goto(url, wait_until="domcontentloaded")
            try:
                wait_for_dashboard(page)
                wages_txt = page.locator("#chart-wages").inner_text()
                unemp_txt = page.locator("#chart-unemp").inner_text()
                term_txt = page.locator("#chart-term-structure").inner_text()
                record(
                    "Missing data displays empty states without errors",
                    len(errors) == 0 and ("unavailable" in wages_txt.lower()) and ("unavailable" in unemp_txt.lower()) and ("unavailable" in term_txt.lower()),
                    {"errors": errors, "wages": wages_txt[:60], "unemp": unemp_txt[:60], "term": term_txt[:60]},
                )
            except Exception as exc:
                record("Missing data displays empty states without errors", False, {"timeoutOrError": str(exc).splitlines()[0], "errors": errors})
            ctx.close()

            # 4. Cached warning scenario (snapshot succeeds, live API returns 503)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.route("**/*", make_router(full_fixture, "cached_only", []))
            page.goto(url, wait_until="domcontentloaded")
            try:
                wait_for_dashboard(page)
                page.wait_for_timeout(200)
                status_txt = page.locator("#macro-data-status").inner_text()
                record(
                    "Cached warning preserves age and never claims Live data",
                    len(errors) == 0 and ("cached" in status_txt.lower()) and ("2h ago" in status_txt.lower()) and ("live data" not in status_txt.lower()),
                    {"status": status_txt, "errors": errors},
                )
            except Exception as exc:
                record("Cached warning preserves age and never claims Live data", False, {"timeoutOrError": str(exc).splitlines()[0], "errors": errors})
            ctx.close()

            browser.close()
    finally:
        server.shutdown()

    passed = sum(1 for c in report["checks"] if c["ok"])
    total = len(report["checks"])
    report["summary"] = {"passed": passed, "total": total, "failed": total - passed}
    out_file = RESULTS_DIR / f"{mode}-browser.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nBrowser summary ({mode}): {passed}/{total} PASS, {total - passed} FAIL -> {out_file}")
    return 0 if passed == total else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "verify"], required=True)
    parser.add_argument("--executable-path", default=None)
    args = parser.parse_args()
    return run(args.mode, args.executable_path)


if __name__ == "__main__":
    raise SystemExit(main())
