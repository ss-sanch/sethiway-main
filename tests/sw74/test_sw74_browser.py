"""Offline Playwright browser tests for SW-74 preview data adapter.

Simulates serving the preview build from https://preview.sethiway.com and
https://sethiway-preview.onrender.com without modifying review/build.py or
production HTML/JS files. All external requests are intercepted offline using
tests/sw74/fixtures.json and simulated blocks/failures.

Run:
    python3 tests/sw74/test_sw74_browser.py --executable-path /usr/bin/google-chrome
"""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = json.loads((Path(__file__).resolve().parent / 'fixtures.json').read_text(encoding='utf-8'))

PREVIEW_HOSTS = {'preview.sethiway.com', 'sethiway-preview.onrender.com'}

PLOTLY_STUB = """
window.Plotly = {
  newPlot(target, data, layout) {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (el) el.dataset.swStubPlotted = '1';
    return Promise.resolve(el);
  },
  react(target, data, layout) {
    return window.Plotly.newPlot(target, data, layout);
  },
  purge(target) {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (el) delete el.dataset.swStubPlotted;
  },
  Plots: { resize() {} }
};
"""


def inject_preview_script(html_text: str) -> str:
    snippet = '<head>\n<script src="data-preview.js"></script>\n'
    if '<head>' in html_text:
        return html_text.replace('<head>', snippet, 1)
    return snippet + html_text


def make_router(state):
    """Return a Playwright route handler serving local assets + synthetic/blocked APIs."""
    def handle(route):
        req = route.request
        url = urlsplit(req.url)
        host = url.netloc.lower()
        path = url.path

        # Local preview host files
        if host in PREVIEW_HOSTS:
            rel = path.lstrip('/') or 'index.html'
            if rel == 'data-preview.js':
                return route.fulfill(
                    status=200,
                    content_type='application/javascript; charset=utf-8',
                    body=(REPO_ROOT / 'review' / 'data-preview.js').read_text(encoding='utf-8'),
                )
            local_path = (REPO_ROOT / rel).resolve()
            if not str(local_path).startswith(str(REPO_ROOT)) or not local_path.is_file():
                return route.abort('failed')
            if local_path.suffix == '.html':
                html = inject_preview_script(local_path.read_text(encoding='utf-8'))
                return route.fulfill(status=200, content_type='text/html; charset=utf-8', body=html)
            if local_path.suffix == '.css':
                return route.fulfill(status=200, content_type='text/css; charset=utf-8', body=local_path.read_bytes())
            if local_path.suffix == '.js':
                return route.fulfill(status=200, content_type='application/javascript; charset=utf-8', body=local_path.read_bytes())
            return route.fulfill(path=local_path)

        # Third-party CDNs (offline stubs)
        if host == 'cdn.plot.ly':
            return route.fulfill(status=200, content_type='application/javascript; charset=utf-8', body=PLOTLY_STUB)
        if host in {'cdn.tailwindcss.com', 'cdn.jsdelivr.net', 'fonts.googleapis.com', 'fonts.gstatic.com'}:
            return route.abort('failed')

        # Production telemetry / Web3Forms must never reach network if adapter works
        if '/telemetry/' in path or 'markowitz_telemetry' in path or host == 'api.web3forms.com':
            state['external_telemetry_leaks'].append(req.url)
            return route.abort('failed')

        state['external_requests'].append((req.method, req.url))
        handler = state.get('api_handler')
        if handler:
            return handler(route, req, url)
        return route.abort('failed')

    return handle


def assert_no_overflow(page, label: str, selectors=None):
    selectors = selectors or [
        '#preview-macro-banner',
        '#preview-macro-retry',
        '#preview-portfolio-retry',
        '#preview-quant-rfr-note',
        '#preview-quant-import-retry',
        '#error-banner',
        '#retry-analysis-btn'
    ]
    res = page.evaluate("""(sels) => {
        const vw = window.innerWidth;
        const checked = [];
        for (const sel of sels) {
            const el = document.querySelector(sel);
            if (!el) continue;
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden' || el.hidden) continue;
            const r = el.getBoundingClientRect();
            if (r.width === 0 && r.height === 0) continue;
            const pr = el.parentElement ? el.parentElement.getBoundingClientRect() : { right: vw };
            checked.push({
                sel,
                left: r.left,
                right: r.right,
                parentRight: pr.right,
                scrollWidth: el.scrollWidth,
                clientWidth: el.clientWidth,
                vw
            });
        }
        return { vw, checked };
    }""", selectors)
    for item in res['checked']:
        assert item['left'] >= -1, f"{label} {item['sel']}: left {item['left']} < 0"
        assert item['scrollWidth'] <= item['clientWidth'] + 1, (
            f"{label} {item['sel']}: internal overflow {item['scrollWidth']} > {item['clientWidth']}"
        )
        limit = item['parentRight'] if item['parentRight'] > item['vw'] else item['vw']
        assert item['right'] <= limit + 1, f"{label} {item['sel']}: right {item['right']} > {limit}"


def run_tests(browser):
    checks = []

    def record(name, fn):
        fn()
        checks.append(name)
        print(f"PASS: {name}")

    # 1. Origin / auth guard & telemetry suppression on preview.sethiway.com & Render host
    def test_origin_and_auth_controls():
        for origin in ['https://preview.sethiway.com', 'https://sethiway-preview.onrender.com']:
            state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': None}
            ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
            page = ctx.new_page()
            page.route('**/*', make_router(state))
            page.goto(f'{origin}/sethistock.html', wait_until='domcontentloaded')
            page.wait_for_timeout(1200)
            audit = page.evaluate('() => window.SethiWayPreviewData.auditCrossOriginRequests(location.origin)')
            assert audit['isPreviewOrigin'] is True
            assert audit['usesProxy'] is False
            assert audit['loosensAuthOrOriginControls'] is False

            # Ensure SethiWayMembers refuses auth on preview origins
            auth_err = page.evaluate('''async () => {
                try {
                    await window.SethiWayMembers.connect();
                    return 'UNEXPECTED_OK';
                } catch (err) {
                    return err.message;
                }
            }''')
            assert 'Account sign-in is available on SethiWay.' in auth_err, f'Unexpected auth result on {origin}: {auth_err}'
            assert state['external_telemetry_leaks'] == [], f"Telemetry leaked: {state['external_telemetry_leaks']}"
            ctx.close()

    record('Origin & auth controls preserved on preview.sethiway.com and Render host without telemetry leaks', test_origin_and_auth_controls)

    # 2. SethiMacro: total block/outage -> loader dismissed, honest unavailable status, keyboard retry recovery
    def test_macro_total_outage_and_retry():
        mode = {'allow_live': False}

        def api_handler(route, req, url):
            if url.netloc == 'gqqftksplktxfrilltsx.supabase.co':
                return route.abort('failed')
            if url.netloc == 'sethimacro.sethiway.com':
                if not mode['allow_live']:
                    return route.abort('failed')
                slug = url.path.split('/')[-1]
                payload = FIXTURES['macro']['live'].get(slug)
                if payload is not None:
                    return route.fulfill(status=200, content_type='application/json', body=json.dumps(payload))
                return route.fulfill(status=404, body='{}')
            return route.abort('failed')

        state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': api_handler}
        ctx = browser.new_context(viewport={'width': 390, 'height': 844})
        page = ctx.new_page()
        page.route('**/*', make_router(state))
        page.goto('https://preview.sethiway.com/sethimacro.html', wait_until='domcontentloaded')

        page.wait_for_selector('#preview-macro-banner')
        assert page.locator('#preview-macro-banner').is_visible()
        assert page.locator('#global-loader').evaluate('el => getComputedStyle(el).display') == 'none'
        status_text = page.locator('#macro-data-status').inner_text()
        assert 'unavailable' in status_text.lower(), f'Expected unavailable status, got: {status_text}'
        assert 'Partial data' not in status_text, f'Misleading status when 0 data loaded: {status_text}'
        assert 'Live data' not in status_text
        ai_text = page.locator('#ai-executive').inner_text()
        assert 'quantitative macro data remains available' not in ai_text
        assert_no_overflow(page, 'macro_outage_390')

        # Unblock live endpoints and trigger keyboard Retry
        mode['allow_live'] = True
        retry_btn = page.locator('#preview-macro-retry')
        retry_btn.focus()
        retry_btn.press('Enter')
        page.wait_for_function("() => document.querySelector('#macro-data-status')?.innerText.includes('Live data')")
        page.locator('#preview-macro-banner').wait_for(state='hidden')
        assert page.locator('#kpi-sahm-val').inner_text() == '0.24%'
        ctx.close()

    record('SethiMacro total block clears loader, avoids false Partial data, and recovers via keyboard Retry', test_macro_total_outage_and_retry)

    # 3. SethiMacro: cached dated snapshot + blocked live + missing-timestamp snapshot provenance
    def test_macro_cached_provenance():
        for fixture_key, expected_fragment in [
            ('snapshot_dated', '24 Dec 2026'),
            ('snapshot_missing_ts', 'snapshot time unknown'),
        ]:
            def api_handler(route, req, url, key=fixture_key):
                if url.netloc == 'gqqftksplktxfrilltsx.supabase.co':
                    if 'neq.macro-ai' in req.url:
                        return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['macro'][key]))
                    return route.fulfill(status=200, content_type='application/json', body='[]')
                return route.abort('failed')

            state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': api_handler}
            ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
            page = ctx.new_page()
            page.route('**/*', make_router(state))
            page.goto('https://sethiway-preview.onrender.com/sethimacro.html', wait_until='domcontentloaded')

            page.wait_for_selector('#preview-macro-banner[data-tone="warning"]')
            status_text = page.locator('#macro-data-status').inner_text()
            assert 'Cached snapshot' in status_text, status_text
            assert expected_fragment in status_text, f'Expected {expected_fragment} in {status_text}'
            assert 'Live data' not in status_text
            assert 'just now' not in status_text.lower()
            assert page.locator('#kpi-sahm-val').inner_text() == '0.27%'
            ctx.close()

    record('SethiMacro cached snapshot preserves real timestamp or unknown time without disguising as live', test_macro_cached_provenance)

    # 4. SethiMacro: partial live (3/7 endpoints) does not claim "Live data"
    def test_macro_partial_live():
        ok_slugs = {'pillar-jobs', 'pillar-rates', 'quant-signals'}

        def api_handler(route, req, url):
            if url.netloc == 'gqqftksplktxfrilltsx.supabase.co':
                return route.fulfill(status=200, content_type='application/json', body='[]')
            if url.netloc == 'sethimacro.sethiway.com':
                slug = url.path.split('/')[-1]
                if slug in ok_slugs:
                    return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['macro']['live'][slug]))
                return route.fulfill(status=503, body='{}')
            return route.abort('failed')

        state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': api_handler}
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
        page = ctx.new_page()
        page.route('**/*', make_router(state))
        page.goto('https://preview.sethiway.com/sethimacro.html', wait_until='domcontentloaded')

        page.wait_for_selector('#preview-macro-banner[data-tone="warning"]')
        status_text = page.locator('#macro-data-status').inner_text()
        assert 'Partial live data (3/7)' in status_text, status_text
        assert page.locator('#preview-macro-retry').is_visible()
        ctx.close()

    record('SethiMacro partial live (3/7) surfaces partial count and retry without claiming full live data', test_macro_partial_live)

    # 5. SethiPortfolio: blocked core clears Loading... placeholders, offers Retry, and preserves saved cache
    def test_portfolio_blocked_and_retry():
        mode = {'allow': False}

        def api_handler(route, req, url):
            if not mode['allow']:
                return route.abort('failed')
            if url.path == '/api/portfolio/fundamental':
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['portfolio']['core']))
            if url.path == '/api/portfolio/fundamental/performance':
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['portfolio']['performance']))
            return route.fulfill(status=503, body='{}')

        state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': api_handler}
        ctx = browser.new_context(viewport={'width': 320, 'height': 680})
        page = ctx.new_page()
        page.route('**/*', make_router(state))
        page.goto('https://preview.sethiway.com/sethiportfolio.html', wait_until='domcontentloaded')

        page.wait_for_selector('#preview-portfolio-retry')
        for sel in ['#portfolio-value', '#total-return', '#vs-sp500', '#since-date', '#portfolio-description']:
            val = page.locator(sel).inner_text()
            assert not val.startswith('Loading'), f'{sel} stayed stuck on {val}'
        assert 'unavailable' in page.locator('#data-status').inner_text().lower()
        assert_no_overflow(page, 'portfolio_outage_320')

        # Retry recovers
        mode['allow'] = True
        page.locator('#preview-portfolio-retry').click()
        page.wait_for_function("() => document.querySelector('#portfolio-value')?.innerText.includes('114,250')")
        page.locator('#preview-portfolio-retry').wait_for(state='hidden')

        # Check saved localStorage provenance survives failed refresh
        mode['allow'] = False
        page.evaluate("""() => {
            const k = 'sethiPortfolio:core:v1:fundamental';
            const parsed = JSON.parse(localStorage.getItem(k));
            parsed.savedAt = Date.now() - (10 * 60 * 1000);
            localStorage.setItem(k, JSON.stringify(parsed));
        }""")
        page.reload(wait_until='domcontentloaded')
        page.wait_for_selector('#preview-portfolio-retry')
        status_text = page.locator('#data-status').inner_text()
        assert 'Showing saved data from' in status_text, status_text
        assert 'update unavailable' in status_text, status_text
        ctx.close()

    record('SethiPortfolio clears stuck Loading placeholders, recovers on Retry, and preserves saved cache provenance', test_portfolio_blocked_and_retry)

    # 6. SethiStock: blocked live + no snapshot vs cached snapshot provenance + retry
    def test_stock_blocked_cached_and_retry():
        mode = {'snapshot': False, 'live': False}

        def api_handler(route, req, url):
            if url.netloc == 'gqqftksplktxfrilltsx.supabase.co':
                body = FIXTURES['stock']['snapshot_msft'] if mode['snapshot'] else []
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(body))
            if not mode['live']:
                return route.abort('failed')
            if url.path == '/api/runtime/status':
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['stock']['runtime_status']))
            if url.path == '/api/quote/MSFT':
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['stock']['live_quote_msft']))
            if url.path == '/api/stock/MSFT':
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['stock']['live_stock_msft']))
            if url.path == '/api/chart/MSFT':
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['stock']['chart_msft']))
            if url.path.startswith('/api/peers') or url.path.startswith('/api/research/') or url.path.startswith('/api/sec/'):
                return route.fulfill(status=503, body='{}')
            return route.fulfill(status=200, content_type='application/json', body='{}')

        state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': api_handler}
        ctx = browser.new_context(viewport={'width': 390, 'height': 844})
        page = ctx.new_page()
        page.route('**/*', make_router(state))
        page.goto('https://preview.sethiway.com/sethistock.html', wait_until='domcontentloaded')

        page.fill('#ticker-input', 'MSFT')
        page.click('#search-btn')
        page.wait_for_selector('#error-banner:not(.hidden)')
        assert 'Unable to load MSFT' in page.locator('#error-title').inner_text()
        assert page.locator('#retry-analysis-btn').inner_text().upper() == 'RETRY MSFT'
        assert page.locator('#dashboard').evaluate('el => el.classList.contains("hidden")') is True
        assert_no_overflow(page, 'stock_outage_390')

        # Cached snapshot only -> must show Cached provenance, never Live
        mode['snapshot'] = True
        page.click('#retry-analysis-btn')
        page.wait_for_selector('#dashboard:not(.hidden)')
        page.wait_for_selector('#error-banner:not(.hidden)')
        assert 'Showing cached data for MSFT' in page.locator('#error-title').inner_text()
        market_status = page.locator('#market-data-status').inner_text()
        assert 'CACHED' in market_status.upper(), market_status
        assert '24 DEC 2026' in market_status.upper(), market_status
        assert 'LIVE' not in market_status.upper(), market_status

        # Live recovery via Retry MSFT
        mode['live'] = True
        page.click('#retry-analysis-btn')
        page.wait_for_function("() => document.querySelector('#display-price')?.innerText === '$431.20'")
        assert 'LIVE' in page.locator('#market-data-status').inner_text().upper()
        ctx.close()

    record('SethiStock preserves cached snapshot provenance and recovers to live on Retry MSFT', test_stock_blocked_cached_and_retry)

    # 7. SethiQuant: blocked requests clarify raw Failed to fetch, preserve inputs, and support retry
    def test_quant_blocked_and_retry():
        mode = {'allow_import': False}

        def api_handler(route, req, url):
            if url.path == '/api/portfolio/fundamental' and mode['allow_import']:
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['portfolio']['core']))
            return route.abort('failed')

        state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': api_handler}
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
        page = ctx.new_page()
        page.route('**/*', make_router(state))
        page.goto('https://preview.sethiway.com/sethiquant.html', wait_until='domcontentloaded')

        page.wait_for_selector('#preview-quant-rfr-note')
        assert 'default 5.00% risk-free rate' in page.locator('#preview-quant-rfr-note').inner_text().lower()

        # Markowitz blocked -> must not blame "Check tickers"
        page.fill('#mkw-t1', 'AAPL')
        page.fill('#mkw-t2', 'MSFT')
        page.click('#mkw-btn')
        page.wait_for_selector('#mkw-error:not(.hidden)')
        assert 'Failed to fetch' not in page.locator('#mkw-error').inner_text()
        assert 'Check tickers' not in page.locator('#mkw-weights-container').inner_text()

        # Import blocked -> Retry import -> recovers when unblocked
        page.click('#risk-import-portfolio')
        page.wait_for_selector('#preview-quant-import-retry')
        assert 'blocked in this preview' in page.locator('#portfolio-import-banner').inner_text()

        mode['allow_import'] = True
        page.click('#preview-quant-import-retry')
        page.wait_for_function("() => document.querySelector('#portfolio-import-banner')?.innerText.includes('holdings imported')")

        # Risk Lab blocked -> preserves positions and replaces raw Failed to fetch
        page.click('#run-btn')
        page.wait_for_selector('#risk-error:not(.hidden)')
        assert 'positions are preserved' in page.locator('#risk-error').inner_text()
        assert page.locator('#ticker-0').input_value() == 'MSFT'
        ctx.close()

    record('SethiQuant explains blocked requests, preserves inputs/positions, and recovers import on Retry', test_quant_blocked_and_retry)

    # 8. Responsive & Dark/Light theme overflow audit at 320, 390, and 1440 px
    def test_responsive_themes():
        def api_handler(route, req, url):
            return route.abort('failed')

        for theme in ['light', 'dark']:
            for width, height in [(320, 680), (390, 844), (1440, 900)]:
                state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': api_handler}
                ctx = browser.new_context(viewport={'width': width, 'height': height})
                page = ctx.new_page()
                page.route('**/*', make_router(state))
                page.add_init_script(f"localStorage.setItem('sw-appearance', '{theme}');")

                page.goto('https://preview.sethiway.com/sethimacro.html', wait_until='domcontentloaded')
                page.wait_for_selector('#preview-macro-banner')
                assert page.evaluate('() => document.documentElement.dataset.theme') == theme
                assert_no_overflow(page, f'macro_{theme}_{width}')

                page.goto('https://preview.sethiway.com/sethiportfolio.html', wait_until='domcontentloaded')
                page.wait_for_selector('#preview-portfolio-retry')
                assert_no_overflow(page, f'portfolio_{theme}_{width}')

                page.goto('https://preview.sethiway.com/sethiquant.html', wait_until='domcontentloaded')
                page.wait_for_selector('#preview-quant-rfr-note')
                assert_no_overflow(page, f'quant_{theme}_{width}')

                ctx.close()

    record('Light and Dark theme layouts have zero horizontal overflow at 320, 390, and 1440 px', test_responsive_themes)

    print(f"\nALL {len(checks)}/{len(checks)} SW-74 offline Playwright browser checks PASSED.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--executable-path', default='/usr/bin/google-chrome')
    args = parser.parse_args()

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.executable_path, args=['--no-sandbox'])
        try:
            run_tests(browser)
        finally:
            browser.close()


if __name__ == '__main__':
    main()
