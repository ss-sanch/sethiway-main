"""Offline Playwright regression suite for the SethiWay built preview (SW-73).

Usage:
  python3 tests/sw73/test_sw73_preview_journeys.py [--chromium /path/to/chrome] [--preview-dir /path/to/dist] [--build-script /path/to/build.py]

When --preview-dir is omitted, copies the source into a real disposable directory (no symlinks)
and builds into an explicit isolated output directory so checkout files and sentinels remain untouched.
All external services (Render APIs, Supabase, Web3Forms, CDNs) are intercepted offline.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import (  # noqa: E402
    make_route_handler,
    serve_directory,
    temporary_preview_build,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
VIEWPORTS = (320, 390, 1440)
THEMES = ('light', 'dark')
NATIVE_CSS_PAGES = ('index', 'account', 'sethigames')
CDN_TOOL_PAGES = ('sethistock', 'sethiquant', 'sethimacro', 'sethiportfolio')


def _default_chromium() -> str | None:
    candidates = [
        '/opt/ms-playwright/chromium-1255/chrome-linux64/chrome',
        '/usr/bin/google-chrome',
        '/usr/bin/chromium',
        '/usr/bin/chromium-browser',
    ]
    for path in candidates:
        if Path(path).is_file():
            return path
    return None


def _new_page(context, width: int = 1440, height: int = 900):
    page = context.new_page()
    page.set_viewport_size({'width': width, 'height': height})
    return page


def _check_header_geometry(page, width: int, allow_account_mobile_wrap: bool = False) -> list[str]:
    return page.evaluate(
        """(allowAccount) => {
            const row = document.querySelector('.site-header__row');
            if (!row) return ['Missing .site-header__row'];
            const problems = [];
            let prevRight = -1;
            for (const el of row.children) {
                if (el.hasAttribute('popover') || !el.offsetWidth) continue;
                const r = el.getBoundingClientRect();
                if (r.left < prevRight - 1 && !allowAccount) {
                    problems.push(`overlap:${el.className}`);
                }
                if (r.right > window.innerWidth + 1) {
                    problems.push(`overflow:${el.className}:${Math.round(r.right)}>${window.innerWidth}`);
                }
                if (el.scrollWidth > el.clientWidth + 1) {
                    problems.push(`clipped:${el.className}:${el.scrollWidth}>${el.clientWidth}`);
                }
                prevRight = r.right;
            }
            return problems;
        }""",
        allow_account_mobile_wrap,
    )


def _set_theme(page, mode: str) -> None:
    page.locator('#sw-appearance').wait_for()
    page.click('#sw-appearance')
    page.click(f'#sw-modes [value="{mode}"]')
    page.wait_for_function(
        "(expected) => document.documentElement.dataset.theme === expected",
        arg=mode,
    )


def _snapshot_tree(root: Path) -> dict[str, str] | None:
    if not root.exists():
        return None
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob('*'))
        if p.is_file()
    }


def _http_get(url: str) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def test_disposable_build_isolation_and_serving(
    preview_dir: Path,
    base_url: str,
    build_script_path: Path | None,
) -> None:
    # 1) Verify the live harness URL serves exact staged files from preview_dir, not raw checkout HTML.
    for filename in ('index.html', 'robots.txt', 'home-demo.js'):
        status, body = _http_get(f'{base_url}/{filename}')
        assert status == 200, f'Expected 200 for staged {filename}, got {status}'
        assert body == (preview_dir / filename).read_bytes(), f'Served {filename} diverged from {preview_dir}'
    assert (preview_dir / 'index.html').read_bytes() != (REPO_ROOT / 'index.html').read_bytes(), (
        'Staged index.html must reflect preview transformation, not raw checkout index.html'
    )
    if (preview_dir / 'review-guard.js').is_file():
        status, body = _http_get(f'{base_url}/review-guard.js')
        assert status == 200 and body == (preview_dir / 'review-guard.js').read_bytes()

    # 2) Prove a disposable copy containing a sentinel at source/review-dist/SENTINEL.txt
    #    is left intact while an explicit isolated output directory is built and served.
    with temporary_preview_build(
        REPO_ROOT,
        build_script_path=build_script_path,
        with_checkout_sentinel=True,
    ) as isolated_dist:
        assert isolated_dist.is_dir() and isolated_dist != REPO_ROOT / 'review-dist'
        with serve_directory(isolated_dist) as isolated_url:
            sentinel_status, _ = _http_get(f'{isolated_url}/SENTINEL.txt')
            assert sentinel_status == 404, f'Checkout sentinel leaked into served output ({sentinel_status})'
            idx_status, idx_body = _http_get(f'{isolated_url}/index.html')
            assert idx_status == 200 and idx_body == (isolated_dist / 'index.html').read_bytes()
            assert b'<title>Preview \xc2\xb7 ' in idx_body

    print('PASS disposable_build_isolation_and_serving')


def test_preview_sanitisation(preview_dir: Path) -> bool:
    is_sw72 = (preview_dir / 'review-guard.js').is_file()
    robots = (preview_dir / 'robots.txt').read_text(encoding='utf-8')
    assert 'Disallow: /' in robots, 'robots.txt must disallow indexing'
    assert not (preview_dir / 'admin.html').exists(), 'admin.html must not be published'
    assert not (preview_dir / 'sethiportfolio-admin.html').exists(), 'sethiportfolio-admin.html must not be published'
    assert not (preview_dir / 'market-risk-lab-v2.html').exists(), 'market-risk-lab-v2.html must not be published'

    pages = ['index', 'account', 'sethistock', 'sethimacro', 'sethiportfolio', 'sethiquant', 'sethigames']
    for extra in ('privacy', 'terms'):
        if (preview_dir / f'{extra}.html').is_file():
            pages.append(extra)

    for name in pages:
        html = (preview_dir / f'{name}.html').read_text(encoding='utf-8')
        assert '<meta name="robots" content="noindex,nofollow,noarchive">' in html, f'{name}.html missing noindex'
        assert '<title>Preview · ' in html, f'{name}.html missing Preview title prefix'
        assert 'name="access_key"' not in html, f'{name}.html leaked access_key'
        assert 'https://api.web3forms.com/submit' not in html, f'{name}.html retained web3forms action'
        assert 'href="admin.html' not in html and 'href="sethiportfolio-admin.html' not in html, (
            f'{name}.html still links to admin.html'
        )
        if is_sw72:
            assert 'src="review-guard.js"' in html, f'{name}.html missing review-guard.js'
            for forbidden in ('admin.html', 'sethiportfolio-admin.html', 'market-risk-lab-v2.html', '#owner-tools'):
                assert forbidden not in html, f'{name}.html retained forbidden SW-72 reference: {forbidden}'

    index_html = (preview_dir / 'index.html').read_text(encoding='utf-8')
    assert '>Try Home</a>' in index_html, 'index.html must show Try Home in preview'

    account_html = (preview_dir / 'account.html').read_text(encoding='utf-8')
    assert 'src="home-demo.js"' in account_html, 'account.html must load home-demo.js in preview'
    assert 'sethiway-members.js' not in account_html, 'account.html must not load live members script in preview'
    assert 'Preview with sample data' in account_html, 'account.html missing sample data note'

    if is_sw72:
        assert (preview_dir / '.sethiway-preview-build').is_file(), 'Missing SW-72 build marker'
        assert 'id="login-modal"' not in index_html, 'SW-72 index.html must strip login-modal'
        portfolio_html = (preview_dir / 'sethiportfolio.html').read_text(encoding='utf-8')
        assert 'Portfolio Admin' not in portfolio_html, 'SW-72 sethiportfolio.html must strip Portfolio Admin'

    print(f"PASS preview_sanitisation ({'sw-72' if is_sw72 else 'baseline'})")
    return is_sw72


def test_viewport_and_theme_matrix(context, base_url: str) -> None:
    page = context.new_page()
    page.set_default_timeout(5000)
    errors: list[str] = []
    page.on('pageerror', lambda err: errors.append(f'{page.url}: {err}'))

    for name in NATIVE_CSS_PAGES + CDN_TOOL_PAGES:
        page.goto(f'{base_url}/{name}.html', wait_until='domcontentloaded')
        page.locator('#sw-appearance').wait_for()
        for theme in THEMES:
            _set_theme(page, theme)
            for width in VIEWPORTS:
                page.set_viewport_size({'width': width, 'height': 900})
                page.wait_for_timeout(60)
                problems = _check_header_geometry(page, width)
                assert not problems, f'{name}@{width} {theme} header issues: {problems}'
                if name in NATIVE_CSS_PAGES:
                    overflow = page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
                    assert overflow <= 0, f'{name}@{width} {theme} horizontal overflow: +{overflow}px'
        _set_theme(page, 'light')

    assert not errors, f'Page errors in viewport/theme matrix: {errors}'
    page.close()
    print('PASS viewport_and_theme_matrix (320, 390, 1440 px; light & dark)')


def test_home_demo_journey(context, base_url: str) -> None:
    page = _new_page(context)
    page.set_default_timeout(5000)
    errors: list[str] = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    page.goto(f'{base_url}/account.html')
    page.locator('#paper-chart').wait_for()
    assert 'Alex' in page.locator('#hello').inner_text()
    assert page.locator('#markets article').count() == 4
    assert page.locator('#saved-tickers li').count() == 7
    assert page.locator('#releases li').count() >= 1

    # Keyboard scrubbing on the paper portfolio chart
    page.click('#paper-chart')
    page.keyboard.press('ArrowLeft')
    assert 'Benchmark' in page.locator('#point').inner_text()

    # Switch benchmark & open holdings disclosure
    page.select_option('#paper-benchmark', 'founder')
    page.locator('#paper-chart').wait_for()
    page.locator('#positions summary').click()
    assert page.locator('#paper-holdings li').count() == 5

    # Create a new paper portfolio in demo mode
    page.click('#paper-create')
    page.fill('#paper-title', 'Synthetic Cash Plan')
    page.fill('#paper-cash-input', '450')
    page.click('#paper-form button:first-child')
    assert page.locator('#paper-value').inner_text() == '£450'

    # Watchlist add & remove
    page.fill('#workspace-ticker', 'TSLA')
    page.click('#add-ticker button')
    page.locator('[aria-label="Remove TSLA"]').wait_for()
    page.click('[aria-label="Remove TSLA"]')
    assert page.locator('#saved-tickers li').count() == 7

    # Customise workspace
    page.click('#customise-workspace')
    page.fill('#personal-name', 'Morgan')
    assert 'Morgan' in page.locator('#hello').inner_text()
    page.click('[data-module="stocks"] input[type="checkbox"]')
    page.click('#customise-workspace')
    assert not page.locator('#saved-tickers').is_visible()
    page.click('#customise-workspace')
    page.click('[data-module="stocks"] input[type="checkbox"]')
    page.click('#customise-workspace')

    # Quick actions & profile reset demo
    page.click('#quick')
    assert page.locator('#quick-panel a').count() == 4
    page.keyboard.press('Escape')
    page.click('#profile-trigger')
    assert page.locator('#profile-email').inner_text().strip() == 'Sample account'
    assert page.locator('#sign-out').inner_text().strip() == 'Reset demo'
    page.click('#sign-out')
    page.locator('#paper-chart').wait_for()
    assert page.locator('#paper-name').inner_text().strip() == 'Global growth'

    # Mobile check on Home demo
    page.set_viewport_size({'width': 320, 'height': 900})
    _set_theme(page, 'dark')
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    assert not errors, errors
    page.close()
    print('PASS home_demo_journey')


def test_menu_keyboard_and_carousel_journey(context, base_url: str, *, is_sw72: bool = False) -> None:
    page = _new_page(context)
    page.set_default_timeout(5000)
    errors: list[str] = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    page.clock.install()
    page.goto(f'{base_url}/index.html')
    page.locator('#sw-appearance').wait_for()
    assert page.locator('[data-member-link]').inner_text().strip() == 'Try Home'

    # Carousel auto-rotation MSFT -> AAPL -> GOOGL, hover pause, keyboard bar nav, pause/play
    card = page.locator('.company-example')
    assert card.get_attribute('data-ticker') == 'MSFT'
    page.clock.fast_forward(12500)
    assert card.get_attribute('data-ticker') == 'AAPL'
    card.hover()
    page.clock.fast_forward(13000)
    assert card.get_attribute('data-ticker') == 'AAPL'
    page.locator('.series-picker button').last.click()
    page.locator('.company-switch button').nth(2).click()
    assert card.get_attribute('data-ticker') == 'GOOGL'
    assert page.locator('.reading strong').inner_text() == '$132.17B'
    assert '0001652044' in page.locator('.source-line a').get_attribute('href')
    page.locator('.columns button').first.press('End')
    page.locator('.columns button').last.press('ArrowLeft')
    assert 'FY2024' in page.locator('.reading').inner_text()
    page.mouse.move(1, 1)
    page.evaluate('document.activeElement.blur()')
    page.clock.fast_forward(13000)
    assert card.get_attribute('data-ticker') == 'GOOGL'
    page.locator('.rotation').click()
    page.clock.fast_forward(13000)
    assert card.get_attribute('data-ticker') == 'MSFT'

    # Reduced motion disables automatic rotation
    page.emulate_media(reduced_motion='reduce')
    page.goto(f'{base_url}/index.html')
    page.clock.fast_forward(14000)
    assert card.get_attribute('data-ticker') == 'MSFT'
    assert 'Play' in page.locator('.rotation').get_attribute('aria-label')

    # Command palette keyboard access (Ctrl+K, ArrowDown, Tab trap, Escape)
    page.keyboard.press('Control+k')
    page.locator('#command-palette').wait_for(state='visible')
    page.fill('#command-palette-input', 'AAPL')
    page.keyboard.press('ArrowDown')
    page.keyboard.press('Tab')
    assert page.evaluate("Boolean(document.activeElement.closest('#command-palette'))")
    page.keyboard.press('Escape')
    assert page.locator('#command-palette').is_hidden()
    assert page.evaluate("document.activeElement.id") == 'command-palette-trigger'

    # Mobile menu popover at 320 px
    page.set_viewport_size({'width': 320, 'height': 900})
    page.click('.site-header__menu')
    links = page.locator('#site-header-menu a').all_text_contents()
    assert links == ['Home', 'SethiStock', 'SethiMacro', 'SethiPortfolio', 'SethiQuant', 'Games']
    page.keyboard.press('Escape')

    # Preview feedback submission guard (inline notice in SW-72; alert dialog in baseline)
    dialogs: list[str] = []
    page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
    page.fill('#name', 'Test User')
    page.fill('#email', 'test@example.com')
    page.fill('#message', 'Preview feedback check')
    page.click('#idea-form button[type="submit"]')
    if is_sw72:
        notice = page.locator('#idea-form [data-preview-disabled-notice]')
        notice.wait_for(state='visible')
        assert 'disabled in this preview' in notice.inner_text()
        assert not dialogs, f'Unexpected alert dialog under SW-72 review-guard: {dialogs}'
        guard_check = page.evaluate("""async () => {
            const tRes = await fetch(new Request('https://sethistock-api.onrender.com/api/telemetry/log', { method: 'POST', body: '{}' }));
            const mRes = await fetch('https://gqqftksplktxfrilltsx.supabase.co/rest/v1/markowitz_telemetry', { method: 'POST', body: '{}' });
            const fRes = await fetch('https://api.web3forms.com/submit', { method: 'POST', body: '{}' });
            const beaconOk = navigator.sendBeacon('https://sethistock-api.onrender.com/api/telemetry/log', '{}');
            return { tStatus: tRes.status, mStatus: mRes.status, fStatus: fRes.status, beaconOk };
        }""")
        assert guard_check == {'tStatus': 200, 'mStatus': 200, 'fStatus': 403, 'beaconOk': True}, guard_check
    else:
        assert dialogs and 'disabled in this preview' in dialogs[0]

    assert not errors, errors
    page.close()
    print('PASS menu_keyboard_and_carousel_journey')


def test_stock_search_and_history_journey(context, base_url: str, form_log: list[str]) -> None:
    page = _new_page(context)
    page.set_default_timeout(6000)
    errors: list[str] = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    # 1) Launcher validation & autocomplete on index.html
    page.goto(f'{base_url}/index.html')
    page.click('#stock-launcher button[type="submit"]')
    assert page.locator('#launcher-error').is_visible()
    page.fill('#launcher-ticker', 'MS')
    page.locator('#launcher-suggestions button').first.wait_for()
    assert 'MSFT' in page.locator('#launcher-suggestions').inner_text()
    page.keyboard.press('ArrowDown')
    page.keyboard.press('Enter')
    page.wait_for_url('**/sethistock.html?ticker=MSFT*')

    # 2) MSFT analysis on sethistock.html
    page.wait_for_function("document.getElementById('display-ticker')?.textContent.trim() === 'MSFT'")
    page.wait_for_function("document.getElementById('display-price')?.textContent.includes('$428.60')")
    assert page.locator('#sethi-score').inner_text().strip() == '82/100'

    # Stats tabs keyboard navigation
    first_tab = page.locator('.stats-tabs [role="tab"]').first
    first_tab.focus()
    first_tab.press('ArrowRight')
    assert page.locator('.stats-tabs [role="tab"]').nth(1).get_attribute('aria-selected') == 'true'

    # Save MSFT to guest watchlist
    page.click('#watchlist-btn')
    page.wait_for_function("JSON.parse(localStorage.getItem('sethiWatchlist') || '[]').includes('MSFT')")

    # 3) Search AAPL from within sethistock.html and confirm recent history updates
    page.fill('#ticker-input', 'AAPL')
    page.click('#search-btn')
    page.wait_for_function("document.getElementById('display-ticker')?.textContent.trim() === 'AAPL'")
    page.wait_for_function("document.getElementById('display-price')?.textContent.includes('$241.73')")

    # Revisit sethistock.html start panel (no query params) and verify recent research + clear
    page.goto(f'{base_url}/sethistock.html')
    page.locator('#start-recent-list strong').first.wait_for()
    recent_tickers = page.locator('#start-recent-list strong').all_text_contents()
    assert recent_tickers[:2] == ['AAPL', 'MSFT'], f'Unexpected recent list: {recent_tickers}'
    page.click('#start-clear-recent')
    assert page.locator('#start-recent-group').is_hidden()
    assert page.evaluate("document.activeElement.id") == 'ticker-input'

    # Watchlist overflow scroll controls
    page.evaluate("""async () => {
        for (let i = 0; i < 14; i++) await SethiWayMembers.setTicker('TST' + i, true);
    }""")
    next_btn = page.get_by_role('button', name='More saved tickers')
    next_btn.click()
    page.wait_for_function("document.querySelector('#watchlist-container').scrollLeft > 0")

    # Hub Continue banner on index.html reflects last visited stock
    page.goto(f'{base_url}/index.html')
    assert page.locator('#hub-continue').is_visible()
    assert 'SethiStock' in page.locator('#hub-continue-label').inner_text()

    # Failing ticker shows recovery banner without page exception
    page.goto(f'{base_url}/sethistock.html?ticker=FAILCO')
    page.locator('#error-banner:not(.hidden)').wait_for()
    assert 'FAILCO' in page.locator('#error-banner').inner_text()

    assert not form_log, f'Web3Forms should never be requested: {form_log}'
    assert not errors, errors
    page.close()
    print('PASS stock_search_and_history_journey')


def test_quant_allocation_journey(context, base_url: str) -> None:
    page = _new_page(context)
    page.set_default_timeout(5000)
    errors: list[str] = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    page.goto(f'{base_url}/sethiquant.html')
    assert page.locator('#allocation-total').inner_text().strip() == '100%'
    assert page.locator('#allocation-caption').inner_text().strip() == 'Allocated'

    # Editing weight updates allocation ring & catches invalid total
    page.fill('#weight-0', '23')
    assert page.locator('#allocation-total').inner_text().strip() == '93%'
    assert page.locator('#allocation-caption').inner_text().strip() == 'Target 100%'
    page.click('#run-baseline-btn')
    assert page.locator('#risk-error').is_visible()
    assert 'Must total 100%' in page.locator('#risk-error').inner_text()

    # Restore valid 100% and run synthetic baseline analysis
    page.fill('#weight-0', '30')
    assert page.locator('#allocation-total').inner_text().strip() == '100%'
    page.click('#run-baseline-btn')
    page.locator('#risk-diagnostics').wait_for(state='visible')
    assert '4,490' in page.locator('#mc-var').inner_text()
    assert '6,120' in page.locator('#mc-es').inner_text()

    # Detail tab switching
    page.click('#risk-tab-stress')
    assert not page.locator('#stress-view').evaluate("el => el.classList.contains('hidden')")
    assert page.locator('#risk-detail-title').inner_text().strip() == 'Stress Testing'
    page.click('#risk-tab-correlation')
    assert not page.locator('#correlation-view').evaluate("el => el.classList.contains('hidden')")
    assert page.locator('#risk-detail-title').inner_text().strip() == 'Asset Correlation Matrix'

    # Portfolio Optimiser handoff and Options payoff disclosure
    page.click('#open-portfolio-optimiser')
    assert not page.locator('#mkw-portfolio-context').is_hidden()
    page.locator('#options-insights summary').click()
    assert page.locator('#options-insights').get_attribute('open') is not None

    # Panel switcher in Quant
    btns = page.locator('[data-quant-result]')
    if btns.count() >= 2:
        btns.nth(1).click()
        assert btns.nth(1).get_attribute('aria-pressed') == 'true'

    assert not errors, errors
    page.close()
    print('PASS quant_allocation_journey')


def test_macro_journey(context, base_url: str) -> None:
    page = _new_page(context)
    page.set_default_timeout(5000)
    errors: list[str] = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    page.goto(f'{base_url}/sethimacro.html')
    page.wait_for_function(
        "document.getElementById('macro-dashboard-content')?.classList.contains('opacity-100')"
    )
    assert page.locator('#kpi-sahm-val').inner_text().strip() == '0.23%'
    assert page.locator('#kpi-spread-val').inner_text().strip() == '0.28%'
    assert page.locator('#kpi-fed-val').inner_text().strip() == '4.25%'
    assert page.locator('#kpi-risk-val').inner_text().strip() == '62'
    assert 'Growth' in page.locator('#regime-label').inner_text()
    assert page.locator('#timeline-past > div').count() == 2
    assert page.locator('#timeline-future > div').count() == 3

    # Section links & manual refresh
    page.click('.site-header__link[href="#currencies"]')
    assert page.url.endswith('#currencies')
    page.click('button:has-text("Refresh Data")')
    page.wait_for_function(
        "document.getElementById('macro-dashboard-content')?.classList.contains('opacity-100')"
    )

    assert not errors, errors
    page.close()
    print('PASS macro_journey')


def test_portfolio_journey(context, base_url: str) -> None:
    page = _new_page(context)
    page.set_default_timeout(5000)
    errors: list[str] = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    page.goto(f'{base_url}/sethiportfolio.html')
    page.wait_for_function("document.getElementById('portfolio-name')?.textContent.includes('Fundamental')")
    assert '62,450' in page.locator('#portfolio-value').inner_text()
    assert '+' in page.locator('#total-return').inner_text()
    assert page.locator('#holdings-table tr').count() >= 3

    # Search holdings
    page.fill('#holding-search', 'MSFT')
    assert page.locator('#holdings-table tr:not([hidden])').count() == 1
    assert '1 of 3' in page.locator('#holding-count').inner_text()
    page.fill('#holding-search', '')
    assert page.locator('#holdings-table tr:not([hidden])').count() == 3

    # Switch Portfolio Lab tabs & diagnostic subtabs
    page.click('[data-lab-tab="performance"]')
    page.locator('#lab-panel-performance').wait_for(state='visible')
    page.click('[data-performance-diagnostic="benchmark"]')
    assert page.locator('[data-performance-diagnostic="benchmark"]').get_attribute('aria-selected') == 'true'

    page.click('[data-lab-tab="risk"]')
    page.locator('#lab-panel-risk').wait_for(state='visible')
    page.wait_for_function("document.getElementById('risk-top-name')?.textContent.trim() === 'MSFT'")

    page.click('[data-lab-tab="fx"]')
    page.locator('#lab-panel-fx').wait_for(state='visible')
    page.wait_for_function("document.getElementById('fx-largest-name')?.textContent.trim() === 'MSFT'")

    page.click('[data-lab-tab="whatif"]')
    page.locator('#lab-panel-whatif').wait_for(state='visible')

    assert not errors, errors
    page.close()
    print('PASS portfolio_journey')


def test_games_navigation_journey(context, base_url: str) -> None:
    page = _new_page(context)
    page.set_default_timeout(5000)
    errors: list[str] = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    # From index.html -> SethiGames
    page.goto(f'{base_url}/index.html')
    page.click('.game-feature a[href="sethigames.html"]')
    page.wait_for_url('**/sethigames.html')
    page.locator('#begin').wait_for()

    # Start lesson & return to lobby
    page.click('#begin')
    page.locator('#round h2').wait_for()
    page.click('#round .back')
    page.locator('#lobby').wait_for()

    # Open Market Replay & return to lobby
    page.click('[data-game="4"]')
    page.locator('#replay').wait_for(state='visible')
    page.click('#leave-replay')
    page.locator('#lobby').wait_for(state='visible')

    # Progress scorecard dialog & Escape
    page.click('#streak')
    page.locator('#scorecard').wait_for(state='visible')
    page.keyboard.press('Escape')
    assert page.locator('#scorecard').is_hidden()

    # Tools popover navigation and Home link from sethigames
    page.click('.site-header__menu--tools')
    tool_links = page.locator('#site-header-menu a').all_text_contents()
    assert tool_links == ['SethiMacro', 'SethiStock', 'SethiPortfolio', 'SethiQuant']
    page.click('#site-header-menu a[href="sethiquant.html"]')
    page.wait_for_url('**/sethiquant.html')

    # From account.html -> Learning progress hash
    page.goto(f'{base_url}/account.html')
    page.click('#profile-trigger')
    page.click('#profile-menu a[href="sethigames.html#progress"]')
    page.wait_for_url('**/sethigames.html#progress')
    page.locator('#scorecard').wait_for(state='visible')
    page.click('#hide-score')

    # Back to Home from sethigames
    page.click('.site-header__primary[href="account.html"]')
    page.wait_for_url('**/account.html')
    page.locator('#paper-chart').wait_for()

    assert not errors, errors
    page.close()
    print('PASS games_navigation_journey')


def probe_preview_findings(context, base_url: str, preview_dir: Path) -> list[dict]:
    """Verify real preview integration gaps so SW-73 reports reproducible facts only."""
    findings: list[dict] = []
    page = _new_page(context)
    page.set_default_timeout(4000)

    # Finding 1: home-demo.js is only injected on account.html, so visiting tools never updates Home's Continue researching
    page.goto(f'{base_url}/sethistock.html?ticker=MSFT')
    page.wait_for_function("document.getElementById('display-ticker')?.textContent.trim() === 'MSFT'")
    sw_recent = page.evaluate("localStorage.getItem('sw-recent-1:demo')")
    if not sw_recent:
        findings.append({
            'id': 'SW73-F1',
            'area': 'Home demo / cross-page history',
            'detail': 'Tool pages load sethiway-members.js (no session), so home-nav.js never writes sw-recent-1:demo and Home Continue researching stays empty.',
            'fix': 'In review/build.py (SW-72), inject a lightweight demo-session shim or home-demo.js read-only session stub across tool pages.',
        })

    # Finding 2: sethiportfolio.html header button still reads "Portfolio Admin" while rewritten to account.html
    portfolio_html = (preview_dir / 'sethiportfolio.html').read_text(encoding='utf-8')
    if 'Portfolio Admin' in portfolio_html:
        findings.append({
            'id': 'SW73-F2',
            'area': 'Preview build / Portfolio navigation',
            'detail': 'review/build.py rewrites href="sethiportfolio-admin.html" to href="account.html" while leaving the "Portfolio Admin" label and tooltip.',
            'fix': 'In review/build.py (SW-72), remove or relabel Portfolio Admin links in preview output instead of pointing them to account.html.',
        })

    # Finding 3: index.html and sethistock.html retain JS redirects to excluded admin pages
    index_html = (preview_dir / 'index.html').read_text(encoding='utf-8')
    stock_html = (preview_dir / 'sethistock.html').read_text(encoding='utf-8')
    if "window.location.href = 'admin.html'" in index_html or 'sethiportfolio-admin.html' in stock_html:
        findings.append({
            'id': 'SW73-F3',
            'area': 'Preview build / JS admin redirects',
            'detail': 'index.html retains window.location.href = "admin.html" and sethistock.html retains sethiportfolio-admin.html redirect (both excluded from preview).',
            'fix': 'In review/build.py (SW-72), strip #login-modal / admin-login-form or block navigation to unpublished admin pages.',
        })

    # Finding 4: Reset demo in home-demo.js reloads without clearing sw-first-name:demo
    page.goto(f'{base_url}/account.html')
    page.locator('#paper-chart').wait_for()
    page.click('#customise-workspace')
    page.fill('#personal-name', 'PersistedName')
    page.click('#profile-trigger')
    page.click('#sign-out')
    page.locator('#paper-chart').wait_for()
    if 'PersistedName' in page.locator('#hello').inner_text():
        findings.append({
            'id': 'SW73-F4',
            'area': 'Home demo / Reset demo',
            'detail': 'Clicking Reset demo reloads account.html without clearing localStorage keys (e.g. sw-first-name:demo), so customised name persists.',
            'fix': 'In review/home-demo.js, remove sw-first-name:demo and sw-welcome:demo from localStorage before calling location.reload().',
        })

    # Finding 5: sethimacro.html and sethiportfolio.html call Plotly without typeof Plotly guard
    macro_src = (preview_dir / 'sethimacro.html').read_text(encoding='utf-8')
    if "typeof Plotly === 'undefined'" not in macro_src and 'Plotly.newPlot(' in macro_src:
        findings.append({
            'id': 'SW73-F5',
            'area': 'Macro & Portfolio offline resilience',
            'detail': 'sethimacro.html and sethiportfolio.html call Plotly.newPlot/react without guarding typeof Plotly !== "undefined", crashing if CDN Plotly fails.',
            'fix': 'Guard Plotly calls in sethimacro.html and sethiportfolio.html with typeof Plotly !== "undefined", matching sethistock.html.',
        })

    # Finding 6: home-demo.js fetch wrapper assumes string URLs; sethiquant markowitz_telemetry bypasses /telemetry/ substring
    home_demo_src = (preview_dir / 'home-demo.js').read_text(encoding='utf-8')
    quant_src = (preview_dir / 'sethiquant.html').read_text(encoding='utf-8')
    has_review_guard = (preview_dir / 'review-guard.js').is_file()
    if 'url.includes(' in home_demo_src or ("from('markowitz_telemetry')" in quant_src and not has_review_guard):
        detail = (
            'home-demo.js on account.html calls url.includes() assuming a string (not Request)'
            if has_review_guard
            else 'home-demo.js calls url.includes() assuming a string (not Request), and sethiquant.html logs to Supabase markowitz_telemetry without /telemetry/ path.'
        )
        findings.append({
            'id': 'SW73-F6',
            'area': 'Preview fetch/telemetry isolation',
            'detail': detail,
            'fix': 'Normalise typeof input === "string" ? input : input?.url in home-demo.js and suppress markowitz_telemetry in preview.',
        })

    page.close()
    return findings


def run_suite(
    chromium_path: str | None,
    preview_dir_arg: str | None,
    build_script_arg: str | None = None,
) -> int:
    build_script_path = Path(build_script_arg).resolve() if build_script_arg else None
    repo_dist_before = _snapshot_tree(REPO_ROOT / 'review-dist')

    def execute(preview_dir: Path) -> int:
        is_sw72 = test_preview_sanitisation(preview_dir)
        telemetry_log: list[str] = []
        form_log: list[str] = []
        blocked_log: list[str] = []
        intercepted_log: list[dict[str, str]] = []
        all_requests: list[str] = []

        with serve_directory(preview_dir) as base_url, sync_playwright() as p:
            test_disposable_build_isolation_and_serving(preview_dir, base_url, build_script_path)
            launch_kwargs = {'args': ['--no-sandbox']}
            if chromium_path:
                launch_kwargs['executable_path'] = chromium_path
            browser = p.chromium.launch(**launch_kwargs)
            try:
                context = browser.new_context(timezone_id='Europe/London')
                context.on('request', lambda req: all_requests.append(req.url))
                context.route(
                    '**/*',
                    make_route_handler(
                        fail_stock_tickers={'FAILCO'},
                        blocked_requests_log=blocked_log,
                        telemetry_log=telemetry_log,
                        form_log=form_log,
                        intercepted_requests_log=intercepted_log,
                    ),
                )
                test_viewport_and_theme_matrix(context, base_url)
                test_home_demo_journey(context, base_url)
                test_menu_keyboard_and_carousel_journey(context, base_url, is_sw72=is_sw72)
                test_stock_search_and_history_journey(context, base_url, form_log)
                test_quant_allocation_journey(context, base_url)
                test_macro_journey(context, base_url)
                test_portfolio_journey(context, base_url)
                test_games_navigation_journey(context, base_url)
                findings = probe_preview_findings(context, base_url, preview_dir)

                external_urls = [
                    u for u in all_requests
                    if (urlsplit(u).hostname or '').lower() not in ('127.0.0.1', 'localhost', '')
                    and not u.startswith(('data:', 'blob:', 'about:'))
                ]
                intercepted_counts = Counter(item['url'] for item in intercepted_log)
                seen_counts = Counter(external_urls)
                assert intercepted_log, 'Expected external requests to be triggered and intercepted offline'
                for url, count in seen_counts.items():
                    assert intercepted_counts[url] >= count, (
                        f'External request bypassed route interception: {url} (seen {count}, intercepted {intercepted_counts[url]})'
                    )
                assert not blocked_log, f'Unexpected external hosts requested: {blocked_log}'

                host_summary = dict(sorted(Counter(item['host'] for item in intercepted_log).items()))
                print(f'PASS external_request_interception ({len(intercepted_log)} external requests intercepted: {host_summary})')
                print(f'REPORTED_FINDINGS ({len(findings)}):')
                for item in findings:
                    print(f"  - {item['id']} [{item['area']}]: {item['detail']}")
            finally:
                browser.close()
        return 0

    try:
        if preview_dir_arg:
            return execute(Path(preview_dir_arg).resolve())
        with temporary_preview_build(REPO_ROOT, build_script_path=build_script_path) as dist:
            return execute(dist)
    finally:
        repo_dist_after = _snapshot_tree(REPO_ROOT / 'review-dist')
        assert repo_dist_after == repo_dist_before, 'Source checkout review-dist was modified during SW-73 run'


def main() -> int:
    parser = argparse.ArgumentParser(description='Run SW-73 offline Playwright preview regression tests.')
    parser.add_argument('chromium', nargs='?', default=None, help='Path to Chromium executable')
    parser.add_argument('--chromium', dest='chromium_opt', default=None, help='Path to Chromium executable')
    parser.add_argument('--preview-dir', default=None, help='Existing built preview directory to test')
    parser.add_argument('--build-script', default=None, help='Path to alternative review/build.py (e.g. SW-72) for disposable testing')
    args = parser.parse_args()
    chromium_path = args.chromium_opt or args.chromium or _default_chromium()
    return run_suite(chromium_path, args.preview_dir, args.build_script)


if __name__ == '__main__':
    raise SystemExit(main())
