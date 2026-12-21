#!/usr/bin/env python3
"""Dedicated SW-23 Playwright verification for confirmed-only SethiStock history writes.

Verifies mobile (390x844) and desktop (1440x900) journeys using synthetic local
fixtures derived from tests/fixtures/sw01-msft-fixtures.json, deterministic UTC
timestamps, mocked Supabase REST snapshots (/rest/v1/sethistock_public_snapshots),
and full interception of external network hosts (zero live requests).
"""

from __future__ import annotations

import copy
import datetime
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


def iso_to_ms(value: str) -> int:
    return int(datetime.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000)


T_QUOTE_OLD = "2026-12-10T18:00:00.000Z"
T_AAPL_READY_ISO = "2026-12-15T18:01:00.000Z"
T_RETURN_DAY6_ISO = "2026-12-20T18:00:00.000Z"
T_MSFT_READY_ISO = "2026-12-20T18:05:00.000Z"

T_AAPL_READY_MS = iso_to_ms(T_AAPL_READY_ISO)
T_RETURN_DAY6_MS = iso_to_ms(T_RETURN_DAY6_ISO)
T_MSFT_READY_MS = iso_to_ms(T_MSFT_READY_ISO)

AAPL_SEED_OBJ = {
    "href": "sethistock.html?ticker=AAPL&source=card#valuation",
    "label": "SethiStock · AAPL · Valuations",
    "updatedAt": T_AAPL_READY_MS,
}
AAPL_SEED_RAW = json.dumps(AAPL_SEED_OBJ, separators=(",", ":"))

MOCKED_BACKEND_HOSTS = {
    "sethistock-api.onrender.com",
    "sethimacro.onrender.com",
    "sethimacro.sethiway.com",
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

CLOCK_INIT_JS = f"""
(() => {{
  const defaultNow = {T_RETURN_DAY6_MS};
  if (typeof window.__sw23NowMs !== 'number') {{
    window.__sw23NowMs = defaultNow;
  }}
  Date.now = () => window.__sw23NowMs;
}})();
"""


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
    data["stock"]["summary"] = f"[Synthetic SW-23 Fixture] {company_name}. Mock data only."
    data["stock"]["peers"] = ["GOOGL", "AMZN"] if symbol == "AAPL" else ["AAPL", "GOOGL"]
    return data


def build_snapshot_row(base_fixture: dict[str, Any], symbol: str, price: float, ts_iso: str) -> dict[str, Any]:
    stock = copy.deepcopy(base_fixture["stock"])
    stock["ticker"] = symbol
    stock["current_price"] = price
    return {
        "ticker": symbol,
        "quote_updated_at": ts_iso,
        "chart_updated_at": ts_iso,
        "analysis_updated_at": ts_iso,
        "updated_at": ts_iso,
        "quote_payload": {
            "ticker": symbol,
            "current_price": price,
            "change": 1.25,
            "pct_change": 0.56,
            "market_cap": "$3.4T",
        },
        "chart_payload": copy.deepcopy(base_fixture["charts"]["1y|1d"]),
        "analysis_payload": stock,
    }


class FixtureRouter:
    """Intercept all external requests and serve controllable synthetic fixtures."""

    def __init__(self, base_fixture: dict[str, Any]) -> None:
        self.base_fixture = base_fixture
        self.tickers = {
            "MSFT": build_ticker_fixture(base_fixture, "MSFT", 428.5, "Microsoft Corporation"),
            "AAPL": build_ticker_fixture(base_fixture, "AAPL", 231.4, "Apple Inc."),
            "NVDA": build_ticker_fixture(base_fixture, "NVDA", 141.6, "NVIDIA Corporation"),
        }
        self.snapshots: dict[str, dict[str, Any]] = {}
        self.fail_tickers: set[str] = {"FAILCO"}
        self.hold_stock_tickers: set[str] = set()
        self.held_routes: dict[str, Route] = {}
        self.blocked_external: list[str] = []
        self.snapshot_requests: list[str] = []

    def _fulfil_json(self, route: Route, payload: Any, status: int = 200) -> None:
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
        if "supabase.co" in host:
            if path == "/rest/v1/sethistock_public_snapshots":
                params = urllib.parse.parse_qs(parsed.query)
                symbol = params.get("ticker", [""])[0].removeprefix("eq.").upper()
                self.snapshot_requests.append(symbol)
                row = self.snapshots.get(symbol)
                self._fulfil_json(route, [row] if row else [])
                return
            self._fulfil_json(route, {})
            return

        if path == "/api/runtime/status":
            self._fulfil_json(route, self.base_fixture["runtime_status"])
            return

        if path == "/api/telemetry/log":
            self._fulfil_json(route, {"ok": True})
            return

        if path.startswith("/api/quote/"):
            symbol = urllib.parse.unquote(path.rsplit("/", 1)[-1]).upper()
            if symbol in self.fail_tickers:
                self._fulfil_json(route, {"detail": "Synthetic ticker failure"}, status=500)
                return
            fixture = self.tickers.get(symbol)
            if not fixture:
                self._fulfil_json(route, {"detail": "Unknown ticker"}, status=404)
                return
            self._fulfil_json(route, fixture["quote"])
            return

        if path.startswith("/api/stock/"):
            symbol = urllib.parse.unquote(path.rsplit("/", 1)[-1]).upper()
            if symbol in self.hold_stock_tickers:
                self.held_routes[symbol] = route
                return
            if symbol in self.fail_tickers:
                self._fulfil_json(route, {"detail": "Synthetic analysis failure"}, status=500)
                return
            fixture = self.tickers.get(symbol)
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

        self._fulfil_json(route, {"ok": True})


def read_raw_destination(page: Page) -> str | None:
    return page.evaluate(f"() => localStorage.getItem('{STORAGE_KEY}')")


def seed_aapl(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    page.evaluate(
        "([key, raw]) => { localStorage.clear(); localStorage.setItem(key, raw); }",
        [STORAGE_KEY, AAPL_SEED_RAW],
    )


def wait_for_search_settled(page: Page) -> None:
    page.wait_for_function(
        "() => { const btn = document.getElementById('search-btn'); return btn && !btn.disabled; }",
        timeout=10000,
    )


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

    # 1. AAPL saved -> failing FAILCO direct URL -> fragment change -> refresh -> Continue keeps AAPL & exact updatedAt.
    router = FixtureRouter(base_fixture)
    ctx = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
    page = ctx.new_page()
    page_errors: list[str] = []
    console_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error" and "Failed to load resource" not in msg.text
        else None,
    )
    page.add_init_script(CLOCK_INIT_JS)
    page.route("**/*", router.handle)

    seed_aapl(page, base_url)
    page.goto(f"{base_url}/sethistock.html?ticker=FAILCO#comparisons", wait_until="domcontentloaded")
    page.wait_for_function(
        "() => !document.getElementById('error-message').classList.contains('hidden')",
        timeout=10000,
    )
    wait_for_search_settled(page)
    assert read_raw_destination(page) == AAPL_SEED_RAW

    page.evaluate("() => { location.hash = '#key-metrics'; }")
    page.wait_for_timeout(100)
    assert read_raw_destination(page) == AAPL_SEED_RAW

    page.reload(wait_until="domcontentloaded")
    page.wait_for_function(
        "() => !document.getElementById('error-message').classList.contains('hidden')",
        timeout=10000,
    )
    wait_for_search_settled(page)
    assert read_raw_destination(page) == AAPL_SEED_RAW

    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    assert page.locator("#hub-continue").is_visible()
    assert page.locator("#hub-continue-label").inner_text().strip() == "SethiStock · AAPL · Valuations"
    assert page.locator("#hub-continue-link").get_attribute("href") == AAPL_SEED_OBJ["href"]
    page.locator("#hub-continue-link").focus()
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.locator("#hub-continue-link").press("Enter")
    assert page.evaluate("() => location.pathname + location.search + location.hash") == f"/{AAPL_SEED_OBJ['href']}"
    wait_for_analysis_ready(page, "AAPL")
    assert json.loads(read_raw_destination(page) or "{}")["updatedAt"] == T_RETURN_DAY6_MS

    # 2. AAPL saved -> failing direct URL with cached Supabase snapshot (FAILSNAP) preserves exact AAPL seed.
    router.fail_tickers.add("FAILSNAP")
    router.snapshots["FAILSNAP"] = build_snapshot_row(base_fixture, "FAILSNAP", 99.5, T_QUOTE_OLD)
    page.evaluate(
        "([key, raw]) => localStorage.setItem(key, raw)",
        [STORAGE_KEY, AAPL_SEED_RAW],
    )
    page.goto(f"{base_url}/sethistock.html?ticker=FAILSNAP#comparisons", wait_until="domcontentloaded")
    page.wait_for_function(
        "() => !document.getElementById('market-data-status').classList.contains('hidden')",
        timeout=10000,
    )
    wait_for_search_settled(page)
    assert "FAILSNAP" in router.snapshot_requests
    assert read_raw_destination(page) == AAPL_SEED_RAW
    page.evaluate("() => { location.hash = '#key-metrics'; }")
    page.wait_for_timeout(100)
    page.reload(wait_until="domcontentloaded")
    wait_for_search_settled(page)
    assert read_raw_destination(page) == AAPL_SEED_RAW

    # 3. SW-19 M-L2: Returning to saved AAPL when live fails and only cached snapshot responds keeps T_AAPL_READY_MS.
    router.fail_tickers.add("AAPL")
    router.snapshots["AAPL"] = build_snapshot_row(base_fixture, "AAPL", 225.1, T_QUOTE_OLD)
    page.goto(f"{base_url}/sethistock.html?ticker=AAPL&source=card#valuation", wait_until="domcontentloaded")
    page.wait_for_function(
        "() => (document.getElementById('market-data-status')?.textContent || '').includes('Cached')",
        timeout=10000,
    )
    wait_for_search_settled(page)
    assert read_raw_destination(page) == AAPL_SEED_RAW
    router.fail_tickers.discard("AAPL")

    # 4. Late older NVDA result before confirmation cannot overwrite AAPL; after MSFT succeeds, late NVDA cannot overwrite MSFT.
    router.hold_stock_tickers.add("NVDA")
    page.goto(f"{base_url}/sethistock.html?ticker=NVDA#valuation", wait_until="domcontentloaded")
    for _ in range(100):
        if "NVDA" in router.held_routes:
            break
        page.wait_for_timeout(20)
    assert "NVDA" in router.held_routes
    stale_seq = page.evaluate("() => window.__sethiStockAnalysisSequence")
    submit_ticker(page, "FAILCO", via_form=True)
    page.wait_for_function(
        "() => !document.getElementById('error-message').classList.contains('hidden')",
        timeout=10000,
    )
    wait_for_search_settled(page)
    router.hold_stock_tickers.discard("NVDA")
    router.release_held_stock("NVDA")
    page.evaluate(
        "(seq) => window.dispatchEvent(new CustomEvent('sethistock:analysis-ready', { detail: { ticker: 'NVDA', sequence: seq } }))",
        stale_seq,
    )
    page.wait_for_timeout(120)
    assert read_raw_destination(page) == AAPL_SEED_RAW

    router.hold_stock_tickers.add("NVDA")
    submit_ticker(page, "NVDA", via_form=True)
    for _ in range(100):
        if "NVDA" in router.held_routes:
            break
        page.wait_for_timeout(20)
    assert "NVDA" in router.held_routes
    stale_seq_2 = page.evaluate("() => window.__sethiStockAnalysisSequence")
    page.evaluate(f"() => {{ window.__sw23NowMs = {T_MSFT_READY_MS}; }}")
    submit_ticker(page, "MSFT", via_form=True)
    wait_for_analysis_ready(page, "MSFT")
    router.hold_stock_tickers.discard("NVDA")
    router.release_held_stock("NVDA")
    page.evaluate(
        "(seq) => window.dispatchEvent(new CustomEvent('sethistock:analysis-ready', { detail: { ticker: 'NVDA', sequence: seq } }))",
        stale_seq_2,
    )
    page.wait_for_timeout(120)
    assert json.loads(read_raw_destination(page) or "{}") == {
        "href": "sethistock.html?ticker=MSFT#valuation",
        "label": "SethiStock · MSFT · Valuations",
        "updatedAt": T_MSFT_READY_MS,
    }
    assert page.evaluate("() => location.search + location.hash") == "?ticker=MSFT#valuation"

    assert not router.blocked_external, f"Unexpected external requests: {router.blocked_external}"
    assert not page_errors, f"Page errors on {label}: {page_errors}"
    assert not console_errors, f"Console errors on {label}: {console_errors}"
    ctx.close()

    # 5. First failed visit creates NO stock shortcut; subsequent successful MSFT stores exact fragment & time.
    first_router = FixtureRouter(base_fixture)
    first_ctx = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
    first_page = first_ctx.new_page()
    first_errors: list[str] = []
    first_page.on("pageerror", lambda err: first_errors.append(str(err)))
    first_page.add_init_script(CLOCK_INIT_JS)
    first_page.route("**/*", first_router.handle)

    first_page.goto(f"{base_url}/sethistock.html?ticker=FAILCO#comparisons", wait_until="domcontentloaded")
    first_page.wait_for_function(
        "() => !document.getElementById('error-message').classList.contains('hidden')",
        timeout=10000,
    )
    wait_for_search_settled(first_page)
    assert read_raw_destination(first_page) is None

    first_page.evaluate("() => { location.hash = '#key-metrics'; }")
    first_page.wait_for_timeout(100)
    assert read_raw_destination(first_page) is None

    first_page.reload(wait_until="domcontentloaded")
    first_page.wait_for_function(
        "() => !document.getElementById('error-message').classList.contains('hidden')",
        timeout=10000,
    )
    wait_for_search_settled(first_page)
    assert read_raw_destination(first_page) is None

    first_page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    assert not first_page.locator("#hub-continue").is_visible()

    first_page.goto(f"{base_url}/sethistock.html?ticker=FAILCO#comparisons", wait_until="domcontentloaded")
    first_page.wait_for_function(
        "() => !document.getElementById('error-message').classList.contains('hidden')",
        timeout=10000,
    )
    wait_for_search_settled(first_page)
    assert read_raw_destination(first_page) is None

    first_page.evaluate(f"() => {{ window.__sw23NowMs = {T_MSFT_READY_MS}; }}")
    submit_ticker(first_page, "MSFT", via_keyboard=True)
    wait_for_analysis_ready(first_page, "MSFT")
    assert json.loads(read_raw_destination(first_page) or "{}") == {
        "href": "sethistock.html?ticker=MSFT#comparisons",
        "label": "SethiStock · MSFT · Comparisons",
        "updatedAt": T_MSFT_READY_MS,
    }
    assert first_page.evaluate("() => location.search + location.hash") == "?ticker=MSFT#comparisons"

    first_page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    assert first_page.locator("#hub-continue").is_visible()
    assert first_page.locator("#hub-continue-label").inner_text().strip() == "SethiStock · MSFT · Comparisons"
    assert first_page.locator("#hub-continue-link").get_attribute("href") == "sethistock.html?ticker=MSFT#comparisons"
    assert not first_router.blocked_external, f"Unexpected external requests: {first_router.blocked_external}"
    assert not first_errors, f"First-visit errors on {label}: {first_errors}"
    first_ctx.close()

    # 6. Blocked localStorage: zero errors from sethiway-history.js; URL sync after MSFT still works.
    storage_ctx = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
    storage_page = storage_ctx.new_page()
    storage_errors: list[str] = []
    storage_page.on("pageerror", lambda err: storage_errors.append(f"{err}\n{getattr(err, 'stack', '') or ''}"))
    storage_page.add_init_script(CLOCK_INIT_JS)
    storage_page.add_init_script(
        """
        const blocked = () => { throw new DOMException('Storage blocked for SW-23 test', 'SecurityError'); };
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
    storage_page.goto(f"{base_url}/sethistock.html?ticker=FAILCO#comparisons", wait_until="domcontentloaded")
    storage_page.wait_for_function(
        "() => !document.getElementById('error-message').classList.contains('hidden')",
        timeout=10000,
    )
    wait_for_search_settled(storage_page)
    storage_page.evaluate("() => { location.hash = '#key-metrics'; }")
    submit_ticker(storage_page, "MSFT", via_keyboard=True)
    wait_for_analysis_ready(storage_page, "MSFT")
    assert storage_page.evaluate("() => location.search + location.hash") == "?ticker=MSFT#key-metrics"
    storage_page.wait_for_timeout(1200)

    history_errors = [err for err in storage_errors if "sethiway-history.js" in err]
    assert not history_errors, f"sethiway-history.js threw with blocked storage: {history_errors}"
    unexpected_errors = [err for err in storage_errors if "Storage blocked for SW-23 test" not in err]
    assert not unexpected_errors, f"Unexpected errors with blocked storage: {unexpected_errors}"
    known_telemetry_errors = [err for err in storage_errors if "Storage blocked for SW-23 test" in err]
    storage_page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    assert not storage_page.locator("#hub-continue").is_visible()
    assert not storage_router.blocked_external, f"Unexpected external requests: {storage_router.blocked_external}"
    storage_ctx.close()

    # 7. Other SethiWay tools keep immediate destination saving.
    tools_ctx = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
    tools_page = tools_ctx.new_page()
    tools_page.add_init_script(CLOCK_INIT_JS)
    tools_router = FixtureRouter(base_fixture)
    tools_page.route("**/*", tools_router.handle)
    tools_errors: list[str] = []
    tools_page.on("pageerror", lambda err: tools_errors.append(f"{err}\n{getattr(err, 'stack', '') or ''}"))
    for path_and_hash, expected_label in [
        ("sethimacro.html#inflation-rates", "SethiMacro · Inflation & Rates"),
        ("sethiportfolio.html#exposure", "SethiPortfolio · Exposure Map"),
        ("sethiquant.html#section-var", "SethiQuant · Market Risk Lab"),
    ]:
        tools_page.goto(f"{base_url}/{path_and_hash}", wait_until="domcontentloaded")
        tools_page.wait_for_function(
            "([key, expected]) => JSON.parse(localStorage.getItem(key) || 'null')?.href === expected",
            arg=[STORAGE_KEY, path_and_hash],
            timeout=5000,
        )
        assert json.loads(read_raw_destination(tools_page) or "{}") == {
            "href": path_and_hash,
            "label": expected_label,
            "updatedAt": T_RETURN_DAY6_MS,
        }
        if path_and_hash.startswith("sethimacro.html"):
            tools_page.evaluate(f"() => {{ window.__sw23NowMs = {T_MSFT_READY_MS}; location.hash = '#currencies'; }}")
            tools_page.wait_for_function(
                "([key, expected]) => JSON.parse(localStorage.getItem(key) || 'null')?.href === expected",
                arg=[STORAGE_KEY, "sethimacro.html#currencies"],
                timeout=5000,
            )
            assert json.loads(read_raw_destination(tools_page) or "{}") == {
                "href": "sethimacro.html#currencies",
                "label": "SethiMacro · Currencies",
                "updatedAt": T_MSFT_READY_MS,
            }
            tools_page.evaluate(f"() => {{ window.__sw23NowMs = {T_RETURN_DAY6_MS}; }}")
    tools_page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
    assert tools_page.locator("#hub-continue").is_visible()
    assert tools_page.locator("#hub-continue-label").inner_text().strip() == "SethiQuant · Market Risk Lab"
    assert not [err for err in tools_errors if "sethiway-history.js" in err], tools_errors
    assert not tools_router.blocked_external, f"Unexpected external requests: {tools_router.blocked_external}"
    tools_ctx.close()

    print(
        f"PASS {label} ({vp['width']}x{vp['height']}): AAPL preserved across FAILCO/FAILSNAP/return-fail, "
        f"first-fail no shortcut, MSFT saves fragment+time, late NVDA ignored, "
        f"blocked storage (pre-existing sethistock.html telemetry SecurityErrors: {len(known_telemetry_errors)}), "
        f"other tools intact."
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
    print("SW-23 Playwright verification passed (2 / 2 viewports).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
