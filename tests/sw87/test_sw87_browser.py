"""Offline regression tests for Daily Markets and SethiGames streaks (SW-87).

Run from repository root:
    python3 tests/sw87/test_sw87_browser.py /usr/bin/google-chrome
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = 'https://offline.test/'
GAMES = ROOT + 'sethigames.html'
DAILY = GAMES + '#daily'
HOME = ROOT + 'account.html'
HUB = ROOT + 'index.html'
DAY_MS = 86400000


def make_synthetic_edition(
    day: str,
    *,
    mode: str = 'daily',
    cutoff: str | None = None,
    source_date: str | None = None,
    prompt_prefix: str = '',
    xss_marker: str = '',
) -> dict:
    prev_day = (datetime.fromisoformat(day) - timedelta(days=1)).strftime('%Y-%m-%d')
    cutoff = cutoff or f'{prev_day}T22:00:00Z'
    source_date = source_date or prev_day
    sources = {
        'eq': {'name': f'Alpha Exchange {xss_marker}'.strip(), 'date': source_date, 'url': 'https://equities.example.com/report'},
        'rt': {'name': 'Beta Central Bank', 'date': source_date, 'url': 'https://rates.example.org/release'},
        'fx': {'name': 'Gamma FX Desk', 'date': source_date, 'url': 'https://fx.example.net/bulletin'},
        'cm': {'name': 'Delta Commodities', 'date': source_date, 'url': 'https://commodities.example.co.uk/daily'},
        'mc': {'name': 'Epsilon Statistics', 'date': source_date, 'url': 'https://macro.example.edu/survey'},
    }
    topic_sources = [
        ('Equities', 'eq'),
        ('Rates', 'rt'),
        ('FX', 'fx'),
        ('Commodities', 'cm'),
        ('Macro', 'mc'),
    ]
    topics = {}
    for topic, src_id in topic_sources:
        stories = []
        for idx in range(3):
            stories.append({
                'name': f'{topic} Desk {idx + 1} {xss_marker}'.strip()[:55],
                'asof': f'Synthetic {day} · Session {idx + 1}',
                'sources': [src_id],
                'headline': f'{topic} synthetic headline {idx + 1} for {day} {xss_marker}'.strip()[:125],
                'figures': {
                    f'{topic} metric': f'{10 + idx * 2}%',
                    'Session move': f'+{idx + 1}.5%',
                },
                'standard': {
                    'prompt': f'{prompt_prefix}{day} {topic} standard Q{idx + 1}: what is {10 + idx} + {idx + 1}?',
                    'options': [
                        f'{10 + idx + idx + 1}',
                        f'{10 + idx + idx + 2}',
                        f'{10 + idx + idx + 3}',
                        f'{10 + idx + idx + 4}',
                    ],
                    'why': f'Synthetic standard explanation for {topic} story {idx + 1} ({day}). {xss_marker}'.strip(),
                },
                'advanced': {
                    'prompt': f'{prompt_prefix}{day} {topic} advanced Q{idx + 1}: what is {(10 + idx) * 2} bps + {idx + 1} bps?',
                    'options': [
                        f'{(10 + idx) * 2 + idx + 1} bps',
                        f'{(10 + idx) * 2 + idx + 2} bps',
                        f'{(10 + idx) * 2 + idx + 3} bps',
                        f'{(10 + idx) * 2 + idx + 4} bps',
                    ],
                    'why': f'Synthetic advanced explanation for {topic} story {idx + 1} ({day}). {xss_marker}'.strip(),
                },
            })
        topics[topic] = stories
    return {
        'day': day,
        'cutoff': cutoff,
        'mode': mode,
        'sources': sources,
        'topics': topics,
    }


def make_member_script() -> str:
    base = Path('tests/home-member.js').read_text()
    return (
        base.replace(
            'window.fetch = async url => {',
            "const real=window.fetch.bind(window);\n"
            "window.fetch = async (url, o) => {\n"
            "  if (String(url).startsWith('markets/')) return real(url, o);",
        )
        .replace(
            'get:key=>saved[key], save:async(key,val)=>{saved[key]=val}',
            "get:key=>JSON.parse(localStorage.getItem('sw87_ws_'+key)||'null')||saved[key],"
            "save:async(key,val)=>{localStorage.setItem('sw87_ws_'+key,JSON.stringify(val))}",
        )
    )


def new_offline_context(
    browser,
    *,
    timezone_id: str = 'Europe/London',
    fixed_time: str = '2026-12-29T20:00:00Z',
    market_responder=None,
    reduced_motion: str = 'reduce',
    block_storage: bool = False,
):
    ctx = browser.new_context(timezone_id=timezone_id, reduced_motion=reduced_motion)
    member_script = make_member_script()
    errors: list[str] = []

    def handle_route(route):
        url = urlsplit(route.request.url)
        path = Path(url.path.lstrip('/'))
        if url.hostname != 'offline.test':
            return route.abort()
        if url.path.startswith('/markets/') and url.path.endswith('.json'):
            day_str = path.stem
            if market_responder is not None:
                resp = market_responder(day_str, route)
                if resp is None:
                    return  # responder handled route directly (e.g. deferred)
                if isinstance(resp, tuple):
                    status, body, content_type = resp
                    return route.fulfill(status=status, body=body, content_type=content_type)
                return route.fulfill(json=resp)
            is_weekend = datetime.fromisoformat(day_str).weekday() >= 5
            return route.fulfill(json=make_synthetic_edition(day_str, mode='weekend' if is_weekend else 'daily'))
        if not path.is_file():
            return route.abort()
        if path.name == 'sethiway-members.js' and 'account.html' in route.request.frame.url:
            return route.fulfill(body=member_script, content_type='application/javascript')
        return route.fulfill(path=str(path))

    ctx.route('**/*', handle_route)
    if block_storage:
        ctx.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})")
    page = ctx.new_page()
    page.set_default_timeout(4000)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.clock.set_fixed_time(fixed_time)
    return ctx, page, errors


def finish_daily_round(page, pick_idx: int = 0):
    page.click('[data-dm=start]')
    for _ in range(5):
        page.wait_for_selector('[data-answer]:enabled')
        page.locator('[data-answer]').nth(pick_idx).click()
        page.wait_for_selector('.dm-report')
        page.click('[data-dm=next]')
    page.wait_for_selector('.dm-review')


def check_fit(page, width: int, context_label: str):
    page.wait_for_timeout(40)
    overflow = page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
    assert not overflow, f'Horizontal overflow at {width}px ({context_label})'
    clipped = page.evaluate("""() => {
        const els = [...document.querySelectorAll(
            '#daily button, #daily h2, #daily h3, .dm-sources a, .dm-strap, .dm-spot a, #scorecard button, .sw-journey li'
        )].filter(el => el.offsetWidth > 0 && el.offsetHeight > 0);
        return els
            .filter(el => {
                const r = el.getBoundingClientRect();
                return r.left < -1 || r.right > innerWidth + 1;
            })
            .map(el => el.tagName + ':' + el.textContent.trim().slice(0, 30));
    }""")
    assert not clipped, f'Clipped elements at {width}px ({context_label}): {clipped}'


def check_contrast_samples(page, theme: str, label: str, findings: list[str]):
    """Measure luminance contrast on visible Daily Markets & Streak elements."""
    bad = page.evaluate("""() => {
        const parse = str => {
            const m = str.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
            if (!m) return null;
            return [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]];
        };
        const lum = ([r, g, b]) => {
            const f = c => {
                c /= 255;
                return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
            };
            return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
        };
        const bgOf = el => {
            let cur = el;
            while (cur && cur.nodeType === 1) {
                const bg = parse(getComputedStyle(cur).backgroundColor);
                if (bg && bg[3] > 0.85) return bg;
                cur = cur.parentElement;
            }
            return parse(getComputedStyle(document.body).backgroundColor) || [255, 255, 255, 1];
        };
        const ratio = (c1, c2) => {
            const l1 = lum(c1), l2 = lum(c2);
            return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
        };
        const selectors = [
            '#daily .dm-soft', '#daily .dm-note', '#daily .dm-primary',
            '#daily .dm-choices button[aria-pressed="true"]', '#daily .dm-options button:enabled',
            '#daily .dm-sources a', '#daily .dm-verdict',
            '[data-daily-card] .dm-info strong', '[data-daily-card] .dm-info small', '[data-daily-card] .dm-go',
            '#scorecard .sw-fire-caption', '#scorecard .sw-wallet button:enabled',
            '#scorecard .sw-wallet .sw-ice', '#scorecard .sw-journey strong', '#scorecard .sw-journey small'
        ];
        const issues = [];
        for (const sel of selectors) {
            for (const el of document.querySelectorAll(sel)) {
                if (el.offsetWidth === 0 || el.offsetHeight === 0) continue;
                const cs = getComputedStyle(el);
                const fg = parse(cs.color);
                const bg = bgOf(el);
                if (!fg || !bg) continue;
                const r = ratio(fg, bg);
                const large = parseFloat(cs.fontSize) >= 18.66 || (parseFloat(cs.fontSize) >= 14 && parseFloat(cs.fontWeight) >= 700);
                const minRatio = large ? 3.0 : 4.5;
                if (r < minRatio) {
                    issues.push({ sel, ratio: Number(r.toFixed(2)), minRatio, fg: cs.color, bg: `rgb(${bg[0]},${bg[1]},${bg[2]})` });
                }
            }
        }
        return issues;
    }""")
    for item in bad:
        findings.append(f'Contrast < {item["minRatio"]} ({theme}, {label}): {item["sel"]} ratio={item["ratio"]} fg={item["fg"]} bg={item["bg"]}')


def run_uk_midnight_and_dst(browser):
    # 1a. Spring-forward DST (Europe/London): 2026-03-29 23:59:50 BST -> 2026-03-30 00:00:05 BST (22:59:50Z -> 23:00:05Z)
    def spring_responder(day_str, _route):
        if day_str == '2026-03-29':
            return make_synthetic_edition('2026-03-29', mode='weekend', cutoff='2026-03-29T06:00:00Z', source_date='2026-03-27')
        if day_str == '2026-03-30':
            return make_synthetic_edition('2026-03-30', mode='daily', cutoff='2026-03-29T23:00:00Z', source_date='2026-03-30')
        return 404, 'missing', 'text/plain'

    ctx, p, errs = new_offline_context(browser, timezone_id='Europe/London', fixed_time='2026-03-29T22:59:50Z', market_responder=spring_responder)
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=start]')
    assert 'BST' in p.inner_text('.dm-note')
    assert '29 march 2026' in p.inner_text('.dm-issue').lower()
    finish_daily_round(p)
    assert p.inner_text('#xp') == '10 XP' and p.inner_text('#streak') == '1 day'

    p.clock.set_fixed_time('2026-03-29T23:00:05Z')  # 00:00:05 BST on 30 March 2026
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_selector('[data-dm=start]')
    assert '30 march 2026' in p.inner_text('.dm-issue').lower()
    finish_daily_round(p)
    assert p.inner_text('#xp') == '20 XP' and p.inner_text('#streak') == '2 days'
    assert not errs, errs
    ctx.close()

    # 1b. Autumn fall-back DST (Europe/London): 2026-10-25 (25-hour London day) -> 2026-10-26
    def autumn_responder(day_str, _route):
        if day_str == '2026-10-25':
            return make_synthetic_edition('2026-10-25', mode='weekend', cutoff='2026-10-24T23:05:00Z', source_date='2026-10-23')
        if day_str == '2026-10-26':
            return make_synthetic_edition('2026-10-26', mode='daily', cutoff='2026-10-26T00:00:00Z', source_date='2026-10-26')
        return 404, 'missing', 'text/plain'

    ctx, p, errs = new_offline_context(browser, timezone_id='Europe/London', fixed_time='2026-10-25T00:59:50Z', market_responder=autumn_responder)
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=start]')
    assert '25 october 2026' in p.inner_text('.dm-issue').lower()
    p.clock.set_fixed_time('2026-10-25T01:00:05Z')  # Clocks fall back 02:00 BST -> 01:00 GMT
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    assert '25 october 2026' in p.inner_text('.dm-issue').lower()
    p.clock.set_fixed_time('2026-10-25T23:59:50Z')  # Still 25 October in London
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    assert '25 october 2026' in p.inner_text('.dm-issue').lower()
    finish_daily_round(p)
    assert p.inner_text('#xp') == '10 XP' and p.inner_text('#streak') == '1 day'

    p.clock.set_fixed_time('2026-10-26T00:00:05Z')
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_selector('[data-dm=start]')
    assert '26 october 2026' in p.inner_text('.dm-issue').lower()
    assert 'GMT' in p.inner_text('.dm-note')
    finish_daily_round(p)
    assert p.inner_text('#xp') == '20 XP' and p.inner_text('#streak') == '2 days'
    assert not errs, errs
    ctx.close()

    # 1c. Year-end rollover + mid-round UK midnight blocks completing previous day's round
    ctx, p, errs = new_offline_context(browser, timezone_id='Europe/London', fixed_time='2026-12-31T23:59:50Z')
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=start]')
    p.click('[data-dm=start]')
    for _ in range(2):
        p.locator('[data-answer]').first.click()
        p.wait_for_selector('.dm-report')
        p.click('[data-dm=next]')
    p.wait_for_selector('[data-index="2"]')
    p.clock.set_fixed_time('2027-01-01T00:00:05Z')
    p.locator('[data-answer]').first.click()  # Should trigger rollover instead of recording pick 3
    p.wait_for_selector('[data-dm=start]')
    assert '1 january 2027' in p.inner_text('.dm-issue').lower()
    assert p.inner_text('#xp') == '0 XP' and p.inner_text('#streak') == '0 days'
    finish_daily_round(p)
    assert p.inner_text('#xp') == '10 XP' and p.inner_text('#streak') == '1 day'
    assert not errs, errs
    ctx.close()

    # 1d. Non-UK timezones (America/New_York UTC-5 and Pacific/Auckland UTC+13)
    ctx, p, errs = new_offline_context(browser, timezone_id='America/New_York', fixed_time='2026-12-29T23:30:00Z')
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=start]')
    finish_daily_round(p)
    assert p.inner_text('#xp') == '10 XP' and p.inner_text('#streak') == '1 day'
    p.clock.set_fixed_time('2026-12-30T00:05:00Z')  # Still 19:05 on 29 Dec in NY, but 30 Dec in London
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_selector('[data-dm=start]')
    assert '30 december 2026' in p.inner_text('.dm-issue').lower()
    finish_daily_round(p)
    assert p.inner_text('#xp') == '20 XP'
    assert p.inner_text('#streak') == '1 day'  # Both completed on same NY local calendar day
    assert not errs, errs
    ctx.close()

    ctx, p, errs = new_offline_context(browser, timezone_id='Pacific/Auckland', fixed_time='2026-12-29T20:00:00Z')
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=start]')
    assert '29 december 2026' in p.inner_text('.dm-issue').lower()
    finish_daily_round(p)
    assert p.inner_text('#xp') == '10 XP' and p.inner_text('#streak') == '1 day'
    p.reload()
    p.wait_for_selector('.dm-review')
    assert p.inner_text('#xp') == '10 XP' and p.inner_text('#streak') == '1 day'
    assert not errs, errs
    ctx.close()
    print('Group 1 passed: UK midnight, spring/autumn DST, year-end, mid-round rollover, NY & Auckland timezones', flush=True)


def run_slow_missing_invalid(browser):
    # 2a. Timeout (>7.5s) -> archive practice fallback, then slow recovery
    deferred = []
    mode_state = {'today': 'hang', 'yesterday': 'ok'}

    def responder(day_str, route):
        if day_str == '2026-12-29':
            if mode_state['today'] == 'hang':
                deferred.append(route)
                return None
            return make_synthetic_edition('2026-12-29')
        if day_str == '2026-12-28':
            if mode_state['yesterday'] == 'ok':
                return make_synthetic_edition('2026-12-28', cutoff='2026-12-28T06:00:00Z', source_date='2026-12-28')
            return 404, 'missing', 'text/plain'
        return 404, 'missing', 'text/plain'

    ctx, p, errs = new_offline_context(browser, fixed_time='2026-12-29T12:00:00Z', market_responder=responder)
    p.goto(DAILY)
    p.wait_for_selector('.dm-wait:has-text("Checking the edition")')
    # Fast-forward past 7500ms load abort timeout
    p.clock.fast_forward(7600)
    p.wait_for_selector('[data-dm=practice]')
    assert 'pending' in p.inner_text('.dm-wait').lower()
    # Recover on manual retry
    mode_state['today'] = 'ok'
    p.click('[data-dm=retry]')
    p.wait_for_selector('[data-dm=start]')
    assert '29 december 2026' in p.inner_text('.dm-issue').lower()
    assert not errs, errs
    for r in deferred:
        try:
            r.abort()
        except Exception:
            pass
    ctx.unroute('**/*')
    ctx.close()

    # 2b. Slow response superseded by UK midnight rollover (generation guard)
    stale_routes = []
    midnight_state = {'allow_29': False}

    def gen_responder(day_str, route):
        if day_str == '2026-12-29' and not midnight_state['allow_29']:
            stale_routes.append(route)
            return None
        if day_str == '2026-12-30':
            return make_synthetic_edition('2026-12-30', cutoff='2026-12-30T00:00:00Z', source_date='2026-12-30')
        return make_synthetic_edition(day_str)

    ctx, p, errs = new_offline_context(browser, fixed_time='2026-12-29T23:59:55Z', market_responder=gen_responder)
    p.goto(DAILY)
    p.wait_for_selector('.dm-wait:has-text("Checking the edition")')
    p.clock.set_fixed_time('2026-12-30T00:00:05Z')
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_selector('[data-dm=start]')
    assert '30 december 2026' in p.inner_text('.dm-issue').lower()
    if stale_routes:
        stale_routes[0].fulfill(json=make_synthetic_edition('2026-12-29'))
        p.wait_for_timeout(50)
    assert '30 december 2026' in p.inner_text('.dm-issue').lower()
    assert not errs, errs
    ctx.unroute('**/*')
    ctx.close()

    # 2c. Missing today + missing yesterday -> no practice button; missing today + valid yesterday -> archive practice leaves XP 0
    ctx, p, errs = new_offline_context(
        browser,
        fixed_time='2026-12-29T12:00:00Z',
        market_responder=lambda d, _r: (404, 'missing', 'text/plain'),
    )
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=retry]')
    assert p.locator('[data-dm=practice]').count() == 0
    assert not errs, errs
    ctx.close()

    ctx, p, errs = new_offline_context(
        browser,
        fixed_time='2026-12-29T12:00:00Z',
        market_responder=lambda d, _r: make_synthetic_edition('2026-12-28') if d == '2026-12-28' else (404, 'missing', 'text/plain'),
    )
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=practice]')
    p.click('[data-dm=practice]')
    p.wait_for_selector('[data-dm=start]')
    finish_daily_round(p)
    assert 'Archive practice · No XP' in p.inner_text('.dm-finish')
    assert p.inner_text('#xp') == '0 XP'
    assert p.evaluate('localStorage.getItem("sethiway.daily.v1.2026-12-28")') is None
    assert not errs, errs
    ctx.close()

    # 2d. Invalid issue payloads matrix + future cutoff recovery + XSS escaping
    bad_cases = [
        ('503', lambda: (503, 'unavailable', 'text/plain')),
        ('malformed json', lambda: (200, '{not valid json', 'application/json')),
        ('html page', lambda: (200, '<!doctype html><html><body>Error</body></html>', 'text/html')),
        ('oversized', lambda: (200, json.dumps(make_synthetic_edition('2026-12-29')) + ' ' * 110500, 'application/json')),
        ('wrong day', lambda: make_synthetic_edition('2026-12-28')),
        ('future cutoff', lambda: make_synthetic_edition('2026-12-29', cutoff='2026-12-29T18:00:00Z')),
        ('http source', lambda: _mutate(make_synthetic_edition('2026-12-29'), lambda d: d['sources']['eq'].__setitem__('url', 'http://equities.example.com/r'))),
        ('duplicate prompt', lambda: _mutate(make_synthetic_edition('2026-12-29'), lambda d: d['topics']['Rates'][0]['standard'].__setitem__('prompt', d['topics']['Equities'][0]['standard']['prompt']))),
    ]
    current_case = {'fn': bad_cases[0][1]}
    ctx, p, errs = new_offline_context(
        browser,
        fixed_time='2026-12-29T12:00:00Z',
        market_responder=lambda d, _r: current_case['fn']() if d == '2026-12-29' else (404, 'missing', 'text/plain'),
    )
    for label, fn in bad_cases:
        current_case['fn'] = fn
        p.goto(DAILY)
        p.wait_for_selector('[data-dm=retry]', timeout=4000)
        assert p.locator('[data-dm=start]').count() == 0, f'Expected rejection for {label}'

    # Weekend edition marked mode='daily' on Saturday 2027-01-02 must be rejected
    p.clock.set_fixed_time('2027-01-02T12:00:00Z')
    ctx.unroute('**/*')
    ctx.route('**/*', lambda r: (
        r.fulfill(json=make_synthetic_edition('2027-01-02', mode='daily', cutoff='2027-01-02T06:00:00Z'))
        if urlsplit(r.request.url).path.endswith('/markets/2027-01-02.json')
        else (r.fulfill(path=str(Path(urlsplit(r.request.url).path.lstrip('/')))) if urlsplit(r.request.url).hostname == 'offline.test' and Path(urlsplit(r.request.url).path.lstrip('/')).is_file() else r.abort())
    ))
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=retry]')
    assert p.locator('[data-dm=start]').count() == 0

    # Recovery after future cutoff time passes + XSS escaping check
    p.clock.set_fixed_time('2026-12-29T12:00:00Z')
    ctx.unroute('**/*')
    ctx.route('**/*', lambda r: (
        r.fulfill(json=make_synthetic_edition('2026-12-29', cutoff='2026-12-29T18:00:00Z', xss_marker='<img src=x onerror="window.__xss=1">'))
        if urlsplit(r.request.url).path.endswith('/markets/2026-12-29.json')
        else (r.fulfill(path=str(Path(urlsplit(r.request.url).path.lstrip('/')))) if urlsplit(r.request.url).hostname == 'offline.test' and Path(urlsplit(r.request.url).path.lstrip('/')).is_file() else r.abort())
    ))
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=retry]')
    p.clock.set_fixed_time('2026-12-29T18:05:00Z')
    p.click('[data-dm=retry]')
    p.wait_for_selector('[data-dm=start]')
    finish_daily_round(p)
    assert p.evaluate('window.__xss') is None

    # Corrupted and tampered localStorage records
    p.evaluate("""() => {
        localStorage.setItem('sethiway.daily.v1.2026-12-29', '{broken');
        localStorage.setItem('sethiway.daily.v1.2099-01-01', JSON.stringify({day:'2099-01-01',cutoff:'2099-01-01T06:00:00Z',picks:[0,0,0,0,0],step:5,score:5,level:'standard',focus:[],localDay:Date.UTC(2099,0,1)/86400000}));
    }""")
    p.reload()
    p.wait_for_selector('[data-dm=start]')
    assert p.inner_text('#xp') == '0 XP' and p.inner_text('#streak') == '0 days'

    p.evaluate("""() => {
        localStorage.setItem('sethiway.daily.v1.2026-12-29', JSON.stringify({day:'2026-12-29',cutoff:'2026-12-29T05:00:00Z',picks:[0],step:1,score:1,level:'standard',focus:[]}));
    }""")
    p.reload()
    p.wait_for_selector('.dm-shell:has-text("This edition has changed")')

    p.evaluate("""() => {
        localStorage.setItem('sethiway.daily.v1.2026-12-29', JSON.stringify({day:'2026-12-29',cutoff:'2026-12-29T18:00:00Z',picks:[0,0,0,0,0],step:5,score:5,level:'standard',focus:[],localDay:Date.UTC(2026,11,29)/86400000}));
    }""")
    # Force score mismatch by mutating picks to wrong answer index (correct is shuffled, check one mismatch)
    p.evaluate("""() => {
        const r = JSON.parse(localStorage.getItem('sethiway.daily.v1.2026-12-29'));
        r.score = 0; r.picks = [0,1,2,3,0];
        // Ensure at least one answer is actually right or wrong vs score=5
        r.score = 5;
        localStorage.setItem('sethiway.daily.v1.2026-12-29', JSON.stringify(r));
    }""")
    p.reload()
    p.wait_for_selector('.dm-shell:has-text("Unable to verify this attempt")')
    assert not errs, errs
    ctx.close()
    print('Group 2 passed: slow timeout/recovery, generation guard, missing/invalid issues, XSS & tampered records', flush=True)


def _mutate(obj, fn):
    fn(obj)
    return obj


def run_duplicate_tabs(browser):
    ctx, tab_a, errs = new_offline_context(browser, fixed_time='2026-12-29T20:00:00Z')
    tab_b = ctx.new_page()
    tab_b.set_default_timeout(4000)
    tab_b.on('pageerror', lambda e: errs.append(str(e)))
    tab_b.clock.set_fixed_time('2026-12-29T20:00:00Z')

    tab_home = ctx.new_page()
    tab_home.set_default_timeout(4000)
    tab_home.on('pageerror', lambda e: errs.append(str(e)))
    tab_home.clock.set_fixed_time('2026-12-29T20:00:00Z')

    tab_hub = ctx.new_page()
    tab_hub.set_default_timeout(4000)
    tab_hub.on('pageerror', lambda e: errs.append(str(e)))
    tab_hub.clock.set_fixed_time('2026-12-29T20:00:00Z')

    tab_a.goto(DAILY)
    tab_b.goto(DAILY)
    tab_home.goto(HOME)
    tab_hub.goto(HUB)
    tab_a.wait_for_selector('[data-dm=start]')
    tab_b.wait_for_selector('[data-dm=start]')
    tab_home.wait_for_selector('.dm-strap')
    tab_hub.wait_for_selector('.dm-strap')

    # Tab A starts -> Tab B syncs to Q1 via storage event
    tab_a.click('[data-dm=start]')
    tab_a.wait_for_selector('[data-answer][data-index="0"]')
    tab_b.wait_for_selector('[data-answer][data-index="0"]')

    # Simultaneous answer clicks across Tab A & Tab B on Q1
    tab_a.evaluate("document.querySelector('[data-answer=\"0\"]')?.click()")
    tab_b.evaluate("document.querySelector('[data-answer=\"1\"]')?.click()")
    tab_a.wait_for_selector('.dm-report')
    tab_b.wait_for_selector('.dm-report')
    saved_q1 = tab_a.evaluate("JSON.parse(localStorage.getItem('sethiway.daily.v1.2026-12-29'))")
    assert len(saved_q1['picks']) == 1

    # Complete remaining 4 questions in Tab A
    tab_a.click('[data-dm=next]')
    for _ in range(4):
        tab_a.wait_for_selector('[data-answer]:enabled')
        tab_a.locator('[data-answer="0"]').click()
        tab_a.wait_for_selector('.dm-report')
        tab_a.click('[data-dm=next]')
    tab_a.wait_for_selector('.dm-review')

    # Tab B, Home, and Hub all reflect completion via storage event without reload
    tab_b.wait_for_selector('.dm-review')
    assert tab_a.inner_text('#xp') == '10 XP' and tab_b.inner_text('#xp') == '10 XP'
    assert tab_a.inner_text('#streak') == '1 day' and tab_b.inner_text('#streak') == '1 day'
    tab_home.wait_for_selector('[data-module=daily] .dm-strap:has-text("Recap")')
    tab_hub.wait_for_selector('.dm-strap:has-text("Recap")')
    assert '10 XP earned' in tab_home.inner_text('[data-module=daily] .dm-strap')

    # Simultaneous 2x XP spend across Tab A and Tab B
    tab_a.click('#streak')
    tab_b.click('#streak')
    tab_a.wait_for_selector('[data-spend="2"]:enabled')
    tab_b.wait_for_selector('[data-spend="2"]:enabled')
    tab_a.click('[data-spend="2"]')
    tab_b.evaluate("document.querySelector('[data-spend=\"2\"]')?.click()")
    tab_a.wait_for_selector('#token-description:has-text("10 bonus")')
    tab_b.wait_for_selector('#token-description:has-text("10 bonus")')
    assert tab_a.inner_text('#xp') == '20 XP' and tab_b.inner_text('#xp') == '20 XP'
    assert tab_b.locator('[data-spend="2"]').is_disabled()
    assert not errs, errs
    ctx.close()
    print('Group 3 passed: duplicate tabs, simultaneous answers/multipliers & live Home/Hub sync', flush=True)


def run_return_from_home(browser):
    ctx, p, errs = new_offline_context(browser, fixed_time='2026-12-29T20:00:00Z')
    p.set_viewport_size({'width': 1440, 'height': 900})
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=start]')
    p.click('[data-topic=FX]')
    p.click('[data-level=advanced]')
    p.click('[data-dm=start]')
    for i in range(2):
        p.locator('[data-answer]').nth(i).click()
        p.wait_for_selector('.dm-report')
        p.click('[data-dm=next]')
    p.wait_for_selector('[data-index="2"]')

    # Go to Home via header link
    p.click('a[href="account.html"]')
    p.wait_for_selector('[data-module=daily] .dm-strap:has-text("Resume")')
    assert '2 of 5 answered · advanced' in p.inner_text('[data-module=daily] .dm-strap')

    # Customise Home: move Daily Markets down, hide/restore, then return via .dm-strap
    p.click('#customise-workspace')
    p.locator('[data-module=daily] button:has-text("Move down")').click()
    p.click('#customise-workspace')
    p.click('[data-module=daily] .dm-strap')
    p.wait_for_selector('[data-index="2"]')
    assert p.evaluate("JSON.parse(localStorage.getItem('sethiway.daily.v1.2026-12-29')).picks") == [0, 1]

    # Finish quiz, visit Home, return to Recap via .dm-strap, then test browser Back/Forward
    for i in range(3):
        p.locator('[data-answer]').first.click()
        p.wait_for_selector('.dm-report')
        p.click('[data-dm=next]')
    p.wait_for_selector('.dm-review')

    p.click('a[href="account.html"]')
    p.wait_for_selector('[data-module=daily] .dm-strap:has-text("Recap")')
    score = p.evaluate("JSON.parse(localStorage.getItem('sethiway.daily.v1.2026-12-29')).score")
    assert f'{score}/5 correct · 10 XP earned' in p.inner_text('[data-module=daily] .dm-strap')
    p.click('[data-module=daily] .dm-strap')
    p.wait_for_selector('.dm-review')
    p.go_back()
    p.wait_for_selector('[data-module=daily] .dm-strap:has-text("Recap")')
    p.go_forward()
    p.wait_for_selector('.dm-review')

    # Home member menu Learning progress shortcut & Home preview mode
    p.goto(HOME)
    p.wait_for_selector('#profile-trigger')
    p.click('#profile-trigger')
    p.click('#profile-menu [href$="progress"]')
    p.wait_for_selector('#scorecard[open]')
    assert p.locator('#xp-panel').is_visible()
    p.click('#hide-score')

    p.goto(HOME + '#customise')
    p.wait_for_selector('#workspace-modules[data-editing]')
    p.wait_for_selector('[data-module=daily] .dm-strap:has-text("Recap")')
    p.click('[data-module=daily] .dm-strap')
    p.wait_for_selector('.dm-review')

    # Public Hub carousel Quiz slide -> Daily Markets
    p.goto(HUB)
    p.wait_for_selector('.daily-switch')
    p.click('.daily-switch')
    p.wait_for_selector('.dm-spot a:has-text("Recap")')
    p.click('.dm-spot a')
    p.wait_for_selector('.dm-review')

    assert not errs, errs
    ctx.close()
    print('Group 4 passed: return from Home, Back/Forward, preview mode, progress shortcut & Hub slide', flush=True)


def run_freezes_and_multipliers(browser):
    # 5a. Multiple freezes bridging 2 consecutive missed days + UI indicators
    # 30-day streak ending 2027-01-27 (launch + 29), today = 2027-01-30 (missed Jan 28 & Jan 29)
    # Freezes earned: day 5 (+1), day 20 (+1), day 30 (+2) = 4 total; 2 spent on Jan 28 & Jan 29 -> 2 remaining
    ctx, p, errs = new_offline_context(browser, fixed_time='2027-01-30T12:00:00Z')
    p.goto(GAMES)
    p.evaluate("""() => {
        const launch = Date.UTC(2026, 11, 29) / 86400000;
        const log = Object.fromEntries(Array.from({length: 30}, (_, i) => [launch + i, {grow: true}]));
        localStorage.setItem('sethiway.learn.v1', JSON.stringify(log));
    }""")
    p.reload()
    assert p.inner_text('#streak') == '30 days'
    assert p.inner_text('#xp') == '300 XP'
    p.click('#streak')
    p.wait_for_selector('#streak-panel')
    assert '2' in p.inner_text('.sw-ice b')
    assert 'A freeze protected your streak yesterday.' in p.inner_text('.sw-fire-caption')
    # Before playing today, multiplier buttons are disabled with 'Play first'
    assert p.locator('[data-spend="2"]').is_disabled()
    assert p.locator('[data-spend="3"]').is_disabled()
    assert 'Play first' in p.inner_text('[data-spend="2"]')
    p.click('#xp-view')
    assert p.locator('#breakdown .week b:has-text("❄")').count() == 2
    p.keyboard.press('Escape')

    # Play Daily Markets today -> baseToday=10 -> 2x & 3x both become enabled; spend 2x -> 3x locked until tomorrow
    p.click('.dm-strap')
    finish_daily_round(p)
    assert p.inner_text('#xp') == '310 XP'
    assert p.inner_text('#streak') == '31 days'
    p.click('#streak')
    assert p.locator('[data-spend="2"]').is_enabled()
    assert p.locator('[data-spend="3"]').is_enabled()
    p.click('[data-spend="2"]')
    p.wait_for_selector('#token-description:has-text("10 bonus")')
    assert p.inner_text('#xp') == '320 XP'
    assert p.locator('[data-spend="2"]').is_disabled() and 'Active today' in p.inner_text('[data-spend="2"]')
    assert p.locator('[data-spend="3"]').is_disabled() and 'Tomorrow' in p.inner_text('[data-spend="3"]')
    # Programmatic click on 3x cannot stack a second multiplier on the same day
    p.evaluate("document.querySelector('[data-spend=\"3\"]')?.click()")
    assert p.inner_text('#xp') == '320 XP'
    p.keyboard.press('Escape')

    # Play a quick game later on the SAME day -> 2x automatically boosts later play too (+10 base + +10 bonus = +20)
    p.click('[data-dm=exit]') if p.locator('[data-dm=exit]').count() else p.click('.dm-bar a[href="#games"]')
    p.wait_for_selector('[data-game="0"]')
    p.click('[data-game="0"]')
    for _ in range(3):
        p.wait_for_selector('#round h2')
        p.keyboard.press('1')
        p.click('#check')
        p.click('#check')
    p.click('#more')
    assert p.inner_text('#xp') == '340 XP'

    # Next day (2027-01-31): play Daily Markets, then 3x multiplier IS available once today
    p.clock.set_fixed_time('2027-01-31T12:00:00Z')
    p.reload()
    p.click('.dm-strap')
    finish_daily_round(p)
    assert p.inner_text('#xp') == '350 XP' and p.inner_text('#streak') == '32 days'
    p.click('#streak')
    assert p.locator('[data-spend="3"]').is_enabled()
    p.click('[data-spend="3"]')
    p.wait_for_selector('#token-description:has-text("20 bonus")')
    assert p.inner_text('#xp') == '370 XP'
    assert p.locator('[data-spend="2"]').is_disabled() and 'Tomorrow' in p.inner_text('[data-spend="2"]')
    assert not errs, errs
    ctx.close()

    # 5b. Unbridgeable gap (5-day streak -> 1 freeze -> 2 missed days) resets streak to 0
    ctx, p, errs = new_offline_context(browser, fixed_time='2027-01-05T12:00:00Z')
    p.goto(GAMES)
    p.evaluate("""() => {
        const launch = Date.UTC(2026, 11, 29) / 86400000;
        const log = Object.fromEntries(Array.from({length: 5}, (_, i) => [launch + i, {grow: true}]));
        localStorage.setItem('sethiway.learn.v1', JSON.stringify(log));
    }""")
    p.reload()
    assert p.inner_text('#streak') == '0 days'
    p.click('#streak')
    assert '0' in p.inner_text('.sw-fire-hero strong')
    assert not errs, errs
    ctx.close()

    # 5c. Blocked localStorage on Daily Markets and multiplier spend
    ctx, p, errs = new_offline_context(browser, fixed_time='2026-12-29T20:00:00Z', block_storage=True)
    p.goto(DAILY)
    p.wait_for_selector('[data-dm=start]')
    assert p.locator('.dm-warn').is_visible()
    finish_daily_round(p)
    assert p.inner_text('#xp') == '10 XP'
    p.click('#streak')
    p.click('[data-spend="2"]')
    p.wait_for_selector('#token-description:has-text("10 bonus")')
    assert p.inner_text('#xp') == '20 XP'
    assert 'Storage unavailable' in p.inner_text('#save-warning')
    assert not errs, errs
    ctx.close()
    print('Group 5 passed: multiple freezes, one multiplier/day, later same-day play & blocked storage', flush=True)


def run_viewports_and_themes(browser) -> list[str]:
    findings: list[str] = []
    for width, height, theme in [
        (320, 720, 'light'),
        (320, 720, 'dark'),
        (390, 844, 'light'),
        (390, 844, 'dark'),
        (1440, 900, 'light'),
        (1440, 900, 'dark'),
    ]:
        ctx, p, errs = new_offline_context(browser, fixed_time='2026-12-29T20:00:00Z')
        p.add_init_script(f"localStorage.setItem('sw-appearance', '{theme}');")
        p.set_viewport_size({'width': width, 'height': height})

        # Hub (.dm-strap and .dm-spot)
        p.goto(HUB)
        p.wait_for_selector('.dm-strap')
        assert p.evaluate('document.documentElement.dataset.theme') == theme
        check_fit(p, width, f'hub-strap-{theme}')
        check_contrast_samples(p, theme, f'hub-{width}', findings)
        p.click('.daily-switch')
        p.wait_for_selector('.dm-spot a')
        check_fit(p, width, f'hub-spot-{theme}')

        # Home (account.html) normal + Customise
        p.goto(HOME)
        p.wait_for_selector('[data-module=daily] .dm-strap')
        check_fit(p, width, f'home-strap-{theme}')
        check_contrast_samples(p, theme, f'home-{width}', findings)
        p.click('#customise-workspace')
        check_fit(p, width, f'home-customise-{theme}')

        # SethiGames Daily Markets intro -> question -> report -> recap + #scorecard
        p.goto(DAILY)
        p.wait_for_selector('[data-dm=start]')
        check_fit(p, width, f'daily-intro-{theme}')
        check_contrast_samples(p, theme, f'daily-intro-{width}', findings)

        p.click('[data-dm=start]')
        p.wait_for_selector('[data-answer]:enabled')
        check_fit(p, width, f'daily-question-{theme}')
        check_contrast_samples(p, theme, f'daily-question-{width}', findings)

        # Toggle theme interactively via #sw-appearance without losing active question state
        alt_theme = 'light' if theme == 'dark' else 'dark'
        p.click('#sw-appearance')
        p.click(f'#sw-modes button[value="{alt_theme}"]')
        assert p.evaluate('document.documentElement.dataset.theme') == alt_theme
        assert p.locator('[data-answer][data-index="0"]:enabled').count() == 4
        p.click('#sw-appearance')
        p.click(f'#sw-modes button[value="{theme}"]')
        assert p.evaluate('document.documentElement.dataset.theme') == theme

        p.locator('[data-answer]').first.click()
        p.wait_for_selector('.dm-report')
        check_fit(p, width, f'daily-report-{theme}')
        check_contrast_samples(p, theme, f'daily-report-{width}', findings)

        p.click('[data-dm=next]')
        for _ in range(4):
            p.locator('[data-answer]').first.click()
            p.wait_for_selector('.dm-report')
            p.click('[data-dm=next]')
        p.wait_for_selector('.dm-review')
        check_fit(p, width, f'daily-recap-{theme}')

        p.click('#streak')
        p.wait_for_selector('#scorecard[open]')
        assert p.locator('#scorecard').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        check_fit(p, width, f'scorecard-streak-{theme}')
        check_contrast_samples(p, theme, f'scorecard-streak-{width}', findings)
        p.click('#xp-view')
        check_fit(p, width, f'scorecard-xp-{theme}')
        p.keyboard.press('Escape')

        assert not errs, errs
        ctx.close()

    # Pending edition with archive practice button at 320px and 1440px in both themes
    for width, theme in [(320, 'light'), (320, 'dark'), (1440, 'dark')]:
        ctx, p, errs = new_offline_context(
            browser,
            fixed_time='2026-12-29T12:00:00Z',
            market_responder=lambda d, _r: make_synthetic_edition('2026-12-28') if d == '2026-12-28' else (404, 'missing', 'text/plain'),
        )
        p.add_init_script(f"localStorage.setItem('sw-appearance', '{theme}');")
        p.set_viewport_size({'width': width, 'height': 800})
        p.goto(DAILY)
        p.wait_for_selector('[data-dm=practice]')
        check_fit(p, width, f'daily-pending-{theme}')
        assert not errs, errs
        ctx.close()
    print('Group 6 passed: 320/390/1440px in light and dark themes across Hub, Home, Daily & Streak', flush=True)
    return sorted(set(findings))


def main():
    exe = sys.argv[1] if len(sys.argv) > 1 else '/usr/bin/google-chrome'
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=str(Path(exe).resolve()), args=['--no-sandbox'])
        run_uk_midnight_and_dst(browser)
        run_slow_missing_invalid(browser)
        run_duplicate_tabs(browser)
        run_return_from_home(browser)
        run_freezes_and_multipliers(browser)
        findings = run_viewports_and_themes(browser)
        browser.close()
    if findings:
        print('Contrast/UI observations:')
        for f in findings:
            print(' -', f)


if __name__ == '__main__':
    main()
