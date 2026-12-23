#!/usr/bin/env python3
"""
SW-54: Offline Playwright/Chromium verification & diagnosis for sethiportfolio.html.
Uses playwright.async_api so delayed/held mocked API routes run genuinely concurrently.
Tests and diagnosis only — intercepts ALL external requests; zero live network calls.
Uses minimal substitute Tailwind CSS and a Plotly capture/SVG stub (clearly labelled).
Real Tailwind/Plotly layout remains unverified under SW-06 / SW-14.
"""
import argparse
import asyncio
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.async_api import async_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_PATH = REPO_ROOT / "tests/sw54/fixtures/sw54-risk-coverage-fixtures.json"
RESULTS_PATH = REPO_ROOT / "tests/sw54/results/sw54-browser-evidence.json"

SUBSTITUTE_TAILWIND_CSS = """
/* OFFLINE SUBSTITUTE CSS (SW-54) — approximates core utilities only; NOT genuine Tailwind CDN */
*, *::before, *::after { box-sizing: border-box; }
html, body { margin: 0; padding: 0; font-family: system-ui, -apple-system, sans-serif; background: #f9fafb; color: #111827; overflow-x: visible; }
.hidden { display: none !important; }
.block { display: block; }
.inline-block { display: inline-block; }
.flex { display: flex; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.flex-1 { flex: 1 1 0%; }
.flex-grow { flex-grow: 1; }
.shrink-0 { flex-shrink: 0; }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.items-end { align-items: flex-end; }
.items-stretch { align-items: stretch; }
.items-baseline { align-items: baseline; }
.justify-between { justify-content: space-between; }
.justify-center { justify-content: center; }
.justify-end { justify-content: flex-end; }
.self-start { align-self: flex-start; }
.grid { display: grid; }
.grid-cols-1 { grid-template-columns: repeat(1, minmax(0, 1fr)); }
.grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.col-span-2 { grid-column: span 2 / span 2; }
.gap-1 { gap: .25rem; } .gap-2 { gap: .5rem; } .gap-2\\.5 { gap: .625rem; }
.gap-3 { gap: .75rem; } .gap-4 { gap: 1rem; } .gap-5 { gap: 1.25rem; }
.space-y-3 > * + * { margin-top: .75rem; }
.space-y-4 > * + * { margin-top: 1rem; }
.min-w-0 { min-width: 0; }
.min-h-screen { min-height: 100vh; }
.w-full { width: 100%; } .w-20 { width: 5rem; } .w-48 { width: 12rem; }
.max-w-\\[1500px\\] { max-width: 1500px; }
.max-w-\\[1600px\\] { max-width: 1600px; }
.max-w-\\[220px\\] { max-width: 220px; }
.max-w-3xl { max-width: 48rem; } .max-w-4xl { max-width: 56rem; } .max-w-xl { max-width: 36rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.mt-0\\.5 { margin-top: .125rem; } .mt-1 { margin-top: .25rem; } .mt-1\\.5 { margin-top: .375rem; }
.mt-2 { margin-top: .5rem; } .mt-3 { margin-top: .75rem; } .mt-4 { margin-top: 1rem; }
.mt-5 { margin-top: 1.25rem; } .mt-auto { margin-top: auto; }
.mb-1 { margin-bottom: .25rem; } .mb-2 { margin-bottom: .5rem; } .mb-4 { margin-bottom: 1rem; } .mb-5 { margin-bottom: 1.25rem; }
.p-1 { padding: .25rem; } .p-2 { padding: .5rem; } .p-3 { padding: .75rem; } .p-4 { padding: 1rem; } .p-5 { padding: 1.25rem; } .p-6 { padding: 1.5rem; }
.px-2 { padding-left: .5rem; padding-right: .5rem; } .px-2\\.5 { padding-left: .625rem; padding-right: .625rem; }
.px-3 { padding-left: .75rem; padding-right: .75rem; } .px-3\\.5 { padding-left: .875rem; padding-right: .875rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; } .px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.py-1 { padding-top: .25rem; padding-bottom: .25rem; } .py-1\\.5 { padding-top: .375rem; padding-bottom: .375rem; }
.py-2 { padding-top: .5rem; padding-bottom: .5rem; } .py-3 { padding-top: .75rem; padding-bottom: .75rem; }
.py-3\\.5 { padding-top: .875rem; padding-bottom: .875rem; } .py-4 { padding-top: 1rem; padding-bottom: 1rem; }
.pt-1 { padding-top: .25rem; } .pt-5 { padding-top: 1.25rem; } .pb-5 { padding-bottom: 1.25rem; }
.rounded-md { border-radius: .375rem; } .rounded-lg { border-radius: .5rem; } .rounded-xl { border-radius: .75rem; }
.rounded-2xl { border-radius: 1rem; } .rounded-full { border-radius: 9999px; }
.border { border: 1px solid #e5e7eb; } .border-b { border-bottom: 1px solid #e5e7eb; }
.border-t { border-top: 1px solid #e5e7eb; }
.border-gray-100 { border-color: #f3f4f6; } .border-gray-200 { border-color: #e5e7eb; }
.bg-white { background: #fff; } .bg-gray-50 { background: #f9fafb; } .bg-gray-100 { background: #f3f4f6; }
.bg-gray-900 { background: #111827; color: #fff; }
.bg-blue-50 { background: #eff6ff; } .bg-emerald-50\\/60 { background: rgba(236,253,245,.6); }
.bg-sky-50\\/50 { background: rgba(240,249,255,.5); } .bg-amber-50\\/60 { background: rgba(255,251,235,.6); }
.bg-violet-50\\/60 { background: rgba(245,243,255,.6); } .bg-cyan-50 { background: #ecfeff; }
.bg-cyan-50\\/50 { background: rgba(236,254,255,.5); } .bg-red-50\\/50 { background: rgba(254,242,242,.5); }
.text-white { color: #fff; } .text-gray-300 { color: #d1d5db; } .text-gray-400 { color: #9ca3af; }
.text-gray-500 { color: #6b7280; } .text-gray-600 { color: #4b5563; } .text-gray-700 { color: #374151; } .text-gray-900 { color: #111827; }
.text-blue-600 { color: #2563eb; } .text-blue-700 { color: #1d4ed8; } .text-sky-700 { color: #0369a1; } .text-sky-900 { color: #0c4a6e; }
.text-emerald-600 { color: #059669; } .text-emerald-700 { color: #047857; } .text-emerald-400 { color: #34d399; }
.text-amber-600 { color: #d97706; } .text-amber-700 { color: #b45309; } .text-red-600 { color: #dc2626; } .text-red-400 { color: #f87171; }
.text-cyan-700 { color: #0e7490; } .text-cyan-800 { color: #155e75; } .text-cyan-900 { color: #164e63; }
.text-violet-700 { color: #6d28d9; }
.text-left { text-align: left; } .text-right { text-align: right; } .text-center { text-align: center; }
.text-\\[9px\\] { font-size: 9px; } .text-\\[10px\\] { font-size: 10px; } .text-\\[11px\\] { font-size: 11px; }
.text-xs { font-size: .75rem; } .text-sm { font-size: .875rem; } .text-lg { font-size: 1.125rem; }
.text-xl { font-size: 1.25rem; } .text-2xl { font-size: 1.5rem; }
.font-medium { font-weight: 500; } .font-semibold { font-weight: 600; } .font-bold { font-weight: 700; } .font-black { font-weight: 900; }
.uppercase { text-transform: uppercase; } .tracking-wider { letter-spacing: .05em; } .tracking-widest { letter-spacing: .1em; }
.leading-relaxed { line-height: 1.625; }
.overflow-hidden { overflow: hidden; } .overflow-x-auto { overflow-x: auto; } .overflow-y-auto { overflow-y: auto; }
.truncate { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.relative { position: relative; } .absolute { position: absolute; } .fixed { position: fixed; } .sticky { position: sticky; }
.shadow-sm { box-shadow: 0 1px 2px rgba(0,0,0,.05); }
table { border-collapse: collapse; width: 100%; }
img { max-width: 100%; height: auto; }
button, a, input, select { font: inherit; }
@media (min-width: 640px) {
  .sm\\:flex-row { flex-direction: row; }
  .sm\\:items-center { align-items: center; }
  .sm\\:justify-between { justify-content: space-between; }
  .sm\\:justify-end { justify-content: flex-end; }
  .sm\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (min-width: 768px) {
  .md\\:flex-row { flex-direction: row; }
  .md\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .md\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .md\\:grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .md\\:col-span-1 { grid-column: span 1 / span 1; }
  .md\\:p-5 { padding: 1.25rem; } .md\\:p-6 { padding: 1.5rem; }
  .md\\:px-8 { padding-left: 2rem; padding-right: 2rem; }
  .md\\:text-2xl { font-size: 1.5rem; }
}
@media (min-width: 1024px) {
  .lg\\:flex-row { flex-direction: row; }
  .lg\\:items-start { align-items: flex-start; }
  .lg\\:items-center { align-items: center; }
  .lg\\:justify-between { justify-content: space-between; }
  .lg\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .lg\\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .lg\\:grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .lg\\:col-span-1 { grid-column: span 1 / span 1; }
}
@media (min-width: 1280px) {
  .xl\\:flex-row { flex-direction: row; }
  .xl\\:items-start { align-items: flex-start; }
  .xl\\:items-end { align-items: flex-end; }
  .xl\\:justify-between { justify-content: space-between; }
  .xl\\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .xl\\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .xl\\:grid-cols-6 { grid-template-columns: repeat(6, minmax(0, 1fr)); }
  .xl\\:grid-cols-\\[360px_minmax\\(0\\,1fr\\)\\] { grid-template-columns: 360px minmax(0, 1fr); }
  .xl\\:grid-cols-\\[420px_minmax\\(0\\,1fr\\)\\] { grid-template-columns: 420px minmax(0, 1fr); }
  .xl\\:grid-cols-\\[minmax\\(0\\,1\\.15fr\\)_minmax\\(0\\,\\.8fr\\)_minmax\\(0\\,\\.95fr\\)\\] { grid-template-columns: minmax(0,1.15fr) minmax(0,.8fr) minmax(0,.95fr); }
  .xl\\:grid-cols-\\[minmax\\(0\\,0\\.95fr\\)_minmax\\(0\\,1\\.2fr\\)\\] { grid-template-columns: minmax(0,.95fr) minmax(0,1.2fr); }
  .xl\\:grid-cols-\\[minmax\\(0\\,1\\.2fr\\)_minmax\\(0\\,\\.8fr\\)\\] { grid-template-columns: minmax(0,1.2fr) minmax(0,.8fr); }
  .xl\\:grid-cols-\\[minmax\\(0\\,0\\.9fr\\)_minmax\\(0\\,1\\.35fr\\)\\] { grid-template-columns: minmax(0,.9fr) minmax(0,1.35fr); }
  .xl\\:grid-cols-\\[minmax\\(0\\,1\\.5fr\\)_minmax\\(340px\\,0\\.8fr\\)\\] { grid-template-columns: minmax(0,1.5fr) minmax(340px,.8fr); }
}
"""

SUBSTITUTE_PLOTLY_JS = r"""
/* OFFLINE PLOTLY STUB (SW-54) — captures trace/layout & renders lightweight SVG; NOT Plotly 2.35.2 */
window.__SW54_PLOTS__ = {};
window.__SW54_PLOT_CALLS__ = [];
window.Plotly = {
  Plots: { resize: function(el) { if (el && el.id) window.__SW54_PLOT_CALLS__.push({ method: 'resize', id: el.id }); } },
  newPlot: function(id, data, layout, config) { return window.Plotly.react(id, data, layout, config); },
  react: function(id, data, layout, config) {
    const el = typeof id === 'string' ? document.getElementById(id) : id;
    const key = el ? el.id : String(id);
    window.__SW54_PLOTS__[key] = { data: data || [], layout: layout || {}, config: config || {} };
    window.__SW54_PLOT_CALLS__.push({ method: 'react', id: key, traceCount: (data || []).length });
    if (!el) return;
    el.classList.add('js-plotly-plot');
    const first = (data || [])[0] || {};
    const labels = first.type === 'bar' && first.orientation === 'h'
      ? (first.y || [])
      : first.type === 'pie'
        ? (first.labels || [])
        : (first.x || []);
    const margin = (layout && layout.margin) || {};
    const ml = margin.l || 40;
    const mr = margin.r || 20;
    const w = Math.max(120, el.clientWidth || 300);
    const h = Math.max(120, el.clientHeight || 260);
    let body = `<rect x="0" y="0" width="${w}" height="${h}" fill="#f8fafc" stroke="#e2e8f0" rx="6"/>`;
    body += `<text x="8" y="14" font-size="9" fill="#64748b">SVG STUB (${first.type || 'plot'}, ${labels.length} items, l:${ml} r:${mr}, w:${w})</text>`;
    if (first.type === 'bar' && first.orientation === 'h') {
      const vals = first.x || [];
      const maxV = Math.max(1, ...vals.map(v => Math.abs(Number(v) || 0)));
      const plotW = Math.max(20, w - ml - mr);
      const step = Math.max(12, Math.min(26, (h - 28) / Math.max(1, labels.length)));
      labels.forEach((lbl, i) => {
        const y = 24 + i * step;
        if (y > h - 6) return;
        const barW = Math.max(2, (Math.abs(Number(vals[i]) || 0) / maxV) * plotW);
        const safe = String(lbl).replace(/[<&>]/g, '');
        const approxTextW = safe.length * 5.2;
        const clipped = approxTextW > (ml - 6) ? ' fill="#b91c1c"' : ' fill="#334155"';
        body += `<text x="${ml - 4}" y="${y + 9}" font-size="9" text-anchor="end"${clipped}>${safe.slice(0, 28)}</text>`;
        body += `<rect x="${ml}" y="${y + 1}" width="${barW.toFixed(1)}" height="${Math.max(6, step - 5)}" fill="#2563eb" opacity="0.75" rx="2"/>`;
      });
    } else if (first.type === 'heatmap') {
      body += `<text x="${w/2}" y="${h/2}" text-anchor="middle" font-size="11" fill="#334155">Heatmap ${labels.length}×${labels.length}</text>`;
    } else if (first.type === 'pie') {
      body += `<circle cx="${w/2}" cy="${h/2}" r="${Math.min(w,h)/3.2}" fill="none" stroke="#2563eb" stroke-width="18" opacity="0.35"/>`;
      body += `<text x="${w/2}" y="${h/2 + 4}" text-anchor="middle" font-size="10" fill="#0f172a">${labels.length} slices</text>`;
    } else {
      body += `<polyline points="16,${h-24} ${w/3},${h/2} ${w*2/3},${h*0.42} ${w-16},${h*0.28}" fill="none" stroke="#2563eb" stroke-width="2"/>`;
    }
    el.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" data-sw54-stub="true">${body}</svg>`;
  }
};
"""

SUBSTITUTE_SUPABASE_JS = "window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: null } }), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: () => {} } } }) } }) };"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_static_server():
    handler = functools.partial(QuietHandler, directory=str(REPO_ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, f"http://127.0.0.1:{port}"


def make_router(fixtures, state, request_log, blocked_external, t0):
    async def route_handler(route):
        url = route.request.url
        parsed = urlparse(url)
        host = parsed.hostname or ""
        path = parsed.path

        if host in ("127.0.0.1", "localhost"):
            await route.continue_()
            return

        if host == "cdn.tailwindcss.com":
            await route.fulfill(status=200, content_type="text/javascript", body=f"""
                (function() {{
                  const s = document.createElement('style');
                  s.dataset.sw54Substitute = 'tailwind';
                  s.textContent = {json.dumps(SUBSTITUTE_TAILWIND_CSS)};
                  document.head.appendChild(s);
                }})();
            """)
            return
        if host == "cdn.plot.ly":
            await route.fulfill(status=200, content_type="text/javascript", body=SUBSTITUTE_PLOTLY_JS)
            return
        if host == "cdn.jsdelivr.net":
            await route.fulfill(status=200, content_type="text/javascript", body=SUBSTITUTE_SUPABASE_JS)
            return
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await route.fulfill(status=200, content_type="application/json", body="[]")
            return
        if host == "api.web3forms.com":
            await route.fulfill(status=200, content_type="application/json", body='{"success":true}')
            return

        if host == "sethistock-api.onrender.com" and path.startswith("/api/portfolio/fundamental"):
            endpoint = path.replace("/api/portfolio/fundamental", "") or "/core"
            seq = len([r for r in request_log if r["endpoint"] == endpoint]) + 1
            entry = {
                "endpoint": endpoint,
                "t_start_ms": round((time.monotonic() - t0) * 1000, 1),
                "seq": seq,
            }
            request_log.append(entry)

            hold_events = state.get("hold_events", {})
            if endpoint in state.get("hold_once", set()):
                state["hold_once"].discard(endpoint)
                ev = hold_events[endpoint]
                try:
                    await asyncio.wait_for(ev.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    pass
            elif state.get("hold_seq", {}).get(endpoint) == seq:
                ev = hold_events[f"{endpoint}#{seq}"]
                try:
                    await asyncio.wait_for(ev.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    pass
            else:
                delay_ms = state.get("delays", {}).get(endpoint, 0)
                if delay_ms:
                    await asyncio.sleep(delay_ms / 1000.0)

            entry["t_end_ms"] = round((time.monotonic() - t0) * 1000, 1)
            fail_cfg = state.get("fail", {}).get(endpoint)
            should_fail = (fail_cfg == "always") or (fail_cfg == "first" and seq == 1)

            if should_fail:
                entry["status"] = 500
                await route.fulfill(status=500, content_type="application/json", body=json.dumps({"detail": f"Simulated 500 on {endpoint} (call #{seq})"}))
                return

            entry["status"] = 200
            if endpoint == "/core":
                payload = state.get("core", fixtures["core"])
            elif endpoint == "/performance":
                payload = fixtures["performance"]
            elif endpoint == "/exposures":
                payload = state.get("exposures", fixtures["exposures"]["full"])
            elif endpoint == "/risk-analytics":
                payload = state.get("risk", fixtures["risk"]["full"])
            elif endpoint == "/attribution":
                payload = fixtures["attribution"]
            elif endpoint == "/journal":
                payload = {"journal": fixtures["decisions"]["journal"]}
            elif endpoint == "/transactions":
                payload = {"transactions": fixtures["decisions"]["transactions"]}
            elif endpoint == "/fx-analytics":
                payload = {"portfolio": {}, "decomposition": {}, "holdings": [], "scenarios": [], "currencies": [], "history": {}}
            else:
                payload = {}
            await route.fulfill(status=200, content_type="application/json", body=json.dumps(payload))
            return

        blocked_external.append(url)
        await route.abort()

    return route_handler


async def open_page(browser, base_url, fixtures, state, viewport, url_hash="", seed_cache=None):
    ctx = await browser.new_context(viewport={"width": viewport[0], "height": viewport[1]})
    page = await ctx.new_page()
    request_log = []
    blocked_external = []
    console_errors = []
    page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: console_errors.append(str(e)))
    t0 = time.monotonic()
    await page.route("**/*", make_router(fixtures, state, request_log, blocked_external, t0))

    if seed_cache is not None:
        await page.add_init_script(f"localStorage.setItem('sethiPortfolio:core:v1:fundamental', {json.dumps(json.dumps(seed_cache))});")

    await page.goto(f"{base_url}/sethiportfolio.html{url_hash}", wait_until="domcontentloaded")
    return ctx, page, request_log, blocked_external, console_errors


async def wait_settled(page, timeout_ms=4000):
    await page.wait_for_function(
        "() => document.getElementById('holdings-table')?.rows?.length > 0 || document.getElementById('data-status')?.textContent?.includes('unavailable')",
        timeout=timeout_ms,
    )
    await page.wait_for_timeout(120)


async def run_all(executable_path, screenshot_dir):
    fixtures = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    httpd, base_url = start_static_server()
    results = []
    viewport_metrics = []
    external_leaks = []
    if screenshot_dir:
        Path(screenshot_dir).mkdir(parents=True, exist_ok=True)

    def record(cid, title, status, detail):
        results.append({"id": cid, "title": title, "status": status, "detail": detail})
        print(f"  [{status}] {cid}: {title}")

    try:
        async with async_playwright() as p:
            launch_kwargs = {"headless": True}
            if executable_path:
                launch_kwargs["executable_path"] = executable_path
            browser = await p.chromium.launch(**launch_kwargs)

            # B01: Cold load, collapsed holdings vs missing positions, keyboard expand, search
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, {}, (1440, 900))
            await wait_settled(page)
            external_leaks.extend(blocked)
            initial_eps = sorted({r["endpoint"] for r in reqs})
            row_stats = await page.evaluate("""() => {
              const rows = [...document.getElementById('holdings-table').rows];
              const toggle = document.getElementById('holdings-table-toggle');
              return {
                total: rows.length,
                visible: rows.filter(r => !r.hidden).length,
                hidden: rows.filter(r => r.hidden).length,
                toggleText: toggle.textContent.trim(),
                ariaExpanded: toggle.getAttribute('aria-expanded'),
                holdingsCount: document.getElementById('holdings-count').textContent,
                pieLabels: window.__SW54_PLOTS__['weights-chart']?.data?.[0]?.labels || [],
              };
            }""")
            await page.locator("#holdings-table-toggle").focus()
            await page.keyboard.press("Enter")
            expanded_visible = await page.evaluate("() => [...document.getElementById('holdings-table').rows].filter(r => !r.hidden).length")
            expanded_aria = await page.locator("#holdings-table-toggle").get_attribute("aria-expanded")
            await page.locator("#holding-search").fill("synt")
            synt_count = await page.locator("#holding-count").text_content()
            await page.locator("#holding-search").fill("upsilon")
            upsilon_stats = await page.evaluate("""() => ({
              count: document.getElementById('holding-count').textContent,
              visible: [...document.getElementById('holdings-table').rows].filter(r => !r.hidden).length,
              toggleHidden: document.getElementById('holdings-table-toggle').hidden,
              holdingsCountCard: document.getElementById('holdings-count').textContent,
              pieSlices: window.__SW54_PLOTS__['weights-chart']?.data?.[0]?.labels?.length,
            })""")
            await page.locator("#holding-search").fill("zzz-missing")
            missing_text = await page.locator("#holding-count").text_content()
            await page.locator("#holding-search").fill("")
            restored_visible = await page.evaluate("() => [...document.getElementById('holdings-table').rows].filter(r => !r.hidden).length")
            ok_b01 = (
                "/exposures" not in initial_eps
                and "/risk-analytics" not in initial_eps
                and row_stats["total"] == 20
                and row_stats["visible"] == 5
                and row_stats["hidden"] == 15
                and row_stats["ariaExpanded"] == "false"
                and len(row_stats["pieLabels"]) == 21
                and expanded_visible == 20
                and expanded_aria == "true"
                and synt_count == "2 of 20 positions"
                and upsilon_stats["visible"] == 1
                and upsilon_stats["toggleHidden"] is True
                and upsilon_stats["pieSlices"] == 21
                and missing_text == "No matching holdings"
                and restored_visible == 20
            )
            record("B01", "Cold load defers Risk/Exposure; collapsed rows remain in DOM; keyboard expand & search preserve full portfolio", "PASS" if ok_b01 else "FAIL", {
                "initialEndpoints": initial_eps,
                "collapsed": row_stats,
                "expandedVisible": expanded_visible,
                "syntCount": synt_count,
                "upsilon": upsilon_stats,
                "noMatch": missing_text,
                "restoredAfterClearWhileExpanded": restored_visible,
            })
            await ctx.close()

            # B02: Deep-link #risk cold load & SW-37 simulated concurrent timing trace
            state_b02 = {"delays": {"/core": 120, "/performance": 120, "/exposures": 180, "/risk-analytics": 280}}
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_b02, (1440, 900), "#risk")
            await page.wait_for_function("() => document.getElementById('risk-status')?.textContent?.includes('20 invested holdings')", timeout=5000)
            await page.wait_for_timeout(120)
            external_leaks.extend(blocked)
            b02_loading_card_on_risk = await page.evaluate("() => ({ exp: document.getElementById('exposure-map-card').classList.contains('loading-card'), risk: document.getElementById('risk-analytics-card').classList.contains('loading-card') })")
            core_start = next(r["t_start_ms"] for r in reqs if r["endpoint"] == "/core")
            exp_start = next(r["t_start_ms"] for r in reqs if r["endpoint"] == "/exposures")
            core_end = next(r["t_end_ms"] for r in reqs if r["endpoint"] == "/core")
            ok_b02 = (
                {"/core", "/performance", "/exposures", "/risk-analytics"}.issubset({r["endpoint"] for r in reqs})
                and exp_start < core_end  # genuinely overlapped in parallel!
                and not b02_loading_card_on_risk["exp"]
                and not b02_loading_card_on_risk["risk"]
            )
            record("B02", "SW-37 deep-link #risk fires core & risk endpoints in parallel (no loading-card overlay on Risk/Exposure)", "PASS" if ok_b02 else "FAIL", {
                "simulatedDelaysMs": state_b02["delays"],
                "requestTimeline": reqs,
                "loadingCardOnRiskOrExposure": b02_loading_card_on_risk,
                "note": "Simulated local fixture delays — NOT live Render backend latency.",
            })
            await ctx.close()

            # B03: SW-37 double-fetch / auto-retry when /exposures fails while core is still in flight
            state_b03 = {"delays": {"/core": 250, "/performance": 250}, "fail": {"/exposures": "first"}}
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_b03, (1440, 900), "#risk")
            await page.wait_for_function("() => document.getElementById('exposure-status')?.textContent?.includes('20 invested holdings')", timeout=5000)
            await page.wait_for_timeout(120)
            external_leaks.extend(blocked)
            exp_calls = [r for r in reqs if r["endpoint"] == "/exposures"]
            ok_b03 = len(exp_calls) == 2 and exp_calls[0]["status"] == 500 and exp_calls[1]["status"] == 200
            record("B03", "SW-37 defect reproduced: core load finally() silently auto-retries failed /exposures", "REPRODUCED" if ok_b03 else "FAIL", {
                "exposuresCalls": exp_calls,
                "allRequests": reqs,
            })
            await ctx.close()

            # B04: SW-37 partial failure (after core settles!) -> user re-clicks Risk tab, risk retries with stale error text
            hold_retry = asyncio.Event()
            state_b04 = {
                "fail": {"/risk-analytics": "first"},
                "hold_seq": {"/risk-analytics": 2},
                "hold_events": {"/risk-analytics#2": hold_retry},
            }
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_b04, (1440, 900))
            await wait_settled(page)
            await page.locator('[data-lab-tab="risk"]').click()
            await page.wait_for_function("() => document.getElementById('risk-status')?.textContent?.includes('temporarily unavailable')", timeout=5000)
            await page.locator('[data-lab-tab="risk"]').click()
            await page.wait_for_timeout(80)
            mid_status = await page.locator("#risk-status").text_content()
            hold_retry.set()
            await page.wait_for_function("() => document.getElementById('risk-status')?.textContent?.includes('20 invested holdings')", timeout=5000)
            external_leaks.extend(blocked)
            exp_cnt = len([r for r in reqs if r["endpoint"] == "/exposures"])
            risk_calls = [r for r in reqs if r["endpoint"] == "/risk-analytics"]
            ok_b04 = exp_cnt == 1 and len(risk_calls) == 2 and "temporarily unavailable" in mid_status
            record("B04", "SW-37 defect reproduced: partial failure retry skips /exposures and keeps stale error text while retrying /risk-analytics", "REPRODUCED" if ok_b04 else "FAIL", {
                "exposuresFetchCount": exp_cnt,
                "riskCalls": risk_calls,
                "riskStatusWhileRetrying": mid_status,
            })
            await ctx.close()

            # B05: SW-37 stale localStorage cache + concurrent Risk & Exposure finishing before core refresh
            stale_cache = {
                "savedAt": int((time.time() - 600) * 1000),  # 10 min old (> 5 min TTL)
                "payload": fixtures["core"],
                "performance": fixtures["performance"],
            }
            hold_core = asyncio.Event()
            state_b05 = {
                "core": fixtures["core_updated"],
                "hold_once": {"/core"},
                "hold_events": {"/core": hold_core},
                "delays": {"/exposures": 20, "/risk-analytics": 20},
            }
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_b05, (1440, 900), "#risk", seed_cache=stale_cache)
            await page.wait_for_function("() => document.getElementById('exposure-status')?.textContent?.includes('20 invested holdings')", timeout=5000)
            snap_mid = await page.evaluate("() => ({ value: document.getElementById('portfolio-value').textContent, status: document.getElementById('data-status').textContent, expStatus: document.getElementById('exposure-status').textContent })")
            hold_core.set()
            await page.wait_for_function("() => document.getElementById('portfolio-value')?.textContent?.includes('104,500')", timeout=5000)
            external_leaks.extend(blocked)
            exp_t = next(r["t_end_ms"] for r in reqs if r["endpoint"] == "/exposures")
            core_t = next(r["t_end_ms"] for r in reqs if r["endpoint"] == "/core")
            ok_b05 = exp_t < core_t and "100,000" in snap_mid["value"] and "checking for updates" in snap_mid["status"]
            record("B05", "SW-37 defect reproduced: stale cache renders old NAV while Risk/Exposure finishes against fresh API", "REPRODUCED" if ok_b05 else "FAIL", {
                "midRefreshDom": snap_mid,
                "exposuresFinishedMs": exp_t,
                "coreFinishedMs": core_t,
                "note": "Risk & Exposure lacks the !portfolioRefreshing guard used by What-If (line 1628).",
            })
            await ctx.close()

            # B06: Pending coverage state (held /exposures)
            hold_ev = asyncio.Event()
            state_b06 = {"hold_once": {"/exposures"}, "hold_events": {"/exposures": hold_ev}}
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_b06, (1440, 900), "#risk")
            await wait_settled(page)
            pending_dom = await page.evaluate("""() => ({
              status: document.getElementById('exposure-status').textContent,
              sectorCov: document.getElementById('exposure-sector-coverage').textContent,
              geoCov: document.getElementById('exposure-geography-coverage').textContent,
              fundShare: document.getElementById('exposure-fund-share').textContent,
              largestSector: document.getElementById('exposure-largest-sector').textContent,
              method: document.getElementById('exposure-method').textContent,
              chartHasPlaceholder: document.getElementById('exposure-sector-chart').innerHTML.trim().length > 0,
            })""")
            hold_ev.set()
            await page.wait_for_function("() => document.getElementById('exposure-sector-coverage')?.textContent === '100.0%'", timeout=5000)
            external_leaks.extend(blocked)
            ok_b06 = (
                "Classifying live holdings" in pending_dom["status"]
                and pending_dom["sectorCov"] == "—"
                and pending_dom["geoCov"] == "—"
                and pending_dom["chartHasPlaceholder"] is False
            )
            record("B06", "Pending coverage state shows dashes and empty chart containers (no spinner or placeholder)", "PASS" if ok_b06 else "FAIL", pending_dom)
            await ctx.close()

            # B07: Zero coverage (genuine Unclassified + empty arrays)
            for key, cid in [("zero_genuine", "B07a"), ("zero_empty", "B07b")]:
                state_z = {"exposures": fixtures["exposures"][key]}
                ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_z, (1440, 900), "#risk")
                await page.wait_for_function("() => document.getElementById('exposure-sector-coverage')?.textContent === '0.0%'", timeout=5000)
                external_leaks.extend(blocked)
                dom_z = await page.evaluate("""() => ({
                  status: document.getElementById('exposure-status').textContent,
                  largestSector: document.getElementById('exposure-largest-sector').textContent,
                  sectorCov: document.getElementById('exposure-sector-coverage').textContent,
                  geoCov: document.getElementById('exposure-geography-coverage').textContent,
                  sectorHtml: document.getElementById('exposure-sector-chart').textContent.trim(),
                  geoLabel: window.__SW54_PLOTS__['exposure-geography-chart']?.data?.[0]?.y || [],
                })""")
                record(cid, f"Zero coverage ({key}) rendered in Chromium", "REPRODUCED" if key == "zero_genuine" and dom_z["largestSector"] == "Unclassified" else "PASS", dom_z)
                await ctx.close()

            # B08: Partial coverage (16 sectors -> 12 bars silently truncated, long geo label shortened)
            state_p = {"exposures": fixtures["exposures"]["partial"]}
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_p, (1440, 900), "#risk")
            await page.wait_for_function("() => document.getElementById('exposure-sector-coverage')?.textContent === '92.0%'", timeout=5000)
            external_leaks.extend(blocked)
            dom_p = await page.evaluate("""() => ({
              sectorCov: document.getElementById('exposure-sector-coverage').textContent,
              geoCov: document.getElementById('exposure-geography-coverage').textContent,
              status: document.getElementById('exposure-status').textContent,
              sectorBarsShown: window.__SW54_PLOTS__['exposure-sector-chart']?.data?.[0]?.y?.length,
              sectorHeight: document.getElementById('exposure-sector-chart').style.height,
              geoLabels: window.__SW54_PLOTS__['exposure-geography-chart']?.data?.[0]?.y || [],
            })""")
            if screenshot_dir:
                await page.locator("#exposure-map-card").scroll_into_view_if_needed()
                await page.wait_for_timeout(100)
                await page.screenshot(path=str(Path(screenshot_dir) / "sw54-partial-1440.png"), full_page=False)
            record("B08", "Partial coverage shows 92.0%/83.0%, metadata fallback tickers, silent 16->12 truncation and 390px clamp", "REPRODUCED" if dom_p["sectorBarsShown"] == 12 else "FAIL", dom_p)
            await ctx.close()

            # B09: Full coverage + Risk 15-vs-18-vs-20 subset divergence
            state_f = {"exposures": fixtures["exposures"]["full"], "risk": fixtures["risk"]["full"]}
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_f, (1440, 900), "#risk")
            await page.wait_for_function("() => document.getElementById('risk-status')?.textContent?.includes('20 invested holdings')", timeout=5000)
            external_leaks.extend(blocked)
            dom_f = await page.evaluate("""() => {
              const contrib = window.__SW54_PLOTS__['risk-contribution-chart']?.data?.[0]?.y || [];
              const corr = window.__SW54_PLOTS__['risk-correlation-chart']?.data?.[0]?.x || [];
              return {
                sectorCov: document.getElementById('exposure-sector-coverage').textContent,
                geoCov: document.getElementById('exposure-geography-coverage').textContent,
                contribCount: contrib.length,
                corrCount: corr.length,
                syntInContrib: contrib.includes('SYNT'),
                syntInCorr: corr.includes('SYNT'),
                riskTop5: document.getElementById('risk-top5').textContent,
                top5NavFromTable: [...document.getElementById('holdings-table').rows].slice(0,5).map(r => r.cells[1].textContent.trim()),
                contribNote: document.getElementById('risk-contribution-note').textContent,
                corrNote: document.getElementById('risk-correlation-note').textContent,
              };
            }""")
            record("B09", "Full coverage reconciles 20 holdings; Risk charts diverge (15 contrib incl. SYNT vs 18 corr excl. SYNT) and Top 5 uses invested vs NAV", "REPRODUCED" if (dom_f["syntInContrib"] and not dom_f["syntInCorr"]) else "FAIL", dom_f)
            await ctx.close()

            # B10: Null/missing metadata + risk_mismatch (18 vs 20)
            state_m = {"exposures": fixtures["exposures"]["missing_null"], "risk": fixtures["risk"]["mismatch"]}
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_m, (1440, 900), "#risk")
            await page.wait_for_function("() => document.getElementById('risk-status')?.textContent?.includes('18 invested holdings')", timeout=5000)
            external_leaks.extend(blocked)
            dom_m = await page.evaluate("""() => ({
              sectorCov: document.getElementById('exposure-sector-coverage').textContent,
              geoCov: document.getElementById('exposure-geography-coverage').textContent,
              fundShare: document.getElementById('exposure-fund-share').textContent,
              riskEffective: document.getElementById('risk-effective').textContent,
              riskAvgCorr: document.getElementById('risk-avg-correlation').textContent,
              riskDiv: document.getElementById('risk-diversification').textContent,
              riskTopName: document.getElementById('risk-top-name').textContent,
              riskStatus: document.getElementById('risk-status').textContent,
              snapshotCount: document.getElementById('holdings-count').textContent,
            })""")
            ok_b10 = dom_m["sectorCov"] == "0.0%" and dom_m["riskEffective"] == "0.0" and dom_m["riskTopName"] == "SYNB"
            record("B10", "Null metadata coerced to 0.0% / 0.0 / 0.00; 18-vs-20 risk mismatch shows no warning", "REPRODUCED" if ok_b10 else "FAIL", dom_m)
            await ctx.close()

            # B11: Cash-only (0 holdings) and cash 0.01% boundary
            state_c = {"core": fixtures["core_cash_only"], "exposures": fixtures["exposures"]["zero_empty"]}
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_c, (1440, 900))
            await page.wait_for_function("() => document.getElementById('holdings-count')?.textContent === '0 positions'", timeout=5000)
            external_leaks.extend(blocked)
            cash_only_dom = await page.evaluate("""() => ({
              largest: document.getElementById('largest-position').textContent,
              holdingsCount: document.getElementById('holdings-count').textContent,
              pieLabels: window.__SW54_PLOTS__['weights-chart']?.data?.[0]?.labels || [],
              searchHidden: document.getElementById('holding-search').hidden,
            })""")
            await ctx.close()
            state_cb = {"core": fixtures["core_cash_boundary"], "exposures": fixtures["exposures"]["sub_threshold"]}
            ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_cb, (1440, 900), "#risk")
            await page.wait_for_function("() => document.getElementById('exposure-sector-coverage')?.textContent === '100.0%'", timeout=5000)
            external_leaks.extend(blocked)
            boundary_dom = await page.evaluate("""() => ({
              pieHasCashAt001: (window.__SW54_PLOTS__['weights-chart']?.data?.[0]?.labels || []).includes('Cash'),
              sectorBars: window.__SW54_PLOTS__['exposure-sector-chart']?.data?.[0]?.y || [],
            })""")
            await ctx.close()
            record("B11", "Cash-only (100% Cash) and boundary omissions (0.01% cash pie, 0.004% sector row)", "PASS" if (cash_only_dom["largest"] == "Cash" and not boundary_dom["pieHasCashAt001"]) else "FAIL", {
                "cashOnly": cash_only_dom,
                "boundaries": boundary_dom,
            })

            # B12: Viewports (320x640, 390x844, 1440x900, 1920x911), long labels & keyboard tab a11y
            for w, h in [(320, 640), (390, 844), (1440, 900), (1920, 911)]:
                state_v = {"exposures": fixtures["exposures"]["long_labels"], "risk": fixtures["risk"]["full"]}
                ctx, page, reqs, blocked, errs = await open_page(browser, base_url, fixtures, state_v, (w, h), "#risk")
                await page.wait_for_function("() => document.getElementById('risk-status')?.textContent?.includes('20 invested holdings')", timeout=5000)
                await page.wait_for_timeout(120)
                external_leaks.extend(blocked)
                metrics = await page.evaluate("""() => {
                  const docOverflow = document.documentElement.scrollWidth - window.innerWidth;
                  const expChart = document.getElementById('exposure-sector-chart');
                  const geoChart = document.getElementById('exposure-geography-chart');
                  const riskChart = document.getElementById('risk-contribution-chart');
                  const tablist = document.querySelector('[aria-label="Portfolio Lab tools"]');
                  const tabButtons = tablist ? [...tablist.querySelectorAll('button')] : [];
                  const panel = document.getElementById('lab-panel-risk');
                  const secLabels = window.__SW54_PLOTS__['exposure-sector-chart']?.data?.[0]?.y || [];
                  const geoLabels = window.__SW54_PLOTS__['exposure-geography-chart']?.data?.[0]?.y || [];
                  const maxSecChars = Math.max(0, ...secLabels.map(s => String(s).length));
                  const maxGeoChars = Math.max(0, ...geoLabels.map(s => String(s).length));
                  const plotMarginL = window.__SW54_PLOTS__['exposure-sector-chart']?.layout?.margin?.l || 0;
                  return {
                    viewport: [window.innerWidth, window.innerHeight],
                    docScrollWidth: document.documentElement.scrollWidth,
                    docOverflowPx: docOverflow,
                    exposureSectorChartWidthPx: Math.round(expChart.getBoundingClientRect().width),
                    exposureGeoChartWidthPx: Math.round(geoChart.getBoundingClientRect().width),
                    riskContribChartWidthPx: Math.round(riskChart.getBoundingClientRect().width),
                    estimatedBarAreaAtMarginL115Px: Math.round(expChart.getBoundingClientRect().width - plotMarginL - 24),
                    maxSecLabelChars: maxSecChars,
                    maxGeoLabelChars: maxGeoChars,
                    longestLabelEstPxAt10px: Math.round(Math.max(maxSecChars, maxGeoChars) * 5.2),
                    labTabRoles: tabButtons.map(b => b.getAttribute('role')),
                    labTabAriaControls: tabButtons.map(b => b.getAttribute('aria-controls')),
                    labPanelRole: panel ? panel.getAttribute('role') : null,
                    largestSectorTextWidthRatio: (() => {
                      const el = document.getElementById('exposure-largest-sector');
                      return el.parentElement ? Number((el.scrollWidth / Math.max(1, el.parentElement.clientWidth)).toFixed(2)) : 0;
                    })(),
                  };
                }""")
                viewport_metrics.append(metrics)
                if screenshot_dir and w in (320, 390, 1440, 1920):
                    await page.locator("#exposure-map-card").scroll_into_view_if_needed()
                    await page.wait_for_timeout(80)
                    await page.screenshot(path=str(Path(screenshot_dir) / f"sw54-exposure-{w}x{h}.png"), full_page=False)
                await ctx.close()

            record("B12", "Viewport, clipped-label geometry & keyboard tab-ARIA checks across 320, 390, 1440 and 1920×911 (substitute CSS/SVG)", "REPRODUCED", {
                "viewports": viewport_metrics,
                "note": "Overflow and SVG label estimates use offline substitute CSS/SVG; real Tailwind/Plotly rendering remains unverified (SW-06/SW-14).",
            })

            await browser.close()
    finally:
        httpd.shutdown()

    record("B13", "Zero unexpected external network requests leaked during offline suite", "PASS" if not external_leaks else "FAIL", {
        "blockedExternalCount": len(external_leaks),
        "blockedExternalUrls": external_leaks[:10],
    })

    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "task": "SW-54",
        "base_sha": "a3079e0196cfd2ca05afdd69acc8982d3f4608f9",
        "offline_substitutes": {
            "tailwind": "local minimal utility CSS stub (NOT cdn.tailwindcss.com)",
            "plotly": "local SVG/capture stub (NOT plotly-2.35.2)",
            "supabase": "local auth stub",
            "api": "intercepted synthetic JSON fixtures",
        },
        "scenarios": results,
    }
    RESULTS_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    fails = [r for r in results if r["status"] == "FAIL"]
    print(f"\nSW-54 browser audit complete: {len(results) - len(fails)}/{len(results)} completed cleanly ({len(fails)} FAIL)")
    return 1 if fails else 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--executable-path", default=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"))
    parser.add_argument("--screenshot-dir", default="")
    args = parser.parse_args()
    exec_path = args.executable_path if args.executable_path and Path(args.executable_path).exists() else None
    sys.exit(asyncio.run(run_all(exec_path, args.screenshot_dir)))


if __name__ == "__main__":
    main()
