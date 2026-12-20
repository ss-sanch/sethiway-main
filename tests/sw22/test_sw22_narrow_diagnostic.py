#!/usr/bin/env python3
"""
SW-22 Narrow-Viewport Overflow Diagnostic Suite (async Playwright).

Measures SethiStock layout at 320x700, 390x844, 1440x900, and 1920x1080 using
local synthetic MSFT fixtures with 100% of external traffic intercepted.

Why diagnostic only (no app CSS edits):
- sethistock.html depends on cdn.tailwindcss.com and Plotly 2.27.0 (style.css
  is empty), which are unavailable in this offline fixture environment.
- Because genuine Tailwind utilities and Plotly rendering are absent, this
  suite records measurements in two clearly separated modes:
  1. fixture_css: genuine repo CSS (sethiway-header.css + inline <style>) plus
     the SW-12/SW-20 substitute Tailwind CSS and Plotly SVG stub.
  2. repo_css_only: genuine repo CSS only (Tailwind CDN stubbed as an empty
     no-op; Plotly stubbed for chart lifecycle completion only).

No screenshots are committed; pass --screenshots-dir to save private local PNGs.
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
sys.path.insert(0, str(REPO_ROOT / "tests" / "sw20"))

import test_sw12_preview_integration as sw12  # noqa: E402
import test_sw20_save_layout as sw20  # noqa: E402

VIEWPORTS = [
    ("mobile_320", 320, 700),
    ("mobile_390", 390, 844),
    ("desktop_1440", 1440, 900),
    ("desktop_1920", 1920, 1080),
]

MEASURE_JS = r"""() => {
  const vw = window.innerWidth;
  const isRealEl = (el) => Boolean(el && !el.is_null_shield && typeof el.getBoundingClientRect === 'function');
  const box = (el) => {
    if (!isRealEl(el)) return null;
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return {
      left: Number(r.left.toFixed(2)),
      right: Number(r.right.toFixed(2)),
      top: Number(r.top.toFixed(2)),
      bottom: Number(r.bottom.toFixed(2)),
      width: Number(r.width.toFixed(2)),
      height: Number(r.height.toFixed(2)),
      scrollWidth: el.scrollWidth,
      clientWidth: el.clientWidth,
      overflowX: Number((el.scrollWidth - el.clientWidth).toFixed(2)),
      rightOverViewport: Number((r.right - vw).toFixed(2)),
      leftUnderViewport: Number((0 - r.left).toFixed(2)),
      computedOverflowX: cs.overflowX,
      display: cs.display,
      flexWrap: cs.flexWrap,
      whiteSpace: cs.whiteSpace,
      fontFamily: cs.fontFamily,
      fontSize: cs.fontSize,
      paddingLeft: cs.paddingLeft,
      paddingRight: cs.paddingRight,
    };
  };
  const rectOnly = (el) => {
    if (!isRealEl(el)) return null;
    const r = el.getBoundingClientRect();
    return {
      left: Number(r.left.toFixed(2)),
      right: Number(r.right.toFixed(2)),
      relTop: Number((r.top - (headerRectRaw ? headerRectRaw.top : 0)).toFixed(2)),
      relBottom: Number((r.bottom - (headerRectRaw ? headerRectRaw.top : 0)).toFixed(2)),
      width: Number(r.width.toFixed(2)),
      height: Number(r.height.toFixed(2)),
    };
  };

  const stockHeader = document.getElementById('stock-header');
  const headerRectRaw = isRealEl(stockHeader) ? stockHeader.getBoundingClientRect() : null;
  const stockHeaderActions = document.getElementById('stock-header-actions');
  const siteHeader = document.querySelector('.site-header');
  const siteHeaderRow = document.querySelector('.site-header__row');
  const siteHeaderBrand = document.querySelector('.site-header__brand');
  const siteHeaderLogo = document.querySelector('.site-header__brand img');
  const siteHeaderActions = document.querySelector('.site-header__actions');
  const priceChart = document.getElementById('price-chart');
  const priceCard = isRealEl(priceChart) ? priceChart.closest('.xl\\:col-span-2') : null;
  const priceChartSvgContainer = isRealEl(priceChart) ? priceChart.querySelector('.svg-container') : null;
  const timeframeControls = document.getElementById('timeframe-controls');
  const typeControls = document.getElementById('type-controls');
  const keyMetrics = document.getElementById('key-metrics');
  const segBtn = document.getElementById('financial-segment-button');
  const revCard = isRealEl(segBtn) ? segBtn.closest('.financial-card') : null;
  const revHeader = isRealEl(segBtn) ? segBtn.parentElement?.parentElement : null;
  const revControls = isRealEl(segBtn) ? segBtn.parentElement : null;
  const revTitle = isRealEl(revHeader) ? revHeader.querySelector('h4') : null;
  const revPeriod = document.getElementById('fin-period-ind-rev');
  const revExpand = isRealEl(revControls) ? revControls.querySelector('.financial-expand-btn') : null;
  const revExpandSvg = isRealEl(revExpand) ? revExpand.querySelector('svg') : null;
  const valSensitivity = document.getElementById('valuation-sensitivity');
  const valSensitivityTable = isRealEl(valSensitivity) ? valSensitivity.querySelector('table') : null;

  const siteHeaderButtons = isRealEl(siteHeaderActions)
    ? Array.from(siteHeaderActions.children)
        .filter((el) => getComputedStyle(el).display !== 'none')
        .map((el) => ({
          tag: el.tagName,
          text: (el.textContent || '').trim(),
          ...box(el),
        }))
    : [];

  const rowBox = box(siteHeaderRow);
  const brandBox = box(siteHeaderBrand);
  const actionsBox = box(siteHeaderActions);
  const siteHeaderInnerWidth = rowBox
    ? Number((rowBox.width - parseFloat(rowBox.paddingLeft) - parseFloat(rowBox.paddingRight)).toFixed(2))
    : null;
  const siteHeaderContentNeed = (brandBox && actionsBox)
    ? Number((brandBox.width + actionsBox.width).toFixed(2))
    : null;

  const unclippedOverflows = [];
  let clippedCount = 0;
  for (const el of document.querySelectorAll('*')) {
    if (el.tagName === 'HTML' || el.tagName === 'BODY') continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.right > vw + 0.5 || r.left < -0.5) {
      let clippedBy = null;
      let cur = el.parentElement;
      while (cur && cur !== document.body && cur !== document.documentElement) {
        const pcs = getComputedStyle(cur);
        if (['auto', 'scroll', 'hidden', 'clip'].includes(pcs.overflowX)) {
          clippedBy = cur.id || (typeof cur.className === 'string' && cur.className ? cur.className.slice(0, 40) : cur.tagName);
          break;
        }
        cur = cur.parentElement;
      }
      if (clippedBy) {
        clippedCount += 1;
      } else {
        unclippedOverflows.push({
          tag: el.tagName,
          id: el.id || '',
          className: typeof el.className === 'string' ? el.className.slice(0, 80) : (el.className?.baseVal || '').slice(0, 80),
          text: (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 48),
          left: Number(r.left.toFixed(2)),
          right: Number(r.right.toFixed(2)),
          width: Number(r.width.toFixed(2)),
          rightOverViewport: Number((r.right - vw).toFixed(2)),
          leftUnderViewport: Number((0 - r.left).toFixed(2)),
        });
      }
    }
  }

  const financialCardOverflows = Array.from(document.querySelectorAll('.financial-card')).map((card) => {
    const hdr = card.firstElementChild;
    return {
      id: card.dataset.financialCard || '',
      title: hdr?.querySelector('h4')?.textContent?.trim() || '',
      cardOverflowX: Number((card.scrollWidth - card.clientWidth).toFixed(2)),
      headerOverflowX: hdr ? Number((hdr.scrollWidth - hdr.clientWidth).toFixed(2)) : 0,
    };
  }).filter((c) => c.cardOverflowX > 0 || c.headerOverflowX > 0);

  const watch = document.getElementById('watchlist-btn');
  const visitor = document.getElementById('visitor-watchlist-btn');
  const owner = document.getElementById('owner-portfolio-btn');
  const risk = document.getElementById('test-risk-link');

  return {
    viewportWidth: vw,
    docScrollWidth: document.documentElement.scrollWidth,
    bodyScrollWidth: document.body.scrollWidth,
    pageOverflowPx: Number((document.documentElement.scrollWidth - vw).toFixed(2)),
    bodyFontFamily: getComputedStyle(document.body).fontFamily,
    bodyMarginLeft: getComputedStyle(document.body).marginLeft,
    siteHeader: box(siteHeader),
    siteHeaderRow: rowBox,
    siteHeaderBrand: brandBox,
    siteHeaderLogo: isRealEl(siteHeaderLogo) ? {
      naturalWidth: siteHeaderLogo.naturalWidth,
      naturalHeight: siteHeaderLogo.naturalHeight,
      renderedWidth: Number(siteHeaderLogo.getBoundingClientRect().width.toFixed(2)),
      renderedHeight: Number(siteHeaderLogo.getBoundingClientRect().height.toFixed(2)),
    } : null,
    siteHeaderActions: actionsBox,
    siteHeaderInnerWidth,
    siteHeaderContentNeed,
    siteHeaderDeficitPx: (siteHeaderInnerWidth !== null && siteHeaderContentNeed !== null)
      ? Number((siteHeaderContentNeed - siteHeaderInnerWidth).toFixed(2))
      : null,
    siteHeaderButtons,
    stockHeader: box(stockHeader),
    stockHeaderActions: box(stockHeaderActions),
    stockActionRects: {
      watch: rectOnly(watch),
      visitor: rectOnly(visitor),
      owner: isRealEl(owner) && !owner.hidden ? rectOnly(owner) : null,
      risk: rectOnly(risk),
    },
    priceCard: box(priceCard),
    priceChart: box(priceChart),
    priceChartSvgContainer: box(priceChartSvgContainer),
    timeframeControls: box(timeframeControls),
    typeControls: box(typeControls),
    keyMetrics: box(keyMetrics),
    revenueCard: box(revCard),
    revenueHeader: box(revHeader),
    revenueTitle: box(revTitle),
    revenueControls: box(revControls),
    bySegmentBtn: box(segBtn),
    revenuePeriodBadge: box(revPeriod),
    revenueExpandBtn: box(revExpand),
    revenueExpandSvg: box(revExpandSvg),
    financialCardOverflows,
    valuationSensitivity: box(valSensitivity),
    valuationSensitivityTable: box(valSensitivityTable),
    unclippedOverflows,
    clippedOverflowElementCount: clippedCount,
    stubMissingClassEvidence: {
      expandBtnComputedWidth: isRealEl(revExpand) ? getComputedStyle(revExpand).width : null,
      expandBtnComputedHeight: isRealEl(revExpand) ? getComputedStyle(revExpand).height : null,
      expandSvgComputedWidth: isRealEl(revExpandSvg) ? getComputedStyle(revExpandSvg).width : null,
      keyMetricsWidth: isRealEl(keyMetrics) ? Number(keyMetrics.getBoundingClientRect().width.toFixed(2)) : null,
      priceChartStubInlineWidth: isRealEl(priceChartSvgContainer) ? priceChartSvgContainer.style.width : null,
      firstFinancialCardStubInlineWidth: document.querySelector('#ind-rev .svg-container')?.style?.width || null,
    },
  };
}"""


def _assert_zero_shift(before: dict[str, Any], after: dict[str, Any], label: str) -> float:
    max_delta = 0.0
    for key in ("watch", "visitor", "owner", "risk"):
        b = before["stockActionRects"][key]
        a = after["stockActionRects"][key]
        if b is None and a is None:
            continue
        assert b is not None and a is not None, (label, key, b, a)
        for coord in ("left", "right", "relTop", "relBottom", "width", "height"):
            delta = abs(a[coord] - b[coord])
            max_delta = max(max_delta, delta)
            assert delta <= 0.5, f"{label}: {key}.{coord} shifted {delta:.2f}px ({b[coord]} -> {a[coord]})"
    return round(max_delta, 2)


async def _check_driver_modal(page: Page) -> dict[str, Any]:
    await page.focus("#financial-segment-button")
    focused_before = await page.evaluate("() => document.activeElement?.id || null")
    assert focused_before == "financial-segment-button", focused_before
    await page.keyboard.press("Enter")
    await page.wait_for_function(
        "() => { const m = document.getElementById('company-drivers'); return m && !m.classList.contains('hidden'); }",
        timeout=5000,
    )
    await page.wait_for_timeout(120)
    modal_metrics = await page.evaluate(
        """() => {
          const vw = window.innerWidth;
          const dialog = document.getElementById('driver-dialog');
          const body = document.getElementById('driver-dialog-body');
          const periods = document.getElementById('driver-period-controls');
          const dr = dialog ? dialog.getBoundingClientRect() : null;
          return {
            viewportWidth: vw,
            docScrollWidth: document.documentElement.scrollWidth,
            dialogWidth: dr ? Number(dr.width.toFixed(2)) : null,
            dialogRightOverViewport: dr ? Number((dr.right - vw).toFixed(2)) : null,
            dialogOverflowX: dialog ? Number((dialog.scrollWidth - dialog.clientWidth).toFixed(2)) : null,
            bodyOverflowX: body ? Number((body.scrollWidth - body.clientWidth).toFixed(2)) : null,
            periodControlsOverflowX: periods ? Number((periods.scrollWidth - periods.clientWidth).toFixed(2)) : null,
          };
        }"""
    )
    await page.keyboard.press("Escape")
    await page.wait_for_function(
        "() => { const m = document.getElementById('company-drivers'); return !m || m.classList.contains('hidden'); }",
        timeout=5000,
    )
    return modal_metrics


async def _check_site_header_keyboard(page: Page, width: int) -> dict[str, Any]:
    selector = ".site-header__menu" if width < 1280 else ".site-header__secondary"
    await page.focus(selector)
    first = await page.evaluate("() => document.activeElement?.textContent?.trim() || null")
    await page.keyboard.press("Tab")
    second = await page.evaluate("() => document.activeElement?.textContent?.trim() || null")
    assert first in {"Menu", "New Search"}, (width, first)
    assert second == "Back to Hub", (width, second)
    return {"firstFocused": first, "secondFocused": second}


async def run_fixture_css_case(
    browser: Any,
    base_url: str,
    fixtures: dict[str, Any],
    vp_name: str,
    width: int,
    height: int,
    *,
    owner: bool,
    shots: pathlib.Path | None,
) -> dict[str, Any]:
    context = await browser.new_context(viewport={"width": width, "height": height})
    if owner:
        await context.add_init_script(sw12.STRIP_SUPABASE_SRI_INIT_JS)
        await context.add_init_script(
            f"localStorage.setItem('sethiway-member-session', {json.dumps(json.dumps({'access_token': 'synthetic-sw22-token', 'user': {'id': 'sw22-owner-user', 'email': 'owner-fixture@sethiway.local'}}))});"
        )
    state = sw20._make_state(fixtures)
    await sw12.install_routes(
        context,
        fixtures,
        state,
        sw12.make_supabase_stub_js(signed_in=owner, is_owner=owner, initial_watchlist=[]),
    )
    page = await context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))
    page.on("console", lambda msg: state["console_errors"].append(msg.text) if msg.type == "error" else None)

    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        wait_expr = (
            "() => document.getElementById('display-ticker')?.textContent?.trim() === 'MSFT' && "
            "document.getElementById('display-price')?.textContent?.trim() === '$428.50' && "
            "document.getElementById('sethi-score')?.textContent?.trim() === '80/100' && "
            "!document.getElementById('test-risk-link').hidden"
            + (" && !document.getElementById('owner-portfolio-btn').hidden" if owner else "")
        )
        await page.wait_for_function(wait_expr, timeout=10000)
        await page.add_style_tag(content=sw20.TAILWIND_CASCADE_PATCH_CSS)
        await page.wait_for_timeout(200)

        # Wait for financial cards and By Segment button to render.
        await page.wait_for_function(
            "() => { const b = document.getElementById('financial-segment-button'); return b && !b.classList.contains('hidden'); }",
            timeout=10000,
        )
        await page.wait_for_timeout(150)

        snap = await page.evaluate(MEASURE_JS)
        assert snap["stockHeader"]["overflowX"] == 0, (vp_name, owner, snap["stockHeader"])
        assert snap["stockHeaderActions"]["overflowX"] == 0, (vp_name, owner, snap["stockHeaderActions"])

        # Confirm Save -> Saved -> Save stability remains intact without modifying app code.
        await page.focus("#watchlist-btn")
        await page.keyboard.press("Enter")
        await page.wait_for_function(
            "() => document.getElementById('watchlist-btn')?.getAttribute('aria-pressed') === 'true'",
            timeout=5000,
        )
        saved_snap = await page.evaluate(MEASURE_JS)
        await page.keyboard.press("Space")
        await page.wait_for_function(
            "() => document.getElementById('watchlist-btn')?.getAttribute('aria-pressed') === 'false'",
            timeout=5000,
        )
        restored_snap = await page.evaluate(MEASURE_JS)
        shift_save = _assert_zero_shift(snap, saved_snap, f"{vp_name}/{'owner' if owner else 'guest'} Save->Saved")
        shift_restore = _assert_zero_shift(saved_snap, restored_snap, f"{vp_name}/{'owner' if owner else 'guest'} Saved->Save")

        header_kb = await _check_site_header_keyboard(page, width)
        driver_modal = None
        if not owner:
            driver_modal = await _check_driver_modal(page)
            if shots and width in (320, 1440):
                await page.locator(".site-header").screenshot(path=str(shots / f"sw22_{vp_name}_site_header.png"))
                await page.locator("[data-financial-card='ind-rev']").screenshot(
                    path=str(shots / f"sw22_{vp_name}_revenue_card.png")
                )

        assert state["unexpected_external"] == [], state["unexpected_external"]
        assert state["page_errors"] == [], state["page_errors"]
        assert state["console_errors"] == [], state["console_errors"]

        return {
            "cssMode": "fixture_css",
            "mode": "owner" if owner else "guest",
            "viewport": f"{width}x{height}",
            "saveToggleMaxShiftPx": max(shift_save, shift_restore),
            "siteHeaderKeyboard": header_kb,
            "driverModal": driver_modal,
            "metrics": snap,
        }
    finally:
        await context.close()


async def run_repo_css_only_case(
    browser: Any,
    base_url: str,
    fixtures: dict[str, Any],
    vp_name: str,
    width: int,
    height: int,
) -> dict[str, Any]:
    context = await browser.new_context(viewport={"width": width, "height": height})
    state = sw20._make_state(fixtures)
    await sw12.install_routes(
        context,
        fixtures,
        state,
        sw12.make_supabase_stub_js(signed_in=False, is_owner=False, initial_watchlist=[]),
    )
    # Override Tailwind CDN stub with an empty no-op so only genuine repo CSS applies.
    await context.route(
        "https://cdn.tailwindcss.com/**",
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body="window.tailwind={config:{}}; // no substitute CSS",
        ),
    )
    page = await context.new_page()
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))
    page.on("console", lambda msg: state["console_errors"].append(msg.text) if msg.type == "error" else None)
    try:
        await page.goto(f"{base_url}/sethistock.html?ticker=MSFT", wait_until="domcontentloaded")
        await page.wait_for_function(
            "() => document.getElementById('display-ticker')?.textContent?.trim() === 'MSFT' && "
            "document.getElementById('display-price')?.textContent?.trim() === '$428.50'",
            timeout=10000,
        )
        await page.wait_for_timeout(150)
        snap = await page.evaluate(MEASURE_JS)
        header_kb = await _check_site_header_keyboard(page, width)
        assert state["unexpected_external"] == [], state["unexpected_external"]
        assert state["page_errors"] == [], state["page_errors"]
        assert state["console_errors"] == [], state["console_errors"]
        return {
            "cssMode": "repo_css_only",
            "mode": "guest",
            "viewport": f"{width}x{height}",
            "siteHeaderKeyboard": header_kb,
            "metrics": snap,
        }
    finally:
        await context.close()


async def main() -> int:
    parser = argparse.ArgumentParser(description="SW-22 narrow-viewport overflow diagnostic")
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    parser.add_argument("--screenshots-dir", type=pathlib.Path, default=None)
    args = parser.parse_args()

    if args.screenshots_dir:
        args.screenshots_dir.mkdir(parents=True, exist_ok=True)

    fixtures = sw12.load_fixtures()
    server, base_url = sw12.start_local_server()
    results: list[dict[str, Any]] = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            for vp_name, width, height in VIEWPORTS:
                g_res = await run_fixture_css_case(
                    browser, base_url, fixtures, vp_name, width, height, owner=False, shots=args.screenshots_dir
                )
                results.append(g_res)
                m = g_res["metrics"]
                print(
                    f"DIAG  fixture_css guest {width}x{height}: "
                    f"pageOverflow={m['pageOverflowPx']}px "
                    f"siteHdrRowOv={m['siteHeaderRow']['overflowX']}px "
                    f"siteHdrDeficit={m['siteHeaderDeficitPx']}px "
                    f"stockHdrOv={m['stockHeader']['overflowX']}px "
                    f"saveShift={g_res['saveToggleMaxShiftPx']}px "
                    f"revHdrOv={m['revenueHeader']['overflowX'] if m['revenueHeader'] else None}px "
                    f"priceChartStubW={m['priceChartSvgContainer']['width'] if m['priceChartSvgContainer'] else None}px "
                    f"unclipped={len(m['unclippedOverflows'])} "
                    f"clipped={m['clippedOverflowElementCount']}",
                    flush=True,
                )

                o_res = await run_fixture_css_case(
                    browser, base_url, fixtures, vp_name, width, height, owner=True, shots=None
                )
                results.append(o_res)
                om = o_res["metrics"]
                print(
                    f"DIAG  fixture_css owner {width}x{height}: "
                    f"pageOverflow={om['pageOverflowPx']}px "
                    f"stockHdrOv={om['stockHeader']['overflowX']}px "
                    f"saveShift={o_res['saveToggleMaxShiftPx']}px",
                    flush=True,
                )

                r_res = await run_repo_css_only_case(browser, base_url, fixtures, vp_name, width, height)
                results.append(r_res)
                rm = r_res["metrics"]
                print(
                    f"DIAG  repo_css_only guest {width}x{height}: "
                    f"pageOverflow={rm['pageOverflowPx']}px "
                    f"siteHdrFont={rm['siteHeaderActions']['fontFamily']} "
                    f"siteHdrActionsW={rm['siteHeaderActions']['width']}px "
                    f"siteHdrDeficit={rm['siteHeaderDeficitPx']}px "
                    f"siteHdrRowOv={rm['siteHeaderRow']['overflowX']}px "
                    f"unclipped={len(rm['unclippedOverflows'])}",
                    flush=True,
                )
            await browser.close()
    finally:
        server.shutdown()

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    print(f"SW-22 diagnostic completed ({len(results)} / {len(results)} runs; 0 unexpected external requests, 0 page errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
