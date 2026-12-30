"""Offline Playwright browser checks for SW-86 portfolio concentration panel.

Run from the repository root:
    python3 tests/sw86/test_exposure_browser.py /usr/bin/google-chrome

Uses synthetic fixtures only and aborts all external network requests.
"""
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]


def local_only_route(external_requests):
    def handle(route):
        url = route.request.url
        parsed = urlsplit(url)
        if parsed.netloc != 'preview.test':
            external_requests.append(url)
            return route.abort()
        rel = parsed.path.lstrip('/')
        target = (REPO_ROOT / rel).resolve()
        try:
            target.relative_to((REPO_ROOT / 'portfolio-exposure').resolve())
        except ValueError:
            external_requests.append(url)
            return route.abort()
        if not target.is_file():
            return route.abort()
        route.fulfill(path=target)

    return handle


def parse_rgb(css_color):
    nums = css_color.split('(')[1].split(')')[0].split(',')
    return tuple(int(x.strip()) for x in nums[:3])


def luminance(rgb):
    def channel(c):
        v = c / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(c1, c2):
    l1 = luminance(c1)
    l2 = luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def check_layout_and_theme(page, width, theme):
    page.set_viewport_size({'width': width, 'height': 900})
    page.click(f'#theme-{theme}')
    page.wait_for_function(f"document.documentElement.dataset.theme === '{theme}'")
    page.wait_for_timeout(40)

    metrics = page.evaluate("""() => {
        const doc = document.documentElement;
        const panel = document.querySelector('.sw-exposure');
        const bodyStyle = getComputedStyle(document.body);
        const panelStyle = getComputedStyle(panel);
        const headingStyle = getComputedStyle(document.querySelector('.sw-exp-heading'));
        const overflowNodes = [];
        for (const el of panel.querySelectorAll('*')) {
            const r = el.getBoundingClientRect();
            if (r.width === 0 || r.height === 0) continue;
            if (r.right > window.innerWidth + 1 || r.left < -1) {
                overflowNodes.push({
                    cls: el.className,
                    left: Math.round(r.left),
                    right: Math.round(r.right),
                    innerWidth: window.innerWidth
                });
            }
        }
        return {
            docScrollWidth: doc.scrollWidth,
            innerWidth: window.innerWidth,
            panelScrollWidth: panel.scrollWidth,
            panelClientWidth: panel.clientWidth,
            overflowNodes: overflowNodes.slice(0, 5),
            panelBg: panelStyle.backgroundColor,
            panelFg: panelStyle.color,
            headingFg: headingStyle.color,
            bodyBg: bodyStyle.backgroundColor
        };
    }""")

    assert metrics['docScrollWidth'] <= metrics['innerWidth'], (
        f'Horizontal page overflow at {width}px ({theme}): {metrics}'
    )
    assert metrics['panelScrollWidth'] <= metrics['panelClientWidth'] + 1, (
        f'Panel overflow at {width}px ({theme}): {metrics}'
    )
    assert not metrics['overflowNodes'], (
        f'Clipped/overflowing elements at {width}px ({theme}): {metrics["overflowNodes"]}'
    )

    bg_lum = luminance(parse_rgb(metrics['panelBg']))
    fg_lum = luminance(parse_rgb(metrics['panelFg']))
    ratio = contrast_ratio(parse_rgb(metrics['panelBg']), parse_rgb(metrics['panelFg']))
    if theme == 'light':
        assert bg_lum > 0.7 and fg_lum < 0.15, f'Expected light surface/dark text, got {metrics}'
    else:
        assert bg_lum < 0.15 and fg_lum > 0.7, f'Expected dark surface/light text, got {metrics}'
    assert ratio >= 4.5, f'Low panel contrast {ratio:.2f} at {width}px ({theme})'


def run_checks(browser):
    external_requests = []
    page_errors = []
    console_errors = []

    page = browser.new_page(viewport={'width': 1440, 'height': 900}, color_scheme='light')
    page.set_default_timeout(5000)
    page.route('**/*', local_only_route(external_requests))
    page.on('pageerror', lambda err: page_errors.append(str(err)))
    page.on('console', lambda msg: console_errors.append(msg.text) if msg.type == 'error' else None)

    page.goto('https://preview.test/portfolio-exposure/index.html', wait_until='domcontentloaded')
    page.locator('.sw-exposure').wait_for()

    # 1. Verify default balancedGlobal preset + duplicate aggregation
    notices_text = page.locator('.sw-exp-notices').inner_text()
    assert 'Duplicate tickers aggregated: MSFT (2 lots: lot-msft-1, lot-msft-2).' in notices_text
    assert 'MSFT · 26.1%' in page.locator('.sw-exp-kpi').nth(0).inner_text()
    assert '89.1%' in page.locator('.sw-exp-kpi').nth(1).inner_text()
    assert 'NaN' not in page.locator('.sw-exposure').inner_text()

    # 2. Responsive + light/dark checks across 320, 390, 1440 px
    for width in (320, 390, 1440):
        for theme in ('light', 'dark'):
            check_layout_and_theme(page, width, theme)

    # 3. Keyboard navigation & denominator explanation toggle
    page.set_viewport_size({'width': 1440, 'height': 900})
    page.click('#theme-light')
    summary = page.locator('.sw-exp-explainer-summary')
    summary.focus()
    assert page.evaluate("document.activeElement.className") == 'sw-exp-explainer-summary'
    page.keyboard.press('Enter')
    assert page.locator('.sw-exp-explainer').get_attribute('open') is not None
    assert 'Invested book (£92,000)' in page.locator('.sw-exp-explainer-body').inner_text()

    # 4. Interactive reduce-to-cash flow via controls & keyboard
    select = page.locator('.sw-exp-select')
    select.select_option('MSFT')
    half_btn = page.get_by_role('button', name='50%')
    half_btn.focus()
    page.keyboard.press('Enter')

    assert half_btn.get_attribute('aria-pressed') == 'true'
    sim_text = page.locator('.sw-exp-sim').inner_text()
    assert 'Total preserved · £100,000' in sim_text
    assert '£8,000 (8.0%) → £20,000 (20.0%)' in sim_text
    assert 'MSFT · 24.0% → VWRP.L · 18.0%' in sim_text
    assert 'Simulating −£12,000 (50.0%) from MSFT into cash.' in page.locator('.sw-exp-sim-status').inner_text()

    # Test slider keyboard arrow step
    slider = page.locator('.sw-exp-range')
    slider.focus()
    page.keyboard.press('ArrowRight')
    assert page.locator('.sw-exp-slider-readout').inner_text() == '51%'

    # Test GBP numeric input entry
    gbp_input = page.locator('.sw-exp-input')
    gbp_input.fill('6000')
    assert page.locator('.sw-exp-slider-readout').inner_text() == '25%'
    assert 'Simulating −£6,000 (25.0%) from MSFT into cash.' in page.locator('.sw-exp-sim-status').inner_text()

    # Reset restores baseline
    reset_btn = page.get_by_role('button', name='Reset')
    reset_btn.click()
    assert page.locator('.sw-exp-kpi').nth(0).inner_text().startswith('Largest holding\nMSFT · 26.1%')
    assert reset_btn.is_disabled()

    # 5. Concentrated + missing metadata preset
    page.get_by_role('button', name='Concentrated + unknown').click()
    unk_card = page.locator('.sw-exp-kpi').nth(3).inner_text()
    assert 'Sec 33.3%' in unk_card and 'Cur 20.0%' in unk_card
    assert page.locator('.sw-exp-tag-unknown').count() == 2

    # 6. All-cash preset
    page.get_by_role('button', name='All cash').click()
    assert 'All cash' in page.locator('.sw-exp-kpi').nth(0).inner_text()
    assert page.locator('.sw-exp-select').is_disabled()
    assert page.locator('.sw-exp-input').is_disabled()
    assert 'GBP' in page.locator('.sw-exp-breakdown-grid').inner_text()
    assert 'NaN' not in page.locator('.sw-exposure').inner_text()

    # 7. Edge & invalid rows preset
    page.get_by_role('button', name='Edge & invalid rows').click()
    assert '3 invalid holding rows excluded from totals.' in page.locator('.sw-exp-notices').inner_text()
    assert 'AAPL' in page.locator('.sw-exp-positions-card').inner_text()
    assert 'ZERO.L' in page.locator('.sw-exp-positions-card').inner_text()

    # 8. Zero / empty preset at 320px dark mode too
    page.get_by_role('button', name='Zero / empty').click()
    check_layout_and_theme(page, 320, 'dark')
    assert 'No holdings or cash entered yet.' in page.locator('.sw-exposure').inner_text()
    assert 'NaN' not in page.locator('.sw-exposure').inner_text()

    # 9. System prefers-color-scheme dark fallback (without data-theme) & reduced motion
    page.get_by_role('button', name='Global + duplicates').click()
    page.evaluate("document.documentElement.removeAttribute('data-theme')")
    page.emulate_media(color_scheme='dark', reduced_motion='reduce')
    bar_transition = page.evaluate("getComputedStyle(document.querySelector('.sw-exp-bar-fill')).transitionDuration")
    panel_bg = page.evaluate("getComputedStyle(document.querySelector('.sw-exposure')).backgroundColor")
    assert bar_transition in ('0s', '0ms'), f'Expected no transition under reduced motion, got {bar_transition}'
    assert luminance(parse_rgb(panel_bg)) < 0.15, f'Expected dark fallback surface, got {panel_bg}'

    # 10. XSS safety check via public API setPortfolio
    page.evaluate("""() => {
        window.__sw86Demo.panel.setPortfolio({
            cashGbp: 1000,
            holdings: [{
                id: 'xss-1',
                ticker: '<img src=x onerror=window.__xss=1>',
                name: '<b>Bold</b>',
                marketValueGbp: 4000,
                sector: '<script>window.__xss=2</script>',
                currency: 'USD'
            }]
        });
    }""")
    assert page.evaluate('window.__xss === undefined')
    assert page.locator('.sw-exposure img, .sw-exposure b, .sw-exposure script').count() == 0
    assert '<IMG SRC=X ONERROR=WINDOW.__XSS=1>' in page.locator('.sw-exp-positions-card').inner_text()

    assert not external_requests, f'Unexpected external requests: {external_requests}'
    assert not page_errors, f'Page errors: {page_errors}'
    assert not console_errors, f'Console errors: {console_errors}'
    print('SW-86 browser tests passed: 320/390/1440 px, light/dark, reduced motion, keyboard, presets, simulation, XSS safety')


if __name__ == '__main__':
    chrome_path = sys.argv[1] if len(sys.argv) > 1 else '/usr/bin/google-chrome'
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome_path, args=['--no-sandbox'])
        try:
            run_checks(browser)
        finally:
            browser.close()
