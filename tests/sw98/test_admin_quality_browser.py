"""Offline headless Chromium tests for SW-98 admin-quality standalone demo."""

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
QUALITY_DIR = ROOT / "admin-quality"
DEFAULT_CHROME = "/opt/ms-playwright/chromium-1255/chrome-linux64/chrome"

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}


def run_browser_checks(executable_path=None):
    chrome_path = executable_path or (DEFAULT_CHROME if Path(DEFAULT_CHROME).exists() else None)
    with sync_playwright() as p:
        launch_kwargs = {"headless": True}
        if chrome_path:
            launch_kwargs["executable_path"] = chrome_path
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
                lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
            )

            def intercept(route):
                url = route.request.url
                prefix = "https://offline.test/admin-quality/"
                if not url.startswith(prefix):
                    external_requests.append(url)
                    return route.abort()
                rel = url[len(prefix):].split("?", 1)[0] or "index.html"
                target = (QUALITY_DIR / rel).resolve()
                if not target.is_file() or QUALITY_DIR.resolve() not in target.parents:
                    return route.abort()
                mime = MIME_TYPES.get(target.suffix, "application/octet-stream")
                return route.fulfill(content_type=mime, body=target.read_bytes())

            page.route("**/*", intercept)
            page.goto("https://offline.test/admin-quality/index.html")

            # Capture immutable baseline snapshot of fixture payload in browser memory.
            before_fixture_json = page.evaluate(
                "() => JSON.stringify(window.SethiWayAdminQualityFixtures.mixed_defects.payload)"
            )

            # 1. Verify accessible table markup and initial mixed-defects state.
            page.locator(".swq-table").wait_for()
            assert page.locator(".swq-table caption").count() == 1
            assert page.locator(".swq-table thead th[scope='col']").count() == 5
            assert page.locator(".swq-table tbody th[scope='row']").count() == 5
            assert "3 valid zero counts preserved" in page.locator(".swq-zero-note").inner_text()
            assert "5 of 5 metrics have warnings" in page.locator(".swq-status-banner").inner_text()

            # 2. Exercise category filter cards via keyboard and clear filter button.
            dup_card = page.locator("button.swq-filter-card[data-category='duplicate_daily']")
            dup_card.focus()
            page.keyboard.press("Enter")
            assert page.locator("button.swq-filter-card[data-category='duplicate_daily']").get_attribute("aria-pressed") == "true"
            assert page.locator(".swq-table tbody tr").count() == 1
            assert page.locator(".swq-table tbody tr").first.get_attribute("data-metric-row") == "daily_activity"

            page.locator("#swq-clear-filter").click()
            assert page.locator(".swq-table tbody tr").count() == 5

            # 3. Trigger per-metric recovery action via keyboard, inspect raw JSON, log request, and verify focus return.
            daily_action = page.locator("button[data-metric-action='daily_activity']")
            daily_action.focus()
            page.keyboard.press("Enter")
            page.locator("#swq-recovery-panel").wait_for()
            assert page.locator("button[data-metric-action='daily_activity']").get_attribute("aria-expanded") == "true"
            assert "Recovery action · Daily Activity Aggregates" in page.locator("#swq-recovery-heading").inner_text()
            assert page.locator("#swq-recovery-panel .swq-issue-item").count() == 2

            # Open untouched raw JSON disclosure.
            page.locator("#swq-recovery-panel .swq-raw-details summary").click()
            raw_text = page.locator("#swq-recovery-panel .swq-raw-pre").inner_text()
            assert '"events": 415' in raw_text

            # Log non-destructive recovery request.
            page.locator("#swq-log-recovery").click()
            assert page.locator("#swq-recovery-log-list li").count() == 1
            assert "Source data unaltered" in page.locator("#swq-recovery-log-list li").first.inner_text()

            # Close recovery panel and confirm focus returns to trigger button.
            page.locator("#swq-close-recovery").click()
            assert page.locator("#swq-recovery-panel").count() == 0
            assert page.evaluate("document.activeElement.getAttribute('data-metric-action')") == "daily_activity"

            # Verify original fixture payload was never mutated by validation or recovery actions.
            after_fixture_json = page.evaluate(
                "() => JSON.stringify(window.SethiWayAdminQualityFixtures.mixed_defects.payload)"
            )
            assert json.loads(after_fixture_json) == json.loads(before_fixture_json)

            # 4. Switch across all remaining synthetic fixtures.
            page.select_option("#demo-fixture", "healthy_with_zeros")
            assert page.locator(".swq-status-banner").get_attribute("data-status") == "healthy"
            assert "5 valid zero counts preserved" in page.locator(".swq-zero-note").inner_text()

            page.select_option("#demo-fixture", "duplicate_daily_bst")
            assert page.locator("button[data-category='duplicate_daily'] .swq-filter-value").inner_text() == "2"

            page.select_option("#demo-fixture", "malformed_timestamps")
            assert page.locator("button[data-category='malformed_timestamp'] .swq-filter-value").inner_text() == "5"

            page.select_option("#demo-fixture", "missing_counts_vs_zero")
            assert page.locator("button[data-category='missing_count'] .swq-filter-value").inner_text() == "4"
            assert "2 valid zero counts preserved" in page.locator(".swq-zero-note").inner_text()

            page.select_option("#demo-fixture", "stale_snapshots")
            assert page.locator("button[data-category='stale_snapshot'] .swq-filter-value").inner_text() == "3"

            # 5. Responsive layout & light/dark theme checks at 320, 390, and 1440 px (with recovery panel open).
            page.select_option("#demo-fixture", "mixed_defects")
            page.locator("button[data-metric-action='daily_activity']").click()
            page.locator("#swq-recovery-panel").wait_for()

            for theme in ("light", "dark"):
                if theme == "dark":
                    page.locator("#demo-theme").focus()
                    page.keyboard.press("Enter")
                assert page.evaluate("document.documentElement.dataset.theme") == theme

                body_bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
                if theme == "dark":
                    assert body_bg == "rgb(9, 19, 34)", f"Expected dark background, got {body_bg}"
                else:
                    assert body_bg == "rgb(245, 248, 251)", f"Expected light background, got {body_bg}"

                for width in (320, 390, 1440):
                    page.set_viewport_size({"width": width, "height": 900})
                    metrics = page.evaluate(
                        """() => {
                            const doc = document.documentElement;
                            const title = document.querySelector('.swq-title');
                            const cards = Array.from(document.querySelectorAll('.swq-filter-card'));
                            const panels = Array.from(document.querySelectorAll('.swq-panel'));
                            const anyOverflow = doc.scrollWidth > window.innerWidth;
                            const titleClipped = title.scrollWidth > title.clientWidth + 1;
                            const cardClipped = cards.some(el => el.getBoundingClientRect().right > window.innerWidth + 1);
                            const panelClipped = panels.some(el => el.getBoundingClientRect().right > window.innerWidth + 1);
                            return { anyOverflow, titleClipped, cardClipped, panelClipped, scrollWidth: doc.scrollWidth, innerWidth: window.innerWidth };
                        }"""
                    )
                    assert not metrics["anyOverflow"], f"{theme} {width}px overflow: {metrics}"
                    assert not metrics["titleClipped"], f"{theme} {width}px title clipped: {metrics}"
                    assert not metrics["cardClipped"], f"{theme} {width}px filter card clipped: {metrics}"
                    assert not metrics["panelClipped"], f"{theme} {width}px panel clipped: {metrics}"

                    if width == 320 and theme == "light":
                        page.locator(".swq-table-scroll").focus()
                        assert page.evaluate("document.activeElement.classList.contains('swq-table-scroll')")

                if theme == "dark":
                    page.locator("#demo-theme").click()
                    assert page.evaluate("document.documentElement.dataset.theme") == "light"

            assert external_requests == [], f"Unexpected external requests: {external_requests}"
            assert page_errors == [], f"Page errors: {page_errors}"
            assert console_errors == [], f"Console errors: {console_errors}"
            print("OK SW-98 offline browser checks (320/390/1440 px, light/dark, keyboard, recovery panel, non-mutation)")
        finally:
            browser.close()


if __name__ == "__main__":
    executable = sys.argv[1] if len(sys.argv) > 1 else None
    run_browser_checks(executable)
