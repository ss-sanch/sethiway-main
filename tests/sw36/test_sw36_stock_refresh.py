#!/usr/bin/env python3
"""Offline Playwright benchmark and verification suite for SW-36 (SethiStock refresh).

All network responses and timings are synthetic/simulated local fixtures; no live
APIs, credentials, or production accounts are contacted.

External assets stubbed locally:
- cdn.tailwindcss.com (minimal utility CSS stub for layout checks only)
- cdn.plot.ly/plotly-2.27.0.min.js (trace-recording JS stub)
- sethistock-api.onrender.com, sethimacro.onrender.com, supabase.co (synthetic JSON)

Uses playwright.async_api so delayed route responses run concurrently without blocking
or cross-thread route calls.
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Awaitable, Callable

from playwright.async_api import Page, Route, async_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures" / "msft_fixtures.json"
FIXTURES = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))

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
.border-blue-100 { border-color: #dbeafe; }
.bg-blue-50 { background-color: #eff6ff; }
.bg-blue-600 { background-color: #2563eb; }
.text-blue-700 { color: #1d4ed8; }
.text-blue-800 { color: #1e40af; }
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
#error-banner { box-sizing: border-box; }
#price-chart { min-height: 220px; }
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
    window.__sw36Plots[id] = { data: JSON.parse(JSON.stringify(data || [])), layout: layout || {} };
    if (node) {
      const trace = (data && data[0]) || {};
      const ys = trace.y || trace.close || [];
      const last = ys.length ? ys[ys.length - 1] : '';
      node.innerHTML = `<div class="svg-container" data-stub-plot="${id}" data-last-close="${last}" style="width:100%;height:100%;padding:12px;box-sizing:border-box;font:600 12px sans-serif;color:#334155;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;">Stub plot: ${id} (points=${ys.length}, last=${last})</div>`;
    }
    return Promise.resolve();
  },
  react: (el, data, layout, config) => window.Plotly.newPlot(el, data, layout, config)
};
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


def start_local_server(root: Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(root))
    socketserver.TCPServer.allow_reuse_address = True
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


async def delayed_fulfill(
    route: Route,
    delay_ms: int,
    status: int,
    body: Any,
    headers: dict[str, str] | None = None,
) -> None:
    if delay_ms > 0:
        await asyncio.sleep(delay_ms / 1000.0)
    payload = body if isinstance(body, (str, bytes)) else json.dumps(body)
    hdrs = {"content-type": "application/json", "access-control-allow-origin": "*"}
    if headers:
        hdrs.update(headers)
    try:
        await route.fulfill(status=status, body=payload, headers=hdrs)
    except Exception:
        pass


class MockHarness:
    def __init__(self, handler: Callable[[Route, str, str, list[dict[str, Any]]], Awaitable[bool]]):
        self.handler = handler
        self.requests: list[dict[str, Any]] = []
        self.unexpected_hosts: list[str] = []
        self.t0 = time.monotonic()

    def reset_clock(self) -> None:
        self.t0 = time.monotonic()
        self.requests.clear()

    def count(self, path_substr: str, method: str | None = None) -> int:
        return sum(
            1
            for r in self.requests
            if path_substr in r["path"] and (method is None or r["method"] == method)
        )

    def make_router(self) -> Callable[[Route], Awaitable[None]]:
        async def _route(route: Route) -> None:
            url = route.request.url
            parsed = urllib.parse.urlparse(url)
            host = parsed.netloc
            if host.startswith("127.0.0.1:") or host.startswith("localhost:"):
                await route.continue_()
                return

            if host == "cdn.tailwindcss.com":
                await route.fulfill(
                    status=200,
                    content_type="application/javascript",
                    body=(
                        "(() => { const s = document.createElement('style'); "
                        f"s.id='sw36-tailwind-stub'; s.textContent={json.dumps(TAILWIND_STUB_CSS)}; "
                        "document.head.appendChild(s); })();"
                    ),
                )
                return

            if "cdn.plot.ly" in host:
                await route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB_JS)
                return

            if "fonts.googleapis.com" in host or "fonts.gstatic.com" in host or "cdn.jsdelivr.net" in host:
                await route.fulfill(status=200, content_type="application/javascript", body="")
                return

            path_qs = parsed.path + (f"?{parsed.query}" if parsed.query else "")
            entry = {
                "t_ms": round((time.monotonic() - self.t0) * 1000),
                "host": host,
                "path": path_qs,
                "method": route.request.method,
                "cache_header": route.request.headers.get("cache-control", ""),
            }
            self.requests.append(entry)

            handled = await self.handler(route, host, path_qs, self.requests)
            if not handled:
                self.unexpected_hosts.append(url)
                await route.abort()

        return _route


async def setup_common_stubs(route: Route, host: str, path: str) -> bool:
    if host == "sethimacro.onrender.com" and "/api/pillar-rates" in path:
        await delayed_fulfill(route, 30, 200, FIXTURES["pillar_rates"])
        return True
    if host == "sethistock-api.onrender.com":
        if "/api/telemetry/" in path:
            await delayed_fulfill(route, 5, 200, {"ok": True})
            return True
        if "/api/peers" in path:
            await delayed_fulfill(route, 40, 200, FIXTURES["peers_payload"])
            return True
        if "/api/research/" in path:
            await delayed_fulfill(route, 50, 200, FIXTURES["research_unavailable"])
            return True
        if "/api/sec/" in path:
            await delayed_fulfill(route, 60, 200, FIXTURES["sec_series_empty"])
            return True
        if "/autocomplete" in path:
            await delayed_fulfill(route, 15, 200, {"results": []})
            return True
    return False


async def wait_for_condition(page: Page, js_expr: str, timeout_ms: int = 15000, poll_ms: int = 30) -> float | None:
    deadline = time.monotonic() + (timeout_ms / 1000.0)
    while time.monotonic() < deadline:
        try:
            if await page.evaluate(js_expr):
                return time.monotonic()
        except Exception:
            pass
        await asyncio.sleep(poll_ms / 1000.0)
    return None


async def read_ui_state(page: Page) -> dict[str, Any]:
    return await page.evaluate(
        """() => {
            const chip = document.getElementById('market-data-status');
            const banner = document.getElementById('error-banner');
            const retryBtn = document.getElementById('retry-analysis-btn');
            const plot = document.querySelector('[data-stub-plot="price-chart"]');
            const dash = document.getElementById('dashboard');
            return {
                ticker: document.getElementById('display-ticker')?.textContent?.trim() || '',
                price: document.getElementById('display-price')?.textContent?.trim() || '',
                statusMode: chip?.dataset?.statusMode || '',
                statusText: chip?.textContent?.trim() || '',
                statusTimestamp: chip?.dataset?.timestamp || '',
                bannerHidden: banner ? banner.classList.contains('hidden') : true,
                bannerTitle: document.getElementById('error-title')?.textContent?.trim() || '',
                bannerMessage: document.getElementById('error-message')?.textContent?.trim() || '',
                retryVisible: retryBtn ? !retryBtn.classList.contains('hidden') : false,
                retryText: retryBtn?.textContent?.trim() || '',
                retryFocused: retryBtn ? document.activeElement === retryBtn : false,
                dashVisible: dash ? !dash.classList.contains('hidden') && dash.classList.contains('opacity-100') : false,
                chartLastClose: plot ? plot.getAttribute('data-last-close') : null,
                chartDataLast: (typeof state === 'object' && state?.chartData?.closes?.length)
                    ? state.chartData.closes[state.chartData.closes.length - 1]
                    : null,
                searchBtnText: document.getElementById('search-btn')?.textContent?.trim() || '',
                searchBtnBusy: document.getElementById('search-btn')?.getAttribute('aria-busy') || '',
                docOverflowPx: Math.round(document.documentElement.scrollWidth - window.innerWidth),
                bannerOverflowPx: banner && !banner.classList.contains('hidden')
                    ? Math.round(banner.scrollWidth - banner.clientWidth)
                    : 0,
            };
        }"""
    )


async def new_context_and_page(browser: Any, width: int, height: int, harness: MockHarness) -> tuple[Any, Page, list[str], list[str]]:
    context = await browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
    # Anchor browser clock to msft_fixtures.json live_timestamp (2026-12-24T01:55:00Z + 1 min) so fixture checks remain deterministic.
    await context.add_init_script("""
(() => {
  const fixedNow = Date.parse('2026-12-24T01:56:00Z');
  const RealDate = Date;
  class MockDate extends RealDate {
    constructor(...args) {
      if (args.length === 0) super(fixedNow);
      else super(...args);
    }
    static now() { return fixedNow; }
  }
  MockDate.parse = RealDate.parse.bind(RealDate);
  MockDate.UTC = RealDate.UTC.bind(RealDate);
  window.Date = MockDate;
})();
""")
    page = await context.new_page()
    page_errors: list[str] = []
    console_errors: list[str] = []
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error" and "Failed to load resource" not in msg.text
        else None,
    )
    await page.route("**/*", harness.make_router())
    return context, page, page_errors, console_errors


async def scenario_cold_waterfall(browser: Any, base_url: str, mode: str) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await delayed_fulfill(route, 1500, 200, [FIXTURES["msft_snapshot"]])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 3500, 200, FIXTURES["runtime_status_cold"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 250, 200, FIXTURES["msft_quote_live"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 700, 200, FIXTURES["msft_stock_live"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 400, 200, FIXTURES["msft_chart_live"])
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 1440, 900, harness)
    try:
        harness.reset_clock()
        t_start = time.monotonic()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        t_usable = await wait_for_condition(page, "document.getElementById('display-price')?.textContent?.trim() !== '--' && document.getElementById('display-price')?.textContent?.trim() !== ''", 12000)
        t_live = await wait_for_condition(page, "document.getElementById('display-price')?.textContent?.trim() === '$431.20'", 12000)
        t_full = await wait_for_condition(page, "document.getElementById('market-data-status')?.dataset?.statusMode === 'live' && document.getElementById('company-summary')?.textContent?.includes('live MSFT')", 12000)
        await asyncio.sleep(0.5)
        ui = await read_ui_state(page)
        quote_req = next((r for r in harness.requests if "/api/quote/MSFT" in r["path"]), None)
        stock_req = next((r for r in harness.requests if "/api/stock/MSFT" in r["path"]), None)
        metrics = {
            "simulated_first_usable_ms": round((t_usable - t_start) * 1000) if t_usable else None,
            "simulated_fresh_quote_ms": round((t_live - t_start) * 1000) if t_live else None,
            "simulated_full_analysis_ms": round((t_full - t_start) * 1000) if t_full else None,
            "quote_dispatch_ms": quote_req["t_ms"] if quote_req else None,
            "stock_dispatch_ms": stock_req["t_ms"] if stock_req else None,
            "runtime_status_calls": harness.count("/api/runtime/status"),
            "chart_calls": harness.count("/api/chart/MSFT"),
            "pillar_calls": harness.count("/api/pillar-rates"),
            "sec_calls": harness.count("/api/sec/MSFT"),
            "ui": ui,
            "page_errors": page_errs,
            "console_errors": cons_errs,
        }
        passed = (
            metrics["simulated_fresh_quote_ms"] is not None
            and metrics["simulated_fresh_quote_ms"] < 2000
            and metrics["quote_dispatch_ms"] is not None
            and metrics["quote_dispatch_ms"] < 800
            and ui["price"] == "$431.20"
            and ui["statusMode"] == "live"
            and ui["chartLastClose"] == "431.2"
            and not page_errs
            and not cons_errs
        )
        return {"name": "cold_waterfall_slow_snapshot_and_wake", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def scenario_wake_timeout_with_healthy_quote(browser: Any, base_url: str, mode: str) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await delayed_fulfill(route, 150, 200, [FIXTURES["msft_snapshot"]])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 9500, 200, FIXTURES["runtime_status_cold"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 350, 200, FIXTURES["msft_quote_live"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 850, 200, FIXTURES["msft_stock_live"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 450, 200, FIXTURES["msft_chart_live"])
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 1440, 900, harness)
    try:
        harness.reset_clock()
        t_start = time.monotonic()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        t_usable = await wait_for_condition(page, "document.getElementById('display-price')?.textContent?.trim() !== '--' && document.getElementById('display-price')?.textContent?.trim() !== ''", 10500)
        t_live = await wait_for_condition(page, "document.getElementById('display-price')?.textContent?.trim() === '$431.20'", 10500)
        t_full = await wait_for_condition(page, "document.getElementById('market-data-status')?.dataset?.statusMode === 'live'", 10500)
        await asyncio.sleep(0.35)
        ui = await read_ui_state(page)
        metrics = {
            "simulated_first_usable_ms": round((t_usable - t_start) * 1000) if t_usable else None,
            "simulated_fresh_quote_ms": round((t_live - t_start) * 1000) if t_live else None,
            "simulated_full_analysis_ms": round((t_full - t_start) * 1000) if t_full else None,
            "quote_calls": harness.count("/api/quote/MSFT"),
            "stock_calls": harness.count("/api/stock/MSFT"),
            "chart_calls": harness.count("/api/chart/MSFT"),
            "runtime_status_calls": harness.count("/api/runtime/status"),
            "ui": ui,
            "page_errors": page_errs,
            "console_errors": cons_errs,
        }
        passed = (
            metrics["simulated_fresh_quote_ms"] is not None
            and metrics["simulated_fresh_quote_ms"] < 2500
            and metrics["quote_calls"] == 1
            and metrics["stock_calls"] == 1
            and metrics["chart_calls"] == 1
            and ui["statusMode"] == "live"
            and ui["bannerHidden"] is True
            and ui["chartLastClose"] == "431.2"
        )
        return {"name": "wake_probe_timeout_does_not_block_live_quote", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def scenario_retry_after_timeout_and_stale_chart(browser: Any, base_url: str, mode: str, screenshot_dir: Path | None) -> dict[str, Any]:
    attempt = {"phase": 1}

    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            delay = 120 if attempt["phase"] == 1 else 1400
            await delayed_fulfill(route, delay, 200, [FIXTURES["msft_snapshot"]])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                if attempt["phase"] == 1:
                    await delayed_fulfill(route, 80, 503, {"detail": "Service unavailable"})
                else:
                    await delayed_fulfill(route, 9500, 200, FIXTURES["runtime_status_cold"])
                return True
            if "/api/quote/MSFT" in path:
                if attempt["phase"] == 1:
                    await delayed_fulfill(route, 100, 503, {"detail": "Outage"})
                else:
                    await delayed_fulfill(route, 250, 200, FIXTURES["msft_quote_live"])
                return True
            if "/api/stock/MSFT" in path:
                if attempt["phase"] == 1:
                    await delayed_fulfill(route, 120, 503, {"detail": "Outage"})
                else:
                    await delayed_fulfill(route, 650, 200, FIXTURES["msft_stock_live"])
                return True
            if "/api/chart/MSFT" in path:
                if attempt["phase"] == 1:
                    await delayed_fulfill(route, 100, 503, {"detail": "Outage"})
                else:
                    await delayed_fulfill(route, 350, 200, FIXTURES["msft_chart_live"])
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 390, 844, harness)
    try:
        harness.reset_clock()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await wait_for_condition(page, "document.getElementById('retry-analysis-btn') && !document.getElementById('error-banner').classList.contains('hidden')", 12000)
        await asyncio.sleep(0.35)
        ui_outage = await read_ui_state(page)
        outage_counts = {
            "runtime_status": harness.count("/api/runtime/status"),
            "quote": harness.count("/api/quote/MSFT"),
            "stock": harness.count("/api/stock/MSFT"),
            "chart": harness.count("/api/chart/MSFT"),
        }
        if screenshot_dir:
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            await page.screenshot(path=str(screenshot_dir / f"sw36-{mode}-390-outage-cached.png"), full_page=False)

        attempt["phase"] = 2
        harness.reset_clock()
        t_retry = time.monotonic()
        await page.focus("#retry-analysis-btn")
        await page.keyboard.press("Enter")
        t_retry_live = await wait_for_condition(page, "document.getElementById('display-price')?.textContent?.trim() === '$431.20'", 10500)
        t_retry_full = await wait_for_condition(page, "document.getElementById('market-data-status')?.dataset?.statusMode === 'live'", 10500)
        await asyncio.sleep(0.4)
        ui_recovered = await read_ui_state(page)
        retry_counts = {
            "runtime_status": harness.count("/api/runtime/status"),
            "quote": harness.count("/api/quote/MSFT"),
            "stock": harness.count("/api/stock/MSFT"),
            "chart": harness.count("/api/chart/MSFT"),
            "pillar_rates": harness.count("/api/pillar-rates"),
        }
        if screenshot_dir:
            await page.screenshot(path=str(screenshot_dir / f"sw36-{mode}-390-recovered-live.png"), full_page=False)

        metrics = {
            "outage_ui": ui_outage,
            "outage_counts": outage_counts,
            "retry_simulated_fresh_quote_ms": round((t_retry_live - t_retry) * 1000) if t_retry_live else None,
            "retry_simulated_full_ms": round((t_retry_full - t_retry) * 1000) if t_retry_full else None,
            "retry_counts": retry_counts,
            "recovered_ui": ui_recovered,
            "page_errors": page_errs,
            "console_errors": cons_errs,
        }
        passed = (
            ui_outage["statusMode"] == "cached-fallback"
            and "20 Dec 2026" in ui_outage["statusText"]
            and ui_outage["statusTimestamp"] == "2026-12-20T10:30:00Z"
            and ui_outage["bannerHidden"] is False
            and ui_outage["retryVisible"] is True
            and ui_outage["price"] == "$408.50"
            and metrics["retry_simulated_fresh_quote_ms"] is not None
            and metrics["retry_simulated_fresh_quote_ms"] < 2500
            and retry_counts["quote"] == 1
            and retry_counts["stock"] == 1
            and retry_counts["chart"] == 1
            and retry_counts["runtime_status"] == 0
            and ui_recovered["statusMode"] == "live"
            and ui_recovered["price"] == "$431.20"
            and ui_recovered["statusTimestamp"] == "2026-12-24T01:55:00Z"
            and ui_recovered["bannerHidden"] is True
            and ui_recovered["chartLastClose"] == "431.2"
            and not page_errs
            and not cons_errs
        )
        return {"name": "outage_preserves_cached_and_retry_recovers_live_chart", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def scenario_warm_snapshot_chart_refresh(browser: Any, base_url: str, mode: str) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await delayed_fulfill(route, 80, 200, [FIXTURES["msft_snapshot"]])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 120, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 180, 200, FIXTURES["msft_quote_live"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 420, 200, FIXTURES["msft_stock_live"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 260, 200, FIXTURES["msft_chart_live"])
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 1440, 900, harness)
    try:
        harness.reset_clock()
        t_start = time.monotonic()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        t_usable = await wait_for_condition(page, "document.getElementById('display-price')?.textContent?.trim() !== '--' && document.getElementById('display-price')?.textContent?.trim() !== ''", 8000)
        t_live = await wait_for_condition(page, "document.getElementById('display-price')?.textContent?.trim() === '$431.20'", 8000)
        t_full = await wait_for_condition(page, "document.getElementById('market-data-status')?.dataset?.statusMode === 'live'", 8000)
        await asyncio.sleep(0.5)
        ui = await read_ui_state(page)
        metrics = {
            "simulated_first_usable_ms": round((t_usable - t_start) * 1000) if t_usable else None,
            "simulated_fresh_quote_ms": round((t_live - t_start) * 1000) if t_live else None,
            "simulated_full_analysis_ms": round((t_full - t_start) * 1000) if t_full else None,
            "chart_calls": harness.count("/api/chart/MSFT"),
            "pillar_calls": harness.count("/api/pillar-rates"),
            "sec_calls": harness.count("/api/sec/MSFT"),
            "quote_calls": harness.count("/api/quote/MSFT"),
            "stock_calls": harness.count("/api/stock/MSFT"),
            "ui": ui,
            "page_errors": page_errs,
            "console_errors": cons_errs,
        }
        passed = (
            metrics["chart_calls"] == 1
            and ui["chartLastClose"] == "431.2"
            and metrics["pillar_calls"] == 1
            and metrics["sec_calls"] == 1
            and ui["statusMode"] == "live"
            and not page_errs
            and not cons_errs
        )
        return {"name": "warm_snapshot_chart_replaced_and_no_duplicates", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def scenario_stock_500_quote_succeeds(browser: Any, base_url: str, mode: str) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await delayed_fulfill(route, 80, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 60, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 600, 200, FIXTURES["msft_quote_live"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 180, 500, {"detail": "Internal error"})
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 250, 200, FIXTURES["msft_chart_live"])
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 320, 700, harness)
    try:
        harness.reset_clock()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await wait_for_condition(page, "!document.getElementById('error-banner').classList.contains('hidden')", 8000)
        await asyncio.sleep(0.75)
        ui = await read_ui_state(page)
        metrics = {"ui": ui, "page_errors": page_errs, "console_errors": cons_errs}
        passed = (
            ui["price"] == "$431.20"
            and ui["statusMode"] == "price-live-partial"
            and ui["statusTimestamp"] == "2026-12-24T01:55:00Z"
            and ui["bannerHidden"] is False
            and ui["retryVisible"] is True
            and not page_errs
            and not cons_errs
        )
        return {"name": "stock_500_preserves_inflight_live_quote", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def scenario_races_late_snapshot_and_cached_stock(browser: Any, base_url: str, mode: str) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await delayed_fulfill(route, 700, 200, [FIXTURES["msft_snapshot"]])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 50, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 100, 200, FIXTURES["msft_quote_live"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 400, 200, FIXTURES["msft_stock_cached_flag"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 180, 200, FIXTURES["msft_chart_live"])
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 1440, 900, harness)
    try:
        harness.reset_clock()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await wait_for_condition(page, "document.getElementById('company-summary')?.textContent?.includes('is_cached=true')", 8000)
        await asyncio.sleep(0.55)
        ui = await read_ui_state(page)
        metrics = {"ui": ui, "page_errors": page_errs, "console_errors": cons_errs}
        passed = (
            ui["price"] == "$431.20"
            and ui["statusMode"] in ("price-live-partial", "live")
            and "24 Dec 2026" in ui["statusText"]
            and ui["chartLastClose"] == "431.2"
            and not page_errs
            and not cons_errs
        )
        return {"name": "late_snapshot_and_cached_stock_do_not_clobber_live_quote", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def scenario_chart_failure_no_duplicate_and_outage_no_snapshot(browser: Any, base_url: str, mode: str, screenshot_dir: Path | None) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await delayed_fulfill(route, 60, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 40, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 80, 200, FIXTURES["msft_quote_live"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 200, 200, FIXTURES["msft_stock_live"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 90, 500, {"detail": "Chart outage"})
                return True
            if "/api/quote/FAILCO" in path or "/api/stock/FAILCO" in path or "/api/chart/FAILCO" in path:
                await delayed_fulfill(route, 80, 503, {"detail": "Down"})
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 320, 700, harness)
    try:
        harness.reset_clock()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await wait_for_condition(page, "document.getElementById('market-data-status')?.dataset?.statusMode === 'live'", 8000)
        await asyncio.sleep(0.55)
        chart_calls = harness.count("/api/chart/MSFT")
        ui_chart_fail = await read_ui_state(page)

        harness.reset_clock()
        await page.fill("#ticker-input", "FAILCO")
        await page.press("#ticker-input", "Enter")
        await wait_for_condition(page, "!document.getElementById('error-banner').classList.contains('hidden')", 8000)
        await asyncio.sleep(0.2)
        await page.click("#retry-analysis-btn")
        await wait_for_condition(page, "!document.getElementById('error-banner').classList.contains('hidden')", 8000)
        await asyncio.sleep(0.25)
        ui_failco = await read_ui_state(page)
        if screenshot_dir:
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            await page.screenshot(path=str(screenshot_dir / f"sw36-{mode}-320-failco-error.png"), full_page=False)

        metrics = {
            "msft_chart_calls_on_500": chart_calls,
            "ui_chart_fail": ui_chart_fail,
            "failco_ui": ui_failco,
            "page_errors": page_errs,
            "console_errors": cons_errs,
        }
        passed = (
            chart_calls == 1
            and ui_failco["bannerHidden"] is False
            and ui_failco["retryVisible"] is True
            and ui_failco["retryText"] == "Retry FAILCO"
            and ui_failco["retryFocused"] is True
            and ui_failco["bannerOverflowPx"] <= 1
            and not page_errs
            and not cons_errs
        )
        return {"name": "chart_500_single_request_and_no_snapshot_outage_retry_focus", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def scenario_ticker_switch_race(browser: Any, base_url: str, mode: str, screenshot_dir: Path | None) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            if "eq.MSFT" in path:
                await delayed_fulfill(route, 1200, 200, [FIXTURES["msft_snapshot"]])
            else:
                await delayed_fulfill(route, 40, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 40, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 1400, 200, FIXTURES["msft_quote_live"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 1600, 200, FIXTURES["msft_stock_live"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 1500, 200, FIXTURES["msft_chart_live"])
                return True
            if "/api/quote/AAPL" in path:
                await delayed_fulfill(route, 100, 200, FIXTURES["aapl_quote_live"])
                return True
            if "/api/stock/AAPL" in path:
                await delayed_fulfill(route, 220, 200, FIXTURES["aapl_stock_live"])
                return True
            if "/api/chart/AAPL" in path:
                await delayed_fulfill(route, 150, 200, FIXTURES["aapl_chart_live"])
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 1440, 900, harness)
    try:
        harness.reset_clock()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await asyncio.sleep(0.12)
        await page.fill("#ticker-input", "AAPL")
        await page.press("#ticker-input", "Enter")
        await wait_for_condition(page, "document.getElementById('display-ticker')?.textContent?.trim() === 'AAPL' && document.getElementById('market-data-status')?.dataset?.statusMode === 'live'", 8000)
        await asyncio.sleep(1.8)
        ui = await read_ui_state(page)
        if screenshot_dir:
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            await page.screenshot(path=str(screenshot_dir / f"sw36-{mode}-1440-aapl-live.png"), full_page=False)
        metrics = {"ui": ui, "page_errors": page_errs, "console_errors": cons_errs}
        passed = (
            ui["ticker"] == "AAPL"
            and ui["price"] == "$248.60"
            and ui["statusMode"] == "live"
            and ui["chartLastClose"] == "248.6"
            and not page_errs
            and not cons_errs
        )
        return {"name": "ticker_switch_msft_to_aapl_blocks_late_msft", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def scenario_stability_cache_rejects_is_cached(browser: Any, base_url: str, mode: str) -> dict[str, Any]:
    stock_hits = {"n": 0}
    quote_hits = {"n": 0}

    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await delayed_fulfill(route, 20, 200, [])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 20, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/MSFT" in path:
                quote_hits["n"] += 1
                payload = FIXTURES["msft_quote_cached"] if quote_hits["n"] == 1 else FIXTURES["msft_quote_live"]
                await delayed_fulfill(route, 40, 200, payload)
                return True
            if "/api/stock/MSFT" in path:
                stock_hits["n"] += 1
                payload = FIXTURES["msft_stock_cached_flag"] if stock_hits["n"] == 1 else FIXTURES["msft_stock_live"]
                await delayed_fulfill(route, 80, 200, payload)
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 60, 200, FIXTURES["msft_chart_live"])
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 1440, 900, harness)
    try:
        harness.reset_clock()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await wait_for_condition(page, "document.getElementById('company-summary')?.textContent?.includes('is_cached=true')", 8000)
        await asyncio.sleep(0.35)
        ui_first = await read_ui_state(page)
        await page.fill("#ticker-input", "MSFT")
        await page.press("#ticker-input", "Enter")
        await wait_for_condition(page, "document.getElementById('company-summary')?.textContent?.includes('live MSFT')", 8000)
        await asyncio.sleep(0.3)
        ui_second = await read_ui_state(page)
        metrics = {
            "stock_hits": stock_hits["n"],
            "ui_first": ui_first,
            "ui_second": ui_second,
            "page_errors": page_errs,
            "console_errors": cons_errs,
        }
        passed = (
            stock_hits["n"] >= 2
            and ui_first["statusMode"] == "cached-complete"
            and ui_second["statusMode"] == "live"
            and ui_second["price"] == "$431.20"
            and not page_errs
            and not cons_errs
        )
        return {"name": "repeat_analysis_cache_skips_is_cached_stock_payload", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def scenario_analysis_timeout_budget(browser: Any, base_url: str, mode: str) -> dict[str, Any]:
    async def handle(route: Route, host: str, path: str, reqs: list[dict[str, Any]]) -> bool:
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await delayed_fulfill(route, 80, 200, [FIXTURES["msft_snapshot"]])
            return True
        if host == "sethistock-api.onrender.com":
            if "/api/runtime/status" in path:
                await delayed_fulfill(route, 60, 200, FIXTURES["runtime_status_warm"])
                return True
            if "/api/quote/MSFT" in path:
                await delayed_fulfill(route, 10000, 200, FIXTURES["msft_quote_live"])
                return True
            if "/api/stock/MSFT" in path:
                await delayed_fulfill(route, 15000, 200, FIXTURES["msft_stock_live"])
                return True
            if "/api/chart/MSFT" in path:
                await delayed_fulfill(route, 10000, 200, FIXTURES["msft_chart_live"])
                return True
        return await setup_common_stubs(route, host, path)

    harness = MockHarness(handle)
    ctx, page, page_errs, cons_errs = await new_context_and_page(browser, 1440, 900, harness)
    try:
        harness.reset_clock()
        t_start = time.monotonic()
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        t_err = await wait_for_condition(page, "!document.getElementById('error-banner').classList.contains('hidden')", 15500)
        ui = await read_ui_state(page)
        elapsed_ms = round((t_err - t_start) * 1000) if t_err else None
        metrics = {
            "simulated_timeout_elapsed_ms": elapsed_ms,
            "ui": ui,
            "page_errors": page_errs,
            "console_errors": cons_errs,
        }
        passed = (
            elapsed_ms is not None
            and 11500 <= elapsed_ms <= 13500
            and ui["statusMode"] == "cached-fallback"
            and "20 Dec 2026" in ui["statusText"]
            and "timed out" in ui["bannerMessage"].lower()
            and not page_errs
            and not cons_errs
        )
        return {"name": "analysis_timeout_keeps_12s_budget_and_cached_warning", "passed": passed, "metrics": metrics}
    finally:
        await ctx.close()


async def run_all(args: argparse.Namespace) -> int:
    screenshot_dir = Path(args.screenshot_dir) if args.screenshot_dir else None
    server, port = start_local_server(REPO_ROOT)
    base_url = f"http://127.0.0.1:{port}"
    results: list[dict[str, Any]] = []

    try:
        async with async_playwright() as p:
            launch_kwargs: dict[str, Any] = {"headless": True}
            if args.executable_path and os.path.exists(args.executable_path):
                launch_kwargs["executable_path"] = args.executable_path
            browser = await p.chromium.launch(**launch_kwargs)
            try:
                results.append(await scenario_cold_waterfall(browser, base_url, args.mode))
                results.append(await scenario_wake_timeout_with_healthy_quote(browser, base_url, args.mode))
                results.append(await scenario_retry_after_timeout_and_stale_chart(browser, base_url, args.mode, screenshot_dir))
                results.append(await scenario_warm_snapshot_chart_refresh(browser, base_url, args.mode))
                results.append(await scenario_stock_500_quote_succeeds(browser, base_url, args.mode))
                results.append(await scenario_races_late_snapshot_and_cached_stock(browser, base_url, args.mode))
                results.append(await scenario_chart_failure_no_duplicate_and_outage_no_snapshot(browser, base_url, args.mode, screenshot_dir))
                results.append(await scenario_ticker_switch_race(browser, base_url, args.mode, screenshot_dir))
                results.append(await scenario_stability_cache_rejects_is_cached(browser, base_url, args.mode))
                results.append(await scenario_analysis_timeout_budget(browser, base_url, args.mode))
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()

    passed_count = sum(1 for r in results if r["passed"])
    failed_count = len(results) - passed_count

    print(f"SW-36 MODE={args.mode.upper()} SUMMARY: {passed_count}/{len(results)} passed, {failed_count} failed", flush=True)
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"[{status}] {r['name']}", flush=True)
        m = r["metrics"]
        if "simulated_fresh_quote_ms" in m:
            print(
                f"       first_usable={m.get('simulated_first_usable_ms')}ms "
                f"fresh_quote={m.get('simulated_fresh_quote_ms')}ms "
                f"full={m.get('simulated_full_analysis_ms')}ms "
                f"q_disp={m.get('quote_dispatch_ms')}ms "
                f"chart_calls={m.get('chart_calls')} pillar_calls={m.get('pillar_calls')} sec_calls={m.get('sec_calls')}",
                flush=True,
            )
        if "retry_simulated_fresh_quote_ms" in m:
            print(
                f"       retry_fresh_quote={m.get('retry_simulated_fresh_quote_ms')}ms "
                f"retry_full={m.get('retry_simulated_full_ms')}ms "
                f"outage_counts={m.get('outage_counts')} "
                f"retry_counts={m.get('retry_counts')}",
                flush=True,
            )
        if not r["passed"]:
            print(f"       metrics={json.dumps(m)}", flush=True)

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(
                {
                    "mode": args.mode,
                    "simulated_timings": True,
                    "passed": passed_count,
                    "failed": failed_count,
                    "total": len(results),
                    "results": results,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    if args.mode == "verify" and failed_count > 0:
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "verify"], required=True)
    parser.add_argument("--executable-path", default="/usr/bin/google-chrome")
    parser.add_argument("--json-out", default="")
    parser.add_argument("--screenshot-dir", default="")
    args = parser.parse_args()
    return asyncio.run(run_all(args))


if __name__ == "__main__":
    sys.exit(main())
