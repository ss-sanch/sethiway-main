"""Offline performance and request-duplication suite for admin.html (SW-100).

Measures the unmodified private dashboard locally using synthetic data and
intercepted endpoints. No live network requests are made.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import build_owner_metrics, build_telemetry_payload  # noqa: E402

DEFAULT_CHROME = "/opt/ms-playwright/chromium-1255/chrome-linux64/chrome"

SUPABASE_MOCK_TEMPLATE = """
(() => {
    const cfg = window.__SW100_MOCK__ || {};
    const delays = cfg.delays || {};
    const wait = ms => new Promise(resolve => setTimeout(resolve, ms || 0));
    const logEvent = (kind, extra = {}) => {
        window.__SW100_EVENTS__ = window.__SW100_EVENTS__ || [];
        window.__SW100_EVENTS__.push({ kind, t: performance.now(), ...extra });
    };
    window.supabase = {
        createClient() {
            let authCb = null;
            const session = cfg.session !== undefined ? cfg.session : {
                user: { id: 'owner-synthetic-1', email: 'owner@synthetic.example.test' },
                access_token: 'synthetic-owner-token'
            };
            window.__SW100_EMIT_AUTH__ = (event, nextSession) => {
                if (authCb) authCb(event, nextSession);
            };
            return {
                auth: {
                    async getSession() {
                        logEvent('auth.getSession:start');
                        await wait(delays.getSession || 0);
                        logEvent('auth.getSession:end');
                        return { data: { session }, error: null };
                    },
                    onAuthStateChange(cb) {
                        authCb = cb;
                        return { data: { subscription: { unsubscribe() {} } } };
                    },
                    async signOut() {
                        return { error: null };
                    }
                },
                async rpc(fnName) {
                    const idx = (window.__SW100_RPC_COUNTS__ = window.__SW100_RPC_COUNTS__ || {});
                    idx[fnName] = (idx[fnName] || 0) + 1;
                    logEvent('rpc:start', { fnName, seq: idx[fnName] });
                    const d = (delays.rpc && delays.rpc[fnName]) || 0;
                    await wait(d);
                    logEvent('rpc:end', { fnName, seq: idx[fnName] });
                    if (fnName === 'sethiway_owner_metrics') {
                        if (cfg.ownerMetricsError) return { data: null, error: cfg.ownerMetricsError };
                        return { data: cfg.ownerMetrics || {}, error: null };
                    }
                    if (fnName === 'sethiway_record_member_activity') {
                        return { data: null, error: null };
                    }
                    return { data: true, error: null };
                }
            };
        }
    };
})();
"""

PLOTLY_STUB_JS = """
(() => {
    window.__SW100_PLOTLY_CALLS__ = [];
    function renderStubSvg(el, data) {
        const container = typeof el === 'string' ? document.getElementById(el) : el;
        if (!container) return;
        const series = Array.isArray(data) && data[0] ? data[0] : {};
        const count = Array.isArray(series.x) ? series.x.length
            : (Array.isArray(series.labels) ? series.labels.length : 0);
        container.data = data;
        // Read container.clientWidth just as Plotly measures the plot box,
        // and build minimal SVG geometry proportional to plotted series length.
        const width = container.clientWidth || 480;
        const ns = 'http://www.w3.org/2000/svg';
        const svg = document.createElementNS(ns, 'svg');
        svg.setAttribute('width', String(width));
        svg.setAttribute('height', '350');
        const frag = document.createDocumentFragment();
        for (let i = 0; i < count; i++) {
            const rect = document.createElementNS(ns, 'rect');
            rect.setAttribute('x', String(i * 6));
            rect.setAttribute('y', '10');
            rect.setAttribute('width', '4');
            rect.setAttribute('height', '100');
            frag.appendChild(rect);
        }
        svg.appendChild(frag);
        container.replaceChildren(svg);
    }
    window.Plotly = {
        newPlot(el, data) {
            const id = typeof el === 'string' ? el : el?.id;
            const points = Array.isArray(data) && data[0]
                ? ((data[0].x || data[0].labels || []).length) : 0;
            window.__SW100_PLOTLY_CALLS__.push({ op: 'newPlot', id, points, t: performance.now() });
            renderStubSvg(el, data);
            return Promise.resolve();
        },
        Plots: {
            resize(el) {
                const id = typeof el === 'string' ? el : el?.id;
                const container = typeof el === 'string' ? document.getElementById(el) : el;
                if (container) void container.clientWidth;
                window.__SW100_PLOTLY_CALLS__.push({ op: 'resize', id, t: performance.now() });
                return Promise.resolve();
            }
        }
    };
})();
"""

TAILWIND_STUB_JS = "window.tailwind = window.tailwind || { config: {} };"


def install_routes(page, state: dict):
    """Route all requests offline; fail hard if any unmocked live URL is attempted."""
    admin_html = (ROOT / "admin.html").read_text(encoding="utf-8")
    members_js = (ROOT / "sethiway-members.js").read_text(encoding="utf-8")

    def handle_route(route):
        url = route.request.url

        if url == "http://127.0.0.1/admin.html":
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=admin_html)
            return
        if url == "http://127.0.0.1/sethiway-members.js":
            route.fulfill(status=200, content_type="application/javascript; charset=utf-8", body=members_js)
            return
        if url == "https://cdn.tailwindcss.com" or url.startswith("https://cdn.tailwindcss.com/"):
            route.fulfill(status=200, content_type="application/javascript; charset=utf-8", body=TAILWIND_STUB_JS)
            return
        if url.startswith("https://cdn.plot.ly/plotly-"):
            route.fulfill(status=200, content_type="application/javascript; charset=utf-8", body=PLOTLY_STUB_JS)
            return
        if url.startswith("https://cdn.jsdelivr.net/npm/@supabase/supabase-js"):
            state["supabase_script_calls"] += 1
            route.fulfill(status=200, content_type="application/javascript; charset=utf-8", body=SUPABASE_MOCK_TEMPLATE)
            return
        if url == "https://sethistock-api.onrender.com/api/admin/telemetry":
            state["telemetry_calls"] += 1
            if state.get("fail_telemetry"):
                route.fulfill(status=503, content_type="application/json", body='{"error":"unavailable"}')
                return
            route.fulfill(status=200, content_type="application/json", body=json.dumps(state["telemetry_payload"]))
            return
        if url == "https://sethimacro.sethiway.com/api/pillar-jobs":
            state["health_macro_calls"] += 1
            status = 503 if state.get("fail_macro_health") else 200
            route.fulfill(status=status, content_type="application/json", body='{"ok":true}')
            return
        if url == "https://sethistock-api.onrender.com/openapi.json":
            state["health_markets_calls"] += 1
            status = 503 if state.get("fail_markets_health") else 200
            route.fulfill(status=status, content_type="application/json", body='{"openapi":"3.1.0"}')
            return

        state["unexpected_urls"].append(url)
        route.abort()

    page.route("**/*", handle_route)


def new_instrumented_page(browser, mock_cfg: dict, viewport: dict | None = None):
    context = browser.new_context(viewport=viewport or {"width": 1440, "height": 900})
    page = context.new_page()
    page.set_default_timeout(15000)

    # Strip SRI integrity on mocked script tag only, leaving repo files unmodified.
    # Observe refreshDashboard entries via localStorage.getItem('sethiway_vault_key'),
    # and apply concurrent-safe browser-side fetch delays so Promise.all timings stay true.
    init_js = f"""
    (() => {{
        Object.defineProperty(HTMLScriptElement.prototype, 'integrity', {{
            set() {{}},
            get() {{ return ''; }},
            configurable: true
        }});
        window.__SW100_MOCK__ = {json.dumps(mock_cfg)};
        window.__SW100_CALLS__ = {{ refreshDashboard: 0 }};
        window.__SW100_EVENTS__ = [];
        window.__SW100_FETCH_LOG__ = [];
        window.__SW100_ABORTED_FETCHES__ = 0;

        const origGetItem = Storage.prototype.getItem;
        Storage.prototype.getItem = function(key) {{
            if (key === 'sethiway_vault_key') {{
                window.__SW100_CALLS__.refreshDashboard++;
                window.__SW100_EVENTS__.push({{
                    kind: 'refreshDashboard:enter',
                    call: window.__SW100_CALLS__.refreshDashboard,
                    t: performance.now()
                }});
            }}
            return origGetItem.call(this, key);
        }};

        const fetchDelays = (window.__SW100_MOCK__ && window.__SW100_MOCK__.fetchDelays) || {{}};
        const fetchSeq = (window.__SW100_MOCK__ && window.__SW100_MOCK__.fetchDelaySeq) || {{}};
        const fetchCounts = {{}};
        const origFetch = window.fetch.bind(window);
        window.fetch = async (input, init) => {{
            const url = typeof input === 'string' ? input : input.url;
            let key = 'other';
            if (url.includes('/api/admin/telemetry')) key = 'telemetry';
            else if (url.includes('/api/pillar-jobs')) key = 'health_macro';
            else if (url.includes('/openapi.json')) key = 'health_markets';

            fetchCounts[key] = (fetchCounts[key] || 0) + 1;
            const seq = fetchSeq[key];
            const delay = (seq && seq[fetchCounts[key] - 1] !== undefined)
                ? seq[fetchCounts[key] - 1]
                : (fetchDelays[key] || 0);

            const entry = {{ key, seq: fetchCounts[key], startMs: performance.now(), endMs: null, aborted: false }};
            window.__SW100_FETCH_LOG__.push(entry);

            const signal = init && init.signal;
            if (signal) {{
                signal.addEventListener('abort', () => {{
                    entry.aborted = true;
                    window.__SW100_ABORTED_FETCHES__++;
                }}, {{ once: true }});
            }}

            if (delay > 0) {{
                await new Promise((resolve, reject) => {{
                    const timer = setTimeout(resolve, delay);
                    if (signal) {{
                        if (signal.aborted) {{
                            clearTimeout(timer);
                            reject(new DOMException('Aborted', 'AbortError'));
                            return;
                        }}
                        signal.addEventListener('abort', () => {{
                            clearTimeout(timer);
                            reject(new DOMException('Aborted', 'AbortError'));
                        }}, {{ once: true }});
                    }}
                }});
            }}
            const resp = await origFetch(input, init);
            entry.endMs = performance.now();
            return resp;
        }};
    }})();
    """
    page.add_init_script(init_js)
    return context, page


def new_state(telemetry_payload: dict, fail_telemetry: bool = False) -> dict:
    return {
        "telemetry_payload": telemetry_payload,
        "fail_telemetry": fail_telemetry,
        "supabase_script_calls": 0,
        "telemetry_calls": 0,
        "health_macro_calls": 0,
        "health_markets_calls": 0,
        "unexpected_urls": [],
    }


def run_request_duplication_and_waterfall_tests(browser) -> dict:
    report = {}

    # 1. Initial load with active session -> double refreshDashboard & serial waterfall
    state = new_state(build_telemetry_payload(25))
    mock_cfg = {
        "delays": {
            "getSession": 80,
            "rpc": {"sethiway_owner_metrics": 400, "sethiway_record_member_activity": 50},
        },
        "fetchDelays": {
            "telemetry": 600,
            "health_macro": 300,
            "health_markets": 350,
        },
        "ownerMetrics": build_owner_metrics(25),
    }
    ctx, page = new_instrumented_page(browser, mock_cfg)
    page_errors = []
    page.on("pageerror", lambda e: page_errors.append(str(e)))
    install_routes(page, state)

    page.goto("http://127.0.0.1/admin.html")
    page.wait_for_function(
        "() => document.getElementById('service-macro-label')?.textContent === 'Operational' && "
        "document.getElementById('service-markets-label')?.textContent === 'Operational'"
    )

    calls = page.evaluate("() => window.__SW100_CALLS__")
    rpc_counts = page.evaluate("() => window.__SW100_RPC_COUNTS__")
    events = page.evaluate("() => window.__SW100_EVENTS__")
    fetch_log = page.evaluate("() => window.__SW100_FETCH_LOG__")
    plotly_calls = page.evaluate("() => window.__SW100_PLOTLY_CALLS__")

    assert not page_errors, f"Unexpected page errors: {page_errors}"
    assert not state["unexpected_urls"], f"Live URLs attempted: {state['unexpected_urls']}"
    assert calls["refreshDashboard"] == 2, f"Expected double refreshDashboard on INITIAL_SESSION, got {calls}"
    assert rpc_counts.get("sethiway_owner_metrics") == 1, rpc_counts
    assert rpc_counts.get("sethiway_record_member_activity") == 1
    assert state["telemetry_calls"] == 1
    assert len(plotly_calls) == 2 and all(c["op"] == "newPlot" for c in plotly_calls)

    owner_start = next(round(ev["t"], 1) for ev in events if ev["kind"] == "rpc:start" and ev.get("fnName") == "sethiway_owner_metrics")
    owner_end = next(round(ev["t"], 1) for ev in events if ev["kind"] == "rpc:end" and ev.get("fnName") == "sethiway_owner_metrics")
    telemetry_f = next(f for f in fetch_log if f["key"] == "telemetry")
    health_fs = [f for f in fetch_log if f["key"].startswith("health_")]
    assert len(health_fs) == 2
    assert telemetry_f["startMs"] >= owner_end - 2, (
        f"Expected telemetry to wait for owner_metrics RPC: owner_end={owner_end}, telemetry_start={telemetry_f['startMs']}"
    )
    assert all(h["startMs"] >= telemetry_f["endMs"] - 2 for h in health_fs), (
        f"Expected health checks to start only after telemetry finished: telemetry={telemetry_f}, health={health_fs}"
    )

    total_ms = round(max(h["endMs"] for h in health_fs), 1)
    report["initial_load_waterfall"] = {
        "refreshDashboardCalls": calls["refreshDashboard"],
        "rpcCounts": rpc_counts,
        "telemetryCalls": state["telemetry_calls"],
        "eagerPlotlyPlotsWhileDiagnosticsClosed": len(plotly_calls),
        "ownerMetricsStartMs": owner_start,
        "ownerMetricsEndMs": owner_end,
        "telemetryStartMs": round(telemetry_f["startMs"], 1),
        "telemetryEndMs": round(telemetry_f["endMs"], 1),
        "healthStartMs": round(min(h["startMs"] for h in health_fs), 1),
        "healthEndMs": total_ms,
        "healthChecksConcurrentWithEachOther": abs(health_fs[0]["startMs"] - health_fs[1]["startMs"]) < 15,
        "serialWaitOverheadMs": round((owner_end - owner_start) + (telemetry_f["endMs"] - telemetry_f["startMs"]), 1),
    }

    # 2. Manual refresh: hides entire dashboard during load, re-fetches serially, reuses health cache
    page.click("#refresh-btn")
    dashboard_hidden_while_loading = page.evaluate(
        "() => document.getElementById('dashboard-screen').classList.contains('hidden')"
    )
    page.wait_for_function("() => !document.getElementById('refresh-btn').disabled")
    calls_after_refresh = page.evaluate("() => window.__SW100_CALLS__")
    assert dashboard_hidden_while_loading is True
    assert calls_after_refresh["refreshDashboard"] == 3
    assert state["telemetry_calls"] == 2
    assert state["health_macro_calls"] == 1 and state["health_markets_calls"] == 1
    report["manual_refresh_cache"] = {
        "hidesEntireDashboardWhileRefreshing": dashboard_hidden_while_loading,
        "telemetryCallsAfterRefresh": state["telemetry_calls"],
        "healthMacroPings": state["health_macro_calls"],
        "healthMarketsPings": state["health_markets_calls"],
        "serviceHealthReusedCache": True,
    }
    ctx.close()

    # 3. Telemetry HTTP 503 failure strands Service Health at "Waiting"
    state_fail = new_state(build_telemetry_payload(25), fail_telemetry=True)
    ctx2, page2 = new_instrumented_page(browser, {
        "delays": {"getSession": 20, "rpc": {"sethiway_owner_metrics": 50}},
        "fetchDelays": {"telemetry": 80},
        "ownerMetrics": build_owner_metrics(10),
    })
    install_routes(page2, state_fail)
    page2.goto("http://127.0.0.1/admin.html")
    page2.wait_for_function(
        "() => !document.getElementById('admin-telemetry-status')?.classList.contains('hidden')"
    )
    macro_label = page2.locator("#service-macro-label").inner_text()
    health_updated = page2.locator("#service-health-updated").inner_text()
    assert state_fail["health_macro_calls"] == 0 and state_fail["health_markets_calls"] == 0
    assert macro_label == "Waiting"
    assert health_updated == "Not checked yet"
    report["telemetry_failure_strands_health"] = {
        "healthNetworkPings": state_fail["health_macro_calls"] + state_fail["health_markets_calls"],
        "macroLabel": macro_label,
        "healthUpdatedText": health_updated,
    }
    ctx2.close()

    # 4. Guest / unauthenticated access: zero telemetry or health requests
    state_guest = new_state(build_telemetry_payload(5))
    ctx3, page3 = new_instrumented_page(browser, {"session": None})
    install_routes(page3, state_guest)
    page3.goto("http://127.0.0.1/admin.html")
    page3.wait_for_function("() => !document.getElementById('error-screen')?.classList.contains('hidden')")
    assert state_guest["telemetry_calls"] == 0
    assert state_guest["health_macro_calls"] == 0 and state_guest["health_markets_calls"] == 0
    report["guest_guard"] = {
        "errorScreenVisible": True,
        "telemetryCalls": state_guest["telemetry_calls"],
    }
    ctx3.close()

    # 5. Overlapping telemetry refresh does not abort superseded fetch
    state_overlap = new_state(build_telemetry_payload(25))
    ctx4, page4 = new_instrumented_page(browser, {
        "delays": {"getSession": 10, "rpc": {"sethiway_owner_metrics": 10}},
        "fetchDelaySeq": {"telemetry": [500, 40]},
        "ownerMetrics": build_owner_metrics(10),
    })
    install_routes(page4, state_overlap)
    page4.goto("http://127.0.0.1/admin.html")
    page4.wait_for_function("() => window.__SW100_FETCH_LOG__.some(f => f.key === 'telemetry')")
    page4.evaluate("window.refreshDashboard()")
    page4.wait_for_function(
        "() => window.__SW100_FETCH_LOG__.filter(f => f.key === 'telemetry' && f.endMs !== null).length === 2"
    )
    aborted = page4.evaluate("() => window.__SW100_ABORTED_FETCHES__")
    assert state_overlap["telemetry_calls"] == 2
    assert aborted == 0
    report["overlapping_refresh_not_aborted"] = {
        "telemetryCalls": state_overlap["telemetry_calls"],
        "abortedTelemetryRequests": aborted,
    }
    ctx4.close()

    return report


def measure_render_size(browser, row_count: int, viewport: dict, open_diagnostics: bool, runs: int = 3) -> dict:
    telemetry_payload = build_telemetry_payload(row_count)
    owner_metrics = build_owner_metrics(min(row_count, 500))

    render_dash_ms = []
    render_member_ms = []
    frame_after_render_ms = []
    toggle_open_ms = []
    script_deltas = []
    layout_deltas = []
    style_deltas = []
    task_deltas = []
    dom_nodes_after = 0
    heap_mb_after = 0.0

    for _ in range(runs):
        state = new_state(telemetry_payload)
        ctx, page = new_instrumented_page(browser, {"ownerMetrics": owner_metrics}, viewport=viewport)
        cdp = ctx.new_cdp_session(page)
        cdp.send("Performance.enable")
        install_routes(page, state)

        page.goto("http://127.0.0.1/admin.html")
        page.wait_for_function(
            "() => document.getElementById('service-macro-label')?.textContent === 'Operational'"
        )

        m_before = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}

        timings = page.evaluate(
            """([metrics, payload, openDiag]) => new Promise(resolve => {
                const diag = document.getElementById('diagnostics');
                diag.open = Boolean(openDiag);
                const tM0 = performance.now();
                window.renderMembership(metrics);
                const tM1 = performance.now();
                const tD0 = performance.now();
                window.renderDashboard(payload);
                const tD1 = performance.now();
                requestAnimationFrame(() => {
                    requestAnimationFrame(() => {
                        const tPaint = performance.now();
                        resolve({
                            renderMembershipMs: tM1 - tM0,
                            renderDashboardMs: tD1 - tD0,
                            renderPlusPaintMs: tPaint - tM0,
                            domNodes: document.getElementsByTagName('*').length,
                        });
                    });
                });
            })""",
            [owner_metrics, telemetry_payload, open_diagnostics],
        )

        m_after = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}

        render_member_ms.append(timings["renderMembershipMs"])
        render_dash_ms.append(timings["renderDashboardMs"])
        frame_after_render_ms.append(timings["renderPlusPaintMs"])
        dom_nodes_after = timings["domNodes"]

        script_deltas.append((m_after["ScriptDuration"] - m_before["ScriptDuration"]) * 1000.0)
        layout_deltas.append((m_after["LayoutDuration"] - m_before["LayoutDuration"]) * 1000.0)
        style_deltas.append((m_after["RecalcStyleDuration"] - m_before["RecalcStyleDuration"]) * 1000.0)
        task_deltas.append((m_after["TaskDuration"] - m_before["TaskDuration"]) * 1000.0)
        heap_mb_after = round(m_after["JSHeapUsedSize"] / (1024 * 1024), 2)

        if not open_diagnostics:
            t_open = page.evaluate(
                """() => new Promise(resolve => {
                    const t0 = performance.now();
                    document.getElementById('diagnostics').open = true;
                    requestAnimationFrame(() => {
                        requestAnimationFrame(() => {
                            resolve(performance.now() - t0);
                        });
                    });
                })"""
            )
            toggle_open_ms.append(t_open)

        ctx.close()

    result = {
        "rowsPerTable": row_count,
        "signupRows": len(owner_metrics["recent_signups"]),
        "viewport": f"{viewport['width']}x{viewport['height']}",
        "diagnosticsInitiallyOpen": open_diagnostics,
        "medianRenderMembershipMs": round(statistics.median(render_member_ms), 2),
        "medianRenderDashboardMs": round(statistics.median(render_dash_ms), 2),
        "medianRenderPlusPaintMs": round(statistics.median(frame_after_render_ms), 2),
        "medianCdpTaskMs": round(statistics.median(task_deltas), 2),
        "medianCdpScriptMs": round(statistics.median(script_deltas), 2),
        "medianCdpLayoutMs": round(statistics.median(layout_deltas), 2),
        "medianCdpRecalcStyleMs": round(statistics.median(style_deltas), 2),
        "domNodes": dom_nodes_after,
        "jsHeapMb": heap_mb_after,
    }
    if toggle_open_ms:
        result["medianOpenDiagnosticsPaintMs"] = round(statistics.median(toggle_open_ms), 2)
    return result


def main():
    exe = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CHROME
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        try:
            net_report = run_request_duplication_and_waterfall_tests(browser)

            scaling_desktop_closed = [
                measure_render_size(browser, n, {"width": 1440, "height": 900}, open_diagnostics=False)
                for n in (25, 250, 1000, 3000)
            ]
            scaling_desktop_open = [
                measure_render_size(browser, n, {"width": 1440, "height": 900}, open_diagnostics=True)
                for n in (25, 1000)
            ]
            mobile_390 = measure_render_size(browser, 1000, {"width": 390, "height": 844}, open_diagnostics=True)
            mobile_320 = measure_render_size(browser, 1000, {"width": 320, "height": 568}, open_diagnostics=True)

            r25 = scaling_desktop_closed[0]
            r3000 = scaling_desktop_closed[-1]
            assert r3000["domNodes"] > 100_000, f"Expected DOM bloat at 3000 rows, got {r3000['domNodes']}"
            assert r3000["medianRenderDashboardMs"] > r25["medianRenderDashboardMs"] * 10, (
                f"Expected large-table render slowdown: 25={r25['medianRenderDashboardMs']}, "
                f"3000={r3000['medianRenderDashboardMs']}"
            )

            output = {
                "requestAndWaterfall": net_report,
                "renderScalingDesktopClosed": scaling_desktop_closed,
                "renderScalingDesktopOpen": scaling_desktop_open,
                "renderMobileOpen": [mobile_390, mobile_320],
            }
            print(json.dumps(output, indent=2))
        finally:
            browser.close()


if __name__ == "__main__":
    main()
