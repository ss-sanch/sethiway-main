"""From repo root, python tests/test_academy.py /path/to/chromium. No network or real accounts."""
from datetime import datetime
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = 'https://offline.test/'
GAMES = ROOT + 'sethigames.html'


def run(browser):
    page = browser.new_page(timezone_id='Europe/London', reduced_motion='reduce')
    page.set_default_timeout(3500)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    session = 'guest'

    def local(route):
        url = urlsplit(route.request.url)
        path = Path(url.path.lstrip('/'))
        if url.hostname != 'offline.test' or not path.is_file():
            return route.abort()
        if path.name == 'sethiway-members.js':
            if session == 'home':
                return route.fulfill(path='tests/home-member.js')
            if session == 'signed':
                source = path.read_text().replace('let session = null;', '''
                let session = {user:{id:'demo',user_metadata:{full_name:'Alex Example'}}};
                ''')
                return route.fulfill(content_type='application/javascript', body=source)
        route.fulfill(path=str(path))

    page.route('**/*', local)
    locate, click, evaluate = page.locator, page.click, page.evaluate

    def date(iso):
        page.clock.set_fixed_time(datetime.fromisoformat(iso + '+00:00'))

    def fit(width):
        page.set_viewport_size({'width': width, 'height': 800})
        page.wait_for_timeout(70)
        assert evaluate('document.documentElement.scrollWidth<=innerWidth'), (width, page.url)
        assert evaluate("""() => {
            let x = 0;
            return [...document.querySelector('.site-header__row').children]
            .filter(el=>el.offsetWidth && !el.hasAttribute('popover')).every(el=>{
                const r=el.getBoundingClientRect(), ok=r.left>=x-1 && r.right<=innerWidth+1;
                x=r.right;
                return ok;
            });
        }"""), (width, page.url)

    def score(points, streak):
        assert locate('#xp').inner_text().strip() == f'{points} XP', locate('#xp').inner_text()
        assert locate('#streak').inner_text().strip() == f'{streak} day' + ('s' if streak != 1 else '')

    def play(game):
        click(f'[data-game="{game}"]')
        for n in range(3):
            locate('#round h2').wait_for()
            if game == 3:
                drop, limit = [int(''.join(c for c in x if c.isdigit())) for x in locate('.facts b').all_text_contents()]
                locate('#allocation').press('Home')
                for _ in range(limit // drop // 5):
                    page.keyboard.press('ArrowRight')
            else:
                assert len(set(locate('.answers button').evaluate_all('bs=>bs.map(b=>b.lastChild.textContent)'))) == 3
                assert locate('#check').is_disabled()
                page.keyboard.press('1')
            click('#check')
            assert locate('#answer-info').inner_text()
            if game == 3:
                assert 'Exactly right!' in locate('#answer-info').inner_text()
            else:
                assert locate('.answers button.right').count() == 1
            assert not locate('.burst').count()
            click('#check')
        click('#more')
        locate('#lobby').wait_for()

    date('2026-03-28T23:59:55')
    page.goto(GAMES)
    for w in (1440, 820, 390, 320):
        fit(w)
    score(0, 0)
    click('#begin')
    click('.back:visible')
    score(0, 0)
    for i in range(4):
        play(i)
        score((i+1)*10, 1)
    play(0)
    page.reload()
    score(40, 1)
    click('[data-game="4"]')
    for _ in range(3):
        click('.weights button:nth-child(2)')
        click('#reveal')
        click('#next')
    assert '+10 XP' in locate('#resultLabel').inner_text()
    score(50, 1)
    evaluate("dispatchEvent(new Event('sethiway:replay-finished'))")
    score(50, 1)
    click('#next')
    assert not locate('#replay-award').inner_text()
    click('#leave-replay')
    click('#streak')
    assert locate('.xp-row').count() == 5
    page.keyboard.press('Escape')
    date('2026-03-29T00:00:02')
    page.reload()
    score(50, 1)
    play(1)
    score(60, 2)
    date('2026-03-29T23:00:01')  # BST, 00:00 on 30 March
    page.reload()
    play(0)
    score(70, 3)
    date('2026-03-31T23:00:01')
    page.reload()
    score(70, 0)
    play(3)
    score(80, 1)
    print('Five games, keyboard, practice, duplicate events, XP, local midnight, BST and missed days passed')

    page.goto(ROOT+'index.html')
    assert locate('[data-member-link]').is_visible() and not locate('#member-toggle').is_visible()
    click('.site-header__menu')
    assert locate('#site-header-menu a').all_text_contents() == ['Home','SethiStock','SethiMacro','SethiPortfolio','SethiQuant','Games']
    session = 'signed'
    page.reload()
    assert not locate('[data-member-link]').is_visible()
    for w in (320,390,768,1024,1150,1280,1440):
        fit(w)
        click('#member-toggle')
        rect = locate('#member-pop').bounding_box()
        assert rect['x']>=0 and rect['x']+rect['width']<=w+1
        page.keyboard.press('Escape')
    assert locate('.site-header__sections').is_visible()
    click('#member-toggle')
    click('#member-pop [href$="progress"]')
    locate('#scorecard').wait_for()
    click('#hide-score')
    session = 'home'
    page.goto(ROOT+'account.html#watchlist')
    page.wait_for_function("document.activeElement.textContent.trim()==='Watchlist'")
    click('#profile-trigger')
    click('#profile-menu [href$="portfolio"]')
    page.wait_for_function("document.activeElement.id==='portfolio-title'")
    click('#profile-trigger')
    click('#profile-menu [href$="customise"]')
    locate('#workspace-modules[data-editing]').wait_for()
    print('Guest, member menu and Home shortcuts passed')
    page.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})")
    page.goto(GAMES)
    play(2)
    assert locate('#save-warning').inner_text()
    score(10, 1)
    page.reload()
    score(0, 0)
    assert not errors, errors
    print('Blocked storage passed, no page exceptions')


if __name__ == '__main__':
    with sync_playwright() as playwright:
        run(playwright.chromium.launch(executable_path=sys.argv[1], args=['--no-sandbox']))
