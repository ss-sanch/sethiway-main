#!/usr/bin/env python3
"""Offline Playwright fixture harness and timing benchmark for SW-37 (SethiPortfolio loading).

Note: All network delays and timings reported by this script are simulated local fixture timings
measured against intercepted in-process routes, not live Render or sethiway.com timings.
Tailwind CSS and Plotly 2.35.2 are replaced with minimal offline substitutes.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
API_PREFIX = "https://sethistock-api.onrender.com/api/portfolio/fundamental"

TAILWIND_STUB_CSS = """
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #f9fafb; color: #111827; }
.hidden { display: none !important; }
.flex { display: flex; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.flex-1 { flex: 1 1 0%; }
.flex-grow { flex-grow: 1; }
.grid { display: grid; }
.grid-cols-1 { grid-template-columns: repeat(1, minmax(0, 1fr)); }
.grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.items-stretch { align-items: stretch; }
.justify-between { justify-content: space-between; }
.justify-center { justify-content: center; }
.justify-end { justify-content: flex-end; }
.gap-2 { gap: 0.5rem; }
.gap-2\\.5 { gap: 0.625rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
.gap-5 { gap: 1.25rem; }
.space-y-4 > * + * { margin-top: 1rem; }
.space-y-3 > * + * { margin-top: 0.75rem; }
.w-full { width: 100%; }
.w-auto { width: auto; }
.h-8 { height: 2rem; }
.min-w-0 { min-width: 0; }
.min-h-screen { min-height: 100vh; }
.max-w-\\[1500px\\] { max-width: 1500px; }
.max-w-\\[1600px\\] { max-width: 1600px; }
.max-w-4xl { max-width: 56rem; }
.max-w-xl { max-width: 36rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.mt-auto { margin-top: auto; }
.mt-1 { margin-top: 0.25rem; }
.mt-2 { margin-top: 0.5rem; }
.mt-3 { margin-top: 0.75rem; }
.mt-4 { margin-top: 1rem; }
.mb-1 { margin-bottom: 0.25rem; }
.mb-2 { margin-bottom: 0.5rem; }
.mb-5 { margin-bottom: 1.25rem; }
.p-3 { padding: 0.75rem; }
.p-4 { padding: 1rem; }
.p-5 { padding: 1.25rem; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.py-1\\.5 { padding-top: 0.375rem; padding-bottom: 0.375rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
.py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
.py-4 { padding-top: 1rem; padding-bottom: 1rem; }
.pb-5 { padding-bottom: 1.25rem; }
.pt-5 { padding-top: 1.25rem; }
.bg-white { background: #fff; }
.bg-gray-50 { background: #f9fafb; }
.bg-gray-100 { background: #f3f4f6; }
.bg-gray-900 { background: #111827; }
.bg-blue-50 { background: #eff6ff; }
.bg-blue-600 { background: #2563eb; }
.text-white { color: #fff; }
.text-gray-400 { color: #9ca3af; }
.text-gray-500 { color: #6b7280; }
.text-gray-600 { color: #4b5563; }
.text-gray-700 { color: #374151; }
.text-gray-900 { color: #111827; }
.text-blue-700 { color: #1d4ed8; }
.text-emerald-600, .text-emerald-700 { color: #047857; }
.text-red-600 { color: #dc2626; }
.text-amber-700 { color: #b45309; }
.text-xs { font-size: 0.75rem; }
.text-sm { font-size: 0.875rem; }
.text-xl { font-size: 1.25rem; }
.text-2xl { font-size: 1.5rem; }
.font-bold { font-weight: 700; }
.font-black { font-weight: 900; }
.border { border: 1px solid #e5e7eb; }
.border-b { border-bottom: 1px solid #e5e7eb; }
.border-t { border-top: 1px solid #e5e7eb; }
.border-gray-100 { border-color: #f3f4f6; }
.border-gray-200 { border-color: #e5e7eb; }
.border-blue-100 { border-color: #dbeafe; }
.border-blue-200 { border-color: #bfdbfe; }
.rounded-md { border-radius: 0.375rem; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-2xl { border-radius: 1rem; }
.rounded-full { border-radius: 9999px; }
.overflow-x-auto { overflow-x: auto; }
.overflow-hidden { overflow: hidden; }
.text-left { text-align: left; }
.text-right { text-align: right; }
.text-center { text-align: center; }
.relative { position: relative; }
.absolute { position: absolute; }
.fixed { position: fixed; }
.inset-0 { inset: 0; }
.shrink-0 { flex-shrink: 0; }
table { border-collapse: collapse; width: 100%; }
footer img { max-height: 32px; width: auto; }
@media (min-width: 768px) {
  .md\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .md\\:grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .md\\:flex-row { flex-direction: row; }
  .md\\:p-5 { padding: 1.25rem; }
  .md\\:p-6 { padding: 1.5rem; }
  .md\\:px-8 { padding-left: 2rem; padding-right: 2rem; }
}
@media (min-width: 1280px) {
  .xl\\:grid-cols-\\[360px_minmax\\(0\\,1fr\\)\\] { grid-template-columns: 360px minmax(0, 1fr); }
  .xl\\:grid-cols-\\[420px_minmax\\(0\\,1fr\\)\\] { grid-template-columns: 420px minmax(0, 1fr); }
  .xl\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .xl\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
"""

PLOTLY_STUB_JS = """
window.Plotly = {
  _calls: [],
  react(el, traces, layout, config) {
    const node = typeof el === 'string' ? document.getElementById(el) : el;
    window.Plotly._calls.push({ id: node ? node.id : String(el), count: (traces || []).length, fn: 'react' });
    if (node) {
      node.dataset.plotRendered = 'true';
      node.dataset.plotTraces = String((traces || []).length);
      node.classList.add('js-plotly-plot');
      node.innerHTML = `<svg width="100%" height="100%" viewBox="0 0 320 120" role="img" aria-label="Offline Plotly stub for ${node.id}"><rect x="4" y="4" width="312" height="112" rx="6" fill="#f8fafc" stroke="#cbd5e1"/><text x="160" y="64" text-anchor="middle" font-size="12" fill="#475569">Stub chart: ${node.id} (${(traces || []).length} traces)</text></svg>`;
    }
    return Promise.resolve(node);
  },
  newPlot(el, traces, layout, config) {
    return window.Plotly.react(el, traces, layout, config);
  },
  Plots: { resize() {} }
};
"""


def load_fixtures() -> dict[str, Any]:
    out = subprocess.check_output(
        ["node", "-e", f"console.log(JSON.stringify(require({json.dumps(str(REPO_ROOT / 'tests/sw37/fixtures.cjs'))})));"],
        text=True,
    )
    return json.loads(out)


def serve_directory(directory: Path, api_state: dict[str, Any]) -> tuple[http.server.ThreadingHTTPServer, int]:
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)

        def log_message(self, format, *args):  # noqa: A002
            pass

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.end_headers()

        def do_GET(self):
            if self.path.startswith("/__mock_api__/"):
                suffix = self.path[len("/__mock_api__"):].split("?")[0]
                if suffix in ("", "/"):
                    cfg_key = "core"
                elif suffix == "/performance":
                    cfg_key = "performance"
                elif suffix == "/exposures":
                    cfg_key = "exposures"
                elif suffix == "/risk-analytics":
                    cfg_key = "risk"
                elif suffix == "/fx-analytics":
                    cfg_key = "fx"
                elif suffix == "/attribution":
                    cfg_key = "attribution"
                elif suffix == "/journal":
                    cfg_key = "journal"
                elif suffix == "/transactions":
                    cfg_key = "transactions"
                else:
                    self.send_response(404)
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"detail":"Unmocked endpoint"}')
                    return

                lock = api_state["lock"]
                tracker = api_state["tracker"]
                routes_cfg = api_state["routes_cfg"]
                start_t = api_state["start_t"]

                with lock:
                    call_num = tracker["counts"].get(cfg_key, 0) + 1
                    tracker["counts"][cfg_key] = call_num
                    elapsed = round((time.monotonic() - start_t) * 1000, 1)
                    tracker["events"].append({"endpoint": cfg_key, "phase": "start", "tMs": elapsed})
                    spec = routes_cfg.get(cfg_key)
                    if callable(spec):
                        resp = spec(call_num)
                    elif isinstance(spec, list):
                        resp = spec[min(call_num - 1, len(spec) - 1)]
                    else:
                        resp = spec or {"status": 200, "delayMs": 20, "body": {}}

                delay_s = resp.get("delayMs", 20) / 1000.0
                if delay_s > 0:
                    time.sleep(delay_s)

                with lock:
                    elapsed_end = round((time.monotonic() - start_t) * 1000, 1)
                    tracker["events"].append({"endpoint": cfg_key, "phase": "end", "tMs": elapsed_end})

                payload = json.dumps(resp.get("body", {})).encode("utf-8")
                self.send_response(resp.get("status", 200))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                try:
                    self.wfile.write(payload)
                except BrokenPipeError:
                    pass
                return
            super().do_GET()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def setup_base_routes(page, fixtures: dict[str, Any], routes_cfg: dict[str, Any], tracker: dict[str, Any], api_state: dict[str, Any], port: int):
    """Intercept all external URLs so zero live network requests leave the VM."""
    tracker["counts"] = {}
    tracker["events"] = []
    api_state["tracker"] = tracker
    api_state["routes_cfg"] = routes_cfg
    api_state["start_t"] = time.monotonic()

    page.add_init_script(
        f"""(() => {{
          const origFetch = window.fetch.bind(window);
          const apiPrefix = {json.dumps(API_PREFIX)};
          const localPrefix = {json.dumps(f'http://127.0.0.1:{port}/__mock_api__')};
          window.fetch = (input, init) => {{
            const raw = typeof input === 'string' ? input : (input && input.url) || '';
            if (raw.startsWith(apiPrefix)) {{
              let suffix = raw.slice(apiPrefix.length);
              if (!suffix.startsWith('/')) suffix = '/' + suffix;
              return origFetch(localPrefix + suffix, init);
            }}
            return origFetch(input, init);
          }};
        }})();"""
    )

    def handle_route(route):
        url = route.request.url
        if "127.0.0.1" in url or "localhost" in url:
            route.continue_()
            return
        if "cdn.tailwindcss.com" in url:
            route.fulfill(
                status=200,
                content_type="application/javascript",
                body=(
                    "(() => { const s = document.createElement('style');"
                    f" s.textContent = {json.dumps(TAILWIND_STUB_CSS)};"
                    " document.head.appendChild(s); })();"
                ),
            )
            return
        if "plotly" in url:
            route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB_JS)
            return
        if "supabase" in url or "web3forms" in url or "jsdelivr" in url:
            route.fulfill(status=200, content_type="application/javascript", body="")
            return
        route.abort()

    page.route("**/*", handle_route)


TIMING_PROBE_JS = """
(() => {
  window.__sw37 = { holdingsUsableMs: null, perfUsableMs: null, cacheHoldingsMs: null, cachePerfMs: null };
  const t0 = performance.now();
  const isLoadedCard = sel => {
    const el = document.querySelector(sel);
    return !!el && !el.classList.contains('loading-card');
  };
  const check = () => {
    const now = Math.round((performance.now() - t0) * 10) / 10;
    const pv = document.getElementById('portfolio-value')?.textContent || '';
    const ht = document.getElementById('holdings-table')?.textContent || '';
    const pr = document.getElementById('period-return-portfolio')?.textContent || '';
    const pc = document.getElementById('performance-chart');
    const hReady = pv.includes('£') && ht.includes('ACME') && isLoadedCard('#holdings + section .portfolio-data-card:nth-child(2)');
    const pReady = pr.includes('%') && pc?.dataset?.plotRendered === 'true' && isLoadedCard('#performance + section .portfolio-data-card:nth-child(2)');
    if (hReady && window.__sw37.holdingsUsableMs === null) window.__sw37.holdingsUsableMs = now;
    if (pReady && window.__sw37.perfUsableMs === null) window.__sw37.perfUsableMs = now;
  };
  const timer = setInterval(check, 10);
  window.addEventListener('DOMContentLoaded', check);
  window.addEventListener('load', check);
  setTimeout(() => clearInterval(timer), 8000);
})();
"""


def wait_for_settled(page, timeout_ms: int = 4000):
    page.wait_for_timeout(timeout_ms)


def run_suite(html_path: Path, mode: str, executable_path: str | None) -> dict[str, Any]:
    fixtures = load_fixtures()
    results: dict[str, Any] = {
        "mode": mode,
        "notes": {
            "simulatedTimings": True,
            "tailwindSubstitute": True,
            "plotlySubstitute": True,
        },
        "scenarios": [],
        "summary": {"passed": 0, "failed": 0, "total": 0},
    }

    with tempfile.TemporaryDirectory() as tmp:
        serve_dir = Path(tmp)
        for fname in ["sethiway-header.css", "sethiway-members.js", "sethiway-history.js", "tool-navigation.js", "logo.png"]:
            src = REPO_ROOT / fname
            if src.exists():
                (serve_dir / fname).write_bytes(src.read_bytes())
        (serve_dir / "sethiportfolio.html").write_bytes(html_path.read_bytes())

        api_state: dict[str, Any] = {"lock": threading.Lock(), "tracker": {}, "routes_cfg": {}, "start_t": time.monotonic()}
        server, port = serve_directory(serve_dir, api_state)
        base_url = f"http://127.0.0.1:{port}/sethiportfolio.html"

        def record_scenario(name: str, passed: bool, metrics: dict[str, Any], errors: list[str], details: str = ""):
            results["scenarios"].append({
                "name": name,
                "status": "PASS" if passed else "FAIL",
                "metrics": metrics,
                "errors": errors,
                "details": details,
            })
            results["summary"]["total"] += 1
            if passed:
                results["summary"]["passed"] += 1
            else:
                results["summary"]["failed"] += 1

        try:
            with sync_playwright() as p:
                launch_kwargs: dict[str, Any] = {"headless": True}
                if executable_path:
                    launch_kwargs["executable_path"] = executable_path
                browser = p.chromium.launch(**launch_kwargs)

                def new_ctx(width=1440, height=900, init_scripts=None):
                    ctx = browser.new_context(viewport={"width": width, "height": height})
                    ctx.add_init_script(TIMING_PROBE_JS)
                    for script in init_scripts or []:
                        ctx.add_init_script(script)
                    page = ctx.new_page()
                    page_errors: list[str] = []
                    console_errors: list[str] = []
                    page.on("pageerror", lambda err: page_errors.append(str(err)))
                    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
                    return ctx, page, page_errors, console_errors

                # 1. Cold asymmetric: fast core (80ms), slow performance (650ms)
                ctx, page, pe, ce = new_ctx(1440, 900)
                tr: dict[str, Any] = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 80, "body": fixtures["CORE_PAYLOAD"]},
                    "performance": {"status": 200, "delayMs": 650, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                }, tr, api_state, port)
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_function("() => window.__sw37.holdingsUsableMs !== null && window.__sw37.perfUsableMs !== null", timeout=5000)
                page.wait_for_timeout(300)
                t = page.evaluate("() => window.__sw37")
                sec_hits = {k: v for k, v in tr["counts"].items() if k not in ("core", "performance")}
                brief_drivers = page.locator("#portfolio-brief-drivers").text_content() or ""
                ok = (
                    t["holdingsUsableMs"] is not None
                    and t["perfUsableMs"] is not None
                    and (t["perfUsableMs"] - t["holdingsUsableMs"]) >= 250
                    and len(sec_hits) == 0
                    and "loading attribution" not in brief_drivers.lower()
                    and not pe
                )
                record_scenario(
                    "cold_fast_core_slow_perf_1440",
                    ok,
                    {**t, "counts": tr["counts"], "secondaryDuringLoad": sec_hits, "briefDrivers": brief_drivers.strip()},
                    pe,
                    "Holdings must become usable before slow performance finishes; zero secondary calls on default load.",
                )
                ctx.close()

                # 2. Cold asymmetric: slow core (650ms), fast performance (80ms)
                ctx, page, pe, ce = new_ctx(390, 844)
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 650, "body": fixtures["CORE_PAYLOAD"]},
                    "performance": {"status": 200, "delayMs": 80, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                }, tr, api_state, port)
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_function("() => window.__sw37.holdingsUsableMs !== null && window.__sw37.perfUsableMs !== null", timeout=5000)
                t = page.evaluate("() => window.__sw37")
                ok = (
                    t["perfUsableMs"] is not None
                    and t["holdingsUsableMs"] is not None
                    and (t["holdingsUsableMs"] - t["perfUsableMs"]) >= 250
                    and tr["counts"].get("core") == 1
                    and tr["counts"].get("performance") == 1
                    and not pe
                )
                record_scenario(
                    "cold_slow_core_fast_perf_390",
                    ok,
                    {**t, "counts": tr["counts"]},
                    pe,
                    "Performance chart must become usable before slow core/holdings finishes.",
                )
                ctx.close()

                # 3. Warm cache (< 5 min TTL)
                warm_cache = json.dumps({
                    "savedAt": "__NOW_MINUS_60S__",
                    "payload": fixtures["CORE_PAYLOAD"],
                    "performance": fixtures["PERFORMANCE_PAYLOAD"],
                })
                ctx, page, pe, ce = new_ctx(1440, 900, [
                    f"""(() => {{
                      const obj = {warm_cache};
                      obj.savedAt = Date.now() - 60000;
                      localStorage.setItem('sethiPortfolio:core:v1:fundamental', JSON.stringify(obj));
                    }})();"""
                ])
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 200, "body": fixtures["UPDATED_CORE_PAYLOAD"]},
                    "performance": {"status": 200, "delayMs": 200, "body": fixtures["UPDATED_PERFORMANCE_PAYLOAD"]},
                }, tr, api_state, port)
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_function("() => window.__sw37.holdingsUsableMs !== null && window.__sw37.perfUsableMs !== null", timeout=4000)
                page.wait_for_timeout(300)
                t = page.evaluate("() => window.__sw37")
                status_txt = page.locator("#data-status").text_content() or ""
                ok = len(tr["counts"]) == 0 and "Saved data" in status_txt and not pe
                record_scenario(
                    "warm_cache_no_network_1440",
                    ok,
                    {**t, "counts": tr["counts"], "status": status_txt.strip()},
                    pe,
                    "Fresh cache (<5m) paints immediately with zero API requests.",
                )
                ctx.close()

                # 4. Stale cache (> 5 min): fast updated core (80ms), failed perf (503) -> preserves old perf timestamp
                ctx, page, pe, ce = new_ctx(1440, 900, [
                    f"""(() => {{
                      const obj = {warm_cache};
                      obj.savedAt = Date.now() - 600000;
                      localStorage.setItem('sethiPortfolio:core:v1:fundamental', JSON.stringify(obj));
                    }})();"""
                ])
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 80, "body": fixtures["UPDATED_CORE_PAYLOAD"]},
                    "performance": {"status": 503, "delayMs": 200, "body": {"detail": "Performance down"}},
                }, tr, api_state, port)
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_timeout(600)
                pv = page.locator("#portfolio-value").text_content() or ""
                status_txt = page.locator("#data-status").text_content() or ""
                stored = page.evaluate("() => JSON.parse(localStorage.getItem('sethiPortfolio:core:v1:fundamental') || 'null')")
                has_separate_ts = bool(stored and "payloadSavedAt" in stored and "performanceSavedAt" in stored and stored["payloadSavedAt"] > stored["performanceSavedAt"])
                ok = "114,000" in pv and has_separate_ts and "update unavailable" in status_txt.lower() and not pe
                record_scenario(
                    "stale_cache_partial_refresh_1440",
                    ok,
                    {"portfolioValue": pv.strip(), "status": status_txt.strip(), "hasSeparateTimestamps": has_separate_ts, "counts": tr["counts"]},
                    pe,
                    "Stale cache renders immediately; fresh core updates holdings without falsely stamping failed performance as fresh.",
                )
                ctx.close()

                # 5. Deep-link #risk (cold): core priority + zero double-fetch on failed exposure + explicit Retry recovery
                ctx, page, pe, ce = new_ctx(1440, 900)
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 120, "body": fixtures["CORE_PAYLOAD"]},
                    "performance": {"status": 200, "delayMs": 180, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                    "exposures": [
                        {"status": 503, "delayMs": 80, "body": {"detail": "Exposure service unavailable"}},
                        {"status": 200, "delayMs": 80, "body": fixtures["EXPOSURES_PAYLOAD"]},
                    ],
                    "risk": {"status": 200, "delayMs": 100, "body": fixtures["RISK_PAYLOAD"]},
                }, tr, api_state, port)
                page.goto(f"{base_url}#risk", wait_until="domcontentloaded")
                page.wait_for_timeout(850)
                exp_count_before = tr["counts"].get("exposures", 0)
                risk_count_before = tr["counts"].get("risk", 0)
                core_ends = [e["tMs"] for e in tr["events"] if e["endpoint"] in ("core", "performance") and e["phase"] == "end"]
                exp_starts = [e["tMs"] for e in tr["events"] if e["endpoint"] == "exposures" and e["phase"] == "start"]
                core_before_sec = bool(core_ends and exp_starts and min(exp_starts) >= max(core_ends) - 5)
                retry_btn = page.locator("#exposure-retry-btn")
                retry_visible = retry_btn.count() == 1 and retry_btn.is_visible()
                recovered = False
                if retry_visible:
                    retry_btn.click()
                    page.wait_for_timeout(300)
                    recovered = "100.0%" in (page.locator("#exposure-sector-coverage").text_content() or "")
                ok = (
                    exp_count_before == 1
                    and risk_count_before == 1
                    and core_before_sec
                    and retry_visible
                    and recovered
                    and tr["counts"].get("exposures") == 2
                    and not pe
                )
                record_scenario(
                    "deeplink_risk_no_double_fetch_and_retry_1440",
                    ok,
                    {
                        "countsBeforeRetry": {"exposures": exp_count_before, "risk": risk_count_before},
                        "countsAfterRetry": tr["counts"],
                        "coreFinishedBeforeExposuresStarted": core_before_sec,
                        "retryVisible": retry_visible,
                        "recovered": recovered,
                        "events": tr["events"],
                    },
                    pe,
                    "Deep-link #risk must prioritise core load, never auto-retry failed /exposures (no double fetch), and recover via explicit Retry.",
                )
                ctx.close()

                # 6. Deep-link #decisions (cold): deferred after core
                ctx, page, pe, ce = new_ctx(1440, 900)
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 150, "body": fixtures["CORE_PAYLOAD"]},
                    "performance": {"status": 200, "delayMs": 200, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                    "journal": {"status": 200, "delayMs": 80, "body": fixtures["JOURNAL_PAYLOAD"]},
                    "transactions": {"status": 200, "delayMs": 80, "body": fixtures["TRANSACTIONS_PAYLOAD"]},
                }, tr, api_state, port)
                page.goto(f"{base_url}#decisions", wait_until="domcontentloaded")
                page.wait_for_timeout(750)
                core_ends = [e["tMs"] for e in tr["events"] if e["endpoint"] in ("core", "performance") and e["phase"] == "end"]
                j_starts = [e["tMs"] for e in tr["events"] if e["endpoint"] == "journal" and e["phase"] == "start"]
                deferred = bool(core_ends and j_starts and min(j_starts) >= max(core_ends) - 5)
                note_text = page.locator("#journal-list").text_content() or ""
                ok = deferred and "Synthetic quarterly review note" in note_text and tr["counts"].get("journal") == 1 and not pe
                record_scenario(
                    "deeplink_decisions_deferred_after_core_1440",
                    ok,
                    {"coreBeforeJournal": deferred, "counts": tr["counts"], "events": tr["events"]},
                    pe,
                    "Deep-link #decisions defers journal/transactions until initial core load completes.",
                )
                ctx.close()

                # 7. Partial failure (core ok, perf 503) -> explicit Retry (only /performance refetched)
                ctx, page, pe, ce = new_ctx(320, 700)
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 60, "body": fixtures["CORE_PAYLOAD"]},
                    "performance": [
                        {"status": 503, "delayMs": 60, "body": {"detail": "Down"}},
                        {"status": 200, "delayMs": 60, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                    ],
                }, tr, api_state, port)
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_timeout(450)
                pv = page.locator("#portfolio-value").text_content() or ""
                vs = page.locator("#vs-sp500").text_content() or ""
                ht = page.locator("#holdings-table").text_content() or ""
                retry_btn = page.locator("#portfolio-retry-btn")
                retry_visible = retry_btn.count() == 1 and retry_btn.is_visible()
                overflow_320 = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                recovered = False
                if retry_visible:
                    retry_btn.click()
                    page.wait_for_timeout(400)
                    recovered = (
                        page.locator("#performance-chart").get_attribute("data-plot-rendered") == "true"
                        and tr["counts"].get("core") == 1
                        and tr["counts"].get("performance") == 2
                    )
                ok = "112,500" in pv and "ACME" in ht and "Loading" not in vs and retry_visible and recovered and overflow_320 <= 0 and not pe
                record_scenario(
                    "partial_failure_retry_only_perf_320",
                    ok,
                    {
                        "portfolioValue": pv.strip(),
                        "vsSp500BeforeRetry": vs.strip(),
                        "retryVisible": retry_visible,
                        "recoveredPerfOnly": recovered,
                        "overflowPx320": overflow_320,
                        "counts": tr["counts"],
                    },
                    pe,
                    "Partial outage keeps holdings usable, avoids stuck Loading.../fake zeroes, and Retry fetches only /performance.",
                )
                ctx.close()

                # 8. Full outage (503/503) -> clean unavailable state -> explicit Retry recovery
                ctx, page, pe, ce = new_ctx(390, 844)
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": [
                        {"status": 503, "delayMs": 50, "body": {"detail": "Down"}},
                        {"status": 200, "delayMs": 50, "body": fixtures["CORE_PAYLOAD"]},
                    ],
                    "performance": [
                        {"status": 503, "delayMs": 50, "body": {"detail": "Down"}},
                        {"status": 200, "delayMs": 50, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                    ],
                }, tr, api_state, port)
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_timeout(450)
                stuck_loading = any(
                    "Loading" in (page.locator(sel).text_content() or "")
                    for sel in ["#portfolio-value", "#total-return", "#vs-sp500", "#since-date", "#largest-position", "#holdings-count"]
                )
                retry_btn = page.locator("#portfolio-retry-btn")
                retry_visible = retry_btn.count() == 1 and retry_btn.is_visible()
                overflow_390 = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                recovered = False
                if retry_visible:
                    retry_btn.focus()
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(450)
                    recovered = "112,500" in (page.locator("#portfolio-value").text_content() or "") and page.locator("#performance-chart").get_attribute("data-plot-rendered") == "true"
                ok = (not stuck_loading) and retry_visible and recovered and overflow_390 <= 0 and not pe
                record_scenario(
                    "full_outage_keyboard_retry_390",
                    ok,
                    {
                        "stuckLoading": stuck_loading,
                        "retryVisible": retry_visible,
                        "recoveredViaKeyboard": recovered,
                        "overflowPx390": overflow_390,
                        "counts": tr["counts"],
                    },
                    pe,
                    "Full outage clears all Loading... indicators, exposes keyboard-accessible Retry, and recovers cleanly.",
                )
                ctx.close()

                # 9. Null numeric fields & invalid dates -> no fabricated zeroes or Invalid Date
                ctx, page, pe, ce = new_ctx(1440, 900)
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 40, "body": fixtures["NULL_NUMERIC_CORE_PAYLOAD"]},
                    "performance": {"status": 200, "delayMs": 40, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                }, tr, api_state, port)
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_timeout(450)
                row_text = page.locator("#holdings-table").text_content() or ""
                since_txt = page.locator("#since-date").text_content() or ""
                hs_txt = page.locator("#holdings-status").text_content() or ""
                has_fake_zero = "£0.00" in row_text or "+0.00%" in row_text
                has_invalid_date = "Invalid Date" in since_txt or "Invalid Date" in hs_txt
                ok = (not has_fake_zero) and (not has_invalid_date) and "ACME" in row_text and not pe
                record_scenario(
                    "null_numbers_and_invalid_dates_no_fake_zeroes",
                    ok,
                    {"hasFakeZero": has_fake_zero, "hasInvalidDate": has_invalid_date, "since": since_txt.strip(), "holdingsStatus": hs_txt.strip(), "rowText": " ".join(row_text.split())},
                    pe,
                    "Null holding metrics must display '—' (never £0.00/+0.00%) and invalid dates must not display 'Invalid Date'.",
                )
                ctx.close()

                # 10. Blocked localStorage -> loads normally
                ctx, page, pe, ce = new_ctx(390, 844, [
                    """(() => {
                      Object.defineProperty(window, 'localStorage', {
                        get() { throw new DOMException('Blocked', 'SecurityError'); }
                      });
                    })();"""
                ])
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 40, "body": fixtures["CORE_PAYLOAD"]},
                    "performance": {"status": 200, "delayMs": 40, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                }, tr, api_state, port)
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_timeout(450)
                pv = page.locator("#portfolio-value").text_content() or ""
                ok = "112,500" in pv and not pe
                record_scenario(
                    "blocked_storage_loads_cleanly_390",
                    ok,
                    {"portfolioValue": pv.strip(), "counts": tr["counts"]},
                    pe,
                    "SecurityError from blocked localStorage must not stop portfolio loading.",
                )
                ctx.close()

                # 11. Pending member session must not flash guest watchlist
                ctx, page, pe, ce = new_ctx(1440, 900, [
                    """(() => {
                      localStorage.setItem('sethiWatchlist', JSON.stringify(['GUESTCO']));
                      localStorage.setItem('sethiway-member-session', JSON.stringify({ access_token: 'synthetic', user: { id: 'member-1' } }));
                    })();"""
                ])
                tr = {}
                setup_base_routes(page, fixtures, {
                    "core": {"status": 200, "delayMs": 40, "body": fixtures["CORE_PAYLOAD"]},
                    "performance": {"status": 200, "delayMs": 40, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                }, tr, api_state, port)
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_timeout(350)
                ribbon_hidden = page.locator("#portfolio-watchlist-ribbon").evaluate("el => el.classList.contains('hidden')")
                wl_text = page.locator("#portfolio-watchlist").text_content() or ""
                ok = ribbon_hidden and "GUESTCO" not in wl_text and not pe
                record_scenario(
                    "pending_member_session_hides_guest_watchlist",
                    ok,
                    {"ribbonHidden": ribbon_hidden, "watchlistText": wl_text.strip()},
                    pe,
                    "While a stored member session is unresolved, guest sethiWatchlist tickers must not be shown.",
                )
                ctx.close()

                # 12. Responsive viewport checks (320, 390, 1440) + Holdings search & Lab tab keyboard access
                vp_metrics = {}
                vp_ok = True
                for w, h in [(320, 700), (390, 844), (1440, 900)]:
                    ctx, page, pe, ce = new_ctx(w, h)
                    tr = {}
                    setup_base_routes(page, fixtures, {
                        "core": {"status": 200, "delayMs": 30, "body": fixtures["CORE_PAYLOAD"]},
                        "performance": {"status": 200, "delayMs": 30, "body": fixtures["PERFORMANCE_PAYLOAD"]},
                        "fx": {"status": 200, "delayMs": 30, "body": fixtures["FX_PAYLOAD"]},
                    }, tr, api_state, port)
                    page.goto(base_url, wait_until="domcontentloaded")
                    page.wait_for_timeout(350)
                    search = page.locator("#holding-search")
                    search.fill("NOVA")
                    visible_rows = page.locator("#holdings-table tr:not([hidden])").count()
                    search.fill("")
                    overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                    page.locator('[data-lab-tab="fx"]').focus()
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(250)
                    fx_val = page.locator("#fx-foreign-weight").text_content() or ""
                    vp_metrics[f"{w}x{h}"] = {
                        "overflowPx": overflow,
                        "searchVisibleRowsForNOVA": visible_rows,
                        "fxWeightAfterKeyboardTab": fx_val.strip(),
                        "pageErrors": pe,
                    }
                    if overflow > 0 or visible_rows != 1 or "28.0%" not in fx_val or pe:
                        vp_ok = False
                    ctx.close()
                record_scenario(
                    "responsive_and_keyboard_journeys_320_390_1440",
                    vp_ok,
                    vp_metrics,
                    [],
                    "Checks holdings search, keyboard Portfolio Lab tab switch, FX render, and overflow at 320/390/1440 px.",
                )

                browser.close()
        finally:
            server.shutdown()

    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "verify"], default="verify")
    parser.add_argument("--executable-path", default="/usr/bin/google-chrome")
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()

    exe = args.executable_path if args.executable_path and os.path.exists(args.executable_path) else None

    if args.mode == "baseline":
        with tempfile.NamedTemporaryFile(suffix=".html", delete=False) as tf:
            html = subprocess.check_output(["git", "show", "a3079e0196cfd2ca05afdd69acc8982d3f4608f9:sethiportfolio.html"], cwd=REPO_ROOT)
            tf.write(html)
            target = Path(tf.name)
        try:
            res = run_suite(target, "baseline", exe)
        finally:
            target.unlink(missing_ok=True)
    else:
        res = run_suite(REPO_ROOT / "sethiportfolio.html", "verify", exe)

    out_path = Path(args.json_out) if args.json_out else REPO_ROOT / "tests/sw37/results" / f"{args.mode}-browser.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")

    print(f"SW-37 Browser Suite ({args.mode}): {res['summary']['passed']}/{res['summary']['total']} PASS, {res['summary']['failed']} FAIL")
    for s in res["scenarios"]:
        print(f"  [{s['status']}] {s['name']}")
    print(f"Results written to {out_path}")

    if args.mode == "verify" and res["summary"]["failed"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
