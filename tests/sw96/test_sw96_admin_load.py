"""Offline Playwright regression and reproduction suite for SW-96 (admin.html).

Reproduces overlapping and failed refreshes on admin.html using mocked owner
responses, synthetic telemetry, and intercepted service-health endpoints.

Usage:
    python3 tests/sw96/test_sw96_admin_load.py [/path/to/chromium] [--strict]

Default mode asserts passing invariants and verifies deterministic reproduction
of baseline minimal failing cases (exiting 0 when baseline findings match).
Pass --strict to fail with exit code 1 if any target invariant fails.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from playwright.sync_api import Page, Route, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ADMIN_URL = "https://sethiway.com/admin.html"

MEMBERS_MOCK_JS = r"""
(() => {
    'use strict';

    const state = window.__sw96MembersMock || (window.__sw96MembersMock = {
        storedSession: true,
        session: { user: { id: 'owner-1', email: 'owner@example.invalid' }, access_token: 'tok-owner-1' },
        connectQueue: [],
        rpcQueue: [],
        connectImpl: null,
        rpcImpl: null,
        connectCalls: 0,
        rpcCalls: []
    });

    function nextHandler(queue, defaultFn) {
        if (queue.length > 0) return queue.shift();
        return defaultFn;
    }

    const client = {
        rpc(fnName, args) {
            state.rpcCalls.push({ fnName, args, at: Date.now() });
            const handler = nextHandler(state.rpcQueue, state.rpcImpl);
            if (typeof handler === 'function') return handler(fnName, args);
            return Promise.resolve({
                data: {
                    verified_members: 12,
                    active_members: 7,
                    recorded_browsers: 145,
                    recent_signups: [
                        { email: 'alex.demo@example.invalid', status: 'Verified' }
                    ]
                },
                error: null
            });
        },
        auth: {
            async signOut() {
                state.session = null;
                state.storedSession = false;
                return { error: null };
            }
        }
    };

    window.SethiWayMembers = {
        hasStoredSession() {
            return Boolean(state.storedSession);
        },
        get session() {
            return state.session;
        },
        set session(next) {
            state.session = next;
        },
        connect() {
            state.connectCalls += 1;
            const handler = nextHandler(state.connectQueue, state.connectImpl);
            if (typeof handler === 'function') return handler(client);
            return Promise.resolve(client);
        },
        _client: client
    };

    window.__sw96EmitMemberChange = function (nextSession) {
        state.session = nextSession;
        state.storedSession = Boolean(nextSession);
        window.dispatchEvent(new Event('sethiway:member-change'));
    };
})();
"""

PLOTLY_STUB_JS = r"""
window.__sw96PlotlyCalls = [];
window.Plotly = {
    newPlot(target, data, layout, config) {
        const el = typeof target === 'string' ? document.getElementById(target) : target;
        if (el) el.data = data;
        window.__sw96PlotlyCalls.push({
            id: typeof target === 'string' ? target : target?.id,
            tickers: Array.isArray(data?.[0]?.x) ? data[0].x : [],
            counts: Array.isArray(data?.[0]?.y) ? data[0].y : []
        });
    },
    Plots: {
        resize() {}
    }
};
"""

TAILWIND_STUB_JS = r"""
(() => {
    const style = document.createElement('style');
    style.textContent = '.hidden { display: none !important; }';
    document.head.appendChild(style);
})();
"""


def make_telemetry_payload(
    *,
    total_events: int,
    top_ticker: str,
    samples: int = 10,
    avg_full_ms: float = 1250.0,
    created_at: str = "2026-12-31T10:00:00Z",
) -> dict[str, Any]:
    return {
        "total_events": total_events,
        "top_tickers": [{"ticker": top_ticker, "count": 25}],
        "project_breakdown": {"SethiStock": 60, "SethiPortfolio": 40},
        "load_performance": {
            "samples": samples,
            "avg_quote_ms": 210,
            "avg_full_ms": avg_full_ms,
            "p95_full_ms": avg_full_ms + 500,
            "timeout_rate_pct": 0.0,
            "avg_cold_full_ms": avg_full_ms + 300,
            "avg_cached_full_ms": 480,
            "avg_server_wake_ms": 900,
            "server_cold_rate_pct": 10.0,
            "avg_snapshot_ms": 95,
            "snapshot_hit_rate_pct": 75.0,
        },
        "recent_stock_loads": [
            {
                "created_at": created_at,
                "ticker": top_ticker,
                "snapshot_hit": True,
                "snapshot_ms": 95,
                "quote_ms": 210,
                "full_ms": avg_full_ms,
                "backend_ms": 620,
                "server_state": "warm",
                "server_wake_ms": 0,
                "cache_hit": True,
                "status": "full",
            }
        ],
        "ticker_loads": [
            {
                "ticker": top_ticker,
                "loads": samples,
                "avg_quote_ms": 210,
                "avg_full_ms": avg_full_ms,
            }
        ],
        "recent_logs": [
            {
                "created_at": created_at,
                "project": "SethiStock",
                "action": "search",
                "ticker": top_ticker,
            }
        ],
        "markowitz_logs": [
            {
                "timestamp": created_at,
                "searched_assets": f"{top_ticker}, MSFT",
                "max_sharpe_ratio": 1.42,
                "expected_return": 11.4,
                "volatility": 14.8,
                "optimal_weights": {top_ticker: 55, "MSFT": 45},
            }
        ],
    }


@dataclass
class DeferredRoute:
    route: Route
    spec: dict[str, Any]
    released: bool = False

    def release(self) -> None:
        if self.released:
            return
        self.released = True
        MockServer._fulfill_spec(self.route, self.spec)


class MockServer:
    """Non-blocking offline route controller for admin.html endpoints."""

    def __init__(self) -> None:
        self.telemetry_handler: Callable[[int], dict[str, Any]] | None = None
        self.macro_handler: Callable[[int], dict[str, Any]] | None = None
        self.markets_handler: Callable[[int], dict[str, Any]] | None = None
        self.telemetry_calls = 0
        self.macro_calls = 0
        self.markets_calls = 0
        self.blocked_external: list[str] = []
        self._hold_flags: dict[str, list[bool]] = {
            "telemetry": [],
            "macro": [],
            "markets": [],
        }
        self.held: dict[str, list[DeferredRoute]] = {
            "telemetry": [],
            "macro": [],
            "markets": [],
        }

    def hold_next(self, kind: str) -> None:
        self._hold_flags[kind].append(True)

    def _should_hold(self, kind: str) -> bool:
        q = self._hold_flags[kind]
        return bool(q.pop(0)) if q else False

    def handle(self, route: Route) -> None:
        url = route.request.url
        parsed = urlsplit(url)

        if url == ADMIN_URL:
            route.fulfill(
                status=200,
                content_type="text/html; charset=utf-8",
                body=(ROOT / "admin.html").read_text(encoding="utf-8"),
            )
            return

        if parsed.netloc == "sethiway.com" and parsed.path == "/sethiway-members.js":
            route.fulfill(
                status=200,
                content_type="application/javascript; charset=utf-8",
                body=MEMBERS_MOCK_JS,
            )
            return

        if parsed.netloc == "cdn.tailwindcss.com":
            route.fulfill(
                status=200,
                content_type="application/javascript; charset=utf-8",
                body=TAILWIND_STUB_JS,
            )
            return

        if parsed.netloc == "cdn.plot.ly":
            route.fulfill(
                status=200,
                content_type="application/javascript; charset=utf-8",
                body=PLOTLY_STUB_JS,
            )
            return

        if parsed.netloc == "sethistock-api.onrender.com" and parsed.path == "/api/admin/telemetry":
            self.telemetry_calls += 1
            call_num = self.telemetry_calls
            spec = (
                self.telemetry_handler(call_num)
                if self.telemetry_handler
                else {"status": 200, "json": make_telemetry_payload(total_events=100, top_ticker="MSFT")}
            )
            if self._should_hold("telemetry"):
                self.held["telemetry"].append(DeferredRoute(route=route, spec=spec))
            else:
                self._fulfill_spec(route, spec)
            return

        if parsed.netloc == "sethimacro.sethiway.com" and parsed.path == "/api/pillar-jobs":
            self.macro_calls += 1
            call_num = self.macro_calls
            spec = (
                self.macro_handler(call_num)
                if self.macro_handler
                else {"status": 200, "json": {"ok": True}}
            )
            if self._should_hold("macro"):
                self.held["macro"].append(DeferredRoute(route=route, spec=spec))
            else:
                self._fulfill_spec(route, spec)
            return

        if parsed.netloc == "sethistock-api.onrender.com" and parsed.path == "/openapi.json":
            self.markets_calls += 1
            call_num = self.markets_calls
            spec = (
                self.markets_handler(call_num)
                if self.markets_handler
                else {"status": 200, "json": {"openapi": "3.1.0"}}
            )
            if self._should_hold("markets"):
                self.held["markets"].append(DeferredRoute(route=route, spec=spec))
            else:
                self._fulfill_spec(route, spec)
            return

        self.blocked_external.append(url)
        route.abort()

    @staticmethod
    def _fulfill_spec(route: Route, spec: dict[str, Any]) -> None:
        if spec.get("abort"):
            route.abort()
            return
        headers = {"Access-Control-Allow-Origin": "*"}
        if "json" in spec:
            route.fulfill(
                status=spec.get("status", 200),
                content_type="application/json; charset=utf-8",
                headers=headers,
                body=json.dumps(spec["json"]),
            )
        else:
            route.fulfill(
                status=spec.get("status", 200),
                content_type="text/plain; charset=utf-8",
                headers=headers,
                body=spec.get("body", ""),
            )


def open_admin(
    page: Page,
    server: MockServer,
    *,
    init_script: str = "",
    viewport: dict[str, int] | None = None,
) -> list[str]:
    errors: list[str] = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_default_timeout(4000)
    if viewport:
        page.set_viewport_size(viewport)
    if init_script:
        page.add_init_script(init_script)
    page.route("**/*", server.handle)
    page.goto(ADMIN_URL, wait_until="domcontentloaded")
    return errors


def case_overlapping_telemetry_fetch(browser, findings: list[str]) -> None:
    """Case 1: Overlapping refreshDashboard() telemetry responses and late 503."""
    ctx = browser.new_context()
    page = ctx.new_page()
    server = MockServer()
    server.hold_next("telemetry")

    def telemetry_for(call_num: int) -> dict[str, Any]:
        if call_num == 1:
            return {"status": 200, "json": make_telemetry_payload(total_events=111, top_ticker="OLD1")}
        if call_num == 2:
            return {"status": 200, "json": make_telemetry_payload(total_events=888, top_ticker="NVDA")}
        if call_num == 3:
            return {"status": 503, "json": {"error": "stale outage"}}
        return {"status": 200, "json": make_telemetry_payload(total_events=999, top_ticker="AAPL")}

    server.telemetry_handler = telemetry_for
    errors = open_admin(page, server, viewport={"width": 1440, "height": 900})

    # Wait until call 1 has entered telemetry fetch (dashboard shown from owner RPC).
    page.wait_for_function("() => document.querySelector('#verified-members')?.textContent === '12'")
    page.wait_for_timeout(50)
    assert len(server.held["telemetry"]) == 1, "Expected telemetry call 1 to be held"
    # Trigger newer refresh (owner-2) while call 1 is held.
    page.evaluate(
        "() => window.__sw96EmitMemberChange({ user: { id: 'owner-2', email: 'owner2@example.invalid' }, access_token: 'tok-2' })"
    )
    page.wait_for_function("() => document.querySelector('#total-events')?.textContent === '888'")
    assert page.locator("#summary-ticker").inner_text() == "NVDA"
    assert page.locator("#refresh-btn").is_enabled()

    # Release stale call 1; newer NVDA / 888 results must survive.
    server.held["telemetry"][0].release()
    page.wait_for_timeout(120)
    assert page.locator("#total-events").inner_text() == "888", "Stale telemetry overwrote newer total_events"
    assert page.locator("#summary-ticker").inner_text() == "NVDA", "Stale telemetry overwrote newer ticker"
    assert page.locator("#admin-telemetry").is_visible()
    assert not page.locator("#admin-telemetry-status").is_visible()
    assert page.locator("#refresh-btn").is_enabled()

    # Repeat overlap where stale call 3 fails with 503 while newer call 4 succeeds.
    server.hold_next("telemetry")
    page.click("#refresh-btn")
    page.wait_for_function("() => document.querySelector('#refresh-btn')?.disabled === true")
    page.wait_for_timeout(50)
    assert len(server.held["telemetry"]) == 2, "Expected telemetry call 3 to be held"
    page.evaluate(
        "() => window.__sw96EmitMemberChange({ user: { id: 'owner-3', email: 'owner3@example.invalid' }, access_token: 'tok-3' })"
    )
    page.wait_for_function("() => document.querySelector('#total-events')?.textContent === '999'")
    server.held["telemetry"][1].release()
    page.wait_for_timeout(120)
    assert page.locator("#total-events").inner_text() == "999"
    assert page.locator("#summary-ticker").inner_text() == "AAPL"
    assert not page.locator("#admin-telemetry-status").is_visible()
    assert not server.blocked_external, f"Unexpected external URLs: {server.blocked_external}"
    assert not errors, f"Unexpected page errors: {errors}"
    ctx.close()
    print("PASS Case 1: Overlapping telemetry fetch discards late stale 200 and late 503")


def case_overlapping_owner_rpc(browser, findings: list[str]) -> None:
    """Case 2: Overlapping owner RPC resolves late with older metrics or 42501."""
    ctx = browser.new_context()
    page = ctx.new_page()
    server = MockServer()
    server.telemetry_handler = lambda n: {
        "status": 200,
        "json": make_telemetry_payload(total_events=500 + n, top_ticker="MSFT"),
    }
    init_js = """
    window.__sw96MembersMock = {
        storedSession: true,
        session: { user: { id: 'owner-1' }, access_token: 'tok-1' },
        connectQueue: [],
        rpcQueue: [
            () => new Promise(resolve => { window.__sw96ResolveRpc1 = resolve; }),
            () => Promise.resolve({
                data: {
                    verified_members: 84,
                    active_members: 29,
                    recorded_browsers: 300,
                    recent_signups: [{ email: 'newer.owner@example.invalid', status: 'Verified' }]
                },
                error: null
            })
        ],
        connectCalls: 0,
        rpcCalls: []
    };
    """
    errors = open_admin(page, server, init_script=init_js, viewport={"width": 1440, "height": 900})
    page.wait_for_function("() => typeof window.__sw96ResolveRpc1 === 'function'")

    # Trigger newer refresh while RPC #1 is pending.
    page.evaluate(
        "() => window.__sw96EmitMemberChange({ user: { id: 'owner-2' }, access_token: 'tok-2' })"
    )
    page.wait_for_function("() => document.querySelector('#verified-members')?.textContent === '84'")
    assert "newer.owner@example.invalid" in page.locator("#recent-members").inner_text()

    # Resolve stale RPC #1 with old data AND verify a second case with late 42501.
    page.evaluate(
        """() => window.__sw96ResolveRpc1({
            data: {
                verified_members: 5,
                active_members: 1,
                recorded_browsers: 10,
                recent_signups: [{ email: 'stale.owner@example.invalid', status: 'Pending' }]
            },
            error: null
        })"""
    )
    page.wait_for_timeout(120)
    assert page.locator("#verified-members").inner_text() == "84"
    assert "stale.owner@example.invalid" not in page.locator("#recent-members").inner_text()
    assert page.locator("#dashboard-screen").is_visible()

    # Also check late 42501 from an earlier RPC does not trigger Access Denied.
    page.evaluate(
        """() => {
            window.__sw96MembersMock.rpcQueue.push(
                () => new Promise(resolve => { window.__sw96ResolveRpc3 = resolve; }),
                () => Promise.resolve({
                    data: { verified_members: 91, active_members: 31, recorded_browsers: 320, recent_signups: [] },
                    error: null
                })
            );
            window.__sw96EmitMemberChange({ user: { id: 'owner-3' }, access_token: 'tok-3' });
        }"""
    )
    page.wait_for_function("() => typeof window.__sw96ResolveRpc3 === 'function'")
    page.evaluate("() => window.__sw96EmitMemberChange({ user: { id: 'owner-4' }, access_token: 'tok-4' })")
    page.wait_for_function("() => document.querySelector('#verified-members')?.textContent === '91'")
    page.evaluate("() => window.__sw96ResolveRpc3({ data: null, error: { code: '42501' } })")
    page.wait_for_timeout(120)
    assert page.locator("#dashboard-screen").is_visible()
    assert not page.locator("#error-screen").is_visible()
    assert page.locator("#verified-members").inner_text() == "91"
    assert not server.blocked_external, f"Unexpected external URLs: {server.blocked_external}"
    assert not errors, f"Unexpected page errors: {errors}"
    ctx.close()
    print("PASS Case 2: Overlapping owner RPC discards late metrics and late 42501")


def case_overlapping_connect(browser, findings: list[str]) -> None:
    """Case 3: Overlapping members.connect() resolves/rejects late after newer refresh."""
    ctx = browser.new_context()
    page = ctx.new_page()
    server = MockServer()
    server.telemetry_handler = lambda _n: {
        "status": 200,
        "json": make_telemetry_payload(total_events=444, top_ticker="V"),
    }
    init_js = """
    window.__sw96MembersMock = {
        storedSession: true,
        session: { user: { id: 'owner-1' }, access_token: 'tok-1' },
        connectQueue: [
            () => new Promise((_resolve, reject) => { window.__sw96RejectConnect1 = reject; })
        ],
        rpcQueue: [],
        connectCalls: 0,
        rpcCalls: []
    };
    """
    errors = open_admin(page, server, init_script=init_js, viewport={"width": 1440, "height": 900})
    page.wait_for_function("() => typeof window.__sw96RejectConnect1 === 'function'")

    page.evaluate("() => window.__sw96EmitMemberChange({ user: { id: 'owner-2' }, access_token: 'tok-2' })")
    page.wait_for_function("() => document.querySelector('#total-events')?.textContent === '444'")

    page.evaluate("() => window.__sw96RejectConnect1(new Error('late connect failure'))")
    page.wait_for_timeout(120)
    assert page.locator("#dashboard-screen").is_visible()
    assert not page.locator("#error-screen").is_visible()
    assert page.locator("#total-events").inner_text() == "444"
    assert page.locator("#refresh-btn").is_enabled()
    assert not server.blocked_external, f"Unexpected external URLs: {server.blocked_external}"
    assert not errors, f"Unexpected page errors: {errors}"
    ctx.close()
    print("PASS Case 3: Overlapping connect() discards late rejection")


def case_overlapping_service_health(browser, findings: list[str]) -> None:
    """Case 4 (MINIMAL FAILING CASE): Overlapping checkServiceHealth() overwrites newer Operational state with stale Unavailable."""
    ctx = browser.new_context()
    page = ctx.new_page()
    server = MockServer()
    server.telemetry_handler = lambda n: {
        "status": 200,
        "json": make_telemetry_payload(total_events=200 + n, top_ticker="MSFT"),
    }

    server.hold_next("macro")
    server.hold_next("markets")

    def macro_for(call_num: int) -> dict[str, Any]:
        return {"status": 503, "body": "down"} if call_num == 1 else {"status": 200, "json": {"ok": True}}

    def markets_for(call_num: int) -> dict[str, Any]:
        return {"status": 503, "body": "down"} if call_num == 1 else {"status": 200, "json": {"openapi": "3.1.0"}}

    server.macro_handler = macro_for
    server.markets_handler = markets_for

    errors = open_admin(page, server, viewport={"width": 1440, "height": 900})
    page.wait_for_function("() => document.querySelector('#total-events')?.textContent === '201'")
    # Refresh Data button is already re-enabled while checkServiceHealth() #1 is still in flight.
    page.wait_for_function("() => document.querySelector('#service-macro-label')?.textContent === 'Checking'")
    assert page.locator("#refresh-btn").is_enabled()
    assert len(server.held["macro"]) == 1 and len(server.held["markets"]) == 1

    # Trigger a second refresh while health check #1 is still pending and sessionStorage is empty.
    page.click("#refresh-btn")
    page.wait_for_function("() => document.querySelector('#total-events')?.textContent === '202'")
    page.wait_for_function("() => document.querySelector('#service-macro-label')?.textContent === 'Operational'")
    assert page.locator("#service-markets-label").inner_text() == "Operational"

    # Now release the stale check #1 pings (which return 503 Unavailable).
    server.held["macro"][0].release()
    server.held["markets"][0].release()
    page.wait_for_timeout(150)

    macro_after = page.locator("#service-macro-label").inner_text()
    markets_after = page.locator("#service-markets-label").inner_text()
    cached_after = page.evaluate("() => JSON.parse(sessionStorage.getItem('sethiwayAdminServiceHealth') || 'null')")
    assert not server.blocked_external, f"Unexpected external URLs: {server.blocked_external}"
    assert not errors, f"Unexpected page errors: {errors}"

    if macro_after == "Unavailable" and markets_after == "Unavailable":
        findings.append(
            "F1 (Overlapping Service Health overwrite): Clicking Refresh Data while initial checkServiceHealth() pings "
            "were pending let stale 503 responses overwrite newer Operational labels and sessionStorage cache."
        )
        print(
            "FINDING F1 reproduced: Late checkServiceHealth() #1 overwrote newer Operational results with "
            f"{macro_after}/{markets_after} (cache={cached_after['results'] if cached_after else None})"
        )
    else:
        assert macro_after == "Operational" and markets_after == "Operational"
        print("PASS Case 4: Service Health kept newer Operational results")
    ctx.close()


def case_telemetry_failure_retry_and_wipe(browser, findings: list[str]) -> None:
    """Case 5: Telemetry fetch 503/network error has Refresh Data retry path, but wipes prior data."""
    for width in (390, 1440):
        ctx = browser.new_context()
        page = ctx.new_page()
        server = MockServer()

        def telemetry_for(call_num: int) -> dict[str, Any]:
            if call_num == 1:
                return {"status": 200, "json": make_telemetry_payload(total_events=250, top_ticker="MSFT")}
            if call_num == 2:
                return {"status": 503, "body": "unavailable"}
            if call_num == 3:
                return {"abort": True}
            return {"status": 200, "json": make_telemetry_payload(total_events=260, top_ticker="AAPL")}

        server.telemetry_handler = telemetry_for
        errors = open_admin(page, server, viewport={"width": width, "height": 844})
        page.wait_for_function("() => document.querySelector('#total-events')?.textContent === '250'")
        assert page.locator("#admin-telemetry").is_visible()

        # Refresh fails with HTTP 503.
        page.click("#refresh-btn")
        page.wait_for_function("() => !document.querySelector('#admin-telemetry-status')?.classList.contains('hidden')")
        assert page.locator("#admin-telemetry-status").inner_text() == "Service diagnostics are temporarily unavailable."
        assert page.locator("#refresh-btn").is_enabled()

        wiped_events = page.locator("#total-events").inner_text()
        wiped_ticker = page.locator("#summary-ticker").inner_text()
        telemetry_hidden = not page.locator("#admin-telemetry").is_visible()
        if width == 1440 and wiped_events == "—" and wiped_ticker == "—" and telemetry_hidden:
            findings.append(
                "F2 (Failed refresh clears prior diagnostics): On a failed subsequent refresh, refreshDashboard() resets "
                "total-events and summary values to '—' and hides #admin-telemetry before the fetch instead of retaining "
                "last known-good telemetry."
            )
            print("FINDING F2 reproduced: Failed telemetry refresh cleared prior loaded totals to '—' and hid diagnostics")

        # Keyboard retry on #refresh-btn when fetch aborts (network error), then recovers on next Enter.
        page.locator("#refresh-btn").focus()
        page.keyboard.press("Enter")
        page.wait_for_function("() => document.querySelector('#refresh-btn')?.disabled === false")
        assert page.locator("#admin-telemetry-status").inner_text() == "Service diagnostics are temporarily unavailable."

        page.locator("#refresh-btn").focus()
        page.keyboard.press("Enter")
        page.wait_for_function("() => document.querySelector('#total-events')?.textContent === '260'")
        assert page.locator("#summary-ticker").inner_text() == "AAPL"
        assert page.locator("#admin-telemetry").is_visible()
        assert not page.locator("#admin-telemetry-status").is_visible()
        assert not server.blocked_external, f"Unexpected external URLs: {server.blocked_external}"
        assert not errors, f"Unexpected page errors at {width}px: {errors}"
        ctx.close()
    print("PASS Case 5: Failed telemetry refresh (503 + network abort) recovers via keyboard/click Refresh Data at 390px and 1440px")


def case_owner_rpc_and_connect_failures_no_retry(browser, findings: list[str]) -> None:
    """Case 6 & 7 (MINIMAL FAILING CASE): Transient owner RPC error or connect() failure shows #error-screen without retry."""
    for width in (320, 1440):
        # 6a: Transient sethiway_owner_metrics error ("Please try again.")
        ctx = browser.new_context()
        page = ctx.new_page()
        server = MockServer()
        init_rpc_fail = """
        window.__sw96MembersMock = {
            storedSession: true,
            session: { user: { id: 'owner-1' }, access_token: 'tok-1' },
            connectQueue: [],
            rpcQueue: [
                () => Promise.resolve({ data: null, error: { code: '500', message: 'Upstream timeout' } }),
                () => Promise.resolve({
                    data: { verified_members: 15, active_members: 8, recorded_browsers: 120, recent_signups: [] },
                    error: null
                })
            ],
            connectCalls: 0,
            rpcCalls: []
        };
        """
        errors = open_admin(page, server, init_script=init_rpc_fail, viewport={"width": width, "height": 844})
        page.wait_for_function("() => !document.querySelector('#error-screen')?.classList.contains('hidden')")
        msg = page.locator("#admin-access-message").inner_text()
        assert msg == "Owner access could not be checked. Please try again."
        retry_controls = page.locator("#error-screen button, #error-screen [data-retry]").count()
        refresh_visible = page.locator("#refresh-btn").is_visible()
        assert not server.blocked_external, f"Unexpected external URLs: {server.blocked_external}"
        assert not errors, f"Unexpected page errors: {errors}"
        if width == 320:
            if retry_controls == 0 and not refresh_visible:
                findings.append(
                    "F3 (Owner RPC error lacks retry control): Transient sethiway_owner_metrics error renders "
                    "'Owner access could not be checked. Please try again.' on #error-screen (heading 'Access Denied') "
                    "while hiding #refresh-btn and offering zero retry buttons."
                )
                print("FINDING F3 reproduced (320px/1440px): #error-screen says 'Please try again.' with 0 retry buttons")
            else:
                assert retry_controls > 0 or refresh_visible
        ctx.close()

        # 6b: members.connect() rejection
        ctx = browser.new_context()
        page = ctx.new_page()
        server = MockServer()
        init_connect_fail = """
        window.__sw96MembersMock = {
            storedSession: true,
            session: { user: { id: 'owner-1' }, access_token: 'tok-1' },
            connectQueue: [
                () => Promise.reject(new Error('The account service could not load. Refresh to retry.'))
            ],
            rpcQueue: [],
            connectCalls: 0,
            rpcCalls: []
        };
        """
        errors = open_admin(page, server, init_script=init_connect_fail, viewport={"width": width, "height": 844})
        page.wait_for_function("() => !document.querySelector('#error-screen')?.classList.contains('hidden')")
        retry_controls = page.locator("#error-screen button, #error-screen [data-retry]").count()
        assert not server.blocked_external, f"Unexpected external URLs: {server.blocked_external}"
        assert not errors, f"Unexpected page errors: {errors}"
        if width == 320:
            if retry_controls == 0:
                findings.append(
                    "F4 (connect() failure lacks in-page retry): Rejected members.connect() shows #error-screen "
                    "('Dashboard access could not be verified. Please sign in again.') with no in-page retry button."
                )
                print("FINDING F4 reproduced: members.connect() failure shows #error-screen with 0 retry buttons")
            else:
                assert retry_controls > 0
        ctx.close()


def case_service_health_failure_recheck_and_stale_cache(browser, findings: list[str]) -> None:
    """Case 8: Service Health failure recovers via Recheck, but Refresh Data reuses cached 'down' result."""
    ctx = browser.new_context()
    page = ctx.new_page()
    server = MockServer()
    server.telemetry_handler = lambda _n: {
        "status": 200,
        "json": make_telemetry_payload(total_events=300, top_ticker="NVDA"),
    }
    server.macro_handler = lambda call_num: {"status": 503, "body": "down"} if call_num == 1 else {"status": 200, "json": {"ok": True}}
    server.markets_handler = lambda call_num: {"abort": True} if call_num == 1 else {"status": 200, "json": {"openapi": "3.1.0"}}

    errors = open_admin(page, server, viewport={"width": 390, "height": 844})
    page.wait_for_function("() => document.querySelector('#service-macro-label')?.textContent === 'Unavailable'")
    assert page.locator("#service-markets-label").inner_text() == "Unavailable"

    # Clicking Refresh Data now calls checkServiceHealth(false), which reads cached 'down' from sessionStorage.
    macro_before = server.macro_calls
    markets_before = server.markets_calls
    page.click("#refresh-btn")
    page.wait_for_function("() => document.querySelector('#refresh-btn')?.disabled === false")
    page.wait_for_timeout(80)
    if server.macro_calls == macro_before and server.markets_calls == markets_before:
        findings.append(
            "F5 (Failed Service Health cached across Refresh Data): checkServiceHealth() stores failed ('down') results "
            "in sessionStorage for 5 minutes; clicking 'Refresh Data' reads the stale 'Unavailable' cache without re-pinging."
        )
        print("FINDING F5 reproduced: 'Refresh Data' kept cached 'Unavailable' Service Health without re-checking backends")

    # Dedicated Recheck button (keyboard Enter) passes force=true and recovers both services.
    recheck = page.locator("#service-health-recheck")
    assert recheck.is_enabled()
    recheck.focus()
    page.keyboard.press("Enter")
    page.wait_for_function("() => document.querySelector('#service-macro-label')?.textContent === 'Operational'")
    assert page.locator("#service-markets-label").inner_text() == "Operational"
    assert not server.blocked_external, f"Unexpected external URLs: {server.blocked_external}"
    assert not errors, f"Unexpected page errors: {errors}"
    ctx.close()
    print("PASS Case 8: Service Health failure recovers via keyboard Recheck")


def resolve_chromium(cli_path: str | None) -> str:
    if cli_path:
        return cli_path
    for candidate in ("/usr/bin/google-chrome", "chromium", "chromium-browser", "google-chrome"):
        found = shutil.which(candidate)
        if found:
            return found
    raise FileNotFoundError("No Chromium/Chrome executable found; pass path as first argument.")


def main() -> int:
    parser = argparse.ArgumentParser(description="SW-96 offline admin refresh & retry test suite")
    parser.add_argument("chromium", nargs="?", help="Path to Chromium/Chrome executable")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero if baseline admin.html defects (findings) are present",
    )
    args = parser.parse_args()
    chromium = resolve_chromium(args.chromium)

    findings: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium, args=["--no-sandbox"])
        try:
            case_overlapping_telemetry_fetch(browser, findings)
            case_overlapping_owner_rpc(browser, findings)
            case_overlapping_connect(browser, findings)
            case_overlapping_service_health(browser, findings)
            case_telemetry_failure_retry_and_wipe(browser, findings)
            case_owner_rpc_and_connect_failures_no_retry(browser, findings)
            case_service_health_failure_recheck_and_stale_cache(browser, findings)
        finally:
            browser.close()

    print(f"\nSummary: {len(findings)} baseline finding(s) reproduced.")
    for item in findings:
        print(f" - {item}")

    if args.strict and findings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
