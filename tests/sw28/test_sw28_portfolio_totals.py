#!/usr/bin/env python3
"""Offline Playwright verification for SW-28 SethiPortfolio total-weight validation.

Intercepts 100% of external requests using local synthetic fixtures and stubs for
Tailwind CSS, Plotly, and Supabase. Verified at mobile (390x844) and desktop
(1440x900) viewports.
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
FIXTURES_PATH = REPO_ROOT / "tests" / "sw28" / "fixtures" / "sw28-portfolio-totals-fixtures.json"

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

RISK_HREF = "sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var"
ANALYTICS_HREF = "sethiquant.html?portfolio=fundamental&source=sethiportfolio-analytics#section-var"
CACHE_KEY = "sethiPortfolio:core:v1:fundamental"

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
        .rounded-lg, .rounded-xl, .rounded-2xl { border-radius: 10px; }
        .border { border: 1px solid #e5e7eb; }
        .border-amber-200 { border-color: #fde68a; }
        .bg-white { background: #ffffff; }
        .bg-gray-50 { background: #f9fafb; }
        .bg-amber-50 { background: #fffbeb; }
        .bg-cyan-50 { background: #ecfeff; }
        .bg-indigo-50 { background: #eef2ff; }
        .text-amber-900 { color: #78350f; }
        .text-cyan-800 { color: #155e75; }
        .text-indigo-700 { color: #4338ca; }
        .px-3 { padding-left: 12px; padding-right: 12px; }
        .px-4 { padding-left: 16px; padding-right: 16px; }
        .py-2 { padding-top: 8px; padding-bottom: 8px; }
        .py-2\\.5 { padding-top: 10px; padding-bottom: 10px; }
        .p-3 { padding: 12px; }
        .p-5 { padding: 16px; }
        .mt-1 { margin-top: 4px; }
        .mt-3 { margin-top: 12px; }
        .mb-4 { margin-bottom: 16px; }
        .mb-5 { margin-bottom: 16px; }
        .font-black { font-weight: 800; }
        .font-bold { font-weight: 700; }
        .text-xl { font-size: 1.25rem; }
        .text-sm { font-size: 0.875rem; }
        .text-xs { font-size: 0.75rem; }
        .leading-relaxed { line-height: 1.5; }
        .uppercase { text-transform: uppercase; }
        .w-full { width: 100%; }
        .inline-block { display: inline-block; }
        .shrink-0 { flex-shrink: 0; }
        a { text-decoration: none; display: inline-block; }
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
            .xl\\:flex-row { flex-direction: row; }
            .xl\\:justify-between { justify-content: space-between; }
            .xl\\:items-start { align-items: flex-start; }
        }
    `;
    const style = document.createElement('style');
    style.dataset.sw28Stub = 'tailwind';
    style.textContent = css;
    document.head.appendChild(style);
})();
"""

PLOTLY_STUB_JS = r"""
(() => {
    window.__SW28_PLOTLY_CALLS__ = {};
    function record(id, data, layout) {
        const key = typeof id === 'string' ? id : (id?.id || 'unknown');
        window.__SW28_PLOTLY_CALLS__[key] = { data, layout };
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

SCENARIOS = [
    {"id": "msft60_aapl20_zero_cash", "mode": "case", "shot": True},
    {"id": "msft60_aapl20_cash20", "mode": "case", "shot": True},
    {"id": "reversed_aapl40_msft60", "mode": "case", "shot": False},
    {"id": "missing_weight_null", "mode": "case", "shot": False},
    {"id": "missing_weight_omitted", "mode": "case", "shot": False},
    {"id": "boundary_99_5_zero_cash", "mode": "case", "shot": False},
    {"id": "boundary_99_49_zero_cash", "mode": "case", "shot": False},
    {"id": "boundary_100_5_zero_cash", "mode": "case", "shot": False},
    {"id": "boundary_100_51_zero_cash", "mode": "case", "shot": False},
    {"id": "boundary_99_49_with_cash", "mode": "case", "shot": False},
    {"id": "boundary_100_51_with_cash", "mode": "case", "shot": False},
    {"id": "zero_alongside_positive_with_cash", "mode": "case", "shot": False},
    {"id": "empty_with_cash", "mode": "case", "shot": False},
    {"id": "http_500_no_cache", "mode": "http_500", "shot": False},
    {"id": "stale_valid_cache_overridden_by_invalid_live", "mode": "cache_override", "shot": False},
    {"id": "invalid_cache_survives_http_500", "mode": "invalid_cache_500", "shot": False},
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
    if case.get("omit_cash"):
        snapshot.pop("cash_weight_pct", None)
    else:
        snapshot["cash_weight_pct"] = case["cash_weight_pct"]
    if "portfolio_value_override" in case:
        snapshot["portfolio_value"] = case["portfolio_value_override"]
    snapshot["holdings"] = holdings
    return {"portfolio": fixtures["portfolio"], "snapshot": snapshot}


def resolve_chrome_executable() -> str | None:
    for name in ("chromium", "chromium-browser", "google-chrome"):
        found = shutil.which(name)
        if found:
            return found
    return None


def make_route_handler(
    fixtures: dict[str, Any],
    portfolio_response: tuple[int, dict[str, Any]],
    unexpected_requests: list[str],
    mutations: list[str],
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
            if route.request.method != "GET":
                mutations.append(f"{route.request.method} {url}")
                fulfill_json(route, {"error": "Blocked write"}, status=405)
                return
            if parsed.path == "/api/portfolio/fundamental":
                status, body = portfolio_response
                fulfill_json(route, body, status=status)
                return
            if parsed.path == "/api/portfolio/fundamental/performance":
                fulfill_json(route, fixtures["performance"], status=200)
                return
            fulfill_json(route, {"error": "Stubbed secondary endpoint"}, status=404)
            return
        unexpected_requests.append(url)
        route.abort("blockedbyclient")

    return handle_route


def check_no_overflow(page: Page, label: str) -> None:
    metrics = page.evaluate(
        """() => ({
            scrollWidth: document.documentElement.scrollWidth,
            innerWidth: window.innerWidth
        })"""
    )
    overflow = metrics["scrollWidth"] - metrics["innerWidth"]
    assert overflow <= 1, f"{label}: horizontal overflow {overflow}px ({metrics})"


def inspect_handoffs(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            function read(id, noteId) {
                const el = document.getElementById(id);
                const note = document.getElementById(noteId);
                return {
                    hasHref: el.hasAttribute('href'),
                    href: el.getAttribute('href'),
                    ariaDisabled: el.getAttribute('aria-disabled'),
                    ariaDescribedBy: el.getAttribute('aria-describedby'),
                    tabindex: el.getAttribute('tabindex'),
                    role: el.getAttribute('role'),
                    disabledClass: el.classList.contains('risk-handoff-disabled'),
                    noteHidden: note.hidden,
                    noteRole: note.getAttribute('role'),
                    noteText: note.textContent,
                };
            }
            const holdingsNote = document.getElementById('allocation-validation-note');
            return {
                risk: read('risk-lab-handoff', 'risk-handoff-note'),
                analytics: read('analytics-risk-lab-handoff', 'analytics-risk-handoff-note'),
                holdingsNote: {
                    hidden: holdingsNote.hidden,
                    role: holdingsNote.getAttribute('role'),
                    text: holdingsNote.textContent,
                },
                largest: document.getElementById('largest-position').textContent,
                tableOrder: [...document.querySelectorAll('#holdings-table a[title^="Analyse "]')].map(
                    a => a.getAttribute('title').replace(/^Analyse /, '').replace(/ in SethiStock$/, '')
                ),
            };
        }"""
    )


def verify_scenario(
    browser,
    base_url: str,
    fixtures: dict[str, Any],
    cases_by_id: dict[str, dict[str, Any]],
    viewport: dict[str, Any],
    scenario: dict[str, Any],
    screenshot_dir: pathlib.Path | None,
) -> None:
    label = f"{viewport['name']}::{scenario['id']}"
    mode = scenario["mode"]
    seed_cache: dict[str, Any] | None = None

    if mode == "case":
        tc = cases_by_id[scenario["id"]]
        api_response = (200, build_payload(fixtures, tc))
        expect_valid = tc["expect_risk_valid"]
        expected_reason = tc["expected_reason"]
        expected_largest = tc["expected_largest"]
        expected_order = tc["expected_order"]
        expect_core_rendered = tc["expect_core_valid"]
    elif mode == "http_500":
        api_response = (500, {"detail": "Synthetic upstream failure"})
        expect_valid = False
        expected_reason = "Live portfolio data could not be loaded."
        expected_largest = "Unavailable"
        expected_order = []
        expect_core_rendered = False
    elif mode == "cache_override":
        valid_case = cases_by_id["msft60_aapl20_cash20"]
        invalid_case = cases_by_id["msft60_aapl20_zero_cash"]
        seed_cache = {
            "savedAt": 1700000000000,  # Expired TTL so loadPortfolio() refreshes live
            "payload": build_payload(fixtures, valid_case),
            "performance": fixtures["performance"],
        }
        api_response = (200, build_payload(fixtures, invalid_case))
        expect_valid = False
        expected_reason = invalid_case["expected_reason"]
        expected_largest = invalid_case["expected_largest"]
        expected_order = invalid_case["expected_order"]
        expect_core_rendered = True
    elif mode == "invalid_cache_500":
        invalid_case = cases_by_id["msft60_aapl20_zero_cash"]
        seed_cache = {
            "savedAt": 1700000000000,  # Expired TTL; live returns 500
            "payload": build_payload(fixtures, invalid_case),
            "performance": fixtures["performance"],
        }
        api_response = (500, {"detail": "Synthetic refresh failure"})
        expect_valid = False
        expected_reason = invalid_case["expected_reason"]
        expected_largest = invalid_case["expected_largest"]
        expected_order = invalid_case["expected_order"]
        expect_core_rendered = True
    else:
        raise ValueError(f"Unknown mode: {mode}")

    context = browser.new_context(viewport={"width": viewport["width"], "height": viewport["height"]})
    if seed_cache is not None:
        context.add_init_script(
            f"localStorage.setItem({json.dumps(CACHE_KEY)}, {json.dumps(json.dumps(seed_cache))});"
        )
    page = context.new_page()
    unexpected_requests: list[str] = []
    mutations: list[str] = []
    page_errors: list[str] = []
    console_errors: list[str] = []

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error"
        and "Failed to load resource" not in msg.text
        and "SethiPortfolio core load failed" not in msg.text
        and "SethiPortfolio " not in msg.text
        else None,
    )
    page.route("**/*", make_route_handler(fixtures, api_response, unexpected_requests, mutations))

    page.goto(f"{base_url}/sethiportfolio.html#holdings", wait_until="domcontentloaded")
    page.wait_for_function(
        """() => {
            const st = document.getElementById('data-status')?.textContent || '';
            return st.includes('Data checked') || st.includes('Live data temporarily unavailable') || st.includes('update unavailable');
        }""",
        timeout=10000,
    )
    check_no_overflow(page, f"{label}:holdings")

    state = inspect_handoffs(page)
    assert state["largest"] == expected_largest, f"{label}: largest {state['largest']!r} != {expected_largest!r}"
    if expect_core_rendered:
        assert state["tableOrder"] == expected_order, f"{label}: order {state['tableOrder']} != {expected_order}"

    if expect_valid:
        assert state["holdingsNote"]["hidden"] is True, f"{label}: holdings note should be hidden"
        assert state["risk"]["hasHref"] and state["risk"]["href"] == RISK_HREF, f"{label}: risk href"
        assert state["analytics"]["hasHref"] and state["analytics"]["href"] == ANALYTICS_HREF, f"{label}: analytics href"
        assert state["risk"]["ariaDisabled"] is None and state["analytics"]["ariaDisabled"] is None
        assert state["risk"]["noteHidden"] is True and state["analytics"]["noteHidden"] is True
    else:
        assert state["holdingsNote"]["hidden"] is False, f"{label}: holdings note should be visible"
        assert state["holdingsNote"]["role"] == "alert", f"{label}: holdings note role"
        assert expected_reason in state["holdingsNote"]["text"], f"{label}: holdings note text {state['holdingsNote']['text']!r}"
        for key in ("risk", "analytics"):
            assert state[key]["hasHref"] is False, f"{label}: {key} should have no href"
            assert state[key]["ariaDisabled"] == "true", f"{label}: {key} aria-disabled"
            assert state[key]["tabindex"] == "-1", f"{label}: {key} tabindex"
            assert state[key]["disabledClass"] is True, f"{label}: {key} disabled class"
            assert state[key]["noteHidden"] is False, f"{label}: {key} note visible"
            assert state[key]["noteRole"] == "alert", f"{label}: {key} note role"
            assert expected_reason in state[key]["noteText"], f"{label}: {key} note text {state[key]['noteText']!r}"

    if screenshot_dir and scenario.get("shot"):
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        page.locator("#holdings").scroll_into_view_if_needed()
        page.screenshot(path=str(screenshot_dir / f"{viewport['name']}_{scenario['id']}_holdings.png"))

    # Open Risk & Exposure tab and verify #risk-lab-handoff
    page.locator('button[data-lab-tab="risk"]').click()
    page.wait_for_selector("#risk-lab-handoff", state="visible", timeout=5000)
    check_no_overflow(page, f"{label}:risk_tab")

    if not expect_valid:
        assert page.locator("#risk-lab-handoff").is_disabled() is True, f"{label}: risk handoff should report disabled"
        current_url = page.url
        page.locator("#risk-lab-handoff").click(force=True)
        assert page.url == current_url, f"{label}: clicking disabled risk handoff navigated"
    else:
        assert page.locator("#risk-lab-handoff").is_enabled() is True, f"{label}: risk handoff should report enabled"
        page.locator("#risk-lab-handoff").focus()
        focused_id = page.evaluate("() => document.activeElement?.id")
        assert focused_id == "risk-lab-handoff", f"{label}: risk handoff focusable"

    if screenshot_dir and scenario.get("shot"):
        page.locator("#risk-analytics-card").scroll_into_view_if_needed()
        page.screenshot(path=str(screenshot_dir / f"{viewport['name']}_{scenario['id']}_risk.png"))

    # Open Performance Diagnostics -> Return Efficiency tab and verify #analytics-risk-lab-handoff
    page.locator('button[data-lab-tab="performance"]').click()
    page.locator('button[data-performance-diagnostic="efficiency"]').click()
    page.wait_for_selector("#analytics-risk-lab-handoff", state="visible", timeout=5000)
    check_no_overflow(page, f"{label}:analytics_tab")

    if not expect_valid:
        assert page.locator("#analytics-risk-lab-handoff").is_disabled() is True, f"{label}: analytics handoff should report disabled"
        current_url = page.url
        page.locator("#analytics-risk-lab-handoff").click(force=True)
        assert page.url == current_url, f"{label}: clicking disabled analytics handoff navigated"
    else:
        assert page.locator("#analytics-risk-lab-handoff").is_enabled() is True, f"{label}: analytics handoff should report enabled"
        page.locator("#analytics-risk-lab-handoff").focus()
        focused_id = page.evaluate("() => document.activeElement?.id")
        assert focused_id == "analytics-risk-lab-handoff", f"{label}: analytics handoff focusable"

    if screenshot_dir and scenario.get("shot"):
        page.locator("#analytics-risk-lab-handoff").evaluate("el => el.closest('section')?.scrollIntoView({block: 'start'})")
        page.screenshot(path=str(screenshot_dir / f"{viewport['name']}_{scenario['id']}_analytics.png"))

    # Verify keyboard focus on first holding row preserves original input order
    if expect_core_rendered and expected_order:
        first_holding = page.locator('#holdings-table a[title^="Analyse "]').first
        first_holding.focus()
        expected_first_title = f"Analyse {expected_order[0]} in SethiStock"
        assert page.evaluate("() => document.activeElement?.getAttribute('title')") == expected_first_title, (
            f"{label}: first focusable holding order mismatch"
        )

    assert not unexpected_requests, f"{label}: unexpected external requests: {unexpected_requests}"
    assert not mutations, f"{label}: unexpected write requests: {mutations}"
    assert not page_errors, f"{label}: page errors: {page_errors}"
    assert not console_errors, f"{label}: console errors: {console_errors}"
    context.close()
    print(f"PASS {label}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    args = parser.parse_args()

    fixtures = load_fixtures()
    cases_by_id = {c["id"]: c for c in fixtures["cases"]}
    server, base_url = start_local_server()
    executable = resolve_chrome_executable()
    passed = 0

    try:
        with sync_playwright() as p:
            launch_kwargs: dict[str, Any] = {"headless": True}
            if executable:
                launch_kwargs["executable_path"] = executable
            browser = p.chromium.launch(**launch_kwargs)
            try:
                for vp in VIEWPORTS:
                    for sc in SCENARIOS:
                        verify_scenario(browser, base_url, fixtures, cases_by_id, vp, sc, args.screenshot_dir)
                        passed += 1
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()

    print(f"\nSW-28 Playwright suite: {passed} / {passed} PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
