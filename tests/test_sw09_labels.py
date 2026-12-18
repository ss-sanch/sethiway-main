#!/usr/bin/env python3
"""Reproducible SW-09 Playwright regression suite for homepage tool actions, page titles,
card alignment, tab order and search links.

Tests mobile (320x844, 390x844), tablet (768x900) and desktop (1440x900) using
local synthetic fixtures and local CSS/Plotly stubs only (zero production requests).
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
import urllib.parse
from typing import Any

from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw09-labels-fixtures.json"

ALLOWED_LOCAL_HOSTS = {"127.0.0.1", "localhost"}
MOCKED_EXTERNAL_HOSTS = {
    "sethistock-api.onrender.com",
    "sethimacro.onrender.com",
    "sethimacro.sethiway.com",
    "sethiportfolio-api.onrender.com",
    "gqqftksplktxfrilltsx.supabase.co",
    "api.web3forms.com",
    "cdn.tailwindcss.com",
    "cdn.plot.ly",
    "cdn.jsdelivr.net",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
}

# Local Tailwind CSS stub matching all utility and responsive classes used on index.html
TEST_TAILWIND_CSS = r"""
*, *::before, *::after { box-sizing: border-box; border-width: 0; border-style: solid; border-color: #e5e7eb; }
body { margin: 0; font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #111827; background: #f9fafb; }
img, svg { display: block; max-width: 100%; }
button, a, input, textarea { font: inherit; color: inherit; }
a { text-decoration: none; }
button { background: transparent; cursor: pointer; }
h1, h2, h3, p { margin: 0; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
.hidden { display: none; }
.block { display: block; }
.inline-flex { display: inline-flex; }
.flex { display: flex; }
.grid { display: grid; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.flex-grow { flex-grow: 1; }
.flex-1 { flex: 1 1 0%; }
.shrink-0 { flex-shrink: 0; }
.self-start { align-self: flex-start; }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.justify-between { justify-content: space-between; }
.justify-center { justify-content: center; }
.grid-cols-1 { grid-template-columns: repeat(1, minmax(0, 1fr)); }
.divide-y > :not([hidden]) ~ :not([hidden]) { border-top-width: 1px; border-color: #e5e7eb; }
.gap-1 { gap: 0.25rem; }
.gap-1\.5 { gap: 0.375rem; }
.gap-2 { gap: 0.5rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
.gap-6 { gap: 1.5rem; }
.gap-x-6 { column-gap: 1.5rem; }
.gap-y-2 { row-gap: 0.5rem; }
.space-y-1\.5 > :not([hidden]) ~ :not([hidden]) { margin-top: 0.375rem; }
.space-y-2 > :not([hidden]) ~ :not([hidden]) { margin-top: 0.5rem; }
.space-y-4 > :not([hidden]) ~ :not([hidden]) { margin-top: 1rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.ml-3 { margin-left: 0.75rem; }
.ml-4 { margin-left: 1rem; }
.mb-1\.5 { margin-bottom: 0.375rem; }
.mb-2 { margin-bottom: 0.5rem; }
.mb-3 { margin-bottom: 0.75rem; }
.mt-0\.5 { margin-top: 0.125rem; }
.mt-1 { margin-top: 0.25rem; }
.mt-2 { margin-top: 0.5rem; }
.mt-3 { margin-top: 0.75rem; }
.mt-4 { margin-top: 1rem; }
.mt-5 { margin-top: 1.25rem; }
.mt-6 { margin-top: 1.5rem; }
.p-2 { padding: 0.5rem; }
.p-3 { padding: 0.75rem; }
.p-4 { padding: 1rem; }
.p-5 { padding: 1.25rem; }
.p-7 { padding: 1.75rem; }
.px-1 { padding-left: 0.25rem; padding-right: 0.25rem; }
.px-1\.5 { padding-left: 0.375rem; padding-right: 0.375rem; }
.px-2 { padding-left: 0.5rem; padding-right: 0.5rem; }
.px-2\.5 { padding-left: 0.625rem; padding-right: 0.625rem; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
.py-0\.5 { padding-top: 0.125rem; padding-bottom: 0.125rem; }
.py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
.py-2\.5 { padding-top: 0.625rem; padding-bottom: 0.625rem; }
.py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
.py-4 { padding-top: 1rem; padding-bottom: 1rem; }
.py-8 { padding-top: 2rem; padding-bottom: 2rem; }
.py-10 { padding-top: 2.5rem; padding-bottom: 2.5rem; }
.pt-1 { padding-top: 0.25rem; }
.pt-5 { padding-top: 1.25rem; }
.pt-7 { padding-top: 1.75rem; }
.pt-\[12vh\] { padding-top: 12vh; }
.pb-3 { padding-bottom: 0.75rem; }
.pb-8 { padding-bottom: 2rem; }
.pb-10 { padding-bottom: 2.5rem; }
.pr-10 { padding-right: 2.5rem; }
.w-full { width: 100%; }
.w-auto { width: auto; }
.w-5 { width: 1.25rem; }
.w-9 { width: 2.25rem; }
.w-12 { width: 3rem; }
.w-20 { width: 5rem; }
.w-36 { width: 9rem; }
.w-\[130px\] { width: 130px; }
.h-3 { height: 0.75rem; }
.h-5 { height: 1.25rem; }
.h-8 { height: 2rem; }
.h-9 { height: 2.25rem; }
.h-12 { height: 3rem; }
.h-full { height: 100%; }
.min-h-\[72px\] { min-height: 72px; }
.min-h-11 { min-height: 2.75rem; }
.min-w-0 { min-width: 0; }
.max-w-md { max-width: 28rem; }
.max-w-2xl { max-width: 42rem; }
.max-w-3xl { max-width: 48rem; }
.max-w-4xl { max-width: 56rem; }
.max-w-5xl { max-width: 64rem; }
.max-w-\[1720px\] { max-width: 1720px; }
.max-h-\[52vh\] { max-height: 52vh; }
.aspect-square { aspect-ratio: 1 / 1; }
.object-cover { object-fit: cover; }
.rounded { border-radius: 0.25rem; }
.rounded-md { border-radius: 0.375rem; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-2xl { border-radius: 1rem; }
.rounded-full { border-radius: 9999px; }
.border { border-width: 1px; }
.border-y { border-top-width: 1px; border-bottom-width: 1px; }
.border-t { border-top-width: 1px; }
.border-b { border-bottom-width: 1px; }
.border-gray-100 { border-color: #f3f4f6; }
.border-gray-200 { border-color: #e5e7eb; }
.border-gray-300 { border-color: #d1d5db; }
.border-gray-700 { border-color: #374151; }
.border-blue-100 { border-color: #dbeafe; }
.border-red-100 { border-color: #fee2e2; }
.border-emerald-100 { border-color: #d1fae5; }
.border-purple-100 { border-color: #f3e8ff; }
.border-amber-100 { border-color: #fef3c7; }
.border-fuchsia-100 { border-color: #fae8ff; }
.border-teal-100 { border-color: #ccfbf1; }
.overflow-hidden { overflow: hidden; }
.overflow-y-auto { overflow-y: auto; }
.truncate { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.text-\[9px\] { font-size: 9px; line-height: 1.2; }
.text-\[10px\] { font-size: 10px; line-height: 1.3; }
.text-\[11px\] { font-size: 11px; line-height: 1.35; }
.text-\[22px\] { font-size: 22px; }
.text-xs { font-size: 0.75rem; line-height: 1rem; }
.text-sm { font-size: 0.875rem; line-height: 1.25rem; }
.text-base { font-size: 1rem; line-height: 1.5rem; }
.text-lg\/6 { font-size: 1.125rem; line-height: 1.5rem; }
.text-xl { font-size: 1.25rem; line-height: 1.75rem; }
.text-2xl { font-size: 1.5rem; line-height: 2rem; }
.text-3xl { font-size: 1.875rem; line-height: 2.25rem; }
.text-4xl { font-size: 2.25rem; line-height: 2.5rem; }
.leading-none { line-height: 1; }
.leading-tight { line-height: 1.25; }
.leading-snug { line-height: 1.375; }
.leading-relaxed { line-height: 1.625; }
.leading-\[1\.02\] { line-height: 1.02; }
.font-medium { font-weight: 500; }
.font-semibold { font-weight: 600; }
.font-bold { font-weight: 700; }
.font-black { font-weight: 900; }
.uppercase { text-transform: uppercase; }
.tracking-tight { letter-spacing: -0.025em; }
.tracking-tighter { letter-spacing: -0.05em; }
.tracking-wide { letter-spacing: 0.025em; }
.tracking-wider { letter-spacing: 0.05em; }
.tracking-\[0\.18em\] { letter-spacing: 0.18em; }
.text-center { text-align: center; }
.text-left { text-align: left; }
.bg-white { background-color: #ffffff; }
.bg-gray-50 { background-color: #f9fafb; }
.bg-gray-100 { background-color: #f3f4f6; }
.bg-gray-900 { background-color: #111827; }
.bg-gray-950 { background-color: #030712; }
.bg-gray-950\/45 { background-color: rgb(3 7 18 / 0.45); }
.bg-gray-950\/55 { background-color: rgb(3 7 18 / 0.55); }
.bg-blue-50 { background-color: #eff6ff; }
.bg-blue-600 { background-color: #2563eb; }
.bg-red-50 { background-color: #fef2f2; }
.bg-green-100 { background-color: #dcfce7; }
.bg-emerald-50 { background-color: #ecfdf5; }
.bg-purple-50 { background-color: #faf5ff; }
.bg-amber-50 { background-color: #fffbeb; }
.bg-fuchsia-50 { background-color: #fdf4ff; }
.bg-teal-50 { background-color: #f0fdfa; }
.text-white { color: #ffffff; }
.text-gray-300 { color: #d1d5db; }
.text-gray-400 { color: #9ca3af; }
.text-gray-500 { color: #6b7280; }
.text-gray-600 { color: #4b5563; }
.text-gray-700 { color: #374151; }
.text-gray-900 { color: #111827; }
.text-gray-950 { color: #030712; }
.text-blue-500 { color: #3b82f6; }
.text-blue-600 { color: #2563eb; }
.text-blue-700 { color: #1d4ed8; }
.text-red-500 { color: #ef4444; }
.text-red-600 { color: #dc2626; }
.text-green-500 { color: #22c55e; }
.text-green-700 { color: #15803d; }
.text-emerald-500 { color: #10b981; }
.text-emerald-600 { color: #059669; }
.text-emerald-700 { color: #047857; }
.text-purple-600 { color: #9333ea; }
.text-amber-500 { color: #f59e0b; }
.text-amber-700 { color: #b45309; }
.text-yellow-500 { color: #eab308; }
.text-fuchsia-600 { color: #c026d3; }
.text-teal-700 { color: #0f766e; }
.shadow-sm { box-shadow: 0 1px 2px 0 rgb(0 0 0 / 0.05); }
.shadow-xl { box-shadow: 0 20px 25px -5px rgb(0 0 0 / 0.1); }
.shadow-2xl { box-shadow: 0 25px 50px -12px rgb(0 0 0 / 0.25); }
.relative { position: relative; }
.absolute { position: absolute; }
.fixed { position: fixed; }
.inset-0 { inset: 0; }
.left-0 { left: 0; }
.right-0 { right: 0; }
.right-4 { right: 1rem; }
.top-4 { top: 1rem; }
.top-full { top: 100%; }
.z-40 { z-index: 40; }
.z-\[100\] { z-index: 100; }
.z-\[110\] { z-index: 110; }
.outline-none { outline: none; }
.focus-visible\:outline:focus-visible { outline-style: solid; }
.focus-visible\:outline-2:focus-visible { outline-width: 2px; }
.focus-visible\:outline-offset-2:focus-visible { outline-offset: 2px; }
.focus-visible\:outline-blue-600:focus-visible { outline-color: #2563eb; }
@media (min-width: 640px) {
  .sm\:flex-row { flex-direction: row; }
  .sm\:items-center { align-items: center; }
  .sm\:justify-between { justify-content: space-between; }
  .sm\:self-auto { align-self: auto; }
  .sm\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .sm\:grid-cols-\[180px_minmax\(0\,1fr\)\] { grid-template-columns: 180px minmax(0, 1fr); }
  .sm\:w-full { width: 100%; }
  .sm\:w-auto { width: auto; }
  .sm\:min-h-\[88px\] { min-height: 88px; }
  .sm\:p-6 { padding: 1.5rem; }
  .sm\:p-8 { padding: 2rem; }
  .sm\:py-6 { padding-top: 1.5rem; padding-bottom: 1.5rem; }
  .sm\:py-14 { padding-top: 3.5rem; padding-bottom: 3.5rem; }
  .sm\:pt-6 { padding-top: 1.5rem; }
  .sm\:pt-9 { padding-top: 2.25rem; }
  .sm\:pb-5 { padding-bottom: 1.25rem; }
  .sm\:pb-14 { padding-bottom: 3.5rem; }
  .sm\:gap-10 { gap: 2.5rem; }
  .sm\:text-2xl { font-size: 1.5rem; line-height: 2rem; }
  .sm\:inline { display: inline; }
}
@media (min-width: 768px) {
  .md\:flex-row { flex-direction: row; }
  .md\:items-center { align-items: center; }
  .md\:justify-between { justify-content: space-between; }
  .md\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .md\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .md\:divide-x > :not([hidden]) ~ :not([hidden]) { border-left-width: 1px; border-top-width: 0; border-color: #e5e7eb; }
  .md\:divide-y-0 > :not([hidden]) ~ :not([hidden]) { border-top-width: 0; }
  .md\:text-lg { font-size: 1.125rem; line-height: 1.75rem; }
  .md\:text-2xl { font-size: 1.5rem; line-height: 2rem; }
  .md\:text-3xl { font-size: 1.875rem; line-height: 2.25rem; }
  .md\:text-4xl { font-size: 2.25rem; line-height: 2.5rem; }
  .md\:text-5xl { font-size: 3rem; line-height: 1; }
}
@media (min-width: 1024px) {
  .lg\:px-10 { padding-left: 2.5rem; padding-right: 2.5rem; }
  .lg\:gap-12 { gap: 3rem; }
  .lg\:gap-14 { gap: 3.5rem; }
  .lg\:grid-cols-\[220px_minmax\(0\,1fr\)\] { grid-template-columns: 220px minmax(0, 1fr); }
  .lg\:grid-cols-\[minmax\(0\,1fr\)_minmax\(0\,1\.6fr\)\] { grid-template-columns: minmax(0, 1fr) minmax(0, 1.6fr); }
}
@media (min-width: 1280px) {
  .xl\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .xl\:gap-5 { gap: 1.25rem; }
  .xl\:block { display: block; }
  .xl\:text-\[22px\] { font-size: 22px; }
  .xl\:text-\[26px\] { font-size: 26px; }
}
@media (min-width: 1400px) {
  .min-\[1400px\]\:px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
  .min-\[1400px\]\:text-xl\/6 { font-size: 1.25rem; line-height: 1.5rem; }
  .min-\[1400px\]\:text-\[26px\] { font-size: 26px; }
  .min-\[1400px\]\:leading-relaxed { line-height: 1.625; }
}
@media (min-width: 1536px) {
  .\32xl\:text-3xl { font-size: 1.875rem; line-height: 2.25rem; }
}
"""

TEST_PLOTLY_JS = r"""
window.Plotly = {
    newPlot: function (el) {
        const node = typeof el === 'string' ? document.getElementById(el) : el;
        if (node) node.dataset.swPlotlyStub = '1';
        return Promise.resolve(node);
    },
    react: function (el) { return window.Plotly.newPlot(el); },
    purge: function () {},
    Plots: { resize: function () {} }
};
"""

TEST_SUPABASE_JS = r"""
window.supabase = {
    createClient: function () {
        return {
            auth: {
                getSession: async function () { return { data: { session: null }, error: null }; },
                onAuthStateChange: function () { return { data: { subscription: { unsubscribe: function () {} } } }; }
            },
            from: function () {
                return {
                    select: function () {
                        return {
                            eq: function () {
                                return {
                                    order: function () {
                                        return {
                                            order: async function () { return { data: [], error: null }; }
                                        };
                                    }
                                };
                            }
                        };
                    }
                };
            },
            rpc: async function () { return { data: false, error: null }; }
        };
    }
};
"""

STRIP_SUPABASE_SRI_INIT_JS = r"""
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
    with FIXTURES_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def make_route_handler(
    fixtures: dict[str, Any],
    network_log: dict[str, list[str]],
    allow_tailwind_stub: bool = True,
):
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }

    def fulfill_json(route: Route, body: Any, status: int = 200) -> None:
        route.fulfill(
            status=status,
            content_type="application/json",
            headers=cors_headers,
            body=json.dumps(body),
        )

    def handle_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""

        if host in ALLOWED_LOCAL_HOSTS:
            route.continue_()
            return

        if host == "cdn.tailwindcss.com":
            network_log["mocked_requests"].append(url)
            if not allow_tailwind_stub:
                route.abort()
                return
            route.fulfill(
                status=200,
                content_type="application/javascript",
                body=f"(() => {{ const s = document.createElement('style'); s.textContent = {TEST_TAILWIND_CSS!r}; document.head.appendChild(s); }})();",
            )
            return

        if host == "cdn.plot.ly":
            network_log["mocked_requests"].append(url)
            route.fulfill(status=200, content_type="application/javascript", body=TEST_PLOTLY_JS)
            return

        if host == "cdn.jsdelivr.net":
            network_log["mocked_requests"].append(url)
            route.fulfill(status=200, content_type="application/javascript", body=TEST_SUPABASE_JS)
            return

        if host in {"fonts.googleapis.com", "fonts.gstatic.com"}:
            network_log["mocked_requests"].append(url)
            route.fulfill(status=200, content_type="text/css", body="")
            return

        if host in MOCKED_EXTERNAL_HOSTS and route.request.method == "OPTIONS":
            network_log["mocked_requests"].append(url)
            route.fulfill(status=204, headers=cors_headers, body="")
            return

        if host == "gqqftksplktxfrilltsx.supabase.co":
            network_log["mocked_requests"].append(url)
            fulfill_json(route, [])
            return

        if host in {"sethimacro.onrender.com", "sethimacro.sethiway.com"}:
            network_log["mocked_requests"].append(url)
            fulfill_json(route, fixtures["macro_empty"])
            return

        if host == "sethiportfolio-api.onrender.com":
            network_log["mocked_requests"].append(url)
            fulfill_json(route, fixtures["portfolio_empty"])
            return

        if host == "sethistock-api.onrender.com":
            network_log["mocked_requests"].append(url)
            path = parsed.path
            if path == "/api/runtime/status":
                fulfill_json(route, fixtures["runtime_status"])
            elif path == "/autocomplete":
                fulfill_json(route, fixtures["autocomplete"])
            elif path.startswith("/api/quote/"):
                fulfill_json(route, fixtures["quote"])
            elif path.startswith("/api/stock/"):
                fulfill_json(route, fixtures["stock"])
            elif path.startswith("/api/chart/"):
                fulfill_json(route, fixtures["chart"])
            elif path == "/api/peers":
                fulfill_json(route, fixtures["peers"])
            elif path.startswith("/api/research/"):
                fulfill_json(route, fixtures["research"])
            elif path.startswith("/api/sec/"):
                fulfill_json(route, fixtures["sec_fundamentals"])
            elif path == "/api/portfolio/fundamental":
                fulfill_json(route, fixtures["portfolio_fundamental"])
            elif path == "/api/portfolio/fundamental/performance":
                fulfill_json(route, fixtures["portfolio_performance"])
            elif path == "/api/portfolio/fundamental/attribution":
                fulfill_json(route, fixtures["portfolio_attribution"])
            else:
                fulfill_json(route, {"ok": True})
            return

        if host == "api.web3forms.com":
            network_log["mocked_requests"].append(url)
            fulfill_json(route, {"success": True})
            return

        network_log["blocked_external_requests"].append(url)
        route.abort()

    return handle_route


EXPECTED_TOOL_CARDS = [
    {
        "step": "01",
        "step_name": "Macro",
        "brand": "SETHIMACRO.",
        "href": "sethimacro.html",
        "cta_text": "Explore the economy →",
        "cta_title": "Open SethiMacro",
        "pills": ["Job Market", "Inflation & Rates", "Currencies"],
        "target_title": "SethiMacro | Economy & Macro Research",
    },
    {
        "step": "02",
        "step_name": "Stock",
        "brand": "SETHISTOCK.",
        "href": "sethistock.html",
        "cta_text": "Research a company →",
        "cta_title": "Open SethiStock",
        "pills": ["Key Metrics", "Price Chart", "Valuations"],
        "target_title": "SethiStock | Company Research & Valuation",
    },
    {
        "step": "03",
        "step_name": "Portfolio",
        "brand": "SETHIPORTFOLIO.",
        "href": "sethiportfolio.html",
        "cta_text": "Track a portfolio →",
        "cta_title": "Open SethiPortfolio",
        "pills": ["Performance", "Portfolio Lab", "Decisions"],
        "target_title": "SethiPortfolio | Portfolio Tracking & Performance",
    },
    {
        "step": "04",
        "step_name": "Quant",
        "brand": "SETHIQUANT.",
        "href": "sethiquant.html",
        "cta_text": "Test portfolio risk →",
        "cta_title": "Open SethiQuant",
        "pills": ["Options", "Backtesting", "Market Risk Lab"],
        "target_title": "SethiQuant | Risk Analysis & Strategy Testing",
    },
]


def inspect_workflow_layout(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const cards = [...document.querySelectorAll('#workflow > div')].map((col, idx) => {
                const art = col.querySelector('article');
                const banner = art.firstElementChild;
                const brandSpan = banner.children[0];
                const liveBadge = banner.children[1];
                const cta = art.querySelector('a[href$=".html"]');
                const pills = [...art.querySelectorAll('.flex-wrap a')].map((a) => {
                    const r = a.getBoundingClientRect();
                    return {
                        text: a.textContent.trim(),
                        href: a.getAttribute('href'),
                        left: r.left,
                        right: r.right,
                        width: r.width,
                        height: r.height,
                    };
                });
                const ar = art.getBoundingClientRect();
                const br = banner.getBoundingClientRect();
                const cr = cta.getBoundingClientRect();
                const ctaLineHeight = parseFloat(getComputedStyle(cta).lineHeight) || 20;
                return {
                    idx,
                    brandText: brandSpan.textContent.trim(),
                    liveText: liveBadge.textContent.trim(),
                    article: { top: ar.top, bottom: ar.bottom, left: ar.left, right: ar.right, height: ar.height, width: ar.width },
                    banner: { top: br.top, bottom: br.bottom, height: br.height, clipped: banner.scrollWidth > banner.clientWidth + 1 },
                    cta: {
                        text: cta.textContent.trim(),
                        href: cta.getAttribute('href'),
                        title: cta.getAttribute('title'),
                        top: cr.top,
                        bottom: cr.bottom,
                        left: cr.left,
                        right: cr.right,
                        height: cr.height,
                        clipped: cta.scrollWidth > cta.clientWidth + 1,
                        singleLine: cr.height <= 48 && cr.height >= 44,
                        lineHeight: ctaLineHeight,
                    },
                    pills,
                };
            });
            return {
                title: document.title,
                innerWidth: window.innerWidth,
                scrollWidth: document.documentElement.scrollWidth,
                overflow: document.documentElement.scrollWidth - window.innerWidth,
                cards,
            };
        }"""
    )


def assert_layout_and_cards(page: Page, width: int, check_grid_rows: str) -> dict[str, Any]:
    data = inspect_workflow_layout(page)
    assert data["title"] == "SethiWay | Connected Financial Research Platform", f"Unexpected homepage title: {data['title']}"
    assert data["overflow"] == 0, f"Horizontal overflow at {width}px: {data['overflow']}px (scrollWidth={data['scrollWidth']})"
    assert len(data["cards"]) == 4, f"Expected 4 tool cards, got {len(data['cards'])}"

    for card, expected in zip(data["cards"], EXPECTED_TOOL_CARDS):
        assert card["brandText"] == expected["brand"], f"Brand mismatch: {card['brandText']} != {expected['brand']}"
        assert card["liveText"] == "Live", f"Live badge mismatch: {card['liveText']}"
        assert not card["banner"]["clipped"], f"Banner clipped at {width}px on {expected['brand']}"
        assert card["cta"]["text"] == expected["cta_text"], f"CTA mismatch: {card['cta']['text']}"
        assert card["cta"]["href"] == expected["href"], f"Href mismatch: {card['cta']['href']}"
        assert card["cta"]["title"] == expected["cta_title"], f"Title attr mismatch: {card['cta']['title']}"
        assert not card["cta"]["clipped"], f"CTA text clipped at {width}px on {expected['brand']}"
        assert card["cta"]["singleLine"], f"CTA wrapped or wrong height at {width}px on {expected['brand']}: {card['cta']}"
        assert card["cta"]["left"] >= 0 and card["cta"]["right"] <= width, f"CTA out of bounds at {width}px: {card['cta']}"
        actual_pills = [p["text"] for p in card["pills"]]
        assert actual_pills == expected["pills"], f"Pills mismatch on {expected['brand']}: {actual_pills}"

    if check_grid_rows == "4col":
        tops = {round(c["article"]["top"]) for c in data["cards"]}
        bottoms = {round(c["article"]["bottom"]) for c in data["cards"]}
        banners = {round(c["banner"]["height"]) for c in data["cards"]}
        cta_tops = {round(c["cta"]["top"]) for c in data["cards"]}
        cta_bottoms = {round(c["cta"]["bottom"]) for c in data["cards"]}
        assert len(tops) == 1, f"4-col card tops misaligned: {tops}"
        assert len(bottoms) == 1, f"4-col card bottoms misaligned: {bottoms}"
        assert len(banners) == 1, f"4-col banner heights misaligned: {banners}"
        assert len(cta_tops) == 1, f"4-col CTA tops misaligned: {cta_tops}"
        assert len(cta_bottoms) == 1, f"4-col CTA bottoms misaligned: {cta_bottoms}"
    elif check_grid_rows == "2col":
        for row_pair in [(0, 1), (2, 3)]:
            a, b = data["cards"][row_pair[0]], data["cards"][row_pair[1]]
            assert round(a["article"]["top"]) == round(b["article"]["top"]), f"2-col row top mismatch: {row_pair}"
            assert round(a["article"]["bottom"]) == round(b["article"]["bottom"]), f"2-col row bottom mismatch: {row_pair}"
            assert round(a["cta"]["top"]) == round(b["cta"]["top"]), f"2-col CTA top mismatch: {row_pair}"
            assert round(a["cta"]["bottom"]) == round(b["cta"]["bottom"]), f"2-col CTA bottom mismatch: {row_pair}"

    return data


def verify_tab_order(page: Page) -> None:
    # Focus #command-palette-trigger and Tab cleanly through Quick Launch, all 4 tool cards, and the 3 examples.
    page.locator("#command-palette-trigger").focus()
    expected_sequence = [
        ("id", "command-palette-trigger"),
        ("id", "launcher-ticker"),
        ("text", "Open in SethiStock →"),
        ("href", "sethimacro.html#job-market"),
        ("href", "sethimacro.html#inflation-rates"),
        ("href", "sethimacro.html#currencies"),
        ("href", "sethimacro.html"),
        ("href", "sethistock.html#key-metrics"),
        ("href", "sethistock.html#price-chart"),
        ("href", "sethistock.html#valuation"),
        ("href", "sethistock.html"),
        ("href", "sethiportfolio.html#performance"),
        ("href", "sethiportfolio.html#portfolio-lab"),
        ("href", "sethiportfolio.html#decisions"),
        ("href", "sethiportfolio.html"),
        ("href", "sethiquant.html#section-options"),
        ("href", "sethiquant.html#section-backtest"),
        ("href", "sethiquant.html#section-var"),
        ("href", "sethiquant.html"),
        ("href", "sethistock.html?ticker=MSFT"),
        ("href", "sethiportfolio.html#attribution"),
        ("href", "sethiquant.html#section-var"),
    ]

    actual_sequence = []
    for i in range(len(expected_sequence)):
        info = page.evaluate(
            """() => {
                const el = document.activeElement;
                return {
                    id: el ? el.id : '',
                    href: el ? (el.getAttribute('href') || '') : '',
                    text: el ? (el.textContent || '').trim() : '',
                };
            }"""
        )
        actual_sequence.append(info)
        kind, expected_val = expected_sequence[i]
        assert info[kind] == expected_val, (
            f"Tab order step {i} mismatch: expected {kind}={expected_val!r}, got {info}"
        )
        if i < len(expected_sequence) - 1:
            page.keyboard.press("Tab")


def verify_search_links(page: Page, base_url: str, width: int) -> None:
    # 1. Command Palette via trigger click + Escape focus restore
    trigger = page.locator("#command-palette-trigger")
    trigger.click()
    palette = page.locator("#command-palette")
    assert palette.is_visible(), "Command Palette did not open"
    page.wait_for_function("() => document.activeElement && document.activeElement.id === 'command-palette-input'")

    # Check palette fits within viewport width
    palette_overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    assert palette_overflow == 0, f"Command Palette caused overflow {palette_overflow}px at {width}px"

    # Search plain-English terms across all 4 tools
    for query, expected_href, expected_text in [
        ("economy", "sethimacro.html", "Economy and macro research"),
        ("company", "sethistock.html", "Company research and valuation"),
        ("tracking", "sethiportfolio.html", "Portfolio tracking and performance"),
        ("strategy", "sethiquant.html", "Risk analysis and strategy testing"),
        ("Price Chart", "sethistock.html#price-chart", "Price Chart"),
        ("Market Risk Lab", "sethiquant.html#section-var", "Market Risk Lab"),
    ]:
        page.locator("#command-palette-input").fill(query)
        results_text = page.locator("#command-palette-results").inner_text()
        assert expected_text in results_text, f"Query {query!r} missing {expected_text!r} in palette results: {results_text!r}"
        first_href = page.evaluate(
            """() => {
                const first = visibleCommands[0];
                return first ? first.href : null;
            }"""
        )
        assert expected_href in [
            c["href"] for c in page.evaluate("() => visibleCommands")
        ], f"Query {query!r} did not include href {expected_href!r} (first={first_href})"

    # Escape closes palette and restores focus to opener
    page.keyboard.press("Escape")
    assert not palette.is_visible(), "Command Palette did not close on Escape"
    focused_after_esc = page.evaluate("() => document.activeElement ? document.activeElement.id : ''")
    assert focused_after_esc == "command-palette-trigger", f"Focus did not restore on Escape: {focused_after_esc!r}"

    # Open with Ctrl+K, search MSFT, ArrowDown to Analyse MSFT and press Enter
    page.keyboard.press("Control+k")
    page.wait_for_function("() => document.activeElement && document.activeElement.id === 'command-palette-input'")
    page.locator("#command-palette-input").fill("MSFT")
    commands = page.evaluate("() => visibleCommands")
    msft_idx = next(i for i, c in enumerate(commands) if c["href"] == "sethistock.html?ticker=MSFT&source=command-palette")
    for _ in range(msft_idx):
        page.keyboard.press("ArrowDown")
    with page.expect_navigation():
        page.keyboard.press("Enter")
    assert "sethistock.html?ticker=MSFT&source=command-palette" in page.url, f"Unexpected Command Palette navigation URL: {page.url}"
    assert page.title() == "SethiStock | Company Research & Valuation"

    # Return to homepage and test Quick Launch validation + autocomplete + submit
    page.goto(f"{base_url}/index.html", wait_until="load")
    page.locator('#stock-launcher button[type="submit"]').click()
    assert page.locator("#launcher-error").is_visible(), "Empty Quick Launch submit should show validation error"

    ticker_input = page.locator("#launcher-ticker")
    ticker_input.fill("MS")
    page.locator('#launcher-suggestions button[role="option"]').first.wait_for(state="visible", timeout=3000)
    sug_overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    assert sug_overflow == 0, f"Autocomplete dropdown caused overflow {sug_overflow}px at {width}px"
    with page.expect_navigation():
        page.locator('#launcher-suggestions button[role="option"]').first.click()
    assert "sethistock.html?ticker=MSFT&source=hub-company-search" in page.url, f"Unexpected Quick Launch suggestion URL: {page.url}"

    page.goto(f"{base_url}/index.html", wait_until="load")
    page.locator("#launcher-ticker").fill("AAPL")
    with page.expect_navigation():
        page.locator('#stock-launcher button[type="submit"]').click()
    assert "sethistock.html?ticker=AAPL&source=hub" in page.url, f"Unexpected Quick Launch submit URL: {page.url}"


def verify_tool_page_navigation(page: Page, base_url: str) -> None:
    for card in EXPECTED_TOOL_CARDS:
        page.goto(f"{base_url}/index.html", wait_until="load")
        link = page.locator(f'#workflow a[href="{card["href"]}"]')
        with page.expect_navigation():
            link.click()
        assert card["href"] in page.url, f"Navigation failed for {card['href']}: got {page.url}"
        actual_title = page.title()
        assert actual_title == card["target_title"], (
            f"Target page {card['href']} title mismatch: {actual_title!r} != {card['target_title']!r}"
        )


def verify_secondary_titles(page: Page, base_url: str) -> None:
    checks = [
        ("privacy.html", "Privacy Policy | SethiWay"),
        ("terms.html", "Terms of Service | SethiWay"),
        ("admin.html", "SethiWay Admin | Owner Dashboard"),
        ("account.html", "My Workspace | SethiWay"),
        ("sethiportfolio-admin.html", "SethiPortfolio Admin | SethiWay"),
    ]
    for path_str, expected_title in checks:
        page.goto(f"{base_url}/{path_str}", wait_until="load")
        assert page.title() == expected_title, f"{path_str} title {page.title()!r} != {expected_title!r}"


def run_suite(screenshot_dir: pathlib.Path | None) -> dict[str, Any]:
    fixtures = load_fixtures()
    server, base_url = start_local_server()
    results: dict[str, Any] = {"scenarios": []}

    if screenshot_dir:
        screenshot_dir.mkdir(parents=True, exist_ok=True)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                viewports = [
                    ("mobile_320", 320, 844, "1col", False),
                    ("mobile_390", 390, 844, "1col", True),
                    ("tablet_640", 640, 900, "2col", False),
                    ("tablet_768", 768, 900, "2col", False),
                    ("desktop_1280", 1280, 900, "4col", False),
                    ("desktop_1440", 1440, 900, "4col", True),
                ]

                for name, width, height, grid_mode, run_deep in viewports:
                    context = browser.new_context(viewport={"width": width, "height": height})
                    context.add_init_script(STRIP_SUPABASE_SRI_INIT_JS)
                    network_log = {"mocked_requests": [], "blocked_external_requests": []}
                    context.route("**/*", make_route_handler(fixtures, network_log, allow_tailwind_stub=True))
                    page = context.new_page()
                    console_errors: list[str] = []
                    page_errors: list[str] = []
                    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
                    page.on("pageerror", lambda err: page_errors.append(str(err)))

                    page.goto(f"{base_url}/index.html", wait_until="load")
                    layout_data = assert_layout_and_cards(page, width, grid_mode)

                    if screenshot_dir and width in {320, 390, 1440}:
                        page.locator("#workflow").scroll_into_view_if_needed()
                        page.screenshot(path=str(screenshot_dir / f"sw09_{name}_workflow.png"), full_page=False)
                        page.evaluate("() => window.scrollTo(0, 0)")
                        page.screenshot(path=str(screenshot_dir / f"sw09_{name}_full.png"), full_page=True)

                    if run_deep:
                        verify_tab_order(page)
                        verify_search_links(page, base_url, width)
                        verify_tool_page_navigation(page, base_url)
                        if width == 1440:
                            verify_secondary_titles(page, base_url)
                    else:
                        # On 320px also verify Command Palette + Quick Launch overflow stays 0
                        page.locator("#command-palette-trigger").click()
                        assert page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") == 0
                        page.keyboard.press("Escape")

                    assert not network_log["blocked_external_requests"], (
                        f"Blocked unexpected external requests: {network_log['blocked_external_requests']}"
                    )
                    assert not console_errors, f"Console errors in {name}: {console_errors}"
                    assert not page_errors, f"Page errors in {name}: {page_errors}"

                    results["scenarios"].append(
                        {
                            "name": name,
                            "width": width,
                            "height": height,
                            "overflow": layout_data["overflow"],
                            "cta_texts": [c["cta"]["text"] for c in layout_data["cards"]],
                            "cta_heights": [c["cta"]["height"] for c in layout_data["cards"]],
                            "status": "PASS",
                        }
                    )
                    context.close()

                # Missing CDN fallback check at 390x844
                fb_ctx = browser.new_context(viewport={"width": 390, "height": 844})
                fb_net = {"mocked_requests": [], "blocked_external_requests": []}
                fb_ctx.route("**/*", make_route_handler(fixtures, fb_net, allow_tailwind_stub=False))
                fb_page = fb_ctx.new_page()
                fb_errors: list[str] = []
                fb_page.on("pageerror", lambda err: fb_errors.append(str(err)))
                fb_page.goto(f"{base_url}/index.html", wait_until="load")
                for card in EXPECTED_TOOL_CARDS:
                    loc = fb_page.locator(f'#workflow a[href="{card["href"]}"]')
                    assert loc.is_visible(), f"Fallback CTA missing for {card['href']}"
                    assert loc.inner_text().strip() == card["cta_text"]
                assert not fb_errors, f"Missing-CDN fallback pageerrors: {fb_errors}"
                results["scenarios"].append({"name": "missing_cdn_fallback_390", "status": "PASS"})
                fb_ctx.close()
            finally:
                browser.close()
    finally:
        server.shutdown()

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SW-09 Playwright verification suite.")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    args = parser.parse_args()

    results = run_suite(args.screenshot_dir)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"SW-09 Playwright verification passed ({len(results['scenarios'])} / {len(results['scenarios'])} scenarios).")
    for sc in results["scenarios"]:
        print(f"  - {sc['name']}: {sc['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
