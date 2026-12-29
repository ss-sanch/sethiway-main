from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
import sys,json
root="https://offline.test/"
def route(r):
    url=urlsplit(r.request.url)
    path=Path(url.path.lstrip('/'))
    if url.path.endswith('/markets/2026-12-30.json'):
        return r.fulfill(status=404,body='pending')
    if url.hostname!='offline.test' or not path.is_file():return r.abort()
    if path.name=='sethiway-members.js' and 'account.html' in r.request.frame.url:
        text=Path('tests/home-member.js').read_text().replace('window.fetch = async url => {',"""const real=window.fetch.bind(window);
        window.fetch = async (url,o) => {
            if(String(url).startsWith('markets/')) return real(url,o);""").replace("get:key=>saved[key], save:async(key,val)=>{saved[key]=val}","get:key=>JSON.parse(localStorage.getItem(key)||'null')||saved[key],save:async(key,val)=>{localStorage.setItem(key,JSON.stringify(val))}")
        return r.fulfill(body=text,content_type='application/javascript')
    return r.fulfill(path=path)
def setup(b):
    ctx=b.new_context(timezone_id="Europe/London",reduced_motion="reduce")
    ctx.route("**/*",route)
    p=ctx.new_page()
    p.on('pageerror',lambda e:print('ERROR',e))
    p.set_default_timeout(3000)
    p.clock.set_fixed_time("2026-12-29T20:01:00Z")
    return p

def run(b):
    p=setup(b)
    issues=[]
    p.on("pageerror",lambda e:issues.append(str(e)))
    game=root+'sethigames.html#daily'
    today='sethiway.daily.v1.2026-12-29'
    def read():
        return p.evaluate('k=>JSON.parse(localStorage.getItem(k))',today)
    def fits():
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        assert p.evaluate("""[...document.querySelectorAll('#daily button,#daily h2,.dm-sources a,.dm-strap')].filter(t=>t.offsetWidth).every(t=>t.getBoundingClientRect().left>=-1&&t.getBoundingClientRect().right<=innerWidth+1)""")
    def visit(url):
        p.goto(url)
        p.wait_for_selector('[data-dm=start],.dm-report,.dm-strap,.dm-review,.dm-wait')
    def pick(i):
        p.locator('[data-answer]').nth(i).click()
        p.wait_for_selector('.dm-report')
    def nextq():
        p.click('[data-dm=next]')
        p.wait_for_selector('[data-answer]:enabled,.dm-review')
    def complete():
        for _ in range(5):
            pick(2)
            nextq()
    p.set_viewport_size({'width':390,'height':844})
    visit(root+'index.html')
    p.click('.dm-strap')
    p.wait_for_selector('[data-dm=start]')
    assert p.url==game
    assert p.locator('[data-topic=General]').get_attribute('aria-pressed')=='true'
    assert not p.locator('.dm-sources a').count()
    p.click('[data-topic=FX]')
    p.click('[data-topic=Rates]')
    p.click('[data-level=advanced]')
    p.reload()
    p.wait_for_selector('[data-level=advanced][aria-pressed=true]')
    assert p.locator('[data-topic][aria-pressed=true]').count()==2
    p.locator('[data-dm=start]').focus()
    p.keyboard.press('Enter')
    p.wait_for_selector('[data-answer]')
    assert not p.locator('.dm-why').count()
    p.keyboard.press('1')
    p.wait_for_selector('.dm-report')
    assert read()['picks']==[0] and p.locator('.dm-sources a').count()
    p.keyboard.press('b')
    assert read()['picks']==[0]
    p.keyboard.press('Enter')
    p.wait_for_selector('[data-answer]:enabled')
    visit(root+'index.html')
    p.wait_for_selector('.dm-strap:has-text("Resume")')
    p.evaluate("""localStorage.setItem('layout',JSON.stringify({order:['tools','stocks','portfolio','macro'],hidden:['macro'],tools:['risk'],topics:['jobs']}))""")
    visit(root+'account.html')
    p.wait_for_selector('#workspace-modules > [data-module=daily] .dm-strap:has-text("Resume")')
    p.wait_for_selector('[data-module=macro][hidden]',state='attached')
    p.click('#customise-workspace')
    cb=p.locator('[data-module=daily] input')
    cb.uncheck()
    p.click('#customise-workspace')
    assert not p.locator('.dm-strap').is_visible()
    p.reload()
    p.wait_for_selector('[data-module=daily][hidden]',state='attached')
    p.click('#customise-workspace')
    cb.check()
    p.click('#customise-workspace')
    assert p.evaluate("JSON.parse(localStorage.layout).order.join()")=='daily,tools,stocks,portfolio,macro'
    assert p.evaluate("JSON.parse(localStorage.layout).hidden.join()")=='macro'
    p.click('.dm-strap')
    p.wait_for_selector('[data-index="1"]')
    print('Saved mix, keyboard, cross-page resume, existing layout, hide/reload/restore passed',flush=True)
    for _ in range(3):
        assert p.locator('.dm-kicker').inner_text().split()[0] in ('Rates','FX')
        pick(2)
        nextq()
    second=p.context.new_page()
    second.clock.set_fixed_time("2026-12-29T20:02:00Z")
    second.goto(game)
    second.wait_for_selector('[data-index="4"]')
    p.evaluate("()=>{const b=document.querySelector('[data-answer]');b.click();b.click()}")
    second.wait_for_selector('.dm-report')
    p.wait_for_selector('.dm-report')
    nextq()
    second.wait_for_selector('.dm-review')
    assert len(read()['picks'])==5
    assert p.inner_text('#xp')=='10 XP' and second.inner_text('#xp')=='10 XP'
    second.close()
    original=read()
    p.reload()
    p.wait_for_selector('.dm-review')
    p.click('[data-dm=share]')
    p.wait_for_selector('#dm-copy-result:not(:empty)')
    p.locator('.dm-review summary').first.click()
    assert p.locator('.dm-review[open] a').count()
    p.click('[data-dm=extra]')
    p.click('[data-topic=General]')
    p.click('[data-dm=start]')
    complete()
    p.locator('.dm-primary[data-dm=exit]').click()
    assert original==read() and p.inner_text('#xp')=='10 XP'
    print('One credit across duplicate clicks, tabs and practice, share and recap passed',flush=True)
    for w,theme in [(320,'dark'),(390,'light'),(768,'dark'),(1440,'light')]:
        p.set_viewport_size({'width':w,'height':800})
        p.evaluate("t=>document.documentElement.dataset.theme=t",theme)
        fits()
        p.click('[data-dm=extra]')
        fits()
        p.click('[data-dm=start]')
        for i in range(5):
            fits()
            pick(i%4)
            fits()
            nextq()
        fits()
        p.locator('.dm-primary[data-dm=exit]').click()
    print('320, 390, 768 and 1440px, both themes, every question and explanation passed',flush=True)
    p.clock.set_fixed_time("2026-12-30T00:01:00Z")
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_selector('[data-dm=practice]')
    assert not p.locator('[data-dm=start]').count()
    p.click('[data-dm=practice]')
    p.click('[data-dm=start]')
    complete()
    assert p.inner_text('#xp')=='10 XP'
    p.locator('.dm-primary[data-dm=exit]').click()
    # Synthetic future file to exercise the rollover. Never used for a real edition.
    tomorrow=json.loads(Path('markets/2026-12-29.json').read_text())
    tomorrow.update(day='2026-12-30',cutoff='2026-12-29T22:00:00Z')
    for items in tomorrow['topics'].values():
        for s in items:
            for level in ['standard','advanced']:s[level]['prompt']='Test only '+s[level]['prompt']
    p.route('**/markets/2026-12-30.json',lambda r:r.fulfill(json=tomorrow))
    p.click('[data-dm=retry]')
    p.wait_for_selector('[data-dm=start]')
    p.click('[data-dm=start]')
    assert p.locator('.dm-ask h2').inner_text().startswith('Test only')
    complete()
    assert p.inner_text('#xp')=='20 XP' and p.inner_text('#streak')=='2 days'
    print('London midnight, missing issue, archived practice, retry, fresh round and streak passed',flush=True)
    p=setup(b)
    p.on("pageerror",lambda e:issues.append(str(e)))
    p.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})")
    visit(game)
    p.click('[data-dm=start]')
    complete()
    assert p.locator('.dm-warn').is_visible() and p.inner_text('#xp')=='10 XP'
    assert not issues,issues
    print('Storage blocked, session-only practice, zero page exceptions passed')
if __name__=='__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=str(Path(sys.argv[1]).resolve()),args=['--no-sandbox'])
        run(b)

