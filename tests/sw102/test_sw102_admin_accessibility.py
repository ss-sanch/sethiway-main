"""Offline Playwright accessibility regression suite for SW-102 (admin.html).

Run from the repository root:
    python3 tests/sw102/test_sw102_admin_accessibility.py /usr/bin/google-chrome
Uses local admin.html and synthetic fixtures only; blocks all external network requests.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ADMIN_HTML_PATH = ROOT / "admin.html"
APPEARANCE_CSS_PATH = ROOT / "appearance.css"

MACRO_URL = "https://sethimacro.sethiway.com/api/pillar-jobs"
MARKETS_URL = "https://sethistock-api.onrender.com/openapi.json"
TELEMETRY_URL = "https://sethistock-api.onrender.com/api/admin/telemetry"

TAILWIND_OFFLINE_STUB = """
(() => {
  const style = document.createElement('style');
  style.textContent = `
    *, *::before, *::after { box-sizing: border-box; }
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #f9fafb; color: #111827; }
    .hidden { display: none !important; }
    .flex { display: flex; }
    .inline-flex { display: inline-flex; }
    .flex-col { flex-direction: column; }
    .flex-wrap { flex-wrap: wrap; }
    .flex-grow { flex-grow: 1; }
    .grid { display: grid; }
    .items-start { align-items: flex-start; }
    .items-end { align-items: flex-end; }
    .items-center { align-items: center; }
    .items-stretch { align-items: stretch; }
    .justify-between { justify-content: space-between; }
    .justify-center { justify-content: center; }
    .gap-2 { gap: 0.5rem; }
    .gap-3 { gap: 0.75rem; }
    .gap-4 { gap: 1rem; }
    .gap-6 { gap: 1.5rem; }
    .gap-8 { gap: 2rem; }
    .gap-x-5 { column-gap: 1.25rem; }
    .gap-y-2 { row-gap: 0.5rem; }
    .w-full { width: 100%; }
    .w-4 { width: 1rem; }
    .h-4 { height: 1rem; }
    .w-8 { width: 2rem; }
    .h-8 { height: 2rem; }
    .w-10 { width: 2.5rem; }
    .h-10 { height: 2.5rem; }
    .w-16 { width: 4rem; }
    .h-16 { height: 4rem; }
    .w-2 { width: 0.5rem; }
    .h-2 { height: 0.5rem; }
    .min-h-screen { min-height: 100vh; }
    .max-w-\\\\[1760px\\\\] { max-width: 1760px; }
    .min-w-\\\\[940px\\\\] { min-width: 940px; }
    .min-w-\\\\[520px\\\\] { min-width: 520px; }
    .min-w-\\\\[450px\\\\] { min-width: 450px; }
    .min-w-\\\\[390px\\\\] { min-width: 390px; }
    .max-h-\\\\[420px\\\\] { max-height: 420px; }
    .mx-auto { margin-left: auto; margin-right: auto; }
    .mb-2 { margin-bottom: 0.5rem; }
    .mb-4 { margin-bottom: 1rem; }
    .mb-5 { margin-bottom: 1.25rem; }
    .mb-6 { margin-bottom: 1.5rem; }
    .mb-8 { margin-bottom: 2rem; }
    .mt-0\\\\.5 { margin-top: 0.125rem; }
    .mt-1 { margin-top: 0.25rem; }
    .mt-2 { margin-top: 0.5rem; }
    .mt-3 { margin-top: 0.75rem; }
    .mt-4 { margin-top: 1rem; }
    .mt-10 { margin-top: 2.5rem; }
    .p-4 { padding: 1rem; }
    .p-5 { padding: 1.25rem; }
    .p-6 { padding: 1.5rem; }
    .px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
    .px-4 { padding-left: 1rem; padding-right: 1rem; }
    .px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
    .py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
    .py-2\\\\.5 { padding-top: 0.625rem; padding-bottom: 0.625rem; }
    .py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
    .pb-2 { padding-bottom: 0.5rem; }
    .pb-3 { padding-bottom: 0.75rem; }
    .pb-4 { padding-bottom: 1rem; }
    .rounded-lg { border-radius: 0.5rem; }
    .rounded-xl { border-radius: 0.75rem; }
    .rounded-2xl { border-radius: 1rem; }
    .rounded-full { border-radius: 9999px; }
    .border { border-width: 1px; border-style: solid; border-color: #e5e7eb; }
    .border-b { border-bottom-width: 1px; border-bottom-style: solid; border-bottom-color: #e5e7eb; }
    .bg-white { background-color: #ffffff; }
    .bg-gray-50 { background-color: #f9fafb; }
    .bg-gray-900 { background-color: #111827; }
    .bg-blue-50 { background-color: #eff6ff; }
    .bg-blue-600 { background-color: #2563eb; }
    .bg-red-50 { background-color: #fef2f2; }
    .text-white { color: #ffffff; }
    .text-gray-900 { color: #111827; }
    .text-blue-700 { color: #1d4ed8; }
    .text-red-700 { color: #b91c1c; }
    .overflow-x-auto { overflow-x: auto; }
    .overflow-y-auto { overflow-y: auto; }
    .overflow-hidden { overflow: hidden; }
    .grid-cols-1 { grid-template-columns: repeat(1, minmax(0, 1fr)); }
    .grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    @media (min-width: 640px) {
      .sm\\\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media (min-width: 768px) {
      .md\\\\:flex-row { flex-direction: row; }
      .md\\\\:items-end { align-items: flex-end; }
      .md\\\\:p-6 { padding: 1.5rem; }
      .md\\\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
    }
    @media (min-width: 1024px) {
      .lg\\\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .lg\\\\:col-span-2 { grid-column: span 2 / span 2; }
      .lg\\\\:flex-row { flex-direction: row; }
      .lg\\\\:items-center { align-items: center; }
    }
    @media (min-width: 1280px) {
      .xl\\\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .xl\\\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .xl\\\\:col-span-2 { grid-column: span 2 / span 2; }
      .xl\\\\:grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
    }
  `;
  document.head.appendChild(style);
})();
"""

SYNTHETIC_METRICS = {
    "verified_members": 18,
    "active_members": 7,
    "recorded_browsers": 64,
    "recent_signups": [
        {"email": "alex.taylor@synthetic.test", "status": "verified"},
        {"email": "priya.patel@synthetic.test", "status": "pending"},
    ],
}

SYNTHETIC_TELEMETRY = {
    "total_events": 124,
    "top_tickers": [
        {"ticker": "MSFT", "count": 40},
        {"ticker": "AAPL", "count": 28},
    ],
    "project_breakdown": {"SethiStock": 72, "SethiMacro": 30, "SethiPortfolio": 22},
    "load_performance": {
        "samples": 12,
        "avg_quote_ms": 220,
        "avg_full_ms": 840,
        "p95_full_ms": 1450,
        "timeout_rate_pct": 0.0,
        "avg_cold_full_ms": 1200,
        "avg_cached_full_ms": 410,
        "avg_server_wake_ms": 480,
        "server_cold_rate_pct": 8.3,
        "avg_snapshot_ms": 160,
        "snapshot_hit_rate_pct": 75.0,
    },
    "recent_stock_loads": [
        {
            "created_at": "2027-01-01T12:00:00Z",
            "ticker": "MSFT",
            "snapshot_hit": True,
            "snapshot_ms": 150,
            "quote_ms": 210,
            "full_ms": 790,
            "backend_ms": 310,
            "server_state": "warm",
            "server_wake_ms": 0,
            "cache_hit": True,
            "status": "full",
        }
    ] * 8,
    "ticker_loads": [
        {"ticker": "MSFT", "loads": 8, "avg_quote_ms": 210, "avg_full_ms": 790},
        {"ticker": "AAPL", "loads": 4, "avg_quote_ms": 240, "avg_full_ms": 940},
    ],
    "recent_logs": [
        {
            "created_at": "2027-01-01T12:01:00Z",
            "project": "SethiStock",
            "action": "search",
            "ticker": "MSFT",
        }
    ],
    "markowitz_logs": [
        {
            "timestamp": "2027-01-01T12:02:00Z",
            "searched_assets": "MSFT, AAPL",
            "max_sharpe_ratio": 1.42,
            "expected_return": 12.4,
            "volatility": 16.2,
            "optimal_weights": {"MSFT": 60, "AAPL": 40},
        }
    ],
}


def make_members_stub(mode: str = "owner") -> str:
    metrics_json = json.dumps(SYNTHETIC_METRICS)
    if mode == "guest":
        return """
        (() => {
            window.SethiWayMembers = {
                hasStoredSession: () => false,
                session: null,
                connect: async () => ({ auth: { signOut: async () => ({ error: null }) }, rpc: async () => ({ data: null, error: null }) })
            };
        })();
        """
    if mode == "non_owner":
        return """
        (() => {
            window.SethiWayMembers = {
                hasStoredSession: () => true,
                session: { user: { id: 'member-1' }, access_token: 'synthetic-member-token' },
                connect: async () => ({
                    auth: { signOut: async () => ({ error: null }) },
                    rpc: async () => ({ data: null, error: { code: '42501', message: 'Forbidden' } })
                })
            };
        })();
        """
    if mode == "signout_fail":
        return f"""
        (() => {{
            window.SethiWayMembers = {{
                hasStoredSession: () => true,
                session: {{ user: {{ id: 'owner-1' }}, access_token: 'synthetic-owner-token' }},
                connect: async () => ({{
                    auth: {{ signOut: async () => ({{ error: new Error('Sign out failed') }}) }},
                    rpc: async () => ({{ data: {metrics_json}, error: null }})
                }})
            }};
        }})();
        """
    return f"""
    (() => {{
        window.__sw102AuthHeaders = [];
        window.SethiWayMembers = {{
            hasStoredSession: () => true,
            session: {{ user: {{ id: 'owner-1' }}, access_token: 'synthetic-owner-token' }},
            connect: async () => ({{
                auth: {{ signOut: async () => ({{ error: null }}) }},
                rpc: async (fn) => fn === 'sethiway_owner_metrics'
                    ? {{ data: {metrics_json}, error: null }}
                    : {{ data: null, error: null }}
            }})
        }};
    }})();
    """


def open_admin_page(
    browser,
    *,
    width: int,
    height: int,
    color_scheme: str,
    member_mode: str = "owner",
    telemetry_status: int = 200,
    macro_status: int = 200,
    markets_status: int = 200,
    health_delay_ms: int = 0,
    inject_dark_theme_css: bool = False,
):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        color_scheme=color_scheme,
    )
    page = context.new_page()
    page.set_default_timeout(5000)
    page_errors = []
    console_errors = []
    unexpected_external = []
    telemetry_headers = []

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

    admin_html = ADMIN_HTML_PATH.read_text(encoding="utf-8")
    appearance_css = APPEARANCE_CSS_PATH.read_text(encoding="utf-8") if inject_dark_theme_css else ""

    def route_handler(route):
        url = route.request.url
        parsed = urlsplit(url)
        if parsed.netloc == "offline.test" and parsed.path == "/admin.html":
            body = admin_html
            if inject_dark_theme_css:
                body = body.replace('<html lang="en">', '<html lang="en" data-theme="dark">', 1)
                body = body.replace("</head>", f"<style>{appearance_css}</style></head>", 1)
            return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=body)
        if parsed.netloc == "offline.test" and parsed.path == "/sethiway-members.js":
            return route.fulfill(status=200, content_type="application/javascript", body=make_members_stub(member_mode))
        if parsed.netloc == "cdn.tailwindcss.com":
            return route.fulfill(status=200, content_type="application/javascript", body=TAILWIND_OFFLINE_STUB)
        if parsed.netloc == "cdn.plot.ly":
            return route.fulfill(
                status=200,
                content_type="application/javascript",
                body="window.Plotly = { newPlot: (id) => { const el = document.getElementById(id); if (el) el.data = [{}]; return Promise.resolve(); }, Plots: { resize: () => {} } };",
            )
        if url == TELEMETRY_URL:
            telemetry_headers.append(dict(route.request.headers))
            if telemetry_status == 200:
                return route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps(SYNTHETIC_TELEMETRY),
                )
            return route.fulfill(status=telemetry_status, content_type="application/json", body='{"error":"unavailable"}')
        if url == MACRO_URL:
            if health_delay_ms:
                page.wait_for_timeout(health_delay_ms)
            return route.fulfill(status=macro_status, content_type="application/json", body="{}")
        if url == MARKETS_URL:
            if health_delay_ms:
                page.wait_for_timeout(health_delay_ms)
            return route.fulfill(status=markets_status, content_type="application/json", body="{}")

        unexpected_external.append(url)
        return route.abort()

    page.route("**/*", route_handler)
    page.goto("https://offline.test/admin.html", wait_until="domcontentloaded")
    return context, page, {
        "page_errors": page_errors,
        "console_errors": console_errors,
        "unexpected_external": unexpected_external,
        "telemetry_headers": telemetry_headers,
    }


def check_focus_ring(page, selector_or_locator, label: str, expected_outline_rgb: str | None = None):
    locator = page.locator(selector_or_locator) if isinstance(selector_or_locator, str) else selector_or_locator
    locator.focus()
    styles = locator.evaluate(
        """(el) => {
            const cs = getComputedStyle(el);
            return {
                activeTag: document.activeElement?.tagName,
                activeId: document.activeElement?.id || null,
                matchesFocusVisible: el.matches(':focus-visible'),
                outlineStyle: cs.outlineStyle,
                outlineWidth: parseFloat(cs.outlineWidth) || 0,
                outlineColor: cs.outlineColor,
                boxShadow: cs.boxShadow,
            };
        }"""
    )
    assert styles["activeTag"] is not None, f"Element failed to receive focus: {label}"
    assert styles["matchesFocusVisible"], f"Expected :focus-visible to match on {label}: {styles}"
    assert styles["outlineStyle"] != "none" and styles["outlineWidth"] >= 2.0, (
        f"Missing visible focus outline on {label}: {styles}"
    )
    if expected_outline_rgb:
        assert styles["outlineColor"] == expected_outline_rgb, (
            f"Unexpected focus outline colour on {label}: {styles}"
        )


def test_viewport_and_theme(browser, width: int, height: int, color_scheme: str, inject_dark_theme_css: bool = False):
    context, page, meta = open_admin_page(
        browser,
        width=width,
        height=height,
        color_scheme=color_scheme,
        inject_dark_theme_css=inject_dark_theme_css,
    )
    try:
        page.locator("#admin-telemetry:not(.hidden)").wait_for()
        page.wait_for_function("document.getElementById('service-macro-label').textContent === 'Operational'")

        # 1. Semantic landmarks, labels, and zero unlabelled form fields
        audit = page.evaluate(
            """() => {
                const unlabelledControls = [];
                document.querySelectorAll('input, select, textarea').forEach(el => {
                    const id = el.id;
                    const hasLabel = (id && document.querySelector(`label[for="${id}"]`))
                        || el.closest('label')
                        || el.getAttribute('aria-label')
                        || el.getAttribute('aria-labelledby');
                    if (!hasLabel) unlabelledControls.push(el.outerHTML);
                });
                const buttonsWithoutTypeOrName = [];
                document.querySelectorAll('button').forEach(btn => {
                    const name = (btn.getAttribute('aria-label') || btn.textContent || '').trim();
                    if (btn.getAttribute('type') !== 'button' || !name) {
                        buttonsWithoutTypeOrName.push(btn.outerHTML);
                    }
                });
                const svgsExposed = [...document.querySelectorAll('svg')]
                    .filter(svg => svg.getAttribute('aria-hidden') !== 'true');
                const tablesMissingLabel = [...document.querySelectorAll('table')]
                    .filter(tbl => !tbl.getAttribute('aria-label') && !tbl.getAttribute('aria-labelledby'));
                const thMissingScope = [...document.querySelectorAll('th')]
                    .filter(th => th.getAttribute('scope') !== 'col' && th.getAttribute('scope') !== 'row');
                const scrollRegions = [...document.querySelectorAll('div[role="region"][tabindex="0"]')];
                const horizontalOverflow = document.documentElement.scrollWidth > window.innerWidth;
                const liveEl = document.getElementById('admin-live-status');
                const skipLink = document.querySelector('.sw-skip-link');
                const skipRectBefore = skipLink.getBoundingClientRect();
                return {
                    hasHeader: !!document.querySelector('#dashboard-screen > header'),
                    hasMain: !!document.querySelector('#dashboard-screen > main#main-content'),
                    hasNav: !!document.querySelector('nav[aria-label="Admin sections"]'),
                    unlabelledControls,
                    buttonsWithoutTypeOrName,
                    svgsExposedCount: svgsExposed.length,
                    tablesMissingLabelCount: tablesMissingLabel.length,
                    thMissingScopeCount: thMissingScope.length,
                    scrollRegionsCount: scrollRegions.length,
                    horizontalOverflow,
                    liveRole: liveEl?.getAttribute('role'),
                    livePolite: liveEl?.getAttribute('aria-live'),
                    liveAtomic: liveEl?.getAttribute('aria-atomic'),
                    liveText: (liveEl?.textContent || '').trim(),
                    skipLinkOffscreenBeforeFocus: skipRectBefore.right <= 0,
                    recheckLabel: document.getElementById('service-health-recheck').getAttribute('aria-label'),
                    lockLabel: document.getElementById('lock-vault-btn').getAttribute('aria-label'),
                };
            }"""
        )
        assert audit["hasHeader"] and audit["hasMain"] and audit["hasNav"], audit
        assert audit["unlabelledControls"] == [], audit["unlabelledControls"]
        assert audit["buttonsWithoutTypeOrName"] == [], audit["buttonsWithoutTypeOrName"]
        assert audit["svgsExposedCount"] == 0, audit
        assert audit["tablesMissingLabelCount"] == 0, audit
        assert audit["thMissingScopeCount"] == 0, audit
        assert audit["scrollRegionsCount"] == 4, audit
        assert not audit["horizontalOverflow"], f"Horizontal overflow at {width}px ({color_scheme})"
        assert audit["liveRole"] == "status" and audit["livePolite"] == "polite" and audit["liveAtomic"] == "true", audit
        assert audit["liveText"] == "Dashboard data loaded.", audit
        assert audit["skipLinkOffscreenBeforeFocus"], audit
        assert audit["recheckLabel"] == "Recheck service health", audit
        assert audit["lockLabel"] == "Lock Vault and sign out", audit
        assert meta["telemetry_headers"][0].get("authorization") == "Bearer synthetic-owner-token"

        # 2. Keyboard Tab from start -> skip link becomes visible and has focus outline
        page.keyboard.press("Tab")
        skip_state = page.evaluate(
            """() => {
                const el = document.activeElement;
                const rect = el.getBoundingClientRect();
                const cs = getComputedStyle(el);
                return {
                    cls: el.className,
                    inViewport: rect.left >= 0 && rect.right <= window.innerWidth && rect.top >= 0,
                    outlineWidth: parseFloat(cs.outlineWidth) || 0,
                    outlineStyle: cs.outlineStyle,
                    outlineColor: cs.outlineColor,
                };
            }"""
        )
        assert "sw-skip-link" in skip_state["cls"] and skip_state["inViewport"], skip_state
        assert skip_state["outlineStyle"] != "none" and skip_state["outlineWidth"] >= 2.0, skip_state

        # Activate skip link with Enter -> moves focus to #main-content
        page.keyboard.press("Enter")
        assert page.evaluate("document.activeElement?.id") == "main-content"

        # 3. Keyboard activation of Diagnostics nav link -> opens <details> and focuses summary
        diag_nav = page.locator('nav[aria-label="Admin sections"] a[href="#diagnostics"]')
        check_focus_ring(page, diag_nav, f"diagnostics nav ({width}, {color_scheme})")
        page.keyboard.press("Enter")
        diag_state = page.evaluate(
            """() => ({
                open: document.getElementById('diagnostics').open,
                activeId: document.activeElement?.id,
                outlineWidth: parseFloat(getComputedStyle(document.activeElement).outlineWidth) || 0,
            })"""
        )
        assert diag_state["open"] is True and diag_state["activeId"] == "diagnostics-summary", diag_state

        # Verify keyboard scrollability of Recent Ticker Loads table region at narrow viewports
        loads_region = page.locator('div[role="region"][aria-labelledby="recent-loads-title"]')
        loads_region.scroll_into_view_if_needed()
        check_focus_ring(page, loads_region, f"recent loads region ({width}, {color_scheme})")
        if width <= 390:
            can_scroll_x = loads_region.evaluate("el => el.scrollWidth > el.clientWidth")
            assert can_scroll_x, f"Expected horizontal scroll region inside table wrapper at {width}px"
            page.keyboard.press("ArrowRight")
            page.wait_for_function("document.querySelector('div[aria-labelledby=\"recent-loads-title\"]').scrollLeft > 0")

        # 4. Check focus rings on action buttons in light and dark mode
        expected_rgb = "rgb(147, 197, 253)" if inject_dark_theme_css else "rgb(29, 78, 216)"
        for sel in ["#preview-member-link", "#refresh-btn", "#lock-vault-btn", "#service-health-recheck"]:
            check_focus_ring(page, sel, f"{sel} ({width}, {color_scheme}, dark_css={inject_dark_theme_css})", expected_rgb)

        assert meta["unexpected_external"] == [], meta["unexpected_external"]
        assert meta["page_errors"] == [], meta["page_errors"]
        assert meta["console_errors"] == [], meta["console_errors"]
    finally:
        context.close()


def test_status_announcements_and_focus_transitions(browser):
    # A. Access denied for guest and non-owner
    for mode, expected_msg in [
        ("guest", "Sign in with the SethiWay owner account."),
        ("non_owner", "This dashboard is available to the site owner only."),
    ]:
        context, page, meta = open_admin_page(browser, width=390, height=844, color_scheme="light", member_mode=mode)
        try:
            page.locator("#error-screen:not(.hidden)").wait_for()
            state = page.evaluate(
                """() => ({
                    titleTag: document.getElementById('error-title')?.tagName,
                    activeId: document.activeElement?.id,
                    msgRole: document.getElementById('admin-access-message')?.getAttribute('role'),
                    msgText: document.getElementById('admin-access-message')?.textContent,
                    liveText: document.getElementById('admin-live-status')?.textContent.trim(),
                    overflow: document.documentElement.scrollWidth > window.innerWidth,
                })"""
            )
            assert state["titleTag"] == "H1", state
            assert state["activeId"] == "error-title", state
            assert state["msgRole"] == "alert", state
            assert state["msgText"] == expected_msg, state
            assert state["liveText"] == expected_msg, state
            assert not state["overflow"], state
            page.keyboard.press("Tab")
            assert page.evaluate("document.activeElement?.getAttribute('href')") == "account.html?view=owner"
            page.keyboard.press("Tab")
            assert page.evaluate("document.activeElement?.getAttribute('href')") == "index.html"
            assert meta["page_errors"] == []
        finally:
            context.close()

    # B. Refresh focus restoration + Service Health Recheck announcement + partial failure
    context, page, meta = open_admin_page(
        browser,
        width=1440,
        height=900,
        color_scheme="dark",
        macro_status=200,
        markets_status=503,
        health_delay_ms=120,
    )
    try:
        page.locator("#admin-telemetry:not(.hidden)").wait_for()
        page.wait_for_function("document.getElementById('service-markets-label').textContent === 'Unavailable'")

        # Trigger refresh via keyboard on #refresh-btn
        refresh_btn = page.locator("#refresh-btn")
        refresh_btn.focus()
        page.keyboard.press("Enter")
        page.wait_for_function(
            "document.getElementById('admin-live-status').textContent.trim() === 'Dashboard data updated.'"
        )
        assert page.evaluate("document.activeElement?.id") == "refresh-btn"
        assert page.evaluate("document.getElementById('refresh-btn').getAttribute('aria-busy')") == "false"

        # Trigger service health recheck via keyboard on #service-health-recheck
        recheck_btn = page.locator("#service-health-recheck")
        recheck_btn.focus()
        page.keyboard.press("Enter")
        page.wait_for_function(
            "document.getElementById('admin-live-status').textContent.includes('Checking service health')"
        )
        assert page.evaluate("document.getElementById('service-health-recheck').getAttribute('aria-busy')") == "true"
        page.wait_for_function(
            "document.getElementById('admin-live-status').textContent.trim() === "
            "'Service health updated: SethiMacro Operational, Markets and portfolio Unavailable.'"
        )
        assert page.evaluate("document.activeElement?.id") == "service-health-recheck"
        assert page.evaluate("document.getElementById('service-health-recheck').getAttribute('aria-busy')") == "false"
        assert meta["page_errors"] == []
    finally:
        context.close()

    # C. Diagnostics unavailable for owner + hidden nav link announcement
    context, page, meta = open_admin_page(
        browser,
        width=390,
        height=844,
        color_scheme="light",
        telemetry_status=503,
    )
    try:
        page.locator("#admin-telemetry-status:not(.hidden)").wait_for()
        assert (
            page.evaluate("document.getElementById('admin-live-status').textContent.trim()")
            == "Service diagnostics are temporarily unavailable."
        )
        page.locator('nav[aria-label="Admin sections"] a[href="#diagnostics"]').focus()
        page.keyboard.press("Enter")
        assert (
            page.evaluate("document.getElementById('admin-live-status').textContent.trim()")
            == "Diagnostics section is currently unavailable."
        )
        assert meta["page_errors"] == []
    finally:
        context.close()

    # D. Sign-out failure still announces and focuses error heading
    context, page, meta = open_admin_page(
        browser,
        width=320,
        height=800,
        color_scheme="light",
        member_mode="signout_fail",
    )
    try:
        page.locator("#admin-telemetry:not(.hidden)").wait_for()
        page.locator("#lock-vault-btn").focus()
        page.keyboard.press("Enter")
        page.locator("#error-screen:not(.hidden)").wait_for()
        assert page.evaluate("document.activeElement?.id") == "error-title"
        assert (
            page.evaluate("document.getElementById('admin-live-status').textContent.trim()")
            == "Could not sign out. Please try again."
        )
        assert meta["page_errors"] == []
    finally:
        context.close()


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tests/sw102/test_sw102_admin_accessibility.py /path/to/chrome", file=sys.stderr)
        return 2
    chrome_path = sys.argv[1]
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome_path, args=["--no-sandbox"])
        try:
            for width, height in [(320, 800), (390, 844), (1440, 900)]:
                for scheme in ("light", "dark"):
                    test_viewport_and_theme(browser, width, height, scheme, inject_dark_theme_css=False)
                test_viewport_and_theme(browser, width, height, "dark", inject_dark_theme_css=True)
            test_status_announcements_and_focus_transitions(browser)
        finally:
            browser.close()
    print("SW-102 offline accessibility checks passed across 320px, 390px and 1440px in both themes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
