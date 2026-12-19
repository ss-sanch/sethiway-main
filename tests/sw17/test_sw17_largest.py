#!/usr/bin/env python3
"""Offline Playwright verification for SW-17 SethiPortfolio largest-position card.

Intercepts 100% of external requests using local synthetic fixtures and stubs
for Tailwind CSS, Plotly, and Supabase. Verified at mobile (390x844) and
desktop (1440x900) viewports.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import pathlib
import shutil
import socketserver
import sys
import threading
import urllib.parse
from typing import Any

from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "sw17" / "fixtures" / "sw17-largest-fixtures.json"

PORTFOLIO_API_HOST = "sethistock-api.onrender.com"
STUB_CDN_HOSTS = {
    "cdn.tailwindcss.com",
    "cdn.plot.ly",
    "cdn.jsdelivr.net",
}

VIEWPORTS = [
    {"name": "mobile_390", "width": 390, "height": 844},
    {"name": "desktop_1440", "width": 1440, "height": 900},
]

TAILWIND_STUB_JS = r"""
(() => {
    const css = `
        *, *::before, *::after { box-sizing: border-box; }
        html, body { margin: 0; padding: 0; font-family: system-ui, -apple-system, sans-serif; color: #111827; background: #f8fafc; overflow-x: hidden; max-width: 100vw; }
        img { max-width: 100%; height: auto; }
        .hidden { display: none !important; }
        .grid { display: grid; gap: 12px; }
        .grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .grid-cols-1 { grid-template-columns: minmax(0, 1fr); }
        .flex { display: flex; }
        .flex-col { flex-direction: column; }
        .flex-wrap { flex-wrap: wrap; }
        .items-center { align-items: center; }
        .justify-between { justify-content: space-between; }
        .overflow-x-auto { overflow-x: auto; max-width: 100%; }
        .overflow-hidden { overflow: hidden; }
        .rounded-xl, .rounded-2xl { border-radius: 12px; }
        .border { border: 1px solid #e5e7eb; }
        .bg-white { background: #ffffff; }
        .bg-gray-50 { background: #f9fafb; }
        .p-3 { padding: 12px; }
        .p-5 { padding: 16px; }
        .mt-1 { margin-top: 4px; }
        .mt-3 { margin-top: 12px; }
        .font-black { font-weight: 800; }
        .text-xl { font-size: 1.25rem; }
        .text-sm { font-size: 0.875rem; }
        .text-xs { font-size: 0.75rem; }
        .uppercase { text-transform: uppercase; }
        .w-full { width: 100%; }
        table { width: 100%; border-collapse: collapse; }
        th, td { padding: 8px 10px; border-bottom: 1px solid #f3f4f6; text-align: left; }
        section, div, p, h1, h2, h3, h4 { min-width: 0; overflow-wrap: break-word; }
        #weights-chart, #performance-chart, #drawdown-chart, #rolling-chart { width: 100%; min-height: 120px; }
        .site-header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; padding: 10px 16px; background: #fff; border-bottom: 1px solid #e5e7eb; max-width: 100vw; }
        .site-header__actions { display: flex; flex-wrap: wrap; gap: 8px; }
        .site-nav { display: flex; flex-wrap: wrap; gap: 10px; }
        footer img { max-width: 120px; height: auto; }
        @media (min-width: 1280px) {
            .xl\\:grid-cols-\\[420px_minmax\\(0\\,1fr\\)\\] { grid-template-columns: 420px minmax(0, 1fr); }
        }
    `;
    const style = document.createElement('style');
    style.dataset.sw17Stub = 'tailwind';
    style.textContent = css;
    document.head.appendChild(style);
})();
"""

PLOTLY_STUB_JS = r"""
(() => {
    window.__SW17_PLOTLY_CALLS__ = {};
    function record(id, data, layout) {
        const key = typeof id === 'string' ? id : (id?.id || 'unknown');
        window.__SW17_PLOTLY_CALLS__[key] = { data, layout };
        const el = typeof id === 'string' ? document.getElementById(id) : id;
        if (el) {
            const first = Array.isArray(data) && data[0] ? data[0] : {};
            const labels = Array.isArray(first.labels) ? first.labels : [];
            const values = Array.isArray(first.values) ? first.values : [];
            el.innerHTML = `<div data-plotly-stub="${key}" style="padding:12px;border:1px dashed #cbd5e1;border-radius:8px;font-size:12px;color:#475569;">Stub chart: ${labels.map((l, i) => `${l} ${values[i]}%`).join(', ') || 'series'}</div>`;
        }
        return Promise.resolve(el);
    }
    window.Plotly = {
        newPlot: record,
        react: record,
        relayout: () => Promise.resolve(),
        purge: (id) => {
            const el = typeof id === 'string' ? document.getElementById(id) : id;
            if (el) el.innerHTML = '';
        },
        Plots: { resize: () => {} }
    };
})();
"""

SUPABASE_STUB_JS = r"""
(() => {
    window.supabase = {
        createClient: () => ({
            auth: {
                getSession: async () => ({ data: { session: null }, error: null }),
                onAuthStateChange: () => ({ data: { subscription: { unsubscribe: () => {} } } }),
            }
        })
    };
})();
"""

BROWSER_SCENARIOS = [
    {"case_id": "aapl40_msft60", "mode": "api"},
    {"case_id": "msft60_aapl40", "mode": "api"},
    {"case_id": "tie_aapl50_msft50", "mode": "api"},
    {"case_id": "three_way_tie", "mode": "api"},
    {"case_id": "empty_with_cash", "mode": "api"},
    {"case_id": "empty_no_cash", "mode": "api"},
    {"case_id": "missing_one_weight_omitted", "mode": "api_invalid_core"},
    {"case_id": "missing_one_weight_null", "mode": "api_invalid_core"},
    {"case_id": "negative_weight_mixed", "mode": "api_invalid_weight"},
    {"case_id": "over_100_weight", "mode": "api_invalid_weight"},
    {"case_id": "all_zero_no_cash", "mode": "api_invalid_weight"},
    {"case_id": "http_500_error", "mode": "http_500"},
    {"case_id": "direct_render_frozen_inputs", "mode": "direct"},
]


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


def build_payload(fixtures: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    holdings = []
    for entry in case["holdings"]:
        row = dict(fixtures["holdings_catalog"][entry["ref"]])
        if "symbol_override" in entry:
            row["symbol"] = entry["symbol_override"]
        if not entry.get("omit_weight"):
            row["weight_pct"] = entry["weight_pct"]
        holdings.append(row)
    snapshot = dict(fixtures["base_snapshot"])
    snapshot["cash_weight_pct"] = case["cash_weight_pct"]
    snapshot["holdings"] = holdings
    return {
        "portfolio": fixtures["portfolio"],
        "snapshot": snapshot,
    }


def make_route_handler(
    fixtures: dict[str, Any],
    portfolio_response: tuple[int, dict[str, Any]],
    unexpected_requests: list[str],
):
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }

    def fulfill_json(route: Route, body: dict[str, Any], status: int = 200) -> None:
        route.fulfill(
            status=status,
            content_type="application/json",
            headers=cors_headers,
            body=json.dumps(body),
        )

    def handle_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = (parsed.hostname or "").lower()
        if host in {"127.0.0.1", "localhost"}:
            route.continue_()
            return
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers=cors_headers, body="")
            return
        if host == "cdn.tailwindcss.com":
            route.fulfill(status=200, content_type="application/javascript", body=TAILWIND_STUB_JS)
            return
        if host == "cdn.plot.ly":
            route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB_JS)
            return
        if host == "cdn.jsdelivr.net":
            route.fulfill(status=200, content_type="application/javascript", body=SUPABASE_STUB_JS)
            return
        if host == PORTFOLIO_API_HOST:
            path = parsed.path
            if path == "/api/portfolio/fundamental":
                status, body = portfolio_response
                fulfill_json(route, body, status=status)
                return
            if path == "/api/portfolio/fundamental/performance":
                fulfill_json(route, fixtures["performance"], status=200)
                return
            fulfill_json(route, {"error": "Stubbed secondary endpoint"}, status=404)
            return
        unexpected_requests.append(url)
        route.abort("blockedbyclient")

    return handle_route


def resolve_chrome_executable() -> str | None:
    for name in ("chromium", "chromium-browser", "google-chrome"):
        found = shutil.which(name)
        if found:
            return found
    return None


def wait_until_loaded(page: Page, expected_text: str) -> None:
    page.wait_for_function(
        "(target) => document.getElementById('largest-position')?.textContent === target",
        arg=expected_text,
        timeout=8000,
    )


def run_viewport_scenario(
    browser,
    base_url: str,
    fixtures: dict[str, Any],
    case_map: dict[str, dict[str, Any]],
    viewport: dict[str, Any],
    scenario: dict[str, Any],
    screenshot_dir: pathlib.Path | None,
) -> dict[str, Any]:
    case_id = scenario["case_id"]
    mode = scenario["mode"]
    unexpected_requests: list[str] = []
    console_errors: list[str] = []
    page_errors: list[str] = []

    if mode == "http_500":
        portfolio_response = (500, {"error": "Simulated HTTP 500"})
        expected_text = "Unavailable"
    elif mode == "direct":
        portfolio_response = (200, build_payload(fixtures, case_map["aapl40_msft60"]))
        expected_text = "MSFT · 60.00%"
    else:
        case = case_map[case_id]
        portfolio_response = (200, build_payload(fixtures, case))
        expected_text = case["expected_text"]

    context = browser.new_context(viewport={"width": viewport["width"], "height": viewport["height"]})
    context.route("**/*", make_route_handler(fixtures, portfolio_response, unexpected_requests))
    page = context.new_page()

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
    )

    try:
        page.goto(f"{base_url}/sethiportfolio.html#holdings", wait_until="domcontentloaded", timeout=15000)
        wait_until_loaded(page, expected_text)

        actual_text = page.locator("#largest-position").inner_text().strip()
        assert actual_text == expected_text, f"{viewport['name']}/{case_id}: expected {expected_text!r}, got {actual_text!r}"

        if mode in {"api", "api_invalid_weight"}:
            case = case_map[case_id]
            row_symbols = page.evaluate(
                """() => Array.from(document.querySelectorAll('#holdings-table a[title^="Analyse "]'))
                    .map(a => a.getAttribute('title').replace(/^Analyse /, '').replace(/ in SethiStock$/, ''))"""
            )
            assert row_symbols == case["expected_order"], f"{viewport['name']}/{case_id}: table order {row_symbols} != {case['expected_order']}"

            count_text = page.locator("#holdings-count").inner_text().strip()
            expected_count = f"{len(case['holdings'])} position{'' if len(case['holdings']) == 1 else 's'}"
            assert count_text == expected_count, f"{viewport['name']}/{case_id}: count {count_text!r} != {expected_count!r}"

            if mode == "api" and case["expected_order"]:
                chart_labels = page.evaluate(
                    "() => (window.__SW17_PLOTLY_CALLS__?.['weights-chart']?.data?.[0]?.labels || []).filter(l => l !== 'Cash')"
                )
                assert chart_labels == case["expected_order"], f"{viewport['name']}/{case_id}: chart order {chart_labels} != {case['expected_order']}"

                first_link = page.locator("#holdings-table a").first
                first_link.focus()
                focused_href = page.evaluate("() => document.activeElement?.getAttribute('href') || ''")
                expected_sym = urllib.parse.quote(case["expected_order"][0])
                assert f"ticker={expected_sym}" in focused_href, f"{viewport['name']}/{case_id}: keyboard focus href {focused_href!r}"

            if case_id == "negative_weight_mixed":
                chart_labels = page.evaluate(
                    "() => window.__SW17_PLOTLY_CALLS__?.['weights-chart']?.data?.[0]?.labels || []"
                )
                assert "AAPL" not in chart_labels and "MSFT" in chart_labels, f"{viewport['name']}/{case_id}: unexpected chart labels {chart_labels}"
                assert "%" not in actual_text, f"{viewport['name']}/{case_id}: fabricated % in {actual_text!r}"
                first_weight_cell = page.locator("#holdings-table tr").first.locator("td").nth(1).inner_text().strip()
                assert first_weight_cell == "—", f"{viewport['name']}/{case_id}: negative row weight {first_weight_cell!r}"

            if case_id == "over_100_weight":
                chart_fallback = page.locator("#weights-chart").inner_text()
                assert "Allocation data unavailable." in chart_fallback, f"{viewport['name']}/{case_id}: chart fallback missing"
                assert "%" not in actual_text

            if case_id == "all_zero_no_cash":
                assert "%" not in actual_text

            if case_id in {"empty_with_cash", "empty_no_cash"}:
                assert "%" not in actual_text
                assert "No open holdings." in page.locator("#holdings-table").inner_text()

            if case_id in {"aapl40_msft60", "msft60_aapl40", "tie_aapl50_msft50", "three_way_tie"}:
                assert page.evaluate("() => localStorage.getItem('sethiPortfolio:core:v1:fundamental') !== null")

        elif mode in {"api_invalid_core", "http_500"}:
            table_text = page.locator("#holdings-table").inner_text()
            assert "Unable to load holdings." in table_text, f"{viewport['name']}/{case_id}: table text {table_text!r}"
            assert "%" not in actual_text and "Loading" not in actual_text
            assert page.evaluate("() => localStorage.getItem('sethiPortfolio:core:v1:fundamental') === null")

        elif mode == "direct":
            direct_results = page.evaluate(
                """() => {
                    const freezeDeep = (obj) => {
                        if (obj && typeof obj === 'object' && !Object.isFrozen(obj)) {
                            Object.freeze(obj);
                            Object.keys(obj).forEach(k => freezeDeep(obj[k]));
                        }
                        return obj;
                    };
                    const cases = [
                        { id: 'aapl40_msft60', snap: { cash_weight_pct: 0, holdings: [{ symbol: 'AAPL', name: 'Apple', weight_pct: 40, quantity: 10 }, { symbol: 'MSFT', name: 'Microsoft', weight_pct: 60, quantity: 10 }] }, expected: 'MSFT · 60.00%' },
                        { id: 'msft60_aapl40', snap: { cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', name: 'Microsoft', weight_pct: 60, quantity: 10 }, { symbol: 'AAPL', name: 'Apple', weight_pct: 40, quantity: 10 }] }, expected: 'MSFT · 60.00%' },
                        { id: 'tie', snap: { cash_weight_pct: 0, holdings: [{ symbol: 'AAPL', weight_pct: 50 }, { symbol: 'MSFT', weight_pct: 50 }] }, expected: 'AAPL, MSFT · 50.00%' },
                        { id: 'missing', snap: { cash_weight_pct: 0, holdings: [{ symbol: 'AAPL' }, { symbol: 'MSFT', weight_pct: 60 }] }, expected: 'Unavailable' },
                        { id: 'null_weight', snap: { cash_weight_pct: 0, holdings: [{ symbol: 'AAPL', weight_pct: null }, { symbol: 'MSFT', weight_pct: 60 }] }, expected: 'Unavailable' },
                        { id: 'nan_weight', snap: { cash_weight_pct: 0, holdings: [{ symbol: 'AAPL', weight_pct: NaN }] }, expected: 'Unavailable' },
                        { id: 'inf_weight', snap: { cash_weight_pct: 0, holdings: [{ symbol: 'AAPL', weight_pct: Infinity }] }, expected: 'Unavailable' },
                        { id: 'str_weight', snap: { cash_weight_pct: 0, holdings: [{ symbol: 'AAPL', weight_pct: '60' }] }, expected: 'Unavailable' },
                        { id: 'empty', snap: { cash_weight_pct: 0, holdings: [] }, expected: '—' },
                    ];
                    return cases.map(tc => {
                        const before = JSON.stringify(tc.snap);
                        freezeDeep(tc.snap);
                        window.renderHoldings(tc.snap);
                        const after = JSON.stringify(tc.snap);
                        return {
                            id: tc.id,
                            actual: document.getElementById('largest-position').textContent,
                            expected: tc.expected,
                            unchanged: before === after
                        };
                    });
                }"""
            )
            for res in direct_results:
                assert res["actual"] == res["expected"], f"{viewport['name']}/direct/{res['id']}: {res['actual']!r} != {res['expected']!r}"
                assert res["unchanged"], f"{viewport['name']}/direct/{res['id']}: input snapshot mutated!"

        overflow = page.evaluate(
            """() => {
                const card = document.getElementById('largest-position')?.closest('div');
                return {
                    docScroll: document.documentElement.scrollWidth,
                    docClient: document.documentElement.clientWidth,
                    cardScroll: card ? card.scrollWidth : 0,
                    cardClient: card ? card.clientWidth : 0,
                };
            }"""
        )
        assert overflow["docScroll"] <= overflow["docClient"], f"{viewport['name']}/{case_id}: document overflow {overflow}"
        assert overflow["cardScroll"] <= overflow["cardClient"], f"{viewport['name']}/{case_id}: card overflow {overflow}"

        assert not unexpected_requests, f"{viewport['name']}/{case_id}: unexpected external requests: {unexpected_requests}"
        assert not page_errors, f"{viewport['name']}/{case_id}: page errors: {page_errors}"

        if mode in {"api", "direct"}:
            assert not console_errors, f"{viewport['name']}/{case_id}: console errors: {console_errors}"
        else:
            # Intentional failed/invalid core loads log a single core load error via console.error.
            non_expected = [e for e in console_errors if "SethiPortfolio core load failed" not in e and "Failed to load resource" not in e]
            assert not non_expected, f"{viewport['name']}/{case_id}: unexpected console errors: {non_expected}"

        if screenshot_dir and case_id in {"aapl40_msft60", "tie_aapl50_msft50", "missing_one_weight_omitted"}:
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            out_path = screenshot_dir / f"sw17_{viewport['name']}_{case_id}.png"
            page.locator("#holdings + section").scroll_into_view_if_needed()
            page.screenshot(path=str(out_path))

        return {"status": "PASS", "viewport": viewport["name"], "case_id": case_id, "text": actual_text}
    finally:
        context.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    args = parser.parse_args()

    fixtures = load_fixtures()
    case_map = {case["id"]: case for case in fixtures["cases"]}
    server, base_url = start_local_server()
    executable_path = resolve_chrome_executable()

    results = []
    try:
        with sync_playwright() as p:
            launch_kwargs: dict[str, Any] = {"headless": True}
            if executable_path:
                launch_kwargs["executable_path"] = executable_path
            browser = p.chromium.launch(**launch_kwargs)
            try:
                for viewport in VIEWPORTS:
                    for scenario in BROWSER_SCENARIOS:
                        res = run_viewport_scenario(
                            browser,
                            base_url,
                            fixtures,
                            case_map,
                            viewport,
                            scenario,
                            args.screenshot_dir,
                        )
                        results.append(res)
                        print(f"PASS {res['viewport']} / {res['case_id']}: {res['text']}")
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()

    print(f"\nSW-17 browser suite: {len(results)} / {len(results)} PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
