"""Offline Playwright suite for SW-58 guided Finance Foundations lessons.

Usage:
    python3 tests/sw58/test_sw58_foundations.py [/path/to/chrome] [--screenshot-dir /outside/repo]
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = 'https://offline.test/'
GAMES = ROOT + 'sethigames.html'
REPO_ROOT = Path(__file__).resolve().parents[2]
DAY_2026_12_23 = 20810  # Math.floor(Date.UTC(2026, 11, 23) / 86400000)


def expected_day(y, m, d):
    return int((datetime(y, m, d) - datetime(1970, 1, 1)).days)


def run(browser, shot_dir=None):
    context = browser.new_context(timezone_id='Europe/London', reduced_motion='reduce')
    page = context.new_page()
    page.set_default_timeout(4000)
    errors = []
    console_errors = []
    external = []

    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)

    def local(route):
        url = urlsplit(route.request.url)
        if url.hostname != 'offline.test':
            external.append(route.request.url)
            return route.abort()
        path = REPO_ROOT / url.path.lstrip('/')
        if not path.is_file():
            return route.abort()
        route.fulfill(path=str(path))

    page.route('**/*', local)
    loc, click, ev = page.locator, page.click, page.evaluate

    def set_time(iso):
        page.clock.set_fixed_time(datetime.fromisoformat(iso + '+00:00'))

    def assert_fit(width, label=''):
        page.set_viewport_size({'width': width, 'height': 844 if width <= 450 else 900})
        page.wait_for_timeout(80)
        overflow = ev('document.documentElement.scrollWidth - innerWidth')
        assert overflow <= 1, f'Horizontal overflow {overflow}px at {width}px ({label})'
        header_ok = ev("""() => {
            let x = 0;
            return [...document.querySelector('.site-header__row').children]
                .filter(el => el.offsetWidth && !el.hasAttribute('popover'))
                .every(el => {
                    const r = el.getBoundingClientRect();
                    const ok = r.left >= x - 1 && r.right <= innerWidth + 1;
                    x = r.right;
                    return ok;
                });
        }""")
        assert header_ok, f'Header overlap/clip at {width}px ({label})'

    def assert_score(points, streak):
        assert loc('#xp').inner_text().strip() == f'{points} XP', f'Expected {points} XP, got {loc("#xp").inner_text()}'
        want_s = f'{streak} day' + ('s' if streak != 1 else '')
        assert loc('#streak').inner_text().strip() == want_s, f'Expected {want_s}, got {loc("#streak").inner_text()}'

    def pick_option_by_text(text):
        pat = re.compile(rf'^{re.escape(text)}$')
        btn = loc('.answers button').filter(has=loc('span', has_text=pat)).first
        btn.click()

    def save_shot(name):
        if shot_dir:
            shot_dir.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(shot_dir / name), full_page=False)

    # 1. Fresh lobby & structure checks
    set_time('2026-12-23T02:05:00')
    page.goto(GAMES)
    assert loc('#lessons .lesson').count() == 5, 'Should preserve all 5 daily games'
    assert loc('#foundations .f-card').count() == 12, 'Should render 12 guided lessons'
    assert loc('.stage-block').count() == 3, 'Should group lessons into 3 stages'
    assert loc('#foundations-count').inner_text().strip() == '0 / 12 complete'
    assert_score(0, 0)

    # Check responsive Light mode
    for w in (1440, 820, 390, 320):
        assert_fit(w, 'lobby-light')
    page.set_viewport_size({'width': 1440, 'height': 900})
    loc('#foundations').scroll_into_view_if_needed()
    save_shot('lobby-light-1440.png')
    page.set_viewport_size({'width': 390, 'height': 844})
    loc('#foundations').scroll_into_view_if_needed()
    save_shot('lobby-light-390.png')

    # Dark mode check across all 4 widths
    ev("document.documentElement.setAttribute('data-theme', 'dark')")
    for w in (1440, 820, 390, 320):
        assert_fit(w, 'lobby-dark')
    page.set_viewport_size({'width': 1440, 'height': 900})
    loc('#foundations').scroll_into_view_if_needed()
    save_shot('lobby-dark-1440.png')
    page.set_viewport_size({'width': 320, 'height': 844})
    loc('#foundations').scroll_into_view_if_needed()
    save_shot('lobby-dark-320.png')
    ev("document.documentElement.removeAttribute('data-theme')")

    # Topic filters
    click('[data-topic="Budgeting"]')
    assert loc('#foundations .f-card').count() == 2
    assert loc('[data-topic="Budgeting"]').get_attribute('aria-pressed') == 'true'
    click('[data-topic="Diversification"]')
    assert loc('#foundations .f-card').count() == 2
    click('[data-topic="All"]')
    assert loc('#foundations .f-card').count() == 12
    print('PASS: Lobby, 5 games + 12 lessons, 3 stages, topic filters, Light/Dark at 320/390/820/1440')

    # 2. Legacy progress preservation (pre-SW-58 sethiway.learn.v1)
    d_today = expected_day(2026, 12, 23)
    d_yest = d_today - 1
    ev(f"""localStorage.setItem('sethiway.learn.v1', JSON.stringify({{
        '{d_yest}': {{ grow: true }},
        '{d_today}': {{ grow: true, chart: true }}
    }}))""")
    page.reload()
    assert_score(30, 2)
    assert loc('#foundations-count').inner_text().strip() == '0 / 12 complete'
    print('PASS: Legacy pre-SW-58 progress preserved (30 XP, 2 days)')

    # 3. Complete lesson 1 with 1 wrong answer + worked feedback + keyboard + resume
    page.set_viewport_size({'width': 1440, 'height': 900})
    click('[data-open-lesson="budget-1"]')
    assert loc('#round h2').evaluate('el => document.activeElement === el'), 'Heading should receive focus'
    # Test keyboard shortcut '1' + Enter to check, wait — pick explicit options so result is deterministic
    page.keyboard.press('1')
    assert not loc('#check').is_disabled()
    # Select £450 right answer on Q1
    pick_option_by_text('£450')
    loc('#check').focus()
    page.keyboard.press('Enter')
    assert 'Exactly right!' in loc('#answer-info').inner_text()
    assert loc('.worked-steps li').count() == 2
    assert loc('.worked-takeaway').is_visible()
    # Leave mid-lesson WITHOUT clicking Continue to verify immediate resume save at Q2
    click('#round .back')
    loc('#foundations-resume .resume-card').wait_for()
    assert 'Question 2 of 3' in loc('.resume-card').inner_text()
    page.reload()
    loc('#foundations-resume .resume-card').wait_for()
    assert 'Question 2 of 3' in loc('.resume-card').inner_text()
    assert_score(30, 2)

    # Resume at Q2 and intentionally pick wrong answer (£720 instead of £480)
    click('.f-resume-go')
    assert '2 / 3' in loc('.round-top').inner_text()
    pick_option_by_text('£720')
    click('#check')
    assert 'Not quite' in loc('#answer-info').inner_text()
    assert '£480' in loc('#answer-info').inner_text()
    assert loc('.answers button.right').count() == 1
    assert loc('.answers button.wrong').count() == 1
    save_shot('lesson-worked-wrong-1440.png')
    click('#check')

    # Check Q3 mobile fit
    assert_fit(390, 'lesson-q3-mobile')
    assert_fit(320, 'lesson-q3-320')
    pick_option_by_text('£60')
    click('#check')
    assert 'Exactly right!' in loc('#answer-info').inner_text()
    click('#check')  # See results

    # Victory screen + double-trigger check + end-of-lesson mistake summary
    loc('.victory').wait_for()
    assert '2 out of 3 correct' in loc('.victory h2').inner_text()
    assert '+10 XP earned once' in loc('.victory').inner_text()
    assert loc('.mistake-summary .mistake-item').count() == 1
    assert_score(40, 2)
    assert_fit(390, 'victory-mistakes-390')
    save_shot('victory-mistakes-390.png')

    # Return to lobby: resume banner cleared, count updated, mistake count = 1
    click('#more')
    loc('#lobby').wait_for()
    assert loc('#foundations-resume .resume-card').count() == 0
    assert loc('#foundations-count').inner_text().strip() == '1 / 12 complete'
    assert '1' in loc('#open-mistakes .mistake-pill').inner_text()
    print('PASS: Worked feedback, keyboard focus, mid-lesson resume across reload, victory mistake review, +10 XP once')

    # 4. Zero duplicate XP (same day AND next local day!)
    click('[data-open-lesson="budget-1"]')
    for ans in ('£450', '£480', '£60'):
        pick_option_by_text(ans)
        click('#check')
        click('#check')
    assert '0 duplicate XP' in loc('.victory').inner_text()
    assert_score(40, 2)
    click('#more')
    loc('#lobby').wait_for()

    # Next local day replay of SAME completed lesson -> STILL 0 duplicate XP!
    set_time('2026-12-24T00:01:00')
    page.reload()
    assert_score(40, 2)
    click('[data-open-lesson="budget-1"]')
    for ans in ('£450', '£480', '£60'):
        pick_option_by_text(ans)
        click('#check')
        click('#check')
    assert '0 duplicate XP' in loc('.victory').inner_text()
    assert_score(40, 3)  # Streak extends via practice; XP stays 40!

    # Complete a NEW lesson (budget-2) -> +10 XP (50 XP)
    click('#next-lesson')
    assert 'Cash flow & budget gaps' in loc('.round-top').inner_text()
    for ans in ('−£100', '£300', 'Cut wants by £100'):
        pick_option_by_text(ans)
        click('#check')
        click('#check')
    assert '+10 XP earned once' in loc('.victory').inner_text()
    assert_score(50, 3)
    click('#more')
    loc('#lobby').wait_for()
    assert loc('#foundations-count').inner_text().strip() == '2 / 12 complete'
    print('PASS: Zero duplicate XP same day and next day; new lesson awards +10 XP')

    # 5. Start over clears resume and strips /restart hash so reload resumes new attempt
    click('[data-open-lesson="saving-1"]')
    pick_option_by_text('£4,200')
    click('#check')
    click('#round .back')
    assert 'Question 2 of 3' in loc('.resume-card').inner_text()
    click('[data-restart-lesson="saving-1"]')
    assert '1 / 3' in loc('.round-top').inner_text()
    assert '/restart' not in page.url
    pick_option_by_text('£4,200')
    click('#check')
    page.reload()
    assert '2 / 3' in loc('.round-top').inner_text()
    click('#round .back')
    click('[data-restart-lesson="saving-1"]')
    assert '1 / 3' in loc('.round-top').inner_text()
    click('#round .back')
    assert loc('#foundations-resume .resume-card').count() == 0
    print('PASS: Start over clears resume and normalises /restart URL')

    # 6. Persistent Mistakes review (keep on wrong, clear on right with 0 XP, empty state)
    click('#open-mistakes')
    loc('.prev-mistake').wait_for()
    assert 'Review mistakes' in loc('.round-top').inner_text()
    assert 'Previously picked:' in loc('#round').inner_text()
    assert '£720' in loc('.prev-mistake').inner_text()
    pick_option_by_text('£1,200')  # wrong again
    click('#check')
    assert 'Kept in your mistakes list' in loc('#answer-info').inner_text()
    click('#check')
    click('#review-again')
    pick_option_by_text('£480')  # right!
    click('#check')
    assert 'Cleared from your mistakes list' in loc('#answer-info').inner_text()
    click('#check')
    assert '1 mistake cleared' in loc('.victory h2').inner_text()
    assert_score(50, 3)  # 0 XP from mistake review
    click('#more')
    loc('#lobby').wait_for()
    assert loc('#open-mistakes .mistake-pill').inner_text().strip() == '0'
    click('#open-mistakes')
    loc('.mistakes-empty h2').wait_for()
    assert 'No mistakes to review yet' in loc('#round h2').inner_text()
    click('#back-to-foundations')
    loc('#lobby').wait_for()

    # Two-step Clear mistakes confirm
    click('[data-open-lesson="inflation-1"]')
    pick_option_by_text('£85')  # wrong
    click('#check')
    click('#round .back')
    loc('#lobby').wait_for()
    click('#open-mistakes')
    loc('#clear-mistakes').wait_for()
    assert 'Clear mistakes list' in loc('#clear-mistakes').inner_text()
    click('#clear-mistakes')
    assert 'Confirm clear all mistakes' in loc('#clear-mistakes').inner_text()
    click('#clear-mistakes')
    loc('.mistakes-empty h2').wait_for()
    assert 'No mistakes to review yet' in loc('#round h2').inner_text()
    click('#back-to-foundations')
    loc('#lobby').wait_for()
    click('[data-restart-lesson="inflation-1"]')
    loc('#round h2').wait_for()
    click('#round .back')
    loc('#lobby').wait_for()
    print('PASS: Mistakes review persistence, retry keep/clear (0 XP), two-step clear, empty state')

    # 7. Scorecard keeps 5 .xp-row items + guided lessons summary row
    click('#xp')
    assert loc('#scorecard').is_visible()
    assert loc('#scorecard .xp-row').count() == 5
    assert 'Guided lessons (2 / 12)' in loc('.foundations-score-row').inner_text()
    assert '20 XP' in loc('.foundations-score-row').inner_text()
    page.keyboard.press('Escape')
    assert not loc('#scorecard').is_visible()
    print('PASS: Scorecard preserves 5 .xp-row entries and displays guided lessons XP')

    # 8. Corrupt foundations payload preserves core daily game XP/streak
    ev(f"""localStorage.setItem('sethiway.learn.v1', JSON.stringify({{
        '{expected_day(2026, 12, 24)}': {{ grow: true, replay: true }},
        'foundations': 'corrupt-string'
    }}))""")
    page.reload()
    assert_score(20, 1)
    assert loc('#foundations-count').inner_text().strip() == '0 / 12 complete'
    print('PASS: Corrupt foundations sub-object safely ignored without wiping core progress')

    # 9. Blocked localStorage fallback
    ctx2 = browser.new_context(timezone_id='Europe/London', reduced_motion='reduce')
    p2 = ctx2.new_page()
    p2.set_default_timeout(4000)
    p2_errors = []
    p2.on('pageerror', lambda e: p2_errors.append(str(e)))
    p2.route('**/*', local)
    p2.add_init_script("Object.defineProperty(window, 'localStorage', { get() { throw Error('blocked'); } })")
    p2.goto(GAMES)
    p2.click('[data-open-lesson="debt-1"]')
    for ans in ('£24', '£76', '£120'):
        btns = p2.locator('.answers button')
        for i in range(btns.count()):
            if btns.nth(i).locator('span').inner_text().strip() == ans:
                btns.nth(i).click()
                break
        p2.click('#check')
        p2.click('#check')
    assert p2.locator('#save-warning').inner_text().strip()
    assert p2.locator('#xp').inner_text().strip() == '10 XP'
    p2.reload()
    assert p2.locator('#xp').inner_text().strip() == '0 XP'
    assert not p2_errors, p2_errors
    ctx2.close()
    print('PASS: Blocked localStorage keeps in-memory score, warns, and resets on reload')

    # 10. Verify unknown lesson hash falls back cleanly to lobby
    page.goto(GAMES + '#lesson/does-not-exist')
    assert loc('#lobby').is_visible()
    assert loc('#round').is_hidden()

    # Verify touch target heights on mobile 390px for key new buttons
    page.set_viewport_size({'width': 390, 'height': 844})
    min_h = ev("""() => {
        const els = [...document.querySelectorAll('.f-action-primary,.f-action-secondary,.topic-chip')];
        return Math.min(...els.map(el => el.getBoundingClientRect().height));
    }""")
    assert min_h >= 38, f'Mobile touch target too small: {min_h}px'
    print(f'PASS: Unknown hash safe fallback and mobile touch targets >= {min_h:.0f}px')

    assert not external, f'Unexpected external requests: {external}'
    assert not errors, f'Page errors: {errors}'
    assert not console_errors, f'Console errors: {console_errors}'
    context.close()
    print('ALL SW-58 PLAYWRIGHT CHECKS PASSED (0 errors, 0 external requests)')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('executable', nargs='?', default='/usr/bin/google-chrome')
    parser.add_argument('--screenshot-dir', default=None)
    args = parser.parse_args()
    shot_dir = Path(args.screenshot_dir) if args.screenshot_dir else None
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.executable, args=['--no-sandbox'])
        try:
            run(browser, shot_dir=shot_dir)
        finally:
            browser.close()


if __name__ == '__main__':
    main()
