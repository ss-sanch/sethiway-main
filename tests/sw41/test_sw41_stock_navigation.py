#!/usr/bin/env python3
"""Offline Playwright and syntax verification suite for SW-41.

Verifies empty-state SethiStock section-link guarding (desktop and mobile menus),
single polite live-region announcement, search focus, failed search, loading,
New Search, restored navigation after analysis, and baseline comparison.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import socketserver
import subprocess
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
BASE_SHA = "ec36e8947acbf5186bab68ab3426d8ab33d52ccd"
SECTION_LINKS = [
    ("Financials", "#key-metrics"),
    ("Comparisons", "#comparisons"),
    ("Valuation", "#valuation"),
    ("More", "#extra"),
]
CHROME_CANDIDATES = [
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]

APPEARANCE_FALLBACK_CSS = """
:root[data-theme="dark"] {
    color-scheme: dark;
    --sw-bg: #091322; --sw-card: #122137; --sw-fg: #edf4ff; --sw-line: #2a3d56; --sw-link: #8ab6ff;
    --ink: var(--sw-fg); --muted: #abbdd6; --surface: var(--sw-bg); --paper: var(--sw-card); --quiet: var(--muted);
    --line: var(--sw-line); --grey: var(--muted); --soft: #1c3555; --light: var(--soft); --wash: var(--sw-bg);
    --blue-deep: #8abaff;
}
html[data-theme="dark"] body { background-color: var(--sw-bg); color: var(--sw-fg); }
html[data-theme="dark"] .site-header { background: var(--sw-card); box-shadow: 0 1px var(--sw-line); }
"""

APPEARANCE_FALLBACK_JS = """
(() => {
    try {
        const pref = localStorage.getItem('sw-appearance');
        if (pref === 'dark' || pref === 'light') document.documentElement.dataset.theme = pref;
    } catch (_) {}
})();
"""


def find_chrome() -> str | None:
    for path in CHROME_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def fresh_timestamps() -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    recent = (now - timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
    today = now.strftime("%Y-%m-%d")
    return recent, today


def make_synthetic_analysis(ticker: str = "MSFT", price: float = 412.50) -> dict[str, Any]:
    years = ["2022", "2023", "2024", "2025"]
    recent_ts, today = fresh_timestamps()
    return {
        "ticker": ticker,
        "company_name": f"{ticker} Synthetic Corp",
        "current_price": price,
        "change": 3.25,
        "pct_change": 0.79,
        "currency": "USD",
        "summary": f"Synthetic offline fixture profile for {ticker}.",
        "fcf": 58_000_000_000,
        "shares": 7_400_000_000,
        "ebitda": 110_000_000_000,
        "sethi_score": 82,
        "score_breakdown": {"quality": 25, "growth": 20, "valuation": 18, "strength": 19},
        "stats": {
            "mkt_cap": "$3.05T",
            "pe": "31.2",
            "forward_pe": "27.8",
            "pb": "11.4",
            "eps": "13.22",
            "div_yield": "0.75%",
            "fcf_yield": "1.90%",
            "ev_ebitda": "26.1",
            "roe": "36.5%",
            "debt_equity": "0.42",
            "beta": "0.94",
            "week_52_high": "430.00",
            "week_52_low": "365.00",
            "earnings_date": "2027-01-28",
            "ex_div_date": "2027-02-18",
        },
        "risk_profile": {"daily_var_95": -1.8, "annualized_volatility": 21.4},
        "dupont_analysis": {
            "net_profit_margin": 35.1,
            "asset_turnover": 0.52,
            "equity_multiplier": 2.0,
            "calculated_roe": 36.5,
        },
        "financials": {
            "years": years,
            "revenue": [198e9, 212e9, 245e9, 270e9],
            "net_income": [72e9, 73e9, 88e9, 95e9],
            "fcf": [65e9, 59e9, 74e9, 81e9],
            "gross_profit": [135e9, 146e9, 171e9, 189e9],
            "operating_income": [83e9, 88e9, 109e9, 121e9],
            "total_debt": [61e9, 59e9, 51e9, 48e9],
            "cash": [104e9, 111e9, 75e9, 84e9],
            "total_equity": [166e9, 206e9, 268e9, 305e9],
        },
        "chart_preview": {
            "dates": ["2026-01-02", "2026-06-01", today],
            "opens": [380.0, 398.0, 409.0],
            "highs": [385.0, 402.0, 415.0],
            "lows": [378.0, 395.0, 407.0],
            "closes": [382.0, 400.0, price],
            "volumes": [20_000_000, 18_000_000, 22_000_000],
        },
        "peers": ["AAPL"],
        "insiders": [],
        "updated_at": recent_ts,
        "quote_updated_at": recent_ts,
        "_meta": {
            "served_from_cache": False,
            "analysis_degraded": False,
            "updated_at": recent_ts,
            "quote_updated_at": recent_ts,
        },
    }


def make_synthetic_quote(ticker: str = "MSFT", price: float = 412.50) -> dict[str, Any]:
    recent_ts, _ = fresh_timestamps()
    return {
        "ticker": ticker,
        "current_price": price,
        "change": 3.25,
        "pct_change": 0.79,
        "market_cap": "$3.05T",
        "updated_at": recent_ts,
        "quote_updated_at": recent_ts,
        "_meta": {
            "served_from_cache": False,
            "updated_at": recent_ts,
            "quote_updated_at": recent_ts,
        },
    }


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


def start_server(directory: Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def extract_base_snapshot(target_dir: Path) -> None:
    archive = subprocess.check_output(
        ["git", "archive", "--format=tar", BASE_SHA],
        cwd=str(REPO_ROOT),
    )
    subprocess.run(["tar", "-xf", "-", "-C", str(target_dir)], input=archive, check=True)


def install_offline_routes(page: Page, state: dict[str, Any], origin: str, root_dir: Path | None = None) -> None:
    def handle(route: Route) -> None:
        url = route.request.url
        if url.startswith(origin):
            if root_dir is not None:
                rel = urlparse(url).path.lstrip("/") or "index.html"
                local_file = (root_dir / rel).resolve()
                try:
                    local_file.relative_to(root_dir.resolve())
                    exists = local_file.is_file()
                except ValueError:
                    exists = False
                if not exists:
                    if rel == "appearance.css":
                        route.fulfill(status=200, content_type="text/css", body=APPEARANCE_FALLBACK_CSS)
                        return
                    if rel == "appearance.js":
                        route.fulfill(status=200, content_type="application/javascript", body=APPEARANCE_FALLBACK_JS)
                        return
                    if rel.endswith(".css"):
                        route.fulfill(status=200, content_type="text/css", body="")
                        return
                    if rel.endswith(".js"):
                        route.fulfill(status=200, content_type="application/javascript", body="")
                        return
            route.continue_()
            return
        if "/autocomplete" in url:
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"results": []}),
            )
            return
        if "/api/runtime/status" in url or "/health" in url or "/ping" in url or "/wake" in url:
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"status": "ok", "process_uptime_seconds": 600}),
            )
            return
        if "/api/quote/" in url:
            ticker = url.split("/api/quote/")[1].split("?")[0].upper()
            if (ticker == "FAILCO" and not state.get("failco_recover")) or ticker == "CLOSEONLY":
                route.fulfill(
                    status=500,
                    content_type="application/json",
                    body=json.dumps({"error": "Synthetic server error"}),
                )
                return
            if ticker == "NETERR":
                route.abort("failed")
                return
            if ticker == "SLOWCO" and not state.get("slow_release", False):
                state.setdefault("slow_routes", []).append((route, "quote", ticker))
                return
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(make_synthetic_quote("AAPL" if ticker == "FAILCO" else ticker)),
            )
            return
        if "/api/stock/" in url:
            ticker = url.split("/api/stock/")[1].split("?")[0].upper()
            if (ticker == "FAILCO" and not state.get("failco_recover")) or ticker == "CLOSEONLY":
                route.fulfill(
                    status=500,
                    content_type="application/json",
                    body=json.dumps({"error": "Synthetic server error"}),
                )
                return
            if ticker == "NETERR":
                route.abort("failed")
                return
            if ticker == "PARTIALCO" and not state.get("partial_fail_release", False):
                state.setdefault("partial_routes", []).append(route)
                return
            if ticker == "PARTIALCO":
                route.fulfill(
                    status=500,
                    content_type="application/json",
                    body=json.dumps({"error": "Full analysis unavailable"}),
                )
                return
            if ticker == "SLOWCO" and not state.get("slow_release", False):
                state.setdefault("slow_routes", []).append((route, "stock", ticker))
                return
            out_ticker = "AAPL" if ticker == "FAILCO" else ticker
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(make_synthetic_analysis(out_ticker)),
            )
            return
        if "/api/chart/" in url:
            ticker = url.split("/api/chart/")[1].split("?")[0].upper()
            if ticker == "FAILCO" and not state.get("failco_recover"):
                route.fulfill(
                    status=500,
                    content_type="application/json",
                    body=json.dumps({"error": "Synthetic chart error"}),
                )
                return
            if ticker == "NETERR":
                route.abort("failed")
                return
            if ticker == "SLOWCO" and not state.get("slow_release", False):
                state.setdefault("slow_routes", []).append((route, "chart", ticker))
                return
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(make_synthetic_analysis()["chart_preview"]),
            )
            return
        if "/api/peers" in url:
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"results": []}))
            return
        if "/api/snapshot/" in url or "snapshots" in url:
            route.fulfill(status=404, content_type="application/json", body=json.dumps({"error": "none"}))
            return
        # Block all other external traffic (Tailwind CDN, Plotly CDN, Supabase, fonts, telemetry).
        route.abort("failed")

    page.route("**/*", handle)


def contrast_ratio(fg_rgb: tuple[int, int, int], bg_rgb: tuple[int, int, int]) -> float:
    def lum(rgb: tuple[int, int, int]) -> float:
        def ch(c: int) -> float:
            s = c / 255.0
            return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

        return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])

    l1, l2 = sorted([lum(fg_rgb), lum(bg_rgb)], reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def parse_rgb(css_color: str) -> tuple[int, int, int]:
    inside = css_color.split("(")[1].split(")")[0]
    parts = [int(float(p.strip())) for p in inside.split(",")[:3]]
    return parts[0], parts[1], parts[2]


def rects_overlap(a: dict[str, float], b: dict[str, float], tol: float = 0.5) -> bool:
    return not (
        a["right"] <= b["left"] + tol
        or b["right"] <= a["left"] + tol
        or a["bottom"] <= b["top"] + tol
        or b["bottom"] <= a["top"] + tol
    )


def install_hint_mutation_tracker(page: Page) -> None:
    page.evaluate(
        """() => {
            window.__sw41Mutations = [];
            const hint = document.getElementById('stock-nav-hint');
            if (!hint) return;
            const obs = new MutationObserver(records => {
                for (const r of records) {
                    window.__sw41Mutations.push({ type: r.type, text: hint.textContent });
                }
            });
            obs.observe(hint, { childList: true, characterData: true, subtree: true });
        }"""
    )


def get_hint_metrics(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const hint = document.getElementById('stock-nav-hint');
            const header = document.querySelector('.site-header');
            const form = document.getElementById('search-form');
            const ribbon = document.getElementById('watchlist-ribbon');
            const start = document.querySelector('.stock-start');
            const err = document.getElementById('error-banner');
            const rect = el => {
                if (!el) return null;
                const r = el.getBoundingClientRect();
                return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
            };
            const matches = [];
            const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
            let node;
            while ((node = walker.nextNode())) {
                if (node.children.length === 0 && (node.textContent || '').includes('Choose a stock first')) {
                    matches.push(node.id || node.tagName);
                }
            }
            const cs = hint ? getComputedStyle(hint) : null;
            return {
                exists: Boolean(hint),
                text: hint ? hint.textContent : null,
                role: hint ? hint.getAttribute('role') : null,
                ariaLive: hint ? hint.getAttribute('aria-live') : null,
                ariaAtomic: hint ? hint.getAttribute('aria-atomic') : null,
                color: cs ? cs.color : null,
                bg: cs ? cs.backgroundColor : null,
                hintRect: rect(hint),
                headerRect: rect(header),
                formRect: rect(form),
                ribbonRect: rect(ribbon),
                startRect: start && getComputedStyle(start).display !== 'none' ? rect(start) : null,
                errorRect: err && !err.classList.contains('hidden') ? rect(err) : null,
                activeId: document.activeElement ? document.activeElement.id : null,
                hash: window.location.hash,
                overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                duplicateMatches: matches,
                mutations: window.__sw41Mutations || [],
                scrollY: window.scrollY,
                innerHeight: window.innerHeight,
            };
        }"""
    )


def assert_hint_visible_and_accessible(
    check,
    m: dict[str, Any],
    label: str,
    expected_hash: str = "",
    expected_mutations: int = 1,
    require_in_viewport: bool = True,
) -> None:
    check(m["exists"], f"{label}: #stock-nav-hint exists")
    check(m["role"] == "status", f"{label}: role=status")
    check(m["ariaLive"] == "polite", f"{label}: aria-live=polite")
    check(m["ariaAtomic"] == "true", f"{label}: aria-atomic=true")
    check(m["text"] == "Choose a stock first", f"{label}: exact text (got {m['text']!r})")
    check(m["duplicateMatches"] == ["stock-nav-hint"], f"{label}: single text node (got {m['duplicateMatches']})")
    check(len(m["mutations"]) == expected_mutations, f"{label}: {expected_mutations} mutation(s) (got {len(m['mutations'])})")
    check(m["hash"] == expected_hash, f"{label}: hash unchanged at {expected_hash!r} (got {m['hash']!r})")
    check(m["activeId"] == "ticker-input", f"{label}: focus on #ticker-input (got {m['activeId']!r})")
    check(m["overflowPx"] <= 0.5, f"{label}: no horizontal overflow (got {m['overflowPx']} px)")
    hr = m["hintRect"]
    fr = m["formRect"]
    hdr = m["headerRect"]
    check(hr["width"] > 100 and hr["height"] >= 20, f"{label}: hint visibly rendered ({hr['width']:.1f}x{hr['height']:.1f})")
    check(hr["top"] >= fr["bottom"] - 0.5, f"{label}: hint sits directly below search ({hr['top']:.1f} >= {fr['bottom']:.1f})")
    check(hr["top"] - fr["bottom"] <= 16, f"{label}: hint is close to search (gap {hr['top'] - fr['bottom']:.1f} px)")
    check(not rects_overlap(hr, fr), f"{label}: no overlap with #search-form")
    if m["ribbonRect"] and m["ribbonRect"]["width"] > 0 and m["ribbonRect"]["height"] > 0:
        check(not rects_overlap(hr, m["ribbonRect"]), f"{label}: no overlap with #watchlist-ribbon")
    if m["startRect"]:
        check(not rects_overlap(hr, m["startRect"]), f"{label}: no overlap with .stock-start")
    if m["errorRect"]:
        check(not rects_overlap(hr, m["errorRect"]), f"{label}: no overlap with #error-banner")
    if require_in_viewport:
        check(fr["top"] >= hdr["bottom"] - 0.5, f"{label}: #search-form below sticky header ({fr['top']:.1f} >= {hdr['bottom']:.1f})")
        check(hr["bottom"] <= m["innerHeight"], f"{label}: hint inside viewport ({hr['bottom']:.1f} <= {m['innerHeight']})")
    if m["color"] and m["bg"]:
        cr = contrast_ratio(parse_rgb(m["color"]), parse_rgb(m["bg"]))
        check(cr >= 4.5, f"{label}: hint contrast >= 4.5:1 (got {cr:.2f}:1)")


def wait_for_dashboard(page: Page, visible: bool = True) -> None:
    if visible:
        page.wait_for_function("() => !document.getElementById('dashboard').classList.contains('hidden')")
    else:
        page.wait_for_function("() => document.getElementById('dashboard').classList.contains('hidden')")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=str, default="", help="Optional private directory outside repo for captures")
    parser.add_argument("--work-dir", type=str, default="", help="Optional directory to test instead of REPO_ROOT (for integrated worktrees)")
    args = parser.parse_args()
    work_dir = Path(args.work_dir).resolve() if args.work_dir else REPO_ROOT
    shot_dir = Path(args.screenshots) if args.screenshots else None
    if shot_dir:
        shot_dir.mkdir(parents=True, exist_ok=True)

    # Syntax check JS files touched
    subprocess.run(["node", "--check", str(work_dir / "stock-workspace.js")], check=True)
    print("PASS: node --check stock-workspace.js")

    failures: list[str] = []
    passed = 0

    def check(cond: bool, msg: str) -> None:
        nonlocal passed
        if cond:
            passed += 1
        else:
            failures.append(msg)
            print(f"FAIL: {msg}")

    with tempfile.TemporaryDirectory(prefix="sw41-base-") as tmp:
        base_dir = Path(tmp)
        extract_base_snapshot(base_dir)
        base_server, base_port = start_server(base_dir)
        work_server, work_port = start_server(work_dir)
        base_origin = f"http://127.0.0.1:{base_port}"
        work_origin = f"http://127.0.0.1:{work_port}"

        chrome_path = find_chrome()
        launch_kwargs: dict[str, Any] = {"headless": True}
        if chrome_path:
            launch_kwargs["executable_path"] = chrome_path

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(**launch_kwargs)

                # 1. Confirm baseline dead-jump behaviour at 1440 px and 390 px
                for vw, vh, is_mobile in [(1440, 900, False), (390, 844, True)]:
                    ctx = browser.new_context(viewport={"width": vw, "height": vh})
                    page = ctx.new_page()
                    install_offline_routes(page, {}, base_origin, root_dir=base_dir)
                    page.goto(f"{base_origin}/sethistock.html", wait_until="domcontentloaded")
                    if is_mobile:
                        page.click("button[popovertarget='site-header-menu']")
                        page.locator("#site-header-menu a[href='#key-metrics']").click()
                    else:
                        page.locator(".site-header__sections a[href='#key-metrics']").click()
                    base_hash = page.evaluate("() => window.location.hash")
                    base_focus = page.evaluate("() => document.activeElement?.id || ''")
                    check(base_hash == "#key-metrics", f"baseline {vw}px reproduces dead jump (got {base_hash!r})")
                    check(base_focus != "ticker-input", f"baseline {vw}px does not focus search (got {base_focus!r})")
                    print(f"INFO: Baseline {vw}px -> hash={base_hash!r}, activeElement={base_focus!r}")
                    ctx.close()

                def attach_error_listeners(page: Page, errors: list[str]) -> None:
                    page.on("pageerror", lambda err: errors.append(f"pageerror: {err}"))

                    def on_console(msg) -> None:
                        if msg.type != "error":
                            return
                        text = msg.text
                        if "ERR_FAILED" in text or "Failed to load resource" in text:
                            return
                        errors.append(f"console.error: {text}")

                    page.on("console", on_console)

                # 2. Desktop empty state, repeated clicks, typing clear, New Search, restored navigation (1440 & 1280)
                for vw, vh in [(1440, 900), (1280, 800)]:
                    ctx = browser.new_context(viewport={"width": vw, "height": vh})
                    page = ctx.new_page()
                    errors: list[str] = []
                    attach_error_listeners(page, errors)
                    state: dict[str, Any] = {}
                    install_offline_routes(page, state, work_origin, root_dir=work_dir)
                    page.goto(f"{work_origin}/sethistock.html", wait_until="load")
                    install_hint_mutation_tracker(page)

                    init = get_hint_metrics(page)
                    check(init["exists"] and init["text"] == "", f"desktop {vw}: hint mounted & empty initially")
                    check(init["hintRect"]["width"] <= 2 and init["hintRect"]["height"] <= 2, f"desktop {vw}: empty hint takes no space")
                    check(init["overflowPx"] <= 0.5, f"desktop {vw}: initial no overflow")
                    guarded_states = page.evaluate(
                        """() => [...document.querySelectorAll('.site-header a[href^="#"]')].map(a => [a.getAttribute('data-stock-required'), a.getAttribute('aria-disabled')])"""
                    )
                    check(
                        len(guarded_states) == 8 and all(s == ["true", None] for s in guarded_states),
                        f"desktop {vw}: all 8 section links guarded (data-stock-required=true, no aria-disabled)",
                    )

                    # Click Financials via mouse, then Comparisons/Valuation/More (including keyboard Enter)
                    for idx, (label, href) in enumerate(SECTION_LINKS):
                        loc = page.locator(f".site-header__sections a[href='{href}']")
                        if idx == 1:
                            loc.focus()
                            page.keyboard.press("Enter")
                        else:
                            loc.click()
                        page.wait_for_timeout(50)
                        m = get_hint_metrics(page)
                        assert_hint_visible_and_accessible(check, m, f"desktop {vw} empty {label}", expected_hash="", expected_mutations=1)
                        if shot_dir and vw == 1440 and idx == 0:
                            page.screenshot(path=str(shot_dir / "sw41_1440_empty_hint.png"), full_page=False)

                    # Typing clears guidance
                    page.fill("#ticker-input", "M")
                    after_type = get_hint_metrics(page)
                    check(after_type["text"] == "", f"desktop {vw}: typing clears hint")

                    # Clear input and trigger again via Valuation -> New Search clears hint & focuses input
                    page.fill("#ticker-input", "")
                    page.locator(".site-header__sections a[href='#valuation']").click()
                    page.wait_for_timeout(30)
                    check(get_hint_metrics(page)["text"] == "Choose a stock first", f"desktop {vw}: hint re-appears after clear+click")
                    page.locator(".site-header__secondary").click()
                    page.wait_for_timeout(380)
                    after_new = get_hint_metrics(page)
                    check(after_new["text"] == "", f"desktop {vw}: New Search clears hint")
                    check(after_new["activeId"] == "ticker-input", f"desktop {vw}: New Search focuses #ticker-input")
                    check(after_new["scrollY"] == 0, f"desktop {vw}: New Search stays at top")

                    # Successful search restores normal navigation across all 4 links
                    page.fill("#ticker-input", "MSFT")
                    page.click("#search-btn")
                    wait_for_dashboard(page, visible=True)
                    page.wait_for_timeout(150)

                    enabled_states = page.evaluate(
                        """() => [...document.querySelectorAll('.site-header a[href^="#"]')].map(a => a.getAttribute('data-stock-required'))"""
                    )
                    check(all(s is None for s in enabled_states), f"desktop {vw}: all 8 section links unguarded after analysis")
                    check(get_hint_metrics(page)["text"] == "", f"desktop {vw}: hint empty after analysis")

                    for label, href in SECTION_LINKS:
                        page.locator(f".site-header__sections a[href='{href}']").click()
                        page.wait_for_timeout(150)
                        cur_hash = page.evaluate("() => window.location.hash")
                        check(cur_hash == href, f"desktop {vw} loaded {label}: hash updated to {href} (got {cur_hash!r})")
                        check(get_hint_metrics(page)["text"] == "", f"desktop {vw} loaded {label}: no hint shown")
                    if shot_dir and vw == 1440:
                        page.screenshot(path=str(shot_dir / "sw41_1440_loaded_nav.png"), full_page=False)

                    # New Search while loaded keeps dashboard visible & links enabled, returns to top and focuses input
                    page.locator(".site-header__secondary").click()
                    page.wait_for_function("() => window.scrollY <= 2", timeout=5000)
                    page.wait_for_timeout(350)
                    after_loaded_ns = get_hint_metrics(page)
                    check(after_loaded_ns["activeId"] == "ticker-input", f"desktop {vw}: loaded New Search focuses input")
                    check(after_loaded_ns["scrollY"] <= 2, f"desktop {vw}: loaded New Search scrolls to top (got {after_loaded_ns['scrollY']})")
                    check(page.evaluate("() => !document.getElementById('dashboard').classList.contains('hidden')"), f"desktop {vw}: loaded New Search preserves dashboard")

                    # Success -> Failed search re-guards links and does not jump hash or overlap error banner
                    page.evaluate("() => { window.__sw41Mutations = []; }")
                    page.fill("#ticker-input", "FAILCO")
                    page.click("#search-btn")
                    page.wait_for_function("() => !document.getElementById('error-banner').classList.contains('hidden')")
                    wait_for_dashboard(page, visible=False)
                    # Clear submit mutation record before testing guarded clicks
                    page.evaluate("() => { window.__sw41Mutations = []; }")
                    prev_hash = page.evaluate("() => window.location.hash")
                    for label, href in [("Comparisons", "#comparisons"), ("Valuation", "#valuation")]:
                        page.locator(f".site-header__sections a[href='{href}']").click()
                        page.wait_for_timeout(50)
                        fm = get_hint_metrics(page)
                        assert_hint_visible_and_accessible(check, fm, f"desktop {vw} failed {label}", expected_hash=prev_hash, expected_mutations=1)
                        check(fm["errorRect"] is not None, f"desktop {vw} failed {label}: error banner stays visible")
                    if shot_dir and vw == 1440:
                        page.screenshot(path=str(shot_dir / "sw41_1440_failed_hint.png"), full_page=False)

                    # Recovery via Retry button restores navigation
                    state["failco_recover"] = True
                    page.click("#retry-analysis-btn")
                    wait_for_dashboard(page, visible=True)
                    page.wait_for_timeout(120)
                    page.locator(".site-header__sections a[href='#valuation']").click()
                    page.wait_for_timeout(100)
                    check(page.evaluate("() => window.location.hash") == "#valuation", f"desktop {vw}: recovery restores #valuation navigation")

                    check(not errors, f"desktop {vw}: no unexpected console/page errors ({errors})")
                    ctx.close()

                # 3. Mobile & tablet menu (320, 390 touch, 1020) including empty, scrolled, failed, loading, and loaded
                for vw, vh, touch in [(320, 740, False), (390, 844, True), (1020, 800, False)]:
                    ctx = browser.new_context(viewport={"width": vw, "height": vh}, has_touch=touch)
                    page = ctx.new_page()
                    errors = []
                    attach_error_listeners(page, errors)
                    state = {}
                    install_offline_routes(page, state, work_origin, root_dir=work_dir)
                    page.goto(f"{work_origin}/sethistock.html", wait_until="load")
                    install_hint_mutation_tracker(page)

                    for idx, (label, href) in enumerate(SECTION_LINKS):
                        menu_btn = page.locator("button[popovertarget='site-header-menu']")
                        if touch:
                            menu_btn.tap()
                        else:
                            menu_btn.click()
                        page.wait_for_function("() => document.getElementById('site-header-menu').matches(':popover-open')")
                        link = page.locator(f"#site-header-menu a[href='{href}']")
                        if idx == 2:
                            link.focus()
                            page.keyboard.press("Enter")
                        elif touch:
                            link.tap()
                        else:
                            link.click()
                        page.wait_for_timeout(80)
                        popover_open = page.evaluate("() => document.getElementById('site-header-menu').matches(':popover-open')")
                        check(not popover_open, f"mobile {vw} {label}: popover closed")
                        mm = get_hint_metrics(page)
                        assert_hint_visible_and_accessible(check, mm, f"mobile {vw} empty {label}", expected_hash="", expected_mutations=1)
                        if shot_dir and idx == 0:
                            page.screenshot(path=str(shot_dir / f"sw41_{vw}_empty_hint.png"), full_page=False)

                    # Mobile New Search clears hint & focuses input
                    if vw < 640:
                        menu_btn = page.locator("button[popovertarget='site-header-menu']")
                        if touch:
                            menu_btn.tap()
                        else:
                            menu_btn.click()
                        page.wait_for_function("() => document.getElementById('site-header-menu').matches(':popover-open')")
                        ns = page.locator("#site-header-menu .site-header__mobile-extra")
                        if touch:
                            ns.tap()
                        else:
                            ns.click()
                    else:
                        page.locator(".site-header__secondary").click()
                    page.wait_for_timeout(420)
                    nm = get_hint_metrics(page)
                    check(nm["text"] == "", f"mobile {vw}: New Search clears hint")
                    check(nm["activeId"] == "ticker-input", f"mobile {vw}: New Search focuses input")

                    # Network error failed search on mobile
                    page.fill("#ticker-input", "NETERR")
                    page.click("#search-btn")
                    page.wait_for_function("() => !document.getElementById('error-banner').classList.contains('hidden')")
                    page.evaluate("() => { window.__sw41Mutations = []; }")
                    page.locator("button[popovertarget='site-header-menu']").click()
                    page.locator("#site-header-menu a[href='#comparisons']").click()
                    page.wait_for_timeout(80)
                    assert_hint_visible_and_accessible(
                        check,
                        get_hint_metrics(page),
                        f"mobile {vw} neterr Comparisons",
                        expected_hash="",
                        expected_mutations=1,
                    )
                    if shot_dir and vw in (320, 390):
                        page.screenshot(path=str(shot_dir / f"sw41_{vw}_failed_hint.png"), full_page=False)

                    # Loaded stock restores mobile section navigation
                    page.fill("#ticker-input", "MSFT")
                    page.click("#search-btn")
                    wait_for_dashboard(page, visible=True)
                    page.wait_for_timeout(120)
                    page.locator("button[popovertarget='site-header-menu']").click()
                    page.locator("#site-header-menu a[href='#extra']").click()
                    page.wait_for_timeout(120)
                    check(page.evaluate("() => window.location.hash") == "#extra", f"mobile {vw}: loaded More updates hash to #extra")
                    check(get_hint_metrics(page)["text"] == "", f"mobile {vw}: loaded More keeps hint empty")
                    check(not errors, f"mobile {vw}: no unexpected console/page errors ({errors})")
                    ctx.close()

                # 4. Scrolled-down empty page with reduced motion + watchlist counts (0, 1, 12)
                for vw, wl_items in [
                    (320, ["MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "JPM", "V", "MA", "BRK.B", "COST"]),
                    (390, ["MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "JPM", "V", "MA", "BRK.B", "COST"]),
                    (1280, ["MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "JPM", "V", "MA", "BRK.B", "COST"]),
                    (1440, ["MSFT"]),
                    (1440, ["MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "JPM", "V", "MA", "BRK.B", "COST"]),
                ]:
                    ctx = browser.new_context(viewport={"width": vw, "height": 500}, reduced_motion="reduce")
                    page = ctx.new_page()
                    errors = []
                    attach_error_listeners(page, errors)
                    install_offline_routes(page, {}, work_origin, root_dir=work_dir)
                    page.add_init_script(f"localStorage.setItem('sethiWatchlist', {json.dumps(json.dumps(wl_items))});")
                    page.goto(f"{work_origin}/sethistock.html", wait_until="load")
                    install_hint_mutation_tracker(page)
                    page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(40)
                    if vw >= 1280:
                        page.locator(".site-header__sections a[href='#key-metrics']").click()
                    else:
                        page.locator("button[popovertarget='site-header-menu']").click()
                        page.locator("#site-header-menu a[href='#key-metrics']").click()
                    page.wait_for_timeout(100)
                    sm = get_hint_metrics(page)
                    assert_hint_visible_and_accessible(
                        check,
                        sm,
                        f"scrolled {vw} wl={len(wl_items)}",
                        expected_hash="",
                        expected_mutations=1,
                    )
                    check(sm["scrollY"] == 0, f"scrolled {vw} wl={len(wl_items)}: reduced motion scrolled to top (got {sm['scrollY']})")
                    check(not errors, f"scrolled {vw} wl={len(wl_items)}: no console/page errors ({errors})")
                    ctx.close()

                # 5. Slow in-flight loading state guards section link until response reveals dashboard
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
                errors = []
                attach_error_listeners(page, errors)
                slow_state: dict[str, Any] = {"slow_release": False, "slow_routes": []}
                install_offline_routes(page, slow_state, work_origin, root_dir=work_dir)
                page.goto(f"{work_origin}/sethistock.html", wait_until="load")
                install_hint_mutation_tracker(page)
                page.fill("#ticker-input", "SLOWCO")
                page.click("#search-btn")
                page.wait_for_timeout(150)
                page.locator(".site-header__sections a[href='#comparisons']").click()
                page.wait_for_timeout(50)
                lm = get_hint_metrics(page)
                assert_hint_visible_and_accessible(check, lm, "slow load in-flight Comparisons", expected_hash="", expected_mutations=1)
                slow_state["slow_release"] = True
                for r, kind, ticker in slow_state["slow_routes"]:
                    if kind == "quote":
                        payload = make_synthetic_quote(ticker)
                    elif kind == "chart":
                        payload = make_synthetic_analysis(ticker)["chart_preview"]
                    else:
                        payload = make_synthetic_analysis(ticker)
                    r.fulfill(status=200, content_type="application/json", body=json.dumps(payload))
                wait_for_dashboard(page, visible=True)
                page.wait_for_timeout(150)
                check(get_hint_metrics(page)["text"] == "", "slow load resolved: hint cleared automatically")
                page.locator(".site-header__sections a[href='#comparisons']").click()
                page.wait_for_timeout(100)
                check(page.evaluate("() => window.location.hash") == "#comparisons", "slow load resolved: #comparisons works")
                check(not errors, f"slow load: no console/page errors ({errors})")
                ctx.close()

                # 6. Partial data (live quote succeeds, full analysis fails) keeps section navigation working
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
                errors = []
                attach_error_listeners(page, errors)
                partial_state: dict[str, Any] = {"partial_fail_release": False, "partial_routes": []}
                install_offline_routes(page, partial_state, work_origin, root_dir=work_dir)
                page.goto(f"{work_origin}/sethistock.html", wait_until="load")
                page.fill("#ticker-input", "PARTIALCO")
                page.click("#search-btn")
                wait_for_dashboard(page, visible=True)
                partial_state["partial_fail_release"] = True
                for r in partial_state["partial_routes"]:
                    r.fulfill(
                        status=500,
                        content_type="application/json",
                        body=json.dumps({"error": "Full analysis unavailable"}),
                    )
                page.wait_for_function("() => !document.getElementById('error-banner').classList.contains('hidden')")
                page.locator(".site-header__sections a[href='#valuation']").click()
                page.wait_for_timeout(100)
                check(page.evaluate("() => window.location.hash") == "#valuation", "partial dashboard: #valuation navigates normally")
                check(get_hint_metrics(page)["text"] == "", "partial dashboard: no empty-state hint")
                check(not errors, f"partial dashboard: no console/page errors ({errors})")
                ctx.close()

                # 6b. SW-75 chart-close-only recovery preserves dashboard visibility and normal section navigation
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
                errors = []
                attach_error_listeners(page, errors)
                install_offline_routes(page, {}, work_origin, root_dir=work_dir)
                page.goto(f"{work_origin}/sethistock.html", wait_until="load")
                page.fill("#ticker-input", "CLOSEONLY")
                page.click("#search-btn")
                wait_for_dashboard(page, visible=True)
                page.wait_for_function("() => !document.getElementById('error-banner').classList.contains('hidden')")
                status_text = page.evaluate("() => document.getElementById('market-data-status')?.textContent || ''")
                check(status_text.startswith("Chart close · "), f"close-only SW-75: dated close preserved (got {status_text!r})")
                page.locator(".site-header__sections a[href='#key-metrics']").click()
                page.wait_for_timeout(100)
                check(page.evaluate("() => window.location.hash") == "#key-metrics", "close-only SW-75: #key-metrics navigates normally")
                check(get_hint_metrics(page)["text"] == "", "close-only SW-75: no empty-state hint")
                check(not errors, f"close-only SW-75: no console/page errors ({errors})")
                ctx.close()

                # 7. Dark theme checks at 320, 390, 1440 px + watchlist chip analysis-start clears hint
                for vw, vh, is_mobile in [(320, 740, True), (390, 844, True), (1440, 900, False)]:
                    ctx = browser.new_context(viewport={"width": vw, "height": vh})
                    page = ctx.new_page()
                    errors = []
                    attach_error_listeners(page, errors)
                    install_offline_routes(page, {}, work_origin, root_dir=work_dir)
                    page.add_init_script(
                        "localStorage.setItem('sw-appearance', 'dark');"
                        "localStorage.setItem('sethiWatchlist', JSON.stringify(['FAILCO']));"
                    )
                    page.goto(f"{work_origin}/sethistock.html", wait_until="load")
                    theme = page.evaluate("() => document.documentElement.dataset.theme")
                    check(theme == "dark", f"dark {vw}px: data-theme=dark active (got {theme!r})")
                    install_hint_mutation_tracker(page)
                    if is_mobile:
                        page.click("button[popovertarget='site-header-menu']")
                        page.wait_for_function("() => document.getElementById('site-header-menu').matches(':popover-open')")
                        loc = page.locator("#site-header-menu a[href='#key-metrics']")
                        loc.focus()
                        page.keyboard.press("Enter")
                    else:
                        loc = page.locator(".site-header__sections a[href='#key-metrics']")
                        loc.focus()
                        page.keyboard.press("Enter")
                    page.wait_for_timeout(80)
                    dm = get_hint_metrics(page)
                    assert_hint_visible_and_accessible(check, dm, f"dark {vw}px empty Financials", expected_hash="", expected_mutations=1)
                    if shot_dir:
                        page.screenshot(path=str(shot_dir / f"sw41_{vw}_dark_empty_hint.png"), full_page=False)

                    # Clicking watchlist chip FAILCO triggers sethistock:analysis-start -> clears hint, then error keeps guard
                    page.locator("#watchlist-container button", has_text="FAILCO").click()
                    page.wait_for_function("() => !document.getElementById('error-banner').classList.contains('hidden')")
                    check(get_hint_metrics(page)["text"] == "", f"dark {vw}px: watchlist analysis-start cleared hint")
                    check(not errors, f"dark {vw}px: no console/page errors ({errors})")
                    ctx.close()

                browser.close()
        finally:
            base_server.shutdown()
            work_server.shutdown()

    if failures:
        print(f"FAILED: {len(failures)} failure(s), {passed} passed")
        return 1
    print(f"PASS: All {passed} assertions passed offline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

