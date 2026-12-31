"""Run from repo root with Python Playwright. All network requests are intercepted.
Optionally provide CHROMIUM and TAILWIND_JS paths for the browser and Quant styling.
"""
import os
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright, expect

SITE = 'https://preview.invalid/'
MACRO = SITE + 'macro-scenarios.html'
PORT = SITE + 'sethiportfolio.html#mine'
KEY = 'sw-virtual-85:browser'
BOOK = dict(name='Mixed growth', amount=20000, w={'MSFT':25,'NVDA':15,'ASML.AS':10,'JPM':15,'AZN.L':10,'SPY':15,'CASH':10})
SECOND = dict(name='Income & <test>', amount=12500, w=dict(BND=30,VT=25,GLD=15,JPM=10,KO=10,CASH=10))
SHELF = dict(index=0, list=[BOOK,SECOND,dict(name='Reserve',amount=5000,w={'CASH':100})])
MEMBERS = """
const id=localStorage.getItem('user');
window.switchAccount=uid=>{
  if(uid)localStorage.setItem('user',uid);else localStorage.removeItem('user');
  SethiWayMembers.session=uid?{user:{id:uid}}:null;
  dispatchEvent(new Event('sethiway:member-change'));
};
window.SethiWayMembers={
  session:id?{user:{id}}:null,
  hasStoredSession:()=>!!localStorage.getItem('user'),
  readWatchlist:()=>[],
  async openWorkspaceStorage(uid){
    if(localStorage.getItem('delay')===uid)await new Promise(done=>window.release=done);
    if(localStorage.getItem('fail')===uid)throw Error('No workspace');
    return {get:k=>JSON.parse(localStorage.getItem(uid+':'+k)),
      save(){window.unexpectedSave=true;throw Error('Unexpected save')}};
  }
};
"""
with sync_playwright() as w:
    b=w.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    p=b.new_page(viewport={'width':1440,'height':960},timezone_id='Europe/London')
    p.clock.set_fixed_time('2026-12-31T00:00:00Z')
    p.set_default_timeout(5000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(e.stack or str(e)))
    tw=os.getenv('TAILWIND_JS')
    no_history=False
    def intercept(r):
        u=urlsplit(r.request.url)
        if u.hostname!='preview.invalid':
            if tw and u.hostname=='cdn.tailwindcss.com':
                return r.fulfill(path=tw,content_type='text/javascript')
            if r.request.resource_type=='script':
                return r.fulfill(body='',content_type='text/javascript')
            return r.fulfill(status=503,json={},headers={'Access-Control-Allow-Origin':'*'})
        file=Path(u.path.lstrip('/'))
        if file.name=='sethiway-members.js':
            return r.fulfill(body=MEMBERS,content_type='text/javascript')
        if no_history and file.name=='portfolio-history.js':
            return r.fulfill(body='',content_type='text/javascript')
        if file.is_file() and file.resolve().parent==Path.cwd():
            return r.fulfill(path=file)
        return r.fulfill(status=404,body='')
    p.route('**/*',intercept)
    el=p.locator
    def put(k,v):
        p.evaluate('([k,v])=>localStorage.setItem(k,JSON.stringify(v))',[k,v])
    def read(k):
        return p.evaluate('k=>JSON.parse(localStorage.getItem(k))',k)
    def width_check():
        for width in [320,390,768,1024,1440]:
            p.set_viewport_size(dict(width=width,height=960))
            p.wait_for_timeout(75)
            if tw or 'sethiquant' not in p.url:
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,p.url)
            bad=p.evaluate("""[...document.querySelectorAll('.ms,.ms-card,.ms-presets,.ms-numbers,.ms-row,.ms-field,.ms-split,.cx-risk')]
            .filter(x=>x.clientWidth && x.scrollWidth>x.clientWidth+1).map(x=>x.className)""")
            assert not bad,(width,bad)
    def keyboard(sel,key='Enter'):
        target=el(sel).first
        target.focus()
        p.keyboard.press(key)
    def end(v):
        expect(el('[data-amount=end]')).to_have_text(v)
    def choose(i):
        keyboard('#ms-import')
        expect(el('dialog')).to_be_visible()
        keyboard(f'[data-book="{i}"]')
        expect(el('dialog')).not_to_be_visible()
    p.goto(SITE+'sethimacro.html')
    keyboard('a[href="macro-scenarios.html"]')
    expect(el('.ms-book')).to_contain_text('Global core')
    assert el('[data-book]').count()==6
    for i in range(6):
        choose(i)
        end_value=el('[data-amount=end]').inner_text()
        assert end_value.startswith('£')
    put(KEY,SHELF)
    p.goto(MACRO)
    end('£16,942.92')
    width_check()
    for event in ['brexit','covid','rebound','inflation','crisis','equities','rates','pound']:
        keyboard(f'[data-preset="{event}"]')
        expect(el(f'[data-preset="{event}"]')).to_have_attribute('aria-pressed','true')
    end('£19,238.10')
    keyboard('#ms-edit')
    el('#ms-fx-USD').fill('51')
    expect(el('#ms-next')).to_be_disabled()
    keyboard('#ms-reset')
    el('#ms-fx-USD').fill('10')
    el('#ms-fx-EUR').fill('-5')
    el('#ms-prices-XLK').fill('-12.5')
    end('£17,660.29')
    keyboard('[data-group=rows]')
    assert el('.ms-row').count()==7
    keyboard('.ms-row summary')
    expect(el('.ms-detail').first).to_be_visible()
    keyboard('#ms-next')
    expect(el('#ms-risk')).to_contain_text('unavailable')
    assert p.url==MACRO
    choose(1)
    expect(el('.ms-book')).to_contain_text('Income & <test>')
    keyboard('[data-preset=crisis]')
    keyboard('#ms-next')
    expect(el('#ms-risk svg')).to_be_visible()
    expect(el('#ms-risk')).to_contain_text('28 Dec 2026')
    width_check()
    el('.cx-plot').press('Home')
    expect(el('.cx-plot')).to_have_attribute('aria-valuenow','0')
    keyboard('#ms-close')
    expect(el('#ms-analysis')).not_to_be_visible()
    choose(2)
    end('£5,000.00')
    keyboard('#ms-next')
    expect(el('#ms-risk')).to_contain_text('No market exposure')
    assert read(KEY)==SHELF
    print('PASS six models, eight presets, input validation, cash, inline Quant, chart, no saved edits')
    p.goto(PORT)
    el('[data-do=switch]').click()
    el('[data-do="pick:1"]').click()
    el('[data-do=macro]').click()
    expect(el('.ms-book')).to_contain_text('Income & <test>')
    p.evaluate("const k=ConnectModel.key,r=JSON.parse(sessionStorage.getItem(k));r.at-=601000;sessionStorage.setItem(k,JSON.stringify(r))")
    p.reload()
    expect(el('.ms-note')).to_contain_text('expired')
    expect(el('.ms-book')).to_contain_text('Model portfolio')
    p.goto(PORT)
    el('[data-do=quant]').click()
    expect(el('#cx-shift')).to_be_visible()
    expect(el('#ms-quant')).to_have_count(0)
    print('PASS selected portfolio link, expiry, original Quant')
    put('A:virtual_portfolios',dict(index=0,list=[dict(BOOK,name='Member A')]))
    put('B:virtual_portfolios',dict(index=0,list=[dict(SECOND,name='Member B')]))
    p.goto(MACRO)
    p.evaluate("localStorage.setItem('delay','A');switchAccount('A')")
    p.wait_for_function('!!window.release')
    expect(el('#ms-import')).to_have_count(0)
    p.evaluate("switchAccount('B');release()")
    expect(el('.ms-book')).to_contain_text('Member B')
    keyboard('#ms-next')
    expect(el('#ms-risk svg')).to_be_visible()
    p.evaluate("localStorage.removeItem('delay');localStorage.setItem('fail','A');switchAccount('A')")
    expect(el('.ms-note')).to_contain_text('unavailable')
    assert 'Member B' not in el('#ms').text_content()
    p.evaluate("localStorage.removeItem('fail');switchAccount('B')")
    expect(el('.ms-book')).to_contain_text('Member B')
    p.evaluate("switchAccount('')")
    expect(el('.ms-book')).to_contain_text('Mixed growth')
    assert 'Member B' not in el('#ms').text_content()
    p.evaluate("localStorage.setItem('sw-appearance','dark')")
    put(KEY,dict(index=0,list=[dict(BOOK,name='Q'*40,amount=100000000)]))
    p.goto(MACRO)
    expect(el('html')).to_have_attribute('data-theme','dark')
    keyboard('#ms-edit')
    el('#ms-fx-USD').fill('-50')
    el('#ms-prices-XLK').fill('50')
    width_check()
    no_history=True
    p.reload()
    expect(el('[data-preset=crisis]')).to_be_disabled()
    expect(el('[data-preset=equities]')).to_have_attribute('aria-pressed','true')
    assert not errors,errors
    print('PASS account isolation, delayed replies, failed reads, no prices, dark and light, widths 320–1440')
    b.close()
