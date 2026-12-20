#!/usr/bin/env python3
"""SW-16 offline Playwright verification: Market Risk Lab portfolio import.

Adapted from SW-11 (ae3dbaeca2179bb487f2e2449aa24899bf54961e) for the SW-12
preview base. Serves the repository locally, intercepts 100% of external HTTP/HTTPS
requests with synthetic fixtures and offline Tailwind/Plotly/Supabase stubs, and
checks every SW-16 requirement at 390x844 (mobile) and 1440x900 (desktop).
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
import time
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURES_PATH = pathlib.Path(__file__).resolve().parent / "fixtures" / "sw16-portfolio-fixtures.json"
CACHE_KEY = "sethiPortfolio:core:v1:fundamental"
API_ORIGIN = "https://sethistock-api.onrender.com"

VIEWPORTS = [
    ("mobile_390", {"width": 390, "height": 844}),
    ("desktop_1440", {"width": 1440, "height": 900}),
]

# Offline stubs keep all external traffic intercepted with zero network egress.
# Real Tailwind CDN styles and Plotly 2.27.0 rendering remain unverified here.
STUB_TAILWIND_JS = """
(() => {
    const style = document.createElement('style');
    style.dataset.sw16Stub = 'tailwind';
    style.textContent = `
        *, *::before, *::after { box-sizing: border-box; }
        body { margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #0f172a; background: #f8fafc; }
        [hidden], .hidden { display: none !important; }
        .grid { display: grid; gap: 8px; }
        .grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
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
        button:disabled, input:disabled { opacity: 0.6; cursor: not-allowed; }
        button:focus-visible, a:focus-visible, input:focus-visible, select:focus-visible {
            outline: 2px solid #2563eb; outline-offset: 2px;
        }
        #portfolio-import-banner { padding: 6px 8px; border: 1px solid #cbd5e1; border-radius: 6px; background: #fff; font-size: 12px; }
        #portfolio-import-actions button { padding: 6px 10px; border-radius: 6px; border: 1px solid #cbd5e1; background: #fff; cursor: pointer; font-size: 12px; font-weight: 700; }
        #portfolio-import-retry { border-color: #fecaca; background: #fef2f2; color: #991b1b; }
        #risk-error { padding: 6px 8px; border: 1px solid #fca5a5; border-radius: 6px; background: #fef2f2; color: #b91c1c; font-size: 12px; }
        .text-red-600, .text-red-700 { color: #b91c1c; }
        .text-emerald-700 { color: #047857; }
    `;
    document.head.appendChild(style);
})();
"""

STUB_PLOTLY_JS = """
(() => {
    window.__sw16PlotlyCalls = window.__sw16PlotlyCalls || [];
    function render(target, data, layout, config) {
        const el = typeof target === 'string' ? document.getElementById(target) : target;
        const id = typeof target === 'string' ? target : (el && el.id) || '';
        window.__sw16PlotlyCalls.push({
            id,
            data: JSON.parse(JSON.stringify(data || [])),
            layout: JSON.parse(JSON.stringify(layout || {})),
            config: JSON.parse(JSON.stringify(config || {}))
        });
        if (el) {
            el.classList.add('js-plotly-plot');
            el.dataset.sw16StubRendered = '1';
            el.textContent = `[Plotly stub: ${id}, traces=${(data || []).length}]`;
        }
        return Promise.resolve(el);
    }
    window.Plotly = {
        newPlot: render,
        react: render,
        Plots: { resize: () => Promise.resolve() }
    };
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
    components = []
    for idx, pos in enumerate(positions):
        weight = float(pos.get("weight", 0.0))
        components.append(
            {
                "ticker": pos.get("ticker", f"ASSET{idx}"),
                "component_var": round(4000.0 * weight, 2),
                "contribution_pct": round(weight * 100.0, 2),
                "standalone_var": round(4800.0 * weight, 2),
                "marginal_var_per_1000": 42.5,
                "weight_pct": round(weight * 100.0, 2),
            }
        )
    return {
        "models": {
            "historical": {"var_loss": 3800, "expected_shortfall_loss": 4900},
            "monte_carlo": {"var_loss": 4000, "expected_shortfall_loss": 5200},
        },
        "distribution": {
            "monte_carlo_pnl_sample": [-6200, -4000, -2100, -500, 0, 800, 1900, 3100, 4600],
        },
        "attribution": {
            "portfolio_var": 4000,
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


def install_interception(context: Any, state: dict[str, Any]) -> None:
    def handle_route(route: Any) -> None:
        req = route.request
        url = req.url
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        path = parsed.path

        if host in ("127.0.0.1", "localhost"):
            route.continue_()
            return

        state["intercepted_external"].append(f"{req.method} {url}")

        if "cdn.tailwindcss.com" in host:
            route.fulfill(status=200, content_type="application/javascript", body=STUB_TAILWIND_JS)
            return
        if "cdn.plot.ly" in host:
            route.fulfill(status=200, content_type="application/javascript", body=STUB_PLOTLY_JS)
            return
        if "cdn.jsdelivr.net" in host and "supabase" in url.lower():
            route.fulfill(status=200, content_type="application/javascript", body=STUB_SUPABASE_JS)
            return
        if "fonts.googleapis.com" in host:
            route.fulfill(status=200, content_type="text/css", body="")
            return
        if "fonts.gstatic.com" in host:
            route.fulfill(status=200, content_type="font/woff2", body=b"")
            return

        if url.startswith(API_ORIGIN):
            if path.startswith("/api/portfolio/"):
                if req.method != "GET":
                    state["portfolio_mutations"].append({"method": req.method, "url": url})
                    route.abort("blockedbyclient")
                    return
                if path.endswith("/performance"):
                    route.fulfill(
                        status=200,
                        content_type="application/json",
                        body=json.dumps(state["performance"]),
                    )
                    return
                state["portfolio_gets"] += 1
                mode = state.get("portfolio_sequence", [state["portfolio_mode"]])
                idx = min(state["portfolio_gets"] - 1, len(mode) - 1)
                current = mode[idx]
                if state["delay_ms"] > 0:
                    time.sleep(state["delay_ms"] / 1000.0)
                if isinstance(current, dict):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(current))
                elif current == "http_500":
                    route.fulfill(status=500, content_type="application/json", body=json.dumps({"detail": "Synthetic upstream failure"}))
                elif current == "network_abort":
                    route.abort("failed")
                else:
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(state["portfolio_payload"]))
                return

            if path == "/api/quant/risk/portfolio" and req.method == "POST":
                body = json.loads(req.post_data or "{}")
                state["risk_posts"].append(body)
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps(make_synthetic_risk_response(body)),
                )
                return

            if path == "/api/telemetry/log":
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True}))
                return

            if path == "/api/quant/risk-free-rate" and req.method == "GET":
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"rate": 4.25}))
                return

            if path == "/api/status":
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"status": "ok"}))
                return

        state["unexpected_external"].append(f"{req.method} {url}")
        route.abort("blockedbyclient")

    context.route("**/*", handle_route)


def read_state(page: Any) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const container = document.getElementById('positions');
            const inputs = container ? Array.from(container.querySelectorAll('input')) : [];
            const positions = container ? Array.from(container.children).map((_, i) => ({
                ticker: (document.getElementById(`ticker-${i}`)?.value || '').trim().toUpperCase(),
                weight_pct: Number(document.getElementById(`weight-${i}`)?.value)
            })) : [];
            const banner = document.getElementById('portfolio-import-banner');
            const actions = document.getElementById('portfolio-import-actions');
            const error = document.getElementById('risk-error');
            const diag = document.getElementById('risk-diagnostics');
            return {
                positions,
                inputsAllDisabled: inputs.length > 0 && inputs.every(i => i.disabled),
                inputsAnyDisabled: inputs.some(i => i.disabled),
                positionsAriaDisabled: container?.getAttribute('aria-disabled') || '',
                portfolioValue: Number(document.getElementById('portfolio-value')?.value || 0),
                weightSummary: document.getElementById('positions-weight-total')?.textContent?.trim() || '',
                bannerText: banner ? banner.textContent.trim() : '',
                bannerRole: banner?.getAttribute('role') || '',
                bannerHidden: banner ? banner.hidden : true,
                bannerHasRed: banner ? banner.classList.contains('text-red-700') : false,
                actionsHidden: actions ? actions.hidden : true,
                retryVisible: !document.getElementById('portfolio-import-retry')?.closest('[hidden]'),
                useStarterVisible: !document.getElementById('portfolio-import-use-starter')?.closest('[hidden]'),
                errorText: error ? error.textContent.trim() : '',
                runBtnDisabled: Boolean(document.getElementById('run-btn')?.disabled),
                runBaselineBtnDisabled: Boolean(document.getElementById('run-baseline-btn')?.disabled),
                optimiserDisabled: Boolean(document.getElementById('open-portfolio-optimiser')?.disabled),
                diagnosticsHidden: diag ? diag.hidden : true,
                horizontalOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
                scrollWidth: document.documentElement.scrollWidth,
                clientWidth: document.documentElement.clientWidth,
                localCache: localStorage.getItem('sethiPortfolio:core:v1:fundamental'),
                plotlyCalls: (window.__sw16PlotlyCalls || []).map(c => ({ id: c.id, traces: c.data }))
            };
        }"""
    )


def wait_for_import_settled(page: Any) -> None:
    page.wait_for_function(
        """() => {
            const banner = document.getElementById('portfolio-import-banner');
            const importBtn = document.getElementById('risk-import-portfolio');
            return banner && !banner.hidden && banner.textContent.trim() !== 'Importing holdings…' && importBtn && !importBtn.disabled;
        }""",
        timeout=10000,
    )


def force_submit_form(page: Any) -> None:
    page.evaluate("() => document.getElementById('risk-form')?.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }))")


def save_shot(page: Any, shot_dir: pathlib.Path | None, name: str) -> None:
    if shot_dir is None:
        return
    shot_dir.mkdir(parents=True, exist_ok=True)
    section = page.locator("#section-var")
    if section.count() > 0:
        section.scroll_into_view_if_needed()
        section.screenshot(path=str(shot_dir / f"{name}.png"))
    else:
        page.screenshot(path=str(shot_dir / f"{name}.png"))


def run_suite(shot_dir: pathlib.Path | None) -> dict[str, Any]:
    fixtures = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    server, port = start_local_server(ROOT)
    base_url = f"http://127.0.0.1:{port}"
    results: list[dict[str, Any]] = []

    def new_state(mode: str = "ok", payload: dict[str, Any] | None = None, sequence: list[Any] | None = None, delay_ms: int = 0) -> dict[str, Any]:
        st: dict[str, Any] = {
            "portfolio_mode": mode,
            "portfolio_payload": copy.deepcopy(payload) if payload is not None else None,
            "performance": copy.deepcopy(fixtures["performance"]),
            "delay_ms": delay_ms,
            "portfolio_gets": 0,
            "portfolio_mutations": [],
            "risk_posts": [],
            "intercepted_external": [],
            "unexpected_external": [],
            "page_errors": [],
        }
        if sequence is not None:
            st["portfolio_sequence"] = copy.deepcopy(sequence)
        return st

    def record(vp: str, scenario: str, ok: bool, detail: Any, state: dict[str, Any]) -> None:
        results.append({
            "viewport": vp,
            "scenario": scenario,
            "status": "PASS" if ok else "FAIL",
            "detail": detail,
            "portfolio_gets": state["portfolio_gets"],
            "portfolio_mutations": len(state["portfolio_mutations"]),
            "unexpected_external": state["unexpected_external"],
            "page_errors": state["page_errors"],
        })

    def open_page(browser: Any, vp_size: dict[str, int], state: dict[str, Any]) -> tuple[Any, Any]:
        ctx = browser.new_context(viewport=vp_size)
        install_interception(ctx, state)
        page = ctx.new_page()
        page.on("pageerror", lambda err: state["page_errors"].append(str(err)))
        return ctx, page

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for vp_name, vp_size in VIEWPORTS:
                    # 1. Baseline 60/40 MSFT -> AAPL
                    src = copy.deepcopy(fixtures["portfolios"]["baseline_msft60_aapl40"])
                    src_before = json.dumps(src, sort_keys=True)
                    state = new_state("ok", src)
                    ctx, page = open_page(browser, vp_size, state)
                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    pre = read_state(page)
                    page.locator("#run-btn").focus()
                    page.locator("#run-btn").press("Enter")
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    post = read_state(page)
                    save_shot(page, shot_dir, f"sw16_{vp_name}_01_valid_60_40")
                    risk_post = state["risk_posts"][0] if state["risk_posts"] else None
                    ok = (
                        pre["positions"] == [{"ticker": "MSFT", "weight_pct": 60}, {"ticker": "AAPL", "weight_pct": 40}]
                        and pre["portfolioValue"] == 100000
                        and pre["bannerText"] == "2 holdings imported"
                        and pre["actionsHidden"] is True
                        and not pre["horizontalOverflow"]
                        and risk_post is not None
                        and risk_post["positions"] == [{"ticker": "MSFT", "weight": 0.6}, {"ticker": "AAPL", "weight": 0.4}]
                        and risk_post["portfolio_value"] == 100000
                        and not post["diagnosticsHidden"]
                        and json.dumps(src, sort_keys=True) == src_before
                        and len(state["portfolio_mutations"]) == 0
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "baseline_msft60_aapl40", ok, {"pre": pre["positions"], "banner": pre["bannerText"], "submitted": risk_post["positions"] if risk_post else None, "overflow": pre["horizontalOverflow"]}, state)
                    ctx.close()

                    # 2. Reversed 40/60 AAPL -> MSFT
                    src_rev = copy.deepcopy(fixtures["portfolios"]["reversed_aapl40_msft60"])
                    src_rev_before = json.dumps(src_rev, sort_keys=True)
                    state = new_state("ok", src_rev)
                    ctx, page = open_page(browser, vp_size, state)
                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    pre = read_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    risk_post = state["risk_posts"][0] if state["risk_posts"] else None
                    ok = (
                        pre["positions"] == [{"ticker": "AAPL", "weight_pct": 40}, {"ticker": "MSFT", "weight_pct": 60}]
                        and risk_post is not None
                        and risk_post["positions"] == [{"ticker": "AAPL", "weight": 0.4}, {"ticker": "MSFT", "weight": 0.6}]
                        and not pre["horizontalOverflow"]
                        and json.dumps(src_rev, sort_keys=True) == src_rev_before
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "reversed_aapl40_msft60", ok, {"pre": pre["positions"], "submitted": risk_post["positions"] if risk_post else None}, state)
                    ctx.close()

                    # 3. Invalid weight cases on first import all reject whole snapshot & block submission
                    for case_name in (
                        "missing_one_weight_omitted",
                        "missing_one_weight_null",
                        "missing_both_weights",
                        "three_holdings_one_null_weight",
                    ):
                        bad_payload = copy.deepcopy(fixtures["portfolios"][case_name])
                        bad_before = json.dumps(bad_payload, sort_keys=True)
                        state = new_state("ok", bad_payload)
                        ctx, page = open_page(browser, vp_size, state)
                        page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                        wait_for_import_settled(page)
                        force_submit_form(page)
                        st = read_state(page)
                        if case_name == "missing_one_weight_null":
                            save_shot(page, shot_dir, f"sw16_{vp_name}_02_blocked_invalid_weight")
                        ok = (
                            "Import failed." in st["bannerText"]
                            and "missing or invalid weights" in st["bannerText"]
                            and st["bannerRole"] == "alert"
                            and st["bannerHasRed"] is True
                            and st["runBtnDisabled"] is True
                            and st["runBaselineBtnDisabled"] is True
                            and st["optimiserDisabled"] is True
                            and st["inputsAllDisabled"] is True
                            and st["positionsAriaDisabled"] == "true"
                            and st["actionsHidden"] is False
                            and st["retryVisible"] is True
                            and st["useStarterVisible"] is True
                            and "Analysis blocked" in st["weightSummary"]
                            and len(state["risk_posts"]) == 0
                            and not st["horizontalOverflow"]
                            and json.dumps(bad_payload, sort_keys=True) == bad_before
                            and len(state["unexpected_external"]) == 0
                            and len(state["page_errors"]) == 0
                        )
                        record(vp_name, f"blocked_{case_name}", ok, {"banner": st["bannerText"], "riskPosts": len(state["risk_posts"]), "overflow": st["horizontalOverflow"]}, state)
                        ctx.close()

                    # 3b. Under-100% zero-cash and out-of-tolerance rounding boundaries reject & block submission
                    total_reject_cases = [
                        ("under_100_msft60_zero_cash", "below 100%", "60.0%"),
                        ("under_100_msft60_aapl20_zero_cash", "below 100%", "80.0%"),
                        ("boundary_99_49_zero_cash", "below 100%", "99.49%"),
                        ("boundary_100_51_zero_cash", "exceed 100%", "100.51%"),
                    ]
                    for case_name, expected_dir, expected_pct in total_reject_cases:
                        bad_payload = copy.deepcopy(fixtures["portfolios"][case_name])
                        bad_before = json.dumps(bad_payload, sort_keys=True)
                        state = new_state("ok", bad_payload)
                        ctx, page = open_page(browser, vp_size, state)
                        page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                        wait_for_import_settled(page)
                        force_submit_form(page)
                        st = read_state(page)
                        if case_name == "under_100_msft60_aapl20_zero_cash":
                            save_shot(page, shot_dir, f"sw16_{vp_name}_02b_blocked_under_100")
                        ok = (
                            "Import failed." in st["bannerText"]
                            and expected_dir in st["bannerText"]
                            and expected_pct in st["bannerText"]
                            and st["bannerRole"] == "alert"
                            and st["bannerHasRed"] is True
                            and st["runBtnDisabled"] is True
                            and st["runBaselineBtnDisabled"] is True
                            and st["optimiserDisabled"] is True
                            and st["inputsAllDisabled"] is True
                            and st["positionsAriaDisabled"] == "true"
                            and st["actionsHidden"] is False
                            and st["retryVisible"] is True
                            and st["useStarterVisible"] is True
                            and "Analysis blocked" in st["weightSummary"]
                            and len(state["risk_posts"]) == 0
                            and not st["horizontalOverflow"]
                            and json.dumps(bad_payload, sort_keys=True) == bad_before
                            and len(state["unexpected_external"]) == 0
                            and len(state["page_errors"]) == 0
                        )
                        record(vp_name, f"blocked_{case_name}", ok, {"banner": st["bannerText"], "riskPosts": len(state["risk_posts"]), "overflow": st["horizontalOverflow"]}, state)
                        ctx.close()

                    # 3c. Valid MSFT 60 + 40 cash
                    cash_payload = copy.deepcopy(fixtures["portfolios"]["valid_msft60_cash40"])
                    state = new_state("ok", cash_payload)
                    ctx, page = open_page(browser, vp_size, state)
                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    pre = read_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-error')?.classList.contains('hidden')", timeout=10000)
                    post = read_state(page)
                    ok = (
                        pre["positions"] == [{"ticker": "MSFT", "weight_pct": 100}]
                        and pre["portfolioValue"] == 60000
                        and pre["bannerText"] == "1 holding imported · 40.0% cash excluded"
                        and pre["actionsHidden"] is True
                        and not pre["horizontalOverflow"]
                        and len(state["risk_posts"]) == 0
                        and "between 2 and 50 assets. Current portfolio: 1." in post["errorText"]
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "valid_msft60_cash40", ok, {"pre": pre["positions"], "value": pre["portfolioValue"], "banner": pre["bannerText"], "submitError": post["errorText"]}, state)
                    ctx.close()

                    # 3d. Inclusive rounding boundaries (99.5% and 100.5% with zero cash) accepted & normalised
                    for case_name, expected_value, expected_positions in [
                        ("boundary_99_5_zero_cash", 99500, [{"ticker": "MSFT", "weight_pct": 59.799}, {"ticker": "AAPL", "weight_pct": 40.201}]),
                        ("boundary_100_5_zero_cash", 100500, [{"ticker": "MSFT", "weight_pct": 60.199}, {"ticker": "AAPL", "weight_pct": 39.801}]),
                    ]:
                        bnd_payload = copy.deepcopy(fixtures["portfolios"][case_name])
                        state = new_state("ok", bnd_payload)
                        ctx, page = open_page(browser, vp_size, state)
                        page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                        wait_for_import_settled(page)
                        pre = read_state(page)
                        page.locator("#run-btn").click()
                        page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                        risk_post = state["risk_posts"][0] if state["risk_posts"] else None
                        ok = (
                            pre["positions"] == expected_positions
                            and pre["portfolioValue"] == expected_value
                            and pre["actionsHidden"] is True
                            and not pre["horizontalOverflow"]
                            and risk_post is not None
                            and len(state["risk_posts"]) == 1
                            and len(state["unexpected_external"]) == 0
                            and len(state["page_errors"]) == 0
                        )
                        record(vp_name, f"valid_{case_name}", ok, {"pre": pre["positions"], "value": pre["portfolioValue"], "banner": pre["bannerText"]}, state)
                        ctx.close()

                    # 4. HTTP 500 blocks first import -> keyboard Retry succeeds with valid 60/40
                    state = new_state(sequence=["http_500", fixtures["portfolios"]["baseline_msft60_aapl40"]])
                    ctx, page = open_page(browser, vp_size, state)
                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    force_submit_form(page)
                    blocked = read_state(page)
                    save_shot(page, shot_dir, f"sw16_{vp_name}_03_blocked_http_500")
                    retry_btn = page.locator("#portfolio-import-retry")
                    retry_btn.focus()
                    retry_btn.press("Enter")
                    wait_for_import_settled(page)
                    retried = read_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    risk_post = state["risk_posts"][0] if state["risk_posts"] else None
                    ok = (
                        blocked["runBtnDisabled"] is True
                        and "Portfolio request failed (500). Analysis is blocked" in blocked["bannerText"]
                        and blocked["actionsHidden"] is False
                        and not blocked["horizontalOverflow"]
                        and retried["runBtnDisabled"] is False
                        and retried["actionsHidden"] is True
                        and retried["inputsAnyDisabled"] is False
                        and retried["positions"] == [{"ticker": "MSFT", "weight_pct": 60}, {"ticker": "AAPL", "weight_pct": 40}]
                        and retried["bannerText"] == "2 holdings imported"
                        and len(state["risk_posts"]) == 1
                        and risk_post["positions"] == [{"ticker": "MSFT", "weight": 0.6}, {"ticker": "AAPL", "weight": 0.4}]
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "http_500_block_then_keyboard_retry", ok, {"blockedBanner": blocked["bannerText"], "retriedBanner": retried["bannerText"], "gets": state["portfolio_gets"], "posts": len(state["risk_posts"])}, state)
                    ctx.close()

                    # 4b. Under-100% zero cash blocks first import -> keyboard Retry succeeds with valid 60/40
                    state = new_state(sequence=[
                        fixtures["portfolios"]["under_100_msft60_zero_cash"],
                        fixtures["portfolios"]["baseline_msft60_aapl40"],
                    ])
                    ctx, page = open_page(browser, vp_size, state)
                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    force_submit_form(page)
                    blocked = read_state(page)
                    retry_btn = page.locator("#portfolio-import-retry")
                    retry_btn.focus()
                    retry_btn.press("Enter")
                    wait_for_import_settled(page)
                    retried = read_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    risk_post = state["risk_posts"][0] if state["risk_posts"] else None
                    ok = (
                        blocked["runBtnDisabled"] is True
                        and "below 100%" in blocked["bannerText"]
                        and "60.0%" in blocked["bannerText"]
                        and blocked["actionsHidden"] is False
                        and not blocked["horizontalOverflow"]
                        and retried["runBtnDisabled"] is False
                        and retried["actionsHidden"] is True
                        and retried["positions"] == [{"ticker": "MSFT", "weight_pct": 60}, {"ticker": "AAPL", "weight_pct": 40}]
                        and len(state["risk_posts"]) == 1
                        and risk_post["positions"] == [{"ticker": "MSFT", "weight": 0.6}, {"ticker": "AAPL", "weight": 0.4}]
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "under_100_block_then_keyboard_retry", ok, {"blockedBanner": blocked["bannerText"], "retriedBanner": retried["bannerText"], "gets": state["portfolio_gets"], "posts": len(state["risk_posts"])}, state)
                    ctx.close()

                    # 5. Network abort blocks first import -> keyboard Use starter portfolio explicitly unlocks starter
                    state = new_state(sequence=["network_abort"])
                    ctx, page = open_page(browser, vp_size, state)
                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    force_submit_form(page)
                    blocked = read_state(page)
                    starter_btn = page.locator("#portfolio-import-use-starter")
                    starter_btn.focus()
                    starter_btn.press("Enter")
                    unlocked = read_state(page)
                    save_shot(page, shot_dir, f"sw16_{vp_name}_04_explicit_starter")
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    risk_post = state["risk_posts"][0] if state["risk_posts"] else None
                    ok = (
                        blocked["runBtnDisabled"] is True
                        and "Failed to fetch. Analysis is blocked" in blocked["bannerText"]
                        and unlocked["runBtnDisabled"] is False
                        and unlocked["actionsHidden"] is True
                        and unlocked["inputsAnyDisabled"] is False
                        and "Using starter portfolio" in unlocked["bannerText"]
                        and unlocked["bannerHasRed"] is False
                        and unlocked["bannerRole"] == "status"
                        and not unlocked["horizontalOverflow"]
                        and len(state["risk_posts"]) == 1
                        and [p["ticker"] for p in risk_post["positions"]] == ["AAPL", "NVDA", "JPM", "GLD"]
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "network_loss_block_then_explicit_starter", ok, {"blockedBanner": blocked["bannerText"], "unlockedBanner": unlocked["bannerText"], "posts": len(state["risk_posts"])}, state)
                    ctx.close()

                    # 6. Failed re-import (HTTP 500, null weight, MSFT 60 zero cash, MSFT 60 + AAPL 20 zero cash) preserves prior valid MSFT 60 / AAPL 40 and diagnostics
                    state = new_state(sequence=[
                        fixtures["portfolios"]["baseline_msft60_aapl40"],
                        "http_500",
                        fixtures["portfolios"]["missing_one_weight_null"],
                        fixtures["portfolios"]["under_100_msft60_zero_cash"],
                        fixtures["portfolios"]["under_100_msft60_aapl20_zero_cash"],
                    ])
                    ctx, page = open_page(browser, vp_size, state)
                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)

                    # Manual re-import -> HTTP 500
                    page.locator("#risk-import-portfolio").click()
                    wait_for_import_settled(page)
                    after_500 = read_state(page)
                    save_shot(page, shot_dir, f"sw16_{vp_name}_05_reimport_warning_preserved")

                    # Manual re-import -> null weight
                    page.locator("#risk-import-portfolio").click()
                    wait_for_import_settled(page)
                    after_null = read_state(page)

                    # Manual re-import -> MSFT 60 zero cash
                    page.locator("#risk-import-portfolio").click()
                    wait_for_import_settled(page)
                    after_under60 = read_state(page)

                    # Manual re-import -> MSFT 60 + AAPL 20 zero cash
                    page.locator("#risk-import-portfolio").click()
                    wait_for_import_settled(page)
                    after_under80 = read_state(page)

                    def preserved(st: dict[str, Any]) -> bool:
                        return (
                            st["positions"] == [{"ticker": "MSFT", "weight_pct": 60}, {"ticker": "AAPL", "weight_pct": 40}]
                            and st["portfolioValue"] == 100000
                            and st["diagnosticsHidden"] is False
                            and st["runBtnDisabled"] is False
                            and st["actionsHidden"] is True
                            and "Previous imported positions kept unchanged." in st["bannerText"]
                            and not st["horizontalOverflow"]
                        )

                    ok = (
                        preserved(after_500)
                        and preserved(after_null)
                        and "AAPL" in after_null["bannerText"]
                        and preserved(after_under60)
                        and "below 100%" in after_under60["bannerText"]
                        and "60.0%" in after_under60["bannerText"]
                        and preserved(after_under80)
                        and "below 100%" in after_under80["bannerText"]
                        and "80.0%" in after_under80["bannerText"]
                        and len(state["risk_posts"]) == 1
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "failed_reimport_preserves_prior_positions", ok, {
                        "after500": after_500["bannerText"],
                        "afterNull": after_null["bannerText"],
                        "afterUnder60": after_under60["bannerText"],
                        "afterUnder80": after_under80["bannerText"],
                        "riskPosts": len(state["risk_posts"]),
                    }, state)
                    ctx.close()

                    # 7. Unchanged source localStorage cache across SethiPortfolio -> Risk Lab import failure
                    src_cache = copy.deepcopy(fixtures["portfolios"]["missing_one_weight_null"])
                    state = new_state("ok", src_cache)
                    ctx, page = open_page(browser, vp_size, state)
                    cached_value = json.dumps({"savedAt": 1766053800000, "payload": src_cache, "performance": fixtures["performance"]})
                    page.goto(f"{base_url}/sethiquant.html", wait_until="domcontentloaded")
                    page.evaluate("([k, v]) => localStorage.setItem(k, v)", [CACHE_KEY, cached_value])
                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    st = read_state(page)
                    ok = (
                        st["localCache"] == cached_value
                        and st["runBtnDisabled"] is True
                        and len(state["risk_posts"]) == 0
                        and len(state["portfolio_mutations"]) == 0
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "source_cache_unchanged_on_invalid_import", ok, {"cacheUnchanged": st["localCache"] == cached_value, "mutations": len(state["portfolio_mutations"])}, state)
                    ctx.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    return {"suite": "SW-16 Playwright import verification", "total": len(results), "passed": passed, "failed": failed, "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SW-16 offline Playwright tests.")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None, help="Optional private directory outside repo for screenshots.")
    parser.add_argument("--json-out", type=pathlib.Path, default=None, help="Optional path for JSON report.")
    args = parser.parse_args()

    summary = run_suite(args.screenshot_dir)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"{summary['suite']}: {summary['passed']} / {summary['total']} PASS, {summary['failed']} FAIL")
    for item in summary["results"]:
        print(f" - {item['viewport']} {item['scenario']}: {item['status']} ({item['detail']})")

    if summary["failed"] > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
