// Dedicated SW-23 Node regression suite for confirmed-only SethiStock history writes.
// Evaluates sethiway-history.js and index.html's Continue validator directly in Node VM
// with a deterministic UTC clock and synthetic local state only (zero network calls).
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../..');
const historySource = fs.readFileSync(path.join(root, 'sethiway-history.js'), 'utf8');
const indexSource = fs.readFileSync(path.join(root, 'index.html'), 'utf8');

const STORAGE_KEY = 'sethiwayLastDestination';
const T_AAPL_READY = Date.parse('2026-12-15T18:01:00.000Z');
const T_RETURN_DAY6 = Date.parse('2026-12-20T18:00:00.000Z');
const T_MSFT_READY = Date.parse('2026-12-20T18:05:00.000Z');
const T_GOOGL_READY = Date.parse('2026-12-20T18:07:00.000Z');

const validatorMatch = indexSource.match(/function getLastSethiwayDestination\(\) \{[\s\S]*?\n    \}/);
assert.ok(validatorMatch, 'index.html must define getLastSethiwayDestination()');

function readContinueDestination(rawStorageValue, nowMs) {
    const context = {
        Date: { now: () => nowMs },
        Number,
        String,
        JSON,
        localStorage: {
            getItem(key) {
                return key === STORAGE_KEY ? rawStorageValue : null;
            }
        }
    };
    vm.runInNewContext(`${validatorMatch[0]}\nresult = getLastSethiwayDestination();`, context);
    return context.result ? { href: context.result.href, label: context.result.label } : null;
}

function createHarness({
    pathname = '/sethistock.html',
    search = '?ticker=FAILCO',
    hash = '#comparisons',
    storageMode = 'ok',
    replaceStateMode = 'ok',
    initialStore = {},
    nowMs = T_RETURN_DAY6,
    windowSequence = undefined
} = {}) {
    let clock = nowMs;
    const store = new Map(Object.entries(initialStore));
    const listeners = new Map();
    const replaceCalls = [];
    const setCalls = [];
    const fetchCalls = [];
    const location = { pathname, search, hash };

    const historyObj = replaceStateMode === 'missing'
        ? undefined
        : {
            state: { source: 'sw23' },
            replaceState(state, _title, url) {
                replaceCalls.push({ state, url });
                if (replaceStateMode === 'throw') {
                    throw new Error('SecurityError: replaceState blocked');
                }
                const parsed = new URL(url, 'http://127.0.0.1:8000');
                location.pathname = parsed.pathname;
                location.search = parsed.search;
                location.hash = parsed.hash;
            }
        };

    const windowObj = {
        location,
        addEventListener(type, fn) {
            if (!listeners.has(type)) listeners.set(type, []);
            listeners.get(type).push(fn);
        },
        dispatchEvent(event) {
            for (const fn of listeners.get(event.type) || []) fn(event);
        },
        fetch(...args) {
            fetchCalls.push(args);
            return Promise.reject(new Error('Unexpected fetch during SW-23 test'));
        }
    };

    if (replaceStateMode === 'getter-throw') {
        Object.defineProperty(windowObj, 'history', {
            get() { throw new Error('SecurityError: history getter blocked'); }
        });
    } else if (historyObj !== undefined) {
        windowObj.history = historyObj;
    }

    if (windowSequence !== undefined) {
        windowObj.__sethiStockAnalysisSequence = windowSequence;
    }

    const storageObj = {
        getItem(key) {
            if (storageMode === 'throw') throw new Error('SecurityError: localStorage blocked');
            return store.has(key) ? store.get(key) : null;
        },
        setItem(key, value) {
            setCalls.push({ key: String(key), value: String(value) });
            if (storageMode === 'throw') throw new Error('QuotaExceededError: localStorage unavailable');
            store.set(String(key), String(value));
        },
        removeItem(key) {
            if (storageMode === 'throw') throw new Error('SecurityError: localStorage blocked');
            store.delete(key);
        }
    };

    const context = {
        window: windowObj,
        document: {
            querySelector() { return { addEventListener() {} }; },
            createElement() { return { dataset: {}, addEventListener() {} }; },
            body: { appendChild() {} },
            getElementById() { return { value: 'FAILCO' }; }
        },
        URLSearchParams,
        URL,
        Set,
        Date: { now: () => clock },
        AbortController,
        Promise,
        console,
        setTimeout,
        clearTimeout
    };

    if (storageMode === 'getter-throw') {
        Object.defineProperty(context, 'localStorage', {
            get() { throw new Error('SecurityError: localStorage getter blocked'); }
        });
    } else if (storageMode !== 'missing') {
        context.localStorage = storageObj;
    }

    vm.runInNewContext(historySource, context, { filename: 'sethiway-history.js' });

    return {
        window: windowObj,
        location,
        store,
        replaceCalls,
        setCalls,
        fetchCalls,
        setClock(ms) { clock = ms; },
        getRaw: () => store.get(STORAGE_KEY) ?? null,
        getSaved() {
            const raw = store.get(STORAGE_KEY) ?? null;
            return raw ? JSON.parse(raw) : null;
        },
        emitStart(ticker, sequence) {
            if (Number.isInteger(sequence) && sequence > 0) windowObj.__sethiStockAnalysisSequence = sequence;
            windowObj.dispatchEvent({ type: 'sethistock:analysis-start', detail: { ticker, sequence } });
        },
        emitReady(ticker, sequence) {
            windowObj.dispatchEvent({ type: 'sethistock:analysis-ready', detail: { ticker, sequence } });
        },
        emitEvent(type, detail) {
            windowObj.dispatchEvent({ type, detail });
        }
    };
}

const AAPL_SEED_OBJ = {
    href: 'sethistock.html?ticker=AAPL&source=card#valuation',
    label: 'SethiStock · AAPL · Valuations',
    updatedAt: T_AAPL_READY
};
const AAPL_SEED_RAW = JSON.stringify(AAPL_SEED_OBJ);

// 1. AAPL saved -> failing FAILCO direct URL -> hashchange -> popstate -> refresh preserves exact seed.
{
    const h = createHarness({
        search: '?ticker=FAILCO',
        hash: '#comparisons',
        nowMs: T_RETURN_DAY6,
        initialStore: { [STORAGE_KEY]: AAPL_SEED_RAW }
    });
    assert.equal(h.setCalls.length, 0, 'Must not write on FAILCO load');
    assert.equal(h.getRaw(), AAPL_SEED_RAW);

    h.emitStart('FAILCO', 1);
    h.emitEvent('sethistock:snapshot-ready', { ticker: 'FAILCO', sequence: 1 });
    h.emitEvent('sethistock:quote-ready', { ticker: 'FAILCO', sequence: 1 });
    h.emitEvent('sethistock:analysis-partial', { ticker: 'FAILCO', sequence: 1, reason: 'timeout' });
    h.location.hash = '#key-metrics';
    h.window.dispatchEvent({ type: 'hashchange' });
    h.location.hash = '#extra';
    h.window.dispatchEvent({ type: 'popstate' });
    assert.equal(h.setCalls.length, 0, 'Must not write on failed events, hashchange or popstate');
    assert.equal(h.getRaw(), AAPL_SEED_RAW);

    const refreshed = createHarness({
        search: '?ticker=FAILCO',
        hash: '#extra',
        nowMs: T_RETURN_DAY6 + 1000,
        initialStore: Object.fromEntries(h.store.entries())
    });
    assert.equal(refreshed.setCalls.length, 0, 'Must not write on FAILCO refresh');
    assert.equal(refreshed.getRaw(), AAPL_SEED_RAW);
    assert.deepEqual(readContinueDestination(refreshed.getRaw(), T_RETURN_DAY6 + 1000), {
        href: AAPL_SEED_OBJ.href,
        label: AAPL_SEED_OBJ.label
    });
    assert.equal(refreshed.fetchCalls.length, 0);
}

// 2. Return visit to saved AAPL URL with failed live analysis preserves original updatedAt (SW-19 M-L2).
{
    const h = createHarness({
        search: '?ticker=AAPL&source=card',
        hash: '#valuation',
        nowMs: T_RETURN_DAY6,
        initialStore: { [STORAGE_KEY]: AAPL_SEED_RAW }
    });
    assert.equal(h.setCalls.length, 0);
    assert.equal(h.getSaved().updatedAt, T_AAPL_READY);

    h.emitStart('AAPL', 1);
    h.emitEvent('sethistock:snapshot-ready', { ticker: 'AAPL', sequence: 1 });
    h.emitEvent('sethistock:analysis-partial', { ticker: 'AAPL', sequence: 1, reason: 'timeout' });
    h.location.hash = '#key-metrics';
    h.window.dispatchEvent({ type: 'hashchange' });
    assert.equal(h.setCalls.length, 0);
    assert.equal(h.getRaw(), AAPL_SEED_RAW);

    // Once analysis actually succeeds, updatedAt updates to the confirmed analysis time.
    h.location.hash = '#valuation';
    h.setClock(T_MSFT_READY);
    h.emitReady('AAPL', 1);
    assert.equal(h.setCalls.length, 1);
    assert.equal(h.getSaved().updatedAt, T_MSFT_READY);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL&source=card#valuation');
}

// 3. First failed visit creates no stock shortcut (SW-19 M-L5), including bare sethistock.html#hash.
{
    const h = createHarness({ search: '?ticker=FAILCO', hash: '#valuation', nowMs: T_RETURN_DAY6 });
    h.emitStart('FAILCO', 1);
    h.emitEvent('sethistock:snapshot-ready', { ticker: 'FAILCO', sequence: 1 });
    h.emitEvent('sethistock:analysis-partial', { ticker: 'FAILCO', sequence: 1, reason: 'error' });
    h.location.hash = '#comparisons';
    h.window.dispatchEvent({ type: 'hashchange' });
    h.window.dispatchEvent({ type: 'popstate' });
    assert.equal(h.store.size, 0);
    assert.equal(h.setCalls.length, 0);
    assert.equal(readContinueDestination(h.getRaw(), T_RETURN_DAY6), null);

    const refreshed = createHarness({ search: '?ticker=FAILCO', hash: '#comparisons', nowMs: T_RETURN_DAY6 + 1000 });
    assert.equal(refreshed.store.size, 0);
    assert.equal(refreshed.setCalls.length, 0);

    const bare = createHarness({ search: '', hash: '#comparisons', nowMs: T_RETURN_DAY6 });
    bare.location.hash = '#key-metrics';
    bare.window.dispatchEvent({ type: 'hashchange' });
    bare.window.dispatchEvent({ type: 'popstate' });
    assert.equal(bare.store.size, 0);
    assert.equal(bare.setCalls.length, 0);
}

// 4. Subsequent successful MSFT after failed FAILCO stores exact fragment, query params and visit time.
{
    for (const seed of [{}, { [STORAGE_KEY]: AAPL_SEED_RAW }]) {
        const h = createHarness({
            search: '?ticker=FAILCO&source=card',
            hash: '#comparisons',
            nowMs: T_RETURN_DAY6,
            initialStore: seed
        });
        h.emitStart('FAILCO', 1);
        h.location.hash = '#key-metrics';
        h.window.dispatchEvent({ type: 'hashchange' });
        assert.equal(h.setCalls.length, 0);

        h.setClock(T_MSFT_READY);
        h.emitStart('MSFT', 2);
        assert.equal(h.setCalls.length, 0, 'analysis-start for MSFT must not write yet');
        h.emitReady('MSFT', 2);
        assert.equal(h.setCalls.length, 1);
        assert.deepEqual(h.getSaved(), {
            href: 'sethistock.html?ticker=MSFT&source=card#key-metrics',
            label: 'SethiStock · MSFT · Key Metrics',
            updatedAt: T_MSFT_READY
        });
        assert.equal(h.location.search, '?ticker=MSFT&source=card');
        assert.equal(h.location.hash, '#key-metrics');
        assert.deepEqual(readContinueDestination(h.getRaw(), T_MSFT_READY + 60_000), {
            href: 'sethistock.html?ticker=MSFT&source=card#key-metrics',
            label: 'SethiStock · MSFT · Key Metrics'
        });

        // After MSFT is confirmed, fragment changes preserve MSFT and update fragment + time.
        h.setClock(T_MSFT_READY + 30_000);
        h.location.hash = '#extra';
        h.window.dispatchEvent({ type: 'hashchange' });
        assert.deepEqual(h.getSaved(), {
            href: 'sethistock.html?ticker=MSFT&source=card#extra',
            label: 'SethiStock · MSFT · Extra',
            updatedAt: T_MSFT_READY + 30_000
        });
        assert.deepEqual([...h.store.keys()], [STORAGE_KEY]);
    }
}

// 5. Late older results (both before and after confirmation) and malformed events are ignored.
{
    const h = createHarness({
        search: '?ticker=FAILCO',
        hash: '#valuation',
        nowMs: T_RETURN_DAY6,
        initialStore: { [STORAGE_KEY]: AAPL_SEED_RAW }
    });
    h.emitStart('MSFT', 1);
    h.emitStart('FAILCO', 2);
    h.emitReady('MSFT', 1); // stale while FAILCO seq 2 is latest
    assert.equal(h.setCalls.length, 0);
    assert.equal(h.getRaw(), AAPL_SEED_RAW);

    h.emitStart('NVDA', 3);
    h.emitStart('GOOGL', 4);
    h.setClock(T_GOOGL_READY);
    h.emitReady('GOOGL', 4);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=GOOGL#valuation');
    assert.equal(h.getSaved().updatedAt, T_GOOGL_READY);

    h.setClock(T_GOOGL_READY + 60_000);
    h.emitReady('NVDA', 3);
    h.emitReady('MSFT', 4);
    h.emitReady('NVDA');
    h.emitReady('NVDA', 0);
    h.emitReady('NVDA', -2);
    h.emitReady('NVDA', true);
    h.emitReady('NVDA', 'seq');
    h.emitStart('bad input!', 5);
    h.emitReady('bad input!', 5);
    h.window.__sethiStockAnalysisSequence = 7;
    h.emitReady('TSLA', 6);
    assert.deepEqual(h.getSaved(), {
        href: 'sethistock.html?ticker=GOOGL#valuation',
        label: 'SethiStock · GOOGL · Valuations',
        updatedAt: T_GOOGL_READY
    });
}

// 6. Blocked localStorage and blocked history.replaceState fail safely with no premature writes.
{
    for (const storageMode of ['throw', 'getter-throw', 'missing']) {
        const h = createHarness({
            search: '?ticker=FAILCO',
            hash: '#comparisons',
            storageMode,
            nowMs: T_RETURN_DAY6
        });
        h.emitStart('FAILCO', 1);
        h.location.hash = '#key-metrics';
        h.window.dispatchEvent({ type: 'hashchange' });
        assert.equal(h.location.search, '?ticker=FAILCO');
        h.setClock(T_MSFT_READY);
        h.emitStart('MSFT', 2);
        h.emitReady('MSFT', 2);
        assert.equal(h.location.search, '?ticker=MSFT');
        assert.equal(h.location.hash, '#key-metrics');
    }

    for (const replaceStateMode of ['throw', 'getter-throw', 'missing']) {
        const h = createHarness({
            search: '?ticker=FAILCO',
            hash: '#comparisons',
            replaceStateMode,
            nowMs: T_RETURN_DAY6,
            initialStore: { [STORAGE_KEY]: AAPL_SEED_RAW }
        });
        h.emitStart('FAILCO', 1);
        assert.equal(h.setCalls.length, 0);
        assert.equal(h.getRaw(), AAPL_SEED_RAW);
        h.setClock(T_MSFT_READY);
        h.emitStart('MSFT', 2);
        h.emitReady('MSFT', 2);
        assert.deepEqual(h.getSaved(), {
            href: 'sethistock.html?ticker=MSFT#comparisons',
            label: 'SethiStock · MSFT · Comparisons',
            updatedAt: T_MSFT_READY
        });
    }
}

// 7. Other SethiWay tools keep immediate save behaviour; non-tool pages write nothing.
{
    const tools = [
        { pathname: '/sethimacro.html', search: '?rawFlag', hash: '#inflation-rates', label: 'SethiMacro · Inflation & Rates', nextHash: '#currencies', nextLabel: 'SethiMacro · Currencies' },
        { pathname: '/sethiportfolio.html', search: '', hash: '#exposure', label: 'SethiPortfolio · Exposure Map', nextHash: '#risk', nextLabel: 'SethiPortfolio · Portfolio Risk' },
        { pathname: '/sethiquant.html', search: '', hash: '#section-var', label: 'SethiQuant · Market Risk Lab', nextHash: '#section-options', nextLabel: 'SethiQuant · Options & Greeks' }
    ];
    for (const t of tools) {
        const h = createHarness({ pathname: t.pathname, search: t.search, hash: t.hash, nowMs: T_RETURN_DAY6 });
        const file = t.pathname.slice(1);
        assert.deepEqual(h.getSaved(), {
            href: `${file}${t.search}${t.hash}`,
            label: t.label,
            updatedAt: T_RETURN_DAY6
        });
        h.setClock(T_MSFT_READY);
        h.location.hash = t.nextHash;
        h.window.dispatchEvent({ type: 'hashchange' });
        assert.deepEqual(h.getSaved(), {
            href: `${file}${t.search}${t.nextHash}`,
            label: t.nextLabel,
            updatedAt: T_MSFT_READY
        });
        h.emitReady('AAPL', 1);
        assert.equal(h.getSaved().href, `${file}${t.search}${t.nextHash}`);
        assert.equal(h.replaceCalls.length, 0);
    }

    const indexHarness = createHarness({ pathname: '/index.html', search: '', hash: '#hub', nowMs: T_RETURN_DAY6 });
    assert.equal(indexHarness.store.size, 0);
    assert.equal(indexHarness.setCalls.length, 0);
}

console.log('SW-23 Node confirmed resume checks passed (7 suites).');
