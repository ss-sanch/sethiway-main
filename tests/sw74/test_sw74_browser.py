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

    # 9. Synthetic Stock document: never activate outside explicit preview targets; activate on preview & loopback
    def test_activation_guard_synthetic_stock_document():
        adapter_js = (REPO_ROOT / 'review' / 'data-preview.js').read_text(encoding='utf-8')
        synthetic_html = (
            '<!doctype html><html lang="en-GB" data-tool="stock">'
            '<head><meta charset="utf-8"><title>Synthetic Stock</title>'
            '<script src="data-preview.js"></script></head>'
            '<body><main id="synthetic-stock">Synthetic Stock</main></body></html>'
        )
        init_probe = """
            window.__origFetch = window.fetch;
            window.__docListenerAdds = 0;
            window.__winListenerAdds = 0;
            window.__setTimeoutCalls = 0;
            const origDocAdd = document.addEventListener.bind(document);
            document.addEventListener = function(...args) {
                window.__docListenerAdds += 1;
                return origDocAdd(...args);
            };
            const origWinAdd = window.addEventListener.bind(window);
            window.addEventListener = function(...args) {
                window.__winListenerAdds += 1;
                return origWinAdd(...args);
            };
            const origSetTimeout = window.setTimeout.bind(window);
            window.setTimeout = function(...args) {
                window.__setTimeoutCalls += 1;
                return origSetTimeout(...args);
            };
        """

        negative_origins = [
            'https://sethiway.com',
            'https://www.sethiway.com',
            'https://unrelated.example',
            'https://unrelated-app.onrender.com',
        ]
        allowed_origins = [
            'https://preview.sethiway.com',
            'https://sethiway-preview.onrender.com',
            'http://localhost:4173',
            'http://127.0.0.1:4173',
            'http://[::1]:4173',
        ]

        for origin in negative_origins + allowed_origins:
            telemetry_hits = []
            expect_active = origin in allowed_origins

            def handle(route, req, target_origin=origin):
                parsed = urlsplit(req.url)
                if req.url.startswith(target_origin):
                    if parsed.path.endswith('/data-preview.js'):
                        return route.fulfill(status=200, content_type='application/javascript; charset=utf-8', body=adapter_js)
                    return route.fulfill(status=200, content_type='text/html; charset=utf-8', body=synthetic_html)
                if '/telemetry/' in parsed.path:
                    telemetry_hits.append(req.url)
                    return route.fulfill(status=204, body='')
                return route.abort('failed')

            ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
            page = ctx.new_page()
            page.add_init_script(init_probe)
            page.route('**/*', handle)
            page.goto(f'{origin}/sethistock.html', wait_until='domcontentloaded')

            state = page.evaluate("""async () => {
                const fetchUnchanged = window.fetch === window.__origFetch;
                const hasGlobal = 'SethiWayPreviewData' in window && window.SethiWayPreviewData !== undefined;
                const hasStyles = document.querySelector('#sw-preview-data-styles') !== null;
                const headChildCount = document.head.children.length;
                const res = await window.fetch('https://sethistock-api.onrender.com/api/telemetry/log', { method: 'POST', body: '{}' });
                return {
                    fetchUnchanged,
                    hasGlobal,
                    hasStyles,
                    headChildCount,
                    docListeners: window.__docListenerAdds,
                    winListeners: window.__winListenerAdds,
                    timeouts: window.__setTimeoutCalls,
                    telemetryStatus: res.status
                };
            }""")

            if not expect_active:
                assert state['fetchUnchanged'] is True, f'{origin} replaced window.fetch!'
                assert state['hasGlobal'] is False, f'{origin} leaked window.SethiWayPreviewData!'
                assert state['hasStyles'] is False, f'{origin} wrote #sw-preview-data-styles to DOM!'
                assert state['headChildCount'] == 3, f'{origin} mutated <head>: {state}'
                assert state['docListeners'] == 0, f'{origin} registered document listeners: {state}'
                assert state['winListeners'] == 0, f'{origin} registered window listeners: {state}'
                assert state['timeouts'] == 0, f'{origin} scheduled timers: {state}'
                assert len(telemetry_hits) == 1, f'{origin} intercepted fetch instead of passing through'
            else:
                assert state['fetchUnchanged'] is False, f'{origin} did not activate preview fetch adapter'
                assert state['hasGlobal'] is True, f'{origin} missing window.SethiWayPreviewData'
                assert state['hasStyles'] is True, f'{origin} missing #sw-preview-data-styles'
                assert telemetry_hits == [], f'{origin} leaked telemetry externally: {telemetry_hits}'

            ctx.close()

    record('Synthetic Stock document skips hooks, globals, and DOM writes on negative hosts and activates on preview/loopback', test_activation_guard_synthetic_stock_document)

    # 10. SethiMacro: impossible calendar date on 3 March, stale, and future snapshot provenance
    def test_macro_impossible_stale_future_provenance():
        scenarios = [
            ('2026-03-03T12:00:00Z', '2026-02-31T12:00:00Z', 'invalid', 'snapshot time unavailable', ['03 Mar 2026', 'Live data']),
            ('2026-12-27T12:00:00Z', '2026-12-20T16:00:00Z', 'stale', '(stale)', ['Live data']),
            ('2026-12-27T12:00:00Z', '2026-12-28T16:00:00Z', 'future', 'unverified timestamp', ['Live data']),
        ]
        for fixed_now_iso, snap_ts, expected_state, expected_text, forbidden_texts in scenarios:
            snapshot_rows = json.loads(json.dumps(FIXTURES['macro']['snapshot_dated']))
            for row in snapshot_rows:
                row['generated_at'] = snap_ts
                row['updated_at'] = snap_ts

            def api_handler(route, req, url, rows=snapshot_rows):
                if url.netloc == 'gqqftksplktxfrilltsx.supabase.co':
                    if 'neq.macro-ai' in req.url:
                        return route.fulfill(status=200, content_type='application/json', body=json.dumps(rows))
                    return route.fulfill(status=200, content_type='application/json', body='[]')
                return route.abort('failed')

            clock_script = f"""
                (() => {{
                    const FIXED_NOW = Date.parse('{fixed_now_iso}');
                    const OrigDate = Date;
                    function MockDate(...args) {{
                        if (new.target) {{
                            return args.length === 0 ? new OrigDate(FIXED_NOW) : new OrigDate(...args);
                        }}
                        return new OrigDate(FIXED_NOW).toString();
                    }}
                    MockDate.now = () => FIXED_NOW;
                    MockDate.parse = OrigDate.parse;
                    MockDate.UTC = OrigDate.UTC;
                    MockDate.prototype = OrigDate.prototype;
                    window.Date = MockDate;
                }})();
            """
            state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': api_handler}
            ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
            page = ctx.new_page()
            page.add_init_script(clock_script)
            page.route('**/*', make_router(state))
            page.goto('https://preview.sethiway.com/sethimacro.html', wait_until='domcontentloaded')

            page.wait_for_selector('#preview-macro-banner[data-tone="warning"]')
            status_text = page.locator('#macro-data-status').inner_text()
            banner_text = page.locator('#preview-macro-banner').inner_text()
            ts_state = page.evaluate('() => window.SethiWayPreviewData.getState().macro.snapshotTimestampState')
            assert ts_state == expected_state, f'Expected {expected_state} for {snap_ts}, got {ts_state}'
            assert expected_text in status_text, f'Expected {expected_text!r} in {status_text!r}'
            assert expected_text in banner_text, f'Expected {expected_text!r} in {banner_text!r}'
            for bad in forbidden_texts:
                assert bad not in status_text, f'Unexpected {bad!r} in {status_text!r}'
                assert bad not in banner_text, f'Unexpected {bad!r} in {banner_text!r}'

            if expected_state == 'invalid':
                check_raw = page.evaluate("() => window.SethiWayPreviewData.formatProvenanceTimestamp('2026-02-31', Date.parse('2026-03-03T12:00:00Z'))")
                assert check_raw['valid'] is False and check_raw['state'] == 'invalid', check_raw

            ctx.close()

    record('SethiMacro rejects impossible dates (2026-02-31 on 3 March) and labels stale/future snapshots honestly', test_macro_impossible_stale_future_provenance)

    # 11. Blocked retries across Macro, Portfolio, Stock, and Quant
    def test_blocked_retries_across_tools():
        # 11a. Macro total outage blocked keyboard retry + cached snapshot blocked retry
        macro_mode = {'snapshot': False}

        def macro_handler(route, req, url):
            if url.netloc == 'gqqftksplktxfrilltsx.supabase.co':
                if macro_mode['snapshot'] and 'neq.macro-ai' in req.url:
                    return route.fulfill(status=200, content_type='application/json', body=json.dumps(FIXTURES['macro']['snapshot_dated']))
                return route.fulfill(status=200, content_type='application/json', body='[]')
            return route.abort('failed')

        state = {'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': macro_handler}
        ctx = browser.new_context(viewport={'width': 390, 'height': 844})
        page = ctx.new_page()
        page.route('**/*', make_router(state))
        page.goto('https://preview.sethiway.com/sethimacro.html', wait_until='domcontentloaded')
        page.wait_for_selector('#preview-macro-retry')
        retry_btn = page.locator('#preview-macro-retry')
        retry_btn.focus()
        retry_btn.press('Enter')
        page.wait_for_function("() => { const b = document.querySelector('#preview-macro-retry'); return b && !b.disabled && b.textContent === 'Retry Macro Data'; }")
        assert page.locator('#global-loader').evaluate('el => getComputedStyle(el).display') == 'none'
        assert page.evaluate('() => document.activeElement?.id') == 'preview-macro-retry'
        assert 'unavailable' in page.locator('#macro-data-status').inner_text().lower()

        # Now cached snapshot + still-blocked live -> Retry Live Refresh must dismiss loader and stay enabled
        macro_mode['snapshot'] = True
        page.reload(wait_until='domcontentloaded')
        page.wait_for_selector('#preview-macro-retry')
        page.click('#preview-macro-retry')
        page.wait_for_function("() => { const b = document.querySelector('#preview-macro-retry'); return b && !b.disabled && b.textContent === 'Retry Live Refresh'; }")
        assert page.locator('#global-loader').evaluate('el => getComputedStyle(el).display') == 'none'
        assert 'Cached snapshot' in page.locator('#macro-data-status').inner_text()
        ctx.close()

        # 11b. Portfolio blocked retry keeps placeholders cleared and Retry enabled
        ctx = browser.new_context(viewport={'width': 390, 'height': 844})
        page = ctx.new_page()
        page.route('**/*', make_router({'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': lambda r, q, u: r.abort('failed')}))
        page.goto('https://preview.sethiway.com/sethiportfolio.html', wait_until='domcontentloaded')
        page.wait_for_selector('#preview-portfolio-retry')
        page.click('#preview-portfolio-retry')
        page.wait_for_function("() => { const b = document.querySelector('#preview-portfolio-retry'); return b && !b.disabled && b.textContent === 'Retry Portfolio'; }")
        assert page.locator('#portfolio-value').inner_text() == '—'
        assert 'unavailable' in page.locator('#data-status').inner_text().lower()
        ctx.close()

        # 11c. Stock blocked retry keeps error banner, hides dashboard, and avoids duplicate preview suffix
        ctx = browser.new_context(viewport={'width': 390, 'height': 844})
        page = ctx.new_page()
        page.route('**/*', make_router({'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': lambda r, q, u: r.abort('failed')}))
        page.goto('https://preview.sethiway.com/sethistock.html', wait_until='domcontentloaded')
        page.fill('#ticker-input', 'MSFT')
        page.click('#search-btn')
        page.wait_for_selector('#error-banner:not(.hidden)')
        page.click('#retry-analysis-btn')
        page.wait_for_selector('#error-banner:not(.hidden)')
        page.wait_for_function("() => !document.querySelector('#retry-analysis-btn')?.disabled")
        assert page.locator('#dashboard').evaluate('el => el.classList.contains("hidden")') is True
        err_msg = page.locator('#error-message').inner_text()
        assert err_msg.count('blocked in this preview') <= 1, err_msg
        ctx.close()

        # 11d. Quant blocked import retry preserves positions and keeps retry enabled
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
        page = ctx.new_page()
        page.route('**/*', make_router({'external_requests': [], 'external_telemetry_leaks': [], 'api_handler': lambda r, q, u: r.abort('failed')}))
        page.goto('https://preview.sethiway.com/sethiquant.html', wait_until='domcontentloaded')
        page.click('#risk-import-portfolio')
        page.wait_for_selector('#preview-quant-import-retry')
        page.fill('#ticker-0', 'AAPL')
        page.click('#preview-quant-import-retry')
        page.wait_for_function("() => { const b = document.querySelector('#preview-quant-import-retry'); return b && !b.disabled && b.textContent === 'Retry import'; }")
        assert 'blocked in this preview' in page.locator('#portfolio-import-banner').inner_text()
        assert page.locator('#ticker-0').input_value() == 'AAPL'
        ctx.close()

    record('Blocked retries across Macro, Portfolio, Stock, and Quant remain accessible and preserve state', test_blocked_retries_across_tools)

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
