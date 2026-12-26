#!/usr/bin/env python3
"""Offline verification suite for SW-31 (runtime SethiStock Valuation 2.0).

Compares the working branch against the pinned base commit
(a3079e0196cfd2ca05afdd69acc8982d3f4608f9) using local synthetic fixtures only.
No live network requests are permitted. External CDNs are either aborted
(offline fallback CSS and unavailable-chart state) or intercepted with a
clearly-labelled Plotly capture stub solely to verify identical plot
arguments and measure layout geometry.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import socketserver
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import Page, Route, sync_playwright

BASE_SHA = "a3079e0196cfd2ca05afdd69acc8982d3f4608f9"
REPO_ROOT = Path(__file__).resolve().parents[2]
API_ORIGIN = "https://sethistock-api.onrender.com"
MACRO_ORIGIN = "https://sethimacro.onrender.com"
PLOTLY_URL = "https://cdn.plot.ly/plotly-2.27.0.min.js"

# Synthetic Plotly capture stub: records arguments passed to Plotly.react/newPlot/relayout/resize
# and inserts a sized placeholder for geometry checks. NOT real Plotly rendering.
PLOTLY_CAPTURE_STUB = r"""
window.__plotlyCalls = [];
window.__plotlyRelayouts = [];
window.__plotlyResizes = [];
function _renderStub(target, data, layout, config, method) {
  const el = typeof target === 'string' ? document.getElementById(target) : target;
  window.__plotlyCalls.push({
    method,
    id: el ? el.id : String(target),
    data: JSON.parse(JSON.stringify(data || [])),
    layout: JSON.parse(JSON.stringify(layout || {})),
    config: JSON.parse(JSON.stringify(config || {}))
  });
  if (el) {
    el._fullLayout = { shapes: JSON.parse(JSON.stringify((layout && layout.shapes) || [])) };
    const w = Math.max(120, el.clientWidth || 300);
    const h = Math.max(160, el.clientHeight || 260);
    el.innerHTML = `<div class="svg-container" data-stub="plotly" style="width:${w}px;max-width:100%;height:${h}px;background:#f8fafc;border:1px dashed #cbd5e1;display:flex;align-items:center;justify-content:center;font-size:12px;color:#475569;box-sizing:border-box;">Plotly capture stub (${w}&times;${h})</div>`;
  }
  return Promise.resolve(el);
}
window.Plotly = {
  newPlot: (t, d, l, c) => _renderStub(t, d, l, c, 'newPlot'),
  react: (t, d, l, c) => _renderStub(t, d, l, c, 'react'),
  relayout: (t, u) => { window.__plotlyRelayouts.push({ id: t && t.id, update: u }); return Promise.resolve(t); },
  purge: (el) => { if (el) el.innerHTML = ''; },
  Plots: {
    resize: (el) => { window.__plotlyResizes.push(el ? el.id : null); return Promise.resolve(el); }
  }
};
"""

STOCK_FIXTURES: dict[str, dict[str, Any]] = {
    "TESTCO": {
        "ticker": "TESTCO",
        "current_price": 180.0,
        "price": 180.0,
        "change": 2.4,
        "pct_change": 1.35,
        "summary": "Synthetic company fixture used for offline SW-31 checks.",
        "fcf": 12_000_000_000,
        "shares": 1_000_000_000,
        "ebitda": 20_000_000_000,
        "stats": {
            "price": 180.0,
            "mkt_cap": "$180.0B",
            "pe": 22.5,
            "fwd_pe": 20.1,
            "pb": 4.2,
            "ps": 3.8,
            "ev_ebitda": 9.4,
            "fiftyTwoWeekLow": 130.0,
            "fiftyTwoWeekHigh": 210.0,
            "beta": 1.05,
        },
        "risk_profile": {"daily_var_95": -2.1, "annualized_volatility": 24.5},
        "dupont_analysis": {
            "net_profit_margin": 18.2,
            "asset_turnover": 0.9,
            "equity_multiplier": 2.1,
            "calculated_roe": 34.4,
        },
        "financials": {"years": [], "revenue": [], "net_income": [], "fcf": []},
        "insiders": [],
        "updated_at": "2026-12-25T16:00:00Z",
    },
    "FAILDCF": {
        "ticker": "FAILDCF",
        "current_price": 45.0,
        "price": 45.0,
        "change": -0.5,
        "pct_change": -1.1,
        "summary": "Synthetic zero-FCF fixture to verify the valuation warning banner.",
        "fcf": 0,
        "shares": 500_000_000,
        "ebitda": 0,
        "stats": {
            "price": 45.0,
            "mkt_cap": "$22.5B",
            "fiftyTwoWeekLow": 30.0,
            "fiftyTwoWeekHigh": 60.0,
        },
        "financials": {"years": [], "revenue": [], "net_income": [], "fcf": []},
        "insiders": [],
        "updated_at": "2026-12-25T16:00:00Z",
    },
    "BIGVAL": {
        "ticker": "BIGVAL",
        "current_price": 12450.0,
        "price": 12450.0,
        "change": 115.0,
        "pct_change": 0.93,
        "summary": "Synthetic high-price fixture to check long-value overflow.",
        "fcf": 980_000_000_000,
        "shares": 1_000_000_000,
        "ebitda": 1_500_000_000_000,
        "stats": {
            "price": 12450.0,
            "mkt_cap": "$12.45T",
            "ev_ebitda": 12.0,
            "fiftyTwoWeekLow": 8500.0,
            "fiftyTwoWeekHigh": 14900.0,
            "beta": 1.1,
        },
        "financials": {"years": [], "revenue": [], "net_income": [], "fcf": []},
        "insiders": [],
        "updated_at": "2026-12-25T16:00:00Z",
    },
}

CHART_FIXTURE = {
    "dates": ["2026-01-02", "2026-06-01", "2026-12-24"],
    "opens": [150.0, 165.0, 177.5],
    "highs": [155.0, 170.0, 182.0],
    "lows": [148.0, 162.0, 176.0],
    "closes": [152.0, 168.0, 180.0],
    "volumes": [1000000, 1200000, 950000],
}

JS_FILES = [
    "sethistock-valuation-v2.js",
    "sethistock-valuation-v2-polish.js",
    "sethistock-valuation-v2-visual-polish.js",
    "sethistock-valuation-v2-info-fix.js",
    "sethistock-valuation-v2-lbo-polish.js",
    "sethiway-history.js",
]

CALC_FUNCTIONS = [
    "function rateEngine(",
    "function dcfValue(",
    "function solveImpliedGrowth(",
    "function scenarioSet(",
    "function matrixValues(",
    "function renderLBO(",
]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def start_server(directory: Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def export_base_snapshot(dest: Path) -> None:
    files = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", BASE_SHA], cwd=REPO_ROOT, text=True
    ).splitlines()
    for rel in files:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(subprocess.check_output(["git", "show", f"{BASE_SHA}:{rel}"], cwd=REPO_ROOT))


def assert_eq(label: str, actual: Any, expected: Any, stats: dict[str, int]) -> None:
    if actual != expected:
        raise AssertionError(f"FAIL [{label}]: expected {expected!r}, got {actual!r}")
    stats["assertions"] += 1


def assert_true(label: str, condition: bool, detail: str, stats: dict[str, int]) -> None:
    if not condition:
        raise AssertionError(f"FAIL [{label}]: {detail}")
    stats["assertions"] += 1


def extract_fn(text: str, marker: str) -> str:
    start = text.index(marker)
    depth = 0
    started = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if ch == "{":
            depth += 1
            started = True
        elif ch == "}":
            depth -= 1
            if started and depth == 0:
                return text[start : idx + 1]
    raise ValueError(f"Unclosed function: {marker}")


def run_static_checks(stats: dict[str, int]) -> None:
    for rel in JS_FILES:
        r = subprocess.run(["node", "--check", rel], cwd=REPO_ROOT, capture_output=True, text=True)
        assert_true(f"syntax:{rel}", r.returncode == 0, r.stderr, stats)

    base_v2 = subprocess.check_output(
        ["git", "show", f"{BASE_SHA}:sethistock-valuation-v2.js"], cwd=REPO_ROOT, text=True
    )
    head_v2 = (REPO_ROOT / "sethistock-valuation-v2.js").read_text(encoding="utf-8")
    for fn in CALC_FUNCTIONS:
        assert_eq(f"calc-unchanged:{fn}", extract_fn(head_v2, fn), extract_fn(base_v2, fn), stats)


def make_router(port: int, *, use_plotly_stub: bool, macro_yield: float | None = None):
    def handle(route: Route) -> None:
        url = route.request.url
        parsed = urlparse(url)
        if url.startswith(f"http://127.0.0.1:{port}/"):
            route.continue_()
            return
        if use_plotly_stub and url == PLOTLY_URL:
            route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_CAPTURE_STUB)
            return
        if "supabase.co" in url:
            route.fulfill(status=200, content_type="application/json", body="[]")
            return
        if url.startswith(MACRO_ORIGIN + "/api/pillar-rates"):
            if macro_yield is None:
                route.fulfill(status=503, content_type="application/json", body=json.dumps({"error": "offline"}))
            else:
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({"Real_Yield": [{"value": macro_yield, "date": "2026-12-24"}]}),
                )
            return
        if url.startswith(API_ORIGIN):
            path = parsed.path
            if path.startswith("/api/runtime/status"):
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({"process_uptime_seconds": 120, "status": "ok"}),
                )
                return
            if path.startswith("/api/quote/"):
                ticker = path.split("/")[-1].upper()
                fx = STOCK_FIXTURES.get(ticker, STOCK_FIXTURES["TESTCO"])
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps(
                        {
                            "ticker": ticker,
                            "current_price": fx["current_price"],
                            "price": fx["price"],
                            "change": fx["change"],
                            "pct_change": fx["pct_change"],
                            "updated_at": fx["updated_at"],
                            "market_cap": fx["stats"]["mkt_cap"],
                        }
                    ),
                )
                return
            if path.startswith("/api/stock/"):
                ticker = path.split("/")[-1].upper()
                fx = STOCK_FIXTURES.get(ticker, STOCK_FIXTURES["TESTCO"])
                route.fulfill(status=200, content_type="application/json", body=json.dumps(fx))
                return
            if path.startswith("/api/chart/"):
                route.fulfill(status=200, content_type="application/json", body=json.dumps(CHART_FIXTURE))
                return
            if path.startswith("/api/peers"):
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"peers": []}))
                return
            route.fulfill(status=200, content_type="application/json", body=json.dumps({}))
            return
        route.abort()

    return handle


def load_ticker(
    page: Page,
    port: int,
    ticker: str,
    *,
    use_plotly_stub: bool,
    macro_yield: float | None = None,
) -> tuple[list[str], list[str]]:
    console_errors: list[str] = []
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error"
        and "Failed to load resource" not in msg.text
        and "ERR_FAILED" not in msg.text
        and "503" not in msg.text
        else None,
    )
    page.route("**/*", make_router(port, use_plotly_stub=use_plotly_stub, macro_yield=macro_yield))
    page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
    page.wait_for_function("Boolean(document.getElementById('valuation')?.dataset?.valuationV2 && window.SethiStockValuationV2LboPolish)", timeout=10000)
    page.fill("#ticker-input", ticker)
    page.click("#search-btn")
    page.wait_for_function(
        f"document.getElementById('dashboard')?.classList.contains('opacity-100') && document.getElementById('display-ticker')?.textContent?.trim() === '{ticker}'",
        timeout=15000,
    )
    page.wait_for_timeout(600)
    return console_errors, page_errors


def snapshot_state(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
          const val = id => document.getElementById(id)?.value ?? null;
          const txt = id => document.getElementById(id)?.textContent?.trim() ?? null;
          const inputIds = [
            'val-years', 'val-growth', 'val-standard-rate', 'val-exit-multiple', 'val-perp-growth',
            'val-real-yield', 'val-inflation', 'val-beta', 'val-erp',
            'val-debt-weight', 'val-cost-debt', 'val-tax',
            'lbo-entry-mult', 'lbo-exit-mult', 'lbo-debt-pct', 'lbo-interest',
            'lbo-ebitda-growth', 'lbo-fcf-conversion', 'lbo-years'
          ];
          const outputIds = [
            'val-snap-price', 'val-snap-implied', 'val-snap-base', 'val-snap-upside', 'val-snap-rate',
            'val-implied-growth', 'val-implied-context', 'val-target-exit', 'val-target-gordon',
            'val-rf', 'val-coe', 'val-wacc', 'val-base-assumptions',
            'lbo-irr', 'lbo-mom', 'lbo-exit-debt', 'lbo-debt-paid'
          ];
          const inputs = {}; inputIds.forEach(id => inputs[id] = val(id));
          const outputs = {}; outputIds.forEach(id => outputs[id] = txt(id));
          outputs['dcf-warning-hidden'] = document.getElementById('dcf-warning')?.classList.contains('hidden') ?? null;
          outputs['dcf-warning-text'] = txt('dcf-warning');
          outputs['lbo-preview-irr'] = document.querySelector('[data-lbo-preview-irr]')?.textContent?.trim() ?? null;
          outputs['lbo-preview-mom'] = document.querySelector('[data-lbo-preview-mom]')?.textContent?.trim() ?? null;
          const scenarios = [...document.querySelectorAll('#valuation-scenarios > div')].map(card => card.textContent.replace(/\\s+/g, ' ').trim());
          const matrix = [...document.querySelectorAll('#valuation-sensitivity table tr')].map(
            tr => [...tr.querySelectorAll('th,td')].map(cell => cell.textContent.replace(/\\s+/g, ' ').trim())
          );
          const calls = window.__plotlyCalls || [];
          const lastFootball = [...calls].reverse().find(c => c.id === 'football-field') || null;
          return {
            inputs,
            outputs,
            scenarios,
            matrix,
            football: lastFootball ? {
              y: lastFootball.data[0].y,
              x: lastFootball.data[0].x,
              base: lastFootball.data[0].base,
              color: lastFootball.data[0].marker.color,
              text: lastFootball.data[0].text,
              shapes: lastFootball.layout.shapes,
              annotations: lastFootball.layout.annotations
            } : null
          };
        }"""
    )


def set_val(page: Page, el_id: str, value: str) -> None:
    page.evaluate(
        """([id, v]) => {
          const el = document.getElementById(id);
          el.value = v;
          el.dispatchEvent(new Event('input', { bubbles: true }));
        }""",
        [el_id, value],
    )
    page.wait_for_timeout(120)


def measure_layout(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
          const rect = el => {
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), bottom: Math.round(r.bottom) };
          };
          const val = document.getElementById('valuation');
          const matrixWrap = document.getElementById('valuation-sensitivity');
          const assumptions = val?.querySelector('.sw31-assumptions-col');
          const results = val?.querySelector('.sw31-results-col');
          const summary = val?.querySelector('#valuation-guide > summary');
          const doc = document.documentElement;
          return {
            viewport: { w: window.innerWidth, h: window.innerHeight },
            docOverflowPx: Math.max(0, Math.round(doc.scrollWidth - doc.clientWidth)),
            valOverflowPx: val ? Math.max(0, Math.round(val.scrollWidth - val.clientWidth)) : null,
            matrixScrollDeltaPx: matrixWrap ? Math.max(0, Math.round(matrixWrap.scrollWidth - matrixWrap.clientWidth)) : null,
            valRect: rect(val),
            assumptionsRect: rect(assumptions),
            resultsRect: rect(results),
            summaryRect: rect(summary),
            resetBtnRect: rect(document.getElementById('val-reset-btn')),
            footballRect: rect(document.getElementById('football-field')),
            footballText: document.getElementById('football-field')?.textContent?.trim() || '',
            infoBtnCount: document.querySelectorAll('#valuation-info-btn').length,
            infoModalCount: document.querySelectorAll('#valuation-v2-info-modal').length,
            detailsCount: val ? val.querySelectorAll(':scope > details').length : null
          };
        }"""
    )


def measure_base_layout(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
          const rect = el => {
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), bottom: Math.round(r.bottom) };
          };
          const val = document.getElementById('valuation');
          const core = [...val?.querySelectorAll('p') || []].find(p => p.textContent.trim().toLowerCase() === 'core assumptions')?.closest('.rounded-xl');
          const targets = document.getElementById('val-target-exit')?.closest('.grid');
          const doc = document.documentElement;
          return {
            viewport: { w: window.innerWidth, h: window.innerHeight },
            docOverflowPx: Math.max(0, Math.round(doc.scrollWidth - doc.clientWidth)),
            valOverflowPx: val ? Math.max(0, Math.round(val.scrollWidth - val.clientWidth)) : null,
            coreRect: rect(core),
            targetsRect: rect(targets),
            footballText: document.getElementById('football-field')?.textContent?.trim() || '',
            infoBtnCount: document.querySelectorAll('#valuation-info-btn').length,
            infoModalCount: document.querySelectorAll('#valuation-v2-info-modal').length,
          };
        }"""
    )


def run_browser_checks(stats: dict[str, int], screenshot_dir: Path | None) -> dict[str, Any]:
    report: dict[str, Any] = {"layouts": {}, "base_layouts": {}, "parity": {}, "lbo_modal": {}}
    with tempfile.TemporaryDirectory(prefix="sw31-base-") as tmp:
        base_dir = Path(tmp)
        export_base_snapshot(base_dir)
        base_srv, base_port = start_server(base_dir)
        head_srv, head_port = start_server(REPO_ROOT)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                try:
                    # 1. Exact calculation & chart parity: pinned base vs SW-31 (Plotly capture stub)
                    b_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                    h_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                    b_page = b_ctx.new_page()
                    h_page = h_ctx.new_page()
                    _, b_perr = load_ticker(b_page, base_port, "TESTCO", use_plotly_stub=True)
                    h_err, h_perr = load_ticker(h_page, head_port, "TESTCO", use_plotly_stub=True)
                    assert_eq("base-page-errors", b_perr, [], stats)
                    assert_eq("head-page-errors", h_perr, [], stats)
                    assert_eq("head-console-errors", h_err, [], stats)

                    # Check single accessible disclosure, zero legacy modal info popup
                    assert_eq("disclosure:no-info-btn", h_page.locator("#valuation-info-btn").count(), 0, stats)
                    assert_eq("disclosure:no-info-modal", h_page.locator("#valuation-v2-info-modal").count(), 0, stats)
                    assert_eq("disclosure:single-top-details", h_page.locator("#valuation > details").count(), 1, stats)

                    std_default_base = snapshot_state(b_page)
                    std_default_head = snapshot_state(h_page)
                    for key in ("inputs", "outputs", "scenarios", "matrix", "football"):
                        assert_eq(f"parity:standard-default:{key}", std_default_head[key], std_default_base[key], stats)
                    report["parity"]["standard_default"] = std_default_head["outputs"]

                    # Change assumptions in Standard view
                    for el_id, v in [("val-years", "7"), ("val-growth", "12"), ("val-standard-rate", "11.0"), ("val-exit-multiple", "16"), ("val-perp-growth", "3.0")]:
                        set_val(b_page, el_id, v)
                        set_val(h_page, el_id, v)
                    std_mod_base = snapshot_state(b_page)
                    std_mod_head = snapshot_state(h_page)
                    for key in ("inputs", "outputs", "scenarios", "matrix", "football"):
                        assert_eq(f"parity:standard-modified:{key}", std_mod_head[key], std_mod_base[key], stats)
                    report["parity"]["standard_modified"] = std_mod_head["outputs"]

                    # Reset assumptions in Standard view -> must match pinned base initial state identically
                    h_page.click("#val-reset-btn")
                    h_page.wait_for_timeout(200)
                    std_reset_head = snapshot_state(h_page)
                    for key in ("inputs", "outputs", "scenarios", "matrix", "football"):
                        assert_eq(f"reset:standard:{key}", std_reset_head[key], std_default_base[key], stats)
                    assert_eq(
                        "reset:standard:announce",
                        h_page.text_content("#val-reset-status").strip(),
                        "Valuation assumptions reset to starting values.",
                        stats,
                    )

                    # Manual edit clears reset status
                    set_val(h_page, "val-years", "6")
                    assert_eq("reset:cleared-on-edit", h_page.text_content("#val-reset-status").strip(), "", stats)
                    h_page.focus("#val-reset-btn")
                    h_page.keyboard.press("Enter")
                    h_page.wait_for_timeout(150)
                    assert_eq("reset:keyboard-enter", h_page.input_value("#val-years"), "5", stats)

                    # Keyboard accessibility on single disclosure + InfoFix compat wrapper
                    summary = h_page.locator("#valuation-guide > summary")
                    assert_eq("disclosure:closed-default", h_page.eval_on_selector("#valuation-guide", "el => el.open"), False, stats)
                    summary.focus()
                    outline = h_page.evaluate("() => getComputedStyle(document.activeElement).outlineStyle")
                    assert_true("disclosure:focus-visible", outline != "none", f"outlineStyle={outline}", stats)
                    h_page.keyboard.press("Enter")
                    assert_eq("disclosure:open-enter", h_page.eval_on_selector("#valuation-guide", "el => el.open"), True, stats)
                    assert_eq("disclosure:6-topics", h_page.locator("#valuation-guide h5").count(), 6, stats)
                    assert_true("disclosure:rate-note-inside", h_page.locator("#valuation-guide #val-rate-note").is_visible(), "rate note missing", stats)
                    h_page.keyboard.press("Space")
                    assert_eq("disclosure:close-space", h_page.eval_on_selector("#valuation-guide", "el => el.open"), False, stats)
                    h_page.evaluate("() => window.SethiStockValuationV2InfoFix.open()")
                    assert_eq("disclosure:compat-open", h_page.eval_on_selector("#valuation-guide", "el => el.open"), True, stats)
                    h_page.evaluate("() => window.SethiStockValuationV2InfoFix.close()")
                    assert_eq("disclosure:compat-close", h_page.eval_on_selector("#valuation-guide", "el => el.open"), False, stats)

                    # Switch fresh contexts to Advanced view for pure comparison
                    b_adv_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                    h_adv_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                    b_page.close(); h_page.close()
                    b_ctx.close(); h_ctx.close()
                    b_ctx, h_ctx = b_adv_ctx, h_adv_ctx
                    b_page = b_ctx.new_page()
                    h_page = h_ctx.new_page()
                    load_ticker(b_page, base_port, "TESTCO", use_plotly_stub=True)
                    load_ticker(h_page, head_port, "TESTCO", use_plotly_stub=True)
                    b_page.click('[data-valuation-view="advanced"]')
                    h_page.click('[data-valuation-view="advanced"]')
                    b_page.wait_for_timeout(200)
                    h_page.wait_for_timeout(200)
                    adv_base = snapshot_state(b_page)
                    adv_head = snapshot_state(h_page)
                    for key in ("inputs", "outputs", "scenarios", "matrix", "football"):
                        assert_eq(f"parity:advanced-default:{key}", adv_head[key], adv_base[key], stats)

                    # Reverse DCF + Gordon Growth + WACC + Rate x Growth parity
                    for sel in ('[data-valuation-mode="reverse"]', '[data-terminal="gordon"]', '[data-rate-basis="wacc"]', '[data-sensitivity="gordon"]'):
                        b_page.click(sel)
                        h_page.click(sel)
                        b_page.wait_for_timeout(120)
                        h_page.wait_for_timeout(120)
                    for el_id, v in [("val-real-yield", "2.5"), ("val-inflation", "2.8"), ("val-beta", "1.2"), ("val-erp", "5.5"), ("val-debt-weight", "20"), ("val-cost-debt", "6.0"), ("val-tax", "25")]:
                        set_val(b_page, el_id, v)
                        set_val(h_page, el_id, v)
                    adv_mod_base = snapshot_state(b_page)
                    adv_mod_head = snapshot_state(h_page)
                    for key in ("inputs", "outputs", "scenarios", "matrix", "football"):
                        assert_eq(f"parity:advanced-modified:{key}", adv_mod_head[key], adv_mod_base[key], stats)
                    assert_eq("aria-pressed:wacc", h_page.get_attribute('[data-rate-basis="wacc"]', 'aria-pressed'), "true", stats)
                    assert_eq("aria-pressed:coe", h_page.get_attribute('[data-rate-basis="coe"]', 'aria-pressed'), "false", stats)
                    report["parity"]["advanced_modified"] = adv_mod_head["outputs"]

                    # Reset in Advanced view restores seeded inputs + Exit + CoE + Rate x Exit
                    h_page.click("#val-reset-btn")
                    h_page.wait_for_timeout(200)
                    assert_eq("reset:adv:terminal-exit", h_page.get_attribute('[data-terminal="exit"]', 'aria-pressed'), "true", stats)
                    assert_eq("reset:adv:rate-coe", h_page.get_attribute('[data-rate-basis="coe"]', 'aria-pressed'), "true", stats)
                    assert_eq("reset:adv:sensitivity-exit", h_page.get_attribute('[data-sensitivity="exit"]', 'aria-pressed'), "true", stats)
                    assert_eq("reset:adv:real-yield", h_page.input_value("#val-real-yield"), adv_base["inputs"]["val-real-yield"], stats)
                    assert_eq("reset:adv:debt-weight", h_page.input_value("#val-debt-weight"), adv_base["inputs"]["val-debt-weight"], stats)

                    # LBO modal parity + Escape restore focus
                    b_page.click("[data-open-lbo-modal]")
                    h_page.click("[data-open-lbo-modal]")
                    b_page.wait_for_timeout(150)
                    h_page.wait_for_timeout(150)
                    assert_eq("lbo:open-aria", h_page.get_attribute("#valuation-lbo-modal", "aria-hidden"), "false", stats)
                    for el_id, v in [("lbo-entry-mult", "12"), ("lbo-exit-mult", "15"), ("lbo-debt-pct", "60"), ("lbo-interest", "6.5"), ("lbo-ebitda-growth", "9"), ("lbo-fcf-conversion", "60"), ("lbo-years", "5")]:
                        set_val(b_page, el_id, v)
                        set_val(h_page, el_id, v)
                    lbo_b = snapshot_state(b_page)
                    lbo_h = snapshot_state(h_page)
                    lbo_keys = ("lbo-irr", "lbo-mom", "lbo-exit-debt", "lbo-debt-paid", "lbo-preview-irr", "lbo-preview-mom")
                    assert_eq(
                        "lbo:parity:outputs",
                        {k: lbo_h["outputs"][k] for k in lbo_keys},
                        {k: lbo_b["outputs"][k] for k in lbo_keys},
                        stats,
                    )
                    report["parity"]["lbo_modified"] = {k: lbo_h["outputs"][k] for k in ("lbo-irr", "lbo-mom", "lbo-exit-debt", "lbo-debt-paid")}
                    h_page.keyboard.press("Escape")
                    h_page.wait_for_timeout(100)
                    assert_eq("lbo:closed-aria", h_page.get_attribute("#valuation-lbo-modal", "aria-hidden"), "true", stats)

                    b_ctx.close()
                    h_ctx.close()

                    # 2. Zero-FCF warning parity
                    wb_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                    wh_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                    wb_page = wb_ctx.new_page()
                    wh_page = wh_ctx.new_page()
                    load_ticker(wb_page, base_port, "FAILDCF", use_plotly_stub=True)
                    load_ticker(wh_page, head_port, "FAILDCF", use_plotly_stub=True)
                    wb_snap = snapshot_state(wb_page)
                    wh_snap = snapshot_state(wh_page)
                    assert_eq("warning:parity", wh_snap["outputs"], wb_snap["outputs"], stats)
                    assert_eq("warning:visible", wh_snap["outputs"]["dcf-warning-hidden"], False, stats)
                    assert_true("warning:displayed", wh_page.locator("#dcf-warning").is_visible(), "warning must be visible", stats)
                    wb_ctx.close()
                    wh_ctx.close()

                    # 3. Macro bridge parity
                    mb_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                    mh_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                    mb_page = mb_ctx.new_page()
                    mh_page = mh_ctx.new_page()
                    load_ticker(mb_page, base_port, "TESTCO", use_plotly_stub=True, macro_yield=2.2)
                    load_ticker(mh_page, head_port, "TESTCO", use_plotly_stub=True, macro_yield=2.2)
                    assert_eq("macro:parity:inputs", snapshot_state(mh_page)["inputs"], snapshot_state(mb_page)["inputs"], stats)
                    assert_eq("macro:parity:outputs", snapshot_state(mh_page)["outputs"], snapshot_state(mb_page)["outputs"], stats)
                    mb_ctx.close()
                    mh_ctx.close()

                    # 4. Offline layout WITHOUT Tailwind/Plotly CDNs at 1440, 390, 320
                    if screenshot_dir:
                        screenshot_dir.mkdir(parents=True, exist_ok=True)
                    for width, height in ((1440, 900), (390, 844), (320, 740)):
                        ctx = browser.new_context(viewport={"width": width, "height": height})
                        page = ctx.new_page()
                        errs, perrs = load_ticker(page, head_port, "TESTCO", use_plotly_stub=False)
                        assert_eq(f"nocdn-page-errors:{width}", perrs, [], stats)
                        assert_eq(f"nocdn-console-errors:{width}", errs, [], stats)
                        m = measure_layout(page)
                        report["layouts"][f"nocdn_std_{width}"] = m

                        assert_true(
                            f"nocdn-chart-fallback:{width}",
                            "Fair value range chart unavailable" in m["footballText"],
                            f"got {m['footballText']!r}",
                            stats,
                        )
                        assert_eq(f"nocdn-std-val-overflow:{width}", m["valOverflowPx"], 0, stats)
                        assert_true(f"nocdn-summary-target:{width}", m["summaryRect"]["h"] >= 44, f"got {m['summaryRect']}", stats)
                        assert_true(f"nocdn-reset-target:{width}", m["resetBtnRect"]["h"] >= 36, f"got {m['resetBtnRect']}", stats)

                        if width == 1440:
                            assert_true(
                                "wide-side-by-side-std",
                                m["assumptionsRect"]["right"] <= m["resultsRect"]["x"],
                                f"assumptions={m['assumptionsRect']} results={m['resultsRect']}",
                                stats,
                            )
                        else:
                            assert_true(
                                f"mobile-stacked-std:{width}",
                                m["resultsRect"]["y"] >= m["assumptionsRect"]["bottom"] - 1,
                                f"assumptions={m['assumptionsRect']} results={m['resultsRect']}",
                                stats,
                            )

                        if screenshot_dir:
                            page.locator("#valuation").scroll_into_view_if_needed()
                            page.wait_for_timeout(120)
                            page.screenshot(path=str(screenshot_dir / f"sw31-std-closed-{width}.png"), full_page=False)
                            page.click("#valuation-guide > summary")
                            page.wait_for_timeout(120)
                            page.screenshot(path=str(screenshot_dir / f"sw31-std-open-{width}.png"), full_page=False)
                            page.click("#valuation-guide > summary")

                        # Also check Advanced view overflow and side-by-side / stacked layout
                        page.click('[data-valuation-view="advanced"]')
                        page.wait_for_timeout(200)
                        ma = measure_layout(page)
                        report["layouts"][f"nocdn_adv_{width}"] = ma
                        assert_eq(f"nocdn-adv-val-overflow:{width}", ma["valOverflowPx"], 0, stats)
                        if width == 1440:
                            assert_true(
                                "wide-side-by-side-adv",
                                ma["assumptionsRect"]["right"] <= ma["resultsRect"]["x"],
                                f"assumptions={ma['assumptionsRect']} results={ma['resultsRect']}",
                                stats,
                            )
                            if screenshot_dir:
                                page.locator("#valuation").scroll_into_view_if_needed()
                                page.wait_for_timeout(120)
                                page.screenshot(path=str(screenshot_dir / "sw31-adv-1440.png"), full_page=False)
                        else:
                            assert_true(
                                f"mobile-stacked-adv:{width}",
                                ma["resultsRect"]["y"] >= ma["assumptionsRect"]["bottom"] - 1,
                                f"assumptions={ma['assumptionsRect']} results={ma['resultsRect']}",
                                stats,
                            )

                        # Check LBO modal overflow at each width
                        page.click("[data-open-lbo-modal]")
                        page.wait_for_timeout(150)
                        lbo_ov = page.evaluate(
                            """() => {
                              const card = document.querySelector('[data-lbo-modal-card]');
                              return card ? Math.max(0, Math.round(card.scrollWidth - card.clientWidth)) : null;
                            }"""
                        )
                        report["lbo_modal"][f"overflow_{width}"] = lbo_ov
                        assert_eq(f"lbo-modal-overflow:{width}", lbo_ov, 0, stats)
                        if screenshot_dir and width == 390:
                            page.screenshot(path=str(screenshot_dir / "sw31-lbo-390.png"), full_page=False)
                        page.keyboard.press("Escape")
                        ctx.close()

                        # Baseline offline measurement for before/after table
                        bctx = browser.new_context(viewport={"width": width, "height": height})
                        bpage = bctx.new_page()
                        load_ticker(bpage, base_port, "TESTCO", use_plotly_stub=False)
                        report["base_layouts"][f"nocdn_{width}"] = measure_base_layout(bpage)
                        bctx.close()

                    # 5. Long value (BIGVAL) overflow check + ResizeObserver
                    lctx = browser.new_context(viewport={"width": 1440, "height": 900})
                    lpage = lctx.new_page()
                    load_ticker(lpage, head_port, "BIGVAL", use_plotly_stub=True)
                    for w, h in ((1440, 900), (390, 844), (320, 740)):
                        lpage.set_viewport_size({"width": w, "height": h})
                        lpage.wait_for_timeout(180)
                        assert_eq(f"bigval-val-overflow:{w}", measure_layout(lpage)["valOverflowPx"], 0, stats)
                    lctx.close()

                finally:
                    browser.close()
        finally:
            base_srv.shutdown()
            head_srv.shutdown()
            base_srv.server_close()
            head_srv.server_close()

    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path, default=None)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    stats = {"assertions": 0}
    run_static_checks(stats)
    report = run_browser_checks(stats, args.screenshots)
    report["assertions"] = stats["assertions"]

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"PASS: {stats['assertions']} assertions, 0 failures")
    for w in (1440, 390, 320):
        m = report["layouts"][f"nocdn_std_{w}"]
        b = report["base_layouts"][f"nocdn_{w}"]
        print(
            f"std_{w}: valOverflow={m['valOverflowPx']}px (base valOverflow={b['valOverflowPx']}px, "
            f"docOverflow={m['docOverflowPx']}px, base docOverflow={b['docOverflowPx']}px), "
            f"matrixScroll={m['matrixScrollDeltaPx']}px, lboModalOverflow={report['lbo_modal'][f'overflow_{w}']}px, "
            f"assumptions={m['assumptionsRect']}, results={m['resultsRect']}"
        )
    print("standard_default:", json.dumps(report["parity"]["standard_default"]))
    print("standard_modified:", json.dumps(report["parity"]["standard_modified"]))
    print("advanced_modified:", json.dumps(report["parity"]["advanced_modified"]))
    print("lbo_modified:", json.dumps(report["parity"]["lbo_modified"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
