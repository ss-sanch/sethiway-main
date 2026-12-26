#!/usr/bin/env python3
"""SW-63 independent offline Playwright Chromium audit for submitted SW-36.

Loads exact git blobs straight from:
- SW-36 head: d8c605dfcfa6859db9e18ec3a4e01db0f81af0bd
- Current main: fdabe2de594db3ba6095fb84b1d073258c5cca7e

No app files are modified or copied into this branch.
All network requests are intercepted locally with synthetic fixtures and offline
stubs for Tailwind CSS and Plotly 2.27.0. Fixed clock: 2026-12-26T14:00:00Z.
"""

from __future__ import annotations

import argparse
import asyncio
import http.server
import json
import mimetypes
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Awaitable, Callable

from playwright.async_api import Page, Route, async_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures" / "stock_freshness_fixtures.json"
FIXTURES = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))

SW36_SHA = "d8c605dfcfa6859db9e18ec3a4e01db0f81af0bd"
MAIN_SHA = "fdabe2de594db3ba6095fb84b1d073258c5cca7e"
FIXED_NOW_ISO = FIXTURES["meta"]["fixed_clock_utc"]
FIXED_NOW_MS = 1798293600000  # 2026-12-26T14:00:00Z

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
.text-green-600 { color: #16a34a; }
.text-green-500 { color: #22c55e; }
.bg-green-500 { background-color: #22c55e; }
.text-red-600 { color: #dc2626; }
.bg-red-500 { background-color: #ef4444; }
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

TAILWIND_STUB_JS = f"""
(() => {{
  const style = document.createElement('style');
  style.id = 'sw63-tailwind-stub';
  style.textContent = {json.dumps(TAILWIND_STUB_CSS)};
  (document.head || document.documentElement).appendChild(style);
}})();
"""

PLOTLY_STUB_JS = """
window.__sw63Plots = {};
window.Plotly = {
  Plots: { resize: () => Promise.resolve() },
  purge: (el) => {
    const node = typeof el === 'string' ? document.getElementById(el) : el;
    if (node) node.innerHTML = '';
  },
  newPlot: (el, data, layout, config) => {
    const node = typeof el === 'string' ? document.getElementById(el) : el;
    const id = node ? node.id : String(el);
    window.__sw63Plots[id] = { data: JSON.parse(JSON.stringify(data || [])), layout: layout || {} };
    if (node) {
      const trace = (data && data[0]) || {};
      const xs = trace.x || [];
      const ys = trace.y || trace.close || [];
      const lastDate = xs.length ? xs[xs.length - 1] : '';
      const lastVal = ys.length ? ys[ys.length - 1] : '';
      node.innerHTML = `<div class="svg-container" data-stub-plot="${id}" data-last-date="${lastDate}" data-last-close="${lastVal}" style="width:100%;height:100%;padding:12px;box-sizing:border-box;font:600 12px sans-serif;color:#334155;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;">Stub plot: ${id} (points=${ys.length}, last=${lastVal} on ${lastDate})</div>`;
    }
    return Promise.resolve();
  },
  react: (el, data, layout, config) => window.Plotly.newPlot(el, data, layout, config)
};
"""

FIXED_CLOCK_INIT_JS = f"""
(() => {{
  const fixedNow = {FIXED_NOW_MS};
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


def create_git_server() -> tuple[socketserver.TCPServer, str]:
    blob_cache: dict[tuple[str, str], bytes | None] = {}
    lock = threading.Lock()

    def read_blob(ref: str, rel_path: str) -> bytes | None:
        key = (ref, rel_path)
        with lock:
            if key in blob_cache:
                return blob_cache[key]
        proc = subprocess.run(
            ["git", "show", f"{ref}:{rel_path}"],
            cwd=REPO_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        data = proc.stdout if proc.returncode == 0 else None
        with lock:
            blob_cache[key] = data
        return data

    class GitRefHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            parts = parsed.path.lstrip("/").split("/", 1)
            if len(parts) != 2 or parts[0] not in (SW36_SHA, MAIN_SHA):
                self.send_response(404)
                self.end_headers()
                return
            ref, rel_path = parts[0], parts[1] or "sethistock.html"
            if ".." in rel_path.split("/"):
                self.send_response(403)
                self.end_headers()
                return
            data = read_blob(ref, rel_path)
            if data is None:
                self.send_response(404)
                self.end_headers()
                return
            ctype, _ = mimetypes.guess_type(rel_path)
            if rel_path.endswith(".js"):
                ctype = "application/javascript; charset=utf-8"
            elif rel_path.endswith(".css"):
                ctype = "text/css; charset=utf-8"
            elif rel_path.endswith(".html"):
                ctype = "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    class ReusableServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True

    server = ReusableServer(("127.0.0.1", 0), GitRefHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def classify_route(url: str) -> tuple[str, str]:
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    p = parsed.path
    if host == "sethistock-api.onrender.com":
        if p == "/api/runtime/status":
            return host, "runtime_status"
        if p.startswith("/api/quote/"):
            return host, "quote"
        if p.startswith("/api/stock/"):
            return host, "stock"
        if p.startswith("/api/chart/"):
            return host, "chart"
        if p.startswith("/api/peers"):
            return host, "peers"
        if p.startswith("/api/research/"):
            return host, "research"
        if p.startswith("/api/sec/"):
            return host, "sec_series"
        if p.startswith("/api/telemetry/"):
            return host, "telemetry"
        return host, "other_api"
    if host == "sethimacro.onrender.com":
        return host, "pillar_rates"
    if "supabase.co" in host:
        return host, "snapshot"
    return host, "external"


async def cancellable_sleep(close_event: asyncio.Event, seconds: float) -> bool:
    """Sleep up to `seconds`; return True if cancelled early because page closed."""
    try:
        await asyncio.wait_for(close_event.wait(), timeout=seconds)
        return True
    except asyncio.TimeoutError:
        return False


async def fulfil_json(route: Route, payload: Any, status: int = 200) -> None:
    try:
        await route.fulfill(
            status=status,
            content_type="application/json",
            body=json.dumps(payload),
        )
    except Exception:
        pass


async def attach_routes(
    page: Page,
    handler: Callable[[Route, str, str, dict[str, Any]], Awaitable[None]],
    start_ref: list[float],
    trace: list[dict[str, Any]],
    blocked_external: list[str],
) -> None:
    async def on_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""

        if host in ("127.0.0.1", "localhost"):
            await route.continue_()
            return
        if "cdn.tailwindcss.com" in url:
            await route.fulfill(status=200, content_type="application/javascript", body=TAILWIND_STUB_JS)
            return
        if "cdn.plot.ly" in url:
            await route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB_JS)
            return
        if "fonts.googleapis.com" in url or "fonts.gstatic.com" in url or "cdn.jsdelivr.net" in url:
            await route.fulfill(status=200, content_type="text/css" if "fonts" in url else "application/javascript", body="")
            return

        provider_host, group = classify_route(url)
        if group == "external":
            blocked_external.append(url)
            await route.abort()
            return

        dispatch_ms = round((time.monotonic() - start_ref[0]) * 1000)
        entry: dict[str, Any] = {
            "provider_host": provider_host,
            "route_group": group,
            "method": route.request.method,
            "path": parsed.path + (f"?{parsed.query}" if parsed.query else ""),
            "cache_header": route.request.headers.get("cache-control", ""),
            "dispatch_ms": dispatch_ms,
            "done_ms": None,
            "duration_ms": None,
            "status": None,
            "aborted": False,
        }
        trace.append(entry)
        if group == "telemetry":
            entry["status"] = 200
            entry["done_ms"] = dispatch_ms
            entry["duration_ms"] = 0
            await fulfil_json(route, {"ok": True})
            return
        if group == "sec_series":
            entry["status"] = 200
            entry["done_ms"] = dispatch_ms
            entry["duration_ms"] = 0
            await fulfil_json(route, {"series": [], "periods": []})
            return

        try:
            await handler(route, group, url, entry)
        except Exception:
            entry["aborted"] = True
        finally:
            done_ms = round((time.monotonic() - start_ref[0]) * 1000)
            entry["done_ms"] = done_ms
            entry["duration_ms"] = max(0, done_ms - dispatch_ms)

    await page.route("**/*", on_route)


async def snapshot_dom(page: Page) -> dict[str, Any]:
    return await page.evaluate(
        """() => {
          const text = (id) => {
            const el = document.getElementById(id);
            return el ? el.textContent.trim() : '';
          };
          const status = document.getElementById('market-data-status');
          const banner = document.getElementById('error-banner');
          const retry = document.getElementById('retry-analysis-btn');
          const plot = document.querySelector('#price-chart [data-stub-plot="price-chart"]');
          const pill = document.getElementById('period-pct-pill');
          const btn = document.getElementById('search-btn');
          return {
            ticker: text('display-ticker'),
            price: text('display-price'),
            change: text('display-change'),
            pct: text('display-pct'),
            epsPair: text('stat-eps-pair'),
            marketDataLabel: text('market-data-label'),
            statusMode: status ? (status.dataset.statusMode || '') : '',
            statusText: status ? status.textContent.trim() : '',
            statusHidden: status ? status.classList.contains('hidden') : true,
            statusTimestamp: status ? (status.dataset.timestamp || '') : '',
            bannerVisible: banner ? !banner.classList.contains('hidden') : false,
            bannerTitle: text('error-title'),
            bannerMessage: text('error-message'),
            retryVisible: retry ? !retry.classList.contains('hidden') : false,
            retryText: retry ? retry.textContent.trim() : '',
            retryFocused: retry ? document.activeElement === retry : false,
            searchBtnText: btn ? btn.textContent.trim() : '',
            searchBtnDisabled: btn ? Boolean(btn.disabled) : false,
            periodPillText: pill && !pill.classList.contains('hidden') ? pill.textContent.trim() : '',
            chartLastDate: plot ? (plot.dataset.lastDate || '') : '',
            chartLastClose: plot ? (plot.dataset.lastClose || '') : '',
            peerTableFirstPrice: (() => {
              const rows = Array.from(document.querySelectorAll('#peer-table-body tr'));
              const priceRow = rows.find(r => r.textContent.includes('Current Price'));
              return priceRow ? priceRow.textContent.replace(/\\s+/g, ' ').trim() : '';
            })(),
            docOverflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
            bannerOverflowPx: banner && !banner.classList.contains('hidden')
              ? Math.max(0, Math.round(banner.getBoundingClientRect().right - window.innerWidth))
              : 0
          };
        }"""
    )


async def submit_ticker(page: Page, ticker: str, start_ref: list[float]) -> None:
    await page.fill("#ticker-input", ticker)
    start_ref[0] = time.monotonic()
    await page.click("#search-btn")


async def wait_settle(page: Page, timeout_s: float = 6.0) -> None:
    # Give submit handler a brief tick to set aria-busy="true".
    await asyncio.sleep(0.08)
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        busy = await page.evaluate(
            """() => {
              const b = document.getElementById('search-btn');
              return Boolean(b && b.getAttribute('aria-busy') === 'true');
            }"""
        )
        if not busy:
            await asyncio.sleep(0.25)
            return
        await asyncio.sleep(0.08)


async def open_page(browser: Any, base_url: str, ref: str, width: int, height: int) -> tuple[Any, Page, list[str], list[str]]:
    context = await browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
    page = await context.new_page()
    await page.add_init_script(FIXED_CLOCK_INIT_JS)
    page_errors: list[str] = []
    console_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    return context, page, page_errors, console_errors


async def maybe_shot(page: Page, shot_dir: Path | None, name: str) -> None:
    if shot_dir is not None:
        shot_dir.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=str(shot_dir / f"{name}.png"), full_page=False)


def summarise_routes(trace: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    hosts: set[str] = set()
    for t in trace:
        counts[t["route_group"]] = counts.get(t["route_group"], 0) + 1
        hosts.add(t["provider_host"])
    return {"counts": counts, "provider_hosts": sorted(hosts), "calls": trace}


async def scenario_msft_cold_parallel(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    ctx, page, page_errors, console_errors = await open_page(browser, base_url, SW36_SHA, 1440, 900)
    start_ref = [time.monotonic()]
    trace: list[dict[str, Any]] = []
    blocked: list[str] = []
    close_event = asyncio.Event()

    async def handler(route: Route, group: str, url: str, entry: dict[str, Any]) -> None:
        if group == "runtime_status":
            if await cancellable_sleep(close_event, 9.5):
                entry["aborted"] = True
                return
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["runtime_status_warm"])
        elif group == "snapshot":
            await asyncio.sleep(1.2)
            entry["status"] = 200
            await fulfil_json(route, [FIXTURES["tickers"]["MSFT"]["snapshot"]])
        elif group == "quote":
            await asyncio.sleep(0.18)
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["live_quote"])
        elif group == "chart":
            await asyncio.sleep(0.32)
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["historical_chart"])
        elif group == "stock":
            await asyncio.sleep(0.65)
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["cached_analysis"])
        elif group == "peers":
            entry["status"] = 200
            await fulfil_json(route, {"results": []})
        elif group == "pillar_rates":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["pillar_rates"])
        elif group == "research":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["research"])

    try:
        await attach_routes(page, handler, start_ref, trace, blocked)
        await page.goto(f"{base_url}/{SW36_SHA}/sethistock.html", wait_until="domcontentloaded")
        await asyncio.sleep(0.2)
        await submit_ticker(page, "MSFT", start_ref)
        await wait_settle(page, 4.0)
        await asyncio.sleep(0.8)
        dom = await snapshot_dom(page)
        await maybe_shot(page, shot_dir, "msft_cold_parallel_1440")
        q_call = next((c for c in trace if c["route_group"] == "quote"), None)
        s_call = next((c for c in trace if c["route_group"] == "stock"), None)
        c_call = next((c for c in trace if c["route_group"] == "chart"), None)
        pass_parallel = (
            q_call is not None
            and q_call["dispatch_ms"] < 400
            and dom["price"] == "$432.10"
            and dom["statusMode"] == "price-live-partial"
            and dom["chartLastDate"] == "2026-12-24"
            and dom["chartLastClose"] == "430.5"
            and dom["bannerVisible"]
            and not blocked
            and not page_errors
        )
        return {
            "id": "msft_cold_parallel_live_vs_historical_chart",
            "ticker": "MSFT",
            "viewport": "1440x900",
            "classification": "VERIFIED_PASS" if pass_parallel else "UNEXPECTED_FAIL",
            "note": "SW-36 dispatches quote/stock/chart in parallel and preserves live quote $432.10 over cached analysis $408.50. Observational gap: historical chart close (430.5 on 2026-12-24) and period pill carry no close-date caption.",
            "dom": dom,
            "timings": {
                "quote_dispatch_ms": q_call["dispatch_ms"] if q_call else None,
                "quote_done_ms": q_call["done_ms"] if q_call else None,
                "stock_done_ms": s_call["done_ms"] if s_call else None,
                "chart_done_ms": c_call["done_ms"] if c_call else None,
            },
            "page_errors": page_errors,
            "console_errors": console_errors,
            "routes": summarise_routes(trace),
        }
    finally:
        close_event.set()
        await ctx.close()


async def scenario_msft_inverse_race(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    ctx, page, page_errors, console_errors = await open_page(browser, base_url, SW36_SHA, 1440, 900)
    start_ref = [time.monotonic()]
    trace: list[dict[str, Any]] = []
    blocked: list[str] = []

    async def handler(route: Route, group: str, url: str, entry: dict[str, Any]) -> None:
        if group == "runtime_status":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["runtime_status_warm"])
        elif group == "snapshot":
            entry["status"] = 200
            await fulfil_json(route, [])
        elif group == "stock":
            await asyncio.sleep(0.15)
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["cached_analysis"])
        elif group == "quote":
            await asyncio.sleep(0.55)
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["live_quote"])
        elif group == "chart":
            await asyncio.sleep(0.25)
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["historical_chart"])
        elif group == "peers":
            entry["status"] = 200
            await fulfil_json(route, {"results": []})
        elif group == "pillar_rates":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["pillar_rates"])
        elif group == "research":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["research"])

    try:
        await attach_routes(page, handler, start_ref, trace, blocked)
        await page.goto(f"{base_url}/{SW36_SHA}/sethistock.html", wait_until="domcontentloaded")
        await asyncio.sleep(0.15)
        await submit_ticker(page, "MSFT", start_ref)
        await wait_settle(page, 3.0)
        await asyncio.sleep(0.75)
        dom = await snapshot_dom(page)
        gap_reproduced = dom["price"] == "$408.50" and dom["statusMode"] == "cached-complete"
        return {
            "id": "msft_inverse_race_fast_cached_analysis_drops_live_quote",
            "ticker": "MSFT",
            "viewport": "1440x900",
            "classification": "CONFIRMED_GAP" if gap_reproduced else "UNEXPECTED_PASS_OR_DIFF",
            "severity": "P1",
            "owner": "client (sethistock.html line 2278)",
            "expected": "Arriving live quote $432.10 (26 Dec 2026) upgrades faster cached analysis $408.50 (20 Dec 2026).",
            "dom": dom,
            "page_errors": page_errors,
            "routes": summarise_routes(trace),
        }
    finally:
        await ctx.close()


async def scenario_aapl_repeat_cache_as_live(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    ctx, page, page_errors, console_errors = await open_page(browser, base_url, SW36_SHA, 390, 844)
    start_ref = [time.monotonic()]
    trace: list[dict[str, Any]] = []
    blocked: list[str] = []
    aapl_stock_hits = 0

    async def handler(route: Route, group: str, url: str, entry: dict[str, Any]) -> None:
        nonlocal aapl_stock_hits
        if group == "runtime_status":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["runtime_status_warm"])
        elif group == "snapshot":
            entry["status"] = 200
            await fulfil_json(route, [])
        elif group == "stock":
            if "/AAPL" in url:
                aapl_stock_hits += 1
                entry["status"] = 200
                payload = FIXTURES["tickers"]["AAPL"]["live_analysis_v1"] if aapl_stock_hits == 1 else FIXTURES["tickers"]["AAPL"]["live_analysis_v2"]
                await fulfil_json(route, payload)
            else:
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["snapshot_newer"]["analysis_payload"])
        elif group == "quote":
            entry["status"] = 200
            if "/AAPL" in url:
                await fulfil_json(route, FIXTURES["tickers"]["AAPL"]["live_quote_v1"])
            else:
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["snapshot_newer"]["quote_payload"])
        elif group == "chart":
            entry["status"] = 200
            if "/AAPL" in url:
                await fulfil_json(route, FIXTURES["tickers"]["AAPL"]["historical_chart"])
            else:
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["historical_chart"])
        elif group == "peers":
            entry["status"] = 200
            await fulfil_json(route, {"results": []})
        elif group == "pillar_rates":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["pillar_rates"])
        elif group == "research":
            entry["status"] = 200
            await fulfil_json(route, {"ticker": "AAPL", "pe_history": [], "earnings_surprise": []})

    try:
        await attach_routes(page, handler, start_ref, trace, blocked)
        await page.goto(f"{base_url}/{SW36_SHA}/sethistock.html", wait_until="domcontentloaded")
        await asyncio.sleep(0.25)
        await submit_ticker(page, "AAPL", start_ref)
        await wait_settle(page, 3.0)
        first_dom = await snapshot_dom(page)

        await submit_ticker(page, "NVDA", start_ref)
        await wait_settle(page, 3.0)

        await submit_ticker(page, "AAPL", start_ref)
        await wait_settle(page, 3.0)
        replay_dom = await snapshot_dom(page)

        gap_reproduced = (
            aapl_stock_hits == 1
            and first_dom["price"] == "$248.60"
            and replay_dom["price"] == "$248.60"
            and replay_dom["statusMode"] == "live"
        )
        return {
            "id": "aapl_repeat_memory_cache_displays_live",
            "ticker": "AAPL",
            "viewport": "390x844",
            "classification": "CONFIRMED_GAP" if gap_reproduced else "UNEXPECTED_PASS_OR_DIFF",
            "severity": "P1",
            "owner": "client (sethistock-ui-stability.js)",
            "expected": "In-memory /api/stock/AAPL replay (TTL 120s) is marked cached/client-cache rather than Live.",
            "aapl_stock_network_hits": aapl_stock_hits,
            "first_dom": first_dom,
            "replay_dom": replay_dom,
            "page_errors": page_errors,
            "routes": summarise_routes(trace),
        }
    finally:
        await ctx.close()


async def scenario_nvda_older_cached_and_clock(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    ctx, page, page_errors, console_errors = await open_page(browser, base_url, SW36_SHA, 390, 844)
    start_ref = [time.monotonic()]
    trace: list[dict[str, Any]] = []
    blocked: list[str] = []
    phase = ["older"]

    async def handler(route: Route, group: str, url: str, entry: dict[str, Any]) -> None:
        if group == "runtime_status":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["runtime_status_warm"])
        elif group == "snapshot":
            entry["status"] = 200
            await fulfil_json(route, [FIXTURES["tickers"]["NVDA"]["snapshot_newer"]] if phase[0] == "older" else [])
        elif group == "quote":
            await asyncio.sleep(0.05)
            if phase[0] == "older":
                entry["status"] = 503
                await fulfil_json(route, {"detail": "unavailable"}, 503)
            elif phase[0] == "future":
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["future_quote"])
            else:
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["unflagged_stale_source_analysis"])
        elif group == "stock":
            await asyncio.sleep(0.45)
            entry["status"] = 200
            if phase[0] == "older":
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["older_cached_analysis"])
            elif phase[0] == "future":
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["invalid_date_analysis"])
            else:
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["unflagged_stale_source_analysis"])
        elif group == "chart":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["cached_chart"])
        elif group == "peers":
            entry["status"] = 200
            await fulfil_json(route, {"results": []})
        elif group == "pillar_rates":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["pillar_rates"])
        elif group == "research":
            entry["status"] = 200
            await fulfil_json(route, {"ticker": "NVDA", "pe_history": [], "earnings_surprise": []})

    try:
        await attach_routes(page, handler, start_ref, trace, blocked)
        await page.goto(f"{base_url}/{SW36_SHA}/sethistock.html", wait_until="domcontentloaded")
        await asyncio.sleep(0.2)

        # Subcase A: newer cached snapshot ($142.30, 24 Dec) overwritten by older cached /api/stock ($136.40, 18 Dec)
        await submit_ticker(page, "NVDA", start_ref)
        await wait_settle(page, 3.0)
        dom_older = await snapshot_dom(page)

        # Subcase B: invalid calendar date 2026-02-31 rolls over to 03 Mar 2026
        phase[0] = "future"
        await submit_ticker(page, "NVDA", start_ref)
        await asyncio.sleep(0.25)
        dom_future_quote = await snapshot_dom(page)
        await wait_settle(page, 3.0)
        dom_invalid_date = await snapshot_dom(page)

        # Subcase C: source="stale" + non-numeric change "N/A" + cached chart
        phase[0] = "stale_src"
        await page.evaluate("() => window.SethiStockClearResponseCache?.('NVDA')")
        await submit_ticker(page, "NVDA", start_ref)
        await wait_settle(page, 3.0)
        dom_stale_src = await snapshot_dom(page)
        await maybe_shot(page, shot_dir, "nvda_stale_source_390")

        reproduced = (
            dom_older["price"] == "$136.40"
            and "01 Jan 2099" in dom_future_quote["statusText"]
            and "03 Mar 2026" in dom_invalid_date["statusText"]
            and dom_stale_src["statusMode"] == "live"
            and dom_stale_src["change"] == "$0.00"
        )
        return {
            "id": "nvda_older_cache_clock_anomalies_and_stale_source",
            "ticker": "NVDA",
            "viewport": "390x844",
            "classification": "CONFIRMED_GAP" if reproduced else "UNEXPECTED_PASS_OR_DIFF",
            "severity": "P1",
            "owner": "client (sethistock.html)",
            "expected": "Keep newer 24 Dec snapshot over older 18 Dec cache; reject future 2099 and impossible 2026-02-31 dates; classify source=stale as cached/stale; avoid coercing N/A change to $0.00.",
            "dom_older_overwrite": dom_older,
            "dom_future_quote": dom_future_quote,
            "dom_invalid_date": dom_invalid_date,
            "dom_stale_source_and_na_change": dom_stale_src,
            "page_errors": page_errors,
            "routes": summarise_routes(trace),
        }
    finally:
        await ctx.close()


async def scenario_uk_ticker_azn_l(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    viewports = [(320, 700), (390, 844), (1440, 900)]
    results_by_vp: dict[str, Any] = {}
    all_routes: list[dict[str, Any]] = []
    page_errors_all: list[str] = []

    for w, h in viewports:
        ctx, page, page_errors, console_errors = await open_page(browser, base_url, SW36_SHA, w, h)
        start_ref = [time.monotonic()]
        trace: list[dict[str, Any]] = []
        blocked: list[str] = []

        async def handler(route: Route, group: str, url: str, entry: dict[str, Any]) -> None:
            if group == "runtime_status":
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["runtime_status_warm"])
            elif group == "snapshot":
                entry["status"] = 200
                await fulfil_json(route, [])
            elif group == "quote":
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["AZN.L"]["live_quote_gbp_pence"])
            elif group == "stock":
                await asyncio.sleep(0.15)
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["AZN.L"]["live_analysis_gbp_pence"])
            elif group == "chart":
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["AZN.L"]["historical_chart_gbp_pence"])
            elif group == "peers":
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["AZN.L"]["peers"])
            elif group == "pillar_rates":
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["pillar_rates"])
            elif group == "research":
                entry["status"] = 200
                await fulfil_json(route, {"ticker": "AZN.L", "pe_history": [], "earnings_surprise": []})

        try:
            await attach_routes(page, handler, start_ref, trace, blocked)
            await page.goto(f"{base_url}/{SW36_SHA}/sethistock.html", wait_until="domcontentloaded")
            await asyncio.sleep(0.15)
            await submit_ticker(page, "AZN.L", start_ref)
            await wait_settle(page, 3.0)
            await asyncio.sleep(0.3)
            dom = await snapshot_dom(page)
            if w in (320, 1440):
                await maybe_shot(page, shot_dir, f"azn_l_uk_ticker_{w}")
            results_by_vp[f"{w}x{h}"] = dom
            all_routes.extend(trace)
            page_errors_all.extend(page_errors)
        finally:
            await ctx.close()

    d1440 = results_by_vp["1440x900"]
    azn_routed = any("/api/quote/AZN.L" in r["path"] for r in all_routes) and any("/api/stock/AZN.L" in r["path"] for r in all_routes) and any("/api/chart/AZN.L" in r["path"] for r in all_routes)
    gap_reproduced = (
        azn_routed
        and d1440["price"] == "$11420.00"
        and d1440["change"] == "+$180.00"
        and "$745.20" in d1440["peerTableFirstPrice"]
    )
    return {
        "id": "uk_ticker_azn_l_routing_and_currency_mismatch",
        "ticker": "AZN.L",
        "viewports": ["320x700", "390x844", "1440x900"],
        "classification": "CONFIRMED_GAP" if gap_reproduced else "UNEXPECTED_PASS_OR_DIFF",
        "severity": "P0",
        "owner": "client + backend contract (sethistock.html + API)",
        "expected": "AZN.L (currency=GBp, exchange=LSE) renders pence/GBP (11,420p or £114.20) and HSBA.L peer renders 745.2p / £7.45, never $11420.00 / $745.20.",
        "routed_cleanly_for_azn_l": azn_routed,
        "dom_by_viewport": results_by_vp,
        "page_errors": page_errors_all,
        "routes": summarise_routes(all_routes[:12]),
    }


async def scenario_canonical_alias_and_retry_keyboard(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    ctx, page, page_errors, console_errors = await open_page(browser, base_url, SW36_SHA, 320, 700)
    start_ref = [time.monotonic()]
    trace: list[dict[str, Any]] = []
    blocked: list[str] = []
    mode = ["alias"]

    async def handler(route: Route, group: str, url: str, entry: dict[str, Any]) -> None:
        if group == "runtime_status":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["runtime_status_warm"])
        elif group == "snapshot":
            entry["status"] = 200
            await fulfil_json(route, [])
        elif group == "quote":
            if mode[0] == "alias":
                await asyncio.sleep(0.05)
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["canonical_alias"]["quote"])
            elif mode[0] == "outage":
                entry["status"] = 503
                await fulfil_json(route, {"detail": "down"}, 503)
            else:
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["snapshot_newer"]["quote_payload"])
        elif group == "stock":
            if mode[0] == "alias":
                await asyncio.sleep(0.25)
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["canonical_alias"]["analysis"])
            elif mode[0] == "outage":
                entry["status"] = 503
                await fulfil_json(route, {"detail": "down"}, 503)
            else:
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["snapshot_newer"]["analysis_payload"])
        elif group == "chart":
            if mode[0] == "alias":
                await asyncio.sleep(0.35)
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["canonical_alias"]["chart"])
            else:
                entry["status"] = 200
                await fulfil_json(route, FIXTURES["tickers"]["NVDA"]["historical_chart"])
        elif group == "peers":
            entry["status"] = 200
            await fulfil_json(route, {"results": []})
        elif group == "pillar_rates":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["pillar_rates"])
        elif group == "research":
            entry["status"] = 200
            await fulfil_json(route, {"ticker": "GOOGL", "pe_history": [], "earnings_surprise": []})

    try:
        await attach_routes(page, handler, start_ref, trace, blocked)
        await page.goto(f"{base_url}/{SW36_SHA}/sethistock.html", wait_until="domcontentloaded")
        await asyncio.sleep(0.2)

        # Confirm page-open runtime/status probe fires even before any user search
        idle_runtime_probe_count = sum(1 for c in trace if c["route_group"] == "runtime_status")

        # Alias GOOG -> GOOGL drops chart because quote changed state.ticker to GOOGL before chart returned
        await submit_ticker(page, "GOOG", start_ref)
        await wait_settle(page, 3.0)
        await asyncio.sleep(0.45)
        dom_alias = await snapshot_dom(page)

        # Keyboard Retry flow on NVDA outage (320x700)
        mode[0] = "outage"
        await submit_ticker(page, "NVDA", start_ref)
        await wait_settle(page, 3.0)
        dom_outage = await snapshot_dom(page)
        mode[0] = "recover"
        await page.focus("#retry-analysis-btn")
        await page.keyboard.press("Enter")
        await wait_settle(page, 3.0)
        dom_recovered = await snapshot_dom(page)
        await maybe_shot(page, shot_dir, "nvda_retry_recovered_320")

        alias_chart_dropped = dom_alias["ticker"] == "GOOGL" and dom_alias["chartLastClose"] == ""
        retry_ok = dom_outage["statusMode"] == "unavailable" and dom_recovered["price"] == "$142.30" and dom_recovered["statusMode"] == "live"
        return {
            "id": "canonical_alias_chart_drop_and_keyboard_retry",
            "ticker": "GOOG->GOOGL, NVDA",
            "viewport": "320x700",
            "classification": "CONFIRMED_GAP" if alias_chart_dropped else "UNEXPECTED_PASS_OR_DIFF",
            "severity": "P2",
            "owner": "client (sethistock.html fetchChart & wake probe)",
            "idle_runtime_status_probe_on_load": idle_runtime_probe_count,
            "alias_chart_dropped": alias_chart_dropped,
            "nvda_keyboard_retry_recovered": retry_ok,
            "dom_alias": dom_alias,
            "dom_outage": dom_outage,
            "dom_recovered": dom_recovered,
            "page_errors": page_errors,
            "routes": summarise_routes(trace),
        }
    finally:
        await ctx.close()


async def scenario_main_comparison(browser: Any, base_url: str, shot_dir: Path | None) -> dict[str, Any]:
    ctx, page, page_errors, console_errors = await open_page(browser, base_url, MAIN_SHA, 1440, 900)
    start_ref = [time.monotonic()]
    trace: list[dict[str, Any]] = []
    blocked: list[str] = []
    close_event = asyncio.Event()

    async def handler(route: Route, group: str, url: str, entry: dict[str, Any]) -> None:
        if group == "runtime_status":
            if await cancellable_sleep(close_event, 9.0):
                entry["aborted"] = True
                return
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["runtime_status_warm"])
        elif group == "snapshot":
            await asyncio.sleep(0.2)
            entry["status"] = 200
            await fulfil_json(route, [FIXTURES["tickers"]["MSFT"]["snapshot"]])
        elif group == "quote":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["live_quote"])
        elif group == "stock":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["live_analysis"])
        elif group == "chart":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["historical_chart"])
        elif group == "peers":
            entry["status"] = 200
            await fulfil_json(route, {"results": []})
        elif group == "pillar_rates":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["pillar_rates"])
        elif group == "research":
            entry["status"] = 200
            await fulfil_json(route, FIXTURES["tickers"]["MSFT"]["research"])

    try:
        await attach_routes(page, handler, start_ref, trace, blocked)
        await page.goto(f"{base_url}/{MAIN_SHA}/sethistock.html", wait_until="domcontentloaded")
        await asyncio.sleep(0.2)
        await submit_ticker(page, "MSFT", start_ref)
        await wait_settle(page, 10.5)
        dom = await snapshot_dom(page)
        quote_calls = sum(1 for c in trace if c["route_group"] == "quote")
        stock_calls = sum(1 for c in trace if c["route_group"] == "stock")
        chart_calls = sum(1 for c in trace if c["route_group"] == "chart")
        confirmed_main_blocked = quote_calls == 0 and stock_calls == 0 and chart_calls == 0 and dom["price"] == "$408.50"
        return {
            "id": "main_fdabe2d_still_blocked_by_serial_wake_gate",
            "ticker": "MSFT",
            "viewport": "1440x900",
            "classification": "VERIFIED_PASS" if confirmed_main_blocked else "UNEXPECTED_DIFF",
            "note": "Confirms current main (fdabe2d) does not yet include SW-36: a hanging /api/runtime/status probe blocks quote, stock and chart requests completely and leaves MSFT stuck on cached snapshot $408.50.",
            "dom": dom,
            "api_calls": {"quote": quote_calls, "stock": stock_calls, "chart": chart_calls},
            "page_errors": page_errors,
            "routes": summarise_routes(trace),
        }
    finally:
        close_event.set()
        await ctx.close()


async def run_all(args: argparse.Namespace) -> int:
    server, base_url = create_git_server()
    shot_dir = Path(args.screenshots) if args.screenshots else None
    results: list[dict[str, Any]] = []
    try:
        async with async_playwright() as p:
            launch_kwargs: dict[str, Any] = {"headless": True}
            if args.executable_path:
                launch_kwargs["executable_path"] = args.executable_path
            browser = await p.chromium.launch(**launch_kwargs)
            try:
                results.append(await scenario_msft_cold_parallel(browser, base_url, shot_dir))
                results.append(await scenario_msft_inverse_race(browser, base_url, shot_dir))
                results.append(await scenario_aapl_repeat_cache_as_live(browser, base_url, shot_dir))
                results.append(await scenario_nvda_older_cached_and_clock(browser, base_url, shot_dir))
                results.append(await scenario_uk_ticker_azn_l(browser, base_url, shot_dir))
                results.append(await scenario_canonical_alias_and_retry_keyboard(browser, base_url, shot_dir))
                results.append(await scenario_main_comparison(browser, base_url, shot_dir))
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()

    passes = [r for r in results if r["classification"] == "VERIFIED_PASS"]
    gaps = [r for r in results if r["classification"] == "CONFIRMED_GAP"]
    unexpected = [r for r in results if r["classification"] not in ("VERIFIED_PASS", "CONFIRMED_GAP")]

    for r in results:
        tag = r["classification"]
        sev = f" {r['severity']}" if "severity" in r else ""
        print(f"[{tag}{sev}] {r['id']} ({r['ticker']})")
    print(f"SW-63 BROWSER AUDIT SUMMARY: {len(passes)} verified passes, {len(gaps)} confirmed gaps, {len(unexpected)} unexpected")

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "suite": "SW-63 independent Chromium audit of SW-36",
            "synthetic": True,
            "fixed_clock_utc": FIXED_NOW_ISO,
            "sw36_sha": SW36_SHA,
            "main_sha": MAIN_SHA,
            "summary": {
                "verified_passes": len(passes),
                "confirmed_gaps": len(gaps),
                "unexpected": len(unexpected),
            },
            "results": results,
        }
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    return 1 if unexpected else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="SW-63 offline Chromium verification of SW-36.")
    parser.add_argument("--executable-path", default="", help="Optional Chromium/Chrome binary path.")
    parser.add_argument("--json-out", default="", help="Optional path to write JSON results.")
    parser.add_argument("--screenshots", default="", help="Optional private directory outside repo for screenshots.")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run_all(args)))


if __name__ == "__main__":
    main()
