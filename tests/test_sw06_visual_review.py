#!/usr/bin/env python3
"""Reproducible SW-06 verification of CSS/chart script readiness and visual fixtures.

Tests the homepage and four tools at mobile (390x844) and desktop (1440x900)
using local synthetic fixtures only (zero live backend requests). Deliberately
uses route.continue_() for UI CDN assets (Tailwind Play CDN, Plotly CDN and
Supabase UMD CDN) without local substitutes so the layout gate accurately
detects when real styling or chart scripts fail to load.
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
SW01_FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw01-msft-fixtures.json"
SW06_FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw06-visual-fixtures.json"

ALLOWED_UI_CDN_HOSTS = {
    "cdn.tailwindcss.com",
    "cdn.plot.ly",
    "cdn.jsdelivr.net",
}

MOCKED_BACKEND_HOSTS = {
    "sethistock-api.onrender.com",
    "sethimacro.onrender.com",
    "sethimacro.sethiway.com",
    "gqqftksplktxfrilltsx.supabase.co",
    "api.web3forms.com",
}

PAGES = [
    {
        "id": "index",
        "path": "index.html",
        "requires_plotly": False,
        "hidden_probe_selector": "#hub-continue",
        "chart_selector": None,
        "expected_local_css": ["style.css", "sethiway-header.css"],
    },
    {
        "id": "sethistock",
        "path": "sethistock.html?ticker=MSFT",
        "requires_plotly": True,
        "hidden_probe_selector": "#search-suggestions",
        "chart_selector": "#price-chart",
        "expected_local_css": ["style.css", "sethiway-header.css"],
    },
    {
        "id": "sethimacro",
        "path": "sethimacro.html",
        "requires_plotly": True,
        "hidden_probe_selector": "#modal-risk-barometer",
        "chart_selector": "#chart-unemp",
        "expected_local_css": ["sethiway-header.css"],
    },
    {
        "id": "sethiportfolio",
        "path": "sethiportfolio.html",
        "requires_plotly": True,
        "hidden_probe_selector": "#series-menu",
        "chart_selector": "#performance-chart",
        "expected_local_css": ["sethiway-header.css"],
    },
    {
        "id": "sethiquant",
        "path": "sethiquant.html",
        "requires_plotly": True,
        "hidden_probe_selector": "#derivatives-view",
        "chart_selector": "#model-chart",
        "expected_local_css": ["sethiquant-layout.css", "sethiway-header.css"],
    },
]

VIEWPORTS = [
    {"name": "mobile_390", "width": 390, "height": 844},
    {"name": "desktop_1440", "width": 1440, "height": 900},
]


class QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Serve local repository files quietly without spamming stderr."""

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


def load_json(path: pathlib.Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def make_route_handler(
    sw01: dict[str, Any],
    sw06: dict[str, Any],
    telemetry: dict[str, Any],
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

        if host in {"127.0.0.1", "localhost"}:
            route.continue_()
            return

        if host in ALLOWED_UI_CDN_HOSTS:
            telemetry["cdn_requests"].append(url)
            route.continue_()
            return

        if host in MOCKED_BACKEND_HOSTS and route.request.method == "OPTIONS":
            telemetry["mocked_requests"].append(url)
            route.fulfill(status=204, headers=cors_headers, body="")
            return

        if host == "gqqftksplktxfrilltsx.supabase.co":
            telemetry["mocked_requests"].append(url)
            fulfill_json(route, [])
            return

        if host == "sethimacro.onrender.com":
            telemetry["mocked_requests"].append(url)
            fulfill_json(route, sw01["pillar_rates"])
            return

        if host == "sethimacro.sethiway.com":
            telemetry["mocked_requests"].append(url)
            path = parsed.path
            macro = sw06["macro"]
            mapping = {
                "/api/pillar-jobs": macro["pillar_jobs"],
                "/api/pillar-rates": macro["pillar_rates"],
                "/api/pillar-gdp": macro["pillar_gdp"],
                "/api/pillar-fx": macro["pillar_fx"],
                "/api/pillar-yield-curve": macro["pillar_yield_curve"],
                "/api/pillar-commodities": macro["pillar_commodities"],
                "/api/quant-signals": macro["quant_signals"],
                "/api/calendar-timeline": macro["calendar_timeline"],
                "/api/macro-ai": macro["macro_ai"],
            }
            fulfill_json(route, mapping.get(path, {}))
            return

        if host == "sethistock-api.onrender.com":
            telemetry["mocked_requests"].append(url)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)
            if path == "/api/runtime/status":
                payload = sw01["runtime_status"]
            elif path == "/autocomplete":
                payload = sw01["autocomplete"]
            elif path.startswith("/api/quote/"):
                payload = sw01["quote"]
            elif path.startswith("/api/stock/"):
                payload = sw01["stock"]
            elif path.startswith("/api/chart/"):
                period = (qs.get("period") or ["1y"])[0]
                interval = (qs.get("interval") or ["1d"])[0]
                payload = sw01["charts"].get(f"{period}|{interval}") or sw01["charts"]["1y|1d"]
            elif path == "/api/peers":
                payload = sw01["peers"]
            elif path.startswith("/api/research/"):
                payload = sw01["research"]
            elif path.startswith("/api/sec/"):
                payload = sw01["sec_fundamentals"]
            elif path.startswith("/api/portfolio/") and path.endswith("/performance"):
                payload = sw06["portfolio"]["performance"]
            elif path.startswith("/api/portfolio/"):
                payload = sw06["portfolio"]["core"]
            elif path == "/api/quant/risk-free-rate":
                payload = sw06["quant"]["risk_free_rate"]
            elif path == "/api/quant/risk/portfolio":
                payload = sw06["quant"]["risk_portfolio"]
            elif path.startswith("/api/telemetry/"):
                payload = {"ok": True}
            else:
                payload = {"ok": True, "mocked_path": path}
            fulfill_json(route, payload)
            return

        if host == "api.web3forms.com":
            telemetry["mocked_requests"].append(url)
            fulfill_json(route, {"success": True})
            return

        telemetry["blocked_external_requests"].append(url)
        route.abort()

    return handle_route


def check_page(
    page: Page,
    base_url: str,
    spec: dict[str, Any],
    viewport: dict[str, Any],
    telemetry: dict[str, Any],
    screenshot_dir: pathlib.Path | None,
) -> dict[str, Any]:
    page_url = f"{base_url}/{spec['path']}"
    page.goto(page_url, wait_until="domcontentloaded", timeout=20000)

    # Give deferred scripts, Tailwind JIT (if loaded) and mocked fetches time to settle.
    page.wait_for_timeout(800)

    if spec["id"] == "sethiquant":
        # Exercise Market Risk Lab chart path using the starter portfolio.
        page.click("#run-btn")
        page.wait_for_timeout(500)

    dom_state = page.evaluate(
        """({ hiddenSelector, chartSelector, expectedLocalCss }) => {
            const bodyStyle = getComputedStyle(document.body);
            const hiddenProbe = hiddenSelector ? document.querySelector(hiddenSelector) : null;
            const hiddenProbeDisplay = hiddenProbe ? getComputedStyle(hiddenProbe).display : null;
            const stylesheets = [...document.styleSheets].map(sheet => sheet.href || 'inline');
            const localCssLoaded = expectedLocalCss.every(name =>
                stylesheets.some(href => href.includes(name))
            );
            const chartEl = chartSelector ? document.querySelector(chartSelector) : null;
            const plotlySvgCount = chartEl ? chartEl.querySelectorAll('svg.main-svg, .js-plotly-plot').length : 0;
            const riskErrorEl = document.getElementById('risk-error');

            return {
                tailwind_global: typeof window.tailwind !== 'undefined',
                body_bg: bodyStyle.backgroundColor,
                tailwind_bg_applied: bodyStyle.backgroundColor === 'rgb(249, 250, 251)',
                hidden_probe_selector: hiddenSelector,
                hidden_probe_has_hidden_class: hiddenProbe ? hiddenProbe.classList.contains('hidden') : null,
                hidden_probe_display: hiddenProbeDisplay,
                hidden_class_applied: hiddenProbeDisplay === 'none',
                plotly_global: typeof window.Plotly === 'object' && typeof window.Plotly.newPlot === 'function',
                plotly_svg_count: plotlySvgCount,
                risk_error_text: riskErrorEl ? (riskErrorEl.textContent || '').trim() : null,
                local_css_loaded: localCssLoaded,
                stylesheets,
                scroll_width: document.documentElement.scrollWidth,
                inner_width: window.innerWidth
            };
        }""",
        {
            "hiddenSelector": spec["hidden_probe_selector"],
            "chartSelector": spec["chart_selector"],
            "expectedLocalCss": spec["expected_local_css"],
        },
    )

    css_ready = bool(
        dom_state["tailwind_global"]
        and dom_state["tailwind_bg_applied"]
        and dom_state["hidden_class_applied"]
        and dom_state["local_css_loaded"]
    )
    plotly_ready = True if not spec["requires_plotly"] else bool(
        dom_state["plotly_global"] and dom_state["plotly_svg_count"] > 0
    )

    screenshot_path = None
    if screenshot_dir is not None:
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        shot_file = screenshot_dir / f"{spec['id']}_{viewport['name']}.png"
        page.screenshot(path=str(shot_file), full_page=False)
        screenshot_path = str(shot_file)

    return {
        "page_id": spec["id"],
        "url": spec["path"],
        "viewport": viewport["name"],
        "width": viewport["width"],
        "height": viewport["height"],
        "css_ready": css_ready,
        "plotly_ready": plotly_ready,
        "requires_plotly": spec["requires_plotly"],
        "dom_state": dom_state,
        "cdn_requests": list(telemetry["cdn_requests"]),
        "cdn_failures": list(telemetry["cdn_failures"]),
        "mocked_request_count": len(telemetry["mocked_requests"]),
        "blocked_external_requests": list(telemetry["blocked_external_requests"]),
        "console_errors": list(telemetry["console_errors"]),
        "page_errors": list(telemetry["page_errors"]),
        "screenshot_path": screenshot_path,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify SW-06 CSS/Plotly asset readiness and run synthetic fixture sweep.")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None, help="Optional outside-repo folder for private screenshots.")
    parser.add_argument("--json-out", type=pathlib.Path, default=None, help="Optional JSON output path for machine-readable report.")
    args = parser.parse_args()

    sw01 = load_json(SW01_FIXTURES_PATH)
    sw06 = load_json(SW06_FIXTURES_PATH)
    server, base_url = start_local_server()
    results: list[dict[str, Any]] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for viewport in VIEWPORTS:
                    for spec in PAGES:
                        telemetry: dict[str, Any] = {
                            "cdn_requests": [],
                            "cdn_failures": [],
                            "mocked_requests": [],
                            "blocked_external_requests": [],
                            "console_errors": [],
                            "page_errors": [],
                        }
                        context = browser.new_context(
                            viewport={"width": viewport["width"], "height": viewport["height"]}
                        )
                        context.route("**/*", make_route_handler(sw01, sw06, telemetry))
                        page = context.new_page()

                        page.on(
                            "requestfailed",
                            lambda req, t=telemetry: t["cdn_failures"].append(
                                {
                                    "url": req.url,
                                    "failure": req.failure or "requestfailed",
                                }
                            ),
                        )
                        page.on(
                            "response",
                            lambda res, t=telemetry: t["cdn_failures"].append(
                                {
                                    "url": res.url,
                                    "status": res.status,
                                }
                            )
                            if res.status >= 400 and (urllib.parse.urlparse(res.url).hostname or "") in ALLOWED_UI_CDN_HOSTS
                            else None,
                        )
                        page.on(
                            "console",
                            lambda msg, t=telemetry: t["console_errors"].append(msg.text)
                            if msg.type == "error"
                            else None,
                        )
                        page.on(
                            "pageerror",
                            lambda err, t=telemetry: t["page_errors"].append(str(err)),
                        )

                        results.append(
                            check_page(page, base_url, spec, viewport, telemetry, args.screenshot_dir)
                        )
                        context.close()
            finally:
                browser.close()
    finally:
        server.shutdown()

    all_css_ready = all(row["css_ready"] for row in results)
    all_plotly_ready = all(row["plotly_ready"] for row in results)
    any_blocked_external = any(row["blocked_external_requests"] for row in results)
    status = "READY" if (all_css_ready and all_plotly_ready and not any_blocked_external) else "BLOCKED"

    summary = {
        "task_id": "SW-06",
        "status": status,
        "all_css_ready": all_css_ready,
        "all_plotly_ready": all_plotly_ready,
        "any_blocked_external": any_blocked_external,
        "cases_checked": len(results),
        "results": results,
    }

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"SW-06 asset readiness status: {status} ({len(results)} page-viewport checks)")
    for row in results:
        failed_urls = [item.get("url") for item in row["cdn_failures"]]
        print(
            f"  - {row['page_id']} [{row['viewport']}]: "
            f"css_ready={row['css_ready']} plotly_ready={row['plotly_ready']} "
            f"local_css={row['dom_state']['local_css_loaded']} "
            f"body_bg={row['dom_state']['body_bg']} "
            f"cdn_failures={len(failed_urls)} page_errors={len(row['page_errors'])}"
        )

    return 0 if status == "READY" else 1


if __name__ == "__main__":
    sys.exit(main())
