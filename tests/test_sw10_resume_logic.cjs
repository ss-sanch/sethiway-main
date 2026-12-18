// Dedicated SW-10 regression checks for sethiway-history.js destination persistence.
// Evaluates sethiway-history.js and index.html's Continue validator directly in Node VM
// with synthetic local state only (no browser or network calls).
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const historySource = fs.readFileSync(path.join(root, 'sethiway-history.js'), 'utf8');
const indexSource = fs.readFileSync(path.join(root, 'index.html'), 'utf8');

// Extract index.html's exact Continue validator regex/function to assert format compatibility.
const validatorMatch = indexSource.match(/function getLastSethiwayDestination\(\) \{[\s\S]*?\n    \}/);
assert.ok(validatorMatch, 'index.html must define getLastSethiwayDestination()');

function readContinueDestination(rawStorageValue) {
    const context = {
        Date,
        Number,
        String,
        JSON,
        localStorage: {
            getItem(key) {
                return key === 'sethiwayLastDestination' ? rawStorageValue : null;
            }
        }
    };
    vm.runInNewContext(`${validatorMatch[0]}\nresult = getLastSethiwayDestination();`, context);
    return context.result ? { href: context.result.href, label: context.result.label } : null;
}

function createHarness({
    pathname = '/sethistock.html',
    search = '?ticker=MSFT',
    hash = '#valuation',
    storageMode = 'ok',
    replaceStateMode = 'ok',
    initialStore = {},
    windowSequence = undefined
} = {}) {
    const store = new Map(Object.entries(initialStore));
    const listeners = new Map();
    const replaceCalls = [];
    const fetchCalls = [];
    let nowMs = 1_797_624_000_000;

    const location = {
        pathname,
        search,
        hash
    };

    const historyObj = replaceStateMode === 'missing'
        ? undefined
        : {
            state: { existing: true },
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
            const handlers = listeners.get(event.type) || [];
            for (const fn of handlers) fn(event);
        },
        fetch(...args) {
            fetchCalls.push(args);
            return Promise.reject(new Error('Unexpected fetch during history test'));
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
            if (storageMode === 'throw') throw new Error('QuotaExceededError: localStorage unavailable');
            store.set(String(key), String(value));
        },
        removeItem(key) {
            if (storageMode === 'throw') throw new Error('SecurityError: localStorage blocked');
            store.delete(key);
        }
    };

    const document = {
        querySelector() {
            return { addEventListener() {} };
        },
        createElement() {
            return { dataset: {}, addEventListener() {} };
        },
        body: { appendChild() {} },
        getElementById() {
            return { value: 'DO_NOT_SAVE_TYPED_TEXT' };
        }
    };

    const context = {
        window: windowObj,
        document,
        URLSearchParams,
        URL,
        Set,
        Date: { now: () => ++nowMs },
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

    const getSaved = () => {
        const raw = store.get('sethiwayLastDestination') ?? null;
        return raw ? JSON.parse(raw) : null;
    };

    return {
        window: windowObj,
        location,
        store,
        replaceCalls,
        fetchCalls,
        getSaved,
        getRaw: () => store.get('sethiwayLastDestination') ?? null,
        emitStart(ticker, sequence) {
            if (Number.isInteger(sequence) && sequence > 0) windowObj.__sethiStockAnalysisSequence = sequence;
            windowObj.dispatchEvent({ type: 'sethistock:analysis-start', detail: { ticker, sequence } });
        },
        emitReady(ticker, sequence) {
            windowObj.dispatchEvent({ type: 'sethistock:analysis-ready', detail: { ticker, sequence } });
        }
    };
}

// 1. Successful switch from MSFT to AAPL preserves fragment, extra query params, format and Continue compatibility.
{
    const h = createHarness({ search: '?ticker=MSFT&source=card', hash: '#valuation' });
    assert.deepEqual([...h.store.keys()], ['sethiwayLastDestination'], 'No extra tracking keys allowed');
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=MSFT&source=card#valuation');
    assert.equal(h.getSaved().label, 'SethiStock · MSFT · Valuations');

    h.emitStart('MSFT', 1);
    h.emitReady('MSFT', 1);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=MSFT&source=card#valuation');
    assert.equal(h.replaceCalls.length, 0, 'No redundant replaceState when URL already matches');

    h.emitStart('AAPL', 2);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=MSFT&source=card#valuation', 'analysis-start must not save before success');

    h.emitReady('AAPL', 2);
    const saved = h.getSaved();
    assert.deepEqual(Object.keys(saved).sort(), ['href', 'label', 'updatedAt']);
    assert.equal(saved.href, 'sethistock.html?ticker=AAPL&source=card#valuation');
    assert.equal(saved.label, 'SethiStock · AAPL · Valuations');
    assert.equal(typeof saved.updatedAt, 'number');
    assert.equal(h.location.search, '?ticker=AAPL&source=card');
    assert.equal(h.location.hash, '#valuation');
    assert.deepEqual(h.replaceCalls[0].state, { existing: true }, 'history.state must be preserved');
    assert.equal(h.replaceCalls[0].url, '/sethistock.html?ticker=AAPL&source=card#valuation');

    const continueTarget = readContinueDestination(h.getRaw());
    assert.deepEqual(continueTarget, {
        href: 'sethistock.html?ticker=AAPL&source=card#valuation',
        label: 'SethiStock · AAPL · Valuations'
    });

    // Hash change after switch must preserve AAPL (even with a HashChangeEvent arg) and update the fragment/label.
    h.location.hash = '#key-metrics';
    h.window.dispatchEvent({ type: 'hashchange' });
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL&source=card#key-metrics');
    assert.equal(h.getSaved().label, 'SethiStock · AAPL · Key Metrics');

    // Back/forward popstate preserves AAPL.
    h.location.hash = '#valuation';
    h.window.dispatchEvent({ type: 'popstate' });
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL&source=card#valuation');
    assert.equal(h.getSaved().label, 'SethiStock · AAPL · Valuations');
    assert.deepEqual([...h.store.keys()], ['sethiwayLastDestination']);
    assert.equal(h.fetchCalls.length, 0, 'History module must make zero network requests');
}

// 2. Smart-search typed text is never saved; only the resolved verified ticker is persisted.
{
    const h = createHarness({ search: '?ticker=MSFT', hash: '#comparisons' });
    h.emitStart('APPLE INC', 1);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=MSFT#comparisons');
    h.emitReady('aapl', 1);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL#comparisons');
    assert.equal(h.getSaved().label, 'SethiStock · AAPL · Comparisons');

    // Malformed / typed strings in analysis-ready must be ignored.
    h.emitStart('bad input!', 2);
    h.emitReady('bad input!', 2);
    h.emitReady('TOO_LONG_TICKER_STRING_12345', 3);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL#comparisons');
    assert.equal(h.getSaved().label, 'SethiStock · AAPL · Comparisons');
}

// 3. Special ticker characters (^GSPC, BRK.B, VOD.L) encode and reopen cleanly.
{
    const h = createHarness({ search: '', hash: '#extra' });
    assert.equal(h.getSaved().href, 'sethistock.html#extra');
    h.emitStart('brk.b', 1);
    h.emitReady('brk.b', 1);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=BRK.B#extra');
    assert.equal(h.getSaved().label, 'SethiStock · BRK.B · Extra');

    h.emitStart('^GSPC', 2);
    h.emitReady('^GSPC', 2);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=%5EGSPC#extra');
    assert.equal(h.getSaved().label, 'SethiStock · ^GSPC · Extra');
    assert.deepEqual(readContinueDestination(h.getRaw()), {
        href: 'sethistock.html?ticker=%5EGSPC#extra',
        label: 'SethiStock · ^GSPC · Extra'
    });
}

// 4. Failed search (including snapshot/quote events without analysis-ready) preserves last successful ticker.
{
    const h = createHarness({ search: '?ticker=MSFT', hash: '#valuation' });
    h.emitStart('AAPL', 1);
    h.emitReady('AAPL', 1);
    const afterAapl = h.getSaved();

    h.emitStart('FAILCO', 2);
    h.window.dispatchEvent({ type: 'sethistock:snapshot-ready', detail: { ticker: 'FAILCO', sequence: 2 } });
    h.window.dispatchEvent({ type: 'sethistock:quote-ready', detail: { ticker: 'FAILCO', sequence: 2 } });
    h.window.dispatchEvent({ type: 'sethistock:analysis-partial', detail: { ticker: 'FAILCO', sequence: 2, reason: 'timeout' } });
    assert.equal(h.getSaved().href, afterAapl.href);
    assert.equal(h.getSaved().label, afterAapl.label);
    assert.equal(h.location.search, '?ticker=AAPL');
}

// 5. Late older result is ignored both while a newer search is in flight and after it completes.
{
    const h = createHarness({ search: '?ticker=MSFT', hash: '#valuation' });
    h.emitStart('MSFT', 1);
    h.emitStart('AAPL', 2);

    // Older MSFT arrives while AAPL is still pending -> ignored.
    h.emitReady('MSFT', 1);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=MSFT#valuation');
    assert.equal(h.replaceCalls.length, 0);

    // Newer AAPL arrives -> committed.
    h.emitReady('AAPL', 2);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL#valuation');
    assert.equal(h.getSaved().label, 'SethiStock · AAPL · Valuations');

    // Late older MSFT or duplicate AAPL or unsequenced/invalid sequence events -> ignored.
    h.emitReady('MSFT', 1);
    h.emitReady('NVDA', 2);
    h.emitReady('NVDA');
    h.emitReady('NVDA', 0);
    h.emitReady('NVDA', -3);
    h.emitReady('NVDA', true);
    h.emitReady('NVDA', 'abc');
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL#valuation');
    assert.equal(h.getSaved().label, 'SethiStock · AAPL · Valuations');

    // Window sequence advancing ahead without an observed start event still blocks stale events.
    h.window.__sethiStockAnalysisSequence = 5;
    h.emitReady('TSLA', 4);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL#valuation');
    h.emitReady('GOOGL', 5);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=GOOGL#valuation');
}

// 6. Unavailable history.replaceState still preserves AAPL in localStorage across hashchange/popstate.
{
    for (const mode of ['missing', 'throw', 'getter-throw']) {
        const h = createHarness({ search: '?ticker=MSFT', hash: '#valuation', replaceStateMode: mode });
        h.emitStart('AAPL', 1);
        h.emitReady('AAPL', 1);
        assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL#valuation', `replaceState mode=${mode}`);
        assert.equal(h.getSaved().label, 'SethiStock · AAPL · Valuations', `replaceState mode=${mode}`);
        h.location.hash = '#key-metrics';
        h.window.dispatchEvent({ type: 'hashchange' });
        assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL#key-metrics', `hashchange mode=${mode}`);
        h.window.dispatchEvent({ type: 'popstate' });
        assert.equal(h.getSaved().href, 'sethistock.html?ticker=AAPL#key-metrics', `popstate mode=${mode}`);
    }
}

// 7. Unavailable localStorage fails safely with zero uncaught exceptions.
{
    for (const mode of ['throw', 'getter-throw', 'missing']) {
        const h = createHarness({ search: '?ticker=MSFT', hash: '#valuation', storageMode: mode });
        h.emitStart('AAPL', 1);
        h.emitReady('AAPL', 1);
        assert.equal(h.location.search, '?ticker=AAPL', `URL still syncs when storage=${mode}`);
        assert.equal(h.location.hash, '#valuation');
        h.location.hash = '#extra';
        h.window.dispatchEvent({ type: 'hashchange' });
    }
}

// 8. Refresh simulation: after switching MSFT -> AAPL, reloading the synced URL preserves AAPL and fragment.
{
    const h1 = createHarness({ search: '?ticker=MSFT&source=card', hash: '#valuation' });
    h1.emitStart('AAPL', 1);
    h1.emitReady('AAPL', 1);
    const reloaded = createHarness({
        pathname: h1.location.pathname,
        search: h1.location.search,
        hash: h1.location.hash,
        initialStore: Object.fromEntries(h1.store.entries())
    });
    assert.equal(reloaded.getSaved().href, 'sethistock.html?ticker=AAPL&source=card#valuation');
    assert.equal(reloaded.getSaved().label, 'SethiStock · AAPL · Valuations');
}

// 9. Non-SethiStock tools remain untouched (including raw query strings and hash labels).
{
    const h = createHarness({ pathname: '/sethimacro.html', search: '?rawFlag', hash: '#inflation-rates' });
    assert.equal(h.getSaved().href, 'sethimacro.html?rawFlag#inflation-rates');
    assert.equal(h.getSaved().label, 'SethiMacro · Inflation & Rates');
    h.emitReady('AAPL', 1);
    assert.equal(h.getSaved().href, 'sethimacro.html?rawFlag#inflation-rates');
    assert.equal(h.replaceCalls.length, 0);
}

console.log('SW-10 Node resume history logic checks passed (9 suites).');
