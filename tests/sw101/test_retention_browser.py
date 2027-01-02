from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BROWSER = '/usr/bin/google-chrome'


def main():
    executable = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BROWSER
    console_errors = []
    page_errors = []
    external_requests = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable, args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1440, 'height': 900}, color_scheme='light')
        page.set_default_timeout(5000)

        page.on('console', lambda msg: console_errors.append(msg.text) if msg.type == 'error' else None)
        page.on('pageerror', lambda err: page_errors.append(str(err)))

        def handle_route(route):
            url = route.request.url
            prefix = 'https://offline.test/'
            if not url.startswith(prefix):
                external_requests.append(url)
                return route.abort()
            rel = url[len(prefix):].split('?', 1)[0].split('#', 1)[0]
            if rel in ('', 'admin-retention', 'admin-retention/'):
                rel = 'admin-retention/index.html'
            target = (ROOT / rel).resolve()
            if not target.is_file() or not str(target).startswith(str((ROOT / 'admin-retention').resolve())):
                external_requests.append(url)
                return route.abort()
            return route.fulfill(path=str(target))

        page.route('**/*', handle_route)
        page.goto('https://offline.test/admin-retention/index.html', wait_until='domcontentloaded')
        page.locator('#retention-tbody tr').first.wait_for()

        # Verify zero tracking storage or cookies
        tracking = page.evaluate("""() => ({
            ls: window.localStorage.length,
            ss: window.sessionStorage.length,
            cookies: document.cookie
        })""")
        assert tracking == {'ls': 0, 'ss': 0, 'cookies': ''}, f'Unexpected tracking state: {tracking}'

        # Verify initial standard scenario KPIs & rows
        assert page.text_content('#kpi-w1-value') == '41.7%'
        assert page.text_content('#kpi-w4-value') == '23.2%'
        assert page.locator('#retention-tbody tr').count() == 9
        body_text = page.text_content('#retention-tbody')
        for expected_badge in ('Mature', 'Tiny sample', 'Missing data', 'Zero baseline', 'Immature'):
            assert expected_badge in body_text, f'Missing badge {expected_badge}'

        # Toggle exclude tiny samples via keyboard
        page.focus('#exclude-tiny-check')
        page.keyboard.press('Space')
        assert page.text_content('#kpi-w1-value') == '41.6%'
        assert page.text_content('#kpi-w4-value') == '23.3%'
        page.keyboard.press('Space')
        assert page.text_content('#kpi-w1-value') == '41.7%'

        # Filter cohorts via keyboard
        flagged_btn = page.locator('[data-filter="flagged"]')
        flagged_btn.focus()
        page.keyboard.press('Enter')
        assert flagged_btn.get_attribute('aria-pressed') == 'true'
        assert page.locator('#retention-tbody tr').count() == 6
        assert 'Showing 6 of 9' in page.text_content('#live-status')

        mature_btn = page.locator('[data-filter="mature"]')
        mature_btn.click()
        assert page.locator('#retention-tbody tr').count() == 6

        page.locator('[data-filter="all"]').click()
        assert page.locator('#retention-tbody tr').count() == 9

        # Switch scenarios
        page.select_option('#scenario-select', 'edgeCases')
        edge_text = page.text_content('#retention-tbody')
        assert 'Invalid data' in edge_text
        assert 'Duplicate' in edge_text
        assert 'Missing size' in edge_text
        assert 'NaN' not in page.text_content('body')

        page.select_option('#scenario-select', 'allImmature')
        assert page.text_content('#kpi-w1-value') == '—'
        assert page.text_content('#kpi-w4-value') == '—'
        assert page.locator('#retention-tbody tr').count() == 2

        page.select_option('#scenario-select', 'empty')
        assert 'No cohort aggregates are present in this dataset.' in page.text_content('#retention-tbody')

        # Back to standard for layout + theme tests
        page.select_option('#scenario-select', 'standard')
        assert page.locator('#retention-tbody tr').count() == 9

        # Verify in-browser retention module rejects impossible timestamps and respects Feb 28 / Mar 1 boundary
        browser_ts = page.evaluate("""() => {
            const R = window.SethiAdminRetention;
            const cohort = [{ cohortId: '2027-W07', cohortStart: '2027-02-15', cohortSize: 80, week1Returned: 20, week4Returned: null }];
            return {
                badCivil: R.toLondonCivilDate('2027-02-30T12:00:00Z'),
                leapCivil: R.toLondonCivilDate('2028-02-29T12:00:00Z'),
                rolloverCivil: R.toLondonCivilDate('2026-12-31T23:30:00-01:00'),
                badAnalysis: R.analyseRetentionCohorts(cohort, { asOfDate: '2027-02-30T12:00:00Z' }),
                feb28: R.analyseRetentionCohorts(cohort, { asOfDate: '2027-02-28' }),
                mar01: R.analyseRetentionCohorts(cohort, { asOfDate: '2027-03-01' })
            };
        }""")
        assert browser_ts['badCivil'] is None
        assert browser_ts['leapCivil'] == '2028-02-29'
        assert browser_ts['rolloverCivil'] == '2027-01-01'
        assert browser_ts['badAnalysis']['summary']['week1']['rate'] is None
        assert browser_ts['badAnalysis']['cohorts'][0]['week1']['status'] == 'invalid'
        assert browser_ts['badAnalysis']['cohorts'][0]['week1']['rate'] is None
        assert browser_ts['feb28']['cohorts'][0]['week1']['status'] == 'immature'
        assert browser_ts['feb28']['cohorts'][0]['week1']['rate'] is None
        assert browser_ts['mar01']['cohorts'][0]['week1']['rate'] == 25
        assert browser_ts['mar01']['summary']['week1']['formattedRate'] == '25.0%'

        # Keyboard toggle on methodology <details>
        summary = page.locator('.methodology summary')
        summary.focus()
        page.keyboard.press('Enter')
        assert page.locator('.methodology details').evaluate('el => el.open') is True

        # Test light and dark themes across 320, 390 and 1440 px
        for theme in ('light', 'dark'):
            theme_btn = page.locator(f'[data-theme-choice="{theme}"]')
            theme_btn.focus()
            page.keyboard.press('Enter')
            assert theme_btn.get_attribute('aria-pressed') == 'true'
            bg = page.evaluate('getComputedStyle(document.body).backgroundColor')
            if theme == 'dark':
                assert page.evaluate('document.documentElement.dataset.theme') == 'dark'
                assert bg == 'rgb(9, 19, 34)', f'Unexpected dark background: {bg}'
            else:
                assert page.evaluate('document.documentElement.dataset.theme') is None
                assert bg == 'rgb(245, 248, 251)', f'Unexpected light background: {bg}'

            for width in (320, 390, 1440):
                page.set_viewport_size({'width': width, 'height': 900})
                page.wait_for_timeout(40)
                metrics = page.evaluate("""() => {
                    const docOverflow = document.documentElement.scrollWidth > window.innerWidth;
                    const clipped = [];
                    for (const el of document.querySelectorAll('h1, h2, button, .kpi-card, .notice-banner')) {
                        const r = el.getBoundingClientRect();
                        if (r.right > window.innerWidth + 1 || r.left < -1) {
                            clipped.push(el.tagName + ':' + el.className);
                        }
                    }
                    const tableWrap = document.querySelector('.table-wrap');
                    const tableContained = tableWrap.getBoundingClientRect().right <= window.innerWidth + 1;
                    return { docOverflow, clipped, tableContained };
                }""")
                assert not metrics['docOverflow'], f'Horizontal overflow at {width}px ({theme})'
                assert not metrics['clipped'], f'Clipped elements at {width}px ({theme}): {metrics["clipped"]}'
                assert metrics['tableContained'], f'Table wrapper exceeds viewport at {width}px ({theme})'

        # Confirm zero tracking persisted after full journey
        tracking_after = page.evaluate("""() => ({
            ls: window.localStorage.length,
            ss: window.sessionStorage.length,
            cookies: document.cookie
        })""")
        assert tracking_after == {'ls': 0, 'ss': 0, 'cookies': ''}, f'Tracking written: {tracking_after}'

        browser.close()

    assert not external_requests, f'External requests attempted: {external_requests}'
    assert not console_errors, f'Console errors: {console_errors}'
    assert not page_errors, f'Page errors: {page_errors}'
    print('SW-101 browser checks passed (light & dark themes at 320, 390, 1440 px)')


if __name__ == '__main__':
    main()
