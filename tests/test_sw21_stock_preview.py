#!/usr/bin/env python3
"""SW-21 combined offline development-preview verification for SethiStock.

Combines checks for:
- main (SW-09) homepage CTA labels + SW-01B Price Chart link & command palette
- SW-01B autocomplete suggestion selection & #price-chart deep-link focus
- SW-02 cached snapshot -> Retry recovery + stale ticker-switch race guard
- Shared tool navigation and stable, fully populated overview tabs
- SW-13 Cash Translation matched dates, mismatched dates, and negative FCF
- SW-02 + SW-13 reconciliation: missing-Plotly fallback on Cash Translation charts

External traffic is intercepted. Use --plotly-js and --tailwind-js to supply
trusted local browser bundles for visual checks, otherwise these are stubbed.
The hub uses its own CSS. Stock data is always synthetic.
"""

from __future__ import annotations

import argparse
import copy
import functools
import http.server
import json
import pathlib
import socketserver
import threading
import urllib.parse
from typing import Any

from playwright.sync_api import sync_playwright

import test_sw13_trends as sw13_helpers

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SW01_FIXTURES = REPO_ROOT / "tests" / "fixtures" / "sw01-msft-fixtures.json"
SW02_FIXTURES = REPO_ROOT / "tests" / "fixtures" / "sw02-recovery-fixtures.json"
SW13_FIXTURES = REPO_ROOT / "tests" / "fixtures" / "sw13-trends-fixtures.json"

TEST_TAILWIND_JS = sw13_helpers.TEST_TAILWIND_JS
TEST_PLOTLY_JS = sw13_helpers.TEST_PLOTLY_JS

# Extra minimal utilities used by index.html and sethistock.html header/cards
EXTRA_STUB_CSS = """
.hidden { display: none; }
.inline-flex { display: inline-flex; }
.flex { display: flex; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.items-center { align-items: center; }
.justify-center { justify-content: center; }
.justify-between { justify-content: space-between; }
.gap-2 { gap: 0.5rem; }
.gap-3 { gap: 0.75rem; }
.space-y-2 > :not(:first-child) { margin-top: 0.5rem; }
.w-full { width: 100%; }
.min-h-11 { min-height: 2.75rem; }
.text-sm { font-size: 0.875rem; line-height: 1.25rem; }
.text-xs { font-size: 0.75rem; line-height: 1rem; }
.font-bold { font-weight: 700; }
.font-black { font-weight: 900; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-full { border-radius: 9999px; }
.bg-blue-600 { background-color: #2563eb; }
.text-white { color: #ffffff; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
"""

COMBINED_TAILWIND_JS = TEST_TAILWIND_JS + f"""
(() => {{
  if (document.getElementById('sw21-extra-tailwind')) return;
  const st = document.createElement('style');
  st.id = 'sw21-extra-tailwind';
  st.textContent = {json.dumps(EXTRA_STUB_CSS)};
  (document.head || document.documentElement).appendChild(st);
}})();
"""

EXPECTED_HOME_LABELS = [
    "Explore the economy →",
    "Research a company →",
    "Track a portfolio →",
    "Test portfolio risk →",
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


def load_json(path: pathlib.Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def cors_headers() -> dict[str, str]:
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
        "Content-Type": "application/json",
    }


def json_response(route, body: Any, status: int = 200) -> None:
    route.fulfill(status=status, headers=cors_headers(), body=json.dumps(body))


def make_mismatched_negf_sec(sw13: dict[str, Any]) -> dict[str, Any]:
    sec = copy.deepcopy(sw13["tickers"]["NEGF"]["sec"])
    for pt in sec["annual"]["metrics"]["free_cash_flow"]["series"]:
        if pt["label"] == "FY2025":
            pt["end"] = "2025-06-30"
    return sec


def run_viewport_suite(
    playwright,
    base_url: str,
    sw01: dict[str, Any],
    sw02: dict[str, Any],
    sw13: dict[str, Any],
    name: str,
    width: int,
    height: int,
    screenshot_dir: pathlib.Path | None,
    executable: str | None = None,
    plotly: str = TEST_PLOTLY_JS,
    tailwind: str = COMBINED_TAILWIND_JS,
) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    browser = playwright.chromium.launch(headless=True, executable_path=executable)
    try:
        context = browser.new_context(viewport={"width": width, "height": height})
        page = context.new_page()

        state: dict[str, Any] = {
            "stock_mode": "normal",
            "msft_live_attempts": 0,
            "negf_sec_mode": "matched",
            "plotly_enabled": True,
            "delay_msft_once": False,
            "delayed_msft_route": None,
            "unexpected_external": [],
        }
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        mismatched_sec = make_mismatched_negf_sec(sw13)

        def handle_route(route) -> None:
            req = route.request
            parsed = urllib.parse.urlparse(req.url)
            host = parsed.netloc
            path = parsed.path

            if host.startswith("127.0.0.1") or host.startswith("localhost"):
                route.continue_()
                return

            if req.method == "OPTIONS":
                route.fulfill(status=204, headers=cors_headers(), body="")
                return

            if host == "cdn.tailwindcss.com":
                route.fulfill(
                    status=200,
                    headers={"Content-Type": "application/javascript"},
                    body=tailwind,
                )
                return

            if host == "cdn.plot.ly":
                if state["plotly_enabled"]:
                    route.fulfill(
                        status=200,
                        headers={"Content-Type": "application/javascript"},
                        body=plotly,
                    )
                else:
                    route.abort("failed")
                return

            if host == "cdn.jsdelivr.net":
                route.fulfill(
                    status=200,
                    headers={"Content-Type": "application/javascript"},
                    body="window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: null } }), onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }) } }) };",
                )
                return

            if host == "sethistock-api.onrender.com":
                if path in {"/api/runtime/status", "/api/runtime-status"}:
                    json_response(route, sw02["runtime_status"])
                    return
                if path.startswith("/api/telemetry"):
                    json_response(route, {"ok": True})
                    return
                if path in {"/autocomplete", "/api/search"}:
                    q = (urllib.parse.parse_qs(parsed.query).get("q") or [""])[0].upper()
                    if "AAPL" in q:
                        json_response(route, sw02["autocomplete"]["AAPL"])
                    else:
                        json_response(route, sw02["autocomplete"]["MSFT"])
                    return
                if path == "/api/pillar-rates":
                    json_response(route, sw02["pillar_rates"])
                    return
                if path == "/api/peers":
                    json_response(route, sw02["peers"])
                    return
                if path.startswith("/api/research/"):
                    json_response(route, sw13["research"])
                    return
                if path.startswith("/api/quote/"):
                    symbol = path.split("/api/quote/", 1)[1].split("/", 1)[0].upper()
                    if symbol == "MSFT" and state["stock_mode"] == "cached_then_retry" and state["msft_live_attempts"] == 0:
                        json_response(route, sw02["quotes"]["MSFT_CACHED"])
                    elif symbol == "NEGF":
                        json_response(route, sw13["tickers"]["NEGF"]["quote"])
                    elif symbol in sw02["quotes"]:
                        json_response(route, sw02["quotes"][symbol])
                    else:
                        json_response(route, {"error": "unknown"}, status=404)
                    return
                if path.startswith("/api/chart/"):
                    symbol = path.split("/api/chart/", 1)[1].split("/", 1)[0].upper()
                    key = f"{symbol}|1y|1d"
                    chart = sw02["charts"].get(key) or sw02["charts"].get("MSFT|1y|1d") or sw01["charts"]["1y_1d"]
                    json_response(route, chart)
                    return
                if path.startswith("/api/sec/"):
                    symbol = path.split("/api/sec/", 1)[1].split("/", 1)[0].upper()
                    if symbol == "NEGF":
                        sec = mismatched_sec if state["negf_sec_mode"] == "mismatched" else sw13["tickers"]["NEGF"]["sec"]
                        qs = urllib.parse.parse_qs(parsed.query)
                        period = (qs.get("period") or ["annual"])[0]
                        json_response(route, sec.get(period, sec["annual"]))
                    else:
                        json_response(route, sw13["tickers"]["MSFT"]["sec"]["annual"])
                    return
                if path.startswith("/api/stock/"):
                    symbol = path.split("/api/stock/", 1)[1].split("/", 1)[0].upper()
                    if symbol == "MSFT":
                        if state["stock_mode"] == "cached_then_retry":
                            state["msft_live_attempts"] += 1
                            if state["msft_live_attempts"] == 1:
                                json_response(route, {"error": "Synthetic outage"}, status=503)
                                return
                        if state["delay_msft_once"]:
                            state["delay_msft_once"] = False
                            state["delayed_msft_route"] = route
                            return
                        json_response(route, sw02["stocks"]["MSFT"])
                        return
                    if symbol == "AAPL":
                        json_response(route, sw02["stocks"]["AAPL"])
                        return
                    if symbol == "NEGF":
                        json_response(route, sw13["tickers"]["NEGF"]["stock"])
                        return
                    json_response(route, {"error": "unknown"}, status=404)
                    return

            if host == "gqqftksplktxfrilltsx.supabase.co" and "sethistock_public_snapshots" in path:
                if state["stock_mode"] == "cached_then_retry":
                    json_response(route, [sw02["snapshots"]["MSFT_QUOTE_1030_CHART_1600"]])
                else:
                    json_response(route, [])
                return

            if host in {"sethimacro.onrender.com", "gqqftksplktxfrilltsx.supabase.co", "api.web3forms.com"}:
                json_response(route, {})
                return

            state["unexpected_external"].append(req.url)
            route.abort("blockedbyclient")

        page.route("**/*", handle_route)

        # 1. Homepage preserves main SW-09 labels and exposes SW-01B Price Chart link/palette
        page.goto(f"{base_url}/index.html", wait_until="networkidle")
        # Exercise the real historical example without contacting any issuer.
        page.locator(".series-picker button").last.click()
        page.locator(".columns button").last.press("Home")
        first = page.locator(".reading").inner_text()
        page.locator(".columns button").first.press("ArrowRight")
        growth = page.locator(".reading").inner_text()
        page.locator(".columns button").nth(1).press("End")
        page.locator(".series-picker button").first.click()
        final = page.locator(".reading").inner_text()
        checks.append({
            "check": f"{name}:historical_chart_and_keyboard",
            "passed": ("$20.54B" in first and "YoY" not in first and "$25.49B" in growth
                and "FY2025" in final and "$281.72B" in final and "+14.9%" in final
                and page.evaluate("document.documentElement.scrollWidth <= innerWidth")),
            "detail": [first, growth, final],
        })
        home_text = page.locator("body").inner_text()
        missing_labels = [lbl for lbl in EXPECTED_HOME_LABELS if lbl not in home_text]
        has_price_chart_link = page.locator('a[href="sethistock.html#price-chart"]').count() > 0
        has_research_labs_link = page.locator('a[href="sethistock.html#research-labs"]').count() > 0
        page.keyboard.press("Control+k")
        palette_input = page.locator("#command-palette-input")
        if palette_input.count() > 0 and palette_input.is_visible():
            palette_input.fill("Price Chart")
            palette_ok = page.locator("#command-palette-results button", has_text="Price Chart").count() > 0
        else:
            page.locator('button[aria-label*="Search" i], button:has-text("Search")').first.click()
            palette_input.fill("Price Chart")
            palette_ok = page.locator("#command-palette-results button", has_text="Price Chart").count() > 0

        if screenshot_dir:
            page.keyboard.press("Escape")
            page.screenshot(path=str(screenshot_dir / f"sw21_{name}_home.png"), full_page=False)

        checks.append({
            "check": f"{name}:homepage_labels_and_price_chart_link",
            "passed": (not missing_labels) and has_price_chart_link and (not has_research_labs_link) and palette_ok,
            "detail": {
                "missing_labels": missing_labels,
                "has_price_chart_link": has_price_chart_link,
                "has_research_labs_link": has_research_labs_link,
                "palette_ok": palette_ok,
            },
        })

        # 2. Navigate via Price Chart pill & test autocomplete selection
        page.locator('a[href="sethistock.html#price-chart"]').first.click()
        page.wait_for_url("**/sethistock.html#price-chart")
        page.wait_for_load_state("networkidle")
        ticker_input = page.locator("#ticker-input")
        ticker_input.fill("MSF")
        suggestion = page.locator("#search-suggestions li", has_text="MSFT").first
        suggestion.wait_for(state="visible", timeout=5000)
        suggestion.click()
        page.wait_for_function("() => document.getElementById('display-ticker')?.textContent?.trim() === 'MSFT'")
        page.wait_for_function("() => document.querySelectorAll('#price-chart.js-plotly-plot svg').length > 0")
        if plotly != TEST_PLOTLY_JS:
            page.wait_for_function("""() => {
                const chart = document.querySelector('#price-chart');
                const canvas = chart.querySelector('.svg-container');
                return canvas && chart.clientWidth > 0 && Math.abs(chart.clientWidth - canvas.clientWidth) <= 1;
            }""")
        page.wait_for_timeout(150)
        ac_state = page.evaluate("""() => ({
            hash: window.location.hash,
            ticker: document.getElementById('display-ticker')?.textContent?.trim(),
            suggestionsHidden: document.getElementById('search-suggestions')?.classList.contains('hidden'),
            activeTf: document.activeElement?.textContent?.trim(),
        })""")
        if screenshot_dir:
            page.screenshot(path=str(screenshot_dir / f"sw21_{name}_msft_autocomplete.png"), full_page=False)
        checks.append({
            "check": f"{name}:autocomplete_and_price_chart_deep_link",
            "passed": (
                ac_state["hash"] == "#price-chart"
                and ac_state["ticker"] == "MSFT"
                and ac_state["suggestionsHidden"] is True
                and ac_state["activeTf"] == "1Y"
            ),
            "detail": ac_state,
        })

        # 3. Cached -> Retry recovery (SW-02)
        state["stock_mode"] = "cached_then_retry"
        state["msft_live_attempts"] = 0
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")
        page.locator("#ticker-input").fill("MSFT")
        page.locator("#search-btn").click()
        page.wait_for_function("() => (document.getElementById('market-data-status')?.textContent || '').toUpperCase().includes('CACHED')")
        page.wait_for_function("() => !document.getElementById('error-banner')?.classList.contains('hidden')")
        cached_state = page.evaluate("""() => ({
            ticker: document.getElementById('display-ticker')?.textContent?.trim(),
            price: document.getElementById('display-price')?.textContent?.trim(),
            status: document.getElementById('market-data-status')?.textContent?.trim(),
            statusMode: document.getElementById('market-data-status')?.getAttribute('data-status-mode'),
            statusTs: document.getElementById('market-data-status')?.getAttribute('data-timestamp'),
            banner: document.getElementById('error-banner')?.textContent?.trim(),
        })""")
        if screenshot_dir:
            page.screenshot(path=str(screenshot_dir / f"sw21_{name}_msft_cached.png"), full_page=False)

        page.locator("#error-banner button", has_text="Retry").click()
        page.wait_for_function("() => document.getElementById('error-banner')?.classList.contains('hidden')")
        page.wait_for_function("() => !(document.getElementById('market-data-status')?.textContent || '').toUpperCase().includes('CACHED')")
        # Both the banner and the previous timestamp clear before the new response.
        # Wait for a completed quote rather than reading the temporary "--" price.
        page.wait_for_function("""() => document.querySelector('#market-data-status')?.dataset.statusMode === 'live'
            && !document.querySelector('#search-btn')?.hasAttribute('aria-busy')""")
        retry_state = page.evaluate("""() => ({
            price: document.getElementById('display-price')?.textContent?.trim(),
            status: document.getElementById('market-data-status')?.textContent?.trim(),
            bannerHidden: document.getElementById('error-banner')?.classList.contains('hidden'),
            attempts: null,
        })""")
        retry_state["attempts"] = state["msft_live_attempts"]
        expected_cached_price = f"${float(sw02['snapshots']['MSFT_QUOTE_1030_CHART_1600']['quote_payload']['current_price']):.2f}"
        expected_live_price = f"${float(sw02['stocks']['MSFT']['current_price']):.2f}"
        cached_upper = (cached_state["status"] or "").upper()
        checks.append({
            "check": f"{name}:cached_then_retry_recovery",
            "passed": (
                cached_state["statusMode"] == "cached-fallback"
                and cached_state["statusTs"] == "2026-12-15T10:30:00Z"
                and "CACHED" in cached_upper
                and ("15 DEC" in cached_upper or "DEC 15" in cached_upper)
                and "10:30" in cached_upper
                and cached_state["price"] == expected_cached_price
                and retry_state["price"] == expected_live_price
                and retry_state["bannerHidden"] is True
                and retry_state["attempts"] == 2
            ),
            "detail": {"cached": cached_state, "retry": retry_state},
        })

        # Verify geometry, focus and visible values through a real state change.
        actions = page.locator(".quote-actions button")
        def geometry():
            return [x.evaluate("""el => {
                const rect = el.getBoundingClientRect();
                return [rect.left + scrollX, rect.top + scrollY, rect.width, rect.height];
            }""") for x in actions.all()]

        before = geometry()
        save = page.locator("#watchlist-btn")
        save.click()
        page.locator('#watchlist-btn[aria-pressed="true"]').wait_for()
        after = geometry()
        save.click()
        page.locator('#watchlist-btn[aria-pressed="false"]').wait_for()
        restored = geometry()
        checks.append({
            "check": f"{name}:watchlist_actions_stay_in_place",
            "passed": (len(before) == 2 and before == after == restored),
            "detail": {"before": before, "after": after, "restored": restored},
        })

        # Each page gets five equal rows beneath the same three valuation figures.
        # Check the actual card and catalyst geometry, independent of browser scroll.
        def stats_state():
            return page.evaluate("""() => {
                const card = document.querySelector('.stock-insights');
                const top = card.getBoundingClientRect().top;
                const offset = sel => card.querySelector(sel).getBoundingClientRect().top - top;
                const visible = el => el && getComputedStyle(el).visibility === 'visible' &&
                    el.getBoundingClientRect().height > 0;
                const panels = Array.from(card.querySelectorAll('[role=tabpanel]')).filter(visible);
                const active = card.querySelector('[aria-selected=true]');
                const rows = Array.from(card.querySelectorAll('.stat-rows>div')).filter(visible);
                return {
                    height: card.getBoundingClientRect().height,
                    tabs: offset('.stats-tabs'), events: offset('.stats-events'),
                    rows: rows.length,
                    pinned: ['stat-mkt','stat-pe-pair','stat-eps-pair'].every(
                        id => visible(document.getElementById(id))),
                    content: rows.every(row => row.lastElementChild.textContent.trim().length > 0),
                    unclipped: rows.every(row => row.scrollWidth <= row.clientWidth + 1) &&
                        card.getBoundingClientRect().right <= innerWidth && card.scrollHeight <= card.clientHeight + 1,
                    page: panels.length === 1 && panels[0].id === active.getAttribute('aria-controls') &&
                        !panels[0].inert ? panels[0].id : null
                };
            }""")

        states = [stats_state()]
        for tab, key in [(0, 'ArrowRight'), (1, 'End'), (2, 'Home')]:
            page.locator(f"#metrics-tab-{tab}").press(key)
            states.append(stats_state())
        checks.append({
            "check": f"{name}:stable_full_stats_tabs",
            "passed": (
                [x["page"] for x in states] == ["metrics-0", "metrics-1", "metrics-2", "metrics-0"]
                and all(x["rows"] == 8 and x["pinned"] and x["content"] and x["unclipped"] for x in states)
                and all(max(x[k] for x in states) - min(x[k] for x in states) <= 0.1
                        for k in ("height", "tabs", "events"))
                and page.locator("#stat-ev").is_visible()
                and not page.locator("#stat-beta").is_visible()
            ),
            "detail": states,
        })

        menu = page.locator(".site-header__menu")
        menu.click()
        tools = page.locator("#site-header-menu .site-header__tool-link")
        nav = tools.evaluate_all("els => els.map(a => a.getAttribute('href'))")
        visible = all(link.is_visible() for link in tools.all())
        page.keyboard.press("Escape")
        checks.append({
            "check": f"{name}:other_tools_available",
            "passed": (sorted(nav) == ['sethimacro.html', 'sethiportfolio.html', 'sethiquant.html']
                       and visible and not page.locator("#site-header-menu").is_visible()),
            "detail": nav,
        })

        # 4. Ticker switching race: delayed MSFT must never overwrite AAPL
        state["stock_mode"] = "normal"
        state["delay_msft_once"] = True
        state["delayed_msft_route"] = None
        page.evaluate("() => window.SethiStockClearResponseCache?.('')")
        page.locator("#ticker-input").fill("MSFT")
        page.locator("#search-btn").click()
        page.wait_for_timeout(120)
        page.locator("#ticker-input").fill("AAPL")
        page.locator("#search-btn").click()
        page.wait_for_function("() => document.getElementById('display-ticker')?.textContent?.trim() === 'AAPL'")
        if state["delayed_msft_route"] is not None:
            try:
                json_response(state["delayed_msft_route"], sw02["stocks"]["MSFT"])
            except Exception:
                pass
            state["delayed_msft_route"] = None
        page.wait_for_timeout(200)
        switch_state = page.evaluate("""() => ({
            ticker: document.getElementById('display-ticker')?.textContent?.trim(),
            price: document.getElementById('display-price')?.textContent?.trim(),
        })""")
        expected_aapl_price = f"${float(sw02['stocks']['AAPL']['current_price']):.2f}"
        checks.append({
            "check": f"{name}:ticker_switch_blocks_stale_response",
            "passed": switch_state["ticker"] == "AAPL" and switch_state["price"] == expected_aapl_price,
            "detail": switch_state,
        })

        # 5. Matched reporting dates + Negative FCF (NEGF)
        state["negf_sec_mode"] = "matched"
        state["plotly_enabled"] = True
        page.locator("#ticker-input").fill("NEGF")
        page.locator("#search-btn").click()
        page.wait_for_function("() => document.getElementById('display-ticker')?.textContent?.trim() === 'NEGF'")
        page.wait_for_function("() => /[-−]5(\\.0)?%/.test((document.getElementById('fcf-trans-stat-margin')?.textContent || '').trim())")
        page.wait_for_function("() => ['#fcf-trans-rev-fcf', '#fcf-trans-margin'].every(el => document.querySelector(el + ' svg'))")
        matched_state = page.evaluate("""() => {
            const rows = Array.from(document.querySelectorAll('#fcf-translation-table-body tr')).map(tr => tr.innerText.replace(/\\s+/g, ' ').trim());
            const marginChart = document.getElementById('fcf-trans-margin');
            return {
                latestFcf: document.getElementById('fcf-trans-stat-fcf')?.textContent?.trim(),
                latestMargin: document.getElementById('fcf-trans-stat-margin')?.textContent?.trim(),
                verdict: document.getElementById('fcf-translation-verdict')?.textContent?.trim(),
                rows,
                chartHasNegativeBar: Boolean(marginChart?.data?.[0]?.y?.some(v => typeof v === 'number' && v < 0)),
            };
        }""")
        if screenshot_dir:
            page.locator("#financial-fcf-translation").scroll_into_view_if_needed()
            page.wait_for_timeout(120)
            page.screenshot(path=str(screenshot_dir / f"sw21_{name}_negf_matched.png"), full_page=False)
        def has_neg5(text: str) -> bool:
            return any(tok in text for tok in ("-5%", "−5%", "-5.0%", "−5.0%"))

        checks.append({
            "check": f"{name}:negf_matched_dates_and_negative_fcf",
            "passed": (
                has_neg5(matched_state["latestMargin"] or "")
                and matched_state["chartHasNegativeBar"] is True
                and any("2025-12-31" in r and has_neg5(r) for r in matched_state["rows"])
            ),
            "detail": matched_state,
        })

        # 6. Mismatched reporting dates (FY2025 FCF end shifted to 2025-06-30 in memory)
        state["negf_sec_mode"] = "mismatched"
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")
        page.locator("#ticker-input").fill("NEGF")
        page.locator("#search-btn").click()
        page.wait_for_function("() => document.getElementById('display-ticker')?.textContent?.trim() === 'NEGF'")
        page.wait_for_function("() => document.getElementById('fcf-translation-table-body')?.innerText?.includes('2025-06-30')")
        mismatch_state = page.evaluate("""() => {
            const rows = Array.from(document.querySelectorAll('#fcf-translation-table-body tr')).map(tr => tr.innerText.replace(/\\s+/g, ' ').trim());
            const juneRow = rows.find(r => r.includes('2025-06-30')) || '';
            const decRow = rows.find(r => r.includes('2025-12-31')) || '';
            return {
                latestMargin: document.getElementById('fcf-trans-stat-margin')?.textContent?.trim(),
                juneRow,
                decRow,
                rowCount: rows.length,
            };
        }""")
        if screenshot_dir:
            page.locator("#financial-fcf-translation").scroll_into_view_if_needed()
            page.wait_for_timeout(120)
            page.screenshot(path=str(screenshot_dir / f"sw21_{name}_negf_mismatched.png"), full_page=False)
        checks.append({
            "check": f"{name}:negf_mismatched_dates_separated_no_false_margin",
            "passed": (
                "2025-06-30" in mismatch_state["juneRow"]
                and "2025-12-31" in mismatch_state["decRow"]
                and not has_neg5(mismatch_state["juneRow"])
                and not has_neg5(mismatch_state["decRow"])
                and "Unavailable" in mismatch_state["juneRow"]
                and "Unavailable" in mismatch_state["decRow"]
                and (mismatch_state["latestMargin"] or "") == "Unavailable"
            ),
            "detail": mismatch_state,
        })

        # 7. Reconciliation check: missing Plotly renders "Chart unavailable" in SW-13 charts
        state["negf_sec_mode"] = "matched"
        state["plotly_enabled"] = False
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")
        page.locator("#ticker-input").fill("NEGF")
        page.locator("#search-btn").click()
        page.wait_for_function("() => document.getElementById('fcf-trans-rev-fcf')?.innerText?.includes('Chart unavailable')")
        page.wait_for_function("() => document.getElementById('fcf-trans-margin')?.innerText?.includes('Chart unavailable')")
        no_plotly_state = page.evaluate("""() => ({
            revFcf: document.getElementById('fcf-trans-rev-fcf')?.innerText?.trim(),
            margin: document.getElementById('fcf-trans-margin')?.innerText?.trim(),
            tableHas2025: document.getElementById('fcf-translation-table-body')?.innerText?.includes('2025-12-31'),
            latestMargin: document.getElementById('fcf-trans-stat-margin')?.textContent?.trim(),
        })""")
        checks.append({
            "check": f"{name}:missing_plotly_fallback_on_fcf_translation",
            "passed": (
                "Chart unavailable" in (no_plotly_state["revFcf"] or "")
                and "Chart unavailable" in (no_plotly_state["margin"] or "")
                and no_plotly_state["tableHas2025"] is True
                and has_neg5(no_plotly_state["latestMargin"] or "")
            ),
            "detail": no_plotly_state,
        })

        # 8. Error and network hygiene
        checks.append({
            "check": f"{name}:zero_pageerrors_and_zero_external_leaks",
            "passed": len(page_errors) == 0 and len(state["unexpected_external"]) == 0,
            "detail": {"page_errors": page_errors, "unexpected_external": state["unexpected_external"]},
        })

        context.close()
    finally:
        browser.close()
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SW-21 combined offline preview checks.")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    parser.add_argument("--chromium", help="Path to local Chromium")
    parser.add_argument("--plotly-js", type=pathlib.Path)
    parser.add_argument("--tailwind-js", type=pathlib.Path)
    args = parser.parse_args()
    plotly = args.plotly_js.read_text() if args.plotly_js else TEST_PLOTLY_JS
    tailwind = args.tailwind_js.read_text() if args.tailwind_js else COMBINED_TAILWIND_JS
    print("Plotly:", args.plotly_js or "stub", "Tailwind:", args.tailwind_js or "stub")

    if args.screenshot_dir:
        args.screenshot_dir.mkdir(parents=True, exist_ok=True)

    sw01 = load_json(SW01_FIXTURES)
    sw02 = load_json(SW02_FIXTURES)
    sw13 = load_json(SW13_FIXTURES)

    server, base_url = start_local_server()
    results: list[dict[str, Any]] = []
    try:
        with sync_playwright() as playwright:
            for name, width, height in [("desktop_1440", 1440, 900), ("mobile_390", 390, 844),
                                        ("compact_320", 320, 740), ("tablet_768", 768, 1024)]:
                results.extend(
                    run_viewport_suite(
                        playwright, base_url, sw01, sw02, sw13, name, width, height, args.screenshot_dir, args.chromium, plotly, tailwind
                    )
                )
    finally:
        server.shutdown()

    passed = sum(1 for r in results if r["passed"])
    total = len(results)
    payload = {
        "assets": {"plotly": args.plotly_js.name if args.plotly_js else "stub",
                   "tailwind": args.tailwind_js.name if args.tailwind_js else "stub"},
        "passed": passed,
        "total": total,
        "checks": results,
    }
    if args.json_out:
        args.json_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"[{status}] {r['check']}")
        if not r["passed"]:
            print(f"       detail={json.dumps(r['detail'])}")
    print(f"SW-21 combined offline preview checks: {passed} / {total} PASS")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
