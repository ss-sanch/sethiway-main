"""Offline regression. Run python tests/test_stock_studio.py /path/to/chromium."""
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
hits = []
delayed = []
headers = {"Access-Control-Allow-Origin": "*"}
annual = [
    dict(end="2024-06-30", revenue=80e9, net=15e9, cash=12e9),
    dict(end="2025-06-30", revenue=100e9, net=20e9, cash=10e9, debt=5e9, ocf=12e9, capex=-2e9)
]


def handle(route):
    u = urlparse(route.request.url)
    path = u.path
    key = path.split('/')[-1]
    if u.hostname == 'stocks.test':
        f = (ROOT / path.lstrip('/')).resolve()
        if f.parent == ROOT and f.is_file():
            return route.fulfill(path=f)
        return route.abort()
    if u.hostname in ['cdn.tailwindcss.com', 'cdn.plot.ly']:
        return route.fulfill(body='', content_type='application/javascript')
    hits.append(path)
    data, status = {}, 200
    if '/api/stock/' in path or '/api/quote/' in path:
        data = dict(ticker=key,current_price=120, change=1, pct_change=.84,
                    shares=1e9,fcf=10e9,quote_currency='USD',
                    reporting_currency='EUR' if key=='XYZ' else 'USD',
                    annual_rows=annual, peers=['AAA','BBB'], stats=dict(pe='15',eps='8'),
                    financials=dict(years=['2024','2025'],revenue=[80e9,100e9],net=[15e9,20e9]))
    if '/api/details/' in path:
        if key=='quarterly':
            return route.fulfill(json={},status=503,headers=headers)
        if key=='annual':
            return route.fulfill(json=dict(kind=key,ticker=path.split('/')[-2],rows=annual), headers=headers)
        if '/XYZ/' not in path:
            delayed.append(route)
            return
        data = dict(kind=key,ticker='XYZ',rows=[dict(name='<em>Fund</em>',shares=100,end='2026-09-30')])
    if '/api/peers' in path:
        tickers=parse_qs(u.query)['tickers'][0].split(',')
        data=dict(results=[dict(ticker=t,current_price=25,stats=dict(pe='20',pb='N/A')) for t in tickers])
    if '/api/sec/' in path:
        status=404
    route.fulfill(json=data,status=status,headers=headers)


with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=str(Path(sys.argv[1]).resolve()),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':900})
    page.set_default_timeout(8000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('**/*',handle)
    page.goto('https://stocks.test/sethistock.html')
    def tab(name):
        page.locator('.site-header__link[data-stock-page="'+name+'"]').click()
    def action(name):
        page.locator('[data-ss="'+name+'"]').first.click()
    def stock(t):
        page.evaluate('t=>loadTicker(t)',t)
        page.wait_for_function('t=>window.__sethiStockLastAnalysisReady?.ticker===t',arg=t)
        page.wait_for_function('!document.querySelector("#search-btn").disabled')
    tab('competitors')
    assert 'Choose a stock first' in page.inner_text('#stock-nav-hint')
    stock('TEST')
    assert '/api/peers' not in hits and not any('/api/details/' in x for x in hits)
    assert page.locator('#ss-charts').is_visible()
    tab('key-metrics')
    assert page.locator('#ss-charts').is_hidden()
    assert page.locator('#comparisons [data-financial-card]').count()==4
    assert page.locator('.ss-column').count()==2
    # Compare against the shared theme, so changes to visual.css do not need new RGB snapshots.
    for mode in ('dark', 'light'):
        page.emulate_media(color_scheme=mode)
        page.wait_for_function("m => document.documentElement.dataset.theme === m", arg=mode)
        mismatches = page.evaluate("""() => {
            const root = getComputedStyle(document.documentElement);
            const probe = document.createElement('div');
            document.body.append(probe);
            const failures = [];
            for (const [selector, property, token] of [
                ['body','backgroundColor','--sw-bg'],
                ['#ss-fin .ss-card','backgroundColor','--sw-card'],
                ['#ss-fin .ss-summary','backgroundColor','--sw-inset'],
                ['.site-header__link[aria-current]','color','--sw-link'],
                ['#search-btn','backgroundColor','--blue'],
                ['.stock-toolbar h1 span','color','--stock'],
                ['.ss-symbol','color','--stock']
            ]) {
                probe.style.color = root.getPropertyValue(token);
                const expected = getComputedStyle(probe).color;
                const actual = getComputedStyle(document.querySelector(selector))[property];
                if (actual !== expected) failures.push({selector, property, expected, actual});
            }
            probe.remove();
            return failures;
        }""")
        assert not mismatches, (mode, mismatches)

    def check_phone_width(container, child):
        for width in (320, 390, 650):
            page.set_viewport_size(dict(width=width, height=850))
            parent = page.locator(container).bounding_box()['width']
            assert page.locator(child).first.bounding_box()['width'] >= parent * 0.95, (width, child)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.set_viewport_size(dict(width=1440, height=900))
    def beside(left, right):
        a = page.locator(left).first.bounding_box()
        b = page.locator(right).first.bounding_box()
        assert a['x'] + a['width'] <= b['x'] and b['y'] < a['y'] + a['height'], (a,b)

    check_phone_width('.ss-graph', '.ss-plot')
    beside('#ss-fin .ss-statement', '#ss-fin .ss-scroll')
    page.locator('.ss-column').first.focus()
    assert 'FY 2024' in page.inner_text('.ss-inspect')
    assert '+25.0%' in page.inner_text('#ss-fin')
    action('type:balance')
    assert '—' in page.inner_text('#ss-fin table')
    # A revenue-only history must never trap readers on an empty balance sheet.
    page.evaluate("""() => {
        const dates=Array.from({length:15},(_,i)=>(2011+i)+'-06-30');
        StockStudio.history('TEST',{period:'annual',sourceType:'sec',dates,
            revenue:dates.map((_,i)=>1e9*(1+i)),metricUnits:{revenue:'USD'}});
    }""")
    action('source:sec')
    assert 'no matching rows' in page.inner_text('#ss-fin')
    action('source:detailed')
    assert page.locator('#ss-fin table').is_visible()
    action('type:income')
    action('source:sec')
    page.wait_for_selector('.ss-period-nav')
    page.get_by_role('button',name='Show older periods').press('Enter')
    page.wait_for_function("document.querySelector('#ss-fin .ss-scroll').scrollLeft>0")
    page.get_by_role('button',name='Show newer periods').press('Enter')
    page.wait_for_function("document.querySelector('#ss-fin .ss-scroll').scrollLeft<1")
    assert page.locator('#ss-fin thead th').count()==16
    action('source:detailed')
    action('period:quarterly')
    page.wait_for_selector('[data-ss="retry:quarterly"]')
    assert not page.locator('#ss-fin table').count()
    tab('valuation')
    assert 'Model value' in page.inner_text('#ss-result')
    action('save')
    page.wait_for_selector('#valuation-lbo-details')
    assert page.locator('#lbo-irr').count()==1
    page.wait_for_function("document.querySelector('#ss-sweep i') !== null")
    page.fill('#lbo-years','3')
    assert page.locator('#ss-sweep i').count()==4
    page.fill('#lbo-years','2.5')
    assert page.inner_text('#lbo-irr')=='—' and not page.locator('#ss-sweep i').count()
    page.fill('#lbo-years','5')
    assert page.locator('#ss-sweep i').count()==6
    # Substitute only the plot surface. The fixture still drives the full financial calculation.
    page.evaluate("window.Plotly={newPlot: () => Promise.resolve()}")
    tab('competitors')
    page.wait_for_function('document.querySelector("#competitors").innerText.includes("20.00×")')
    assert hits.count('/api/peers')==1
    page.wait_for_selector('#ss-study .ss-profile')
    assert '20.00×' in page.inner_text('.ss-benchmark aside')
    check_phone_width('.ss-tracks', '.ss-track-row')
    beside('.ss-benchmark','#competitors>.ss-card>.ss-scroll')
    page.wait_for_selector('.ss-latest')
    assert page.inner_text('.ss-latest small') == 'Year ending in 2025'
    assert page.locator('.ss-latest strong').all_text_contents() == ['+25.0%'] * 3
    action('study:price')
    page.wait_for_selector('[data-ss="refresh-study"]')
    page.wait_for_function("!document.querySelector('#ss-study').innerText.includes('Loading company history')")
    assert 'Comparable history is unavailable' in page.inner_text('#ss-study')
    assert page.locator('.ss-latest').count() == 0
    page.evaluate("delete window.Plotly")
    tab('ownership')
    page.wait_for_timeout(120)
    assert delayed
    stock('XYZ')
    page.wait_for_selector('#ss-holders table')
    delayed[0].fulfill(json=dict(ticker='TEST',kind='holders',rows=[dict(name='OLD FUND',shares=100)]),headers=headers)
    page.wait_for_timeout(100)
    beside('#ss-holders','#extra')
    assert page.locator('#extra [aria-label="Insider trades"]').get_attribute('tabindex')=='0'
    assert 'OLD FUND' not in page.inner_text('#ss-holders')
    assert '<em>Fund</em>' in page.inner_text('#ss-holders')
    assert not page.locator('#ss-holders em').count()
    tab('valuation')
    assert page.locator('#ss-advanced').is_hidden()
    assert 'Cross-currency' in page.inner_text('#ss-result')
    assert not page.locator('[data-ss="load"]').count()
    # Swipe through every section in both directions. Keep scrollable regions independent.
    page.set_viewport_size(dict(width=390, height=840))
    def swipe_on(selector, start=302, end=80, dy=0, cancel=False):
        page.locator(selector).first.evaluate("""(el,[x,finish,dy,cancel])=>{
            function send(type,clientX,clientY) {
                const finger=new Touch({identifier:42, target:el,clientX,clientY});
                const touches=type==='touchstart'||type==='touchmove'?[finger]:[];
                el.dispatchEvent(new TouchEvent(type,{bubbles:true,touches,changedTouches:[finger]}));
            }
            send('touchstart',x,245);
            send('touchmove',finish,245+dy);
            send(cancel?'touchcancel':'touchend',finish,245+dy);
        }""",[start,end,dy,cancel])

    def current():
        return page.locator('.site-header__link[aria-current="page"]').get_attribute('data-stock-page')
    assert current() == 'valuation'
    for args in (('#ss-title',302,80,180),('#ss-title',80,111),('#ss-title',10,210),
                 ('#ss-title',302,80,0,True),('#ss-val input',),('#ss-val button',)):
        swipe_on(*args)
        assert current() == 'valuation'
    for target in ['competitors','ownership','research','research']:
        swipe_on('#ss-title')
        assert current()==target and 'ticker=XYZ' in page.url
        if target=='ownership':
            swipe_on('#ss-holders table')
            assert current()=='ownership'
    for target in ['ownership','competitors','valuation','key-metrics','overview','overview']:
        swipe_on('#dashboard',80,302)
        assert current()==target
        if target=='key-metrics':
            swipe_on('#ss-fin .ss-plot')
            assert current()=='key-metrics'
    page.go_back()
    page.wait_for_function("location.hash==='#key-metrics'")
    assert current()=='key-metrics' and hits.count('/api/stock/XYZ')==1
    assert not errors,errors
    print('Stock studio test passed')
    browser.close()
