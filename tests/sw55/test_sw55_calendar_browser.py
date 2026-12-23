#!/usr/bin/env python3
"""Offline Playwright reproduction and verification suite for SW-55 (Global Macro Calendar).

Intercepts external CDN/API requests locally so no live traffic is sent.
Uses minimal Tailwind/Plotly stubs only for unrelated page chrome; the calendar
itself uses real scoped CSS rules in sethimacro.html after the fix.

Usage:
  python3 tests/sw55/test_sw55_calendar_browser.py --mode baseline [--executable-path /usr/bin/google-chrome]
  python3 tests/sw55/test_sw55_calendar_browser.py --mode verify [--executable-path /usr/bin/google-chrome] [--json-out PATH]
"""

import argparse
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures.json"

MINIMAL_TAILWIND_STUB = """
/* Minimal substitute utility styles for unrelated page chrome (NOT real Tailwind). */
body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f9fafb; color: #111827; }
.hidden { display: none !important; }
.flex { display: flex; }
.flex-col { flex-direction: column; }
.flex-shrink-0 { flex-shrink: 0; }
.items-center { align-items: center; }
.justify-center { justify-content: center; }
.justify-start { justify-content: flex-start; }
.justify-end { justify-content: flex-end; }
.relative { position: relative; }
.absolute { position: absolute; }
.w-full { width: 100%; }
.h-52 { height: 13rem; }
.h-16 { height: 4rem; }
.w-16 { width: 4rem; }
.h-8 { height: 2rem; }
.w-auto { width: auto; }
.h-6 { height: 1.5rem; }
.w-1\\.5 { width: 0.375rem; }
.h-1\\.5 { height: 0.375rem; }
.h-3 { height: 0.75rem; }
.h-10 { height: 2.5rem; }
.w-0\\.5 { width: 0.125rem; }
.w-\\[50vw\\] { width: 50vw; }
.w-\\[200vw\\] { width: 200vw; }
.right-\\[50\\%\\] { right: 50%; }
.left-\\[50\\%\\] { left: 50%; }
.pr-16 { padding-right: 4rem; }
.pl-16 { padding-left: 4rem; }
.py-8 { padding-top: 2rem; padding-bottom: 2rem; }
.py-4 { padding-top: 1rem; padding-bottom: 1rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.mb-8 { margin-bottom: 2rem; }
.mt-6 { margin-top: 1.5rem; }
.top-3\\.5 { top: 0.875rem; }
.top-3 { top: 0.75rem; }
.top-12 { top: 3rem; }
.bottom-3 { bottom: 0.75rem; }
.bottom-12 { bottom: 3rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.max-w-\\[1400px\\] { max-width: 1400px; }
.overflow-hidden { overflow: hidden; }
.bg-white { background: #ffffff; }
.bg-blue-200 { background: #bfdbfe; }
.bg-blue-600 { background: #2563eb; }
.bg-gray-300 { background: #d1d5db; }
.text-white { color: #ffffff; }
.text-gray-400 { color: #9ca3af; }
.text-center { text-align: center; }
.rounded-full { border-radius: 9999px; }
.rounded-xl { border-radius: 0.75rem; }
.border { border: 1px solid #e5e7eb; }
.border-4 { border: 4px solid #ffffff; }
.border-y { border-top: 1px solid #e5e7eb; border-bottom: 1px solid #e5e7eb; }
.z-0 { z-index: 0; }
.z-10 { z-index: 10; }
.z-20 { z-index: 20; }
.block { display: block; }
.space-x-2 > * + * { margin-left: 0.5rem; }
.opacity-50 { opacity: 0.5; }
.opacity-100 { opacity: 1; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }
/* Neutralise full-page opacity during fixture check so calendar is interactive. */
#global-loader { display: none !important; }
"""

PLOTLY_STUB = """
window.Plotly = {
  newPlot: function() { return Promise.resolve(); },
  react: function() { return Promise.resolve(); },
  Plots: { resize: function() {} }
};
"""

SUPABASE_STUB = """
window.supabase = {
  createClient: function() {
    return {
      auth: {
        getSession: function() { return Promise.resolve({ data: { session: null }, error: null }); },
        onAuthStateChange: function() { return { data: { subscription: { unsubscribe: function() {} } } }; }
      }
    };
  }
};
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_static_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def make_clock_init_script(iso_local_str: str):
    """Freeze Date() to a deterministic local timestamp without touching timers."""
    return f"""
    (() => {{
      const __fixedMs = new Date({json.dumps(iso_local_str)}).getTime();
      const __OrigDate = Date;
      class FixedDate extends __OrigDate {{
        constructor(...args) {{
          if (args.length === 0) super(__fixedMs);
          else super(...args);
        }}
        static now() {{ return __fixedMs; }}
      }}
      Object.getOwnPropertyNames(__OrigDate).forEach((k) => {{
        if (!(k in FixedDate)) {{
          try {{ Object.defineProperty(FixedDate, k, Object.getOwnPropertyDescriptor(__OrigDate, k)); }} catch (_) {{}}
        }}
      }});
      window.Date = FixedDate;
    }})();
    """


def attach_routes(page, fixtures, cal_payload, mode="normal"):
    def handle_route(route):
        url = route.request.url
        parsed = urlparse(url)
        host = parsed.hostname or ""

        if host in ("127.0.0.1", "localhost"):
            route.continue_()
            return

        if "cdn.tailwindcss.com" in host:
            # Serve empty JS that injects minimal CSS once.
            js = f"""
            if (!document.getElementById('tw-stub-css')) {{
              const s = document.createElement('style');
              s.id = 'tw-stub-css';
              s.textContent = {json.dumps(MINIMAL_TAILWIND_STUB)};
              document.head.appendChild(s);
            }}
            """
            route.fulfill(status=200, content_type="application/javascript", body=js)
            return

        if "cdn.plot.ly" in host:
            route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB)
            return

        if "cdn.jsdelivr.net" in host:
            route.fulfill(status=200, content_type="application/javascript", body=SUPABASE_STUB)
            return

        if "gqqftksplktxfrilltsx.supabase.co" in host:
            if mode == "snapshot_cal":
                rows = [
                    {
                        "snapshot_key": "calendar-timeline",
                        "payload": cal_payload,
                        "generated_at": "2026-12-20T12:00:00Z",
                        "ttl_seconds": 3600,
                        "source_status": "ok",
                        "updated_at": "2026-12-20T12:00:00Z",
                    }
                ]
                route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))
            else:
                route.fulfill(status=200, content_type="application/json", body="[]")
            return

        if "sethimacro.sethiway.com" in host:
            path = parsed.path.rstrip("/")
            if path.endswith("/calendar-timeline"):
                if mode == "cal_error":
                    route.fulfill(status=503, content_type="application/json", body='{"error":"offline"}')
                else:
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(cal_payload))
            elif path.endswith("/macro-ai"):
                route.fulfill(status=200, content_type="application/json", body="{}")
            else:
                route.fulfill(status=200, content_type="application/json", body="{}")
            return

        route.fulfill(status=204, body="")

    page.route("**/*", handle_route)


def open_page(browser, base_url, fixtures, cal_payload, width, height, timezone_id="Europe/London", clock_iso=None, mode="normal", reduced_motion="reduce"):
    ctx = browser.new_context(
        viewport={"width": width, "height": height},
        timezone_id=timezone_id,
        reduced_motion=reduced_motion,
    )
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)

    clock_str = clock_iso or fixtures["fixedClockLocal"]
    page.add_init_script(make_clock_init_script(clock_str))
    attach_routes(page, fixtures, cal_payload, mode=mode)
    page.goto(f"{base_url}/sethimacro.html", wait_until="domcontentloaded")
    # Wait for calendar rendering (either patched or baseline).
    page.wait_for_function(
        """() => {
          const vp = document.getElementById('macro-calendar-viewport');
          const past = document.getElementById('timeline-past');
          const fut = document.getElementById('timeline-future');
          if (vp && vp.dataset.rendered === 'true') return true;
          if (!vp && past && fut && (past.children.length > 0 || fut.children.length > 0)) return true;
          return false;
        }""",
        timeout=8000,
    )
    return ctx, page, errors


def open_page_allow_empty(browser, base_url, fixtures, cal_payload, width, height, timezone_id="Europe/London", clock_iso=None, mode="normal"):
    ctx = browser.new_context(
        viewport={"width": width, "height": height},
        timezone_id=timezone_id,
        reduced_motion="reduce",
    )
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    clock_str = clock_iso or fixtures["fixedClockLocal"]
    page.add_init_script(make_clock_init_script(clock_str))
    attach_routes(page, fixtures, cal_payload, mode=mode)
    page.goto(f"{base_url}/sethimacro.html", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    return ctx, page, errors


def measure_baseline(browser, base_url, fixtures):
    results = {"mode": "baseline", "scenarios": {}}

    # 1. Sparse events positioning ratio at 1440x900
    ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["sparse"], 1440, 900, "Europe/London")
    sparse_info = page.evaluate("""() => {
      const todayEl = Array.from(document.querySelectorAll('span')).find(s => s.textContent.trim() === 'TODAY')?.parentElement;
      const todayRect = todayEl.getBoundingClientRect();
      const todayX = todayRect.left + todayRect.width / 2;
      const readNodes = (sel) => Array.from(document.querySelectorAll(sel + ' > div')).map(el => {
        const r = el.getBoundingClientRect();
        return { text: el.textContent.replace(/\\s+/g, ' ').trim(), centerX: r.left + r.width / 2, dx: (r.left + r.width / 2) - todayX };
      });
      return { todayX, past: readNodes('#timeline-past'), future: readNodes('#timeline-future') };
    }""")
    past_dx = sorted([abs(n["dx"]) for n in sparse_info["past"]])
    fut_dx = sorted([abs(n["dx"]) for n in sparse_info["future"]])
    past_ratio = round(past_dx[-1] / past_dx[0], 2) if len(past_dx) >= 2 and past_dx[0] else None
    fut_ratio = round(fut_dx[-1] / fut_dx[0], 2) if len(fut_dx) >= 2 and fut_dx[0] else None
    has_2027_label = any("2027" in n["text"] for n in sparse_info["future"])
    results["scenarios"]["sparse"] = {
        "past_dx": past_dx,
        "future_dx": fut_dx,
        "past_ratio_actual": past_ratio,
        "past_ratio_expected": 7.0,
        "future_ratio_actual": fut_ratio,
        "future_ratio_expected": 10.5,
        "shows_year_2027": has_2027_label,
        "errors": errs,
    }
    ctx.close()

    # 2. Both edges clipping at 320, 390, 1440, 1920
    edge_results = {}
    for w, h in [(320, 568), (390, 844), (1440, 900), (1920, 911)]:
        ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["bothEdges"], w, h, "Europe/London")
        info = page.evaluate("""() => {
          const past = document.getElementById('timeline-past');
          const container = past.closest('.overflow-hidden');
          const cRect = container.getBoundingClientRect();
          const nodes = Array.from(document.querySelectorAll('#timeline-past > div, #timeline-future > div'));
          let fullyVisible = 0, clipped = 0;
          nodes.forEach(n => {
            const card = n.querySelector('.rounded-xl') || n;
            const r = card.getBoundingClientRect();
            if (r.left >= cRect.left - 1 && r.right <= cRect.right + 1) fullyVisible++;
            else clipped++;
          });
          const style = getComputedStyle(container);
          return {
            total: nodes.length,
            fullyVisible,
            clipped,
            overflowX: style.overflowX,
            hasTodayButton: !!document.getElementById('macro-calendar-today-btn'),
            hasOverflowIndicator: !!document.getElementById('macro-calendar-status'),
            pageOverflowPx: document.documentElement.scrollWidth - window.innerWidth,
          };
        }""")
        edge_results[f"{w}x{h}"] = info
        ctx.close()
    results["scenarios"]["bothEdges"] = edge_results

    # 3. Year rollover, wrong buckets, duplicate, invalid date, XSS
    ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["yearRolloverAndBuckets"], 1440, 900, "Europe/London")
    yr_info = page.evaluate("""() => {
      const todayEl = Array.from(document.querySelectorAll('span')).find(s => s.textContent.trim() === 'TODAY')?.parentElement;
      const todayX = todayEl.getBoundingClientRect().left + todayEl.getBoundingClientRect().width / 2;
      const all = Array.from(document.querySelectorAll('#timeline-past > div, #timeline-future > div')).map(el => ({
        parent: el.parentElement.id,
        text: el.textContent.replace(/\\s+/g, ' ').trim(),
        dx: (el.getBoundingClientRect().left + el.getBoundingClientRect().width / 2) - todayX,
        hasImgTag: !!el.querySelector('img'),
      }));
      return {
        nodeCount: all.length,
        xssExecuted: !!window.__xss,
        injectedImgTags: all.filter(x => x.hasImgTag).length,
        invalidDateShown: all.some(x => /invalid date/i.test(x.text)),
        dec21InFuture: all.some(x => x.parent === 'timeline-future' && x.text.includes('21 Dec')),
        dec29InPast: all.some(x => x.parent === 'timeline-past' && x.text.includes('29 Dec')),
        dec22Count: all.filter(x => x.text.includes('22 Dec')).length,
        showsYear2027: all.some(x => x.text.includes('2027')),
      };
    }""")
    yr_info["errors"] = errs
    results["scenarios"]["yearRolloverAndBuckets"] = yr_info
    ctx.close()

    # 4. Local midnight across timezones
    tz_results = {}
    for tz in ["America/Los_Angeles", "America/New_York", "Europe/London", "Asia/Tokyo", "Pacific/Auckland"]:
        ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["midnightSample"], 1440, 900, tz, "2026-12-22T00:05:00")
        texts = page.evaluate("""() => Array.from(document.querySelectorAll('#timeline-past > div, #timeline-future > div')).map(el => el.textContent.replace(/\\s+/g, ' ').trim())""")
        tz_results[tz] = {
            "rendered_texts": texts,
            "shows_22_dec": any("22 Dec" in t for t in texts),
            "shifted_to_20_dec": any("20 Dec" in t for t in texts),
        }
        ctx.close()
    results["scenarios"]["localMidnight"] = tz_results

    # 5. Malformed partial payload `{ past: null }`
    ctx, page, errs = open_page_allow_empty(browser, base_url, fixtures, fixtures["malformedPartial"], 1440, 900, "Europe/London")
    results["scenarios"]["malformedPartial"] = {"errors": errs, "threw": any("TypeError" in e for e in errs)}
    ctx.close()

    return results


def measure_verify(browser, base_url, fixtures):
    checks = []

    def record(name, passed, detail):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {name}: {detail}")

    # 1. Sparse events: exact linear day positioning ratios + year rollover label
    ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["sparse"], 1440, 900, "Europe/London")
    sp = page.evaluate("""() => {
      const todayEl = document.getElementById('timeline-today-node');
      const tr = todayEl.getBoundingClientRect();
      const todayX = tr.left + tr.width / 2;
      const track = document.getElementById('macro-calendar-track');
      const pxPerDay = Number(track.dataset.pxPerDay);
      const ticks = Array.from(document.querySelectorAll('[data-event-date]')).map(el => {
        const tick = el.querySelector('.macro-calendar-tick') || el;
        const r = tick.getBoundingClientRect();
        return {
          date: el.dataset.eventDate,
          dayOffset: Number(el.dataset.dayOffset),
          bucket: el.dataset.bucket,
          tickCenterX: r.left + r.width / 2,
          dx: (r.left + r.width / 2) - todayX,
          text: el.textContent.replace(/\\s+/g, ' ').trim(),
        };
      });
      const rulerLabels = Array.from(document.querySelectorAll('.macro-calendar-axis-label')).map(el => el.textContent.trim());
      return { todayX, pxPerDay, ticks, rulerLabels };
    }""")
    by_date = {t["date"]: t for t in sp["ticks"]}
    px = sp["pxPerDay"]
    max_err_px = max(abs(t["dx"] - t["dayOffset"] * px) for t in sp["ticks"])
    past_ratio = round(abs(by_date["2026-12-08"]["dx"]) / abs(by_date["2026-12-20"]["dx"]), 3)
    fut_ratio = round(abs(by_date["2027-01-12"]["dx"]) / abs(by_date["2026-12-24"]["dx"]), 3)
    record(
        "sparse_linear_date_positions",
        max_err_px <= 1.5 and abs(past_ratio - 7.0) <= 0.1 and abs(fut_ratio - 10.5) <= 0.1,
        f"pxPerDay={px}, maxErrPx={max_err_px:.2f}, pastRatio={past_ratio} (exp 7.0), futRatio={fut_ratio} (exp 10.5)",
    )
    record(
        "sparse_year_rollover_labels",
        "2027" in by_date["2027-01-12"]["text"] and "2026" in by_date["2026-12-08"]["text"],
        f"2026-12-08='{by_date['2026-12-08']['text']}', 2027-01-12='{by_date['2027-01-12']['text']}'",
    )
    record("sparse_no_console_errors", len(errs) == 0, f"errors={errs}")
    ctx.close()

    # 2. Both edges at 320, 390, 1440, 1920 + scroll/overflow/Today/keyboard/touch
    for w, h in [(320, 568), (390, 844), (1440, 900), (1920, 911)]:
        ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["bothEdges"], w, h, "Europe/London")
        info = page.evaluate("""() => {
          const vp = document.getElementById('macro-calendar-viewport');
          const track = document.getElementById('macro-calendar-track');
          const todayEl = document.getElementById('timeline-today-node');
          const vr = vp.getBoundingClientRect();
          const tr = todayEl.getBoundingClientRect();
          const leftFade = document.getElementById('macro-calendar-fade-left');
          const rightFade = document.getElementById('macro-calendar-fade-right');
          const prevBtn = document.getElementById('macro-calendar-prev-btn');
          const nextBtn = document.getElementById('macro-calendar-next-btn');
          const todayBtn = document.getElementById('macro-calendar-today-btn');
          const status = document.getElementById('macro-calendar-status');
          const vpCenter = vr.left + vr.width / 2;
          const todayCenter = tr.left + tr.width / 2;
          const cards = Array.from(document.querySelectorAll('.macro-calendar-card'));
          const cardRects = cards.map(c => c.getBoundingClientRect());
          let overlaps = 0;
          for (let i = 0; i < cardRects.length; i++) {
            for (let j = i + 1; j < cardRects.length; j++) {
              const a = cardRects[i], b = cardRects[j];
              if (a.left < b.right - 1 && a.right > b.left + 1 && a.top < b.bottom - 1 && a.bottom > b.top + 1) overlaps++;
            }
          }
          const heading = document.getElementById('macro-calendar-title');
          const hr = heading.getBoundingClientRect();
          const headingOverlap = cardRects.some(r => r.top < hr.bottom - 1);
          const ctrlBar = document.querySelector('.macro-calendar-controls');
          const ctrlOverflow = ctrlBar ? (ctrlBar.scrollWidth - ctrlBar.clientWidth) : 0;
          const calSec = document.getElementById('macro-calendar-section');
          const calSectionOverflowPx = calSec ? (calSec.scrollWidth - calSec.clientWidth) : 0;
          return {
            scrollable: vp.scrollWidth > vp.clientWidth + 1,
            scrollWidth: vp.scrollWidth,
            clientWidth: vp.clientWidth,
            scrollLeft: vp.scrollLeft,
            overflowX: getComputedStyle(vp).overflowX,
            todayVisible: tr.left >= vr.left - 1 && tr.right <= vr.right + 1,
            todayOffsetFromCenter: Math.round(Math.abs(todayCenter - vpCenter)),
            leftFadeActive: leftFade?.dataset.active === 'true',
            rightFadeActive: rightFade?.dataset.active === 'true',
            prevDisabled: prevBtn?.disabled,
            nextDisabled: nextBtn?.disabled,
            todayBtnVisible: !!todayBtn && todayBtn.getBoundingClientRect().height >= 36,
            statusText: status?.textContent.trim(),
            cardCount: cards.length,
            overlaps,
            headingOverlap,
            ctrlOverflow,
            calSectionOverflowPx,
            pageOverflowPx: document.documentElement.scrollWidth - window.innerWidth,
            trackHeight: Math.round(track.getBoundingClientRect().height),
            hasLeftmostDate: !!document.querySelector('[data-event-date="2026-12-02"]'),
            hasRightmostDate: !!document.querySelector('[data-event-date="2027-01-18"]'),
          };
        }""")
        record(
            f"both_edges_{w}x{h}_layout",
            info["scrollable"]
            and info["overflowX"] == "auto"
            and info["todayVisible"]
            and info["todayOffsetFromCenter"] <= 4
            and info["overlaps"] == 0
            and not info["headingOverlap"]
            and info["calSectionOverflowPx"] <= 1
            and info["pageOverflowPx"] <= 1
            and info["ctrlOverflow"] <= 1
            and info["todayBtnVisible"]
            and info["hasLeftmostDate"]
            and info["hasRightmostDate"],
            json.dumps(info),
        )
        record(
            f"both_edges_{w}x{h}_overflow_indicators",
            info["leftFadeActive"] and info["rightFadeActive"] and not info["prevDisabled"] and not info["nextDisabled"] and "earlier" in info["statusText"] and "later" in info["statusText"],
            f"leftFade={info['leftFadeActive']}, rightFade={info['rightFadeActive']}, status='{info['statusText']}'",
        )

        # Keyboard & button reachability: jump left edge (Home), check leftmost event reachable, press 't' to return to Today, jump right edge (End)
        page.locator("#macro-calendar-viewport").focus()
        page.keyboard.press("Home")
        page.wait_for_timeout(100)
        at_start = page.evaluate("""() => {
          const vp = document.getElementById('macro-calendar-viewport');
          const el = document.querySelector('[data-event-date="2026-12-02"] .macro-calendar-card');
          const vr = vp.getBoundingClientRect(), er = el.getBoundingClientRect();
          return {
            scrollLeft: vp.scrollLeft,
            leftVisible: er.left >= vr.left - 2 && er.right <= vr.right + 2,
            prevDisabled: document.getElementById('macro-calendar-prev-btn').disabled,
            leftFadeActive: document.getElementById('macro-calendar-fade-left').dataset.active === 'true',
          };
        }""")
        page.keyboard.press("End")
        page.wait_for_timeout(100)
        at_end = page.evaluate("""() => {
          const vp = document.getElementById('macro-calendar-viewport');
          const el = document.querySelector('[data-event-date="2027-01-18"] .macro-calendar-card');
          const vr = vp.getBoundingClientRect(), er = el.getBoundingClientRect();
          return {
            scrollLeft: vp.scrollLeft,
            maxScroll: vp.scrollWidth - vp.clientWidth,
            rightVisible: er.left >= vr.left - 2 && er.right <= vr.right + 2,
            nextDisabled: document.getElementById('macro-calendar-next-btn').disabled,
            rightFadeActive: document.getElementById('macro-calendar-fade-right').dataset.active === 'true',
          };
        }""")
        page.keyboard.press("t")
        page.wait_for_timeout(100)
        back_today = page.evaluate("""() => {
          const vp = document.getElementById('macro-calendar-viewport');
          const tr = document.getElementById('timeline-today-node').getBoundingClientRect();
          const vr = vp.getBoundingClientRect();
          return tr.left >= vr.left - 2 && tr.right <= vr.right + 2;
        }""")
        # Also verify clicking Today button from left edge works via pointer/touch
        page.keyboard.press("Home")
        page.wait_for_timeout(50)
        page.locator("#macro-calendar-today-btn").click()
        page.wait_for_timeout(100)
        btn_back_today = page.evaluate("""() => {
          const vp = document.getElementById('macro-calendar-viewport');
          const tr = document.getElementById('timeline-today-node').getBoundingClientRect();
          const vr = vp.getBoundingClientRect();
          return tr.left >= vr.left - 2 && tr.right <= vr.right + 2;
        }""")
        record(
            f"both_edges_{w}x{h}_keyboard_reachability",
            at_start["leftVisible"]
            and at_start["prevDisabled"]
            and not at_start["leftFadeActive"]
            and at_end["rightVisible"]
            and at_end["nextDisabled"]
            and not at_end["rightFadeActive"]
            and back_today
            and btn_back_today
            and len(errs) == 0,
            f"start={at_start}, end={at_end}, keyT={back_today}, btnToday={btn_back_today}, errs={errs}",
        )
        ctx.close()

    # 3. Year rollover, stale buckets, deduplication, invalid dates, XSS escaping
    ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["yearRolloverAndBuckets"], 1440, 900, "Europe/London")
    yr = page.evaluate("""() => {
      const nodes = Array.from(document.querySelectorAll('[data-event-date]')).map(el => ({
        date: el.dataset.eventDate,
        bucket: el.dataset.bucket,
        parent: el.parentElement.id,
        text: el.textContent.replace(/\\s+/g, ' ').trim(),
        hasImg: !!el.querySelector('img'),
      }));
      const byDate = Object.fromEntries(nodes.map(n => [n.date, n]));
      return {
        nodes,
        byDate,
        xssExecuted: !!window.__xss,
        injectedImgs: nodes.filter(n => n.hasImg).length,
        invalidDateText: document.getElementById('macro-calendar-section').textContent.includes('Invalid Date'),
        skippedAttr: Number(document.getElementById('macro-calendar-track').dataset.skippedCount || 0),
        statusNote: document.getElementById('macro-calendar-note')?.textContent.trim() || '',
      };
    }""")
    b = yr["byDate"]
    record(
        "year_rollover_and_reclassification",
        b.get("2026-12-21", {}).get("bucket") == "past"
        and b.get("2026-12-21", {}).get("parent") == "timeline-past"
        and b.get("2026-12-22", {}).get("bucket") == "today"
        and b.get("2026-12-29", {}).get("bucket") == "future"
        and b.get("2026-12-29", {}).get("parent") == "timeline-future"
        and "2026" in b.get("2026-12-31", {}).get("text", "")
        and "2027" in b.get("2027-01-01", {}).get("text", "")
        and "23 Dec" in b.get("2026-12-23", {}).get("text", "")
        and len(yr["nodes"]) == 8
        and yr["skippedAttr"] == 2
        and not yr["invalidDateText"]
        and not yr["xssExecuted"]
        and yr["injectedImgs"] == 0
        and len(errs) == 0,
        f"count={len(yr['nodes'])}, skipped={yr['skippedAttr']}, xss={yr['xssExecuted']}, imgs={yr['injectedImgs']}, errs={errs}, note='{yr['statusNote']}'",
    )
    ctx.close()

    # 4. Dense adjacent cluster + same-day grouping (zero overlaps)
    ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["denseCluster"], 390, 844, "Europe/London")
    dense = page.evaluate("""() => {
      const cards = Array.from(document.querySelectorAll('.macro-calendar-card'));
      const rects = cards.map(c => c.getBoundingClientRect());
      let overlaps = 0;
      for (let i = 0; i < rects.length; i++) {
        for (let j = i + 1; j < rects.length; j++) {
          const a = rects[i], b = rects[j];
          if (a.left < b.right - 1 && a.right > b.left + 1 && a.top < b.bottom - 1 && a.bottom > b.top + 1) overlaps++;
        }
      }
      const todayEl = document.getElementById('timeline-today-node');
      const tr = todayEl.getBoundingClientRect();
      const hitsToday = rects.some(r => r.left < tr.right - 1 && r.right > tr.left + 1 && r.top < tr.bottom - 1 && r.bottom > tr.top + 1);
      const dec22 = document.querySelector('[data-event-date="2026-12-22"]');
      const dec22Items = dec22 ? dec22.querySelectorAll('.macro-calendar-item').length : 0;
      const tickX = dec22 ? (dec22.querySelector('.macro-calendar-tick').getBoundingClientRect().left + dec22.querySelector('.macro-calendar-tick').getBoundingClientRect().width / 2) : -1;
      const todayCenterX = tr.left + tr.width / 2;
      return { cardCount: cards.length, overlaps, hitsToday, dec22Items, dec22TickDelta: Math.abs(tickX - todayCenterX), errs: [] };
    }""")
    record(
        "dense_cluster_no_overlap_same_day_grouped",
        dense["overlaps"] == 0 and not dense["hitsToday"] and dense["dec22Items"] == 2 and dense["dec22TickDelta"] <= 1.5 and len(errs) == 0,
        f"{dense}, errs={errs}",
    )
    ctx.close()

    # 5. Local midnight across 5 timezones (both 00:05 and 23:55 local!)
    for tz in ["America/Los_Angeles", "America/New_York", "Europe/London", "Asia/Tokyo", "Pacific/Auckland"]:
        for t in ["2026-12-22T00:05:00", "2026-12-22T23:55:00"]:
            ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["midnightSample"], 1440, 900, tz, t)
            mz = page.evaluate("""() => {
              const todayNode = document.getElementById('timeline-today-node');
              const nodes = Array.from(document.querySelectorAll('[data-event-date]')).map(el => ({
                date: el.dataset.eventDate,
                bucket: el.dataset.bucket,
                dayOffset: Number(el.dataset.dayOffset),
                text: el.textContent.replace(/\\s+/g, ' ').trim(),
              }));
              return { todayIso: todayNode.dataset.todayIso, todayText: todayNode.textContent.replace(/\\s+/g, ' ').trim(), nodes };
            }""")
            by_d = {n["date"]: n for n in mz["nodes"]}
            ok = (
                mz["todayIso"] == "2026-12-22"
                and "22 Dec" in mz["todayText"]
                and by_d["2026-12-21"]["bucket"] == "past"
                and "21 Dec" in by_d["2026-12-21"]["text"]
                and by_d["2026-12-22"]["bucket"] == "today"
                and "22 Dec" in by_d["2026-12-22"]["text"]
                and by_d["2026-12-23"]["bucket"] == "future"
                and "23 Dec" in by_d["2026-12-23"]["text"]
                and len(errs) == 0
            )
            record(f"local_midnight_{tz}_{t[-8:]}", ok, f"today='{mz['todayText']}', dec22='{by_d['2026-12-22']['text']}', errs={errs}")
            ctx.close()

    # 6. Empty, malformed partial, outliers, and calendar endpoint failure
    ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["empty"], 390, 844, "Europe/London")
    empty_note = page.locator("#macro-calendar-note").text_content() or ""
    record("empty_calendar_state", "No scheduled" in empty_note and len(errs) == 0, f"note='{empty_note.strip()}', errs={errs}")
    ctx.close()

    ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["malformedPartial"], 390, 844, "Europe/London")
    mal_note = page.locator("#macro-calendar-note").text_content() or ""
    record("malformed_partial_no_throw", len(errs) == 0 and "No scheduled" in mal_note, f"note='{mal_note.strip()}', errs={errs}")
    ctx.close()

    ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["outliers"], 1440, 900, "Europe/London")
    out_info = page.evaluate("""() => {
      const vp = document.getElementById('macro-calendar-viewport');
      const note = document.getElementById('macro-calendar-note')?.textContent.trim() || '';
      const outList = document.getElementById('macro-calendar-outliers')?.textContent.trim() || '';
      return {
        scrollWidth: vp.scrollWidth,
        tickCount: document.querySelectorAll('.macro-calendar-axis-label').length,
        has2024: outList.includes('2024'),
        has2028: outList.includes('2028'),
        note,
      };
    }""")
    record(
        "outliers_bounded_and_dates_preserved",
        out_info["scrollWidth"] < 4000 and out_info["tickCount"] <= 60 and out_info["has2024"] and out_info["has2028"] and len(errs) == 0,
        f"{out_info}, errs={errs}",
    )
    ctx.close()

    # 7. Cached snapshot + failed refresh preserves calendar without crashing
    ctx, page, errs = open_page(browser, base_url, fixtures, fixtures["sparse"], 1440, 900, "Europe/London", mode="snapshot_cal")
    page.wait_for_timeout(300)
    snap_count = page.locator("[data-event-date]").count()
    record("cached_snapshot_survives", snap_count == 4 and len(errs) == 0, f"nodes={snap_count}, errs={errs}")
    ctx.close()

    # 8. Calendar endpoint 503 with no snapshot shows honest inline unavailable note
    ctx, page, errs = open_page_allow_empty(browser, base_url, fixtures, fixtures["empty"], 390, 844, "Europe/London", mode="cal_error")
    unavail_note = (page.locator("#macro-calendar-note").text_content() or "").strip()
    record(
        "calendar_error_shows_unavailable_notice",
        "temporarily unavailable" in unavail_note.lower(),
        f"note='{unavail_note}'",
    )
    ctx.close()

    passed = sum(1 for c in checks if c["passed"])
    failed = sum(1 for c in checks if not c["passed"])
    return {"mode": "verify", "passed": passed, "failed": failed, "total": len(checks), "checks": checks}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "verify"], default="verify")
    parser.add_argument("--executable-path", default="/usr/bin/google-chrome")
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args()

    fixtures = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    httpd, port = start_static_server(REPO_ROOT)
    base_url = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            launch_kwargs = {"headless": True}
            if args.executable_path and os.path.exists(args.executable_path):
                launch_kwargs["executable_path"] = args.executable_path
            browser = p.chromium.launch(**launch_kwargs)
            try:
                if args.mode == "baseline":
                    report = measure_baseline(browser, base_url, fixtures)
                else:
                    report = measure_verify(browser, base_url, fixtures)
            finally:
                browser.close()
    finally:
        httpd.shutdown()

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    if args.mode == "baseline":
        print(json.dumps(report, indent=2))
        sys.exit(0)
    else:
        print(f"\nSUMMARY: {report['passed']}/{report['total']} checks PASSED ({report['failed']} failed)")
        sys.exit(0 if report["failed"] == 0 else 1)


if __name__ == "__main__":
    main()
