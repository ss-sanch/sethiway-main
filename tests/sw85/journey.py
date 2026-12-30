"""Run from the project root with Playwright and CHROMIUM set to a Chromium executable."""
from pathlib import Path
import json, os, sys
from playwright.sync_api import sync_playwright
from datetime import date, timedelta
name=Path(sys.argv[1] if len(sys.argv)>1 else 'sethiportfolio.html').resolve()
url=name.as_uri()
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--no-sandbox'])
 p=b.new_page(viewport={'width':1440,'height':940},timezone_id='Europe/London')
 p.set_default_timeout(3000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.clock.set_fixed_time('2026-12-30T01:00:00Z')
 bad_qqq=False
 requests=[]
 def fixture(route):
    u=route.request.url
    if not u.startswith('https://sethistock-api.onrender.com/api/'):
        if u.startswith('file:'):return route.continue_()
        return route.abort()
    requests.append(u)
    if bad_qqq and 'QQQ' in u:return route.fulfill(status=503,body='')
    if u.endswith('fundamental'):
        return route.fulfill(json={'snapshot':{'base_currency':'GBP','portfolio_value':1000,'cash':100,'pricing_timestamp':'2026-12-29T14:00:00Z','holdings':[{'symbol':'MSFT','weight_pct':90,'market_value':900,'currency':'USD'}],'cash_weight_pct':10}})
    monthly='1mo' in u
    dates=[f'{y}-{m:02d}-01' for y in range(2005,2027) for m in range(1,13)] if monthly else [(date(2026,12,29)-timedelta(days=i)).isoformat() for i in reversed(range(365))]
    if 'ISF.L' in u:dates=dates[:-30]
    values=[100+i*.1 for i in range(len(dates))]
    if 'USDGBP' in u:values=[.8]*len(dates)
    if u.endswith('/performance'):
        return route.fulfill(json={'dates':dates,'valuation_version':2,'base_currency':'GBP','portfolio':values})
    if '/chart/founder' in u:return route.abort()
    return route.fulfill(json={'dates':dates,'closes':values})
 p.route('**/*',fixture)
 # Keep deterministic market fixtures separate from the packaged price history.
 p.route('**/portfolio-history.js*',lambda r:r.fulfill(body='',content_type='text/javascript'))
 def click(k):p.locator('[data-do="'+k+'"]').last.click()
 def nav(k):p.locator('.site-header__link[href="#'+k+'"]:visible,#tabs a[href="#'+k+'"]:visible').first.click()
 def wait():p.wait_for_selector('#plot svg')
 def text(sel):return p.locator(sel).inner_text()
 def view(x,y=910):p.set_viewport_size(dict(width=x,height=y))
 def okay():
    assert not errors,errors
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth'),(p.url,p.viewport_size)
 p.goto(url);wait()
 count=len(requests)
 p.reload();wait()
 assert count==len(requests)
 print('Reload cache hit',count)
 assert 'Market history' in text('#source') and 'Example allocation' in text('.caption')
 print('Initial',text('.readout'))
 p.focus('#plot');p.keyboard.press('Home')
 assert p.locator('#plot').get_attribute('aria-valuenow')=='0'
 p.keyboard.press('ArrowRight');p.keyboard.press('Escape')
 assert p.locator('#tip').is_hidden()
 click('period:3M');wait();click('period:1Y');wait()
 p.select_option('#group','Sector');assert 'Technology' in text('.weights')
 click('tab:What moved it?');click('detail:MSFT')
 p.focus('#whatif');p.keyboard.press('Home');assert 'vs original' in text('#effect')
 click('variant');assert p.locator('.position').count()==5
 p.keyboard.press('Escape');click('new')
 p.fill('#pname','Test <b> & "client"');p.fill('#capital','20000')
 p.fill('#lookup','Apple');p.press('#lookup','Enter')
 p.fill('.position input','21000');p.click('#editor .primary')
 assert 'exceeds' in text('#err')
 p.fill('.position input','5000');click('editorUnit:%')
 assert p.input_value('.amount')=='25'
 p.click('#editor .primary');wait()
 p.wait_for_function("document.querySelector('.name').textContent.includes('Test')")
 assert text('.name')=='Test <b> & "client"' and p.locator('.name b').count()==0
 assert 'Cash' in text('.weights')
 p.reload();wait();assert 'Test' in text('.name')
 click('edit');click('add:NVDA');click('equal');p.click('#editor .primary');wait()
 assert p.locator('.weights .row').count()==2
 nav('explore');click('filter:Growth');click('model:1');click('copy:1');p.click('#editor .primary');wait()
 assert 'big seven' in text('.name')
 nav('compare');wait();click('bench')
 p.check('[value="p:0"]');p.check('[value="QQQ"]');p.click('#choose .primary');wait()
 assert p.locator('.tablepanel tbody tr').count()==4
 click('unit:%');wait();assert '%' in text('#plot')
 click('remove:QQQ');wait()
 nav('sectors');p.wait_for_selector('.quilt');click('span:20Y');click('rank:0');p.locator('.tile').first.click()
 assert 'Rank' in text('dialog')
 p.locator('dialog .primary').click();wait()
 assert p.url.endswith('compare')
 nav('sanchit');assert '#decisions' in p.locator('.founder aside a').nth(1).get_attribute('href')
 click('founderCopy');assert p.input_value('#pname')=='Fundamental copy';click('close')
 click('against:founder');wait();assert 'recorded trades' in text('.performance')
 assert any(u.endswith('/portfolio/fundamental/performance') for u in requests)
 bad_qqq=True
 p.clock.set_fixed_time('2026-12-30T01:07:00Z')
 click('bench');p.check('[value="QQQ"]');p.click('#choose .primary')
 assert 'Missing' in text('main [role="alert"]')
 click('bench');p.uncheck('[value="QQQ"]');p.check('[value="ISF.L"]');p.click('#choose .primary');wait()
 assert 'stale' in text('.performance')
 click('remove:founder');wait();click('period:5Y');wait()
 assert 'Shared months' in text('.plotnote')
 nav('sectors');p.wait_for_selector('.quilt');assert '2025' in text('.quilt')
 assert 'Simulated' not in text('main')
 nav('mine');wait()
 click('switch');click('pick:0');wait()
 assert 'Test' in text('.name')
 click('switch');click('delete');click('confirm');wait()
 assert 'big seven' in text('.name')
 p.click('#sw-appearance');p.click('#sw-modes [value="dark"]')
 assert p.get_attribute('html','data-theme')=='dark'
 for width in (320,390,768,1024,1440):
    view(width)
    for section,sel in [('compare','#plot'),('sectors','.quilt'),('explore','.model'),('sanchit','.founder'),('mine','.holdings')]:
        nav(section);p.wait_for_selector(sel);okay()
        assert p.evaluate("document.querySelector('#tabs').scrollWidth<=document.querySelector('#tabs').clientWidth+1"),width
    click('edit');okay()
    assert p.evaluate('document.querySelector("dialog").scrollWidth<=document.querySelector("dialog").clientWidth+1'),width
    p.keyboard.press('Escape')
 print('Passed create, save, edit, reload, compare, copy, what-if, sector ranking, keyboard, themes and responsive checks.')
 view(390);click('new');p.fill('#pname','X'*40);p.click('#editor .primary');wait()
 assert 'Cash' in text('.weights')
 okay()
 p.evaluate("localStorage.setItem('sw-virtual-85:browser','not valid')")
 p.reload();wait();assert 'unavailable' in text('footer')
 if name.name=='sethiportfolio.html':
    p.add_init_script("""window.SethiWayMembers={session:{user:{id:'fixture'}},openWorkspaceStorage:async()=>({save:async(k,v)=>{if(window.rejectSave)throw Error('Refresh before editing again.');localStorage.setItem('mock:'+k,JSON.stringify(v))},get:k=>k==='virtual_portfolios'?JSON.parse(localStorage.getItem('mock:'+k)):({portfolios:[{name:'From Home',cash:100,positions:{MSFT:10}}]})})}""")
    p.route('**/sethiway-members.js',lambda route:route.fulfill(body='',content_type='text/javascript'))
    p.goto(url+'?from=home');click('import:0');assert p.input_value('#pname')=='From Home'
    assert p.input_value('#capital')=='1191.20'
    p.click('#editor .primary');wait()
    p.wait_for_function("localStorage.getItem('mock:virtual_portfolios')!==null")
    p.goto(url+'?returning');wait()
    assert 'From Home' in text('#head h1')
    click('edit');p.fill('#pname','Rejected');p.evaluate('window.rejectSave=true')
    p.click('#editor .primary');assert 'Not saved' in text('#err')
    p.keyboard.press('Escape')
    assert 'From Home' in text('#head h1')
    p.evaluate("window.SethiWayMembers.session=null;dispatchEvent(new Event('sethiway:member-change'))")
    assert 'From Home' not in text('main')
    p.route('**/portfolio-journal.html',lambda r:r.fulfill(body='OK',content_type='text/html'))
    p.goto(url+'#decisions');p.wait_for_url('**/portfolio-journal.html#decisions')
    print('Passed mocked member import, session isolation and original journal routing.')
 okay()
