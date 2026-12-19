#!/usr/bin/env python3
"""SW-11 offline Playwright audit: synthetic two-holding portfolio -> Market Risk Lab.

Serves the repository locally, intercepts every external HTTP/HTTPS request, runs
checks at 390x844 (mobile) and 1440x900 (desktop), and reports expected vs actual
values for every reproduced defect. Exits 1 when audit assertions fail.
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
FIXTURES_PATH = pathlib.Path(__file__).resolve().parent / "fixtures" / "sw11-portfolio-fixtures.json"
CACHE_KEY = "sethiPortfolio:core:v1:fundamental"
API_ORIGIN = "https://sethistock-api.onrender.com"

VIEWPORTS = [
    ("mobile_390", {"width": 390, "height": 844}),
    ("desktop_1440", {"width": 1440, "height": 900}),
]

# Offline stubs keep 100% of external requests intercepted with zero network egress.
# Styled Tailwind layout and native Plotly rendering are explicitly NOT verified by this script.
STUB_TAILWIND_JS = """
(() => {
    const style = document.createElement('style');
    style.dataset.sw11Stub = 'tailwind';
    style.textContent = `
        *, *::before, *::after { box-sizing: border-box; }
        body { margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #0f172a; background: #f8fafc; }
        [hidden], .hidden { display: none !important; }
        .grid { display: grid; gap: 8px; }
        .flex { display: flex; gap: 8px; align-items: center; }
        .flex-col { flex-direction: column; align-items: stretch; }
        .quant-main, main { max-width: 1280px; margin: 0 auto; padding: 12px; }
        button, input, select { font: inherit; }
        input, select { padding: 6px 8px; border: 1px solid #cbd5e1; border-radius: 6px; width: 100%; }
        button:focus-visible, a:focus-visible, input:focus-visible, select:focus-visible {
            outline: 2px solid #2563eb; outline-offset: 2px;
        }
        #portfolio-import-banner { padding: 6px 8px; border: 1px solid #cbd5e1; border-radius: 6px; background: #fff; }
        #risk-error { padding: 6px 8px; border: 1px solid #fca5a5; border-radius: 6px; background: #fef2f2; color: #b91c1c; }
        .text-red-700 { color: #b91c1c; }
    `;
    document.head.appendChild(style);
})();
"""

STUB_PLOTLY_JS = """
(() => {
    window.__sw11PlotlyCalls = window.__sw11PlotlyCalls || [];
    function render(target, data, layout, config) {
        const el = typeof target === 'string' ? document.getElementById(target) : target;
        const id = typeof target === 'string' ? target : (el && el.id) || '';
        window.__sw11PlotlyCalls.push({
            id,
            data: JSON.parse(JSON.stringify(data || [])),
            layout: JSON.parse(JSON.stringify(layout || {})),
            config: JSON.parse(JSON.stringify(config || {}))
        });
        if (el) {
            el.classList.add('js-plotly-plot');
            el.dataset.sw11StubRendered = '1';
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


def start_local_server(directory: pathlib.Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def build_synthetic_risk_response(payload: dict[str, Any]) -> dict[str, Any]:
    positions = payload.get("positions", [])
    value = float(payload.get("portfolio_value") or 100000)
    var_loss = round(value * 0.12, 2)
    components = [
        {
            "ticker": pos["ticker"],
            "component_var": round(var_loss * float(pos["weight"]), 2),
            "contribution_pct": round(float(pos["weight"]) * 100, 4),
            "standalone_var": round(var_loss * 1.15 * float(pos["weight"]), 2),
            "marginal_var_per_1000": 120.0,
            "weight_pct": round(float(pos["weight"]) * 100, 4),
        }
        for pos in positions
    ]
    matrix = {
        a["ticker"]: {
            b["ticker"]: 1.0 if a["ticker"] == b["ticker"] else 0.65
            for b in positions
        }
        for a in positions
    }
    return {
        "models": {
            "historical": {"var_loss": round(value * 0.115, 2), "expected_shortfall_loss": round(value * 0.152, 2)},
            "monte_carlo": {"var_loss": var_loss, "expected_shortfall_loss": round(value * 0.161, 2)},
        },
        "attribution": {
            "portfolio_var": var_loss,
            "diversification_pct": 12.5,
            "components": components,
        },
        "distribution": {
            "monte_carlo_pnl_sample": [-15000, -12000, -8000, -4000, 0, 3000, 6000, 10000]
        },
        "stress_testing": {
            "worst_scenario": "Severe Sell-off",
            "worst_pnl": round(-value * 0.21, 2),
            "scenarios": [
                {
                    "name": "Severe Sell-off",
                    "equity_pnl": round(-value * 0.21, 2),
                    "options_pnl": 0,
                    "total_pnl": round(-value * 0.21, 2),
                }
            ],
        },
        "derivatives": {"active": False, "options": []},
        "diagnostics": {"historical_observations": 500, "correlation_matrix": matrix},
    }


def make_seed_cache_payload(fixture: dict[str, Any], perf: dict[str, Any]) -> str:
    return json.dumps(
        {
            "savedAt": int(time.time() * 1000),
            "payload": copy.deepcopy(fixture),
            "performance": copy.deepcopy(perf),
        }
    )


def install_interception(
    context: Any,
    state: dict[str, Any],
) -> None:
    def handle(route: Any) -> None:
        req = route.request
        url = req.url
        parsed = urlparse(url)
        host = parsed.hostname or ""

        if host in ("127.0.0.1", "localhost"):
            route.continue_()
            return

        state["intercepted_external"].append({"method": req.method, "url": url})

        if host == "cdn.tailwindcss.com":
            route.fulfill(status=200, content_type="application/javascript", body=STUB_TAILWIND_JS)
            return
        if host == "cdn.plot.ly":
            route.fulfill(status=200, content_type="application/javascript", body=STUB_PLOTLY_JS)
            return
        if host == "cdn.jsdelivr.net" and "supabase" in parsed.path:
            route.fulfill(status=200, content_type="application/javascript", body=STUB_SUPABASE_JS)
            return

        if url.startswith(f"{API_ORIGIN}/api/telemetry/log"):
            route.fulfill(status=200, content_type="application/json", body='{"ok": true}')
            return

        if url.startswith(f"{API_ORIGIN}/api/quant/risk-free-rate"):
            route.fulfill(status=200, content_type="application/json", body='{"rate": 4.25}')
            return

        if url.startswith(f"{API_ORIGIN}/api/quant/risk/portfolio"):
            body = json.loads(req.post_data or "{}")
            state["risk_posts"].append(body)
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(build_synthetic_risk_response(body)),
            )
            return

        if url.startswith(f"{API_ORIGIN}/api/portfolio/"):
            if req.method != "GET":
                state["portfolio_mutations"].append({"method": req.method, "url": url, "post_data": req.post_data})
                route.abort("blockedbyclient")
                return

            if parsed.path.endswith("/api/portfolio/fundamental/performance"):
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps(state["performance"]),
                )
                return

            if parsed.path.endswith("/api/portfolio/fundamental"):
                state["portfolio_gets"] += 1
                if state.get("hold_portfolio"):
                    state.setdefault("held_routes", []).append(route)
                    return
                mode = state["portfolio_mode"]
                if mode == "http_500":
                    route.fulfill(
                        status=500,
                        content_type="application/json",
                        body='{"detail": "Synthetic upstream portfolio service unavailable"}',
                    )
                    return
                if mode == "network_abort":
                    route.abort("connectionfailed")
                    return
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps(state["portfolio_payload"]),
                )
                return

            # Background portfolio-lab endpoints if requested.
            route.fulfill(status=404, content_type="application/json", body='{"detail": "Mocked out"}')
            return

        state["unexpected_external"].append({"method": req.method, "url": url})
        route.abort("blockedbyclient")

    context.route("**/*", handle)


def read_risk_lab_state(page: Any) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const rows = Array.from(document.querySelectorAll('#positions > div')).map((_, i) => ({
                ticker: document.getElementById(`ticker-${i}`)?.value ?? '',
                weight_pct: Number(document.getElementById(`weight-${i}`)?.value)
            }));
            const banner = document.getElementById('portfolio-import-banner');
            const error = document.getElementById('risk-error');
            const diag = document.getElementById('risk-diagnostics');
            return {
                url: location.href,
                positions: rows,
                portfolioValue: Number(document.getElementById('portfolio-value')?.value),
                bannerHidden: banner ? banner.hidden : true,
                bannerText: banner ? banner.textContent.trim() : '',
                bannerIsRed: banner ? banner.classList.contains('text-red-700') : false,
                errorHidden: error ? error.classList.contains('hidden') : true,
                errorText: error ? error.textContent.trim() : '',
                runBtnDisabled: Boolean(document.getElementById('run-btn')?.disabled),
                runBaselineBtnDisabled: Boolean(document.getElementById('run-baseline-btn')?.disabled),
                diagnosticsHidden: diag ? diag.hidden : true,
                readRiskPositions: typeof readRiskPositions === 'function' ? readRiskPositions() : null,
                localCache: localStorage.getItem('sethiPortfolio:core:v1:fundamental'),
                plotlyCalls: (window.__sw11PlotlyCalls || []).map(c => ({ id: c.id, traces: c.data }))
            };
        }"""
    )


def wait_for_import_settled(page: Any) -> None:
    page.wait_for_function(
        """() => {
            const banner = document.getElementById('portfolio-import-banner');
            const btn = document.getElementById('run-btn');
            return banner && !banner.hidden && banner.textContent.trim() !== 'Importing holdings…' && btn && !btn.disabled;
        }""",
        timeout=10000,
    )


def save_shot(page: Any, shot_dir: pathlib.Path | None, name: str) -> None:
    if shot_dir is None:
        return
    shot_dir.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(shot_dir / f"{name}.png"), full_page=True)


def run_suite(shot_dir: pathlib.Path | None) -> dict[str, Any]:
    fixtures = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    starter_expected = [{"ticker": sym, "weight_pct": wt} for sym, wt in fixtures["starterPositions"]]
    starter_submitted = [{"ticker": sym, "weight": wt / 100.0} for sym, wt in fixtures["starterPositions"]]

    server, port = start_local_server(ROOT)
    base_url = f"http://127.0.0.1:{port}"
    all_results: list[dict[str, Any]] = []

    def new_state(mode: str, payload: dict[str, Any] | None = None, delay_ms: int = 0) -> dict[str, Any]:
        return {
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
            "console_errors": [],
        }

    def attach_error_listeners(page: Any, state: dict[str, Any]) -> None:
        page.on("pageerror", lambda err: state["page_errors"].append(str(err)))
        page.on(
            "console",
            lambda msg: state["console_errors"].append(msg.text) if msg.type == "error" else None,
        )

    def record(
        viewport_name: str,
        scenario: str,
        passed: bool,
        expected: Any,
        actual: Any,
        state: dict[str, Any],
        defect: bool = False,
        note: str = "",
    ) -> None:
        all_results.append(
            {
                "viewport": viewport_name,
                "scenario": scenario,
                "status": "PASS" if passed else "FAIL",
                "defect": defect,
                "expected": expected,
                "actual": actual,
                "note": note,
                "portfolio_gets": state["portfolio_gets"],
                "portfolio_mutations": len(state["portfolio_mutations"]),
                "unexpected_external": state["unexpected_external"],
                "page_errors": state["page_errors"],
            }
        )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for vp_name, vp_size in VIEWPORTS:
                    # 1. Baseline MSFT 60% / AAPL 40% via SethiPortfolio link -> Market Risk Lab
                    source = copy.deepcopy(fixtures["portfolios"]["baseline_msft60_aapl40"])
                    source_snapshot_json = json.dumps(source, sort_keys=True)
                    state = new_state("ok", source)
                    ctx = browser.new_context(viewport=vp_size)
                    install_interception(ctx, state)
                    page = ctx.new_page()
                    attach_error_listeners(page, state)

                    page.goto(f"{base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                    page.wait_for_function(
                        "() => document.getElementById('holdings-count')?.textContent?.includes('2 positions')",
                        timeout=10000,
                    )
                    sp_state = page.evaluate(
                        """() => ({
                            largest: document.getElementById('largest-position')?.textContent?.trim(),
                            count: document.getElementById('holdings-count')?.textContent?.trim(),
                            rows: Array.from(document.querySelectorAll('#holdings-table tr')).map(tr => tr.textContent.replace(/\\s+/g, ' ').trim()),
                            cache: localStorage.getItem('sethiPortfolio:core:v1:fundamental')
                        })"""
                    )
                    risk_tab = page.locator('[data-lab-tab="risk"]')
                    risk_tab.focus()
                    risk_tab.press("Enter")
                    link = page.locator('a[href="sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var"]')
                    link.wait_for(state="visible", timeout=5000)
                    link.focus()
                    link.press("Enter")
                    page.wait_for_url("**/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", timeout=10000)
                    wait_for_import_settled(page)
                    pre_submit = read_risk_lab_state(page)
                    run_btn = page.locator("#run-btn")
                    run_btn.focus()
                    run_btn.press("Enter")
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    post_submit = read_risk_lab_state(page)
                    save_shot(page, shot_dir, f"{vp_name}_baseline_msft60_aapl40")

                    risk_post = state["risk_posts"][0] if state["risk_posts"] else None
                    contrib_call = next((c for c in reversed(post_submit["plotlyCalls"]) if c["id"] == "risk-contribution-chart"), None)
                    contrib_tickers = contrib_call["traces"][0].get("y") if contrib_call and contrib_call["traces"] else None
                    cache_unchanged = sp_state["cache"] is not None and sp_state["cache"] == post_submit["localCache"]
                    fixture_unchanged = json.dumps(source, sort_keys=True) == source_snapshot_json

                    expected = {
                        "sethiPortfolioLargest": "MSFT · 60.00%",
                        "displayed": [{"ticker": "MSFT", "weight_pct": 60}, {"ticker": "AAPL", "weight_pct": 40}],
                        "submitted": [{"ticker": "MSFT", "weight": 0.6}, {"ticker": "AAPL", "weight": 0.4}],
                        "portfolioValue": 100000,
                        "contribTickers": ["MSFT", "AAPL"],
                        "cacheUnchanged": True,
                        "portfolioMutations": 0,
                        "unexpectedExternal": 0,
                    }
                    actual = {
                        "sethiPortfolioLargest": sp_state["largest"],
                        "displayed": pre_submit["positions"],
                        "submitted": risk_post.get("positions") if risk_post else None,
                        "portfolioValue": risk_post.get("portfolio_value") if risk_post else None,
                        "banner": pre_submit["bannerText"],
                        "contribTickers": contrib_tickers,
                        "cacheUnchanged": cache_unchanged,
                        "fixtureUnchanged": fixture_unchanged,
                        "portfolioMutations": len(state["portfolio_mutations"]),
                        "unexpectedExternal": len(state["unexpected_external"]),
                    }
                    passed = (
                        actual["sethiPortfolioLargest"] == expected["sethiPortfolioLargest"]
                        and actual["displayed"] == expected["displayed"]
                        and actual["submitted"] == expected["submitted"]
                        and actual["portfolioValue"] == 100000
                        and actual["contribTickers"] == expected["contribTickers"]
                        and cache_unchanged
                        and fixture_unchanged
                        and len(state["portfolio_mutations"]) == 0
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "baseline_msft60_aapl40", passed, expected, actual, state, defect=not passed)
                    ctx.close()

                    # 2. Reversed order AAPL 40% / MSFT 60%
                    rev_source = copy.deepcopy(fixtures["portfolios"]["reversed_aapl40_msft60"])
                    rev_snapshot_json = json.dumps(rev_source, sort_keys=True)
                    state = new_state("ok", rev_source)
                    ctx = browser.new_context(viewport=vp_size)
                    install_interception(ctx, state)
                    page = ctx.new_page()
                    attach_error_listeners(page, state)

                    page.goto(f"{base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                    page.wait_for_function(
                        "() => document.getElementById('holdings-count')?.textContent?.includes('2 positions')",
                        timeout=10000,
                    )
                    sp_rev = page.evaluate(
                        """() => ({
                            largest: document.getElementById('largest-position')?.textContent?.trim(),
                            cache: localStorage.getItem('sethiPortfolio:core:v1:fundamental')
                        })"""
                    )
                    risk_tab = page.locator('[data-lab-tab="risk"]')
                    risk_tab.focus()
                    risk_tab.press("Enter")
                    link = page.locator('a[href="sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var"]')
                    link.wait_for(state="visible", timeout=5000)
                    link.focus()
                    link.press("Enter")
                    page.wait_for_url("**/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", timeout=10000)
                    wait_for_import_settled(page)
                    pre_rev = read_risk_lab_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    post_rev = read_risk_lab_state(page)

                    risk_post_rev = state["risk_posts"][0] if state["risk_posts"] else None
                    cache_unchanged = sp_rev["cache"] is not None and sp_rev["cache"] == post_rev["localCache"]
                    fixture_unchanged = json.dumps(rev_source, sort_keys=True) == rev_snapshot_json

                    # Sub-check A: SethiPortfolio largest-position summary with unsorted holdings
                    record(
                        vp_name,
                        "reversed_order_sethiportfolio_largest_position",
                        sp_rev["largest"] == "MSFT · 60.00%",
                        "MSFT · 60.00%",
                        sp_rev["largest"],
                        state,
                        defect=True,
                        note="sethiportfolio.html line 1430 picks holdings[0] without checking largest weight_pct.",
                    )

                    # Sub-check B: Market Risk Lab preserves reversed weights & order
                    expected_rl = {
                        "displayed": [{"ticker": "AAPL", "weight_pct": 40}, {"ticker": "MSFT", "weight_pct": 60}],
                        "submitted": [{"ticker": "AAPL", "weight": 0.4}, {"ticker": "MSFT", "weight": 0.6}],
                        "portfolioValue": 100000,
                        "cacheUnchanged": True,
                        "portfolioMutations": 0,
                        "unexpectedExternal": 0,
                    }
                    actual_rl = {
                        "displayed": pre_rev["positions"],
                        "submitted": risk_post_rev.get("positions") if risk_post_rev else None,
                        "portfolioValue": risk_post_rev.get("portfolio_value") if risk_post_rev else None,
                        "cacheUnchanged": cache_unchanged,
                        "fixtureUnchanged": fixture_unchanged,
                        "portfolioMutations": len(state["portfolio_mutations"]),
                        "unexpectedExternal": len(state["unexpected_external"]),
                    }
                    passed_rl = (
                        actual_rl["displayed"] == expected_rl["displayed"]
                        and actual_rl["submitted"] == expected_rl["submitted"]
                        and actual_rl["portfolioValue"] == 100000
                        and cache_unchanged
                        and fixture_unchanged
                        and len(state["portfolio_mutations"]) == 0
                        and len(state["unexpected_external"]) == 0
                        and len(state["page_errors"]) == 0
                    )
                    record(vp_name, "reversed_aapl40_msft60_risklab", passed_rl, expected_rl, actual_rl, state, defect=not passed_rl)
                    ctx.close()

                    # 3a. Missing one weight (omitted) on SethiPortfolio + Market Risk Lab
                    miss_one = copy.deepcopy(fixtures["portfolios"]["missing_one_weight_omitted"])
                    seed_cache = make_seed_cache_payload(source, fixtures["performance"])
                    state = new_state("ok", miss_one)
                    ctx = browser.new_context(viewport=vp_size)
                    install_interception(ctx, state)
                    page = ctx.new_page()
                    attach_error_listeners(page, state)

                    page.goto(f"{base_url}/sethiportfolio.html", wait_until="domcontentloaded")
                    page.wait_for_function(
                        "() => document.getElementById('data-status')?.textContent?.includes('temporarily unavailable')",
                        timeout=10000,
                    )
                    sp_miss_status = page.evaluate(
                        """() => ({
                            status: document.getElementById('data-status')?.textContent?.trim(),
                            table: document.getElementById('holdings-table')?.textContent?.trim(),
                            cache: localStorage.getItem('sethiPortfolio:core:v1:fundamental')
                        })"""
                    )
                    record(
                        vp_name,
                        "missing_one_weight_sethiportfolio_reject",
                        sp_miss_status["cache"] is None and "Unable to load holdings." in sp_miss_status["table"],
                        "Reject incomplete payload without caching",
                        sp_miss_status,
                        state,
                        defect=False,
                    )

                    page.evaluate("([k, v]) => localStorage.setItem(k, v)", [CACHE_KEY, seed_cache])
                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    pre_miss = read_risk_lab_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-error')?.classList.contains('hidden')", timeout=5000)
                    post_miss = read_risk_lab_state(page)
                    save_shot(page, shot_dir, f"{vp_name}_missing_one_weight_omitted")

                    passed_miss = (
                        pre_miss["portfolioValue"] == 100000
                        and len(pre_miss["positions"]) != 1
                        and "AAPL" in pre_miss["bannerText"]
                    )
                    record(
                        vp_name,
                        "missing_one_weight_omitted_risklab",
                        passed_miss,
                        {
                            "behaviour": "Reject incomplete portfolio or warn that AAPL was dropped due to missing weight_pct; preserve portfolio value 100000 and do not silently rescale MSFT to 100%.",
                        },
                        {
                            "displayed": pre_miss["positions"],
                            "portfolioValue": pre_miss["portfolioValue"],
                            "banner": pre_miss["bannerText"],
                            "readRiskPositions": pre_miss["readRiskPositions"],
                            "submitError": post_miss["errorText"],
                            "riskPosts": len(state["risk_posts"]),
                            "cacheUnchanged": post_miss["localCache"] == seed_cache,
                        },
                        state,
                        defect=True,
                        note="sethiquant.html lines 1930-1942 silently drop AAPL, rescale MSFT 60% -> 100%, shrink value £100,000 -> £60,000, and display '1 holdings imported'.",
                    )
                    ctx.close()

                    # 3b. Missing one weight (null) on Market Risk Lab
                    miss_null = copy.deepcopy(fixtures["portfolios"]["missing_one_weight_null"])
                    state = new_state("ok", miss_null)
                    ctx = browser.new_context(viewport=vp_size)
                    install_interception(ctx, state)
                    page = ctx.new_page()
                    attach_error_listeners(page, state)

                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    pre_null = read_risk_lab_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-error')?.classList.contains('hidden')", timeout=5000)
                    post_null = read_risk_lab_state(page)
                    record(
                        vp_name,
                        "missing_one_weight_null_risklab",
                        pre_null["portfolioValue"] == 100000 and len(pre_null["positions"]) != 1 and "AAPL" in pre_null["bannerText"],
                        "Reject or warn about AAPL null weight without silently rescaling MSFT to 100% or shrinking value to 60000",
                        {
                            "displayed": pre_null["positions"],
                            "portfolioValue": pre_null["portfolioValue"],
                            "banner": pre_null["bannerText"],
                            "readRiskPositions": pre_null["readRiskPositions"],
                            "submitError": post_null["errorText"],
                            "riskPosts": len(state["risk_posts"]),
                        },
                        state,
                        defect=True,
                    )
                    ctx.close()

                    # 4. Both holdings missing weights -> starter position substitution
                    miss_both = copy.deepcopy(fixtures["portfolios"]["missing_both_weights"])
                    state = new_state("ok", miss_both)
                    ctx = browser.new_context(viewport=vp_size)
                    install_interception(ctx, state)
                    page = ctx.new_page()
                    attach_error_listeners(page, state)

                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", wait_until="domcontentloaded")
                    page.evaluate("([k, v]) => localStorage.setItem(k, v)", [CACHE_KEY, seed_cache])
                    wait_for_import_settled(page)
                    pre_both = read_risk_lab_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    post_both = read_risk_lab_state(page)
                    submitted_both = state["risk_posts"][0]["positions"] if state["risk_posts"] else None
                    record(
                        vp_name,
                        "missing_both_weights_starter_substitution",
                        submitted_both is None and "weight" in pre_both["bannerText"].lower(),
                        {
                            "bannerMentions": "missing/invalid weights (not 'No live holdings were returned.')",
                            "starterPositionsSubmitted": False,
                            "runBtnBlockedOrConfirmed": True,
                        },
                        {
                            "banner": pre_both["bannerText"],
                            "runBtnDisabled": pre_both["runBtnDisabled"],
                            "displayed": pre_both["positions"],
                            "submittedPositions": submitted_both,
                            "portfolioValue": state["risk_posts"][0].get("portfolio_value") if state["risk_posts"] else None,
                            "cacheUnchanged": post_both["localCache"] == seed_cache,
                        },
                        state,
                        defect=True,
                        note="Both returned holdings are filtered out; misleading error message and starter positions remain silently submittable.",
                    )
                    ctx.close()

                    # 5. Failed import (in-flight delay then HTTP 500) -> starter position substitution
                    state = new_state("http_500", None)
                    state["hold_portfolio"] = True
                    state["held_routes"] = []
                    ctx = browser.new_context(viewport=vp_size)
                    install_interception(ctx, state)
                    page = ctx.new_page()
                    attach_error_listeners(page, state)

                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", wait_until="domcontentloaded")
                    page.evaluate("([k, v]) => localStorage.setItem(k, v)", [CACHE_KEY, seed_cache])
                    page.wait_for_function(
                        "() => document.getElementById('portfolio-import-banner')?.textContent?.trim() === 'Importing holdings…'",
                        timeout=5000,
                    )
                    inflight = read_risk_lab_state(page)
                    record(
                        vp_name,
                        "failed_import_inflight_guard",
                        inflight["runBtnDisabled"] and inflight["runBaselineBtnDisabled"],
                        {"runBtnDisabledDuringFetch": True, "runBaselineBtnDisabledDuringFetch": True},
                        {
                            "runBtnDisabledDuringFetch": inflight["runBtnDisabled"],
                            "runBaselineBtnDisabledDuringFetch": inflight["runBaselineBtnDisabled"],
                            "positionsVisibleWhileImporting": inflight["positions"],
                        },
                        state,
                        defect=False,
                        note="Controls are correctly disabled while in flight, though starter positions remain rendered before import settles.",
                    )
                    while not state["held_routes"]:
                        page.wait_for_timeout(20)
                    state["hold_portfolio"] = False
                    for held in state["held_routes"]:
                        held.fulfill(
                            status=500,
                            content_type="application/json",
                            body='{"detail": "Synthetic upstream portfolio service unavailable"}',
                        )
                    state["held_routes"].clear()
                    wait_for_import_settled(page)
                    pre_500 = read_risk_lab_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    post_500 = read_risk_lab_state(page)
                    save_shot(page, shot_dir, f"{vp_name}_failed_import_500")
                    submitted_500 = state["risk_posts"][0]["positions"] if state["risk_posts"] else None
                    record(
                        vp_name,
                        "failed_import_http_500_starter_substitution",
                        submitted_500 is None,
                        {
                            "starterPositionsSubmitted": False,
                            "expectedBehaviour": "Keep analysis blocked or require explicit confirmation after failed import; do not silently substitute starter book.",
                        },
                        {
                            "banner": pre_500["bannerText"],
                            "bannerIsRed": pre_500["bannerIsRed"],
                            "runBtnDisabled": pre_500["runBtnDisabled"],
                            "displayed": pre_500["positions"],
                            "matchesStarterBook": pre_500["positions"] == starter_expected,
                            "submittedPositions": submitted_500,
                            "submittedMatchesStarter": submitted_500 == starter_submitted,
                            "portfolioValue": state["risk_posts"][0].get("portfolio_value") if state["risk_posts"] else None,
                            "cacheUnchanged": post_500["localCache"] == seed_cache,
                        },
                        state,
                        defect=True,
                        note="After HTTP 500, finally re-enables analysis with starter book (AAPL 30%, NVDA 25%, JPM 25%, GLD 20%) silently active.",
                    )
                    ctx.close()

                    # 6. Failed import (network abort) -> starter position substitution
                    state = new_state("network_abort", None)
                    ctx = browser.new_context(viewport=vp_size)
                    install_interception(ctx, state)
                    page = ctx.new_page()
                    attach_error_listeners(page, state)

                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    pre_abort = read_risk_lab_state(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    submitted_abort = state["risk_posts"][0]["positions"] if state["risk_posts"] else None
                    record(
                        vp_name,
                        "failed_import_network_abort_starter_substitution",
                        submitted_abort is None,
                        {"starterPositionsSubmitted": False},
                        {
                            "banner": pre_abort["bannerText"],
                            "displayed": pre_abort["positions"],
                            "submittedPositions": submitted_abort,
                            "submittedMatchesStarter": submitted_abort == starter_submitted,
                            "portfolioValue": state["risk_posts"][0].get("portfolio_value") if state["risk_posts"] else None,
                        },
                        state,
                        defect=True,
                    )
                    ctx.close()

                    # 7. Manual re-import failure retains previously imported MSFT 60% / AAPL 40% and stale diagnostics
                    state = new_state("ok", source)
                    ctx = browser.new_context(viewport=vp_size)
                    install_interception(ctx, state)
                    page = ctx.new_page()
                    attach_error_listeners(page, state)

                    page.goto(f"{base_url}/sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var", wait_until="domcontentloaded")
                    wait_for_import_settled(page)
                    page.locator("#run-btn").click()
                    page.wait_for_function("() => !document.getElementById('risk-diagnostics')?.hidden", timeout=10000)
                    state["portfolio_mode"] = "http_500"
                    page.locator("#risk-import-portfolio").click()
                    wait_for_import_settled(page)
                    reimport_state = read_risk_lab_state(page)
                    record(
                        vp_name,
                        "manual_reimport_failure_retains_valid_portfolio",
                        reimport_state["positions"] == [{"ticker": "MSFT", "weight_pct": 60}, {"ticker": "AAPL", "weight_pct": 40}]
                        and reimport_state["bannerText"] == "Import failed. Portfolio request failed (500)"
                        and not reimport_state["diagnosticsHidden"]
                        and len(state["unexpected_external"]) == 0,
                        "Preserve previously imported MSFT 60% / AAPL 40% without overwriting with starter positions",
                        {
                            "banner": reimport_state["bannerText"],
                            "displayed": reimport_state["positions"],
                            "diagnosticsHidden": reimport_state["diagnosticsHidden"],
                        },
                        state,
                        defect=False,
                        note="Prior valid import and its diagnostics remain visible beside the red error banner (acceptable preservation on manual re-import).",
                    )
                    ctx.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()

    passed_count = sum(1 for r in all_results if r["status"] == "PASS")
    failed_count = sum(1 for r in all_results if r["status"] == "FAIL")
    unexpected_total = sum(len(r["unexpected_external"]) for r in all_results)
    mutations_total = sum(r["portfolio_mutations"] for r in all_results)
    return {
        "suite": "SW-11 Playwright Market Risk Lab portfolio audit",
        "note": "All external requests intercepted locally (offline CSS/Plotly/Supabase stubs). Styled layout and real Plotly rendering are untested.",
        "summary": {
            "total": len(all_results),
            "passed": passed_count,
            "failed": failed_count,
            "unexpected_external_requests": unexpected_total,
            "portfolio_mutations": mutations_total,
        },
        "results": all_results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="SW-11 Market Risk Lab portfolio audit")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None, help="Optional private directory for screenshots (keep outside repo)")
    parser.add_argument("--json-out", type=pathlib.Path, default=None, help="Optional path to write structured JSON report")
    args = parser.parse_args()

    report = run_suite(args.screenshot_dir)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    s = report["summary"]
    print(f"{report['suite']}: {s['passed']} PASS / {s['failed']} FAIL (total {s['total']})")
    print(f"Unexpected external requests: {s['unexpected_external_requests']} | Portfolio mutations: {s['portfolio_mutations']}")
    for row in report["results"]:
        print(f"  [{row['status']}] {row['viewport']} :: {row['scenario']}")
        if row["status"] == "FAIL":
            print(f"      expected: {json.dumps(row['expected'])}")
            print(f"      actual:   {json.dumps(row['actual'])}")
    return 1 if s["failed"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
