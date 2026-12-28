"""Browser checks for the shared design, dashboard controls and research history.

Run from the repository root with python tests/test_sw71_visual.py /path/to/chromium.
No network, session or real market data required.
"""
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def local(route):
    url = urlsplit(route.request.url)
    path = Path(url.path.lstrip('/'))
    if url.netloc != 'preview.test' or len(path.parts) != 1 or not path.is_file():
        return route.abort()
    route.fulfill(path=path)


def verify(browser):
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    page.route('**/*', local)
    page.set_default_timeout(4000)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    def visit(name):
        page.goto('https://preview.test/' + name + '.html')
        page.wait_for_selector('#sw-appearance')

    page.clock.install()
    visit("index")
    page.clock.fast_forward(12500)
    card = page.locator('.company-example')
    assert card.get_attribute('data-ticker') == 'AAPL'
    card.hover()
    page.clock.fast_forward(13000)
    assert card.get_attribute('data-ticker') == 'AAPL'
    page.locator('.series-picker button').last.click()
    page.locator('.company-switch button').nth(2).click()
    assert page.locator('.reading strong').inner_text() == '$132.17B'
    assert page.locator('.company-head a').get_attribute('href').endswith('ticker=GOOGL')
    assert '0001652044' in page.locator('.source-line a').get_attribute('href')
    page.locator('.columns button').first.press('End')
    page.locator('.columns button').last.press('ArrowLeft')
    assert 'FY2024' in page.locator('.reading').inner_text()
    page.mouse.move(1, 1)
    page.evaluate('document.activeElement.blur()')
    page.clock.fast_forward(14000)
    assert card.get_attribute('data-ticker') == 'MSFT'
    page.locator('.rotation').click()
    page.clock.fast_forward(13000)
    assert card.get_attribute('data-ticker') == 'MSFT'
    page.locator('.rotation').click()
    page.clock.fast_forward(13000)
    assert card.get_attribute('data-ticker') == 'AAPL'
    page.emulate_media(reduced_motion='reduce')
    visit('index')
    page.clock.fast_forward(14000)
    assert card.get_attribute('data-ticker') == 'MSFT'
    assert 'Play' in page.locator('.rotation').get_attribute('aria-label')
    print('Company rotation, pause, reduced motion, keyboard navigation and sources passed')

    visit('sethiquant')
    total = page.locator('#allocation-total')
    assert total.inner_text() == '100%'
    page.fill('#weight-0', '23')
    assert total.inner_text() == '93%'
    assert page.locator('#allocation-caption').inner_text() == 'Target 100%'
    page.fill('#ticker-0', '<b>stock</b>')
    assert not page.locator('#allocation-key b').count()
    page.evaluate("renderPositions([['MSFT', 65], ['AAPL', 35]])")
    assert total.inner_text() == '100%'
    assert page.locator('#allocation-key li').count() == 2
    print('Allocation totals, edited positions, safe text and imported positions passed')

    visit('sethistock')
    page.evaluate("SethiStockStart.recordRecent('MSFT')")
    page.reload()
    assert page.locator('#start-recent-list strong').inner_text() == 'MSFT'
    page.click('#start-clear-recent')
    assert page.locator('#start-recent-group').is_hidden()
    assert page.evaluate("document.activeElement.id") == 'ticker-input'
    page.evaluate("""async () => {
        for (let i=0;i<14;i++) await SethiWayMembers.setTicker('TEST'+i, true);
    }""")
    next_button = page.get_by_role('button', name='More saved tickers')
    next_button.click()
    page.wait_for_function("document.querySelector('#watchlist-container').scrollLeft > 0")
    print('Recent searches, clear, focus recovery and watchlist overflow passed')
    assert not errors, errors


if __name__ == '__main__':
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=sys.argv[1], args=['--no-sandbox'])
        verify(browser)
        browser.close()
