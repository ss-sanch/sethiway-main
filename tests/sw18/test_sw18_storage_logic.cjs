#!/usr/bin/env node
/**
 * SW-18 Node VM Logic Tests: SethiStock visitor ID storage guards.
 *
 * Extracts getSethiStockVisitorId, logSethiStockLoadTiming, and the anonymous
 * page_view telemetry setTimeout block directly from sethistock.html.
 */

'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const REPO_ROOT = path.resolve(__dirname, '..', '..');
const HTML_PATH = path.join(REPO_ROOT, 'sethistock.html');
const html = fs.readFileSync(HTML_PATH, 'utf8');

function extractBetween(source, startMarker, endMarker, label) {
    const start = source.indexOf(startMarker);
    assert.notEqual(start, -1, `Could not find start marker for ${label}`);
    const end = source.indexOf(endMarker, start);
    assert.notEqual(end, -1, `Could not find end marker for ${label}`);
    return source.slice(start, end);
}

const visitorSection = extractBetween(
    html,
    'function getSethiStockVisitorId()',
    'function normaliseChartData(',
    'getSethiStockVisitorId / logSethiStockLoadTiming'
);

const pageViewSection = extractBetween(
    html,
    '// TELEMETRY: ANONYMOUS VISITOR TRACKING',
    '</script>',
    'page_view telemetry block'
);

function createMemoryStorage(initial = {}, opts = {}) {
    const map = new Map(Object.entries(initial));
    const stats = { getCalls: [], setCalls: [], removeCalls: [] };
    return {
        stats,
        map,
        api: {
            getItem(key) {
                stats.getCalls.push(key);
                if (opts.getError) throw opts.getError;
                return map.has(key) ? map.get(key) : null;
            },
            setItem(key, value) {
                stats.setCalls.push([key, String(value)]);
                if (opts.setError) throw opts.setError;
                map.set(key, String(value));
            },
            removeItem(key) {
                stats.removeCalls.push(key);
                map.delete(key);
            },
            clear() {
                map.clear();
            },
        },
    };
}

function makeHarness(options = {}) {
    const fetches = [];
    const timeouts = [];
    const session = createMemoryStorage();
    let cookieWrites = 0;
    let indexedDbAccesses = 0;
    let uuidCount = 0;

    const document = {
        get cookie() {
            return '';
        },
        set cookie(_value) {
            cookieWrites += 1;
        },
    };

    const windowObj = {
        document,
        sessionStorage: session.api,
        get indexedDB() {
            indexedDbAccesses += 1;
            return {};
        },
    };

    if (options.localStorageGetter) {
        Object.defineProperty(windowObj, 'localStorage', {
            configurable: true,
            get: options.localStorageGetter,
        });
    } else if (Object.prototype.hasOwnProperty.call(options, 'localStorage')) {
        Object.defineProperty(windowObj, 'localStorage', {
            configurable: true,
            value: options.localStorage,
        });
    }

    const cryptoObj = options.noCrypto
        ? undefined
        : {
              randomUUID: options.noRandomUuid
                  ? undefined
                  : () => `uuid-fixture-${++uuidCount}`,
          };

    const sandbox = {
        window: windowObj,
        document,
        sessionStorage: session.api,
        API_URL: 'https://sethistock-api.onrender.com',
        crypto: cryptoObj,
        Date,
        Math,
        JSON,
        Promise,
        setTimeout(fn, ms) {
            timeouts.push({ fn, ms });
            return timeouts.length;
        },
        fetch(url, init) {
            fetches.push({
                url,
                method: init?.method || 'GET',
                body: init?.body ? JSON.parse(init.body) : null,
                keepalive: Boolean(init?.keepalive),
            });
            return Promise.resolve({ ok: true, status: 200 });
        },
    };

    if (options.localStorageGetter) {
        Object.defineProperty(sandbox, 'localStorage', {
            configurable: true,
            get: options.localStorageGetter,
        });
    } else if (Object.prototype.hasOwnProperty.call(options, 'localStorage')) {
        Object.defineProperty(sandbox, 'localStorage', {
            configurable: true,
            value: options.localStorage,
        });
    }

    vm.createContext(sandbox);
    vm.runInContext(`${visitorSection}\n${pageViewSection}`, sandbox, {
        filename: 'sethistock.html',
    });

    return {
        sandbox,
        fetches,
        timeouts,
        session,
        get cookieWrites() {
            return cookieWrites;
        },
        get indexedDbAccesses() {
            return indexedDbAccesses;
        },
    };
}

function makeDomError(name, message) {
    const err = new Error(message);
    err.name = name;
    return err;
}

const results = [];
function runCase(name, fn) {
    fn();
    results.push(name);
}

runCase('normal empty localStorage persists one visitor ID and sends both telemetry events', () => {
    const ls = createMemoryStorage();
    const h = makeHarness({ localStorage: ls.api });

    const id1 = h.sandbox.getSethiStockVisitorId();
    const id2 = h.sandbox.getSethiStockVisitorId();
    assert.equal(id1, 'uuid-fixture-1');
    assert.equal(id2, 'uuid-fixture-1');
    assert.equal(ls.map.get('sethiway_visitor_id'), 'uuid-fixture-1');
    assert.equal(ls.stats.setCalls.length, 1);

    h.sandbox.logSethiStockLoadTiming({ ticker: 'MSFT', status: 'ok' });
    assert.equal(h.timeouts.length, 1);
    h.timeouts[0].fn();

    assert.equal(h.fetches.length, 2);
    assert.equal(h.fetches[0].url, 'https://sethistock-api.onrender.com/api/telemetry/sethistock-load');
    assert.equal(h.fetches[0].body.visitor_id, 'uuid-fixture-1');
    assert.equal(h.fetches[0].body.ticker, 'MSFT');
    assert.equal(h.fetches[1].url, 'https://sethistock-api.onrender.com/api/telemetry/log');
    assert.equal(h.fetches[1].body.visitor_id, 'uuid-fixture-1');
    assert.equal(h.fetches[1].body.action, 'page_view');
    assert.equal(h.session.stats.setCalls.length, 0);
    assert.equal(h.cookieWrites, 0);
    assert.equal(h.indexedDbAccesses, 0);
});

runCase('normal pre-seeded localStorage reuses existing visitor ID without writing', () => {
    const ls = createMemoryStorage({ sethiway_visitor_id: 'seeded-visitor-abc' });
    const h = makeHarness({ localStorage: ls.api });

    assert.equal(h.sandbox.getSethiStockVisitorId(), 'seeded-visitor-abc');
    h.sandbox.logSethiStockLoadTiming({ ticker: 'AAPL', status: 'ok' });
    h.timeouts[0].fn();

    assert.equal(ls.stats.setCalls.length, 0);
    assert.equal(h.fetches.length, 2);
    assert.equal(h.fetches[0].body.visitor_id, 'seeded-visitor-abc');
    assert.equal(h.fetches[1].body.visitor_id, 'seeded-visitor-abc');
});

runCase('localStorage getter throwing SecurityError skips tracking without fallback persistence', () => {
    const h = makeHarness({
        localStorageGetter() {
            throw makeDomError('SecurityError', 'Access is denied for this document.');
        },
    });

    assert.equal(h.sandbox.getSethiStockVisitorId(), null);
    h.sandbox.logSethiStockLoadTiming({ ticker: 'MSFT', status: 'ok' });
    h.sandbox.logSethiStockLoadTiming({ ticker: 'AAPL', status: 'ok' });
    h.timeouts[0].fn();

    assert.equal(h.fetches.length, 0);
    assert.equal(h.session.stats.setCalls.length, 0);
    assert.equal(h.cookieWrites, 0);
    assert.equal(h.indexedDbAccesses, 0);
});

runCase('null or incomplete localStorage skips tracking safely', () => {
    for (const candidate of [null, undefined, {}, { getItem: () => null }]) {
        const h = makeHarness({ localStorage: candidate });
        assert.equal(h.sandbox.getSethiStockVisitorId(), null);
        h.sandbox.logSethiStockLoadTiming({ ticker: 'MSFT', status: 'ok' });
        h.timeouts[0].fn();
        assert.equal(h.fetches.length, 0);
        assert.equal(h.session.stats.setCalls.length, 0);
        assert.equal(h.cookieWrites, 0);
        assert.equal(h.indexedDbAccesses, 0);
    }
});

runCase('blocked getItem skips setItem and tracking without fallback persistence', () => {
    const ls = createMemoryStorage({}, {
        getError: makeDomError('SecurityError', 'getItem denied'),
    });
    const h = makeHarness({ localStorage: ls.api });

    assert.equal(h.sandbox.getSethiStockVisitorId(), null);
    h.sandbox.logSethiStockLoadTiming({ ticker: 'MSFT', status: 'ok' });
    h.sandbox.logSethiStockLoadTiming({ ticker: 'AAPL', status: 'ok' });
    h.timeouts[0].fn();

    assert.equal(ls.stats.setCalls.length, 0);
    assert.equal(ls.map.size, 0);
    assert.equal(h.fetches.length, 0);
    assert.equal(h.session.stats.setCalls.length, 0);
    assert.equal(h.cookieWrites, 0);
    assert.equal(h.indexedDbAccesses, 0);
});

runCase('blocked setItem on empty storage skips tracking without in-memory caching', () => {
    for (const errorName of ['SecurityError', 'QuotaExceededError']) {
        const ls = createMemoryStorage({}, {
            setError: makeDomError(errorName, `${errorName} on setItem`),
        });
        const h = makeHarness({ localStorage: ls.api });

        assert.equal(h.sandbox.getSethiStockVisitorId(), null);
        assert.equal(h.sandbox.getSethiStockVisitorId(), null);
        h.sandbox.logSethiStockLoadTiming({ ticker: 'MSFT', status: 'ok' });
        h.sandbox.logSethiStockLoadTiming({ ticker: 'AAPL', status: 'ok' });
        h.timeouts[0].fn();

        assert.equal(ls.map.size, 0);
        assert.equal(h.fetches.length, 0);
        assert.equal(h.session.stats.setCalls.length, 0);
        assert.equal(h.cookieWrites, 0);
        assert.equal(h.indexedDbAccesses, 0);
    }
});

runCase('blocked reads and writes together emit zero throws and zero telemetry fetches', () => {
    const ls = createMemoryStorage({}, {
        getError: makeDomError('SecurityError', 'getItem denied'),
        setError: makeDomError('SecurityError', 'setItem denied'),
    });
    const h = makeHarness({ localStorage: ls.api });

    assert.equal(h.sandbox.getSethiStockVisitorId(), null);
    h.sandbox.logSethiStockLoadTiming({ ticker: 'MSFT', status: 'ok' });
    h.sandbox.logSethiStockLoadTiming({ ticker: 'AAPL', status: 'ok' });
    h.timeouts[0].fn();

    assert.equal(ls.stats.setCalls.length, 0);
    assert.equal(h.fetches.length, 0);
    assert.equal(h.session.stats.setCalls.length, 0);
    assert.equal(h.cookieWrites, 0);
    assert.equal(h.indexedDbAccesses, 0);
});

runCase('existing visitor ID still works when writes are denied', () => {
    const ls = createMemoryStorage(
        { sethiway_visitor_id: 'existing-id-ro' },
        { setError: makeDomError('QuotaExceededError', 'storage full') }
    );
    const h = makeHarness({ localStorage: ls.api });

    assert.equal(h.sandbox.getSethiStockVisitorId(), 'existing-id-ro');
    h.sandbox.logSethiStockLoadTiming({ ticker: 'MSFT', status: 'ok' });
    h.timeouts[0].fn();

    assert.equal(ls.stats.setCalls.length, 0);
    assert.equal(h.fetches.length, 2);
    assert.equal(h.fetches[0].body.visitor_id, 'existing-id-ro');
    assert.equal(h.fetches[1].body.visitor_id, 'existing-id-ro');
});

runCase('missing crypto or randomUUID falls back safely when localStorage is writable', () => {
    for (const opts of [{ noCrypto: true }, { noRandomUuid: true }]) {
        const ls = createMemoryStorage();
        const h = makeHarness({ localStorage: ls.api, ...opts });

        const id = h.sandbox.getSethiStockVisitorId();
        assert.match(id, /^visitor-\d+-[a-z0-9]+$/);
        h.sandbox.logSethiStockLoadTiming({ ticker: 'MSFT', status: 'ok' });
        h.timeouts[0].fn();

        assert.equal(ls.map.get('sethiway_visitor_id'), id);
        assert.equal(h.fetches.length, 2);
        assert.equal(h.fetches[0].body.visitor_id, id);
        assert.equal(h.fetches[1].body.visitor_id, id);
    }
});

runCase('sethistock.html has no other direct localStorage visitor accesses outside helper', () => {
    const directMatches = html.match(/localStorage\.(getItem|setItem|removeItem|clear)\s*\(/g) || [];
    const storageMatches = visitorSection.match(/storage\.(getItem|setItem)\s*\(/g) || [];
    const pageViewDirect = pageViewSection.match(/localStorage\./g) || [];
    assert.equal(directMatches.length, 0, `Unexpected direct localStorage calls: ${directMatches.join(', ')}`);
    assert.equal(pageViewDirect.length, 0, 'page_view telemetry should reuse getSethiStockVisitorId()');
    assert.ok(storageMatches.length >= 2, 'Expected guarded storage.getItem and storage.setItem in helper');
});

console.log(`SW-18 Node visitor ID storage logic checks passed (${results.length} cases).`);
for (const name of results) {
    console.log(`  PASS: ${name}`);
}
