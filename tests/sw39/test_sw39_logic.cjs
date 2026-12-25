'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function assertArrayEqual(actual, expected) {
    assert.deepEqual(Array.from(actual), expected);
}

const ROOT = path.resolve(__dirname, '..', '..');
const WORKSPACE_JS = fs.readFileSync(path.join(ROOT, 'stock-workspace.js'), 'utf8');
const STOCK_HTML = fs.readFileSync(path.join(ROOT, 'sethistock.html'), 'utf8');

function createStorage(initial = {}, shouldThrow = false) {
    const map = new Map(Object.entries(initial));
    const assertAllowed = () => {
        if (shouldThrow) throw new Error('SecurityError: storage blocked');
    };
    return {
        getItem(k) { assertAllowed(); return map.has(k) ? map.get(k) : null; },
        setItem(k, v) { assertAllowed(); map.set(k, String(v)); },
        removeItem(k) { assertAllowed(); map.delete(k); },
        dump() { return Object.fromEntries(map.entries()); }
    };
}

function loadStartModule({ initialStorage = {}, throwStorage = false, members = null } = {}) {
    const storage = createStorage(initialStorage, throwStorage);
    const context = {
        console,
        Date,
        Math,
        Number,
        String,
        Boolean,
        Array,
        Object,
        Set,
        Map,
        JSON,
        Intl,
        URLSearchParams,
        encodeURIComponent,
        setTimeout,
        clearTimeout,
        localStorage: storage,
        module: { exports: {} },
        exports: {},
        window: {
            SethiWayMembers: members,
            addEventListener() {},
            location: { hash: '' },
            matchMedia: () => ({ matches: false })
        },
        MutationObserver: class { observe() {} },
        document: {
            readyState: 'loading',
            activeElement: null,
            querySelector: () => ({ querySelectorAll: () => [] }),
            querySelectorAll: () => [],
            getElementById: () => null,
            addEventListener() {}
        }
    };
    context.globalThis = context;
    vm.createContext(context);
    vm.runInContext(WORKSPACE_JS, context, { filename: 'stock-workspace.js' });
    return { api: context.module.exports, storage };
}

const NOW = Date.parse('2026-12-24T12:00:00Z');
const DAY = 24 * 60 * 60 * 1000;

const tests = [];
function test(name, fn) {
    tests.push({ name, fn });
}

test('empty first-visit state shows four examples and no clear/saved bar', () => {
    const { api } = loadStartModule();
    const vmState = api.buildViewModel({ now: NOW });
    assert.equal(vmState.state, 'empty');
    assert.equal(vmState.heading, 'Start researching');
    assert.equal(vmState.recent.length, 0);
    assert.equal(vmState.saved.visible, false);
    assertArrayEqual(vmState.examples.map(e => e.ticker), ['MSFT', 'AAPL', 'NVDA', 'AMZN']);
    assert.equal(vmState.showClearRecent, false);
    assert.equal(vmState.showEmptyNote, true);
});

test('reads existing sethiwayLastDestination and strips unsupported hashes', () => {
    const { api } = loadStartModule();
    const vmState = api.buildViewModel({
        now: NOW,
        lastDestination: {
            href: 'sethistock.html?ticker=msft#valuation',
            label: 'SethiStock · MSFT · Valuations',
            updatedAt: NOW - 2 * DAY
        }
    });
    assert.equal(vmState.state, 'returning');
    assert.equal(vmState.heading, 'Recent research');
    assert.equal(vmState.recent.length, 1);
    assert.equal(vmState.recent[0].ticker, 'MSFT');
    assert.equal(vmState.recent[0].name, 'Microsoft');
    assert.equal(vmState.recent[0].href, 'sethistock.html?ticker=MSFT');
    assert.equal(vmState.recent[0].dateLabel, '22 Dec');
    assert.equal(vmState.recent[0].meta, 'Visited 22 Dec');
    assertArrayEqual(vmState.examples.map(e => e.ticker), ['AAPL', 'NVDA', 'AMZN']);
    assert.equal(vmState.showClearRecent, true);
    assert.equal(vmState.showEmptyNote, false);
});

test('falls back to priorDestination when sethiwayLastDestination was reset to bare page', () => {
    const { api } = loadStartModule();
    const vmState = api.buildViewModel({
        now: NOW,
        lastDestination: { href: 'sethistock.html', label: 'SethiStock', updatedAt: NOW },
        priorDestination: { href: 'sethistock.html?ticker=MSFT#valuation', updatedAt: NOW - DAY }
    });
    assertArrayEqual(vmState.recent.map(r => r.ticker), ['MSFT']);
    assert.equal(vmState.recent[0].dateLabel, '23 Dec');
});

test('preserves #price-chart hash and ignores non-SethiStock destinations', () => {
    const { api } = loadStartModule();
    const chartVm = api.buildViewModel({
        now: NOW,
        lastDestination: { href: 'sethistock.html?ticker=AAPL#price-chart', updatedAt: NOW - DAY }
    });
    assert.equal(chartVm.recent[0].href, 'sethistock.html?ticker=AAPL#price-chart');
    assert.equal(chartVm.recent[0].meta, 'Price chart · Visited 23 Dec');

    const macroVm = api.buildViewModel({
        now: NOW,
        lastDestination: { href: 'sethimacro.html#job-market', updatedAt: NOW - DAY }
    });
    assert.equal(macroVm.state, 'empty');
    assert.equal(macroVm.recent.length, 0);
});

test('merges, sorts, deduplicates and caps recent companies at 4', () => {
    const { api } = loadStartModule();
    const vmState = api.buildViewModel({
        now: NOW,
        lastDestination: { href: 'sethistock.html?ticker=TSLA', updatedAt: NOW - 1 * DAY },
        recentEntries: [
            { ticker: 'MSFT', updatedAt: NOW - 2 * DAY },
            { ticker: 'TSLA', updatedAt: NOW - 3 * DAY },
            { ticker: 'GOOGL', updatedAt: NOW - 4 * DAY },
            { ticker: 'META', updatedAt: NOW - 5 * DAY },
            { ticker: 'JPM', updatedAt: NOW - 6 * DAY }
        ]
    });
    assertArrayEqual(vmState.recent.map(r => r.ticker), ['TSLA', 'MSFT', 'GOOGL', 'META']);
    assertArrayEqual(vmState.examples.map(e => e.ticker), ['AAPL', 'NVDA', 'AMZN']);
});

test('guest watchlist avoids duplicating saved tickers and marks overlapping recent', () => {
    const { api } = loadStartModule();
    const oneVm = api.buildViewModel({ now: NOW, watchlist: ['NVDA', 'NVDA'] });
    assert.equal(oneVm.state, 'returning');
    assert.equal(oneVm.saved.mode, 'guest');
    assert.equal(oneVm.saved.summary, '1 ticker saved on this device');
    assert.equal(oneVm.saved.accountLabel, 'Sign in to sync');
    assert.equal(oneVm.saved.showFocusWatchlist, true);
    assertArrayEqual(oneVm.examples.map(e => e.ticker), ['MSFT', 'AAPL', 'AMZN']);

    const mixVm = api.buildViewModel({
        now: NOW,
        recentEntries: [{ ticker: 'MSFT', updatedAt: NOW - DAY }, { ticker: 'GOOGL', updatedAt: NOW - 2 * DAY }],
        watchlist: ['MSFT', 'NVDA']
    });
    assert.equal(mixVm.recent[0].saved, true);
    assert.equal(mixVm.recent[0].meta, 'Saved · Visited 23 Dec');
    assert.equal(mixVm.recent[1].saved, false);
    assert.equal(mixVm.saved.summary, '2 tickers saved on this device');
    assertArrayEqual(mixVm.examples.map(e => e.ticker), ['AAPL', 'AMZN']);
});

test('hides examples group when all example tickers are already recent or saved', () => {
    const { api } = loadStartModule();
    const vmState = api.buildViewModel({
        now: NOW,
        recentEntries: [{ ticker: 'MSFT', updatedAt: NOW - DAY }],
        watchlist: ['AAPL', 'NVDA', 'AMZN']
    });
    assert.equal(vmState.examples.length, 0);
});

test('signed-in empty, populated, pending-session and error watchlist states', () => {
    const { api } = loadStartModule();
    const emptyMember = api.buildViewModel({ now: NOW, signedIn: true, watchlist: [] });
    assert.equal(emptyMember.state, 'returning');
    assert.equal(emptyMember.saved.mode, 'signed-in');
    assert.equal(emptyMember.saved.summary, 'No saved tickers in your account yet.');
    assert.equal(emptyMember.saved.showFocusWatchlist, false);
    assert.equal(emptyMember.saved.accountLabel, 'My Workspace');
    assert.equal(emptyMember.showEmptyNote, false);

    const populatedMember = api.buildViewModel({ now: NOW, signedIn: true, watchlist: ['AZN.L', 'VWRP.L'] });
    assert.equal(populatedMember.saved.summary, '2 tickers saved in your account');
    assert.equal(populatedMember.saved.showFocusWatchlist, true);

    const pending = api.buildViewModel({ now: NOW, signedIn: false, hasStoredSession: true, watchlist: ['MSFT'] });
    assert.equal(pending.saved.mode, 'session-pending');
    assert.equal(pending.saved.accountLabel, 'Account');

    const error = api.buildViewModel({
        now: NOW,
        signedIn: true,
        watchlist: [],
        watchlistError: 'Your saved tickers are temporarily unavailable.'
    });
    assert.equal(error.saved.mode, 'error');
    assert.equal(error.saved.summary, 'Your saved tickers are temporarily unavailable.');
    assert.equal(error.saved.showFocusWatchlist, false);
});

test('rejects invalid URLs, bad tickers, stale entries and future timestamps', () => {
    const { api } = loadStartModule();
    const badDest = api.buildViewModel({
        now: NOW,
        lastDestination: { href: 'javascript:alert(1)?ticker=MSFT', updatedAt: NOW - DAY }
    });
    assert.equal(badDest.recent.length, 0);

    const vmState = api.buildViewModel({
        now: NOW,
        recentEntries: [
            { ticker: 'DROP<SCRIPT>', updatedAt: NOW - DAY },
            { ticker: 'STALE', updatedAt: NOW - 31 * DAY },
            { ticker: 'FUTURE', updatedAt: NOW + 10 * 60 * 1000 },
            { ticker: 'ZERO', updatedAt: 0 },
            { ticker: 'VALID', updatedAt: NOW - 1000 }
        ],
        watchlist: ['BAD TICKER', 'BRK-B', '']
    });
    assertArrayEqual(vmState.recent.map(r => r.ticker), ['VALID']);
    assert.equal(vmState.saved.count, 1);
});

test('formats dates from a prior calendar year with explicit year', () => {
    const { api } = loadStartModule();
    const janNow = Date.parse('2026-01-05T12:00:00Z');
    const decPrev = Date.parse('2025-12-22T12:00:00Z');
    assert.equal(api.formatVisitDate(decPrev, janNow), '22 Dec 2025');
});

test('recordRecent and clearRecent persist safely and leave non-stock continue untouched', () => {
    const { api, storage } = loadStartModule({
        initialStorage: {
            sethiwayLastDestination: JSON.stringify({ href: 'sethimacro.html#job-market', updatedAt: NOW - DAY })
        }
    });
    assert.equal(api.recordRecent('msft', { now: NOW - 2000 }), true);
    assert.equal(api.recordRecent('aapl', { now: NOW - 1000, hash: '#price-chart' }), true);
    assert.equal(api.recordRecent('bad ticker!', { now: NOW }), false);
    const saved = JSON.parse(storage.getItem(api.RECENT_KEY));
    assertArrayEqual(saved.map(x => x.ticker), ['AAPL', 'MSFT']);
    assert.equal(saved[0].hash, '#price-chart');

    api.clearRecent();
    assert.equal(storage.getItem(api.RECENT_KEY), null);
    assert.ok(storage.getItem(api.LAST_DEST_KEY).includes('sethimacro.html'), 'macro destination preserved');
});

test('clearRecent removes SethiStock last destination and blocked storage never throws', () => {
    const stockCtx = loadStartModule({
        initialStorage: {
            sethiwayLastDestination: JSON.stringify({ href: 'sethistock.html?ticker=MSFT#valuation', updatedAt: NOW - DAY }),
            sethiStockRecent: JSON.stringify([{ ticker: 'MSFT', updatedAt: NOW - DAY }])
        }
    });
    stockCtx.api.clearRecent();
    assert.equal(stockCtx.storage.getItem(stockCtx.api.RECENT_KEY), null);
    assert.equal(stockCtx.storage.getItem(stockCtx.api.LAST_DEST_KEY), null);

    const blockedCtx = loadStartModule({ throwStorage: true });
    assert.equal(blockedCtx.api.recordRecent('AAPL', { now: NOW }), true);
    assert.doesNotThrow(() => blockedCtx.api.clearRecent());
});

test('sethistock.html keeps blue title accent, internal arrow icons and valid inline syntax', () => {
    const startBlock = STOCK_HTML.match(/<section class="stock-start"[\s\S]*?<\/section>/);
    assert.ok(startBlock, 'stock-start section exists');
    assert.ok(!startBlock[0].includes('↗'), 'internal example links must not use external arrow');
    assert.ok(startBlock[0].includes('→'), 'internal example links use right arrow');
    assert.ok(!startBlock[0].includes('Which company are you researching?'), 'old oversized heading replaced');
    assert.ok(STOCK_HTML.includes('id="watchlist-ribbon" role="region" aria-label="Saved watchlist"'));
    assert.ok(STOCK_HTML.includes('id="watchlist-container" role="group" aria-label="Saved tickers"'));
    assert.ok(STOCK_HTML.includes('stock-workspace.css?v=sw39'));
    assert.ok(STOCK_HTML.includes('stock-workspace.js?v=sw39'));

    const scriptMatches = [...STOCK_HTML.matchAll(/<script(?:\s+[^>]*)?>([\s\S]*?)<\/script>/gi)]
        .filter(m => !/src=/.test(m[0].slice(0, m[0].indexOf('>'))));
    assert.ok(scriptMatches.length >= 1, 'inline scripts found');
    for (const [index, match] of scriptMatches.entries()) {
        new vm.Script(match[1], { filename: `sethistock-inline-${index}.js` });
    }
});

let passed = 0;
let failed = 0;
for (const { name, fn } of tests) {
    try {
        fn();
        passed += 1;
        console.log(`PASS: ${name}`);
    } catch (err) {
        failed += 1;
        console.error(`FAIL: ${name}\n  ${err.stack || err.message}`);
    }
}
console.log(`\nSW-39 logic suite: ${passed}/${tests.length} PASS, ${failed} FAIL`);
process.exit(failed ? 1 : 0);
