#!/usr/bin/env python3
"""Reproducible SW-01 browser verification for SethiWay Price Chart journeys.

Tests both homepage entry points (Stock card link and Command Palette search)
at mobile (390x844) and desktop (1440x900) viewports using local synthetic
fixtures only (zero production data requests).
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
import time
import urllib.parse
from typing import Any

from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw01-msft-fixtures.json"

ALLOWED_UI_CDN_HOSTS = {
    "cdn.tailwindcss.com",
    "cdn.plot.ly",
}

MOCKED_BACKEND_HOSTS = {
    "sethistock-api.onrender.com",
    "sethimacro.onrender.com",
    "gqqftksplktxfrilltsx.supabase.co",
    "api.web3forms.com",
}

SCENARIOS = [
    {"name": "desktop_1440_card", "width": 1440, "height": 900, "entry": "card", "strict_page_overflow": True},
    {"name": "desktop_1440_search", "width": 1440, "height": 900, "entry": "search", "strict_page_overflow": True},
    {"name": "mobile_390_card", "width": 390, "height": 844, "entry": "card", "strict_page_overflow": True},
    {"name": "mobile_390_search", "width": 390, "height": 844, "entry": "search", "strict_page_overflow": True},
    {"name": "mobile_320_card", "width": 320, "height": 844, "entry": "card", "strict_page_overflow": False},
    {"name": "mobile_320_search", "width": 320, "height": 844, "entry": "search", "strict_page_overflow": False},
]


class QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Serve local repository files quietly without spamming stderr."""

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


def make_route_handler(
    fixtures: dict[str, Any],
    network_log: dict[str, list[str]],
    chart_delay_ms: int = 120,
):
    """Intercept all non-local requests so zero production data requests occur."""

    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }

    def fulfill_json(route: Route, body: str, status: int = 200) -> None:
        route.fulfill(
            status=status,
            content_type="application/json",
            headers=cors_headers,
            body=body,
        )

    def handle_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""

        if host in {"127.0.0.1", "localhost"}:
            route.continue_()
            return

        if host in ALLOWED_UI_CDN_HOSTS:
            network_log["cdn_requests"].append(url)
            route.continue_()
            return

        if host in MOCKED_BACKEND_HOSTS and route.request.method == "OPTIONS":
            network_log["mocked_requests"].append(url)
            route.fulfill(status=204, headers=cors_headers, body="")
            return

        if host == "gqqftksplktxfrilltsx.supabase.co":
            network_log["mocked_requests"].append(url)
            fulfill_json(route, "[]")
            return

        if host == "sethimacro.onrender.com":
            network_log["mocked_requests"].append(url)
            fulfill_json(route, json.dumps(fixtures["pillar_rates"]))
            return

        if host == "sethistock-api.onrender.com":
            network_log["mocked_requests"].append(url)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path == "/api/runtime/status":
                payload = fixtures["runtime_status"]
            elif path == "/autocomplete":
                payload = fixtures["autocomplete"]
            elif path.startswith("/api/quote/"):
                payload = fixtures["quote"]
            elif path.startswith("/api/stock/"):
                payload = fixtures["stock"]
            elif path.startswith("/api/chart/"):
                if chart_delay_ms > 0:
                    time.sleep(chart_delay_ms / 1000.0)
                period = (qs.get("period") or ["1y"])[0]
                interval = (qs.get("interval") or ["1d"])[0]
                key = f"{period}|{interval}"
                payload = fixtures["charts"].get(key) or fixtures["charts"]["1y|1d"]
            elif path == "/api/peers":
                payload = fixtures["peers"]
            elif path.startswith("/api/research/"):
                payload = fixtures["research"]
            elif path.startswith("/api/sec/"):
                payload = fixtures["sec_fundamentals"]
            elif path.startswith("/api/telemetry/"):
                payload = {"ok": True}
            else:
                payload = {"ok": True, "mocked_path": path}

            fulfill_json(route, json.dumps(payload))
            return

        if host == "api.web3forms.com":
            network_log["mocked_requests"].append(url)
            fulfill_json(route, '{"success":true}')
            return

        network_log["blocked_external_requests"].append(url)
        route.abort()

    return handle_route


def wait_for_scroll_settle(page: Page, quiet_ms: int = 350, timeout_ms: int = 4000) -> float:
    """Wait until window.scrollY stops moving (accounts for smooth scrolling)."""
    deadline = time.monotonic() + (timeout_ms / 1000.0)
    last_y = float(page.evaluate("() => window.scrollY"))
    stable_since = time.monotonic()
    while time.monotonic() < deadline:
        time.sleep(0.05)
        current_y = float(page.evaluate("() => window.scrollY"))
        if abs(current_y - last_y) > 0.5:
            last_y = current_y
            stable_since = time.monotonic()
        elif (time.monotonic() - stable_since) * 1000.0 >= quiet_ms:
            return current_y
    return last_y


def inspect_layout_and_focus(page: Page) -> dict[str, Any]:
    """Read bounding rects, sticky header clearance, overflow, and activeElement."""
    return page.evaluate(
        """() => {
            const header = document.querySelector('.site-header');
            const controls = document.getElementById('timeframe-controls');
            const activeBtn = controls ? controls.querySelector('.tf-btn.active') : null;
            const periodPill = document.getElementById('period-pct-pill');
            const typeControls = document.getElementById('type-controls');
            const chart = document.getElementById('price-chart');
            const activeEl = document.activeElement;

            const rectObj = (el) => {
                if (!el) return null;
                const r = el.getBoundingClientRect();
                return {
                    top: Number(r.top.toFixed(2)),
                    bottom: Number(r.bottom.toFixed(2)),
                    left: Number(r.left.toFixed(2)),
                    right: Number(r.right.toFixed(2)),
                    width: Number(r.width.toFixed(2)),
                    height: Number(r.height.toFixed(2))
                };
            };

            const hRect = rectObj(header);
            const cRect = rectObj(controls);
            const aRect = rectObj(activeBtn);
            const pillRect = rectObj(periodPill);
            const typeRect = rectObj(typeControls);
            const chRect = rectObj(chart);

            const periodButtons = controls
                ? [...controls.querySelectorAll('.tf-btn')].map((btn) => {
                    const r = rectObj(btn);
                    return {
                        text: (btn.textContent || '').trim(),
                        period: btn.dataset.period || null,
                        active: btn.classList.contains('active'),
                        rect: r,
                        withinViewportWidth: Boolean(r && r.width > 0 && r.height > 0 && r.left >= 0 && r.right <= window.innerWidth),
                        belowHeader: Boolean(r && hRect && r.top >= hRect.bottom)
                    };
                })
                : [];

            const controlsOverflowMasking = (() => {
                let cur = controls;
                const masked = [];
                while (cur && cur !== document.documentElement) {
                    const ox = getComputedStyle(cur).overflowX;
                    if (['hidden', 'clip', 'scroll', 'auto'].includes(ox)) {
                        masked.push({ tag: cur.tagName, id: cur.id || null, overflowX: ox });
                    }
                    cur = cur.parentElement;
                }
                return masked;
            })();

            let hitAtActiveCenter = null;
            if (aRect) {
                const cx = Math.min(Math.max(aRect.left + aRect.width / 2, 1), window.innerWidth - 1);
                const cy = Math.min(Math.max(aRect.top + aRect.height / 2, 1), window.innerHeight - 1);
                const hit = document.elementFromPoint(cx, cy);
                if (hit) {
                    hitAtActiveCenter = {
                        tag: hit.tagName,
                        id: hit.id || null,
                        className: typeof hit.className === 'string' ? hit.className : '',
                        text: (hit.textContent || '').trim().slice(0, 40),
                        isInsideHeader: Boolean(hit.closest('.site-header')),
                        isActiveBtn: hit === activeBtn || Boolean(activeBtn && activeBtn.contains(hit))
                    };
                }
            }

            const plotlySvg = chart ? chart.querySelector('svg.main-svg') : null;
            const plotlyPaths = chart ? chart.querySelectorAll('.scatterlayer path.js-line').length : 0;

            return {
                url: window.location.href,
                hash: window.location.hash,
                scrollY: Number(window.scrollY.toFixed(2)),
                innerWidth: window.innerWidth,
                innerHeight: window.innerHeight,
                scrollWidth: document.documentElement.scrollWidth,
                horizontalOverflowPx: document.documentElement.scrollWidth - window.innerWidth,
                displayTicker: (document.getElementById('display-ticker')?.textContent || '').trim(),
                periodReturnPill: (periodPill?.textContent || '').trim(),
                periodReturnPillVisible: Boolean(
                    periodPill && !periodPill.classList.contains('hidden') &&
                    pillRect && pillRect.width > 0 && pillRect.height > 0 &&
                    pillRect.left >= 0 && pillRect.right <= window.innerWidth &&
                    hRect && pillRect.top >= hRect.bottom
                ),
                activeElement: activeEl ? {
                    tag: activeEl.tagName,
                    id: activeEl.id || null,
                    text: (activeEl.textContent || '').trim(),
                    period: activeEl.dataset ? (activeEl.dataset.period || null) : null,
                    classes: typeof activeEl.className === 'string' ? activeEl.className : ''
                } : null,
                headerRect: hRect,
                controlsRect: cRect,
                activeBtnRect: aRect,
                periodPillRect: pillRect,
                typeControlsRect: typeRect,
                priceChartRect: chRect,
                periodButtons,
                periodButtonOrder: periodButtons.map(b => b.text),
                allPeriodButtonsFit: periodButtons.length === 8 && periodButtons.every(b => b.withinViewportWidth && b.belowHeader),
                typeControlsFit: Boolean(typeRect && typeRect.width > 0 && typeRect.height > 0 && typeRect.left >= 0 && typeRect.right <= window.innerWidth),
                controlsOverflowMasking,
                headerClearancePx: (aRect && hRect) ? Number((aRect.top - hRect.bottom).toFixed(2)) : null,
                selectedPeriodBelowHeader: Boolean(aRect && hRect && aRect.top >= hRect.bottom),
                controlsClippedHorizontally: Boolean(cRect && (cRect.left < 0 || cRect.right > window.innerWidth)),
                activeBtnClippedHorizontally: Boolean(aRect && (aRect.left < 0 || aRect.right > window.innerWidth)),
                hitAtActiveCenter,
                plotlyRendered: Boolean(plotlySvg && plotlyPaths > 0),
                plotlyLinePathCount: plotlyPaths
            };
        }"""
    )


def run_scenario(
    playwright: Any,
    base_url: str,
    fixtures: dict[str, Any],
    scenario: dict[str, Any],
    screenshot_dir: pathlib.Path | None,
) -> dict[str, Any]:
    name = scenario["name"]
    width = scenario["width"]
    height = scenario["height"]
    entry = scenario["entry"]

    network_log: dict[str, list[str]] = {
        "cdn_requests": [],
        "mocked_requests": [],
        "blocked_external_requests": [],
        "leaked_production_requests": [],
    }
    console_errors: list[str] = []
    page_errors: list[str] = []

    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": width, "height": height})
    context.route("**/*", make_route_handler(fixtures, network_log))
    page = context.new_page()

    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    def on_request_finished(req: Any) -> None:
        host = urllib.parse.urlparse(req.url).hostname or ""
        if host in MOCKED_BACKEND_HOSTS and req.url not in network_log["mocked_requests"]:
            network_log["leaked_production_requests"].append(req.url)

    page.on("requestfinished", on_request_finished)

    try:
        page.goto(f"{base_url}/index.html", wait_until="networkidle")

        if entry == "card":
            price_chart_link = page.locator('a[href="sethistock.html#price-chart"]').first
            price_chart_link.scroll_into_view_if_needed()
            if screenshot_dir is not None:
                page.screenshot(path=str(screenshot_dir / f"{name}_01_home.png"))
            with page.expect_navigation(wait_until="domcontentloaded"):
                price_chart_link.click()
        elif entry == "search":
            page.locator("#command-palette-trigger").click()
            palette_input = page.locator("#command-palette-input")
            palette_input.wait_for(state="visible")
            palette_input.fill("Price Chart")
            result_btn = page.locator("#command-palette-results button", has_text="Price Chart").first
            result_btn.wait_for(state="visible")
            if screenshot_dir is not None:
                page.screenshot(path=str(screenshot_dir / f"{name}_01_search.png"))
            with page.expect_navigation(wait_until="domcontentloaded"):
                result_btn.click()
        else:
            raise ValueError(f"Unknown entry type: {entry}")

        page.wait_for_load_state("networkidle")

        initial_state = page.evaluate(
            """() => ({
                url: window.location.href,
                hash: window.location.hash,
                dashboardHidden: document.getElementById('dashboard')?.classList.contains('hidden') ?? null,
                horizontalOverflowPx: document.documentElement.scrollWidth - window.innerWidth
            })"""
        )

        # Select MSFT via the SethiStock search form.
        page.locator("#ticker-input").fill("MSFT")
        page.locator("#search-btn").click()

        # Wait for MSFT dashboard, Plotly line trace, and smooth scroll settlement.
        page.wait_for_function(
            """() => {
                const dash = document.getElementById('dashboard');
                const ticker = (document.getElementById('display-ticker')?.textContent || '').trim();
                const hasLine = document.querySelectorAll('#price-chart.js-plotly-plot .scatterlayer path.js-line').length > 0;
                return dash && !dash.classList.contains('hidden') && ticker === 'MSFT' && hasLine;
            }""",
            timeout=15000,
        )
        wait_for_scroll_settle(page)
        after_load = inspect_layout_and_focus(page)

        if screenshot_dir is not None:
            page.screenshot(path=str(screenshot_dir / f"{name}_02_msft_price_chart.png"))

        # Keyboard check: press Tab from the focused active period control.
        page.keyboard.press("Tab")
        time.sleep(0.1)
        after_tab = page.evaluate(
            """() => {
                const el = document.activeElement;
                return el ? {
                    tag: el.tagName,
                    id: el.id || null,
                    text: (el.textContent || '').trim(),
                    period: el.dataset ? (el.dataset.period || null) : null,
                    classes: typeof el.className === 'string' ? el.className : ''
                } : null;
            }"""
        )

        # Period-change scroll check:
        # Scroll away from the scrollIntoView target so any forced re-scroll is detectable.
        page.evaluate(
            """() => {
                const targetY = Math.max(0, window.scrollY - 140);
                window.scrollTo({ top: targetY, behavior: 'instant' });
            }"""
        )
        time.sleep(0.15)
        scroll_y_before_period = float(page.evaluate("() => window.scrollY"))

        # Activate the focused next period button (5Y) via Enter (real keyboard activation
        # without Playwright auto-scrolling, and works even if 5Y is horizontally clipped).
        period_before_change = page.evaluate(
            "() => document.querySelector('#timeframe-controls .tf-btn.active')?.dataset.period || null"
        )
        if after_tab and after_tab.get("period") == "5y":
            page.keyboard.press("Enter")
        else:
            page.locator('#timeframe-controls .tf-btn[data-period="5y"]').dispatch_event("click")

        page.wait_for_function(
            """() => {
                const active = document.querySelector('#timeframe-controls .tf-btn.active');
                return active && active.dataset.period === '5y';
            }""",
            timeout=10000,
        )
        # Allow the delayed 5y|1wk synthetic chart response + Plotly redraw + any scroll to finish.
        time.sleep(0.5)
        scroll_y_after_period = wait_for_scroll_settle(page, quiet_ms=350, timeout_ms=2500)
        after_period_change = inspect_layout_and_focus(page)

        if screenshot_dir is not None:
            page.screenshot(path=str(screenshot_dir / f"{name}_03_after_5y_change.png"))

        scroll_delta = round(scroll_y_after_period - scroll_y_before_period, 2)

        checks = {
            "fragment_preserved_on_entry": initial_state["hash"] == "#price-chart",
            "dashboard_hidden_initially": initial_state["dashboardHidden"] is True,
            "fragment_preserved_after_msft_load": after_load["hash"] == "#price-chart",
            "plotly_chart_rendered": after_load["plotlyRendered"] is True,
            "initial_focus_on_active_period_1y": (
                after_load["activeElement"] is not None
                and after_load["activeElement"]["period"] == "1y"
            ),
            "selected_period_below_header": after_load["selectedPeriodBelowHeader"] is True,
            "active_period_not_covered_by_header": (
                after_load["hitAtActiveCenter"] is not None
                and not after_load["hitAtActiveCenter"]["isInsideHeader"]
            ),
            "timeframe_controls_within_viewport_width": not after_load["controlsClippedHorizontally"],
            "all_period_buttons_visible_and_unclipped": after_load["allPeriodButtonsFit"] is True,
            "period_return_pill_visible_and_unclipped": after_load["periodReturnPillVisible"] is True,
            "type_controls_within_viewport_width": after_load["typeControlsFit"] is True,
            "no_overflow_masking_on_timeframe_controls": len(after_load["controlsOverflowMasking"]) == 0,
            "period_keyboard_order_preserved": after_load["periodButtonOrder"] == [
                "1D", "1W", "1M", "3M", "YTD", "1Y", "5Y", "MAX"
            ],
            "tab_moves_to_next_control_5y": (
                after_tab is not None and after_tab["period"] == "5y"
            ),
            "period_changed_to_5y": (
                period_before_change == "1y"
                and after_period_change["activeBtnRect"] is not None
                and after_period_change["plotlyRendered"] is True
                and after_period_change["periodReturnPill"] != after_load["periodReturnPill"]
            ),
            "period_change_does_not_force_scroll": abs(scroll_delta) <= 2.0,
            "zero_production_data_requests": len(network_log["leaked_production_requests"]) == 0,
        }
        if scenario.get("strict_page_overflow", True):
            checks["no_horizontal_overflow"] = after_load["horizontalOverflowPx"] <= 0

        return {
            "scenario": name,
            "viewport": {"width": width, "height": height},
            "entry": entry,
            "initial_state": initial_state,
            "after_load": after_load,
            "after_tab": after_tab,
            "period_change": {
                "from_period": period_before_change,
                "to_period": "5y",
                "scroll_y_before": round(scroll_y_before_period, 2),
                "scroll_y_after": round(scroll_y_after_period, 2),
                "scroll_delta_px": scroll_delta,
                "period_return_before": after_load["periodReturnPill"],
                "period_return_after": after_period_change["periodReturnPill"],
            },
            "checks": checks,
            "all_passed": all(checks.values()),
            "console_errors": console_errors,
            "page_errors": page_errors,
            "network_summary": {
                "mocked_count": len(network_log["mocked_requests"]),
                "cdn_count": len(network_log["cdn_requests"]),
                "blocked_external_count": len(network_log["blocked_external_requests"]),
                "leaked_production_count": len(network_log["leaked_production_requests"]),
            },
        }
    finally:
        context.close()
        browser.close()


def run_suggestion_selection_scenario(
    playwright: Any,
    base_url: str,
    fixtures: dict[str, Any],
    mode: str,
    screenshot_dir: pathlib.Path | None,
) -> dict[str, Any]:
    """Verify autocomplete dropdown click and manual form submission each trigger exactly one analysis."""
    network_log: dict[str, list[str]] = {
        "cdn_requests": [],
        "mocked_requests": [],
        "blocked_external_requests": [],
        "leaked_production_requests": [],
    }
    console_errors: list[str] = []
    page_errors: list[str] = []

    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 390, "height": 844})
    context.route("**/*", make_route_handler(fixtures, network_log))
    page = context.new_page()

    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    def on_request_finished(req: Any) -> None:
        host = urllib.parse.urlparse(req.url).hostname or ""
        if host in MOCKED_BACKEND_HOSTS and req.url not in network_log["mocked_requests"]:
            network_log["leaked_production_requests"].append(req.url)

    page.on("requestfinished", on_request_finished)

    try:
        page.goto(f"{base_url}/sethistock.html#price-chart", wait_until="networkidle")

        # Count form submit events on #search-form directly in the page.
        page.evaluate(
            """() => {
                window.__sw01bFormSubmitCount = 0;
                document.getElementById('search-form')?.addEventListener('submit', () => {
                    window.__sw01bFormSubmitCount += 1;
                });
            }"""
        )

        dropdown_visible_before_click = False
        if mode == "dropdown_click":
            ticker_input = page.locator("#ticker-input")
            ticker_input.click()
            ticker_input.type("MS", delay=30)
            suggestion_item = page.locator("#search-suggestions li", has_text="MSFT").first
            suggestion_item.wait_for(state="visible", timeout=5000)
            dropdown_visible_before_click = True
            if screenshot_dir is not None:
                page.screenshot(path=str(screenshot_dir / "suggestion_01_dropdown_open.png"))
            suggestion_item.click()
        elif mode == "manual_submit":
            page.locator("#ticker-input").fill("MSFT")
            page.locator("#search-btn").click()
        else:
            raise ValueError(f"Unknown suggestion test mode: {mode}")

        page.wait_for_function(
            """() => {
                const dash = document.getElementById('dashboard');
                const ticker = (document.getElementById('display-ticker')?.textContent || '').trim();
                const btn = document.getElementById('search-btn');
                const hasLine = document.querySelectorAll('#price-chart.js-plotly-plot .scatterlayer path.js-line').length > 0;
                return dash && !dash.classList.contains('hidden') && ticker === 'MSFT' && btn && !btn.disabled && hasLine;
            }""",
            timeout=15000,
        )
        wait_for_scroll_settle(page)
        # Wait past the 300ms autocomplete debounce to confirm the dropdown does not reopen
        # and no duplicate submission fires.
        time.sleep(0.45)

        if screenshot_dir is not None and mode == "dropdown_click":
            page.screenshot(path=str(screenshot_dir / "suggestion_02_after_click.png"))

        dom_state = page.evaluate(
            """() => ({
                tickerInputValue: (document.getElementById('ticker-input')?.value || '').trim(),
                displayTicker: (document.getElementById('display-ticker')?.textContent || '').trim(),
                dropdownHidden: document.getElementById('search-suggestions')?.classList.contains('hidden') ?? null,
                analysisSequence: Number(window.__sethiStockAnalysisSequence || 0),
                formSubmitCount: Number(window.__sw01bFormSubmitCount || 0),
                plotlyRendered: document.querySelectorAll('#price-chart.js-plotly-plot .scatterlayer path.js-line').length > 0
            })"""
        )

        stock_requests = [
            u for u in network_log["mocked_requests"]
            if urllib.parse.urlparse(u).path == "/api/stock/MSFT"
        ]
        quote_requests = [
            u for u in network_log["mocked_requests"]
            if urllib.parse.urlparse(u).path == "/api/quote/MSFT"
        ]
        chart_requests = [
            u for u in network_log["mocked_requests"]
            if urllib.parse.urlparse(u).path == "/api/chart/MSFT"
        ]

        checks = {
            "ticker_input_set_to_msft": dom_state["tickerInputValue"] == "MSFT",
            "display_ticker_is_msft": dom_state["displayTicker"] == "MSFT",
            "dropdown_hidden_after_submit": dom_state["dropdownHidden"] is True,
            "plotly_chart_rendered": dom_state["plotlyRendered"] is True,
            "exactly_one_form_submit": dom_state["formSubmitCount"] == 1,
            "exactly_one_analysis_sequence": dom_state["analysisSequence"] == 1,
            "exactly_one_stock_request": len(stock_requests) == 1,
            "exactly_one_quote_request": len(quote_requests) == 1,
            "exactly_one_chart_request": len(chart_requests) == 1,
            "zero_page_errors": len(page_errors) == 0,
            "zero_console_errors": len(console_errors) == 0,
            "zero_production_data_requests": len(network_log["leaked_production_requests"]) == 0,
        }
        if mode == "dropdown_click":
            checks["dropdown_visible_before_click"] = dropdown_visible_before_click is True

        return {
            "scenario": f"suggestion_{mode}",
            "viewport": {"width": 390, "height": 844},
            "entry": mode,
            "dom_state": dom_state,
            "request_counts": {
                "stock": len(stock_requests),
                "quote": len(quote_requests),
                "chart": len(chart_requests),
            },
            "checks": checks,
            "all_passed": all(checks.values()),
            "console_errors": console_errors,
            "page_errors": page_errors,
            "network_summary": {
                "mocked_count": len(network_log["mocked_requests"]),
                "cdn_count": len(network_log["cdn_requests"]),
                "blocked_external_count": len(network_log["blocked_external_requests"]),
                "leaked_production_count": len(network_log["leaked_production_requests"]),
            },
        }
    finally:
        context.close()
        browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SW-01/SW-01B Price Chart and suggestion browser verification.")
    parser.add_argument(
        "--screenshot-dir",
        type=pathlib.Path,
        default=None,
        help="Optional directory in which to save desktop and mobile screenshots.",
    )
    parser.add_argument(
        "--json-out",
        type=pathlib.Path,
        default=None,
        help="Optional path to write full JSON test results.",
    )
    args = parser.parse_args()

    if args.screenshot_dir is not None:
        args.screenshot_dir.mkdir(parents=True, exist_ok=True)

    fixtures = load_fixtures()
    server, base_url = start_local_server()
    results: list[dict[str, Any]] = []

    try:
        with sync_playwright() as playwright:
            for scenario in SCENARIOS:
                result = run_scenario(
                    playwright=playwright,
                    base_url=base_url,
                    fixtures=fixtures,
                    scenario=scenario,
                    screenshot_dir=args.screenshot_dir,
                )
                results.append(result)
            for mode in ("dropdown_click", "manual_submit"):
                result = run_suggestion_selection_scenario(
                    playwright=playwright,
                    base_url=base_url,
                    fixtures=fixtures,
                    mode=mode,
                    screenshot_dir=args.screenshot_dir,
                )
                results.append(result)
    finally:
        server.shutdown()
        server.server_close()

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Print concise human-readable summary.
    overall_ok = True
    for r in results:
        status = "PASS" if r["all_passed"] else "FAIL"
        print(f"\n[{status}] {r['scenario']} ({r['viewport']['width']}x{r['viewport']['height']}, entry={r['entry']})")
        if "after_load" in r:
            print(
                f"  scrollY={r['after_load']['scrollY']}px | "
                f"header.bottom={r['after_load']['headerRect']['bottom']}px | "
                f"1Y.top={r['after_load']['activeBtnRect']['top']}px | "
                f"clearance={r['after_load']['headerClearancePx']}px | "
                f"overflowX={r['after_load']['horizontalOverflowPx']}px"
            )
            print(
                f"  focusAfterLoad={r['after_load']['activeElement']['text']!r} | "
                f"focusAfterTab={r['after_tab']['text'] if r['after_tab'] else None!r} | "
                f"periodChangeScrollDelta={r['period_change']['scroll_delta_px']}px "
                f"(before={r['period_change']['scroll_y_before']}, after={r['period_change']['scroll_y_after']})"
            )
        elif "dom_state" in r:
            print(
                f"  ticker={r['dom_state']['displayTicker']!r} | "
                f"formSubmits={r['dom_state']['formSubmitCount']} | "
                f"analysisSeq={r['dom_state']['analysisSequence']} | "
                f"requests(stock/quote/chart)={r['request_counts']['stock']}/{r['request_counts']['quote']}/{r['request_counts']['chart']} | "
                f"dropdownHidden={r['dom_state']['dropdownHidden']}"
            )
        for check_name, passed in r["checks"].items():
            mark = "OK" if passed else "FAIL"
            if not passed:
                overall_ok = False
                print(f"    [{mark}] {check_name}")
        if r["console_errors"] or r["page_errors"]:
            print(f"  console_errors={len(r['console_errors'])}, page_errors={len(r['page_errors'])}")

    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
