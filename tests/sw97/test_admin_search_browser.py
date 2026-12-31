from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SEARCH_DIR = ROOT / "admin-search"

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}


def run_browser_checks(chromium_path: str | None) -> None:
    with sync_playwright() as p:
        launch_kwargs = {"args": ["--no-sandbox"]}
        if chromium_path:
            launch_kwargs["executable_path"] = chromium_path
        browser = p.chromium.launch(**launch_kwargs)

        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.set_default_timeout(5000)

            page_errors = []
            console_errors = []
            external_requests = []

            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text)
                if msg.type == "error"
                else None,
            )

            def intercept(route):
                url = route.request.url
                prefix = "https://offline.test/admin-search/"
                if not url.startswith(prefix):
                    external_requests.append(url)
                    return route.abort()
                rel = url[len(prefix) :].split("?", 1)[0] or "index.html"
                target = (SEARCH_DIR / rel).resolve()
                if not target.is_file() or SEARCH_DIR.resolve() not in target.parents:
                    return route.abort()
                mime = MIME_TYPES.get(target.suffix, "application/octet-stream")
                return route.fulfill(content_type=mime, body=target.read_bytes())

            page.route("**/*", intercept)
            page.goto("https://offline.test/admin-search/index.html")

            # 1. Verify accessible table structure and initial tie rendering.
            page.locator(".sws-table").wait_for()
            assert page.locator(".sws-table caption").count() == 1
            col_headers = page.locator(".sws-table thead th[scope='col']")
            assert col_headers.count() == 5
            assert page.locator(".sws-table tbody th[scope='row']").count() == 8
            assert "AAPL, MSFT" in page.locator("[data-kpi='leader']").inner_text()
            assert page.locator("[data-kpi='total']").inner_text() == "150"
            assert page.locator(".sws-table thead th[aria-sort='descending']").count() == 1

            # 2. Exercise sorting via keyboard Enter and aria-sort updates.
            ticker_sort = page.locator("button[data-sort='ticker']")
            ticker_sort.focus()
            page.keyboard.press("Enter")
            assert (
                page.locator(".sws-table thead th").nth(1).get_attribute("aria-sort")
                == "ascending"
            )
            first_ticker = page.locator(".sws-table tbody th[scope='row']").first.inner_text()
            assert first_ticker == "AAPL"
            assert page.evaluate("document.activeElement.getAttribute('data-sort')") == "ticker"

            # Return to default count descending sort.
            page.locator("button[data-sort='count']").click()
            assert (
                page.locator(".sws-table thead th").nth(2).get_attribute("aria-sort")
                == "descending"
            )

            # 3. Exercise Top-N limit, filter input and Clear button.
            page.select_option("select[id$='-limit']", "5")
            assert page.locator(".sws-table tbody tr").count() == 5
            page.select_option("select[id$='-limit']", "all")

            filter_input = page.locator("input[type='search']")
            filter_input.fill("NVDA")
            assert page.locator(".sws-table tbody tr").count() == 1
            assert page.locator(".sws-table tbody th[scope='row']").inner_text() == "NVDA"
            page.locator("[data-action='clear-filter']").click()
            assert page.locator(".sws-table tbody tr").count() == 8

            # 4. Switch across small sample, missing counts, missing-only, long symbols and empty.
            page.select_option("#demo-scenario", "small_sample")
            assert "Small sample" in page.locator(".sws-badge").inner_text()
            assert page.locator("[data-kpi='total']").inner_text() == "11"

            page.select_option("#demo-scenario", "missing_and_invalid")
            assert page.locator(".sws-row--missing").count() == 3
            assert page.locator("[data-kpi='total']").inner_text() == "38"
            assert page.locator("[data-kpi='leader']").inner_text() == "MSFT"
            # Toggle missing rows off and back on.
            page.locator("input[id$='-missing']").uncheck()
            assert page.locator(".sws-row--missing").count() == 0
            page.locator("input[id$='-missing']").check()
            assert page.locator(".sws-row--missing").count() == 3

            page.select_option("#demo-scenario", "missing_only")
            assert "Missing counts only" in page.locator(".sws-badge").inner_text()
            assert page.locator("[data-kpi='top3']").inner_text() == "—"

            page.select_option("#demo-scenario", "empty")
            assert page.locator(".sws-empty-row").count() == 1

            # 5. Responsive layout & theme checks at 320, 390, and 1440 px with long symbols.
            page.select_option("#demo-scenario", "long_symbols_and_ties")
            for theme in ("light", "dark"):
                if theme == "dark":
                    page.locator("#demo-theme").focus()
                    page.keyboard.press("Enter")
                assert page.evaluate("document.documentElement.dataset.theme") == theme

                for width in (320, 390, 1440):
                    page.set_viewport_size({"width": width, "height": 900})
                    metrics = page.evaluate(
                        """() => {
                            const doc = document.documentElement;
                            const panel = document.querySelector('.sws-panel');
                            const title = document.querySelector('.sws-title');
                            const kpis = Array.from(document.querySelectorAll('.sws-kpi'));
                            const anyOverflow = doc.scrollWidth > window.innerWidth;
                            const panelClipped = panel.getBoundingClientRect().right > window.innerWidth + 1;
                            const titleClipped = title.scrollWidth > title.clientWidth + 1;
                            const kpiClipped = kpis.some(el => el.getBoundingClientRect().right > window.innerWidth + 1);
                            return { anyOverflow, panelClipped, titleClipped, kpiClipped, scrollWidth: doc.scrollWidth, innerWidth: window.innerWidth };
                        }"""
                    )
                    assert not metrics["anyOverflow"], f"{theme} {width}px overflow: {metrics}"
                    assert not metrics["panelClipped"], f"{theme} {width}px panel clipped: {metrics}"
                    assert not metrics["titleClipped"], f"{theme} {width}px title clipped: {metrics}"
                    assert not metrics["kpiClipped"], f"{theme} {width}px KPI clipped: {metrics}"

                    if width == 320 and theme == "light":
                        page.locator("input[type='search']").fill("BRK")
                        assert page.locator("[data-action='clear-filter']").is_visible()
                        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                        page.locator("[data-action='clear-filter']").focus()
                        page.keyboard.press("Enter")
                        assert page.locator(".sws-table tbody tr").count() == 5
                        page.locator(".sws-table-wrap").focus()
                        assert page.evaluate("document.activeElement.classList.contains('sws-table-wrap')")

                if theme == "dark":
                    page.locator("#demo-theme").click()
                    assert page.evaluate("document.documentElement.dataset.theme") == "light"

            assert external_requests == [], f"Unexpected external requests: {external_requests}"
            assert page_errors == [], f"Page errors: {page_errors}"
            assert console_errors == [], f"Console errors: {console_errors}"
            print("OK SW-97 offline browser checks (desktop/mobile 320/390/1440, light/dark, keyboard, ties, missing, small sample)")
        finally:
            browser.close()


if __name__ == "__main__":
    executable = sys.argv[1] if len(sys.argv) > 1 else None
    run_browser_checks(executable)
