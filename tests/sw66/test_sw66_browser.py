"""Offline Playwright Chromium checks for SW-66 standalone sign-in preview.

Run from the repository root:
    python3 tests/sw66/test_sw66_browser.py

Uses synthetic local fixtures only and blocks all external network requests.
"""
from pathlib import Path
import mimetypes
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

SW66_DIR = Path(__file__).resolve().parent
WIDTHS = (320, 390, 1440)
THEMES = ('light', 'dark')
CHROME_PATHS = (
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
)


def find_executable():
    if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
        return sys.argv[1]
    for candidate in CHROME_PATHS:
        if Path(candidate).exists():
            return candidate
    return None


def contrast_ratio(fg_rgb, bg_rgb):
    def rel_lum(rgb):
        channels = []
        for c in rgb[:3]:
            s = c / 255.0
            channels.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    l1 = rel_lum(fg_rgb)
    l2 = rel_lum(bg_rgb)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def measure_element_colors(page, selector):
    return page.evaluate(
        """(sel) => {
            const el = document.querySelector(sel);
            if (!el) return null;
            const parseRgb = (str) => {
                const m = str.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
                if (!m) return null;
                return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])];
            };
            const fg = parseRgb(getComputedStyle(el).color);
            let bg = null;
            let cur = el;
            while (cur && cur !== document.documentElement.parentNode) {
                const parsed = parseRgb(getComputedStyle(cur).backgroundColor);
                if (parsed && parsed[3] > 0.9) {
                    bg = parsed;
                    break;
                }
                cur = cur.parentElement;
            }
            if (!bg) bg = parseRgb(getComputedStyle(document.body).backgroundColor);
            return { fg, bg };
        }""",
        selector,
    )


def assert_layout_and_contrast(page, width, theme):
    metrics = page.evaluate(
        """() => {
            const vw = window.innerWidth;
            const sw = document.documentElement.scrollWidth;
            const ids = ['auth-panel', 'oauth-google', 'oauth-microsoft', 'account-email', 'account-password', 'auth-submit'];
            const rects = {};
            for (const id of ids) {
                const r = document.getElementById(id).getBoundingClientRect();
                rects[id] = { left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height };
            }
            return { vw, sw, rects };
        }"""
    )
    assert metrics['sw'] <= metrics['vw'], f"Horizontal overflow at {width}px ({theme}): scrollWidth={metrics['sw']} > vw={metrics['vw']}"
    for el_id, r in metrics['rects'].items():
        assert r['width'] > 0 and r['height'] > 0, f"{el_id} collapsed at {width}px ({theme})"
        assert r['left'] >= -0.5 and r['right'] <= metrics['vw'] + 0.5, f"{el_id} clipped horizontally at {width}px ({theme}): {r}"

    # Verify stacked controls do not overlap vertically.
    order = ['oauth-google', 'oauth-microsoft', 'account-email', 'account-password', 'auth-submit']
    for upper, lower in zip(order, order[1:]):
        assert metrics['rects'][upper]['bottom'] <= metrics['rects'][lower]['top'] + 0.5, (
            f"{upper} overlaps {lower} at {width}px ({theme})"
        )

    for selector in ('#auth-title', '#auth-intro', '#auth-submit', '#oauth-google', '#oauth-microsoft'):
        colors = measure_element_colors(page, selector)
        assert colors and colors['fg'] and colors['bg'], f"Missing colors for {selector}"
        ratio = contrast_ratio(colors['fg'], colors['bg'])
        assert ratio >= 4.5, f"Low contrast {ratio:.2f} on {selector} at {width}px ({theme}): {colors}"


def run_suite():
    executable = find_executable()
    launch_kwargs = {'headless': True}
    if executable:
        launch_kwargs['executable_path'] = executable

    external_requests = []
    console_errors = []
    page_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(viewport={'width': 1440, 'height': 900})
        page = context.new_page()
        page.set_default_timeout(5000)

        def handle_route(route):
            parsed = urlsplit(route.request.url)
            if parsed.netloc != 'preview.test':
                external_requests.append(route.request.url)
                return route.abort()
            rel = parsed.path.lstrip('/')
            if not rel or rel == 'index.html':
                rel = 'index.html'
            target = (SW66_DIR / rel).resolve()
            if SW66_DIR not in target.parents and target != SW66_DIR:
                return route.abort()
            if not target.is_file():
                return route.abort()
            mime, _ = mimetypes.guess_type(str(target))
            route.fulfill(path=target, content_type=mime or 'application/octet-stream')

        page.route('**/*', handle_route)
        page.on('console', lambda msg: console_errors.append(msg.text) if msg.type == 'error' else None)
        page.on('pageerror', lambda err: page_errors.append(str(err)))

        # 1. Responsive & theme checks across 320, 390, 1440 px in Light and Dark (both unverified and verified)
        for theme in THEMES:
            for width in WIDTHS:
                for query in ('', '&mockProviders=verified'):
                    page.set_viewport_size({'width': width, 'height': 844})
                    page.goto(f'https://preview.test/index.html?theme={theme}{query}')
                    page.wait_for_selector('#auth-panel')
                    assert page.evaluate('window.__SW66_PREVIEW__.getTheme()') == theme
                    assert_layout_and_contrast(page, width, theme)

        # 2. Default unverified gate + email sign-in + forgot password + keyboard theme toggle
        page.set_viewport_size({'width': 1440, 'height': 900})
        page.goto('https://preview.test/index.html')
        page.wait_for_selector('#auth-panel')
        assert page.locator('#oauth-google').is_disabled()
        assert page.locator('#oauth-microsoft').is_disabled()
        assert 'disabled pending OAuth registration' in page.locator('#oauth-notice').inner_text()

        # Keyboard toggle appearance to Dark and close with Escape
        page.locator('#sw-appearance').focus()
        page.keyboard.press('Enter')
        assert page.locator('#sw-modes').is_visible()
        page.locator('#sw-modes button[value="dark"]').click()
        assert page.evaluate('window.__SW66_PREVIEW__.getTheme()') == 'dark'
        page.locator('#sw-appearance').press('Enter')
        page.keyboard.press('Escape')
        assert not page.locator('#sw-modes').is_visible()

        # Forgot password mode hides OAuth block and returns cleanly
        page.locator('[data-auth-mode="forgot"]').click()
        assert page.locator('#oauth-block').is_hidden()
        page.fill('#account-email', 'member.email@example.com')
        page.click('#auth-submit')
        assert 'reset link' in page.locator('#account-status').inner_text()
        assert not page.locator('#oauth-block').is_hidden()

        # Email sign-in works with default unverified providers
        page.fill('#account-email', 'member.email@example.com')
        page.fill('#account-password', 'SyntheticPassword!2027')
        page.click('#auth-submit')
        page.wait_for_selector('#workspace:not([hidden])')
        assert 'Claire Bennett' in page.locator('#member-identity').inner_text()
        assert 'UK Core Growth' in page.locator('#paper-name').inner_text()
        assert ['AAPL', 'AZN.L'] == page.locator('#saved-tickers .ticker-symbol').all_inner_texts()

        # Sign out returns cleanly
        page.click('#profile-trigger')
        page.click('#sign-out')
        page.wait_for_selector('#auth-panel:not([hidden])')
        assert page.locator('#harness-session-state').inner_text() == 'Signed out'

        # 3. Verified mock preview: cancellation, bad redirect, Microsoft/Outlook.com, Google new user, duplicates
        page.click('#toggle-mock-providers')
        assert not page.locator('#oauth-google').is_disabled()
        assert not page.locator('#oauth-microsoft').is_disabled()

        # Cancellation creates NO account and keeps email usable
        before_users = int(page.locator('#harness-user-count').inner_text())
        page.click('#oauth-google')
        page.wait_for_selector('#mock-oauth-dialog[open]')
        page.click('#mock-oauth-cancel')
        assert int(page.locator('#harness-user-count').inner_text()) == before_users
        assert 'No account was created' in page.locator('#account-status').inner_text()
        assert page.locator('#harness-session-state').inner_text() == 'Signed out'

        # Bad redirect rejected
        page.click('#test-bad-redirect')
        assert 'Blocked redirect' in page.locator('#account-status').inner_text()

        # Existing Microsoft / Outlook.com member preserves identity and data
        page.click('#oauth-microsoft')
        page.wait_for_selector('#mock-oauth-dialog[open]')
        page.locator('.persona-btn', has_text='alex.taylor@outlook.com').click()
        page.wait_for_selector('#workspace:not([hidden])')
        assert 'Microsoft / Outlook.com' in page.locator('#member-provider-pill').inner_text()
        assert 'Dividend Income' in page.locator('#paper-name').inner_text()
        assert ['JPM', 'HSBA.L', 'GOOGL'] == page.locator('#saved-tickers .ticker-symbol').all_inner_texts()
        page.click('#profile-trigger')
        page.click('#sign-out')
        page.wait_for_selector('#auth-panel:not([hidden])')

        # New Google user creates 1 account and imports guest tickers cleanly
        page.click('#oauth-google')
        page.wait_for_selector('#mock-oauth-dialog[open]')
        page.locator('.persona-btn', has_text='priya.shah@gmail.com').click()
        page.wait_for_selector('#workspace:not([hidden])')
        assert int(page.locator('#harness-user-count').inner_text()) == before_users + 1
        assert page.locator('#empty-watchlist').is_visible()
        page.click('#import-watchlist')
        assert ['MSFT', 'VWRP.L'] == page.locator('#saved-tickers .ticker-symbol').all_inner_texts()
        page.click('#profile-trigger')
        page.click('#sign-out')
        page.wait_for_selector('#auth-panel:not([hidden])')

        # Duplicate email collision (require_existing_signin blocks duplicate creation)
        count_before_dup = int(page.locator('#harness-user-count').inner_text())
        page.click('#oauth-microsoft')
        page.wait_for_selector('#mock-oauth-dialog[open]')
        page.locator('.persona-btn', has_text='morgan.lee@outlook.com').click()
        assert int(page.locator('#harness-user-count').inner_text()) == count_before_dup
        assert 'already exists with email and password' in page.locator('#account-status').inner_text()
        assert page.locator('#harness-session-state').inner_text() == 'Signed out'

        # Toggle duplicate policy -> verified_link preserves existing user's saved data
        page.click('#toggle-dup-policy')
        page.click('#oauth-microsoft')
        page.wait_for_selector('#mock-oauth-dialog[open]')
        page.locator('.persona-btn', has_text='morgan.lee@outlook.com').click()
        page.wait_for_selector('#workspace:not([hidden])')
        assert int(page.locator('#harness-user-count').inner_text()) == count_before_dup
        assert ['TSM', 'VWRP.L'] == page.locator('#saved-tickers .ticker-symbol').all_inner_texts()

        # Check signed-in workspace has no horizontal overflow at 320px
        page.set_viewport_size({'width': 320, 'height': 844})
        sw = page.evaluate('document.documentElement.scrollWidth')
        vw = page.evaluate('window.innerWidth')
        assert sw <= vw, f"Workspace horizontal overflow at 320px: {sw} > {vw}"

        browser.close()

    assert not external_requests, f"External requests attempted: {external_requests}"
    assert not console_errors, f"Console errors: {console_errors}"
    assert not page_errors, f"Page errors: {page_errors}"
    print("SW-66 browser suite passed: 320/390/1440 px in Light & Dark themes, contrast >= 4.5:1, zero external requests, all auth flows verified.")


if __name__ == '__main__':
    run_suite()
