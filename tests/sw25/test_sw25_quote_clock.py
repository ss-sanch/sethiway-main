#!/usr/bin/env python3
"""
SW-25 Playwright verification: Future, invalid, missing and valid quote timestamps.

Reuses SW-02 local server, stubbed CDN assets and synthetic fixtures with a frozen
browser clock (2026-12-21T12:00:00Z) across mobile (390x844) and desktop (1440x900).
Asserts zero unexpected external requests, zero extra API calls, and zero page errors.
"""

import argparse
import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.async_api import async_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tests"))

import test_sw02_quote_recovery as sw02  # noqa: E402

FROZEN_NOW_DT = datetime(2026, 12, 21, 12, 0, 0, tzinfo=timezone.utc)
FUTURE_ONE_DAY = "2026-12-22T12:00:00Z"
FUTURE_CHART_TIME = "2026-12-22T16:00:00Z"
OLDER_QUOTE_UTC = "2026-12-15T10:30:00Z"
VALID_RECENT_UTC = "2026-12-21T11:55:00Z"
ROLLOVER_INVALID_DATE = "2026-02-30T10:00:00Z"

VIEWPORTS = [
    ("mobile_390", {"width": 390, "height": 844}),
    ("desktop_1440", {"width": 1440, "height": 900}),
]


def clone_json(obj):
    return json.loads(json.dumps(obj))


def count_core_requests(counters, call_log):
    return {
        "stock_msft": counters.get("stock:MSFT", 0),
        "quote_msft": counters.get("quote:MSFT", 0),
        "chart_msft_1y": counters.get("chart:MSFT:1y:1d", 0),
        "supabase_snapshot": sum(1 for host, path, _ in call_log if host == "supabase" and "sethistock_public_snapshots" in path),
    }


async def open_frozen_page(browser, base_url, fixtures, viewport, scenario_config, screenshot_dir=None):
    context = await browser.new_context(viewport=viewport)
    call_log, leaked_hosts, counters = await sw02.install_routes(
        context, fixtures, cdn_mode="stubbed", scenario_config=scenario_config
    )
    page = await context.new_page()
    await page.clock.set_fixed_time(FROZEN_NOW_DT)
    page_errors, console_errors = sw02.attach_error_listeners(page)
    await page.goto(f"{base_url}/sethistock.html", wait_until="domcontentloaded")
    await page.wait_for_selector("#ticker-input", state="visible")
    sw02.SCREENSHOT_DIR = Path(screenshot_dir) if screenshot_dir else None
    return context, page, call_log, leaked_hosts, counters, page_errors, console_errors


async def test_future_cached_snapshot_and_retry(browser, base_url, fixtures, vp_name, viewport, screenshot_dir):
    future_quote = clone_json(fixtures["quotes"]["MSFT_CACHED"])
    future_quote["updated_at"] = FUTURE_ONE_DAY
    future_analysis = clone_json(fixtures["stocks"]["MSFT_CACHED"])
    future_analysis["_meta"]["cached_at"] = FUTURE_ONE_DAY
    snap = {
        "ticker": "MSFT",
        "quote_updated_at": FUTURE_ONE_DAY,
        "chart_updated_at": OLDER_QUOTE_UTC,
        "analysis_updated_at": OLDER_QUOTE_UTC,
        "updated_at": OLDER_QUOTE_UTC,
        "quote_payload": future_quote,
        "analysis_payload": future_analysis,
        "chart_payload": fixtures["charts"]["MSFT|1y|1d"],
    }

    def quote_fn(sym, n):
        if n == 1:
            return 503, 180, {"error": "Synthetic 503"}
        return 200, 10, fixtures["quotes"]["MSFT"]

    def stock_fn(sym, n):
        if n == 1:
            return 503, 220, {"error": "Synthetic 503"}
        live_stock = clone_json(fixtures["stocks"]["MSFT"])
        live_stock["updated_at"] = VALID_RECENT_UTC
        return 200, 20, live_stock

    ctx, page, call_log, leaked, counters, errs, cerrs = await open_frozen_page(
        browser, base_url, fixtures, viewport,
        {
            "supabase_handler": lambda path, q, h: (200, [snap]),
            "quote_fn": quote_fn,
            "stock_fn": stock_fn,
        },
        screenshot_dir=screenshot_dir,
    )
    try:
        await sw02.submit_ticker(page, "MSFT")
        await page.wait_for_selector("#dashboard:not(.hidden)", timeout=8000)
        # Check intermediate cached updating chip immediately after snapshot hydration.
        mid_mode = await page.get_attribute("#market-data-status", "data-status-mode")
        if mid_mode == "cached":
            mid_text = (await page.text_content("#market-data-status") or "").strip()
            assert mid_text == "Cached · quote time unknown · updating", f"{vp_name}: unexpected mid-load text {mid_text!r}"
            assert await page.get_attribute("#market-data-status", "data-timestamp") in (None, "")

        await page.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
        assert (await page.inner_text("#display-price")).strip() == "$421.10"
        assert (await page.text_content("#market-data-label") or "").strip() == "Market Data"
        assert await page.get_attribute("#market-data-status", "data-status-mode") == "cached-fallback"
        assert await page.get_attribute("#market-data-status", "data-timestamp") in (None, "")
        assert await page.get_attribute("#market-data-status", "title") in (None, "")
        chip_text = (await page.text_content("#market-data-status") or "").strip()
        assert chip_text == "Cached · quote time unknown", f"{vp_name}: got {chip_text!r}"
        assert "22 Dec" not in chip_text and "just now" not in chip_text.lower()
        assert count_core_requests(counters, call_log) == {
            "stock_msft": 1, "quote_msft": 1, "chart_msft_1y": 0, "supabase_snapshot": 1
        }, count_core_requests(counters, call_log)
        await sw02.assert_status_beside_price(page, viewport["width"], f"{vp_name} future-cached-fallback")
        await sw02.maybe_capture_screenshot(page, f"sw25_future_cached_{vp_name}")

        # Keyboard retry recovers to valid UTC live quote without extra unexpected calls.
        retry_btn = page.locator("#retry-analysis-btn")
        await retry_btn.focus()
        await page.keyboard.press("Enter")
        await page.wait_for_function(
            "() => document.getElementById('display-price').textContent.trim() === '$428.50' && "
            "document.getElementById('market-data-status').getAttribute('data-status-mode') === 'live'",
            timeout=8000,
        )
        assert (await page.text_content("#market-data-label") or "").strip() == "Live Market Data"
        assert await page.get_attribute("#market-data-status", "data-timestamp") == VALID_RECENT_UTC
        assert (await page.text_content("#market-data-status") or "").strip() == "Live · 21 Dec 2026, 11:55 UTC"
        assert count_core_requests(counters, call_log) == {
            "stock_msft": 2, "quote_msft": 2, "chart_msft_1y": 0, "supabase_snapshot": 2
        }, count_core_requests(counters, call_log)
        assert len(errs) == 0 and len(cerrs) == 0 and len(leaked) == 0, f"{errs} {cerrs} {leaked}"
    except Exception as exc:
        diag = await sw02.dump_diagnostics(page, call_log, errs, cerrs)
        raise AssertionError(f"{exc} | {diag}") from exc
    finally:
        await ctx.close()


async def test_invalid_and_missing_dates(browser, base_url, fixtures, vp_name, viewport, screenshot_dir):
    for variant, raw_ts in [("rollover_invalid", ROLLOVER_INVALID_DATE), ("missing", None)]:
        quote = clone_json(fixtures["quotes"]["MSFT_CACHED"])
        analysis = clone_json(fixtures["stocks"]["MSFT_CACHED"])
        if raw_ts is None:
            quote.pop("updated_at", None)
            analysis["_meta"].pop("cached_at", None)
        else:
            quote["updated_at"] = raw_ts
            analysis["_meta"]["cached_at"] = raw_ts

        snap = {
            "ticker": "MSFT",
            "quote_payload": quote,
            "analysis_payload": analysis,
            "chart_payload": fixtures["charts"]["MSFT|1y|1d"],
        }
        if raw_ts is not None:
            snap["quote_updated_at"] = raw_ts

        ctx, page, call_log, leaked, counters, errs, cerrs = await open_frozen_page(
            browser, base_url, fixtures, viewport,
            {
                "supabase_handler": lambda path, q, h, s=snap: (200, [s]),
                "quote_fn": lambda s, n: (503, 10, {"error": "503"}),
                "stock_fn": lambda s, n: (503, 10, {"error": "503"}),
            },
            screenshot_dir=screenshot_dir,
        )
        try:
            await sw02.submit_ticker(page, "MSFT")
            await page.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
            assert (await page.inner_text("#display-price")).strip() == "$421.10"
            assert (await page.text_content("#market-data-label") or "").strip() == "Market Data"
            assert await page.get_attribute("#market-data-status", "data-status-mode") == "cached-fallback"
            assert (await page.text_content("#market-data-status") or "").strip() == "Cached · quote time unknown"
            assert await page.get_attribute("#market-data-status", "data-timestamp") in (None, "")
            assert count_core_requests(counters, call_log) == {
                "stock_msft": 1, "quote_msft": 1, "chart_msft_1y": 0, "supabase_snapshot": 1
            }, count_core_requests(counters, call_log)
            await sw02.assert_status_beside_price(page, viewport["width"], f"{vp_name} {variant}")
            assert len(errs) == 0 and len(cerrs) == 0 and len(leaked) == 0, f"{errs} {cerrs} {leaked}"
        except Exception as exc:
            diag = await sw02.dump_diagnostics(page, call_log, errs, cerrs)
            raise AssertionError(f"{variant}: {exc} | {diag}") from exc
        finally:
            await ctx.close()


async def test_live_quote_and_analysis_future_timestamp(browser, base_url, fixtures, vp_name, viewport, screenshot_dir):
    # Case A: live /api/quote has future timestamp while /api/stock fails 503.
    live_quote = clone_json(fixtures["quotes"]["MSFT"])
    live_quote["updated_at"] = FUTURE_ONE_DAY
    ctx1, p1, log1, leaked1, counters1, errs1, cerrs1 = await open_frozen_page(
        browser, base_url, fixtures, viewport,
        {
            "quote_fn": lambda s, n: (200, 10, live_quote),
            "stock_fn": lambda s, n: (503, 40, {"error": "503"}),
        },
        screenshot_dir=screenshot_dir,
    )
    try:
        await sw02.submit_ticker(p1, "MSFT")
        await p1.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
        assert (await p1.inner_text("#display-price")).strip() == "$428.50"
        assert (await p1.text_content("#market-data-label") or "").strip() == "Live Market Data"
        assert await p1.get_attribute("#market-data-status", "data-status-mode") == "price-live-partial"
        assert (await p1.text_content("#market-data-status") or "").strip() == "Live price · quote time unknown · analytics unavailable"
        assert await p1.get_attribute("#market-data-status", "data-timestamp") in (None, "")
        assert count_core_requests(counters1, log1) == {
            "stock_msft": 1, "quote_msft": 1, "chart_msft_1y": 1, "supabase_snapshot": 1
        }, count_core_requests(counters1, log1)
        await sw02.assert_status_beside_price(p1, viewport["width"], f"{vp_name} live-quote-future")
        assert len(errs1) == 0 and len(cerrs1) == 0 and len(leaked1) == 0, f"{errs1} {cerrs1} {leaked1}"
    except Exception as exc:
        diag = await sw02.dump_diagnostics(p1, log1, errs1, cerrs1)
        raise AssertionError(f"live_quote_future: {exc} | {diag}") from exc
    finally:
        await ctx1.close()

    # Case B: live /api/stock has future timestamp.
    live_stock = clone_json(fixtures["stocks"]["MSFT"])
    live_stock["updated_at"] = FUTURE_ONE_DAY
    ctx2, p2, log2, leaked2, counters2, errs2, cerrs2 = await open_frozen_page(
        browser, base_url, fixtures, viewport,
        {
            "quote_fn": lambda s, n: (200, 10, live_quote),
            "stock_fn": lambda s, n: (200, 20, live_stock),
        },
        screenshot_dir=screenshot_dir,
    )
    try:
        await sw02.submit_ticker(p2, "MSFT")
        await p2.wait_for_function(
            "() => document.getElementById('market-data-status').getAttribute('data-status-mode') === 'live'",
            timeout=8000,
        )
        assert (await p2.inner_text("#display-price")).strip() == "$428.50"
        assert (await p2.text_content("#market-data-label") or "").strip() == "Live Market Data"
        assert (await p2.text_content("#market-data-status") or "").strip() == "Live · quote time unknown"
        assert await p2.get_attribute("#market-data-status", "data-timestamp") in (None, "")
        assert count_core_requests(counters2, log2) == {
            "stock_msft": 1, "quote_msft": 1, "chart_msft_1y": 1, "supabase_snapshot": 1
        }, count_core_requests(counters2, log2)
        await sw02.assert_status_beside_price(p2, viewport["width"], f"{vp_name} live-analysis-future")
        assert len(errs2) == 0 and len(cerrs2) == 0 and len(leaked2) == 0, f"{errs2} {cerrs2} {leaked2}"
    except Exception as exc:
        diag = await sw02.dump_diagnostics(p2, log2, errs2, cerrs2)
        raise AssertionError(f"live_analysis_future: {exc} | {diag}") from exc
    finally:
        await ctx2.close()


async def test_older_quote_with_future_chart_time(browser, base_url, fixtures, vp_name, viewport, screenshot_dir):
    snap = clone_json(fixtures["snapshots"]["MSFT_QUOTE_1030_CHART_1600"])
    snap["quote_updated_at"] = OLDER_QUOTE_UTC
    snap["chart_updated_at"] = FUTURE_CHART_TIME
    snap["analysis_updated_at"] = FUTURE_CHART_TIME
    snap["updated_at"] = FUTURE_CHART_TIME

    ctx, page, call_log, leaked, counters, errs, cerrs = await open_frozen_page(
        browser, base_url, fixtures, viewport,
        {
            "supabase_handler": lambda path, q, h: (200, [snap]),
            "quote_fn": lambda s, n: (503, 10, {"error": "503"}),
            "stock_fn": lambda s, n: (503, 10, {"error": "503"}),
        },
        screenshot_dir=screenshot_dir,
    )
    try:
        await sw02.submit_ticker(page, "MSFT")
        await page.wait_for_selector("#error-banner:not(.hidden)", timeout=8000)
        assert (await page.inner_text("#display-price")).strip() == "$421.10"
        assert (await page.text_content("#market-data-label") or "").strip() == "Market Data"
        assert await page.get_attribute("#market-data-status", "data-status-mode") == "cached-fallback"
        assert await page.get_attribute("#market-data-status", "data-timestamp") == OLDER_QUOTE_UTC
        chip_text = (await page.text_content("#market-data-status") or "").strip()
        assert chip_text == "Cached · 15 Dec 2026, 10:30 UTC (6d ago)", f"{vp_name}: got {chip_text!r}"
        assert "22 Dec" not in chip_text and "16:00" not in chip_text
        assert count_core_requests(counters, call_log) == {
            "stock_msft": 1, "quote_msft": 1, "chart_msft_1y": 0, "supabase_snapshot": 1
        }, count_core_requests(counters, call_log)
        await sw02.assert_status_beside_price(page, viewport["width"], f"{vp_name} older-quote-future-chart")
        await sw02.maybe_capture_screenshot(page, f"sw25_older_quote_{vp_name}")
        assert len(errs) == 0 and len(cerrs) == 0 and len(leaked) == 0, f"{errs} {cerrs} {leaked}"
    except Exception as exc:
        diag = await sw02.dump_diagnostics(page, call_log, errs, cerrs)
        raise AssertionError(f"{exc} | {diag}") from exc
    finally:
        await ctx.close()


async def test_valid_utc_quote_cached_and_live(browser, base_url, fixtures, vp_name, viewport, screenshot_dir):
    cached_stock = clone_json(fixtures["stocks"]["MSFT_CACHED"])
    cached_stock["_meta"]["cached_at"] = VALID_RECENT_UTC
    cached_quote = clone_json(fixtures["quotes"]["MSFT_CACHED"])
    cached_quote["updated_at"] = VALID_RECENT_UTC

    ctx1, p1, log1, leaked1, counters1, errs1, cerrs1 = await open_frozen_page(
        browser, base_url, fixtures, viewport,
        {
            "quote_fn": lambda s, n: (200, 10, cached_quote),
            "stock_fn": lambda s, n: (200, 20, cached_stock),
        },
        screenshot_dir=screenshot_dir,
    )
    try:
        await sw02.submit_ticker(p1, "MSFT")
        await p1.wait_for_function(
            "() => document.getElementById('market-data-status').getAttribute('data-status-mode') === 'cached-complete'",
            timeout=8000,
        )
        assert (await p1.inner_text("#display-price")).strip() == "$421.10"
        assert (await p1.text_content("#market-data-label") or "").strip() == "Market Data"
        assert await p1.get_attribute("#market-data-status", "data-timestamp") == VALID_RECENT_UTC
        assert (await p1.text_content("#market-data-status") or "").strip() == "Cached · 21 Dec 2026, 11:55 UTC (5m ago)"
        assert count_core_requests(counters1, log1) == {
            "stock_msft": 1, "quote_msft": 1, "chart_msft_1y": 1, "supabase_snapshot": 1
        }, count_core_requests(counters1, log1)
        await sw02.assert_status_beside_price(p1, viewport["width"], f"{vp_name} valid-utc-cached")
        assert len(errs1) == 0 and len(cerrs1) == 0 and len(leaked1) == 0, f"{errs1} {cerrs1} {leaked1}"
    except Exception as exc:
        diag = await sw02.dump_diagnostics(p1, log1, errs1, cerrs1)
        raise AssertionError(f"valid_utc_cached: {exc} | {diag}") from exc
    finally:
        await ctx1.close()

    live_quote = clone_json(fixtures["quotes"]["MSFT"])
    live_quote["updated_at"] = VALID_RECENT_UTC
    live_stock = clone_json(fixtures["stocks"]["MSFT"])
    live_stock["updated_at"] = VALID_RECENT_UTC
    ctx2, p2, log2, leaked2, counters2, errs2, cerrs2 = await open_frozen_page(
        browser, base_url, fixtures, viewport,
        {
            "quote_fn": lambda s, n: (200, 10, live_quote),
            "stock_fn": lambda s, n: (200, 20, live_stock),
        },
        screenshot_dir=screenshot_dir,
    )
    try:
        await sw02.submit_ticker(p2, "MSFT")
        await p2.wait_for_function(
            "() => document.getElementById('market-data-status').getAttribute('data-status-mode') === 'live'",
            timeout=8000,
        )
        assert (await p2.inner_text("#display-price")).strip() == "$428.50"
        assert (await p2.text_content("#market-data-label") or "").strip() == "Live Market Data"
        assert await p2.get_attribute("#market-data-status", "data-timestamp") == VALID_RECENT_UTC
        assert (await p2.text_content("#market-data-status") or "").strip() == "Live · 21 Dec 2026, 11:55 UTC"
        assert count_core_requests(counters2, log2) == {
            "stock_msft": 1, "quote_msft": 1, "chart_msft_1y": 1, "supabase_snapshot": 1
        }, count_core_requests(counters2, log2)
        await sw02.assert_status_beside_price(p2, viewport["width"], f"{vp_name} valid-utc-live")
        await sw02.maybe_capture_screenshot(p2, f"sw25_valid_live_{vp_name}")
        assert len(errs2) == 0 and len(cerrs2) == 0 and len(leaked2) == 0, f"{errs2} {cerrs2} {leaked2}"
    except Exception as exc:
        diag = await sw02.dump_diagnostics(p2, log2, errs2, cerrs2)
        raise AssertionError(f"valid_utc_live: {exc} | {diag}") from exc
    finally:
        await ctx2.close()


async def main_async(screenshot_dir=None):
    fixtures = sw02.load_fixtures()
    server, port = sw02.start_local_server()
    base_url = f"http://127.0.0.1:{port}"
    tests = [
        ("future_cached_snapshot_and_retry", test_future_cached_snapshot_and_retry),
        ("invalid_and_missing_dates", test_invalid_and_missing_dates),
        ("live_quote_and_analysis_future", test_live_quote_and_analysis_future_timestamp),
        ("older_quote_with_future_chart", test_older_quote_with_future_chart_time),
        ("valid_utc_quote_cached_and_live", test_valid_utc_quote_cached_and_live),
    ]
    failures = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            for vp_name, viewport in VIEWPORTS:
                for test_name, fn in tests:
                    label = f"{test_name}[{vp_name}]"
                    try:
                        t0 = time.monotonic()
                        await fn(browser, base_url, fixtures, vp_name, viewport, screenshot_dir)
                        print(f"PASS  {label} ({time.monotonic() - t0:.2f}s)", flush=True)
                    except Exception as exc:
                        print(f"FAIL  {label}: {exc}", file=sys.stderr, flush=True)
                        failures.append((label, str(exc)))
        finally:
            await browser.close()
            server.shutdown()

    if failures:
        print(f"\n{len(failures)} SW-25 test case(s) failed.", file=sys.stderr)
        sys.exit(1)
    print(f"\nAll {len(tests) * len(VIEWPORTS)} SW-25 test cases passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SW-25 Playwright quote clock verification")
    parser.add_argument("--screenshot-dir", default=None, help="Optional private scratch directory for screenshots")
    args = parser.parse_args()
    asyncio.run(main_async(screenshot_dir=args.screenshot_dir))
