"""Offline Playwright verification suite for SW-33 (SethiPortfolio open positions sorting).

Serves local repository files over 127.0.0.1 and intercepts every external request.
Because Tailwind CDN and Plotly CDN are unavailable offline, explicit transparent
substitutes are injected so layout, DOM behaviour, accessibility and sorting can be
verified without any live requests. Genuine Tailwind/Plotly visual fidelity must
still be checked in a connected preview environment.

Usage:
    python3 tests/sw33/test_sw33_holdings_sort.py
    python3 tests/sw33/test_sw33_holdings_sort.py --screenshots /tmp/sw33_shots
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
BASE_SHA = "a3079e0196cfd2ca05afdd69acc8982d3f4608f9"
API_PORTFOLIO = "https://sethistock-api.onrender.com/api/portfolio/fundamental"
API_PERFORMANCE = "https://sethistock-api.onrender.com/api/portfolio/fundamental/performance"

# Explicit offline Tailwind stand-in covering only the structural utilities used around Open positions.
OFFLINE_TAILWIND_STUB = r"""
(function () {
  if (document.getElementById('sw33-offline-tailwind')) return;
  const style = document.createElement('style');
  style.id = 'sw33-offline-tailwind';
  style.textContent = `
    *, *::before, *::after { box-sizing: border-box; }
    img { max-width: 100%; height: auto; }
    .h-8 { height: 2rem; }
    .w-auto { width: auto; }
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #f9fafb; color: #111827; }
    table { border-collapse: collapse; }
    .hidden { display: none !important; }
    .flex { display: flex; }
    .flex-col { flex-direction: column; }
    .flex-wrap { flex-wrap: wrap; }
    .flex-1 { flex: 1 1 0%; }
    .inline-block { display: inline-block; }
    .grid { display: grid; }
    .grid-cols-1 { grid-template-columns: repeat(1, minmax(0, 1fr)); }
    .grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .items-center { align-items: center; }
    .items-stretch { align-items: stretch; }
    .justify-between { justify-content: space-between; }
    .justify-center { justify-content: center; }
    .gap-2 { gap: .5rem; }
    .gap-3 { gap: .75rem; }
    .gap-4 { gap: 1rem; }
    .gap-5 { gap: 1.25rem; }
    .w-full { width: 100%; }
    .min-w-0 { min-width: 0; }
    .max-w-\\[1500px\\] { max-width: 1500px; }
    .mx-auto { margin-left: auto; margin-right: auto; }
    .p-3 { padding: .75rem; }
    .p-4 { padding: 1rem; }
    .p-5 { padding: 1.25rem; }
    .px-3 { padding-left: .75rem; padding-right: .75rem; }
    .px-4 { padding-left: 1rem; padding-right: 1rem; }
    .px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
    .py-1\\.5 { padding-top: .375rem; padding-bottom: .375rem; }
    .py-2 { padding-top: .5rem; padding-bottom: .5rem; }
    .py-3 { padding-top: .75rem; padding-bottom: .75rem; }
    .py-4 { padding-top: 1rem; padding-bottom: 1rem; }
    .py-8 { padding-top: 2rem; padding-bottom: 2rem; }
    .mt-1 { margin-top: .25rem; }
    .mt-3 { margin-top: .75rem; }
    .mb-1 { margin-bottom: .25rem; }
    .mb-2 { margin-bottom: .5rem; }
    .overflow-hidden { overflow: hidden; }
    .overflow-x-auto { overflow-x: auto; -webkit-overflow-scrolling: touch; }
    .rounded-lg { border-radius: .5rem; }
    .rounded-xl { border-radius: .75rem; }
    .rounded-2xl { border-radius: 1rem; }
    .border { border: 1px solid #e5e7eb; }
    .border-t { border-top: 1px solid #f3f4f6; }
    .border-b { border-bottom: 1px solid #f3f4f6; }
    .border-gray-100 { border-color: #f3f4f6; }
    .border-gray-200 { border-color: #e5e7eb; }
    .border-blue-100 { border-color: #dbeafe; }
    .bg-white { background: #fff; }
    .bg-gray-50 { background: #f9fafb; }
    .bg-blue-50 { background: #eff6ff; }
    .text-left { text-align: left; }
    .text-right { text-align: right; }
    .text-center { text-align: center; }
    .text-xs { font-size: .75rem; line-height: 1rem; }
    .text-sm { font-size: .875rem; line-height: 1.25rem; }
    .text-xl { font-size: 1.25rem; line-height: 1.75rem; }
    .text-\\[10px\\] { font-size: 10px; }
    .font-medium { font-weight: 500; }
    .font-black { font-weight: 900; }
    .uppercase { text-transform: uppercase; }
    .tracking-wider { letter-spacing: .05em; }
    .tracking-widest { letter-spacing: .1em; }
    .text-gray-400 { color: #9ca3af; }
    .text-gray-500 { color: #6b7280; }
    .text-gray-600 { color: #4b5563; }
    .text-gray-900 { color: #111827; }
    .text-blue-600 { color: #2563eb; }
    .text-blue-700 { color: #1d4ed8; }
    .text-emerald-600 { color: #059669; }
    .text-red-600 { color: #dc2626; }
    .text-amber-600 { color: #d97706; }
    .opacity-0 { opacity: 0; }
    .min-h-\\[390px\\] { min-height: 390px; }
    @media (min-width: 640px) {
      .sm\\:flex-row { flex-direction: row; }
      .sm\\:items-center { align-items: center; }
      .sm\\:justify-between { justify-content: space-between; }
      .sm\\:justify-end { justify-content: flex-end; }
    }
    @media (min-width: 768px) {
      .md\\:p-6 { padding: 1.5rem; }
      .md\\:px-8 { padding-left: 2rem; padding-right: 2rem; }
    }
    @media (min-width: 1280px) {
      .xl\\:grid-cols-\\[420px_minmax\\(0\\,1fr\\)\\] { grid-template-columns: 420px minmax(0, 1fr); }
    }
  `;
  document.head.appendChild(style);
})();
"""

# Explicit offline Plotly stand-in recording calls so we verify no redundant redraws on sort.
OFFLINE_PLOTLY_STUB = r"""
window.__sw33PlotlyCalls = [];
window.Plotly = {
  react(id, data, layout, config) {
    window.__sw33PlotlyCalls.push({ id, data, layout });
    const el = typeof id === 'string' ? document.getElementById(id) : id;
    if (el) {
      el.dataset.plotlyStub = 'true';
      el.dataset.plotlyCount = String((Number(el.dataset.plotlyCount || 0)) + 1);
      el.textContent = 'Offline chart placeholder (' + (data?.length || 0) + ' trace(s))';
      el.style.cssText = (el.style.cssText || '') + ';display:flex;align-items:center;justify-content:center;border:1px dashed #cbd5e1;border-radius:12px;color:#64748b;font-size:12px;';
    }
    return Promise.resolve();
  },
  newPlot(id, data, layout, config) { return this.react(id, data, layout, config); },
  relayout() { return Promise.resolve(); },
  purge() {},
  Plots: { resize() {} }
};
"""


def make_fixture_payload():
    """Synthetic fictional portfolio with 8 positions covering ties, negatives, zero, unavailable and special chars."""
    return {
        "portfolio": {
            "name": "Fixture Growth Book",
            "description": "Synthetic SW-33 test data only (not a live portfolio).",
            "initial_capital": 100000,
            "inception_date": "2024-01-02",
        },
        "snapshot": {
            "portfolio_value": 112500,
            "base_currency": "GBP",
            "cash_weight_pct": 10.0,
            "pricing_timestamp": "2026-12-22T16:30:00Z",
            "holdings": [
                {
                    "symbol": "TIE1",
                    "name": "Alpha & Beta Holdings",
                    "quantity": 120,
                    "weight_pct": 12.5,
                    "average_cost": 100.0,
                    "current_price": 112.0,
                    "unrealised_return_pct": 12.0,
                    "unrealised_pnl": 1440.0,
                    "currency": "GBP",
                },
                {
                    "symbol": "MISS1",
                    "name": "Unpriced Instruments <Ltd>",
                    "quantity": 40,
                    "weight_pct": 5.0,
                    "average_cost": None,
                    "current_price": None,
                    "unrealised_return_pct": None,
                    "unrealised_pnl": None,
                    "currency": "GBP",
                },
                {
                    "symbol": "NEGBIG",
                    "name": "NorthSea Deep Loss Corp",
                    "quantity": 250,
                    "weight_pct": 12.504,
                    "average_cost": 80.0,
                    "current_price": 59.68,
                    "unrealised_return_pct": -25.4,
                    "unrealised_pnl": -5080.0,
                    "currency": "GBP",
                },
                {
                    "symbol": "ZERO",
                    "name": "Flatline Industrial Plc",
                    "quantity": 85,
                    "weight_pct": 12.501,
                    "average_cost": 50.0,
                    "current_price": 50.0,
                    "unrealised_return_pct": 0.0,
                    "unrealised_pnl": 0.0,
                    "currency": "GBP",
                },
                {
                    "symbol": "TIE2",
                    "name": "Alpha Second Ventures",
                    "quantity": 100,
                    "weight_pct": 12.5,
                    "average_cost": 125.0,
                    "current_price": 140.0,
                    "unrealised_return_pct": 12.0,
                    "unrealised_pnl": 1500.0,
                    "currency": "GBP",
                },
                {
                    "symbol": "BRK.B",
                    "name": "Extraordinarily Long Fictional Conglomerate International Group Plc",
                    "quantity": 15,
                    "weight_pct": 20.0,
                    "average_cost": 200.0,
                    "current_price": 249.6,
                    "unrealised_return_pct": 24.8,
                    "unrealised_pnl": 744.0,
                    "currency": "USD",
                },
                {
                    "symbol": "NEGSM",
                    "name": "Modest Dip Retailers",
                    "quantity": 300,
                    "weight_pct": 8.0,
                    "average_cost": 20.0,
                    "current_price": 19.9,
                    "unrealised_return_pct": -0.5,
                    "unrealised_pnl": -30.0,
                    "currency": "GBP",
                },
                {
                    "symbol": "BLANK",
                    "name": "Blank Return Alpha Fund",
                    "quantity": 50,
                    "weight_pct": 6.995,
                    "average_cost": 90.0,
                    "current_price": 95.0,
                    "unrealised_return_pct": "   ",
                    "unrealised_pnl": "",
                    "currency": "GBP",
                },
            ],
        },
    }


def make_refreshed_payload():
    """Refreshed snapshot where rankings and source order change."""
    payload = make_fixture_payload()
    payload["snapshot"]["pricing_timestamp"] = "2026-12-23T09:15:00Z"
    payload["snapshot"]["portfolio_value"] = 115000
    payload["snapshot"]["holdings"] = [
        {**payload["snapshot"]["holdings"][6], "unrealised_return_pct": 31.5, "unrealised_pnl": 1890.0, "weight_pct": 14.0},
        {**payload["snapshot"]["holdings"][5], "unrealised_return_pct": -8.25, "unrealised_pnl": -247.5, "weight_pct": 18.0},
        payload["snapshot"]["holdings"][0],
        payload["snapshot"]["holdings"][1],
        payload["snapshot"]["holdings"][3],
        payload["snapshot"]["holdings"][4],
    ]
    return payload


def make_performance_payload():
    return {
        "base_currency": "GBP",
        "dates": ["2026-12-18", "2026-12-19", "2026-12-22"],
        "portfolio": [110.0, 111.2, 112.5],
        "benchmarks": {
            "^SP500TR": {"values": [108.0, 108.5, 109.0]},
            "QQQ": {"values": [109.0, 109.4, 110.1]},
            "VWRL.L": {"values": [105.0, 105.4, 106.0]},
        },
    }


def load_base_html() -> bytes:
    return subprocess.check_output(
        ["git", "show", f"{BASE_SHA}:sethiportfolio.html"],
        cwd=REPO_ROOT,
    )


class FixtureHandler(http.server.SimpleHTTPRequestHandler):
    base_html: bytes = b""

    def do_GET(self):
        if urlparse(self.path).path == "/_base/sethiportfolio.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(self.base_html)))
            self.end_headers()
            self.wfile.write(self.base_html)
            return
        super().do_GET()

    def log_message(self, format, *args):
        pass


def start_server(base_html: bytes):
    handler = functools.partial(FixtureHandler, directory=str(REPO_ROOT))
    FixtureHandler.base_html = base_html
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def attach_offline_routes(page, state):
    def handle_route(route):
        url = route.request.url
        parsed = urlparse(url)
        if parsed.hostname in ("127.0.0.1", "localhost"):
            route.continue_()
            return
        if "cdn.tailwindcss.com" in url:
            route.fulfill(status=200, content_type="application/javascript", body=OFFLINE_TAILWIND_STUB)
            return
        if "cdn.plot.ly" in url:
            route.fulfill(status=200, content_type="application/javascript", body=OFFLINE_PLOTLY_STUB)
            return
        if url.startswith(API_PERFORMANCE):
            if state["mode"] == "error":
                route.fulfill(status=500, content_type="application/json", body='{"error":"offline fixture error"}')
            else:
                route.fulfill(status=200, content_type="application/json", body=json.dumps(make_performance_payload()))
            return
        if url.startswith(API_PORTFOLIO):
            if state["mode"] == "error":
                route.fulfill(status=500, content_type="application/json", body='{"error":"offline fixture error"}')
            elif state["mode"] == "empty":
                empty = make_fixture_payload()
                empty["snapshot"]["holdings"] = []
                route.fulfill(status=200, content_type="application/json", body=json.dumps(empty))
            else:
                route.fulfill(status=200, content_type="application/json", body=json.dumps(state["payload"]))
            return
        state["blocked_external"].append(url)
        route.abort()

    page.route("**/*", handle_route)


def row_symbols(page):
    return page.evaluate(
        """() => Array.from(document.getElementById('holdings-table').rows).map(r => {
            const href = r.querySelector('a')?.getAttribute('href') || '';
            const m = href.match(/ticker=([^&]+)/);
            return m ? decodeURIComponent(m[1]) : r.textContent.trim();
        })"""
    )


def visible_row_symbols(page):
    return page.evaluate(
        """() => Array.from(document.getElementById('holdings-table').rows)
            .filter(r => !r.hidden)
            .map(r => {
                const href = r.querySelector('a')?.getAttribute('href') || '';
                const m = href.match(/ticker=([^&]+)/);
                return m ? decodeURIComponent(m[1]) : r.textContent.trim();
            })"""
    )


def check_contrast_and_sizes(page, width):
    return page.evaluate(
        """(expectedWidth) => {
            function parseRgb(str) {
                const m = str.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
                return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : [0, 0, 0];
            }
            function luminance([r, g, b]) {
                const s = [r, g, b].map(v => {
                    const c = v / 255;
                    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
                });
                return 0.2126 * s[0] + 0.7152 * s[1] + 0.0722 * s[2];
            }
            function contrast(c1, c2) {
                const l1 = luminance(c1), l2 = luminance(c2);
                return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
            }
            const weightBtn = document.querySelector('[data-sort-key="weight"]');
            const returnBtn = document.querySelector('[data-sort-key="return"]');
            const thead = weightBtn.closest('thead');
            const wStyle = getComputedStyle(weightBtn);
            const tStyle = getComputedStyle(thead);
            const wRect = weightBtn.getBoundingClientRect();
            const rRect = returnBtn.getBoundingClientRect();
            return {
                width: expectedWidth,
                scrollWidth: document.documentElement.scrollWidth,
                innerWidth: window.innerWidth,
                overflowPx: document.documentElement.scrollWidth - window.innerWidth,
                theadHeight: Math.round(thead.getBoundingClientRect().height * 10) / 10,
                weightBtnHeight: Math.round(wRect.height * 10) / 10,
                returnBtnHeight: Math.round(rRect.height * 10) / 10,
                buttonColor: wStyle.color,
                theadBg: tStyle.backgroundColor,
                contrastRatio: Math.round(contrast(parseRgb(wStyle.color), parseRgb(tStyle.backgroundColor)) * 100) / 100,
                tableContainerOverflow: weightBtn.closest('.overflow-x-auto').scrollWidth - weightBtn.closest('.overflow-x-auto').clientWidth
            };
        }""",
        width,
    )


def run_suite(screenshot_dir: Path | None):
    base_html = load_base_html()
    server, base_url = start_server(base_html)
    results = {
        "widths": {},
        "baseline": {},
        "checks_passed": [],
        "external_blocked_count": 0,
    }

    if screenshot_dir:
        screenshot_dir.mkdir(parents=True, exist_ok=True)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # 1. Baseline comparison across 320, 390, 1440 px
            for width in (320, 390, 1440):
                state = {"mode": "normal", "payload": make_fixture_payload(), "blocked_external": []}
                ctx = browser.new_context(viewport={"width": width, "height": 900})
                page = ctx.new_page()
                attach_offline_routes(page, state)
                page.goto(f"{base_url}/_base/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_selector("#holdings-table tr")
                base_info = page.evaluate(
                    """() => {
                        const table = document.getElementById('holdings-table');
                        const thead = table.closest('table').querySelector('thead');
                        return {
                            scrollWidth: document.documentElement.scrollWidth,
                            innerWidth: window.innerWidth,
                            theadHeight: Math.round(thead.getBoundingClientRect().height * 10) / 10,
                            largest: document.getElementById('largest-position').textContent,
                            count: document.getElementById('holdings-count').textContent,
                            portfolioValue: document.getElementById('portfolio-value').textContent,
                            totalReturn: document.getElementById('total-return').textContent,
                            pieValues: window.__sw33PlotlyCalls.find(c => c.id === 'weights-chart')?.data?.[0]?.values || [],
                            miss1ReturnText: table.rows[1].cells[4].textContent.trim(),
                            blankReturnText: table.rows[7].cells[4].textContent.trim(),
                        };
                    }"""
                )
                base_info["symbols"] = row_symbols(page)
                results["baseline"][str(width)] = base_info
                ctx.close()

            # 2. Updated SW-33 verification at 320, 390 and 1440 px
            for width in (320, 390, 1440):
                state = {"mode": "normal", "payload": make_fixture_payload(), "blocked_external": []}
                ctx = browser.new_context(viewport={"width": width, "height": 900})
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
                attach_offline_routes(page, state)

                page.goto(f"{base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_selector("#holdings-table tr")
                results["external_blocked_count"] += len(state["blocked_external"])

                # Verify accessible headings & default order match baseline
                headers = page.evaluate(
                    """() => Array.from(document.querySelectorAll('#holdings-table')[0].closest('table').querySelectorAll('thead th')).map(th => ({
                        text: th.textContent.trim(),
                        scope: th.getAttribute('scope'),
                        ariaSort: th.getAttribute('aria-sort')
                    }))"""
                )
                assert all(h["scope"] == "col" for h in headers), f"Missing scope=col: {headers}"
                assert headers[1]["ariaSort"] == "none" and headers[4]["ariaSort"] == "none"
                assert headers[0]["ariaSort"] is None

                default_syms = row_symbols(page)
                assert default_syms == results["baseline"][str(width)]["symbols"]
                assert visible_row_symbols(page) == default_syms[:5]
                assert page.locator("#holdings-table-toggle").is_visible()
                assert page.locator("#holdings-sort-meta").is_hidden()

                # Baseline calculations & pie chart untouched
                calc = page.evaluate(
                    """() => ({
                        largest: document.getElementById('largest-position').textContent,
                        count: document.getElementById('holdings-count').textContent,
                        portfolioValue: document.getElementById('portfolio-value').textContent,
                        totalReturn: document.getElementById('total-return').textContent,
                        pieValues: window.__sw33PlotlyCalls.find(c => c.id === 'weights-chart')?.data?.[0]?.values || [],
                        pieCount: window.__sw33PlotlyCalls.filter(c => c.id === 'weights-chart').length
                    })"""
                )
                base_ref = results["baseline"][str(width)]
                assert calc["largest"] == base_ref["largest"]
                assert calc["count"] == base_ref["count"]
                assert calc["portfolioValue"] == base_ref["portfolioValue"]
                assert calc["totalReturn"] == base_ref["totalReturn"]
                assert calc["pieValues"] == base_ref["pieValues"]

                # Unavailable values rendered as em-dash + sr-only text, never +0.00% or £0.00
                miss_cells = page.evaluate(
                    """() => {
                        const r = document.getElementById('holdings-table').rows[1];
                        return [2, 3, 4, 5].map(i => ({
                            ariaHidden: r.cells[i].querySelector('[aria-hidden="true"]')?.textContent,
                            sr: r.cells[i].querySelector('.holdings-sr-only')?.textContent,
                            cls: r.cells[i].className
                        }));
                    }"""
                )
                for c in miss_cells:
                    assert c["ariaHidden"] == "—", f"Expected em-dash, got {c}"
                    assert c["sr"] == "Unavailable", f"Expected sr-only Unavailable, got {c}"
                    assert "text-gray-500" in c["cls"], f"Expected neutral colour: {c}"

                # Special character escaping & SethiStock links preserved
                first_link = page.evaluate(
                    """() => {
                        const a = document.getElementById('holdings-table').rows[0].querySelector('a');
                        const b = document.getElementById('holdings-table').rows[1].querySelector('a');
                        return {
                            firstHref: a.getAttribute('href'),
                            firstName: a.querySelector('div').firstChild.textContent.trim(),
                            secondHref: b.getAttribute('href'),
                            secondName: b.querySelector('div').firstChild.textContent.trim(),
                        };
                    }"""
                )
                assert first_link["firstHref"] == "sethistock.html?ticker=TIE1&source=portfolio"
                assert first_link["firstName"] == "Alpha & Beta Holdings"
                assert first_link["secondName"] == "Unpriced Instruments <Ltd>"

                # Layout & contrast metrics before sort (wait for enable transition to settle)
                page.wait_for_timeout(250)
                metrics = check_contrast_and_sizes(page, width)
                assert metrics["overflowPx"] <= 0, f"Horizontal page overflow at {width}px: {metrics}"
                assert metrics["contrastRatio"] >= 4.5, f"Insufficient sort button contrast: {metrics}"
                if width in (320, 390):
                    assert metrics["weightBtnHeight"] >= 44, f"Mobile tap target < 44px: {metrics}"
                else:
                    assert metrics["weightBtnHeight"] >= 36, f"Desktop button too short: {metrics}"

                if screenshot_dir:
                    page.locator("#holdings-table").locator("xpath=ancestor::div[contains(@class,'portfolio-data-card')]").screenshot(
                        path=str(screenshot_dir / f"sw33-default-{width}.png")
                    )

                # Keyboard activation on Weight sort button (Enter -> desc, Space -> asc, Enter -> default)
                weight_btn = page.locator('[data-sort-key="weight"]')
                return_btn = page.locator('[data-sort-key="return"]')
                weight_btn.focus()
                page.keyboard.press("Enter")
                assert page.locator('[data-sort-col="weight"]').get_attribute("aria-sort") == "descending"
                assert page.locator('[data-sort-col="return"]').get_attribute("aria-sort") == "none"
                expected_w_desc = ["BRK.B", "NEGBIG", "ZERO", "TIE1", "TIE2", "NEGSM", "BLANK", "MISS1"]
                assert row_symbols(page) == expected_w_desc
                assert visible_row_symbols(page) == expected_w_desc[:5]
                assert "Sorted by weight, high to low" in page.locator("#holdings-sort-label").text_content()
                assert "Open positions sorted by weight, high to low" in page.locator("#holdings-sort-status").text_content()

                # Active contrast check (wait for active transition to settle)
                page.wait_for_timeout(250)
                active_metrics = check_contrast_and_sizes(page, width)
                assert active_metrics["contrastRatio"] >= 4.5
                assert active_metrics["overflowPx"] <= 0

                if screenshot_dir:
                    page.locator("#holdings-table").locator("xpath=ancestor::div[contains(@class,'portfolio-data-card')]").screenshot(
                        path=str(screenshot_dir / f"sw33-weight-desc-{width}.png")
                    )

                # Space -> Weight ascending (stable tie TIE1 before TIE2, fractional precision preserved)
                page.keyboard.press("Space")
                assert page.locator('[data-sort-col="weight"]').get_attribute("aria-sort") == "ascending"
                expected_w_asc = ["MISS1", "BLANK", "NEGSM", "TIE1", "TIE2", "ZERO", "NEGBIG", "BRK.B"]
                assert row_symbols(page) == expected_w_asc

                # Enter -> restore default order
                page.keyboard.press("Enter")
                assert page.locator('[data-sort-col="weight"]').get_attribute("aria-sort") == "none"
                assert row_symbols(page) == default_syms
                assert page.locator("#holdings-sort-meta").is_hidden()

                # Expand all, then sort by Return descending & ascending (negatives, zero, ties, unavailable last)
                page.locator("#holdings-table-toggle").click()
                assert page.locator("#holdings-table-toggle").get_attribute("aria-expanded") == "true"
                assert len(visible_row_symbols(page)) == 8

                return_btn.click()
                expected_r_desc = ["BRK.B", "TIE1", "TIE2", "ZERO", "NEGSM", "NEGBIG", "MISS1", "BLANK"]
                assert row_symbols(page) == expected_r_desc
                assert visible_row_symbols(page) == expected_r_desc
                assert "(unavailable last)" in page.locator("#holdings-sort-label").text_content()
                assert "Unavailable values appear last." in page.locator("#holdings-sort-status").text_content()

                return_btn.click()
                expected_r_asc = ["NEGBIG", "NEGSM", "ZERO", "TIE1", "TIE2", "BRK.B", "MISS1", "BLANK"]
                assert row_symbols(page) == expected_r_asc
                assert visible_row_symbols(page) == expected_r_asc

                # Ensure Plotly pie chart did NOT redraw during any sort clicks
                pie_count_after = page.evaluate(
                    "() => window.__sw33PlotlyCalls.filter(c => c.id === 'weights-chart').length"
                )
                assert pie_count_after == calc["pieCount"], f"Pie chart redrew on sort: {calc['pieCount']} -> {pie_count_after}"

                # Ensure portfolioSnapshot.holdings was NOT mutated/reordered
                snap_syms = page.evaluate("() => portfolioSnapshot.holdings.map(h => h.symbol)")
                assert snap_syms == default_syms

                # Collapse while sorted -> keeps top 5 of active return ascending sort
                page.locator("#holdings-table-toggle").click()
                assert visible_row_symbols(page) == expected_r_asc[:5]

                # Search while sorted ("alpha" matches TIE1, TIE2, BLANK — BLANK has unavailable return so stays last!)
                search = page.locator("#holding-search")
                search.fill("alpha")
                assert visible_row_symbols(page) == ["TIE1", "TIE2", "BLANK"]
                assert page.locator("#holding-count").text_content() == "3 of 8 positions"
                assert page.locator("#holdings-table-toggle").is_hidden()

                # Switch sort to Weight desc while search active
                weight_btn.click()
                assert visible_row_symbols(page) == ["TIE1", "TIE2", "BLANK"]

                # Non-matching search
                search.fill("zzzz-no-match")
                assert visible_row_symbols(page) == []
                assert page.locator("#holding-count").text_content() == "No matching holdings"

                # Clearing search restores collapsed view STILL sorted by Weight desc
                search.fill("")
                assert page.locator("#holding-count").is_hidden()
                assert visible_row_symbols(page) == expected_w_desc[:5]
                assert page.locator("#holdings-table-toggle").is_visible()

                # Reset order button restores default order and returns focus to Weight button
                page.locator("#holdings-sort-reset").click()
                assert row_symbols(page) == default_syms
                assert page.locator("#holdings-sort-meta").is_hidden()
                focused_key = page.evaluate("() => document.activeElement?.dataset?.sortKey || null")
                assert focused_key == "weight", f"Expected focus restored to weight button, got {focused_key}"

                # In-page data refresh preserves active sort and applies it to fresh data
                return_btn.click()  # Return desc
                state["payload"] = make_refreshed_payload()
                page.evaluate(
                    """(data) => {
                        const perf = {
                            base_currency: 'GBP',
                            dates: ['2026-12-22', '2026-12-23'],
                            portfolio: [112.5, 115.0],
                            benchmarks: {
                                '^SP500TR': { values: [109.0, 109.5] },
                                QQQ: { values: [110.1, 110.4] },
                                'VWRL.L': { values: [106.0, 106.2] },
                            }
                        };
                        showPortfolioData(data, perf);
                    }""",
                    state["payload"],
                )
                assert page.locator('[data-sort-col="return"]').get_attribute("aria-sort") == "descending"
                refreshed_r_desc = ["NEGSM", "TIE1", "TIE2", "ZERO", "BRK.B", "MISS1"]
                assert row_symbols(page) == refreshed_r_desc
                # Resetting after refresh yields the NEW snapshot source order
                page.locator("#holdings-sort-reset").click()
                assert row_symbols(page) == ["NEGSM", "BRK.B", "TIE1", "MISS1", "ZERO", "TIE2"]

                # Null first holding weight (holdings[0].weight_pct === null) must not throw before rows render
                page.evaluate(
                    """() => {
                        window.__sw33NullFirst = {
                            base_currency: 'GBP',
                            cash_weight_pct: 5,
                            holdings: [
                                { symbol: 'WNULL1', name: 'Weight Null First', quantity: 5, weight_pct: null, average_cost: 10, current_price: 10, unrealised_return_pct: -12.5, unrealised_pnl: -12.5, currency: 'GBP' },
                                { symbol: 'ZERO', name: 'Zero Weight & Return', quantity: 10, weight_pct: 0, average_cost: 10, current_price: 10, unrealised_return_pct: 0, unrealised_pnl: 0, currency: 'GBP' },
                                { symbol: 'TIE_A', name: 'Tie Alpha', quantity: 10, weight_pct: 15, average_cost: 10, current_price: 11, unrealised_return_pct: 10, unrealised_pnl: 10, currency: 'GBP' },
                                { symbol: 'TIE_B', name: 'Tie Beta', quantity: 10, weight_pct: 15, average_cost: 10, current_price: 11, unrealised_return_pct: 10, unrealised_pnl: 10, currency: 'GBP' },
                                { symbol: 'NEG', name: 'Negative Return', quantity: 8, weight_pct: 8, average_cost: 20, current_price: 14.92, unrealised_return_pct: -25.4, unrealised_pnl: -40.64, currency: 'GBP' },
                                { symbol: 'WNAN', name: 'Weight NaN', quantity: 5, weight_pct: Number.NaN, average_cost: 10, current_price: 10, unrealised_return_pct: null, unrealised_pnl: null, currency: 'GBP' },
                            ]
                        };
                        renderHoldings(window.__sw33NullFirst);
                    }"""
                )
                assert page.locator("#largest-position").text_content() == "WNULL1 · —"
                assert page.locator("#holdings-count").text_content() == "6 positions"
                null_first_default = ["WNULL1", "ZERO", "TIE_A", "TIE_B", "NEG", "WNAN"]
                assert row_symbols(page) == null_first_default
                assert visible_row_symbols(page) == null_first_default[:5]
                w_first_cell = page.evaluate(
                    """() => {
                        const cell = document.getElementById('holdings-table').rows[0].cells[1];
                        return {
                            dash: cell.querySelector('[aria-hidden="true"]')?.textContent,
                            sr: cell.querySelector('.holdings-sr-only')?.textContent
                        };
                    }"""
                )
                assert w_first_cell == {"dash": "—", "sr": "Unavailable"}

                weight_btn.focus()
                page.keyboard.press("Enter")  # weight desc: 15, 15, 8, 0, null, NaN
                assert row_symbols(page) == ["TIE_A", "TIE_B", "NEG", "ZERO", "WNULL1", "WNAN"]
                assert "(unavailable last)" in page.locator("#holdings-sort-label").text_content()
                page.keyboard.press("Space")  # weight asc: 0, 8, 15, 15, null, NaN
                assert row_symbols(page) == ["ZERO", "NEG", "TIE_A", "TIE_B", "WNULL1", "WNAN"]
                page.locator("#holdings-table-toggle").click()
                assert visible_row_symbols(page) == ["ZERO", "NEG", "TIE_A", "TIE_B", "WNULL1", "WNAN"]
                search.fill("tie")
                assert visible_row_symbols(page) == ["TIE_A", "TIE_B"]
                search.fill("")
                assert visible_row_symbols(page) == ["ZERO", "NEG", "TIE_A", "TIE_B", "WNULL1", "WNAN"]
                page.locator("#holdings-table-toggle").click()
                assert visible_row_symbols(page) == ["ZERO", "NEG", "TIE_A", "TIE_B", "WNULL1"]
                page.locator("#holdings-sort-reset").click()
                assert row_symbols(page) == null_first_default
                assert page.evaluate("() => window.__sw33NullFirst.holdings.map(h => h.symbol)") == null_first_default

                # All holdings missing weights and returns (preserves source order & shows unavailable everywhere)
                page.evaluate(
                    """() => {
                        window.__sw33AllMissing = {
                            base_currency: 'GBP',
                            cash_weight_pct: 0,
                            holdings: [
                                { symbol: 'M1', name: 'Missing One', quantity: null, weight_pct: null, average_cost: null, current_price: null, unrealised_return_pct: null, unrealised_pnl: null, currency: 'GBP' },
                                { symbol: 'M2', name: 'Missing Two', quantity: undefined, weight_pct: undefined, average_cost: undefined, current_price: undefined, unrealised_return_pct: '', unrealised_pnl: '', currency: 'GBP' },
                                { symbol: 'M3', name: 'Missing Three', quantity: '  ', weight_pct: '   ', average_cost: 'N/A', current_price: NaN, unrealised_return_pct: NaN, unrealised_pnl: null, currency: 'GBP' },
                                { symbol: 'M4', name: 'Missing Four', quantity: 10, weight_pct: NaN, average_cost: 12, current_price: 12, unrealised_return_pct: '  ', unrealised_pnl: undefined, currency: 'GBP' },
                                { symbol: 'M5', name: 'Missing Five', quantity: 5, weight_pct: '', average_cost: null, current_price: null, unrealised_return_pct: null, unrealised_pnl: null, currency: 'GBP' },
                                { symbol: 'M6', name: 'Missing Six', quantity: 2, weight_pct: null, average_cost: null, current_price: null, unrealised_return_pct: undefined, unrealised_pnl: null, currency: 'GBP' },
                            ]
                        };
                        renderHoldings(window.__sw33AllMissing);
                    }"""
                )
                assert page.locator("#largest-position").text_content() == "M1 · —"
                all_missing_syms = ["M1", "M2", "M3", "M4", "M5", "M6"]
                assert row_symbols(page) == all_missing_syms
                all_missing_cells = page.evaluate(
                    """() => Array.from(document.getElementById('holdings-table').rows).every(r =>
                        r.cells[1].querySelector('[aria-hidden="true"]')?.textContent === '—' &&
                        r.cells[4].querySelector('[aria-hidden="true"]')?.textContent === '—'
                    )"""
                )
                assert all_missing_cells, "Expected unavailable dash across all rows for weight and return"
                for btn in (weight_btn, return_btn):
                    btn.click()  # desc
                    assert row_symbols(page) == all_missing_syms
                    assert "(unavailable last)" in page.locator("#holdings-sort-label").text_content()
                    btn.click()  # asc
                    assert row_symbols(page) == all_missing_syms
                    btn.click()  # default
                    assert row_symbols(page) == all_missing_syms

                # Full page reload resets to default state cleanly
                state["payload"] = make_fixture_payload()
                page.reload(wait_until="domcontentloaded")
                page.wait_for_selector("#holdings-table tr")
                assert page.locator('[data-sort-col="weight"]').get_attribute("aria-sort") == "none"
                assert page.locator('[data-sort-col="return"]').get_attribute("aria-sort") == "none"
                assert row_symbols(page) == default_syms

                results["widths"][str(width)] = {
                    "default_metrics": metrics,
                    "active_metrics": active_metrics,
                    "console_errors": errors,
                    "status": "PASS" if not errors else "FAIL",
                }
                assert not errors, f"Console/page errors at {width}px: {errors}"
                ctx.close()

            # 3. Empty, Error and Blocked localStorage states at 390 px
            for special_mode in ("empty", "error", "blocked_storage"):
                state = {
                    "mode": "normal" if special_mode == "blocked_storage" else special_mode,
                    "payload": make_fixture_payload(),
                    "blocked_external": [],
                }
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                page = ctx.new_page()
                if special_mode == "blocked_storage":
                    page.add_init_script(
                        """
                        Object.defineProperty(window, 'localStorage', {
                            get() { throw new DOMException('Blocked by fixture', 'SecurityError'); }
                        });
                        """
                    )
                attach_offline_routes(page, state)
                page.goto(f"{base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                page.wait_for_selector("#holdings-table tr")
                if special_mode in ("empty", "error"):
                    expected_text = "No open holdings." if special_mode == "empty" else "Unable to load holdings."
                    assert expected_text in page.locator("#holdings-table").text_content()
                    assert page.locator('[data-sort-key="weight"]').is_disabled()
                    assert page.locator('[data-sort-key="return"]').is_disabled()
                    assert page.locator("#holdings-sort-meta").is_hidden()
                    assert page.locator("#holding-search").is_hidden()
                else:
                    page.locator('[data-sort-key="weight"]').click()
                    assert page.locator('[data-sort-col="weight"]').get_attribute("aria-sort") == "descending"
                    assert row_symbols(page)[0] == "BRK.B"
                results["checks_passed"].append(special_mode)
                ctx.close()

            browser.close()
    finally:
        server.shutdown()

    results["checks_passed"].extend([
        "default_order_preserved",
        "baseline_calculations_unchanged",
        "weight_sort_ties_and_precision",
        "return_sort_negatives_zero_ties_and_unavailable_last",
        "keyboard_enter_space_and_focus_return",
        "expand_collapse_with_sorting",
        "search_and_clear_search_with_sorting",
        "html_escaping_and_sethistock_links",
        "no_source_mutation_or_plotly_redraw",
        "in_page_refresh_and_reload",
        "null_first_holding_weight_via_direct_render",
        "all_missing_holdings_via_direct_render",
        "widths_320_390_1440_zero_page_overflow",
    ])
    print(json.dumps(results, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Verify SW-33 SethiPortfolio holdings sorting offline.")
    parser.add_argument("--screenshots", type=Path, default=None, help="Optional private directory for screenshots.")
    args = parser.parse_args()
    run_suite(args.screenshots)


if __name__ == "__main__":
    sys.exit(main())
