"""Offline Playwright tests for SW-80 homepage company rotation, transitions, and local logos.

Run from the repository root with:
    python3 tests/sw80/test_sw80_home_rotation.py /usr/bin/google-chrome
"""
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ALLOWED_SUFFIXES = {'.html', '.js', '.css', '.png', '.jpg', '.svg', '.ico', '.webp'}


def serve_local(route, block_logos=False):
    url = urlsplit(route.request.url)
    rel = url.path.lstrip('/')
    if url.netloc != 'preview.test' or not rel:
        return route.abort()
    if block_logos and rel in {'apple-mark.svg', 'googl-mark.svg'}:
        return route.abort()
    path = (ROOT / rel).resolve()
    if path.parent != ROOT.resolve() or path.suffix not in ALLOWED_SUFFIXES or not path.is_file():
        return route.abort()
    route.fulfill(path=path)


def parse_rgb(css_color):
    parts = css_color.split('(')[1].split(')')[0].split(',')
    return tuple(int(p.strip()) for p in parts[:3])


def rel_luminance(rgb):
    def ch(v):
        s = v / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(c1, c2):
    l1 = rel_luminance(parse_rgb(c1))
    l2 = rel_luminance(parse_rgb(c2))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def test_rotation_and_controls(browser):
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    page.route('**/*', lambda r: serve_local(r, block_logos=False))
    page.set_default_timeout(4000)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    page.clock.install()
    page.goto('https://preview.test/index.html')
    card = page.locator('.company-example')
    toggle = page.locator('.company-switch .rotation')
    page.wait_for_selector('.columns button')

    # Initial automatic rotation: MSFT -> AAPL -> GOOGL -> MSFT every 12s
    assert card.get_attribute('data-ticker') == 'MSFT'
    page.clock.fast_forward(12500)
    assert card.get_attribute('data-ticker') == 'AAPL'
    page.clock.fast_forward(12500)
    assert card.get_attribute('data-ticker') == 'GOOGL'
    page.clock.fast_forward(12500)
    assert card.get_attribute('data-ticker') == 'MSFT'

    # Manual ticker selection pauses while hovered/focused, then resumes 12s after interaction ends
    page.locator('.company-switch button').nth(1).click()  # AAPL
    assert card.get_attribute('data-ticker') == 'AAPL'
    assert page.locator('.reading strong').inner_text() == '$416.16B'
    assert 'Pause' in toggle.get_attribute('aria-label')

    # While still focused/hovered, stays on AAPL past 12s
    page.clock.fast_forward(15000)
    assert card.get_attribute('data-ticker') == 'AAPL'

    # Interaction ends (pointer leaves and focus blurs): waits full 12s reading time, then advances
    page.mouse.move(1, 1)
    page.evaluate('document.activeElement.blur()')
    page.clock.fast_forward(6000)
    assert card.get_attribute('data-ticker') == 'AAPL'
    page.clock.fast_forward(6500)
    assert card.get_attribute('data-ticker') == 'GOOGL'
    assert page.locator('.reading strong').inner_text() == '$402.84B'

    # Hover pauses, leaving resumes after 12s
    card.hover()
    page.clock.fast_forward(15000)
    assert card.get_attribute('data-ticker') == 'GOOGL'
    page.mouse.move(1, 1)
    page.clock.fast_forward(12500)
    assert card.get_attribute('data-ticker') == 'MSFT'

    # Keyboard navigation inside bars pauses on focus, resumes 12s after focus leaves
    page.locator('.columns button').last.focus()
    page.locator('.columns button').last.press('ArrowLeft')
    assert 'FY2024' in page.locator('.reading').inner_text()
    page.clock.fast_forward(15000)
    assert card.get_attribute('data-ticker') == 'MSFT'
    page.evaluate('document.activeElement.blur()')
    page.clock.fast_forward(12500)
    assert card.get_attribute('data-ticker') == 'AAPL'

    # Background tab pauses rotation; visible tab resumes after 12s
    page.evaluate("""() => {
        Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
        document.dispatchEvent(new Event('visibilitychange'));
    }""")
    page.clock.fast_forward(15000)
    assert card.get_attribute('data-ticker') == 'AAPL'
    page.evaluate("""() => {
        Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
        document.dispatchEvent(new Event('visibilitychange'));
    }""")
    page.clock.fast_forward(12500)
    assert card.get_attribute('data-ticker') == 'GOOGL'

    # Deliberate pause persists across manual ticker selection and interaction end
    toggle.click()
    assert 'Play' in toggle.get_attribute('aria-label')
    page.locator('.company-switch button').nth(0).click()  # MSFT
    assert card.get_attribute('data-ticker') == 'MSFT'
    page.mouse.move(1, 1)
    page.evaluate('document.activeElement.blur()')
    page.clock.fast_forward(25000)
    assert card.get_attribute('data-ticker') == 'MSFT'
    assert 'Play' in toggle.get_attribute('aria-label')

    # Explicit Play works even while hovering/focused on toggle
    toggle.click()
    assert 'Pause' in toggle.get_attribute('aria-label')
    page.clock.fast_forward(12500)
    assert card.get_attribute('data-ticker') == 'AAPL'

    # Moving pointer elsewhere onto card cancels explicitPlay and pauses on hover again
    page.locator('.reading').hover()
    page.clock.fast_forward(15000)
    assert card.get_attribute('data-ticker') == 'AAPL'

    assert not errors, errors
    page.close()
    print('PASS: desktop rotation, manual selection resume, deliberate pause, explicit play, hover, focus, tab visibility')


def test_transitions_and_reduced_motion(browser):
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    page.route('**/*', lambda r: serve_local(r, block_logos=False))
    page.set_default_timeout(4000)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    page.goto('https://preview.test/index.html')
    page.wait_for_selector('.columns button')
    card = page.locator('.company-example')

    # Click AAPL and verify ghost crossfade exists briefly, strict selectors remain unique, and no number interpolation
    page.locator('.company-switch button').nth(1).click()
    assert page.locator('.reading strong').inner_text() == '$416.16B'
    assert page.locator('.reading strong').count() == 1
    assert page.locator('.columns button').count() == 10
    assert page.locator('#example-name').count() == 1
    ghost = page.locator('.sw-example-ghost')
    assert ghost.count() == 1
    assert ghost.get_attribute('aria-hidden') == 'true'

    # Wait for transition to complete and confirm ghost is cleaned up
    page.wait_for_function("document.querySelectorAll('.sw-example-ghost').length === 0")

    # Verify bar heights match AAPL Revenue exact calculation (not intermediate MSFT values)
    heights = page.evaluate("[...document.querySelectorAll('.columns button span')].map(el => parseFloat(el.style.height))")
    expected_aapl_fy25 = 100 * 416161 / 450000
    assert abs(heights[-1] - expected_aapl_fy25) < 0.05, (heights[-1], expected_aapl_fy25)

    # Rapid switching MSFT -> AAPL -> GOOGL settles cleanly with 0 ghosts and exact GOOGL figures
    page.locator('.company-switch button').nth(0).click()
    page.locator('.company-switch button').nth(1).click()
    page.locator('.company-switch button').nth(2).click()
    assert card.get_attribute('data-ticker') == 'GOOGL'
    assert page.locator('.reading strong').inner_text() == '$402.84B'
    page.wait_for_function("document.querySelectorAll('.sw-example-ghost').length === 0")
    assert page.locator('.reading strong').count() == 1

    # Reduced motion: no ghost/animations, no auto-rotation, manual selection stays paused
    page.emulate_media(reduced_motion='reduce')
    page.clock.install()
    page.goto('https://preview.test/index.html')
    page.wait_for_selector('.columns button')
    assert 'Play' in page.locator('.company-switch .rotation').get_attribute('aria-label')
    page.clock.fast_forward(15000)
    assert card.get_attribute('data-ticker') == 'MSFT'

    page.locator('.company-switch button').nth(1).click()
    assert card.get_attribute('data-ticker') == 'AAPL'
    assert page.locator('.sw-example-ghost').count() == 0
    page.mouse.move(1, 1)
    page.evaluate('document.activeElement.blur()')
    page.clock.fast_forward(20000)
    assert card.get_attribute('data-ticker') == 'AAPL'

    assert not errors, errors
    page.close()
    print('PASS: crossfade ghost cleanup, exact figures, rapid switching, reduced motion')


def test_logos_fallbacks_and_viewports(browser):
    for width, height in [(1440, 900), (390, 844), (320, 680)]:
        page = browser.new_page(viewport={'width': width, 'height': height})
        page.route('**/*', lambda r: serve_local(r, block_logos=False))
        page.set_default_timeout(4000)
        errors = []
        page.on('pageerror', lambda err: errors.append(str(err)))
        page.goto('https://preview.test/index.html')
        page.wait_for_selector('.columns button')

        for theme in ('light', 'dark'):
            if theme == 'dark':
                page.click('#sw-appearance')
                page.click('#sw-modes [value=dark]')
                page.wait_for_function("document.documentElement.dataset.theme === 'dark'")
            else:
                page.evaluate("document.documentElement.removeAttribute('data-theme')")

            dims = []
            for idx, ticker in enumerate(['MSFT', 'AAPL', 'GOOGL']):
                page.locator('.company-switch button').nth(idx).click()
                page.wait_for_function("document.querySelectorAll('.sw-example-ghost').length === 0")
                if ticker != 'MSFT':
                    img_ok = page.evaluate("""() => {
                        const img = document.querySelector('.company-example .ms-mark img');
                        return Boolean(img && img.complete && img.naturalWidth > 0);
                    }""")
                    assert img_ok, f'Logo image failed to load for {ticker} at {width}px ({theme})'
                    assert page.locator('.company-example .ms-mark.is-fallback').count() == 0

                metrics = page.evaluate("""() => {
                    const card = document.querySelector('.company-example');
                    const head = card.querySelector('.company-head');
                    const reading = card.querySelector('.reading');
                    const r = card.getBoundingClientRect();
                    const hr = head.getBoundingClientRect();
                    const rr = reading.getBoundingClientRect();
                    return {
                        cardW: Math.round(r.width),
                        cardH: Math.round(r.height),
                        headH: Math.round(hr.height),
                        readingH: Math.round(rr.height),
                        overflow: document.documentElement.scrollWidth > window.innerWidth
                    };
                }""")
                assert not metrics['overflow'], f'Horizontal overflow at {width}px ({theme}, {ticker})'
                dims.append(metrics)

            # Dimensions must stay identical across MSFT, AAPL, GOOGL
            for m in dims[1:]:
                assert abs(m['cardW'] - dims[0]['cardW']) <= 1, (width, theme, dims)
                assert abs(m['cardH'] - dims[0]['cardH']) <= 1, (width, theme, dims)
                assert abs(m['headH'] - dims[0]['headH']) <= 1, (width, theme, dims)
                assert abs(m['readingH'] - dims[0]['readingH']) <= 1, (width, theme, dims)

            # Also verify FY2016 (no YoY pill) preserves reading height
            page.locator('.columns button').first.click()
            fy16_h = round(page.locator('.reading').bounding_box()['height'])
            assert abs(fy16_h - dims[0]['readingH']) <= 1, (width, theme, fy16_h, dims[0]['readingH'])
            page.locator('.columns button').last.click()

        assert not errors, errors
        page.close()

    # Fallback test when local SVG assets are unavailable, in both Light and Dark themes
    page = browser.new_page(viewport={'width': 390, 'height': 844})
    page.route('**/*', lambda r: serve_local(r, block_logos=True))
    page.set_default_timeout(4000)
    page.goto('https://preview.test/index.html')
    page.wait_for_selector('.columns button')

    for theme in ('light', 'dark'):
        if theme == 'dark':
            page.click('#sw-appearance')
            page.click('#sw-modes [value=dark]')
            page.wait_for_function("document.documentElement.dataset.theme === 'dark'")
        for idx, expected_text in [(1, 'A'), (2, 'G')]:
            page.locator('.company-switch button').nth(idx).click()
            page.wait_for_selector('.company-example .ms-mark.is-fallback')
            style = page.evaluate("""() => {
                const el = document.querySelector('.company-example .ms-mark');
                const cs = getComputedStyle(el);
                return { text: el.textContent.trim(), bg: cs.backgroundColor, fg: cs.color };
            }""")
            assert style['text'] == expected_text, (theme, style)
            ratio = contrast_ratio(style['fg'], style['bg'])
            assert ratio >= 4.5, f'Insufficient fallback contrast in {theme}: {ratio:.2f} ({style})'
    page.close()
    print('PASS: 1440/390/320 viewports, light/dark themes, stable dimensions, local SVGs and readable fallbacks')


def test_mobile_touch_and_resume(browser):
    context = browser.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
    page = context.new_page()
    page.route('**/*', lambda r: serve_local(r, block_logos=False))
    page.set_default_timeout(4000)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.clock.install()
    page.goto('https://preview.test/index.html')
    page.wait_for_selector('.columns button')

    card = page.locator('.company-example')
    page.locator('.company-switch button').nth(2).tap()
    assert card.get_attribute('data-ticker') == 'GOOGL'
    # End interaction (tap outside / blur)
    page.locator('h1').tap()
    page.evaluate('document.activeElement.blur()')
    page.clock.fast_forward(12500)
    assert card.get_attribute('data-ticker') == 'MSFT'
    assert not errors, errors
    context.close()
    print('PASS: mobile touch selection and 12s resume')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit('Usage: python3 tests/sw80/test_sw80_home_rotation.py /path/to/chromium')
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=sys.argv[1], args=['--no-sandbox'])
        try:
            test_rotation_and_controls(browser)
            test_transitions_and_reduced_motion(browser)
            test_logos_fallbacks_and_viewports(browser)
            test_mobile_touch_and_resume(browser)
        finally:
            browser.close()
