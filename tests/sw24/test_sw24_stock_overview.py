#!/usr/bin/env python3
"""
SW-24 Playwright Verification & Before/After Capture: SethiStock Overview Scannability.

IMPORTANT — TEST-ONLY SUBSTITUTE ASSETS:
Real Tailwind Play CDN and Plotly 2.27.0 bundles are NOT available locally in this
offline environment. Browser layout checks and screenshots in this harness use:
  - Test-only substitute Tailwind CSS (extending tests/test_sw13_trends.py TEST_TAILWIND_CSS)
  - Test-only SVG Plotly stub (reusing tests/test_sw13_trends.py TEST_PLOTLY_JS)
All external hosts are intercepted with synthetic local fixtures only. No live or
production requests are made.

Also includes a raw-CSS mode (cdn.tailwindcss.com aborted) at 320 px and 1440 px to
verify scoped overview CSS in sethistock.html degrades cleanly without Tailwind.
"""

from __future__ import annotations

import argparse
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

from playwright.sync_api import sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tests"))

import test_sw13_trends as sw13_helpers  # noqa: E402

SW02_FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw02-recovery-fixtures.json"
SW13_FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw13-trends-fixtures.json"

VIEWPORTS = [
    ("narrow_320", 320, 740),
    ("mobile_390", 390, 844),
    ("desktop_1440", 1440, 900),
    ("wide_1920", 1920, 1080),
]

LONG_TICKER = "VERYLONGTICKER123456"

# Test-only substitute Tailwind utilities supplementing TEST_TAILWIND_CSS from test_sw13_trends.py.
# These approximate standard Tailwind v3 classes so offline layout checks can inspect
# the original class markup. NOT real Tailwind Play CDN.
SW24_SUBSTITUTE_TAILWIND_EXTRA_CSS = r"""
button { border: 0; background-color: transparent; padding: 0; }
.h-\[3px\] { height: 3px; }
.h-1\.5 { height: 0.375rem; }
.w-1\.5 { width: 0.375rem; }
.h-2\.5 { height: 0.625rem; }
.w-2\.5 { width: 0.625rem; }
.px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
.py-2\.5 { padding-top: 0.625rem; padding-bottom: 0.625rem; }
.py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
.p-8 { padding: 2rem; }
.mt-6 { margin-top: 1.5rem; }
.mt-auto { margin-top: auto; }
.mr-3 { margin-right: 0.75rem; }
.mb-1 { margin-bottom: 0.25rem; }
.mb-2\.5 { margin-bottom: 0.625rem; }
.mb-4 { margin-bottom: 1rem; }
.gap-x-7 { column-gap: 1.75rem; }
.gap-y-2 { row-gap: 0.5rem; }
.space-x-3 > * + * { margin-left: 0.75rem; }
.space-x-4 > * + * { margin-left: 1rem; }
.space-x-6 > * + * { margin-left: 1.5rem; }
.border-blue-100 { border-color: #dbeafe; }
.border-red-500 { border-color: #ef4444; }
.border-yellow-500 { border-color: #eab308; }
.bg-blue-50\/70 { background-color: rgba(239, 246, 255, 0.7); }
.bg-amber-600 { background-color: #d97706; }
.bg-red-600 { background-color: #dc2626; }
.bg-red-500 { background-color: #ef4444; }
.bg-green-500 { background-color: #22c55e; }
.bg-emerald-500 { background-color: #10b981; }
.bg-purple-50 { background-color: #faf5ff; }
.text-blue-800 { color: #1e40af; }
.text-emerald-600 { color: #059669; }
.text-green-600 { color: #16a34a; }
.text-green-700 { color: #15803d; }
.text-purple-600 { color: #9333ea; }
.text-purple-700 { color: #7e22ce; }
.text-red-500 { color: #ef4444; }
.text-red-800 { color: #991b1b; }
.text-yellow-500 { color: #eab308; }
.text-xl { font-size: 1.25rem; line-height: 1.75rem; }
.text-6xl { font-size: 3.75rem; line-height: 1; }
.tracking-tight { letter-spacing: -0.025em; }
.tracking-tighter { letter-spacing: -0.05em; }
.leading-relaxed { line-height: 1.625; }
.opacity-0 { opacity: 0; }
.opacity-100 { opacity: 1; }
.opacity-75 { opacity: 0.75; }
.rounded-l-xl { border-top-left-radius: 0.75rem; border-bottom-left-radius: 0.75rem; }
.rounded-r-xl { border-top-right-radius: 0.75rem; border-bottom-right-radius: 0.75rem; }
.border-t-transparent { border-top-color: transparent; }
.border-current { border-color: currentColor; }
.flex-shrink-0 { flex-shrink: 0; }
.cursor-pointer { cursor: pointer; }
.h-full { height: 100%; }
.animate-spin { animation: sw24-spin 1s linear infinite; }
@keyframes sw24-spin { to { transform: rotate(360deg); } }
.flex > *, .grid > * { min-width: 0; }
@media (min-width: 640px) {
  .sm\:flex { display: flex; }
  .sm\:flex-wrap { flex-wrap: wrap; }
  .sm\:w-auto { width: auto; }
  .sm\:p-6 { padding: 1.5rem; }
  .sm\:px-4 { padding-left: 1rem; padding-right: 1rem; }
  .sm\:py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; }
  .sm\:gap-3 { gap: 0.75rem; }
  .sm\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .sm\:text-5xl { font-size: 3rem; line-height: 1; }
  .sm\:text-6xl { font-size: 3.75rem; line-height: 1; }
  .sm\:justify-between { justify-content: space-between; }
}
@media (min-width: 768px) {
  .md\:flex { display: flex; }
  .sw-overview-score-btn.md\:flex { display: flex !important; }
  .md\:flex-row { flex-direction: row; }
  .md\:items-end { align-items: flex-end; }
  .md\:justify-start { justify-content: flex-start; }
  .md\:justify-end { justify-content: flex-end; }
  .md\:text-right { text-align: right; }
  .md\:w-auto { width: auto; }
  .md\:p-8 { padding: 2rem; }
  .md\:mt-0 { margin-top: 0; }
  .md\:mb-8 { margin-bottom: 2rem; }
  .md\:gap-2 { gap: 0.5rem; }
  .md\:text-6xl { font-size: 3.75rem; line-height: 1; }
}
@media (min-width: 1024px) {
  .lg\:justify-between { justify-content: space-between; }
  .lg\:w-auto { width: auto; }
  .lg\:gap-4 { gap: 1rem; }
}
@media (min-width: 1280px) {
  .xl\:flex-nowrap { flex-wrap: nowrap; }
  .xl\:gap-8 { gap: 2rem; }
}
"""

SUBSTITUTE_TAILWIND_JS = sw13_helpers.TEST_TAILWIND_JS + f"""
(() => {{
  if (document.getElementById('sw24-substitute-tailwind-extra')) return;
  const st = document.createElement('style');
  st.id = 'sw24-substitute-tailwind-extra';
  st.textContent = {json.dumps(SW24_SUBSTITUTE_TAILWIND_EXTRA_CSS)};
  (document.head || document.documentElement).appendChild(st);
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
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def load_json(path: pathlib.Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def cors_headers() -> dict[str, str]:
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
        "Content-Type": "application/json",
    }


def json_response(route, body: Any, status: int = 200) -> None:
    route.fulfill(status=status, headers=cors_headers(), body=json.dumps(body))


def build_negative_msft(sw02: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    stock = copy.deepcopy(sw02["stocks"]["MSFT"])
    stock["current_price"] = 398.40
    stock["change"] = -14.85
    stock["pct_change"] = -3.59
    stock["summary"] = "[Synthetic SW-24 Negative Change Fixture] Microsoft Corporation down intraday for overview contrast and sign verification."
    stock["chart_preview"] = {
        "dates": ["2025-12-15", "2026-04-15", "2026-08-15", "2026-12-15"],
        "opens": [448.0, 436.0, 419.0, 405.0],
        "highs": [452.0, 440.0, 424.0, 409.5],
        "lows": [442.0, 429.0, 410.0, 396.0],
        "closes": [445.2, 432.8, 415.0, 398.4],
    }
    quote = {
        "ticker": "MSFT",
        "current_price": 398.40,
        "change": -14.85,
        "pct_change": -3.59,
        "market_cap": "$2.96T",
        "quote_updated_at": "2026-12-21T13:55:00Z",
    }
    chart = copy.deepcopy(stock["chart_preview"])
    return stock, quote, chart


def build_long_ticker(sw02: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    stock = copy.deepcopy(sw02["stocks"]["MSFT"])
    stock["ticker"] = LONG_TICKER
    stock["current_price"] = 12456.78
    stock["change"] = -1234.56
    stock["pct_change"] = -9.02
    stock["summary"] = f"[Synthetic SW-24 Long Ticker Fixture] Stress-test for 20-character symbol {LONG_TICKER} and wide negative quote values."
    stock["chart_preview"] = {
        "dates": ["2025-12-15", "2026-04-15", "2026-08-15", "2026-12-15"],
        "opens": [14000.0, 13600.0, 13100.0, 12700.0],
        "highs": [14200.0, 13800.0, 13300.0, 12900.0],
        "lows": [13500.0, 13000.0, 12500.0, 12300.0],
        "closes": [13950.0, 13450.0, 12980.0, 12456.78],
    }
    quote = {
        "ticker": LONG_TICKER,
        "current_price": 12456.78,
        "change": -1234.56,
        "pct_change": -9.02,
        "market_cap": "$842.0B",
        "quote_updated_at": "2026-12-21T13:55:00Z",
    }
    chart = copy.deepcopy(stock["chart_preview"])
    return stock, quote, chart


def measure_overview(page, viewport_width: int) -> dict[str, Any]:
    return page.evaluate(
        """(vpWidth) => {
            const box = (sel) => {
                const el = document.querySelector(sel);
                if (!el) return null;
                const r = el.getBoundingClientRect();
                const cs = window.getComputedStyle(el);
                return {
                    left: Math.round(r.left * 10) / 10,
                    top: Math.round(r.top * 10) / 10,
                    right: Math.round(r.right * 10) / 10,
                    bottom: Math.round(r.bottom * 10) / 10,
                    width: Math.round(r.width * 10) / 10,
                    height: Math.round(r.height * 10) / 10,
                    display: cs.display,
                    visibility: cs.visibility,
                    backgroundColor: cs.backgroundColor,
                    borderTopColor: cs.borderTopColor,
                    borderLeftColor: cs.borderLeftColor,
                    borderLeftWidth: cs.borderLeftWidth,
                    color: cs.color,
                    fontSize: cs.fontSize,
                    fontWeight: cs.fontWeight,
                    outlineStyle: cs.outlineStyle,
                    outlineWidth: cs.outlineWidth,
                    outlineColor: cs.outlineColor,
                    boxShadow: cs.boxShadow,
                };
            };
            const overlaps = (a, b) => {
                if (!a || !b || a.width === 0 || b.width === 0 || a.height === 0 || b.height === 0) return false;
                return !(a.right <= b.left + 1 || b.right <= a.left + 1 || a.bottom <= b.top + 1 || b.bottom <= a.top + 1);
            };
            const doc = document.documentElement;
            const ticker = box('#display-ticker');
            const price = box('#display-price');
            const change = box('#display-change');
            const pct = box('#display-pct');
            const status = box('#market-data-status');
            const label = box('#market-data-label');
            const score = box('[aria-label="Open Sethi Score breakdown"]');
            const tf = box('#timeframe-controls');
            const chart = box('#price-chart');
            const header = box('.site-header');
            const loading = box('#loading-bubble');
            const banner = box('#error-banner');
            const retryBtn = box('#retry-analysis-btn');
            const watchBtn = box('#watchlist-btn');
            const addBtn = box('button[onclick="openPortfolioAdminFromStock()"]');
            const activeTfEl = document.querySelector('#timeframe-controls .tf-btn.active');
            const activeTypeEl = document.querySelector('#type-controls .type-btn.active');
            const focused = document.activeElement;
            const focusedBox = focused && focused !== document.body ? {
                id: focused.id || null,
                tag: focused.tagName,
                text: (focused.textContent || '').trim().slice(0, 40),
                rect: (() => {
                    const r = focused.getBoundingClientRect();
                    return { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right) };
                })(),
                outlineStyle: window.getComputedStyle(focused).outlineStyle,
                outlineWidth: window.getComputedStyle(focused).outlineWidth,
                boxShadow: window.getComputedStyle(focused).boxShadow,
            } : null;

            const scoreBetweenTickerAndPrice = Boolean(
                ticker && price && score && score.width > 0 &&
                ticker.right <= score.left + 8 && score.right <= price.left + 8 &&
                Math.abs(score.top - price.top) < 120
            );
            const overviewSelectors = [
                '#search-form', '#error-banner', '#loading-bubble', '#stock-overview-card',
                '#display-ticker', '#display-price', '#display-change', '#display-pct',
                '#market-data-status', '#timeframe-controls', '#type-controls', '#price-chart',
                '#watchlist-btn', 'button[onclick="openPortfolioAdminFromStock()"]',
                '#retry-analysis-btn'
            ];
            let overviewMaxRight = 0;
            let overviewOverflowCulprits = [];
            for (const sel of overviewSelectors) {
                const b = box(sel);
                if (b && b.width > 0 && b.height > 0 && b.display !== 'none') {
                    if (b.right > overviewMaxRight) overviewMaxRight = b.right;
                    if (b.right > vpWidth + 2 || b.left < -1) {
                        overviewOverflowCulprits.push({ sel, left: b.left, right: b.right, width: b.width });
                    }
                }
            }
            const h1Count = document.querySelectorAll('h1').length;

            return {
                viewportWidth: vpWidth,
                docScrollWidth: doc.scrollWidth,
                docClientWidth: doc.clientWidth,
                overflowX: doc.scrollWidth - doc.clientWidth,
                overviewMaxRight: Math.round(overviewMaxRight * 10) / 10,
                overviewOverflowX: Math.round(Math.max(0, overviewMaxRight - vpWidth) * 10) / 10,
                overviewOverflowCulprits,
                h1Count,
                headerBottom: header ? header.bottom : 0,
                ticker, price, change, pct, status, label, score, tf, chart,
                loading, banner, retryBtn, watchBtn, addBtn,
                scoreBetweenTickerAndPrice,
                tickerAboveChart: Boolean(ticker && chart && ticker.bottom <= chart.top + 2),
                priceAboveChart: Boolean(price && chart && price.bottom <= chart.top + 2),
                changeAboveChart: Boolean(change && chart && change.bottom <= chart.top + 2),
                statusAboveChart: Boolean(status && chart && status.bottom <= chart.top + 2),
                statusOverlapsPrice: overlaps(status, price),
                tickerOverlapsPrice: overlaps(ticker, price),
                tickerOverlapsWatch: overlaps(ticker, watchBtn),
                activeTf: activeTfEl ? {
                    period: activeTfEl.dataset.period,
                    text: activeTfEl.textContent.trim(),
                    ariaPressed: activeTfEl.getAttribute('aria-pressed'),
                    bg: window.getComputedStyle(activeTfEl).backgroundColor,
                    color: window.getComputedStyle(activeTfEl).color,
                } : null,
                activeType: activeTypeEl ? {
                    type: activeTypeEl.dataset.type,
                    text: activeTypeEl.textContent.trim(),
                    ariaPressed: activeTypeEl.getAttribute('aria-pressed'),
                    bg: window.getComputedStyle(activeTypeEl).backgroundColor,
                    color: window.getComputedStyle(activeTypeEl).color,
                } : null,
                focused: focusedBox,
                errorBannerClass: document.getElementById('error-banner')?.className || '',
                errorStateBadgeText: document.getElementById('error-state-badge')?.textContent?.trim() || '',
                errorTitleText: document.getElementById('error-title')?.textContent?.trim() || '',
                errorMessageText: document.getElementById('error-message')?.textContent?.trim() || '',
                statusMode: document.getElementById('market-data-status')?.getAttribute('data-status-mode') || '',
                statusText: document.getElementById('market-data-status')?.textContent?.trim() || '',
                quoteState: document.getElementById('stock-overview-card')?.dataset?.quoteState || '',
                loadingText: document.getElementById('loading-bubble-text')?.textContent?.trim() || '',
                priceText: document.getElementById('display-price')?.textContent?.trim() || '',
                changeText: document.getElementById('display-change')?.textContent?.trim() || '',
                pctText: document.getElementById('display-pct')?.textContent?.trim() || '',
                periodPillText: document.getElementById('period-pct-pill')?.textContent?.trim() || '',
                periodLabelText: document.getElementById('price-chart-period-label')?.textContent?.trim() || '',
            };
        }""",
        viewport_width,
    )


def make_route_handler(
    sw02: dict[str, Any],
    sw13: dict[str, Any],
    state: dict[str, Any],
    tailwind_mode: str,
    neg_data: tuple[dict[str, Any], dict[str, Any], dict[str, Any]],
    long_data: tuple[dict[str, Any], dict[str, Any], dict[str, Any]],
):
    neg_stock, neg_quote, neg_chart = neg_data
    long_stock, long_quote, long_chart = long_data

    def handle_route(route) -> None:
        req = route.request
        parsed = urllib.parse.urlparse(req.url)
        host = parsed.netloc
        path = parsed.path

        if host.startswith("127.0.0.1") or host.startswith("localhost"):
            route.continue_()
            return

        if req.method == "OPTIONS":
            route.fulfill(status=204, headers=cors_headers(), body="")
            return

        if host == "cdn.tailwindcss.com":
            if tailwind_mode == "substitute":
                route.fulfill(
                    status=200,
                    headers={"Content-Type": "application/javascript"},
                    body=SUBSTITUTE_TAILWIND_JS,
                )
            else:
                route.abort("failed")
            return

        if host == "cdn.plot.ly":
            route.fulfill(
                status=200,
                headers={"Content-Type": "application/javascript"},
                body=sw13_helpers.TEST_PLOTLY_JS,
            )
            return

        if host == "cdn.jsdelivr.net":
            route.fulfill(
                status=200,
                headers={"Content-Type": "application/javascript"},
                body="window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: null } }), onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }) } }) };",
            )
            return

        if host == "sethistock-api.onrender.com":
            state["requests"].append({"method": req.method, "path": path, "query": parsed.query})
            if path in {"/api/runtime/status", "/api/runtime-status"}:
                json_response(route, sw02["runtime_status"])
                return
            if path.startswith("/api/telemetry"):
                json_response(route, {"ok": True})
                return
            if path in {"/autocomplete", "/api/search"}:
                json_response(route, sw02["autocomplete"]["MSFT"])
                return
            if path == "/api/peers":
                json_response(route, sw02["peers"])
                return
            if path.startswith("/api/research/"):
                json_response(route, sw13["research"])
                return
            if path.startswith("/api/sec/"):
                json_response(route, sw13["tickers"]["MSFT"]["sec"]["annual"])
                return
            if path.startswith("/api/quote/"):
                symbol = urllib.parse.unquote(path.split("/api/quote/", 1)[1].split("/", 1)[0]).upper()
                mode = state["mode"]
                if mode == "loading_hold":
                    state["held_routes"].append(route)
                    return
                if mode == "fail_503":
                    json_response(route, {"error": "Synthetic outage"}, status=503)
                    return
                if mode == "cached_then_retry":
                    if state["msft_retry_stage"] == 0:
                        json_response(route, sw02["quotes"]["MSFT_CACHED"])
                    else:
                        live_q = copy.deepcopy(sw02["quotes"]["MSFT"])
                        live_q["quote_updated_at"] = "2026-12-21T13:55:00Z"
                        json_response(route, live_q)
                    return
                if mode == "negative_msft":
                    json_response(route, neg_quote)
                    return
                if mode == "long_ticker" or symbol == LONG_TICKER:
                    json_response(route, long_quote)
                    return
                live_q = copy.deepcopy(sw02["quotes"]["MSFT"])
                live_q["quote_updated_at"] = "2026-12-21T13:55:00Z"
                json_response(route, live_q)
                return

            if path.startswith("/api/chart/"):
                symbol = urllib.parse.unquote(path.split("/api/chart/", 1)[1].split("/", 1)[0]).upper()
                qs = urllib.parse.parse_qs(parsed.query)
                period = (qs.get("period") or ["1y"])[0]
                if state["mode"] == "loading_hold":
                    state["held_routes"].append(route)
                    return
                if state["mode"] == "fail_503":
                    json_response(route, {"error": "Synthetic outage"}, status=503)
                    return
                if state["mode"] == "negative_msft":
                    chart = copy.deepcopy(neg_chart)
                    if period == "5y":
                        chart["closes"] = [310.0, 355.0, 385.0, 398.4]
                    json_response(route, chart)
                    return
                if state["mode"] == "long_ticker" or symbol == LONG_TICKER:
                    json_response(route, long_chart)
                    return
                chart = copy.deepcopy(sw02["charts"]["MSFT|1y|1d"])
                if period == "5y":
                    chart = copy.deepcopy(sw02["charts"].get("MSFT|5y|1wk", chart))
                elif period == "1d":
                    chart = copy.deepcopy(sw02["charts"].get("MSFT|1d|5m", chart))
                json_response(route, chart)
                return

            if path.startswith("/api/stock/"):
                symbol = urllib.parse.unquote(path.split("/api/stock/", 1)[1].split("/", 1)[0]).upper()
                mode = state["mode"]
                if mode == "loading_hold":
                    state["held_routes"].append(route)
                    return
                if mode == "fail_503":
                    state["stock_attempts"] += 1
                    json_response(route, {"error": "Synthetic outage"}, status=503)
                    return
                if mode == "cached_then_retry":
                    state["stock_attempts"] += 1
                    if state["msft_retry_stage"] == 0:
                        json_response(route, {"error": "Synthetic outage"}, status=503)
                        return
                    live_s = copy.deepcopy(sw02["stocks"]["MSFT"])
                    live_s["quote_updated_at"] = "2026-12-21T13:55:00Z"
                    json_response(route, live_s)
                    return
                if mode == "negative_msft":
                    json_response(route, neg_stock)
                    return
                if mode == "long_ticker" or symbol == LONG_TICKER:
                    json_response(route, long_stock)
                    return
                live_s = copy.deepcopy(sw02["stocks"]["MSFT"])
                live_s["quote_updated_at"] = "2026-12-21T13:55:00Z"
                json_response(route, live_s)
                return

        if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
            state["requests"].append({"method": req.method, "path": path, "query": parsed.query})
            if state["mode"] == "cached_then_retry" and state["msft_retry_stage"] == 0:
                json_response(route, [sw02["snapshots"]["MSFT_QUOTE_1030_CHART_1600"]])
            else:
                json_response(route, [])
            return

        if host in {"sethimacro.onrender.com", "gqqftksplktxfrilltsx.supabase.co", "api.web3forms.com"}:
            state["requests"].append({"method": req.method, "path": path, "query": parsed.query})
            if host == "sethimacro.onrender.com" and path == "/api/pillar-rates":
                json_response(route, sw02["pillar_rates"])
            else:
                json_response(route, {})
            return

        state["unexpected_external"].append(req.url)
        route.abort("blockedbyclient")

    return handle_route


def release_held(state: dict[str, Any]) -> None:
    while state["held_routes"]:
        r = state["held_routes"].pop()
        try:
            r.abort("aborted")
        except Exception:
            pass


def run_viewport(
    playwright,
    base_url: str,
    sw02: dict[str, Any],
    sw13: dict[str, Any],
    vp_name: str,
    width: int,
    height: int,
    tailwind_mode: str,
    verify_mode: str,
    screenshot_dir: pathlib.Path | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    neg_data = build_negative_msft(sw02)
    long_data = build_long_ticker(sw02)
    checks: list[dict[str, Any]] = []
    metrics_by_state: dict[str, Any] = {}

    browser = playwright.chromium.launch(headless=True)
    try:
        context = browser.new_context(viewport={"width": width, "height": height})
        page = context.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        state: dict[str, Any] = {
            "mode": "live",
            "msft_retry_stage": 0,
            "stock_attempts": 0,
            "requests": [],
            "held_routes": [],
            "unexpected_external": [],
        }

        page.route("**/*", make_route_handler(sw02, sw13, state, tailwind_mode, neg_data, long_data))

        def record_check(name: str, passed: bool, detail: Any = None) -> None:
            checks.append({"check": f"{vp_name}:{tailwind_mode}:{name}", "passed": bool(passed), "detail": detail})

        def shot(slug: str) -> None:
            if screenshot_dir is not None:
                screenshot_dir.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(screenshot_dir / f"sw24_{vp_name}_{tailwind_mode}_{slug}.png"), full_page=False)

        # 1. Loading state (held request)
        state["mode"] = "loading_hold"
        state["requests"].clear()
        page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
        page.wait_for_selector("#ticker-input", state="visible")
        page.fill("#ticker-input", "MSFT")
        page.click("#search-btn")
        page.wait_for_selector("#loading-bubble:not(.hidden)", timeout=5000)
        page.wait_for_timeout(150)
        loading_m = measure_overview(page, width)
        metrics_by_state["loading"] = loading_m
        shot("01_loading")
        if verify_mode == "verify":
            record_check(
                "loading_state_distinct_and_fits",
                loading_m["overviewOverflowX"] <= 2
                and loading_m["loading"] is not None
                and loading_m["loading"]["width"] > 0
                and any(tok in loading_m["loadingText"] for tok in ("Loading", "Starting", "Connecting")),
                {
                    "overviewOverflowX": loading_m["overviewOverflowX"],
                    "docOverflowX": loading_m["overflowX"],
                    "culprits": loading_m["overviewOverflowCulprits"],
                    "loading": loading_m["loading"],
                    "loadingText": loading_m["loadingText"],
                },
            )
        release_held(state)

        # 2. Failed 503 state -> Retry via keyboard Enter -> Live MSFT
        state["mode"] = "fail_503"
        state["stock_attempts"] = 0
        state["requests"].clear()
        page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
        page.wait_for_selector("#ticker-input", state="visible")
        page.fill("#ticker-input", "MSFT")
        page.click("#search-btn")
        page.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
        page.wait_for_timeout(100)
        fail_m = measure_overview(page, width)
        metrics_by_state["failed_503"] = fail_m
        shot("02_failed")

        # Keyboard focus on Retry button and activate with Enter
        page.locator("#retry-analysis-btn").focus()
        page.wait_for_timeout(60)
        retry_focus_m = measure_overview(page, width)
        state["mode"] = "live"
        page.keyboard.press("Enter")
        page.wait_for_function("() => document.getElementById('display-price')?.textContent?.trim() === '$428.50'", timeout=8000)
        page.wait_for_selector("#price-chart.js-plotly-plot svg", timeout=5000)
        page.wait_for_timeout(650)
        live_after_retry_m = measure_overview(page, width)
        metrics_by_state["live_msft"] = live_after_retry_m
        shot("03_live_msft")

        if verify_mode == "verify":
            record_check(
                "failed_state_distinct_and_fits",
                fail_m["overviewOverflowX"] <= 2
                and "sw-banner-warning" not in fail_m["errorBannerClass"]
                and fail_m["errorStateBadgeText"].upper() == "LOAD FAILED"
                and ("Unable to load" in fail_m["errorTitleText"] or "Service unavailable" in fail_m["errorTitleText"]),
                {
                    "overviewOverflowX": fail_m["overviewOverflowX"],
                    "docOverflowX": fail_m["overflowX"],
                    "badge": fail_m["errorStateBadgeText"],
                    "banner": fail_m["banner"],
                    "title": fail_m["errorTitleText"],
                },
            )
            record_check(
                "retry_keyboard_recovers_to_live",
                retry_focus_m["focused"] is not None
                and retry_focus_m["focused"]["id"] == "retry-analysis-btn"
                and live_after_retry_m["statusMode"] in ("live", "price-live")
                and live_after_retry_m["quoteState"] in ("live", "partial")
                and live_after_retry_m["priceText"] == "$428.50"
                and live_after_retry_m["overviewOverflowX"] <= 2,
                {
                    "retryFocus": retry_focus_m["focused"],
                    "statusMode": live_after_retry_m["statusMode"],
                    "quoteState": live_after_retry_m["quoteState"],
                    "price": live_after_retry_m["priceText"],
                    "overviewOverflowX": live_after_retry_m["overviewOverflowX"],
                },
            )

        # 3. Cached fallback state -> Retry -> Live
        state["mode"] = "cached_then_retry"
        state["msft_retry_stage"] = 0
        state["requests"].clear()
        page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
        page.wait_for_selector("#ticker-input", state="visible")
        page.fill("#ticker-input", "MSFT")
        page.click("#search-btn")
        page.wait_for_selector("#error-banner.sw-banner-warning:not(.hidden)", timeout=8000)
        page.wait_for_function("() => document.getElementById('market-data-status')?.getAttribute('data-status-mode') === 'cached-fallback'", timeout=8000)
        page.wait_for_timeout(150)
        cached_m = measure_overview(page, width)
        metrics_by_state["cached_fallback"] = cached_m
        shot("04_cached")

        # Distinguish cached vs failed vs loading hierarchy in verify mode
        if verify_mode == "verify":
            distinct_bg = (
                fail_m["banner"]["backgroundColor"] != cached_m["banner"]["backgroundColor"]
                and loading_m["loading"]["backgroundColor"] != fail_m["banner"]["backgroundColor"]
                and loading_m["loading"]["backgroundColor"] != cached_m["banner"]["backgroundColor"]
            )
            distinct_border = (
                fail_m["banner"]["borderLeftColor"] != cached_m["banner"]["borderLeftColor"]
                and loading_m["loading"]["borderLeftColor"] != cached_m["banner"]["borderLeftColor"]
                and loading_m["loading"]["borderLeftColor"] != fail_m["banner"]["borderLeftColor"]
            )
            record_check(
                "cached_vs_failed_vs_loading_hierarchy",
                cached_m["overviewOverflowX"] <= 2
                and distinct_bg
                and distinct_border
                and cached_m["errorStateBadgeText"].upper() == "CACHED DATA"
                and cached_m["quoteState"] == "cached"
                and "cached" in cached_m["errorTitleText"].lower()
                and "Cached" in cached_m["statusText"]
                and not cached_m["statusOverlapsPrice"]
                and cached_m["statusAboveChart"]
                and cached_m["priceAboveChart"],
                {
                    "overviewOverflowX": cached_m["overviewOverflowX"],
                    "docOverflowX": cached_m["overflowX"],
                    "distinctBg": distinct_bg,
                    "distinctBorder": distinct_border,
                    "cachedBadge": cached_m["errorStateBadgeText"],
                    "quoteState": cached_m["quoteState"],
                    "loadingBg": loading_m["loading"]["backgroundColor"],
                    "cachedBg": cached_m["banner"]["backgroundColor"],
                    "failedBg": fail_m["banner"]["backgroundColor"],
                    "loadingLeft": loading_m["loading"]["borderLeftColor"],
                    "cachedLeft": cached_m["banner"]["borderLeftColor"],
                    "failedLeft": fail_m["banner"]["borderLeftColor"],
                },
            )

        state["msft_retry_stage"] = 1
        page.click("#retry-analysis-btn")
        page.wait_for_function("() => document.getElementById('display-price')?.textContent?.trim() === '$428.50' && document.getElementById('error-banner')?.classList.contains('hidden')", timeout=8000)
        page.wait_for_timeout(100)

        # 4. Negative change MSFT + chart navigation & selected period + request count check
        state["mode"] = "negative_msft"
        state["requests"].clear()
        page.goto(f"{base_url}/sethistock.html?ticker=MSFT#price-chart", wait_until="domcontentloaded")
        page.wait_for_function("() => document.getElementById('display-price')?.textContent?.trim() === '$398.40'", timeout=8000)
        page.wait_for_selector("#price-chart.js-plotly-plot svg", timeout=5000)
        page.wait_for_timeout(650)
        neg_chart_nav_m = measure_overview(page, width)
        metrics_by_state["negative_chart_nav"] = neg_chart_nav_m
        shot("05_negative_chart_nav")

        # Also scroll back to top for negative overview hero screenshot
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(80)
        neg_top_m = measure_overview(page, width)
        metrics_by_state["negative_msft_top"] = neg_top_m
        shot("06_negative_overview")

        # Check request counts on single MSFT load (exclude telemetry)
        load_paths = [r["path"] for r in state["requests"] if not r["path"].startswith("/api/telemetry")]
        count_stock = sum(1 for p in load_paths if p == "/api/stock/MSFT")
        count_quote = sum(1 for p in load_paths if p == "/api/quote/MSFT")
        count_chart = sum(1 for p in load_paths if p == "/api/chart/MSFT")

        # Switch timeframe 1Y -> 5Y -> Candle
        state["requests"].clear()
        page.click("#timeframe-controls button[data-period='5y']")
        page.wait_for_selector("#timeframe-controls button[data-period='5y'].active", timeout=5000)
        page.wait_for_timeout(120)
        tf_5y_reqs = [r["path"] for r in state["requests"] if r["path"].startswith("/api/chart/")]
        page.click("#type-controls button[data-type='candlestick']")
        page.wait_for_selector("#type-controls button[data-type='candlestick'].active", timeout=5000)
        page.wait_for_timeout(100)
        period_switch_m = measure_overview(page, width)
        metrics_by_state["negative_5y_candle"] = period_switch_m
        shot("07_5y_candle")

        if verify_mode == "verify":
            focus_below_header = (
                neg_chart_nav_m["focused"] is not None
                and neg_chart_nav_m["focused"]["text"] == "1Y"
                and neg_chart_nav_m["focused"]["rect"]["top"] >= neg_chart_nav_m["headerBottom"] - 1
            )
            record_check(
                "overview_grouping_and_no_score_wedge",
                neg_top_m["overviewOverflowX"] <= 2
                and neg_top_m["h1Count"] == 1
                and neg_top_m["tickerAboveChart"]
                and neg_top_m["priceAboveChart"]
                and neg_top_m["changeAboveChart"]
                and neg_top_m["statusAboveChart"]
                and not neg_top_m["scoreBetweenTickerAndPrice"]
                and not neg_top_m["statusOverlapsPrice"]
                and not neg_top_m["tickerOverlapsPrice"]
                and not neg_top_m["tickerOverlapsWatch"],
                {
                    "overviewOverflowX": neg_top_m["overviewOverflowX"],
                    "docOverflowX": neg_top_m["overflowX"],
                    "culprits": neg_top_m["overviewOverflowCulprits"],
                    "h1Count": neg_top_m["h1Count"],
                    "scoreBetween": neg_top_m["scoreBetweenTickerAndPrice"],
                    "ticker": neg_top_m["ticker"],
                    "price": neg_top_m["price"],
                    "status": neg_top_m["status"],
                    "chartTop": neg_top_m["chart"]["top"] if neg_top_m["chart"] else None,
                },
            )
            record_check(
                "negative_change_and_selected_period",
                neg_top_m["changeText"] == "-$14.85"
                and neg_top_m["pctText"] == "-3.59%"
                and neg_top_m["periodPillText"].startswith("-")
                and neg_top_m["periodLabelText"] == "1Y · Line"
                and period_switch_m["periodLabelText"] == "5Y · Candle"
                and period_switch_m["activeTf"] is not None
                and period_switch_m["activeTf"]["period"] == "5y"
                and period_switch_m["activeTf"]["ariaPressed"] == "true"
                and period_switch_m["activeType"] is not None
                and period_switch_m["activeType"]["type"] == "candlestick"
                and period_switch_m["activeType"]["ariaPressed"] == "true",
                {
                    "change": neg_top_m["changeText"],
                    "pct": neg_top_m["pctText"],
                    "pill": neg_top_m["periodPillText"],
                    "initialLabel": neg_top_m["periodLabelText"],
                    "switchedLabel": period_switch_m["periodLabelText"],
                    "activeTf": period_switch_m["activeTf"],
                    "activeType": period_switch_m["activeType"],
                },
            )
            record_check(
                "chart_nav_focus_and_request_counts",
                focus_below_header
                and count_stock == 1
                and count_quote == 1
                and count_chart == 1
                and len(tf_5y_reqs) == 1,
                {
                    "focused": neg_chart_nav_m["focused"],
                    "headerBottom": neg_chart_nav_m["headerBottom"],
                    "counts": {"stock": count_stock, "quote": count_quote, "chart": count_chart, "tf5y": len(tf_5y_reqs)},
                },
            )

        # 5. Long ticker (20 chars) + large negative change
        state["mode"] = "long_ticker"
        state["requests"].clear()
        page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
        page.wait_for_selector("#ticker-input", state="visible")
        page.fill("#ticker-input", LONG_TICKER)
        page.click("#search-btn")
        page.wait_for_function(f"() => document.getElementById('display-ticker')?.textContent?.trim() === '{LONG_TICKER}'", timeout=8000)
        page.wait_for_selector("#price-chart.js-plotly-plot svg", timeout=5000)
        page.wait_for_timeout(650)
        long_m = measure_overview(page, width)
        metrics_by_state["long_ticker"] = long_m
        shot("08_long_ticker")

        if verify_mode == "verify":
            record_check(
                "long_ticker_no_overflow_or_overlap",
                long_m["overviewOverflowX"] <= 2
                and not long_m["tickerOverlapsPrice"]
                and not long_m["statusOverlapsPrice"]
                and not long_m["tickerOverlapsWatch"]
                and long_m["ticker"]["right"] <= width + 2
                and long_m["price"]["right"] <= width + 2
                and long_m["status"]["right"] <= width + 2,
                {
                    "overviewOverflowX": long_m["overviewOverflowX"],
                    "docOverflowX": long_m["overflowX"],
                    "culprits": long_m["overviewOverflowCulprits"],
                    "ticker": long_m["ticker"],
                    "price": long_m["price"],
                    "status": long_m["status"],
                },
            )

        # 6. Keyboard focus visibility across overview controls (real Tab navigation)
        tab_results = []
        page.evaluate("() => window.scrollTo(0, 0)")
        target_ids = {"watchlist-btn", "add-portfolio", "1Y", "Line"}
        page.locator("#ticker-input").focus()
        seen = set()
        for _ in range(20):
            page.keyboard.press("Tab")
            info = page.evaluate("""() => {
                const el = document.activeElement;
                if (!el || el === document.body) return null;
                const cs = window.getComputedStyle(el);
                const text = (el.textContent || '').trim();
                const key = el.id === 'watchlist-btn'
                    ? 'watchlist-btn'
                    : (el.getAttribute('onclick') === 'openPortfolioAdminFromStock()' ? 'add-portfolio' : text);
                return {
                    key,
                    id: el.id || text,
                    matchesFocusVisible: el.matches(':focus-visible'),
                    outlineStyle: cs.outlineStyle,
                    outlineWidth: cs.outlineWidth,
                    boxShadow: cs.boxShadow,
                };
            }""")
            if info and info["key"] in target_ids and info["key"] not in seen:
                seen.add(info["key"])
                tab_results.append(info)
                if len(seen) == len(target_ids):
                    break
        metrics_by_state["keyboard_focus"] = tab_results
        if verify_mode == "verify":
            all_visible_focus = all(
                t["matchesFocusVisible"]
                and ((t["outlineStyle"] != "none" and t["outlineWidth"] != "0px") or (t["boxShadow"] and t["boxShadow"] != "none"))
                for t in tab_results
            )
            record_check("keyboard_focus_visible_rings", len(tab_results) == 4 and all_visible_focus, tab_results)

        # 7. Zero errors & zero external leaks
        record_check("zero_pageerrors_and_external_leaks", len(page_errors) == 0 and len(state["unexpected_external"]) == 0, {
            "page_errors": page_errors,
            "unexpected_external": state["unexpected_external"],
        })

    finally:
        browser.close()

    return checks, metrics_by_state


def main() -> int:
    parser = argparse.ArgumentParser(description="SW-24 SethiStock overview verification and before/after capture")
    parser.add_argument("--mode", choices=["capture-before", "verify"], default="verify")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    args = parser.parse_args()

    sw02 = load_json(SW02_FIXTURES_PATH)
    sw13 = load_json(SW13_FIXTURES_PATH)
    server, base_url = start_local_server()

    all_checks: list[dict[str, Any]] = []
    all_metrics: dict[str, Any] = {
        "asset_label": "TEST-ONLY SUBSTITUTE TAILWIND CSS + SVG PLOTLY STUB (NOT REAL TAILWIND PLAY CDN OR PLOTLY 2.27.0)",
        "mode": args.mode,
        "viewports": {},
    }
    try:
        with sync_playwright() as p:
            for vp_name, w, h in VIEWPORTS:
                checks, metrics = run_viewport(
                    p, base_url, sw02, sw13, vp_name, w, h, "substitute", args.mode, args.screenshot_dir
                )
                all_checks.extend(checks)
                all_metrics["viewports"][f"{vp_name}:substitute"] = metrics

            # Also verify degraded raw repository CSS (no Tailwind) at 320px and 1440px
            for vp_name, w, h in [("narrow_320", 320, 740), ("desktop_1440", 1440, 900)]:
                checks, metrics = run_viewport(
                    p, base_url, sw02, sw13, vp_name, w, h, "missing", args.mode, args.screenshot_dir
                )
                all_checks.extend(checks)
                all_metrics["viewports"][f"{vp_name}:missing"] = metrics
    finally:
        server.shutdown()

    passed = sum(1 for c in all_checks if c["passed"])
    failed = [c for c in all_checks if not c["passed"]]
    summary = {
        "asset_label": all_metrics["asset_label"],
        "mode": args.mode,
        "total_checks": len(all_checks),
        "passed": passed,
        "failed_count": len(failed),
        "failed": failed,
        "checks": all_checks,
        "metrics": all_metrics["viewports"],
    }

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"SW-24 ({args.mode}): {passed}/{len(all_checks)} checks passed.")
    if failed:
        for item in failed:
            print(f"  FAIL: {item['check']} -> {json.dumps(item['detail'])}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
