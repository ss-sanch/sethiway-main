"""Offline Playwright tests for SW-95 private Members filtering, sorting, empty states and keyboard access.

Run from the repository root:
    python3 tests/sw95/test_sw95_admin_members.py /usr/bin/google-chrome
Uses local admin.html and synthetic fixtures only; blocks all external network requests.
"""
from pathlib import Path
import json
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]

SYNTHETIC_SIGNUPS = [
    {"email": "claire.jones@example.co.uk", "status": "Pending"},
    {"email": "alice.smith@example.co.uk", "status": "Verified"},
    {"email": "bob.brown@example.co.uk", "status": "Active"},
    {"email": "dan.wilson@example.co.uk", "status": "verified"},
    {"email": "very.long.synthetic.member.email.address+overflow-check@subdomain.example.co.uk", "status": "Verified"},
]

TAILWIND_TEST_STUB = """
(() => {
  const style = document.createElement('style');
  style.textContent = `
    *, *::before, *::after { box-sizing: border-box; }
    .hidden { display: none !important; }
    .grid { display: grid; }
    .flex { display: flex; }
    .flex-wrap { flex-wrap: wrap; }
    .items-start { align-items: flex-start; }
    .items-end { align-items: flex-end; }
    .justify-between { justify-content: space-between; }
    .gap-1 { gap: 0.25rem; }
    .gap-2 { gap: 0.5rem; }
    .gap-3 { gap: 0.75rem; }
    .min-w-0 { min-width: 0; }
    .w-full { width: 100%; }
    .max-w-\\\\[1760px\\\\] { max-width: 1760px; }
    .mx-auto { margin-left: auto; margin-right: auto; }
    .p-4 { padding: 1rem; }
    .p-5 { padding: 1.25rem; }
    .break-all { word-break: break-all; }
    .shrink-0 { flex-shrink: 0; }
    .flex-1 { flex: 1 1 0%; }
    @media (min-width: 1024px) {
      .lg\\\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    }
  `;
  document.head.appendChild(style);
})();
"""


def make_members_mock(initial_metrics, refresh_sequence=None):
    sequence = [initial_metrics] + (refresh_sequence or [])
    payload_json = json.dumps(sequence)
    return f"""
(() => {{
  const metricsQueue = {payload_json};
  let callIndex = 0;
  window.__sw95RpcCalls = 0;
  window.__sw95NextMetrics = (next) => {{ metricsQueue.push(next); }};
  const fakeClient = {{
    rpc: async (fn) => {{
      window.__sw95RpcCalls += 1;
      if (fn !== 'sethiway_owner_metrics') return {{ data: null, error: {{ message: 'Unexpected RPC' }} }};
      const idx = Math.min(callIndex, metricsQueue.length - 1);
      callIndex += 1;
      return {{ data: metricsQueue[idx], error: null }};
    }},
    auth: {{
      signOut: async () => ({{ error: null }})
    }}
  }};
  window.SethiWayMembers = {{
    session: {{ user: {{ id: 'owner-synthetic-1' }}, access_token: 'synthetic-token' }},
    hasStoredSession: () => true,
    connect: async () => fakeClient
  }};
}})();
"""


def run_suite(browser):
    external_requests = []

    def setup_page(viewport, initial_metrics, refresh_sequence=None):
        page = browser.new_page(viewport=viewport)
        page.set_default_timeout(5000)
        page_errors = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        telemetry_requests = []

        def handle_route(route):
            url = route.request.url
            parsed = urlsplit(url)
            if parsed.netloc == "preview.test" and parsed.path == "/admin.html":
                return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=(ROOT / "admin.html").read_text())
            if parsed.netloc == "preview.test" and parsed.path == "/sethiway-members.js":
                return route.fulfill(
                    status=200,
                    content_type="application/javascript",
                    body=make_members_mock(initial_metrics, refresh_sequence),
                )
            if parsed.netloc == "cdn.tailwindcss.com":
                return route.fulfill(status=200, content_type="application/javascript", body=TAILWIND_TEST_STUB)
            if parsed.netloc == "cdn.plot.ly":
                return route.fulfill(
                    status=200,
                    content_type="application/javascript",
                    body="window.Plotly = { newPlot: () => {}, Plots: { resize: () => {} } };",
                )
            if parsed.netloc == "sethistock-api.onrender.com" and parsed.path == "/api/admin/telemetry":
                telemetry_requests.append(url)
                return route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "total_events": 12,
                        "top_tickers": [{"ticker": "MSFT", "count": 5}],
                        "project_breakdown": {"SethiStock": 12},
                        "load_performance": {"samples": 3, "avg_full_ms": 420},
                        "recent_stock_loads": [],
                        "ticker_loads": [],
                        "recent_logs": [],
                        "markowitz_logs": [],
                    }),
                )
            if parsed.netloc in ("sethimacro.sethiway.com", "sethistock-api.onrender.com"):
                return route.fulfill(status=200, content_type="application/json", body="{}")
            external_requests.append(url)
            return route.abort()

        page.route("**/*", handle_route)
        page.goto("https://preview.test/admin.html")
        page.wait_for_selector("#membership-panel:not(.hidden)")
        return page, page_errors, telemetry_requests

    # 1. Core filtering, sorting, clear filters, no network requests, and field constraints at 1440px
    initial_metrics = {
        "verified_members": 18,
        "active_members": 9,
        "recorded_browsers": 140,
        "recent_signups": SYNTHETIC_SIGNUPS,
    }
    refresh_only_verified = {
        "verified_members": 18,
        "active_members": 9,
        "recorded_browsers": 140,
        "recent_signups": [
            {"email": "alice.smith@example.co.uk", "status": "Verified"},
            {"email": "bob.brown@example.co.uk", "status": "Active"},
        ],
    }
    page, errors, telemetry_requests = setup_page({"width": 1440, "height": 900}, initial_metrics, [refresh_only_verified])

    def row_pairs():
        return page.eval_on_selector_all(
            "#recent-members li",
            "els => els.map(li => [...li.querySelectorAll('span')].map(s => s.textContent))",
        )

    rows = row_pairs()
    assert len(rows) == 5
    assert all(len(pair) == 2 for pair in rows), f"Expected exactly 2 fields (email, status): {rows}"
    assert [r[0] for r in rows] == [item["email"] for item in SYNTHETIC_SIGNUPS]
    assert page.locator("#members-summary").inner_text() == "5 sign-ups"
    assert page.locator("#members-clear-filters").is_disabled()
    assert page.locator("#members-empty-state").is_hidden()

    # Verify status options are dynamically deduplicated (Verified and verified -> single Verified option)
    status_options = page.eval_on_selector_all(
        "#members-status-filter option",
        "els => els.map(o => ({ value: o.value, text: o.textContent }))",
    )
    assert status_options == [
        {"value": "", "text": "All statuses"},
        {"value": "active", "text": "Active"},
        {"value": "pending", "text": "Pending"},
        {"value": "verified", "text": "Verified"},
    ], f"Unexpected status options: {status_options}"

    # Verify no new action/export controls were added inside Members panel
    panel_buttons = page.eval_on_selector_all("#membership-panel button", "els => els.map(b => b.id)")
    assert panel_buttons == ["members-clear-filters", "members-empty-clear"], panel_buttons

    rpc_before_local_ops = page.evaluate("window.__sw95RpcCalls")
    telemetry_before_local_ops = len(telemetry_requests)

    # Filter by Verified via keyboard-friendly select interaction
    status_select = page.locator("#members-status-filter")
    status_select.focus()
    assert page.evaluate("document.activeElement.id") == "members-status-filter"
    status_select.select_option("verified")

    verified_rows = row_pairs()
    assert [r[0] for r in verified_rows] == [
        "alice.smith@example.co.uk",
        "dan.wilson@example.co.uk",
        "very.long.synthetic.member.email.address+overflow-check@subdomain.example.co.uk",
    ]
    assert page.locator("#members-summary").inner_text() == "3 of 5 sign-ups · Status: Verified"
    assert not page.locator("#members-clear-filters").is_disabled()

    # Sort by email descending while filtered
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.id") == "members-sort"
    page.locator("#members-sort").select_option("email-desc")
    assert [r[0] for r in row_pairs()] == [
        "very.long.synthetic.member.email.address+overflow-check@subdomain.example.co.uk",
        "dan.wilson@example.co.uk",
        "alice.smith@example.co.uk",
    ]

    # Clear filters using keyboard (Tab to Clear filters and press Space)
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.id") == "members-clear-filters"
    page.keyboard.press("Space")
    assert page.locator("#members-status-filter").input_value() == ""
    assert page.locator("#members-clear-filters").is_disabled()
    assert page.locator("#members-summary").inner_text() == "5 sign-ups"
    # Sort order (email-desc) remains intact across Clear filters
    assert [r[0] for r in row_pairs()] == sorted([item["email"] for item in SYNTHETIC_SIGNUPS], reverse=True)

    # Check email-asc, status-asc (tie-broken by email), status-desc and default
    page.locator("#members-sort").select_option("email-asc")
    assert [r[0] for r in row_pairs()] == sorted([item["email"] for item in SYNTHETIC_SIGNUPS])

    page.locator("#members-sort").select_option("status-asc")
    assert [r[0] for r in row_pairs()] == [
        "bob.brown@example.co.uk",
        "claire.jones@example.co.uk",
        "alice.smith@example.co.uk",
        "dan.wilson@example.co.uk",
        "very.long.synthetic.member.email.address+overflow-check@subdomain.example.co.uk",
    ]

    page.locator("#members-sort").select_option("status-desc")
    assert [r[0] for r in row_pairs()] == [
        "alice.smith@example.co.uk",
        "dan.wilson@example.co.uk",
        "very.long.synthetic.member.email.address+overflow-check@subdomain.example.co.uk",
        "claire.jones@example.co.uk",
        "bob.brown@example.co.uk",
    ]

    page.locator("#members-sort").select_option("default")
    assert [r[0] for r in row_pairs()] == [item["email"] for item in SYNTHETIC_SIGNUPS]

    # Assert zero network requests occurred during all local filter/sort/clear operations
    assert page.evaluate("window.__sw95RpcCalls") == rpc_before_local_ops
    assert len(telemetry_requests) == telemetry_before_local_ops

    # Trigger filtered empty state: select Pending, then refresh where Pending no longer exists
    page.locator("#members-status-filter").select_option("pending")
    assert len(row_pairs()) == 1
    page.click("#refresh-btn")
    page.wait_for_selector("#members-empty-state:not(.hidden)")
    assert page.locator("#recent-members").is_hidden()
    assert page.locator("#members-empty-message").inner_text() == "No members match the selected status filter."
    assert page.locator("#members-empty-clear").is_visible()
    assert page.locator("#members-summary").inner_text() == "0 of 2 sign-ups · Status: Pending"

    # Activate empty-state Clear filters via keyboard and verify focus moves to status filter
    page.locator("#members-empty-clear").focus()
    page.keyboard.press("Enter")
    assert page.locator("#members-empty-state").is_hidden()
    assert page.locator("#recent-members").is_visible()
    assert len(row_pairs()) == 2
    assert page.evaluate("document.activeElement.id") == "members-status-filter"

    # Check horizontal overflow and control containment at 1440px
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert page.evaluate("""() => {
        const panel = document.getElementById('membership-panel').getBoundingClientRect();
        return ['members-status-filter', 'members-sort', 'members-clear-filters'].every(id => {
            const box = document.getElementById(id).getBoundingClientRect();
            return box.width > 0 && box.height > 0 && box.left >= panel.left && box.right <= panel.right + 1;
        });
    }""")
    assert not errors, errors
    page.close()

    # 2. Synthetic empty data state (empty array and omitted recent_signups) + narrow 320px/390px checks
    for width, empty_metrics in (
        (320, {"verified_members": 0, "active_members": 0, "recorded_browsers": 5, "recent_signups": []}),
        (390, {"verified_members": 0, "active_members": 0, "recorded_browsers": 5}),
    ):
        epage, eerrors, _ = setup_page({"width": width, "height": 844}, empty_metrics)
        assert epage.locator("#members-empty-state").is_visible()
        assert epage.locator("#members-empty-message").inner_text() == "No member sign-ups to display."
        assert epage.locator("#members-empty-clear").is_hidden()
        assert epage.locator("#recent-members").is_hidden()
        assert epage.locator("#members-clear-filters").is_disabled()
        assert epage.locator("#members-summary").inner_text() == "0 sign-ups"
        assert epage.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), f"Overflow on empty {width}px"
        assert not eerrors, eerrors
        epage.close()

        # Non-empty narrow viewport check with long email and HTML-like strings
        xss_and_long_metrics = {
            "verified_members": 2,
            "active_members": 1,
            "recorded_browsers": 10,
            "recent_signups": [
                {"email": "<b>injected</b>@example.co.uk", "status": "<img src=x>"},
                {"email": "very.long.synthetic.member.email.address+overflow-check@subdomain.example.co.uk", "status": "Verified"},
                {"email": "", "status": ""},
            ],
        }
        npage, nerrors, _ = setup_page({"width": width, "height": 844}, xss_and_long_metrics)
        assert npage.locator("#recent-members b, #recent-members img").count() == 0
        narrow_rows = npage.eval_on_selector_all(
            "#recent-members li",
            "els => els.map(li => [...li.querySelectorAll('span')].map(s => s.textContent))",
        )
        assert narrow_rows == [
            ["<b>injected</b>@example.co.uk", "<img src=x>"],
            ["very.long.synthetic.member.email.address+overflow-check@subdomain.example.co.uk", "Verified"],
            ["—", "—"],
        ]
        assert npage.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), f"Overflow on narrow {width}px"
        assert npage.evaluate("""() => {
            const panel = document.getElementById('membership-panel').getBoundingClientRect();
            return ['members-status-filter', 'members-sort', 'members-clear-filters'].every(id => {
                const box = document.getElementById(id).getBoundingClientRect();
                return box.width > 0 && box.height > 0 && box.left >= panel.left && box.right <= panel.right + 1;
            });
        }"""), f"Control containment failed at {width}px"
        assert not nerrors, nerrors
        npage.close()

    # 3. Access-denied / session reset clears member list
    apage, aerrors, _ = setup_page({"width": 390, "height": 844}, initial_metrics)
    assert apage.locator("#recent-members li").count() == 5
    apage.evaluate("accessDenied('Signed out')")
    assert apage.locator("#recent-members li").count() == 0
    assert apage.locator("#members-summary").inner_text() == ""
    assert not aerrors, aerrors
    apage.close()

    assert not external_requests, f"Unexpected external requests: {external_requests}"
    print("SW-95 Members filtering, sorting, empty states, keyboard use and 320/390/1440px checks passed")


if __name__ == "__main__":
    executable = sys.argv[1] if len(sys.argv) > 1 else "/usr/bin/google-chrome"
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        try:
            run_suite(browser)
        finally:
            browser.close()
