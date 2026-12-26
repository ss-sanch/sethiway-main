"""Offline Playwright browser suite for SW-62 (Home closes, staleness, retry, cancellation and account switch).

Usage:
    python3 tests/sw62/test_sw62_browser.py [chromium_executable] [--screenshots /tmp/sw62_shots]
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
FIXED_NOW_MS = 1798293600000  # 2026-12-26T14:00:00Z (Saturday, Boxing Day)

DEFAULT_CHROMIUM = "/opt/ms-playwright/chromium-1255/chrome-linux64/chrome"


def parse_args(argv: list[str]) -> tuple[str, Path | None]:
    exe = DEFAULT_CHROMIUM
    shots = None
    i = 1
    while i < len(argv):
        if argv[i] == "--screenshots" and i + 1 < len(argv):
            shots = Path(argv[i + 1])
            shots.mkdir(parents=True, exist_ok=True)
            i += 2
        else:
            exe = argv[i]
            i += 1
    return exe, shots


def build_member_mock() -> str:
    return r"""
(() => {
    const FIXED = 1798293600000;
    const RealDate = Date;
    class FixedDate extends RealDate {
        constructor(...args) {
            if (args.length === 0) super(FIXED);
            else super(...args);
        }
        static now() { return FIXED; }
    }
    window.Date = FixedDate;

    const mkSeries = (endDay, base, count = 26) => {
        const dates = [];
        const closes = [];
        let cursor = RealDate.parse(endDay + 'T00:00:00Z') - (count + 14) * 86400000;
        const endMs = RealDate.parse(endDay + 'T00:00:00Z');
        let v = base * 0.96;
        while (cursor <= endMs) {
            const d = new RealDate(cursor);
            const dow = d.getUTCDay();
            if (dow !== 0 && dow !== 6) {
                dates.push(d.toISOString().slice(0, 10));
                v = +(v * 1.0018).toFixed(2);
                closes.push(v);
            }
            cursor += 86400000;
        }
        closes[closes.length - 1] = base;
        closes[closes.length - 2] = +(base * 0.992).toFixed(2);
        return { dates, closes, portfolio: closes, base_currency: 'GBP' };
    };

    const scales = {
        '^GSPC': 6125.21,
        '^IXIC': 19860.18,
        '^FTSE': 8450.28,
        '^DJI': 44218.24,
        'SPY': 614.0,
        'USDGBP=X': 0.78,
        'MSFT': 428.60,
        'AAPL': 241.73,
        'NVDA': 152.39,
        'AZN.L': 11842.0,
        'VWRP.L': 119.84,
        'JPM': 270.18
    };

    const cfg = window.__SW62 = window.__SW62 || {
        endDates: {},
        failSymbols: {},
        delays: {},
        fetchLog: [],
        abortedSymbols: [],
        snapshotMode: 'fresh',
        snapshotCalls: 0,
        snapshotAborts: 0
    };

    window.__SW62_MAKE_SERIES = mkSeries;

    const user = { id: 'sw62-user-a', user_metadata: { first_name: 'Alex' }, email: 'alex@example.test' };
    const saved = {
        paper_portfolios: {
            selected: 0,
            benchmark: 'sp500',
            portfolios: [{
                name: 'Example growth',
                cash: 4000,
                positions: { MSFT: 12, AAPL: 8, 'VWRP.L': 20 }
            }]
        }
    };
    let tickers = ['MSFT', 'AAPL', 'NVDA', 'BADDT', 'NOTIME', 'FUTDT'];

    window.SethiWayMembers = {
        session: { user },
        hasStoredSession: () => true,
        connect: async () => ({ rpc: async () => ({ data: false }) }),
        openWorkspaceStorage: async () => ({
            get: key => saved[key],
            save: async (key, val) => { saved[key] = val; }
        }),
        readWatchlist: () => tickers.slice(),
        guestTickers: () => [],
        setTicker: async (t, save) => {
            tickers = tickers.filter(x => x !== t);
            if (save) tickers.unshift(t);
        },
        readMarketSnapshots: async (list, signal) => {
            cfg.snapshotCalls++;
            if (signal) {
                signal.addEventListener('abort', () => { cfg.snapshotAborts++; }, { once: true });
            }
            if (cfg.snapshotDelayMs) {
                await new Promise((resolve, reject) => {
                    const id = setTimeout(resolve, cfg.snapshotDelayMs);
                    signal?.addEventListener('abort', () => {
                        clearTimeout(id);
                        reject(new DOMException('aborted', 'AbortError'));
                    }, { once: true });
                });
            }
            if (cfg.snapshotMode === 'fail') throw new Error('offline');
            if (cfg.snapshotMode === 'fresh') {
                return new Map(list.map(t => [t, { price: scales[t] || 100, change: 0.5, pe: 22.1, updatedAt: '2026-12-24T21:00:00Z' }]));
            }
            if (cfg.snapshotMode === 'mixed') {
                const map = new Map([
                    ['MSFT', { price: 428.60, change: 0.86, pe: 31.2, updatedAt: '2026-12-24T21:00:00Z' }],
                    ['AAPL', { price: 241.73, change: -0.42, pe: 28.6, updatedAt: '2026-12-18T16:00:00Z' }],
                    ['NVDA', { price: 152.39, change: null, pe: null, updatedAt: '2026-12-24T21:00:00Z' }],
                    ['BADDT', { price: 50.0, change: 0.1, pe: 10.0, updatedAt: 'not-a-date' }],
                    ['NOTIME', { price: 60.0, change: 0.2, pe: 11.0, updatedAt: null }],
                    ['FUTDT', { price: 70.0, change: -0.2, pe: 12.0, updatedAt: '2026-12-28T10:00:00Z' }]
                ]);
                return map;
            }
            if (cfg.snapshotMode === 'partial') {
                const map = new Map([
                    ['MSFT', { price: 428.60, change: 0.86, pe: 31.2, updatedAt: '2026-12-24T21:00:00Z' }]
                ]);
                Object.defineProperties(map, {
                    partialFailure: { value: true },
                    failedTickers: { value: list.filter(t => t !== 'MSFT') }
                });
                return map;
            }
            return new Map();
        }
    };

    window.fetch = async (url, opts = {}) => {
        if (String(url).includes('calendar-timeline')) {
            return { ok: true, json: async () => ({ future: [{ release_id: 10, date: '2026-12-30' }] }) };
        }
        const symbol = decodeURIComponent(String(url).split('?')[0].split('/').pop());
        cfg.fetchLog.push(symbol);
        const signal = opts.signal;
        const delay = cfg.delays[symbol] || 0;
        if (delay > 0) {
            await new Promise((resolve, reject) => {
                const id = setTimeout(resolve, delay);
                signal?.addEventListener('abort', () => {
                    cfg.abortedSymbols.push(symbol);
                    clearTimeout(id);
                    reject(new DOMException('aborted', 'AbortError'));
                }, { once: true });
            });
        }
        if (cfg.failSymbols[symbol]) {
            return { ok: false, status: 503, json: async () => ({}) };
        }
        const endDay = cfg.endDates[symbol] || '2026-12-24';
        const base = scales[symbol] || 100;
        return { ok: true, json: async () => mkSeries(endDay, base, 140) };
    };
})();
"""


def make_interceptor(cfg_js: str):
    mock_body = cfg_js + "\n" + build_member_mock()

    def intercept(route):
        req = route.request
        url_path = req.url.split("?")[0].split("/")[-1]
        if not req.url.startswith("https://offline.test/") or not (ROOT / url_path).is_file():
            return route.abort()
        if url_path == "sethiway-members.js":
            return route.fulfill(content_type="application/javascript", body=mock_body)
        return route.fulfill(path=str(ROOT / url_path))

    return intercept


def check_no_overflow_and_overlap(page, label: str) -> dict:
    metrics = page.evaluate("""() => {
        const overflow = document.documentElement.scrollWidth - window.innerWidth;
        const overlaps = [];
        for (const card of document.querySelectorAll('#markets article')) {
            const btn = card.querySelector('.market-retry');
            const svg = card.querySelector('svg');
            const small = card.querySelector('small');
            if (btn && !btn.hidden) {
                const br = btn.getBoundingClientRect();
                for (const [name, el] of [['svg', svg], ['small', small]]) {
                    if (!el) continue;
                    const er = el.getBoundingClientRect();
                    if (er.width === 0 || er.height === 0) continue;
                    const ix = Math.max(0, Math.min(br.right, er.right) - Math.max(br.left, er.left));
                    const iy = Math.max(0, Math.min(br.bottom, er.bottom) - Math.max(br.top, er.top));
                    if (ix > 1 && iy > 1) {
                        overlaps.push({ symbol: card.dataset.symbol, with: name, ix, iy });
                    }
                }
            }
        }
        return { overflow, scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth, overlaps };
    }""")
    assert metrics["overflow"] <= 0, f"{label}: horizontal overflow {metrics}"
    assert not metrics["overlaps"], f"{label}: market card overlap {metrics}"
    return metrics


def run_suite(exe: str, shots: Path | None) -> None:
    report = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, args=["--no-sandbox"])

        def new_ctx(width: int, height: int):
            ctx = browser.new_context(viewport={"width": width, "height": height})
            page = ctx.new_page()
            page.set_default_timeout(15000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            return ctx, page, errors

        # 1. Christmas/weekend 24 Dec closes on 26 Dec + mixed snapshot ages + neutral change
        ctx, pg, errors = new_ctx(1440, 900)
        pg.route("**/*", make_interceptor("window.__SW62 = { endDates:{}, failSymbols:{}, delays:{}, fetchLog:[], abortedSymbols:[], snapshotMode:'mixed', snapshotCalls:0, snapshotAborts:0 };"))
        pg.goto("https://offline.test/account.html")
        pg.wait_for_function("document.querySelectorAll('#markets article[data-state=ready]').length === 4")
        pg.locator("#paper-chart").wait_for()
        pg.wait_for_function("document.querySelector('#saved-tickers').innerText.includes('Stale')")
        markets_text = pg.locator("#markets").inner_text()
        assert markets_text.count("Close · 24 Dec 2026") == 4, markets_text
        assert "live" not in markets_text.lower()
        assert "Stale" not in markets_text
        wl_text = pg.locator("#saved-tickers").inner_text()
        assert "24 Dec 26, 21:00 UTC" in wl_text
        assert "Stale · 18 Dec 26, 16:00 UTC" in wl_text
        assert "Snapshot time unavailable" in wl_text
        assert "Snapshot time unknown" in wl_text
        assert "Future timestamp · 28 Dec 26, 10:00 UTC" in wl_text
        # Neutral change on NVDA (null) must NOT be red
        nvda_change_cls = pg.evaluate("""() => {
            const row = [...document.querySelectorAll('#saved-tickers li')].find(li => li.innerText.includes('NVDA'));
            return row.querySelector('span.font-semibold')?.className || '';
        }""")
        assert "text-red-700" not in nvda_change_cls, f"Null change was styled red: {nvda_change_cls}"
        assert pg.locator("#watchlist-retry").is_visible()
        assert "4 snapshots are stale or undated." in pg.locator("#watchlist-status").inner_text()
        # Recover snapshots via Retry without reload
        pg.evaluate("window.__SW62.snapshotMode = 'fresh'")
        pg.locator("#watchlist-retry").click()
        pg.wait_for_function("document.querySelector('#watchlist-retry').hidden === true")
        assert pg.locator("#watchlist-status").inner_text() == ""
        assert not errors, errors
        report.append("PASS 24 Dec holiday/weekend closes, mixed snapshot ages, neutral change and Retry recovery")
        if shots:
            pg.screenshot(path=str(shots / "sw62_1440_light_fresh.png"), full_page=True)
        ctx.close()

        # 2. Partial outage, no permanent shimmer, keyboard Retry without reload
        ctx, pg, errors = new_ctx(1440, 900)
        pg.route("**/*", make_interceptor("window.__SW62 = { endDates:{ '^GSPC':'2026-12-18' }, failSymbols:{ '^IXIC':true, '^DJI':true }, delays:{}, fetchLog:[], abortedSymbols:[], snapshotMode:'partial', snapshotCalls:0, snapshotAborts:0 };"))
        pg.goto("https://offline.test/account.html")
        pg.wait_for_function("document.querySelectorAll('#markets article[data-state=error]').length === 2")
        pg.wait_for_function("document.querySelector('#markets article[data-symbol=\"^GSPC\"]').dataset.state === 'stale'")
        # Verify NO permanent loading shimmer on errored card
        shimmer_bg = pg.evaluate("getComputedStyle(document.querySelector('#markets article[data-symbol=\"^IXIC\"] strong')).backgroundImage")
        assert shimmer_bg == "none", f"Errored card kept shimmer background: {shimmer_bg}"
        assert pg.locator("#markets article[data-symbol='^GSPC']").inner_text().find("Stale close · 18 Dec 2026") != -1
        assert "5 snapshots unavailable." in pg.locator("#watchlist-status").inner_text()
        # Retry ^GSPC while failing -> must retain dated 18 Dec value and label Refresh failed!
        pg.evaluate("window.__SW62.failSymbols['^GSPC'] = true")
        pg.locator("#markets article[data-symbol='^GSPC'] .market-retry").click()
        pg.wait_for_function("document.querySelector('#markets article[data-symbol=\"^GSPC\"]').innerText.includes('Refresh failed · Close 18 Dec 2026')")
        assert "6,125.21" in pg.locator("#markets article[data-symbol='^GSPC'] strong").inner_text()
        # Retry ^IXIC via keyboard Enter after recovery
        pg.evaluate("delete window.__SW62.failSymbols['^IXIC']; delete window.__SW62.failSymbols['^GSPC']; window.__SW62.endDates['^GSPC'] = '2026-12-24';")
        retry_btn = pg.locator("#markets article[data-symbol='^IXIC'] .market-retry")
        retry_btn.focus()
        pg.keyboard.press("Enter")
        pg.wait_for_function("document.querySelector('#markets article[data-symbol=\"^IXIC\"]').dataset.state === 'ready'")
        assert "Close · 24 Dec 2026" in pg.locator("#markets article[data-symbol='^IXIC']").inner_text()
        # Retry ^GSPC recovers from stale -> ready
        pg.locator("#markets article[data-symbol='^GSPC'] .market-retry").click()
        pg.wait_for_function("document.querySelector('#markets article[data-symbol=\"^GSPC\"]').dataset.state === 'ready'")
        assert "Close · 24 Dec 2026" in pg.locator("#markets article[data-symbol='^GSPC']").inner_text()
        # Responsive checks across 320, 390, 1440 in light and dark mode (with a stale card still showing Retry!)
        pg.evaluate("window.__SW62.endDates['^FTSE'] = '2026-12-18'")
        pg.evaluate("""() => {
            const btn = document.querySelector('#markets article[data-symbol="^FTSE"] .market-retry');
            const card = document.querySelector('#markets article[data-symbol="^FTSE"]');
            card.dataset.state = 'stale';
            card.querySelector('small').textContent = 'Stale close · 18 Dec 2026';
            btn.hidden = false;
        }""")
        layout_metrics = {}
        for w, h in [(320, 700), (390, 844), (1440, 900)]:
            pg.set_viewport_size({"width": w, "height": h})
            for theme in ["light", "dark"]:
                pg.evaluate(f"document.documentElement.dataset.theme = '{theme}'")
                m = check_no_overflow_and_overlap(pg, f"{w}x{h}-{theme}")
                layout_metrics[f"{w}x{h}-{theme}"] = m
                if shots and ((w in (320, 1440) and theme == "light") or (w in (390, 1440) and theme == "dark")):
                    pg.screenshot(path=str(shots / f"sw62_{w}_{theme}_states.png"), full_page=True)
        assert not errors, errors
        report.append(f"PASS partial outage, no permanent shimmer, keyboard retry, stale retention and 320/390/1440 light/dark checks ({layout_metrics})")
        ctx.close()

        # 3. Paper portfolio lagging stale ticker, failed retry keeps dated view, recovery clears Retry
        ctx, pg, errors = new_ctx(1440, 900)
        pg.route("**/*", make_interceptor("window.__SW62 = { endDates:{ MSFT:'2026-12-18' }, failSymbols:{}, delays:{}, fetchLog:[], abortedSymbols:[], snapshotMode:'fresh', snapshotCalls:0, snapshotAborts:0 };"))
        pg.goto("https://offline.test/account.html")
        pg.locator("#paper-chart").wait_for()
        pg.wait_for_function("document.querySelector('#paper-chart-summary').innerText.includes('Stale close (MSFT)')")
        dated_val = pg.locator("#paper-value").inner_text()
        assert dated_val.startswith("£") and dated_val != "—", dated_val
        assert pg.locator("#paper-retry").is_visible()
        pg.evaluate("window.__SW62.failSymbols['MSFT'] = true")
        pg.locator("#paper-retry").click()
        pg.wait_for_function("document.querySelector('#paper-chart-summary').innerText.includes('Refresh failed')")
        assert pg.locator("#paper-value").inner_text() == dated_val, "Failed retry wiped dated portfolio value"
        assert pg.locator("#paper-chart").is_visible()
        pg.evaluate("delete window.__SW62.failSymbols['MSFT']; window.__SW62.endDates['MSFT'] = '2026-12-24';")
        pg.locator("#paper-retry").click()
        pg.wait_for_function("document.querySelector('#paper-retry').hidden === true")
        assert "As of 24 Dec 2026" in pg.locator("#paper-chart-summary").inner_text()
        assert not errors, errors
        report.append("PASS paper portfolio stale lagging ticker, dated last-good retention on failed retry and recovery")
        ctx.close()

        # 4. Cancellation and account switch mid-flight
        ctx, pg, errors = new_ctx(1440, 900)
        pg.route("**/*", make_interceptor("window.__SW62 = { endDates:{}, failSymbols:{}, delays:{ '^GSPC':4000, '^IXIC':4000, '^FTSE':4000, 'MSFT':4000 }, fetchLog:[], abortedSymbols:[], snapshotMode:'fresh', snapshotDelayMs:4000, snapshotCalls:0, snapshotAborts:0 };"))
        pg.goto("https://offline.test/account.html")
        pg.wait_for_function("window.__SW62.fetchLog.length >= 2")
        # Switch immediately to User B while User A's fetches are hanging
        pg.evaluate("""() => {
            window.__SW62.delays = {};
            window.__SW62.snapshotDelayMs = 0;
            window.__SW62.snapshotMode = 'fresh';
            window.SethiWayMembers.session = { user: { id: 'sw62-user-b', user_metadata: { first_name: 'Ben' } } };
            window.SethiWayMembers.openWorkspaceStorage = async () => ({ get: () => undefined, save: async () => {} });
            window.SethiWayMembers.readWatchlist = () => [];
            dispatchEvent(new Event('sethiway:member-change'));
        }""")
        pg.locator("#empty-watchlist").wait_for()
        pg.wait_for_function("document.querySelectorAll('#markets article[data-state=ready]').length === 4")
        assert pg.evaluate("window.__SW62.abortedSymbols.length") >= 1, "In-flight history fetches must abort on switch"
        assert pg.evaluate("window.__SW62.snapshotAborts") >= 1, "In-flight snapshot fetch must abort on switch"
        assert pg.evaluate("document.getElementById('chart-wrap').hasAttribute('aria-busy')") is False
        assert "Ben" in pg.locator("#hello").inner_text()
        assert pg.locator("#watchlist-status").inner_text() == ""
        assert pg.locator("#watchlist-retry").is_hidden()
        assert not errors, errors
        report.append("PASS mid-flight cancellation and clean account switch")
        ctx.close()

        # 5. Real browser cold-start test (> 8s delay: 9.2s) proves legacy 8s timeout no longer kills ^GSPC or MSFT
        ctx, pg, errors = new_ctx(1440, 900)
        pg.route("**/*", make_interceptor("window.__SW62 = { endDates:{}, failSymbols:{}, delays:{ '^GSPC':9200, 'MSFT':9200 }, fetchLog:[], abortedSymbols:[], snapshotMode:'fresh', snapshotCalls:0, snapshotAborts:0 };"))
        t0 = time.monotonic()
        pg.goto("https://offline.test/account.html")
        pg.wait_for_function("document.querySelectorAll('#markets article[data-state=ready]').length === 4", timeout=16000)
        pg.locator("#paper-chart").wait_for(timeout=16000)
        elapsed = time.monotonic() - t0
        msft_calls = pg.evaluate("window.__SW62.fetchLog.filter(s => s === 'MSFT').length")
        assert msft_calls == 1, f"Expected deduplicated single MSFT fetch, saw {msft_calls}"
        assert elapsed >= 9.0, f"Unexpectedly fast cold-start test: {elapsed:.2f}s"
        assert not errors, errors
        report.append(f"PASS real 9.2s cold start ({elapsed:.2f}s) succeeded for all 4 indices with 1 deduplicated MSFT fetch")
        ctx.close()

        browser.close()

    for line in report:
        print(line)


if __name__ == "__main__":
    exe_path, shot_dir = parse_args(sys.argv)
    run_suite(exe_path, shot_dir)
