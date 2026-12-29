"""Offline Chromium test. Run with python tests/test_sw79_peer_groups.py /path/to/chromium."""
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit,parse_qs
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
requests=[]
def handle(route):
    url=urlsplit(route.request.url)
    f=root/url.path.lstrip('/')
    if url.hostname=='stocks.test' and f.is_file() and f.parent==root:
        return route.fulfill(path=f)
    if url.hostname in ['cdn.tailwindcss.com','cdn.plot.ly']:
        return route.fulfill(body='',content_type='application/javascript')
    data={}
    if url.path.endswith('public_snapshots'): data=[]
    if url.path.endswith('/api/stock/AMZN'):
        data=dict(ticker='AMZN',current_price=101,stats=dict(pe='20'),peers=['SPY'],
                  financials=dict(years=['2024','2025'],revenue=[100,120],net=[5,10],net_margin=[5,8],fcf=[6,9]))
    if url.path.endswith('/api/peers'):
        names=parse_qs(url.query)['tickers'][0].split(',')
        requests.append(names)
        data=dict(results=[dict(ticker=t,stats=dict(pe='22'),current_price=30) for t in reversed(names) if t!='EBAY'])
    route.fulfill(json=data,headers={'Access-Control-Allow-Origin':'*'})
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=sys.argv[1],args=['--no-sandbox'])
    p=b.new_page()
    p.route('**/*',handle)
    p.set_default_timeout(7000)
    p.goto('https://stocks.test/sethistock.html?ticker=AMZN')
    def check(names):
        p.wait_for_function("names=>Array.from(document.querySelectorAll('#peer-table-head th')).slice(1).map(t=>t.textContent).join(',')===names",arg='AMZN,'+names)
        assert requests[-1]==names.split(',') and 'whole companies' in p.inner_text('#peer-groups')
    check('WMT,BABA,EBAY')
    assert 'N/A' in p.inner_text('#peer-table-body')
    for i,names in [(1,'MSFT,GOOGL,ORCL'),(2,'GOOGL,META,PINS'),(3,'MSFT,GOOGL,AAPL,META')]:
        p.select_option('#peer-group',str(i))
        check(names)
    p.get_by_label('Remove META').click()
    check('MSFT,GOOGL,AAPL')
    ticker=p.get_by_label('Peer ticker')
    for symbol in ['GOOG','SPY','AMZN','NVDA']:
        ticker.fill(symbol)
        ticker.press('Enter')
    check('MSFT,GOOGL,AAPL,NVDA')
    assert len(requests)==6, requests
    p.evaluate("window.dispatchEvent(new Event('sethistock:analysis-start'))")
    assert not p.query_selector('#peer-groups')
    assert p.evaluate("configurePeerGroups('AAPL',['MSFT'],x=>x)")==['MSFT']
    b.close()
print('PASS: SW-79 group selection, ordering, missing results, ticker replacement, duplicates and reset')
