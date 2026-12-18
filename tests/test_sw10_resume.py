#!/usr/bin/env python3
"""Reproducible SW-10 browser verification for SethiWay Continue/resume history.

Tests switching from MSFT to AAPL within SethiStock at mobile (390x844) and
desktop (1440x900) viewports using local synthetic fixtures derived from
tests/fixtures/sw01-msft-fixtures.json. All external requests (including CDNs
and API hosts) are intercepted locally so zero live network traffic occurs.
"""

from __future__ import annotations

import copy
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

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw01-msft-fixtures.json"
STORAGE_KEY = "sethiwayLastDestination"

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
    data["stock"]["summary"] = f"[Synthetic SW-10 Fixture] {company_name}. Mock data only."
    data["stock"]["peers"] = ["GOOGL", "AMZN"] if symbol == "AAPL" else ["AAPL", "GOOGL"]
    return data


class FixtureRouter:
    """Intercept all external requests and supply controllable synthetic responses."""

    def __init__(self, base_fixture: dict[str, Any]) -> None:
        self.base_fixture = base_fixture
        self.tickers = {
            "MSFT": build_ticker_fixture(base_fixture, "MSFT", 428.5, "Microsoft Corporation"),
            "AAPL": build_ticker_fixture(base_fixture, "AAPL", 231.4, "Apple Inc."),
            "GOOGL": build_ticker_fixture(base_fixture, "GOOGL", 192.2, "Alphabet Inc."),
            "NVDA": build_ticker_fixture(base_fixture, "NVDA", 141.6, "NVIDIA Corporation"),
        }
        self.fail_tickers: set[str] = set()
        self.snapshot_only_tickers: set[str] = set()
        self.aliases: dict[str, str] = {"APPLE INC": "AAPL"}
        self.blocked_external: list[str] = []
        self.hold_stock_tickers: set[str] = set()
        self.held_routes: dict[str, Route] = {}
        self.telemetry_requests: list[str] = []
        self.stock_requests: list[str] = []

    def _fulfil_json(self, route: Route, payload: dict[str, Any], status: int = 200) -> None:
        route.fulfill(
            status=status,
            content_type="application/json",
            body=json.dumps(payload),
        )

    def release_held_stock(self, symbol: str) -> None:
        route = self.held_routes.pop(symbol, None)
        if route is None:
            return
        fixture = self.tickers[symbol]
        try:
            self._fulfil_json(route, fixture["stock"])
        except Exception:
            # The newer search's AbortController may have cancelled the request in Chromium.
            pass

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
        if path == "/api/runtime/status":
            self._fulfil_json(route, self.base_fixture["runtime_status"])
            return

        if path == "/api/telemetry/log":
            self.telemetry_requests.append(route.request.post_data or "")
            self._fulfil_json(route, {"ok": True})
            return

        if path.startswith("/api/public/snapshot/"):
            symbol = urllib.parse.unquote(path.rsplit("/", 1)[-1]).upper()
            if symbol in self.snapshot_only_tickers:
                snapshot = {
                    "ticker": symbol,
                    "quote_updated_at": "2026-12-15T10:30:00Z",
                    "analysis_updated_at": "2026-12-15T10:30:00Z",
                    "quote_payload": {
                        "ticker": symbol,
                        "current_price": 99.5,
                        "change": 1.0,
                        "pct_change": 1.01,
                        "market_cap": "$50B",
                    },
                    "analysis_payload": copy.deepcopy(self.tickers["MSFT"]["stock"]),
                }
                snapshot["analysis_payload"]["ticker"] = symbol
                self._fulfil_json(route, snapshot)
            else:
                self._fulfil_json(route, {"detail": "No cached snapshot"}, status=404)
            return

        if path.startswith("/api/quote/"):
            symbol = urllib.parse.unquote(path.rsplit("/", 1)[-1]).upper()
            if symbol in self.fail_tickers:
                self._fulfil_json(route, {"detail": "Synthetic ticker failure"}, status=500)
                return
            resolved = self.aliases.get(symbol, symbol)
            fixture = self.tickers.get(resolved)
            if not fixture:
                self._fulfil_json(route, {"detail": "Unknown ticker"}, status=404)
                return
            self._fulfil_json(route, fixture["quote"])
            return

        if path.startswith("/api/stock/"):
            raw_symbol = urllib.parse.unquote(path.rsplit("/", 1)[-1]).upper()
            self.stock_requests.append(raw_symbol)
            if raw_symbol in self.hold_stock_tickers:
                self.held_routes[raw_symbol] = route
                return
            if raw_symbol in self.fail_tickers:
                self._fulfil_json(route, {"detail": "Synthetic analysis failure"}, status=500)
                return
            resolved = self.aliases.get(raw_symbol, raw_symbol)
            fixture = self.tickers.get(resolved)
            if not fixture:
                self._fulfil_json(route, {"detail": "Unknown ticker"}, status=404)
                return
            self._fulfil_json(route, fixture["stock"])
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

        if "supabase.co" in host:
            self._fulfil_json(route, {})
            return

        self._fulfil_json(route, {"ok": True})


def read_destination(page: Page) -> dict[str, Any] | None:
    raw = page.evaluate(f"() => localStorage.getItem('{STORAGE_KEY}')")
    return json.loads(raw) if raw else None


def wait_for_analysis_ready(page: Page, expected_ticker: str) -> None:
    page.wait_for_function(
        """(expected) => {
            const ready = window.__sethiStockLastAnalysisReady;
            const displayed = (document.getElementById('display-ticker')?.textContent || '').trim().toUpperCase();
            return ready && ready.ticker === expected && displayed === expected;
        }""",
        arg=expected_ticker,
        timeout=10000,
    )


def submit_ticker(page: Page, value: str, via_keyboard: bool = False, via_form: bool = False) -> None:
    inp = page.locator("#ticker-input")
    inp.fill(value)
    if via_form:
        page.evaluate("() => document.getElementById('search-form').requestSubmit()")
    elif via_keyboard:
        inp.press("Enter")
    else:
        page.locator("#search-btn").click()


def run_viewport(browser: Any, base_url: str, base_fixture: dict[str, Any], vp: dict[str, Any]) -> None:
    label = vp["name"]
    router = FixtureRouter(base_fixture)
    context = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
    page = context.new_page()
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

    # 1. Load MSFT with fragment and extra query param, then switch to AAPL via keyboard Enter.
    page.goto(f"{base_url}/sethistock.html?ticker=MSFT&source=card#valuation", wait_until="domcontentloaded")
    wait_for_analysis_ready(page, "MSFT")
    saved = read_destination(page)
    assert saved is not None
    assert saved["href"] == "sethistock.html?ticker=MSFT&source=card#valuation", saved
    assert saved["label"] == "SethiStock · MSFT · Valuations", saved
    assert isinstance(saved["updatedAt"], (int, float)) and saved["updatedAt"] > 0

    submit_ticker(page, "AAPL", via_keyboard=True)
    wait_for_analysis_ready(page, "AAPL")
    saved = read_destination(page)
    assert saved is not None
    assert set(saved.keys()) == {"href", "label", "updatedAt"}, saved
    assert saved["href"] == "sethistock.html?ticker=AAPL&source=card#valuation", saved
    assert saved["label"] == "SethiStock · AAPL · Valuations", saved
    assert page.evaluate("() => location.search + location.hash") == "?ticker=AAPL&source=card#valuation"

    # 2. Typed text (unsubmitted) and smart-search query must never be saved.
    page.locator("#ticker-input").fill("unsaved typed text")
    page.evaluate("() => { location.hash = '#key-metrics'; }")
    page.wait_for_function(
        f"() => JSON.parse(localStorage.getItem('{STORAGE_KEY}') || '{{}}').href === 'sethistock.html?ticker=AAPL&source=card#key-metrics'",
        timeout=5000,
    )
    saved = read_destination(page)
    assert saved is not None
    assert saved["label"] == "SethiStock · AAPL · Key Metrics", saved
    assert "unsaved" not in json.dumps(saved).lower()

    # Smart-search alias "Apple Inc" resolves to verified ticker AAPL.
    page.evaluate("() => { location.hash = '#valuation'; }")
    submit_ticker(page, "Apple Inc")
    page.wait_for_function("() => window.__sethiStockLastAnalysisReady?.ticker === 'AAPL'", timeout=10000)
    saved = read_destination(page)
    assert saved is not None
    assert saved["href"] == "sethistock.html?ticker=AAPL&source=card#valuation", saved
    assert saved["label"] == "SethiStock · AAPL · Valuations", saved

    # Confirm no new tracking keys were added to localStorage.
    storage_keys = set(page.evaluate("() => Object.keys(localStorage)"))
    assert storage_keys.issubset({STORAGE_KEY, "sethiway_visitor_id"}), storage_keys

    # 3. Failed search (including after cached snapshot hydration) preserves AAPL.
    router.fail_tickers.add("FAILCO")
    submit_ticker(page, "FAILCO")
    page.wait_for_function(
        "() => !document.getElementById('error-message').classList.contains('hidden')",
        timeout=10000,
    )
    saved = read_destination(page)
    assert saved is not None
    assert saved["href"] == "sethistock.html?ticker=AAPL&source=card#valuation", saved
    assert saved["label"] == "SethiStock · AAPL · Valuations", saved

    router.fail_tickers.add("FAILSNAP")
    router.snapshot_only_tickers.add("FAILSNAP")
    submit_ticker(page, "FAILSNAP")
    page.wait_for_function(
        "() => !document.getElementById('search-btn').disabled",
        timeout=10000,
    )
    saved = read_destination(page)
    assert saved is not None
    assert saved["href"] == "sethistock.html?ticker=AAPL&source=card#valuation", saved
    assert saved["label"] == "SethiStock · AAPL · Valuations", saved

    # 4. Late older result cannot overwrite the newer ticker result (use uncached NVDA -> GOOGL).
    router.hold_stock_tickers.add("NVDA")
    submit_ticker(page, "NVDA")
    for _ in range(100):
        if "NVDA" in router.held_routes:
            break
        page.wait_for_timeout(20)
    assert "NVDA" in router.held_routes, "Delayed NVDA request did not start"
    stale_seq = page.evaluate("() => window.__sethiStockAnalysisSequence")
    submit_ticker(page, "GOOGL", via_form=True)
    wait_for_analysis_ready(page, "GOOGL")
    router.hold_stock_tickers.discard("NVDA")
    router.release_held_stock("NVDA")
    page.evaluate(
        "(seq) => window.dispatchEvent(new CustomEvent('sethistock:analysis-ready', { detail: { ticker: 'NVDA', sequence: seq } }))",
        stale_seq,
    )
    page.wait_for_timeout(150)
    saved = read_destination(page)
    assert saved is not None
    assert saved["href"] == "sethistock.html?ticker=GOOGL&source=card#valuation", saved
    assert saved["label"] == "SethiStock · GOOGL · Valuations", saved
    assert page.evaluate("() => location.search + location.hash") == "?ticker=GOOGL&source=card#valuation"

    # Switch back to AAPL for refresh and Continue checks (also validates repeat cached analysis).
    submit_ticker(page, "AAPL")
    wait_for_analysis_ready(page, "AAPL")
    saved = read_destination(page)
    assert saved is not None
    assert saved["href"] == "sethistock.html?ticker=AAPL&source=card#valuation", saved
    assert saved["label"] == "SethiStock · AAPL · Valuations", saved
    assert page.evaluate("() => location.search + location.hash") == "?ticker=AAPL&source=card#valuation"

    # 5. Refresh reloads AAPL and preserves the fragment and localStorage entry.
    page.reload(wait_until="domcontentloaded")
    wait_for_analysis_ready(page, "AAPL")
    saved = read_destination(page)
    assert saved is not None
    assert saved["href"] == "sethistock.html?ticker=AAPL&source=card#valuation", saved
    assert saved["label"] == "SethiStock · AAPL · Valuations", saved
    assert page.evaluate("() => location.search + location.hash") == "?ticker=AAPL&source=card#valuation"

    # 6. Homepage Continue link displays AAPL and reopens it via keyboard Enter.
    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    continue_row = page.locator("#hub-continue")
    continue_link = page.locator("#hub-continue-link")
    continue_label = page.locator("#hub-continue-label")
    assert continue_row.is_visible(), "Continue control must be visible"
    assert continue_label.inner_text().strip() == "SethiStock · AAPL · Valuations"
    assert continue_link.get_attribute("href") == "sethistock.html?ticker=AAPL&source=card#valuation"
    continue_link.focus()
    with page.expect_navigation(wait_until="domcontentloaded"):
        continue_link.press("Enter")
    assert page.evaluate("() => location.pathname + location.search + location.hash") == "/sethistock.html?ticker=AAPL&source=card#valuation"
    wait_for_analysis_ready(page, "AAPL")

    # 7. Opening SethiStock without a ticker query param, then analysing AAPL, saves and survives refresh.
    page.goto(f"{base_url}/sethistock.html#comparisons", wait_until="domcontentloaded")
    submit_ticker(page, "AAPL")
    wait_for_analysis_ready(page, "AAPL")
    saved = read_destination(page)
    assert saved is not None
    assert saved["href"] == "sethistock.html?ticker=AAPL#comparisons", saved
    assert saved["label"] == "SethiStock · AAPL · Comparisons", saved
    page.reload(wait_until="domcontentloaded")
    wait_for_analysis_ready(page, "AAPL")
    saved = read_destination(page)
    assert saved is not None
    assert saved["href"] == "sethistock.html?ticker=AAPL#comparisons", saved

    assert not router.blocked_external, f"Unexpected external requests: {router.blocked_external}"
    assert not page_errors, f"Page errors on {label}: {page_errors}"
    assert not console_errors, f"Console errors on {label}: {console_errors}"
    context.close()

    # 8. Unavailable localStorage: sethiway-history.js must not throw or break switching/Continue.
    storage_ctx = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
    storage_page = storage_ctx.new_page()
    storage_page_errors: list[str] = []
    storage_page.on("pageerror", lambda err: storage_page_errors.append(f"{err}\n{getattr(err, 'stack', '') or ''}"))
    storage_page.add_init_script(
        """
        const blocked = () => { throw new DOMException('Storage blocked for SW-10 test', 'SecurityError'); };
        Object.defineProperty(window, 'localStorage', {
            configurable: true,
            get() {
                return { getItem: blocked, setItem: blocked, removeItem: blocked, clear: blocked, key: blocked, length: 0 };
            }
        });
        """
    )
    storage_router = FixtureRouter(base_fixture)
    storage_page.route("**/*", storage_router.handle)
    storage_page.goto(f"{base_url}/sethistock.html?ticker=MSFT#valuation", wait_until="domcontentloaded")
    wait_for_analysis_ready(storage_page, "MSFT")
    submit_ticker(storage_page, "AAPL")
    wait_for_analysis_ready(storage_page, "AAPL")
    assert storage_page.evaluate("() => location.search + location.hash") == "?ticker=AAPL#valuation"

    # Wait briefly for sethistock.html's deferred telemetry callback (known unguarded line 2529).
    storage_page.wait_for_timeout(1200)
    history_storage_errors = [err for err in storage_page_errors if "sethiway-history.js" in err]
    assert not history_storage_errors, f"sethiway-history.js threw with blocked storage on {label}: {history_storage_errors}"
    unexpected_storage_errors = [
        err for err in storage_page_errors
        if "Storage blocked for SW-10 test" not in err
    ]
    assert not unexpected_storage_errors, f"Unexpected errors with blocked storage on {label}: {unexpected_storage_errors}"
    known_sethistock_storage_errors = [
        err for err in storage_page_errors
        if "Storage blocked for SW-10 test" in err
    ]

    storage_page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    assert not storage_page.locator("#hub-continue").is_visible()
    assert not storage_router.blocked_external, f"Unexpected external requests: {storage_router.blocked_external}"
    storage_ctx.close()

    print(
        f"PASS {label} ({vp['width']}x{vp['height']}): switch, keyboard Continue, smart-search, "
        f"typed-text guard, failed search, snapshot fail, late older NVDA, refresh, no-query start, "
        f"blocked storage (pre-existing sethistock.html telemetry SecurityErrors observed: {len(known_sethistock_storage_errors)})."
    )


def main() -> int:
    base_fixture = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    server, base_url = start_server()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                for vp in VIEWPORTS:
                    run_viewport(browser, base_url, base_fixture, vp)
            finally:
                browser.close()
    finally:
        server.shutdown()
    print("SW-10 Playwright verification passed (2 / 2 viewports).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
