#!/usr/bin/env python3
"""
SW-12 Combined Preview Playwright Integration Suite (async).

Exercises the combined behaviour of SW-02, SW-04, SW-05 and SW-07 from
gemini/sw-01b-mobile on mobile (390x844) and desktop (1440x900) using local
synthetic fixtures only (zero live production/CDN network calls):
1. Guest journey:
   - Homepage Continue hidden on first visit (zero tracking/API calls)
   - MSFT card navigation -> SethiStock styled layout + Plotly SVG charts
   - Visitor action row: Save + Watchlist & Workspace + Test risk visible,
     owner-only Add to Portfolio hidden
   - Visitor Save -> localStorage sethiWatchlist + Watchlist & Workspace panel
   - Delayed MSFT -> AAPL switch (concurrent async network delay; late MSFT
     quote/stock/chart/peers suppressed cleanly)
   - 503 failure -> Retry recovery on NVDA
   - Cached snapshot (10:30 UTC quote vs 16:00 UTC chart) + zero analysis price
     retaining Cached · 15 Dec 2026, 10:30 UTC, then Retry -> live $428.50 override
   - Keyboard Tab from Watchlist & Workspace -> Test risk -> Enter -> Market Risk Lab
     hypothetical MSFT example + baseline SVG charts + Existing portfolio protection
   - Dated Continue shortcut on homepage + Clear history preserving watchlist
2. Owner journey:
   - Mocked signed-in owner fixture (sethiway_is_owner=true) keeps Add to Portfolio
     accessible alongside Save, Watchlist & Workspace, and Test risk at 390 & 1440 px,
     and signing out hides owner access immediately
3. Pre-submit validation with SW-02 recovery banner:
   - Whitespace and invalid queries show both #error-banner and #error-message while
     keeping #retry-analysis-btn and #test-risk-link hidden with zero API calls
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import http.server
import json
import pathlib
import re
import socketserver
import sys
import threading
import urllib.parse
from typing import Any

from playwright.async_api import Page, Route, async_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SW02_FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw02-recovery-fixtures.json"
SW05_FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw05-risk-fixtures.json"

ALLOWED_LOCAL_HOSTS = {"127.0.0.1", "localhost"}
MOCKED_EXTERNAL_HOSTS = {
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

VIEWPORTS = [
    ("mobile_390", 390, 844),
    ("desktop_1440", 1440, 900),
]

TEST_TAILWIND_CSS = r"""
*, *::before, *::after { box-sizing: border-box; }
[hidden] { display: none !important; }
.hidden { display: none !important; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #111827; background: #f9fafb; }
img, svg { max-width: 100%; height: auto; }
button, a, input, select, textarea { font: inherit; }
a { color: inherit; }
.no-underline { text-decoration: none; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
.block { display: block; }
.inline-block { display: inline-block; }
.inline-flex { display: inline-flex; }
.flex { display: flex; }
.flex-1 { flex: 1 1 0%; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.grow { flex-grow: 1; }
.shrink-0 { flex-shrink: 0; }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.items-end { align-items: flex-end; }
.justify-center { justify-content: center; }
.justify-between { justify-content: space-between; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr); }
.grid-cols-1 { grid-template-columns: minmax(0, 1fr); }
.grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.col-span-2 { grid-column: span 2 / span 2; }
.col-span-3 { grid-column: span 3 / span 3; }
.grid > * { min-width: 0; }
.w-full { width: 100%; }
.w-3 { width: 0.75rem; }
.h-3 { height: 0.75rem; }
.w-4 { width: 1rem; }
.h-4 { height: 1rem; }
.w-5 { width: 1.25rem; }
.h-5 { height: 1.25rem; }
.w-6 { width: 1.5rem; }
.h-6 { height: 1.5rem; }
.h-8 { height: 2rem; }
.w-20 { width: 5rem; }
.w-36 { width: 9rem; }
.h-\[3px\] { height: 3px; }
.h-\[500px\] { height: 420px; }
.h-56 { height: 14rem; }
.min-h-screen { min-height: 100vh; }
.min-h-11 { min-height: 2.75rem; }
.min-h-\[76px\] { min-height: 76px; }
.max-h-\[172px\] { max-height: 172px; }
.max-w-full { max-width: 100%; }
.max-w-md { max-width: 28rem; }
.max-w-xl { max-width: 36rem; }
.max-w-2xl { max-width: 42rem; }
.max-w-4xl { max-width: 56rem; }
.max-w-5xl { max-width: 64rem; }
.max-w-\[1600px\] { max-width: 1600px; }
.max-w-\[1720px\] { max-width: 1720px; }
.mx-auto { margin-left: auto; margin-right: auto; }
.min-w-0 { min-width: 0; }
.overflow-hidden { overflow: hidden; }
.overflow-x-auto { overflow-x: auto; }
.overflow-y-auto { overflow-y: auto; }
.break-words { overflow-wrap: anywhere; }
.truncate { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.whitespace-nowrap { white-space: nowrap; }
.relative { position: relative; }
.absolute { position: absolute; }
.fixed { position: fixed; }
.inset-0 { inset: 0; }
.top-full { top: 100%; }
.left-0 { left: 0; }
.right-3 { right: 0.75rem; }
.top-2\.5 { top: 0.625rem; }
.z-10 { z-index: 10; }
.z-50 { z-index: 50; }
.p-1 { padding: 0.25rem; }
.p-2 { padding: 0.5rem; }
.p-3 { padding: 0.75rem; }
.p-3\.5 { padding: 0.875rem; }
.p-4 { padding: 1rem; }
.p-5 { padding: 1.25rem; }
.p-6 { padding: 1.5rem; }
.px-1 { padding-left: 0.25rem; padding-right: 0.25rem; }
.px-2 { padding-left: 0.5rem; padding-right: 0.5rem; }
.px-2\.5 { padding-left: 0.625rem; padding-right: 0.625rem; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
.px-7 { padding-left: 1.75rem; padding-right: 1.75rem; }
.py-0\.5 { padding-top: 0.125rem; padding-bottom: 0.125rem; }
.py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; }
.py-1\.5 { padding-top: 0.375rem; padding-bottom: 0.375rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
.py-2\.5 { padding-top: 0.625rem; padding-bottom: 0.625rem; }
.py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
.py-3\.5 { padding-top: 0.875rem; padding-bottom: 0.875rem; }
.py-10 { padding-top: 2.5rem; padding-bottom: 2.5rem; }
.pt-1 { padding-top: 0.25rem; }
.pt-2 { padding-top: 0.5rem; }
.pt-2\.5 { padding-top: 0.625rem; }
.pt-4 { padding-top: 1rem; }
.pt-5 { padding-top: 1.25rem; }
.pt-8 { padding-top: 2rem; }
.pb-2 { padding-bottom: 0.5rem; }
.pb-3 { padding-bottom: 0.75rem; }
.pb-4 { padding-bottom: 1rem; }
.pb-6 { padding-bottom: 1.5rem; }
.pb-7 { padding-bottom: 1.75rem; }
.pb-8 { padding-bottom: 2rem; }
.pb-20 { padding-bottom: 5rem; }
.pr-1 { padding-right: 0.25rem; }
.pr-7 { padding-right: 1.75rem; }
.mt-0\.5 { margin-top: 0.125rem; }
.mt-1 { margin-top: 0.25rem; }
.mt-1\.5 { margin-top: 0.375rem; }
.mt-2 { margin-top: 0.5rem; }
.mt-2\.5 { margin-top: 0.625rem; }
.mt-3 { margin-top: 0.75rem; }
.mt-4 { margin-top: 1rem; }
.mt-5 { margin-top: 1.25rem; }
.mt-6 { margin-top: 1.5rem; }
.mb-1 { margin-bottom: 0.25rem; }
.mb-1\.5 { margin-bottom: 0.375rem; }
.mb-2 { margin-bottom: 0.5rem; }
.mb-3 { margin-bottom: 0.75rem; }
.mb-4 { margin-bottom: 1rem; }
.mb-5 { margin-bottom: 1.25rem; }
.mb-6 { margin-bottom: 1.5rem; }
.gap-1 { gap: 0.25rem; }
.gap-1\.5 { gap: 0.375rem; }
.gap-2 { gap: 0.5rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
.gap-8 { gap: 2rem; }
.gap-10 { gap: 2.5rem; }
.gap-x-2 { column-gap: 0.5rem; }
.gap-y-1\.5 { row-gap: 0.375rem; }
.space-x-2 > * + * { margin-left: 0.5rem; }
.space-x-3 > * + * { margin-left: 0.75rem; }
.space-x-4 > * + * { margin-left: 1rem; }
.space-x-6 > * + * { margin-left: 1.5rem; }
.space-y-1\.5 > * + * { margin-top: 0.375rem; }
.space-y-8 > * + * { margin-top: 2rem; }
.rounded-md { border-radius: 0.375rem; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-2xl { border-radius: 1rem; }
.rounded-full { border-radius: 9999px; }
.border { border-width: 1px; border-style: solid; border-color: #e5e7eb; }
.border-t { border-top: 1px solid #e5e7eb; }
.border-b { border-bottom: 1px solid #e5e7eb; }
.border-none { border: 0; }
.border-amber-200 { border-color: #fde68a; }
.border-amber-300 { border-color: #fcd34d; }
.border-blue-100 { border-color: #dbeafe; }
.border-blue-200 { border-color: #bfdbfe; }
.border-blue-300 { border-color: #93c5fd; }
.border-emerald-200 { border-color: #a7f3d0; }
.border-gray-100 { border-color: #f3f4f6; }
.border-gray-200 { border-color: #e5e7eb; }
.border-gray-300 { border-color: #d1d5db; }
.border-indigo-100 { border-color: #e0e7ff; }
.border-indigo-200 { border-color: #c7d2fe; }
.border-red-200 { border-color: #fecaca; }
.border-slate-200 { border-color: #e2e8f0; }
.border-slate-300 { border-color: #cbd5e1; }
.border-violet-200 { border-color: #ddd6fe; }
.border-yellow-500 { border-color: #eab308; }
.bg-white { background-color: #ffffff; }
.bg-gray-50 { background-color: #f9fafb; }
.bg-gray-100 { background-color: #f3f4f6; }
.bg-gray-900 { background-color: #111827; }
.bg-gray-950 { background-color: #030712; }
.bg-amber-50 { background-color: #fffbeb; }
.bg-amber-50\/60 { background-color: rgba(255, 251, 235, 0.6); }
.bg-amber-50\/80 { background-color: rgba(255, 251, 235, 0.8); }
.bg-amber-600 { background-color: #d97706; }
.bg-blue-50 { background-color: #eff6ff; }
.bg-blue-50\/60 { background-color: rgba(239, 246, 255, 0.6); }
.bg-blue-50\/70 { background-color: rgba(239, 246, 255, 0.7); }
.bg-blue-100 { background-color: #dbeafe; }
.bg-blue-600 { background-color: #2563eb; }
.bg-emerald-50 { background-color: #ecfdf5; }
.bg-green-500 { background-color: #22c55e; }
.bg-indigo-50 { background-color: #eef2ff; }
.bg-red-50 { background-color: #fef2f2; }
.bg-red-50\/80 { background-color: rgba(254, 242, 242, 0.8); }
.bg-red-500 { background-color: #ef4444; }
.bg-red-600 { background-color: #dc2626; }
.bg-slate-50 { background-color: #f8fafc; }
.bg-slate-100 { background-color: #f1f5f9; }
.bg-violet-50\/60 { background-color: rgba(245, 243, 255, 0.6); }
.shadow-sm { box-shadow: 0 1px 2px 0 rgb(0 0 0 / 0.05); }
.text-left { text-align: left; }
.text-center { text-align: center; }
.text-white { color: #ffffff; }
.text-amber-700 { color: #b45309; }
.text-amber-800 { color: #92400e; }
.text-amber-900 { color: #78350f; }
.text-amber-950 { color: #451a03; }
.text-blue-600 { color: #2563eb; }
.text-blue-700 { color: #1d4ed8; }
.text-blue-800 { color: #1e40af; }
.text-blue-900 { color: #1e3a8a; }
.text-emerald-600 { color: #059669; }
.text-emerald-700 { color: #047857; }
.text-gray-400 { color: #9ca3af; }
.text-gray-500 { color: #6b7280; }
.text-gray-600 { color: #4b5563; }
.text-gray-700 { color: #374151; }
.text-gray-900 { color: #111827; }
.text-green-600 { color: #16a34a; }
.text-indigo-600 { color: #4f46e5; }
.text-indigo-700 { color: #4338ca; }
.text-red-500 { color: #ef4444; }
.text-red-600 { color: #dc2626; }
.text-red-700 { color: #b91c1c; }
.text-red-800 { color: #991b1b; }
.text-red-900 { color: #7f1d1d; }
.text-slate-500 { color: #64748b; }
.text-slate-600 { color: #475569; }
.text-slate-700 { color: #334155; }
.text-slate-800 { color: #1e293b; }
.text-violet-700 { color: #6d28d9; }
.text-yellow-600 { color: #ca8a04; }
.text-\[9px\] { font-size: 9px; line-height: 1.25; }
.text-\[10px\] { font-size: 10px; line-height: 1.35; }
.text-\[11px\] { font-size: 11px; line-height: 1.4; }
.text-xs { font-size: 0.75rem; line-height: 1rem; }
.text-sm { font-size: 0.875rem; line-height: 1.25rem; }
.text-lg { font-size: 1.125rem; line-height: 1.5rem; }
.text-xl { font-size: 1.25rem; line-height: 1.75rem; }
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
.tracking-tight { letter-spacing: -0.025em; }
.tracking-tighter { letter-spacing: -0.05em; }
.tabular-nums { font-variant-numeric: tabular-nums; }
.leading-relaxed { line-height: 1.625; }
.leading-snug { line-height: 1.375; }
.focus-visible\:outline:focus-visible { outline-style: solid; }
.focus-visible\:outline-2:focus-visible { outline-width: 2px; }
.focus-visible\:outline-offset-2:focus-visible { outline-offset: 2px; }
.focus-visible\:outline-blue-600:focus-visible { outline-color: #2563eb; }
.focus-visible\:outline-indigo-600:focus-visible { outline-color: #4f46e5; }
@media (min-width: 640px) {
  .sm\:flex { display: flex; }
  .sm\:flex-row { flex-direction: row; }
  .sm\:flex-wrap { flex-wrap: wrap; }
  .sm\:items-center { align-items: center; }
  .sm\:justify-between { justify-content: space-between; }
  .sm\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .sm\:w-auto { width: auto; }
  .sm\:px-4 { padding-left: 1rem; padding-right: 1rem; }
  .sm\:px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
  .sm\:p-4 { padding: 1rem; }
  .sm\:p-6 { padding: 1.5rem; }
  .sm\:gap-3 { gap: 0.75rem; }
  .sm\:text-sm { font-size: 0.875rem; line-height: 1.25rem; }
  .sm\:text-5xl { font-size: 3rem; line-height: 1; }
  .sm\:text-6xl { font-size: 3.75rem; line-height: 1; }
}
@media (min-width: 768px) {
  .md\:flex { display: flex; }
  .md\:flex-row { flex-direction: row; }
  .md\:items-end { align-items: flex-end; }
  .md\:justify-start { justify-content: flex-start; }
  .md\:justify-end { justify-content: flex-end; }
  .md\:text-right { text-align: right; }
  .md\:w-auto { width: auto; }
  .md\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .md\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .md\:px-8 { padding-left: 2rem; padding-right: 2rem; }
  .md\:px-10 { padding-left: 2.5rem; padding-right: 2.5rem; }
  .md\:p-8 { padding: 2rem; }
  .md\:mb-8 { margin-bottom: 2rem; }
  .md\:gap-2 { gap: 0.5rem; }
}
@media (min-width: 1024px) {
  .lg\:flex-row { flex-direction: row; }
  .lg\:justify-between { justify-content: space-between; }
  .lg\:w-auto { width: auto; }
  .lg\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (min-width: 1280px) {
  .xl\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .xl\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .xl\:col-span-2 { grid-column: span 2 / span 2; }
}
"""

TEST_TAILWIND_JS = f"""
window.tailwind = {{ config: {{}} }};
(() => {{
  if (document.getElementById('sw12-test-tailwind')) return;
  const st = document.createElement('style');
  st.id = 'sw12-test-tailwind';
  st.textContent = {json.dumps(TEST_TAILWIND_CSS)};
  (document.head || document.documentElement).appendChild(st);
}})();
"""

TEST_PLOTLY_JS = r"""
(() => {
  const renderSvg = (target, traces, layout) => {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (!el || el.is_null_shield) return Promise.resolve();
    const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : { width: 320, height: 220 };
    const w = Math.max(240, Math.round(rect.width || 320));
    const h = Math.max(180, Math.round((layout && layout.height) || rect.height || 220));
    const first = (Array.isArray(traces) && traces[0]) || {};
    const traceType = first.type || 'scatter';
    const points = Array.isArray(first.y) ? first.y : (Array.isArray(first.close) ? first.close : []);
    el.dataset.plotlyType = traceType;
    el.dataset.plotlyLastPoints = JSON.stringify(points);
    el.classList.add('js-plotly-plot');
    el.innerHTML =
      '<div class="plot-container plotly"><div class="svg-container" style="position:relative;width:' + w + 'px;height:' + h + 'px;">' +
      '<svg class="main-svg" width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Chart">' +
      '<rect x="1" y="1" width="' + (w - 2) + '" height="' + (h - 2) + '" rx="8" fill="#f8fafc" stroke="#e2e8f0"/>' +
      '<g class="scatterlayer"><path class="js-line" d="M 18 ' + Math.round(h * 0.72) + ' L ' + Math.round(w * 0.45) + ' ' + Math.round(h * 0.45) + ' L ' + (w - 18) + ' ' + Math.round(h * 0.22) + '" fill="none" stroke="#2563eb" stroke-width="2.5"/></g>' +
      '</svg></div></div>';
    return Promise.resolve(el);
  };
  window.Plotly = {
    react: renderSvg,
    newPlot: renderSvg,
    relayout: () => Promise.resolve(),
    purge: (target) => {
      const el = typeof target === 'string' ? document.getElementById(target) : target;
      if (el && !el.is_null_shield) el.innerHTML = '';
    },
    Plots: { resize: () => Promise.resolve() }
  };
})();
"""

STRIP_SUPABASE_SRI_INIT_JS = """
(() => {
  const origAppend = Element.prototype.append;
  const origAppendChild = Node.prototype.appendChild;
  function maybeStrip(node) {
    if (node && node.tagName === 'SCRIPT' && typeof node.src === 'string' && node.src.includes('supabase-js')) {
      node.removeAttribute('integrity');
      node.removeAttribute('crossorigin');
    }
    return node;
  }
  Element.prototype.append = function (...args) {
    args.forEach(maybeStrip);
    return origAppend.apply(this, args);
  };
  Node.prototype.appendChild = function (node) {
    maybeStrip(node);
    return origAppendChild.call(this, node);
  };
})();
"""


def make_supabase_stub_js(*, signed_in: bool = False, is_owner: bool = False, initial_watchlist: list[str] | None = None) -> str:
    cfg = json.dumps({
        "signed_in": signed_in,
        "is_owner": is_owner,
        "initial_watchlist": initial_watchlist or [],
    })
    return f"""
(() => {{
  const cfg = {cfg};
  const state = {{
    watchlist: [...cfg.initial_watchlist],
    signedIn: cfg.signed_in,
    isOwner: cfg.is_owner,
    authCallback: null,
    rpcCalls: [],
    upserts: [],
    session: {{
      access_token: 'synthetic-sw12-token',
      user: {{ id: 'sw12-owner-user', email: 'owner-fixture@sethiway.local', is_anonymous: false }}
    }}
  }};
  window.__sw12SupabaseMock = state;
  window.supabase = {{
    createClient() {{
      return {{
        auth: {{
          async getSession() {{
            return {{ data: {{ session: state.signedIn ? state.session : null }}, error: null }};
          }},
          onAuthStateChange(cb) {{
            state.authCallback = cb;
            return {{ data: {{ subscription: {{ unsubscribe() {{}} }} }} }};
          }},
          async signOut() {{
            state.signedIn = false;
            if (state.authCallback) state.authCallback('SIGNED_OUT', null);
            return {{ error: null }};
          }}
        }},
        async rpc(fnName) {{
          state.rpcCalls.push(fnName);
          if (fnName === 'sethiway_is_owner') {{
            return {{ data: state.signedIn ? Boolean(state.isOwner) : false, error: null }};
          }}
          return {{ data: null, error: null }};
        }},
        from(table) {{
          return {{
            select() {{
              const chain = {{
                eq() {{ return chain; }},
                in() {{ return chain; }},
                order() {{ return chain; }},
                abortSignal() {{ return Promise.resolve({{ data: [], error: null }}); }},
                then(resolve) {{
                  const rows = table === 'sethiway_member_watchlist'
                    ? state.watchlist.map(t => ({{ ticker: t }}))
                    : [];
                  return Promise.resolve({{ data: rows, error: null }}).then(resolve);
                }}
              }};
              return chain;
            }},
            async upsert(row) {{
              state.upserts.push(row);
              if (row?.ticker && !state.watchlist.includes(row.ticker)) state.watchlist.push(row.ticker);
              return {{ error: null }};
            }},
            delete() {{
              let eqCols = {{}};
              const chain = {{
                eq(c, v) {{ eqCols[c] = v; return chain; }},
                then(resolve) {{
                  if (eqCols.ticker) state.watchlist = state.watchlist.filter(t => t !== eqCols.ticker);
                  return Promise.resolve({{ error: null }}).then(resolve);
                }}
              }};
              return chain;
            }}
          }};
        }}
      }};
    }}
  }};
}})();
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
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def load_fixtures() -> dict[str, Any]:
    sw02 = json.loads(SW02_FIXTURES_PATH.read_text(encoding="utf-8"))
    sw05 = json.loads(SW05_FIXTURES_PATH.read_text(encoding="utf-8"))
    return {"sw02": sw02, "sw05": sw05}


async def install_routes(context: Any, fixtures: dict[str, Any], scenario_state: dict[str, Any], supabase_js: str) -> None:
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }

    async def fulfill_json(route: Route, body: Any, status: int = 200) -> None:
        await route.fulfill(status=status, content_type="application/json", headers=cors_headers, body=json.dumps(body))

    async def handle_route(route: Route) -> None:
        try:
            url = route.request.url
            parsed = urllib.parse.urlparse(url)
            host = parsed.hostname or ""
            path = parsed.path

            if host in ALLOWED_LOCAL_HOSTS:
                await route.continue_()
                return

            if host not in MOCKED_EXTERNAL_HOSTS:
                scenario_state["unexpected_external"].append(url)
                await route.abort()
                return

            if route.request.method == "OPTIONS":
                scenario_state["mocked_requests"].append(url)
                await route.fulfill(status=204, headers=cors_headers, body="")
                return

            if host == "cdn.tailwindcss.com":
                scenario_state["cdn_stubbed"].append(url)
                await route.fulfill(status=200, content_type="application/javascript", body=TEST_TAILWIND_JS)
                return

            if host == "cdn.plot.ly":
                scenario_state["cdn_stubbed"].append(url)
                await route.fulfill(status=200, content_type="application/javascript", body=TEST_PLOTLY_JS)
                return

            if host == "cdn.jsdelivr.net":
                scenario_state["cdn_stubbed"].append(url)
                await route.fulfill(status=200, content_type="application/javascript", body=supabase_js)
                return

            if host in {"fonts.googleapis.com", "fonts.gstatic.com"}:
                await route.fulfill(status=200, content_type="text/css", body="")
                return

            scenario_state["mocked_requests"].append(url)

            if host == "gqqftksplktxfrilltsx.supabase.co":
                handler = scenario_state.get("supabase_handler")
                if handler:
                    status, payload = handler(path, parsed.query)
                    await fulfill_json(route, payload, status=status)
                else:
                    await fulfill_json(route, [])
                return

            if host == "sethimacro.onrender.com":
                await fulfill_json(route, fixtures["sw05"]["pillar_rates"])
                return

            if host == "api.web3forms.com":
                await fulfill_json(route, {"success": True})
                return

            if host == "sethistock-api.onrender.com":
                if path == "/api/runtime/status":
                    await fulfill_json(route, fixtures["sw02"]["runtime_status"])
                    return

                if path == "/api/quant/risk-free-rate":
                    await fulfill_json(route, fixtures["sw05"]["risk_free_rate"])
                    return

                if path == "/api/quant/risk/portfolio":
                    payload = json.loads(route.request.post_data or "{}")
                    scenario_state["risk_posts"].append(payload)
                    await fulfill_json(route, fixtures["sw05"]["risk_portfolio_result"])
                    return

                if path.startswith("/api/portfolio/"):
                    await fulfill_json(route, fixtures["sw05"]["portfolio_fundamental"])
                    return

                if path.startswith("/api/quote/"):
                    sym = urllib.parse.unquote(path.split("/api/quote/", 1)[1]).strip().upper()
                    scenario_state["quote_calls"].append(sym)
                    fn = scenario_state.get("quote_fn")
                    if fn:
                        status, delay_ms, payload = fn(sym)
                        if delay_ms > 0:
                            await asyncio.sleep(delay_ms / 1000.0)
                        await fulfill_json(route, payload, status=status)
                    else:
                        payload = fixtures["sw02"]["quotes"].get(sym) or fixtures["sw05"]["stocks"].get(sym, {}).get("quote")
                        if payload:
                            await fulfill_json(route, payload)
                        else:
                            await fulfill_json(route, {"error": f"Unknown {sym}"}, status=404)
                    return

                if path.startswith("/api/stock/"):
                    sym = urllib.parse.unquote(path.split("/api/stock/", 1)[1]).strip().upper()
                    scenario_state["stock_calls"].append(sym)
                    fn = scenario_state.get("stock_fn")
                    if fn:
                        status, delay_ms, payload = fn(sym)
                        if delay_ms > 0:
                            await asyncio.sleep(delay_ms / 1000.0)
                        await fulfill_json(route, payload, status=status)
                    else:
                        payload = fixtures["sw02"]["stocks"].get(sym) or fixtures["sw05"]["stocks"].get(sym, {}).get("stock")
                        if payload:
                            await fulfill_json(route, payload)
                        else:
                            await fulfill_json(route, {"error": f"Unknown {sym}"}, status=404)
                    return

                if path.startswith("/api/chart/"):
                    sym = urllib.parse.unquote(path.split("/api/chart/", 1)[1]).strip().upper()
                    qs = urllib.parse.parse_qs(parsed.query)
                    period = (qs.get("period") or ["1y"])[0]
                    interval = (qs.get("interval") or ["1d"])[0]
                    fn = scenario_state.get("chart_fn")
                    if fn:
                        status, delay_ms, payload = fn(sym, period, interval)
                        if delay_ms > 0:
                            await asyncio.sleep(delay_ms / 1000.0)
                        await fulfill_json(route, payload, status=status)
                    else:
                        payload = fixtures["sw02"]["charts"].get(f"{sym}|{period}|{interval}") or fixtures["sw02"]["charts"].get(f"{sym}|1y|1d")
                        await fulfill_json(route, payload or {"dates": [], "opens": [], "highs": [], "lows": [], "closes": []})
                    return

                if path == "/api/peers":
                    qs = urllib.parse.parse_qs(parsed.query)
                    tickers = (qs.get("tickers") or [""])[0].upper()
                    fn = scenario_state.get("peers_fn")
                    if fn:
                        status, delay_ms, payload = fn(tickers)
                        if delay_ms > 0:
                            await asyncio.sleep(delay_ms / 1000.0)
                        await fulfill_json(route, payload, status=status)
                    else:
                        key = "AAPL" if "MSFT" in tickers else "MSFT"
                        await fulfill_json(route, fixtures["sw02"]["peers"].get(key, {"results": []}))
                    return

                if path.startswith("/api/research/"):
                    await fulfill_json(route, fixtures["sw02"]["research"])
                    return

                if path.startswith("/api/sec/"):
                    await fulfill_json(route, fixtures["sw02"]["sec_fundamentals"])
                    return

                if path.startswith("/api/telemetry/"):
                    scenario_state["telemetry_calls"].append(url)
                    await fulfill_json(route, {"ok": True})
                    return

                await fulfill_json(route, {"ok": True})
                return
        except Exception as exc:
            print(f"[ROUTE ERROR] {route.request.url}: {exc}", file=sys.stderr, flush=True)
            await route.abort()

    await context.route("**/*", handle_route)


async def check_action_row_geometry(page: Page, width: int, expect_owner: bool) -> dict[str, Any]:
    info = await page.evaluate(
        """() => {
            const watch = document.getElementById('watchlist-btn');
            const visitor = document.getElementById('visitor-watchlist-btn');
            const owner = document.getElementById('owner-portfolio-btn');
            const risk = document.getElementById('test-risk-link');
            const card = watch?.closest('.xl\\\\:col-span-2');
            const rect = (el) => {
                if (!el) return null;
                const r = el.getBoundingClientRect();
                return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: r.width, h: r.height };
            };
            const shown = (el) => Boolean(el && !el.hidden && getComputedStyle(el).display !== 'none');
            return {
                pageOverflowPx: document.documentElement.scrollWidth - window.innerWidth,
                cardOverflowPx: card ? card.scrollWidth - card.clientWidth : null,
                watchShown: shown(watch),
                visitorShown: shown(visitor),
                ownerShown: shown(owner),
                riskShown: shown(risk),
                riskHref: risk?.getAttribute('href'),
                watchRect: rect(watch),
                visitorRect: rect(visitor),
                ownerRect: rect(owner),
                riskRect: rect(risk),
            };
        }"""
    )
    assert info["watchShown"] is True, info
    assert info["visitorShown"] is True, info
    assert info["ownerShown"] is expect_owner, info
    assert info["riskShown"] is True, info
    assert info["cardOverflowPx"] == 0, info
    if width >= 1440:
        assert info["pageOverflowPx"] == 0, info
    for key in ("watchRect", "visitorRect", "riskRect") + (("ownerRect",) if expect_owner else ()):
        r = info[key]
        assert r and r["w"] > 0 and r["h"] > 0 and r["left"] >= 0 and r["right"] <= width, (key, width, r)
    return info


async def run_guest_combined_journey(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, width: int, height: int, shots: pathlib.Path | None) -> dict[str, Any]:
    state: dict[str, Any] = {
        "mocked_requests": [],
        "cdn_stubbed": [],
        "unexpected_external": [],
        "quote_calls": [],
        "stock_calls": [],
        "risk_posts": [],
        "telemetry_calls": [],
        "console_errors": [],
        "page_errors": [],
        "mode": "normal",
        "nvda_attempts": 0,
        "msft_live_retry": False,
    }

    def quote_fn(sym: str) -> tuple[int, int, Any]:
        if state["mode"] == "delayed_switch":
            if sym == "MSFT":
                return 200, 1600, fixtures["sw02"]["quotes"]["MSFT"]
            return 200, 20, fixtures["sw02"]["quotes"][sym]
        if state["mode"] == "nvda_retry":
            if sym == "NVDA":
                state["nvda_attempts"] += 1
                if state["nvda_attempts"] == 1:
                    return 503, 15, {"error": "503 quote outage"}
                return 200, 15, {"ticker": "NVDA", "current_price": 141.25, "change": 2.1, "pct_change": 1.51, "market_cap": "$3.45T"}
        if state["mode"] == "cached_zero_then_fresh":
            if sym == "MSFT":
                if not state["msft_live_retry"]:
                    return 503, 15, {"error": "503 live quote unavailable"}
                return 200, 15, fixtures["sw02"]["quotes"]["MSFT"]
        return 200, 15, fixtures["sw02"]["quotes"].get(sym, fixtures["sw05"]["stocks"]["MSFT"]["quote"])

    def stock_fn(sym: str) -> tuple[int, int, Any]:
        if state["mode"] == "delayed_switch":
            if sym == "MSFT":
                return 200, 2000, fixtures["sw02"]["stocks"]["MSFT"]
            return 200, 30, fixtures["sw02"]["stocks"][sym]
        if state["mode"] == "nvda_retry":
            if sym == "NVDA":
                if state["nvda_attempts"] <= 1:
                    return 503, 20, {"error": "503 stock outage"}
                nvda_stock = json.loads(json.dumps(fixtures["sw05"]["stocks"]["MSFT"]["stock"]))
                nvda_stock["ticker"] = "NVDA"
                nvda_stock["current_price"] = 141.25
                return 200, 20, nvda_stock
        if state["mode"] == "cached_zero_then_fresh":
            if sym == "MSFT":
                if not state["msft_live_retry"]:
                    zero_msft = json.loads(json.dumps(fixtures["sw02"]["stocks"]["MSFT"]))
                    zero_msft["current_price"] = 0
                    return 200, 40, zero_msft
                return 200, 40, fixtures["sw02"]["stocks"]["MSFT"]
        return 200, 20, fixtures["sw02"]["stocks"].get(sym, fixtures["sw05"]["stocks"]["MSFT"]["stock"])

    def chart_fn(sym: str, period: str, interval: str) -> tuple[int, int, Any]:
        payload = fixtures["sw02"]["charts"].get(f"{sym}|{period}|{interval}") or fixtures["sw02"]["charts"].get(f"{sym}|1y|1d") or fixtures["sw02"]["charts"]["MSFT|1y|1d"]
        if state["mode"] == "delayed_switch" and sym == "MSFT":
            return 200, 2200, payload
        return 200, 20, payload

    def peers_fn(tickers: str) -> tuple[int, int, Any]:
        key = "AAPL" if "MSFT" in tickers else "MSFT"
        payload = fixtures["sw02"]["peers"].get(key, {"results": []})
        if state["mode"] == "delayed_switch" and "AAPL" in tickers:
            return 200, 2100, payload
        return 200, 20, payload

    state["quote_fn"] = quote_fn
    state["stock_fn"] = stock_fn
    state["chart_fn"] = chart_fn
    state["peers_fn"] = peers_fn

    context = await browser.new_context(viewport={"width": width, "height": height})
    await install_routes(context, fixtures, state, make_supabase_stub_js(signed_in=False, is_owner=False))
    page = await context.new_page()
    page.on("console", lambda msg: state["console_errors"].append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    try:
        # 1. Homepage first visit: Continue hidden, zero API calls
        await page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
        assert await page.evaluate("() => document.getElementById('hub-continue').hidden") is True
        assert await page.evaluate("() => getComputedStyle(document.getElementById('hub-continue')).display") == "none"
        assert state["mocked_requests"] == [], f"Homepage first visit made unexpected requests: {state['mocked_requests']}"

        # 2. Click Research Microsoft -> sethistock.html?ticker=MSFT
        async with page.expect_navigation(wait_until="domcontentloaded"):
            await page.click('a[href="sethistock.html?ticker=MSFT"]')
        await page.wait_for_function(
            "() => document.getElementById('display-ticker')?.textContent?.trim() === 'MSFT' && "
            "document.getElementById('display-price')?.textContent?.trim() === '$428.50' && "
            "document.querySelectorAll('#price-chart svg.main-svg').length > 0 && "
            "!document.getElementById('test-risk-link').hidden",
            timeout=10000,
        )
        geom_guest = await check_action_row_geometry(page, width, expect_owner=False)
        assert geom_guest["riskHref"] == "sethiquant.html?ticker=MSFT#section-var"

        # Visitor Save + Watchlist & Workspace panel
        await page.click("#watchlist-btn")
        assert await page.evaluate("() => localStorage.getItem('sethiWatchlist')") == '["MSFT"]'
        assert ((await page.locator("#watchlist-btn").text_content()) or "").strip() == "★ Saved"

        await page.click("#visitor-watchlist-btn")
        await page.wait_for_function("() => !document.getElementById('visitor-watchlist-panel').hidden", timeout=5000)
        assert "saved in this browser" in await page.locator("#visitor-panel-summary").inner_text()
        if shots:
            await page.screenshot(path=str(shots / f"sw12_{vp_name}_01_visitor_panel.png"))
        await page.keyboard.press("Escape")
        assert await page.evaluate("() => document.getElementById('visitor-watchlist-panel').hidden") is True
        assert await page.evaluate("() => document.activeElement?.id") == "visitor-watchlist-btn"

        # 3. Delayed MSFT -> AAPL switch on fresh page so MSFT is uncached and genuinely slow
        await page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
        await page.wait_for_selector("#ticker-input", state="visible", timeout=5000)
        state["mode"] = "delayed_switch"
        await page.fill("#ticker-input", "MSFT")
        await page.click("#search-btn")
        await page.wait_for_selector("#loading-bubble:not(.hidden)", timeout=3000)

        await page.fill("#ticker-input", "AAPL")
        await page.press("#ticker-input", "Enter")
        await page.wait_for_function(
            "() => document.getElementById('display-ticker')?.textContent?.trim() === 'AAPL' && "
            "document.getElementById('display-price')?.textContent?.trim() === '$231.40' && "
            "document.getElementById('test-risk-link')?.getAttribute('href') === 'sethiquant.html?ticker=AAPL#section-var'",
            timeout=8000,
        )
        await asyncio.sleep(2.4)
        assert (await page.locator("#display-ticker").inner_text()).strip() == "AAPL"
        assert (await page.locator("#display-price").inner_text()).strip() == "$231.40"
        assert await page.locator("#test-risk-link").get_attribute("href") == "sethiquant.html?ticker=AAPL#section-var"
        assert json.loads(await page.locator("#price-chart").get_attribute("data-plotly-last-points") or "[]") == fixtures["sw02"]["charts"]["AAPL|1y|1d"]["closes"]
        assert "MSFT" in await page.locator("#peer-table-head").inner_text()

        # 4. 503 failure -> Retry recovery on NVDA
        state["mode"] = "nvda_retry"
        await page.fill("#ticker-input", "NVDA")
        await page.click("#search-btn")
        await page.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
        assert not await page.is_visible("#dashboard")
        assert await page.evaluate("() => document.getElementById('test-risk-link').hidden") is True
        assert await page.locator("#retry-analysis-btn").get_attribute("data-retry-ticker") == "NVDA"

        await page.click("#retry-analysis-btn")
        await page.wait_for_function(
            "() => document.getElementById('display-ticker')?.textContent?.trim() === 'NVDA' && "
            "document.getElementById('display-price')?.textContent?.trim() === '$141.25' && "
            "document.getElementById('test-risk-link')?.getAttribute('href') === 'sethiquant.html?ticker=NVDA#section-var'",
            timeout=8000,
        )

        # 5. Cached snapshot (10:30 UTC quote vs 16:00 UTC chart) + zero analysis price -> Retry live override
        await page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
        await page.wait_for_selector("#ticker-input", state="visible", timeout=5000)
        state["mode"] = "cached_zero_then_fresh"
        state["msft_live_retry"] = False
        state["supabase_handler"] = lambda p, q: (200, [fixtures["sw02"]["snapshots"]["MSFT_QUOTE_1030_CHART_1600"]])
        await page.fill("#ticker-input", "MSFT")
        await page.click("#search-btn")
        await page.wait_for_function(
            "() => !document.getElementById('dashboard').classList.contains('hidden') && "
            "!document.getElementById('error-banner').classList.contains('hidden') && "
            "document.getElementById('search-btn').textContent.trim() === 'Analyse'",
            timeout=8000,
        )
        assert (await page.locator("#display-price").inner_text()).strip() == "$421.10"
        assert ((await page.locator("#market-data-label").text_content()) or "").strip() == "Market Data"
        assert await page.locator("#market-data-status").get_attribute("data-status-mode") == "cached-fallback"
        assert await page.locator("#market-data-status").get_attribute("data-timestamp") == "2026-12-15T10:30:00Z"
        chip_text = ((await page.locator("#market-data-status").text_content()) or "").strip()
        assert "15 Dec 2026, 10:30 UTC" in chip_text and "16:00" not in chip_text and "live" not in chip_text.lower()
        assert await page.locator("#test-risk-link").get_attribute("href") == "sethiquant.html?ticker=MSFT#section-var"
        if shots:
            await page.screenshot(path=str(shots / f"sw12_{vp_name}_02_cached_msft.png"))

        state["msft_live_retry"] = True
        state["supabase_handler"] = None
        await page.click("#retry-analysis-btn")
        await page.wait_for_function(
            "() => document.getElementById('display-price')?.textContent?.trim() === '$428.50' && "
            "document.getElementById('market-data-status')?.getAttribute('data-status-mode') === 'live'",
            timeout=8000,
        )
        assert await page.is_hidden("#error-banner")
        assert ((await page.locator("#market-data-label").text_content()) or "").strip() == "Live Market Data"

        # 6. Keyboard Tab from Watchlist & Workspace -> Test risk -> Enter -> Market Risk Lab
        state["mode"] = "normal"
        await page.focus("#visitor-watchlist-btn")
        await page.keyboard.press("Tab")
        assert await page.evaluate("() => document.activeElement?.id") == "test-risk-link"
        async with page.expect_navigation(wait_until="domcontentloaded"):
            await page.keyboard.press("Enter")
        await page.wait_for_selector("#positions #ticker-0", state="visible", timeout=5000)
        assert "sethiquant.html?ticker=MSFT#section-var" in page.url

        assert "Hypothetical example" in ((await page.locator("#risk-prefill-badge").text_content()) or "")
        assert (await page.locator("#positions-weight-total").inner_text()).strip() == "Total: 100%"
        assert await page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") == 0
        assert await page.evaluate("() => sessionStorage.getItem('sethiway_risk_lab_positions_v1')") is None

        await page.click("#run-btn")
        await page.wait_for_function(
            "() => !document.getElementById('risk-diagnostics').hidden && "
            "document.querySelectorAll('#model-chart svg.main-svg, #pnl-chart svg.main-svg').length >= 2",
            timeout=10000,
        )
        assert len(state["risk_posts"]) == 1
        assert state["risk_posts"][0]["positions"][0]["ticker"] == "MSFT"
        assert abs(sum(p["weight"] for p in state["risk_posts"][0]["positions"]) - 1.0) < 1e-6
        if shots:
            await page.screenshot(path=str(shots / f"sw12_{vp_name}_03_risk_lab_msft.png"))

        # Import SethiPortfolio -> return to SethiStock -> Test risk preserves existing positions
        await page.click("#risk-import-portfolio")
        await page.wait_for_function(
            "() => (document.getElementById('portfolio-import-banner')?.textContent || '').includes('3 holdings imported')",
            timeout=10000,
        )
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await page.wait_for_function("() => !document.getElementById('test-risk-link').hidden", timeout=10000)
        async with page.expect_navigation(wait_until="domcontentloaded"):
            await page.click("#test-risk-link")
        await page.wait_for_selector("#positions #ticker-0", state="visible", timeout=5000)
        preserved = await page.evaluate(
            "() => Array.from(document.getElementById('positions').children).map((_, i) => document.getElementById(`ticker-${i}`).value.trim().toUpperCase())"
        )
        assert preserved == ["NVDA", "AMZN", "VWRP.L"], preserved
        assert "Existing portfolio kept" in ((await page.locator("#risk-prefill-badge").text_content()) or "")

        # 7. Dated Continue on homepage + keyboard Clear history preserving watchlist
        await page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
        await page.wait_for_selector("#hub-continue-link", state="visible", timeout=5000)
        assert await page.evaluate("() => document.getElementById('hub-continue').hidden") is False
        assert await page.locator("#hub-continue-link").get_attribute("href") == "sethiquant.html?ticker=MSFT#section-var"
        assert (await page.locator("#hub-continue-label").inner_text()).strip() == "SethiQuant · Market Risk Lab"
        visit_text = await page.locator("#hub-continue-visit").inner_text()
        assert re.search(r"\d{1,2}\s+[A-Z][a-z]{2}\s+\d{4},\s+\d{2}:\d{2}\s+UTC", visit_text), visit_text
        assert "Visit time only (not price time)" in visit_text
        assert await page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") == 0
        if shots:
            await page.locator("#hub-continue").scroll_into_view_if_needed()
            await page.screenshot(path=str(shots / f"sw12_{vp_name}_04_continue_home.png"))

        await page.focus("#hub-continue-link")
        await page.keyboard.press("Tab")
        assert await page.evaluate("() => document.activeElement?.id") == "hub-continue-clear"
        await page.keyboard.press("Enter")
        assert await page.evaluate("() => document.getElementById('hub-continue').hidden") is True
        assert await page.evaluate("() => localStorage.getItem('sethiwayLastDestination')") is None
        assert await page.evaluate("() => localStorage.getItem('sethiWatchlist')") == '["MSFT"]'
        assert await page.evaluate("() => document.activeElement?.id") == "launcher-ticker"

        assert state["unexpected_external"] == [], state["unexpected_external"]
        assert state["page_errors"] == [], state["page_errors"]
        unexpected_console = [m for m in state["console_errors"] if "503" not in m]
        assert unexpected_console == [], unexpected_console

        return {"scenario": f"combined_guest_journey_{vp_name}", "status": "PASS", "cdn_stubbed_count": len(state["cdn_stubbed"])}
    finally:
        await context.close()


async def run_owner_with_test_risk(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, width: int, height: int, shots: pathlib.Path | None) -> dict[str, Any]:
    state: dict[str, Any] = {
        "mocked_requests": [],
        "cdn_stubbed": [],
        "unexpected_external": [],
        "quote_calls": [],
        "stock_calls": [],
        "risk_posts": [],
        "telemetry_calls": [],
        "console_errors": [],
        "page_errors": [],
    }
    context = await browser.new_context(viewport={"width": width, "height": height})
    await context.add_init_script(STRIP_SUPABASE_SRI_INIT_JS)
    await context.add_init_script(
        f"localStorage.setItem('sethiway-member-session', {json.dumps(json.dumps({'access_token': 'synthetic-sw12-token', 'user': {'id': 'sw12-owner-user', 'email': 'owner-fixture@sethiway.local'}}))});"
    )
    await install_routes(context, fixtures, state, make_supabase_stub_js(signed_in=True, is_owner=True, initial_watchlist=["MSFT"]))
    page = await context.new_page()
    page.on("console", lambda msg: state["console_errors"].append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await page.wait_for_function(
            "() => !document.getElementById('owner-portfolio-btn').hidden && "
            "!document.getElementById('test-risk-link').hidden && "
            "document.getElementById('display-ticker')?.textContent?.trim() === 'MSFT'",
            timeout=10000,
        )
        await check_action_row_geometry(page, width, expect_owner=True)
        if shots:
            await page.screenshot(path=str(shots / f"sw12_{vp_name}_05_owner_actions.png"))

        await page.focus("#owner-portfolio-btn")
        await page.keyboard.press("Tab")
        assert await page.evaluate("() => document.activeElement?.id") == "test-risk-link"

        await page.evaluate("() => window.__sw12SupabaseMock.authCallback('SIGNED_OUT', null)")
        await asyncio.sleep(0.1)
        await check_action_row_geometry(page, width, expect_owner=False)

        assert state["unexpected_external"] == [], state["unexpected_external"]
        assert state["page_errors"] == [], state["page_errors"]
        assert state["console_errors"] == [], state["console_errors"]
        return {"scenario": f"owner_with_test_risk_{vp_name}", "status": "PASS"}
    finally:
        await context.close()


async def run_invalid_query_banner_check(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, width: int, height: int) -> dict[str, Any]:
    state: dict[str, Any] = {
        "mocked_requests": [],
        "cdn_stubbed": [],
        "unexpected_external": [],
        "quote_calls": [],
        "stock_calls": [],
        "risk_posts": [],
        "telemetry_calls": [],
        "console_errors": [],
        "page_errors": [],
    }
    context = await browser.new_context(viewport={"width": width, "height": height})
    await install_routes(context, fixtures, state, make_supabase_stub_js(signed_in=False, is_owner=False))
    page = await context.new_page()
    page.on("console", lambda msg: state["console_errors"].append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    try:
        await page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
        for bad in ["   ", "INVALID!!!", "<script>alert(1)</script>"]:
            await page.fill("#ticker-input", bad)
            await page.click("#search-btn")
            banner_state = await page.evaluate(
                """() => {
                    const b = document.getElementById('error-banner');
                    const m = document.getElementById('error-message');
                    const r = document.getElementById('retry-analysis-btn');
                    const t = document.getElementById('test-risk-link');
                    return {
                        bannerVisible: Boolean(b && !b.classList.contains('hidden') && getComputedStyle(b).display !== 'none'),
                        msgVisible: Boolean(m && !m.classList.contains('hidden') && getComputedStyle(m).display !== 'none'),
                        msgText: (m?.textContent || '').trim(),
                        retryHidden: Boolean(r && r.classList.contains('hidden')),
                        riskHidden: Boolean(t && t.hidden),
                    };
                }"""
            )
            assert banner_state["bannerVisible"] is True, (bad, banner_state)
            assert banner_state["msgVisible"] is True, (bad, banner_state)
            assert banner_state["msgText"], (bad, banner_state)
            assert banner_state["retryHidden"] is True, (bad, banner_state)
            assert banner_state["riskHidden"] is True, (bad, banner_state)

        assert state["quote_calls"] == [] and state["stock_calls"] == []
        assert state["unexpected_external"] == [] and state["page_errors"] == [] and state["console_errors"] == []
        return {"scenario": f"invalid_query_banner_{vp_name}", "status": "PASS"}
    finally:
        await context.close()


async def main_async(screenshot_dir: pathlib.Path | None, json_out: pathlib.Path | None) -> int:
    if screenshot_dir:
        screenshot_dir.mkdir(parents=True, exist_ok=True)

    fixtures = load_fixtures()
    server, base_url = start_local_server()
    results: list[dict[str, Any]] = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                for vp_name, width, height in VIEWPORTS:
                    scenarios = [
                        (f"combined_guest_journey_{vp_name}", lambda vp=vp_name, w=width, h=height: run_guest_combined_journey(browser, base_url, fixtures, vp, w, h, screenshot_dir)),
                        (f"owner_with_test_risk_{vp_name}", lambda vp=vp_name, w=width, h=height: run_owner_with_test_risk(browser, base_url, fixtures, vp, w, h, screenshot_dir)),
                        (f"invalid_query_banner_{vp_name}", lambda vp=vp_name, w=width, h=height: run_invalid_query_banner_check(browser, base_url, fixtures, vp, w, h)),
                    ]
                    for name, run_fn in scenarios:
                        print(f"RUN   {name}...", flush=True)
                        res = await run_fn()
                        results.append(res)
                        print(f"PASS  {name}", flush=True)
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()

    if json_out:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"SW-12 Combined Preview Playwright verification passed ({len(results)} / {len(results)} scenarios).", flush=True)
    for item in results:
        print(f" - {item['scenario']}: {item['status']}", flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SW-12 combined preview integration checks.")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    args = parser.parse_args()
    return asyncio.run(main_async(args.screenshot_dir, args.json_out))


if __name__ == "__main__":
    sys.exit(main())
