#!/usr/bin/env python3
"""SW-27 offline Playwright verification: SethiQuant invested capital persistence,
excluded-cash labelling, legacy/corrupt confirmation, blocked storage, failed
re-import, and custom holdings preservation at 390x844 and 1440x900.

Serves the repository locally and intercepts all external HTTP/HTTPS requests
with SW-26 synthetic fixtures and offline Tailwind/Plotly/Supabase stubs.
"""

from __future__ import annotations

import argparse
import copy
import functools
import http.server
import json
import pathlib
import socketserver
import threading
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURES_PATH = pathlib.Path(__file__).resolve().parent / "fixtures" / "sw26-roundtrip-fixtures.json"
API_ORIGIN = "https://sethistock-api.onrender.com"
RISK_SESSION_KEY = "sethiway_risk_lab_positions_v1"

VIEWPORTS = [
    ("mobile_390", {"width": 390, "height": 844}),
    ("desktop_1440", {"width": 1440, "height": 900}),
]

STUB_TAILWIND_JS = """
(() => {
    const style = document.createElement('style');
    style.dataset.sw27Stub = 'tailwind';
    style.textContent = `
        *, *::before, *::after { box-sizing: border-box; }
        body { margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #0f172a; background: #f8fafc; }
        [hidden], .hidden { display: none !important; }
        .grid { display: grid; gap: 8px; }
        .grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
        .items-end { align-items: end; }
        .col-span-2 { grid-column: span 2 / span 2; }
        .col-span-3 { grid-column: span 3 / span 3; }
        .flex { display: flex; gap: 8px; align-items: center; }
        .flex-wrap { flex-wrap: wrap; }
        .flex-col { flex-direction: column; align-items: stretch; }
        .items-center { align-items: center; }
        .justify-between { justify-content: space-between; }
        .gap-2 { gap: 8px; }
        .min-w-0 { min-width: 0; }
        .break-words { overflow-wrap: anywhere; }
        .opacity-50 { opacity: 0.5; }
        .h-8 { height: 2rem; }
        .w-auto { width: auto; }
        img { max-width: 100%; }
        .quant-main, main { max-width: 1280px; margin: 0 auto; padding: 12px; }
        button, input, select { font: inherit; }
        input, select { padding: 6px 8px; border: 1px solid #cbd5e1; border-radius: 6px; width: 100%; }
        label { display: block; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: #475569; margin-bottom: 4px; }
        button:disabled, input:disabled { opacity: 0.6; cursor: not-allowed; }
        button:focus-visible, a:focus-visible, input:focus-visible, select:focus-visible {
            outline: 2px solid #2563eb; outline-offset: 2px;
        }
        #portfolio-import-banner, #portfolio-capital-banner { padding: 6px 8px; border: 1px solid #cbd5e1; border-radius: 6px; background: #fff; font-size: 12px; margin-bottom: 8px; }
        #portfolio-capital-banner { border-color: #fcd34d; background: #fffbeb; color: #78350f; }
        #portfolio-capital-note { font-size: 12px; margin: 6px 0; color: #475569; }
        #portfolio-import-actions button, #portfolio-capital-actions button { padding: 6px 10px; border-radius: 6px; border: 1px solid #cbd5e1; background: #fff; cursor: pointer; font-size: 12px; font-weight: 700; }
        #portfolio-capital-actions #portfolio-capital-confirm { border-color: #1d4ed8; background: #2563eb; color: #fff; }
        #portfolio-import-actions #portfolio-import-retry { border-color: #fecaca; background: #fef2f2; color: #991b1b; }
        #risk-error { padding: 6px 8px; border: 1px solid #fca5a5; border-radius: 6px; background: #fef2f2; color: #b91c1c; font-size: 12px; }
        .text-red-600, .text-red-700 { color: #b91c1c; }
        .text-amber-800 { color: #92400e; }
        .text-emerald-700 { color: #047857; }
    `;
    document.head.appendChild(style);
})();
"""

STUB_PLOTLY_JS = """
(() => {
    function render(target, data) {
        const el = typeof target === 'string' ? document.getElementById(target) : target;
        if (el) {
            el.classList.add('js-plotly-plot');
            el.textContent = `[Plotly stub: ${el.id || ''}, traces=${(data || []).length}]`;
        }
        return Promise.resolve(el);
    }
    window.Plotly = { newPlot: render, react: render, Plots: { resize: () => Promise.resolve() } };
})();
"""

STUB_SUPABASE_JS = """
(() => {
    window.supabase = {
        createClient: () => ({
            auth: {
                getSession: async () => ({ data: { session: null }, error: null }),
                onAuthStateChange: (cb) => {
                    try { cb('INITIAL_SESSION', null); } catch {}
                    return { data: { subscription: { unsubscribe: () => {} } } };
                },
                signOut: async () => ({ error: null })
            },
            from: () => ({
                select: () => ({
                    eq: () => ({
                        order: () => ({
                            order: async () => ({ data: [], error: null })
                        })
                    })
                })
            }),
            rpc: async () => ({ data: null, error: null })
        })
    };
})();
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


def start_local_server(root: pathlib.Path) -> tuple[ReusableTCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(root))
    server = ReusableTCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def make_synthetic_risk_response(payload: dict[str, Any]) -> dict[str, Any]:
    positions = payload.get("positions") or []
    value = float(payload.get("portfolio_value", 0))
    components = [
        {
            "ticker": p.get("ticker", f"ASSET{idx}"),
            "component_var": round(value * 0.04 * float(p.get("weight", 0.0)), 2),
            "contribution_pct": round(float(p.get("weight", 0.0)) * 100.0, 2),
            "standalone_var": round(value * 0.048 * float(p.get("weight", 0.0)), 2),
            "marginal_var_per_1000": 42.5,
            "weight_pct": round(float(p.get("weight", 0.0)) * 100.0, 2),
        }
        for idx, p in enumerate(positions)
    ]
    return {
        "models": {
            "historical": {"var_loss": round(value * 0.038, 2), "expected_shortfall_loss": round(value * 0.049, 2)},
            "monte_carlo": {"var_loss": round(value * 0.04, 2), "expected_shortfall_loss": round(value * 0.052, 2)},
        },
        "distribution": {
            "monte_carlo_pnl_sample": [-6200, -4000, -2100, -500, 0, 800, 1900, 3100, 4600],
        },
        "attribution": {
            "portfolio_var": round(value * 0.04, 2),
            "diversification_pct": 14.5,
            "components": components,
        },
        "stress_testing": {
            "worst_scenario": "Severe Sell-off",
            "worst_pnl": -12000,
            "scenarios": [
                {"name": "Tech Drawdown", "equity_pnl": -7000, "options_pnl": 0, "total_pnl": -7000},
                {"name": "Severe Sell-off", "equity_pnl": -12000, "options_pnl": 0, "total_pnl": -12000},
            ],
        },
        "derivatives": {"active": False, "options": []},
        "diagnostics": {
            "historical_observations": 252,
            "correlation_matrix": {},
        },
    }


def make_router(portfolio_handler: Any, state: dict[str, Any]):
    def handle(route: Any) -> None:
        url = route.request.url
        method = route.request.method
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()

        if host in {"127.0.0.1", "localhost"}:
            route.continue_()
            return
        if host == "cdn.tailwindcss.com":
            route.fulfill(status=200, content_type="application/javascript", body=STUB_TAILWIND_JS)
            return
        if host == "cdn.plot.ly":
            route.fulfill(status=200, content_type="application/javascript", body=STUB_PLOTLY_JS)
            return
        if host == "cdn.jsdelivr.net":
            route.fulfill(status=200, content_type="application/javascript", body=STUB_SUPABASE_JS)
            return
        if "fonts.googleapis.com" in host:
            route.fulfill(status=200, content_type="text/css", body="")
            return
        if "fonts.gstatic.com" in host:
            route.fulfill(status=200, content_type="font/woff2", body=b"")
            return
        if url.startswith(f"{API_ORIGIN}/api/portfolio/"):
            if method != "GET":
                state["mutations"].append({"method": method, "url": url})
                route.abort()
                return
            state["portfolio_gets"] += 1
            portfolio_handler(route, state["portfolio_gets"])
            return
        if url.startswith(f"{API_ORIGIN}/api/quant/risk/portfolio"):
            body = json.loads(route.request.post_data or "{}")
            state["risk_posts"].append(body)
            route.fulfill(status=200, content_type="application/json", body=json.dumps(make_synthetic_risk_response(body)))
            return
        if url.startswith(f"{API_ORIGIN}/api/quant/risk-free-rate"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"rate": 0.04}))
            return
        if url.startswith(f"{API_ORIGIN}/api/telemetry/"):
            route.fulfill(status=200, content_type="application/json", body="{}")
            return

        state["unexpected"].append(f"{method} {url}")
        route.abort()

    return handle


def wait_import_settled(page: Any) -> None:
    page.wait_for_function(
        """() => {
            const b = document.getElementById('portfolio-import-banner');
            const btn = document.getElementById('risk-import-portfolio');
            return b && !b.hidden && b.textContent.trim() !== 'Importing holdings…' && btn && !btn.disabled;
        }""",
        timeout=8000,
    )


def wait_risk_settled(page: Any) -> None:
    page.wait_for_function(
        "() => { const d = document.getElementById('risk-diagnostics'); return d && !d.hidden; }",
        timeout=8000,
    )


def read_state(page: Any) -> dict[str, Any]:
    return page.evaluate(
        """(key) => {
            const container = document.getElementById('positions');
            const positions = Array.from(container ? container.children : []).map((_, i) => ({
                ticker: document.getElementById(`ticker-${i}`)?.value || '',
                weight_pct: Number(document.getElementById(`weight-${i}`)?.value || 0),
                disabled: Boolean(document.getElementById(`ticker-${i}`)?.disabled),
            }));
            const valEl = document.getElementById('portfolio-value');
            const labelEl = document.querySelector('label[for="portfolio-value"]');
            const banner = document.getElementById('portfolio-import-banner');
            const capBanner = document.getElementById('portfolio-capital-banner');
            const capActions = document.getElementById('portfolio-capital-actions');
            const capConfirm = document.getElementById('portfolio-capital-confirm');
            const capStarter = document.getElementById('portfolio-capital-use-starter');
            const capNote = document.getElementById('portfolio-capital-note');
            const runBtn = document.getElementById('run-btn');
            const errEl = document.getElementById('risk-error');
            const diagEl = document.getElementById('risk-diagnostics');
            let rawStorage = null;
            try { rawStorage = sessionStorage.getItem(key); } catch (_) { rawStorage = '__THREW__'; }
            return {
                labelText: labelEl ? labelEl.textContent.trim() : '',
                portfolioValueRaw: valEl ? valEl.value : '',
                portfolioValueNum: valEl && valEl.value !== '' ? Number(valEl.value) : null,
                portfolioValueDisabled: Boolean(valEl?.disabled),
                portfolioValueAriaInvalid: valEl?.getAttribute('aria-invalid') || '',
                positions,
                importBanner: banner ? banner.textContent.trim() : '',
                importBannerHidden: Boolean(banner?.hidden),
                capBanner: capBanner ? capBanner.textContent.trim() : '',
                capBannerRole: capBanner?.getAttribute('role') || '',
                capBannerHidden: Boolean(capBanner?.hidden),
                capActionsHidden: Boolean(capActions?.hidden),
                capConfirmHidden: Boolean(capConfirm?.hidden),
                capStarterHidden: Boolean(capStarter?.hidden),
                capNote: capNote ? capNote.textContent.trim() : '',
                runDisabled: Boolean(runBtn?.disabled),
                errorText: errEl && !errEl.classList.contains('hidden') ? errEl.textContent.trim() : '',
                diagnosticsVisible: Boolean(diagEl && !diagEl.hidden),
                rawStorage,
                horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
                scrollWidth: document.documentElement.scrollWidth,
                innerWidth: window.innerWidth,
            };
        }""",
        RISK_SESSION_KEY,
    )


def run_suite(screenshot_dir: pathlib.Path | None) -> int:
    fixtures = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    server, port = start_local_server(ROOT)
    base_url = f"http://127.0.0.1:{port}"
    if screenshot_dir:
        screenshot_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict[str, Any]] = []

    def record(vp: str, name: str, ok: bool, detail: Any, state: dict[str, Any]) -> None:
        clean = (not state["unexpected"]) and (not state["mutations"]) and (not state["page_errors"])
        results.append({
            "viewport": vp,
            "scenario": name,
            "status": "PASS" if (ok and clean) else "FAIL",
            "detail": detail,
            "unexpected": state["unexpected"],
            "mutations": state["mutations"],
            "page_errors": state["page_errors"],
        })

    def new_state() -> dict[str, Any]:
        return {"portfolio_gets": 0, "risk_posts": [], "mutations": [], "unexpected": [], "page_errors": []}

    def fulfill_json(route: Any, payload: dict[str, Any], status: int = 200) -> None:
        route.fulfill(status=status, content_type="application/json", body=json.dumps(copy.deepcopy(payload)))

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for vp_name, vp_size in VIEWPORTS:
                # 1. Import 60/20 + 20% cash -> reopen without query params -> £80,000 & 75/25 on screen & POST
                st = new_state()
                ctx = browser.new_context(viewport=vp_size)
                page = ctx.new_page()
                page.on("pageerror", lambda err, s=st: s["page_errors"].append(str(err)))
                page.route("**/*", make_router(lambda r, _n: fulfill_json(r, fixtures["portfolios"]["sixty_twenty_plus_twenty_cash"]), st))
                page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var")
                wait_import_settled(page)
                s_import = read_state(page)
                if screenshot_dir:
                    page.screenshot(path=str(screenshot_dir / f"sw27_{vp_name}_01_imported_cash.png"), full_page=False)

                # Reopen without query params in same session
                page.goto(f"{base_url}/sethiquant.html#section-var")
                page.wait_for_load_state("domcontentloaded")
                s_reopen = read_state(page)
                if screenshot_dir:
                    page.screenshot(path=str(screenshot_dir / f"sw27_{vp_name}_02_reopened_no_query.png"), full_page=False)
                page.click("#run-btn")
                wait_risk_settled(page)
                post = st["risk_posts"][0] if st["risk_posts"] else None
                ok = (
                    s_import["labelText"] == "Invested capital (£)"
                    and s_import["portfolioValueNum"] == 80000
                    and s_import["importBanner"] == "2 holdings imported · 20.0% cash excluded"
                    and "£80,000" in s_import["capNote"]
                    and "Excludes £20,000 cash" in s_import["capNote"]
                    and "£100,000 total value" in s_import["capNote"]
                    and not s_import["horizontalOverflow"]
                    and s_reopen["portfolioValueNum"] == 80000
                    and [(x["ticker"], x["weight_pct"]) for x in s_reopen["positions"]] == [("MSFT", 75), ("AAPL", 25)]
                    and "Restored invested capital: £80,000" in s_reopen["capNote"]
                    and s_reopen["capBannerHidden"] is True
                    and not s_reopen["horizontalOverflow"]
                    and post is not None
                    and post["portfolio_value"] == 80000
                    and post["positions"] == [{"ticker": "MSFT", "weight": 0.75}, {"ticker": "AAPL", "weight": 0.25}]
                )
                record(vp_name, "cash_import_reopen_no_query_80000_75_25", ok, {"reopenVal": s_reopen["portfolioValueNum"], "post": post, "overflow": s_reopen["horizontalOverflow"]}, st)
                ctx.close()

                # 2. 60/40 zero cash -> reopen without query params -> £100,000
                st = new_state()
                ctx = browser.new_context(viewport=vp_size)
                page = ctx.new_page()
                page.on("pageerror", lambda err, s=st: s["page_errors"].append(str(err)))
                page.route("**/*", make_router(lambda r, _n: fulfill_json(r, fixtures["portfolios"]["sixty_forty"]), st))
                page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var")
                wait_import_settled(page)
                page.goto(f"{base_url}/sethiquant.html#section-var")
                page.wait_for_load_state("domcontentloaded")
                s_reopen = read_state(page)
                page.click("#run-btn")
                wait_risk_settled(page)
                post = st["risk_posts"][0] if st["risk_posts"] else None
                ok = (
                    s_reopen["portfolioValueNum"] == 100000
                    and "no cash excluded" in s_reopen["capNote"].lower()
                    and not s_reopen["horizontalOverflow"]
                    and post is not None
                    and post["portfolio_value"] == 100000
                    and post["positions"] == [{"ticker": "MSFT", "weight": 0.6}, {"ticker": "AAPL", "weight": 0.4}]
                )
                record(vp_name, "zero_cash_60_40_reopen_100000", ok, {"reopenVal": s_reopen["portfolioValueNum"], "capNote": s_reopen["capNote"]}, st)
                ctx.close()

                # 3. Legacy record missing portfolioValue -> blocked -> keyboard Confirm 80000
                st = new_state()
                ctx = browser.new_context(viewport=vp_size)
                page = ctx.new_page()
                page.on("pageerror", lambda err, s=st: s["page_errors"].append(str(err)))
                page.route("**/*", make_router(lambda r, _n: fulfill_json(r, {}, 500), st))
                page.goto(f"{base_url}/sethiquant.html#section-var")
                page.evaluate(
                    "([k, v]) => sessionStorage.setItem(k, JSON.stringify(v))",
                    [RISK_SESSION_KEY, {"source": "imported", "positions": [["MSFT", 75], ["AAPL", 25]], "updatedAt": 1700000000000}],
                )
                page.reload()
                page.wait_for_load_state("domcontentloaded")
                s_blocked = read_state(page)
                if screenshot_dir:
                    page.screenshot(path=str(screenshot_dir / f"sw27_{vp_name}_03_legacy_blocked.png"), full_page=False)
                page.evaluate("() => document.getElementById('risk-form')?.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }))")
                posts_after_blocked_submit = len(st["risk_posts"])
                page.fill("#portfolio-value", "80000")
                page.evaluate("() => document.getElementById('risk-form')?.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }))")
                posts_before_confirm = len(st["risk_posts"])
                page.focus("#portfolio-capital-confirm")
                page.keyboard.press("Enter")
                s_confirmed = read_state(page)
                page.click("#run-btn")
                wait_risk_settled(page)
                post = st["risk_posts"][0] if st["risk_posts"] else None
                ok = (
                    s_blocked["portfolioValueRaw"] == ""
                    and s_blocked["portfolioValueAriaInvalid"] == "true"
                    and s_blocked["capBannerHidden"] is False
                    and s_blocked["capBannerRole"] == "alert"
                    and s_blocked["capActionsHidden"] is False
                    and s_blocked["runDisabled"] is True
                    and all(x["disabled"] for x in s_blocked["positions"])
                    and not s_blocked["portfolioValueDisabled"]
                    and not s_blocked["horizontalOverflow"]
                    and posts_after_blocked_submit == 0
                    and posts_before_confirm == 0
                    and s_confirmed["capBannerHidden"] is True
                    and s_confirmed["runDisabled"] is False
                    and post is not None
                    and post["portfolio_value"] == 80000
                )
                record(vp_name, "legacy_missing_capital_blocks_then_keyboard_confirm", ok, {"blockedVal": s_blocked["portfolioValueRaw"], "post": post}, st)
                ctx.close()

                # 4. Invalid capital (-500) -> failed re-import stays blocked -> valid re-import unlocks
                st = new_state()
                ctx = browser.new_context(viewport=vp_size)
                page = ctx.new_page()
                page.on("pageerror", lambda err, s=st: s["page_errors"].append(str(err)))
                def legacy_retry_handler(r: Any, n: int) -> None:
                    if n == 1:
                        fulfill_json(r, {"detail": "fail"}, 500)
                    else:
                        fulfill_json(r, fixtures["portfolios"]["sixty_twenty_plus_twenty_cash"])
                page.route("**/*", make_router(legacy_retry_handler, st))
                page.goto(f"{base_url}/sethiquant.html#section-var")
                page.evaluate(
                    "([k, v]) => sessionStorage.setItem(k, JSON.stringify(v))",
                    [RISK_SESSION_KEY, {"source": "imported", "positions": [["MSFT", 75], ["AAPL", 25]], "portfolioValue": -500, "updatedAt": 1700000000000}],
                )
                page.reload()
                page.wait_for_load_state("domcontentloaded")
                page.focus("#portfolio-capital-reimport")
                page.keyboard.press("Enter")
                wait_import_settled(page)
                s_fail = read_state(page)
                page.focus("#portfolio-capital-reimport")
                page.keyboard.press("Enter")
                page.wait_for_function("() => document.getElementById('run-btn')?.disabled === false", timeout=8000)
                s_ok = read_state(page)
                page.click("#run-btn")
                wait_risk_settled(page)
                post = st["risk_posts"][0] if st["risk_posts"] else None
                ok = (
                    s_fail["runDisabled"] is True
                    and s_fail["portfolioValueRaw"] == ""
                    and s_fail["capBannerHidden"] is False
                    and s_ok["runDisabled"] is False
                    and s_ok["capBannerHidden"] is True
                    and s_ok["portfolioValueNum"] == 80000
                    and post is not None
                    and post["portfolio_value"] == 80000
                )
                record(vp_name, "invalid_capital_failed_then_valid_reimport", ok, {"failDisabled": s_fail["runDisabled"], "post": post}, st)
                ctx.close()

                # 5. Corrupt JSON record -> blocks, hides confirm -> keyboard Use starter unlocks £100,000
                st = new_state()
                ctx = browser.new_context(viewport=vp_size)
                page = ctx.new_page()
                page.on("pageerror", lambda err, s=st: s["page_errors"].append(str(err)))
                page.route("**/*", make_router(lambda r, _n: fulfill_json(r, {}, 500), st))
                page.goto(f"{base_url}/sethiquant.html#section-var")
                page.evaluate("([k]) => sessionStorage.setItem(k, '{bad-json')", [RISK_SESSION_KEY])
                page.reload()
                page.wait_for_load_state("domcontentloaded")
                s_corrupt = read_state(page)
                page.evaluate("() => document.getElementById('risk-form')?.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }))")
                blocked_posts = len(st["risk_posts"])
                page.focus("#portfolio-capital-use-starter")
                page.keyboard.press("Enter")
                s_starter = read_state(page)
                ok = (
                    s_corrupt["runDisabled"] is True
                    and s_corrupt["portfolioValueDisabled"] is True
                    and s_corrupt["capConfirmHidden"] is True
                    and s_corrupt["capStarterHidden"] is False
                    and blocked_posts == 0
                    and s_starter["runDisabled"] is False
                    and s_starter["portfolioValueNum"] == 100000
                    and s_starter["capBannerHidden"] is True
                )
                record(vp_name, "corrupt_json_blocks_then_keyboard_starter", ok, {"corruptHidden": s_corrupt["capConfirmHidden"], "starterVal": s_starter["portfolioValueNum"]}, st)
                ctx.close()

                # 6. Blocked storage (SecurityError) works in-tab with warning
                st = new_state()
                ctx = browser.new_context(viewport=vp_size)
                ctx.add_init_script("""
                    const boom = () => { throw new DOMException('Blocked', 'SecurityError'); };
                    Object.defineProperty(window, 'sessionStorage', {
                        configurable: true,
                        get: () => ({ getItem: boom, setItem: boom, removeItem: boom, clear: boom })
                    });
                """)
                page = ctx.new_page()
                page.on("pageerror", lambda err, s=st: s["page_errors"].append(str(err)))
                page.route("**/*", make_router(lambda r, _n: fulfill_json(r, fixtures["portfolios"]["sixty_twenty_plus_twenty_cash"]), st))
                page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var")
                wait_import_settled(page)
                s_blk = read_state(page)
                page.click("#run-btn")
                wait_risk_settled(page)
                post = st["risk_posts"][0] if st["risk_posts"] else None
                ok = (
                    s_blk["portfolioValueNum"] == 80000
                    and "Session storage unavailable" in s_blk["capNote"]
                    and "Excludes £20,000 cash" in s_blk["capNote"]
                    and not s_blk["horizontalOverflow"]
                    and post is not None
                    and post["portfolio_value"] == 80000
                    and post["positions"] == [{"ticker": "MSFT", "weight": 0.75}, {"ticker": "AAPL", "weight": 0.25}]
                )
                record(vp_name, "blocked_storage_in_tab_import_and_submit", ok, {"capNote": s_blk["capNote"], "post": post}, st)
                ctx.close()

                # 7. Failed re-imports preserve £80,000, cash note, positions, storage, diagnostics
                st = new_state()
                ctx = browser.new_context(viewport=vp_size)
                page = ctx.new_page()
                page.on("pageerror", lambda err, s=st: s["page_errors"].append(str(err)))
                def reimport_handler(r: Any, n: int) -> None:
                    if n == 1:
                        fulfill_json(r, fixtures["portfolios"]["sixty_twenty_plus_twenty_cash"])
                    elif n == 2:
                        fulfill_json(r, {"detail": "boom"}, 500)
                    elif n == 3:
                        fulfill_json(r, fixtures["portfolios"]["invalid_under_100_zero_cash"])
                    elif n == 4:
                        fulfill_json(r, fixtures["portfolios"]["invalid_null_weight"])
                    else:
                        r.abort("failed")
                page.route("**/*", make_router(reimport_handler, st))
                page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var")
                wait_import_settled(page)
                page.click("#run-btn")
                wait_risk_settled(page)
                saved_before = read_state(page)["rawStorage"]
                preserved_all = True
                for _ in range(4):
                    page.click("#risk-import-portfolio")
                    wait_import_settled(page)
                    s_cur = read_state(page)
                    if not (
                        s_cur["portfolioValueNum"] == 80000
                        and [(x["ticker"], x["weight_pct"]) for x in s_cur["positions"]] == [("MSFT", 75), ("AAPL", 25)]
                        and "Excludes £20,000 cash" in s_cur["capNote"]
                        and s_cur["diagnosticsVisible"] is True
                        and s_cur["rawStorage"] == saved_before
                        and s_cur["runDisabled"] is False
                    ):
                        preserved_all = False
                page.click("#run-btn")
                page.wait_for_function("() => document.getElementById('run-btn')?.disabled === false", timeout=8000)
                ok = (
                    preserved_all
                    and len(st["risk_posts"]) == 2
                    and st["risk_posts"][1]["portfolio_value"] == 80000
                )
                record(vp_name, "failed_reimport_preserves_80000_book", ok, {"preservedAll": preserved_all, "posts": len(st["risk_posts"])}, st)
                ctx.close()

                # 8. Custom weight edit preserves £80,000 across reload without stale cash note
                st = new_state()
                ctx = browser.new_context(viewport=vp_size)
                page = ctx.new_page()
                page.on("pageerror", lambda err, s=st: s["page_errors"].append(str(err)))
                page.route("**/*", make_router(lambda r, _n: fulfill_json(r, fixtures["portfolios"]["sixty_twenty_plus_twenty_cash"]), st))
                page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var")
                wait_import_settled(page)
                page.fill("#weight-0", "50")
                page.fill("#weight-1", "50")
                page.goto(f"{base_url}/sethiquant.html#section-var")
                page.wait_for_load_state("domcontentloaded")
                s_custom = read_state(page)
                page.click("#run-btn")
                wait_risk_settled(page)
                post = st["risk_posts"][0] if st["risk_posts"] else None
                ok = (
                    s_custom["portfolioValueNum"] == 80000
                    and [(x["ticker"], x["weight_pct"]) for x in s_custom["positions"]] == [("MSFT", 50), ("AAPL", 50)]
                    and "20.0% of £100,000" not in s_custom["capNote"]
                    and post is not None
                    and post["portfolio_value"] == 80000
                    and post["positions"] == [{"ticker": "MSFT", "weight": 0.5}, {"ticker": "AAPL", "weight": 0.5}]
                )
                record(vp_name, "custom_weight_edit_preserves_80000_across_reload", ok, {"customVal": s_custom["portfolioValueNum"], "post": post}, st)
                ctx.close()

            browser.close()
    finally:
        server.shutdown()

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = len(results) - passed
    print(json.dumps({"suite": "SW-27 Playwright invested capital", "total": len(results), "passed": passed, "failed": failed}, indent=2))
    for r in results:
        print(f" - {r['viewport']} {r['scenario']}: {r['status']} ({r['detail']})")
        if r["status"] != "PASS":
            print(f"   unexpected={r['unexpected']} mutations={r['mutations']} page_errors={r['page_errors']}")
    return 0 if failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    args = parser.parse_args()
    return run_suite(args.screenshot_dir)


if __name__ == "__main__":
    raise SystemExit(main())
