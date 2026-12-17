#!/usr/bin/env python3
"""
SW-04 Playwright regression suite: SethiStock Visitor Watchlist & Workspace Action.

Verifies at mobile (390x844) and desktop (1440x900) using local synthetic fixtures only:
1. Public SethiStock replaces the Add to Portfolio admin dead end with a clearly
   labelled visitor action (Watchlist & Workspace) and a single Save button (no duplicate Save).
2. Guest flow: saves/unsaves to browser localStorage, opens visitor panel, live-updates
   when Save is toggled, never triggers Supabase writes or admin navigation.
3. Signed-in non-owner member fixture: owner admin button stays hidden, Save writes only
   to mocked Supabase watchlist fixture, visitor panel shows Account watchlist & Open My Workspace,
   and watchlist errors surface cleanly without leaving the button stuck disabled.
4. Cancel & Escape flow: closing via Cancel button or Escape dismisses the panel cleanly,
   restores focus to #visitor-watchlist-btn, performs zero writes and zero navigation.
5. Ticker switch flow: switching MSFT -> AAPL via search and AAPL -> MSFT via saved chip
   closes any open panel, clears stale status, and syncs Save/panel state to the active ticker.
6. Owner access preservation: mocked owner fixture (sethiway_is_owner=true) keeps
   #owner-portfolio-btn accessible and navigates to sethiportfolio-admin.html?action=buy&ticker=MSFT&source=sethistock,
   while signing out immediately hides owner access again.
7. Missing-Tailwind-CDN native [hidden] fallback: native hidden attributes keep owner/panel
   hidden even when external Tailwind CSS CDN is unavailable.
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
import time
import urllib.parse
from typing import Any

from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw04-visitor-fixtures.json"

ALLOWED_LOCAL_HOSTS = {"127.0.0.1", "localhost"}
MOCKED_EXTERNAL_HOSTS = {
    "sethistock-api.onrender.com",
    "sethimacro.onrender.com",
    "gqqftksplktxfrilltsx.supabase.co",
    "api.web3forms.com",
    "cdn.tailwindcss.com",
    "cdn.plot.ly",
    "cdn.jsdelivr.net",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
}

VIEWPORTS = [
    ("mobile_390", 390, 844),
    ("desktop_1440", 1440, 900),
]

TEST_TAILWIND_CSS = r"""
*, *::before, *::after { box-sizing: border-box; }
[hidden] { display: none !important; }
.hidden { display: none !important; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #111827; background: #f9fafb; }
img, svg { max-width: 100%; height: auto; }
button, a, input { font: inherit; }
.no-underline { text-decoration: none; }
.w-full { width: 100%; }
.max-w-\[1600px\] { max-width: 1600px; }
.max-w-md { max-width: 28rem; }
.max-w-xl { max-width: 36rem; }
.max-w-2xl { max-width: 42rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.min-w-0 { min-width: 0; }
.overflow-hidden { overflow: hidden; }
.overflow-x-auto { overflow-x: auto; }
.px-2 { padding-left: 0.5rem; padding-right: 0.5rem; }
.px-2\.5 { padding-left: 0.625rem; padding-right: 0.625rem; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.py-0\.5 { padding-top: 0.125rem; padding-bottom: 0.125rem; }
.py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; }
.py-1\.5 { padding-top: 0.375rem; padding-bottom: 0.375rem; }
.p-3\.5 { padding: 0.875rem; }
.p-4 { padding: 1rem; }
.p-5 { padding: 1.25rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.pb-6 { padding-bottom: 1.5rem; }
.mt-1 { margin-top: 0.25rem; }
.mt-1\.5 { margin-top: 0.375rem; }
.mt-2\.5 { margin-top: 0.625rem; }
.mt-3 { margin-top: 0.75rem; }
.mb-6 { margin-bottom: 1.5rem; }
.flex { display: flex; }
.inline-flex { display: inline-flex; }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.justify-center { justify-content: center; }
.justify-between { justify-content: space-between; }
.shrink-0 { flex-shrink: 0; }
.gap-1\.5 { gap: 0.375rem; }
.gap-2 { gap: 0.5rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
.gap-8 { gap: 2rem; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr); }
.grid-cols-1 { grid-template-columns: minmax(0, 1fr); }
.grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.grid > * { min-width: 0; }
.w-3 { width: 0.75rem; }
.h-3 { height: 0.75rem; }
.w-4 { width: 1rem; }
.h-4 { height: 1rem; }
.w-5 { width: 1.25rem; }
.h-5 { height: 1.25rem; }
.w-6 { width: 1.5rem; }
.h-6 { height: 1.5rem; }
.rounded-full { border-radius: 9999px; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-2xl { border-radius: 1rem; }
.border { border-width: 1px; border-style: solid; border-color: #e5e7eb; }
.border-b { border-bottom: 1px solid #e5e7eb; }
.border-blue-200 { border-color: #bfdbfe; }
.border-blue-300 { border-color: #93c5fd; }
.border-gray-200 { border-color: #e5e7eb; }
.border-gray-300 { border-color: #d1d5db; }
.border-slate-300 { border-color: #cbd5e1; }
.border-yellow-500 { border-color: #eab308; }
.bg-white { background-color: #ffffff; }
.bg-gray-50 { background-color: #f9fafb; }
.bg-blue-50 { background-color: #eff6ff; }
.bg-blue-50\/70 { background-color: rgba(239, 246, 255, 0.7); }
.bg-blue-100 { background-color: #dbeafe; }
.bg-blue-600 { background-color: #2563eb; }
.bg-slate-100 { background-color: #f1f5f9; }
.p-3 { padding: 0.75rem; }
.space-x-6 > * + * { margin-left: 1.5rem; }
.text-white { color: #ffffff; }
.text-blue-700 { color: #1d4ed8; }
.text-blue-800 { color: #1e40af; }
.text-blue-900 { color: #1e3a8a; }
.text-slate-700 { color: #334155; }
.text-slate-500 { color: #64748b; }
.text-gray-500 { color: #6b7280; }
.text-yellow-600 { color: #ca8a04; }
.text-red-600 { color: #dc2626; }
.text-\[9px\] { font-size: 0.5625rem; line-height: 0.75rem; }
.text-\[10px\] { font-size: 0.625rem; line-height: 0.875rem; }
.text-xs { font-size: 0.75rem; line-height: 1rem; }
.text-sm { font-size: 0.875rem; line-height: 1.25rem; }
.text-3xl { font-size: 1.875rem; line-height: 2.25rem; }
.text-4xl { font-size: 2.25rem; line-height: 2.5rem; }
.text-5xl { font-size: 3rem; line-height: 1; }
.font-light { font-weight: 300; }
.font-bold { font-weight: 700; }
.font-black { font-weight: 900; }
.uppercase { text-transform: uppercase; }
.whitespace-nowrap { white-space: nowrap; }
.tracking-wider { letter-spacing: 0.05em; }
.tracking-widest { letter-spacing: 0.1em; }
.space-y-8 > * + * { margin-top: 2rem; }
.h-\[500px\] { height: 500px; }
@media (min-width: 640px) {
  .sm\:flex { display: flex; }
  .sm\:flex-wrap { flex-wrap: wrap; }
  .sm\:w-auto { width: auto; }
  .sm\:px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
  .sm\:p-6 { padding: 1.5rem; }
  .sm\:gap-3 { gap: 0.75rem; }
  .sm\:text-5xl { font-size: 3rem; line-height: 1; }
  .sm\:text-6xl { font-size: 3.75rem; line-height: 1; }
}
@media (min-width: 768px) {
  .md\:flex { display: flex !important; }
  .md\:flex-row { flex-direction: row; }
  .md\:items-end { align-items: flex-end; }
  .md\:justify-start { justify-content: flex-start; }
  .md\:text-right { text-align: right; }
  .md\:w-auto { width: auto; }
  .md\:px-8 { padding-left: 2rem; padding-right: 2rem; }
  .md\:px-10 { padding-left: 2.5rem; padding-right: 2.5rem; }
  .md\:p-8 { padding: 2rem; }
  .md\:mb-8 { margin-bottom: 2rem; }
  .md\:gap-2 { gap: 0.5rem; }
}
@media (min-width: 1280px) {
  .xl\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .xl\:col-span-2 { grid-column: span 2 / span 2; }
}
"""

TEST_TAILWIND_STUB_JS = (
    "window.tailwind = { config: {} };\n"
    "(function () {\n"
    "  if (document.getElementById('sw04-test-tailwind-stub')) return;\n"
    "  var st = document.createElement('style');\n"
    "  st.id = 'sw04-test-tailwind-stub';\n"
    f"  st.textContent = {json.dumps(TEST_TAILWIND_CSS)};\n"
    "  document.head.appendChild(st);\n"
    "})();\n"
)

# Test-only minimal Plotly stub so SethiStock chart initialization succeeds offline.
TEST_PLOTLY_STUB_JS = """
window.Plotly = {
  react: function (el) {
    var node = typeof el === 'string' ? document.getElementById(el) : el;
    if (node) {
      node.classList.add('js-plotly-plot');
      node.innerHTML = '<svg class="main-svg" width="100%" height="240" viewBox="0 0 400 240"><g class="scatterlayer"><path class="js-line" d="M10 200 L390 40" stroke="#2563eb" fill="none" stroke-width="2"/></g></svg>';
    }
    return Promise.resolve(node);
  },
  newPlot: function (el) { return window.Plotly.react(el); },
  purge: function (el) {
    var node = typeof el === 'string' ? document.getElementById(el) : el;
    if (node) node.innerHTML = '';
  },
  Plots: { resize: function () {} }
};
"""

# Test-only script harness that strips SRI integrity ONLY for the mocked cdn.jsdelivr.net
# supabase.js script tag inside Playwright so unmodified sethiway-members.js executes cleanly
# against synthetic local fixtures without calling real Supabase.
STRIP_SUPABASE_SRI_INIT_JS = """
(() => {
  const origAppend = Element.prototype.append;
  const origAppendChild = Node.prototype.appendChild;
  function maybeStrip(node) {
    if (node && node.tagName === 'SCRIPT' && typeof node.src === 'string' && node.src.includes('supabase-js')) {
      node.removeAttribute('integrity');
      node.removeAttribute('crossorigin');
    }
    return node;
  }
  Element.prototype.append = function (...args) {
    args.forEach(maybeStrip);
    return origAppend.apply(this, args);
  };
  Node.prototype.appendChild = function (node) {
    maybeStrip(node);
    return origAppendChild.call(this, node);
  };
})();
"""


def make_supabase_mock_js(
    user_id: str,
    email: str,
    is_owner: bool,
    initial_watchlist: list[str],
    fail_delete: bool = False,
) -> str:
    """Create a test-only window.supabase mock recording every DB write locally."""
    cfg = json.dumps({
        "user_id": user_id,
        "email": email,
        "is_owner": is_owner,
        "initial_watchlist": initial_watchlist,
        "fail_delete": fail_delete,
    })
    return f"""
(() => {{
  const cfg = {cfg};
  const state = {{
    watchlist: [...cfg.initial_watchlist],
    upserts: [],
    deletes: [],
    rpcCalls: [],
    authCallback: null,
    signedIn: true,
    session: {{
      access_token: 'synthetic-test-token',
      user: {{ id: cfg.user_id, email: cfg.email, is_anonymous: false }}
    }}
  }};
  window.__sw04SupabaseMock = state;
  window.supabase = {{
    createClient: function () {{
      return {{
        auth: {{
          getSession: async function () {{
            return {{ data: {{ session: state.signedIn ? state.session : null }}, error: null }};
          }},
          onAuthStateChange: function (cb) {{
            state.authCallback = cb;
            return {{ data: {{ subscription: {{ unsubscribe: function () {{}} }} }} }};
          }},
          signOut: async function () {{
            state.signedIn = false;
            if (state.authCallback) state.authCallback('SIGNED_OUT', null);
            return {{ error: null }};
          }}
        }},
        rpc: async function (fnName) {{
          state.rpcCalls.push(fnName);
          if (fnName === 'sethiway_is_owner') {{
            return {{ data: state.signedIn ? Boolean(cfg.is_owner) : false, error: null }};
          }}
          if (fnName === 'sethiway_record_member_activity') {{
            return {{ data: null, error: null }};
          }}
          return {{ data: null, error: {{ message: 'Unexpected RPC: ' + fnName }} }};
        }},
        from: function (tableName) {{
          if (tableName !== 'sethiway_member_watchlist') {{
            throw new Error('Unexpected table access in SW-04 fixture: ' + tableName);
          }}
          return {{
            select: function () {{
              const chain = {{
                eq: function () {{ return chain; }},
                order: function () {{ return chain; }},
                then: function (resolve) {{
                  const rows = state.watchlist.map(function (t) {{ return {{ ticker: t }}; }});
                  return Promise.resolve({{ data: rows, error: null }}).then(resolve);
                }}
              }};
              return chain;
            }},
            upsert: async function (row) {{
              state.upserts.push(row);
              const ticker = row && row.ticker;
              if (ticker && !state.watchlist.includes(ticker)) {{
                state.watchlist.push(ticker);
              }}
              return {{ error: null }};
            }},
            delete: function () {{
              let eqCalls = {{}};
              const chain = {{
                eq: function (col, val) {{
                  eqCalls[col] = val;
                  return chain;
                }},
                then: function (resolve) {{
                  if (cfg.fail_delete) {{
                    return Promise.resolve({{ error: {{ message: 'Mock DB delete error' }} }}).then(resolve);
                  }}
                  state.deletes.push(eqCalls);
                  if (eqCalls.ticker) {{
                    state.watchlist = state.watchlist.filter(function (t) {{ return t !== eqCalls.ticker; }});
                  }}
                  return Promise.resolve({{ error: null }}).then(resolve);
                }}
              }};
              return chain;
            }}
          }};
        }}
      }};
    }}
  }};
}})();
"""


class QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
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


def load_fixtures() -> dict[str, Any]:
    with FIXTURES_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def make_route_handler(
    fixtures: dict[str, Any],
    network_log: dict[str, list[str]],
    *,
    supabase_mock_js: str | None = None,
    use_tailwind_stub: bool = True,
    use_plotly_stub: bool = True,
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

        if host in ALLOWED_LOCAL_HOSTS:
            route.continue_()
            return

        if host == "cdn.tailwindcss.com":
            if use_tailwind_stub:
                network_log["mocked_requests"].append(url)
                route.fulfill(status=200, content_type="application/javascript", body=TEST_TAILWIND_STUB_JS)
            else:
                network_log["aborted_cdn_requests"].append(url)
                route.abort()
            return

        if host == "cdn.plot.ly":
            if use_plotly_stub:
                network_log["mocked_requests"].append(url)
                route.fulfill(status=200, content_type="application/javascript", body=TEST_PLOTLY_STUB_JS)
            else:
                network_log["aborted_cdn_requests"].append(url)
                route.abort()
            return

        if host in {"fonts.googleapis.com", "fonts.gstatic.com"}:
            network_log["mocked_requests"].append(url)
            route.fulfill(status=200, content_type="text/css", body="")
            return

        if host == "cdn.jsdelivr.net":
            if supabase_mock_js is not None and "supabase-js" in parsed.path:
                network_log["mocked_requests"].append(url)
                route.fulfill(status=200, content_type="application/javascript", body=supabase_mock_js)
            else:
                network_log["blocked_external_requests"].append(url)
                route.abort()
            return

        if host in MOCKED_EXTERNAL_HOSTS and route.request.method == "OPTIONS":
            network_log["mocked_requests"].append(url)
            route.fulfill(status=204, headers=cors_headers, body="")
            return

        if host == "gqqftksplktxfrilltsx.supabase.co":
            network_log["mocked_requests"].append(url)
            if "/rest/v1/sethistock_public_snapshots" in parsed.path:
                fulfill_json(route, [])
                return
            network_log["unexpected_supabase_requests"].append(url)
            fulfill_json(route, {"error": "Blocked in local fixture test"}, status=403)
            return

        if host == "sethimacro.onrender.com":
            network_log["mocked_requests"].append(url)
            fulfill_json(route, fixtures["pillar_rates"])
            return

        if host == "sethistock-api.onrender.com":
            network_log["mocked_requests"].append(url)
            path = parsed.path
            if path == "/api/runtime/status":
                fulfill_json(route, fixtures["runtime_status"])
            elif path == "/autocomplete":
                fulfill_json(route, fixtures["autocomplete"])
            elif path.startswith("/api/quote/"):
                ticker = urllib.parse.unquote(path.split("/api/quote/", 1)[1]).upper()
                data = fixtures["tickers"].get(ticker, fixtures["tickers"]["MSFT"])["quote"]
                fulfill_json(route, data)
            elif path.startswith("/api/stock/"):
                ticker = urllib.parse.unquote(path.split("/api/stock/", 1)[1]).upper()
                data = fixtures["tickers"].get(ticker, fixtures["tickers"]["MSFT"])["stock"]
                fulfill_json(route, data)
            elif path.startswith("/api/chart/"):
                ticker = urllib.parse.unquote(path.split("/api/chart/", 1)[1]).upper()
                data = fixtures["tickers"].get(ticker, fixtures["tickers"]["MSFT"])["chart"]
                fulfill_json(route, data)
            elif path == "/api/peers":
                fulfill_json(route, fixtures["peers"])
            elif path.startswith("/api/research/"):
                fulfill_json(route, fixtures["research"])
            elif path.startswith("/api/sec/"):
                fulfill_json(route, fixtures["sec_fundamentals"])
            elif path.startswith("/api/telemetry/"):
                fulfill_json(route, {"ok": True})
            else:
                fulfill_json(route, {"ok": True, "mocked_path": path})
            return

        if host == "api.web3forms.com":
            network_log["mocked_requests"].append(url)
            fulfill_json(route, {"success": True})
            return

        network_log["blocked_external_requests"].append(url)
        route.abort()

    return handle_route


def new_network_log() -> dict[str, list[str]]:
    return {
        "mocked_requests": [],
        "aborted_cdn_requests": [],
        "blocked_external_requests": [],
        "unexpected_supabase_requests": [],
        "leaked_production_requests": [],
    }


def search_ticker(page: Page, ticker: str) -> None:
    page.locator("#ticker-input").fill(ticker)
    page.locator("#search-btn").click()
    page.wait_for_function(
        """(expected) => {
            const dash = document.getElementById('dashboard');
            const disp = (document.getElementById('display-ticker')?.textContent || '').trim();
            const btn = document.getElementById('search-btn');
            return dash && !dash.classList.contains('hidden') && disp === expected && btn && !btn.disabled;
        }""",
        arg=ticker,
        timeout=15000,
    )
    page.wait_for_function(
        """() => {
            const bubble = document.getElementById('loading-bubble');
            return !bubble || bubble.classList.contains('hidden');
        }""",
        timeout=5000,
    )
    time.sleep(0.1)


def inspect_action_area(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const watchBtn = document.getElementById('watchlist-btn');
            const visitorBtn = document.getElementById('visitor-watchlist-btn');
            const ownerBtn = document.getElementById('owner-portfolio-btn');
            const panel = document.getElementById('visitor-watchlist-panel');
            const status = document.getElementById('stock-watchlist-status');
            const actionRow = watchBtn ? watchBtn.parentElement : null;
            const actionCard = watchBtn ? watchBtn.closest('.bg-white') : null;
            const saveButtonsInActionRow = actionRow
                ? [...actionRow.querySelectorAll('button')].filter(b => /\\bsave\\b/i.test((b.textContent || '').trim())).length
                : 0;

            const rect = (el) => {
                if (!el) return null;
                const r = el.getBoundingClientRect();
                return {
                    left: Number(r.left.toFixed(2)),
                    right: Number(r.right.toFixed(2)),
                    top: Number(r.top.toFixed(2)),
                    bottom: Number(r.bottom.toFixed(2)),
                    width: Number(r.width.toFixed(2)),
                    height: Number(r.height.toFixed(2))
                };
            };

            const isShown = (el) => {
                if (!el) return false;
                const style = getComputedStyle(el);
                return !el.hidden && style.display !== 'none' && style.visibility !== 'hidden';
            };

            const wRect = rect(watchBtn);
            const vRect = rect(visitorBtn);
            const oRect = rect(ownerBtn);
            const pRect = rect(panel);
            const vw = window.innerWidth;

            return {
                url: window.location.href,
                innerWidth: vw,
                scrollWidth: document.documentElement.scrollWidth,
                horizontalOverflowPx: document.documentElement.scrollWidth - vw,
                actionCardOverflowPx: actionCard ? actionCard.scrollWidth - actionCard.clientWidth : null,
                displayTicker: (document.getElementById('display-ticker')?.textContent || '').trim(),
                saveButtonsInActionRow,
                watchlistBtn: watchBtn ? {
                    text: (watchBtn.textContent || '').trim(),
                    pressed: watchBtn.getAttribute('aria-pressed'),
                    ariaLabel: watchBtn.getAttribute('aria-label'),
                    disabled: watchBtn.disabled,
                    visible: isShown(watchBtn),
                    withinViewport: Boolean(wRect && wRect.left >= 0 && wRect.right <= vw),
                    rect: wRect
                } : null,
                visitorBtn: visitorBtn ? {
                    text: (visitorBtn.textContent || '').trim(),
                    expanded: visitorBtn.getAttribute('aria-expanded'),
                    ariaLabel: visitorBtn.getAttribute('aria-label'),
                    visible: isShown(visitorBtn),
                    withinViewport: Boolean(vRect && vRect.left >= 0 && vRect.right <= vw),
                    rect: vRect
                } : null,
                ownerBtn: ownerBtn ? {
                    text: (ownerBtn.textContent || '').trim(),
                    hiddenAttr: ownerBtn.hidden,
                    display: getComputedStyle(ownerBtn).display,
                    visible: isShown(ownerBtn),
                    withinViewport: Boolean(oRect && oRect.left >= 0 && oRect.right <= vw),
                    rect: oRect
                } : null,
                panel: panel ? {
                    hiddenAttr: panel.hidden,
                    display: getComputedStyle(panel).display,
                    visible: isShown(panel),
                    withinViewport: Boolean(!isShown(panel) || (pRect && pRect.left >= 0 && pRect.right <= vw)),
                    title: (document.getElementById('visitor-panel-title')?.textContent || '').trim(),
                    badge: (document.getElementById('visitor-panel-badge')?.textContent || '').trim(),
                    summary: (document.getElementById('visitor-panel-summary')?.textContent || '').trim(),
                    workspaceLinkText: (document.getElementById('visitor-workspace-link')?.textContent || '').trim(),
                    workspaceLinkHref: document.getElementById('visitor-workspace-link')?.getAttribute('href'),
                    portfolioLinkHref: document.getElementById('visitor-portfolio-link')?.getAttribute('href'),
                    chips: [...document.querySelectorAll('#visitor-panel-chips button')].map(b => (b.textContent || '').trim()),
                    cancelText: (document.getElementById('visitor-panel-cancel')?.textContent || '').trim(),
                    rect: pRect
                } : null,
                statusText: (status?.textContent || '').trim(),
                guestStorage: localStorage.getItem('sethiWatchlist'),
                activeElementId: document.activeElement?.id || null
            };
        }"""
    )


def attach_listeners(page: Page, network_log: dict[str, list[str]], console_errors: list[str], page_errors: list[str]) -> None:
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    def on_req_finished(req: Any) -> None:
        host = urllib.parse.urlparse(req.url).hostname or ""
        if host in MOCKED_EXTERNAL_HOSTS and req.url not in network_log["mocked_requests"]:
            network_log["leaked_production_requests"].append(req.url)

    page.on("requestfinished", on_req_finished)


def run_guest_and_cancel_and_switch(
    playwright: Any,
    base_url: str,
    fixtures: dict[str, Any],
    vp_name: str,
    width: int,
    height: int,
    screenshot_dir: pathlib.Path | None,
) -> dict[str, Any]:
    network_log = new_network_log()
    console_errors: list[str] = []
    page_errors: list[str] = []
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": width, "height": height})
    context.route("**/*", make_route_handler(fixtures, network_log))
    page = context.new_page()
    attach_listeners(page, network_log, console_errors, page_errors)

    try:
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")
        search_ticker(page, "MSFT")
        initial = inspect_action_area(page)

        # 1) Keyboard activation + Cancel button test (zero writes, zero navigation)
        page.locator("#visitor-watchlist-btn").focus()
        page.keyboard.press("Enter")
        time.sleep(0.08)
        after_open_unsaved = inspect_action_area(page)

        page.locator("#visitor-panel-cancel").click()
        time.sleep(0.08)
        after_cancel = inspect_action_area(page)

        # 2) Reopen + Escape key dismissal test (zero writes, zero navigation)
        page.keyboard.press("Enter")
        time.sleep(0.08)
        page.keyboard.press("Escape")
        time.sleep(0.08)
        after_escape = inspect_action_area(page)

        # 3) Guest Save path (#watchlist-btn -> localStorage sethiWatchlist)
        page.locator("#watchlist-btn").click()
        time.sleep(0.08)
        after_save_msft = inspect_action_area(page)

        # 4) Open visitor panel while saved, check live update when toggling Save
        page.locator("#visitor-watchlist-btn").click()
        time.sleep(0.08)
        panel_saved = inspect_action_area(page)
        if screenshot_dir is not None:
            page.screenshot(path=str(screenshot_dir / f"guest_panel_saved_{vp_name}.png"))

        page.locator("#watchlist-btn").click()
        time.sleep(0.08)
        panel_live_unsaved = inspect_action_area(page)

        page.locator("#watchlist-btn").click()
        time.sleep(0.08)
        panel_live_resaved = inspect_action_area(page)

        # 5) Ticker switch MSFT (saved, panel open) -> AAPL (unsaved)
        search_ticker(page, "AAPL")
        after_switch_aapl = inspect_action_area(page)
        page.locator("#visitor-watchlist-btn").click()
        time.sleep(0.08)
        panel_aapl = inspect_action_area(page)

        # 6) Switch back via saved MSFT chip inside visitor panel
        page.locator("#visitor-panel-chips button", has_text="MSFT").click()
        page.wait_for_function(
            "() => (document.getElementById('display-ticker')?.textContent || '').trim() === 'MSFT' && !document.getElementById('search-btn')?.disabled",
            timeout=15000,
        )
        time.sleep(0.15)
        after_chip_switch_msft = inspect_action_area(page)

        checks = {
            "owner_btn_hidden_for_guest": initial["ownerBtn"]["visible"] is False and initial["ownerBtn"]["hiddenAttr"] is True,
            "single_save_button_no_duplicate": initial["saveButtonsInActionRow"] == 1,
            "visitor_btn_visible_and_fits": initial["visitorBtn"]["visible"] is True and initial["visitorBtn"]["withinViewport"] is True,
            "action_card_zero_overflow_initial": initial["actionCardOverflowPx"] <= 0 and (width < 1440 or initial["horizontalOverflowPx"] <= 0),
            "open_panel_focuses_title_and_unsaved_copy": (
                after_open_unsaved["panel"]["visible"] is True
                and after_open_unsaved["visitorBtn"]["expanded"] == "true"
                and after_open_unsaved["activeElementId"] == "visitor-panel-title"
                and after_open_unsaved["panel"]["badge"] == "Browser watchlist"
                and after_open_unsaved["panel"]["title"] == "MSFT · Watchlist & Workspace"
                and "Use ☆ Save above to store MSFT" in after_open_unsaved["panel"]["summary"]
                and after_open_unsaved["panel"]["workspaceLinkHref"] == "account.html"
                and "sethiportfolio-admin" not in (after_open_unsaved["panel"]["portfolioLinkHref"] or "")
                and after_open_unsaved["panel"]["withinViewport"] is True
                and after_open_unsaved["actionCardOverflowPx"] <= 0
                and (width < 1440 or after_open_unsaved["horizontalOverflowPx"] <= 0)
            ),
            "cancel_closes_panel_restores_focus_no_write": (
                after_cancel["panel"]["visible"] is False
                and after_cancel["visitorBtn"]["expanded"] == "false"
                and after_cancel["activeElementId"] == "visitor-watchlist-btn"
                and after_cancel["guestStorage"] is None
                and after_cancel["url"].endswith("/sethistock.html")
            ),
            "escape_closes_panel_restores_focus_no_write": (
                after_escape["panel"]["visible"] is False
                and after_escape["visitorBtn"]["expanded"] == "false"
                and after_escape["activeElementId"] == "visitor-watchlist-btn"
                and after_escape["guestStorage"] is None
            ),
            "guest_save_updates_btn_and_local_storage": (
                after_save_msft["watchlistBtn"]["text"] == "★ Saved"
                and after_save_msft["watchlistBtn"]["pressed"] == "true"
                and after_save_msft["guestStorage"] == '["MSFT"]'
            ),
            "panel_shows_saved_msft_chip_and_fits": (
                panel_saved["panel"]["visible"] is True
                and "MSFT" in panel_saved["panel"]["chips"]
                and "saved in this browser" in panel_saved["panel"]["summary"]
                and panel_saved["panel"]["withinViewport"] is True
                and panel_saved["actionCardOverflowPx"] <= 0
                and (width < 1440 or panel_saved["horizontalOverflowPx"] <= 0)
            ),
            "open_panel_live_updates_on_unsave_and_resave": (
                panel_live_unsaved["watchlistBtn"]["text"] == "☆ Save"
                and "Use ☆ Save above to store MSFT" in panel_live_unsaved["panel"]["summary"]
                and panel_live_unsaved["panel"]["chips"] == []
                and panel_live_resaved["watchlistBtn"]["text"] == "★ Saved"
                and panel_live_resaved["panel"]["chips"] == ["MSFT"]
            ),
            "ticker_switch_closes_panel_and_updates_to_aapl": (
                after_switch_aapl["displayTicker"] == "AAPL"
                and after_switch_aapl["panel"]["visible"] is False
                and after_switch_aapl["visitorBtn"]["expanded"] == "false"
                and after_switch_aapl["watchlistBtn"]["text"] == "☆ Save"
                and after_switch_aapl["watchlistBtn"]["pressed"] == "false"
                and "AAPL" in (after_switch_aapl["watchlistBtn"]["ariaLabel"] or "")
                and after_switch_aapl["statusText"] == ""
            ),
            "panel_after_switch_shows_aapl_not_msft": (
                panel_aapl["panel"]["visible"] is True
                and panel_aapl["panel"]["title"] == "AAPL · Watchlist & Workspace"
                and "Use ☆ Save above to store AAPL" in panel_aapl["panel"]["summary"]
                and "MSFT" not in panel_aapl["panel"]["summary"]
                and panel_aapl["panel"]["chips"] == ["MSFT"]
            ),
            "chip_click_switches_back_to_saved_msft": (
                after_chip_switch_msft["displayTicker"] == "MSFT"
                and after_chip_switch_msft["panel"]["visible"] is False
                and after_chip_switch_msft["watchlistBtn"]["text"] == "★ Saved"
            ),
            "zero_unexpected_supabase_or_production_requests": (
                len(network_log["unexpected_supabase_requests"]) == 0
                and len(network_log["leaked_production_requests"]) == 0
                and len(network_log["blocked_external_requests"]) == 0
            ),
            "zero_console_and_page_errors": len(console_errors) == 0 and len(page_errors) == 0,
        }

        return {
            "scenario": f"guest_cancel_switch_{vp_name}",
            "viewport": {"width": width, "height": height},
            "checks": checks,
            "all_passed": all(checks.values()),
            "console_errors": console_errors,
            "page_errors": page_errors,
        }
    finally:
        context.close()
        browser.close()


def run_signed_in_member_fixture(
    playwright: Any,
    base_url: str,
    fixtures: dict[str, Any],
    vp_name: str,
    width: int,
    height: int,
    screenshot_dir: pathlib.Path | None,
) -> dict[str, Any]:
    member = fixtures["member_fixtures"]["visitor"]
    mock_js = make_supabase_mock_js(
        user_id=member["user_id"],
        email=member["email"],
        is_owner=False,
        initial_watchlist=member["initial_watchlist"],
        fail_delete=False,
    )
    network_log = new_network_log()
    console_errors: list[str] = []
    page_errors: list[str] = []
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": width, "height": height})
    context.add_init_script(STRIP_SUPABASE_SRI_INIT_JS)
    context.add_init_script(
        f"""(() => {{
            localStorage.setItem('sethiway-member-session', JSON.stringify({json.dumps({"access_token": "synthetic-test-token", "user": {"id": member["user_id"], "email": member["email"]}})}));
        }})();"""
    )
    context.route("**/*", make_route_handler(fixtures, network_log, supabase_mock_js=mock_js))
    page = context.new_page()
    attach_listeners(page, network_log, console_errors, page_errors)

    try:
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")
        page.wait_for_function(
            "() => Boolean(window.SethiWayMembers?.session) && (window.__sw04SupabaseMock?.rpcCalls || []).includes('sethiway_is_owner')",
            timeout=10000,
        )
        search_ticker(page, "MSFT")
        before_save = inspect_action_area(page)

        # Save MSFT -> writes to mocked Supabase fixture, NOT guest localStorage
        page.locator("#watchlist-btn").click()
        page.wait_for_function(
            "() => document.getElementById('watchlist-btn')?.textContent?.trim() === '★ Saved'",
            timeout=10000,
        )
        after_save = inspect_action_area(page)

        page.locator("#visitor-watchlist-btn").click()
        time.sleep(0.08)
        panel_open = inspect_action_area(page)
        if screenshot_dir is not None:
            page.screenshot(path=str(screenshot_dir / f"signed_in_panel_{vp_name}.png"))

        mock_state = page.evaluate("() => window.__sw04SupabaseMock")

        # Cancel panel
        page.locator("#visitor-panel-cancel").click()
        time.sleep(0.08)
        after_cancel = inspect_action_area(page)

        # Simulate DB error on delete to verify error status + ticker-switch clear
        page.evaluate(
            """() => {
                window.__origSetTicker = window.SethiWayMembers.setTicker;
                window.SethiWayMembers.setTicker = async () => { throw new Error('Could not update your watchlist. Try again.'); };
            }"""
        )
        page.locator("#watchlist-btn").click()
        time.sleep(0.08)
        after_error = inspect_action_area(page)

        # Switch ticker to AAPL -> stale error message clears cleanly
        page.evaluate("() => { if (window.__origSetTicker) window.SethiWayMembers.setTicker = window.__origSetTicker; }")
        search_ticker(page, "AAPL")
        after_switch = inspect_action_area(page)

        checks = {
            "owner_btn_remains_hidden_for_signed_in_visitor": (
                before_save["ownerBtn"]["visible"] is False
                and before_save["ownerBtn"]["hiddenAttr"] is True
                and "sethiway_is_owner" in mock_state["rpcCalls"]
            ),
            "single_save_button_no_duplicate": before_save["saveButtonsInActionRow"] == 1,
            "signed_in_save_uses_mocked_supabase_not_guest_storage": (
                after_save["watchlistBtn"]["text"] == "★ Saved"
                and after_save["guestStorage"] is None
                and mock_state["upserts"] == [{"ticker": "MSFT"}]
            ),
            "signed_in_panel_shows_account_copy_and_chips": (
                panel_open["panel"]["visible"] is True
                and panel_open["panel"]["badge"] == "Account watchlist"
                and "saved in your account watchlist" in panel_open["panel"]["summary"]
                and panel_open["panel"]["workspaceLinkText"] == "Open My Workspace →"
                and panel_open["panel"]["chips"] == ["NVDA", "MSFT"]
                and panel_open["panel"]["withinViewport"] is True
                and panel_open["actionCardOverflowPx"] <= 0
                and (width < 1440 or panel_open["horizontalOverflowPx"] <= 0)
            ),
            "cancel_closes_signed_in_panel": after_cancel["panel"]["visible"] is False,
            "watchlist_error_displays_and_reenables_btn": (
                "Could not update your watchlist" in after_error["statusText"]
                and after_error["watchlistBtn"]["disabled"] is False
            ),
            "ticker_switch_clears_stale_error": (
                after_switch["displayTicker"] == "AAPL"
                and after_switch["statusText"] == ""
                and after_switch["watchlistBtn"]["text"] == "☆ Save"
            ),
            "zero_unexpected_supabase_or_production_requests": (
                len(network_log["unexpected_supabase_requests"]) == 0
                and len(network_log["leaked_production_requests"]) == 0
                and len(network_log["blocked_external_requests"]) == 0
            ),
            "zero_console_and_page_errors": len(console_errors) == 0 and len(page_errors) == 0,
        }

        return {
            "scenario": f"signed_in_member_{vp_name}",
            "viewport": {"width": width, "height": height},
            "checks": checks,
            "all_passed": all(checks.values()),
            "console_errors": console_errors,
            "page_errors": page_errors,
        }
    finally:
        context.close()
        browser.close()


def run_owner_access_preserved(
    playwright: Any,
    base_url: str,
    fixtures: dict[str, Any],
    vp_name: str,
    width: int,
    height: int,
    screenshot_dir: pathlib.Path | None,
) -> dict[str, Any]:
    owner = fixtures["member_fixtures"]["owner"]
    mock_js = make_supabase_mock_js(
        user_id=owner["user_id"],
        email=owner["email"],
        is_owner=True,
        initial_watchlist=owner["initial_watchlist"],
    )
    network_log = new_network_log()
    console_errors: list[str] = []
    page_errors: list[str] = []
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": width, "height": height})
    context.add_init_script(STRIP_SUPABASE_SRI_INIT_JS)
    context.add_init_script(
        f"""(() => {{
            localStorage.setItem('sethiway-member-session', JSON.stringify({json.dumps({"access_token": "synthetic-owner-token", "user": {"id": owner["user_id"], "email": owner["email"]}})}));
        }})();"""
    )
    context.route("**/*", make_route_handler(fixtures, network_log, supabase_mock_js=mock_js))
    page = context.new_page()
    attach_listeners(page, network_log, console_errors, page_errors)

    try:
        page.goto(f"{base_url}/sethistock.html", wait_until="networkidle")
        page.wait_for_function(
            "() => !document.getElementById('owner-portfolio-btn')?.hidden",
            timeout=10000,
        )
        search_ticker(page, "MSFT")
        owner_state = inspect_action_area(page)
        if screenshot_dir is not None:
            page.screenshot(path=str(screenshot_dir / f"owner_access_{vp_name}.png"))

        # Test sign-out immediately hides owner access again
        page.evaluate(
            """() => {
                if (window.__sw04SupabaseMock?.authCallback) {
                    window.__sw04SupabaseMock.signedIn = false;
                    window.__sw04SupabaseMock.authCallback('SIGNED_OUT', null);
                }
            }"""
        )
        time.sleep(0.1)
        after_signout = inspect_action_area(page)

        # Sign back in as owner and verify #owner-portfolio-btn still routes cleanly to sethiportfolio-admin.html
        page.evaluate(
            """() => {
                if (window.__sw04SupabaseMock?.authCallback) {
                    window.__sw04SupabaseMock.signedIn = true;
                    window.__sw04SupabaseMock.authCallback('SIGNED_IN', window.__sw04SupabaseMock.session);
                }
            }"""
        )
        page.wait_for_function(
            "() => !document.getElementById('owner-portfolio-btn')?.hidden",
            timeout=10000,
        )
        with page.expect_navigation(wait_until="domcontentloaded"):
            page.locator("#owner-portfolio-btn").click()
        admin_url = page.url
        has_admin_login = page.locator("#login-panel").is_visible()

        checks = {
            "owner_btn_visible_and_fits_when_owner": (
                owner_state["ownerBtn"]["visible"] is True
                and owner_state["ownerBtn"]["hiddenAttr"] is False
                and owner_state["ownerBtn"]["withinViewport"] is True
                and owner_state["actionCardOverflowPx"] <= 0
                and (width < 1440 or owner_state["horizontalOverflowPx"] <= 0)
            ),
            "signout_immediately_hides_owner_btn": (
                after_signout["ownerBtn"]["visible"] is False
                and after_signout["ownerBtn"]["hiddenAttr"] is True
            ),
            "owner_btn_navigates_to_sethiportfolio_admin_with_msft": (
                "sethiportfolio-admin.html" in admin_url
                and "action=buy" in admin_url
                and "ticker=MSFT" in admin_url
                and "source=sethistock" in admin_url
                and has_admin_login is True
            ),
            "zero_unexpected_supabase_or_production_requests": (
                len(network_log["unexpected_supabase_requests"]) == 0
                and len(network_log["leaked_production_requests"]) == 0
                and len(network_log["blocked_external_requests"]) == 0
            ),
            "zero_console_and_page_errors": len(console_errors) == 0 and len(page_errors) == 0,
        }

        return {
            "scenario": f"owner_access_{vp_name}",
            "viewport": {"width": width, "height": height},
            "checks": checks,
            "all_passed": all(checks.values()),
            "console_errors": console_errors,
            "page_errors": page_errors,
        }
    finally:
        context.close()
        browser.close()


def run_missing_tailwind_native_hidden(
    playwright: Any,
    base_url: str,
    fixtures: dict[str, Any],
) -> dict[str, Any]:
    """Verify native [hidden] hides #owner-portfolio-btn and #visitor-watchlist-panel without Tailwind CSS."""
    network_log = new_network_log()
    console_errors: list[str] = []
    page_errors: list[str] = []
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 390, "height": 844})
    context.route("**/*", make_route_handler(fixtures, network_log, use_tailwind_stub=False, use_plotly_stub=True))
    page = context.new_page()
    attach_listeners(page, network_log, console_errors, page_errors)

    try:
        page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
        search_ticker(page, "MSFT")
        initial = inspect_action_area(page)
        page.locator("#visitor-watchlist-btn").click()
        time.sleep(0.08)
        opened = inspect_action_area(page)
        page.locator("#visitor-panel-cancel").click()
        time.sleep(0.08)
        closed = inspect_action_area(page)

        checks = {
            "tailwind_cdn_aborted_confirmed": len(network_log["aborted_cdn_requests"]) >= 1,
            "owner_btn_natively_hidden_without_tailwind": (
                initial["ownerBtn"]["hiddenAttr"] is True
                and initial["ownerBtn"]["display"] == "none"
                and initial["ownerBtn"]["visible"] is False
            ),
            "panel_natively_hidden_before_open_and_after_cancel": (
                initial["panel"]["display"] == "none"
                and opened["panel"]["visible"] is True
                and closed["panel"]["display"] == "none"
                and closed["panel"]["visible"] is False
            ),
            "zero_page_errors": len(page_errors) == 0,
        }
        return {
            "scenario": "missing_tailwind_native_hidden_mobile_390",
            "viewport": {"width": 390, "height": 844},
            "checks": checks,
            "all_passed": all(checks.values()),
            "console_errors": console_errors,
            "page_errors": page_errors,
        }
    finally:
        context.close()
        browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SW-04 SethiStock visitor action browser checks.")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    args = parser.parse_args()

    if args.screenshot_dir is not None:
        args.screenshot_dir.mkdir(parents=True, exist_ok=True)

    fixtures = load_fixtures()
    server, base_url = start_local_server()
    results: list[dict[str, Any]] = []

    try:
        with sync_playwright() as playwright:
            for vp_name, width, height in VIEWPORTS:
                results.append(run_guest_and_cancel_and_switch(playwright, base_url, fixtures, vp_name, width, height, args.screenshot_dir))
                results.append(run_signed_in_member_fixture(playwright, base_url, fixtures, vp_name, width, height, args.screenshot_dir))
                results.append(run_owner_access_preserved(playwright, base_url, fixtures, vp_name, width, height, args.screenshot_dir))
            results.append(run_missing_tailwind_native_hidden(playwright, base_url, fixtures))
    finally:
        server.shutdown()
        server.server_close()

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    overall_ok = True
    for r in results:
        status = "PASS" if r["all_passed"] else "FAIL"
        print(f"[{status}] {r['scenario']} ({r['viewport']['width']}x{r['viewport']['height']})")
        for k, v in r["checks"].items():
            if not v:
                overall_ok = False
                print(f"  [FAIL] {k}")
        if r["console_errors"] or r["page_errors"]:
            print(f"  console_errors={r['console_errors']}, page_errors={r['page_errors']}")

    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
