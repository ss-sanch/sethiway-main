#!/usr/bin/env python3
"""SW-26 offline Playwright verification: SethiPortfolio -> Market Risk Lab round-trip.

Runs against the unmodified SW-16 base (46689f30cbf2aac4eb4b9dfde17435bba70a3548).
Serves the repository over 127.0.0.1, intercepts 100% of external HTTP/HTTPS
requests with synthetic fixtures and offline substitute Tailwind/Plotly/Supabase
stubs, and verifies the full SethiPortfolio -> Market Risk Lab journey at
390x844 (mobile) and 1440x900 (desktop).

Optional --screenshot-dir writes screenshots outside the repository for private
review (do not commit PNG files).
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
PORTFOLIO_CACHE_KEY = "sethiPortfolio:core:v1:fundamental"

VIEWPORTS = [
    ("mobile_390", {"width": 390, "height": 844}),
    ("desktop_1440", {"width": 1440, "height": 900}),
]

# Offline substitute styling/chart/auth stubs keep zero external network egress.
# Real Tailwind Play CDN styling, fonts and native Plotly 2.32/2.35 rendering
# remain unverified here.
STUB_TAILWIND_JS = """
(() => {
    const style = document.createElement('style');
    style.dataset.sw26Stub = 'tailwind';
    style.textContent = `
        *, *::before, *::after { box-sizing: border-box; }
        body { margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #0f172a; background: #f8fafc; overflow-x: clip; }
        [hidden], .hidden { display: none !important; }
        .grid { display: grid; gap: 8px; }
        .grid-cols-1 { grid-template-columns: minmax(0, 1fr); }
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
        .overflow-x-auto { overflow-x: auto; max-width: 100%; }
        img { max-width: 100%; }
        main, .quant-main { max-width: 1280px; margin: 0 auto; padding: 12px; width: 100%; }
        table { width: 100%; border-collapse: collapse; }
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
    window.__sw26PlotlyCalls = window.__sw26PlotlyCalls || [];
    function render(target, data, layout, config) {
        const el = typeof target === 'string' ? document.getElementById(target) : target;
        const id = typeof target === 'string' ? target : (el && el.id) || '';
        window.__sw26PlotlyCalls.push({
            id,
            data: JSON.parse(JSON.stringify(data || [])),
            layout: JSON.parse(JSON.stringify(layout || {})),
            config: JSON.parse(JSON.stringify(config || {}))
        });
        if (el) {
            el.classList.add('js-plotly-plot');
            el.dataset.sw26StubRendered = '1';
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


def make_risk_analytics_response(snapshot_payload: dict[str, Any]) -> dict[str, Any]:
    holdings = (snapshot_payload.get("snapshot") or {}).get("holdings") or []
    invested = sum(float(h.get("weight_pct") or 0) for h in holdings if h.get("weight_pct") is not None)
    components = []
    tickers = []
    for h in holdings:
        sym = h.get("symbol", "UNK")
        tickers.append(sym)
        w = float(h.get("weight_pct") or 0)
        inv_w = (w / invested * 100.0) if invested > 0 else 0.0
        components.append(
            {
                "ticker": sym,
                "contribution_pct": round(inv_w, 2),
                "invested_weight_pct": round(inv_w, 2),
            }
        )
    matrix: dict[str, dict[str, float]] = {}
    for a in tickers:
        matrix[a] = {b: (1.0 if a == b else 0.65) for b in tickers}
    top = max(components, key=lambda c: c["invested_weight_pct"]) if components else None
    return {
        "portfolio": {"holding_count": len(components)},
        "parameters": {"observations": 252, "confidence": 0.99, "horizon_days": 10, "lookback": "2y"},
        "attribution": {"diversification_pct": 12.0, "components": components},
        "concentration": {
            "top_risk_contributor": top,
            "top_5_invested_weight_pct": 100.0,
            "effective_holdings": round(100.0 / max(1.0, sum((c["invested_weight_pct"] / 10.0) ** 2 for c in components)), 2),
            "weighted_average_correlation": 0.65,
            "highest_correlation_pair": {"left": tickers[0], "right": tickers[1], "correlation": 0.65} if len(tickers) >= 2 else None,
            "lowest_correlation_pair": {"left": tickers[0], "right": tickers[1], "correlation": 0.65} if len(tickers) >= 2 else None,
            "largest_risk_weight_gap": {"ticker": top["ticker"], "contribution_pct": top["contribution_pct"], "invested_weight_pct": top["invested_weight_pct"], "risk_minus_weight_pp": 0.0} if top else None,
        },
        "correlation": {"tickers": tickers, "matrix": matrix},
        "methodology": "Synthetic offline Euler VaR fixture.",
    }


def make_synthetic_risk_response(payload: dict[str, Any]) -> dict[str, Any]:
    positions = payload.get("positions") or []
    pv = float(payload.get("portfolio_value") or 100000.0)
    base_var = round(0.04 * pv, 2)
    components = []
    for idx, pos in enumerate(positions):
        weight = float(pos.get("weight", 0.0))
        components.append(
            {
                "ticker": pos.get("ticker", f"ASSET{idx}"),
                "component_var": round(base_var * weight, 2),
                "contribution_pct": round(weight * 100.0, 2),
                "standalone_var": round(base_var * 1.2 * weight, 2),
                "marginal_var_per_1000": 40.0,
                "weight_pct": round(weight * 100.0, 2),
            }
        )
    return {
        "models": {
            "historical": {"var_loss": round(base_var * 0.95, 2), "expected_shortfall_loss": round(base_var * 1.22, 2)},
            "monte_carlo": {"var_loss": base_var, "expected_shortfall_loss": round(base_var * 1.30, 2)},
        },
        "distribution": {
            "monte_carlo_pnl_sample": [-base_var * 1.5, -base_var, -base_var * 0.5, 0, base_var * 0.4, base_var],
        },
        "attribution": {
            "portfolio_var": base_var,
            "diversification_pct": 14.5,
            "components": components,
        },
        "stress_testing": {
            "worst_scenario": "Severe Sell-off",
            "worst_pnl": -round(pv * 0.12, 2),
            "scenarios": [
                {"name": "Tech Drawdown", "equity_pnl": -round(pv * 0.07, 2), "options_pnl": 0, "total_pnl": -round(pv * 0.07, 2)},
                {"name": "Severe Sell-off", "equity_pnl": -round(pv * 0.12, 2), "options_pnl": 0, "total_pnl": -round(pv * 0.12, 2)},
            ],
        },
        "derivatives": {"active": False, "options": []},
        "diagnostics": {
            "historical_observations": 252,
            "correlation_matrix": {},
        },
    }


def make_state(fixtures: dict[str, Any], sequence: list[Any]) -> dict[str, Any]:
    return {
        "portfolio_sequence": list(sequence),
        "portfolio_gets": 0,
        "portfolio_writes": [],
        "risk_posts": [],
        "telemetry_posts": [],
        "unexpected_external": [],
        "performance": copy.deepcopy(fixtures["performance"]),
        "exposures": copy.deepcopy(fixtures["exposuresTemplate"]),
        "page_errors": [],
    }


def current_portfolio_item(state: dict[str, Any]) -> Any:
    seq = state["portfolio_sequence"]
    idx = min(max(state["portfolio_gets"] - 1, 0), len(seq) - 1)
    return seq[idx]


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
                    state["portfolio_writes"].append({"method": req.method, "url": url})
                    route.abort("blockedbyclient")
                    return
                if path.endswith("/performance"):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(state["performance"]))
                    return
                if path.endswith("/exposures"):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(state["exposures"]))
                    return
                if path.endswith("/risk-analytics"):
                    item = current_portfolio_item(state)
                    body = make_risk_analytics_response(item) if isinstance(item, dict) else {"portfolio": {"holding_count": 0}, "attribution": {"components": []}, "correlation": {"tickers": [], "matrix": {}}}
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
                    return
                if path.endswith("/journal"):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({"journal": []}))
                    return
                if path.endswith("/transactions"):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({"transactions": []}))
                    return
                if path.endswith("/attribution"):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({"periods": {}}))
                    return
                if path.endswith("/fx-analytics"):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({}))
                    return

                state["portfolio_gets"] += 1
                item = current_portfolio_item(state)
                if isinstance(item, dict):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(item))
                elif item == "http_500":
                    route.fulfill(status=500, content_type="application/json", body=json.dumps({"detail": "Synthetic upstream failure"}))
                elif item == "network_error":
                    route.abort("failed")
                else:
                    raise AssertionError(f"Unknown mock portfolio item: {item!r}")
                return

            if path == "/api/quant/risk/portfolio" and req.method == "POST":
                payload = json.loads(req.post_data or "{}")
                state["risk_posts"].append(payload)
                route.fulfill(status=200, content_type="application/json", body=json.dumps(make_synthetic_risk_response(payload)))
                return

            if path == "/api/quant/risk-free-rate":
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"rate": 0.045, "source": "synthetic"}))
                return

            if path == "/api/telemetry/log":
                state["telemetry_posts"].append(json.loads(req.post_data or "{}"))
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True}))
                return

        state["unexpected_external"].append(f"{req.method} {url}")
        route.abort("blockedbyclient")

    context.route("**/*", handle_route)


def read_quant_positions(page: Any) -> list[tuple[str, str]]:
    rows = page.evaluate(
        """() => Array.from(document.querySelectorAll('#positions > div')).map((_, i) => [
            document.getElementById(`ticker-${i}`)?.value ?? '',
            document.getElementById(`weight-${i}`)?.value ?? ''
        ])"""
    )
    return [(r[0], r[1]) for r in rows]


def read_session_state(page: Any) -> Any:
    return page.evaluate(
        """key => {
            const raw = sessionStorage.getItem(key);
            return raw ? JSON.parse(raw) : null;
        }""",
        RISK_SESSION_KEY,
    )


def read_portfolio_view(page: Any) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const rows = Array.from(document.querySelectorAll('#holdings-table tr')).map(tr => {
                const tds = Array.from(tr.querySelectorAll('td'));
                return tds.map(td => td.textContent.replace(/\\s+/g, ' ').trim());
            });
            const calls = window.__sw26PlotlyCalls || [];
            const pie = [...calls].reverse().find(c => c.id === 'weights-chart');
            return {
                portfolioValue: document.getElementById('portfolio-value')?.textContent?.trim(),
                largestPosition: document.getElementById('largest-position')?.textContent?.trim(),
                holdingsCount: document.getElementById('holdings-count')?.textContent?.trim(),
                rows,
                pieLabels: pie?.data?.[0]?.labels ?? null,
                pieValues: pie?.data?.[0]?.values ?? null,
            };
        }"""
    )


def assert_no_horizontal_overflow(page: Any, label: str) -> None:
    metrics = page.evaluate("() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })")
    assert metrics["sw"] <= metrics["iw"] + 1, f"{label}: horizontal overflow {metrics['sw']}px > {metrics['iw']}px"


def navigate_portfolio_to_risk_lab(page: Any, base_url: str, shot_prefix: str | None = None) -> dict[str, Any]:
    page.goto(f"{base_url}/sethiportfolio.html", wait_until="domcontentloaded")
    page.wait_for_function(
        "() => { const el = document.getElementById('holdings-count'); return el && el.textContent.includes('position'); }"
    )
    page.wait_for_timeout(100)
    portfolio_view = read_portfolio_view(page)

    # Reveal Risk & Exposure tab via keyboard and follow real handoff link via Enter
    risk_tab = page.locator("button[data-lab-tab='risk']")
    risk_tab.scroll_into_view_if_needed()
    risk_tab.focus()
    page.keyboard.press("Enter")
    page.wait_for_selector("a[href*='source=sethiportfolio-risk']", state="visible")

    if shot_prefix:
        page.screenshot(path=f"{shot_prefix}_portfolio.png", full_page=False)

    handoff = page.locator("a[href='sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var']")
    handoff.scroll_into_view_if_needed()
    handoff.focus()
    page.keyboard.press("Enter")
    page.wait_for_url("**/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var")
    return portfolio_view


def submit_risk_via_keyboard(page: Any) -> None:
    run_btn = page.locator("#run-btn")
    run_btn.scroll_into_view_if_needed()
    run_btn.focus()
    page.keyboard.press("Enter")


def check_clean(state: dict[str, Any], label: str) -> None:
    assert state["portfolio_writes"] == [], f"{label}: unexpected portfolio writes: {state['portfolio_writes']}"
    assert state["unexpected_external"] == [], f"{label}: unexpected external requests: {state['unexpected_external']}"
    assert state["page_errors"] == [], f"{label}: page errors: {state['page_errors']}"


def run_scenario_roundtrip_60_40(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, vp: dict[str, int], shot_dir: pathlib.Path | None) -> str:
    p = fixtures["portfolios"]["sixty_forty"]
    state = make_state(fixtures, [p, p])
    context = browser.new_context(viewport=vp)
    install_interception(context, state)
    page = context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    shot_prefix = str(shot_dir / f"sw26_{vp_name}_60_40") if shot_dir else None
    pv = navigate_portfolio_to_risk_lab(page, base_url, shot_prefix)
    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.textContent.includes('2 holdings imported')")

    assert pv["portfolioValue"] == "£100,000", pv
    assert pv["largestPosition"] == "MSFT · 60.00%", pv
    assert pv["pieLabels"] == ["MSFT", "AAPL"] and pv["pieValues"] == [60, 40], pv
    assert_no_horizontal_overflow(page, f"{vp_name}/60_40")

    positions = read_quant_positions(page)
    assert positions == [("MSFT", "60"), ("AAPL", "40")], positions
    assert page.locator("#portfolio-value").input_value() == "100000"
    assert page.locator("#positions-weight-total").inner_text().strip() == "Total: 100%"

    submit_risk_via_keyboard(page)
    page.wait_for_function("() => document.getElementById('risk-diagnostics')?.hidden === false")
    assert len(state["risk_posts"]) == 1
    req = state["risk_posts"][0]
    assert req["positions"] == [{"ticker": "MSFT", "weight": 0.6}, {"ticker": "AAPL", "weight": 0.4}], req
    assert req["portfolio_value"] == 100000, req
    assert req["confidence"] == 0.99 and req["horizon_days"] == 10 and req["lookback"] == "2y", req
    assert read_session_state(page)["source"] == "imported"
    assert read_session_state(page)["positions"] == [["MSFT", 60], ["AAPL", 40]]
    if shot_prefix:
        page.screenshot(path=f"{shot_prefix}_risk.png", full_page=False)
    check_clean(state, f"{vp_name}/60_40")
    context.close()
    return "PASS (portfolio & risk match: MSFT 60% / AAPL 40%, £100,000)"


def run_scenario_reversed_40_60(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, vp: dict[str, int], shot_dir: pathlib.Path | None) -> str:
    p = fixtures["portfolios"]["reversed_forty_sixty"]
    state = make_state(fixtures, [p, p])
    context = browser.new_context(viewport=vp)
    install_interception(context, state)
    page = context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    pv = navigate_portfolio_to_risk_lab(page, base_url)
    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.textContent.includes('2 holdings imported')")

    # Discrepancy D1: sethiportfolio.html uses holdings[0] on this base (SW-17 absent)
    assert pv["largestPosition"] == "AAPL · 40.00%", f"Expected D1 reproduction, got {pv['largestPosition']}"
    assert pv["pieLabels"] == ["AAPL", "MSFT"] and pv["pieValues"] == [40, 60], pv

    positions = read_quant_positions(page)
    assert positions == [("AAPL", "40"), ("MSFT", "60")], positions
    assert page.locator("#portfolio-value").input_value() == "100000"
    assert_no_horizontal_overflow(page, f"{vp_name}/reversed_40_60")

    submit_risk_via_keyboard(page)
    page.wait_for_function("() => document.getElementById('risk-diagnostics')?.hidden === false")
    assert len(state["risk_posts"]) == 1
    req = state["risk_posts"][0]
    assert req["positions"] == [{"ticker": "AAPL", "weight": 0.4}, {"ticker": "MSFT", "weight": 0.6}], req
    assert req["portfolio_value"] == 100000, req
    check_clean(state, f"{vp_name}/reversed_40_60")
    context.close()
    return "PASS + D1 reproduced (largest card showed 'AAPL · 40.00%'; Risk Lab preserved AAPL 40% / MSFT 60%, £100,000)"


def run_scenario_60_20_plus_20_cash(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, vp: dict[str, int], shot_dir: pathlib.Path | None) -> str:
    p = fixtures["portfolios"]["sixty_twenty_plus_twenty_cash"]
    state = make_state(fixtures, [p, p])
    context = browser.new_context(viewport=vp)
    install_interception(context, state)
    page = context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    shot_prefix = str(shot_dir / f"sw26_{vp_name}_cash20") if shot_dir else None
    pv = navigate_portfolio_to_risk_lab(page, base_url, shot_prefix)
    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.textContent.includes('20.0% cash excluded')")

    assert pv["portfolioValue"] == "£100,000", pv
    assert pv["largestPosition"] == "MSFT · 60.00%", pv
    assert pv["pieLabels"] == ["MSFT", "AAPL", "Cash"] and pv["pieValues"] == [60, 20, 20], pv

    positions = read_quant_positions(page)
    assert positions == [("MSFT", "75"), ("AAPL", "25")], positions
    assert page.locator("#portfolio-value").input_value() == "80000"
    assert page.locator("#positions-weight-total").inner_text().strip() == "Total: 100%"
    assert_no_horizontal_overflow(page, f"{vp_name}/cash20")

    submit_risk_via_keyboard(page)
    page.wait_for_function("() => document.getElementById('risk-diagnostics')?.hidden === false")
    assert len(state["risk_posts"]) == 1
    req = state["risk_posts"][0]
    assert req["positions"] == [{"ticker": "MSFT", "weight": 0.75}, {"ticker": "AAPL", "weight": 0.25}], req
    assert req["portfolio_value"] == 80000, req
    # GBP capital equivalence
    assert req["portfolio_value"] * 0.75 == 60000.0
    assert req["portfolio_value"] * 0.25 == 20000.0
    if shot_prefix:
        page.screenshot(path=f"{shot_prefix}_risk.png", full_page=False)

    # Discrepancy D2: revisiting sethiquant.html without ?portfolio= restores 75/25 but resets #portfolio-value to 100000
    page.goto(f"{base_url}/sethiquant.html#section-var", wait_until="domcontentloaded")
    page.wait_for_selector("#positions input")
    revisited_positions = read_quant_positions(page)
    revisited_value = page.locator("#portfolio-value").input_value()
    assert revisited_positions == [("MSFT", "75"), ("AAPL", "25")], revisited_positions
    assert revisited_value == "100000", f"Expected D2 reproduction (100000), got {revisited_value}"

    check_clean(state, f"{vp_name}/cash20")
    context.close()
    return "PASS + D2 reproduced (risk POST £80,000 MSFT 75% / AAPL 25%; revisit without ?portfolio= reverted #portfolio-value to 100000)"


def run_scenario_failed_reimport_and_retry(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, vp: dict[str, int], shot_dir: pathlib.Path | None) -> str:
    p_cash = fixtures["portfolios"]["sixty_twenty_plus_twenty_cash"]
    p_under = fixtures["portfolios"]["invalid_under_100_zero_cash"]
    p_null = fixtures["portfolios"]["invalid_null_weight"]
    p_rev = fixtures["portfolios"]["reversed_forty_sixty"]
    state = make_state(fixtures, [p_cash, "http_500", p_under, p_null, "network_error", p_rev])
    context = browser.new_context(viewport=vp)
    install_interception(context, state)
    page = context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", wait_until="domcontentloaded")
    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.textContent.includes('20.0% cash excluded')")
    submit_risk_via_keyboard(page)
    page.wait_for_function("() => document.getElementById('risk-diagnostics')?.hidden === false")
    assert len(state["risk_posts"]) == 1
    expected_saved = read_session_state(page)
    assert expected_saved["positions"] == [["MSFT", 75], ["AAPL", 25]]

    expected_substrings = [
        "portfolio request failed (500)",
        "below 100% (80.0%; must total 100%)",
        "missing or invalid weights (aapl)",
        "failed to fetch",
    ]
    for idx, needle in enumerate(expected_substrings, start=1):
        import_btn = page.locator("#risk-import-portfolio")
        import_btn.scroll_into_view_if_needed()
        import_btn.focus()
        page.keyboard.press("Enter")
        page.wait_for_function(
            "needle => { const b = document.getElementById('portfolio-import-banner'); return b && b.getAttribute('role') === 'alert' && b.textContent.includes('Previous imported positions kept unchanged.') && b.textContent.toLowerCase().includes(needle); }",
            arg=needle,
        )
        assert state["portfolio_gets"] == idx + 1, (idx, state["portfolio_gets"])
        assert read_quant_positions(page) == [("MSFT", "75"), ("AAPL", "25")]
        assert page.locator("#portfolio-value").input_value() == "80000"
        assert page.locator("#risk-diagnostics").evaluate("el => el.hidden") is False
        assert page.locator("#portfolio-import-actions").evaluate("el => el.hidden") is True
        assert read_session_state(page)["positions"] == [["MSFT", 75], ["AAPL", 25]]
        assert len(state["risk_posts"]) == 1

    # Submitting immediately after failed re-imports must send the last good book, never starter
    with page.expect_response(lambda r: r.url.endswith("/api/quant/risk/portfolio") and r.request.method == "POST"):
        submit_risk_via_keyboard(page)
    page.wait_for_function("() => !document.getElementById('run-btn').disabled")
    assert len(state["risk_posts"]) == 2
    assert state["risk_posts"][1]["positions"] == [{"ticker": "MSFT", "weight": 0.75}, {"ticker": "AAPL", "weight": 0.25}]
    assert state["risk_posts"][1]["portfolio_value"] == 80000

    # Retry succeeds with reversed 40/60 snapshot (£100,000) and clears stale diagnostics
    import_btn = page.locator("#risk-import-portfolio")
    import_btn.focus()
    page.keyboard.press("Enter")
    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.textContent === '2 holdings imported'")
    assert read_quant_positions(page) == [("AAPL", "40"), ("MSFT", "60")]
    assert page.locator("#portfolio-value").input_value() == "100000"
    assert page.locator("#risk-diagnostics").evaluate("el => el.hidden") is True
    submit_risk_via_keyboard(page)
    page.wait_for_function("() => document.getElementById('risk-diagnostics')?.hidden === false")
    assert len(state["risk_posts"]) == 3
    assert state["risk_posts"][2]["positions"] == [{"ticker": "AAPL", "weight": 0.4}, {"ticker": "MSFT", "weight": 0.6}]
    assert state["risk_posts"][2]["portfolio_value"] == 100000
    assert_no_horizontal_overflow(page, f"{vp_name}/failed_reimport")
    check_clean(state, f"{vp_name}/failed_reimport")
    context.close()
    return "PASS (4 failed re-imports preserved MSFT 75%/AAPL 25% £80,000; retry loaded AAPL 40%/MSFT 60% £100,000)"


def run_scenario_initial_http_500_retry(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, vp: dict[str, int], shot_dir: pathlib.Path | None) -> str:
    p_cash = fixtures["portfolios"]["sixty_twenty_plus_twenty_cash"]
    state = make_state(fixtures, ["http_500", p_cash])
    context = browser.new_context(viewport=vp)
    install_interception(context, state)
    page = context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", wait_until="domcontentloaded")
    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.getAttribute('role') === 'alert'")

    assert page.locator("#portfolio-import-actions").evaluate("el => el.hidden") is False
    assert page.locator("#run-btn").is_disabled()
    assert page.locator("#run-baseline-btn").is_disabled()
    assert page.locator("#ticker-0").is_disabled()
    assert read_session_state(page) is None

    # Attempt direct submit event to ensure starter positions cannot be submitted while blocked
    page.evaluate("() => document.getElementById('risk-form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))")
    page.wait_for_timeout(100)
    assert len(state["risk_posts"]) == 0
    assert "blocked" in page.locator("#risk-error").inner_text().lower()

    if shot_dir:
        page.screenshot(path=str(shot_dir / f"sw26_{vp_name}_initial_500_blocked.png"), full_page=False)

    # Keyboard retry succeeds with 60/20 + 20 cash
    retry_btn = page.locator("#portfolio-import-retry")
    retry_btn.focus()
    page.keyboard.press("Enter")
    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.textContent.includes('20.0% cash excluded')")
    assert page.locator("#portfolio-import-actions").evaluate("el => el.hidden") is True
    assert read_quant_positions(page) == [("MSFT", "75"), ("AAPL", "25")]
    assert page.locator("#portfolio-value").input_value() == "80000"

    submit_risk_via_keyboard(page)
    page.wait_for_function("() => document.getElementById('risk-diagnostics')?.hidden === false")
    assert len(state["risk_posts"]) == 1
    assert state["risk_posts"][0]["positions"] == [{"ticker": "MSFT", "weight": 0.75}, {"ticker": "AAPL", "weight": 0.25}]
    assert state["risk_posts"][0]["portfolio_value"] == 80000
    assert_no_horizontal_overflow(page, f"{vp_name}/initial_500_retry")
    check_clean(state, f"{vp_name}/initial_500_retry")
    context.close()
    return "PASS (HTTP 500 blocked starter submit; Enter retry imported MSFT 75%/AAPL 25% £80,000)"


def run_scenario_under_100_cross_page_retry(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, vp: dict[str, int], shot_dir: pathlib.Path | None) -> str:
    p_under = fixtures["portfolios"]["invalid_under_100_zero_cash"]
    p_6040 = fixtures["portfolios"]["sixty_forty"]
    # Request 1: sethiportfolio.html; Request 2: sethiquant.html (blocked); Request 3: retry (60/40)
    state = make_state(fixtures, [p_under, p_under, p_6040])
    context = browser.new_context(viewport=vp)
    install_interception(context, state)
    page = context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    pv = navigate_portfolio_to_risk_lab(page, base_url)
    # Discrepancy D3: sethiportfolio.html accepts & displays 80% zero-cash book without warning
    assert pv["pieLabels"] == ["MSFT", "AAPL"] and pv["pieValues"] == [60, 20], pv

    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.getAttribute('role') === 'alert'")
    banner_text = page.locator("#portfolio-import-banner").inner_text()
    assert "below 100% (80.0%; must total 100%)" in banner_text, banner_text
    assert page.locator("#run-btn").is_disabled()
    assert read_session_state(page) is None
    page.evaluate("() => document.getElementById('risk-form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))")
    assert len(state["risk_posts"]) == 0

    retry_btn = page.locator("#portfolio-import-retry")
    retry_btn.focus()
    page.keyboard.press("Enter")
    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.textContent === '2 holdings imported'")
    assert read_quant_positions(page) == [("MSFT", "60"), ("AAPL", "40")]
    assert page.locator("#portfolio-value").input_value() == "100000"
    submit_risk_via_keyboard(page)
    page.wait_for_function("() => document.getElementById('risk-diagnostics')?.hidden === false")
    assert len(state["risk_posts"]) == 1
    assert state["risk_posts"][0]["positions"] == [{"ticker": "MSFT", "weight": 0.6}, {"ticker": "AAPL", "weight": 0.4}]
    assert state["risk_posts"][0]["portfolio_value"] == 100000
    assert_no_horizontal_overflow(page, f"{vp_name}/under_100_cross_page")
    check_clean(state, f"{vp_name}/under_100_cross_page")
    context.close()
    return "PASS + D3 reproduced (Portfolio rendered 80% zero-cash; Risk Lab rejected & blocked starter; retry imported 60/40 £100,000)"


def run_scenario_telemetry_isolation(browser: Any, base_url: str, fixtures: dict[str, Any], vp_name: str, vp: dict[str, int], shot_dir: pathlib.Path | None) -> str:
    p_6040 = fixtures["portfolios"]["sixty_forty"]
    state = make_state(fixtures, [p_6040])
    context = browser.new_context(viewport=vp)
    install_interception(context, state)
    page = context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", wait_until="domcontentloaded")
    page.wait_for_function("() => document.getElementById('portfolio-import-banner')?.textContent === '2 holdings imported'")
    page.wait_for_timeout(1350)
    assert len(state["telemetry_posts"]) >= 1, "Expected intercepted telemetry POST after 1s"
    assert state["portfolio_writes"] == []
    assert state["risk_posts"] == []
    check_clean(state, f"{vp_name}/telemetry_isolation")
    context.close()
    return f"PASS ({len(state['telemetry_posts'])} intercepted telemetry POST; 0 portfolio writes)"


SCENARIOS = [
    ("roundtrip_60_40", run_scenario_roundtrip_60_40),
    ("roundtrip_reversed_40_60", run_scenario_reversed_40_60),
    ("roundtrip_60_20_plus_20_cash", run_scenario_60_20_plus_20_cash),
    ("failed_reimport_preserves_last_good_book_and_retry", run_scenario_failed_reimport_and_retry),
    ("initial_http_500_blocks_starter_then_retry", run_scenario_initial_http_500_retry),
    ("under_100_cross_page_and_retry", run_scenario_under_100_cross_page_retry),
    ("telemetry_isolation", run_scenario_telemetry_isolation),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="SW-26 SethiPortfolio -> Market Risk Lab offline Playwright suite")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None, help="Optional directory outside repo for private screenshots")
    args = parser.parse_args()

    fixtures = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    shot_dir = args.screenshot_dir
    if shot_dir:
        shot_dir.mkdir(parents=True, exist_ok=True)

    server, port = start_local_server(ROOT)
    base_url = f"http://127.0.0.1:{port}"
    passed = 0
    total = 0

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for vp_name, vp in VIEWPORTS:
                for name, fn in SCENARIOS:
                    total += 1
                    detail = fn(browser, base_url, fixtures, vp_name, vp, shot_dir)
                    passed += 1
                    print(f"[PASS] {vp_name} :: {name} -> {detail}")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    print(f"\nSW-26 Playwright verification complete: {passed} / {total} PASS (0 external leaks, 0 portfolio writes).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
