"""Run from the project root with python tests/test_stock_v3.py /path/to/chromium.
For the standalone data fix, append --prices-only. All data is synthetic. No requests leave the browser.
"""
from pathlib import Path
from urllib.parse import urlparse
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OLD, NOW = '2026-09-20', '2026-12-24'
CHART = dict(dates=['2026-12-23', NOW], opens=[99, 100], closes=[100, 101],
             lows=[98, 99], highs=[101, 102])
research = '--prices-only' not in sys.argv
MODE = 'recovery'
calls = []

def handle(route):
    url = urlparse(route.request.url)
    path = url.path
    ticker = path.split('/')[-1]
    if url.hostname == 'stocks.test':
        f = (ROOT / path.lstrip('/')).resolve()
        if f.parent == ROOT and f.is_file():
            route.fulfill(path=f)
        else:
            route.abort()
        return
    data, status = {}, 200
    if 'runtime' in path:
        status = 503  # A broken readiness endpoint must not block the real data.
    if 'sethistock_public_snapshots' in path:
        data = [dict(ticker='AMZN', quote_updated_at=OLD, quote_payload=dict(current_price=253.71),
                     updated_at=NOW, analysis_updated_at=NOW, chart_updated_at=NOW)]
    if '/api/quote/' in path:
        data = dict(ticker=ticker, current_price=253.71, cached=True, quote_updated_at=OLD)
    if '/api/chart/' in path:
        data = CHART if MODE!='obsolete' else dict(CHART,dates=['2026-09-19',OLD])
    if '/api/stock/' in path:
        calls.append(ticker)
        if MODE != 'recovery' or len(calls)==1:
            status=503
        else:
            data = dict(ticker=ticker, current_price=101, chart_preview=CHART,
                        _meta=dict(served_from_cache=True), summary='<b>Sample</b>', peers=['MSFT'],
                        stats=dict(sethi_score=70, next_earnings='Oct 29 AMC',sethi_score_breakdown={'P/E Ratio < 25': True}),
                        financials=dict(years=['2024','2025'], revenue=[100,140], net=[-5,7], net_margin=[-5,5],fcf=[1,2]))
    if '/api/research/' in path:
        data=dict(ticker=ticker, earnings_reaction=dict(events=[dict(earnings_date='2026-10-29',
                  reported_eps=1.5,eps_estimate=1.2,surprise_pct=25,move_1d_pct=0)]))
    if '/api/drivers/' in path:
        data=dict(ticker='AMZN',verified=True,metric_label='Annual sales',observations=[
            dict(period_type='annual',unit_ref='usd',end='2025-12-31',value=120,
                 source_url='https://www.sec.gov/Archives/example')])
    if url.hostname in ['cdn.tailwindcss.com','cdn.plot.ly']:
        route.fulfill(body='',content_type='application/javascript')
        return
    route.fulfill(json=data,status=status,headers={'Access-Control-Allow-Origin':'*'})

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=str(Path(sys.argv[1]).resolve()),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':900})
    page.set_default_timeout(6000)
    page.clock.set_fixed_time("2026-12-27T16:00:00Z")
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('**/*',handle)
    page.add_init_script("""window.obsoleteSeen=false;
        new MutationObserver(()=>{
            if(document.querySelector('#display-price')?.textContent.includes('253.71')) window.obsoleteSeen=true;
        }).observe(document,{subtree:true,childList:true,characterData:true});""")
    def load():
        page.goto('https://stocks.test/sethistock.html?ticker=AMZN')
    def tab(i):
        page.locator(f'#intel [data-i="{i}"]').click()
    load()
    page.wait_for_function("window.__sethiStockLastAnalysisReady?.ticker==='AMZN'")
    if not research:
        assert page.locator('#intel').count()==0
    assert not page.evaluate('obsoleteSeen') and calls==['AMZN','AMZN']
    assert page.inner_text('#display-price')=='$101.00'
    assert 'Chart close · '+NOW in page.text_content('#market-data-status')
    if research:
        assert 'Quote time unknown' in page.inner_text('#intel')
        assert '<b>Sample</b>' in page.inner_text('#intel')
        assert not page.evaluate("currentMarketPayload({ticker:'MSFT',current_price:101},'AMZN')")
        assert not page.evaluate("currentMarketPayload({cached:true,current_price:101},'AMZN')")
        assert not page.evaluate("currentMarketPayload({ticker:'AMZN',quote_updated_at:'2026-09-20'},'AMZN')")
        page.locator('[data-do=drivers]').click()
        page.locator('#intel a').first.wait_for()
        tab(1)
        page.locator('#intel [data-key=net]').click()
        page.locator('[data-do=expand]').click()
        assert page.locator('#intel dialog').is_visible()
        page.keyboard.press('Escape')
        tab(2)
        page.locator('#intel [data-symbol=MSFT]').click()
        page.locator('#intel th',has_text='MSFT').wait_for()
        assert '40.0%' in page.inner_text('#intel')
        page.locator('#intel [data-do=remove]').click()
        assert 'MSFT' not in page.inner_text('#intel table')
        page.locator('.stock-score').click()
        assert '70' in page.inner_text('#intel .ix-ring')
        tab(4)
        page.locator('#intel td').first.wait_for()
        assert '25.0%' in page.inner_text('#intel') and 'Unconfirmed' in page.inner_text('#intel')
        page.evaluate("document.documentElement.dataset.theme='dark'")
        for width in (320,390,768,1440):
            page.set_viewport_size({'width':width,'height':860})
            for i in range(5):
                tab(i)
                assert page.locator('#intel').evaluate('r=>r.scrollWidth<=r.clientWidth+1'),(width,i)
    for MODE in ('close_only','obsolete'):
        load()
        page.wait_for_function("!document.querySelector('#error-banner').classList.contains('hidden')")
        assert not page.evaluate('obsoleteSeen')
        assert page.evaluate('state.price')==0
        assert page.locator('#intel').is_hidden()
        if MODE=='close_only':
            assert page.inner_text('#display-price')=='$101.00'
            assert 'Chart close' in page.text_content('#market-data-status')
        else:
            assert page.locator('#dashboard').is_hidden()
    assert not errors,errors
    browser.close()
    print('SW-75 freshness, recovery and partial failure passed.')
    if research:
        print('All five research views and four widths passed.')
