from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
FUNNEL_DIR = ROOT / 'admin-funnel'


def main():
    executable = sys.argv[1] if len(sys.argv) > 1 else '/usr/bin/google-chrome'
    external_requests = []
    console_errors = []
    page_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable, args=['--no-sandbox'])
        context = browser.new_context(color_scheme='light')
        page = context.new_page()
        page.set_default_timeout(5000)

        page.on('console', lambda msg: console_errors.append(msg.text) if msg.type == 'error' else None)
        page.on('pageerror', lambda err: page_errors.append(str(err)))

        def handle_route(route):
            url = route.request.url
            if not url.startswith('https://offline.test/admin-funnel/'):
                external_requests.append(url)
                return route.abort()
            rel = url.split('https://offline.test/admin-funnel/', 1)[1].split('?')[0] or 'index.html'
            target = (FUNNEL_DIR / rel).resolve()
            if not str(target).startswith(str(FUNNEL_DIR.resolve())) or not target.is_file():
                external_requests.append(url)
                return route.abort()
            route.fulfill(path=str(target))

        page.route('**/*', handle_route)
        page.goto('https://offline.test/admin-funnel/index.html', wait_until='domcontentloaded')
        page.locator('#integrity-title').wait_for()

        # 1. Verify default Matched cohort fixture renders accurately
        assert 'Same-cohort conversion verified' in page.locator('#integrity-title').inner_text()
        assert page.locator('#kpi-grid').inner_text().find('1,200') != -1
        assert page.locator('#funnel-table-body').inner_text().find('65.0%') != -1
        assert page.locator('#funnel-table-body').inner_text().find('19.5%') != -1
        assert page.locator('#funnel-table-body').inner_text().find('9.8%') != -1

        # 2. Switch to Unrelated event counts via preset button
        page.locator('[data-preset-id="unrelated-events"]').click()
        assert 'Unrelated event counts' in page.locator('#integrity-title').inner_text()
        assert page.locator('#funnel-bars .bar-track').count() == 0
        table_text = page.locator('#funnel-table-body').inner_text()
        assert 'Disabled' in table_text
        assert '%' not in table_text
        assert '%' not in page.locator('#kpi-grid').inner_text()
        assert '%' not in page.locator('#funnel-bars').inner_text()
        for raw in ('420', '1,150', '310', '580'):
            assert raw in table_text

        # 3. Switch to Impossible cohort fixture
        page.locator('[data-preset-id="impossible-cohort"]').click()
        assert 'Impossible cohort ratios detected and disabled' in page.locator('#integrity-title').inner_text()
        table_text = page.locator('#funnel-table-body').inner_text()
        assert 'Disabled' in table_text
        assert '130.' not in table_text
        assert '128.' not in table_text

        # 4. Switch to Zero & missing fixture
        page.locator('[data-preset-id="zero-and-missing"]').click()
        assert 'Incomplete or zero-baseline cohort' in page.locator('#integrity-title').inner_text()
        table_text = page.locator('#funnel-table-body').inner_text()
        assert 'Missing' in table_text
        assert 'NaN' not in table_text
        assert 'Infinity' not in table_text

        # 5. Interactive input check and reset
        page.locator('[data-preset-id="cohort-baseline"]').click()
        page.fill('#input-visits', '100')
        page.fill('#input-toolOpens', '120')
        assert 'Impossible cohort ratios detected and disabled' in page.locator('#integrity-title').inner_text()

        # Keyboard test: focus basis toggle and press Space to switch to unrelated events
        unrelated_btn = page.locator('[data-basis-option="unrelated_events"]')
        unrelated_btn.focus()
        page.keyboard.press('Space')
        assert unrelated_btn.get_attribute('aria-pressed') == 'true'
        assert 'Unrelated event counts' in page.locator('#integrity-title').inner_text()
        assert page.locator('#funnel-bars .bar-track').count() == 0

        # 5b. Revision check: 80/40/20/10 with missing, null, unknown, unrelated_events vs explicit same_cohort
        review_counts = {'visits': 80, 'toolOpens': 40, 'firstWatchlistSave': 20, 'returnVisits': 10}
        for label, payload in (
            ('missing', {'counts': review_counts}),
            ('null', {'countingBasis': None, 'counts': review_counts}),
            ('unknown', {'countingBasis': 'unknown_basis', 'counts': review_counts}),
            ('unrelated_events', {'countingBasis': 'unrelated_events', 'counts': review_counts}),
        ):
            page.evaluate('(s) => window.AdminFunnelView.setScenario(s)', payload)
            assert page.locator('#funnel-bars .bar-track').count() == 0, f'{label}: cohort bars must be suppressed'
            kpi_text = page.locator('#kpi-grid').inner_text()
            bars_text = page.locator('#funnel-bars').inner_text()
            tbody_text = page.locator('#funnel-table-body').inner_text()
            assert '80' in kpi_text, f'{label}: raw visits count must remain in KPI'
            assert '%' not in kpi_text, f'{label}: KPI must suppress percentages'
            assert '%' not in bars_text, f'{label}: bars section must suppress percentages'
            assert '%' not in tbody_text, f'{label}: table must suppress percentages'
            for expected_count in ('80', '40', '20', '10'):
                assert expected_count in bars_text, f'{label}: raw count {expected_count} missing in bars'
                assert expected_count in tbody_text, f'{label}: raw count {expected_count} missing in table'

        # Click explicit Same-cohort conversion button on 80/40/20/10
        page.locator('[data-basis-option="same_cohort"]').click()
        assert 'Same-cohort conversion verified' in page.locator('#integrity-title').inner_text()
        assert page.locator('#funnel-bars .bar-track').count() == 4
        widths = page.evaluate("Array.from(document.querySelectorAll('#funnel-bars .bar-fill')).map(el => el.style.width)")
        assert widths == ['100%', '50%', '25%', '12.5%'], f'Unexpected bar widths: {widths}'
        assert '12.5%' in page.locator('#kpi-grid').inner_text()
        rows_text = [
            page.locator('#funnel-table-body tr').nth(i).inner_text()
            for i in range(4)
        ]
        assert '50.0%' in rows_text[1]
        assert '50.0%' in rows_text[2] and '25.0%' in rows_text[2]
        assert '50.0%' in rows_text[3] and '12.5%' in rows_text[3]

        # Reset button restores baseline fixture
        page.locator('#reset-fixture-btn').click()
        assert 'Same-cohort conversion verified' in page.locator('#integrity-title').inner_text()
        assert page.input_value('#input-visits') == '1200'

        # Expand methodology disclosure via keyboard
        summary = page.locator('.method-details summary')
        summary.focus()
        page.keyboard.press('Enter')
        assert page.locator('.method-details').evaluate('el => el.open') is True

        # 6. Check themes (Match, Dark, Light) and responsive widths (320, 390, 1440)
        for theme in ('light', 'dark', 'match'):
            if theme == 'match':
                page.emulate_media(color_scheme='dark')
            page.locator(f'[data-theme-option="{theme}"]').click()
            expected = 'dark' if theme in ('dark', 'match') else 'light'
            assert page.evaluate('document.documentElement.dataset.theme') == expected

            bg = page.evaluate('getComputedStyle(document.body).backgroundColor')
            fg = page.evaluate('getComputedStyle(document.body).color')
            assert bg != fg, f'Background and foreground should differ in {theme} theme'

            for width in (320, 390, 1440):
                page.set_viewport_size({'width': width, 'height': 900})
                page.wait_for_timeout(40)
                overflow = page.evaluate(
                    'document.documentElement.scrollWidth - document.documentElement.clientWidth'
                )
                assert overflow <= 0, f'Horizontal overflow {overflow}px at {width}px ({theme})'

                clipped = page.evaluate("""() => {
                    const issues = [];
                    for (const sel of ['.funnel-header h1', '.theme-switch', '#reset-fixture-btn']) {
                        const el = document.querySelector(sel);
                        if (!el) continue;
                        const r = el.getBoundingClientRect();
                        if (r.right > window.innerWidth + 1 || r.left < -1) {
                            issues.push(sel);
                        }
                    }
                    return issues;
                }""")
                assert not clipped, f'Clipped elements at {width}px ({theme}): {clipped}'

        browser.close()

    assert not external_requests, f'Unexpected external/network requests: {external_requests}'
    assert not console_errors, f'Console errors: {console_errors}'
    assert not page_errors, f'Page errors: {page_errors}'
    print('SW-99 offline browser tests passed across 320, 390 and 1440 px in light, dark and match themes')


if __name__ == '__main__':
    main()
