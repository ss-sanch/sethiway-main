#!/usr/bin/env python3
"""
SW-20 Stock Header Save/Saved Layout Regression Suite (async Playwright).

Uses local synthetic fixtures from tests/fixtures/sw02-recovery-fixtures.json
and intercepts 100% of external traffic (zero live API or CDN requests).
Note: cdn.tailwindcss.com and cdn.plot.ly are replaced with local stubs because
real Tailwind CSS and Plotly 2.27.0 assets are unavailable offline; real CDN
styling and native Plotly charts remain unverified by this script.

Checks Save -> Saved -> Save at 1920x1080, 1440x900, 390x844, and 320x700:
- Desktop (1920, 1440): all three guest actions (#watchlist-btn,
  #visitor-watchlist-btn, #test-risk-link) and all four owner actions
  (including #owner-portfolio-btn) stay aligned on one row in both states.
- Narrow (390, 320): deliberate wrapping inside #stock-header-actions with
  zero movement on toggle and zero stock-header overflow.
- Exact rect comparison before/during/after toggle (Save -> Saved -> Save) for
  buttons, ticker, price, and Sethi Score.
- Keyboard focus retention, Enter/Space toggling, Tab order, aria-pressed,
  aria-label, textContent cleanliness (no leaked pseudo-element text), and
  localStorage watchlist persistence.
- Cached MSFT -> Retry -> live MSFT recovery flow before toggling Save/Saved.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import pathlib
import sys
from typing import Any

from playwright.async_api import Page, async_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tests"))

import test_sw12_preview_integration as sw12  # noqa: E402

VIEWPORTS = [
    ("desktop_1920", 1920, 1080),
    ("desktop_1440", 1440, 900),
    ("mobile_390", 390, 844),
    ("mobile_320", 320, 700),
]

# Restore Tailwind v3 cascade behaviour for .hidden vs @media (min-width: 768px) .md:flex
# so the desktop Sethi Score button is visible when measuring real header widths.
TAILWIND_CASCADE_PATCH_CSS = """
.hidden { display: none; }
[hidden] { display: none !important; }
@media (min-width: 640px) {
  .sm\\:text-6xl { font-size: 3.75rem; line-height: 1; }
}
@media (min-width: 768px) {
  .md\\:flex { display: flex; }
  .hidden.md\\:flex { display: flex !important; }
  .md\\:mt-0 { margin-top: 0; }
  .md\\:text-left { text-align: left; }
  .md\\:mx-0 { margin-left: 0; margin-right: 0; }
}
.mx-auto { margin-left: auto; margin-right: auto; }
.focus-visible\\:outline:focus-visible { outline-style: solid; }
"""


def _make_state(fixtures: dict[str, Any], *, cached_first: bool = False) -> dict[str, Any]:
    state: dict[str, Any] = {
        "mocked_requests": [],
        "cdn_stubbed": [],
        "unexpected_external": [],
        "quote_calls": [],
        "stock_calls": [],
        "risk_posts": [],
        "telemetry_calls": [],
        "console_errors": [],
        "page_errors": [],
        "mode": "cached_zero_then_fresh" if cached_first else "normal",
        "nvda_attempts": 0,
        "msft_live_retry": False,
    }

    def quote_fn(sym: str) -> tuple[int, int, Any]:
        if state["mode"] == "cached_zero_then_fresh" and sym == "MSFT" and not state["msft_live_retry"]:
            return 503, 15, {"error": "503 live quote unavailable"}
        return 200, 10, fixtures["sw02"]["quotes"][sym]

    def stock_fn(sym: str) -> tuple[int, int, Any]:
        if state["mode"] == "cached_zero_then_fresh" and sym == "MSFT" and not state["msft_live_retry"]:
            zero_msft = json.loads(json.dumps(fixtures["sw02"]["stocks"]["MSFT"]))
            zero_msft["current_price"] = 0
            return 200, 30, zero_msft
        return 200, 10, fixtures["sw02"]["stocks"][sym]

    state["quote_fn"] = quote_fn
    state["stock_fn"] = stock_fn
    state["chart_fn"] = lambda s, pr, iv: (
        200,
        10,
        fixtures["sw02"]["charts"].get(f"{s}|{pr}|{iv}", fixtures["sw02"]["charts"]["MSFT|1y|1d"]),
    )
    state["peers_fn"] = lambda s: (200, 10, fixtures["sw02"]["peers"].get(s, []))
    if cached_first:
        state["supabase_handler"] = lambda p, q: (200, [fixtures["sw02"]["snapshots"]["MSFT_QUOTE_1030_CHART_1600"]])
    return state


async def _measure(page: Page) -> dict[str, Any]:
    return await page.evaluate(
        """() => {
            const header = document.getElementById('stock-header');
            const hRect = header ? header.getBoundingClientRect() : { top: 0, left: 0 };
            const box = (el) => {
                if (!el) return null;
                const r = el.getBoundingClientRect();
                return {
                    left: Number(r.left.toFixed(2)),
                    right: Number(r.right.toFixed(2)),
                    top: Number(r.top.toFixed(2)),
                    bottom: Number(r.bottom.toFixed(2)),
                    relTop: Number((r.top - hRect.top).toFixed(2)),
                    relBottom: Number((r.bottom - hRect.top).toFixed(2)),
                    width: Number(r.width.toFixed(2)),
                    height: Number(r.height.toFixed(2)),
                    centerY: Number((r.top + r.height / 2).toFixed(2)),
                };
            };
            const shown = (el) => Boolean(el && !el.hidden && getComputedStyle(el).display !== 'none');
            const ribbon = document.getElementById('watchlist-ribbon');
            const actions = document.getElementById('stock-header-actions');
            const watch = document.getElementById('watchlist-btn');
            const visitor = document.getElementById('visitor-watchlist-btn');
            const owner = document.getElementById('owner-portfolio-btn');
            const risk = document.getElementById('test-risk-link');
            const ticker = document.getElementById('display-ticker');
            const price = document.getElementById('display-price');
            const score = document.getElementById('sethi-score');
            const scoreBtn = score?.closest('button');
            const card = header?.closest('.xl\\\\:col-span-2');
            return {
                viewportWidth: window.innerWidth,
                pageOverflowPx: Number((document.documentElement.scrollWidth - window.innerWidth).toFixed(2)),
                cardOverflowPx: card ? Number((card.scrollWidth - card.clientWidth).toFixed(2)) : null,
                headerOverflowPx: header ? Number((header.scrollWidth - header.clientWidth).toFixed(2)) : null,
                actionsOverflowPx: actions ? Number((actions.scrollWidth - actions.clientWidth).toFixed(2)) : null,
                ribbonHeight: ribbon ? Number(ribbon.getBoundingClientRect().height.toFixed(2)) : 0,
                headerRect: box(header),
                actionsRect: box(actions),
                tickerText: (ticker?.textContent || '').trim(),
                priceText: (price?.textContent || '').trim(),
                scoreText: (score?.textContent || '').trim(),
                scoreBtnShown: shown(scoreBtn),
                watchText: (watch?.textContent || '').trim(),
                watchInnerText: (watch?.innerText || '').trim(),
                watchAriaPressed: watch?.getAttribute('aria-pressed'),
                watchAriaLabel: watch?.getAttribute('aria-label'),
                watchStorage: localStorage.getItem('sethiWatchlist'),
                activeId: document.activeElement?.id || null,
                watchShown: shown(watch),
                visitorShown: shown(visitor),
                ownerShown: shown(owner),
                riskShown: shown(risk),
                riskHref: risk?.getAttribute('href'),
                tickerRect: box(ticker),
                priceRect: box(price),
                scoreBtnRect: box(scoreBtn),
                watchRect: box(watch),
                visitorRect: box(visitor),
                ownerRect: box(owner),
                riskRect: box(risk),
            };
        }"""
    )


def _assert_zero_shift(before: dict[str, Any], after: dict[str, Any], keys: list[str], label: str) -> None:
    for key in keys:
        b = before[key]
        a = after[key]
        assert b is not None and a is not None, (label, key, b, a)
        for coord in ("left", "right", "relTop", "relBottom", "width", "height"):
            delta = abs(a[coord] - b[coord])
            assert delta <= 0.5, f"{label}: {key}.{coord} shifted by {delta:.2f}px ({b[coord]} -> {a[coord]})"


def _assert_single_row(snap: dict[str, Any], keys: list[str], label: str) -> None:
    rects = [snap[k] for k in keys]
    ref_y = rects[0]["centerY"]
    for k, r in zip(keys, rects):
        assert abs(r["centerY"] - ref_y) <= 1.0, f"{label}: {k} not aligned vertically ({r['centerY']} vs {ref_y})"
    for i in range(len(keys) - 1):
        left_k, right_k = keys[i], keys[i + 1]
        assert rects[i]["right"] <= rects[i + 1]["left"] + 0.5, (
            f"{label}: {left_k} overlaps {right_k} ({rects[i]} vs {rects[i + 1]})"
        )


def _assert_within_header(snap: dict[str, Any], keys: list[str], label: str) -> None:
    hdr = snap["headerRect"]
    act = snap["actionsRect"]
    assert snap["headerOverflowPx"] == 0, (label, snap["headerOverflowPx"])
    assert snap["actionsOverflowPx"] == 0, (label, snap["actionsOverflowPx"])
    for k in keys:
        r = snap[k]
        assert r["width"] > 0 and r["height"] > 0, (label, k, r)
        assert r["left"] >= hdr["left"] - 0.5 and r["right"] <= hdr["right"] + 0.5, (label, k, r, hdr)
        assert r["left"] >= act["left"] - 0.5 and r["right"] <= act["right"] + 0.5, (label, k, r, act)


async def run_guest_toggle(
    browser: Any,
    base_url: str,
    fixtures: dict[str, Any],
    vp_name: str,
    width: int,
    height: int,
    shots: pathlib.Path | None,
) -> dict[str, Any]:
    context = await browser.new_context(viewport={"width": width, "height": height})
    state = _make_state(fixtures, cached_first=(vp_name == "desktop_1920"))
    await sw12.install_routes(context, fixtures, state, sw12.make_supabase_stub_js(signed_in=False, is_owner=False))
    page = await context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))
    page.on("console", lambda msg: state["console_errors"].append(msg.text) if msg.type == "error" else None)

    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await page.add_style_tag(content=TAILWIND_CASCADE_PATCH_CSS)

        if vp_name == "desktop_1920":
            # Mirror the founder review path: cached fallback -> Retry -> live MSFT.
            await page.wait_for_function(
                "() => document.getElementById('display-ticker')?.textContent?.trim() === 'MSFT' && "
                "document.getElementById('display-price')?.textContent?.trim() === '$421.10' && "
                "document.getElementById('market-data-status')?.getAttribute('data-status-mode') === 'cached-fallback' && "
                "!document.getElementById('error-banner').classList.contains('hidden')",
                timeout=10000,
            )
            state["msft_live_retry"] = True
            state["supabase_handler"] = None
            await page.click("#retry-analysis-btn")

        await page.wait_for_function(
            "() => document.getElementById('display-ticker')?.textContent?.trim() === 'MSFT' && "
            "document.getElementById('display-price')?.textContent?.trim() === '$428.50' && "
            "document.getElementById('sethi-score')?.textContent?.trim() === '80/100' && "
            "!document.getElementById('test-risk-link').hidden",
            timeout=10000,
        )
        # Re-apply cascade patch after dynamic Tailwind stub injection so .md:flex shows Sethi Score.
        await page.add_style_tag(content=TAILWIND_CASCADE_PATCH_CSS)
        await page.wait_for_timeout(100)

        before = await _measure(page)
        if shots:
            await page.locator("#stock-header").screenshot(path=str(shots / f"sw20_{vp_name}_01_save.png"))

        # Check keyboard focus + Enter toggles Save -> Saved.
        await page.focus("#watchlist-btn")
        await page.keyboard.press("Enter")
        await page.wait_for_function(
            "() => document.getElementById('watchlist-btn')?.getAttribute('aria-pressed') === 'true'",
            timeout=5000,
        )
        saved = await _measure(page)
        if shots:
            await page.locator("#stock-header").screenshot(path=str(shots / f"sw20_{vp_name}_02_saved.png"))

        # Check Space toggles Saved -> Save.
        await page.keyboard.press("Space")
        await page.wait_for_function(
            "() => document.getElementById('watchlist-btn')?.getAttribute('aria-pressed') === 'false'",
            timeout=5000,
        )
        restored = await _measure(page)

        # Verify Tab order across the action row.
        await page.focus("#watchlist-btn")
        await page.keyboard.press("Tab")
        tab_after_save = await page.evaluate("() => document.activeElement?.id")
        await page.keyboard.press("Tab")
        tab_after_visitor = await page.evaluate("() => document.activeElement?.id")

        assert state["unexpected_external"] == [], state["unexpected_external"]
        assert state["page_errors"] == [], state["page_errors"]
        unexpected_console = [
            msg for msg in state["console_errors"]
            if not (vp_name == "desktop_1920" and "503 (Service Unavailable)" in msg)
        ]
        assert unexpected_console == [], unexpected_console

        # Verify labels, ARIA, focus, persistence, price, score.
        assert before["watchText"] == "☆ Save" and before["watchInnerText"] == "☆ SAVE", before
        assert saved["watchText"] == "★ Saved" and saved["watchInnerText"] == "★ SAVED", saved
        assert restored["watchText"] == "☆ Save" and restored["watchInnerText"] == "☆ SAVE", restored
        assert before["watchAriaPressed"] == "false" and before["watchAriaLabel"] == "Save MSFT to watchlist"
        assert saved["watchAriaPressed"] == "true" and saved["watchAriaLabel"] == "Remove MSFT from watchlist"
        assert restored["watchAriaPressed"] == "false" and restored["watchAriaLabel"] == "Save MSFT to watchlist"
        assert saved["activeId"] == "watchlist-btn" and restored["activeId"] == "watchlist-btn"
        assert saved["watchStorage"] == '["MSFT"]' and restored["watchStorage"] == "[]"
        assert tab_after_save == "visitor-watchlist-btn", tab_after_save
        assert tab_after_visitor == "test-risk-link", tab_after_visitor
        assert before["ownerShown"] is False and saved["ownerShown"] is False
        assert before["priceText"] == "$428.50" and saved["priceText"] == "$428.50" and restored["priceText"] == "$428.50"
        assert before["scoreText"] == "80/100" and saved["scoreText"] == "80/100" and restored["scoreText"] == "80/100"
        assert before["riskHref"] == "sethiquant.html?ticker=MSFT#section-var"

        action_keys = ["watchRect", "visitorRect", "riskRect"]
        all_keys = action_keys + ["tickerRect", "priceRect"] + (["scoreBtnRect"] if width >= 768 else [])
        if width >= 768:
            assert before["scoreBtnShown"] is True, before

        for snap, st_name in ((before, "save"), (saved, "saved"), (restored, "restored")):
            _assert_within_header(snap, action_keys, f"{vp_name}/{st_name}")
            if width >= 1440:
                _assert_single_row(snap, action_keys, f"{vp_name}/{st_name}")
                assert snap["pageOverflowPx"] == 0, (vp_name, st_name, snap["pageOverflowPx"])
                assert snap["cardOverflowPx"] == 0, (vp_name, st_name, snap["cardOverflowPx"])
            elif width >= 390:
                assert snap["pageOverflowPx"] == 0, (vp_name, st_name, snap["pageOverflowPx"])
                assert snap["cardOverflowPx"] == 0, (vp_name, st_name, snap["cardOverflowPx"])

        _assert_zero_shift(before, saved, all_keys, f"{vp_name} Save->Saved")
        _assert_zero_shift(saved, restored, all_keys, f"{vp_name} Saved->Save")

        # Confirm narrow viewports deliberately wrap rather than overflowing.
        wrapped_rows = len({round(before[k]["centerY"]) for k in action_keys})
        if width <= 390:
            assert wrapped_rows >= 2, (vp_name, wrapped_rows, before)

        return {
            "mode": "guest",
            "viewport": f"{width}x{height}",
            "wrapped_rows": wrapped_rows,
            "pageOverflowPx": before["pageOverflowPx"],
            "cardOverflowPx": before["cardOverflowPx"],
            "headerOverflowPx": before["headerOverflowPx"],
            "watchWidthSave": before["watchRect"]["width"],
            "watchWidthSaved": saved["watchRect"]["width"],
            "watchWidthRestored": restored["watchRect"]["width"],
            "maxShiftPx": max(
                abs(saved[k][c] - before[k][c])
                for k in all_keys
                for c in ("left", "right", "relTop", "relBottom", "width", "height")
            ),
            "ribbonHeightDeltaPx": round(saved["ribbonHeight"] - before["ribbonHeight"], 2),
            "absTopDeltaPx": round(saved["watchRect"]["top"] - before["watchRect"]["top"], 2),
            "saveRect": before["watchRect"],
            "visitorRect": before["visitorRect"],
            "riskRect": before["riskRect"],
        }
    finally:
        await context.close()


async def run_owner_toggle(
    browser: Any,
    base_url: str,
    fixtures: dict[str, Any],
    vp_name: str,
    width: int,
    height: int,
    shots: pathlib.Path | None,
) -> dict[str, Any]:
    context = await browser.new_context(viewport={"width": width, "height": height})
    await context.add_init_script(sw12.STRIP_SUPABASE_SRI_INIT_JS)
    await context.add_init_script(
        f"localStorage.setItem('sethiway-member-session', {json.dumps(json.dumps({'access_token': 'synthetic-sw20-token', 'user': {'id': 'sw20-owner-user', 'email': 'owner-fixture@sethiway.local'}}))});"
    )
    state = _make_state(fixtures)
    await sw12.install_routes(
        context,
        fixtures,
        state,
        sw12.make_supabase_stub_js(signed_in=True, is_owner=True, initial_watchlist=[]),
    )
    page = await context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))
    page.on("console", lambda msg: state["console_errors"].append(msg.text) if msg.type == "error" else None)

    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await page.wait_for_function(
            "() => document.getElementById('display-ticker')?.textContent?.trim() === 'MSFT' && "
            "!document.getElementById('owner-portfolio-btn').hidden && "
            "!document.getElementById('test-risk-link').hidden",
            timeout=10000,
        )
        await page.add_style_tag(content=TAILWIND_CASCADE_PATCH_CSS)
        await page.wait_for_timeout(100)

        before = await _measure(page)
        await page.focus("#watchlist-btn")
        await page.keyboard.press("Enter")
        await page.wait_for_function(
            "() => document.getElementById('watchlist-btn')?.getAttribute('aria-pressed') === 'true'",
            timeout=5000,
        )
        saved = await _measure(page)
        if shots and vp_name == "desktop_1920":
            await page.locator("#stock-header").screenshot(path=str(shots / f"sw20_{vp_name}_03_owner_saved.png"))
        await page.keyboard.press("Space")
        await page.wait_for_function(
            "() => document.getElementById('watchlist-btn')?.getAttribute('aria-pressed') === 'false'",
            timeout=5000,
        )
        restored = await _measure(page)

        assert state["unexpected_external"] == [], state["unexpected_external"]
        assert state["page_errors"] == [], state["page_errors"]
        assert state["console_errors"] == [], state["console_errors"]

        action_keys = ["watchRect", "visitorRect", "ownerRect", "riskRect"]
        for snap, st_name in ((before, "save"), (saved, "saved"), (restored, "restored")):
            assert snap["ownerShown"] is True
            _assert_within_header(snap, action_keys, f"owner/{vp_name}/{st_name}")
            if width >= 1440:
                _assert_single_row(snap, action_keys, f"owner/{vp_name}/{st_name}")

        owner_all_keys = action_keys + ["tickerRect", "priceRect"] + (["scoreBtnRect"] if width >= 768 else [])
        _assert_zero_shift(before, saved, owner_all_keys, f"owner/{vp_name} Save->Saved")
        _assert_zero_shift(saved, restored, owner_all_keys, f"owner/{vp_name} Saved->Save")

        # Confirm Tab reaches owner button then Test risk.
        await page.focus("#visitor-watchlist-btn")
        await page.keyboard.press("Tab")
        assert await page.evaluate("() => document.activeElement?.id") == "owner-portfolio-btn"
        await page.keyboard.press("Tab")
        assert await page.evaluate("() => document.activeElement?.id") == "test-risk-link"

        return {
            "mode": "owner",
            "viewport": f"{width}x{height}",
            "wrapped_rows": len({round(before[k]["centerY"]) for k in action_keys}),
            "headerOverflowPx": before["headerOverflowPx"],
            "watchWidthSave": before["watchRect"]["width"],
            "watchWidthSaved": saved["watchRect"]["width"],
            "maxShiftPx": max(
                abs(saved[k][c] - before[k][c])
                for k in action_keys
                for c in ("left", "right", "relTop", "relBottom", "width", "height")
            ),
            "ribbonHeightDeltaPx": round(saved["ribbonHeight"] - before["ribbonHeight"], 2),
        }
    finally:
        await context.close()


async def main() -> int:
    parser = argparse.ArgumentParser(description="SW-20 stock header Save/Saved layout tests")
    parser.add_argument("--screenshots-dir", type=pathlib.Path, default=None)
    args = parser.parse_args()

    shots = args.screenshots_dir
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    fixtures = sw12.load_fixtures()
    server, base_url = sw12.start_local_server()
    results: list[dict[str, Any]] = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            for vp_name, width, height in VIEWPORTS:
                g_name = f"guest_toggle_{vp_name}"
                print(f"RUN   {g_name}...", flush=True)
                g_res = await run_guest_toggle(browser, base_url, fixtures, vp_name, width, height, shots)
                results.append(g_res)
                print(
                    f"PASS  {g_name} (rows={g_res['wrapped_rows']}, "
                    f"watchW={g_res['watchWidthSave']}/{g_res['watchWidthSaved']}/{g_res['watchWidthRestored']}, "
                    f"maxShift={g_res['maxShiftPx']}px, hdrOverflow={g_res['headerOverflowPx']}px, "
                    f"pageOverflow={g_res['pageOverflowPx']}px)",
                    flush=True,
                )

                o_name = f"owner_toggle_{vp_name}"
                print(f"RUN   {o_name}...", flush=True)
                o_res = await run_owner_toggle(browser, base_url, fixtures, vp_name, width, height, shots)
                results.append(o_res)
                print(
                    f"PASS  {o_name} (rows={o_res['wrapped_rows']}, "
                    f"watchW={o_res['watchWidthSave']}/{o_res['watchWidthSaved']}, "
                    f"maxShift={o_res['maxShiftPx']}px, hdrOverflow={o_res['headerOverflowPx']}px)",
                    flush=True,
                )
            await browser.close()
    finally:
        server.shutdown()

    print(f"SW-20 layout suite passed ({len(results)} / {len(results)} scenarios).")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
