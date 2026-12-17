#!/usr/bin/env python3
"""
SW-02 Playwright regression suite: Quote Loading Timeout, 503 Recovery & State Integrity.

Tests synthetic local fixtures across mobile (390x844) and desktop (1440x900) viewports:
1. Missing CDN scripts/CSS (cdn.plot.ly + cdn.tailwindcss.com aborted): 503 -> Retry -> 200.
2. Bounded cold wake (~8s) and warm analysis (~12s) timeouts -> Retry -> 200.
3. Cached vs live status integrity (Supabase snapshot with/without timestamp, _meta cache,
   quote cache, and live response).
4. Switching tickers and stale/late response suppression (Enter mid-flight, autocomplete,
   switching from loaded ticker to failing ticker).
5. Preserved autocomplete and #price-chart keyboard/button navigation (both missing-Plotly
   fallback mode and test-only Plotly SVG stub mode).
"""

import argparse
import asyncio
import json
import re
import sys
import threading
import time
import urllib.parse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO_ROOT / "tests" / "fixtures" / "sw02-recovery-fixtures.json"

ALLOWED_MOCK_HOSTS = {
    "127.0.0.1",
    "localhost",
    "sethistock-api.onrender.com",
    "sethimacro.onrender.com",
    "gqqftksplktxfrilltsx.supabase.co",
    "api.web3forms.com",
    "cdn.plot.ly",
    "cdn.tailwindcss.com",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "cdnjs.cloudflare.com",
    "cdn.jsdelivr.net",
    "unpkg.com",
}

VIEWPORTS = [
    ("mobile_390", {"width": 390, "height": 844}),
    ("desktop_1440", {"width": 1440, "height": 900}),
]

# Test-only JS stub for cdn.tailwindcss.com injecting minimal utility styles into <head>.
STUB_TAILWIND_JS = """
window.tailwind = { config: {} };
(function() {
  var st = document.createElement('style');
  st.id = 'sw02-test-tailwind-stub';
  st.textContent = `
    *, *::before, *::after { box-sizing: border-box; }
    body { margin: 0; }
    img, svg { max-width: 100%; }
    [class~="w-3.5"] { width: 0.875rem; }
    [class~="h-3.5"] { height: 0.875rem; }
    .w-4 { width: 1rem; }
    .h-4 { height: 1rem; }
    .w-5 { width: 1.25rem; }
    .h-5 { height: 1.25rem; }
    .w-6 { width: 1.5rem; }
    .h-6 { height: 1.5rem; }
    .h-8 { height: 2rem; width: auto; }
    .hidden { display: none !important; }
    .relative { position: relative; }
    .absolute { position: absolute; }
    .top-full { top: 100%; }
    .left-0 { left: 0; }
    .flex { display: flex; }
    .flex-col { flex-direction: column; }
    .flex-wrap { flex-wrap: wrap; }
    .shrink-0 { flex-shrink: 0; }
    .grid { display: grid; grid-template-columns: minmax(0, 1fr); }
    .grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
    .flex > *, .grid > * { min-width: 0; max-width: 100%; }
    .block { display: block; }
    .inline-flex { display: inline-flex; }
    .items-center { align-items: center; }
    .justify-between { justify-content: space-between; }
    .gap-2 { gap: 0.5rem; }
    .gap-3 { gap: 0.75rem; }
    .gap-4 { gap: 1rem; }
    .w-full { width: 100%; }
    .max-w-full { max-width: 100%; }
    .max-w-7xl { max-width: 80rem; margin-left: auto; margin-right: auto; }
    .mx-auto { margin-left: auto; margin-right: auto; }
    .px-4 { padding-left: 1rem; padding-right: 1rem; }
    .p-4 { padding: 1rem; }
    .p-6 { padding: 1.5rem; }
    .overflow-hidden { overflow: hidden; }
    .overflow-x-auto { overflow-x: auto; }
    .overflow-x-hidden { overflow-x: hidden; }
    .min-w-0 { min-width: 0; }
    @media (min-width: 640px) {
      .sm\\\\:flex-row { flex-direction: row; }
      .sm\\\\:flex-wrap { flex-wrap: wrap; }
    }
    @media (min-width: 768px) {
      .md\\\\:flex { display: flex; }
      .md\\\\:flex-row { flex-direction: row; }
      .md\\\\:items-end { align-items: flex-end; }
      .md\\\\:justify-start { justify-content: flex-start; }
      .md\\\\:justify-end { justify-content: flex-end; }
      .md\\\\:text-right { text-align: right; }
      .md\\\\:w-auto { width: auto; }
      .md\\\\:grid { display: grid; }
      .md\\\\:hidden { display: none; }
    }
    .space-x-3 > * + * { margin-left: 0.75rem; }
    .space-x-6 > * + * { margin-left: 1.5rem; }
  `;
  (document.head || document.documentElement).appendChild(st);
})();
"""

# Test-only JS stub for Plotly SVG rendering in offline sandbox environments.
STUB_PLOTLY_JS = """
window.Plotly = {
  _lastRenderById: {},
  _buildSvg: function(el, traces, layout) {
    var rect = el.getBoundingClientRect ? el.getBoundingClientRect() : { width: 320, height: 300 };
    var w = Math.max(240, Math.round(rect.width || 320));
    var h = Math.max(200, Math.round((layout && layout.height) || rect.height || 300));
    var traceCount = Array.isArray(traces) ? traces.length : 0;
    var firstTrace = (traces && traces[0]) || {};
    var traceType = firstTrace.type || 'scatter';
    var points = Array.isArray(firstTrace.y) ? firstTrace.y : (Array.isArray(firstTrace.close) ? firstTrace.close : []);
    el.dataset.plotlyType = traceType;
    el.dataset.plotlyTraceCount = String(traceCount);
    el.dataset.plotlyLastPoints = JSON.stringify(points);
    el.innerHTML =
      '<div class="js-plotly-plot"><div class="plot-container plotly"><div class="svg-container" style="position:relative;width:' +
      w + 'px;height:' + h + 'px;">' +
      '<svg class="main-svg" width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '">' +
      '<g class="cartesianlayer"><g class="plot"><g class="trace scatter">' +
      '<path class="js-line" d="M 10 ' + Math.round(h * 0.7) + ' L ' + Math.round(w * 0.5) + ' ' + Math.round(h * 0.4) + ' L ' + (w - 10) + ' ' + Math.round(h * 0.25) + '" stroke="#0f172a" stroke-width="2" fill="none"></path>' +
      '</g></g></g></svg></div></div></div>';
  },
  react: function(target, traces, layout, config) {
    var el = typeof target === 'string' ? document.getElementById(target) : target;
    if (!el || el.is_null_shield) return Promise.resolve();
    this._lastRenderById[el.id || 'anon'] = { traces: traces, layout: layout };
    this._buildSvg(el, traces, layout);
    return Promise.resolve(el);
  },
  newPlot: function(target, traces, layout, config) {
    return this.react(target, traces, layout, config);
  },
  relayout: function() { return Promise.resolve(); },
  purge: function(target) {
    var el = typeof target === 'string' ? document.getElementById(target) : target;
    if (el && !el.is_null_shield) el.innerHTML = '';
  },
  Plots: {
    resize: function() {}
  }
};
"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_local_server():
    handler = partial(QuietHandler, directory=str(REPO_ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def load_fixtures():
    with open(FIXTURE_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


async def install_routes(context, fixtures, *, cdn_mode="missing", scenario_config=None):
    cfg = scenario_config or {}
    call_log = []
    leaked_hosts = []
    counters = {}

    def next_count(key):
        counters[key] = counters.get(key, 0) + 1
        return counters[key]

    async def fulfill_json(route, status, payload):
        await route.fulfill(
            status=status,
            content_type="application/json",
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "*",
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            },
            body=json.dumps(payload),
        )

    async def handle_route(route):
        req = route.request
        url = req.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""
        path = parsed.path or ""
        query = urllib.parse.parse_qs(parsed.query)

        if req.method == "OPTIONS":
            await route.fulfill(
                status=204,
                headers={
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Headers": "*",
                    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                },
            )
            return

        if host in ("127.0.0.1", "localhost"):
            await route.continue_()
            return

        if host not in ALLOWED_MOCK_HOSTS:
            leaked_hosts.append(url)
            await route.abort("failed")
            return

        if host == "cdn.plot.ly":
            call_log.append(("cdn.plot.ly", path, cdn_mode))
            if cdn_mode == "missing":
                await route.abort("namenotresolved")
            else:
                await route.fulfill(
                    status=200,
                    content_type="application/javascript",
                    body=STUB_PLOTLY_JS,
                )
            return

        if host == "cdn.tailwindcss.com":
            call_log.append(("cdn.tailwindcss.com", path, cdn_mode))
            if cdn_mode == "missing":
                await route.abort("namenotresolved")
            else:
                await route.fulfill(
                    status=200,
                    content_type="application/javascript",
                    body=STUB_TAILWIND_JS,
                )
            return

        if host in ("fonts.googleapis.com", "fonts.gstatic.com", "cdnjs.cloudflare.com", "cdn.jsdelivr.net", "unpkg.com"):
            if "css" in path or host == "fonts.googleapis.com":
                await route.fulfill(status=200, content_type="text/css", body="")
            else:
                await route.abort("failed")
            return

        if host == "api.web3forms.com":
            await fulfill_json(route, 200, {"success": True})
            return

        if host == "sethimacro.onrender.com":
            call_log.append(("sethimacro", path, ""))
            if path == "/api/pillar-rates":
                delay_ms = cfg.get("pillar_delay_ms", 0)
                if delay_ms > 0:
                    await asyncio.sleep(delay_ms / 1000.0)
                await fulfill_json(route, 200, fixtures["pillar_rates"])
            else:
                await fulfill_json(route, 200, {})
            return

        if host == "gqqftksplktxfrilltsx.supabase.co":
            call_log.append(("supabase", f"{path}?{parsed.query}", ""))
            supabase_handler = cfg.get("supabase_handler")
            if supabase_handler:
                status, body = supabase_handler(path, query, req.headers)
                await fulfill_json(route, status, body)
                return
            accept = (req.headers.get("accept") or "").lower()
            if "vnd.pgrst.object+json" in accept:
                await fulfill_json(route, 406, {"code": "PGRST116", "message": "0 rows"})
            else:
                await fulfill_json(route, 200, [])
            return

        if host == "sethistock-api.onrender.com":
            call_log.append(("api", path, parsed.query))

            if path in ("/api/runtime/status", "/runtime-status"):
                n = next_count("runtime-status")
                override = cfg.get("runtime_status_fn")
                if override:
                    status, delay_ms, payload = override(n)
                    if delay_ms > 0:
                        await asyncio.sleep(delay_ms / 1000.0)
                    await fulfill_json(route, status, payload)
                else:
                    await fulfill_json(route, 200, fixtures["runtime_status"])
                return

            if path.startswith("/api/telemetry"):
                await fulfill_json(route, 200, {"ok": True})
                return

            if path == "/autocomplete":
                q = (query.get("q") or [""])[0].upper()
                ac_fn = cfg.get("autocomplete_fn")
                if ac_fn:
                    status, delay_ms, payload = ac_fn(q, next_count(f"ac:{q}"))
                    if delay_ms > 0:
                        await asyncio.sleep(delay_ms / 1000.0)
                    await fulfill_json(route, status, payload)
                else:
                    payload = fixtures["autocomplete"].get(q, {"results": []})
                    await fulfill_json(route, 200, payload)
                return

            m_quote = re.match(r"^/api/quote/([A-Za-z0-9.\-]+)$", path)
            if m_quote:
                sym = m_quote.group(1).upper()
                n = next_count(f"quote:{sym}")
                quote_fn = cfg.get("quote_fn")
                if quote_fn:
                    status, delay_ms, payload = quote_fn(sym, n)
                    if delay_ms > 0:
                        await asyncio.sleep(delay_ms / 1000.0)
                    await fulfill_json(route, status, payload)
                else:
                    payload = fixtures["quotes"].get(sym)
                    if payload:
                        await fulfill_json(route, 200, payload)
                    else:
                        await fulfill_json(route, 404, {"error": f"Unknown synthetic ticker {sym}"})
                return

            m_stock = re.match(r"^/api/stock/([A-Za-z0-9.\-]+)$", path)
            if m_stock:
                sym = m_stock.group(1).upper()
                n = next_count(f"stock:{sym}")
                stock_fn = cfg.get("stock_fn")
                if stock_fn:
                    status, delay_ms, payload = stock_fn(sym, n)
                    if delay_ms > 0:
                        await asyncio.sleep(delay_ms / 1000.0)
                    await fulfill_json(route, status, payload)
                else:
                    payload = fixtures["stocks"].get(sym)
                    if payload:
                        await fulfill_json(route, 200, payload)
                    else:
                        await fulfill_json(route, 503, {"error": f"No fixture for {sym}"})
                return

            m_chart = re.match(r"^/api/chart/([A-Za-z0-9.\-]+)$", path)
            if m_chart:
                sym = m_chart.group(1).upper()
                period = (query.get("period") or ["1y"])[0]
                interval = (query.get("interval") or ["1d"])[0]
                n = next_count(f"chart:{sym}:{period}:{interval}")
                chart_fn = cfg.get("chart_fn")
                if chart_fn:
                    status, delay_ms, payload = chart_fn(sym, period, interval, n)
                    if delay_ms > 0:
                        await asyncio.sleep(delay_ms / 1000.0)
                    await fulfill_json(route, status, payload)
                else:
                    payload = fixtures["charts"].get(f"{sym}|{period}|{interval}") or fixtures["charts"].get(f"{sym}|1y|1d")
                    if payload:
                        await fulfill_json(route, 200, payload)
                    else:
                        await fulfill_json(route, 503, {"error": f"No chart fixture for {sym}"})
                return

            m_peers = re.match(r"^/api/peers(?:/([A-Za-z0-9.\-]+))?$", path)
            if m_peers:
                if m_peers.group(1):
                    sym = m_peers.group(1).upper()
                else:
                    tickers_q = [t.strip().upper() for t in (query.get("tickers") or [""])[0].split(",") if t.strip()]
                    if "MSFT" in tickers_q:
                        sym = "AAPL"
                    elif "AAPL" in tickers_q:
                        sym = "MSFT"
                    else:
                        sym = tickers_q[0] if tickers_q else "MSFT"
                n = next_count(f"peers:{sym}")
                peers_fn = cfg.get("peers_fn")
                if peers_fn:
                    status, delay_ms, payload = peers_fn(sym, n)
                    if delay_ms > 0:
                        await asyncio.sleep(delay_ms / 1000.0)
                    await fulfill_json(route, status, payload)
                else:
                    payload = fixtures["peers"].get(sym, {"results": []})
                    await fulfill_json(route, 200, payload)
                return

            if path.startswith("/api/sec/") or path.startswith("/api/sec-fundamentals"):
                await fulfill_json(route, 200, fixtures["sec_fundamentals"])
                return

            if "/earnings-reaction" in path:
                await fulfill_json(route, 200, fixtures["research"]["earnings_reaction"])
                return

            if "/valuation-bands" in path:
                await fulfill_json(route, 200, fixtures["research"]["valuation_bands"])
                return

            await fulfill_json(route, 404, {"error": f"Unmocked API route {path}"})
            return

        leaked_hosts.append(url)
        await route.abort("failed")

    await context.route("**/*", handle_route)
    return call_log, leaked_hosts, counters


def attach_error_listeners(page):
    page_errors = []
    console_errors = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error" and "ERR_NAME_NOT_RESOLVED" not in msg.text and "Failed to load resource" not in msg.text
        else None,
    )
    return page_errors, console_errors


async def assert_fits_viewport(page, selector, viewport_width, label, *, check_doc_overflow=True):
    metrics = await page.evaluate(
        """(sel) => {
            const el = document.querySelector(sel);
            if (!el) return { exists: false };
            const r = el.getBoundingClientRect();
            const doc = document.documentElement;
            return {
                exists: true,
                visible: r.width > 0 && r.height > 0 && window.getComputedStyle(el).display !== 'none',
                left: r.left,
                right: r.right,
                width: r.width,
                docScrollWidth: doc.scrollWidth,
                docClientWidth: doc.clientWidth
            };
        }""",
        selector,
    )
    assert metrics["exists"], f"{label}: element {selector} missing"
    assert metrics["visible"], f"{label}: element {selector} not visible: {metrics}"
    assert metrics["left"] >= -1, f"{label}: {selector} overflows left edge: {metrics}"
    assert metrics["right"] <= viewport_width + 2, f"{label}: {selector} overflows right edge ({viewport_width}px): {metrics}"
    if check_doc_overflow:
        assert metrics["docScrollWidth"] <= metrics["docClientWidth"] + 2, (
            f"{label}: horizontal page overflow detected: {metrics['docScrollWidth']} > {metrics['docClientWidth']}"
        )


SCREENSHOT_DIR = None


async def maybe_capture_screenshot(page, name):
    if SCREENSHOT_DIR is None:
        return
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    await page.screenshot(path=str(SCREENSHOT_DIR / f"{name}.png"), full_page=False)


async def assert_status_beside_price(page, viewport_width, label):
    await assert_fits_viewport(page, "#market-data-status", viewport_width, f"{label} status", check_doc_overflow=False)
    await assert_fits_viewport(page, "#display-price", viewport_width, f"{label} price", check_doc_overflow=False)
    boxes = await page.evaluate(
        """() => {
            const s = document.getElementById('market-data-status').getBoundingClientRect();
            const p = document.getElementById('display-price').getBoundingClientRect();
            const overlap = !(s.right <= p.left + 1 || p.right <= s.left + 1 || s.bottom <= p.top + 1 || p.bottom <= s.top + 1);
            return {
                status: { left: s.left, top: s.top, right: s.right, bottom: s.bottom, width: s.width, height: s.height },
                price: { left: p.left, top: p.top, right: p.right, bottom: p.bottom, width: p.width, height: p.height },
                overlap
            };
        }"""
    )
    assert not boxes["overlap"], f"{label}: #market-data-status overlaps #display-price: {boxes}"


async def open_clean_page(browser, base_url, fixtures, viewport, cdn_mode="missing", scenario_config=None):
    context = await browser.new_context(viewport=viewport)
    call_log, leaked_hosts, counters = await install_routes(
        context, fixtures, cdn_mode=cdn_mode, scenario_config=scenario_config
    )
    page = await context.new_page()
    page_errors, console_errors = attach_error_listeners(page)
    await page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
    await page.wait_for_selector("#ticker-input", state="visible")
    return context, page, call_log, leaked_hosts, counters, page_errors, console_errors


async def submit_ticker(page, ticker):
    await page.fill("#ticker-input", ticker)
    await page.click("#search-btn")


async def dump_diagnostics(page, call_log, page_errors, console_errors):
    state = await page.evaluate("""() => {
        const g = (id) => document.getElementById(id);
        return {
            dashboardHidden: g('dashboard')?.classList.contains('hidden'),
            loadingHidden: g('loading-bubble')?.classList.contains('hidden'),
            errorHidden: g('error-banner')?.classList.contains('hidden'),
            errorText: g('error-message')?.textContent,
            ticker: g('display-ticker')?.textContent,
            price: g('display-price')?.textContent,
            statusMode: g('market-data-status')?.getAttribute('data-status-mode'),
            statusText: g('market-data-status')?.textContent,
        };
    }""")
    return f"state={state} page_errors={page_errors} console_errors={console_errors} calls={call_log[-10:]}"


async def test_missing_cdn_503_then_retry_success(browser, base_url, fixtures, vp_name, viewport):
    def quote_fn(sym, n):
        if sym == "MSFT" and n == 1:
            return 503, 50, {"error": "Synthetic 503 quote outage"}
        if sym in fixtures["quotes"]:
            return 200, 10, fixtures["quotes"][sym]
        return 503, 10, {"error": "Unknown"}

    def stock_fn(sym, n):
        if sym == "MSFT" and n == 1:
            return 503, 50, {"error": "Synthetic 503 stock outage"}
        if sym in fixtures["stocks"]:
            return 200, 20, fixtures["stocks"][sym]
        return 503, 10, {"error": "Unknown"}

    context, page, call_log, leaked, counters, page_errors, console_errors = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="missing",
        scenario_config={"quote_fn": quote_fn, "stock_fn": stock_fn},
    )
    try:
        assert not await page.is_visible("#dashboard"), f"{vp_name}: #dashboard must stay hidden on initial load without Tailwind CDN"

        await submit_ticker(page, "MSFT")
        await page.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)

        assert not await page.is_visible("#dashboard"), f"{vp_name}: #dashboard became visible on 503 failure"
        assert not await page.is_visible("#loading-bubble"), f"{vp_name}: #loading-bubble stayed visible after 503"
        assert await page.get_attribute("#error-banner", "role") == "alert"
        assert await page.get_attribute("#error-banner", "aria-live") == "assertive"
        assert await page.get_attribute("#retry-analysis-btn", "data-retry-ticker") == "MSFT"
        assert (await page.inner_text("#display-ticker")).strip() != "AAPL"
        assert (await page.inner_text("#display-price")).strip() != "$0.00"
        assert "Live" not in await page.inner_text("#market-data-label")

        await assert_fits_viewport(page, "#error-banner", viewport["width"], f"{vp_name} error-banner")
        await assert_fits_viewport(page, "#retry-analysis-btn", viewport["width"], f"{vp_name} retry-btn")

        await page.fill("#ticker-input", "EDITTEST")
        await page.click("#retry-analysis-btn")

        await page.wait_for_selector("#dashboard:not(.hidden)", timeout=8000)
        await page.wait_for_function(
            "() => document.getElementById('display-ticker').textContent.trim() === 'MSFT' && "
            "document.getElementById('display-price').textContent.trim() === '$428.50'",
            timeout=8000,
        )
        assert (await page.input_value("#ticker-input")).strip().upper() == "MSFT"
        assert await page.get_attribute("#market-data-status", "data-status-mode") in ("live", "price-live", "price-live-partial")
        await page.wait_for_selector("#price-chart [data-chart-fallback='1']", timeout=5000)

        await page.click("#timeframe-controls button[data-period='5y']")
        await page.wait_for_selector("#timeframe-controls button[data-period='5y'].active", timeout=5000)
        assert len(page_errors) == 0, f"{vp_name} unexpected pageerrors with missing Plotly: {page_errors}"
        assert len(leaked) == 0, f"{vp_name} leaked hosts: {leaked}"
    except Exception as exc:
        diag = await dump_diagnostics(page, call_log, page_errors, console_errors)
        raise AssertionError(f"{exc} | {diag}") from exc
    finally:
        await context.close()


async def test_bounded_wake_and_analysis_timeouts(browser, base_url, fixtures, vp_name, viewport):
    wake_state = {"calls": 0}

    def wake_fn(n):
        wake_state["calls"] = n
        if n == 1:
            return 200, 9500, fixtures["runtime_status"]
        return 200, 10, fixtures["runtime_status"]

    def quote_fn_cold(sym, n):
        if wake_state["calls"] < 2:
            return 200, 9500, fixtures["quotes"][sym]
        return 200, 10, fixtures["quotes"][sym]

    def stock_fn_cold(sym, n):
        if wake_state["calls"] < 2:
            return 200, 9500, fixtures["stocks"][sym]
        return 200, 20, fixtures["stocks"][sym]

    context, page, call_log, leaked, _, page_errors, console_errors = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="missing",
        scenario_config={
            "runtime_status_fn": wake_fn,
            "quote_fn": quote_fn_cold,
            "stock_fn": stock_fn_cold,
        },
    )
    try:
        t0 = time.monotonic()
        await submit_ticker(page, "MSFT")
        await page.wait_for_selector("#loading-bubble:not(.hidden)", timeout=3000)
        assert await page.get_attribute("#loading-bubble", "role") == "status"

        await page.wait_for_selector("#error-banner:not(.hidden)", timeout=14000)
        elapsed_wake = time.monotonic() - t0
        assert 6.5 <= elapsed_wake <= 13.5, f"{vp_name} cold wake timeout out of bounds: {elapsed_wake:.2f}s"
        assert not await page.is_visible("#dashboard")
        assert await page.get_attribute("#retry-analysis-btn", "data-retry-ticker") == "MSFT"

        await page.click("#retry-analysis-btn")
        await page.wait_for_function(
            "() => !document.getElementById('dashboard').classList.contains('hidden') && "
            "document.getElementById('display-price').textContent.trim() === '$428.50'",
            timeout=8000,
        )
        assert len(page_errors) == 0, f"{vp_name} cold wake pageerrors: {page_errors}"
        assert len(leaked) == 0, f"{vp_name} leaked hosts: {leaked}"
    except Exception as exc:
        diag = await dump_diagnostics(page, call_log, page_errors, console_errors)
        raise AssertionError(f"{exc} | {diag}") from exc
    finally:
        await context.close()

    def quote_fn_warm(sym, n):
        if sym == "AAPL" and n == 1:
            return 200, 13500, fixtures["quotes"][sym]
        return 200, 10, fixtures["quotes"][sym]

    def stock_fn_warm(sym, n):
        if sym == "AAPL" and n == 1:
            return 200, 13500, fixtures["stocks"][sym]
        return 200, 20, fixtures["stocks"][sym]

    context2, page2, call_log2, leaked2, _, page_errors2, console_errors2 = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="missing",
        scenario_config={"quote_fn": quote_fn_warm, "stock_fn": stock_fn_warm},
    )
    try:
        t0 = time.monotonic()
        await submit_ticker(page2, "AAPL")
        await page2.wait_for_selector("#loading-bubble:not(.hidden)", timeout=3000)
        await page2.wait_for_selector("#error-banner:not(.hidden)", timeout=16500)
        elapsed_analysis = time.monotonic() - t0
        assert 10.5 <= elapsed_analysis <= 16.0, f"{vp_name} analysis timeout out of bounds: {elapsed_analysis:.2f}s"
        assert not await page2.is_visible("#dashboard")
        assert await page2.get_attribute("#retry-analysis-btn", "data-retry-ticker") == "AAPL"

        await page2.click("#retry-analysis-btn")
        await page2.wait_for_function(
            "() => !document.getElementById('dashboard').classList.contains('hidden') && "
            "document.getElementById('display-ticker').textContent.trim() === 'AAPL' && "
            "document.getElementById('display-price').textContent.trim() === '$231.40'",
            timeout=8000,
        )
        assert len(page_errors2) == 0, f"{vp_name} warm timeout pageerrors: {page_errors2}"
        assert len(leaked2) == 0, f"{vp_name} leaked hosts: {leaked2}"
    except Exception as exc:
        diag = await dump_diagnostics(page2, call_log2, page_errors2, console_errors2)
        raise AssertionError(f"{exc} | {diag}") from exc
    finally:
        await context2.close()


async def test_cached_vs_live_status_integrity(browser, base_url, fixtures, vp_name, viewport):
    snap_with_ts = {
        "ticker": "MSFT",
        "analysis_payload": fixtures["stocks"]["MSFT_CACHED"],
        "quote_payload": fixtures["quotes"]["MSFT_CACHED"],
        "chart_payload": fixtures["charts"]["MSFT|1y|1d"],
        "analysis_updated_at": "2026-12-15T14:15:00Z",
        "quote_updated_at": "2026-12-15T14:15:00Z",
        "chart_updated_at": "2026-12-15T14:15:00Z",
        "updated_at": "2026-12-15T14:15:00Z",
    }

    ctx1, p1, call_log1, leaked1, _, errs1, cerrs1 = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="stubbed",
        scenario_config={
            "supabase_handler": lambda path, q, h: (200, [snap_with_ts]),
            "quote_fn": lambda s, n: (503, 10, {"error": "503"}),
            "stock_fn": lambda s, n: (503, 10, {"error": "503"}),
        },
    )
    try:
        await submit_ticker(p1, "MSFT")
        await p1.wait_for_selector("#dashboard:not(.hidden)", timeout=8000)
        await p1.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
        assert await p1.get_attribute("#market-data-status", "data-status-mode") == "cached-fallback"
        assert await p1.get_attribute("#market-data-status", "data-timestamp") == "2026-12-15T14:15:00Z"
        chip_text = (await p1.text_content("#market-data-status") or "").strip()
        chip_rendered = (await p1.inner_text("#market-data-status")).strip()
        label_text = (await p1.text_content("#market-data-label") or "").strip()
        assert chip_text.startswith("Cached ·"), f"{vp_name} expected 'Cached · <ts>', got {chip_text!r}"
        assert "live" not in chip_rendered.lower()
        assert label_text == "Market Data", f"{vp_name} expected 'Market Data', got {label_text!r}"
        assert (await p1.inner_text("#display-price")).strip() == "$421.10"
        assert await p1.get_attribute("#retry-analysis-btn", "data-retry-ticker") == "MSFT"
        await assert_fits_viewport(p1, "#market-data-status", viewport["width"], f"{vp_name} cached-fallback chip", check_doc_overflow=False)
        await assert_fits_viewport(p1, "#error-banner", viewport["width"], f"{vp_name} cached-fallback banner", check_doc_overflow=False)
        assert len(errs1) == 0 and len(leaked1) == 0
    except Exception as exc:
        diag = await dump_diagnostics(p1, call_log1, errs1, cerrs1)
        raise AssertionError(f"case1: {exc} | {diag}") from exc
    finally:
        await ctx1.close()

    no_ts_analysis = json.loads(json.dumps(fixtures["stocks"]["MSFT_CACHED"]))
    no_ts_analysis["_meta"] = {"served_from_cache": True}
    no_ts_quote = json.loads(json.dumps(fixtures["quotes"]["MSFT_CACHED"]))
    no_ts_quote.pop("updated_at", None)
    snap_no_ts = {
        "ticker": "MSFT",
        "analysis_payload": no_ts_analysis,
        "quote_payload": no_ts_quote,
        "chart_payload": fixtures["charts"]["MSFT|1y|1d"],
    }
    ctx2, p2, call_log2, leaked2, _, errs2, cerrs2 = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="stubbed",
        scenario_config={
            "supabase_handler": lambda path, q, h: (200, [snap_no_ts]),
            "quote_fn": lambda s, n: (503, 10, {"error": "503"}),
            "stock_fn": lambda s, n: (503, 10, {"error": "503"}),
        },
    )
    try:
        await submit_ticker(p2, "MSFT")
        await p2.wait_for_selector("#dashboard:not(.hidden)", timeout=8000)
        await p2.wait_for_function(
            "() => document.getElementById('market-data-status').getAttribute('data-status-mode') === 'cached-fallback'",
            timeout=5000,
        )
        chip_text = (await p2.text_content("#market-data-status") or "").strip()
        assert chip_text == "Cached · quote time unknown", f"{vp_name} expected 'Cached · quote time unknown', got {chip_text!r}"
        assert (await p2.text_content("#market-data-label") or "").strip() == "Market Data"
        ts_attr = await p2.get_attribute("#market-data-status", "data-timestamp")
        assert ts_attr in (None, ""), f"{vp_name} expected empty/null data-timestamp, got {ts_attr!r}"
        await assert_status_beside_price(p2, viewport["width"], f"{vp_name} case2-unknown-ts")
        assert len(errs2) == 0 and len(leaked2) == 0
    except Exception as exc:
        diag = await dump_diagnostics(p2, call_log2, errs2, cerrs2)
        raise AssertionError(f"case2: {exc} | {diag}") from exc
    finally:
        await ctx2.close()

    ctx3, p3, call_log3, leaked3, _, errs3, cerrs3 = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="stubbed",
        scenario_config={
            "quote_fn": lambda s, n: (200, 10, fixtures["quotes"]["MSFT_CACHED"] if s == "MSFT" else fixtures["quotes"][s]),
            "stock_fn": lambda s, n: (200, 15, fixtures["stocks"]["MSFT_CACHED"] if s == "MSFT" else fixtures["stocks"][s]),
        },
    )
    try:
        await submit_ticker(p3, "MSFT")
        await p3.wait_for_function(
            "() => !document.getElementById('dashboard').classList.contains('hidden') && "
            "document.getElementById('display-ticker').textContent.trim() === 'MSFT' && "
            "document.getElementById('display-price').textContent.trim() === '$421.10' && "
            "document.getElementById('market-data-status').getAttribute('data-status-mode') === 'cached-complete'",
            timeout=8000,
        )
        mode3 = await p3.get_attribute("#market-data-status", "data-status-mode")
        assert mode3 == "cached-complete", f"{vp_name} expected cached-complete, got {mode3!r}"
        ts3 = await p3.get_attribute("#market-data-status", "data-timestamp")
        assert ts3 == "2026-12-15T14:15:00Z", f"{vp_name} expected 2026-12-15T14:15:00Z, got {ts3!r}"
        chip_text = (await p3.text_content("#market-data-status") or "").strip()
        assert chip_text.startswith("Cached ·"), f"{vp_name} expected 'Cached · <ts>' on meta cache, got {chip_text!r}"
        assert "live" not in chip_text.lower(), f"{vp_name} unexpected Live in cached chip: {chip_text!r}"
        label3 = (await p3.text_content("#market-data-label") or "").strip()
        assert label3 == "Market Data", f"{vp_name} expected 'Market Data', got {label3!r}"

        await submit_ticker(p3, "AAPL")
        await p3.wait_for_function(
            "() => !document.getElementById('dashboard').classList.contains('hidden') && "
            "document.getElementById('display-ticker').textContent.trim() === 'AAPL' && "
            "document.getElementById('display-price').textContent.trim() === '$231.40' && "
            "document.getElementById('market-data-status').getAttribute('data-status-mode') === 'live'",
            timeout=8000,
        )
        assert (await p3.text_content("#market-data-label") or "").strip() == "Live Market Data"
        assert len(errs3) == 0 and len(leaked3) == 0
    except Exception as exc:
        diag = await dump_diagnostics(p3, call_log3, errs3, cerrs3)
        raise AssertionError(f"case3: {exc} | {diag}") from exc
    finally:
        await ctx3.close()

    ctx4, p4, call_log4, leaked4, _, errs4, cerrs4 = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="stubbed",
        scenario_config={
            "quote_fn": lambda s, n: (200, 10, fixtures["quotes"]["MSFT_CACHED"]),
            "stock_fn": lambda s, n: (503, 10, {"error": "Stock backend unavailable"}),
        },
    )
    try:
        await submit_ticker(p4, "MSFT")
        await p4.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
        status_mode = (await p4.get_attribute("#market-data-status", "data-status-mode")) or ""
        label_text = (await p4.text_content("#market-data-label") or "").strip()
        chip_text = (await p4.text_content("#market-data-status") or "").strip()
        assert "live" not in label_text.lower(), f"{vp_name} cached quote + 503 labelled Live: {label_text!r}"
        assert "live" not in chip_text.lower(), f"{vp_name} cached quote + 503 chip said Live: {chip_text!r}"
        assert "live" not in status_mode, f"{vp_name} cached quote status_mode was {status_mode!r}"
        assert len(errs4) == 0 and len(leaked4) == 0
    except Exception as exc:
        diag = await dump_diagnostics(p4, call_log4, errs4, cerrs4)
        raise AssertionError(f"case4: {exc} | {diag}") from exc
    finally:
        await ctx4.close()


async def test_switching_tickers_and_late_responses(browser, base_url, fixtures, vp_name, viewport):
    def quote_fn(sym, n):
        if sym == "MSFT":
            return 200, 1400, fixtures["quotes"]["MSFT"]
        if sym in fixtures["quotes"]:
            return 200, 20, fixtures["quotes"][sym]
        return 503, 20, {"error": "503"}

    def stock_fn(sym, n):
        if sym == "MSFT":
            return 200, 1800, fixtures["stocks"]["MSFT"]
        if sym in fixtures["stocks"]:
            return 200, 30, fixtures["stocks"][sym]
        return 503, 20, {"error": "503"}

    def chart_fn(sym, period, interval, n):
        payload = fixtures["charts"].get(f"{sym}|{period}|{interval}") or fixtures["charts"].get(f"{sym}|1y|1d")
        if sym == "MSFT":
            return 200, 2100, payload
        return 200, 30, payload

    def peers_fn(sym, n):
        payload = fixtures["peers"].get(sym, {"results": []})
        if sym == "MSFT":
            return 200, 2000, payload
        return 200, 30, payload

    ctx, page, call_log, leaked, _, page_errors, console_errors = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="stubbed",
        scenario_config={
            "quote_fn": quote_fn,
            "stock_fn": stock_fn,
            "chart_fn": chart_fn,
            "peers_fn": peers_fn,
        },
    )
    try:
        await submit_ticker(page, "MSFT")
        await page.wait_for_selector("#loading-bubble:not(.hidden)", timeout=3000)

        await page.fill("#ticker-input", "AAPL")
        await page.press("#ticker-input", "Enter")

        await page.wait_for_function(
            "() => !document.getElementById('dashboard').classList.contains('hidden') && "
            "document.getElementById('display-ticker').textContent.trim() === 'AAPL' && "
            "document.getElementById('display-price').textContent.trim() === '$231.40'",
            timeout=8000,
        )

        await page.wait_for_timeout(2400)
        assert (await page.inner_text("#display-ticker")).strip() == "AAPL"
        assert (await page.inner_text("#display-price")).strip() == "$231.40"
        pts_raw = await page.get_attribute("#price-chart", "data-plotly-last-points")
        assert json.loads(pts_raw or "[]") == fixtures["charts"]["AAPL|1y|1d"]["closes"], (
            f"{vp_name} expected AAPL 1y closes, got {pts_raw!r}"
        )
        peer_head = await page.inner_text("#peer-table-head")
        peer_body = await page.inner_text("#peer-table-body")
        assert "MSFT" in peer_head, f"{vp_name} expected MSFT in #peer-table-head, got {peer_head!r}"
        assert "$428.50" in peer_body, f"{vp_name} expected AAPL peers table values ($428.50), got {peer_body!r}"

        await submit_ticker(page, "MSFT")
        await page.wait_for_function(
            "() => document.getElementById('display-ticker').textContent.trim() === 'MSFT' && "
            "document.getElementById('display-price').textContent.trim() === '$428.50'",
            timeout=8000,
        )

        await submit_ticker(page, "NVDA")
        await page.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
        assert not await page.is_visible("#dashboard"), f"{vp_name} dashboard stayed visible when NVDA 503'd"
        assert (await page.inner_text("#display-price")).strip() != "$428.50"
        assert await page.get_attribute("#retry-analysis-btn", "data-retry-ticker") == "NVDA"
        assert len(page_errors) == 0 and len(leaked) == 0
    except Exception as exc:
        diag = await dump_diagnostics(page, call_log, page_errors, console_errors)
        raise AssertionError(f"{exc} | {diag}") from exc
    finally:
        await ctx.close()


async def test_autocomplete_and_chart_navigation(browser, base_url, fixtures, vp_name, viewport):
    def ac_fn(q, n):
        if q == "A":
            return 200, 900, {"results": [{"symbol": "A", "name": "Agilent Stale Autocomplete"}]}
        payload = fixtures["autocomplete"].get(q, {"results": []})
        return 200, 20, payload

    ctx, page, call_log, leaked, counters, page_errors, console_errors = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="stubbed",
        scenario_config={"autocomplete_fn": ac_fn},
    )
    try:
        await page.click("#ticker-input")
        await page.fill("#ticker-input", "")
        await page.type("#ticker-input", "MSFT", delay=20)
        await page.wait_for_selector("#search-suggestions:not(.hidden) li", timeout=5000)
        await assert_fits_viewport(page, "#search-suggestions", viewport["width"], f"{vp_name} suggestions")

        stock_before = counters.get("stock:MSFT", 0)
        await page.click("#search-suggestions li")
        await page.wait_for_function(
            "() => !document.getElementById('dashboard').classList.contains('hidden') && "
            "document.getElementById('display-ticker').textContent.trim() === 'MSFT'",
            timeout=8000,
        )
        assert counters.get("stock:MSFT", 0) == stock_before + 1, (
            f"{vp_name} expected single MSFT stock call from autocomplete click, got {counters.get('stock:MSFT', 0)}"
        )

        await page.fill("#ticker-input", "")
        await page.type("#ticker-input", "A", delay=10)
        await page.wait_for_timeout(300)
        await submit_ticker(page, "AAPL")
        await page.wait_for_function(
            "() => document.getElementById('display-ticker').textContent.trim() === 'AAPL'",
            timeout=8000,
        )
        await page.wait_for_timeout(1000)
        assert not await page.is_visible("#search-suggestions"), f"{vp_name} stale autocomplete popped open after submit"

        await page.wait_for_selector("#price-chart svg.main-svg path.js-line", timeout=5000)
        pts_1y = await page.get_attribute("#price-chart", "data-plotly-last-points")
        assert json.loads(pts_1y or "[]") == fixtures["charts"]["AAPL|1y|1d"]["closes"], (
            f"{vp_name} expected AAPL 1y closes, got {pts_1y!r}"
        )

        btn_1y = page.locator("#timeframe-controls button[data-period='1y']")
        await btn_1y.click()
        await page.wait_for_selector("#timeframe-controls button[data-period='1y'].active", timeout=5000)
        await assert_fits_viewport(page, "#timeframe-controls", viewport["width"], f"{vp_name} timeframe-controls", check_doc_overflow=False)

        await btn_1y.focus()
        await page.keyboard.press("Tab")
        focused_period = await page.evaluate("() => document.activeElement?.getAttribute('data-period')")
        assert focused_period == "5y", f"{vp_name} expected Tab from 1Y to focus 5Y button, got {focused_period!r}"
        await page.keyboard.press("Enter")
        await page.wait_for_selector("#timeframe-controls button[data-period='5y'].active", timeout=5000)
        await page.wait_for_function(
            "() => { try { const arr = JSON.parse(document.getElementById('price-chart').getAttribute('data-plotly-last-points') || '[]'); return arr[0] === 174; } catch { return false; } }",
            timeout=5000,
        )
        pts_5y = await page.get_attribute("#price-chart", "data-plotly-last-points")
        assert json.loads(pts_5y or "[]") == fixtures["charts"]["AAPL|5y|1wk"]["closes"], (
            f"{vp_name} expected AAPL 5y closes, got {pts_5y!r}"
        )

        await page.click("#type-controls button[data-type='candlestick']")
        await page.wait_for_function(
            "() => document.getElementById('price-chart').getAttribute('data-plotly-type') === 'candlestick'",
            timeout=5000,
        )
        await page.click("#type-controls button[data-type='line']")
        await page.wait_for_function(
            "() => document.getElementById('price-chart').getAttribute('data-plotly-type') === 'scatter'",
            timeout=5000,
        )
        assert len(page_errors) == 0, f"{vp_name} autocomplete/chart pageerrors: {page_errors}"
        assert len(leaked) == 0, f"{vp_name} leaked hosts: {leaked}"
    except Exception as exc:
        diag = await dump_diagnostics(page, call_log, page_errors, console_errors)
        raise AssertionError(f"{exc} | {diag}") from exc
    finally:
        await ctx.close()


async def test_cached_quote_incomplete_analysis(browser, base_url, fixtures, vp_name, viewport):
    # 1. Deliver MSFT_CACHED first, then normal MSFT analysis with missing, null, and zero prices.
    for variant in ("missing", "null", "zero"):
        stock_calls = {"count": 0}

        def make_quote_fn(v):
            def quote_fn(sym, n):
                if v == "zero" and n >= 2:
                    return 200, 10, fixtures["quotes"]["MSFT"]
                return 200, 10, fixtures["quotes"]["MSFT_CACHED"]
            return quote_fn

        def make_stock_fn(v, tracker):
            def stock_fn(sym, n):
                tracker["count"] = n
                if v == "zero" and n >= 2:
                    return 200, 120, fixtures["stocks"]["MSFT"]
                payload = json.loads(json.dumps(fixtures["stocks"]["MSFT"]))
                if v == "missing":
                    payload.pop("current_price", None)
                elif v == "null":
                    payload["current_price"] = None
                elif v == "zero":
                    payload["current_price"] = 0
                return 200, 120, payload
            return stock_fn

        ctx, page, call_log, leaked, _, errs, cerrs = await open_clean_page(
            browser,
            base_url,
            fixtures,
            viewport,
            cdn_mode="stubbed",
            scenario_config={
                "quote_fn": make_quote_fn(variant),
                "stock_fn": make_stock_fn(variant, stock_calls),
            },
        )
        try:
            await submit_ticker(page, "MSFT")
            await page.wait_for_function(
                "() => !document.getElementById('dashboard').classList.contains('hidden') && "
                "document.getElementById('search-btn').textContent.trim() === 'Analyse' && "
                "!document.getElementById('search-btn').hasAttribute('aria-busy') && "
                "document.getElementById('loading-bubble').classList.contains('hidden')",
                timeout=8000,
            )
            await page.wait_for_selector("#error-banner:not(.hidden)", timeout=5000)

            assert (await page.inner_text("#display-ticker")).strip() == "MSFT"
            assert (await page.inner_text("#display-price")).strip() == "$421.10", f"{vp_name}/{variant} wrong price"
            assert (await page.inner_text("#display-change")).strip() == "-$1.25", f"{vp_name}/{variant} wrong change"
            assert (await page.inner_text("#display-pct")).strip() == "-0.30%", f"{vp_name}/{variant} wrong pct"
            assert (await page.text_content("#market-data-label") or "").strip() == "Market Data", f"{vp_name}/{variant} must stay Market Data"
            assert await page.get_attribute("#market-data-status", "data-status-mode") == "cached-fallback"
            assert await page.get_attribute("#market-data-status", "data-timestamp") == "2026-12-15T10:30:00Z"
            chip_text = (await page.text_content("#market-data-status") or "").strip()
            chip_rendered = (await page.inner_text("#market-data-status")).strip()
            assert chip_text.startswith("Cached ·"), f"{vp_name}/{variant} chip missing Cached prefix: {chip_text!r}"
            assert "15 Dec 2026, 10:30 UTC" in chip_text, f"{vp_name}/{variant} chip missing quote timestamp: {chip_text!r}"
            assert "live" not in chip_rendered.lower(), f"{vp_name}/{variant} chip must not mention Live: {chip_rendered!r}"
            assert "Microsoft Corporation" in (await page.inner_text("#company-summary"))
            await assert_status_beside_price(page, viewport["width"], f"{vp_name} {variant}-price-fallback")

            if variant == "null":
                await maybe_capture_screenshot(page, f"sw02_cached_null_price_{vp_name}")

            if variant == "zero":
                # Retry when fresh $428.50 analysis becomes available; fresh price must take over as Live.
                await page.click("#retry-analysis-btn")
                await page.wait_for_function(
                    "() => document.getElementById('display-price').textContent.trim() === '$428.50' && "
                    "document.getElementById('market-data-status').getAttribute('data-status-mode') === 'live' && "
                    "document.getElementById('search-btn').textContent.trim() === 'Analyse' && "
                    "document.getElementById('loading-bubble').classList.contains('hidden')",
                    timeout=8000,
                )
                assert (await page.inner_text("#display-change")).strip() == "+$4.15"
                assert (await page.inner_text("#display-pct")).strip() == "+0.98%"
                assert (await page.text_content("#market-data-label") or "").strip() == "Live Market Data"
                assert await page.is_hidden("#error-banner")
                await assert_status_beside_price(page, viewport["width"], f"{vp_name} retry-fresh-override")
                await maybe_capture_screenshot(page, f"sw02_fresh_override_{vp_name}")

            assert len(errs) == 0 and len(leaked) == 0
        except Exception as exc:
            diag = await dump_diagnostics(page, call_log, errs, cerrs)
            raise AssertionError(f"{variant}: {exc} | {diag}") from exc
        finally:
            await ctx.close()

    # 2. Direct single-submit transition: MSFT_CACHED quote arrives first, then fresh $428.50 analysis overrides cleanly.
    ctx_live, p_live, call_log_l, leaked_l, _, errs_l, cerrs_l = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="stubbed",
        scenario_config={
            "quote_fn": lambda s, n: (200, 10, fixtures["quotes"]["MSFT_CACHED"]),
            "stock_fn": lambda s, n: (200, 180, fixtures["stocks"]["MSFT"]),
        },
    )
    try:
        await submit_ticker(p_live, "MSFT")
        await p_live.wait_for_function(
            "() => document.getElementById('display-price').textContent.trim() === '$421.10' && "
            "document.getElementById('market-data-status').getAttribute('data-status-mode') === 'cached'",
            timeout=5000,
        )
        await p_live.wait_for_function(
            "() => document.getElementById('display-price').textContent.trim() === '$428.50' && "
            "document.getElementById('market-data-status').getAttribute('data-status-mode') === 'live' && "
            "document.getElementById('loading-bubble').classList.contains('hidden')",
            timeout=8000,
        )
        assert (await p_live.text_content("#market-data-label") or "").strip() == "Live Market Data"
        assert (await p_live.inner_text("#display-change")).strip() == "+$4.15"
        assert await p_live.get_attribute("#market-data-status", "data-timestamp") in (None, "")
        assert await p_live.is_hidden("#error-banner")
        await assert_status_beside_price(p_live, viewport["width"], f"{vp_name} direct-fresh-override")
        assert len(errs_l) == 0 and len(leaked_l) == 0
    except Exception as exc:
        diag = await dump_diagnostics(p_live, call_log_l, errs_l, cerrs_l)
        raise AssertionError(f"direct_override: {exc} | {diag}") from exc
    finally:
        await ctx_live.close()


async def test_snapshot_timestamp_precedence(browser, base_url, fixtures, vp_name, viewport):
    snap_1030_vs_1600 = fixtures["snapshots"]["MSFT_QUOTE_1030_CHART_1600"]
    null_price_stock = json.loads(json.dumps(fixtures["stocks"]["MSFT"]))
    null_price_stock["current_price"] = None

    # Case A: Snapshot with 10:30 quote and 16:00 chart/analysis updates; quote fails 503 and analysis has null price.
    ctx1, p1, call_log1, leaked1, _, errs1, cerrs1 = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="stubbed",
        scenario_config={
            "supabase_handler": lambda path, q, h: (200, [snap_1030_vs_1600]),
            "quote_fn": lambda s, n: (503, 10, {"error": "503"}),
            "stock_fn": lambda s, n: (200, 80, null_price_stock),
        },
    )
    try:
        await submit_ticker(p1, "MSFT")
        await p1.wait_for_function(
            "() => !document.getElementById('dashboard').classList.contains('hidden') && "
            "document.getElementById('search-btn').textContent.trim() === 'Analyse' && "
            "!document.getElementById('search-btn').hasAttribute('aria-busy') && "
            "document.getElementById('loading-bubble').classList.contains('hidden')",
            timeout=8000,
        )
        assert (await p1.inner_text("#display-price")).strip() == "$421.10"
        assert (await p1.text_content("#market-data-label") or "").strip() == "Market Data"
        assert await p1.get_attribute("#market-data-status", "data-status-mode") == "cached-fallback"
        assert await p1.get_attribute("#market-data-status", "data-timestamp") == "2026-12-15T10:30:00Z"
        chip_text = (await p1.text_content("#market-data-status") or "").strip()
        chip_rendered = (await p1.inner_text("#market-data-status")).strip()
        assert "Cached" in chip_text and "15 Dec 2026, 10:30 UTC" in chip_text, f"{vp_name} wrong timestamp: {chip_text!r}"
        assert "16:00" not in chip_text, f"{vp_name} 16:00 chart timestamp leaked into quote time: {chip_text!r}"
        assert "live" not in chip_rendered.lower()
        await assert_status_beside_price(p1, viewport["width"], f"{vp_name} snapshot-1030-vs-1600")
        assert len(errs1) == 0 and len(leaked1) == 0
    except Exception as exc:
        diag = await dump_diagnostics(p1, call_log1, errs1, cerrs1)
        raise AssertionError(f"snapshot_1030_vs_1600: {exc} | {diag}") from exc
    finally:
        await ctx1.close()

    # Case B: Snapshot with ONLY a 16:00 chart timestamp must show unknown quote time.
    snap_chart_only = fixtures["snapshots"]["MSFT_CHART_ONLY_1600"]
    ctx2, p2, call_log2, leaked2, _, errs2, cerrs2 = await open_clean_page(
        browser,
        base_url,
        fixtures,
        viewport,
        cdn_mode="stubbed",
        scenario_config={
            "supabase_handler": lambda path, q, h: (200, [snap_chart_only]),
            "quote_fn": lambda s, n: (503, 10, {"error": "503"}),
            "stock_fn": lambda s, n: (503, 10, {"error": "503"}),
        },
    )
    try:
        await submit_ticker(p2, "MSFT")
        await p2.wait_for_selector("#dashboard:not(.hidden)", timeout=8000)
        await p2.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
        assert (await p2.inner_text("#display-price")).strip() == "$421.10"
        assert (await p2.text_content("#market-data-label") or "").strip() == "Market Data"
        assert await p2.get_attribute("#market-data-status", "data-status-mode") == "cached-fallback"
        assert await p2.get_attribute("#market-data-status", "data-timestamp") in (None, "")
        chip_text = (await p2.text_content("#market-data-status") or "").strip()
        chip_rendered = (await p2.inner_text("#market-data-status")).strip()
        assert chip_text == "Cached · quote time unknown", f"{vp_name} expected unknown quote time, got {chip_text!r}"
        assert "16:00" not in chip_text
        assert "live" not in chip_rendered.lower()
        await assert_status_beside_price(p2, viewport["width"], f"{vp_name} snapshot-chart-only")
        await maybe_capture_screenshot(p2, f"sw02_chart_only_{vp_name}")
        assert len(errs2) == 0 and len(leaked2) == 0
    except Exception as exc:
        diag = await dump_diagnostics(p2, call_log2, errs2, cerrs2)
        raise AssertionError(f"snapshot_chart_only: {exc} | {diag}") from exc
    finally:
        await ctx2.close()


async def main_async(screenshot_dir=None):
    global SCREENSHOT_DIR
    SCREENSHOT_DIR = Path(screenshot_dir) if screenshot_dir else None
    fixtures = load_fixtures()
    server, port = start_local_server()
    base_url = f"http://127.0.0.1:{port}"
    tests = [
        ("missing_cdn_503_then_retry", test_missing_cdn_503_then_retry_success),
        ("bounded_timeouts_then_retry", test_bounded_wake_and_analysis_timeouts),
        ("cached_vs_live_status", test_cached_vs_live_status_integrity),
        ("cached_quote_incomplete_analysis", test_cached_quote_incomplete_analysis),
        ("snapshot_timestamp_precedence", test_snapshot_timestamp_precedence),
        ("switching_tickers_late_response", test_switching_tickers_and_late_responses),
        ("autocomplete_and_chart_nav", test_autocomplete_and_chart_navigation),
    ]
    failures = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            for vp_name, viewport in VIEWPORTS:
                for test_name, fn in tests:
                    label = f"{test_name}[{vp_name}]"
                    try:
                        t0 = time.monotonic()
                        await fn(browser, base_url, fixtures, vp_name, viewport)
                        print(f"PASS  {label} ({time.monotonic() - t0:.2f}s)", flush=True)
                    except Exception as exc:
                        print(f"FAIL  {label}: {exc}", file=sys.stderr, flush=True)
                        failures.append((label, str(exc)))
        finally:
            await browser.close()
            server.shutdown()

    if failures:
        print(f"\n{len(failures)} test case(s) failed.", file=sys.stderr)
        sys.exit(1)
    print(f"\nAll {len(tests) * len(VIEWPORTS)} SW-02 test cases passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SW-02 Playwright quote recovery regression suite")
    parser.add_argument("--screenshot-dir", default=None, help="Optional directory to capture preview screenshots")
    args = parser.parse_args()
    asyncio.run(main_async(screenshot_dir=args.screenshot_dir))
