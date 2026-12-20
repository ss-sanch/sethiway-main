#!/usr/bin/env python3
"""
SW-18 Playwright Chromium Suite: SethiStock visitor ID storage guards.

Tests synthetic MSFT -> AAPL on mobile (390x844) and desktop (1440x900) with all
external traffic intercepted locally across five storage modes:
1. getter_denied: window.localStorage getter throws SecurityError
2. reads_and_writes_denied: localStorage.getItem & setItem throw SecurityError
3. read_only_denied: localStorage.getItem throws SecurityError, setItem allowed
4. write_only_denied: localStorage.getItem returns null, setItem throws QuotaExceededError
5. normal_storage: normal localStorage persists and reuses sethiway_visitor_id
"""

from __future__ import annotations

import asyncio
import json
import pathlib
import sys
import urllib.parse
from typing import Any

from playwright.async_api import Page, Route, async_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tests"))

import test_sw12_preview_integration as sw12  # noqa: E402

VIEWPORTS = [
    ("mobile_390", 390, 844),
    ("desktop_1440", 1440, 900),
]

STORAGE_MODES = [
    "getter_denied",
    "reads_and_writes_denied",
    "read_only_denied",
    "write_only_denied",
    "normal_storage",
]


def make_storage_init_script(mode: str) -> str:
    return f"""
(() => {{
  const mode = {json.dumps(mode)};
  const telemetry = {{
    lsGetCalls: [],
    lsSetCalls: [],
    ssGetCalls: [],
    ssSetCalls: [],
    cookieWrites: [],
    idbCalls: 0,
  }};
  window.__sw18StorageAudit = telemetry;

  const nativeLS = (() => {{
    try {{ return window.localStorage; }} catch {{ return null; }}
  }})();
  const nativeSS = (() => {{
    try {{ return window.sessionStorage; }} catch {{ return null; }}
  }})();

  const origCookieDesc = Object.getOwnPropertyDescriptor(Document.prototype, 'cookie')
    || Object.getOwnPropertyDescriptor(HTMLDocument.prototype, 'cookie');
  if (origCookieDesc && origCookieDesc.configurable) {{
    Object.defineProperty(document, 'cookie', {{
      configurable: true,
      get() {{ return origCookieDesc.get ? origCookieDesc.get.call(document) : ''; }},
      set(val) {{
        telemetry.cookieWrites.push(String(val));
        if (origCookieDesc.set) origCookieDesc.set.call(document, val);
      }},
    }});
  }}

  if (nativeSS) {{
    const origSSGet = nativeSS.getItem.bind(nativeSS);
    const origSSSet = nativeSS.setItem.bind(nativeSS);
    Object.defineProperty(nativeSS, 'getItem', {{
      configurable: true,
      value(k) {{ telemetry.ssGetCalls.push(String(k)); return origSSGet(k); }},
    }});
    Object.defineProperty(nativeSS, 'setItem', {{
      configurable: true,
      value(k, v) {{ telemetry.ssSetCalls.push([String(k), String(v)]); return origSSSet(k, v); }},
    }});
  }}

  if ('indexedDB' in window) {{
    const origIdbOpen = window.indexedDB?.open?.bind(window.indexedDB);
    if (typeof origIdbOpen === 'function') {{
      window.indexedDB.open = (...args) => {{
        telemetry.idbCalls += 1;
        return origIdbOpen(...args);
      }};
    }}
  }}

  if (mode === 'getter_denied') {{
    Object.defineProperty(window, 'localStorage', {{
      configurable: true,
      get() {{
        telemetry.lsGetCalls.push('<getter>');
        throw new DOMException('Blocked by privacy policy', 'SecurityError');
      }},
    }});
    return;
  }}

  if (!nativeLS) return;

  const origGet = Storage.prototype.getItem;
  const origSet = Storage.prototype.setItem;

  const fakeLS = {{
    getItem(key) {{
      const k = String(key);
      telemetry.lsGetCalls.push(k);
      if (mode === 'reads_and_writes_denied' || mode === 'read_only_denied') {{
        throw new DOMException('localStorage read denied', 'SecurityError');
      }}
      if (mode === 'write_only_denied') {{
        return null;
      }}
      return origGet.call(nativeLS, k);
    }},
    setItem(key, value) {{
      const k = String(key);
      const v = String(value);
      telemetry.lsSetCalls.push([k, v]);
      if (mode === 'reads_and_writes_denied') {{
        throw new DOMException('localStorage write denied', 'SecurityError');
      }}
      if (mode === 'write_only_denied') {{
        throw new DOMException('Quota exceeded', 'QuotaExceededError');
      }}
      return origSet.call(nativeLS, k, v);
    }},
    removeItem(key) {{
      if (mode === 'reads_and_writes_denied') {{
        throw new DOMException('localStorage remove denied', 'SecurityError');
      }}
      return Storage.prototype.removeItem.call(nativeLS, String(key));
    }},
    clear() {{
      if (mode === 'reads_and_writes_denied') {{
        throw new DOMException('localStorage clear denied', 'SecurityError');
      }}
      return Storage.prototype.clear.call(nativeLS);
    }},
    key(i) {{
      if (mode === 'reads_and_writes_denied' || mode === 'read_only_denied') {{
        throw new DOMException('localStorage key denied', 'SecurityError');
      }}
      return Storage.prototype.key.call(nativeLS, i);
    }},
    get length() {{
      if (mode === 'reads_and_writes_denied' || mode === 'read_only_denied') {{
        throw new DOMException('localStorage length denied', 'SecurityError');
      }}
      return nativeLS.length;
    }},
  }};

  Object.defineProperty(window, 'localStorage', {{
    configurable: true,
    get() {{ return fakeLS; }},
  }});
}})();
"""


async def install_sw18_routes(
    context: Any,
    fixtures: dict[str, Any],
    state: dict[str, Any],
) -> None:
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }
    supabase_js = sw12.make_supabase_stub_js(signed_in=False, is_owner=False)

    async def fulfill_json(route: Route, body: Any, status: int = 200) -> None:
        await route.fulfill(
            status=status,
            content_type="application/json",
            headers=cors_headers,
            body=json.dumps(body),
        )

    async def handle_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""
        path = parsed.path

        if host in sw12.ALLOWED_LOCAL_HOSTS:
            await route.continue_()
            return

        if host not in sw12.MOCKED_EXTERNAL_HOSTS:
            state["unexpected_external"].append(url)
            await route.abort()
            return

        if route.request.method == "OPTIONS":
            await route.fulfill(status=204, headers=cors_headers, body="")
            return

        if host == "cdn.tailwindcss.com":
            await route.fulfill(status=200, content_type="application/javascript", body=sw12.TEST_TAILWIND_JS)
            return
        if host == "cdn.plot.ly":
            await route.fulfill(status=200, content_type="application/javascript", body=sw12.TEST_PLOTLY_JS)
            return
        if host == "cdn.jsdelivr.net":
            await route.fulfill(status=200, content_type="application/javascript", body=supabase_js)
            return
        if host in {"fonts.googleapis.com", "fonts.gstatic.com"}:
            await route.fulfill(status=200, content_type="text/css", body="")
            return
        if host == "gqqftksplktxfrilltsx.supabase.co":
            await fulfill_json(route, [])
            return
        if host == "sethimacro.onrender.com":
            await fulfill_json(route, fixtures["sw05"]["pillar_rates"])
            return
        if host == "api.web3forms.com":
            await fulfill_json(route, {"success": True})
            return

        if host == "sethistock-api.onrender.com":
            if path == "/api/runtime/status":
                await fulfill_json(route, fixtures["sw02"]["runtime_status"])
                return
            if path.startswith("/api/quote/"):
                sym = urllib.parse.unquote(path.split("/api/quote/", 1)[1]).strip().upper()
                state["quote_calls"].append(sym)
                payload = fixtures["sw02"]["quotes"].get(sym)
                await fulfill_json(route, payload or {"error": f"Unknown {sym}"}, status=200 if payload else 404)
                return
            if path.startswith("/api/stock/"):
                sym = urllib.parse.unquote(path.split("/api/stock/", 1)[1]).strip().upper()
                state["stock_calls"].append(sym)
                payload = fixtures["sw02"]["stocks"].get(sym)
                await fulfill_json(route, payload or {"error": f"Unknown {sym}"}, status=200 if payload else 404)
                return
            if path.startswith("/api/chart/"):
                sym = urllib.parse.unquote(path.split("/api/chart/", 1)[1]).strip().upper()
                qs = urllib.parse.parse_qs(parsed.query)
                period = (qs.get("period") or ["1y"])[0]
                interval = (qs.get("interval") or ["1d"])[0]
                payload = fixtures["sw02"]["charts"].get(f"{sym}|{period}|{interval}") or fixtures["sw02"]["charts"].get(f"{sym}|1y|1d")
                await fulfill_json(route, payload or {"dates": [], "opens": [], "highs": [], "lows": [], "closes": []})
                return
            if path == "/api/peers":
                qs = urllib.parse.parse_qs(parsed.query)
                tickers = (qs.get("tickers") or [""])[0].upper()
                key = "AAPL" if "MSFT" in tickers else "MSFT"
                await fulfill_json(route, fixtures["sw02"]["peers"].get(key, {"results": []}))
                return
            if path.startswith("/api/research/"):
                await fulfill_json(route, fixtures["sw02"]["research"])
                return
            if path.startswith("/api/sec/"):
                await fulfill_json(route, fixtures["sw02"]["sec_fundamentals"])
                return
            if path.startswith("/api/telemetry/"):
                body = json.loads(route.request.post_data or "{}")
                state["telemetry_calls"].append({"path": path, "body": body})
                await fulfill_json(route, {"ok": True})
                return
            await fulfill_json(route, {"ok": True})
            return

    await context.route("**/*", handle_route)


async def wait_for_ticker_ready(page: Page, ticker: str) -> dict[str, Any]:
    await page.wait_for_function(
        """(sym) => {
            const label = document.getElementById('display-ticker')?.textContent?.trim()?.toUpperCase();
            const price = document.getElementById('display-price')?.textContent?.trim() || '';
            const chartSvg = document.querySelector('#price-chart svg');
            const btn = document.getElementById('search-btn');
            return label === sym && price.includes('$') && Boolean(chartSvg) && btn?.getAttribute('aria-busy') !== 'true';
        }""",
        arg=ticker,
        timeout=15000,
    )
    return await page.evaluate(
        """() => ({
            ticker: document.getElementById('display-ticker')?.textContent?.trim(),
            price: document.getElementById('display-price')?.textContent?.trim(),
            svgShapes: document.querySelectorAll('#price-chart svg path, #price-chart svg rect, #price-chart svg line, #price-chart svg polyline').length,
            overflowPx: document.documentElement.scrollWidth - window.innerWidth,
        })"""
    )


async def run_case(
    browser: Any,
    base_url: str,
    fixtures: dict[str, Any],
    vp_name: str,
    width: int,
    height: int,
    mode: str,
) -> dict[str, Any]:
    state: dict[str, Any] = {
        "unexpected_external": [],
        "quote_calls": [],
        "stock_calls": [],
        "telemetry_calls": [],
        "console_errors": [],
        "page_errors": [],
    }
    context = await browser.new_context(viewport={"width": width, "height": height})
    try:
        await context.add_init_script(sw12.STRIP_SUPABASE_SRI_INIT_JS)
        await context.add_init_script(make_storage_init_script(mode))
        await install_sw18_routes(context, fixtures, state)
        page = await context.new_page()
        page.on("pageerror", lambda exc: state["page_errors"].append(f"{type(exc).__name__}: {exc}"))
        page.on(
            "console",
            lambda msg: state["console_errors"].append(msg.text) if msg.type == "error" else None,
        )

        # 1. Load MSFT and wait past the 1-second page_view telemetry delay.
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        msft = await wait_for_ticker_ready(page, "MSFT")
        await page.wait_for_timeout(1350)

        # 2. Switch to AAPL via keyboard Enter on the search form.
        search_input = page.locator("#ticker-input")
        await search_input.click()
        await search_input.fill("AAPL")
        await search_input.press("Enter")
        aapl = await wait_for_ticker_ready(page, "AAPL")
        await page.wait_for_timeout(350)

        audit = await page.evaluate("() => window.__sw18StorageAudit")
        errors: list[str] = []

        if state["unexpected_external"]:
            errors.append(f"unexpected external requests: {state['unexpected_external']}")
        if state["page_errors"]:
            errors.append(f"page errors: {state['page_errors']}")
        if state["console_errors"]:
            errors.append(f"console errors: {state['console_errors']}")
        if msft["svgShapes"] < 1 or aapl["svgShapes"] < 1:
            errors.append(f"chart did not render shapes: msft={msft}, aapl={aapl}")
        if audit["ssSetCalls"]:
            errors.append(f"unexpected sessionStorage writes: {audit['ssSetCalls']}")
        if audit["cookieWrites"]:
            errors.append(f"unexpected cookie writes: {audit['cookieWrites']}")
        if audit["idbCalls"]:
            errors.append(f"unexpected indexedDB access: {audit['idbCalls']}")

        if mode == "normal_storage":
            stored_id = await page.evaluate("() => window.localStorage.getItem('sethiway_visitor_id')")
            if not stored_id:
                errors.append("normal_storage did not persist sethiway_visitor_id")
            load_calls = [c for c in state["telemetry_calls"] if c["path"] == "/api/telemetry/sethistock-load"]
            view_calls = [c for c in state["telemetry_calls"] if c["path"] == "/api/telemetry/log"]
            if len(load_calls) < 2:
                errors.append(f"expected >=2 load telemetry calls (MSFT + AAPL), got {load_calls}")
            if len(view_calls) != 1:
                errors.append(f"expected 1 page_view telemetry call, got {view_calls}")
            all_ids = {c["body"].get("visitor_id") for c in state["telemetry_calls"]}
            if all_ids != {stored_id}:
                errors.append(f"telemetry visitor_ids {all_ids} did not match stored {stored_id}")

            # Verify reload reuses the exact same visitor ID.
            state["telemetry_calls"].clear()
            await page.reload(wait_until="domcontentloaded")
            await wait_for_ticker_ready(page, "MSFT")
            await page.wait_for_timeout(1350)
            reloaded_id = await page.evaluate("() => window.localStorage.getItem('sethiway_visitor_id')")
            reloaded_ids = {c["body"].get("visitor_id") for c in state["telemetry_calls"]}
            if reloaded_id != stored_id or reloaded_ids != {stored_id}:
                errors.append(f"reload changed visitor ID: {stored_id} -> {reloaded_id}, calls={reloaded_ids}")
        else:
            if state["telemetry_calls"]:
                errors.append(f"expected 0 telemetry calls when storage denied, got {state['telemetry_calls']}")
            if mode == "read_only_denied":
                visitor_writes = [c for c in audit["lsSetCalls"] if c[0] == "sethiway_visitor_id"]
                if visitor_writes:
                    errors.append(f"read_only_denied must not write sethiway_visitor_id: {visitor_writes}")

        return {
            "viewport": vp_name,
            "mode": mode,
            "ok": len(errors) == 0,
            "errors": errors,
            "msft": msft,
            "aapl": aapl,
            "telemetry_count": len(state["telemetry_calls"]),
            "ls_get_count": len(audit["lsGetCalls"]),
            "ls_set_keys": [c[0] for c in audit["lsSetCalls"]],
            "unexpected_external": state["unexpected_external"],
        }
    finally:
        await context.close()


async def main() -> int:
    fixtures = sw12.load_fixtures()
    server, base_url = sw12.start_local_server()
    results: list[dict[str, Any]] = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            try:
                for vp_name, width, height in VIEWPORTS:
                    for mode in STORAGE_MODES:
                        res = await run_case(browser, base_url, fixtures, vp_name, width, height, mode)
                        results.append(res)
                        status = "PASS" if res["ok"] else "FAIL"
                        print(
                            f"[{status}] {vp_name} {mode} | "
                            f"telemetry={res['telemetry_count']} | "
                            f"ls_sets={res['ls_set_keys']} | "
                            f"msft={res['msft']['ticker']}/{res['msft']['price']} | "
                            f"aapl={res['aapl']['ticker']}/{res['aapl']['price']}"
                        )
                        if res["errors"]:
                            for err in res["errors"]:
                                print(f"   -> {err}")
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()

    passed = sum(1 for r in results if r["ok"])
    print(f"SW-18 Playwright summary: {passed} / {len(results)} PASS")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
