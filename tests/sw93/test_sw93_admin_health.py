"""Offline Playwright regression suite for SW-93 (Service Health in admin.html)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
MACRO_URL = "https://sethimacro.sethiway.com/api/pillar-jobs"
MARKETS_URL = "https://sethistock-api.onrender.com/openapi.json"
TELEMETRY_URL = "https://sethistock-api.onrender.com/api/admin/telemetry"

STUB_MEMBERS_JS = """
(() => {
    let session = { user: { id: 'owner-1', email: 'owner@synthetic.test' }, access_token: 'synthetic-token' };
    window.SethiWayMembers = {
        hasStoredSession: () => true,
        get session() { return session; },
        connect: async () => ({
            auth: { signOut: async () => ({ error: null }) },
            rpc: async (fn) => {
                if (fn === 'sethiway_owner_metrics') {
                    return {
                        data: {
                            verified_members: 12,
                            active_members: 5,
                            recorded_browsers: 34,
                            recent_signups: [{ email: 'member@synthetic.test', status: 'verified' }]
                        },
                        error: null
                    };
                }
                return { data: null, error: null };
            }
        })
    };
})();
"""

STUB_PLOTLY_JS = """
window.Plotly = {
    newPlot: () => Promise.resolve(),
    Plots: { resize: () => {} }
};
"""

SYNTHETIC_TELEMETRY = {
    "total_events": 42,
    "top_tickers": [{"ticker": "MSFT", "count": 12}],
    "project_breakdown": {"SethiStock": 25, "SethiMacro": 17},
    "load_performance": {
        "samples": 8,
        "avg_quote_ms": 210,
        "avg_full_ms": 840,
        "p95_full_ms": 1450,
        "timeout_rate_pct": 0.0,
        "avg_cold_full_ms": 1200,
        "avg_cached_full_ms": 400,
        "avg_server_wake_ms": 500,
        "server_cold_rate_pct": 12.5,
        "avg_snapshot_ms": 180,
        "snapshot_hit_rate_pct": 75.0,
    },
    "recent_stock_loads": [],
    "ticker_loads": [],
    "recent_logs": [],
    "markowitz_logs": [],
}


def build_css_fallback() -> str:
    return """
    <style>
      .hidden { display: none !important; }
      .flex { display: flex; }
      .flex-wrap { flex-wrap: wrap; }
      .grid { display: grid; }
      .items-center { align-items: center; }
      .items-start { align-items: flex-start; }
      .justify-between { justify-content: space-between; }
      .gap-2 { gap: 0.5rem; }
      .gap-3 { gap: 0.75rem; }
      .p-4 { padding: 1rem; }
      .px-4 { padding-left: 1rem; padding-right: 1rem; }
      .py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
      .px-2\\.5 { padding-left: 0.625rem; padding-right: 0.625rem; }
      .py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; }
      .px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
      .py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
      .rounded-full { border-radius: 9999px; }
      .rounded-xl { border-radius: 0.75rem; }
      .rounded-2xl { border-radius: 1rem; }
      .rounded-lg { border-radius: 0.5rem; }
      .border { border-width: 1px; border-style: solid; }
      .h-2 { height: 0.5rem; }
      .w-2 { width: 0.5rem; }
      .min-w-0 { min-width: 0; }
      .shrink-0 { flex-shrink: 0; }
      .w-full { width: 100%; }
      * { box-sizing: border-box; }
    </style>
    """




def open_mocked_page(browser, admin_html, fetch_patch_js: str = ""):
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    page.set_default_timeout(5000)
    errors = []
    unexpected_urls = []
    page.on("pageerror", lambda err: errors.append(str(err)))

    if fetch_patch_js:
        page.add_init_script(fetch_patch_js)

    def handle_route(route):
        url = route.request.url
        if url == "https://offline.test/admin.html":
            route.fulfill(content_type="text/html", body=admin_html)
        elif url == "https://offline.test/sethiway-members.js":
            route.fulfill(content_type="application/javascript", body=STUB_MEMBERS_JS)
        elif url == "https://cdn.plot.ly/plotly-2.24.1.min.js":
            route.fulfill(content_type="application/javascript", body=STUB_PLOTLY_JS)
        elif url == TELEMETRY_URL:
            route.fulfill(content_type="application/json", body=json.dumps(SYNTHETIC_TELEMETRY))
        elif url in (MACRO_URL, MARKETS_URL):
            unexpected_urls.append(f"Unhandled route for {url}")
            route.abort()
        else:
            unexpected_urls.append(url)
            route.abort()

    page.route("**/*", handle_route)
    return context, page, errors, unexpected_urls


def install_controlled_fetch(page_script_mode: str = "manual") -> str:
    return """
    (() => {
        const realFetch = window.fetch.bind(window);
        window.__healthRequests = [];
        window.__pendingHealth = [];
        window.__autoHealth = null;
        window.fetch = (input, init = {}) => {
            const url = typeof input === 'string' ? input : input.url;
            if (url === 'https://sethimacro.sethiway.com/api/pillar-jobs' || url === 'https://sethistock-api.onrender.com/openapi.json') {
                const service = url.includes('sethimacro') ? 'macro' : 'markets';
                const entry = { id: window.__healthRequests.length + 1, service, url, aborted: false, settled: false };
                window.__healthRequests.push(entry);
                if (init.signal) {
                    if (init.signal.aborted) entry.aborted = true;
                    init.signal.addEventListener('abort', () => { entry.aborted = true; });
                }
                if (window.__autoHealth) {
                    const spec = window.__autoHealth[service];
                    if (spec && spec.delayMs) {
                        return new Promise((resolve, reject) => {
                            setTimeout(() => {
                                entry.settled = true;
                                if (spec.reject) reject(new Error(spec.reject));
                                else resolve(new Response('{}', { status: spec.status || 200 }));
                            }, spec.delayMs);
                        });
                    }
                    entry.settled = true;
                    if (spec && spec.reject) return Promise.reject(new Error(spec.reject));
                    return Promise.resolve(new Response('{}', { status: (spec && spec.status) || 200 }));
                }
                return new Promise((resolve, reject) => {
                    window.__pendingHealth.push({
                        ...entry,
                        resolveOk: (status = 200) => {
                            entry.settled = true;
                            resolve(new Response('{}', { status }));
                        },
                        rejectErr: (msg = 'network error') => {
                            entry.settled = true;
                            reject(new Error(msg));
                        }
                    });
                });
            }
            return realFetch(input, init);
        };
    })();
    """


def run_core_states_and_partial_failures(browser, admin_html):
    ctx, page, errors, unexpected = open_mocked_page(browser, admin_html, install_controlled_fetch())
    try:
        page.goto("https://offline.test/admin.html")
        page.wait_for_function("() => window.__healthRequests.length === 2")

        # 1. Waiting state while first request is pending
        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "waiting"
        assert page.locator("#service-markets-row").get_attribute("data-health-state") == "waiting"
        assert page.locator("#service-macro-label").inner_text() == "Waiting"
        assert page.locator("#service-markets-label").inner_text() == "Waiting"
        assert "No successful refresh yet" in page.locator("#service-health-updated").inner_text()
        assert page.locator("#service-health-recheck").get_attribute("aria-busy") == "true"

        # Verify only the two existing health endpoints were called
        requested_urls = page.evaluate("() => window.__healthRequests.map(r => r.url)")
        assert set(requested_urls) == {MACRO_URL, MARKETS_URL}

        # 2. Both succeed -> Healthy + Last successful refresh shown
        page.evaluate("() => { window.__pendingHealth.splice(0).forEach(p => p.resolveOk(200)); }")
        page.wait_for_function("() => document.getElementById('service-macro-row').dataset.healthState === 'healthy' && document.getElementById('service-markets-row').dataset.healthState === 'healthy'")
        assert page.locator("#service-macro-label").inner_text() == "Healthy"
        assert page.locator("#service-markets-label").inner_text() == "Healthy"
        first_success_text = page.locator("#service-health-updated").inner_text()
        assert first_success_text.startswith("Last successful refresh ")
        assert "All services healthy" in page.locator("#service-health-status").inner_text()
        assert page.locator("#service-health-recheck").get_attribute("aria-busy") == "false"

        # 3. Partial failure on Recheck -> macro healthy, markets preserved as Stale, last successful refresh preserved
        time.sleep(1.05)  # ensure distinct second in HH:MM:SS
        page.evaluate("() => { window.__autoHealth = { macro: { status: 200 }, markets: { status: 503 } }; }")
        page.click("#service-health-recheck")
        page.wait_for_function("() => window.__healthRequests.length === 4 && document.getElementById('service-health-recheck').getAttribute('aria-busy') === 'false'")

        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "healthy"
        assert page.locator("#service-macro-label").inner_text() == "Healthy"
        assert page.locator("#service-markets-row").get_attribute("data-health-state") == "stale"
        assert page.locator("#service-markets-label").inner_text() == "Stale"
        assert "Last healthy " in page.locator("#service-markets-meta").inner_text()
        assert "check failed" in page.locator("#service-markets-meta").inner_text()
        assert page.locator("#service-health-updated").inner_text() == first_success_text
        assert "Markets and portfolio failed" in page.locator("#service-health-status").inner_text()

        # 4. Full failure (network reject) -> both preserved as Stale, last successful refresh still preserved
        page.evaluate("() => { window.__autoHealth = { macro: { reject: 'offline' }, markets: { reject: 'timeout' } }; }")
        page.click("#service-health-recheck")
        page.wait_for_function("() => window.__healthRequests.length === 6 && document.getElementById('service-health-recheck').getAttribute('aria-busy') === 'false'")
        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "stale"
        assert page.locator("#service-markets-row").get_attribute("data-health-state") == "stale"
        assert page.locator("#service-health-updated").inner_text() == first_success_text
        assert "preserved last healthy result" in page.locator("#service-health-status").inner_text()

        # 5. Reload within 5 minutes -> uses sessionStorage cache with zero new health requests, preserves partial/stale state
        page.evaluate("() => { window.__autoHealth = null; }")
        page.reload()
        page.wait_for_function("() => document.getElementById('service-macro-row').dataset.healthState === 'stale'")
        assert page.evaluate("() => window.__healthRequests.length") == 0
        assert page.locator("#service-health-updated").inner_text() == first_success_text

        # 6. Keyboard Recheck recovery -> both recover to Healthy and update Last successful refresh
        time.sleep(1.05)
        page.evaluate("() => { window.__autoHealth = { macro: { status: 200 }, markets: { status: 200 } }; }")
        page.focus("#service-health-recheck")
        page.keyboard.press("Enter")
        page.wait_for_function("() => window.__healthRequests.length === 2 && document.getElementById('service-markets-row').dataset.healthState === 'healthy'")
        assert page.locator("#service-macro-label").inner_text() == "Healthy"
        assert page.locator("#service-markets-label").inner_text() == "Healthy"
        second_success_text = page.locator("#service-health-updated").inner_text()
        assert second_success_text.startswith("Last successful refresh ")
        assert second_success_text != first_success_text

        assert not errors, errors
        assert not unexpected, unexpected
        print("OK core states (waiting/healthy/stale), partial & full failure preservation, cache reuse and keyboard recovery")
    finally:
        ctx.close()


def run_initial_unavailable_and_stale_cache(browser, admin_html):
    # A. Initial partial and full failure without prior good results -> Unavailable
    ctx, page, errors, unexpected = open_mocked_page(browser, admin_html, install_controlled_fetch())
    try:
        page.add_init_script("window.__autoHealth = { macro: { status: 200 }, markets: { status: 500 } };")
        page.goto("https://offline.test/admin.html")
        page.wait_for_function("() => window.__healthRequests.length === 2 && document.getElementById('service-health-recheck').getAttribute('aria-busy') === 'false'")

        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "healthy"
        assert page.locator("#service-markets-row").get_attribute("data-health-state") == "unavailable"
        assert page.locator("#service-markets-label").inner_text() == "Unavailable"
        assert page.locator("#service-health-updated").inner_text() == "No full refresh yet"

        # Both fail from clean session -> both Unavailable, No successful refresh yet
        page.evaluate("() => { sessionStorage.clear(); }")
        ctx2, page2, errors2, unexpected2 = open_mocked_page(browser, admin_html, install_controlled_fetch())
        try:
            page2.add_init_script("window.__autoHealth = { macro: { reject: 'down' }, markets: { status: 503 } };")
            page2.goto("https://offline.test/admin.html")
            page2.wait_for_function("() => window.__healthRequests.length === 2 && document.getElementById('service-health-recheck').getAttribute('aria-busy') === 'false'")
            assert page2.locator("#service-macro-row").get_attribute("data-health-state") == "unavailable"
            assert page2.locator("#service-markets-row").get_attribute("data-health-state") == "unavailable"
            assert page2.locator("#service-health-updated").inner_text() == "No successful refresh yet"
            assert not errors2, errors2
            assert not unexpected2, unexpected2
        finally:
            ctx2.close()

        assert not errors, errors
        assert not unexpected, unexpected
    finally:
        ctx.close()

    # B. Expired cache (>= 5 min old) shows Stale while refreshing and preserves known good result if refresh fails
    ctx3, page3, errors3, unexpected3 = open_mocked_page(browser, admin_html, install_controlled_fetch())
    try:
        stale_ts = int((time.time() - 360) * 1000)
        seed_script = f"""
        sessionStorage.setItem('sethiwayAdminServiceHealth', JSON.stringify({{
            lastSuccessAt: {stale_ts},
            lastAttemptAt: {stale_ts},
            services: {{
                macro: {{ lastOutcome: 'up', lastSuccessAt: {stale_ts}, lastAttemptAt: {stale_ts} }},
                markets: {{ lastOutcome: 'up', lastSuccessAt: {stale_ts}, lastAttemptAt: {stale_ts} }}
            }}
        }}));
        """
        page3.add_init_script(seed_script)
        page3.goto("https://offline.test/admin.html")
        page3.wait_for_function("() => window.__healthRequests.length === 2")

        # While pending, stale cached good results are shown as Stale (never reset to Waiting!)
        assert page3.locator("#service-macro-row").get_attribute("data-health-state") == "stale"
        assert page3.locator("#service-markets-row").get_attribute("data-health-state") == "stale"
        assert page3.locator("#service-health-updated").inner_text().startswith("Last successful refresh ")

        # Refresh fails -> stays Stale with preserved Last successful refresh
        page3.evaluate("() => { window.__pendingHealth.splice(0).forEach(p => p.rejectErr('503')); }")
        page3.wait_for_function("() => document.getElementById('service-health-recheck').getAttribute('aria-busy') === 'false'")
        assert page3.locator("#service-macro-row").get_attribute("data-health-state") == "stale"
        assert page3.locator("#service-markets-row").get_attribute("data-health-state") == "stale"
        assert page3.locator("#service-health-updated").inner_text().startswith("Last successful refresh ")

        assert not errors3, errors3
        assert not unexpected3, unexpected3
        print("OK initial unavailable state and expired-cache stale preservation")
    finally:
        ctx3.close()


def run_rapid_clicks_and_late_responses(browser, admin_html):
    ctx, page, errors, unexpected = open_mocked_page(browser, admin_html, install_controlled_fetch())
    try:
        page.goto("https://offline.test/admin.html")
        page.wait_for_function("() => window.__pendingHealth.length === 2")

        # Hold initial check #1 (macro & markets), click Recheck 4 times rapidly!
        # Mock intentionally ignores abort when settling check #1 later to prove version guard also rejects late responses.
        for _ in range(4):
            page.click("#service-health-recheck")

        page.wait_for_function("() => window.__pendingHealth.length === 10")
        # Earlier 4 pairs (8 requests) must have been aborted via AbortSignal
        aborted_flags = page.evaluate("() => window.__healthRequests.slice(0, 8).map(r => r.aborted)")
        assert all(aborted_flags), f"Expected superseded requests to be aborted, got {aborted_flags}"
        assert page.evaluate("() => window.__healthRequests.slice(8, 10).some(r => r.aborted)") is False

        # Resolve latest check (#5, indices 8..9) as Healthy
        page.evaluate("() => { window.__pendingHealth.slice(8, 10).forEach(p => p.resolveOk(200)); }")
        page.wait_for_function("() => document.getElementById('service-health-recheck').getAttribute('aria-busy') === 'false'")
        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "healthy"
        assert page.locator("#service-markets-row").get_attribute("data-health-state") == "healthy"
        healthy_updated = page.locator("#service-health-updated").inner_text()

        # Now deliver late FAILURE responses from check #1 (indices 0..1) -> MUST NOT overwrite healthy state!
        page.evaluate("() => { window.__pendingHealth.slice(0, 2).forEach(p => p.resolveOk(503)); }")
        page.wait_for_timeout(50)
        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "healthy"
        assert page.locator("#service-markets-row").get_attribute("data-health-state") == "healthy"
        assert page.locator("#service-health-updated").inner_text() == healthy_updated

        # Reverse late-response check: start fresh session, hold check #1, trigger check #2 returning 503 (Unavailable),
        # then resolve check #1 late with 200 OK -> MUST NOT falsely mark Healthy!
        page.evaluate("() => { sessionStorage.clear(); window.__pendingHealth.length = 0; window.__healthRequests.length = 0; }")
        page.reload()
        page.wait_for_function("() => window.__pendingHealth.length === 2")
        page.click("#service-health-recheck")
        page.wait_for_function("() => window.__pendingHealth.length === 4")
        page.evaluate("() => { window.__pendingHealth.slice(2, 4).forEach(p => p.resolveOk(503)); }")
        page.wait_for_function("() => document.getElementById('service-health-recheck').getAttribute('aria-busy') === 'false'")
        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "unavailable"
        assert page.locator("#service-markets-row").get_attribute("data-health-state") == "unavailable"

        # Late 200 OK from check #1 arrives after check #2 failed
        page.evaluate("() => { window.__pendingHealth.slice(0, 2).forEach(p => p.resolveOk(200)); }")
        page.wait_for_timeout(50)
        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "unavailable"
        assert page.locator("#service-markets-row").get_attribute("data-health-state") == "unavailable"
        assert page.locator("#service-health-updated").inner_text() == "No successful refresh yet"

        assert not errors, errors
        assert not unexpected, unexpected
        print("OK rapid clicks, request aborting and bidirectional late-response protection")
    finally:
        ctx.close()


def run_blocked_storage_and_layout_checks(browser, admin_html):
    block_storage_js = """
    (() => {
        const deny = () => { throw new DOMException('Blocked', 'SecurityError'); };
        Object.defineProperty(window, 'sessionStorage', {
            get() { return { getItem: deny, setItem: deny, removeItem: deny, clear: deny }; }
        });
    })();
    """
    ctx, page, errors, unexpected = open_mocked_page(
        browser, admin_html, install_controlled_fetch() + "\n" + block_storage_js
    )
    try:
        page.add_init_script("window.__autoHealth = { macro: { status: 200 }, markets: { status: 200 } };")
        page.goto("https://offline.test/admin.html")
        page.wait_for_function("() => document.getElementById('service-markets-row').dataset.healthState === 'healthy'")

        # Blocked sessionStorage still preserves known good in memory when next check fails
        page.evaluate("() => { window.__autoHealth = { macro: { status: 200 }, markets: { status: 503 } }; }")
        page.click("#service-health-recheck")
        page.wait_for_function("() => document.getElementById('service-markets-row').dataset.healthState === 'stale'")
        assert page.locator("#service-health-updated").inner_text().startswith("Last successful refresh ")

        # Check responsive widths 320, 390 and 1440 px for overflow and clipped labels
        for width in (320, 390, 1440):
            page.set_viewport_size({"width": width, "height": 900})
            metrics = page.evaluate("""() => {
                const sec = document.getElementById('service-health');
                const macroLabel = document.getElementById('service-macro-label');
                const marketsLabel = document.getElementById('service-markets-label');
                const secRect = sec.getBoundingClientRect();
                return {
                    docOverflow: document.documentElement.scrollWidth > window.innerWidth,
                    secOverflow: sec.scrollWidth > sec.clientWidth + 1,
                    macroInside: macroLabel.getBoundingClientRect().right <= secRect.right + 1,
                    marketsInside: marketsLabel.getBoundingClientRect().right <= secRect.right + 1
                };
            }""")
            assert not metrics["docOverflow"], f"Document overflow at {width}px: {metrics}"
            assert not metrics["secOverflow"], f"Service Health overflow at {width}px: {metrics}"
            assert metrics["macroInside"] and metrics["marketsInside"], f"Clipped badge at {width}px: {metrics}"

        assert not errors, errors
        assert not unexpected, unexpected
        print("OK blocked sessionStorage and 320/390/1440px layout checks")
    finally:
        ctx.close()


def run_edge_cases_and_coalescing(browser, admin_html):
    # 1. Corrupt and legacy sessionStorage formats + refreshDashboard coalescing + staleness expiry + accessDenied abort
    ctx, page, errors, unexpected = open_mocked_page(browser, admin_html, install_controlled_fetch())
    try:
        # Corrupt JSON in sessionStorage must not throw
        page.add_init_script("sessionStorage.setItem('sethiwayAdminServiceHealth', '{not-json');")
        page.goto("https://offline.test/admin.html")
        page.wait_for_function("() => window.__pendingHealth.length === 2")
        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "waiting"

        # While check #1 is pending, calling checkServiceHealth(false) coalesces without extra requests
        page.evaluate("() => { window.checkServiceHealth(false); }")
        page.wait_for_timeout(40)
        assert page.evaluate("() => window.__healthRequests.length") == 2

        # Clicking Refresh Data while check is pending still works cleanly; resolve pending and check staleness transition
        page.evaluate("() => { window.__pendingHealth.splice(0).forEach(p => p.resolveOk(200)); }")
        page.wait_for_function("() => document.getElementById('service-markets-row').dataset.healthState === 'healthy'")

        # Simulate >5 min elapsed without making any new requests -> transitions Healthy -> Stale
        page.evaluate("() => { renderServiceHealthState(Date.now() + 6 * 60 * 1000); }")
        assert page.locator("#service-macro-row").get_attribute("data-health-state") == "stale"
        assert page.locator("#service-markets-row").get_attribute("data-health-state") == "stale"
        assert page.evaluate("() => window.__healthRequests.length") == 2

        # Legacy cache format { results: { macro: 'up', markets: 'down' }, checkedAt }
        fresh_ts = int(time.time() * 1000)
        ctx2, page2, errors2, unexpected2 = open_mocked_page(browser, admin_html, install_controlled_fetch())
        try:
            page2.add_init_script(
                f"sessionStorage.setItem('sethiwayAdminServiceHealth', JSON.stringify({{ results: {{ macro: 'up', markets: 'down' }}, checkedAt: {fresh_ts} }}));"
            )
            page2.goto("https://offline.test/admin.html")
            page2.wait_for_function("() => document.getElementById('service-macro-row').dataset.healthState === 'healthy'")
            assert page2.locator("#service-markets-row").get_attribute("data-health-state") == "unavailable"
            assert page2.evaluate("() => window.__healthRequests.length") == 0

            # accessDenied cancels an active recheck
            page2.click("#service-health-recheck")
            page2.wait_for_function("() => window.__pendingHealth.length === 2")
            page2.evaluate("() => { accessDenied('Session ended'); }")
            assert page2.evaluate("() => window.__healthRequests.every(r => r.aborted)") is True
            assert not errors2, errors2
            assert not unexpected2, unexpected2
        finally:
            ctx2.close()

        assert not errors, errors
        assert not unexpected, unexpected
        print("OK corrupt/legacy cache, non-forced coalescing, staleness expiry and accessDenied abort")
    finally:
        ctx.close()


def run_suite(executable_path: str) -> None:
    admin_html = (ROOT / "admin.html").read_text(encoding="utf-8")
    admin_html = admin_html.replace(
        '<script src="https://cdn.tailwindcss.com"></script>',
        build_css_fallback(),
    )

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable_path, args=["--no-sandbox"])
        try:
            run_core_states_and_partial_failures(browser, admin_html)
            run_initial_unavailable_and_stale_cache(browser, admin_html)
            run_rapid_clicks_and_late_responses(browser, admin_html)
            run_blocked_storage_and_layout_checks(browser, admin_html)
            run_edge_cases_and_coalescing(browser, admin_html)
        finally:
            browser.close()


if __name__ == "__main__":
    executable = sys.argv[1] if len(sys.argv) > 1 else "/usr/bin/google-chrome"
    run_suite(executable)
