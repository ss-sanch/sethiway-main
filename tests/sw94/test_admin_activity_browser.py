"""Offline browser checks for SW-94 admin-activity standalone module and demo."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
MODULE_DIR = ROOT / 'admin-activity'
MIME_TYPES = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
}


def run_browser_suite(chromium_path: str) -> None:
    console_errors = []
    page_errors = []
    external_requests = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium_path, args=['--no-sandbox'])
        context = browser.new_context(color_scheme='light')
        page = context.new_page()
        page.set_default_timeout(5000)

        page.on('console', lambda msg: console_errors.append(msg.text) if msg.type == 'error' else None)
        page.on('pageerror', lambda err: page_errors.append(str(err)))

        def handle_route(route):
            url = route.request.url
            if not url.startswith('https://offline.test/'):
                external_requests.append(url)
                return route.abort()
            rel = url.removeprefix('https://offline.test/').split('?')[0]
            target = (ROOT / rel).resolve()
            if not str(target).startswith(str(MODULE_DIR.resolve())) or not target.is_file():
                return route.abort()
            return route.fulfill(
                content_type=MIME_TYPES.get(target.suffix, 'application/octet-stream'),
                body=target.read_bytes(),
            )

        page.route('**/*', handle_route)
        page.goto('https://offline.test/admin-activity/index.html', wait_until='domcontentloaded')
        page.locator('.sw-aa__table:not(.sw-aa__table--compact)').wait_for()

        # Verify accessible table structure
        accessibility_checks = page.evaluate("""() => {
            const table = document.querySelector('.sw-aa__table:not(.sw-aa__table--compact)');
            const caption = table.querySelector('caption');
            const colHeaders = [...table.querySelectorAll('thead th[scope="col"]')];
            const rowHeaders = [...table.querySelectorAll('tbody th[scope="row"]')];
            const region = document.querySelector('.sw-aa__table-wrap');
            const labels = [...document.querySelectorAll('label')].map(l => l.getAttribute('for'));
            return {
                hasCaption: Boolean(caption && caption.textContent.trim().length > 10),
                colCount: colHeaders.length,
                rowCount: rowHeaders.length,
                regionRole: region.getAttribute('role'),
                regionTabIndex: region.getAttribute('tabindex'),
                labels,
            };
        }""")
        assert accessibility_checks['hasCaption'], accessibility_checks
        assert accessibility_checks['colCount'] == 5, accessibility_checks
        assert accessibility_checks['rowCount'] == 5, accessibility_checks
        assert accessibility_checks['regionRole'] == 'region', accessibility_checks
        assert accessibility_checks['regionTabIndex'] == '0', accessibility_checks
        assert set(accessibility_checks['labels']) == {'demo-scenario', 'demo-timezone'}, accessibility_checks

        # Verify default steadyGrowth totals in table
        summary_rows = page.locator('.sw-aa__table:not(.sw-aa__table--compact) tbody tr')
        first_row_text = summary_rows.first.inner_text()
        assert '1,560' in first_row_text and '1,300' in first_row_text and '+20.0%' in first_row_text, first_row_text

        # Test scenario switches: missingDatesAndPartial, zeroBaseline, timezoneBoundary, insufficientHistory
        page.select_option('#demo-scenario', 'missingDatesAndPartial')
        notice_text = page.locator('.sw-aa__notice').inner_text()
        assert 'Missing daily aggregates' in notice_text, notice_text
        assert 'partial-marked day' in notice_text, notice_text
        partial_row = summary_rows.first.inner_text()
        assert 'Partial (5/7 vs 6/7)' in partial_row, partial_row

        page.select_option('#demo-scenario', 'zeroBaseline')
        zero_rows = summary_rows.all_inner_texts()
        active_members_row = next(r for r in zero_rows if 'Active members' in r)
        assert '+30' in active_members_row and 'Undefined % (0 baseline)' in active_members_row, active_members_row
        assert 'NaN' not in active_members_row and 'Infinity' not in active_members_row, active_members_row

        page.select_option('#demo-scenario', 'timezoneBoundary')
        london_sub = page.locator('.sw-aa__subtitle').inner_text()
        assert '23 Dec – 29 Dec 2026' in london_sub, london_sub
        page.select_option('#demo-timezone', 'Asia/Tokyo')
        tokyo_sub = page.locator('.sw-aa__subtitle').inner_text()
        assert '24 Dec – 30 Dec 2026' in tokyo_sub, tokyo_sub

        page.select_option('#demo-scenario', 'insufficientHistory')
        insufficient_row = summary_rows.first.inner_text()
        assert 'Insufficient data' in insufficient_row, insufficient_row

        # Reset to steadyGrowth for responsive & theme checks
        page.select_option('#demo-scenario', 'steadyGrowth')

        # Keyboard interaction: Tab to theme button, toggle dark mode, toggle daily breakdown details
        page.locator('#demo-theme-toggle').focus()
        page.keyboard.press('Enter')
        assert page.evaluate("document.documentElement.dataset.theme") == 'dark'
        assert page.get_attribute('#demo-theme-toggle', 'aria-pressed') == 'true'

        page.locator('.sw-aa__summary').focus()
        page.keyboard.press('Enter')
        assert page.evaluate("document.querySelector('.sw-aa__details').open") is True

        # Check responsive layout at 320, 390, 1440 in both themes
        for theme in ('dark', 'light'):
            if page.evaluate("document.documentElement.dataset.theme") != theme:
                page.click('#demo-theme-toggle')
            for width in (320, 390, 1440):
                page.set_viewport_size({'width': width, 'height': 900})
                page.wait_for_timeout(40)
                metrics = page.evaluate("""() => {
                    const docOverflow = document.documentElement.scrollWidth - window.innerWidth;
                    const cardRect = document.querySelector('.sw-aa').getBoundingClientRect();
                    const tableWrap = document.querySelector('.sw-aa__table-wrap');
                    const headerText = [...document.querySelectorAll('.sw-aa__th')].map(el => el.getBoundingClientRect());
                    const bg = getComputedStyle(document.body).backgroundColor;
                    const fg = getComputedStyle(document.body).color;
                    return {
                        docOverflow,
                        cardRightOverflow: cardRect.right - window.innerWidth,
                        tableScrollable: tableWrap.scrollWidth > tableWrap.clientWidth,
                        thClipped: headerText.some(r => r.width === 0 || r.height === 0),
                        bg,
                        fg,
                    };
                }""")
                assert metrics['docOverflow'] <= 1, (theme, width, metrics)
                assert metrics['cardRightOverflow'] <= 1, (theme, width, metrics)
                assert not metrics['thClipped'], (theme, width, metrics)
                assert metrics['bg'] != metrics['fg'], (theme, width, metrics)

        browser.close()

    assert not external_requests, f'Unexpected external requests: {external_requests}'
    assert not console_errors, f'Console errors: {console_errors}'
    assert not page_errors, f'Page errors: {page_errors}'
    print('SW-94 browser checks passed (320/390/1440 px, light/dark, keyboard, scenarios, time zones).')


if __name__ == '__main__':
    chrome_exe = sys.argv[1] if len(sys.argv) > 1 else '/usr/bin/google-chrome'
    run_browser_suite(chrome_exe)
