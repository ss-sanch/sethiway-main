"""Offline browser checks for SW-90 (SethiPortfolio saved history, sectors, rollover, stale data and view switches).

Run from the repository root:
    CHROMIUM=/usr/bin/google-chrome python3 tests/sw90/test_history_reliability.py
Optional `--strict` fails with a non-zero exit code if any known finding is reproduced.
"""
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = "https://offline.test/"
PAGE_URL = ROOT + "sethiportfolio.html"
API_PREFIX = "https://sethistock-api.onrender.com/api/"

MODEL_EXPECTATIONS = [
    (0, "Global core", 4, "28 Dec 2026", False),
    (1, "The big seven", 7, "28 Dec 2026", False),
    (2, "Dividend mix", 5, "28 Dec 2026", False),
    (3, "AI infrastructure", 5, "28 Dec 2026", False),
    (4, "Across the Atlantic", 2, "24 Dec 2026", True),
    (5, "Four seasons", 4, "28 Dec 2026", False),
]

SECTOR_NAMES = [
    "Technology",
    "Financials",
    "Health care",
    "Consumer discretionary",
    "Consumer staples",
    "Energy",
    "Industrials",
    "Utilities",
    "Materials",
    "Real estate",
    "Communication services",
]


def make_daily_dates(end_date: date, count: int = 375) -> list[str]:
    return [(end_date - timedelta(days=i)).isoformat() for i in reversed(range(count))]


def make_monthly_dates(start_year: int, end_year: int, end_month: int = 12) -> list[str]:
    dates = []
    for y in range(start_year, end_year + 1):
        max_m = end_month if y == end_year else 12
        for m in range(1, max_m + 1):
            dates.append(f"{y}-{m:02d}-01")
    return dates


def create_harness(browser, width: int, height: int, initial_time: str = "2026-12-30T16:00:00Z", theme: str = "light"):
    ctx = browser.new_context(
        viewport={"width": width, "height": height},
        timezone_id="Europe/London",
        reduced_motion="reduce",
    )
    page = ctx.new_page()
    page.set_default_timeout(5000)
    page.clock.install(time=initial_time)

    state = {
        "mode": "hold",  # "hold" | "fail" | "custom"
        "held": [],
        "api_requests": [],
        "external_requests": [],
        "page_errors": [],
        "custom_responder": None,
    }
    page.on("pageerror", lambda err: state["page_errors"].append(str(err)))

    def handle_route(route):
        url = route.request.url
        parsed = urlsplit(url)
        if parsed.hostname == "offline.test":
            rel = parsed.path.lstrip("/")
            fp = Path(rel)
            if not fp.is_file():
                return route.abort()
            if rel == "sethiway-members.js":
                return route.fulfill(body="", content_type="text/javascript")
            return route.fulfill(path=str(fp))
        if url.startswith(API_PREFIX):
            state["api_requests"].append(url)
            if state["mode"] == "hold":
                state["held"].append(route)
                return None
            if state["mode"] == "custom" and state["custom_responder"]:
                return state["custom_responder"](route)
            return route.fulfill(status=503, body="")
        state["external_requests"].append(url)
        return route.abort()

    page.route("**/*", handle_route)
    if theme == "dark":
        page.add_init_script("localStorage.setItem('sethiway-theme', 'dark')")

    def nav(section: str):
        page.locator(f'.site-header__link[href="#{section}"]:visible, #tabs a[href="#{section}"]:visible').first.click()

    def release_held_fail():
        for route in list(state["held"]):
            route.fulfill(status=503, body="")
            state["held"].remove(route)

    def release_held_json(dates: list[str], price_base: float = 120.0, fx_value: float = 0.8):
        for route in list(state["held"]):
            if "USDGBP" in route.request.url:
                vals = [fx_value] * len(dates)
            else:
                vals = [round(price_base + i * 0.25, 4) for i in range(len(dates))]
            route.fulfill(json={"dates": dates, "closes": vals})
            state["held"].remove(route)

    def check_layout():
        assert not state["page_errors"], f"Unexpected page errors: {state['page_errors']}"
        assert not state["external_requests"], f"Unexpected non-API external requests: {state['external_requests']}"
        overflow = page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert overflow, f"Horizontal overflow at {width}x{height} on {page.url}"

    return ctx, page, state, nav, release_held_fail, release_held_json, check_layout


def check_growth_example(browser, width: int, height: int):
    ctx, page, state, nav, release_fail, _, check_layout = create_harness(browser, width, height)
    try:
        page.goto(PAGE_URL)
        page.wait_for_selector("#plot svg")
        assert page.locator(".name").inner_text() == "Growth portfolio"
        assert page.locator("#content").get_attribute("aria-busy") == "false"
        assert page.locator("#source").inner_text() == "Updating prices…"
        assert "30 Dec 2025 – 24 Dec 2026" in page.locator(".plotnote").inner_text()
        assert "Latest shared date may be stale." in page.locator(".warn").inner_text()
        assert len(state["held"]) == 8  # MSFT, NVDA, AMZN, VWRP.L, JPM, META, SPY, USDGBP=X
        check_layout()

        # Fail held requests -> label transitions to Saved history without losing dated chart
        release_fail()
        page.wait_for_function("document.querySelector('#source')?.innerText.includes('Saved history')")
        assert page.locator("#plot svg").is_visible()
        assert "30 Dec 2025 – 24 Dec 2026" in page.locator(".plotnote").inner_text()
        assert page.locator(".holdings tbody tr").count() == 7
        check_layout()

        # Switch to 5Y and 10Y monthly saved history (held -> failed)
        for label, expected_range, expect_warn in [
            ("5Y", "30 Nov 2021 – 30 Nov 2026", None),
            ("10Y", "31 Jul 2019 – 30 Nov 2026", "Limited common history."),
        ]:
            page.locator(f'[data-do="period:{label}"]').click()
            page.wait_for_function(f"document.querySelector('.plotnote')?.innerText.includes('{expected_range}')")
            assert page.locator("#source").inner_text() == "Updating prices…"
            if expect_warn:
                assert expect_warn in page.locator(".warn").inner_text()
            else:
                assert page.locator(".warn").count() == 0
            release_fail()
            page.wait_for_function("document.querySelector('#source')?.innerText.includes('Saved history')")
            assert expected_range in page.locator(".plotnote").inner_text()
            check_layout()
    finally:
        ctx.close()


def check_six_model_portfolios(browser, width: int, height: int):
    ctx, page, state, nav, release_fail, _, check_layout = create_harness(browser, width, height)
    try:
        page.goto(PAGE_URL)
        page.wait_for_selector("#plot svg")
        release_fail()

        # 1. Compare Growth against each of the 6 models
        for idx, name, _, _, _ in MODEL_EXPECTATIONS:
            nav("explore")
            page.wait_for_selector(".models")
            page.locator(f'[data-do="model:{idx}"]').click()
            page.locator(f'[data-do="against:m:{idx}"]').click()
            page.wait_for_selector("#plot svg")
            assert page.locator("#source").inner_text() == "Updating prices…"
            assert "30 Dec 2025 – 24 Dec 2026" in page.locator(".plotnote").inner_text()
            assert name in page.locator(".tablepanel").inner_text()
            release_fail()
            page.wait_for_function("document.querySelector('#source')?.innerText.includes('Saved history')")
            assert "30 Dec 2025 – 24 Dec 2026" in page.locator(".plotnote").inner_text()
            check_layout()

        # 2. Copy and save each of the 6 models into My portfolio
        for idx, name, holding_count, end_label, expect_stale in MODEL_EXPECTATIONS:
            nav("explore")
            page.wait_for_selector(".models")
            page.locator(f'[data-do="copy:{idx}"]').click()
            page.click("#editor .primary")
            page.wait_for_selector("#plot svg")
            assert page.locator(".name").inner_text() == name
            assert page.locator("#source").inner_text() == "Updating prices…"
            assert f"30 Dec 2025 – {end_label}" in page.locator(".plotnote").inner_text()
            assert page.locator(".holdings tbody tr").count() == holding_count
            if expect_stale:
                assert "Latest shared date may be stale." in page.locator(".warn").inner_text()
            else:
                assert page.locator(".warn").count() == 0
            release_fail()
            page.wait_for_function("document.querySelector('#source')?.innerText.includes('Saved history')")
            assert f"30 Dec 2025 – {end_label}" in page.locator(".plotnote").inner_text()
            check_layout()
    finally:
        ctx.close()


def check_eleven_sectors_zero_requests(browser, width: int, height: int):
    ctx, page, state, nav, release_fail, _, check_layout = create_harness(
        browser, width, height, initial_time="2026-12-31T23:55:00Z"
    )
    try:
        page.goto(PAGE_URL)
        page.wait_for_selector("#plot svg")
        release_fail()
        before = len(state["api_requests"])

        nav("sectors")
        page.wait_for_selector(".quilt")
        assert len(state["api_requests"]) == before, "Completed-year sectors view must not send market requests"
        assert page.locator(".quilt tbody tr").count() == 11
        quilt_text = page.locator(".quilt").inner_text()
        for sector in SECTOR_NAMES:
            assert sector in quilt_text, f"Missing sector: {sector}"
        assert "US sectors · 2016–2025" in page.locator(".quilt h2").inner_text()
        assert page.locator("#source").inner_text() == "Market history"
        assert page.locator(".warn").count() == 0
        check_layout()

        for span_label, expected_years in [("5Y", "2021–2025"), ("20Y", "2006–2025"), ("10Y", "2016–2025")]:
            page.locator(f'[data-do="span:{span_label}"]').click()
            page.wait_for_function(f"document.querySelector('.quilt h2')?.innerText.includes('{expected_years}')")
            assert len(state["api_requests"]) == before
            assert page.locator(".quilt tbody tr").count() == 11
            check_layout()

        # Sorting by year and opening a sector detail dialog also stay 100% offline
        page.locator('[data-do="rank:0"]').click()
        page.locator('[data-do="sector:XLK"]').click()
        assert "Technology" in page.locator("dialog").inner_text()
        page.keyboard.press("Escape")
        assert len(state["api_requests"]) == before
    finally:
        ctx.close()


def check_year_rollover_and_stale(browser, width: int, height: int, findings: list[str]):
    # A. Sectors rollover 2026-12-31 -> 2027-01-01 + older-year response check
    ctx, page, state, nav, release_fail, release_json, check_layout = create_harness(
        browser, width, height, initial_time="2026-12-31T23:55:00Z"
    )
    try:
        page.goto(PAGE_URL + "#sectors")
        page.wait_for_selector(".quilt")
        assert len(state["api_requests"]) == 0

        # Roll over to 2027-01-01T00:05:00Z
        page.clock.set_fixed_time("2027-01-01T00:05:00Z")
        nav("mine")
        page.wait_for_selector("#plot svg")
        release_fail()

        before = len(state["api_requests"])
        nav("sectors")
        page.wait_for_selector(".quilt")
        assert len(state["api_requests"]) - before == 12
        assert page.locator("#source").inner_text() == "Updating history…"
        assert "US sectors · 2016–2025" in page.locator(".quilt h2").inner_text()
        assert "Latest shared date may be stale." in page.locator(".warn").inner_text()

        # Held requests fail -> Saved history + stale warning preserved
        release_fail()
        page.wait_for_function("document.querySelector('#source')?.innerText.includes('Saved history')")
        assert "US sectors · 2016–2025" in page.locator(".quilt h2").inner_text()
        assert "Latest shared date may be stale." in page.locator(".warn").inner_text()
        check_layout()

        # Refresh after switching away and back: deliver completed 2026 data
        nav("mine")
        page.wait_for_selector("#plot svg")
        release_fail()
        nav("sectors")
        page.wait_for_selector(".quilt")
        release_json(make_monthly_dates(2005, 2026, 12))
        page.wait_for_function("document.querySelector('.quilt h2')?.innerText.includes('2017–2026')")
        assert page.locator("#source").inner_text() == "Market history"
        assert page.locator(".warn").count() == 0
        check_layout()
    finally:
        ctx.close()

    # B. Reproduce sectors older-year overwrite bug on a clean 2027-01-01 tab
    ctx, page, state, nav, release_fail, release_json, check_layout = create_harness(
        browser, width, height, initial_time="2027-01-01T00:05:00Z"
    )
    try:
        page.goto(PAGE_URL + "#sectors")
        page.wait_for_selector(".quilt")
        assert "US sectors · 2016–2025" in page.locator(".quilt h2").inner_text()
        # Market returns complete series ending 2024-12-01 (older than packaged 2025)
        release_json(make_monthly_dates(2005, 2024, 12))
        page.wait_for_timeout(200)
        h2_after = page.locator(".quilt h2").inner_text()
        src_after = page.locator("#source").inner_text()
        if "2015–2024" in h2_after and src_after == "Market history":
            findings.append(
                f"[{width}x{height}] Sectors 2027 rollover: market response ending 2024-12-01 overwrote saved 2016–2025 "
                f"with '{h2_after}' and changed source label to '{src_after}' (portfolio-studio.js lacks a "
                "latest-year regression guard on view==='sectors')."
            )
    finally:
        ctx.close()

    # C. Cache/sessionStorage invalidation across rollover, partial Dec 2026 monthly bar, and 2027-01-05 stale checks
    ctx, page, state, nav, release_fail, release_json, check_layout = create_harness(
        browser, width, height, initial_time="2026-12-30T16:00:00Z"
    )
    try:
        page.goto(PAGE_URL)
        page.wait_for_selector("#plot svg")
        release_json(make_daily_dates(date(2026, 12, 31), 375))
        # Today is 2026-12-30, so 2026-12-30 and 2026-12-31 must be excluded as partial/future bars
        page.wait_for_function("document.querySelector('#source')?.innerText.includes('Market history')")
        assert "29 Dec 2026" in page.locator(".plotnote").inner_text()
        assert page.locator(".warn").count() == 0

        # Click 5Y on 2026-12-30 -> Dec 2026 monthly bar (2026-12-31) is excluded as partial
        page.locator('[data-do="period:5Y"]').click()
        page.wait_for_function("document.querySelector('.plotnote')?.innerText.includes('Shared months')")
        release_json(make_monthly_dates(2016, 2026, 12))
        page.wait_for_function("document.querySelector('#source')?.innerText.includes('Market history')")
        assert "30 Nov 2021 – 30 Nov 2026" in page.locator(".plotnote").inner_text()

        # Roll forward to 2027-01-01: cached 2026-12-30 entry must NOT satisfy today='2027-01-01'
        page.clock.set_fixed_time("2027-01-01T00:05:00Z")
        before = len(state["api_requests"])
        nav("compare")
        page.wait_for_selector("#plot svg")
        assert len(state["api_requests"]) > before
        assert page.locator("#source").inner_text() == "Updating prices…"
        release_json(make_monthly_dates(2016, 2026, 12))
        page.wait_for_function("document.querySelector('.plotnote')?.innerText.includes('31 Dec 2026')")
        assert page.locator("#source").inner_text() == "Market history"

        # Roll forward to 2027-01-05 without new live data for Global core (28 Dec) & Growth 5Y (30 Nov)
        page.clock.set_fixed_time("2027-01-05T12:00:00Z")
        page.evaluate("sessionStorage.clear()")
        page.goto(PAGE_URL)
        page.wait_for_selector("#plot svg")
        release_fail()
        page.wait_for_function("document.querySelector('#source')?.innerText.includes('Saved history')")
        assert "Latest shared date may be stale." in page.locator(".warn").inner_text()
        page.locator('[data-do="period:5Y"]').click()
        page.wait_for_function("document.querySelector('.plotnote')?.innerText.includes('30 Nov 2026')")
        release_fail()
        page.wait_for_function("document.querySelector('#source')?.innerText.includes('Saved history')")
        assert "Latest shared date may be stale." in page.locator(".warn").inner_text()
        check_layout()
    finally:
        ctx.close()


def check_stale_and_older_responses(browser, width: int, height: int, findings: list[str]):
    ctx, page, state, nav, release_fail, release_json, check_layout = create_harness(browser, width, height)
    try:
        # 1. Copy Global core (saved ends 28 Dec 2026), then feed older market data (18 Dec 2026) -> must keep 28 Dec and label Saved history
        page.goto(PAGE_URL + "#explore")
        page.wait_for_selector(".models")
        page.locator('[data-do="copy:0"]').click()
        page.click("#editor .primary")
        page.wait_for_selector("#plot svg")
        assert "30 Dec 2025 – 28 Dec 2026" in page.locator(".plotnote").inner_text()
        release_json(make_daily_dates(date(2026, 12, 18), 375))
        page.wait_for_function("document.querySelector('#source')?.innerText.includes('Saved history')")
        assert "30 Dec 2025 – 28 Dec 2026" in page.locator(".plotnote").inner_text()
        assert page.locator(".warn").count() == 0

        # Also check holding detail modal label when #source is 'Saved history'
        page.locator('[data-do="detail:VT"]').click()
        dialog_text = page.locator("dialog").inner_text()
        if "Market history" in dialog_text:
            findings.append(
                f"[{width}x{height}] Holding detail dialog displays 'Market history · 30 Dec 2025 – 28 Dec 2026' "
                "even while #source reports 'Saved history' after failed/rejected refresh."
            )
        page.keyboard.press("Escape")

        # 2. Uncached custom portfolio (ORCL, not in PortfolioHistory) receiving stale 15 Dec 2026 market data
        page.locator('[data-do="new"]').click()
        page.fill("#pname", "Oracle Check")
        page.fill("#capital", "10000")
        page.fill("#lookup", "ORCL")
        page.press("#lookup", "Enter")
        page.fill(".position input", "10000")
        page.click("#editor .primary")
        page.wait_for_selector(".waiting")
        assert page.locator("#content").get_attribute("aria-busy") == "true"
        release_json(make_daily_dates(date(2026, 12, 15), 375))
        page.wait_for_selector("#plot svg")
        assert page.locator("#source").inner_text() == "Market history"
        assert "15 Dec 2026" in page.locator(".plotnote").inner_text()
        assert "Latest shared date may be stale." in page.locator(".warn").inner_text()
        check_layout()
    finally:
        ctx.close()


def check_delayed_response_after_view_switch(browser, width: int, height: int, theme: str = "light"):
    ctx, page, state, nav, release_fail, release_json, check_layout = create_harness(
        browser, width, height, theme=theme
    )
    try:
        # 1. Start on #mine (held), switch to #sectors (2026, 0 requests, 'Market history'), release delayed #mine 503 and 200
        page.goto(PAGE_URL)
        page.wait_for_selector("#plot svg")
        mine_held = list(state["held"])
        state["held"].clear()
        assert page.locator("#source").inner_text() == "Updating prices…"

        nav("sectors")
        page.wait_for_selector(".quilt")
        assert len(state["held"]) == 0
        for r in mine_held:
            r.fulfill(status=503, body="")
        page.wait_for_timeout(150)
        assert page.locator(".quilt h2").inner_text() == "US sectors · 2016–2025"
        assert page.locator("#source").inner_text() == "Market history"

        # 2. Switch back to #mine (held), switch to 5Y (held), release delayed 1Y 200 OK -> 5Y must stay Shared months & Updating prices…
        nav("mine")
        page.wait_for_selector("#plot svg")
        held_1y = list(state["held"])
        state["held"].clear()
        page.locator('[data-do="period:5Y"]').click()
        page.wait_for_function("document.querySelector('.plotnote')?.innerText.includes('Shared months')")
        held_5y = list(state["held"])
        state["held"].clear()

        dates_1y = make_daily_dates(date(2026, 12, 29), 375)
        for r in held_1y:
            vals = [0.8] * len(dates_1y) if "USDGBP" in r.request.url else [250 + i for i in range(len(dates_1y))]
            r.fulfill(json={"dates": dates_1y, "closes": vals})
        page.wait_for_timeout(150)
        assert "Shared months" in page.locator(".plotnote").inner_text()
        assert page.locator("#source").inner_text() == "Updating prices…"

        # 3. Switch to #explore while 5Y is held, release 5Y 200 OK -> #explore untouched
        nav("explore")
        page.wait_for_selector(".models")
        dates_5y = make_monthly_dates(2016, 2026, 11)
        for r in held_5y:
            vals = [0.8] * len(dates_5y) if "USDGBP" in r.request.url else [150 + i for i in range(len(dates_5y))]
            r.fulfill(json={"dates": dates_5y, "closes": vals})
        page.wait_for_timeout(150)
        assert page.locator(".model").count() == 6

        # 4. #compare with uncached QQQ (no saved history, Loading matching prices...), switch to #sectors, release QQQ 200 OK (stale Nov 15) and 503
        nav("compare")
        page.wait_for_selector("#plot svg")
        release_fail()
        page.locator('[data-do="bench"]').last.click()
        page.check('[value="QQQ"]')
        page.click("#choose .primary")
        page.wait_for_selector(".waiting")
        qqq_held = list(state["held"])
        state["held"].clear()
        nav("sectors")
        page.wait_for_selector(".quilt")
        stale_qqq = make_daily_dates(date(2026, 11, 15), 375)
        for i, r in enumerate(qqq_held):
            if i % 2 == 0:
                vals = [0.8] * len(stale_qqq) if "USDGBP" in r.request.url else [500 + j for j in range(len(stale_qqq))]
                r.fulfill(json={"dates": stale_qqq, "closes": vals})
            else:
                r.fulfill(status=503, body="")
        page.wait_for_timeout(200)
        assert page.locator(".quilt h2").inner_text() == "US sectors · 2016–2025"
        assert page.locator("#content").get_attribute("aria-busy") == "false"

        # 5. In 2027-01-01, #sectors held ('Updating history…') -> switch to #sanchit -> release #sectors 503 -> #sanchit untouched
        page.clock.set_fixed_time("2027-01-01T00:05:00Z")
        nav("explore")
        page.wait_for_selector(".models")
        nav("sectors")
        page.wait_for_selector(".quilt")
        sec_held = list(state["held"])
        state["held"].clear()
        assert page.locator("#source").inner_text() == "Updating history…"
        nav("sanchit")
        page.wait_for_selector(".founder")
        for r in sec_held:
            r.fulfill(status=503, body="")
        page.wait_for_timeout(150)
        assert page.locator(".founder").is_visible()
        assert page.locator("#content").get_attribute("aria-busy") == "false"
        check_layout()
    finally:
        ctx.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true", help="Fail if any known finding is reproduced.")
    args = parser.parse_args()

    chromium = os.environ.get("CHROMIUM")
    findings: list[str] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium, args=["--no-sandbox"])
        try:
            for label, width, height in [("mobile", 390, 844), ("desktop", 1440, 940)]:
                check_growth_example(browser, width, height)
                check_six_model_portfolios(browser, width, height)
                check_eleven_sectors_zero_requests(browser, width, height)
                check_year_rollover_and_stale(browser, width, height, findings)
                check_stale_and_older_responses(browser, width, height, findings)
                check_delayed_response_after_view_switch(browser, width, height, theme="light")
                print(f"PASS {label} ({width}x{height}): Growth, 6 models, 11 sectors, rollover, stale, delayed view switches")

            # Narrow mobile (320px) and dark theme checks
            check_growth_example(browser, 320, 720)
            check_eleven_sectors_zero_requests(browser, 320, 720)
            check_delayed_response_after_view_switch(browser, 390, 844, theme="dark")
            check_delayed_response_after_view_switch(browser, 1440, 940, theme="dark")
            print("PASS narrow mobile (320x720) and dark theme (390x844, 1440x940)")
        finally:
            browser.close()

    if findings:
        print("\nFindings reproduced:")
        for item in dict.fromkeys(findings):
            print(" -", item)
        if args.strict:
            sys.exit(1)


if __name__ == "__main__":
    main()
