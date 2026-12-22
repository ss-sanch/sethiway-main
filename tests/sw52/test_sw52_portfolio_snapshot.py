#!/usr/bin/env python3
"""SW-52 — Offline Playwright diagnostic suite for sethiportfolio.html.

Traces initial render -> 1M baseline -> Risk (in-page and SethiQuant handoff)
-> return with synthetic local fixtures across 320x700, 390x844, 1440x900 and
1920x911 (Muse SW-51 reported width), plus delayed refresh, stale response,
mismatched core endpoints, partial quotes, cash-flow return definitions,
zero exposure coverage, timezone consistency, storage-blocked and SW-28 scope
comparison.

All external hosts are intercepted locally. No live requests, credentials,
personal holdings or app edits.

Usage:
    python3 tests/sw52/test_sw52_portfolio_snapshot.py
    python3 tests/sw52/test_sw52_portfolio_snapshot.py --json-out /tmp/sw52.json --screenshot-dir /tmp/sw52_shots
    python3 tests/sw52/test_sw52_portfolio_snapshot.py --strict
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "sw52-snapshot-fixtures.json"
CACHE_KEY = "sethiPortfolio:core:v1:fundamental"

# Minimal offline utility substitute so grids/hidden/spacing are inspectable without Tailwind CDN.
# Explicitly NOT a substitute for genuine Tailwind rendering.
STUB_TAILWIND_CSS = """
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #f9fafb; color: #111827; line-height: 1.4; }
.hidden, [hidden] { display: none !important; }
.block { display: block; }
.inline-block { display: inline-block; }
.flex { display: flex; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.flex-grow { flex-grow: 1; }
.flex-1 { flex: 1 1 0%; }
.grid { display: grid; }
.grid-cols-1 { grid-template-columns: minmax(0, 1fr); }
.grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.gap-2 { gap: 0.5rem; }
.gap-2\\.5 { gap: 0.625rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
.gap-5 { gap: 1.25rem; }
.space-y-4 > * + * { margin-top: 1rem; }
.min-w-0 { min-width: 0; }
.max-w-\\[1500px\\] { max-width: 1500px; }
.mx-auto { margin-left: auto; margin-right: auto; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.py-1\\.5 { padding-top: 0.375rem; padding-bottom: 0.375rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
.py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
.p-3 { padding: 0.75rem; }
.p-4 { padding: 1rem; }
.p-5 { padding: 1.25rem; }
.bg-white { background: #fff; }
.bg-gray-50 { background: #f9fafb; }
.bg-gray-100 { background: #f3f4f6; }
.bg-gray-900 { background: #111827; color: #fff; }
.text-white { color: #fff; }
.text-gray-900 { color: #111827; }
.text-gray-700 { color: #374151; }
.text-gray-600 { color: #4b5563; }
.text-gray-500 { color: #6b7280; }
.text-gray-400 { color: #9ca3af; }
.text-gray-300 { color: #d1d5db; }
.text-blue-700 { color: #1d4ed8; }
.text-emerald-700 { color: #047857; }
.text-emerald-600 { color: #059669; }
.text-red-600 { color: #dc2626; }
.text-red-700 { color: #b91c1c; }
.border { border: 1px solid #e5e7eb; }
.border-gray-200 { border-color: #e5e7eb; }
.border-gray-100 { border-color: #f3f4f6; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-2xl { border-radius: 1rem; }
.overflow-x-auto { overflow-x: auto; max-width: 100%; }
.overflow-hidden { overflow: hidden; }
.shadow-sm { box-shadow: 0 1px 2px rgba(0,0,0,0.05); }
.relative { position: relative; }
.absolute { position: absolute; }
.w-full { width: 100%; }
table { border-collapse: collapse; width: 100%; }
img { max-width: 100%; height: auto; }
@media (min-width: 768px) {
  .md\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .md\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .md\\:grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
}
@media (min-width: 1024px) {
  .lg\\:flex-row { flex-direction: row; }
  .lg\\:items-start { align-items: flex-start; }
  .lg\\:justify-between { justify-content: space-between; }
}
@media (min-width: 1280px) {
  .xl\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .xl\\:grid-cols-\\[360px_minmax\\(0\\,1fr\\)\\] { grid-template-columns: 360px minmax(0, 1fr); }
  .xl\\:grid-cols-\\[420px_minmax\\(0\\,1fr\\)\\] { grid-template-columns: 420px minmax(0, 1fr); }
  .xl\\:grid-cols-\\[minmax\\(0\\,0\\.95fr\\)_minmax\\(0\\,1\\.2fr\\)\\] { grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.2fr); }
  .xl\\:grid-cols-\\[minmax\\(0\\,1\\.15fr\\)_minmax\\(0\\,\\.8fr\\)_minmax\\(0\\,\\.95fr\\)\\] { grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.8fr) minmax(0, 0.95fr); }
}
"""

# Records real Plotly calls without fabricating visual chart styling.
STUB_PLOTLY_JS = """
window.__sw52PlotlyCalls = window.__sw52PlotlyCalls || [];
window.Plotly = {
  _render(fn, elOrId, data, layout, config) {
    const el = typeof elOrId === 'string' ? document.getElementById(elOrId) : elOrId;
    const id = typeof elOrId === 'string' ? elOrId : (el && el.id) || '';
    const summary = {
      fn, id,
      traces: (data || []).map(t => ({
        name: t.name || null,
        type: t.type || 'scatter',
        count: Array.isArray(t.x) ? t.x.length : (Array.isArray(t.values) ? t.values.length : 0),
        xFirst: Array.isArray(t.x) && t.x.length ? t.x[0] : null,
        xLast: Array.isArray(t.x) && t.x.length ? t.x[t.x.length - 1] : null,
        yFirst: Array.isArray(t.y) && t.y.length ? t.y[0] : null,
        yLast: Array.isArray(t.y) && t.y.length ? t.y[t.y.length - 1] : null,
        labels: Array.isArray(t.labels) ? t.labels : null,
        values: Array.isArray(t.values) ? t.values : null
      })),
      showlegend: layout ? layout.showlegend : undefined,
      yTitle: layout && layout.yaxis ? layout.yaxis.title : undefined
    };
    window.__sw52PlotlyCalls.push(summary);
    if (el) {
      el.classList.add('js-plotly-plot');
      const labels = summary.traces.map(t => t.name || (t.labels ? t.labels.join('/') : t.type)).join(', ');
      el.innerHTML = `<div style="border:1px dashed #cbd5e1;background:#f8fafc;color:#475569;padding:8px;font-size:11px;border-radius:8px;">[Offline Plotly stub · ${summary.traces.length} trace(s): ${labels}]</div>`;
    }
    return Promise.resolve(el);
  },
  react(el, data, layout, config) { return this._render('react', el, data, layout, config); },
  newPlot(el, data, layout, config) { return this._render('newPlot', el, data, layout, config); },
  purge(elOrId) {
    const el = typeof elOrId === 'string' ? document.getElementById(elOrId) : elOrId;
    if (el) el.innerHTML = '';
  },
  Plots: { resize() {} }
};
"""

STUB_SUPABASE_JS = """
window.supabase = {
  createClient() {
    return {
      auth: {
        getSession: async () => ({ data: { session: null }, error: null }),
        onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }),
        signOut: async () => ({ error: null })
      },
      from: () => ({ select: async () => ({ data: [], error: null }) }),
      rpc: async () => ({ data: null, error: null })
    };
  }
};
"""

CLOCK_INIT_JS = """
(fixedIso) => {
  const fixedMs = Date.parse(fixedIso);
  const RealDate = Date;
  class FixedDate extends RealDate {
    constructor(...args) {
      if (args.length === 0) super(fixedMs);
      else super(...args);
    }
    static now() { return fixedMs; }
    static parse(s) { return RealDate.parse(s); }
    static UTC(...args) { return RealDate.UTC(...args); }
  }
  window.Date = FixedDate;
}
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


class StaticServer:
    def __init__(self, root: Path):
        self.root = root
        handler = functools.partial(QuietHandler, directory=str(root))
        self.httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
        self.httpd.allow_reuse_address = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def __enter__(self) -> "StaticServer":
        self.thread.start()
        return self

    def __exit__(self, *args: Any) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def detect_chrome_executable(explicit: str | None) -> str | None:
    if explicit:
        return explicit
    candidates = ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]
    for c in candidates:
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def capture_portfolio_state(page: Any) -> dict[str, Any]:
    return page.evaluate(
        """() => {
          const text = id => (document.getElementById(id)?.textContent || '').trim();
          const lastPlot = id => {
            const calls = (window.__sw52PlotlyCalls || []).filter(c => c.id === id);
            return calls.length ? calls[calls.length - 1] : null;
          };
          const rangeStates = [...document.querySelectorAll('#performance + section .range-btn')].map(b => ({
            range: b.dataset.range,
            activeClass: b.classList.contains('bg-white'),
            ariaPressed: b.getAttribute('aria-pressed')
          }));
          const seriesCards = [...document.querySelectorAll('[data-series-card]')].map(c => ({
            key: c.dataset.seriesCard,
            label: c.innerText.replace(/\\s+/g, ' ').trim(),
            opacity: getComputedStyle(c).opacity
          }));
          const menuLabels = [...document.querySelectorAll('#series-menu label')].map(l => l.textContent.trim());
          const holdingsRows = [...document.querySelectorAll('#holdings-table tr')].map(tr =>
            [...tr.querySelectorAll('td')].map(td => td.innerText.replace(/\\s+/g, ' ').trim())
          );
          const handoffs = [...document.querySelectorAll('a[href*="portfolio=fundamental"]')].map(a => ({
            href: a.getAttribute('href'),
            text: a.textContent.trim(),
            ariaDisabled: a.getAttribute('aria-disabled')
          }));
          const perfPlot = lastPlot('performance-chart');
          const weightsPlot = lastPlot('weights-chart');
          let cachedMeta = null;
          try {
            const raw = localStorage.getItem('sethiPortfolio:core:v1:fundamental');
            if (raw) {
              const parsed = JSON.parse(raw);
              cachedMeta = {
                savedAt: parsed.savedAt,
                pricing_timestamp: parsed.payload?.snapshot?.pricing_timestamp ?? null,
                portfolio_value: parsed.payload?.snapshot?.portfolio_value ?? null,
                lastDate: parsed.performance?.dates?.at(-1) ?? null
              };
            }
          } catch (e) {
            cachedMeta = { error: String(e) };
          }
          return {
            url: location.href,
            viewport: { w: window.innerWidth, h: window.innerHeight },
            overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
            summary: {
              portfolioName: text('portfolio-name'),
              currencyBanner: document.querySelector('.portfolio-identity p')?.textContent?.trim() || '',
              portfolioValue: text('portfolio-value'),
              totalReturn: text('total-return'),
              vsSp500: text('vs-sp500'),
              sinceDate: text('since-date'),
              dataStatus: text('data-status'),
              holdingsStatus: text('holdings-status'),
              largestPosition: text('largest-position'),
              holdingsCount: text('holdings-count')
            },
            brief: {
              date: text('portfolio-brief-date'),
              benchmark: text('portfolio-brief-benchmark'),
              drivers: text('portfolio-brief-drivers')
            },
            periodReturns: {
              portfolio: text('period-return-portfolio'),
              sp500: text('period-return-sp500'),
              nasdaq: text('period-return-nasdaq'),
              vwrl: text('period-return-vwrl')
            },
            rangeStates,
            seriesCards,
            menuLabels,
            seriesMenuExpandedAttr: document.getElementById('series-menu-btn')?.getAttribute('aria-expanded'),
            perfPlotEndpoints: perfPlot ? perfPlot.traces.map(t => ({
              name: t.name, count: t.count, xFirst: t.xFirst, xLast: t.xLast, yFirst: t.yFirst, yLast: t.yLast
            })) : [],
            weightsPlot: weightsPlot ? weightsPlot.traces[0] : null,
            holdingsRows,
            attribution: {
              period: text('attribution-period'),
              returnPct: text('attribution-return'),
              pnl: text('attribution-pnl'),
              reconciliation: text('attribution-reconciliation')
            },
            risk: {
              status: text('risk-status'),
              topName: text('risk-top-name'),
              topValue: text('risk-top-value'),
              effective: text('risk-effective')
            },
            exposure: {
              status: text('exposure-status'),
              sectorCoverage: text('exposure-sector-coverage'),
              geographyCoverage: text('exposure-geography-coverage'),
              largestCurrency: text('exposure-largest-currency')
            },
            handoffs,
            cachedMeta,
            hasCashMentionInHero: /cash/i.test(document.querySelector('.portfolio-identity')?.innerText || ''),
            hasFlowMentionInHero: /flow|deposit|withdrawal/i.test(document.querySelector('.portfolio-identity')?.innerText || ''),
            hasTimestampInRiskCard: /priced|as of|2026-|1970/i.test(document.getElementById('risk-analytics-card')?.innerText || ''),
            hasTimestampInExposureCard: /priced|as of|2026-|1970/i.test(document.getElementById('exposure-map-card')?.innerText || '')
          };
        }"""
    )


def build_router(
    state: dict[str, Any],
    base_host: str,
    api_handler,
):
    def handle(route):
        url = route.request.url
        parsed = urlparse(url)
        host = parsed.hostname or ""
        path = parsed.path

        if host == base_host or url.startswith("data:") or url.startswith("blob:"):
            route.continue_()
            return

        if host == "cdn.tailwindcss.com":
            js = f"(function(){{const s=document.createElement('style');s.dataset.sw52Stub='tailwind';s.textContent={json.dumps(STUB_TAILWIND_CSS)};(document.head||document.documentElement).appendChild(s);}})();"
            route.fulfill(status=200, content_type="application/javascript", body=js)
            return
        if host == "cdn.plot.ly":
            route.fulfill(status=200, content_type="application/javascript", body=STUB_PLOTLY_JS)
            return
        if host == "cdn.jsdelivr.net":
            route.fulfill(status=200, content_type="application/javascript", body=STUB_SUPABASE_JS)
            return
        if host == "gqqftksplktxfrilltsx.supabase.co":
            route.fulfill(status=200, content_type="application/json", body="[]")
            return
        if host == "api.web3forms.com":
            route.fulfill(status=200, content_type="application/json", body='{"success":true}')
            return
        if host == "sethistock-api.onrender.com":
            state["api_calls"].append({"method": route.request.method, "path": path})
            handled = api_handler(route, path)
            if not handled:
                route.fulfill(status=200, content_type="application/json", body="{}")
            return

        state["unexpected_external"].append(url)
        route.abort()

    return handle


def fulfill_json(route, body: Any, status: int = 200) -> None:
    route.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def make_default_api_handler(fixtures: dict[str, Any], bundle_key: str = "t0", overrides: dict[str, Any] | None = None):
    overrides = overrides or {}

    def handler(route, path: str) -> bool:
        if path in overrides:
            spec = overrides[path]
            if callable(spec):
                spec(route, path)
            else:
                fulfill_json(route, spec)
            return True
        if path == "/api/portfolio/fundamental":
            fulfill_json(route, fixtures[bundle_key]["payload"])
            return True
        if path == "/api/portfolio/fundamental/performance":
            fulfill_json(route, fixtures[bundle_key]["performance"])
            return True
        if path == "/api/portfolio/fundamental/attribution":
            fulfill_json(route, fixtures["t0"]["attribution"])
            return True
        if path == "/api/portfolio/fundamental/exposures":
            fulfill_json(route, fixtures["t0"]["exposures"])
            return True
        if path == "/api/portfolio/fundamental/risk-analytics":
            fulfill_json(route, fixtures["t0"]["risk"])
            return True
        if path == "/api/portfolio/fundamental/fx-analytics":
            fulfill_json(route, fixtures["t0"]["fx"])
            return True
        if path == "/api/portfolio/fundamental/journal":
            fulfill_json(route, fixtures["t0"]["journal"])
            return True
        if path == "/api/portfolio/fundamental/transactions":
            fulfill_json(route, fixtures["t0"]["transactions"])
            return True
        return False

    return handler


def run_suite(args: argparse.Namespace) -> int:
    fixtures = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    fixed_iso = fixtures["meta"]["fixedClockIso"]
    fixed_ms = int(time.mktime(time.strptime(fixed_iso, "%Y-%m-%dT%H:%M:%SZ")))
    # Exact UTC epoch ms without local TZ skew:
    import calendar
    fixed_ms = calendar.timegm(time.strptime(fixed_iso, "%Y-%m-%dT%H:%M:%SZ")) * 1000

    chrome_path = detect_chrome_executable(args.executable_path)
    screenshot_dir = Path(args.screenshot_dir) if args.screenshot_dir else None
    if screenshot_dir:
        screenshot_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, Any] = {
        "meta": {
            "task": "SW-52",
            "fixedClockIso": fixed_iso,
            "chromeExecutable": chrome_path or "playwright-default",
            "stylingNote": "Offline substitute Tailwind CSS and Plotly stub used; genuine CDN styles and chart rendering remain unverified."
        },
        "scenarios": [],
        "invariants": [],
        "defects": [],
        "totals": {"unexpected_external": 0, "page_errors": 0, "console_errors": 0}
    }

    def add_invariant(sid: str, label: str, ok: bool, detail: str = "") -> None:
        if not ok:
            raise AssertionError(f"INVARIANT FAILED [{sid}] {label}: {detail}")
        results["invariants"].append({"id": sid, "label": label, "detail": detail})
        print(f"PASS [INVARIANT {sid}] {label}" + (f" — {detail}" if detail else ""))

    def add_defect(did: str, label: str, detail: str) -> None:
        results["defects"].append({"id": did, "label": label, "detail": detail})
        print(f"DEFECT [{did}] {label} — {detail}")

    def open_context(browser, vp: dict[str, int], api_handler, timezone_id: str = "Europe/London", block_storage: bool = False, seed_cache: dict[str, Any] | None = None):
        ctx = browser.new_context(viewport=vp, timezone_id=timezone_id)
        state: dict[str, Any] = {"api_calls": [], "unexpected_external": [], "page_errors": [], "console_errors": []}
        ctx.add_init_script(f"({CLOCK_INIT_JS})({json.dumps(fixed_iso)});")
        if block_storage:
            ctx.add_init_script("""
              Object.defineProperty(window, 'localStorage', {
                get() { throw new DOMException('Storage blocked by fixture', 'SecurityError'); }
              });
            """)
        elif seed_cache is not None:
            ctx.add_init_script(f"""
              if (!window.__sw52Seeded) {{
                window.__sw52Seeded = true;
                try {{ localStorage.setItem({json.dumps(CACHE_KEY)}, {json.dumps(json.dumps(seed_cache))}); }} catch (e) {{}}
              }}
            """)
        ctx.route("**/*", build_router(state, "127.0.0.1", api_handler))
        page = ctx.new_page()
        page.on("pageerror", lambda err: state["page_errors"].append(str(err)))
        def on_console(msg):
            if msg.type == "error":
                # Ignore intentional simulated-error console.error logs registered by tests
                if not any(tag in msg.text for tag in state.get("expected_console_substrings", [])):
                    state["console_errors"].append(msg.text)
        page.on("console", on_console)
        return ctx, page, state

    def tally(state: dict[str, Any], name: str) -> None:
        results["totals"]["unexpected_external"] += len(state["unexpected_external"])
        results["totals"]["page_errors"] += len(state["page_errors"])
        results["totals"]["console_errors"] += len(state["console_errors"])
        if state["unexpected_external"]:
            raise AssertionError(f"{name}: unexpected external requests: {state['unexpected_external']}")
        if state["page_errors"]:
            raise AssertionError(f"{name}: page errors: {state['page_errors']}")
        if state["console_errors"]:
            raise AssertionError(f"{name}: unexpected console errors: {state['console_errors']}")

    all_viewports = [
        {"width": 320, "height": 700, "tag": "320x700"},
        {"width": 390, "height": 844, "tag": "390x844"},
        {"width": 1440, "height": 900, "tag": "1440x900"},
        {"width": 1920, "height": 911, "tag": "1920x911"},
    ]
    pair_viewports = [all_viewports[1], all_viewports[2]]

    with StaticServer(REPO_ROOT) as server, sync_playwright() as p:
        launch_kwargs: dict[str, Any] = {"headless": True}
        if chrome_path:
            launch_kwargs["executable_path"] = chrome_path
        browser = p.chromium.launch(**launch_kwargs)
        results["meta"]["browserVersion"] = browser.version

        try:
            # 1) Fixed prices: Initial render -> 1M selection -> in-page Risk -> Return -> SethiQuant handoff -> Back
            for vp in all_viewports:
                tag = vp["tag"]
                ctx, page, state = open_context(browser, {"width": vp["width"], "height": vp["height"]}, make_default_api_handler(fixtures, "t0"))
                page.goto(f"{server.base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('portfolio-value').textContent === '£108,000'")
                page.wait_for_timeout(150)
                s_init = capture_portfolio_state(page)

                # Keyboard activate 1M button in Performance hero
                btn_1m = page.locator("#performance + section .range-btn[data-range='1M']")
                btn_1m.focus()
                focused_1m = page.evaluate("() => document.activeElement?.dataset?.range === '1M'")
                page.keyboard.press("Enter")
                page.wait_for_function("() => document.getElementById('period-return-portfolio').textContent !== '+8.00%'")
                s_1m = capture_portfolio_state(page)

                # Open Portfolio Lab -> Risk & Exposure
                risk_tab = page.locator("[data-lab-tab='risk']")
                risk_tab.focus()
                page.keyboard.press("Enter")
                page.wait_for_function("() => /^2 invested holdings/.test(document.getElementById('risk-status').textContent)")
                page.wait_for_timeout(120)
                s_risk = capture_portfolio_state(page)

                if screenshot_dir and tag in ("390x844", "1920x911"):
                    page.screenshot(path=str(screenshot_dir / f"sw52_fixed_risk_{tag}.png"), full_page=False)

                # Return to Performance section (in-page): desktop nav link or mobile Menu popover
                desktop_perf_link = page.locator(".site-header__link[href='#performance']")
                if desktop_perf_link.is_visible():
                    desktop_perf_link.click()
                else:
                    page.locator("button.site-header__menu").click()
                    page.locator("#site-header-menu a[href='#performance']").click()
                page.wait_for_timeout(100)
                s_inpage_return = capture_portfolio_state(page)

                # Cross-page handoff to SethiQuant Market Risk Lab
                # Returning to #performance triggers hashchange -> closePortfolioLab(), so re-open Risk tab first.
                risk_closed_on_return = page.locator("#lab-panel-risk").is_hidden()
                if risk_closed_on_return:
                    risk_tab.click()
                    page.wait_for_function("() => !document.getElementById('lab-panel-risk').hidden")
                calls_before_sq = len([c for c in state["api_calls"] if c["path"] == "/api/portfolio/fundamental"])
                sq_link = page.locator("#risk-analytics-card a[href*='sethiquant.html']")
                sq_link.click()
                page.wait_for_url("**/sethiquant.html**")
                page.wait_for_function("() => /2 holdings imported/.test(document.getElementById('portfolio-import-banner')?.textContent || '')")
                sq_state = page.evaluate("""() => ({
                  url: location.href,
                  banner: document.getElementById('portfolio-import-banner')?.textContent?.trim(),
                  portfolioValueInput: document.getElementById('portfolio-value')?.value,
                  overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                  positions: [...document.querySelectorAll('#positions input')].map(i => i.value)
                })""")
                calls_after_sq = len([c for c in state["api_calls"] if c["path"] == "/api/portfolio/fundamental"])

                # Browser Back to SethiPortfolio
                page.go_back(wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('portfolio-value').textContent === '£108,000'")
                page.wait_for_timeout(150)
                s_back = capture_portfolio_state(page)

                tally(state, f"fixed_prices_{tag}")
                ctx.close()

                results["scenarios"].append({
                    "name": f"fixed_prices_risk_return_{tag}",
                    "steps": {
                        "initial_SI": s_init,
                        "selected_1M": s_1m,
                        "inpage_risk": s_risk,
                        "inpage_return": s_inpage_return,
                        "sethiquant_handoff": sq_state,
                        "browser_back": s_back
                    },
                    "sethiquantRefetchedFundamental": calls_after_sq > calls_before_sq,
                    "focused1M": focused_1m
                })

                add_invariant(
                    f"BW-{tag}-FIXED",
                    f"Fixed-price render -> 1M -> Risk -> return -> SethiQuant -> Back at {tag}",
                    (
                        s_init["summary"]["portfolioValue"] == "£108,000"
                        and s_init["summary"]["totalReturn"] == "+8.00%"
                        and s_init["summary"]["vsSp500"] == "+3.00pp"
                        and s_init["periodReturns"]["portfolio"] == "+8.00%"
                        and s_init["brief"]["date"] == "18 Nov 2026 to 18 Dec 2026"
                        and focused_1m
                        and s_1m["periodReturns"]["portfolio"] != s_init["periodReturns"]["portfolio"]
                        and s_1m["summary"]["totalReturn"] == "+8.00%"
                        and s_1m["perfPlotEndpoints"][0]["xFirst"] == "2026-11-18"
                        and s_inpage_return["summary"]["portfolioValue"] == "£108,000"
                        and sq_state["portfolioValueInput"] == "86400"
                        and "20.0% cash excluded" in (sq_state["banner"] or "")
                        and calls_after_sq == calls_before_sq + 1
                        and s_back["summary"]["portfolioValue"] == "£108,000"
                        and s_back["summary"]["dataStatus"].startswith("Saved data")
                    ),
                    f"overflow init={s_init['overflowPx']}px risk={s_risk['overflowPx']}px back={s_back['overflowPx']}px; SQ value={sq_state['portfolioValueInput']}; back={s_back['summary']['dataStatus']}"
                )
                if tag == "1440x900":
                    has_aria_pressed = any(r["ariaPressed"] is not None for r in s_1m["rangeStates"])
                    menu_mismatch = s_init["menuLabels"][0] != "Sethi Fundamental"
                    if not has_aria_pressed or s_init["seriesMenuExpandedAttr"] is None:
                        add_defect("B1", "Range buttons omit aria-pressed and Series menu button omits aria-expanded", f"ariaPressed={has_aria_pressed}, seriesMenuAriaExpanded={s_init['seriesMenuExpandedAttr']}")
                    if menu_mismatch:
                        add_defect("B2", "Legend wording differs between Series menu and swatch cards", f"menu[0]='{s_init['menuLabels'][0]}' vs card[0]='{s_init['seriesCards'][0]['label']}'")
                    if not s_risk["hasTimestampInRiskCard"] or not s_risk["hasTimestampInExposureCard"]:
                        add_defect("B3", "Risk and Exposure cards display no pricing_timestamp / as-of date", f"riskHasTs={s_risk['hasTimestampInRiskCard']}, exposureHasTs={s_risk['hasTimestampInExposureCard']}")
                    if not s_init["hasCashMentionInHero"] or not s_init["hasFlowMentionInHero"]:
                        add_defect("B4", "Hero summary omits cash weight and external-flow disclosure", f"cashInHero={s_init['hasCashMentionInHero']}, flowInHero={s_init['hasFlowMentionInHero']}")
                    if calls_after_sq > calls_before_sq:
                        add_defect("B5", "SethiQuant handoff re-fetches /fundamental independently with no snapshot version/timestamp", f"fundamental calls before={calls_before_sq}, after={calls_after_sq}")
                    if s_back["rangeStates"][3]["activeClass"] and not s_back["rangeStates"][0]["activeClass"]:
                        add_invariant("BW-BACK-RANGE", "Browser Back reloads from 5-min cache and resets selected range from 1M back to SI", True, "range=SI, cache hit")

            # 2) Delayed refresh race across ALL 4 viewports
            for vp in all_viewports:
                tag = vp["tag"]
                held_routes: list[tuple[str, Any]] = []
                def delayed_handler(route, path: str) -> bool:
                    if path in ("/api/portfolio/fundamental", "/api/portfolio/fundamental/performance"):
                        held_routes.append((path, route))
                        return True
                    if path == "/api/portfolio/fundamental/exposures":
                        fulfill_json(route, fixtures["t1"]["exposures"])
                        return True
                    if path == "/api/portfolio/fundamental/risk-analytics":
                        fulfill_json(route, fixtures["t1"]["risk"])
                        return True
                    if path == "/api/portfolio/fundamental/attribution":
                        fulfill_json(route, fixtures["t0"]["attribution"])
                        return True
                    return False

                expired_seed = {
                    "savedAt": fixed_ms + fixtures["meta"]["expiredSavedAtOffsetMs"],
                    "payload": fixtures["t0"]["payload"],
                    "performance": fixtures["t0"]["performance"]
                }
                ctx, page, state = open_context(browser, {"width": vp["width"], "height": vp["height"]}, delayed_handler, seed_cache=expired_seed)
                page.goto(f"{server.base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('portfolio-value').textContent === '£108,000'")
                page.wait_for_function("() => /checking for updates/.test(document.getElementById('data-status').textContent)")

                # Load T0 Attribution AND T1 Risk while Core T1 is still pending
                page.locator("[data-lab-tab='performance']").click()
                page.wait_for_function("() => /18 Dec 2026/.test(document.getElementById('attribution-period').textContent)")
                page.locator("[data-lab-tab='risk']").click()
                page.wait_for_function("() => /^3 invested holdings/.test(document.getElementById('risk-status').textContent)")
                s_mid = capture_portfolio_state(page)
                if screenshot_dir and tag == "1440x900":
                    page.screenshot(path=str(screenshot_dir / "sw52_delayed_mixed_1440x900.png"), full_page=False)

                # Now release delayed Core T1 responses
                for rpath, route in held_routes:
                    if rpath == "/api/portfolio/fundamental":
                        fulfill_json(route, fixtures["t1"]["payload"])
                    else:
                        fulfill_json(route, fixtures["t1"]["performance"])
                page.wait_for_function("() => document.getElementById('portfolio-value').textContent === '£112,000'")
                page.wait_for_timeout(120)
                # Return to Attribution tab to verify it did NOT refresh or guard T0 vs T1
                page.locator("[data-lab-tab='performance']").click()
                page.wait_for_timeout(120)
                s_after = capture_portfolio_state(page)

                tally(state, f"delayed_refresh_{tag}")
                ctx.close()

                results["scenarios"].append({
                    "name": f"delayed_refresh_mixed_{tag}",
                    "midRefresh": s_mid,
                    "afterRefresh": s_after
                })
                assert s_mid["summary"]["portfolioValue"] == "£108,000"
                assert s_mid["risk"]["status"].startswith("3 invested holdings")
                assert s_after["summary"]["portfolioValue"] == "£112,000"
                assert "18 Dec 2026" in s_after["attribution"]["period"]
                if tag == "1440x900":
                    add_defect(
                        "BW-D7",
                        "Delayed refresh mixes T0 Core with T1 Risk mid-flight and leaves T0 Attribution stale after Core T1 arrives",
                        f"mid: hero={s_mid['summary']['portfolioValue']} vs risk='{s_mid['risk']['status'].split('·')[0].strip()}'; after: hero={s_after['summary']['portfolioValue']} vs attribution='{s_after['attribution']['period']}'"
                    )

            # 3) Stale live response overwriting newer expired cache
            for vp in pair_viewports:
                tag = vp["tag"]
                expired_seed = {
                    "savedAt": fixed_ms + fixtures["meta"]["expiredSavedAtOffsetMs"],
                    "payload": fixtures["t0"]["payload"],
                    "performance": fixtures["t0"]["performance"]
                }
                ctx, page, state = open_context(browser, {"width": vp["width"], "height": vp["height"]}, make_default_api_handler(fixtures, "stale_older"), seed_cache=expired_seed)
                page.goto(f"{server.base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('portfolio-value').textContent === '£103,000'")
                s_stale = capture_portfolio_state(page)
                tally(state, f"stale_overwrite_{tag}")
                ctx.close()
                results["scenarios"].append({"name": f"stale_response_overwrite_{tag}", "state": s_stale})
                assert s_stale["cachedMeta"]["pricing_timestamp"] == "2026-12-11T16:00:00Z"
                if tag == "1440x900":
                    add_defect("BW-D6", "Stale live response (11 Dec) silently overwrote expired newer cache (18 Dec) and updated savedAt", f"dom={s_stale['summary']['portfolioValue']}, status='{s_stale['summary']['dataStatus']}', cacheTs={s_stale['cachedMeta']['pricing_timestamp']}")

            # 4) Mismatched Core endpoints (T1 USD + T0 GBP)
            for vp in pair_viewports:
                tag = vp["tag"]
                ctx, page, state = open_context(browser, {"width": vp["width"], "height": vp["height"]}, make_default_api_handler(fixtures, "mismatched_core"))
                page.goto(f"{server.base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('portfolio-value').textContent === '£112,000'")
                s_mm = capture_portfolio_state(page)
                tally(state, f"mismatched_core_{tag}")
                ctx.close()
                results["scenarios"].append({"name": f"mismatched_core_{tag}", "state": s_mm})
                assert s_mm["summary"]["vsSp500"] == "+7.00pp"
                assert "$6,400.00" in " ".join(s_mm["holdingsRows"][0])
                if tag == "1440x900":
                    add_defect("BW-D5", "Mismatched Core dates (22 Dec vs 18 Dec) and currencies (USD vs GBP) rendered together", f"hero={s_mm['summary']['portfolioValue']}, vsSp500={s_mm['summary']['vsSp500']}, holdingsTs='{s_mm['summary']['holdingsStatus']}', brief='{s_mm['brief']['benchmark']}', row0Pnl='{s_mm['holdingsRows'][0][5]}'")

            # 5) Partial quotes
            for vp in pair_viewports:
                tag = vp["tag"]
                ctx, page, state = open_context(browser, {"width": vp["width"], "height": vp["height"]}, make_default_api_handler(fixtures, "partial_quotes"))
                page.goto(f"{server.base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('period-return-portfolio').textContent === '-100.00%'")
                s_pq = capture_portfolio_state(page)
                if screenshot_dir and tag == "390x844":
                    page.screenshot(path=str(screenshot_dir / "sw52_partial_quotes_390x844.png"), full_page=False)
                tally(state, f"partial_quotes_{tag}")
                ctx.close()
                results["scenarios"].append({"name": f"partial_quotes_{tag}", "state": s_pq})
                assert s_pq["periodReturns"]["sp500"] == "-100.00%"
                assert s_pq["summary"]["vsSp500"] == "—"
                assert s_pq["periodReturns"]["nasdaq"] == "—"
                if tag == "1440x900":
                    add_defect("BW-D2-D4", "Partial quotes produce -100.00%, shifted VWRL baseline, $0.00/£0.00/0.00% fabrication and 1970 timestamp", f"port={s_pq['periodReturns']['portfolio']}, vwrl={s_pq['periodReturns']['vwrl']}, vsSp={s_pq['summary']['vsSp500']}, ts='{s_pq['summary']['holdingsStatus']}', acmeRow={s_pq['holdingsRows'][0][2:6]}, brktReturn={s_pq['holdingsRows'][1][4]}")

            # 6) Cash-flow return definition divergence
            for vp in pair_viewports:
                tag = vp["tag"]
                ctx, page, state = open_context(browser, {"width": vp["width"], "height": vp["height"]}, make_default_api_handler(fixtures, "cash_flow_definition"))
                page.goto(f"{server.base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('total-return').textContent === '+29.60%'")
                s_cf = capture_portfolio_state(page)
                tally(state, f"cash_flow_{tag}")
                ctx.close()
                results["scenarios"].append({"name": f"cash_flow_definition_{tag}", "state": s_cf})
                assert s_cf["summary"]["vsSp500"] == "+19.60pp"
                assert s_cf["periodReturns"]["portfolio"] == "+8.00%"
                if tag == "1440x900":
                    add_defect("BW-D1", "Cash-flow scenario exposes +29.60% simple vs +8.00% TWR and +19.60pp #vs-sp500", f"totalReturn={s_cf['summary']['totalReturn']}, periodPortfolio={s_cf['periodReturns']['portfolio']}, vsSp500={s_cf['summary']['vsSp500']}")

            # 7) Zero exposure coverage (links to SW-51 Muse report)
            for vp in (all_viewports[1], all_viewports[3]):
                tag = vp["tag"]
                ctx, page, state = open_context(browser, {"width": vp["width"], "height": vp["height"]}, make_default_api_handler(fixtures, "t0", {"/api/portfolio/fundamental/exposures": fixtures["exposures_zero_coverage"]}))
                page.goto(f"{server.base_url}/sethiportfolio.html#lab-risk", wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('exposure-sector-coverage').textContent === '0.0%'")
                s_zc = capture_portfolio_state(page)
                tally(state, f"zero_coverage_{tag}")
                ctx.close()
                results["scenarios"].append({"name": f"zero_coverage_{tag}", "state": s_zc})
                add_invariant(f"BW-ZERO-COV-{tag}", f"Zero sector/geography coverage renders 0.0% cleanly with fallback note at {tag}", s_zc["exposure"]["sectorCoverage"] == "0.0%" and s_zc["exposure"]["geographyCoverage"] == "0.0%" and "metadata fallback: ACME, BRKT" in s_zc["exposure"]["status"], f"overflow={s_zc['overflowPx']}px")

            # 8) SW-28 scope comparison (80% total, 0% cash)
            for vp in pair_viewports:
                tag = vp["tag"]
                ctx, page, state = open_context(browser, {"width": vp["width"], "height": vp["height"]}, make_default_api_handler(fixtures, "sw28_incomplete"))
                page.goto(f"{server.base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('portfolio-value').textContent === '£108,000'")
                s_sw28 = capture_portfolio_state(page)
                tally(state, f"sw28_compare_{tag}")
                ctx.close()
                results["scenarios"].append({"name": f"sw28_incomplete_{tag}", "state": s_sw28})
                all_enabled = all(h["href"] and h["ariaDisabled"] != "true" for h in s_sw28["handoffs"])
                add_invariant(f"BW-SW28-{tag}", f"Main leaves both Risk Lab handoffs enabled for 80% snapshot (unlike SW-28) at {tag}", all_enabled and len(s_sw28["handoffs"]) == 2, f"handoffs={len(s_sw28['handoffs'])}")

            # 9) Timezone consistency check: America/New_York vs Europe/London
            tz_readings: dict[str, dict[str, str]] = {}
            for tz in ("Europe/London", "America/New_York"):
                ctx, page, state = open_context(browser, {"width": 1440, "height": 900}, make_default_api_handler(fixtures, "t0"), timezone_id=tz)
                page.goto(f"{server.base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_function("() => document.getElementById('portfolio-value').textContent === '£108,000'")
                s_tz = capture_portfolio_state(page)
                tz_readings[tz] = {"dataStatus": s_tz["summary"]["dataStatus"], "holdingsStatus": s_tz["summary"]["holdingsStatus"]}
                tally(state, f"tz_{tz}")
                ctx.close()
            results["scenarios"].append({"name": "timezone_comparison", "readings": tz_readings})
            assert tz_readings["Europe/London"]["dataStatus"] == tz_readings["America/New_York"]["dataStatus"]
            assert tz_readings["Europe/London"]["holdingsStatus"] != tz_readings["America/New_York"]["holdingsStatus"]
            add_defect("BW-D8", "Holdings pricing timestamp shifts with browser timezone while data-status stays UK time", f"London='{tz_readings['Europe/London']['holdingsStatus']}' vs NY='{tz_readings['America/New_York']['holdingsStatus']}'")

            # 10) Blocked storage + HTTP 500 failure resilience
            for vp in pair_viewports:
                tag = vp["tag"]
                ctx, page, state = open_context(
                    browser,
                    {"width": vp["width"], "height": vp["height"]},
                    make_default_api_handler(fixtures, "t0", {
                        "/api/portfolio/fundamental": lambda r, _: fulfill_json(r, {"detail": "Simulated 500"}, 500),
                        "/api/portfolio/fundamental/performance": lambda r, _: fulfill_json(r, {"detail": "Simulated 500"}, 500),
                    }),
                    block_storage=True,
                )
                state["expected_console_substrings"] = ["SethiPortfolio core load failed", "status of 500"]
                page.goto(f"{server.base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_function("() => /temporarily unavailable/.test(document.getElementById('data-status').textContent)")
                s_err = capture_portfolio_state(page)
                tally(state, f"blocked_500_{tag}")
                ctx.close()
                results["scenarios"].append({"name": f"blocked_storage_500_{tag}", "state": s_err})
                add_invariant(f"BW-ERR-{tag}", f"Blocked storage + HTTP 500 degrades cleanly without uncaught page errors at {tag}", "temporarily unavailable" in s_err["summary"]["dataStatus"] and s_err["summary"]["portfolioValue"] == "Loading…", f"status='{s_err['summary']['dataStatus']}'")

        finally:
            browser.close()

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote JSON trace to {out_path}")

    print(
        f"\nSW-52 Playwright summary: {len(results['invariants'])} invariants PASS, "
        f"{len(results['defects'])} baseline defect checks REPRODUCED, "
        f"unexpected_external={results['totals']['unexpected_external']}, "
        f"page_errors={results['totals']['page_errors']}, "
        f"console_errors={results['totals']['console_errors']}."
    )
    if args.strict and results["defects"]:
        print(f"--strict mode: failing because {len(results['defects'])} defects remain unfixed.", file=sys.stderr)
        return 1
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SW-52 offline Playwright diagnostic suite")
    parser.add_argument("--json-out", help="Write full step-by-step capture trace JSON to this path")
    parser.add_argument("--screenshot-dir", help="Save private visual inspection PNGs here (do not commit)")
    parser.add_argument("--executable-path", help="Path to Chrome/Chromium executable")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any baseline defect reproduces")
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(run_suite(parse_args()))
