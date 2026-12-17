#!/usr/bin/env python3
"""
SW-05 Playwright regression suite: SethiStock -> SethiQuant Market Risk Lab handoff.

Verifies at mobile (390x844) and desktop (1440x900) using local synthetic fixtures only:
1. MSFT end-to-end journey: separate Test risk link beside stock analysis results,
   keyboard Tab/Enter navigation, ?ticker=MSFT#section-var only, clearly labelled
   hypothetical example summing to 100%, baseline run succeeds, Restore starter works.
2. Company-name resolution & ticker switching: searching "Apple" passes only the
   resolved validated ticker (AAPL), never "Apple"; switching or 404 clears stale link.
3. Invalid input: rejected on SethiStock (pre-submit & 404) and ignored safely on
   SethiQuant URL & form submit without overwriting positions.
4. Empty input: whitespace/empty blocked on SethiStock, ignored on SethiQuant URL,
   and normal SethiQuant visit never auto-prefills from sethiwayLastDestination.
5. Existing portfolio protection: ?portfolio=fundamental&ticker=MSFT, clicked
   Import SethiPortfolio, manual position edits, and failed ?portfolio=503 never
   get overwritten by a hypothetical example.
6. Weights summing to 100%: over/under 100% updates live total and blocks API submit
   with clear alert; valid 100% portfolio submits with exact normalized weights.
7. Missing-Tailwind native [hidden] fallback on mobile (390x844).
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
import urllib.parse
from typing import Any

from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw05-risk-fixtures.json"

ALLOWED_LOCAL_HOSTS = {"127.0.0.1", "localhost"}
MOCKED_EXTERNAL_HOSTS = {
    "sethistock-api.onrender.com",
    "sethimacro.onrender.com",
    "gqqftksplktxfrilltsx.supabase.co",
    "api.web3forms.com",
    "cdn.tailwindcss.com",
    "cdn.plot.ly",
    "cdn.jsdelivr.net",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
}

VIEWPORTS = [
    ("mobile_390", 390, 844),
    ("desktop_1440", 1440, 900),
]

TEST_TAILWIND_CSS = r"""
*, *::before, *::after { box-sizing: border-box; }
[hidden] { display: none !important; }
.hidden { display: none !important; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #111827; background: #f9fafb; }
img, svg { max-width: 100%; height: auto; }
button, a, input, select { font: inherit; }
.no-underline { text-decoration: none; }
.w-full { width: 100%; }
.max-w-\[1600px\] { max-width: 1600px; }
.max-w-md { max-width: 28rem; }
.max-w-xl { max-width: 36rem; }
.max-w-2xl { max-width: 42rem; }
.max-w-4xl { max-width: 56rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.min-w-0 { min-width: 0; }
.break-words { overflow-wrap: anywhere; }
.overflow-hidden { overflow: hidden; }
.overflow-x-auto { overflow-x: auto; }
.overflow-y-auto { overflow-y: auto; }
.flex { display: flex; }
.inline-flex { display: inline-flex; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.items-end { align-items: flex-end; }
.justify-center { justify-content: center; }
.justify-between { justify-content: space-between; }
.shrink-0 { flex-shrink: 0; }
.grow { flex-grow: 1; }
.gap-1\.5 { gap: 0.375rem; }
.gap-2 { gap: 0.5rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
.gap-8 { gap: 2rem; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr); }
.grid-cols-1 { grid-template-columns: minmax(0, 1fr); }
.grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.col-span-2 { grid-column: span 2 / span 2; }
.col-span-3 { grid-column: span 3 / span 3; }
.grid > * { min-width: 0; }
.w-3 { width: 0.75rem; }
.h-3 { height: 0.75rem; }
.w-4 { width: 1rem; }
.h-4 { height: 1rem; }
.w-5 { width: 1.25rem; }
.h-5 { height: 1.25rem; }
.w-6 { width: 1.5rem; }
.h-6 { height: 1.5rem; }
.h-8 { height: 2rem; }
.w-9 { width: 2.25rem; }
.block { display: block; }
.pointer-events-none { pointer-events: none; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
.relative { position: relative; }
.absolute { position: absolute; }
.right-3 { right: 0.75rem; }
.top-2\.5 { top: 0.625rem; }
.rounded-md { border-radius: 0.375rem; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-2xl { border-radius: 1rem; }
.rounded-full { border-radius: 9999px; }
.border { border-width: 1px; border-style: solid; border-color: #e5e7eb; }
.border-b { border-bottom: 1px solid #e5e7eb; }
.border-amber-200 { border-color: #fde68a; }
.border-amber-300 { border-color: #fcd34d; }
.border-blue-100 { border-color: #dbeafe; }
.border-blue-200 { border-color: #bfdbfe; }
.border-indigo-100 { border-color: #e0e7ff; }
.border-indigo-200 { border-color: #c7d2fe; }
.border-red-200 { border-color: #fecaca; }
.border-slate-200 { border-color: #e2e8f0; }
.border-slate-300 { border-color: #cbd5e1; }
.border-gray-100 { border-color: #f3f4f6; }
.border-gray-200 { border-color: #e5e7eb; }
.bg-white { background-color: #ffffff; }
.bg-gray-50 { background-color: #f9fafb; }
.bg-gray-100 { background-color: #f3f4f6; }
.bg-gray-900 { background-color: #111827; }
.bg-amber-50\/80 { background-color: rgba(255, 251, 235, 0.8); }
.bg-blue-50 { background-color: #eff6ff; }
.bg-blue-50\/60 { background-color: rgba(239, 246, 255, 0.6); }
.bg-blue-600 { background-color: #2563eb; }
.bg-indigo-50 { background-color: #eef2ff; }
.bg-red-50\/80 { background-color: rgba(254, 242, 242, 0.8); }
.bg-slate-50 { background-color: #f8fafc; }
.p-1 { padding: 0.25rem; }
.p-3 { padding: 0.75rem; }
.p-4 { padding: 1rem; }
.p-5 { padding: 1.25rem; }
.px-2 { padding-left: 0.5rem; padding-right: 0.5rem; }
.px-2\.5 { padding-left: 0.625rem; padding-right: 0.625rem; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.py-0\.5 { padding-top: 0.125rem; padding-bottom: 0.125rem; }
.py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; }
.py-1\.5 { padding-top: 0.375rem; padding-bottom: 0.375rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
.py-2\.5 { padding-top: 0.625rem; padding-bottom: 0.625rem; }
.pr-1 { padding-right: 0.25rem; }
.pr-7 { padding-right: 1.75rem; }
.pb-2 { padding-bottom: 0.5rem; }
.pb-6 { padding-bottom: 1.5rem; }
.mt-1 { margin-top: 0.25rem; }
.mt-1\.5 { margin-top: 0.375rem; }
.mt-2 { margin-top: 0.5rem; }
.mt-4 { margin-top: 1rem; }
.mb-1 { margin-bottom: 0.25rem; }
.mb-2 { margin-bottom: 0.5rem; }
.mb-6 { margin-bottom: 1.5rem; }
.space-x-6 > * + * { margin-left: 1.5rem; }
.space-y-1\.5 > * + * { margin-top: 0.375rem; }
.text-white { color: #ffffff; }
.text-amber-900 { color: #78350f; }
.text-amber-950 { color: #451a03; }
.text-blue-600 { color: #2563eb; }
.text-blue-700 { color: #1d4ed8; }
.text-emerald-700 { color: #047857; }
.text-indigo-600 { color: #4f46e5; }
.text-indigo-700 { color: #4338ca; }
.text-red-500 { color: #ef4444; }
.text-red-600 { color: #dc2626; }
.text-red-800 { color: #991b1b; }
.text-red-900 { color: #7f1d1d; }
.text-slate-600 { color: #475569; }
.text-slate-700 { color: #334155; }
.text-slate-800 { color: #1e293b; }
.text-gray-400 { color: #9ca3af; }
.text-gray-500 { color: #6b7280; }
.text-gray-900 { color: #111827; }
.text-\[9px\] { font-size: 0.5625rem; line-height: 0.75rem; }
.text-\[10px\] { font-size: 0.625rem; line-height: 0.875rem; }
.text-\[11px\] { font-size: 0.6875rem; line-height: 1rem; }
.text-xs { font-size: 0.75rem; line-height: 1rem; }
.text-sm { font-size: 0.875rem; line-height: 1.25rem; }
.text-xl { font-size: 1.25rem; line-height: 1.75rem; }
.text-3xl { font-size: 1.875rem; line-height: 2.25rem; }
.text-4xl { font-size: 2.25rem; line-height: 2.5rem; }
.text-5xl { font-size: 3rem; line-height: 1; }
.font-light { font-weight: 300; }
.font-semibold { font-weight: 600; }
.font-bold { font-weight: 700; }
.font-black { font-weight: 900; }
.uppercase { text-transform: uppercase; }
.tracking-wider { letter-spacing: 0.05em; }
.tracking-widest { letter-spacing: 0.1em; }
.tracking-tighter { letter-spacing: -0.05em; }
.whitespace-nowrap { white-space: nowrap; }
.tabular-nums { font-variant-numeric: tabular-nums; }
.max-h-\[172px\] { max-height: 172px; }
@media (min-width: 768px) {
  .md\:flex { display: flex; }
  .md\:flex-row { flex-direction: row; }
  .md\:items-end { align-items: flex-end; }
  .md\:justify-start { justify-content: flex-start; }
  .md\:w-auto { width: auto; }
  .md\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (min-width: 1024px) {
  .lg\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (min-width: 1280px) {
  .xl\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .xl\:col-span-2 { grid-column: span 2 / span 2; }
}
"""

TEST_TAILWIND_JS = f"""
(() => {{
  const style = document.createElement('style');
  style.id = 'sw05-test-tailwind';
  style.textContent = {json.dumps(TEST_TAILWIND_CSS)};
  document.head.appendChild(style);
}})();
"""

TEST_PLOTLY_JS = r"""
(() => {
  const renderStub = (target) => {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (el) {
      el.classList.add('js-plotly-plot');
      el.innerHTML = '<svg class="main-svg" width="300" height="160" viewBox="0 0 300 160"><g class="scatterlayer"><path class="js-line" d="M 10 120 L 290 30" fill="none" stroke="#2563eb" stroke-width="2"/></g></svg>';
    }
    return Promise.resolve(el);
  };
  window.Plotly = {
    newPlot: renderStub,
    react: renderStub,
    purge: (el) => { if (el) el.innerHTML = ''; },
    Plots: { resize: () => Promise.resolve() }
  };
})();
"""

TEST_SUPABASE_JS = r"""
(() => {
  const emptyResult = Promise.resolve({ data: [], error: null });
  window.supabase = {
    createClient: () => ({
      auth: {
        getSession: async () => ({ data: { session: null }, error: null }),
        onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } })
      },
      from: () => ({
        select: () => ({
          eq: () => ({ order: () => ({ order: async () => ({ data: [], error: null }) }) }),
          in: () => ({ abortSignal: async () => ({ data: [], error: null }) })
        }),
        insert: async () => ({ error: null })
      }),
      rpc: async () => ({ data: false, error: null })
    })
  };
})();
"""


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


def make_route_handler(
    fixtures: dict[str, Any],
    tracker: dict[str, Any],
    *,
    abort_tailwind: bool = False,
):
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }

    def fulfill_json(route: Route, body: Any, status: int = 200) -> None:
        route.fulfill(
            status=status,
            content_type="application/json",
            headers=cors_headers,
            body=json.dumps(body),
        )

    def handle_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""

        if host in ALLOWED_LOCAL_HOSTS:
            route.continue_()
            return

        if host not in MOCKED_EXTERNAL_HOSTS:
            tracker["unexpected_external"].append(url)
            route.abort()
            return

        if route.request.method == "OPTIONS":
            tracker["mocked_requests"].append(url)
            route.fulfill(status=204, headers=cors_headers, body="")
            return

        if host == "cdn.tailwindcss.com":
            if abort_tailwind:
                route.abort()
                return
            route.fulfill(status=200, content_type="application/javascript", body=TEST_TAILWIND_JS)
            return

        if host == "cdn.plot.ly":
            route.fulfill(status=200, content_type="application/javascript", body=TEST_PLOTLY_JS)
            return

        if host == "cdn.jsdelivr.net":
            route.fulfill(status=200, content_type="application/javascript", body=TEST_SUPABASE_JS)
            return

        if host in {"fonts.googleapis.com", "fonts.gstatic.com"}:
            route.fulfill(status=200, content_type="text/css", body="")
            return

        tracker["mocked_requests"].append(url)

        if host == "gqqftksplktxfrilltsx.supabase.co":
            fulfill_json(route, [])
            return

        if host == "sethimacro.onrender.com":
            fulfill_json(route, fixtures["pillar_rates"])
            return

        if host == "api.web3forms.com":
            fulfill_json(route, {"success": True})
            return

        if host == "sethistock-api.onrender.com":
            path = parsed.path

            if path == "/api/runtime/status":
                fulfill_json(route, fixtures["runtime_status"])
                return

            if path == "/api/quant/risk-free-rate":
                fulfill_json(route, fixtures["risk_free_rate"])
                return

            if path == "/api/quant/risk/portfolio":
                body_text = route.request.post_data or "{}"
                payload = json.loads(body_text)
                tracker["risk_portfolio_posts"].append(payload)
                fulfill_json(route, fixtures["risk_portfolio_result"])
                return

            if path.startswith("/api/portfolio/"):
                slug = urllib.parse.unquote(path.split("/api/portfolio/", 1)[1])
                if slug == "fundamental":
                    fulfill_json(route, fixtures["portfolio_fundamental"])
                else:
                    fulfill_json(route, {"detail": "Portfolio unavailable"}, status=503)
                return

            if path.startswith("/api/stock/"):
                query = urllib.parse.unquote(path.split("/api/stock/", 1)[1]).strip().upper()
                tracker["stock_calls"].append(query)
                key = "AAPL" if query in {"AAPL", "APPLE"} else query
                entry = fixtures["stocks"].get(key)
                if not entry:
                    fulfill_json(route, {"detail": f"Ticker {query} not found"}, status=404)
                else:
                    fulfill_json(route, entry["stock"])
                return

            if path.startswith("/api/quote/"):
                query = urllib.parse.unquote(path.split("/api/quote/", 1)[1]).strip().upper()
                tracker["quote_calls"].append(query)
                key = "AAPL" if query in {"AAPL", "APPLE"} else query
                entry = fixtures["stocks"].get(key)
                if not entry:
                    fulfill_json(route, {"detail": f"Quote {query} not found"}, status=404)
                else:
                    fulfill_json(route, entry["quote"])
                return

            if path.startswith("/api/chart/"):
                ticker = urllib.parse.unquote(path.split("/api/chart/", 1)[1]).strip().upper()
                entry = fixtures["stocks"].get(ticker) or fixtures["stocks"]["MSFT"]
                fulfill_json(route, entry["chart"])
                return

            if path == "/api/peers":
                fulfill_json(route, fixtures["peers"])
                return

            if path.startswith("/api/research/") or path.startswith("/api/sec/") or path.startswith("/api/telemetry/"):
                fulfill_json(route, {"ok": True, "available": False, "series": []})
                return

            fulfill_json(route, {"ok": True})
            return

    return handle_route


def new_context(playwright: Any, fixtures: dict[str, Any], width: int, height: int, *, abort_tailwind: bool = False):
    tracker: dict[str, Any] = {
        "mocked_requests": [],
        "unexpected_external": [],
        "stock_calls": [],
        "quote_calls": [],
        "risk_portfolio_posts": [],
        "console_errors": [],
        "page_errors": [],
    }
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": width, "height": height})
    context.route("**/*", make_route_handler(fixtures, tracker, abort_tailwind=abort_tailwind))
    page = context.new_page()
    page.on("console", lambda msg: tracker["console_errors"].append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: tracker["page_errors"].append(str(err)))
    return browser, context, page, tracker


def assert_clean_runtime(
    tracker: dict[str, Any],
    label: str,
    allowed_console_substrings: tuple[str, ...] = (),
) -> None:
    assert not tracker["unexpected_external"], f"[{label}] unexpected external requests: {tracker['unexpected_external']}"
    assert not tracker["page_errors"], f"[{label}] page errors: {tracker['page_errors']}"
    unexpected_console = [
        msg for msg in tracker["console_errors"]
        if not any(sub in msg for sub in allowed_console_substrings)
    ]
    assert not unexpected_console, f"[{label}] console errors: {unexpected_console}"


def read_quant_positions(page: Page) -> list[tuple[str, float]]:
    return page.evaluate(
        """() => {
            const container = document.getElementById('positions');
            return Array.from(container.children).map((_, i) => [
                (document.getElementById(`ticker-${i}`)?.value || '').trim().toUpperCase(),
                parseFloat(document.getElementById(`weight-${i}`)?.value || '0')
            ]);
        }"""
    )


def scenario_msft_handoff_and_baseline(playwright: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, width: int, height: int, shots: pathlib.Path | None) -> dict[str, Any]:
    browser, context, page, tracker = new_context(playwright, fixtures, width, height)
    try:
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")

        initial_link = page.evaluate(
            """() => {
                const el = document.getElementById('test-risk-link');
                return {
                    exists: Boolean(el),
                    tag: el?.tagName,
                    hidden: el?.hidden,
                    href: el?.getAttribute('href'),
                    display: el ? getComputedStyle(el).display : null
                };
            }"""
        )
        assert initial_link["exists"] and initial_link["tag"] == "A"
        assert initial_link["hidden"] is True and initial_link["display"] == "none"
        assert initial_link["href"] == "sethiquant.html#section-var"

        page.locator("#ticker-input").fill("MSFT")
        page.locator("#search-btn").click()

        page.wait_for_function(
            """() => {
                const ticker = (document.getElementById('display-ticker')?.textContent || '').trim();
                const link = document.getElementById('test-risk-link');
                const btn = document.getElementById('search-btn');
                return ticker === 'MSFT' && link && !link.hidden && !btn.disabled;
            }""",
            timeout=10000,
        )

        stock_check = page.evaluate(
            """() => {
                const link = document.getElementById('test-risk-link');
                const visitorBtn = document.getElementById('visitor-watchlist-btn');
                const addBtn = document.getElementById('owner-portfolio-btn') || document.querySelector('button[onclick="openPortfolioAdminFromStock()"]');
                const saveBtn = document.getElementById('watchlist-btn');
                const card = link?.closest('.xl\\\\:col-span-2');
                const linkRect = link?.getBoundingClientRect();
                const cardRect = card?.getBoundingClientRect();
                return {
                    href: link?.getAttribute('href'),
                    text: (link?.textContent || '').trim(),
                    ariaLabel: link?.getAttribute('aria-label'),
                    separateFromSaveAndAdd: link !== addBtn && link !== visitorBtn && link !== saveBtn,
                    visible: Boolean(linkRect && linkRect.width > 0 && linkRect.height > 0),
                    withinViewport: Boolean(linkRect && linkRect.left >= 0 && linkRect.right <= window.innerWidth),
                    cardOverflowPx: card ? card.scrollWidth - card.clientWidth : null,
                    cardWithinViewport: Boolean(cardRect && cardRect.right <= window.innerWidth)
                };
            }"""
        )
        assert stock_check["href"] == "sethiquant.html?ticker=MSFT#section-var", stock_check
        assert stock_check["text"] == "Test risk", stock_check
        assert stock_check["separateFromSaveAndAdd"] is True
        assert stock_check["visible"] and stock_check["withinViewport"], stock_check
        assert stock_check["cardOverflowPx"] == 0, stock_check

        parsed_href = urllib.parse.urlparse(stock_check["href"])
        qs = urllib.parse.parse_qs(parsed_href.query)
        assert list(qs.keys()) == ["ticker"] and qs["ticker"] == ["MSFT"] and parsed_href.fragment == "section-var"

        if shots:
            page.screenshot(path=str(shots / f"sw05_{vp_name}_01_sethistock_msft.png"))

        # Keyboard Tab access from visible preceding action button to Test risk link, then Enter
        preceding_sel = (
            "#owner-portfolio-btn"
            if page.locator("#owner-portfolio-btn").count() > 0 and page.locator("#owner-portfolio-btn").is_visible()
            else "#visitor-watchlist-btn"
        )
        page.locator(preceding_sel).focus()
        page.keyboard.press("Tab")
        focused_id = page.evaluate("() => document.activeElement?.id")
        assert focused_id == "test-risk-link", f"Expected Tab focus on test-risk-link, got {focused_id}"

        with page.expect_navigation(wait_until="networkidle"):
            page.keyboard.press("Enter")

        assert "sethiquant.html?ticker=MSFT#section-var" in page.url, page.url

        quant_state = page.evaluate(
            """() => {
                const banner = document.getElementById('risk-prefill-banner');
                const badge = document.getElementById('risk-prefill-badge');
                const msg = document.getElementById('risk-prefill-message');
                const total = document.getElementById('positions-weight-total');
                const lab = document.getElementById('market-risk-lab');
                return {
                    bannerHidden: banner?.hidden,
                    badge: (badge?.textContent || '').trim(),
                    message: (msg?.textContent || '').trim(),
                    weightTotal: (total?.textContent || '').trim(),
                    pageOverflowPx: document.documentElement.scrollWidth - window.innerWidth,
                    labOverflowPx: lab ? lab.scrollWidth - lab.clientWidth : null,
                    sessionSaved: sessionStorage.getItem('sethiway_risk_lab_positions_v1')
                };
            }"""
        )
        assert quant_state["bannerHidden"] is False, quant_state
        assert "Hypothetical example" in quant_state["badge"], quant_state
        assert "MSFT" in quant_state["message"] and "100%" in quant_state["message"], quant_state
        assert quant_state["weightTotal"] == "Total: 100%", quant_state
        assert quant_state["pageOverflowPx"] == 0, quant_state
        assert quant_state["sessionSaved"] is None, "Hypothetical example must not persist as holdings"

        positions = read_quant_positions(page)
        assert len(positions) == 4 and positions[0][0] == "MSFT", positions
        assert len({t for t, _ in positions}) == 4, positions
        assert abs(sum(w for _, w in positions) - 100.0) < 1e-6, positions

        if shots:
            page.screenshot(path=str(shots / f"sw05_{vp_name}_02_sethiquant_msft.png"))

        # Run baseline analysis and verify POST payload
        page.locator("#run-btn").click()
        page.wait_for_function(
            "() => !document.getElementById('risk-diagnostics').hidden",
            timeout=10000,
        )
        assert len(tracker["risk_portfolio_posts"]) == 1
        posted = tracker["risk_portfolio_posts"][0]["positions"]
        assert posted[0]["ticker"] == "MSFT"
        assert abs(sum(p["weight"] for p in posted) - 1.0) < 1e-6, posted

        # Restore starter button works cleanly
        page.locator("#risk-prefill-reset").click()
        restored = read_quant_positions(page)
        assert [t for t, _ in restored] == ["AAPL", "NVDA", "JPM", "GLD"], restored
        assert page.evaluate("() => document.getElementById('risk-prefill-banner').hidden") is True

        assert_clean_runtime(tracker, f"msft_handoff_{vp_name}")
        return {"scenario": f"msft_handoff_{vp_name}", "status": "PASS", "positions": positions}
    finally:
        browser.close()


def scenario_company_resolution_and_switch(playwright: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, width: int, height: int) -> dict[str, Any]:
    browser, context, page, tracker = new_context(playwright, fixtures, width, height)
    try:
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")
        page.locator("#ticker-input").fill("Apple")
        page.locator("#search-btn").click()

        page.wait_for_function(
            """() => {
                const ticker = (document.getElementById('display-ticker')?.textContent || '').trim();
                const link = document.getElementById('test-risk-link');
                const btn = document.getElementById('search-btn');
                return ticker === 'AAPL' && link && !link.hidden && !btn.disabled;
            }""",
            timeout=10000,
        )
        href = page.locator("#test-risk-link").get_attribute("href")
        assert href == "sethiquant.html?ticker=AAPL#section-var", f"Expected AAPL, got {href}"

        # Switch to unknown 404 ticker -> stale AAPL link must be cleared and hidden
        page.locator("#ticker-input").fill("NOTAREAL")
        page.locator("#search-btn").click()
        page.wait_for_function(
            "() => !document.getElementById('search-btn').disabled && !document.getElementById('error-message').classList.contains('hidden')",
            timeout=10000,
        )
        after_404 = page.evaluate(
            """() => ({
                hidden: document.getElementById('test-risk-link').hidden,
                href: document.getElementById('test-risk-link').getAttribute('href'),
            })"""
        )
        assert after_404["hidden"] is True and after_404["href"] == "sethiquant.html#section-var", after_404

        assert_clean_runtime(tracker, f"company_switch_{vp_name}", ("404 (Not Found)",))
        return {"scenario": f"company_switch_{vp_name}", "status": "PASS"}
    finally:
        browser.close()


def scenario_invalid_input(playwright: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, width: int, height: int) -> dict[str, Any]:
    browser, context, page, tracker = new_context(playwright, fixtures, width, height)
    try:
        # 1. SethiStock rejects invalid characters pre-API without exposing Test risk link
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")
        for bad in ["INVALID!!!", "<script>alert(1)</script>"]:
            page.locator("#ticker-input").fill(bad)
            page.locator("#search-btn").click()
            state = page.evaluate(
                """() => ({
                    errorHidden: document.getElementById('error-message').classList.contains('hidden'),
                    linkHidden: document.getElementById('test-risk-link').hidden,
                    linkHref: document.getElementById('test-risk-link').getAttribute('href'),
                })"""
            )
            assert state["errorHidden"] is False, (bad, state)
            assert state["linkHidden"] is True and state["linkHref"] == "sethiquant.html#section-var", (bad, state)
        assert tracker["stock_calls"] == [], f"Invalid queries should not call stock API: {tracker['stock_calls']}"

        # 2. SethiQuant ignores invalid URL ticker parameter without touching starter positions
        for bad_url in ["INVALID!!!", "%3Cscript%3E", "BAD%20TICKER"]:
            page.goto(f"{base_url}/sethiquant.html?ticker={bad_url}#section-var", wait_until="networkidle")
            banner_info = page.evaluate(
                """() => ({
                    hidden: document.getElementById('risk-prefill-banner').hidden,
                    badge: document.getElementById('risk-prefill-badge').textContent.trim(),
                })"""
            )
            assert banner_info["hidden"] is False and "Invalid ticker" in banner_info["badge"], (bad_url, banner_info)
            assert [t for t, _ in read_quant_positions(page)] == ["AAPL", "NVDA", "JPM", "GLD"]

        # 3. SethiQuant rejects invalid ticker typed into portfolio position input
        page.goto(f"{base_url}/sethiquant.html", wait_until="networkidle")
        page.locator("#ticker-0").fill("BAD!!!")
        page.locator("#run-btn").click()
        err_text = page.locator("#risk-error").inner_text()
        assert "Invalid ticker" in err_text, err_text
        assert tracker["risk_portfolio_posts"] == []

        assert_clean_runtime(tracker, f"invalid_input_{vp_name}")
        return {"scenario": f"invalid_input_{vp_name}", "status": "PASS"}
    finally:
        browser.close()


def scenario_empty_input(playwright: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, width: int, height: int) -> dict[str, Any]:
    browser, context, page, tracker = new_context(playwright, fixtures, width, height)
    try:
        # 1. SethiStock empty deep link and whitespace submission
        page.goto(f"{base_url}/sethistock.html?ticker=", wait_until="networkidle")
        assert page.evaluate("() => document.getElementById('test-risk-link').hidden") is True
        assert tracker["stock_calls"] == []

        # Load MSFT first, then submit whitespace -> stale MSFT link must clear
        page.locator("#ticker-input").fill("MSFT")
        page.locator("#search-btn").click()
        page.wait_for_function("() => !document.getElementById('test-risk-link').hidden", timeout=10000)

        page.locator("#ticker-input").fill("   ")
        page.locator("#search-btn").click()
        after_empty = page.evaluate(
            """() => ({
                errHidden: document.getElementById('error-message').classList.contains('hidden'),
                linkHidden: document.getElementById('test-risk-link').hidden,
                linkHref: document.getElementById('test-risk-link').getAttribute('href'),
            })"""
        )
        assert after_empty["errHidden"] is False and after_empty["linkHidden"] is True
        assert after_empty["linkHref"] == "sethiquant.html#section-var"

        # 2. SethiQuant normal visit (even with sethiwayLastDestination=MSFT) & empty ?ticker= must not prefill
        page.evaluate(
            """() => {
                localStorage.setItem('sethiwayLastDestination', JSON.stringify({
                    href: 'sethistock.html?ticker=MSFT',
                    label: 'SethiStock · MSFT',
                    updatedAt: Date.now()
                }));
            }"""
        )
        page.goto(f"{base_url}/sethiquant.html", wait_until="networkidle")
        assert [t for t, _ in read_quant_positions(page)] == ["AAPL", "NVDA", "JPM", "GLD"]
        assert page.evaluate("() => document.getElementById('risk-prefill-banner').hidden") is True

        page.goto(f"{base_url}/sethiquant.html?ticker=#section-var", wait_until="networkidle")
        assert [t for t, _ in read_quant_positions(page)] == ["AAPL", "NVDA", "JPM", "GLD"]
        assert "No ticker supplied" in (page.locator("#risk-prefill-badge").text_content() or "")

        # 3. Empty portfolio rows on submit blocked cleanly
        for i in range(4):
            page.locator(f"#ticker-{i}").fill("")
            page.locator(f"#weight-{i}").fill("")
        page.locator("#run-btn").click()
        assert "Current portfolio: 0." in page.locator("#risk-error").inner_text()
        assert tracker["risk_portfolio_posts"] == []

        assert_clean_runtime(tracker, f"empty_input_{vp_name}")
        return {"scenario": f"empty_input_{vp_name}", "status": "PASS"}
    finally:
        browser.close()


def scenario_existing_portfolio(playwright: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, width: int, height: int, shots: pathlib.Path | None) -> dict[str, Any]:
    browser, context, page, tracker = new_context(playwright, fixtures, width, height)
    try:
        # Sub-case A: ?portfolio=fundamental&ticker=MSFT#section-var keeps portfolio holdings
        page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&ticker=MSFT#section-var", wait_until="networkidle")
        page.wait_for_function(
            "() => (document.getElementById('portfolio-import-banner')?.textContent || '').includes('3 holdings imported')",
            timeout=10000,
        )
        pos_a = read_quant_positions(page)
        assert [t for t, _ in pos_a] == ["NVDA", "AMZN", "VWRP.L"], pos_a
        assert abs(sum(w for _, w in pos_a) - 100.0) < 0.05, pos_a
        assert "Existing portfolio kept" in (page.locator("#risk-prefill-badge").text_content() or "")
        if shots:
            page.screenshot(path=str(shots / f"sw05_{vp_name}_03_existing_portfolio.png"))

        # Sub-case B: Failed portfolio fetch (?portfolio=broken&ticker=MSFT) still never overwrites with MSFT
        page.evaluate("() => sessionStorage.clear()")
        page.goto(f"{base_url}/sethiquant.html?portfolio=broken&ticker=MSFT#section-var", wait_until="networkidle")
        page.wait_for_function(
            "() => (document.getElementById('portfolio-import-banner')?.textContent || '').includes('Import failed')",
            timeout=10000,
        )
        pos_b = read_quant_positions(page)
        assert [t for t, _ in pos_b] == ["AAPL", "NVDA", "JPM", "GLD"], pos_b

        # Sub-case C: Clicking Import SethiPortfolio -> navigating to SethiStock MSFT -> Test risk preserves holdings
        page.evaluate("() => sessionStorage.clear()")
        page.goto(f"{base_url}/sethiquant.html", wait_until="networkidle")
        page.locator("#risk-import-portfolio").click()
        page.wait_for_function(
            "() => (document.getElementById('portfolio-import-banner')?.textContent || '').includes('3 holdings imported')",
            timeout=10000,
        )
        page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="networkidle")
        page.wait_for_function("() => !document.getElementById('test-risk-link').hidden", timeout=10000)
        with page.expect_navigation(wait_until="networkidle"):
            page.locator("#test-risk-link").click()
        pos_c = read_quant_positions(page)
        assert [t for t, _ in pos_c] == ["NVDA", "AMZN", "VWRP.L"], pos_c
        assert "Existing portfolio kept" in (page.locator("#risk-prefill-badge").text_content() or "")

        # Sub-case D: User manually editing #positions -> navigating to SethiStock MSFT -> Test risk preserves custom edits
        page.evaluate("() => sessionStorage.clear()")
        page.goto(f"{base_url}/sethiquant.html", wait_until="networkidle")
        page.locator("#ticker-0").fill("TSLA")
        page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="networkidle")
        page.wait_for_function("() => !document.getElementById('test-risk-link').hidden", timeout=10000)
        with page.expect_navigation(wait_until="networkidle"):
            page.locator("#test-risk-link").click()
        pos_d = read_quant_positions(page)
        assert [t for t, _ in pos_d] == ["TSLA", "NVDA", "JPM", "GLD"], pos_d
        assert "Existing portfolio kept" in (page.locator("#risk-prefill-badge").text_content() or "")

        assert_clean_runtime(tracker, f"existing_portfolio_{vp_name}", ("503 (Service Unavailable)", "SethiPortfolio import failed"))
        return {"scenario": f"existing_portfolio_{vp_name}", "status": "PASS"}
    finally:
        browser.close()


def scenario_weights_summing_to_100(playwright: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, width: int, height: int) -> dict[str, Any]:
    browser, context, page, tracker = new_context(playwright, fixtures, width, height)
    try:
        page.goto(f"{base_url}/sethiquant.html?ticker=MSFT#section-var", wait_until="networkidle")
        assert page.locator("#positions-weight-total").inner_text() == "Total: 100%"

        # Over 100% (115%) -> blocked cleanly
        page.locator("#weight-0").fill("40")
        assert "115%" in page.locator("#positions-weight-total").inner_text()
        page.locator("#run-btn").click()
        assert "115.0%" in page.locator("#risk-error").inner_text()
        assert tracker["risk_portfolio_posts"] == []

        # Under 100% (85%) -> blocked cleanly
        page.locator("#weight-0").fill("10")
        assert "85%" in page.locator("#positions-weight-total").inner_text()
        page.locator("#run-btn").click()
        assert "85.0%" in page.locator("#risk-error").inner_text()
        assert tracker["risk_portfolio_posts"] == []

        # Rebalance to 100% (40 + 20 + 20 + 20) -> succeeds with normalized sum = 1.0
        page.locator("#weight-0").fill("40")
        page.locator("#weight-1").fill("20")
        page.locator("#weight-2").fill("20")
        page.locator("#weight-3").fill("20")
        assert page.locator("#positions-weight-total").inner_text() == "Total: 100%"
        page.locator("#run-btn").click()
        page.wait_for_function("() => !document.getElementById('risk-diagnostics').hidden", timeout=10000)

        assert len(tracker["risk_portfolio_posts"]) == 1
        posted = tracker["risk_portfolio_posts"][0]["positions"]
        assert [(p["ticker"], round(p["weight"], 4)) for p in posted] == [
            ("MSFT", 0.4),
            ("AAPL", 0.2),
            ("JPM", 0.2),
            ("GLD", 0.2),
        ], posted

        assert_clean_runtime(tracker, f"weights_100_{vp_name}")
        return {"scenario": f"weights_100_{vp_name}", "status": "PASS"}
    finally:
        browser.close()


def scenario_missing_tailwind_hidden_fallback(playwright: Any, base_url: str, fixtures: dict[str, Any]) -> dict[str, Any]:
    browser, context, page, tracker = new_context(playwright, fixtures, 390, 844, abort_tailwind=True)
    try:
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")
        stock_hidden = page.evaluate(
            "() => ({ hidden: document.getElementById('test-risk-link').hidden, display: getComputedStyle(document.getElementById('test-risk-link')).display })"
        )
        assert stock_hidden["hidden"] is True and stock_hidden["display"] == "none", stock_hidden

        page.goto(f"{base_url}/sethiquant.html", wait_until="networkidle")
        quant_hidden = page.evaluate(
            "() => ({ hidden: document.getElementById('risk-prefill-banner').hidden, display: getComputedStyle(document.getElementById('risk-prefill-banner')).display })"
        )
        assert quant_hidden["hidden"] is True and quant_hidden["display"] == "none", quant_hidden

        assert_clean_runtime(tracker, "missing_tailwind_hidden_390", ("ERR_FAILED",))
        return {"scenario": "missing_tailwind_hidden_390", "status": "PASS"}
    finally:
        browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SW-05 Playwright verification.")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    args = parser.parse_args()

    if args.screenshot_dir:
        args.screenshot_dir.mkdir(parents=True, exist_ok=True)

    fixtures = load_fixtures()
    server, base_url = start_local_server()
    results: list[dict[str, Any]] = []
    try:
        with sync_playwright() as p:
            for vp_name, width, height in VIEWPORTS:
                results.append(scenario_msft_handoff_and_baseline(p, base_url, fixtures, vp_name, width, height, args.screenshot_dir))
                results.append(scenario_company_resolution_and_switch(p, base_url, fixtures, vp_name, width, height))
                results.append(scenario_invalid_input(p, base_url, fixtures, vp_name, width, height))
                results.append(scenario_empty_input(p, base_url, fixtures, vp_name, width, height))
                results.append(scenario_existing_portfolio(p, base_url, fixtures, vp_name, width, height, args.screenshot_dir))
                results.append(scenario_weights_summing_to_100(p, base_url, fixtures, vp_name, width, height))
            results.append(scenario_missing_tailwind_hidden_fallback(p, base_url, fixtures))
    finally:
        server.shutdown()
        server.server_close()

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"SW-05 Playwright verification passed ({len(results)} / {len(results)} scenarios).")
    for item in results:
        print(f" - {item['scenario']}: {item['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
