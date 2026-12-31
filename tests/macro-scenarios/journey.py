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
    p.goto(SITE+'sethimacro.html')
    keyboard('a[href="macro-scenarios.html"]')
    expect(el('.ms-empty')).to_contain_text('Save a virtual portfolio')
    put(KEY,SHELF)
    p.goto(MACRO)
    end('£19,238.10')
    width_check()
    p.set_viewport_size(dict(width=390,height=650))
    p.evaluate("document.querySelector('.ms-drivers').scrollIntoView()")
    expect(el('#ms-float')).to_be_visible()
    expect(el('#ms-float')).to_contain_text('£19,238.10')
    el('#ms-float button').click()
    expect(el('#ms-float')).to_be_hidden()
    p.set_viewport_size(dict(width=1440,height=960))
    keyboard('[data-preset=rates]')
    end('£19,410.00')
    keyboard('[data-preset=equities]','Space')
    end('£18,200.00')
    keyboard('[data-preset=pound]')
    el('#ms-fx-USD').fill('')
    expect(el('#ms-next')).to_be_disabled()
    expect(el('[data-amount=end]')).to_have_count(0)
    el('#ms-fx-USD').fill('51')
    expect(el('#ms-next')).to_be_disabled()
    keyboard('#ms-reset')
    keyboard('[data-code=USD] input[type=range]','ArrowRight')
    expect(el('#ms-fx-USD')).to_have_value('5.1')
    el('#ms-fx-USD').fill('10')
    el('#ms-fx-EUR').fill('-5')
    el('#ms-prices-XLK').fill('-12.5')
    expected='£{:,.2f}'.format((8000*.875+6000)/1.1+2000*.875/.95+4000)
    end(expected)
    keyboard('[data-group=rows]')
    assert el('.ms-row').count()==7
    keyboard('.ms-row summary')
    expect(el('.ms-detail').first).to_be_visible()
    keyboard('#ms-next')
    p.wait_for_url('**/sethiquant.html?mix=*')
    assert set(parse_qs(urlsplit(p.url).query))=={'mix','scenario'}
    end(expected)
    expect(el('.ms-assumptions')).to_contain_text('Technology −12.5%')
    expect(el('#portfolio-value')).to_have_value('18000')
    expect(el('#cx-history')).to_contain_text('unavailable')
    keyboard('.ms-breakdown summary')
    keyboard('[data-group=rows]')
    assert el('.ms-row').count()==7
    width_check()
    assert read(KEY)==SHELF
    keyboard('.ms-edit')
    expect(el('#ms-fx-EUR')).to_have_value('-5')
    end(expected)
    print('PASS guest, mixed FX, sectors, keyboard, validation, missing history, round trip',flush=True)
    p.goto(PORT)
    el('[data-do=switch]').click()
    el('[data-do="pick:1"]').click()
    el('[data-do=macro]').click()
    expect(el('#ms-portfolio')).to_have_value('1')
    el('[data-preset=rates]').click()
    el('#ms-next').click()
    expect(el('#ms-quant')).to_be_visible()
    expect(el('#cx-days')).to_contain_text('28 Dec 2026')
    assert read(KEY)==SHELF
    p.goto(PORT)
    el('[data-do=quant]').click()
    expect(el('#cx-shift')).to_be_visible()
    expect(el('#ms-quant')).to_have_count(0)
    p.goto(MACRO)
    el('#ms-portfolio').select_option('2')
    end('£5,000.00')
    el('#ms-next').click()
    expect(el('#cx-history')).to_contain_text('All cash')
    end('£5,000.00')
    print('PASS Portfolio selection, dated fallback, original Quant path and cash-only',flush=True)
    p.goto(MACRO)
    el('#ms-next').click()
    end('£19,238.10')
    p.evaluate("sessionStorage.setItem('sw:macro-case:v1','{}')")
    p.reload()
    expect(el('.cx-risk')).to_contain_text('expired')
    p.goto(MACRO)
    el('#ms-next').click()
    end('£19,238.10')
    p.evaluate('''const key=ConnectModel.key,old=JSON.parse(sessionStorage.getItem(key));
        old.at-=601000;sessionStorage.setItem(key,JSON.stringify(old))''')
    p.reload()
    expect(el('.cx-risk')).to_contain_text('expired')
    p.goto(MACRO)
    put(KEY,dict(index=0,list=[SECOND]))
    el('#ms-next').click()
    expect(el('.cx-risk')).to_contain_text('expired')
    expect(el('#ms-quant')).to_have_count(0)
    put(KEY,SHELF)
    p.goto(MACRO)
    p.evaluate("Storage.prototype.setItem=()=>{throw Error('denied')}; void 0")
    el('#ms-next').click()
    expect(el('#ms-error')).to_contain_text('tab storage')
    put_invalid=dict(index=0,list=[dict(BOOK,w={'founder':100})])
    p.goto(MACRO)
    put(KEY,put_invalid)
    p.reload()
    expect(el('.ms-empty')).to_contain_text('Could not read')
    put(KEY,SHELF)
    put('A:virtual_portfolios',dict(index=0,list=[dict(BOOK,name='Member A')]))
    put('B:virtual_portfolios',dict(index=0,list=[dict(SECOND,name='Member B')]))
    p.evaluate("localStorage.setItem('delay','A');switchAccount('A')")
    p.wait_for_function('!!window.release')
    expect(el('#ms-portfolio')).to_have_count(0)
    p.evaluate("switchAccount('B');release()")
    expect(el('#ms-portfolio')).to_have_text('Member B')
    assert 'Member A' not in el('#ms').inner_text()
    p.evaluate("localStorage.removeItem('delay');localStorage.setItem('fail','A');switchAccount('A')")
    expect(el('.ms-empty')).to_contain_text('Could not read')
    expect(el('#ms-portfolio')).to_have_count(0)
    p.evaluate("localStorage.removeItem('fail');switchAccount('B')")
    expect(el('#ms-portfolio')).to_have_text('Member B')
    p.evaluate("switchAccount('')")
    expect(el('#ms-portfolio')).to_have_value('0')
    assert 'Member B' not in el('#ms').inner_text()
    print('PASS changed portfolio, lost ticket, denied storage, founder rejection, delayed sessions and read failure',flush=True)
    no_history=True
    p.evaluate("switchAccount('B')")
    el('#ms-next').click()
    expect(el('.cx-risk h2')).to_contain_text('Member B')
    expect(el('#cx-history')).to_contain_text('unavailable')
    expect(el('#ms-quant')).to_be_visible()
    p.evaluate("switchAccount('A')")
    p.wait_for_url(SITE+'sethiquant.html')
    assert 'Member B' not in el('body').inner_text()
    p.goto(MACRO)
    expect(el('#ms-portfolio')).to_have_text('Member A')
    el('#ms-next').click()
    expect(el('#ms-quant')).to_be_visible()
    p.evaluate("localStorage.setItem('user','B')")
    p.reload()
    expect(el('.cx-risk')).to_contain_text('expired')
    assert 'Member A' not in el('body').inner_text()
    p.evaluate("localStorage.removeItem('user');localStorage.setItem('sw-appearance','dark')")
    put(KEY,dict(index=0,list=[dict(BOOK,name='Q'*40,amount=100000000)]))
    p.goto(MACRO)
    expect(el('html')).to_have_attribute('data-theme','dark')
    el('#ms-fx-USD').fill('-50')
    el('#ms-prices-XLK').fill('50')
    width_check()
    assert not errors,errors
    print('PASS member to Quant, session loss, account mismatch, maximum size, dark, widths 320–1440')
    b.close()
