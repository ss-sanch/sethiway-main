"""Offline browser checks. Run with python tests/test_sw78_drivers.py /path/to/chromium."""
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
KEYS = {
    'AMZN': ['aws_revenue','advertising_services_revenue','international_revenue'],
    'AAPL': ['iphone_revenue','services_revenue','wearables_home_accessories_revenue'],
    'V': ['payments_volume','processed_transactions','cross_border_volume_growth']
}
errors = []
fail = False
mismatch = False

def fixture(route):
    parsed = urlsplit(route.request.url)
    if parsed.path == '/':
        return route.fulfill(content_type='text/html',body="""<!doctype html><html data-tool="stock">
        <meta charset="utf-8"><link rel="stylesheet" href="/visual.css"><style>
        *{box-sizing:border-box}body{font:16px Arial}button{padding:0}</style>
        <button id="open">Open</button><script src="/sethistock-company-drivers.js"></script></html>""")
    if parsed.path in ('/visual.css','/sethistock-company-drivers.js','/sethistock-drivers.css'):
        return route.fulfill(path=ROOT/parsed.path[1:])
    if not parsed.path.startswith('/api/'):
        return route.abort()
    _,_,kind,ticker,*path = parsed.path.split('/')
    period = parse_qs(parsed.query).get('period',['quarterly'])[0]
    annual = period == 'annual'
    keys = KEYS[ticker]
    data = dict(ticker=ticker, company=ticker, period=period)
    if kind == 'sec':
        data['metrics']={'revenue':dict(unit='USD',series=[dict(start='2025-01-02' if mismatch else '2025-01-01',
            end='2025-12-31' if annual else '2025-03-31',value=100,unit='USD')])}
    elif path and path[0]=='history':
        key=path[-1]
        if fail and key==keys[1]:
            return route.fulfill(status=503,json={},headers={'Access-Control-Allow-Origin':'*'})
        rows=[dict(start=f'{y}-01-01',end=f'{y}-'+('12-31' if annual else '03-31'),
                   source_url='javascript:alert(0)',period_type='annual' if annual else 'quarter',value=v)
              for y,v in [(2021,0),(2022,10),(2023,None),(2024,20),(2025,[30,15,10][keys.index(key)])]]
        data.update(metric=key,verified=True,observations=rows)
    else:
        data['metrics']=[dict(key=k,label=k,unit='percent' if k.endswith('growth') else 'USD',
                              verified=True,display_format='percentage' if k.endswith('growth') else 'currency') for k in keys]
    route.fulfill(json=data,headers={'Access-Control-Allow-Origin':'*'})

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=sys.argv[1],args=['--no-sandbox'])
    p=browser.new_page(reduced_motion='reduce')
    p.set_default_timeout(3500)
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.route('**/*',fixture)
    p.goto('https://fixture.invalid/')
    def show(ticker):
        p.evaluate('symbol => SethiStockCompanyDrivers.open(symbol)',ticker)
    def click(selector):
        p.locator(selector).first.click()
    def content(selector):
        return p.locator(selector).inner_text()
    p.focus('#open')
    # Hold AWS back briefly and delay the annual prefetch through a period change.
    p.evaluate("""() => {
        const fetchReal = window.fetch;
        window.requestIdleCallback = fn => setTimeout(fn, 0);
        window.annualAWS = 0;
        window.fetch = async (url, opts) => {
            if (url.includes('/history/aws_revenue')) {
                if (url.includes('period=annual')) {
                    window.annualAWS++;
                    await new Promise(resolve => {window.releaseAnnual = resolve});
                } else await new Promise(resolve => setTimeout(resolve, 120));
            }
            return fetchReal(url, opts);
        };
    }""")
    show('AMZN')
    assert p.locator('[data-key=aws_revenue]').get_attribute('aria-pressed')=='true'
    p.wait_for_function("window.annualAWS===1")
    p.evaluate("() => { SethiStockCompanyDrivers.setPeriod('annual'); window.releaseAnnual() }")
    p.locator('.rd-caption',has_text='Dec 2025').wait_for()
    assert p.evaluate('window.annualAWS') == 1
    p.evaluate("SethiStockCompanyDrivers.setPeriod('quarterly')")
    click('[data-mode=stack]')
    assert 'Total revenue' in content('.rd-caption')
    assert '100.0%' in content('.rd-key')
    click('[data-part="2"]')
    assert '$45' in content('.rd-caption') and '45.0%' in content('.rd-key')
    click('[data-part="1"]')
    assert '$30' in content('.rd-caption') and '30.0%' in content('.rd-key')
    click('[data-all]')
    click('[data-mode=growth]')
    assert 'AWS' in content('.rd-note') and 'Advertising' in content('.rd-note')
    assert '2021' not in content('.rd-chart')
    click('[data-mode=values]')
    click('[data-key=aws_revenue]')
    assert '+50.0%' in content('[data-key=aws_revenue]')
    assert p.locator('.rd-sources a').count()==0
    for size in (320,390,768,1440):
        p.set_viewport_size(dict(width=size,height=800))
        for theme in ('dark','light'):
            p.evaluate('t=>document.documentElement.dataset.theme=t',theme)
            for mode in ('values','growth','mix'):
                click('[data-mode='+mode+']')
                p.locator('.rd-chart svg').wait_for()
                assert p.locator('.rd-scroll').evaluate('s=>s.scrollWidth<=s.clientWidth'), (size,theme,mode)
                if mode=='mix':
                    assert '70.0%' in content('.rd-key') and 'Advertising' not in content('.rd-key')
    click('.rd-expand')
    assert p.locator('dialog.rd-wide').count()==1
    p.locator('.rd-chart').press('Home')
    assert '2021' in content('.rd-caption')
    p.keyboard.press('Escape')
    assert p.evaluate('document.activeElement.id')=='open'
    show('AAPL')
    click('[data-mode=mix]')
    assert '45.0%' in content('.rd-key')
    mismatch=True
    p.evaluate('SethiStockCompanyDrivers.setPeriod("annual")')
    p.locator('.rd-caption',has_text='No total').wait_for()
    click('[data-mode=values]')
    assert 'Dec 2025' in content('.rd-caption')
    assert p.locator('.rd-sources tbody tr').nth(1).locator('td').nth(2).text_content()=='—'
    fail=True
    show('V')
    assert 'Retry' in content('#driver-status')
    fail=False
    click('[data-retry]')
    p.locator('[data-key=processed_transactions]:enabled').wait_for()
    click('[data-key=cross_border_volume_growth]')
    assert p.locator('[data-mode=mix]').is_hidden()
    assert '-10.0pp' in content('[data-key=cross_border_volume_growth]')
    p.evaluate("""() => {SethiStockCompanyDrivers.setPeriod('annual'); window.dispatchEvent(new Event('sethistock:analysis-start'))}""")
    assert not p.locator('dialog').is_visible()
    assert not errors,errors
    browser.close()
print('PASS: responsive views, year-on-year, mix, source filtering, period, retry, close and focus')
