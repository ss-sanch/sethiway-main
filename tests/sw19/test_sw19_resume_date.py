#!/usr/bin/env python3
"""Reproducible SW-19 returning-visitor audit for SethiWay Continue & quote times.

Uses synthetic fixtures derived from tests/fixtures/sw01-msft-fixtures.json with a
deterministic browser clock across mobile (390x844) and desktop (1440x900). All
external traffic (CDNs, Render APIs, Supabase REST snapshots, telemetry) is
intercepted locally so zero live network requests occur.

Does NOT modify any app code; records confirmed matches and mismatches between
ticker, URL fragment, displayed quote time, and saved visit date.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
import urllib.parse
from typing import Any

from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw01-msft-fixtures.json"
STORAGE_KEY = "sethiwayLastDestination"

T_QUOTE_OLD = "2026-12-10T18:00:00.000Z"
T_VISIT_DAY1 = "2026-12-15T18:00:00.000Z"
T_AAPL_READY = "2026-12-15T18:01:00.000Z"
T_ANALYSIS_NEW = "2026-12-19T18:00:00.000Z"
T_RETURN_DAY6 = "2026-12-20T18:00:00.000Z"

MOCKED_BACKEND_HOSTS = {
    "sethistock-api.onrender.com",
    "sethimacro.onrender.com",
    "gqqftksplktxfrilltsx.supabase.co",
    "api.web3forms.com",
}

CDN_STUB_HOSTS = {
    "cdn.tailwindcss.com",
    "cdn.plot.ly",
    "cdn.jsdelivr.net",
}

TEST_TAILWIND_JS = """
(() => {
  const style = document.createElement('style');
  style.textContent = `
    .hidden { display: none !important; }
    .flex { display: flex; }
    .inline-flex { display: inline-flex; }
    .opacity-0 { opacity: 0; }
    .opacity-50 { opacity: 0.5; }
    .opacity-100 { opacity: 1; }
  `;
  document.head.appendChild(style);
})();
"""

TEST_PLOTLY_JS = """
window.Plotly = {
  newPlot: () => Promise.resolve(),
  react: () => Promise.resolve(),
  purge: () => {},
  Plots: { resize: () => {} }
};
"""

VIEWPORTS = [
    {"name": "mobile_390", "width": 390, "height": 844},
    {"name": "desktop_1440", "width": 1440, "height": 900},
]


def iso_to_ms(iso_str: str) -> int:
    return int(dt.datetime.fromisoformat(iso_str.replace("Z", "+00:00")).timestamp() * 1000)


class QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class ReusableThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_server() -> tuple[ReusableThreadingHTTPServer, str]:
    handler = functools.partial(QuietHTTPRequestHandler, directory=str(REPO_ROOT))
    server = ReusableThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}"


def build_ticker_fixture(base: dict[str, Any], symbol: str, price: float, company_name: str) -> dict[str, Any]:
    data = copy.deepcopy(base)
    data["quote"]["ticker"] = symbol
    data["quote"]["current_price"] = price
    data["stock"]["ticker"] = symbol
    data["stock"]["current_price"] = price
    data["stock"]["summary"] = f"[Synthetic SW-19 Fixture] {company_name}. Mock data only."
    data["stock"]["peers"] = ["GOOGL", "AMZN"] if symbol == "AAPL" else ["AAPL", "GOOGL"]
    return data


class FixtureRouter:
    """Intercept all external requests including Supabase REST public snapshots."""

    def __init__(self, base_fixture: dict[str, Any]) -> None:
        self.base_fixture = base_fixture
        self.tickers = {
            "MSFT": build_ticker_fixture(base_fixture, "MSFT", 428.5, "Microsoft Corporation"),
            "AAPL": build_ticker_fixture(base_fixture, "AAPL", 231.4, "Apple Inc."),
            "GOOGL": build_ticker_fixture(base_fixture, "GOOGL", 192.2, "Alphabet Inc."),
        }
        self.snapshots: dict[str, dict[str, Any]] = {}
        self.fail_tickers: set[str] = set()
        self.hold_live_tickers: set[str] = set()
        self.held_routes: list[tuple[str, str, Route]] = []
        self.blocked_external: list[str] = []
        self.snapshot_requests: list[str] = []
        self.telemetry_requests: list[str] = []

    def _fulfil_json(self, route: Route, payload: Any, status: int = 200) -> None:
        route.fulfill(status=status, content_type="application/json", body=json.dumps(payload))

    def release_held(self, symbol: str, status: int = 200) -> None:
        remaining: list[tuple[str, str, Route]] = []
        for kind, sym, route in self.held_routes:
            if sym != symbol:
                remaining.append((kind, sym, route))
                continue
            try:
                if status >= 400:
                    self._fulfil_json(route, {"detail": f"Synthetic {kind} failure ({status})"}, status=status)
                else:
                    fixture = self.tickers[sym]
                    self._fulfil_json(route, fixture["quote"] if kind == "quote" else fixture["stock"])
            except Exception:
                pass
        self.held_routes = remaining

    def handle(self, route: Route) -> None:
        parsed = urllib.parse.urlparse(route.request.url)
        host = (parsed.hostname or "").lower()
        if host in {"127.0.0.1", "localhost"}:
            route.continue_()
            return

        if host in CDN_STUB_HOSTS:
            if "tailwind" in host:
                route.fulfill(status=200, content_type="application/javascript", body=TEST_TAILWIND_JS)
            elif "plot.ly" in host:
                route.fulfill(status=200, content_type="application/javascript", body=TEST_PLOTLY_JS)
            else:
                route.fulfill(status=200, content_type="application/javascript", body="")
            return

        if host not in MOCKED_BACKEND_HOSTS:
            self.blocked_external.append(route.request.url)
            route.abort()
            return

        path = parsed.path
        if "supabase.co" in host:
            if path == "/rest/v1/sethistock_public_snapshots":
                params = urllib.parse.parse_qs(parsed.query)
                ticker_param = params.get("ticker", [""])[0]
                symbol = ticker_param.removeprefix("eq.").upper()
                self.snapshot_requests.append(symbol)
                row = self.snapshots.get(symbol)
                self._fulfil_json(route, [row] if row else [])
                return
            self._fulfil_json(route, {})
            return

        if path == "/api/runtime/status":
            self._fulfil_json(route, self.base_fixture["runtime_status"])
            return

        if path.startswith("/api/telemetry/"):
            self.telemetry_requests.append(path)
            self._fulfil_json(route, {"ok": True})
            return

        if path.startswith("/api/quote/"):
            symbol = urllib.parse.unquote(path.rsplit("/", 1)[-1]).upper()
            if symbol in self.hold_live_tickers:
                self.held_routes.append(("quote", symbol, route))
                return
            if symbol in self.fail_tickers:
                self._fulfil_json(route, {"detail": "Synthetic quote failure"}, status=500)
                return
            fixture = self.tickers.get(symbol)
            self._fulfil_json(route, fixture["quote"] if fixture else {"detail": "Unknown ticker"}, status=200 if fixture else 404)
            return

        if path.startswith("/api/stock/"):
            symbol = urllib.parse.unquote(path.rsplit("/", 1)[-1]).upper()
            if symbol in self.hold_live_tickers:
                self.held_routes.append(("stock", symbol, route))
                return
            if symbol in self.fail_tickers:
                self._fulfil_json(route, {"detail": "Synthetic analysis failure"}, status=500)
                return
            fixture = self.tickers.get(symbol)
            self._fulfil_json(route, fixture["stock"] if fixture else {"detail": "Unknown ticker"}, status=200 if fixture else 404)
            return

        if path.startswith("/api/chart/"):
            self._fulfil_json(route, self.base_fixture["charts"]["1y|1d"])
            return

        if path.startswith("/api/peers"):
            self._fulfil_json(route, {"peers": []})
            return

        if path.startswith("/api/search"):
            self._fulfil_json(route, {"results": []})
            return

        if path.startswith("/api/sec/"):
            self._fulfil_json(route, {"available": False, "periods": []})
            return

        if path.startswith("/api/research/"):
            self._fulfil_json(route, self.base_fixture.get("research", {"available": False}))
            return

        self._fulfil_json(route, {"ok": True})


def make_snapshot_row(
    router: FixtureRouter,
    symbol: str,
    price: float,
    quote_updated_at: str | None,
    analysis_updated_at: str | None,
    chart_updated_at: str | None,
    updated_at: str | None,
) -> dict[str, Any]:
    fixture = copy.deepcopy(router.tickers[symbol])
    fixture["quote"]["current_price"] = price
    fixture["stock"]["current_price"] = price
    return {
        "ticker": symbol,
        "quote_payload": fixture["quote"],
        "analysis_payload": fixture["stock"],
        "chart_payload": router.base_fixture["charts"]["1y|1d"],
        "quote_updated_at": quote_updated_at,
        "analysis_updated_at": analysis_updated_at,
        "chart_updated_at": chart_updated_at,
        "updated_at": updated_at,
    }


def read_stock_snapshot(page: Page) -> dict[str, Any]:
    return page.evaluate(
        f"""() => {{
            const raw = localStorage.getItem('{STORAGE_KEY}');
            const chip = document.getElementById('market-data-status');
            const label = document.getElementById('market-data-label');
            const err = document.getElementById('error-message');
            return {{
                url: location.pathname + location.search + location.hash,
                inputTicker: (document.getElementById('ticker-input')?.value || '').trim(),
                displayTicker: (document.getElementById('display-ticker')?.textContent || '').trim(),
                displayPrice: (document.getElementById('display-price')?.textContent || '').trim(),
                marketLabel: (label?.textContent || '').trim(),
                statusChipText: (chip?.textContent || '').trim(),
                statusChipVisible: Boolean(chip && !chip.classList.contains('hidden')),
                errorVisible: Boolean(err && !err.classList.contains('hidden')),
                errorText: (err?.textContent || '').trim(),
                saved: raw ? JSON.parse(raw) : null
            }};
        }}"""
    )


def read_continue_snapshot(page: Page) -> dict[str, Any]:
    return page.evaluate(
        f"""() => {{
            const row = document.getElementById('hub-continue');
            const link = document.getElementById('hub-continue-link');
            const label = document.getElementById('hub-continue-label');
            const raw = localStorage.getItem('{STORAGE_KEY}');
            return {{
                visible: Boolean(row && !row.classList.contains('hidden')),
                rowText: (row?.textContent || '').replace(/\\s+/g, ' ').trim(),
                href: link?.getAttribute('href') || '',
                label: (label?.textContent || '').trim(),
                saved: raw ? JSON.parse(raw) : null
            }};
        }}"""
    )


def wait_for_analysis_ready(page: Page, ticker: str) -> None:
    page.wait_for_function(
        """(expected) => {
            const ready = window.__sethiStockLastAnalysisReady;
            const displayed = (document.getElementById('display-ticker')?.textContent || '').trim().toUpperCase();
            return ready && ready.ticker === expected && displayed === expected;
        }""",
        arg=ticker,
        timeout=10000,
    )


def wait_for_cached_chip(page: Page) -> None:
    page.wait_for_function(
        """() => {
            const chip = document.getElementById('market-data-status');
            return chip && !chip.classList.contains('hidden') && /Cached/i.test(chip.textContent || '');
        }""",
        timeout=10000,
    )


def wait_for_search_settled_error(page: Page) -> None:
    page.wait_for_function(
        """() => {
            const err = document.getElementById('error-message');
            const btn = document.getElementById('search-btn');
            return err && !err.classList.contains('hidden') && btn && !btn.disabled;
        }""",
        timeout=10000,
    )


def new_monitored_page(browser: Any, vp: dict[str, Any], router: FixtureRouter, fixed_iso: str) -> tuple[Any, Page, list[str], list[str]]:
    context = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
    page = context.new_page()
    page.clock.set_fixed_time(fixed_iso)
    page_errors: list[str] = []
    console_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error" and "Failed to load resource" not in msg.text
        else None,
    )
    page.route("**/*", router.handle)
    return context, page, page_errors, console_errors


def assert_clean(router: FixtureRouter, page_errors: list[str], console_errors: list[str], scenario: str) -> None:
    assert not router.blocked_external, f"{scenario}: unexpected external requests: {router.blocked_external}"
    assert not page_errors, f"{scenario}: page errors: {page_errors}"
    assert not console_errors, f"{scenario}: console errors: {console_errors}"


def wait_for_held_live(page: Page, router: FixtureRouter, symbol: str) -> None:
    for _ in range(150):
        kinds = {kind for kind, sym, _ in router.held_routes if sym == symbol}
        if {"quote", "stock"}.issubset(kinds):
            return
        page.wait_for_timeout(20)
    raise AssertionError(f"Expected both quote and stock requests for {symbol} to be held; got {router.held_routes}")


def run_scenarios_for_viewport(
    browser: Any,
    base_url: str,
    base_fixture: dict[str, Any],
    vp: dict[str, Any],
    screenshots_dir: pathlib.Path | None,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    vp_name = vp["name"]

    # B1: Analyse MSFT -> AAPL, advance 5 days, reload via Continue, compare fields.
    router = FixtureRouter(base_fixture)
    ctx, page, page_errors, console_errors = new_monitored_page(browser, vp, router, T_VISIT_DAY1)
    page.goto(f"{base_url}/sethistock.html?ticker=MSFT&source=card#valuation", wait_until="domcontentloaded")
    wait_for_analysis_ready(page, "MSFT")
    msft_state = read_stock_snapshot(page)
    assert msft_state["displayTicker"] == "MSFT"
    assert msft_state["saved"]["updatedAt"] == iso_to_ms(T_VISIT_DAY1)

    page.clock.set_fixed_time(T_AAPL_READY)
    page.locator("#ticker-input").fill("AAPL")
    page.locator("#ticker-input").press("Enter")
    wait_for_analysis_ready(page, "AAPL")
    aapl_state = read_stock_snapshot(page)
    assert aapl_state["url"] == "/sethistock.html?ticker=AAPL&source=card#valuation"
    assert aapl_state["saved"]["updatedAt"] == iso_to_ms(T_AAPL_READY)
    assert aapl_state["statusChipText"] == "Live"

    page.clock.set_fixed_time(T_RETURN_DAY6)
    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    cont_b1 = read_continue_snapshot(page)
    assert cont_b1["visible"] is True
    assert cont_b1["href"] == "sethistock.html?ticker=AAPL&source=card#valuation"
    assert cont_b1["label"] == "SethiStock · AAPL · Valuations"
    if screenshots_dir:
        page.screenshot(path=str(screenshots_dir / f"sw19_{vp_name}_b1_continue.png"))

    page.locator("#hub-continue-link").focus()
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.locator("#hub-continue-link").press("Enter")
    wait_for_analysis_ready(page, "AAPL")
    reloaded_b1 = read_stock_snapshot(page)
    assert reloaded_b1["url"] == "/sethistock.html?ticker=AAPL&source=card#valuation"
    assert reloaded_b1["displayTicker"] == "AAPL"
    assert reloaded_b1["saved"]["updatedAt"] == iso_to_ms(T_RETURN_DAY6)
    assert_clean(router, page_errors, console_errors, f"{vp_name}:b1")
    ctx.close()
    records.append({
        "scenario": "B1_msft_then_aapl_live_continue",
        "viewport": vp_name,
        "ticker_match": True,
        "fragment_match": True,
        "continue_row_text": cont_b1["rowText"],
        "visit_date_before_return": T_AAPL_READY,
        "visit_date_after_return": dt.datetime.fromtimestamp(reloaded_b1["saved"]["updatedAt"] / 1000, tz=dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "displayed_quote_time_after_return": reloaded_b1["statusChipText"],
        "mismatches": [
            "Continue omits visit date (2026-12-15)",
            "Live status chip shows no quote timestamp",
            "Reload overwrites saved updatedAt to 2026-12-20T18:00:00.000Z",
        ],
    })

    # B2: Continue preserves #price-chart fragment and fallback section label.
    router = FixtureRouter(base_fixture)
    ctx, page, page_errors, console_errors = new_monitored_page(browser, vp, router, T_VISIT_DAY1)
    page.goto(f"{base_url}/sethistock.html?ticker=MSFT#price-chart", wait_until="domcontentloaded")
    wait_for_analysis_ready(page, "MSFT")
    page.locator("#ticker-input").fill("AAPL")
    page.locator("#ticker-input").press("Enter")
    wait_for_analysis_ready(page, "AAPL")
    page.clock.set_fixed_time(T_RETURN_DAY6)
    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    cont_b2 = read_continue_snapshot(page)
    assert cont_b2["href"] == "sethistock.html?ticker=AAPL#price-chart"
    assert cont_b2["label"] == "SethiStock · AAPL · Price Chart"
    page.locator("#hub-continue-link").focus()
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.locator("#hub-continue-link").press("Enter")
    wait_for_analysis_ready(page, "AAPL")
    reloaded_b2 = read_stock_snapshot(page)
    assert reloaded_b2["url"] == "/sethistock.html?ticker=AAPL#price-chart"
    assert_clean(router, page_errors, console_errors, f"{vp_name}:b2")
    ctx.close()
    records.append({
        "scenario": "B2_continue_fragment_price_chart",
        "viewport": vp_name,
        "ticker_match": True,
        "fragment_match": True,
        "continue_label": cont_b2["label"],
        "reloaded_url": reloaded_b2["url"],
        "mismatches": ["Continue omits visit date (2026-12-15)"],
    })

    # B3: Cached quote older than visit (10d old vs 1d old analysis_updated_at), then fallback.
    router = FixtureRouter(base_fixture)
    router.snapshots["AAPL"] = make_snapshot_row(
        router,
        "AAPL",
        price=225.10,
        quote_updated_at=T_QUOTE_OLD,
        analysis_updated_at=T_ANALYSIS_NEW,
        chart_updated_at=T_ANALYSIS_NEW,
        updated_at=T_ANALYSIS_NEW,
    )
    router.hold_live_tickers.add("AAPL")
    ctx, page, page_errors, console_errors = new_monitored_page(browser, vp, router, T_RETURN_DAY6)
    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    page.evaluate(
        """([key, payload]) => localStorage.setItem(key, JSON.stringify(payload))""",
        [STORAGE_KEY, {"href": "sethistock.html?ticker=AAPL&source=card#valuation", "label": "SethiStock · AAPL · Valuations", "updatedAt": iso_to_ms(T_VISIT_DAY1)}],
    )
    page.reload(wait_until="domcontentloaded")
    cont_b3 = read_continue_snapshot(page)
    assert cont_b3["visible"] is True

    page.locator("#hub-continue-link").focus()
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.locator("#hub-continue-link").press("Enter")
    wait_for_cached_chip(page)
    wait_for_held_live(page, router, "AAPL")
    cached_initial = read_stock_snapshot(page)
    assert "AAPL" in router.snapshot_requests
    assert cached_initial["displayTicker"] == "AAPL"
    assert cached_initial["displayPrice"] == "$225.10"
    assert cached_initial["marketLabel"] == "Live Market Data"
    assert cached_initial["statusChipText"] == "Cached · 1d ago · updating"
    assert cached_initial["saved"]["updatedAt"] == iso_to_ms(T_RETURN_DAY6)
    if screenshots_dir:
        page.screenshot(path=str(screenshots_dir / f"sw19_{vp_name}_b3_cached_masked.png"))

    router.hold_live_tickers.discard("AAPL")
    router.release_held("AAPL", status=500)
    wait_for_search_settled_error(page)
    cached_fallback = read_stock_snapshot(page)
    assert cached_fallback["marketLabel"] == "Market Data"
    assert cached_fallback["statusChipText"] == "Cached data"
    assert cached_fallback["saved"]["updatedAt"] == iso_to_ms(T_RETURN_DAY6)
    if screenshots_dir:
        page.screenshot(path=str(screenshots_dir / f"sw19_{vp_name}_b3_cached_fallback.png"))
    assert_clean(router, page_errors, console_errors, f"{vp_name}:b3")
    ctx.close()
    records.append({
        "scenario": "B3_cached_quote_older_than_visit_fallback",
        "viewport": vp_name,
        "quote_updated_at": T_QUOTE_OLD,
        "analysis_updated_at": T_ANALYSIS_NEW,
        "saved_visit_before_return": T_VISIT_DAY1,
        "saved_visit_after_return_failure": dt.datetime.fromtimestamp(cached_fallback["saved"]["updatedAt"] / 1000, tz=dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "initial_label": cached_initial["marketLabel"],
        "initial_chip": cached_initial["statusChipText"],
        "fallback_label": cached_fallback["marketLabel"],
        "fallback_chip": cached_fallback["statusChipText"],
        "mismatches": [
            "analysis_updated_at (1d ago) masks quote_updated_at (10d ago)",
            "Label stays 'Live Market Data' during cached hydration",
            "Fallback chip drops all quote age/date ('Cached data')",
            "updatedAt jumped from 2026-12-15 to 2026-12-20 despite live failure",
        ],
    })

    # B4: Absent timestamp in cached snapshot + live HTTP 500 fallback.
    router = FixtureRouter(base_fixture)
    router.snapshots["AAPL"] = make_snapshot_row(
        router,
        "AAPL",
        price=224.00,
        quote_updated_at=None,
        analysis_updated_at=None,
        chart_updated_at=None,
        updated_at=None,
    )
    router.hold_live_tickers.add("AAPL")
    ctx, page, page_errors, console_errors = new_monitored_page(browser, vp, router, T_RETURN_DAY6)
    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    page.evaluate(
        """([key, payload]) => localStorage.setItem(key, JSON.stringify(payload))""",
        [STORAGE_KEY, {"href": "sethistock.html?ticker=AAPL#valuation", "label": "SethiStock · AAPL · Valuations", "updatedAt": iso_to_ms(T_VISIT_DAY1)}],
    )
    page.reload(wait_until="domcontentloaded")
    page.locator("#hub-continue-link").focus()
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.locator("#hub-continue-link").press("Enter")
    wait_for_cached_chip(page)
    wait_for_held_live(page, router, "AAPL")
    absent_initial = read_stock_snapshot(page)
    assert absent_initial["marketLabel"] == "Live Market Data"
    assert absent_initial["statusChipText"] == "Cached · updating"

    router.hold_live_tickers.discard("AAPL")
    router.release_held("AAPL", status=500)
    wait_for_search_settled_error(page)
    absent_fallback = read_stock_snapshot(page)
    assert absent_fallback["marketLabel"] == "Market Data"
    assert absent_fallback["statusChipText"] == "Cached data"
    assert absent_fallback["saved"]["updatedAt"] == iso_to_ms(T_RETURN_DAY6)
    assert_clean(router, page_errors, console_errors, f"{vp_name}:b4")
    ctx.close()
    records.append({
        "scenario": "B4_cached_quote_absent_timestamp",
        "viewport": vp_name,
        "initial_label": absent_initial["marketLabel"],
        "initial_chip": absent_initial["statusChipText"],
        "fallback_label": absent_fallback["marketLabel"],
        "fallback_chip": absent_fallback["statusChipText"],
        "mismatches": [
            "Missing timestamp silently omitted ('Cached · updating' / 'Cached data')",
            "Label stays 'Live Market Data' during cached hydration",
            "updatedAt overwritten to 2026-12-20 despite missing timestamp and live failure",
        ],
    })

    # B5: Failed second search (no cached snapshot) — Continue remains MSFT; status chip hidden.
    router = FixtureRouter(base_fixture)
    ctx, page, page_errors, console_errors = new_monitored_page(browser, vp, router, T_VISIT_DAY1)
    page.goto(f"{base_url}/sethistock.html?ticker=MSFT&source=card#valuation", wait_until="domcontentloaded")
    wait_for_analysis_ready(page, "MSFT")
    router.fail_tickers.add("AAPL")
    page.clock.set_fixed_time(T_RETURN_DAY6)
    page.locator("#ticker-input").fill("AAPL")
    page.locator("#ticker-input").press("Enter")
    wait_for_search_settled_error(page)
    failed_b5 = read_stock_snapshot(page)
    assert failed_b5["inputTicker"] == "AAPL"
    assert failed_b5["displayTicker"] == "MSFT"
    assert failed_b5["displayPrice"] == "$428.50"
    assert failed_b5["marketLabel"] == "Live Market Data"
    assert failed_b5["statusChipVisible"] is False
    assert failed_b5["url"] == "/sethistock.html?ticker=MSFT&source=card#valuation"
    assert failed_b5["saved"]["href"] == "sethistock.html?ticker=MSFT&source=card#valuation"
    assert failed_b5["saved"]["updatedAt"] == iso_to_ms(T_VISIT_DAY1)

    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    cont_b5 = read_continue_snapshot(page)
    assert cont_b5["label"] == "SethiStock · MSFT · Valuations"
    router.fail_tickers.discard("AAPL")
    page.locator("#hub-continue-link").focus()
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.locator("#hub-continue-link").press("Enter")
    wait_for_analysis_ready(page, "MSFT")
    assert_clean(router, page_errors, console_errors, f"{vp_name}:b5")
    ctx.close()
    records.append({
        "scenario": "B5_failed_second_search_no_snapshot",
        "viewport": vp_name,
        "input_ticker": failed_b5["inputTicker"],
        "display_ticker": failed_b5["displayTicker"],
        "market_label": failed_b5["marketLabel"],
        "status_chip_visible": failed_b5["statusChipVisible"],
        "error_text": failed_b5["errorText"],
        "continue_label": cont_b5["label"],
        "mismatches": [
            "Search box reads AAPL while retained quote displays MSFT ($428.50)",
            "Status chip cleared/hidden while label remains 'Live Market Data'",
        ],
    })

    # B6: Failed second search WITH cached AAPL snapshot (5d older than visit) — UI/URL/Continue diverge.
    router = FixtureRouter(base_fixture)
    ctx, page, page_errors, console_errors = new_monitored_page(browser, vp, router, T_VISIT_DAY1)
    page.goto(f"{base_url}/sethistock.html?ticker=MSFT&source=card#valuation", wait_until="domcontentloaded")
    wait_for_analysis_ready(page, "MSFT")

    router.snapshots["AAPL"] = make_snapshot_row(
        router,
        "AAPL",
        price=225.10,
        quote_updated_at=T_QUOTE_OLD,
        analysis_updated_at=T_QUOTE_OLD,
        chart_updated_at=T_QUOTE_OLD,
        updated_at=T_QUOTE_OLD,
    )
    router.hold_live_tickers.add("AAPL")
    page.locator("#ticker-input").fill("AAPL")
    page.locator("#ticker-input").press("Enter")
    wait_for_cached_chip(page)
    wait_for_held_live(page, router, "AAPL")
    b6_mid = read_stock_snapshot(page)
    assert b6_mid["displayTicker"] == "AAPL"
    assert b6_mid["statusChipText"] == "Cached · 5d ago · updating"

    router.hold_live_tickers.discard("AAPL")
    router.release_held("AAPL", status=500)
    wait_for_search_settled_error(page)
    b6_after = read_stock_snapshot(page)
    assert b6_after["displayTicker"] == "AAPL"
    assert b6_after["displayPrice"] == "$225.10"
    assert b6_after["marketLabel"] == "Market Data"
    assert b6_after["statusChipText"] == "Cached data"
    assert b6_after["url"] == "/sethistock.html?ticker=MSFT&source=card#valuation"
    assert b6_after["saved"]["href"] == "sethistock.html?ticker=MSFT&source=card#valuation"
    assert b6_after["saved"]["updatedAt"] == iso_to_ms(T_VISIT_DAY1)
    if screenshots_dir:
        page.screenshot(path=str(screenshots_dir / f"sw19_{vp_name}_b6_failed_second_snapshot.png"))

    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    cont_b6 = read_continue_snapshot(page)
    assert cont_b6["label"] == "SethiStock · MSFT · Valuations"
    page.locator("#hub-continue-link").focus()
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.locator("#hub-continue-link").press("Enter")
    wait_for_analysis_ready(page, "MSFT")
    assert_clean(router, page_errors, console_errors, f"{vp_name}:b6")
    ctx.close()
    records.append({
        "scenario": "B6_failed_second_search_with_cached_snapshot",
        "viewport": vp_name,
        "mid_chip": b6_mid["statusChipText"],
        "displayed_ticker": b6_after["displayTicker"],
        "displayed_price": b6_after["displayPrice"],
        "fallback_label": b6_after["marketLabel"],
        "fallback_chip": b6_after["statusChipText"],
        "url_after_failure": b6_after["url"],
        "continue_label": cont_b6["label"],
        "mismatches": [
            "Displayed ticker (AAPL $225.10) diverges from URL (?ticker=MSFT) and Continue (MSFT)",
            "Fallback chip drops '5d ago' to bare 'Cached data'",
        ],
    })

    return records


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    parser.add_argument("--screenshots-dir", type=pathlib.Path, default=None)
    args = parser.parse_args()

    if args.screenshots_dir:
        args.screenshots_dir.mkdir(parents=True, exist_ok=True)

    base_fixture = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    server, base_url = start_server()
    all_records: list[dict[str, Any]] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                for vp in VIEWPORTS:
                    records = run_scenarios_for_viewport(browser, base_url, base_fixture, vp, args.screenshots_dir)
                    all_records.extend(records)
                    print(f"PASS {vp['name']} ({vp['width']}x{vp['height']}): {len(records)} / {len(records)} scenarios verified (0 external requests, 0 page/console errors).")
            finally:
                browser.close()
    finally:
        server.shutdown()

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(all_records, indent=2), encoding="utf-8")

    print(f"SW-19 Playwright verification completed ({len(all_records)} / {len(all_records)} scenarios across 2 viewports).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
