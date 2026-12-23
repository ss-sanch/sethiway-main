from playwright.sync_api import sync_playwright
from pathlib import Path
import sys
root=Path.cwd()
if __name__ == '__main__':
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path=sys.argv[1],args=['--no-sandbox'])
  pg=b.new_page()
  pg.set_default_timeout(3000)
  errors=[]
  pg.on('pageerror',lambda e:errors.append(str(e)))
  def intercept(route):
   req=route.request
   path=req.url.split('?')[0].split('/')[-1]
   if not req.url.startswith('https://offline.test/') or not Path(path).is_file():return route.abort()
   if path=='sethiway-members.js':
    return route.fulfill(content_type='application/javascript',body=Path('tests/home-member.js').read_text())
   route.fulfill(path=path)
  pg.route('**/*',intercept)
  pg.goto('https://offline.test/account.html')
  L=pg.locator
  click=pg.click
  ev=pg.evaluate
  L('#paper-chart').wait_for()
  click('#paper-chart')
  pg.keyboard.press('ArrowLeft')
  assert 'Benchmark' in L('#point').inner_text()
  pg.select_option('#paper-benchmark','founder')
  L('#paper-chart').wait_for()
  click('#customise-workspace')
  pg.fill('#personal-name','Test')
  assert 'Test' in L('#hello').inner_text()
  click('[aria-label="Move Watchlist up"]')
  assert L('#workspace-modules>div').first.get_attribute('data-module')=='stocks'
  click('[data-module=stocks] input[type=checkbox]')
  click('#customise-workspace')
  assert not L('#saved-tickers').is_visible()
  click('#customise-workspace')
  click('[data-module=stocks] input[type=checkbox]')
  click('#customise-workspace')
  pg.fill('#workspace-ticker','XYZ')
  click('#add-ticker button')
  L('[aria-label="Remove XYZ"]').wait_for()
  click('[aria-label="Remove XYZ"]')
  assert L('#saved-tickers li').count()==7
  click('#paper-create')
  pg.fill('#paper-title','Test')
  pg.fill('#paper-cash-input','250')
  click('#paper-form button:first-child')
  assert L('#paper-value').inner_text()=='£250'
  ev("SethiWayMembers.session=null;dispatchEvent(new Event('sethiway:member-change'))")
  L('#auth-panel').wait_for()
  assert not L('#workspace').is_visible()
  click('[data-auth-mode=forgot]')
  assert not L('#password-field').is_visible()
  click('[data-auth-mode=signin]')
  ev("""SethiWayMembers.session={user:{id:'second'}};SethiWayMembers.openWorkspaceStorage=async()=>({get:()=>undefined});SethiWayMembers.readWatchlist=()=>[];dispatchEvent(new Event('sethiway:member-change'))""")
  L('#empty-watchlist').wait_for()
  assert 'Test' not in L('#hello').inner_text() and 'Test' not in L('#paper-name').inner_text()
  assert not L('#paper-chart').is_visible()
  assert not errors,errors
  print('OK account, watchlist, settings, portfolio, keyboard and switch')
  click('#first-ticker')
  assert ev("document.activeElement.id")=='workspace-ticker'
  ev("""window.SethiWayMembers.session={user:{id:'third'}};window.homeCloses=async()=>null;
  window.fetch=async()=>{throw new Error('offline')};
  window.SethiWayMembers.readWatchlist=()=>['TEST'];
  window.SethiWayMembers.readMarketSnapshots=async()=>{throw new Error('offline')};
  dispatchEvent(new Event('sethiway:member-change'))""")
  pg.wait_for_function("document.querySelector('#saved-tickers').innerText.includes('temporarily unavailable')")
  assert L('#markets').inner_text().count('Closes unavailable')==4
  assert 'Calendar unavailable' in L('#releases').inner_text()
  assert not errors,errors
  click('#profile-trigger')
  assert L('#sign-out').is_visible()
  pg.keyboard.press('Escape')
  click('#quick')
  assert L('#quick-panel a').count()==4
  pg.keyboard.press('Escape')
  pg.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error('disabled')}})")
  pg.reload()
  click('#sw-appearance')
  click('#sw-modes [value=dark]')
  assert ev("document.documentElement.dataset.theme")=='dark'
  assert not errors,errors
  print('OK onboarding, unavailable data, profile, quick actions and blocked browser storage')
