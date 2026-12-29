"""Run from the project root with python tests/test_games_paths.py /path/to/chromium.
All web requests use repository files or test doubles. No real sessions or scores.
"""
import sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

GAME = 'https://offline.test/sethigames.html'


def route(r):
    url = urlsplit(r.request.url)
    f = Path(url.path.lstrip('/'))
    if url.hostname == 'sethiway.com' and f.name == 'sethiway-members.js':
        return r.fulfill(content_type='application/javascript', body="""
            window.calls=[];
            window.SethiWayMembers={
                hasStoredSession:()=>true,session:{user:{id:'fixture'}},
                connect:async()=>({rpc:async(_,params)=>{
                    calls.push(params);
                    return {data:{joined:params.operation!=='leave',
                        rows:[{me:true,nickname:'Fox 22',xp:20,place:1}]}};
                }})
            };
        """)
    if url.hostname in ['offline.test','sethiway.com'] and f.is_file():
        return r.fulfill(path=f)
    return r.abort()


SOLVE = """(id) => {
    const el=s=>document.querySelector(s);
    const course=SethiCourses.flatMap(c=>c.units.flatMap(u=>u.lessons));
    const item=course.find(l=>l.id===id);
    for(const q of item.questions) {
        if(el('#round h2').textContent!==q.title)throw Error(id+' '+q.title);
        if(el('#round').scrollWidth>el('#round').clientWidth+1)throw Error(id+' width');
        const input=el('#number'), check=el('#check');
        if(!check.disabled)throw Error('check active');
        if(input){
            input.value=String(q.answer);
            input.dispatchEvent(new Event('input'));
        } else {
            const buttons=[...document.querySelectorAll('.study-answers button')];
            const n=q.kind==='order'?buttons.length:q.kind==='two'?2:1;
            for(const s of q.options.slice(0,n))buttons.find(b=>b.querySelector('span').textContent===s).click();
        }
        check.click();
        if(!el('#answer-info.right') || !el('#answer-info').textContent.includes(q.why))throw Error(id+' incorrect');
        check.click();
    }
    if(!el('.victory h2')?.textContent.startsWith('5 out of 5'))throw Error(id+' results');
}"""


def run(browser):
    errors = []

    def page(width=1280):
        p=browser.new_page(timezone_id='Europe/London',reduced_motion='reduce',viewport={'width':width,'height':820})
        p.on('pageerror',lambda error:errors.append(str(error)))
        p.route('**/*', route)
        p.set_default_timeout(6000)
        return p

    p=page(320)
    p.goto(GAME)
    assert p.locator('.stop:disabled').count()==11
    p.goto(GAME+'#learn-festival')
    p.wait_for_url(GAME+'#games')
    assert p.is_visible('#lobby')
    ids=p.evaluate("SethiCourses.flatMap(c=>c.units.flatMap(u=>u.lessons.map(l=>l.id)))")
    assert len(set(ids)) == len(ids) == 72
    for ci in range(6):
        p.locator('.mobile-switch select').select_option(str(ci))
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        for lesson in ids[ci*12:(ci+1)*12]:
            p.evaluate("id=>document.querySelector('[data-lesson='+id+']').click()",lesson)
            p.wait_for_url(GAME+'#learn-'+lesson)
            p.wait_for_selector('.question-mode')
            p.evaluate(SOLVE,lesson)
            p.evaluate("location.hash='games'")
            p.wait_for_selector('#lobby:visible')
    p.reload()
    assert p.inner_text('#xp')=='900 XP',p.inner_text('#xp')
    assert p.locator('.stop.passed').count()==12
    assert not p.locator('.burst').count()
    p.click('[data-action=rewards]')
    p.click('button[data-scene=gold]')
    p.click('#close-club')
    p.reload()
    assert p.get_attribute('#academy','data-scene')=='gold'
    p.click('[data-action=board]')
    assert '900 XP' in p.inner_text('#ranks')
    p.click('#close-club')
    p.click('[data-action=remind]')
    p.fill('#alarm','20:15')
    with p.expect_download() as download:
        p.click('#calendar')
    cal=download.value.path().read_text()
    assert 'T201500' in cal and 'RRULE:FREQ=DAILY' in cal and 'BEGIN:VALARM' in cal
    p.close()
    print('All 360 questions, 72 lessons, all courses at 320px, daily awards, calendar, themes and personal leaderboard passed')

    answers=['£150','£121','20%','£6.30','30%','Cash rises and receivables fall','Up 2%','£1,000','6%',
             'A loss threshold exceeded about 1% of days','£50m','Down 3%']
    for score, expected in [(0,'pay'),(2,'closes'),(4,'sales'),(6,'basket'),(8,'weights'),(10,'eps'),(11,'pv'),(12,'coupon')]:
        p=page(390)
        p.goto(GAME)
        p.click('#begin')
        p.wait_for_selector('.question-mode')
        p.evaluate("""([answers,score])=>{
            const el=s=>document.querySelector(s);
            answers.forEach((a,i)=>{
                if(i<score) {
                    [...document.querySelectorAll('.answers button')].find(b=>b.querySelector('span').textContent===a).click();
                    el('#check').click();
                    if(!el('#answer-info.right'))throw Error(a);
                } else el('#unsure').click();
                el('#check').click();
            })
        }""",[answers,score])
        p.wait_for_selector('#lobby:visible')
        assert p.get_attribute('[aria-current=step]','data-lesson')==expected
        assert p.inner_text('#xp')=='0 XP'
        p.click('#skip-place')
        assert p.locator('.test-detail').count()==6
        assert str(score)+' / 12' in p.inner_text('#club-title')
        p.click('#close-club')
        p.click('#begin')
        p.wait_for_url(GAME+'#learn-'+expected)
        p.close()
    print('Placement recommendations, advanced starts and zero placement XP passed')

    p=page()
    p.goto(GAME)
    p.evaluate("""()=>{
        const now=new Date(), d=Math.floor(Date.UTC(now.getFullYear(),now.getMonth(),now.getDate())/86400000);
        localStorage.setItem('sethiway.learn.v1',JSON.stringify({[d-1]:{grow:true,chart:true}}));
    }""")
    p.reload()
    p.click('#skip-place')
    p.click('#begin')
    p.click('#hint')
    assert p.is_visible('#tip')
    p.click('#unsure')
    assert p.is_visible('#answer-info.wrong')
    p.reload()
    assert p.is_visible('#number') and '2 / 5' in p.inner_text('.round-top')
    p.fill('#number','1,50')
    assert p.is_disabled('#check')
    for answer in ['1,500','900']:
        p.fill('#number',answer)
        p.keyboard.press('Enter')
        assert p.is_visible('#answer-info.right')
        p.click('#check')
    for answer in ['40%','Up £80']:
        p.get_by_text(answer,exact=True).click()
        p.click('#check')
        p.click('#check')
    assert p.inner_text('#xp')=='30 XP' and p.inner_text('#streak')=='2 days'
    assert p.is_visible('#equip-new')
    p.click('#no-remind')
    p.click('[data-fix]')
    p.get_by_text('£1,800',exact=True).click()
    p.click('#check')
    p.click('#check')
    p.click('#onward')
    assert p.is_disabled('[data-action=review]')
    assert p.inner_text('#xp')=='35 XP'
    p.click('[data-lesson=pay]')
    p.wait_for_selector('.question-mode')
    p.evaluate(SOLVE,'pay')
    assert p.inner_text('#xp')=='35 XP'
    p.click('#to-map')
    p.click('[data-action=mix]')
    p.wait_for_selector('.question-mode')
    p.evaluate("()=>{for(let i=0;i<5;i++){document.querySelector('#unsure').click();document.querySelector('#check').click()}}")
    assert p.inner_text('#xp')=='35 XP' and 'Get 3' in p.inner_text('.victory')
    p.close()
    print('Existing XP, keyboard entry, resume, mistakes, review, mixed practice and duplicate XP passed')

    p=page()
    p.goto('https://sethiway.com/sethigames.html')
    p.click('[data-action=board]')
    p.wait_for_selector('#standings')
    assert 'Fox 22' in p.inner_text('#standings')
    p.click('#join')
    p.wait_for_function("document.querySelector('#join').textContent.startsWith('Join')")
    p.click('#join')
    p.click('#close-club')
    p.click('[data-lesson=pay]')
    p.wait_for_selector('.question-mode')
    p.evaluate(SOLVE,'pay')
    p.wait_for_function("calls.some(c=>c.operation==='earn'&&c.activity==='learn-pay')")
    p.close()
    assert not errors,errors
    print('Member board fixture, opt-in, opt-out and activity credit passed')


if __name__=='__main__':
    with sync_playwright() as pw:
        run(pw.chromium.launch(executable_path=sys.argv[1],args=['--no-sandbox']))
