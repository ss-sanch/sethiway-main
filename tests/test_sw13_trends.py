#!/usr/bin/env python3
"""
SW-13 Playwright Browser Verification: SethiStock Cash Translation (Revenue vs FCF & FCF Margin).

Verifies at mobile (390x844), desktop (1440x900), and narrow mobile (320x844) using
synthetic local fixtures only (zero live production or public CDN network requests):
1. Normal MSFT flow: Annual -> Quarterly -> TTM switches, 1Y/3Y/MAX window switches,
   zero extra/duplicate SEC requests, zero duplicated charts, expand modal + Escape
   focus return, keyboard period selection, and intact DCF/LBO valuation outputs.
2. Negative cash flow (NEGF): 200 revenue and -10 FCF displays -$10 and -5% across
   both Annual and Quarterly periods, while 0 FCF displays $0 and 0%.
3. Sparse / missing vs zero / non-positive revenue (SPRS): distinguishes Missing from $0,
   preserves negative FCF, marks FCF margin unavailable for non-positive or missing
   revenue and missing FCF, and handles 1-period sparse quarterly switch cleanly.
4. All non-positive revenue (ZERO): renders Revenue vs FCF ($0 vs -$10/-$20) and marks
   the FCF Margin chart unavailable with no fabricated 0% margin.
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
import urllib.parse
from typing import Any

from playwright.async_api import Page, Route, async_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw13-trends-fixtures.json"

ALLOWED_LOCAL_HOSTS = {"127.0.0.1", "localhost"}
MOCKED_HOSTS = {
    "sethistock-api.onrender.com",
    "sethimacro.onrender.com",
    "gqqftksplktxfrilltsx.supabase.co",
    "api.web3forms.com",
    "cdn.tailwindcss.com",
    "cdn.plot.ly",
    "cdn.jsdelivr.net",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
}

TEST_TAILWIND_CSS = r"""
*, *::before, *::after { box-sizing: border-box; }
[hidden] { display: none !important; }
.hidden { display: none !important; }
body { margin: 0; font-family: 'Liberation Sans', Arial, sans-serif; color: #111827; background: #f9fafb; }
h1, h2, h3, h4, h5, h6, p { margin: 0; }
img, svg { max-width: 100%; height: auto; }
button, a, input, select, textarea { font: inherit; }
a { color: inherit; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
.block { display: block; }
.inline-block { display: inline-block; }
.inline-flex { display: inline-flex; }
.flex { display: flex; }
.flex-1 { flex: 1 1 0%; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.flex-grow { flex-grow: 1; }
.shrink-0 { flex-shrink: 0; }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.items-end { align-items: flex-end; }
.justify-center { justify-content: center; }
.justify-between { justify-content: space-between; }
.self-start { align-self: flex-start; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr); }
.grid-cols-1 { grid-template-columns: minmax(0, 1fr); }
.grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.grid > * { min-width: 0; }
.w-full { width: 100%; }
.w-\[calc\(100vw-2rem\)\] { width: calc(100vw - 2rem); }
.max-w-full { max-width: 100%; }
.max-w-\[1600px\] { max-width: 1600px; }
.max-w-\[1800px\] { max-width: 1800px; }
.max-w-xl { max-width: 36rem; }
.max-w-2xl { max-width: 42rem; }
.max-w-md { max-width: 28rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.relative { position: relative; }
.absolute { position: absolute; }
.fixed { position: fixed; }
.sticky { position: sticky; }
.inset-0 { inset: 0; }
.top-0 { top: 0; }
.top-full { top: 100%; }
.left-0 { left: 0; }
.left-1\/2 { left: 50%; }
.-translate-x-1\/2 { transform: translateX(-50%); }
.z-10 { z-index: 10; }
.z-50 { z-index: 50; }
.w-3\.5 { width: 0.875rem; }
.h-3\.5 { height: 0.875rem; }
.w-4 { width: 1rem; }
.h-4 { height: 1rem; }
.w-5 { width: 1.25rem; }
.h-5 { height: 1.25rem; }
.w-6 { width: 1.5rem; }
.h-6 { height: 1.5rem; }
.w-7 { width: 1.75rem; }
.h-7 { height: 1.75rem; }
.h-56 { height: 14rem; }
.h-\[330px\] { height: 330px; }
.h-\[500px\] { height: 360px; }
.max-h-48 { max-height: 12rem; }
.min-h-0 { min-height: 0; }
.min-w-0 { min-width: 0; }
.overflow-hidden { overflow: hidden; }
.overflow-x-auto { overflow-x: auto; }
.overflow-y-auto { overflow-y: auto; }
.break-words { overflow-wrap: anywhere; }
.leading-snug { line-height: 1.375; }
.truncate { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.whitespace-nowrap { white-space: nowrap; }
.tabular-nums { font-variant-numeric: tabular-nums; }
.p-1 { padding: 0.25rem; }
.p-3 { padding: 0.75rem; }
.p-3\.5 { padding: 0.875rem; }
.p-4 { padding: 1rem; }
.p-5 { padding: 1.25rem; }
.p-6 { padding: 1.5rem; }
.px-2 { padding-left: 0.5rem; padding-right: 0.5rem; }
.px-2\.5 { padding-left: 0.625rem; padding-right: 0.625rem; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.px-7 { padding-left: 1.75rem; padding-right: 1.75rem; }
.py-0\.5 { padding-top: 0.125rem; padding-bottom: 0.125rem; }
.py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; }
.py-1\.5 { padding-top: 0.375rem; padding-bottom: 0.375rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
.py-3\.5 { padding-top: 0.875rem; padding-bottom: 0.875rem; }
.pt-3 { padding-top: 0.75rem; }
.pt-4 { padding-top: 1rem; }
.pt-8 { padding-top: 2rem; }
.pb-4 { padding-bottom: 1rem; }
.pb-6 { padding-bottom: 1.5rem; }
.pb-7 { padding-bottom: 1.75rem; }
.pb-20 { padding-bottom: 5rem; }
.mt-0\.5 { margin-top: 0.125rem; }
.mt-1 { margin-top: 0.25rem; }
.mt-2 { margin-top: 0.5rem; }
.mt-4 { margin-top: 1rem; }
.mt-5 { margin-top: 1.25rem; }
.mt-10 { margin-top: 2.5rem; }
.mb-1\.5 { margin-bottom: 0.375rem; }
.mb-2 { margin-bottom: 0.5rem; }
.mb-5 { margin-bottom: 1.25rem; }
.mb-6 { margin-bottom: 1.5rem; }
.my-4 { margin-top: 1rem; margin-bottom: 1rem; }
.gap-1 { gap: 0.25rem; }
.gap-1\.5 { gap: 0.375rem; }
.gap-2 { gap: 0.5rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
.gap-5 { gap: 1.25rem; }
.gap-6 { gap: 1.5rem; }
.space-x-1 > * + * { margin-left: 0.25rem; }
.space-x-2 > * + * { margin-left: 0.5rem; }
.space-y-8 > * + * { margin-top: 2rem; }
.border { border: 1px solid #e5e7eb; }
.border-t { border-top: 1px solid #e5e7eb; }
.border-b { border-bottom: 1px solid #e5e7eb; }
.border-collapse { border-collapse: collapse; }
.border-none { border: 0; }
.border-amber-200 { border-color: #fde68a; }
.border-blue-200 { border-color: #bfdbfe; }
.border-emerald-100 { border-color: #d1fae5; }
.border-emerald-200 { border-color: #a7f3d0; }
.border-gray-100 { border-color: #f3f4f6; }
.border-gray-200 { border-color: #e5e7eb; }
.border-red-200 { border-color: #fecaca; }
.border-slate-200 { border-color: #e2e8f0; }
.rounded-md { border-radius: 0.375rem; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-2xl { border-radius: 1rem; }
.rounded-full { border-radius: 9999px; }
.bg-white { background-color: #ffffff; }
.bg-gray-50 { background-color: #f9fafb; }
.bg-gray-50\/50 { background-color: rgba(249, 250, 251, 0.5); }
.bg-gray-100 { background-color: #f3f4f6; }
.bg-amber-50 { background-color: #fffbeb; }
.bg-blue-50 { background-color: #eff6ff; }
.bg-blue-600 { background-color: #2563eb; }
.bg-emerald-50 { background-color: #ecfdf5; }
.bg-red-50 { background-color: #fef2f2; }
.bg-slate-50 { background-color: #f8fafc; }
.shadow-sm { box-shadow: 0 1px 2px 0 rgb(0 0 0 / 0.05); }
.text-left { text-align: left; }
.text-right { text-align: right; }
.text-center { text-align: center; }
.text-white { color: #ffffff; }
.text-amber-700 { color: #b45309; }
.text-amber-800 { color: #92400e; }
.text-amber-900 { color: #78350f; }
.text-blue-600 { color: #2563eb; }
.text-blue-700 { color: #1d4ed8; }
.text-emerald-700 { color: #047857; }
.text-emerald-800 { color: #065f46; }
.text-gray-400 { color: #9ca3af; }
.text-gray-500 { color: #6b7280; }
.text-gray-600 { color: #4b5563; }
.text-gray-700 { color: #374151; }
.text-gray-800 { color: #1f2937; }
.text-gray-900 { color: #111827; }
.text-red-600 { color: #dc2626; }
.text-red-700 { color: #b91c1c; }
.text-slate-600 { color: #475569; }
.text-slate-700 { color: #334155; }
.text-\[9px\] { font-size: 9px; line-height: 1.25; }
.text-\[10px\] { font-size: 10px; line-height: 1.35; }
.text-\[11px\] { font-size: 11px; line-height: 1.4; }
.text-xs { font-size: 0.75rem; line-height: 1rem; }
.text-sm { font-size: 0.875rem; line-height: 1.25rem; }
.text-base { font-size: 1rem; line-height: 1.5rem; }
.text-lg { font-size: 1.125rem; line-height: 1.75rem; }
.text-2xl { font-size: 1.5rem; line-height: 2rem; }
.text-3xl { font-size: 1.875rem; line-height: 2.25rem; }
.text-4xl { font-size: 2.25rem; line-height: 2.5rem; }
.text-5xl { font-size: 3rem; line-height: 1; }
.font-light { font-weight: 300; }
.font-medium { font-weight: 500; }
.font-semibold { font-weight: 600; }
.font-bold { font-weight: 700; }
.font-black { font-weight: 900; }
.uppercase { text-transform: uppercase; }
.tracking-wider { letter-spacing: 0.05em; }
.tracking-widest { letter-spacing: 0.1em; }
@media (min-width: 640px) {
  .sm\:flex-row { flex-direction: row; }
  .sm\:items-center { align-items: center; }
  .sm\:self-auto { align-self: auto; }
  .sm\:p-4 { padding: 1rem; }
  .sm\:p-5 { padding: 1.25rem; }
  .sm\:px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
  .sm\:px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
  .sm\:text-sm { font-size: 0.875rem; line-height: 1.25rem; }
  .sm\:text-lg { font-size: 1.125rem; line-height: 1.75rem; }
}
@media (min-width: 768px) {
  .md\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .md\:px-8 { padding-left: 2rem; padding-right: 2rem; }
  .md\:px-10 { padding-left: 2.5rem; padding-right: 2.5rem; }
}
@media (min-width: 1024px) {
  .lg\:flex-row { flex-direction: row; }
  .lg\:items-start { align-items: flex-start; }
  .lg\:items-end { align-items: flex-end; }
  .lg\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .lg\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (min-width: 1280px) {
  .xl\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .xl\:col-span-2 { grid-column: span 2 / span 2; }
}
@media (min-width: 1536px) {
  .\32xl\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
"""

TEST_TAILWIND_JS = f"""
window.tailwind = {{ config: {{}} }};
(() => {{
  if (document.getElementById('sw13-test-tailwind')) return;
  const st = document.createElement('style');
  st.id = 'sw13-test-tailwind';
  st.textContent = {json.dumps(TEST_TAILWIND_CSS)};
  (document.head || document.documentElement).appendChild(st);
}})();
"""

TEST_PLOTLY_JS = r"""
(() => {
  const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const renderSvg = (target, traces, layout) => {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (!el || el.is_null_shield) return Promise.resolve();
    const traceList = Array.isArray(traces) ? traces : [];
    const layoutObj = layout || {};
    el.data = traceList;
    el.layout = layoutObj;
    el._fullLayout = layoutObj;
    el.classList.add('js-plotly-plot');

    const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : { width: 320, height: 224 };
    const w = Math.max(260, Math.round(rect.width || 320));
    const h = Math.max(190, Math.round((layoutObj && layoutObj.height) || rect.height || 224));
    const padL = 38;
    const padR = 12;
    const padT = 18;
    const padB = 34;
    const plotW = Math.max(60, w - padL - padR);
    const plotH = Math.max(60, h - padT - padB);

    const first = traceList[0] || {};
    const xs = Array.isArray(first.x) ? first.x : [];
    const n = Math.max(1, xs.length);
    let minVal = 0;
    let maxVal = 0;
    traceList.forEach(tr => {
      const ys = Array.isArray(tr.y) ? tr.y : (Array.isArray(tr.close) ? tr.close : []);
      ys.forEach(v => {
        if (v !== null && v !== undefined && Number.isFinite(Number(v))) {
          minVal = Math.min(minVal, Number(v));
          maxVal = Math.max(maxVal, Number(v));
        }
      });
    });
    if (minVal === maxVal) maxVal = minVal + 1;
    const span = maxVal - minVal;
    const yPos = v => padT + ((maxVal - v) / span) * plotH;
    const zeroY = yPos(0);

    let shapesSvg = '<line x1="' + padL + '" y1="' + zeroY.toFixed(1) + '" x2="' + (w - padR) + '" y2="' + zeroY.toFixed(1) + '" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="3 2"/>';
    const slotW = plotW / n;
    const isBar = traceList.some(tr => tr.type === 'bar');
    if (isBar && xs.length) {
      const barTraces = traceList.filter(tr => tr.type === 'bar');
      const m = Math.max(1, barTraces.length);
      const groupW = Math.max(6, slotW * 0.72);
      const barW = Math.max(3, groupW / m - 2);
      barTraces.forEach((tr, ti) => {
        const ys = Array.isArray(tr.y) ? tr.y : [];
        const colors = tr.marker && tr.marker.color;
        const labels = Array.isArray(tr.text) ? tr.text : [];
        ys.forEach((raw, idx) => {
          if (raw === null || raw === undefined || !Number.isFinite(Number(raw))) return;
          const val = Number(raw);
          const color = Array.isArray(colors) ? (colors[idx] || '#2563eb') : (colors || '#2563eb');
          const x = padL + idx * slotW + (slotW - groupW) / 2 + ti * (barW + 2);
          const vy = yPos(val);
          const top = Math.min(zeroY, vy);
          const bh = Math.max(2, Math.abs(zeroY - vy));
          shapesSvg += '<rect class="js-bar" x="' + x.toFixed(1) + '" y="' + top.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + bh.toFixed(1) + '" rx="2" fill="' + esc(color) + '"/>';
          if (tr.textposition === 'outside' && labels[idx]) {
            const ty = val < 0 ? top + bh + 10 : top - 3;
            shapesSvg += '<text x="' + (x + barW / 2).toFixed(1) + '" y="' + ty.toFixed(1) + '" text-anchor="middle" font-size="9" fill="#334155">' + esc(labels[idx]) + '</text>';
          }
        });
      });
    } else {
      shapesSvg += '<g class="scatterlayer"><path class="js-line" d="M ' + padL + ' ' + Math.round(h * 0.72) + ' L ' + Math.round(w * 0.5) + ' ' + Math.round(h * 0.45) + ' L ' + (w - padR) + ' ' + Math.round(h * 0.25) + '" fill="none" stroke="#2563eb" stroke-width="2.2"/></g>';
    }

    const step = Math.max(1, Math.ceil(xs.length / 6));
    let xTicks = '';
    xs.forEach((lbl, idx) => {
      if (idx % step !== 0 && idx !== xs.length - 1) return;
      const cx = padL + idx * slotW + slotW / 2;
      xTicks += '<text x="' + cx.toFixed(1) + '" y="' + (h - 10) + '" text-anchor="middle" font-size="9" fill="#64748b">' + esc(String(lbl).slice(0, 10)) + '</text>';
    });
    const yTitle = layoutObj.yaxis && layoutObj.yaxis.title && layoutObj.yaxis.title.text ? layoutObj.yaxis.title.text : '';
    const unitTag = yTitle ? '<text x="6" y="13" font-size="9" font-weight="700" fill="#64748b">' + esc(yTitle) + '</text>' : '';

    el.innerHTML =
      '<div class="plot-container plotly"><div class="svg-container" style="position:relative;width:100%;height:' + h + 'px;">' +
      '<svg class="main-svg" width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '" style="width:100%;height:100%;" role="img" aria-label="Chart">' +
      '<rect x="1" y="1" width="' + (w - 2) + '" height="' + (h - 2) + '" rx="8" fill="#ffffff" stroke="#e2e8f0"/>' +
      unitTag + shapesSvg + xTicks +
      '</svg></div></div>';
    return Promise.resolve(el);
  };
  window.Plotly = {
    react: renderSvg,
    newPlot: renderSvg,
    relayout: () => Promise.resolve(),
    purge: (target) => {
      const el = typeof target === 'string' ? document.getElementById(target) : target;
      if (el && !el.is_null_shield) {
        el.innerHTML = '';
        delete el.data;
        delete el.layout;
        delete el._fullLayout;
      }
    },
    Plots: { resize: () => Promise.resolve() }
  };
})();
"""


class QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class ReusableThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_local_server() -> tuple[ReusableThreadingHTTPServer, str]:
    handler = functools.partial(QuietHTTPRequestHandler, directory=str(REPO_ROOT))
    server = ReusableThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def load_fixtures() -> dict[str, Any]:
    data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    tickers = data["tickers"]

    # MISM: NEGF with FY2025 FCF end changed to 2025-06-30 while Revenue remains 2025-12-31.
    mism = copy.deepcopy(tickers["NEGF"])
    mism["quote"]["ticker"] = "MISM"
    mism["stock"]["ticker"] = "MISM"
    mism["sec"]["annual"]["ticker"] = "MISM"
    mism["sec"]["annual"]["metrics"]["free_cash_flow"]["series"][2]["end"] = "2025-06-30"
    tickers["MISM"] = mism

    # MISR: Reversed conflicting dates (Revenue 2025-06-30, FCF 2025-12-31) and reversed input order.
    misr = copy.deepcopy(tickers["NEGF"])
    misr["quote"]["ticker"] = "MISR"
    misr["stock"]["ticker"] = "MISR"
    misr["sec"]["annual"]["ticker"] = "MISR"
    rev_series = list(reversed(misr["sec"]["annual"]["metrics"]["revenue"]["series"]))
    rev_series[0]["end"] = "2025-06-30"
    fcf_series = list(reversed(misr["sec"]["annual"]["metrics"]["free_cash_flow"]["series"]))
    misr["sec"]["annual"]["metrics"] = {
        "free_cash_flow": {
            "unit": misr["sec"]["annual"]["metrics"]["free_cash_flow"]["unit"],
            "series": fcf_series,
        },
        "revenue": {
            "unit": misr["sec"]["annual"]["metrics"]["revenue"]["unit"],
            "series": rev_series,
        },
    }
    tickers["MISR"] = misr

    # QMIS: Sparse quarterly history with unmatched quarters, zero FCF (0%), and matching -5%.
    qmis = copy.deepcopy(tickers["SPRS"])
    qmis["quote"]["ticker"] = "QMIS"
    qmis["stock"]["ticker"] = "QMIS"
    qmis["sec"]["annual"]["ticker"] = "QMIS"
    qmis["sec"]["quarterly"] = {
        "ticker": "QMIS",
        "period": "quarterly",
        "period_engine_version": "2d-v1",
        "source": "Synthetic Sparse Quarterly Fixture",
        "metrics": {
            "free_cash_flow": {
                "unit": "USD",
                "series": [
                    {"end": "2025-12-31", "label": "Q4 2025", "value": -10},
                    {"end": "2025-09-30", "label": "Q3 2025", "value": 0},
                    {"end": "2025-06-30", "label": "Q2 2025", "value": -5},
                ],
            },
            "revenue": {
                "unit": "USD",
                "series": [
                    {"end": "2025-12-31", "label": "Q4 2025", "value": 200},
                    {"end": "2025-09-30", "label": "Q3 2025", "value": 150},
                    {"end": "2025-03-31", "label": "Q1 2025", "value": 100},
                ],
            },
        },
    }
    tickers["QMIS"] = qmis

    return data


def make_route_handler(fixtures: dict[str, Any], network_log: dict[str, Any]):
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }

    def fulfill_json(route: Route, payload: Any, status: int = 200) -> asyncio.Future[Any]:
        return route.fulfill(
            status=status,
            content_type="application/json",
            headers=cors_headers,
            body=json.dumps(payload),
        )

    async def handle_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""

        if host in ALLOWED_LOCAL_HOSTS:
            await route.continue_()
            return

        if host == "cdn.tailwindcss.com":
            network_log["cdn_stubbed"].append(url)
            await route.fulfill(status=200, content_type="application/javascript", body=TEST_TAILWIND_JS)
            return

        if host == "cdn.plot.ly":
            network_log["cdn_stubbed"].append(url)
            await route.fulfill(status=200, content_type="application/javascript", body=TEST_PLOTLY_JS)
            return

        if host == "cdn.jsdelivr.net":
            network_log["cdn_stubbed"].append(url)
            await route.fulfill(status=200, content_type="application/javascript", body="window.supabase = null;")
            return

        if host in MOCKED_HOSTS and route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=cors_headers, body="")
            return

        if host == "gqqftksplktxfrilltsx.supabase.co":
            network_log["api_calls"].append(url)
            await fulfill_json(route, [])
            return

        if host == "sethimacro.onrender.com":
            network_log["api_calls"].append(url)
            await fulfill_json(route, fixtures["pillar_rates"])
            return

        if host == "api.web3forms.com":
            network_log["api_calls"].append(url)
            await fulfill_json(route, {"success": True})
            return

        if host == "sethistock-api.onrender.com":
            network_log["api_calls"].append(url)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path == "/api/runtime/status":
                await fulfill_json(route, fixtures["runtime_status"])
                return
            if path.startswith("/api/telemetry/"):
                await fulfill_json(route, {"ok": True})
                return
            if path == "/api/peers":
                await fulfill_json(route, fixtures["peers"])
                return
            if path.startswith("/api/research/"):
                await fulfill_json(route, fixtures["research"])
                return
            if path.startswith("/api/quote/"):
                ticker = path.split("/")[-1].upper()
                data = fixtures["tickers"].get(ticker)
                await fulfill_json(route, data["quote"] if data else {"detail": "Not found"}, 200 if data else 404)
                return
            if path.startswith("/api/stock/"):
                ticker = path.split("/")[-1].upper()
                data = fixtures["tickers"].get(ticker)
                await fulfill_json(route, data["stock"] if data else {"detail": "Not found"}, 200 if data else 404)
                return
            if path.startswith("/api/chart/"):
                ticker = path.split("/")[-1].upper()
                data = fixtures["tickers"].get(ticker)
                preview = data["stock"]["chart_preview"] if data else {"dates": [], "opens": [], "highs": [], "lows": [], "closes": []}
                await fulfill_json(route, preview)
                return
            if path.startswith("/api/sec/"):
                parts = path.strip("/").split("/")
                ticker = parts[2].upper() if len(parts) >= 3 else ""
                period = (qs.get("period") or ["annual"])[0]
                if ticker in fixtures["tickers"] and period in fixtures["tickers"][ticker]["sec"]:
                    network_log["sec_calls"].append({"ticker": ticker, "period": period, "url": url})
                    await fulfill_json(route, fixtures["tickers"][ticker]["sec"][period])
                    return
                await fulfill_json(route, {"detail": "SEC period unavailable"}, 404)
                return

            await fulfill_json(route, {"ok": True})
            return

        network_log["blocked_external"].append(url)
        await route.abort()

    return handle_route


async def search_and_wait_sec(page: Page, ticker: str, expected_period_badge: str = "Annual") -> None:
    await page.fill("#ticker-input", ticker)
    await page.click("#search-btn")
    await page.wait_for_function(
        """({ ticker, expectedBadge }) => {
            const dash = document.getElementById('dashboard');
            const displayTicker = (document.getElementById('display-ticker')?.textContent || '').trim();
            const status = (document.getElementById('financial-history-status')?.textContent || '').trim();
            const badge = (document.getElementById('fin-period-fcf-trans-rev-fcf')?.textContent || '').trim();
            const btn = document.getElementById('search-btn');
            return dash && !dash.classList.contains('hidden')
                && displayTicker === ticker
                && btn && !btn.disabled
                && status.includes('SEC EDGAR')
                && badge === expectedBadge;
        }""",
        arg={"ticker": ticker, "expectedBadge": expected_period_badge},
        timeout=15000,
    )


async def read_panel_snapshot(page: Page) -> dict[str, Any]:
    return await page.evaluate(
        """() => {
            const revPlot = document.getElementById('fcf-trans-rev-fcf');
            const marginPlot = document.getElementById('fcf-trans-margin');
            const rows = Array.from(document.querySelectorAll('#fcf-translation-table-body tr')).map(tr => ({
                key: tr.dataset.fcfRowKey || null,
                selected: tr.getAttribute('aria-selected'),
                cells: Array.from(tr.querySelectorAll('td')).map(td => (td.textContent || '').replace(/\\s+/g, ' ').trim())
            }));
            const section = document.getElementById('financial-fcf-translation');
            const sectionRect = section?.getBoundingClientRect();
            const titlesUnclipped = ['#fcf-translation-heading', '[data-financial-card="fcf-trans-rev-fcf"] h4', '[data-financial-card="fcf-trans-margin"] h4']
                .every(sel => {
                    const el = document.querySelector(sel);
                    return el && el.scrollWidth <= el.clientWidth + 1;
                });
            return {
                innerWidth: window.innerWidth,
                scrollWidth: document.documentElement.scrollWidth,
                horizontalOverflowPx: document.documentElement.scrollWidth - window.innerWidth,
                translationSectionOverflowPx: section ? (section.scrollWidth - section.clientWidth) : null,
                titlesUnclipped,
                sectionRect: sectionRect ? {
                    left: Number(sectionRect.left.toFixed(2)),
                    right: Number(sectionRect.right.toFixed(2)),
                    width: Number(sectionRect.width.toFixed(2))
                } : null,
                periodBadge: (document.getElementById('fcf-translation-period-badge')?.textContent || '').trim(),
                unitsBadge: (document.getElementById('fcf-translation-units-badge')?.textContent || '').trim(),
                verdict: (document.getElementById('fcf-translation-verdict')?.textContent || '').trim(),
                statRev: (document.getElementById('fcf-trans-stat-rev')?.textContent || '').trim(),
                statRevMeta: (document.getElementById('fcf-trans-stat-rev-meta')?.textContent || '').trim(),
                statFcf: (document.getElementById('fcf-trans-stat-fcf')?.textContent || '').trim(),
                statFcfMeta: (document.getElementById('fcf-trans-stat-fcf-meta')?.textContent || '').trim(),
                statMargin: (document.getElementById('fcf-trans-stat-margin')?.textContent || '').trim(),
                statMarginMeta: (document.getElementById('fcf-trans-stat-margin-meta')?.textContent || '').trim(),
                statWindowLabel: (document.getElementById('fcf-trans-stat-window-label')?.textContent || '').trim(),
                statWindow: (document.getElementById('fcf-trans-stat-window')?.textContent || '').trim(),
                statWindowMeta: (document.getElementById('fcf-trans-stat-window-meta')?.textContent || '').trim(),
                selectedReadout: (document.getElementById('fcf-translation-selected-readout')?.textContent || '').trim(),
                revFcfChartTraces: Array.isArray(revPlot?.data) ? revPlot.data.map(t => ({
                    name: t.name,
                    x: t.x,
                    y: t.y,
                    text: t.text
                })) : [],
                revFcfPlaceholder: (revPlot?.querySelector('[data-financial-placeholder="1"]')?.textContent || '').trim(),
                marginChartTraces: Array.isArray(marginPlot?.data) ? marginPlot.data.map(t => ({
                    name: t.name,
                    x: t.x,
                    y: t.y,
                    text: t.text
                })) : [],
                marginPlaceholder: (marginPlot?.querySelector('[data-financial-placeholder="1"]')?.textContent || '').trim(),
                tableRows: rows,
                valSnapPrice: (document.getElementById('val-snap-price')?.textContent || '').trim(),
                valSnapImplied: (document.getElementById('val-snap-implied')?.textContent || '').trim(),
                valTargetExit: (document.getElementById('val-target-exit')?.textContent || '').trim(),
                valTargetGordon: (document.getElementById('val-target-gordon')?.textContent || '').trim(),
                lboIrr: (document.getElementById('lbo-irr')?.textContent || '').trim(),
                lboMom: (document.getElementById('lbo-mom')?.textContent || '').trim(),
                duplicateCheck: {
                    translationSections: document.querySelectorAll('#financial-fcf-translation').length,
                    revFcfCharts: document.querySelectorAll('#fcf-trans-rev-fcf').length,
                    marginCharts: document.querySelectorAll('#fcf-trans-margin').length,
                    indRevCards: document.querySelectorAll('[data-financial-card="ind-rev"]').length,
                    indFcfCards: document.querySelectorAll('[data-financial-card="ind-fcf"]').length,
                    indMarginsCards: document.querySelectorAll('[data-financial-card="ind-margins"]').length
                }
            };
        }"""
    )


async def run_viewport_suite(
    browser: Any,
    base_url: str,
    fixtures: dict[str, Any],
    viewport_name: str,
    width: int,
    height: int,
    screenshot_dir: pathlib.Path | None,
) -> dict[str, Any]:
    network_log: dict[str, Any] = {
        "api_calls": [],
        "sec_calls": [],
        "cdn_stubbed": [],
        "blocked_external": [],
    }
    console_errors: list[str] = []
    page_errors: list[str] = []

    context = await browser.new_context(viewport={"width": width, "height": height})
    await context.route("**/*", make_route_handler(fixtures, network_log))
    page = await context.new_page()
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    checks: dict[str, bool] = {}
    details: dict[str, Any] = {}

    try:
        await page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")

        # 1. MSFT normal Annual -> Quarterly -> TTM -> Window -> Cache reuse -> Expand Modal -> Valuation intact.
        await search_and_wait_sec(page, "MSFT", "Annual")
        msft_annual = await read_panel_snapshot(page)
        details["msft_annual"] = {
            "periodBadge": msft_annual["periodBadge"],
            "statRev": msft_annual["statRev"],
            "statFcf": msft_annual["statFcf"],
            "statMargin": msft_annual["statMargin"],
            "overflow": msft_annual["horizontalOverflowPx"],
        }

        if screenshot_dir is not None:
            await page.locator("#financial-fcf-translation").scroll_into_view_if_needed()
            await page.screenshot(path=str(screenshot_dir / f"{viewport_name}_01_msft_annual.png"))

        checks["msft_no_duplicate_charts"] = all(v == 1 for v in msft_annual["duplicateCheck"].values())
        checks["msft_annual_overflow_zero"] = msft_annual["horizontalOverflowPx"] <= 0
        checks["msft_titles_unclipped"] = (
            msft_annual["titlesUnclipped"] is True
            and msft_annual["translationSectionOverflowPx"] == 0
        )
        checks["msft_annual_badges_units"] = (
            msft_annual["periodBadge"] == "Annual · MAX"
            and "USD" in msft_annual["unitsBadge"]
            and "%" in msft_annual["unitsBadge"]
        )
        checks["msft_annual_6_periods_aligned"] = (
            len(msft_annual["revFcfChartTraces"]) == 2
            and len(msft_annual["revFcfChartTraces"][0]["y"]) == 6
            and len(msft_annual["marginChartTraces"]) == 1
            and len(msft_annual["marginChartTraces"][0]["y"]) == 6
            and len(msft_annual["tableRows"]) == 6
        )
        checks["msft_annual_fiscal_date_present"] = (
            "2025-06-30" in msft_annual["tableRows"][0]["cells"][0]
            and msft_annual["tableRows"][0]["cells"][3] == "28.8%"
        )
        checks["msft_valuation_intact"] = (
            msft_annual["valSnapPrice"] == "$428.50"
            and msft_annual["valSnapImplied"].endswith("%")
            and msft_annual["valTargetExit"].startswith("$")
            and msft_annual["valTargetGordon"].startswith("$")
            and msft_annual["lboIrr"].endswith("%")
            and msft_annual["lboMom"].endswith("x")
        )

        # Switch to Quarterly
        sec_before_q = len(network_log["sec_calls"])
        await page.click('.financial-period-btn[data-financial-period="quarterly"]')
        await page.wait_for_function(
            "() => (document.getElementById('fin-period-fcf-trans-rev-fcf')?.textContent || '').trim() === 'Quarterly'",
            timeout=10000,
        )
        msft_quarterly = await read_panel_snapshot(page)
        sec_after_q = len(network_log["sec_calls"])

        if screenshot_dir is not None:
            await page.screenshot(path=str(screenshot_dir / f"{viewport_name}_02_msft_quarterly.png"))

        checks["msft_quarterly_one_request"] = (sec_after_q - sec_before_q) == 1
        checks["msft_quarterly_6_quarters"] = (
            msft_quarterly["periodBadge"] == "Quarterly · MAX"
            and len(msft_quarterly["tableRows"]) == 6
            and "2025-06-30" in msft_quarterly["tableRows"][0]["cells"][0]
            and "Q4 FY25" in msft_quarterly["tableRows"][0]["cells"][0]
        )

        # Switch window to 1Y (zero extra requests!)
        sec_before_win = len(network_log["sec_calls"])
        await page.click('.financial-window-btn[data-financial-window="1"]')
        msft_q_1y = await read_panel_snapshot(page)
        checks["msft_window_zero_requests"] = len(network_log["sec_calls"]) == sec_before_win
        checks["msft_quarterly_1y_filtered"] = (
            msft_q_1y["periodBadge"] == "Quarterly · 1Y"
            and len(msft_q_1y["tableRows"]) == 5
        )

        # Switch to TTM then back to Annual (Annual cached -> 0 extra requests!)
        await page.click('.financial-period-btn[data-financial-period="ttm"]')
        await page.wait_for_function(
            "() => (document.getElementById('fin-period-fcf-trans-rev-fcf')?.textContent || '').trim() === 'TTM'",
            timeout=10000,
        )
        msft_ttm = await read_panel_snapshot(page)
        checks["msft_ttm_rendered"] = msft_ttm["periodBadge"] == "TTM · 1Y" and len(msft_ttm["tableRows"]) >= 1

        sec_before_cached_annual = len(network_log["sec_calls"])
        await page.click('.financial-period-btn[data-financial-period="annual"]')
        await page.wait_for_function(
            "() => (document.getElementById('fin-period-fcf-trans-rev-fcf')?.textContent || '').trim() === 'Annual'",
            timeout=10000,
        )
        checks["msft_annual_reuses_cache_zero_requests"] = len(network_log["sec_calls"]) == sec_before_cached_annual

        # Reset window to MAX, test keyboard table row selection & expand modal
        await page.click('.financial-window-btn[data-financial-window="max"]')
        target_row_btn = page.locator('#fcf-translation-table-body button[data-fcf-row-key="2024-06-30"]')
        await target_row_btn.focus()
        await page.keyboard.press("Enter")
        selected_readout = (await page.text_content("#fcf-translation-selected-readout") or "").strip()
        checks["keyboard_row_select_updates_readout"] = (
            "FY2024" in selected_readout
            and "2024-06-30" in selected_readout
            and "USD" in selected_readout
            and "30.2%" in selected_readout
        )

        # Expand modal for FCF Margin and verify Escape closes & restores focus
        expand_btn = page.locator('button.financial-expand-btn[data-chart-id="fcf-trans-margin"]')
        await expand_btn.focus()
        await page.keyboard.press("Enter")
        await page.wait_for_selector("#financial-chart-modal", state="visible", timeout=5000)
        await page.wait_for_function(
            "() => Boolean(document.querySelector('#financial-expanded-plot svg.main-svg'))",
            timeout=5000,
        )
        modal_title = (await page.text_content("#financial-chart-modal h3") or "").strip()
        await page.keyboard.press("Escape")
        await page.wait_for_selector("#financial-chart-modal", state="detached", timeout=5000)
        active_after_esc = await page.evaluate("() => document.activeElement?.dataset?.chartId || null")
        checks["expand_modal_and_escape_focus"] = (
            modal_title == "FCF Margin" and active_after_esc == "fcf-trans-margin"
        )

        # 2. NEGF: 200 revenue & -10 FCF -> -5% (Annual & Quarterly), plus 0 FCF -> 0%.
        await search_and_wait_sec(page, "NEGF", "Annual")
        negf_annual = await read_panel_snapshot(page)
        details["negf_annual"] = {
            "statRev": negf_annual["statRev"],
            "statFcf": negf_annual["statFcf"],
            "statMargin": negf_annual["statMargin"],
            "overflow": negf_annual["horizontalOverflowPx"],
        }
        if screenshot_dir is not None:
            await page.locator("#financial-fcf-translation").scroll_into_view_if_needed()
            await page.screenshot(path=str(screenshot_dir / f"{viewport_name}_03_negf_negative_fcf.png"))

        checks["negf_annual_overflow_zero"] = negf_annual["horizontalOverflowPx"] <= 0
        checks["negf_200_rev_neg10_fcf_shows_neg5_pct"] = (
            negf_annual["statRev"] == "$200"
            and negf_annual["statFcf"] == "-$10"
            and negf_annual["statMargin"] == "-5%"
            and negf_annual["revFcfChartTraces"][1]["y"] == [10, 0, -10]
            and negf_annual["marginChartTraces"][0]["y"] == [10, 0, -5]
            and negf_annual["tableRows"][0]["cells"][1] == "$200"
            and negf_annual["tableRows"][0]["cells"][2] == "-$10"
            and negf_annual["tableRows"][0]["cells"][3] == "-5%"
            and negf_annual["tableRows"][1]["cells"][2] == "$0"
            and negf_annual["tableRows"][1]["cells"][3] == "0%"
        )

        await page.click('.financial-period-btn[data-financial-period="quarterly"]')
        await page.wait_for_function(
            "() => (document.getElementById('fin-period-fcf-trans-rev-fcf')?.textContent || '').trim() === 'Quarterly'",
            timeout=10000,
        )
        negf_quarterly = await read_panel_snapshot(page)
        checks["negf_quarterly_shows_neg5_pct"] = (
            negf_quarterly["statRev"] == "$200"
            and negf_quarterly["statFcf"] == "-$10"
            and negf_quarterly["statMargin"] == "-5%"
        )

        # 3. SPRS: Sparse history, missing vs zero, non-positive revenue, and single-period quarterly.
        await search_and_wait_sec(page, "SPRS", "Annual")
        sprs_annual = await read_panel_snapshot(page)
        details["sprs_annual"] = {
            "rows": sprs_annual["tableRows"],
            "overflow": sprs_annual["horizontalOverflowPx"],
        }
        if screenshot_dir is not None:
            await page.locator("#financial-fcf-translation").scroll_into_view_if_needed()
            await page.screenshot(path=str(screenshot_dir / f"{viewport_name}_04_sprs_sparse.png"))

        # Note tableRows are newest-first: [2025, 2024, 2022, 2021, 2020]
        checks["sprs_annual_overflow_zero"] = sprs_annual["horizontalOverflowPx"] <= 0
        checks["sprs_missing_vs_zero_and_non_positive"] = (
            len(sprs_annual["tableRows"]) == 5
            and sprs_annual["revFcfChartTraces"][0]["y"] == [0, -25, 200, None, 200]
            and sprs_annual["revFcfChartTraces"][1]["y"] == [-10, -5, None, -10, 0]
            and sprs_annual["marginChartTraces"][0]["y"] == [None, None, None, None, 0]
            and sprs_annual["tableRows"][0]["cells"][2] == "$0"
            and sprs_annual["tableRows"][0]["cells"][3] == "0%"
            and sprs_annual["tableRows"][1]["cells"][1] == "Missing"
            and "missing revenue" in sprs_annual["tableRows"][1]["cells"][3]
            and sprs_annual["tableRows"][2]["cells"][2] == "Missing"
            and "missing FCF" in sprs_annual["tableRows"][2]["cells"][3]
            and sprs_annual["tableRows"][3]["cells"][1] == "-$25"
            and "non-positive revenue" in sprs_annual["tableRows"][3]["cells"][3]
            and sprs_annual["tableRows"][4]["cells"][1] == "$0"
            and "non-positive revenue" in sprs_annual["tableRows"][4]["cells"][3]
        )

        await page.click('.financial-period-btn[data-financial-period="quarterly"]')
        await page.wait_for_function(
            "() => (document.getElementById('fin-period-fcf-trans-rev-fcf')?.textContent || '').trim() === 'Quarterly'",
            timeout=10000,
        )
        sprs_quarterly = await read_panel_snapshot(page)
        checks["sprs_sparse_single_quarterly"] = (
            len(sprs_quarterly["tableRows"]) == 1
            and sprs_quarterly["statRev"] == "$200"
            and sprs_quarterly["statFcf"] == "-$10"
            and sprs_quarterly["statMargin"] == "-5%"
        )

        # 4. ZERO: All non-positive revenue -> Revenue vs FCF renders, Margin chart shows unavailable message.
        await search_and_wait_sec(page, "ZERO", "Annual")
        zero_annual = await read_panel_snapshot(page)
        checks["zero_all_non_positive_margin_unavailable"] = (
            zero_annual["horizontalOverflowPx"] <= 0
            and len(zero_annual["revFcfChartTraces"]) == 2
            and len(zero_annual["marginChartTraces"]) == 0
            and "non-positive revenue" in zero_annual["marginPlaceholder"].lower()
            and zero_annual["statMargin"] == "Unavailable"
        )

        # 5. MISM: Conflicting dates under FY2025 (Revenue 2025-12-31 = $200, FCF 2025-06-30 = -$10).
        # Verify table, chart, and summary agree and never report -5% for incompatible dates.
        await search_and_wait_sec(page, "MISM", "Annual")
        mism_annual = await read_panel_snapshot(page)
        details["mism_annual"] = {
            "verdict": mism_annual["verdict"],
            "statRev": mism_annual["statRev"],
            "statFcf": mism_annual["statFcf"],
            "statMargin": mism_annual["statMargin"],
            "overflow": mism_annual["horizontalOverflowPx"],
        }
        if screenshot_dir is not None:
            await page.locator("#financial-fcf-translation").scroll_into_view_if_needed()
            await page.screenshot(path=str(screenshot_dir / f"{viewport_name}_05_mism_conflicting_dates.png"))

        checks["mism_overflow_and_titles_unclipped"] = (
            mism_annual["horizontalOverflowPx"] <= 0
            and mism_annual["titlesUnclipped"] is True
            and mism_annual["translationSectionOverflowPx"] == 0
        )
        checks["mism_chart_preserves_unmatched_dates"] = (
            len(mism_annual["revFcfChartTraces"]) == 2
            and mism_annual["revFcfChartTraces"][0]["x"] == ["2023", "2024", "2025-06-30", "2025-12-31"]
            and mism_annual["revFcfChartTraces"][0]["y"] == [100, 150, None, 200]
            and mism_annual["revFcfChartTraces"][1]["y"] == [10, 0, -10, None]
            and len(mism_annual["marginChartTraces"]) == 1
            and mism_annual["marginChartTraces"][0]["x"] == ["2023", "2024", "2025-06-30", "2025-12-31"]
            and mism_annual["marginChartTraces"][0]["y"] == [10, 0, None, None]
        )
        checks["mism_table_and_summary_agree"] = (
            len(mism_annual["tableRows"]) == 4
            and mism_annual["tableRows"][0]["key"] == "2025-12-31"
            and "2025-12-31" in mism_annual["tableRows"][0]["cells"][0]
            and mism_annual["tableRows"][0]["cells"][1] == "$200"
            and mism_annual["tableRows"][0]["cells"][2] == "Missing"
            and "missing FCF" in mism_annual["tableRows"][0]["cells"][3]
            and mism_annual["tableRows"][1]["key"] == "2025-06-30"
            and "2025-06-30" in mism_annual["tableRows"][1]["cells"][0]
            and mism_annual["tableRows"][1]["cells"][1] == "Missing"
            and mism_annual["tableRows"][1]["cells"][2] == "-$10"
            and "missing revenue" in mism_annual["tableRows"][1]["cells"][3]
            and mism_annual["tableRows"][2]["cells"][3] == "0%"
            and mism_annual["statRev"] == "$200"
            and "2025-12-31" in mism_annual["statRevMeta"]
            and mism_annual["statFcf"] == "Missing"
            and "2025-12-31" in mism_annual["statFcfMeta"]
            and "-$10" in mism_annual["statFcfMeta"]
            and "2025-06-30" in mism_annual["statFcfMeta"]
            and mism_annual["statMargin"] == "Unavailable"
            and "2025-12-31" in mism_annual["statMarginMeta"]
            and "missing FCF" in mism_annual["statMarginMeta"]
            and mism_annual["statWindow"] == "5%"
            and "2 of 4" in mism_annual["statWindowMeta"]
            and "Unmatched period ends" in mism_annual["verdict"]
            and "2025-12-31" in mism_annual["verdict"]
            and "2025-06-30" in mism_annual["verdict"]
        )
        mism_june_btn = page.locator('#fcf-translation-table-body button[data-fcf-row-key="2025-06-30"]')
        await mism_june_btn.focus()
        await page.keyboard.press("Enter")
        mism_readout = (await page.text_content("#fcf-translation-selected-readout") or "").strip()
        checks["mism_keyboard_row_select_unmatched_date"] = (
            "FY2025" in mism_readout
            and "2025-06-30" in mism_readout
            and "Revenue Missing" in mism_readout
            and "-$10" in mism_readout
            and "missing revenue" in mism_readout
        )

        # 6. MISR: Reversed conflicting dates & reversed input order (Rev 2025-06-30 = $200, FCF 2025-12-31 = -$10).
        await search_and_wait_sec(page, "MISR", "Annual")
        misr_annual = await read_panel_snapshot(page)
        checks["misr_reversed_order_table_chart_summary_agree"] = (
            misr_annual["horizontalOverflowPx"] <= 0
            and misr_annual["revFcfChartTraces"][0]["x"] == ["2023", "2024", "2025-06-30", "2025-12-31"]
            and misr_annual["revFcfChartTraces"][0]["y"] == [100, 150, 200, None]
            and misr_annual["revFcfChartTraces"][1]["y"] == [10, 0, None, -10]
            and misr_annual["marginChartTraces"][0]["y"] == [10, 0, None, None]
            and misr_annual["tableRows"][0]["key"] == "2025-12-31"
            and misr_annual["tableRows"][0]["cells"][1] == "Missing"
            and misr_annual["tableRows"][0]["cells"][2] == "-$10"
            and "missing revenue" in misr_annual["tableRows"][0]["cells"][3]
            and misr_annual["tableRows"][1]["key"] == "2025-06-30"
            and misr_annual["tableRows"][1]["cells"][1] == "$200"
            and misr_annual["tableRows"][1]["cells"][2] == "Missing"
            and "missing FCF" in misr_annual["tableRows"][1]["cells"][3]
            and misr_annual["statRev"] == "Missing"
            and "$200" in misr_annual["statRevMeta"]
            and "2025-06-30" in misr_annual["statRevMeta"]
            and misr_annual["statFcf"] == "-$10"
            and "2025-12-31" in misr_annual["statFcfMeta"]
            and misr_annual["statMargin"] == "Unavailable"
            and "missing revenue" in misr_annual["statMarginMeta"]
            and misr_annual["statWindow"] == "5%"
            and "Unmatched period ends" in misr_annual["verdict"]
        )

        # 7. QMIS: Sparse quarterly periods with unmatched quarter ends, zero FCF (0%), and matching -5%.
        await search_and_wait_sec(page, "QMIS", "Annual")
        await page.click('.financial-period-btn[data-financial-period="quarterly"]')
        await page.wait_for_function(
            "() => (document.getElementById('fin-period-fcf-trans-rev-fcf')?.textContent || '').trim() === 'Quarterly'",
            timeout=10000,
        )
        qmis_quarterly = await read_panel_snapshot(page)
        checks["qmis_sparse_quarterly_and_zero_fcf"] = (
            qmis_quarterly["horizontalOverflowPx"] <= 0
            and len(qmis_quarterly["tableRows"]) == 4
            and qmis_quarterly["revFcfChartTraces"][0]["y"] == [100, None, 150, 200]
            and qmis_quarterly["revFcfChartTraces"][1]["y"] == [None, -5, 0, -10]
            and qmis_quarterly["marginChartTraces"][0]["y"] == [None, None, 0, -5]
            and qmis_quarterly["tableRows"][0]["cells"][3] == "-5%"
            and qmis_quarterly["tableRows"][1]["cells"][2] == "$0"
            and qmis_quarterly["tableRows"][1]["cells"][3] == "0%"
            and "missing revenue" in qmis_quarterly["tableRows"][2]["cells"][3]
            and "missing FCF" in qmis_quarterly["tableRows"][3]["cells"][3]
            and qmis_quarterly["statRev"] == "$200"
            and qmis_quarterly["statFcf"] == "-$10"
            and qmis_quarterly["statMargin"] == "-5%"
            and qmis_quarterly["statWindow"] == "-2.5%"
            and "2 of 4" in qmis_quarterly["statWindowMeta"]
            and "negative (-$10)" in qmis_quarterly["verdict"].lower()
        )

        # 8. Narrow 320px section fit check (on desktop/mobile run, check 320 resize on final state)
        await page.set_viewport_size({"width": 320, "height": 844})
        narrow = await read_panel_snapshot(page)
        checks["translation_fits_320_viewport"] = (
            narrow["sectionRect"] is not None
            and narrow["sectionRect"]["left"] >= 0
            and narrow["sectionRect"]["right"] <= 320.5
        )

        checks["zero_console_errors"] = len(console_errors) == 0
        checks["zero_page_errors"] = len(page_errors) == 0
        checks["zero_blocked_external_requests"] = len(network_log["blocked_external"]) == 0

        return {
            "viewport": viewport_name,
            "size": {"width": width, "height": height},
            "checks": checks,
            "all_passed": all(checks.values()),
            "console_errors": console_errors,
            "page_errors": page_errors,
            "sec_request_count": len(network_log["sec_calls"]),
            "details": details,
        }
    finally:
        await context.close()


async def main_async(screenshot_dir: pathlib.Path | None, json_out: pathlib.Path | None) -> int:
    fixtures = load_fixtures()
    server, base_url = start_local_server()
    results: list[dict[str, Any]] = []

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                for vp_name, w, h in [("mobile_390", 390, 844), ("desktop_1440", 1440, 900)]:
                    res = await run_viewport_suite(browser, base_url, fixtures, vp_name, w, h, screenshot_dir)
                    results.append(res)
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()

    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    ok = True
    for r in results:
        status = "PASS" if r["all_passed"] else "FAIL"
        print(f"\n[{status}] {r['viewport']} ({r['size']['width']}x{r['size']['height']}) | sec_calls={r['sec_request_count']}")
        for name, passed in r["checks"].items():
            if not passed:
                ok = False
                print(f"  [FAIL] {name}")
            else:
                print(f"  [OK]   {name}")
        if r["console_errors"] or r["page_errors"]:
            ok = False
            print(f"  console_errors={r['console_errors']} page_errors={r['page_errors']}")

    if ok:
        print(f"\nSW-13 Playwright verification passed ({len(results)} / {len(results)} viewports).")
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SW-13 SethiStock Cash Translation Playwright tests.")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    args = parser.parse_args()
    if args.screenshot_dir is not None:
        args.screenshot_dir.mkdir(parents=True, exist_ok=True)
    return asyncio.run(main_async(args.screenshot_dir, args.json_out))


if __name__ == "__main__":
    sys.exit(main())
