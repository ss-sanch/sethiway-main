"""Playwright end-to-end and regression tests for SethiPortfolio Backtest & Analytics.
Run from repo root: CHROMIUM=/usr/bin/google-chrome python3 tests/portfolio-analytics/journey.py
"""
from datetime import date, timedelta
from pathlib import Path
import json
import os
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PORTFOLIO_URL = (ROOT / 'sethiportfolio.html').as_uri()
QUANT_URL = (ROOT / 'sethiquant.html').as_uri()


def make_fixture():
    monthly_dates = [f'{y}-{m:02d}-01' for y in range(2015, 2027) for m in range(1, 13)][:143]  # 2015-01 to 2026-11
    daily_dates = [(date(2026, 12, 29) - timedelta(days=i)).isoformat() for i in reversed(range(365))]

    def handle(route):
        u = route.request.url
        if u.startswith('file:'):
            return route.continue_()
        if not u.startswith('https://sethistock-api.onrender.com/api/'):
            return route.abort()

        # Live trailing dividend endpoint (/api/stock/<ticker>)
        if '/api/stock/' in u:
            ticker = u.split('/api/stock/')[-1].split('?')[0]
            yields = {
                'MSFT': {'div_yield': '0.75%', 'next_dividend': '20 Feb 2027'},
                'NVDA': {'div_yield': '0.03%', 'next_dividend': 'N/A'},
                'AZN.L': {'div_yield': '2.40%', 'next_dividend': '14 Mar 2027'},
                'VWRP.L': {'div_yield': 'N/A', 'next_dividend': '--'}
            }
            return route.fulfill(json={'ticker': ticker, 'key_stats': yields.get(ticker, {'div_yield': 'N/A', 'next_dividend': 'N/A'})})

        monthly = '1mo' in u
        dates = list(monthly_dates if monthly else daily_dates)
        # VWRP.L simulates a Jul 2019 ETF launch (IPO constraint test)
        if 'VWRP.L' in u and monthly:
            dates = [d for d in dates if d >= '2019-07-01']
        # ISF.L simulates stale closes (missing last 30 days)
        if 'ISF.L' in u and not monthly:
            dates = dates[:-30]

        if 'USDGBP' in u:
            values = [0.80 + 0.0002 * i for i in range(len(dates))]
        elif 'EURGBP' in u:
            values = [0.85 + 0.0001 * i for i in range(len(dates))]
        elif 'NVDA' in u:
            # Volatile growth with a noticeable drawdown in the middle
            values = [100 * (1.03 ** i) * (0.72 if len(dates) // 2 <= i <= len(dates) // 2 + 8 else 1.0) for i in range(len(dates))]
        elif 'AZN.L' in u:
            # Quoted in pence (GBX)
            values = [10000 + i * 35 for i in range(len(dates))]
        elif 'ISF.L' in u:
            # Quoted in pence (GBX)
            values = [800 + i * 1.2 for i in range(len(dates))]
        elif 'SPY' in u:
            values = [200 + i * 2.1 for i in range(len(dates))]
        else:
            values = [100 + i * 1.4 + (3 if i % 2 == 0 else -1.5) for i in range(len(dates))]

        return route.fulfill(json={'dates': dates, 'closes': values})

    return handle


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get('CHROMIUM'),
            args=['--no-sandbox']
        )
        page = browser.new_page(viewport={'width': 1440, 'height': 940}, timezone_id='Europe/London')
        page.set_default_timeout(5000)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.clock.set_fixed_time('2026-12-30T10:00:00Z')
        page.route('**/*', make_fixture())
        page.route('**/portfolio-history.js*', lambda r: r.fulfill(body='', content_type='text/javascript'))

        def assert_clean(tag=''):
            assert not errors, (tag, errors)
            overflow = page.evaluate('document.documentElement.scrollWidth > innerWidth')
            assert not overflow, (tag, page.viewport_size, page.evaluate('document.documentElement.scrollWidth'))

        # 1. Create a real saved virtual portfolio in #mine first (for separation & Quant regression)
        page.goto(PORTFOLIO_URL)
        page.wait_for_selector('#plot svg')
        page.locator('[data-do="new"]').last.click()
        page.fill('#pname', 'Core Virtual')
        page.fill('#capital', '15000')
        page.click('[data-do="add:MSFT"]')
        page.fill('.position input', '7500')
        page.fill('#lookup', 'AZN.L')
        page.press('#lookup', 'Enter')
        page.locator('.position input').nth(1).fill('4500')
        page.click('#editor .primary')
        page.wait_for_function("document.querySelector('.name')?.textContent.includes('Core Virtual')")
        saved_before = page.evaluate("localStorage.getItem('sw-virtual-85:browser')")
        assert saved_before and 'Core Virtual' in saved_before

        # 2. Navigate to #backtest and verify default £10,000 simulation & hypothetical separation banner
        page.locator('.site-header__link[href="#backtest"]:visible, #tabs a[href="#backtest"]:visible').first.click()
        page.wait_for_selector('#bt-growth-plot svg')
        page.wait_for_selector('#bt-dd-plot svg')
        assert 'Separate from your virtual holdings' in page.locator('.bt-banner').inner_text()
        assert page.input_value('#bt-amount') == '10000'
        assert 'Growth of £10,000' in page.locator('#bt-results').inner_text()
        assert 'Drawdown (underwater)' in page.locator('#bt-results').inner_text()
        assert 'Contribution by holding' in page.locator('#bt-results').inner_text()
        assert 'Correlation matrix' in page.locator('#bt-results').inner_text()
        assert 'Sector, geographic & concentration exposures' in page.locator('#bt-results').inner_text()

        # 3. Keyboard inspection on growth and drawdown charts
        page.focus('#bt-growth-plot')
        page.keyboard.press('Home')
        assert page.locator('#bt-growth-plot').get_attribute('aria-valuenow') == '0'
        page.keyboard.press('ArrowRight')
        page.keyboard.press('Escape')
        assert page.locator('#bt-growth-plot .bt-tip').is_hidden()

        # 4. Customise weights, add VWRP.L (triggers IPO constraint when start date is 2016-01-01), enable quarterly rebalancing & 4% Rf
        page.select_option('#bt-add-select', 'VWRP.L')
        page.click('[data-bt="add-row"]')
        page.click('[data-bt="equal"]')
        page.wait_for_selector('#bt-growth-plot svg')
        assert 'Custom hypothetical weights' in page.locator('.bt-banner').inner_text()

        page.fill('#bt-start', '2016-01-01')
        page.locator('#bt-start').dispatch_event('change')
        page.wait_for_selector('.bt-notices .bt-notice.info')
        assert 'IPO / listing date constraint' in page.locator('#bt-results').inner_text()
        assert 'VWRP.L' in page.locator('.bt-notices .bt-notice.info').first.inner_text()

        page.click('[data-bt="rebalance:quarterly"]')
        page.wait_for_selector('#bt-growth-plot svg')
        assert 'Rebalancing impact' in page.locator('#bt-results').inner_text()
        assert 'Buy & hold' in page.locator('#bt-results').inner_text()

        page.fill('#bt-rf', '4')
        page.locator('#bt-rf').dispatch_event('change')
        page.wait_for_selector('#bt-rolling-plot svg')
        assert '4.00%' in page.locator('#bt-results').inner_text()

        # Switch rolling metric to Sharpe and exposure basis to End weights
        page.click('[data-bt="rtab:sharpe"]')
        page.wait_for_selector('#bt-rolling-plot svg')
        assert 'Rolling Sharpe ratio' in page.locator('#bt-results').inner_text()
        page.click('[data-bt="exp:end"]')
        assert 'ending (drifted)' in page.locator('#bt-results').inner_text()

        # 5. Load trailing dividend yields (supported + unavailable without fabrication)
        page.click('[data-bt="load-div"]')
        page.wait_for_function("document.querySelector('#bt-results').innerText.includes('2 of 3 holdings')")
        div_text = page.locator('#bt-results').inner_text()
        assert 'No double counting' in div_text
        assert 'Unavailable' in div_text  # VWRP.L yield unavailable, not fabricated

        # 6. Verify saved virtual portfolio was NEVER mutated by hypothetical backtest customisations!
        saved_after = page.evaluate("localStorage.getItem('sw-virtual-85:browser')")
        assert saved_after == saved_before, 'Hypothetical backtest must NEVER mutate saved virtual portfolios!'

        # 7. Test stale data warning on 1Y daily with ISF.L benchmark
        page.click('[data-bt="preset:1Y"]')
        page.wait_for_selector('#bt-growth-plot svg')
        page.select_option('#bt-benchmark', 'ISF.L')
        page.wait_for_selector('.bt-notices .bt-notice.warn')
        assert 'Stale price warning' in page.locator('#bt-results').inner_text()
        assert 'ISF.L' in page.locator('.bt-notices .bt-notice.warn').first.inner_text()

        # 8. Test dark & light theme + mobile responsive layout across 320px to 1440px
        page.click('#sw-appearance')
        page.click('#sw-modes [value="dark"]')
        assert page.get_attribute('html', 'data-theme') == 'dark'
        for w in (320, 390, 768, 1024, 1440):
            page.set_viewport_size({'width': w, 'height': 900})
            page.wait_for_timeout(80)
            assert_clean(f'dark-{w}')
            assert page.evaluate("document.querySelector('#tabs').scrollWidth <= document.querySelector('#tabs').clientWidth + 1"), f'tabs overflow at {w}'
        page.click('#sw-appearance')
        page.click('#sw-modes [value="light"]')
        assert page.get_attribute('html', 'data-theme') == 'light'
        assert_clean('light-1440')

        # 9. Regression: Quant integration from SethiPortfolio still opens the SAVED portfolio (Core Virtual), NOT custom backtest weights!
        page.set_viewport_size({'width': 1440, 'height': 940})
        page.locator('[data-do="quant"]').click()
        page.wait_for_url('**/sethiquant.html?mix=*')
        page.wait_for_selector('.cx-risk')
        quant_text = page.locator('.cx-risk').inner_text()
        assert 'Core Virtual' in quant_text, quant_text
        assert '£15,000.00' in quant_text, quant_text
        assert 'VWRP.L' not in quant_text, 'Custom backtest holding must not leak into saved Quant portfolio!'
        assert not errors, errors

        print('Passed Playwright E2E: £10k simulation, rebalancing, IPO/stale warnings, rolling Sharpe, correlation, exposures, dividends, dark/light mobile 320-1440px, saved isolation & Quant integration.')
        browser.close()


if __name__ == '__main__':
    main()
