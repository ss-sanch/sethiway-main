#!/usr/bin/env python3
"""
SW-53 — SethiMacro consistency, mixed-cache & failed-refresh browser suite.

Uses offline synthetic fixtures, a local static HTTP server, and Playwright
with /usr/bin/google-chrome. All external hosts are intercepted (zero live
requests). Tailwind CSS and Plotly 2.24.1 are substituted with minimal local
stubs and flagged explicitly in output evidence.

Run: python3 tests/sw53/test_sw53_macro_browser.py [/usr/bin/google-chrome]
"""

import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
FIXTURES_PATH = ROOT / "tests" / "sw53" / "fixtures" / "sw53-macro-fixtures.json"
OUT_PATH = ROOT / "tests" / "sw53" / "results" / "sw53-browser-evidence.json"

FIXTURES = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
FIXED_NOW_ISO = FIXTURES["meta"]["fixedNowIso"]

# Minimal substitute stylesheet (NOT real Tailwind CDN — explicitly reported as limited)
SUBSTITUTE_TAILWIND_CSS = """
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #f9fafb; color: #111827; }
.hidden { display: none !important; }
.flex { display: flex; }
.inline-flex { display: inline-flex; }
.grid { display: grid; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.flex-grow { flex-grow: 1; }
.flex-1 { flex: 1 1 0%; }
.shrink-0, .flex-shrink-0 { flex-shrink: 0; }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.items-end { align-items: flex-end; }
.items-baseline { align-items: baseline; }
.justify-between { justify-content: space-between; }
.justify-center { justify-content: center; }
.justify-end { justify-content: flex-end; }
.gap-1\\.5 { gap: 0.375rem; }
.gap-2 { gap: 0.5rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
.p-3, .p-2\\.5 { padding: 0.75rem; }
.p-3\\.5, .p-4, .p-5, .p-6, .p-8 { padding: 1rem; }
.px-2, .px-2\\.5, .px-3, .px-4, .px-5, .px-6 { padding-left: 0.75rem; padding-right: 0.75rem; }
.py-0\\.5, .py-1, .py-1\\.5, .py-2, .py-3, .py-4, .py-8 { padding-top: 0.35rem; padding-bottom: 0.35rem; }
.mb-1, .mb-2, .mb-3, .mb-4, .mb-5, .mb-6, .mb-8, .mb-9 { margin-bottom: 0.75rem; }
.mt-1, .mt-2, .mt-3, .mt-4, .mt-6, .mt-8, .mt-auto { margin-top: 0.5rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.w-full { width: 100%; }
.min-w-0 { min-width: 0; }
.max-w-7xl, .max-w-4xl, .max-w-md, .max-w-lg, .max-w-xl, .max-w-\\[1400px\\], .max-w-\\[1600px\\] { max-width: 100%; }
.relative { position: relative; }
.absolute { position: absolute; }
.fixed { position: fixed; }
.inset-0 { top: 0; right: 0; bottom: 0; left: 0; }
.overflow-hidden { overflow: hidden; }
.rounded-lg, .rounded-xl, .rounded-2xl, .rounded-full { border-radius: 0.5rem; }
.border { border: 1px solid #e5e7eb; }
.bg-white { background: #ffffff; }
.bg-gray-50 { background: #f9fafb; }
.bg-gray-900 { background: #111827; color: #fff; }
.text-white { color: #ffffff; }
.text-xs, .text-sm, .text-\\[9px\\], .text-\\[10px\\], .text-\\[11px\\] { font-size: 0.75rem; }
.text-2xl { font-size: 1.5rem; }
.font-black, .font-bold { font-weight: 700; }
.opacity-30 { opacity: 0.3; }
.opacity-100 { opacity: 1; }
.pointer-events-none { pointer-events: none; }
.grid-cols-1 { grid-template-columns: repeat(1, minmax(0, 1fr)); }
.grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.h-52 { height: 13rem; }
.w-16 { width: 4rem; }
.h-16 { height: 4rem; }
.z-0 { z-index: 0; } .z-10 { z-index: 10; } .z-20 { z-index: 20; }
.z-50 { z-index: 50; } .z-\\[150\\] { z-index: 150; } .z-\\[200\\] { z-index: 200; }
@media (min-width: 640px) {
  .sm\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .sm\\:flex-row { flex-direction: row; }
}
@media (min-width: 768px) {
  .md\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .md\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .md\\:flex-row { flex-direction: row; }
}
@media (min-width: 1024px) {
  .lg\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .lg\\:grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .lg\\:flex-row { flex-direction: row; }
}
@media (min-width: 1280px) {
  .xl\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .xl\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .xl\\:grid-cols-6 { grid-template-columns: repeat(6, minmax(0, 1fr)); }
}
svg { max-width: 1.5rem; max-height: 1.5rem; }
"""

# Plotly trace-recording stub (NOT real Plotly 2.24.1)
SUBSTITUTE_PLOTLY_JS = """
window.__plotlyCalls = {};
window.Plotly = {
  newPlot(id, data, layout, config) {
    window.__plotlyCalls[id] = {
      traces: (data || []).map(t => ({
        name: t.name || null,
        type: t.type || 'scatter',
        count: Array.isArray(t.x) ? t.x.length : 0,
        firstX: Array.isArray(t.x) && t.x.length ? t.x[0] : null,
        lastX: Array.isArray(t.x) && t.x.length ? t.x[t.x.length - 1] : null,
        firstY: Array.isArray(t.y) && t.y.length ? t.y[0] : null,
        lastY: Array.isArray(t.y) && t.y.length ? t.y[t.y.length - 1] : null
      })),
      yaxisTitle: layout?.yaxis?.title || null,
      xaxisType: layout?.xaxis?.type || null,
      renderedAt: Date.now()
    };
    const el = document.getElementById(id);
    if (el) el.dataset.stubPlotlyTraces = String((data || []).length);
    return Promise.resolve();
  }
};
"""

SUBSTITUTE_SUPABASE_JS = """
window.supabase = {
  createClient() {
    return {
      auth: {
        getSession: async () => ({ data: { session: null }, error: null }),
        onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } })
      }
    };
  }
};
"""

FIXED_CLOCK_INIT_JS = f"""
(() => {{
  const fixedMs = Date.parse("{FIXED_NOW_ISO}");
  const OrigDate = Date;
  class FixedDate extends OrigDate {{
    constructor(...args) {{
      if (args.length === 0) super(fixedMs);
      else super(...args);
    }}
    static now() {{ return fixedMs; }}
    static parse(s) {{ return OrigDate.parse(s); }}
    static UTC(...a) {{ return OrigDate.UTC(...a); }}
  }}
  window.Date = FixedDate;
  window.__statusHistory = [];
  const observeStatus = () => {{
    const el = document.getElementById('macro-data-status');
    if (!el) return;
    const record = () => {{
      const txt = el.innerText.trim();
      if (txt && window.__statusHistory[window.__statusHistory.length - 1] !== txt) {{
        window.__statusHistory.push(txt);
      }}
    }};
    record();
    new MutationObserver(record).observe(el, {{ childList: true, subtree: true, characterData: true, attributes: true }});
  }};
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', observeStatus);
  else observeStatus();
}})();
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def make_router(scenario, request_log, blocked_external, mutable_state):
    def fulfill_json(route, obj, status=200):
        route.fulfill(
            status=status,
            content_type="application/json",
            body=json.dumps(obj),
        )

    def handle(route):
        url = route.request.url
        if url.startswith("http://127.0.0.1:"):
            route.continue_()
            return

        if "cdn.tailwindcss.com" in url:
            route.fulfill(status=200, content_type="application/javascript", body=f"""
              const s = document.createElement('style');
              s.dataset.sw53Substitute = 'tailwind-minimal-stub';
              s.textContent = {json.dumps(SUBSTITUTE_TAILWIND_CSS)};
              document.head.appendChild(s);
            """)
            return
        if "cdn.plot.ly" in url:
            route.fulfill(status=200, content_type="application/javascript", body=SUBSTITUTE_PLOTLY_JS)
            return
        if "cdn.jsdelivr.net/npm/@supabase/supabase-js" in url:
            route.fulfill(status=200, content_type="application/javascript", body=SUBSTITUTE_SUPABASE_JS)
            return
        if "sethistock-api.onrender.com/api/telemetry/log" in url:
            route.fulfill(status=204, body="")
            return
        if "api.web3forms.com" in url:
            blocked_external.append(url)
            route.abort()
            return

        # Supabase snapshots
        if "gqqftksplktxfrilltsx.supabase.co/rest/v1/sethimacro_public_snapshots" in url:
            is_ai = "snapshot_key=eq.macro-ai" in url
            request_log.append(f"supabase:{'macro-ai' if is_ai else 'core'}")
            sb_cfg = scenario.get("supabase_ai" if is_ai else "supabase_core")
            if sb_cfg == "fail":
                fulfill_json(route, {"error": "synthetic_unavailable"}, status=503)
            elif sb_cfg == "empty":
                fulfill_json(route, [])
            else:
                fulfill_json(route, FIXTURES["supabase"][sb_cfg])
            return

        # Live SethiMacro API endpoints
        if "sethimacro.sethiway.com/api/" in url:
            ep = url.split("/api/", 1)[1].split("?", 1)[0]
            request_log.append(f"api:{ep}")
            api_map = mutable_state.get("api_map") or scenario.get("api_map", {})
            spec = api_map.get(ep, "fail")
            if spec == "fail":
                fulfill_json(route, {"error": "synthetic_503"}, status=503)
            else:
                bundle = FIXTURES[spec] if isinstance(spec, str) else spec
                if isinstance(spec, str):
                    fulfill_json(route, bundle[ep])
                else:
                    fulfill_json(route, spec)
            return

        # Supabase auth or anything else external
        blocked_external.append(url)
        route.abort()

    return handle


def read_snapshot(page):
    return page.evaluate("""() => {
      const txt = id => {
        const el = document.getElementById(id);
        return el ? el.innerText.trim().replace(/\\s+/g, ' ') : null;
      };
      const stripTxt = id => {
        const el = document.getElementById(`${id}-metric-strip`);
        return el ? el.innerText.trim().replace(/\\s+/g, ' ') : null;
      };
      const dash = document.getElementById('macro-dashboard-content');
      const statusChip = document.getElementById('macro-data-status');
      const pulseGrid = document.getElementById('cross-asset-pulse-grid');
      const regimeComp = document.getElementById('regime-components');
      const aiSpinning = ['ai-executive', 'ai-jobs', 'ai-inflation', 'ai-gdp', 'ai-fx', 'ai-commodities']
        .filter(id => Boolean(document.getElementById(id)?.querySelector('.animate-pulse')));
      const infoButtonsWithoutLabel = Array.from(document.querySelectorAll('button[onclick^="toggleModal"]'))
        .filter(b => !b.getAttribute('aria-label') && !b.innerText.trim()).length;

      return {
        dashboardClasses: dash ? dash.className : null,
        dashboardLocked: dash ? dash.classList.contains('pointer-events-none') : null,
        statusText: statusChip ? statusChip.innerText.trim() : null,
        statusHistory: window.__statusHistory || [],
        statusClasses: statusChip ? statusChip.className : null,
        kpis: {
          riskVal: txt('kpi-risk-val'),
          riskBadge: txt('kpi-risk-badge'),
          sahmVal: txt('kpi-sahm-val'),
          spreadVal: txt('kpi-spread-val'),
          fedVal: txt('kpi-fed-val'),
          dxyVal: txt('kpi-dxy-val'),
          dxyStat: txt('kpi-dxy-stat'),
          dxyStatClass: document.getElementById('kpi-dxy-stat')?.className || null
        },
        strips: {
          unemp: stripTxt('chart-unemp'),
          spread: stripTxt('chart-yield-spread'),
          inflation: stripTxt('chart-inflation'),
          dxy: stripTxt('chart-dxy')
        },
        unempFreshness: txt('unemp-freshness'),
        regimeLabel: txt('regime-label'),
        regimeCoverage: txt('regime-coverage'),
        regimeComponents: regimeComp ? regimeComp.innerText.trim().replace(/\\s+/g, ' ') : null,
        pulseGrid: pulseGrid ? pulseGrid.innerText.trim().replace(/\\s+/g, ' ') : null,
        ai: {
          executive: txt('ai-executive'),
          jobs: txt('ai-jobs'),
          inflation: txt('ai-inflation'),
          fx: txt('ai-fx'),
          spinningIds: aiSpinning
        },
        plotly: window.__plotlyCalls || {},
        infoButtonsWithoutLabel,
        overflow: document.documentElement.scrollWidth - window.innerWidth,
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth
      };
    }""")


def all_api(bundle_name):
    return {
        "pillar-jobs": bundle_name,
        "pillar-rates": bundle_name,
        "pillar-gdp": bundle_name,
        "pillar-fx": bundle_name,
        "quant-signals": bundle_name,
        "pillar-yield-curve": bundle_name,
        "pillar-commodities": bundle_name,
        "calendar-timeline": bundle_name,
        "macro-ai": bundle_name,
    }


SCENARIOS = [
    {
        "id": "fresh_aligned",
        "supabase_core": "fresh_core",
        "supabase_ai": "fresh_ai",
        "api_map": all_api("fresh"),
    },
    {
        "id": "fresh_period_diff_and_gaps",
        "supabase_core": "empty",
        "supabase_ai": "empty",
        "api_map": all_api("edge"),
    },
    {
        "id": "mixed_live_partial_sig_stale",
        "supabase_core": "stale_core",
        "supabase_ai": "stale_ai",
        "api_map": {
            **all_api("fresh"),
            "quant-signals": "fail",
            "macro-ai": "fail",
        },
    },
    {
        "id": "mixed_live_sig_fresh_pillars_stale",
        "supabase_core": "stale_core",
        "supabase_ai": "stale_ai",
        "api_map": {
            **all_api("fail"),
            "quant-signals": "fresh",
        },
    },
    {
        "id": "failed_refresh_with_cache",
        "supabase_core": "stale_core",
        "supabase_ai": "stale_ai",
        "api_map": all_api("fail"),
    },
    {
        "id": "failed_refresh_cold_no_cache",
        "supabase_core": "empty",
        "supabase_ai": "empty",
        "api_map": all_api("fail"),
    },
    {
        "id": "failed_refresh_calendar_only",
        "supabase_core": "fail",
        "supabase_ai": "fail",
        "api_map": {
            **all_api("fail"),
            "calendar-timeline": "fresh",
        },
    },
    {
        "id": "future_timestamp_skew",
        "supabase_core": "future_core",
        "supabase_ai": "empty",
        "api_map": all_api("fail"),
        "capture_early_status": True,
    },
]


def run_scenario(browser, port, scenario, viewport=(1440, 900), timezone_id="Europe/London"):
    request_log = []
    blocked_external = []
    page_errors = []
    console_errors = []
    mutable_state = {}

    context = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]}, timezone_id=timezone_id)
    page = context.new_page()
    page.add_init_script(FIXED_CLOCK_INIT_JS)
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.route("**/*", make_router(scenario, request_log, blocked_external, mutable_state))

    page.goto(f"http://127.0.0.1:{port}/sethimacro.html", wait_until="domcontentloaded")
    page.wait_for_timeout(1200)
    snap = read_snapshot(page)
    early_status = next((s for s in snap.get("statusHistory", []) if "Cached" in s), None)

    modal_checks = None
    if scenario["id"] == "fresh_aligned" and viewport[0] == 1440 and timezone_id == "Europe/London":
        # Open Cross-Asset Macro Pulse disclosure via keyboard-capable summary
        page.locator("#cross-asset-pulse > summary").click()
        page.wait_for_timeout(100)
        snap["pulseGridAfterOpen"] = page.evaluate("() => document.getElementById('cross-asset-pulse-grid').innerText.trim().replace(/\\s+/g, ' ')")
        # Inspect KPI spread modal text
        page.locator("button[onclick=\"toggleModal('modal-spread')\"]").first.click()
        spread_modal_text = page.locator("#modal-spread").inner_text().strip().replace("\n", " ")
        page.locator("#modal-spread button").click()
        # Inspect Broad USD modal text
        page.locator("button[onclick=\"toggleModal('modal-dxy')\"]").first.click()
        dxy_modal_text = page.locator("#modal-dxy").inner_text().strip().replace("\n", " ")
        page.locator("#modal-dxy button").click()
        # Inspect Unemployment modal text
        page.locator("button[onclick=\"toggleModal('modal-unemp')\"]").first.click()
        unemp_modal_text = page.locator("#modal-unemp").inner_text().strip().replace("\n", " ")
        page.locator("#modal-unemp button").click()
        modal_checks = {
            "modalSpread": spread_modal_text,
            "modalDxy": dxy_modal_text,
            "modalUnemp": unemp_modal_text,
        }

    context.close()
    return {
        "scenario": scenario["id"],
        "viewport": f"{viewport[0]}x{viewport[1]}",
        "timezone": timezone_id,
        "earlyStatus": early_status,
        "requests": request_log,
        "blockedExternalCount": len(blocked_external),
        "blockedExternal": blocked_external[:10],
        "pageErrors": page_errors,
        "consoleErrorsCount": len(console_errors),
        "snapshot": snap,
        "modalChecks": modal_checks,
    }


def run_manual_refresh_stale_ai(browser, port):
    request_log = []
    blocked_external = []
    mutable_state = {"api_map": all_api("stale")}
    scenario = {
        "id": "manual_refresh_stale_ai",
        "supabase_core": "stale_core",
        "supabase_ai": "stale_ai",
        "api_map": all_api("stale"),
    }
    context = browser.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Europe/London")
    page = context.new_page()
    page.add_init_script(FIXED_CLOCK_INIT_JS)
    page.route("**/*", make_router(scenario, request_log, blocked_external, mutable_state))
    page.goto(f"http://127.0.0.1:{port}/sethimacro.html", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    before_ai = page.locator("#ai-executive").inner_text().strip()
    before_reqs = len(request_log)

    # Now switch backend to fresh and click Refresh Data
    mutable_state["api_map"] = all_api("fresh")
    page.locator("button:has-text('Refresh Data')").first.click()
    page.wait_for_timeout(800)
    after_snap = read_snapshot(page)
    refresh_reqs = request_log[before_reqs:]
    context.close()
    return {
        "scenario": "manual_refresh_stale_ai",
        "beforeAi": before_ai,
        "afterAi": after_snap["ai"]["executive"],
        "afterSpreadKpi": after_snap["kpis"]["spreadVal"],
        "afterDxyKpi": after_snap["kpis"]["dxyVal"],
        "refreshRequests": refresh_reqs,
        "aiRefetchedOnManualRefresh": "api:macro-ai" in refresh_reqs,
    }


def main():
    exe = sys.argv[1] if len(sys.argv) > 1 else "/usr/bin/google-chrome"
    httpd, port = start_server(ROOT)
    results = {
        "suite": "SW-53 SethiMacro browser consistency audit",
        "fixedNowIso": FIXED_NOW_ISO,
        "substitutes": {
            "tailwind": "minimal local utility CSS stub (NOT real Tailwind CDN)",
            "plotly": "trace-recording JS stub (NOT real Plotly 2.24.1)",
            "supabase": "local auth mock + intercepted snapshot JSON",
            "liveApis": "intercepted synthetic JSON / HTTP 503 responses",
        },
        "scenarios": [],
        "viewports": [],
        "timezoneComparison": {},
        "manualRefresh": None,
        "assertions": [],
    }

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=exe, headless=True)

            # 1. All core scenarios at 1440x900 (Europe/London)
            for sc in SCENARIOS:
                res = run_scenario(browser, port, sc, viewport=(1440, 900), timezone_id="Europe/London")
                results["scenarios"].append(res)

            # 2. Viewport sweep on fresh_aligned (320, 390, 1440, 1920x911 per SW-51)
            for vp in [(320, 640), (390, 844), (1440, 900), (1920, 911)]:
                vres = run_scenario(browser, port, SCENARIOS[0], viewport=vp, timezone_id="Europe/London")
                results["viewports"].append({
                    "viewport": vres["viewport"],
                    "overflow": vres["snapshot"]["overflow"],
                    "scrollWidth": vres["snapshot"]["scrollWidth"],
                    "innerWidth": vres["snapshot"]["innerWidth"],
                    "infoButtonsWithoutLabel": vres["snapshot"]["infoButtonsWithoutLabel"],
                    "statusText": vres["snapshot"]["statusText"],
                    "blockedExternalCount": vres["blockedExternalCount"],
                })

            # 3. Timezone shift comparison (Europe/London vs America/Los_Angeles)
            tz_uk = run_scenario(browser, port, SCENARIOS[0], viewport=(1440, 900), timezone_id="Europe/London")
            tz_la = run_scenario(browser, port, SCENARIOS[0], viewport=(1440, 900), timezone_id="America/Los_Angeles")
            results["timezoneComparison"] = {
                "Europe/London": {
                    "unempFreshness": tz_uk["snapshot"]["unempFreshness"],
                    "pulseGrid": tz_uk["snapshot"]["pulseGrid"],
                },
                "America/Los_Angeles": {
                    "unempFreshness": tz_la["snapshot"]["unempFreshness"],
                    "pulseGrid": tz_la["snapshot"]["pulseGrid"],
                },
            }

            # 4. Manual refresh leaves AI commentary untouched
            results["manualRefresh"] = run_manual_refresh_stale_ai(browser, port)
            browser.close()
    finally:
        httpd.shutdown()

    by_id = {r["scenario"]: r for r in results["scenarios"]}

    def assert_check(name, cond, detail):
        results["assertions"].append({"name": name, "passed": bool(cond), "detail": detail})
        status = "PASS" if cond else "FAIL"
        print(f"[{status}] {name} — {detail}")
        if not cond:
            raise AssertionError(f"Assertion failed: {name} — {detail}")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Zero unexpected JS page errors across all scenarios (excluding intentional 503 console logs)
    assert_check("SW53-B01", all(len(r["pageErrors"]) == 0 for r in results["scenarios"]), "Zero uncaught page errors across 8 scenarios")
    assert_check("SW53-B02", all(r["blockedExternalCount"] == 0 for r in results["scenarios"]), "Zero unmocked external network requests leaked")

    # Fresh baseline still shows lookback mismatch, period lag & modal contradiction
    f = by_id["fresh_aligned"]
    assert_check("SW53-B03", f["snapshot"]["kpis"]["dxyStat"] == "+1.9%" and "+0.2%" in f["snapshot"]["strips"]["dxy"] and "1M" in f["snapshot"]["strips"]["dxy"],
                 f"Broad USD KPI ({f['snapshot']['kpis']['dxyStat']}) vs strip ({f['snapshot']['strips']['dxy']})")
    assert_check("SW53-B04", f["snapshot"]["kpis"]["spreadVal"] == "0.28%" and "+9bp" in f["snapshot"]["strips"]["spread"] and "3M" in f["snapshot"]["strips"]["spread"],
                 f"10Y-2Y KPI ({f['snapshot']['kpis']['spreadVal']}) vs strip ({f['snapshot']['strips']['spread']})")
    assert_check("SW53-B05", "4.0%" in f["snapshot"]["strips"]["unemp"] and "4.20%" in f["snapshot"]["regimeComponents"],
                 f"Aligned US unemp 4.0% (Sept 2026) vs full Regime US unemp 4.20% (Nov 2026)")
    assert_check("SW53-B06", "UK 10-Year Gilt" in f["modalChecks"]["modalSpread"],
                 "KPI info modal #modal-spread describes US 10Y vs UK 10Y Gilt")

    # Edge cases: missing month gap, EU_Unemp->Germany, broad_usd=[], null spread, neutral colour
    e = by_id["fresh_period_diff_and_gaps"]
    assert_check("SW53-B07", e["snapshot"]["kpis"]["spreadVal"] == "null%",
                 f"Null us_spread rendered as '{e['snapshot']['kpis']['spreadVal']}'")
    assert_check("SW53-B08", "text-red-600" in e["snapshot"]["kpis"]["dxyStatClass"],
                 "Neutral '0.0%' USD status styled red")
    assert_check("SW53-B09", "Germany · aligned" in e["snapshot"]["strips"]["unemp"],
                 "EU_Unemp fallback mislabelled 'Germany · aligned'")
    assert_check("SW53-B10", e["snapshot"]["strips"]["dxy"] is None or e["snapshot"]["strips"]["dxy"] == "",
                 "Truthy empty fx.broad_usd=[] blocked fallback to fx.dxy")
    assert_check("SW53-B11", e["snapshot"]["plotly"]["chart-inflation"]["traces"][3]["firstX"] == "2026-11-01"
                 and e["snapshot"]["plotly"]["chart-inflation"]["traces"][3]["lastX"] == "2026-08-01",
                 "Ascending CPI reversed Fed Target endpoints and omitted PPI Jan-Jul 2026")
    assert_check("SW53-B12", "US: Sept 2026" in e["snapshot"]["unempFreshness"],
                 "Freshness caption trusted stale Unemployment_Metadata (Sept 2026) over series (Nov 2026)")

    # Mixed cache Variant A: fresh pillars + stale sig + stale AI -> falsely labelled "Live data"
    ma = by_id["mixed_live_partial_sig_stale"]
    assert_check("SW53-B13", ma["snapshot"]["statusText"] == "Live data"
                 and ma["snapshot"]["kpis"]["spreadVal"] == "-0.15%"
                 and "0.28%" in (ma["snapshot"]["strips"]["spread"] or "")
                 and "2.30%" in (ma["snapshot"]["regimeComponents"] or "")
                 and "2.70%" in (ma["snapshot"]["strips"]["inflation"] or "")
                 and "19 Dec 2026" in (ma["snapshot"]["ai"]["executive"] or ""),
                 f"Mixed A status='{ma['snapshot']['statusText']}', kpiSpread='{ma['snapshot']['kpis']['spreadVal']}', stripSpread='{ma['snapshot']['strips']['spread']}', stripInfl='{ma['snapshot']['strips']['inflation']}', regimeHas2.30={'2.30%' in (ma['snapshot']['regimeComponents'] or '')}, ai='{ma['snapshot']['ai']['executive'][:60]}'")

    # Mixed cache Variant B: fresh sig + stale pillars + stale AI -> falsely labelled "Live data"
    mb = by_id["mixed_live_sig_fresh_pillars_stale"]
    assert_check("SW53-B14", mb["snapshot"]["statusText"] == "Live data"
                 and mb["snapshot"]["kpis"]["spreadVal"] == "0.28%"
                 and "-0.15%" in (mb["snapshot"]["strips"]["spread"] or "")
                 and "2.70%" in (mb["snapshot"]["regimeComponents"] or "")
                 and "2.30%" in (mb["snapshot"]["strips"]["inflation"] or "")
                 and "19 Dec 2026" in (mb["snapshot"]["ai"]["executive"] or ""),
                 f"Mixed B status='{mb['snapshot']['statusText']}', kpiSpread='{mb['snapshot']['kpis']['spreadVal']}', stripSpread='{mb['snapshot']['strips']['spread']}', stripInfl='{mb['snapshot']['strips']['inflation']}', regimeHas2.70={'2.70%' in (mb['snapshot']['regimeComponents'] or '')}, ai='{mb['snapshot']['ai']['executive'][:60]}'")

    # Failed refresh with stale cache drops age + keeps stale AI silently
    fc = by_id["failed_refresh_with_cache"]
    assert_check("SW53-B15", "Partial data" in fc["snapshot"]["statusText"] and "3d ago" not in fc["snapshot"]["statusText"]
                 and "19 Dec 2026" in fc["snapshot"]["ai"]["executive"],
                 "All-failed refresh drops '3d ago' cache age and keeps 3-day-old AI prose with no warning")

    # Cold failed refresh stays locked with 5 spinning sector AI boxes
    fn = by_id["failed_refresh_cold_no_cache"]
    assert_check("SW53-B16", fn["snapshot"]["dashboardLocked"] is True
                 and "temporarily unavailable" in fn["snapshot"]["ai"]["executive"]
                 and len(fn["snapshot"]["ai"]["spinningIds"]) == 5,
                 f"Cold outage leaves dashboard locked and {len(fn['snapshot']['ai']['spinningIds'])} sector AI boxes spinning")

    # Calendar-only success unlocks empty dashboard labelled "Partial data. Some figures are cached."
    co = by_id["failed_refresh_calendar_only"]
    assert_check("SW53-B17", co["snapshot"]["dashboardLocked"] is False
                 and "Partial data" in co["snapshot"]["statusText"]
                 and co["snapshot"]["kpis"]["spreadVal"] == "--",
                 "Calendar-only response unlocks empty dashboard claiming cached figures exist")

    # Future timestamp clamped to "just now"
    ft = by_id["future_timestamp_skew"]
    assert_check("SW53-B18", "just now" in (ft["earlyStatus"] or ""),
                 f"Future snapshot (+24h) displayed as '{ft['earlyStatus']}'")

    # Timezone shift in America/Los_Angeles
    uk_u = results["timezoneComparison"]["Europe/London"]["unempFreshness"]
    la_u = results["timezoneComparison"]["America/Los_Angeles"]["unempFreshness"]
    assert_check("SW53-B19", "US: Nov 2026" in uk_u and "US: Oct 2026" in la_u,
                 f"Timezone shift confirmed: Europe/London='{uk_u[:65]}...' vs America/Los_Angeles='{la_u[:65]}...'")

    # Manual refresh skips macro-ai
    mr = results["manualRefresh"]
    assert_check("SW53-B20", mr["afterSpreadKpi"] == "0.28%" and "19 Dec 2026" in mr["afterAi"] and not mr["aiRefetchedOnManualRefresh"],
                 "Manual 'Refresh Data' updates quantitative pillars but never re-fetches /api/macro-ai")

    OUT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nALL {len(results['assertions'])}/{len(results['assertions'])} SW-53 BROWSER DIAGNOSIS CHECKS PASSED")
    print(f"Evidence written to {OUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
