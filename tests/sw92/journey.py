"""Run from the repository root with Python Playwright, optionally setting CHROMIUM.
Only synthetic sessions, local files and intercepted requests are used.
"""
from pathlib import Path
import os
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import sync_playwright, expect

ORIGIN = 'https://preview.invalid/'
GUEST = 'sw-virtual-85:browser'
BOOK = dict(name='Synthetic core', amount=10000, w=dict(AAPL=40, JPM=45, CASH=15))
MEMBER = """
const user=localStorage.getItem('test-id');
window.SethiWayMembers={
  session:user?{user:{id:user}}:null,
  hasStoredSession:()=>!!localStorage.getItem('test-id'),
  readWatchlist:()=>[],
  async openWorkspaceStorage(id){
    if(localStorage.getItem('test-offline'))throw Error('Unavailable');
    return {
      get:kind=>JSON.parse(localStorage.getItem(id+':'+kind)),
      async save(kind,payload){
        if(window.failSave)throw Error('Revision conflict');
        if(id!==SethiWayMembers.session?.user.id)throw Error('Account changed');
        localStorage.setItem(id+':'+kind,JSON.stringify(payload));
      }
    };
  }
};
"""

with sync_playwright() as w:
    b = w.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    p = b.new_page(viewport={'width': 1440, 'height': 920}, timezone_id='Europe/London')
    errors, requests = [], []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.set_default_timeout(4500)
    p.clock.set_fixed_time('2026-12-30T12:00:00Z')
    omit_history = False
    # Optional local copy of the Tailwind browser build used by the Quant page.
    tailwind = os.getenv('TAILWIND_JS')

    def route_request(route):
        req = route.request
        u = urlsplit(req.url)
        if req.method != 'GET':
            requests.append((req.method, u.path))
        if u.netloc != 'preview.invalid':
            if tailwind and u.netloc == 'cdn.tailwindcss.com':
                return route.fulfill(content_type='text/javascript', path=tailwind)
            if req.resource_type == 'script':
                return route.fulfill(content_type='text/javascript', body='')
            return route.fulfill(status=503, headers={'Access-Control-Allow-Origin': '*'}, json={})
        file = Path(u.path.lstrip('/'))
        if file.name == 'sethiway-members.js':
            return route.fulfill(content_type='text/javascript', body=MEMBER)
        if omit_history and file.name == 'portfolio-history.js':
            return route.fulfill(content_type='text/javascript', body='')
        if file.is_file() and file.resolve().parent == Path.cwd():
            return route.fulfill(path=file)
        return route.fulfill(status=404, body='')

    p.route('**/*', route_request)
    get = p.locator

    def put(key, value):
        p.evaluate('([k,v])=>localStorage.setItem(k,JSON.stringify(v))', [key, value])

    def read(key):
        return p.evaluate('k=>JSON.parse(localStorage.getItem(k))', key)

    def check_widths():
        for width in (320, 390, 768, 1024, 1440):
            p.set_viewport_size(dict(width=width, height=920))
            if tailwind or 'sethiquant.html' not in p.url:
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'), (width, p.url)
            else:
                # Unstyled unrelated tools can overflow without Tailwind.
                assert get('.cx-risk').evaluate('el=>el.getBoundingClientRect().right<=innerWidth')
            assert p.evaluate('''[...document.querySelectorAll('.cx,.cx-card,.cx-totals')].every(
                el=>!el.clientWidth||el.scrollWidth<=el.clientWidth+1)'''), width

    stock, add = ORIGIN+'sethistock.html', ORIGIN+'sethiportfolio.html?add=MSFT#mine'
    p.goto(stock)
    put(GUEST, dict(index=0, list=[BOOK]))
    # Mimic a completed research response. A stale display must block navigation.
    p.evaluate("""state.ticker='MSFT';document.querySelector('#display-ticker').textContent='NVDA'""")
    get('#add-to-portfolio').dispatch_event('click')
    assert p.url == stock
    p.evaluate("document.querySelector('#display-ticker').textContent='MSFT'")
    get('#add-to-portfolio').dispatch_event('click')
    p.wait_for_url(add)
    expect(get('.cx-plot svg')).to_be_visible()
    check_widths()
    get('.cx-plot').press('Home')
    assert get('.cx-plot').get_attribute('aria-valuenow') == '0'
    for months in (1, 3, 6, 12):
        get(f'[data-month="{months}"]').click()
        expect(get('.cx-plot svg')).to_be_visible()
    get('#cx-value').fill('1501')
    expect(get('#cx-save')).to_be_disabled()
    get('#cx-from').select_option('spread')
    get('[data-unit="%"]').click()
    get('#cx-value').fill('8.3')
    assert 'proportionally' in get('#cx-funding').inner_text()
    get('.site-header__link[href="#mine"]').click()
    expect(get('#cx-save')).to_have_count(0)
    assert read(GUEST)['list'] == [BOOK]
    p.goto(add)
    put(GUEST, dict(index=0, list=[dict(BOOK, name='Newer version')]))
    get('#cx-save').click()
    expect(get('#cx-error')).to_contain_text('Not saved')
    assert read(GUEST)['list'][0]['name'] == 'Newer version'
    p.reload()
    get('#cx-value').fill('830')
    get('#cx-save').click()
    expect(get('.cx-done')).to_contain_text('£670.00 cash')
    assert read(GUEST)['list'][0]['w']['MSFT'] == 8.3
    get('[data-do=quant]').click()
    expect(get('.cx-risk .cx-plot svg')).to_be_visible()
    assert list(parse_qs(urlsplit(p.url).query)) == ['mix']
    assert 'MSFT' not in p.url and 'Newer' not in p.url
    check_widths()
    expect(get('#cx-loss')).to_have_text('-£933.00')
    get('#cx-stress').select_option('MSFT')
    expect(get('#cx-loss')).to_have_text('-£83.00')
    expect(get('#portfolio-value')).to_have_value('9330')
    pos = p.evaluate('readRiskPositions()')
    assert set(r['ticker'] for r in pos) == {'MSFT', 'AAPL', 'JPM'}
    assert abs(sum(r['weight'] for r in pos)-1) < 1e-9
    assert p.evaluate("document.querySelector('#risk-form').checkValidity()")
    assert not any('/quant/risk' in url for method, url in requests)
    put(GUEST, dict(index=0, list=[BOOK]))
    p.reload()
    expect(get('.cx-risk')).to_contain_text('expired')
    expect(get('#positions input')).to_have_count(0)
    print('Passed research, cancel, conflict, guest save, saved prices, stress, risk setup and changed-link rejection.')

    p.goto(ORIGIN+'sethiportfolio.html?add=NOT-A-SYMBOL')
    expect(get('main')).to_contain_text('Holding unavailable')
    assert read(GUEST)['list'] == [BOOK]
    omit_history = True
    p.goto(add)
    expect(get('#cx-fresh')).to_contain_text('No matching prices')
    expect(get('.cx-plot')).to_have_count(0)
    expect(get('#cx-exposure')).to_contain_text('MSFT')
    omit_history = False
    p.evaluate("localStorage.setItem('test-id','test-A');localStorage.setItem('test-offline','true')")
    p.reload()
    expect(get('#content')).to_contain_text('Account portfolios are unavailable')
    expect(get('#cx-save')).to_have_count(0)
    p.evaluate("localStorage.removeItem('test-offline')")
    p.reload()
    get('#cx-book').select_option('-1')
    get('#cx-capital').fill('1234.56')
    get('#cx-name').fill('New member portfolio')
    get('#cx-value').fill('830.12')
    p.evaluate('window.failSave=true')
    get('#cx-save').click()
    expect(get('#cx-error')).to_contain_text('Not saved')
    assert read('test-A:virtual_portfolios') is None
    p.evaluate('window.failSave=false')
    get('#cx-save').click()
    expect(get('.cx-done')).to_contain_text('to your account')
    p.goto(ORIGIN+'sethiportfolio.html?add=JPM')
    expect(get('#cx-book option:checked')).to_have_text('New member portfolio')
    get('#cx-value').fill('100')
    get('#cx-save').click()
    get('[data-do=quant]').click()
    expect(get('.cx-risk')).to_contain_text('New member portfolio')
    expect(get('#portfolio-value')).to_have_value('930.12')
    assert read(GUEST)['list'] == [BOOK]
    member_url = p.url
    p.evaluate("""localStorage.setItem('test-id','test-B');
        SethiWayMembers.session={user:{id:'test-B'}};
        dispatchEvent(new Event('sethiway:member-change'))""")
    p.wait_for_url(ORIGIN+'sethiquant.html')
    assert 'New member portfolio' not in get('body').inner_text()
    p.goto(member_url)
    expect(get('.cx-risk')).to_contain_text('expired')
    assert 'New member portfolio' not in get('body').inner_text()
    assert read('test-B:virtual_portfolios') is None
    assert not errors, errors
    print('Passed unsupported symbols, missing prices, account failures, creation, reload and account isolation.')
    b.close()
