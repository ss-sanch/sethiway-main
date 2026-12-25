#!/usr/bin/env python3
"""Offline Chromium verification for SW-39 (SethiStock pre-search panel).

Serves the repository locally over HTTP with all external hosts aborted
(minimal JS stubs only for cdn.tailwindcss.com and cdn.plot.ly). Core
SethiStock launch CSS (sethiway-header.css, research.css, stock-workspace.css)
is 100% real repository CSS.
"""

import argparse
import functools
import json
import os
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = Path(__file__).resolve().parent / "results"
VIEWPORTS = [(320, 700), (390, 844), (1440, 900)]
FIXED_NOW_MS = int(time.time() * 1000)

STUB_TAILWIND = "/* offline tailwind stub */"
STUB_PLOTLY = (
    "window.Plotly={Plots:{resize:()=>Promise.resolve()},"
    "newPlot:()=>Promise.resolve(),react:()=>Promise.resolve(),purge:()=>{}};"
)

SYNTHETIC_AAPL = {
    "ticker": "AAPL",
    "current_price": 232.45,
    "change": 1.85,
    "pct_change": 0.80,
    "fcf": 100000000000,
    "shares": 15200000000,
    "summary": "Synthetic fixture company profile for offline SW-39 testing.",
    "stats": {
        "sethi_score": 78,
        "mkt_cap": 3530000000000,
        "pe": 31.2,
        "sethi_score_breakdown": {"Positive Net Income": True},
    },
    "chart": {
        "dates": ["2026-12-01", "2026-12-15", "2026-12-23"],
        "opens": [228.0, 230.0, 231.0],
        "highs": [230.0, 232.0, 233.0],
        "lows": [227.5, 229.0, 230.2],
        "closes": [229.5, 231.2, 232.45],
    },
    "_meta": {"source": "fixture", "analysis_degraded": False, "served_from_cache": False},
}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def make_router(port: int, external_log: list, api_mode: str = "fail"):
    origin = f"http://127.0.0.1:{port}/"

    def handle(route):
        url = route.request.url
        if url.startswith(origin):
            route.continue_()
            return
        external_log.append(url)
        if "cdn.tailwindcss.com" in url:
            route.fulfill(status=200, content_type="application/javascript", body=STUB_TAILWIND)
        elif "cdn.plot.ly" in url:
            route.fulfill(status=200, content_type="application/javascript", body=STUB_PLOTLY)
        elif api_mode == "fixture" and "/api/stock/" in url and "AAPL" in url.upper():
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(SYNTHETIC_AAPL),
            )
        elif api_mode == "fixture" and "/health" in url:
            route.fulfill(status=200, content_type="application/json", body='{"status":"ok"}')
        elif api_mode == "fixture" and "/api/quote/" in url and "AAPL" in url.upper():
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({
                    "ticker": "AAPL",
                    "current_price": 232.45,
                    "change": 1.85,
                    "pct_change": 0.80,
                    "quote_updated_at": "2026-12-24T12:00:00Z",
                }),
            )
        elif "/api/telemetry/" in url:
            route.fulfill(status=204, body="")
        else:
            route.abort()

    return handle


def measure_panel(page):
    return page.evaluate(
        """() => {
            const start = document.querySelector('.stock-start');
            const h2 = document.getElementById('start-heading');
            const tb = document.querySelector('.stock-toolbar');
            const search = document.getElementById('search-form');
            const wl = document.getElementById('watchlist-ribbon');
            const sr = start ? start.getBoundingClientRect() : null;
            const tbr = tb ? tb.getBoundingClientRect() : null;
            const h2cs = h2 ? getComputedStyle(h2) : null;
            const hidden = !start || getComputedStyle(start).display === 'none';
            const links = start ? [...start.querySelectorAll('a')].filter(a => !a.closest('[hidden]')).map(a => ({
                text: a.innerText.replace(/\\s+/g, ' ').trim(),
                href: a.getAttribute('href'),
                h: Math.round(a.getBoundingClientRect().height),
            })) : [];
            const wlButtons = [...document.querySelectorAll('#watchlist-container button')].map(b => ({
                text: b.textContent,
                type: b.getAttribute('type'),
                ariaLabel: b.getAttribute('aria-label'),
            }));
            return {
                overflowX: document.documentElement.scrollWidth - window.innerWidth,
                scrollW: document.documentElement.scrollWidth,
                innerW: window.innerWidth,
                toolbarH: tbr ? Math.round(tbr.height) : 0,
                searchH: search ? Math.round(search.getBoundingClientRect().height) : 0,
                startVisible: !hidden,
                startState: start?.dataset?.state || null,
                startTop: sr ? Math.round(sr.top) : 0,
                startH: sr ? Math.round(sr.height) : 0,
                startBottom: sr ? Math.round(sr.bottom) : 0,
                h2Text: h2?.textContent?.trim() || '',
                h2FontSize: h2cs?.fontSize || '',
                h2H: h2 ? Math.round(h2.getBoundingClientRect().height) : 0,
                links,
                wlRole: wl?.getAttribute('role'),
                wlLabel: wl?.getAttribute('aria-label'),
                wlGroupLabel: document.getElementById('watchlist-container')?.getAttribute('aria-label'),
                wlButtons,
                recentTickers: [...document.querySelectorAll('#start-recent-list strong')].map(n => n.textContent),
                recentMeta: [...document.querySelectorAll('#start-recent-list small')].map(n => n.textContent),
                exampleTickers: [...document.querySelectorAll('#start-examples-list a')].map(a => a.getAttribute('href')),
                savedSummary: document.getElementById('start-saved-summary')?.textContent || '',
                savedVisible: !document.getElementById('start-saved-group')?.hidden,
                clearVisible: !document.getElementById('start-clear-recent')?.hidden,
                focusWlVisible: !document.getElementById('start-focus-watchlist')?.hidden,
                emptyNoteVisible: !document.getElementById('start-empty-note')?.hidden,
                accountLabel: document.getElementById('start-account-link')?.textContent?.trim() || '',
                h1SpanColor: getComputedStyle(document.querySelector('.stock-toolbar h1 span')).color,
            };
        }"""
    )


def run_baseline(browser, port: int, shot_dir: Path | None):
    measurements = {}
    for width, height in VIEWPORTS:
        ctx = browser.new_context(viewport={"width": width, "height": height})
        page = ctx.new_page()
        ext = []
        page.route("**/*", make_router(port, ext))
        page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
        page.wait_for_timeout(250)
        measurements[str(width)] = measure_panel(page)
        measurements[str(width)]["externalRequests"] = len(ext)
        if shot_dir:
            page.screenshot(path=str(shot_dir / f"baseline-empty-{width}.png"), full_page=False)
        ctx.close()
    return {"mode": "baseline", "empty": measurements}


def run_verify(browser, port: int, shot_dir: Path | None):
    checks = []
    measurements = {"empty": {}, "returning": {}, "watchlistOnly": {}, "longTicker": {}}

    def check(name, cond, detail=""):
        checks.append({"name": name, "ok": bool(cond), "detail": detail})
        status = "PASS" if cond else "FAIL"
        print(f"{status}: {name}" + (f" ({detail})" if detail and not cond else ""))

    # 1. Empty first-visit across 320 / 390 / 1440 px
    for width, height in VIEWPORTS:
        ctx = browser.new_context(viewport={"width": width, "height": height})
        page = ctx.new_page()
        ext, errors = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/*", make_router(port, ext))
        page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
        page.wait_for_timeout(250)
        m = measure_panel(page)
        quote_reqs = [u for u in ext if "/api/stock/" in u or "/api/quote/" in u or "public_snapshots" in u]
        measurements["empty"][str(width)] = {**m, "quoteRequests": len(quote_reqs), "externalRequests": len(ext)}
        check(f"empty-{width}-no-overflow", m["overflowX"] == 0, f"overflowX={m['overflowX']}")
        check(f"empty-{width}-no-pageerror", len(errors) == 0, str(errors))
        check(f"empty-{width}-no-quote-requests", len(quote_reqs) == 0, str(quote_reqs))
        check(f"empty-{width}-compact-height", m["startH"] < 280, f"startH={m['startH']}")
        check(f"empty-{width}-four-examples-internal-arrow", len(m["links"]) == 4 and all("→" in l["text"] and "↗" not in l["text"] for l in m["links"]), str(m["links"]))
        check(f"empty-{width}-blue-title-preserved", m["h1SpanColor"] == "rgb(37, 99, 235)", m["h1SpanColor"])
        check(f"empty-{width}-watchlist-region-label", m["wlRole"] == "region" and m["wlLabel"] == "Saved watchlist", str(m))
        check(f"empty-{width}-touch-target-height", all(l["h"] >= 40 for l in m["links"]), str(m["links"]))
        if shot_dir:
            page.screenshot(path=str(shot_dir / f"verify-empty-{width}.png"), full_page=False)
        ctx.close()

    # 2. Returning guest with recent (lastDest + sethiStockRecent) + watchlist across 320 / 390 / 1440 px
    seed_returning = {
        "sethiWatchlist": json.dumps(["MSFT", "NVDA"]),
        "sethiwayLastDestination": json.dumps({
            "href": "sethistock.html?ticker=MSFT#valuation",
            "label": "SethiStock · MSFT · Valuations",
            "updatedAt": FIXED_NOW_MS - 2 * 86400000,
        }),
        "sethiStockRecent": json.dumps([
            {"ticker": "GOOGL", "updatedAt": FIXED_NOW_MS - 4 * 86400000},
            {"ticker": "MSFT", "updatedAt": FIXED_NOW_MS - 5 * 86400000},
        ]),
    }
    for width, height in VIEWPORTS:
        ctx = browser.new_context(viewport={"width": width, "height": height})
        page = ctx.new_page()
        ext, errors = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/*", make_router(port, ext))
        page.add_init_script(f"Object.entries({json.dumps(seed_returning)}).forEach(([k,v]) => localStorage.setItem(k, v));")
        page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
        page.wait_for_timeout(250)
        m = measure_panel(page)
        quote_reqs = [u for u in ext if "/api/stock/" in u or "/api/quote/" in u or "public_snapshots" in u]
        measurements["returning"][str(width)] = {**m, "quoteRequests": len(quote_reqs)}
        check(f"returning-{width}-no-overflow", m["overflowX"] == 0, f"overflowX={m['overflowX']}")
        check(f"returning-{width}-no-pageerror", len(errors) == 0, str(errors))
        check(f"returning-{width}-no-quote-requests", len(quote_reqs) == 0, str(quote_reqs))
        check(f"returning-{width}-deduped-recent", m["recentTickers"] == ["MSFT", "GOOGL"], str(m["recentTickers"]))
        check(f"returning-{width}-no-duplicate-watchlist-list", all("NVDA" not in href and "MSFT" not in href for href in m["exampleTickers"]), str(m["exampleTickers"]))
        check(f"returning-{width}-saved-summary", m["savedSummary"] == "2 tickers saved on this device" and m["accountLabel"] == "Sign in to sync →", f"{m['savedSummary']} | {m['accountLabel']}")
        check(f"returning-{width}-msft-marked-saved", "Saved" in m["recentMeta"][0] and "Visited " in m["recentMeta"][0], str(m["recentMeta"]))
        check(f"returning-{width}-watchlist-buttons-accessible", all(b["type"] == "button" and b["ariaLabel"].startswith("Analyse ") for b in m["wlButtons"]), str(m["wlButtons"]))
        if shot_dir:
            page.screenshot(path=str(shot_dir / f"verify-returning-{width}.png"), full_page=False)
        ctx.close()

    # 3. Signed-out watchlist-only + Go to watchlist keyboard focus shortcut
    for width, height in [(390, 844), (1440, 900)]:
        ctx = browser.new_context(viewport={"width": width, "height": height})
        page = ctx.new_page()
        ext = []
        page.route("**/*", make_router(port, ext))
        page.add_init_script("localStorage.setItem('sethiWatchlist', JSON.stringify(['TSLA', 'META']));")
        page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
        page.wait_for_timeout(250)
        m = measure_panel(page)
        measurements["watchlistOnly"][str(width)] = m
        check(f"watchlist-only-{width}-no-recent-no-clear", not m["clearVisible"] and len(m["recentTickers"]) == 0, str(m))
        check(f"watchlist-only-{width}-all-four-examples-preserved", len(m["exampleTickers"]) == 4, str(m["exampleTickers"]))
        page.click("#start-focus-watchlist")
        focused = page.evaluate("() => document.activeElement?.textContent || ''")
        check(f"watchlist-only-{width}-focus-shortcut", focused == "TSLA", f"focused={focused}")
        ctx.close()

    # 4. Keyboard Clear recent removes stock destination and returns focus to ticker-input
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    ext = []
    page.route("**/*", make_router(port, ext))
    page.add_init_script(f"""
        localStorage.setItem('sethiwayLastDestination', JSON.stringify({{href: 'sethistock.html?ticker=MSFT#valuation', updatedAt: {FIXED_NOW_MS - 3600000}}}));
        localStorage.setItem('sethiStockRecent', JSON.stringify([{{ticker: 'GOOGL', updatedAt: {FIXED_NOW_MS - 7200000}}}]));
    """)
    page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
    page.wait_for_timeout(250)
    page.focus("#start-clear-recent")
    page.keyboard.press("Enter")
    page.wait_for_timeout(150)
    after_clear = page.evaluate("""() => ({
        activeId: document.activeElement?.id,
        recentKey: localStorage.getItem('sethiStockRecent'),
        lastDest: localStorage.getItem('sethiwayLastDestination'),
        state: document.getElementById('stock-start')?.dataset?.state,
        heading: document.getElementById('start-heading')?.textContent,
    })""")
    check("keyboard-clear-recent-focus-and-state",
          after_clear["activeId"] == "ticker-input"
          and after_clear["recentKey"] is None
          and (after_clear["lastDest"] is None or "ticker=" not in after_clear["lastDest"])
          and after_clear["state"] == "empty",
          str(after_clear))
    ctx.close()

    # 4b. Migrating prior sethiwayLastDestination survives a second bare-page refresh
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    ext = []
    page.route("**/*", make_router(port, ext))
    page.add_init_script(f"""
        if (!sessionStorage.getItem('seeded4b')) {{
            sessionStorage.setItem('seeded4b', '1');
            localStorage.setItem('sethiwayLastDestination', JSON.stringify({{href: 'sethistock.html?ticker=MSFT#valuation', updatedAt: {FIXED_NOW_MS - 86400000}}}));
        }}
    """)
    page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
    page.wait_for_timeout(200)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_timeout(200)
    reloaded = measure_panel(page)
    check("prior-destination-survives-reload", reloaded["recentTickers"] == ["MSFT"], str(reloaded["recentTickers"]))
    ctx.close()

    # 5. Long ticker + corrupt JSON + future timestamp across 320 / 390 / 1440 px
    for width, height in VIEWPORTS:
        ctx = browser.new_context(viewport={"width": width, "height": height})
        page = ctx.new_page()
        ext, errors = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/*", make_router(port, ext))
        page.add_init_script(f"""
            localStorage.setItem('sethiWatchlist', '{{bad-json');
            localStorage.setItem('sethiwayLastDestination', JSON.stringify({{href: 'sethistock.html?ticker=FUTURE', updatedAt: {FIXED_NOW_MS + 86400000}}}));
            localStorage.setItem('sethiStockRecent', JSON.stringify([{{ticker: 'VERYLONGTICKER.LON', updatedAt: {FIXED_NOW_MS - 3600000}}}]));
        """)
        page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
        page.wait_for_timeout(250)
        m = measure_panel(page)
        measurements["longTicker"][str(width)] = m
        check(f"long-corrupt-{width}-no-overflow", m["overflowX"] == 0, f"overflowX={m['overflowX']}")
        check(f"long-corrupt-{width}-no-pageerror", len(errors) == 0, str(errors))
        check(f"long-corrupt-{width}-future-rejected", m["recentTickers"] == ["VERYLONGTICKER.LON"], str(m["recentTickers"]))
        ctx.close()

    # 6. Blocked localStorage never throws during load or render
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    ext, errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", make_router(port, ext))
    page.add_init_script("""
        Object.defineProperty(window, 'localStorage', {
            get() { throw new Error('SecurityError: blocked'); }
        });
    """)
    page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
    page.wait_for_timeout(250)
    m = measure_panel(page)
    check("blocked-storage-empty-state-works", m["startVisible"] and m["state"] if "state" in m else m["startState"] == "empty", str(m))
    check("blocked-storage-no-pageerror", len(errors) == 0, str(errors))
    ctx.close()

    # 7. Confirmed analysis records recent; failed search does NOT record recent
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    ext = []
    page.route("**/*", make_router(port, ext, api_mode="fixture"))
    page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
    page.wait_for_timeout(200)
    page.evaluate("() => window.dispatchEvent(new CustomEvent('sethistock:analysis-start', { detail: { ticker: 'FAILCO', sequence: 1 } }))")
    after_start = page.evaluate("() => localStorage.getItem('sethiStockRecent')")
    check("failed-start-not-recorded", after_start is None, str(after_start))
    page.evaluate("() => window.dispatchEvent(new CustomEvent('sethistock:analysis-ready', { detail: { ticker: 'AAPL', sequence: 2 } }))")
    page.wait_for_timeout(100)
    after_ready = page.evaluate("() => JSON.parse(localStorage.getItem('sethiStockRecent') || '[]').map(x => x.ticker)")
    check("confirmed-ready-recorded", after_ready == ["AAPL"], str(after_ready))
    ctx.close()

    # 8. Simulated signed-in member states (empty, populated, error)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    ext = []
    page.route("**/*", make_router(port, ext))
    page.goto(f"http://127.0.0.1:{port}/sethistock.html", wait_until="domcontentloaded")
    page.wait_for_timeout(200)
    signed_in_empty = page.evaluate("""() => {
        window.SethiWayMembers = {
            session: { user: { id: 'sim-1' } },
            readWatchlist: () => [],
            hasStoredSession: () => true,
            watchlistError: null
        };
        window.dispatchEvent(new Event('sethiway:member-change'));
        return {
            summary: document.getElementById('start-saved-summary')?.textContent,
            account: document.getElementById('start-account-link')?.textContent?.trim(),
            focusHidden: document.getElementById('start-focus-watchlist')?.hidden
        };
    }""")
    check("simulated-signed-in-empty", signed_in_empty["summary"] == "No saved tickers in your account yet." and signed_in_empty["account"] == "My Workspace →" and signed_in_empty["focusHidden"], str(signed_in_empty))

    signed_in_error = page.evaluate("""() => {
        window.SethiWayMembers = {
            session: { user: { id: 'sim-1' } },
            readWatchlist: () => [],
            hasStoredSession: () => true,
            watchlistError: 'Your saved tickers are temporarily unavailable.'
        };
        window.dispatchEvent(new Event('sethiway:member-change'));
        return {
            summary: document.getElementById('start-saved-summary')?.textContent,
            mode: document.getElementById('start-saved-summary')?.dataset?.mode
        };
    }""")
    check("simulated-signed-in-error", signed_in_error["mode"] == "error" and "temporarily unavailable" in signed_in_error["summary"], str(signed_in_error))
    ctx.close()

    passed = sum(1 for c in checks if c["ok"])
    failed = len(checks) - passed
    print(f"\nSW-39 browser suite: {passed}/{len(checks)} PASS, {failed} FAIL")
    return {"mode": "verify", "passed": passed, "failed": failed, "checks": checks, "measurements": measurements}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "verify"], required=True)
    parser.add_argument("--executable-path", default="/usr/bin/google-chrome")
    parser.add_argument("--screenshot-dir", default=None)
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    shot_dir = Path(args.screenshot_dir) if args.screenshot_dir else None
    if shot_dir:
        shot_dir.mkdir(parents=True, exist_ok=True)

    server, port = start_server(ROOT)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=args.executable_path, args=["--no-sandbox"])
            result = run_baseline(browser, port, shot_dir) if args.mode == "baseline" else run_verify(browser, port, shot_dir)
            browser.close()
    finally:
        server.shutdown()

    out_path = RESULTS_DIR / f"{args.mode}-browser.json"
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.mode == "verify" and result["failed"] > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
