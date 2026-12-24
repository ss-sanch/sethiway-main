'use strict';

/**
 * Offline Node logic tests for SW-37 (SethiPortfolio loading, caching, retry,
 * secondary analytics deferral/deduplication, and fabricated-zero guards).
 *
 * Extracts and executes the actual inline <script> block from sethiportfolio.html
 * inside a minimal vm sandbox with synthetic fixtures (zero live requests).
 *
 * Usage:
 *   node tests/sw37/test_sw37_logic.cjs
 *   node tests/sw37/test_sw37_logic.cjs --baseline
 */

const assert = require('assert');
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const fixtures = require('./fixtures.cjs');

const REPO_ROOT = path.resolve(__dirname, '..', '..');
const BASELINE_MODE = process.argv.includes('--baseline');

function loadHtml() {
    if (BASELINE_MODE) {
        return execFileSync('git', ['show', 'a3079e0196cfd2ca05afdd69acc8982d3f4608f9:sethiportfolio.html'], {
            cwd: REPO_ROOT,
            encoding: 'utf8'
        });
    }
    return fs.readFileSync(path.join(REPO_ROOT, 'sethiportfolio.html'), 'utf8');
}

function extractInlineScript(html) {
    const marker = html.indexOf('<script>\n    const API_BASE');
    assert.ok(marker !== -1, 'Could not locate inline SethiPortfolio script block');
    const start = html.indexOf('\n', marker) + 1;
    const end = html.indexOf('</script>', start);
    assert.ok(end !== -1, 'Could not locate closing </script> tag');
    return html.slice(start, end);
}

class FakeClassList {
    constructor(initial = []) {
        this._set = new Set(initial);
    }
    add(...names) { names.forEach(n => this._set.add(n)); }
    remove(...names) { names.forEach(n => this._set.delete(n)); }
    contains(name) { return this._set.has(name); }
    toggle(name, force) {
        if (force === undefined) {
            if (this._set.has(name)) { this._set.delete(name); return false; }
            this._set.add(name); return true;
        }
        if (force) this._set.add(name); else this._set.delete(name);
        return Boolean(force);
    }
}

class FakeElement {
    constructor(id = '', tag = 'div') {
        this.id = id;
        this.tagName = tag.toUpperCase();
        this.textContent = '';
        this.innerHTML = '';
        this.className = '';
        this.classList = new FakeClassList();
        this.style = {};
        this.dataset = {};
        this.attributes = {};
        this.hidden = false;
        this.disabled = false;
        this.value = '';
        this.rows = [];
        this.children = [];
        this.nextElementSibling = null;
        this._listeners = {};
    }
    setAttribute(k, v) { this.attributes[k] = String(v); }
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null; }
    removeAttribute(k) { delete this.attributes[k]; }
    addEventListener(type, fn) { (this._listeners[type] ||= []).push(fn); }
    removeEventListener(type, fn) {
        this._listeners[type] = (this._listeners[type] || []).filter(f => f !== fn);
    }
    querySelector() { return null; }
    querySelectorAll() { return []; }
    appendChild(child) { this.children.push(child); return child; }
    insertBefore(child) { this.children.push(child); return child; }
    prepend(child) { this.children.unshift(child); return child; }
    scrollIntoView() {}
    contains() { return false; }
}

function createHarness(html, { hash = '', initialStorage = {}, blockStorage = false, members = null, fetchImpl, nowMs = fixtures.BASE_TIME } = {}) {
    const script = extractInlineScript(html);
    const elements = new Map();
    const getEl = id => {
        if (!elements.has(id)) {
            const el = new FakeElement(id);
            if (id === 'portfolio-watchlist-ribbon') el.classList.add('hidden');
            if (id.endsWith('-retry-btn')) el.hidden = true;
            elements.set(id, el);
        }
        return elements.get(id);
    };

    const storageMap = new Map(Object.entries(initialStorage));
    const localStorageObj = {
        getItem(k) {
            if (blockStorage) throw new Error('SecurityError: blocked');
            return storageMap.has(k) ? storageMap.get(k) : null;
        },
        setItem(k, v) {
            if (blockStorage) throw new Error('SecurityError: blocked');
            storageMap.set(k, String(v));
        },
        removeItem(k) {
            if (blockStorage) throw new Error('SecurityError: blocked');
            storageMap.delete(k);
        }
    };

    let currentNow = nowMs;
    const timers = [];
    let nextTimerId = 1;
    const fakeSetTimeout = (fn, ms = 0) => {
        const id = nextTimerId++;
        timers.push({ id, fn, ms, interval: false, cleared: false });
        return id;
    };
    const fakeClearTimeout = id => {
        const t = timers.find(item => item.id === id);
        if (t) t.cleared = true;
    };
    const fakeSetInterval = () => nextTimerId++;
    const fakeClearInterval = () => {};

    const plotlyCalls = [];
    const windowListeners = {};
    const documentObj = {
        getElementById: getEl,
        querySelector: sel => {
            if (sel && sel.startsWith('#')) return getEl(sel.slice(1));
            return null;
        },
        querySelectorAll: sel => {
            if (sel === '#performance + section .portfolio-data-card, #holdings + section .portfolio-data-card') {
                return [getEl('portfolio-identity-card'), getEl('performance-hero-card'), getEl('holdings-composition-card'), getEl('open-positions-card')];
            }
            if (sel === '.loading-card') {
                return [...elements.values()].filter(el => el.classList.contains('loading-card'));
            }
            return [];
        },
        createElement: tag => new FakeElement('', tag),
        addEventListener: () => {},
        body: new FakeElement('body', 'body')
    };

    const windowObj = {
        location: { hash, search: '', pathname: '/sethiportfolio.html', hostname: 'localhost' },
        history: { replaceState: () => {} },
        addEventListener: (type, fn) => { (windowListeners[type] ||= []).push(fn); },
        dispatchEvent: () => {},
        SethiWayMembers: members,
        IntersectionObserver: class {
            constructor() {}
            observe() {}
            disconnect() {}
        }
    };

    class FakeDate extends Date {
        constructor(...args) {
            super(...(args.length ? args : [currentNow]));
        }
        static now() { return currentNow; }
    }

    const fetchCalls = [];
    const wrappedFetch = (url, options = {}) => {
        fetchCalls.push({ url: String(url), options, t: currentNow });
        return fetchImpl(String(url), options);
    };

    const sandbox = {
        console: { log: () => {}, warn: () => {}, error: () => {} },
        document: documentObj,
        window: windowObj,
        localStorage: localStorageObj,
        history: windowObj.history,
        fetch: wrappedFetch,
        AbortController,
        URLSearchParams,
        Intl,
        Date: FakeDate,
        Math,
        Number,
        String,
        Boolean,
        Array,
        Object,
        Map,
        Set,
        JSON,
        Error,
        Promise,
        IntersectionObserver: windowObj.IntersectionObserver,
        Event: class { constructor(type) { this.type = type; } },
        setTimeout: fakeSetTimeout,
        clearTimeout: fakeClearTimeout,
        setInterval: fakeSetInterval,
        clearInterval: fakeClearInterval,
        encodeURIComponent,
        Plotly: {
            react(id, traces) {
                plotlyCalls.push({ id, count: (traces || []).length });
                const el = getEl(id);
                el.dataset.plotRendered = 'true';
            },
            newPlot(id, traces) {
                plotlyCalls.push({ id, count: (traces || []).length });
                const el = getEl(id);
                el.dataset.plotRendered = 'true';
            },
            Plots: { resize() {} }
        }
    };

    vm.createContext(sandbox);
    vm.runInContext(script, sandbox, { filename: 'sethiportfolio.inline.js' });

    return {
        sandbox,
        getEl,
        storageMap,
        fetchCalls,
        plotlyCalls,
        timers,
        windowListeners,
        setNow: ms => { currentNow = ms; },
        flush: async (turns = 6) => {
            for (let i = 0; i < turns; i++) await Promise.resolve();
        },
        runTimers: msFilter => {
            timers.filter(t => !t.cleared && (msFilter === undefined || t.ms === msFilter)).forEach(t => {
                t.cleared = true;
                t.fn();
            });
        }
    };
}

function deferred() {
    let resolve, reject;
    const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
    return { promise, resolve, reject };
}

function jsonResp(body, status = 200) {
    return {
        ok: status >= 200 && status < 300,
        status,
        json: async () => body
    };
}

const html = loadHtml();
const tests = [];
const addTest = (name, fn) => tests.push({ name, fn });

addTest('formatters_do_not_fabricate_zeroes', async () => {
    const h = createHarness(html, { fetchImpl: () => deferred().promise });
    const { fmtGBP, fmtMoney, fmtPct, fmtPp, exposurePercent, riskPercent, fxMoney, fxSignedPct, rebalanceSigned } = vm.runInContext(
        '({ fmtGBP, fmtMoney, fmtPct, fmtPp, exposurePercent, riskPercent, fxMoney, fxSignedPct, rebalanceSigned })',
        h.sandbox
    );
    assert.strictEqual(fmtGBP(null), '—');
    assert.strictEqual(fmtGBP(undefined), '—');
    assert.strictEqual(fmtGBP(''), '—');
    assert.strictEqual(fmtGBP(NaN), '—');
    assert.strictEqual(fmtMoney(null, 'GBP'), '—');
    assert.strictEqual(fmtPct(null), '—');
    assert.strictEqual(fmtPp(undefined), '—');
    assert.strictEqual(exposurePercent(null), '—');
    assert.strictEqual(exposurePercent(''), '—');
    assert.strictEqual(riskPercent(null), '—');
    assert.strictEqual(fxMoney(null), '—');
    assert.strictEqual(fxMoney(''), '—');
    assert.strictEqual(fxSignedPct(null), '—');
    assert.strictEqual(rebalanceSigned(null), '—');
    // Explicit zero remains formatted as zero
    assert.strictEqual(fmtGBP(0), '£0');
    assert.strictEqual(fmtPct(0), '+0.00%');
});

addTest('decoupled_fast_core_renders_holdings_before_slow_perf', async () => {
    const coreD = deferred();
    const perfD = deferred();
    const h = createHarness(html, {
        fetchImpl: url => url.endsWith('/performance') ? perfD.promise : coreD.promise
    });
    coreD.resolve(jsonResp(fixtures.CORE_PAYLOAD));
    await h.flush();
    assert.ok(h.getEl('portfolio-value').textContent.includes('112,500'), 'portfolio value must render before performance finishes');
    assert.ok(h.getEl('holdings-table').innerHTML.includes('ACME'), 'holdings table must render before performance finishes');
    assert.ok(!h.getEl('open-positions-card').classList.contains('loading-card'), 'open positions card must clear loading state early');
    assert.ok(h.getEl('performance-hero-card').classList.contains('loading-card'), 'performance card remains loading while pending');
    assert.strictEqual(h.getEl('vs-sp500').textContent, 'Loading…');

    perfD.resolve(jsonResp(fixtures.PERFORMANCE_PAYLOAD));
    await h.flush();
    assert.ok(!h.getEl('performance-hero-card').classList.contains('loading-card'));
    assert.ok(h.getEl('vs-sp500').textContent.includes('pp'));
    assert.strictEqual(h.fetchCalls.length, 2);
});

addTest('decoupled_fast_perf_renders_chart_before_slow_core', async () => {
    const coreD = deferred();
    const perfD = deferred();
    const h = createHarness(html, {
        fetchImpl: url => url.endsWith('/performance') ? perfD.promise : coreD.promise
    });
    perfD.resolve(jsonResp(fixtures.PERFORMANCE_PAYLOAD));
    await h.flush();
    assert.strictEqual(h.getEl('performance-chart').dataset.plotRendered, 'true');
    assert.ok(!h.getEl('performance-hero-card').classList.contains('loading-card'));
    assert.ok(h.getEl('open-positions-card').classList.contains('loading-card'));

    coreD.resolve(jsonResp(fixtures.CORE_PAYLOAD));
    await h.flush();
    assert.ok(h.getEl('portfolio-value').textContent.includes('112,500'));
    assert.strictEqual(h.fetchCalls.length, 2);
});

addTest('partial_failure_retry_fetches_only_failed_endpoint', async () => {
    let perfCalls = 0;
    const h = createHarness(html, {
        fetchImpl: async url => {
            if (url.endsWith('/fundamental')) return jsonResp(fixtures.CORE_PAYLOAD);
            if (url.endsWith('/performance')) {
                perfCalls++;
                return perfCalls === 1 ? jsonResp({ detail: 'Down' }, 503) : jsonResp(fixtures.PERFORMANCE_PAYLOAD);
            }
            throw new Error(`Unexpected URL ${url}`);
        }
    });
    await h.flush(10);
    assert.ok(h.getEl('portfolio-value').textContent.includes('112,500'));
    assert.strictEqual(h.getEl('vs-sp500').textContent, '—');
    assert.strictEqual(h.getEl('portfolio-retry-btn').hidden, false);
    assert.strictEqual(h.fetchCalls.filter(c => c.url.endsWith('/fundamental')).length, 1);

    await h.sandbox.retryPortfolioCore();
    await h.flush(10);
    assert.strictEqual(h.fetchCalls.filter(c => c.url.endsWith('/fundamental')).length, 1, 'must not refetch already-loaded core');
    assert.strictEqual(h.fetchCalls.filter(c => c.url.endsWith('/performance')).length, 2);
    assert.strictEqual(h.getEl('portfolio-retry-btn').hidden, true);
});

addTest('cache_rejects_future_timestamp_and_wrong_slug', async () => {
    const wrongSlug = {
        ...fixtures.CORE_PAYLOAD,
        portfolio: { ...fixtures.CORE_PAYLOAD.portfolio, slug: 'other-account' }
    };
    const h = createHarness(html, {
        initialStorage: {
            'sethiPortfolio:core:v1:fundamental': JSON.stringify({
                savedAt: fixtures.BASE_TIME + 60000,
                payload: wrongSlug,
                performance: fixtures.PERFORMANCE_PAYLOAD
            })
        },
        fetchImpl: async url => url.endsWith('/performance') ? jsonResp(fixtures.PERFORMANCE_PAYLOAD) : jsonResp(fixtures.CORE_PAYLOAD)
    });
    await h.flush(10);
    assert.strictEqual(h.fetchCalls.length, 2, 'must reject future/wrong-slug cache and refetch');
    const cached = JSON.parse(h.storageMap.get('sethiPortfolio:core:v1:fundamental'));
    assert.strictEqual(cached.payload.portfolio.slug, 'fundamental');
});

addTest('stale_cache_partial_refresh_preserves_older_timestamp_and_skips_fresh_half', async () => {
    const oldTime = fixtures.BASE_TIME - 600000;
    const h = createHarness(html, {
        initialStorage: {
            'sethiPortfolio:core:v1:fundamental': JSON.stringify({
                savedAt: oldTime,
                payload: fixtures.CORE_PAYLOAD,
                performance: fixtures.PERFORMANCE_PAYLOAD
            })
        },
        fetchImpl: async url => url.endsWith('/fundamental')
            ? jsonResp(fixtures.UPDATED_CORE_PAYLOAD)
            : jsonResp({ detail: 'Perf down' }, 503)
    });
    await h.flush(10);
    const saved = JSON.parse(h.storageMap.get('sethiPortfolio:core:v1:fundamental'));
    assert.strictEqual(saved.payloadSavedAt, fixtures.BASE_TIME);
    assert.strictEqual(saved.performanceSavedAt, oldTime);
    assert.strictEqual(saved.savedAt, oldTime, 'legacy savedAt must stay at the oldest half');

    // Reload 10 seconds later: only stale /performance should be fetched!
    const h2 = createHarness(html, {
        nowMs: fixtures.BASE_TIME + 10000,
        initialStorage: { 'sethiPortfolio:core:v1:fundamental': JSON.stringify(saved) },
        fetchImpl: async url => url.endsWith('/performance')
            ? jsonResp(fixtures.UPDATED_PERFORMANCE_PAYLOAD)
            : jsonResp(fixtures.UPDATED_CORE_PAYLOAD)
    });
    await h2.flush(10);
    assert.strictEqual(h2.fetchCalls.filter(c => c.url.endsWith('/fundamental')).length, 0, 'fresh core half must not be refetched');
    assert.strictEqual(h2.fetchCalls.filter(c => c.url.endsWith('/performance')).length, 1);
});

addTest('blocked_storage_does_not_block_load', async () => {
    const h = createHarness(html, {
        blockStorage: true,
        fetchImpl: async url => url.endsWith('/performance') ? jsonResp(fixtures.PERFORMANCE_PAYLOAD) : jsonResp(fixtures.CORE_PAYLOAD)
    });
    await h.flush(10);
    assert.ok(h.getEl('portfolio-value').textContent.includes('112,500'));
    assert.strictEqual(h.getEl('performance-chart').dataset.plotRendered, 'true');
});

addTest('timeout_aborts_hung_request_at_15s_and_offers_retry', async () => {
    let sawAbort = false;
    const h = createHarness(html, {
        fetchImpl: (url, opts) => new Promise((resolve, reject) => {
            if (opts.signal) {
                opts.signal.addEventListener('abort', () => {
                    sawAbort = true;
                    reject(new Error('Aborted'));
                });
            }
        })
    });
    assert.ok(h.timers.some(t => t.ms === 15000), 'expected 15000ms AbortController timeout');
    h.runTimers(15000);
    await h.flush(10);
    assert.strictEqual(sawAbort, true);
    assert.strictEqual(h.getEl('portfolio-retry-btn').hidden, false);
    assert.strictEqual(h.getEl('portfolio-value').textContent, '—');
});

addTest('deeplink_risk_defers_until_core_and_never_double_fetches', async () => {
    const coreD = deferred();
    const perfD = deferred();
    const expD = deferred();
    const riskD = deferred();
    const h = createHarness(html, {
        hash: '#risk',
        fetchImpl: url => {
            if (url.endsWith('/fundamental')) return coreD.promise;
            if (url.endsWith('/performance')) return perfD.promise;
            if (url.endsWith('/exposures')) return expD.promise;
            if (url.endsWith('/risk-analytics')) return riskD.promise;
            throw new Error(`Unexpected ${url}`);
        }
    });
    await h.flush(6);
    assert.strictEqual(h.fetchCalls.filter(c => c.url.endsWith('/exposures')).length, 0, 'exposures must wait for initial core load');
    assert.strictEqual(h.fetchCalls.filter(c => c.url.endsWith('/risk-analytics')).length, 0, 'risk must wait for initial core load');

    coreD.resolve(jsonResp(fixtures.CORE_PAYLOAD));
    perfD.resolve(jsonResp(fixtures.PERFORMANCE_PAYLOAD));
    await h.flush(25);
    assert.strictEqual(h.fetchCalls.filter(c => c.url.endsWith('/exposures')).length, 1);
    assert.strictEqual(h.fetchCalls.filter(c => c.url.endsWith('/risk-analytics')).length, 1);

    // Calling loadExposureMap() while in-flight must deduplicate
    h.sandbox.loadExposureMap();
    assert.strictEqual(h.fetchCalls.filter(c => c.url.endsWith('/exposures')).length, 1);

    expD.resolve(jsonResp({ detail: 'Fail' }, 503));
    riskD.resolve(jsonResp(fixtures.RISK_PAYLOAD));
    await h.flush(10);
    assert.strictEqual(h.getEl('exposure-retry-btn').hidden, false);
    assert.strictEqual(h.getEl('risk-retry-btn').hidden, true);
});

addTest('exposure_retry_clears_stale_error_and_recovers', async () => {
    let calls = 0;
    const secondD = deferred();
    const h = createHarness(html, {
        fetchImpl: url => {
            if (url.endsWith('/fundamental')) return Promise.resolve(jsonResp(fixtures.CORE_PAYLOAD));
            if (url.endsWith('/performance')) return Promise.resolve(jsonResp(fixtures.PERFORMANCE_PAYLOAD));
            if (url.endsWith('/exposures')) {
                calls++;
                return calls === 1 ? Promise.resolve(jsonResp({ detail: 'Outage' }, 503)) : secondD.promise;
            }
            return Promise.resolve(jsonResp(fixtures.RISK_PAYLOAD));
        }
    });
    await h.flush(6);
    await h.sandbox.loadExposureMap();
    await h.flush(6);
    assert.ok(h.getEl('exposure-status').textContent.includes('unavailable'));
    assert.strictEqual(h.getEl('exposure-retry-btn').hidden, false);

    // Retry clears stale error copy while in flight
    h.sandbox.retryExposureMap();
    assert.ok(!h.getEl('exposure-status').textContent.includes('unavailable'), 'stale error text should clear while retrying');
    assert.ok(h.getEl('exposure-status').textContent.includes('Retrying'));

    secondD.resolve(jsonResp(fixtures.EXPOSURES_PAYLOAD));
    await h.flush(10);
    assert.strictEqual(h.getEl('exposure-sector-coverage').textContent, '100.0%');
    assert.strictEqual(h.getEl('exposure-retry-btn').hidden, true);
});

addTest('decisions_partial_failure_keeps_journal_and_allows_retry', async () => {
    let txCalls = 0;
    const h = createHarness(html, {
        fetchImpl: async url => {
            if (url.endsWith('/fundamental')) return jsonResp(fixtures.CORE_PAYLOAD);
            if (url.endsWith('/performance')) return jsonResp(fixtures.PERFORMANCE_PAYLOAD);
            if (url.includes('/journal')) return jsonResp(fixtures.JOURNAL_PAYLOAD);
            if (url.endsWith('/transactions')) {
                txCalls++;
                return txCalls === 1 ? jsonResp({ detail: 'Down' }, 503) : jsonResp(fixtures.TRANSACTIONS_PAYLOAD);
            }
            throw new Error(`Unexpected ${url}`);
        }
    });
    await h.flush(10);
    assert.strictEqual(h.fetchCalls.filter(c => c.url.includes('/journal')).length, 0, 'journal must not load eagerly');

    await h.sandbox.loadInvestmentDecisions();
    await h.flush(6);
    assert.ok(h.getEl('journal-list').innerHTML.includes('Synthetic quarterly review note'));
    assert.strictEqual(h.getEl('decisions-retry-btn').hidden, false);

    await h.sandbox.retryInvestmentDecisions();
    await h.flush(6);
    assert.strictEqual(h.fetchCalls.filter(c => c.url.includes('/journal')).length, 1, 'already-loaded journal must not refetch');
    assert.strictEqual(h.fetchCalls.filter(c => c.url.endsWith('/transactions')).length, 2);
    assert.strictEqual(h.getEl('decisions-retry-btn').hidden, true);
});

addTest('pending_member_session_hides_guest_watchlist', async () => {
    const h = createHarness(html, {
        members: {
            hasStoredSession: () => true,
            session: null,
            readWatchlist: () => ['GUESTCO']
        },
        fetchImpl: () => deferred().promise
    });
    h.sandbox.renderPortfolioWatchlist();
    assert.strictEqual(h.getEl('portfolio-watchlist-ribbon').classList.contains('hidden'), true);
    assert.strictEqual(h.getEl('portfolio-watchlist').innerHTML, '');
});

(async () => {
    let passed = 0;
    let failed = 0;
    for (const t of tests) {
        try {
            await t.fn();
            passed++;
            console.log(`  [PASS] ${t.name}`);
        } catch (err) {
            failed++;
            console.log(`  [FAIL] ${t.name}: ${err.message}`);
        }
    }
    console.log(`SW-37 Logic Suite (${BASELINE_MODE ? 'baseline' : 'verify'}): ${passed}/${tests.length} PASS, ${failed} FAIL`);
    if (!BASELINE_MODE && failed > 0) process.exit(1);
})();
