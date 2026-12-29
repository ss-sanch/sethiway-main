from test_daily_markets import setup,root
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys

def test(browser):
    p=setup(browser)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(root+'index.html')
    p.wait_for_selector('.dm-strap')
    for width in [1440,1000,768,390,320]:
        p.set_viewport_size({'width':width,'height':840})
        hero=p.locator('.company-example')
        before=hero.bounding_box()['height']
        p.locator('.daily-switch').focus()
        p.keyboard.press('Enter')
        spot=p.locator('.dm-spot a')
        spot.wait_for()
        assert before==hero.bounding_box()['height']
        assert spot.bounding_box()['y']+spot.bounding_box()['height'] < p.locator('.daily-switch').bounding_box()['y']
        assert p.evaluate("document.querySelector('.company-switch').scrollWidth<=document.querySelector('.company-switch').clientWidth+1")
        for i,ticker in enumerate(['MSFT','AAPL','GOOGL']):
            p.locator('.company-switch button').nth(i).click()
            assert hero.get_attribute('data-ticker')==ticker
            assert not spot.is_visible()
            assert p.locator('.columns button').count()==10
            assert p.locator('.company-head a').get_attribute('href')=='sethistock.html?ticker='+ticker
    print('Four stable slides, charts, ticker links, keyboard and sizing passed',flush=True)
    p.click('.daily-switch')
    p.click('.dm-spot a')
    p.click('[data-dm=start]')
    for i in range(5):
        p.click('[data-answer="1"]')
        p.click('[data-dm=next]')
    p.wait_for_selector('.dm-review')
    p.click('#streak')
    assert p.locator('.sw-journey .won').count()==1
    assert p.locator('#streak-panel').is_visible()
    assert p.locator('.sw-journey li').count()==9
    p.evaluate("""()=>{const b=document.querySelector('[data-spend="2"]');b.click();b.click()}""")
    p.wait_for_selector('#token-description:has-text("10 bonus")')
    assert p.inner_text('#xp')=='20 XP'
    p.click('#xp-view')
    assert 'Streak bonuses · 10 XP' in p.inner_text('#xp-panel')
    p.keyboard.press('Escape')
    p.reload()
    p.wait_for_selector('.dm-review')
    assert p.inner_text('#xp')=='20 XP'
    p.click('#streak')
    assert p.locator('[data-spend="2"]').is_disabled()
    assert p.locator('#scorecard').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
    p.keyboard.press('Escape')
    # Create an eligible synthetic 20-day streak and check one boosted lesson, then another same-day award.
    p.evaluate("""()=>{localStorage.clear();let day=Date.UTC(2026,11,29)/86400000;
    localStorage.setItem('sethiway.learn.v1',JSON.stringify(Object.fromEntries(Array.from({length:20},(_,i)=>[day-i,{grow:true}]))));}""")
    p.set_viewport_size({'width':390,'height':844})
    p.goto(root+'sethigames.html')
    p.click('#streak')
    assert p.locator('.sw-journey .won').count()==4
    p.click('[data-spend="3"]')
    p.wait_for_selector('#token-description:has-text("20 bonus")')
    assert p.inner_text('#xp')=='220 XP'
    assert p.locator('[data-spend="2"]').is_disabled()
    p.keyboard.press('Escape')
    p.click('.dm-strap')
    p.click('[data-dm=start]')
    for _ in range(5):
        p.click('[data-answer="0"]')
        p.click('[data-dm=next]')
    p.wait_for_selector('.dm-review')
    assert p.inner_text('#xp')=='250 XP'
    assert p.inner_text('#streak')=='20 days'
    assert not errors,errors
    print('Real quiz to milestone, two clicks, reloading, triple XP for earlier and later play passed')
    p=setup(browser)
    p.clock.install(time='2026-12-29T20:00:00Z')
    p.emulate_media(reduced_motion='no-preference')
    p.goto(root+'index.html')
    p.mouse.move(3,3)
    for ticker in ['AAPL','GOOGL','quiz','MSFT']:
        p.clock.fast_forward(12001)
        if ticker=='quiz':assert p.locator('.dm-spot').is_visible()
        else:assert p.locator('.company-example').get_attribute('data-ticker')==ticker
    p.click('.rotation')
    p.mouse.move(3,3)
    p.clock.fast_forward(15000)
    assert p.locator('.company-example').get_attribute('data-ticker')=='MSFT'
    print('12-second rotation, full cycle and pause passed')

if __name__=='__main__':
    with sync_playwright() as pw:
        test(pw.chromium.launch(executable_path=str(Path(sys.argv[1]).resolve()),args=['--no-sandbox']))

