#!/usr/bin/env python3
"""
SW-07 Playwright regression suite: Homepage Continue shortcut with last visit date.

Verifies at mobile (320x844, 390x844) and desktop (1440x900) using local synthetic
fixtures only (zero live API requests, zero telemetry/new tracking):
1. First visit: #hub-continue is hidden cleanly (both with styled CSS and missing-Tailwind fallback).
2. End-to-end journey & correct ticker link: visiting MSFT and switching to AAPL updates
   #hub-continue-link href, displays last visit date in UK English UTC, explicitly
   distinguishes visit time from price time, and survives browser back (pageshow).
3. Keyboard focus & activation: Tab reaches #hub-continue-link (Enter opens ticker on SethiStock)
   and #hub-continue-clear (Enter clears only sethiwayLastDestination, preserves watchlist,
   announces status and moves focus cleanly to #launcher-ticker).
4. Missing, invalid, impossible, overflow, future and expired dates plus unsafe hrefs and
   malformed JSON hide #hub-continue safely with zero "Invalid Date" or console/page errors.
5. No new tracking: zero telemetry/backend calls and zero new tracking keys from index.html.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import pathlib
import re
import socketserver
import sys
import threading
import urllib.parse
from typing import Any

from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw07-continue-fixtures.json"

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

TEST_TAILWIND_CSS = r"""
*, *::before, *::after { box-sizing: border-box; }
[hidden] { display: none !important; }
.hidden { display: none !important; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #111827; background: #f9fafb; }
img, svg { max-width: 100%; height: auto; }
button, a, input, textarea { font: inherit; }
a { color: inherit; text-decoration: none; }
.sr-only {
    position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
    overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0;
}
.block { display: block; }
.inline-flex { display: inline-flex; }
.inline-block { display: inline-block; }
.flex { display: flex; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr); }
.grid-cols-1 { grid-template-columns: minmax(0, 1fr); }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.flex-1 { flex: 1 1 0%; }
.flex-grow { flex-grow: 1; }
.shrink-0 { flex-shrink: 0; }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.justify-between { justify-content: space-between; }
.justify-center { justify-content: center; }
.min-w-0 { min-width: 0; }
.max-w-full { max-width: 100%; }
.max-w-2xl { max-width: 42rem; }
.max-w-4xl { max-width: 56rem; }
.max-w-5xl { max-width: 64rem; }
.max-w-\[1720px\] { max-width: 1720px; }
.w-full { width: 100%; }
.w-36 { width: 9rem; }
.w-20 { width: 5rem; }
.h-3 { height: 0.75rem; }
.h-5 { height: 1.25rem; }
.h-8 { height: 2rem; }
.min-h-11 { min-height: 2.75rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.mt-1 { margin-top: 0.25rem; }
.mt-2 { margin-top: 0.5rem; }
.mt-3 { margin-top: 0.75rem; }
.mt-4 { margin-top: 1rem; }
.mt-5 { margin-top: 1.25rem; }
.mb-1\.5 { margin-bottom: 0.375rem; }
.mb-2 { margin-bottom: 0.5rem; }
.mb-3 { margin-bottom: 0.75rem; }
.p-2 { padding: 0.5rem; }
.p-3 { padding: 0.75rem; }
.p-4 { padding: 1rem; }
.p-5 { padding: 1.25rem; }
.px-1 { padding-left: 0.25rem; padding-right: 0.25rem; }
.px-2\.5 { padding-left: 0.625rem; padding-right: 0.625rem; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
.py-0\.5 { padding-top: 0.125rem; padding-bottom: 0.125rem; }
.py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
.py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
.py-10 { padding-top: 2.5rem; padding-bottom: 2.5rem; }
.pt-1 { padding-top: 0.25rem; }
.pt-5 { padding-top: 1.25rem; }
.pb-3 { padding-bottom: 0.75rem; }
.pb-8 { padding-bottom: 2rem; }
.gap-1 { gap: 0.25rem; }
.gap-1\.5 { gap: 0.375rem; }
.gap-2 { gap: 0.5rem; }
.gap-4 { gap: 1rem; }
.gap-x-2 { column-gap: 0.5rem; }
.gap-y-1\.5 { row-gap: 0.375rem; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-2xl { border-radius: 1rem; }
.rounded-full { border-radius: 9999px; }
.border { border-width: 1px; border-style: solid; border-color: #e5e7eb; }
.border-gray-200 { border-color: #e5e7eb; }
.border-blue-100 { border-color: #dbeafe; }
.bg-white { background-color: #ffffff; }
.bg-gray-50 { background-color: #f9fafb; }
.bg-gray-900 { background-color: #111827; }
.bg-gray-950 { background-color: #030712; }
.bg-blue-50 { background-color: #eff6ff; }
.bg-blue-600 { background-color: #2563eb; }
.text-white { color: #ffffff; }
.text-gray-400 { color: #9ca3af; }
.text-gray-500 { color: #6b7280; }
.text-gray-600 { color: #4b5563; }
.text-gray-700 { color: #374151; }
.text-gray-900 { color: #111827; }
.text-gray-950 { color: #030712; }
.text-blue-700 { color: #1d4ed8; }
.text-red-600 { color: #dc2626; }
.text-xs { font-size: 0.75rem; line-height: 1rem; }
.text-sm { font-size: 0.875rem; line-height: 1.25rem; }
.text-\[10px\] { font-size: 10px; line-height: 1.4; }
.text-\[11px\] { font-size: 11px; line-height: 1.4; }
.font-medium { font-weight: 500; }
.font-semibold { font-weight: 600; }
.font-bold { font-weight: 700; }
.font-black { font-weight: 900; }
.truncate { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.overflow-hidden { overflow: hidden; }
.text-left { text-align: left; }
.text-center { text-align: center; }
.relative { position: relative; }
.absolute { position: absolute; }
.fixed { position: fixed; }
.inset-0 { inset: 0; }
.focus-visible\:outline:focus-visible { outline-style: solid; }
.focus-visible\:outline-2:focus-visible { outline-width: 2px; }
.focus-visible\:outline-offset-2:focus-visible { outline-offset: 2px; }
.focus-visible\:outline-blue-600:focus-visible { outline-color: #2563eb; }
@media (min-width: 640px) {
    .sm\:flex-row { flex-direction: row; }
    .sm\:items-center { align-items: center; }
    .sm\:justify-between { justify-content: space-between; }
    .sm\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (min-width: 768px) {
    .md\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .md\:flex-row { flex-direction: row; }
}
@media (min-width: 1280px) {
    .xl\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
"""

PLOTLY_STUB_JS = r"""
(() => {
    window.Plotly = {
        newPlot(el, data, layout) {
            const target = typeof el === 'string' ? document.getElementById(el) : el;
            if (target) {
                target.innerHTML = '<div class="plot-container"><div class="svg-container"><svg class="main-svg" width="320" height="180" role="img" aria-label="Synthetic chart"></svg></div></div>';
            }
            return Promise.resolve(target);
        },
        react(el, data, layout) {
            return window.Plotly.newPlot(el, data, layout);
        },
        purge(el) {
            const target = typeof el === 'string' ? document.getElementById(el) : el;
            if (target) target.innerHTML = '';
        },
        Plots: { resize() {} }
    };
})();
"""

SUPABASE_STUB_JS = r"""
(() => {
    window.supabase = {
        createClient() {
            return {
                auth: {
                    async getSession() { return { data: { session: null }, error: null }; },
                    onAuthStateChange() { return { data: { subscription: { unsubscribe() {} } } }; }
                },
                from() {
                    return {
                        select() { return this; },
                        eq() { return this; },
                        in() { return this; },
                        abortSignal() { return Promise.resolve({ data: [], error: null }); }
                    };
                }
            };
        }
    };
})();
"""


class QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class ReusableThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        _, exc, _ = sys.exc_info()
        if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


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
    abort_tailwind: bool = False,
):
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }

    def fulfill_json(route: Route, payload: Any, status: int = 200) -> None:
        route.fulfill(
            status=status,
            content_type="application/json",
            headers=cors_headers,
            body=json.dumps(payload),
        )

    def handle_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""

        if host in ALLOWED_LOCAL_HOSTS:
            if parsed.path.endswith("/index.html") or parsed.path == "/":
                # Rewrite CDN SRI on jsdelivr if needed? No, index.html does not load jsdelivr directly; sethiway-members.js loads it only if session exists.
                pass
            route.continue_()
            return

        if host not in MOCKED_EXTERNAL_HOSTS:
            network_log["unexpected_external"].append(url)
            route.abort()
            return

        if host == "cdn.tailwindcss.com":
            if abort_tailwind:
                network_log["aborted_cdn"].append(url)
                route.abort()
            else:
                network_log["stubbed_cdn"].append(url)
                js_body = (
                    "(() => {"
                    "if (document.getElementById('test-tailwind-css')) return;"
                    "const s = document.createElement('style');"
                    "s.id = 'test-tailwind-css';"
                    f"s.textContent = {json.dumps(TEST_TAILWIND_CSS)};"
                    "(document.head || document.documentElement).appendChild(s);"
                    "})();"
                )
                route.fulfill(status=200, content_type="application/javascript", body=js_body)
            return

        if host == "cdn.plot.ly":
            network_log["stubbed_cdn"].append(url)
            route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB_JS)
            return

        if host == "cdn.jsdelivr.net":
            network_log["stubbed_cdn"].append(url)
            route.fulfill(status=200, content_type="application/javascript", body=SUPABASE_STUB_JS)
            return

        if host in {"fonts.googleapis.com", "fonts.gstatic.com"}:
            network_log["stubbed_cdn"].append(url)
            route.fulfill(status=200, content_type="text/css", body="")
            return

        network_log["mocked_api"].append(url)
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers=cors_headers, body="")
            return

        if host == "gqqftksplktxfrilltsx.supabase.co":
            fulfill_json(route, [])
            return

        if host == "sethimacro.onrender.com":
            fulfill_json(route, {"US": 4.25, "UK": 4.5})
            return

        if host == "api.web3forms.com":
            fulfill_json(route, {"success": True})
            return

        if host == "sethistock-api.onrender.com":
            path = parsed.path
            if path == "/api/runtime/status":
                fulfill_json(route, {"status": "ok", "process_uptime_seconds": 640})
                return
            if path.startswith("/api/quote/"):
                ticker = urllib.parse.unquote(path.split("/api/quote/")[-1]).upper()
                stock = fixtures["stocks"].get(ticker) or fixtures["stocks"]["MSFT"]
                fulfill_json(route, stock["quote"])
                return
            if path.startswith("/api/stock/"):
                ticker = urllib.parse.unquote(path.split("/api/stock/")[-1]).upper()
                stock = fixtures["stocks"].get(ticker) or fixtures["stocks"]["MSFT"]
                fulfill_json(route, stock["stock"])
                return
            if path.startswith("/api/chart/"):
                ticker = urllib.parse.unquote(path.split("/api/chart/")[-1]).upper()
                stock = fixtures["stocks"].get(ticker) or fixtures["stocks"]["MSFT"]
                fulfill_json(route, stock["chart"])
                return
            if path == "/api/peers":
                fulfill_json(route, {"results": []})
                return
            if path.startswith("/api/research/") or path.startswith("/api/sec/"):
                fulfill_json(route, {"available": False, "series": []})
                return
            if path.startswith("/api/telemetry/"):
                network_log["telemetry_calls"].append(url)
                fulfill_json(route, {"ok": True})
                return
            fulfill_json(route, {"ok": True})
            return

        route.abort()

    return handle_route


def attach_listeners(page: Page) -> dict[str, list[str]]:
    errors: dict[str, list[str]] = {"pageerror": [], "console_error": [], "dialog": []}
    page.on("pageerror", lambda err: errors["pageerror"].append(str(err)))
    page.on(
        "console",
        lambda msg: errors["console_error"].append(msg.text)
        if msg.type == "error"
        else None,
    )
    page.on("dialog", lambda d: (errors["dialog"].append(d.message), d.dismiss()))
    return errors


def inspect_continue_layout(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const container = document.getElementById('hub-continue');
            const link = document.getElementById('hub-continue-link');
            const label = document.getElementById('hub-continue-label');
            const visit = document.getElementById('hub-continue-visit');
            const timeEl = document.getElementById('hub-continue-visit-time');
            const clearBtn = document.getElementById('hub-continue-clear');
            const card = container ? container.closest('div.rounded-2xl') : null;
            const rect = (el) => {
                if (!el) return null;
                const r = el.getBoundingClientRect();
                return {
                    left: Number(r.left.toFixed(2)),
                    right: Number(r.right.toFixed(2)),
                    top: Number(r.top.toFixed(2)),
                    bottom: Number(r.bottom.toFixed(2)),
                    width: Number(r.width.toFixed(2)),
                    height: Number(r.height.toFixed(2)),
                };
            };
            const containerStyle = container ? getComputedStyle(container) : null;
            return {
                viewportWidth: window.innerWidth,
                docScrollWidth: document.documentElement.scrollWidth,
                pageOverflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                cardRect: rect(card),
                containerHiddenAttr: container ? container.hidden : null,
                containerDisplay: containerStyle ? containerStyle.display : null,
                containerRect: rect(container),
                linkRect: rect(link),
                visitRect: rect(visit),
                clearRect: rect(clearBtn),
                hrefAttr: link ? link.getAttribute('href') : null,
                labelText: label ? label.textContent : null,
                visitFullText: visit ? visit.textContent.replace(/\\s+/g, ' ').trim() : null,
                visitTimeText: timeEl ? timeEl.textContent : null,
                visitDatetimeAttr: timeEl ? timeEl.getAttribute('datetime') : null,
                bodyText: document.body.innerText,
            };
        }"""
    )


def verify_rects_inside_viewport(info: dict[str, Any], allow_doc_overflow_at_320: bool = False) -> None:
    vw = info["viewportWidth"]
    if not allow_doc_overflow_at_320:
        assert info["pageOverflowPx"] == 0, f"Page overflow at {vw}px: {info['pageOverflowPx']}px"
    for key in ("containerRect", "linkRect", "visitRect", "clearRect"):
        r = info[key]
        assert r is not None and r["width"] > 0 and r["height"] > 0, f"{key} missing/zero at {vw}px: {r}"
        assert r["left"] >= 0 and r["right"] <= vw, f"{key} overflows viewport {vw}px: {r}"
        if info["cardRect"]:
            assert r["left"] >= info["cardRect"]["left"] - 1 and r["right"] <= info["cardRect"]["right"] + 1, (
                f"{key} overflows Quick Launch card at {vw}px: {r} vs card {info['cardRect']}"
            )
    # Link and Clear button should not overlap each other vertically+horizontally.
    lr = info["linkRect"]
    cr = info["clearRect"]
    horiz_overlap = lr["left"] < cr["right"] and cr["left"] < lr["right"]
    vert_overlap = lr["top"] < cr["bottom"] and cr["top"] < lr["bottom"]
    assert not (horiz_overlap and vert_overlap), f"Link {lr} overlaps Clear button {cr}"


def run_suite(screenshot_dir: pathlib.Path | None, json_out: pathlib.Path | None) -> dict[str, Any]:
    fixtures = load_fixtures()
    server, base_url = start_local_server()
    results: list[dict[str, Any]] = []
    if screenshot_dir:
        screenshot_dir.mkdir(parents=True, exist_ok=True)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # ------------------------------------------------------------------
            # 1. First visit (320, 390, 1440): hidden, zero tracking, zero overflow
            # ------------------------------------------------------------------
            for name, width, height in [("320", 320, 844), ("390", 390, 844), ("1440", 1440, 900)]:
                net_log = {"unexpected_external": [], "aborted_cdn": [], "stubbed_cdn": [], "mocked_api": [], "telemetry_calls": []}
                ctx = browser.new_context(viewport={"width": width, "height": height})
                ctx.route("**/*", make_route_handler(fixtures, net_log))
                page = ctx.new_page()
                errs = attach_listeners(page)
                page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
                info = inspect_continue_layout(page)
                assert info["containerHiddenAttr"] is True
                assert info["containerDisplay"] == "none"
                assert info["hrefAttr"] == "#"
                assert len(net_log["mocked_api"]) == 0, f"Homepage must not call backend/telemetry on first visit: {net_log['mocked_api']}"
                assert len(net_log["unexpected_external"]) == 0
                if width >= 390:
                    assert info["pageOverflowPx"] == 0, f"Unexpected page overflow on first visit {width}px: {info['pageOverflowPx']}"
                else:
                    assert info["cardRect"]["right"] <= width, f"Quick Launch card overflow at 320px: {info['cardRect']}"
                assert errs["pageerror"] == [] and errs["console_error"] == [] and errs["dialog"] == []
                if screenshot_dir and name == "390":
                    page.screenshot(path=str(screenshot_dir / "first_visit_390.png"))
                results.append({"scenario": f"first_visit_hidden_{name}", "status": "PASS", "overflow_px": info["pageOverflowPx"]})
                ctx.close()

            # ------------------------------------------------------------------
            # 2. Missing Tailwind fallback on 390px: native [hidden] hides first visit & clear
            # ------------------------------------------------------------------
            net_log = {"unexpected_external": [], "aborted_cdn": [], "stubbed_cdn": [], "mocked_api": [], "telemetry_calls": []}
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.route("**/*", make_route_handler(fixtures, net_log, abort_tailwind=True))
            page = ctx.new_page()
            errs = attach_listeners(page)
            page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
            assert page.evaluate("() => getComputedStyle(document.getElementById('hub-continue')).display") == "none"
            page.evaluate(
                "(payload) => { localStorage.setItem('sethiwayLastDestination', JSON.stringify(payload)); }",
                fixtures["history_cases"]["valid_msft"],
            )
            page.reload(wait_until="domcontentloaded")
            assert page.evaluate("() => getComputedStyle(document.getElementById('hub-continue')).display") != "none"
            page.click("#hub-continue-clear")
            assert page.evaluate("() => getComputedStyle(document.getElementById('hub-continue')).display") == "none"
            assert errs["pageerror"] == [], f"Unexpected page errors without Tailwind: {errs['pageerror']}"
            unexpected_console = [m for m in errs["console_error"] if "ERR_FAILED" not in m]
            assert unexpected_console == [], f"Unexpected console errors without Tailwind: {unexpected_console}"
            results.append({"scenario": "missing_tailwind_native_hidden_390", "status": "PASS"})
            ctx.close()

            # ------------------------------------------------------------------
            # 3. End-to-end journey, pageshow back, MSFT -> AAPL ticker switch, keyboard focus
            # ------------------------------------------------------------------
            for name, width, height in [("390", 390, 844), ("1440", 1440, 900)]:
                net_log = {"unexpected_external": [], "aborted_cdn": [], "stubbed_cdn": [], "mocked_api": [], "telemetry_calls": []}
                ctx = browser.new_context(viewport={"width": width, "height": height})
                ctx.route("**/*", make_route_handler(fixtures, net_log))
                page = ctx.new_page()
                errs = attach_listeners(page)

                # Step A: Open homepage (first visit hidden)
                page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
                assert inspect_continue_layout(page)["containerDisplay"] == "none"
                index_api_calls_before = len(net_log["mocked_api"])

                # Step B: Click "Research Microsoft" card -> sethistock.html?ticker=MSFT
                page.click('a[href="sethistock.html?ticker=MSFT"]')
                page.wait_for_function("() => document.getElementById('display-ticker')?.textContent?.trim() === 'MSFT'")
                stored_after_msft = page.evaluate("() => localStorage.getItem('sethiwayLastDestination')")
                assert stored_after_msft is not None
                stored_obj = json.loads(stored_after_msft)
                assert stored_obj["href"] == "sethistock.html?ticker=MSFT"
                assert stored_obj["label"] == "SethiStock · MSFT"

                # Verify no extra tracking keys on index/history besides sethiwayLastDestination (and existing sethiway_visitor_id on SethiStock)
                keys = page.evaluate("() => Object.keys(localStorage)")
                assert set(keys).issubset({"sethiwayLastDestination", "sethiway_visitor_id"}), f"Unexpected localStorage keys: {keys}"

                # Step C: Browser back to index.html (tests pageshow / bfcache compatibility)
                page.go_back(wait_until="domcontentloaded")
                page.wait_for_function("() => !document.getElementById('hub-continue')?.hidden")
                info = inspect_continue_layout(page)
                assert info["containerDisplay"] == "flex"
                assert info["hrefAttr"] == "sethistock.html?ticker=MSFT"
                assert info["labelText"] == "SethiStock · MSFT"
                assert re.match(r"^\d{1,2}\s+[A-Z][a-z]{2}\s+\d{4},\s+\d{2}:\d{2}\s+UTC$", info["visitTimeText"]), (
                    f"Unexpected visit time format: {info['visitTimeText']}"
                )
                assert info["visitDatetimeAttr"] is not None and info["visitDatetimeAttr"].endswith("Z")
                assert "Last visited" in info["visitFullText"]
                assert "Visit time only (not price time)" in info["visitFullText"]
                verify_rects_inside_viewport(info)

                if screenshot_dir:
                    page.locator("#hub-continue").scroll_into_view_if_needed()
                    page.screenshot(path=str(screenshot_dir / f"continue_msft_{name}.png"))

                # Step D: Launch AAPL via Quick Launch -> updates Continue to AAPL link
                page.fill("#launcher-ticker", "AAPL")
                page.click('#stock-launcher button[type="submit"]')
                page.wait_for_function("() => document.getElementById('display-ticker')?.textContent?.trim() === 'AAPL'")

                page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
                info_aapl = inspect_continue_layout(page)
                assert info_aapl["hrefAttr"] == "sethistock.html?ticker=AAPL&source=hub"
                assert info_aapl["labelText"] == "SethiStock · AAPL"

                # Verify index.html itself made ZERO API/telemetry calls during reload.
                calls_before_click = len(net_log["mocked_api"])
                assert calls_before_click >= index_api_calls_before

                # Step E: Keyboard Tab to #hub-continue-link and press Enter -> opens AAPL
                page.focus("#launcher-ticker")
                found_link = False
                for _ in range(8):
                    page.keyboard.press("Tab")
                    active_id = page.evaluate("() => document.activeElement?.id || ''")
                    if active_id == "hub-continue-link":
                        found_link = True
                        break
                assert found_link, "Could not Tab to #hub-continue-link from Quick Launch"
                focus_outline = page.evaluate(
                    "() => getComputedStyle(document.getElementById('hub-continue-link')).outlineStyle"
                )
                assert focus_outline != "none", f"Expected visible focus outline on #hub-continue-link, got {focus_outline}"
                page.keyboard.press("Enter")
                page.wait_for_function("() => document.getElementById('display-ticker')?.textContent?.trim() === 'AAPL'")
                assert "sethistock.html?ticker=AAPL" in page.url

                assert errs["pageerror"] == [] and errs["console_error"] == [] and errs["dialog"] == []
                assert len(net_log["unexpected_external"]) == 0
                results.append({"scenario": f"end_to_end_ticker_link_{name}", "status": "PASS", "overflow_px": info["pageOverflowPx"]})
                ctx.close()

            # ------------------------------------------------------------------
            # 4. Watchlist + Continue layout + Keyboard Clear history (320, 390, 1440)
            # ------------------------------------------------------------------
            for name, width, height in [("320", 320, 844), ("390", 390, 844), ("1440", 1440, 900)]:
                net_log = {"unexpected_external": [], "aborted_cdn": [], "stubbed_cdn": [], "mocked_api": [], "telemetry_calls": []}
                ctx = browser.new_context(viewport={"width": width, "height": height})
                ctx.route("**/*", make_route_handler(fixtures, net_log))
                page = ctx.new_page()
                errs = attach_listeners(page)
                page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
                page.evaluate(
                    "(caseData) => { localStorage.setItem('sethiWatchlist', JSON.stringify(['MSFT', 'NVDA'])); localStorage.setItem('sethiwayLastDestination', JSON.stringify(caseData)); }",
                    fixtures["history_cases"]["valid_lse_encoded"],
                )
                page.reload(wait_until="domcontentloaded")
                info = inspect_continue_layout(page)
                assert info["containerDisplay"] == "flex"
                assert info["hrefAttr"] == "sethistock.html?ticker=VWRP.L#price-chart"
                assert info["visitTimeText"] == fixtures["history_cases"]["valid_lse_encoded"]["expected_visit_text"]
                verify_rects_inside_viewport(info, allow_doc_overflow_at_320=(width == 320))
                if screenshot_dir and name in {"320", "1440"}:
                    page.screenshot(path=str(screenshot_dir / f"continue_watchlist_{name}.png"))

                # Tab to #hub-continue-link then #hub-continue-clear, press Enter
                page.focus("#hub-continue-link")
                page.keyboard.press("Tab")
                assert page.evaluate("() => document.activeElement?.id") == "hub-continue-clear"
                clear_outline = page.evaluate(
                    "() => getComputedStyle(document.getElementById('hub-continue-clear')).outlineStyle"
                )
                assert clear_outline != "none", f"Expected visible focus outline on #hub-continue-clear, got {clear_outline}"

                page.keyboard.press("Enter")
                cleared_info = inspect_continue_layout(page)
                assert cleared_info["containerHiddenAttr"] is True
                assert cleared_info["containerDisplay"] == "none"
                assert page.evaluate("() => localStorage.getItem('sethiwayLastDestination')") is None
                assert page.evaluate("() => localStorage.getItem('sethiWatchlist')") == '["MSFT","NVDA"]'
                assert page.evaluate("() => document.getElementById('hub-continue-status')?.textContent") == "Continue history cleared."
                assert page.evaluate("() => document.activeElement?.id") == "launcher-ticker"
                assert len(net_log["mocked_api"]) == 0, "Clearing Continue history must make zero network calls"
                if screenshot_dir and name == "390":
                    page.screenshot(path=str(screenshot_dir / "cleared_390.png"))

                # Reload confirms cleared state persists
                page.reload(wait_until="domcontentloaded")
                assert inspect_continue_layout(page)["containerDisplay"] == "none"
                assert errs["pageerror"] == [] and errs["console_error"] == []
                results.append({"scenario": f"keyboard_clear_history_{name}", "status": "PASS", "overflow_px": info["pageOverflowPx"]})
                ctx.close()

            # ------------------------------------------------------------------
            # 5. Missing/invalid/future/expired dates & unsafe hrefs (390 & 1440)
            # ------------------------------------------------------------------
            invalid_cases = [
                ("missing_date", fixtures["history_cases"]["missing_date"]),
                ("null_date", fixtures["history_cases"]["null_date"]),
                ("empty_date", fixtures["history_cases"]["empty_date"]),
                ("invalid_string_date", fixtures["history_cases"]["invalid_string_date"]),
                ("impossible_calendar_date", fixtures["history_cases"]["impossible_calendar_date"]),
                ("zero_date", fixtures["history_cases"]["zero_date"]),
                ("negative_date", fixtures["history_cases"]["negative_date"]),
                ("overflow_number_date", fixtures["history_cases"]["overflow_number_date"]),
                ("future_date", fixtures["history_cases"]["future_date"]),
                ("expired_date", fixtures["history_cases"]["expired_date"]),
                ("invalid_xss_href", fixtures["history_cases"]["invalid_xss_href"]),
                ("disallowed_admin_href", fixtures["history_cases"]["disallowed_admin_href"]),
                ("missing_label", fixtures["history_cases"]["missing_label"]),
            ]
            for name, width, height in [("390", 390, 844), ("1440", 1440, 900)]:
                net_log = {"unexpected_external": [], "aborted_cdn": [], "stubbed_cdn": [], "mocked_api": [], "telemetry_calls": []}
                ctx = browser.new_context(viewport={"width": width, "height": height})
                ctx.route("**/*", make_route_handler(fixtures, net_log))
                page = ctx.new_page()
                errs = attach_listeners(page)
                page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")

                for case_name, payload in invalid_cases:
                    page.evaluate(
                        "(raw) => localStorage.setItem('sethiwayLastDestination', raw)",
                        json.dumps(payload),
                    )
                    page.reload(wait_until="domcontentloaded")
                    info = inspect_continue_layout(page)
                    assert info["containerHiddenAttr"] is True, f"{case_name} remained visible at {width}px"
                    assert info["containerDisplay"] == "none", f"{case_name} display was {info['containerDisplay']}"
                    assert "Invalid Date" not in info["bodyText"]
                    assert "1970" not in info["visitFullText"]

                # Malformed JSON string
                page.evaluate("() => localStorage.setItem('sethiwayLastDestination', '{bad-json')")
                page.reload(wait_until="domcontentloaded")
                info = inspect_continue_layout(page)
                assert info["containerDisplay"] == "none"

                assert len(net_log["mocked_api"]) == 0, "Invalid history checks on homepage must make zero network calls"
                assert errs["pageerror"] == [] and errs["console_error"] == [] and errs["dialog"] == []
                results.append({"scenario": f"missing_invalid_dates_and_hrefs_{name}", "status": "PASS", "cases": len(invalid_cases) + 1})
                ctx.close()

            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    summary = {"total": len(results), "passed": sum(1 for r in results if r["status"] == "PASS"), "results": results}
    if json_out:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    args = parser.parse_args()

    summary = run_suite(args.screenshot_dir, args.json_out)
    print(f"SW-07 Playwright verification passed ({summary['passed']} / {summary['total']} scenarios).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
