#!/usr/bin/env python3
"""Offline fixture suite for SW-40 (SethiStock long watchlist overflow).

Compares the working branch against the pinned base commit a3079e0196cfd2ca05afdd69acc8982d3f4608f9
at 320, 390, 768, 1020 and 1440 CSS px plus simulated 200% zoom viewports.
All external requests (CDNs, Supabase, Render API) are intercepted and either aborted
or fulfilled with deterministic synthetic fixtures.
"""

from __future__ import annotations

import argparse
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import tempfile
import threading
from functools import partial
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
BASE_SHA = "a3079e0196cfd2ca05afdd69acc8982d3f4608f9"

SYNTHETIC_TICKERS = [
    "MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "BRK.B", "LLY", "AVGO",
    "JPM", "V", "UNH", "XOM", "MA", "COST", "HD", "PG", "JNJ", "NFLX",
    "ABBV", "CRM", "BAC", "ORCL", "CVX", "KO", "PEP", "WMT", "VOD.L", "LONGEXAMPLETICKER123",
]


def make_analysis_payload(ticker: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "name": f"{ticker} Synthetic Corp",
        "current_price": 250.25,
        "previous_close": 247.75,
        "change": 2.50,
        "change_pct": 1.01,
        "currency": "USD",
        "quote_updated_at": "2026-12-24T16:00:00Z",
        "analysis_updated_at": "2026-12-24T16:00:00Z",
        "summary": f"Synthetic company fixture for {ticker} offline SW-40 verification.",
        "stats": {
            "pe": 24.5,
            "market_cap": 150000000000,
            "beta": 1.1,
            "dividend_yield": 0.008,
            "high_52w": 270.0,
            "low_52w": 195.0,
            "sethi_score": 76,
        },
        "chart": {
            "dates": ["2026-12-18", "2026-12-19", "2026-12-22", "2026-12-23", "2026-12-24"],
            "open": [244, 245, 246, 248, 249],
            "high": [246, 247, 249, 250, 251],
            "low": [242, 243, 245, 246, 248],
            "close": [245, 246, 248, 247.75, 250.25],
            "volume": [1000000, 1100000, 1050000, 980000, 1200000],
        },
        "financials": {},
        "peers": [],
    }


def make_chart_payload(ticker: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "period": "1y",
        "interval": "1d",
        "dates": ["2026-12-18", "2026-12-19", "2026-12-22", "2026-12-23", "2026-12-24"],
        "open": [244, 245, 246, 248, 249],
        "high": [246, 247, 249, 250, 251],
        "low": [242, 243, 245, 246, 248],
        "close": [245, 246, 248, 247.75, 250.25],
        "volume": [1000000, 1100000, 1050000, 980000, 1200000],
        "current_price": 250.25,
        "previous_close": 247.75,
        "quote_updated_at": "2026-12-24T16:00:00Z",
    }


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


class ThreadedServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def start_server(directory: Path) -> tuple[ThreadedServer, int]:
    handler = partial(QuietHandler, directory=str(directory))
    server = ThreadedServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def extract_base_snapshot(dest: Path) -> None:
    files = [
        "sethistock.html",
        "stock-workspace.css",
        "stock-workspace.js",
        "sethiway-header.css",
        "research.css",
        "sethiway-members.js",
        "tool-navigation.js",
        "style.css",
        "logo.png",
    ]
    for name in files:
        blob = subprocess.run(
            ["git", "show", f"{BASE_SHA}:{name}"],
            cwd=REPO_ROOT,
            capture_output=True,
            check=False,
        )
        if blob.returncode == 0:
            (dest / name).write_bytes(blob.stdout)


def check_inline_script_syntax(html_path: Path) -> None:
    html = html_path.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.S | re.I)
    assert scripts, "No inline scripts found in sethistock.html"
    with tempfile.TemporaryDirectory() as tmp:
        for idx, code in enumerate(scripts):
            script_file = Path(tmp) / f"inline_{idx}.js"
            script_file.write_text(code, encoding="utf-8")
            proc = subprocess.run(["node", "--check", str(script_file)], capture_output=True, text=True)
            assert proc.returncode == 0, f"Inline script #{idx} failed syntax check:\n{proc.stderr}"


def install_offline_routes(page: Page, port: int, api_requests: list[str]) -> None:
    local_prefix = f"http://127.0.0.1:{port}"

    def handle(route: Any) -> None:
        url = route.request.url
        if url.startswith(local_prefix):
            route.continue_()
            return
        parsed = urlparse(url)
        if "sethistock-api.onrender.com" in parsed.netloc:
            api_requests.append(url)
            qs = parse_qs(parsed.query)
            ticker = (qs.get("ticker") or parsed.path.rstrip("/").split("/")[-1:] or ["MSFT"])[0].upper()
            if "runtime/status" in parsed.path:
                body = {"process_uptime_seconds": 3600, "status": "ok"}
            elif "telemetry" in parsed.path:
                body = {"ok": True}
            elif "chart" in parsed.path:
                body = make_chart_payload(ticker)
            elif "quote" in parsed.path:
                body = {
                    "ticker": ticker,
                    "current_price": 250.25,
                    "change": 2.50,
                    "pct_change": 1.01,
                    "quote_updated_at": "2026-12-24T16:00:00Z",
                }
            elif "suggest" in parsed.path or "autocomplete" in parsed.path or "search" in parsed.path:
                body = []
            elif "financial" in parsed.path:
                body = {"ticker": ticker, "annual": [], "quarterly": []}
            elif "peer" in parsed.path:
                body = {"ticker": ticker, "peers": []}
            else:
                body = make_analysis_payload(ticker)
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
            return
        if "supabase.co" in parsed.netloc:
            route.fulfill(status=200, content_type="application/json", body="[]")
            return
        route.abort()

    page.route("**/*", handle)


def measure_ribbon(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const docOverflow = document.documentElement.scrollWidth - document.documentElement.clientWidth;
            const toolbar = document.querySelector('.stock-toolbar');
            const ribbon = document.getElementById('watchlist-ribbon');
            const container = document.getElementById('watchlist-container');
            const toggle = document.getElementById('watchlist-toggle-btn');
            const drawer = document.getElementById('watchlist-drawer');
            const startCard = document.querySelector('.stock-start');
            const tRect = toolbar.getBoundingClientRect();
            const rRect = ribbon.getBoundingClientRect();
            const cRect = container.getBoundingClientRect();
            const cStyle = getComputedStyle(container);
            const chips = Array.from(container.querySelectorAll('button')).filter(b => !b.hidden && getComputedStyle(b).display !== 'none');
            const clippedChips = [];
            for (const b of chips) {
                const br = b.getBoundingClientRect();
                if (
                    br.left < cRect.left - 0.5 ||
                    br.right > cRect.right + 0.5 ||
                    br.top < cRect.top - 0.5 ||
                    br.bottom > cRect.bottom + 0.5 ||
                    br.right > rRect.right + 0.5
                ) {
                    clippedChips.push(b.textContent);
                }
            }
            const toggleVisible = Boolean(toggle && !toggle.hidden && getComputedStyle(toggle).display !== 'none');
            const toggleRect = toggleVisible ? toggle.getBoundingClientRect() : null;
            const toggleClipped = toggleVisible
                ? (toggleRect.right > rRect.right + 0.5 || toggleRect.left < rRect.left - 0.5)
                : false;
            const containerVisible = !container.hidden && getComputedStyle(container).display !== 'none';
            const overlapToggle = (toggleVisible && containerVisible) ? (cRect.right > toggleRect.left + 0.5) : false;
            const drawerVisible = Boolean(drawer && !drawer.hidden && getComputedStyle(drawer).display !== 'none');
            const drawerRect = drawerVisible ? drawer.getBoundingClientRect() : null;
            const drawerItems = drawer ? Array.from(drawer.querySelectorAll('button.watchlist-drawer__chip')) : [];
            const drawerList = document.getElementById('watchlist-drawer-list');
            const drawerHOverflow = (drawerVisible && drawerList) ? (drawerList.scrollWidth - drawerList.clientWidth) : 0;
            return {
                docOverflow,
                toolbarHeight: Math.round(tRect.height * 10) / 10,
                startTop: startCard ? Math.round(startCard.getBoundingClientRect().top * 10) / 10 : null,
                ribbonWidth: Math.round(rRect.width * 10) / 10,
                ribbonHeight: Math.round(rRect.height * 10) / 10,
                ribbonVisibility: getComputedStyle(ribbon).visibility,
                containerVisible,
                containerScrollWidth: container.scrollWidth,
                containerClientWidth: container.clientWidth,
                containerScrollHeight: container.scrollHeight,
                containerClientHeight: container.clientHeight,
                overflowX: cStyle.overflowX,
                scrollbarWidth: cStyle.scrollbarWidth,
                visibleChipCount: chips.length,
                visibleChipLabels: chips.map(b => b.textContent),
                clippedChips,
                toggleVisible,
                toggleText: toggleVisible ? toggle.textContent.trim() : null,
                toggleX: toggleRect ? Math.round(toggleRect.left * 10) / 10 : null,
                toggleWidth: toggleRect ? Math.round(toggleRect.width * 10) / 10 : null,
                toggleClipped,
                overlapToggle,
                drawerVisible,
                drawerItemCount: drawerItems.length,
                drawerRight: drawerRect ? Math.round(drawerRect.right * 10) / 10 : null,
                drawerLeft: drawerRect ? Math.round(drawerRect.left * 10) / 10 : null,
                drawerHOverflow,
                overflowCountAttr: ribbon.dataset.overflowCount ?? null,
                visibleCountAttr: ribbon.dataset.visibleCount ?? null,
                totalCountAttr: ribbon.dataset.totalCount ?? null,
                activeTag: document.activeElement?.id || document.activeElement?.tagName,
            };
        }"""
    )


def run_suite(screenshot_dir: Path | None) -> dict[str, Any]:
    check_inline_script_syntax(REPO_ROOT / "sethistock.html")
    report: dict[str, Any] = {
        "base_sha": BASE_SHA,
        "syntax_check": "PASS",
        "baseline_matrix": [],
        "updated_matrix": [],
        "zoom_matrix": [],
        "long_ticker_checks": [],
        "interaction_checks": [],
        "assertions_passed": 0,
        "console_errors": [],
        "page_errors": [],
    }

    def ok(condition: bool, msg: str) -> None:
        if not condition:
            raise AssertionError(msg)
        report["assertions_passed"] += 1

    def record_errors(page: Page) -> None:
        def on_console(msg: Any) -> None:
            if msg.type != "error":
                return
            text = msg.text
            # Expected offline abort messages from intercepted external CDNs/fonts.
            if "ERR_FAILED" in text or "ERR_BLOCKED_BY_CLIENT" in text:
                return
            report["console_errors"].append(text)

        page.on("console", on_console)
        page.on("pageerror", lambda err: report["page_errors"].append(str(err)))

    with tempfile.TemporaryDirectory() as base_tmp:
        base_dir = Path(base_tmp)
        extract_base_snapshot(base_dir)
        base_srv, base_port = start_server(base_dir)
        head_srv, head_port = start_server(REPO_ROOT)

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    executable_path="/usr/bin/google-chrome",
                    args=["--no-sandbox", "--disable-dev-shm-usage"],
                )

                # 1. Baseline measurements at 320, 390, 1020 and 1440 px
                for width, height in [(320, 740), (390, 844), (1020, 800), (1440, 900)]:
                    for count in [0, 1, 12, 30]:
                        ctx = browser.new_context(viewport={"width": width, "height": height})
                        page = ctx.new_page()
                        install_offline_routes(page, base_port, [])
                        tickers = SYNTHETIC_TICKERS[:count]
                        page.add_init_script(f"localStorage.setItem('sethiWatchlist', {json.dumps(json.dumps(tickers))});")
                        page.goto(f"http://127.0.0.1:{base_port}/sethistock.html", wait_until="domcontentloaded")
                        page.wait_for_timeout(120)
                        m = page.evaluate(
                            """() => {
                                const c = document.getElementById('watchlist-container');
                                const r = document.getElementById('watchlist-ribbon');
                                const t = document.querySelector('.stock-toolbar');
                                const cr = c.getBoundingClientRect();
                                const btns = Array.from(c.querySelectorAll('button'));
                                const clipped = btns.filter(b => {
                                    const br = b.getBoundingClientRect();
                                    return br.right > cr.right + 0.5 || br.left < cr.left - 0.5;
                                }).length;
                                return {
                                    docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                                    toolbarHeight: Math.round(t.getBoundingClientRect().height * 10) / 10,
                                    scrollWidth: c.scrollWidth,
                                    clientWidth: c.clientWidth,
                                    overflowX: getComputedStyle(c).overflowX,
                                    buttonCount: btns.length,
                                    clippedCount: clipped,
                                    ribbonWidth: Math.round(r.getBoundingClientRect().width * 10) / 10,
                                };
                            }"""
                        )
                        m.update({"width": width, "count": count})
                        report["baseline_matrix"].append(m)
                        ctx.close()

                # 2. Updated matrix at 320, 390, 768, 1020 and 1440 px with 0, 1, 12, 30 items
                for width, height in [(320, 740), (390, 844), (768, 900), (1020, 800), (1440, 900)]:
                    heights_seen: set[float] = set()
                    for count in [0, 1, 12, 30]:
                        ctx = browser.new_context(viewport={"width": width, "height": height})
                        page = ctx.new_page()
                        record_errors(page)
                        install_offline_routes(page, head_port, [])
                        tickers = SYNTHETIC_TICKERS[:count]
                        page.add_init_script(f"localStorage.setItem('sethiWatchlist', {json.dumps(json.dumps(tickers))});")
                        page.goto(f"http://127.0.0.1:{head_port}/sethistock.html", wait_until="domcontentloaded")
                        page.wait_for_timeout(120)

                        m = measure_ribbon(page)
                        m.update({"width": width, "height": height, "count": count})
                        report["updated_matrix"].append(m)
                        heights_seen.add(m["toolbarHeight"])

                        ok(m["docOverflow"] <= 0, f"{width}px count={count}: page overflow {m['docOverflow']}px")
                        ok(m["overflowX"] == "hidden", f"{width}px count={count}: expected overflow-x hidden, got {m['overflowX']}")
                        ok(m["scrollbarWidth"] != "thin", f"{width}px count={count}: legacy thin scrollbar still set")
                        if m["containerVisible"]:
                            ok(m["containerScrollWidth"] <= m["containerClientWidth"] + 1,
                               f"{width}px count={count}: container scrollWidth {m['containerScrollWidth']} > clientWidth {m['containerClientWidth']}")
                        ok(not m["clippedChips"], f"{width}px count={count}: clipped chips {m['clippedChips']}")
                        ok(not m["toggleClipped"], f"{width}px count={count}: toggle button clipped")
                        ok(not m["overlapToggle"], f"{width}px count={count}: chips container overlaps toggle")

                        if count == 0:
                            ok(not m["toggleVisible"], f"{width}px count=0: toggle should be hidden")
                            ok(m["visibleChipCount"] == 0, f"{width}px count=0: no chips expected")
                        elif count == 1:
                            ok(not m["toggleVisible"], f"{width}px count=1: single MSFT should fit without toggle")
                            ok(m["visibleChipLabels"] == ["MSFT"], f"{width}px count=1: MSFT should show")
                        else:
                            ok(m["toggleVisible"], f"{width}px count={count}: Show all toggle expected")
                            ok(m["toggleText"] == f"Show all ({count}) saved tickers",
                               f"{width}px count={count}: unexpected toggle text {m['toggleText']!r}")
                            start_before = m["startTop"]
                            toolbar_before = m["toolbarHeight"]
                            toggle_x_before = m["toggleX"]
                            toggle_w_before = m["toggleWidth"]

                            # Expand drawer and check zero layout shift + full reachability + zero horizontal overflow
                            page.click("#watchlist-toggle-btn")
                            page.wait_for_timeout(80)
                            expanded = measure_ribbon(page)
                            ok(expanded["drawerVisible"], f"{width}px count={count}: drawer did not open")
                            ok(expanded["drawerItemCount"] == count,
                               f"{width}px count={count}: drawer has {expanded['drawerItemCount']} items")
                            ok(expanded["docOverflow"] <= 0, f"{width}px count={count} expanded: doc overflow {expanded['docOverflow']}px")
                            ok(expanded["drawerHOverflow"] <= 0, f"{width}px count={count} expanded: drawer horizontal overflow {expanded['drawerHOverflow']}px")
                            ok(expanded["drawerLeft"] >= 0 and expanded["drawerRight"] <= width + 0.5,
                               f"{width}px count={count} expanded: drawer out of viewport ({expanded['drawerLeft']}..{expanded['drawerRight']})")
                            ok(expanded["toolbarHeight"] == toolbar_before, f"{width}px count={count}: toolbar jumped when opening drawer")
                            ok(expanded["startTop"] == start_before, f"{width}px count={count}: start section jumped when opening drawer")
                            ok(expanded["toggleX"] == toggle_x_before and expanded["toggleWidth"] == toggle_w_before,
                               f"{width}px count={count}: toggle shifted when expanding ({toggle_x_before}/{toggle_w_before} -> {expanded['toggleX']}/{expanded['toggleWidth']})")

                            # Touch target height check inside mobile drawer
                            if width <= 767:
                                min_chip_h = page.evaluate(
                                    "() => Math.min(...Array.from(document.querySelectorAll('#watchlist-drawer-list button')).map(b => b.getBoundingClientRect().height))"
                                )
                                ok(min_chip_h >= 44, f"{width}px count={count}: drawer touch target height {min_chip_h} < 44px")

                            if screenshot_dir and ((width in (390, 1440) and count == 30) or (width == 320 and count == 12)):
                                page.screenshot(path=str(screenshot_dir / f"after_{width}_{count}_open.png"))

                            # Close via Close button
                            page.click("#watchlist-drawer-close")
                            page.wait_for_timeout(60)
                            closed = measure_ribbon(page)
                            ok(not closed["drawerVisible"], f"{width}px count={count}: drawer did not close")
                            ok(closed["activeTag"] == "watchlist-toggle-btn", f"{width}px count={count}: focus did not return to toggle")

                            if screenshot_dir and ((width in (390, 1440) and count == 30) or (width == 320 and count == 12)):
                                page.screenshot(path=str(screenshot_dir / f"after_{width}_{count}_closed.png"))

                        ctx.close()

                    ok(len(heights_seen) == 1, f"{width}px: toolbar height jumped across counts: {sorted(heights_seen)}")

                # 3. Simulated 200% zoom checks (halved CSS viewport at DPR 2 + explicit zoom: 1.5/2 check)
                zoom_cases = [
                    ("1440x900@200%", 720, 450, 2, 12),
                    ("1440x900@200%", 720, 450, 2, 30),
                    ("1920x1080@200%", 960, 540, 2, 30),
                    ("780x800@200%", 390, 400, 2, 30),
                    ("1440x900_cssZoom2", 1440, 900, 1, 30),
                ]
                for label, width, height, dpr, count in zoom_cases:
                    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=dpr)
                    page = ctx.new_page()
                    record_errors(page)
                    install_offline_routes(page, head_port, [])
                    tickers = SYNTHETIC_TICKERS[:count]
                    page.add_init_script(f"localStorage.setItem('sethiWatchlist', {json.dumps(json.dumps(tickers))});")
                    page.goto(f"http://127.0.0.1:{head_port}/sethistock.html", wait_until="domcontentloaded")
                    if label.endswith("cssZoom2"):
                        page.evaluate("() => { document.documentElement.style.zoom = '2'; window.dispatchEvent(new Event('resize')); }")
                    page.wait_for_timeout(150)
                    m = measure_ribbon(page)
                    m.update({"label": label, "width": width, "height": height, "dpr": dpr, "count": count})
                    report["zoom_matrix"].append(m)
                    ok(m["docOverflow"] <= 1, f"zoom {label}: doc overflow {m['docOverflow']}px")
                    ok(not m["clippedChips"], f"zoom {label}: clipped chips {m['clippedChips']}")
                    ok(not m["toggleClipped"], f"zoom {label}: toggle clipped")
                    ok(m["toggleVisible"], f"zoom {label}: expected toggle visible")
                    if screenshot_dir and label == "1440x900@200%" and count == 30:
                        page.screenshot(path=str(screenshot_dir / "after_zoom_1440_200pct_30.png"))
                    ctx.close()

                # 4. Long 20-character ticker first at 320px and 390px (count=1 and count=12)
                for width in (320, 390):
                    for count in (1, 12):
                        long_list = ["LONGEXAMPLETICKER123"] + SYNTHETIC_TICKERS[: count - 1]
                        ctx = browser.new_context(viewport={"width": width, "height": 740})
                        page = ctx.new_page()
                        record_errors(page)
                        install_offline_routes(page, head_port, [])
                        page.add_init_script(f"localStorage.setItem('sethiWatchlist', {json.dumps(json.dumps(long_list))});")
                        page.goto(f"http://127.0.0.1:{head_port}/sethistock.html", wait_until="domcontentloaded")
                        page.wait_for_timeout(120)
                        m = measure_ribbon(page)
                        m.update({"width": width, "count": count})
                        report["long_ticker_checks"].append(m)
                        ok(m["docOverflow"] <= 0, f"long ticker {width}px count={count}: doc overflow {m['docOverflow']}")
                        ok(not m["clippedChips"], f"long ticker {width}px count={count}: clipped chips {m['clippedChips']}")
                        ok(not m["toggleClipped"], f"long ticker {width}px count={count}: toggle clipped")
                        if m["toggleVisible"]:
                            page.click("#watchlist-toggle-btn")
                            page.wait_for_timeout(60)
                            dm = measure_ribbon(page)
                            ok(dm["drawerItemCount"] == count, f"long ticker {width}px count={count}: drawer missing items")
                            ok(dm["drawerHOverflow"] <= 0, f"long ticker {width}px count={count}: drawer horizontal overflow")
                        ctx.close()

                # 5. Keyboard navigation, Escape, outside click, focusin auto-close, focus ring check
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
                record_errors(page)
                api_reqs: list[str] = []
                install_offline_routes(page, head_port, api_reqs)
                page.add_init_script(f"localStorage.setItem('sethiWatchlist', {json.dumps(json.dumps(SYNTHETIC_TICKERS[:12]))});")
                page.goto(f"http://127.0.0.1:{head_port}/sethistock.html", wait_until="domcontentloaded")
                page.wait_for_timeout(120)

                # Tab from first inline chip to Show all button and verify focus ring isn't clipped
                page.locator("#watchlist-container button.watchlist-chip").first.focus()
                chip_ring_ok = page.evaluate(
                    """() => {
                        const c = document.getElementById('watchlist-container').getBoundingClientRect();
                        const b = document.activeElement.getBoundingClientRect();
                        const cs = getComputedStyle(document.activeElement);
                        const pad = (parseFloat(cs.outlineWidth) || 0) + (parseFloat(cs.outlineOffset) || 0);
                        return (b.top - pad >= c.top - 0.5) && (b.bottom + pad <= c.bottom + 0.5) && (b.left - pad >= c.left - 0.5);
                    }"""
                )
                ok(chip_ring_ok, "Focused inline chip outline would be clipped by container")
                if screenshot_dir:
                    page.screenshot(path=str(screenshot_dir / "after_1440_12_focus.png"))

                # Keyboard reach Show all -> Enter -> Tab to Close -> Tab to tickers -> Escape restores focus
                page.locator("#watchlist-toggle-btn").focus()
                page.keyboard.press("Enter")
                page.wait_for_timeout(60)
                ok(page.get_attribute("#watchlist-toggle-btn", "aria-expanded") == "true", "Enter did not expand Show all")
                page.keyboard.press("Tab")
                ok(page.evaluate("() => document.activeElement?.id === 'watchlist-drawer-close'"), "Tab after toggle did not reach Close button")
                page.keyboard.press("Tab")
                ok(page.evaluate("() => document.activeElement?.textContent === 'MSFT'"), "Tab after Close did not reach first drawer ticker")
                page.keyboard.press("Escape")
                page.wait_for_timeout(60)
                ok(page.evaluate("() => document.getElementById('watchlist-drawer').hidden"), "Escape did not close drawer")
                ok(page.evaluate("() => document.activeElement?.id === 'watchlist-toggle-btn'"), "Escape did not restore focus to toggle")

                # Outside click closes drawer
                page.click("#watchlist-toggle-btn")
                page.wait_for_timeout(40)
                page.click("#start-heading")
                page.wait_for_timeout(40)
                ok(page.evaluate("() => document.getElementById('watchlist-drawer').hidden"), "Outside click did not close drawer")

                # Moving focus to search input closes drawer
                page.click("#watchlist-toggle-btn")
                page.wait_for_timeout(40)
                page.focus("#ticker-input")
                page.wait_for_timeout(40)
                ok(page.evaluate("() => document.getElementById('watchlist-drawer').hidden"), "Focusing search input did not close drawer")

                # Clicking hidden ticker #12 (V) from drawer closes drawer and triggers analysis load
                page.click("#watchlist-toggle-btn")
                page.wait_for_timeout(40)
                page.locator("#watchlist-drawer-list button", has_text="V").filter(has_text=re.compile(r"^V$")).click()
                page.wait_for_timeout(200)
                ok(page.evaluate("() => document.getElementById('watchlist-drawer').hidden"), "Selecting drawer ticker did not close drawer")
                ok(page.evaluate("() => document.getElementById('ticker-input').value === 'V'"), "Selecting V did not populate search input")
                ok(any("/api/stock/V" in req for req in api_reqs), f"Selecting V from drawer did not request V analysis: {api_reqs}")
                report["interaction_checks"].append("keyboard_escape_outside_focus_and_hidden_ticker_load: PASS")
                ctx.close()

                # 6. Saving and removal flows (0 -> 1 -> 0, and overflow transition + blocked storage + external member-change)
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
                record_errors(page)
                install_offline_routes(page, head_port, [])
                page.goto(f"http://127.0.0.1:{head_port}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
                page.wait_for_timeout(300)
                h0 = measure_ribbon(page)["toolbarHeight"]
                page.click("#watchlist-btn")
                page.wait_for_timeout(120)
                s1 = measure_ribbon(page)
                ok(s1["visibleChipLabels"] == ["MSFT"], f"Save 0->1 failed: {s1['visibleChipLabels']}")
                ok(s1["toolbarHeight"] == h0, f"Toolbar height shifted on save 0->1: {h0} -> {s1['toolbarHeight']}")
                ok(not s1["toggleVisible"], "Toggle should stay hidden for 1 saved ticker")

                page.click("#watchlist-btn")
                page.wait_for_timeout(120)
                s0 = measure_ribbon(page)
                ok(s0["visibleChipCount"] == 0, f"Remove 1->0 failed: {s0}")
                ok(s0["toolbarHeight"] == h0, f"Toolbar height shifted on remove 1->0: {h0} -> {s0['toolbarHeight']}")

                # Preload 11 tickers, load ticker #12 (V), save -> Show all (12), remove -> drops back to 11
                page.evaluate(f"() => {{ localStorage.setItem('sethiWatchlist', {json.dumps(json.dumps(SYNTHETIC_TICKERS[:11]))}); window.dispatchEvent(new Event('sethiway:member-change')); }}")
                page.wait_for_timeout(100)
                page.evaluate("() => loadTicker('V')")
                page.wait_for_timeout(300)
                before_save = measure_ribbon(page)
                page.click("#watchlist-btn")
                page.wait_for_timeout(120)
                after_save = measure_ribbon(page)
                ok(after_save["totalCountAttr"] == "12", f"Save 11->12 total mismatch: {after_save}")
                ok(after_save["toggleVisible"], "Toggle should appear at 12 tickers on 1440px")
                ok(after_save["toolbarHeight"] == before_save["toolbarHeight"], "Toolbar shifted on save 11->12")
                ok(not after_save["clippedChips"], f"Clipped chips after save 11->12: {after_save['clippedChips']}")

                page.click("#watchlist-btn")
                page.wait_for_timeout(120)
                after_remove = measure_ribbon(page)
                ok(after_remove["totalCountAttr"] == "11", f"Remove 12->11 total mismatch: {after_remove}")
                ok(not after_remove["clippedChips"], f"Clipped chips after remove 12->11: {after_remove['clippedChips']}")
                ok(after_remove["toolbarHeight"] == before_save["toolbarHeight"], "Toolbar shifted on remove 12->11")

                # Shrink via external member-change while drawer is open -> drawer closes gracefully
                page.evaluate(f"() => {{ localStorage.setItem('sethiWatchlist', {json.dumps(json.dumps(SYNTHETIC_TICKERS[:12]))}); window.dispatchEvent(new Event('sethiway:member-change')); }}")
                page.wait_for_timeout(60)
                page.click("#watchlist-toggle-btn")
                page.wait_for_timeout(60)
                ok(not page.evaluate("() => document.getElementById('watchlist-drawer').hidden"), "Drawer should open before shrink test")
                page.evaluate("() => { localStorage.setItem('sethiWatchlist', JSON.stringify(['MSFT', 'AAPL'])); window.dispatchEvent(new Event('sethiway:member-change')); }")
                page.wait_for_timeout(80)
                shrunk = measure_ribbon(page)
                ok(not shrunk["drawerVisible"], "Drawer stayed open after watchlist shrank below overflow threshold")
                ok(not shrunk["toggleVisible"], "Toggle stayed visible for 2 tickers on 1440px")

                # Blocked storage on save reports error cleanly without breaking ribbon
                page.evaluate("() => { Storage.prototype.setItem = () => { throw new DOMException('Blocked', 'SecurityError'); }; }")
                page.evaluate("() => loadTicker('TSLA')")
                page.wait_for_timeout(300)
                page.click("#watchlist-btn")
                page.wait_for_timeout(120)
                status_text = page.locator("#stock-watchlist-status").text_content() or ""
                ok(bool(status_text.strip()), "Expected error status when localStorage.setItem throws")
                ok(measure_ribbon(page)["visibleChipLabels"] == ["MSFT", "AAPL"], "Blocked save mutated visible watchlist")
                report["interaction_checks"].append("save_remove_transitions_member_change_and_blocked_storage: PASS")
                ctx.close()

                # 7. Touch tap check on mobile (390px, has_touch=True) + duplicate localStorage entries
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
                page = ctx.new_page()
                record_errors(page)
                api_touch: list[str] = []
                install_offline_routes(page, head_port, api_touch)
                dupes = ["MSFT", "MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "BRK.B", "LLY", "AVGO", "JPM", "V"]
                page.add_init_script(f"localStorage.setItem('sethiWatchlist', {json.dumps(json.dumps(dupes))});")
                page.goto(f"http://127.0.0.1:{head_port}/sethistock.html", wait_until="domcontentloaded")
                page.wait_for_timeout(120)
                tm = measure_ribbon(page)
                ok(tm["totalCountAttr"] == "12", f"Duplicate MSFT was not deduplicated: {tm['totalCountAttr']}")
                page.locator("#watchlist-toggle-btn").tap()
                page.wait_for_timeout(80)
                ok(not page.evaluate("() => document.getElementById('watchlist-drawer').hidden"), "Touch tap did not open drawer")
                page.locator("#watchlist-drawer-list button", has_text="JPM").tap()
                page.wait_for_timeout(200)
                ok(page.evaluate("() => document.getElementById('watchlist-drawer').hidden"), "Touch tap on JPM did not close drawer")
                ok(any("/api/stock/JPM" in req for req in api_touch), f"Touch tap on JPM did not load JPM analysis: {api_touch}")
                report["interaction_checks"].append("mobile_touch_tap_and_dedupe: PASS")
                ctx.close()

                browser.close()
        finally:
            base_srv.shutdown()
            head_srv.shutdown()

    ok(not report["console_errors"], f"Unexpected console errors: {report['console_errors']}")
    ok(not report["page_errors"], f"Unexpected page errors: {report['page_errors']}")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify SW-40 SethiStock watchlist overflow.")
    parser.add_argument("--screenshots", type=Path, default=None, help="Optional private directory for PNG screenshots.")
    parser.add_argument("--json", action="store_true", help="Print full JSON report.")
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    report = run_suite(args.screenshots)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"SW-40 offline suite PASSED ({report['assertions_passed']} assertions)")
        print("Baseline clipped/scroll samples:")
        for row in report["baseline_matrix"]:
            if row["count"] in (12, 30):
                print(
                    f"  {row['width']}px count={row['count']}: scrollWidth={row['scrollWidth']} vs "
                    f"clientWidth={row['clientWidth']}, clipped={row['clippedCount']}, overflowX={row['overflowX']}"
                )
        print("Updated ribbon samples:")
        for row in report["updated_matrix"]:
            if row["count"] in (0, 1, 12, 30) and row["width"] in (320, 390, 1020, 1440):
                print(
                    f"  {row['width']}px count={row['count']}: visible={row['visibleChipCount']} "
                    f"toggle={row['toggleText']!r} toolbarH={row['toolbarHeight']} docOverflow={row['docOverflow']}"
                )
        print("Zoom samples:")
        for row in report["zoom_matrix"]:
            print(
                f"  {row['label']} count={row['count']}: visible={row['visibleChipCount']} "
                f"toggle={row['toggleText']!r} docOverflow={row['docOverflow']}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
