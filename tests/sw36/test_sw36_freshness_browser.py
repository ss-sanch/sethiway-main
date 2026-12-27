#!/usr/bin/env python3
"""SW-36 revision offline Playwright Chromium verification against SW-63 fixtures.

Serves the current working tree locally with intercepted synthetic routes, offline
Tailwind CSS / Plotly 2.27.0 stubs (clearly labelled as substitutes), and a fixed
clock of 2026-12-26T14:00:00Z (Boxing Day; latest completed US/UK session: 2026-12-24).
Zero live network requests, zero real accounts, zero secrets.
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import http.server
import json
import socketserver
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Awaitable, Callable

from playwright.async_api import Page, Route, async_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures" / "sw63_stock_freshness_fixtures.json"
MIDDAY_FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures" / "sw36_midday_freshness_fixtures.json"
FIXTURES = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
MIDDAY_FIXTURES = json.loads(MIDDAY_FIXTURES_PATH.read_text(encoding="utf-8"))
FIXED_NOW_MS = 1798293600000  # 2026-12-26T14:00:00Z
MIDDAY_NOW_MS = 1798372800000  # 2026-12-27T12:00:00Z

TAILWIND_STUB_CSS = """
.hidden { display: none !important; }
.opacity-0 { opacity: 0; }
.opacity-100 { opacity: 1; }
.flex { display: flex; }
.inline-flex { display: inline-flex; }
.flex-col { flex-direction: column; }
.items-center { align-items: center; }
.justify-center { justify-content: center; }
.justify-between { justify-content: space-between; }
.gap-3 { gap: 0.75rem; }
.shrink-0 { flex-shrink: 0; }
.min-w-0 { min-width: 0; }
.w-full { width: 100%; }
.max-w-xl { max-width: 36rem; }
.max-w-md { max-width: 28rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.mt-1 { margin-top: 0.25rem; }
.mb-1 { margin-bottom: 0.25rem; }
.mt-4 { margin-top: 1rem; }
.mt-6 { margin-top: 1.5rem; }
.mt-0\\.5 { margin-top: 0.125rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
.py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-full { border-radius: 9999px; }
.border { border: 1px solid #d1d5db; }
.border-red-200 { border-color: #fecaca; }
.bg-red-50 { background-color: #fef2f2; }
.text-red-800 { color: #991b1b; }
.text-red-700 { color: #b91c1c; }
.bg-red-600 { background-color: #dc2626; }
.border-amber-200 { border-color: #fde68a; }
.bg-amber-50 { background-color: #fffbeb; }
.text-amber-900 { color: #78350f; }
.text-amber-800 { color: #92400e; }
.text-amber-700 { color: #b45309; }
.bg-amber-600 { background-color: #d97706; }
.border-emerald-200 { border-color: #a7f3d0; }
.bg-emerald-50 { background-color: #ecfdf5; }
.text-emerald-700 { color: #047857; }
.bg-emerald-500 { background-color: #10b981; }
.border-blue-200 { border-color: #bfdbfe; }
.bg-blue-50 { background-color: #eff6ff; }
.bg-blue-600 { background-color: #2563eb; }
.text-blue-700 { color: #1d4ed8; }
.text-green-600 { color: #16a34a; }
.bg-green-500 { background-color: #22c55e; }
.text-red-600 { color: #dc2626; }
.bg-red-500 { background-color: #ef4444; }
.text-gray-500 { color: #6b7280; }
.text-gray-600 { color: #4b5563; }
.text-gray-700 { color: #374151; }
.bg-gray-100 { background-color: #f3f4f6; }
.bg-gray-200 { background-color: #e5e7eb; }
.text-white { color: #ffffff; }
.text-xs { font-size: 0.75rem; line-height: 1rem; }
.text-sm { font-size: 0.875rem; line-height: 1.25rem; }
.text-xl { font-size: 1.25rem; line-height: 1.75rem; }
.font-bold { font-weight: 700; }
.font-semibold { font-weight: 600; }
.font-black { font-weight: 900; }
.uppercase { text-transform: uppercase; }
.break-words { overflow-wrap: anywhere; }
.sr-only {
  position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
  overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0;
}
#market-data-status { display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.2rem 0.6rem; border-radius: 9999px; font-size: 0.75rem; font-weight: 700; border: 1px solid #cbd5e1; max-width: 100%; overflow-wrap: anywhere; }
#chart-as-of { font-size: 0.75rem; color: #475569; margin: 0.25rem 0 0.35rem; }
#price-chart { min-height: 220px; }
"""

TAILWIND_STUB_JS = f"""
(() => {{
  const style = document.createElement('style');
  style.id = 'sw36-tailwind-stub';
  style.textContent = {json.dumps(TAILWIND_STUB_CSS)};
  (document.head || document.documentElement).appendChild(style);
}})();
"""

PLOTLY_STUB_JS = """
window.__sw36Plots = {};
window.Plotly = {
  Plots: { resize: () => Promise.resolve() },
  purge: (el) => {
    const node = typeof el === 'string' ? document.getElementById(el) : el;
    if (node) node.innerHTML = '';
  },
  newPlot: (el, data, layout, config) => {
    const node = typeof el === 'string' ? document.getElementById(el) : el;
    const id = node ? node.id : String(el);
    window.__sw36Plots[id] = { data: JSON.parse(JSON.stringify(data || [])), layout: JSON.parse(JSON.stringify(layout || {})) };
    if (node) {
      const trace = (data && data[0]) || {};
      const xs = trace.x || [];
      const ys = trace.y || trace.close || [];
      const lastDate = xs.length ? xs[xs.length - 1] : '';
      const lastVal = ys.length ? ys[ys.length - 1] : '';
      const yTitle = layout?.yaxis?.title?.text || '';
      const ySuffix = layout?.yaxis?.ticksuffix || '';
      const yPrefix = layout?.yaxis?.tickprefix || '';
      node.innerHTML = `<div class="svg-container" data-stub-plot="${id}" data-last-date="${lastDate}" data-last-close="${lastVal}" data-y-title="${yTitle}" data-y-prefix="${yPrefix}" data-y-suffix="${ySuffix}" style="width:100%;height:100%;padding:12px;box-sizing:border-box;font:600 12px sans-serif;color:#334155;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;">Stub plot: ${id} (points=${ys.length}, last=${yPrefix}${lastVal}${ySuffix} on ${lastDate}${yTitle ? ' · ' + yTitle : ''})</div>`;
    }
    return Promise.resolve();
  },
  react: (el, data, layout, config) => window.Plotly.newPlot(el, data, layout, config)
};
"""

def make_clock_init_js(now_ms: int) -> str:
    return f"""
(() => {{
  const fixedNow = {now_ms};
  const RealDate = Date;
  class MockDate extends RealDate {{
    constructor(...args) {{
      if (args.length === 0) super(fixedNow);
      else super(...args);
    }}
    static now() {{ return fixedNow; }}
  }}
  MockDate.parse = RealDate.parse.bind(RealDate);
  MockDate.UTC = RealDate.UTC.bind(RealDate);
  window.Date = MockDate;
}})();
"""


FIXED_CLOCK_INIT_JS = make_clock_init_js(FIXED_NOW_MS)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


def start_static_server() -> tuple[socketserver.TCPServer, str]:
    handler = functools.partial(QuietHandler, directory=str(REPO_ROOT))
    class Reusable(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
    server = Reusable(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


async def delayed_fulfill(route: Route, delay_ms: int, status: int, body: Any, headers: dict[str, str] | None = None) -> None:
    if delay_ms > 0:
        await asyncio.sleep(delay_ms / 1000.0)
    hdrs = {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*", "Cache-Control": "no-store"}
    if headers:
        hdrs.update(headers)
    try:
        await route.fulfill(status=status, headers=hdrs, body=json.dumps(body))
    except Exception:
        pass


async def fulfill_common(route: Route, host: str, path: str) -> bool:
    if host == "cdn.tailwindcss.com":
        await route.fulfill(status=200, content_type="application/javascript", body=TAILWIND_STUB_JS)
        return True
    if host == "cdn.plot.ly":
        await route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB_JS)
        return True
    if host in ("fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net"):
        ctype = "application/javascript" if "jsdelivr" in host else "text/css"
        await route.fulfill(status=200, content_type=ctype, body="")
        return True
    if host == "sethimacro.onrender.com":
        await delayed_fulfill(route, 20, 200, FIXTURES["pillar_rates"])
        return True
    if host == "sethistock-api.onrender.com":
        if "/api/telemetry/" in path:
            await route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
            return True
        if "/api/research/" in path:
            await delayed_fulfill(route, 20, 200, FIXTURES["tickers"]["MSFT"]["research"])
            return True
        if "/api/sec/" in path:
            await delayed_fulfill(route, 20, 200, {"years": [], "series": {}})
            return True
        if "/api/peers" in path:
            await delayed_fulfill(route, 20, 200, {"results": []})
            return True
    if host == "gqqftksplktxfrilltsx.supabase.co" and "/auth/" in path:
        await route.fulfill(status=200, content_type="application/json", body="{}")
        return True
    return False


async def new_page(
    browser: Any,
    width: int,
    height: int,
    custom_handler: Callable[[Route, str, str, list[dict[str, Any]]], Awaitable[bool]],
    now_ms: int = FIXED_NOW_MS,
):
    context = await browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
    await context.add_init_script(make_clock_init_js(now_ms))
    reqs: list[dict[str, Any]] = []
    page_errs: list[str] = []
    cons_errs: list[str] = []
    t0 = time.monotonic()

    async def on_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.netloc
        path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        if host.startswith("127.0.0.1"):
            await route.continue_()
            return
        reqs.append({"host": host, "path": path, "t_ms": round((time.monotonic() - t0) * 1000)})
        if await custom_handler(route, host, path, reqs):
            return
        if await fulfill_common(route, host, path):
            return
        await route.fulfill(status=404, content_type="application/json", body='{"error":"unmocked"}')

    await context.route("**/*", on_route)
    page = await context.new_page()
    page.on("pageerror", lambda err: page_errs.append(str(err)))
    page.on("console", lambda msg: cons_errs.append(msg.text) if msg.type == "error" else None)
    return context, page, reqs, page_errs, cons_errs


async def wait_js(page: Page, expr: str, timeout_ms: int = 8000) -> None:
    await page.wait_for_function(expr, timeout=timeout_ms)


async def read_ui(page: Page) -> dict[str, Any]:
    return await page.evaluate("""() => {
      const chip = document.getElementById('market-data-status');
      const label = document.getElementById('market-data-label');
      const price = document.getElementById('display-price');
      const change = document.getElementById('display-change');
      const pct = document.getElementById('display-pct');
      const banner = document.getElementById('error-banner');
      const retry = document.getElementById('retry-analysis-btn');
      const asOf = document.getElementById('chart-as-of');
      const plotStub = document.querySelector('#price-chart [data-stub-plot]');
      return {
        ticker: document.getElementById('display-ticker')?.textContent?.trim() || '',
        price: price?.textContent?.trim() || '',
        priceTitle: price?.getAttribute('title') || '',
        change: change?.textContent?.trim() || '',
        changeClass: change?.className || '',
        pct: pct?.textContent?.trim() || '',
        pctClass: pct?.className || '',
        label: label?.textContent?.trim() || '',
        statusText: chip?.textContent?.trim() || '',
        statusMode: chip?.dataset?.statusMode || '',
        statusTimestamp: chip?.dataset?.timestamp || '',
        bannerHidden: banner ? banner.classList.contains('hidden') : true,
        bannerText: banner?.textContent?.replace(/\\s+/g, ' ').trim() || '',
        retryVisible: retry ? !retry.classList.contains('hidden') : false,
        retryText: retry?.textContent?.trim() || '',
        epsPair: document.getElementById('stat-eps-pair')?.textContent?.trim() || '',
        pePair: document.getElementById('stat-pe-pair')?.textContent?.trim() || '',
        targetEm: document.getElementById('target-em')?.textContent?.trim() || '',
        targetGg: document.getElementById('target-gg')?.textContent?.trim() || '',
        sensitivityText: document.getElementById('sensitivity-matrix-container')?.textContent?.replace(/\\s+/g, ' ').trim() || '',
        peerBodyText: document.getElementById('peer-table-body')?.textContent?.replace(/\\s+/g, ' ').trim() || '',
        chartAsOfHidden: asOf ? asOf.classList.contains('hidden') : true,
        chartAsOfText: asOf?.textContent?.trim() || '',
        chartAsOfCached: asOf?.dataset?.chartCached || '',
        chartAsOfLastBar: asOf?.dataset?.chartLastBar || '',
        chartLastDate: plotStub?.dataset?.lastDate || '',
        chartLastClose: plotStub?.dataset?.lastClose || '',
        chartYTitle: plotStub?.dataset?.yTitle || '',
        chartYPrefix: plotStub?.dataset?.yPrefix || '',
        chartYSuffix: plotStub?.dataset?.ySuffix || '',
        docOverflowPx: Math.max(0, Math.round(document.documentElement.scrollWidth - window.innerWidth)),
      };
    }""")


async def submit_ticker(page: Page, ticker: str) -> None:
    await page.fill("#ticker-input", ticker)
    await page.press("#ticker-input", "Enter")


async def scenario_msft_cold_parallel(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
            await delayed_fulfill(route, 800, 200, [FIXTURES["tickers"]["MSFT"]["snapshot"]])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 9500, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 150, 200, FIXTURES["tickers"]["MSFT"]["live_quote"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 500, 200, FIXTURES["tickers"]["MSFT"]["cached_analysis"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 250, 200, FIXTURES["tickers"]["MSFT"]["historical_chart"])
                return True
        return False

    ctx, page, reqs, page_errs, cons_errs = await new_page(browser, 1440, 900, handle)
    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await wait_js(page, "document.getElementById('company-summary')?.textContent?.includes('20 Dec 2026')", 8000)
        await asyncio.sleep(0.55)
        ui = await read_ui(page)
        if shot_dir:
            await page.screenshot(path=str(shot_dir / "msft_cold_parallel_1440.png"))
        passed = (
            ui["price"] == "$432.10"
            and ui["statusMode"] == "price-live-partial"
            and "analytics cached" in ui["statusText"].lower()
            and "analytics unavailable" not in ui["statusText"].lower()
            and ui["bannerHidden"] is False
            and ui["retryVisible"] is True
            and ui["chartAsOfHidden"] is False
            and "24 Dec 2026" in ui["chartAsOfText"]
            and ui["chartAsOfCached"] == "0"
            and not page_errs
        )
        return {"name": "msft_cold_parallel_dated_chart_and_aligned_copy", "passed": passed, "ui": ui, "page_errors": page_errs}
    finally:
        await ctx.close()


async def scenario_msft_inverse_race(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
            await delayed_fulfill(route, 50, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 40, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 150, 200, FIXTURES["tickers"]["MSFT"]["cached_analysis"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 550, 200, FIXTURES["tickers"]["MSFT"]["live_quote"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 250, 200, FIXTURES["tickers"]["MSFT"]["historical_chart"])
                return True
        return False

    ctx, page, reqs, page_errs, cons_errs = await new_page(browser, 1440, 900, handle)
    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await wait_js(page, "document.getElementById('display-price')?.textContent?.trim() === '$432.10' && document.getElementById('market-data-status')?.dataset?.statusMode === 'price-live-partial'", 8000)
        await asyncio.sleep(0.3)
        ui = await read_ui(page)
        if shot_dir:
            await page.screenshot(path=str(shot_dir / "msft_inverse_race_1440.png"))
        passed = (
            ui["price"] == "$432.10"
            and ui["statusMode"] == "price-live-partial"
            and "26 Dec 2026, 13:59 UTC" in ui["statusText"]
            and "analytics cached" in ui["statusText"].lower()
            and ui["bannerHidden"] is False
            and ui["retryVisible"] is True
            and not page_errs
        )
        return {"name": "msft_inverse_race_late_live_quote_wins", "passed": passed, "ui": ui, "page_errors": page_errs}
    finally:
        await ctx.close()


async def scenario_aapl_repeat_cache_replay(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    aapl_hits = {"n": 0}

    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
            await delayed_fulfill(route, 20, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 20, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/AAPL" in path:
                await delayed_fulfill(route, 400, 503, {"detail": "down"})
                return True
            if "/api/stock/AAPL" in path:
                aapl_hits["n"] += 1
                payload = FIXTURES["tickers"]["AAPL"]["live_analysis_v1"] if aapl_hits["n"] == 1 else FIXTURES["tickers"]["AAPL"]["live_analysis_v2"]
                await delayed_fulfill(route, 80, 200, payload)
                return True
            if "/api/chart/AAPL" in path:
                await delayed_fulfill(route, 60, 200, FIXTURES["tickers"]["AAPL"]["historical_chart"])
                return True
            if "/api/quote/NVDA" in path:
                await delayed_fulfill(route, 80, 503, {"detail": "down"})
                return True
            if "/api/stock/NVDA" in path:
                await delayed_fulfill(route, 80, 200, FIXTURES["tickers"]["NVDA"]["older_cached_analysis"])
                return True
            if "/api/chart/NVDA" in path:
                await delayed_fulfill(route, 60, 200, FIXTURES["tickers"]["NVDA"]["historical_chart"])
                return True
        return False

    ctx, page, reqs, page_errs, cons_errs = await new_page(browser, 390, 844, handle)
    try:
        await page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
        await wait_js(page, "window.__sethiStockRepeatCacheInstalled === true", 8000)
        await submit_ticker(page, "AAPL")
        await wait_js(page, "document.getElementById('display-price')?.textContent?.trim() === '$248.60'", 8000)
        await asyncio.sleep(0.15)
        await submit_ticker(page, "NVDA")
        await wait_js(page, "document.getElementById('display-ticker')?.textContent?.trim() === 'NVDA' && document.getElementById('display-price')?.textContent?.trim() === '$136.40'", 8000)
        await submit_ticker(page, "AAPL")
        await wait_js(page, "document.getElementById('display-ticker')?.textContent?.trim() === 'AAPL' && document.getElementById('display-price')?.textContent?.trim() === '$248.60' && document.getElementById('market-data-status')?.dataset?.statusMode === 'cached-complete'", 8000)
        await asyncio.sleep(0.2)
        ui_replay = await read_ui(page)
        if shot_dir:
            await page.screenshot(path=str(shot_dir / "aapl_replay_cached_390.png"))
        await page.click("#retry-analysis-btn")
        await wait_js(page, "document.getElementById('display-price')?.textContent?.trim() === '$251.10' && document.getElementById('market-data-status')?.dataset?.statusMode === 'live'", 8000)
        await asyncio.sleep(0.2)
        ui_retry = await read_ui(page)
        passed = (
            aapl_hits["n"] == 2
            and ui_replay["statusMode"] == "cached-complete"
            and "live" not in ui_replay["statusText"].lower()
            and "cached" in ui_replay["statusText"].lower()
            and ui_replay["bannerHidden"] is False
            and ui_replay["retryVisible"] is True
            and ui_retry["price"] == "$251.10"
            and ui_retry["statusMode"] == "live"
            and not page_errs
        )
        return {"name": "aapl_repeat_cache_replay_not_live_and_retry_fresh", "passed": passed, "aapl_hits": aapl_hits["n"], "ui_replay": ui_replay, "ui_retry": ui_retry, "page_errors": page_errs}
    finally:
        await ctx.close()


async def scenario_nvda_cache_clock_stale(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    phase = {"mode": "older_cache"}

    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
            rows = [FIXTURES["tickers"]["NVDA"]["snapshot_newer"]] if phase["mode"] == "older_cache" else []
            await delayed_fulfill(route, 40, 200, rows)
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 20, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/NVDA" in path:
                if phase["mode"] == "future":
                    await delayed_fulfill(route, 50, 200, FIXTURES["tickers"]["NVDA"]["future_quote"])
                else:
                    await delayed_fulfill(route, 60, 503, {"detail": "down"})
                return True
            if "/api/stock/NVDA" in path:
                if phase["mode"] == "older_cache":
                    await delayed_fulfill(route, 200, 200, FIXTURES["tickers"]["NVDA"]["older_cached_analysis"])
                elif phase["mode"] == "future":
                    await delayed_fulfill(route, 150, 503, {"detail": "down"})
                elif phase["mode"] == "invalid_date":
                    await delayed_fulfill(route, 100, 200, FIXTURES["tickers"]["NVDA"]["invalid_date_analysis"])
                else:
                    await delayed_fulfill(route, 100, 200, FIXTURES["tickers"]["NVDA"]["unflagged_stale_source_analysis"])
                return True
            if "/api/chart/NVDA" in path:
                chart_payload = FIXTURES["tickers"]["NVDA"]["cached_chart"] if phase["mode"] == "stale" else FIXTURES["tickers"]["NVDA"]["historical_chart"]
                await delayed_fulfill(route, 60, 200, chart_payload)
                return True
        return False

    ctx, page, reqs, page_errs, cons_errs = await new_page(browser, 390, 844, handle)
    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=NVDA", wait_until="domcontentloaded")
        await wait_js(page, "document.getElementById('company-summary')?.textContent?.includes('18 Dec 2026')", 8000)
        await asyncio.sleep(0.25)
        ui_older = await read_ui(page)

        phase["mode"] = "future"
        await page.click("#retry-analysis-btn")
        await wait_js(page, "document.getElementById('display-price')?.textContent?.trim() === '$145.00' && document.getElementById('market-data-status')?.dataset?.statusMode !== ''", 8000)
        await asyncio.sleep(0.25)
        ui_future = await read_ui(page)

        phase["mode"] = "invalid_date"
        await page.click("#retry-analysis-btn")
        await wait_js(page, "document.getElementById('company-summary')?.textContent?.includes('2026-02-31')", 8000)
        await asyncio.sleep(0.25)
        ui_invalid = await read_ui(page)

        phase["mode"] = "stale"
        await page.click("#retry-analysis-btn")
        await wait_js(page, "document.getElementById('company-summary')?.textContent?.includes('source=stale')", 8000)
        await asyncio.sleep(0.25)
        ui_stale = await read_ui(page)
        if shot_dir:
            await page.screenshot(path=str(shot_dir / "nvda_stale_source_390.png"))

        passed = (
            ui_older["price"] == "$142.30"
            and "24 Dec 2026" in ui_older["statusText"]
            and ui_older["bannerHidden"] is False
            and "live" not in ui_future["statusText"].lower()
            and "2099" not in ui_future["statusText"]
            and ui_future["statusTimestamp"] == ""
            and "live" not in ui_invalid["statusText"].lower()
            and "03 Mar" not in ui_invalid["statusText"]
            and ui_invalid["statusTimestamp"] == ""
            and ui_stale["statusMode"] == "stale"
            and "live" not in ui_stale["statusText"].lower()
            and ui_stale["change"] == "Change N/A"
            and "green" not in ui_stale["changeClass"]
            and "green" not in ui_stale["pctClass"]
            and ui_stale["chartAsOfCached"] == "1"
            and "18 Dec 2026" in ui_stale["chartAsOfText"]
            and not page_errs
        )
        return {
            "name": "nvda_older_cache_future_impossible_and_stale_source",
            "passed": passed,
            "ui_older": ui_older,
            "ui_future": ui_future,
            "ui_invalid": ui_invalid,
            "ui_stale": ui_stale,
            "page_errors": page_errs,
        }
    finally:
        await ctx.close()


async def scenario_uk_azn_l(browser: Any, base_url: str, width: int, height: int, shot_dir: Path | None) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
            await delayed_fulfill(route, 20, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 20, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/AZN.L" in path:
                await delayed_fulfill(route, 60, 200, FIXTURES["tickers"]["AZN.L"]["live_quote_gbp_pence"])
                return True
            if "/api/stock/AZN.L" in path:
                await delayed_fulfill(route, 120, 200, FIXTURES["tickers"]["AZN.L"]["live_analysis_gbp_pence"])
                return True
            if "/api/chart/AZN.L" in path:
                await delayed_fulfill(route, 80, 200, FIXTURES["tickers"]["AZN.L"]["historical_chart_gbp_pence"])
                return True
            if "/api/peers" in path:
                await delayed_fulfill(route, 60, 200, FIXTURES["tickers"]["AZN.L"]["peers"])
                return True
        return False

    ctx, page, reqs, page_errs, cons_errs = await new_page(browser, width, height, handle)
    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=AZN.L", wait_until="domcontentloaded")
        await wait_js(page, "document.getElementById('peer-table-head')?.textContent?.includes('HSBA.L') && document.getElementById('peer-table-body')?.textContent?.includes('745.20')", 8000)
        await asyncio.sleep(0.25)
        ui = await read_ui(page)
        if shot_dir and width in (320, 1440):
            await page.screenshot(path=str(shot_dir / f"azn_l_gbp_pence_{width}.png"))
        dollar_fields = [ui["price"], ui["change"], ui["epsPair"], ui["peerBodyText"], ui["targetEm"], ui["targetGg"], ui["sensitivityText"]]
        passed = (
            ui["price"] == "11,420.00p"
            and ui["change"] == "+180.00p"
            and "£114.20" in ui["priceTitle"]
            and ui["statusMode"] == "delayed"
            and "live" not in ui["statusText"].lower()
            and "Delayed" in ui["statusText"]
            and "745.20p" in ui["peerBodyText"]
            and "unit unconfirmed" in ui["epsPair"].lower()
            and ui["pePair"].endswith("| N/A")
            and ui["chartYTitle"] == "GBp (pence)"
            and ui["chartYSuffix"] == "p"
            and "24 Dec 2026" in ui["chartAsOfText"]
            and all("$" not in f for f in dollar_fields)
            and not page_errs
        )
        return {"name": f"uk_azn_l_gbp_pence_{width}", "passed": passed, "ui": ui, "page_errors": page_errs}
    finally:
        await ctx.close()


async def scenario_uk_pounds_and_unconfirmed(browser: Any, base_url: str) -> dict[str, Any]:
    state_mode = {"m": "pounds"}

    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
            await delayed_fulfill(route, 20, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 20, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/SHEL.L" in path:
                if state_mode["m"] == "pounds":
                    body = {"ticker": "SHEL.L", "current_price": 25.6, "change": 0.4, "pct_change": 1.59, "currency": "GBP", "exchange": "LSE", "quote_updated_at": "2026-12-24T16:35:00Z", "_meta": {"source": "delayed"}}
                else:
                    body = {"ticker": "SHEL.L", "current_price": 2560.0, "change": 40.0, "pct_change": 1.59, "quote_updated_at": "2026-12-24T16:35:00Z", "_meta": {"source": "delayed"}}
                await delayed_fulfill(route, 40, 200, body)
                return True
            if "/api/stock/SHEL.L" in path:
                body = {"ticker": "SHEL.L", "current_price": 25.6 if state_mode["m"] == "pounds" else 2560.0, "change": 0.4 if state_mode["m"] == "pounds" else 40.0, "pct_change": 1.59, "summary": "Synthetic UK SHEL.L", "stats": {"mkt_cap": "£160.0B", "pe": "9.5", "eps": "2.70", "forward_eps": "2.90"}, "fcf": 0, "shares": 0, "peers": [], "insiders": [], "quote_updated_at": "2026-12-24T16:35:00Z", "_meta": {"source": "delayed"}}
                if state_mode["m"] == "pounds":
                    body["currency"] = "GBP"
                    body["exchange"] = "LSE"
                await delayed_fulfill(route, 80, 200, body)
                return True
            if "/api/chart/SHEL.L" in path:
                await delayed_fulfill(route, 60, 200, {"dates": ["2025-12-24", "2026-12-24"], "opens": [24, 25], "highs": [25, 26], "lows": [23, 24.5], "closes": [24.2, 25.6]})
                return True
        return False

    ctx, page, reqs, page_errs, cons_errs = await new_page(browser, 390, 844, handle)
    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=SHEL.L", wait_until="domcontentloaded")
        await wait_js(page, "document.getElementById('display-price')?.textContent?.trim() === '£25.60' && document.querySelector('#price-chart [data-stub-plot]')?.dataset?.yTitle === 'GBP (£)' && document.getElementById('stat-eps-pair')?.textContent?.includes('£')", 8000)
        ui_gbp = await read_ui(page)
        state_mode["m"] = "unknown"
        await submit_ticker(page, "SHEL.L")
        await wait_js(page, "document.getElementById('display-price')?.textContent?.trim() === '2560.00' && document.querySelector('#price-chart [data-stub-plot]')?.dataset?.yTitle === 'Unit unconfirmed' && document.getElementById('stat-eps-pair')?.textContent?.includes('unit unconfirmed')", 8000)
        ui_unknown = await read_ui(page)
        passed = (
            ui_gbp["price"] == "£25.60"
            and ui_gbp["change"] == "+£0.40"
            and ui_gbp["chartYTitle"] == "GBP (£)"
            and "$" not in ui_gbp["price"] + ui_gbp["change"] + ui_gbp["epsPair"]
            and ui_unknown["price"] == "2560.00"
            and ui_unknown["priceTitle"] == "Currency unconfirmed"
            and ui_unknown["chartYTitle"] == "Unit unconfirmed"
            and "$" not in ui_unknown["price"] + ui_unknown["change"] + ui_unknown["epsPair"]
            and not page_errs
        )
        return {"name": "uk_gbp_pounds_and_unconfirmed_currency", "passed": passed, "ui_gbp": ui_gbp, "ui_unknown": ui_unknown, "page_errors": page_errs}
    finally:
        await ctx.close()


async def scenario_alias_switch_and_retry(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
            await delayed_fulfill(route, 20, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 20, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/GOOG" in path:
                await delayed_fulfill(route, 50, 200, FIXTURES["canonical_alias"]["quote"])
                return True
            if "/api/stock/GOOG" in path:
                await delayed_fulfill(route, 150, 200, FIXTURES["canonical_alias"]["analysis"])
                return True
            if "/api/chart/GOOG" in path:
                await delayed_fulfill(route, 260, 200, FIXTURES["canonical_alias"]["chart"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 500, 200, FIXTURES["tickers"]["MSFT"]["live_quote"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 650, 200, FIXTURES["tickers"]["MSFT"]["live_analysis"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 600, 200, FIXTURES["tickers"]["MSFT"]["historical_chart"])
                return True
            if "/api/quote/AAPL" in path:
                await delayed_fulfill(route, 60, 200, FIXTURES["tickers"]["AAPL"]["live_quote_v1"])
                return True
            if "/api/stock/AAPL" in path:
                await delayed_fulfill(route, 100, 200, FIXTURES["tickers"]["AAPL"]["live_analysis_v1"])
                return True
            if "/api/chart/AAPL" in path:
                await delayed_fulfill(route, 80, 200, FIXTURES["tickers"]["AAPL"]["historical_chart"])
                return True
        return False

    ctx, page, reqs, page_errs, cons_errs = await new_page(browser, 320, 700, handle)
    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=GOOG", wait_until="domcontentloaded")
        await wait_js(page, "document.getElementById('display-ticker')?.textContent?.trim() === 'GOOGL' && document.querySelector('#price-chart [data-stub-plot]')?.dataset?.lastDate === '2026-12-24'", 8000)
        ui_alias = await read_ui(page)
        if shot_dir:
            await page.screenshot(path=str(shot_dir / "goog_googl_alias_320.png"))

        await submit_ticker(page, "MSFT")
        await asyncio.sleep(0.08)
        await submit_ticker(page, "AAPL")
        await wait_js(page, "document.getElementById('display-ticker')?.textContent?.trim() === 'AAPL' && document.querySelector('#price-chart [data-stub-plot]')?.dataset?.lastClose === '248.1'", 8000)
        await asyncio.sleep(0.75)
        ui_switch = await read_ui(page)

        passed = (
            ui_alias["ticker"] == "GOOGL"
            and ui_alias["chartLastDate"] == "2026-12-24"
            and ui_alias["chartAsOfHidden"] is False
            and ui_switch["ticker"] == "AAPL"
            and ui_switch["price"] == "$248.60"
            and ui_switch["chartLastClose"] == "248.1"
            and not page_errs
        )
        return {"name": "canonical_alias_goog_googl_and_ticker_switch_isolation", "passed": passed, "ui_alias": ui_alias, "ui_switch": ui_switch, "page_errors": page_errs}
    finally:
        await ctx.close()


async def run_midday_pair(
    browser: Any,
    base_url: str,
    width: int,
    height: int,
    quote_payload: dict[str, Any] | None,
    analysis_payload: dict[str, Any] | None,
    quote_delay_ms: int,
    analysis_delay_ms: int,
    wait_expr: str,
    shot_path: Path | None = None,
) -> tuple[dict[str, Any], list[str]]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
            await delayed_fulfill(route, 20, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 20, 200, MIDDAY_FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/MSFT" in path:
                if quote_payload is None:
                    await delayed_fulfill(route, quote_delay_ms, 503, {"detail": "down"})
                else:
                    await delayed_fulfill(route, quote_delay_ms, 200, quote_payload)
                return True
            if "/api/stock/MSFT" in path:
                if analysis_payload is None:
                    await delayed_fulfill(route, analysis_delay_ms, 503, {"detail": "down"})
                else:
                    await delayed_fulfill(route, analysis_delay_ms, 200, analysis_payload)
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 120, 200, MIDDAY_FIXTURES["msft"]["historical_chart"])
                return True
        return False

    ctx, page, reqs, page_errs, cons_errs = await new_page(browser, width, height, handle, now_ms=MIDDAY_NOW_MS)
    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await wait_js(page, wait_expr, 8000)
        await asyncio.sleep(0.35)
        ui = await read_ui(page)
        if shot_path:
            await page.screenshot(path=str(shot_path))
        return ui, page_errs
    finally:
        await ctx.close()


async def scenario_midday_holiday_close_both_orders(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    msft = MIDDAY_FIXTURES["msft"]
    wait_expr = "document.getElementById('display-price')?.textContent?.trim() === '$432.10' && document.getElementById('market-data-status')?.dataset?.statusMode === 'last-close' && document.getElementById('market-data-status')?.textContent?.toLowerCase().includes('analytics cached')"
    ui_fwd, err_fwd = await run_midday_pair(
        browser, base_url, 1440, 900, msft["holiday_close_quote"], msft["cached_analysis_older"], 120, 480, wait_expr,
        shot_dir / "midday_holiday_close_fwd_1440.png" if shot_dir else None,
    )
    ui_inv, err_inv = await run_midday_pair(
        browser, base_url, 390, 844, msft["holiday_close_quote"], msft["cached_analysis_older"], 520, 120, wait_expr,
        shot_dir / "midday_holiday_close_inv_390.png" if shot_dir else None,
    )
    check = lambda ui: (
        ui["price"] == "$432.10"
        and ui["statusMode"] == "last-close"
        and ui["label"] == "Last Close"
        and "live" not in ui["statusText"].lower()
        and "24 Dec 2026, 16:00 UTC" in ui["statusText"]
        and "analytics cached" in ui["statusText"].lower()
        and ui["bannerHidden"] is False
        and "last close" in ui["bannerText"].lower()
        and ui["retryVisible"] is True
        and "24 Dec 2026" in ui["chartAsOfText"]
    )
    passed = check(ui_fwd) and check(ui_inv) and not err_fwd and not err_inv
    return {"name": "midday_holiday_close_both_orders_1440_390", "passed": passed, "ui_fwd": ui_fwd, "ui_inv": ui_inv, "page_errors": err_fwd + err_inv}


async def scenario_midday_missing_blank_time_both_orders(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    msft = MIDDAY_FIXTURES["msft"]
    # Quote missing/blank time + analysis blank time (320 px)
    wait_unverified = "document.getElementById('market-data-status')?.dataset?.statusMode === 'unverified' && document.getElementById('display-price')?.textContent?.trim() !== ''"
    ui_unv_fwd, e1 = await run_midday_pair(
        browser, base_url, 320, 700, msft["missing_time_quote"], msft["blank_time_analysis"], 100, 400, wait_unverified,
        shot_dir / "midday_blank_time_320.png" if shot_dir else None,
    )
    ui_unv_inv, e2 = await run_midday_pair(
        browser, base_url, 320, 700, msft["missing_time_quote"], msft["blank_time_analysis"], 400, 100, wait_unverified,
    )
    # Fresh live quote + blank-time analysis in both orders (1440 & 390)
    wait_live_unknown = "document.getElementById('display-price')?.textContent?.trim() === '$435.50' && document.getElementById('market-data-status')?.dataset?.statusMode === 'price-live-partial' && document.getElementById('market-data-status')?.textContent?.toLowerCase().includes('analytics time unknown')"
    ui_live_fwd, e3 = await run_midday_pair(
        browser, base_url, 1440, 900, msft["fresh_live_quote"], msft["blank_time_analysis"], 100, 420, wait_live_unknown,
    )
    ui_live_inv, e4 = await run_midday_pair(
        browser, base_url, 390, 844, msft["fresh_live_quote"], msft["blank_time_analysis"], 420, 100, wait_live_unknown,
    )
    passed = (
        ui_unv_fwd["statusMode"] == "unverified"
        and ui_unv_inv["statusMode"] == "unverified"
        and "live" not in ui_unv_fwd["statusText"].lower()
        and "live" not in ui_unv_inv["statusText"].lower()
        and "quote time unknown" in ui_unv_fwd["statusText"].lower()
        and "quote time unknown" in ui_unv_inv["statusText"].lower()
        and ui_unv_fwd["statusTimestamp"] == ""
        and ui_unv_inv["statusTimestamp"] == ""
        and ui_live_fwd["price"] == "$435.50"
        and ui_live_inv["price"] == "$435.50"
        and "27 Dec 2026, 11:58 UTC" in ui_live_fwd["statusText"]
        and "27 Dec 2026, 11:58 UTC" in ui_live_inv["statusText"]
        and "analytics time unknown" in ui_live_fwd["statusText"].lower()
        and "analytics time unknown" in ui_live_inv["statusText"].lower()
        and not (e1 + e2 + e3 + e4)
    )
    return {
        "name": "midday_missing_blank_time_and_live_vs_blank_both_orders",
        "passed": passed,
        "ui_unv_fwd": ui_unv_fwd,
        "ui_unv_inv": ui_unv_inv,
        "ui_live_fwd": ui_live_fwd,
        "ui_live_inv": ui_live_inv,
        "page_errors": e1 + e2 + e3 + e4,
    }


async def scenario_midday_delayed_stale_and_fresh_both_orders(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    msft = MIDDAY_FIXTURES["msft"]
    wait_delayed = "document.getElementById('display-price')?.textContent?.trim() === '$433.25' && document.getElementById('market-data-status')?.dataset?.statusMode === 'delayed' && document.getElementById('market-data-status')?.textContent?.toLowerCase().includes('analytics cached')"
    ui_del_fwd, e1 = await run_midday_pair(
        browser, base_url, 1440, 900, msft["delayed_fresh_quote"], msft["cached_analysis_older"], 100, 420, wait_delayed,
    )
    ui_del_inv, e2 = await run_midday_pair(
        browser, base_url, 390, 844, msft["delayed_fresh_quote"], msft["cached_analysis_older"], 420, 100, wait_delayed,
    )
    wait_stale = "document.getElementById('market-data-status')?.dataset?.statusMode === 'stale'"
    ui_stale, e3 = await run_midday_pair(
        browser, base_url, 390, 844, None, msft["old_stale_analysis"], 80, 120, wait_stale,
    )
    wait_fresh = "document.getElementById('market-data-status')?.dataset?.statusMode === 'live' && document.getElementById('display-price')?.textContent?.trim() === '$435.50'"
    ui_fresh, e4 = await run_midday_pair(
        browser, base_url, 1440, 900, msft["fresh_live_quote"], msft["fresh_live_analysis"], 100, 320, wait_fresh,
        shot_dir / "midday_fresh_live_1440.png" if shot_dir else None,
    )
    passed = (
        ui_del_fwd["price"] == "$433.25"
        and ui_del_inv["price"] == "$433.25"
        and ui_del_fwd["statusMode"] == "delayed"
        and ui_del_inv["statusMode"] == "delayed"
        and "live" not in ui_del_fwd["statusText"].lower()
        and "live" not in ui_del_inv["statusText"].lower()
        and "analytics cached" in ui_del_fwd["statusText"].lower()
        and "analytics cached" in ui_del_inv["statusText"].lower()
        and ui_stale["statusMode"] == "stale"
        and "live" not in ui_stale["statusText"].lower()
        and "18 Dec 2026" in ui_stale["statusText"]
        and ui_fresh["statusMode"] == "live"
        and "Live · 27 Dec 2026, 11:59 UTC" in ui_fresh["statusText"]
        and ui_fresh["bannerHidden"] is True
        and not (e1 + e2 + e3 + e4)
    )
    return {
        "name": "midday_delayed_both_orders_stale_and_fresh_live",
        "passed": passed,
        "ui_del_fwd": ui_del_fwd,
        "ui_del_inv": ui_del_inv,
        "ui_stale": ui_stale,
        "ui_fresh": ui_fresh,
        "page_errors": e1 + e2 + e3 + e4,
    }


async def run_all(executable_path: str, json_out: Path | None, shot_dir: Path | None) -> int:
    if shot_dir:
        shot_dir.mkdir(parents=True, exist_ok=True)
    server, base_url = start_static_server()
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=executable_path, headless=True)
            try:
                results = [
                    await scenario_msft_cold_parallel(browser, base_url, shot_dir),
                    await scenario_msft_inverse_race(browser, base_url, shot_dir),
                    await scenario_aapl_repeat_cache_replay(browser, base_url, shot_dir),
                    await scenario_nvda_cache_clock_stale(browser, base_url, shot_dir),
                    await scenario_uk_azn_l(browser, base_url, 320, 700, shot_dir),
                    await scenario_uk_azn_l(browser, base_url, 390, 844, shot_dir),
                    await scenario_uk_azn_l(browser, base_url, 1440, 900, shot_dir),
                    await scenario_uk_pounds_and_unconfirmed(browser, base_url),
                    await scenario_alias_switch_and_retry(browser, base_url, shot_dir),
                    await scenario_midday_holiday_close_both_orders(browser, base_url, shot_dir),
                    await scenario_midday_missing_blank_time_both_orders(browser, base_url, shot_dir),
                    await scenario_midday_delayed_stale_and_fresh_both_orders(browser, base_url, shot_dir),
                ]
            finally:
                await browser.close()
    finally:
        server.shutdown()

    passed_count = sum(1 for r in results if r["passed"])
    failed_count = len(results) - passed_count
    print(f"SW-36 FRESHNESS BROWSER SUMMARY: {passed_count}/{len(results)} passed, {failed_count} failed")
    for r in results:
        tag = "PASS" if r["passed"] else "FAIL"
        print(f"[{tag}] {r['name']}")
        if not r["passed"]:
            print("       details:", json.dumps({k: v for k, v in r.items() if k not in ("name", "passed")})[:800])

    if json_out:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "suite": "SW-36 revision freshness & SW-63 regression browser checks",
            "synthetic": True,
            "fixed_clock_utc": FIXTURES["meta"]["fixed_clock_utc"],
            "offline_substitutes": ["tailwind_stub_css", "plotly_stub_js", "intercepted_api_routes"],
            "summary": {"passed": passed_count, "failed": failed_count, "total": len(results)},
            "results": results,
        }
        json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    return 0 if failed_count == 0 else 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--executable-path", default="/usr/bin/google-chrome")
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--screenshots", type=Path, default=None)
    args = parser.parse_args()
    sys.exit(asyncio.run(run_all(args.executable_path, args.json_out, args.screenshots)))


if __name__ == "__main__":
    main()
