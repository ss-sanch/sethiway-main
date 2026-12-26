'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..', '..');
const FIXED_NOW = Date.parse('2026-12-26T14:00:00Z'); // Saturday 26 Dec 2026 (Boxing Day)

function makeFakeClock(startMs = FIXED_NOW) {
    let now = startMs;
    let nextId = 1;
    const timers = new Map();
    const RealDate = Date;
    class FakeDate extends RealDate {
        constructor(...args) {
            if (args.length === 0) super(now);
            else super(...args);
        }
        static now() { return now; }
    }
    const setTimeoutFn = (fn, ms = 0, ...args) => {
        const id = nextId++;
        timers.set(id, { fn, args, at: now + Math.max(0, Number(ms) || 0) });
        return id;
    };
    const clearTimeoutFn = id => timers.delete(id);
    const flush = async (advanceMs = 0) => {
        const target = now + advanceMs;
        for (let guard = 0; guard < 200; guard++) {
            let earliest = null;
            for (const [id, t] of timers) {
                if (t.at <= target && (!earliest || t.at < earliest.t.at)) earliest = { id, t };
            }
            if (!earliest) break;
            now = earliest.t.at;
            timers.delete(earliest.id);
            earliest.t.fn(...earliest.t.args);
            await Promise.resolve();
            await Promise.resolve();
        }
        now = target;
        for (let i = 0; i < 32; i++) await Promise.resolve();
    };
    const plain = v => JSON.parse(JSON.stringify(v));
    const abortTimeout = ms => {
        const ctrl = new AbortController();
        setTimeoutFn(() => ctrl.abort(new DOMException('TimeoutError', 'TimeoutError')), ms);
        return ctrl.signal;
    };
    return {
        FakeDate,
        setTimeout: setTimeoutFn,
        clearTimeout: clearTimeoutFn,
        abortTimeout,
        flush,
        plain,
        setNow: ms => { now = ms; },
        getNow: () => now,
        timerCount: () => timers.size
    };
}

function makeStubElement(id = '') {
    const attrs = new Map();
    const listeners = new Map();
    return {
        id,
        hidden: false,
        disabled: false,
        textContent: '',
        innerHTML: '',
        value: '',
        className: '',
        title: '',
        dataset: {},
        style: {},
        isConnected: true,
        children: [],
        parentNode: null,
        lastElementChild: null,
        setAttribute(k, v) { attrs.set(k, String(v)); },
        getAttribute(k) { return attrs.get(k) ?? null; },
        removeAttribute(k) { attrs.delete(k); },
        hasAttribute(k) { return attrs.has(k); },
        addEventListener(type, fn) {
            if (!listeners.has(type)) listeners.set(type, []);
            listeners.get(type).push(fn);
        },
        removeEventListener() {},
        dispatch(type) { for (const fn of (listeners.get(type) || [])) fn({ target: this }); },
        append(...nodes) {
            for (const n of nodes) {
                if (typeof n === 'object' && n) {
                    n.parentNode = this;
                    this.children.push(n);
                    this.lastElementChild = n;
                }
            }
        },
        replaceChildren(...nodes) {
            this.children = [];
            this.lastElementChild = null;
            this.append(...nodes);
        },
        before(node) {
            if (node && typeof node === 'object') {
                node.parentNode = this.parentNode;
                if (this.parentNode) this.parentNode.children.push(node);
            }
        },
        replaceWith(node) { this._replacedBy = node; },
        remove() { this.isConnected = false; },
        focus() { this._focused = true; },
        querySelector() { return null; },
        closest() { return null; },
        hidePopover() {},
        scrollIntoView() {},
        getBoundingClientRect() { return { bottom: 40, right: 200, width: 300, height: 180 }; }
    };
}

function makeSandbox(clock, fetchImpl, extra = {}) {
    const els = new Map();
    const getEl = id => {
        if (!els.has(id)) els.set(id, makeStubElement(id));
        return els.get(id);
    };
    const AbortSignalProxy = {
        any: signals => AbortSignal.any(signals),
        timeout: ms => clock.abortTimeout(ms)
    };
    const sandbox = {
        console,
        Math,
        Map,
        Set,
        JSON,
        Object,
        Array,
        String,
        Number,
        Boolean,
        Promise,
        Error,
        DOMException,
        Intl,
        RegExp,
        URL,
        URLSearchParams,
        AbortController,
        AbortSignal: AbortSignalProxy,
        Date: clock.FakeDate,
        setTimeout: clock.setTimeout,
        clearTimeout: clock.clearTimeout,
        fetch: fetchImpl,
        navigator: { connection: {} },
        localStorage: { getItem: () => null, setItem: () => {} },
        sessionStorage: { getItem: () => null, setItem: () => {} },
        location: { hostname: '127.0.0.1', pathname: '/account.html', search: '', hash: '', href: 'https://offline.test/account.html' },
        innerHeight: 900,
        innerWidth: 1440,
        requestAnimationFrame: fn => clock.setTimeout(fn, 0),
        addEventListener() {},
        dispatchEvent() {},
        Event: class FakeEvent { constructor(t) { this.type = t; } },
        Option: class FakeOption { constructor(t, v) { this.text = t; this.value = String(v); } },
        ResizeObserver: class { observe() {} disconnect() {} },
        document: {
            hidden: false,
            head: makeStubElement('head'),
            getElementById: getEl,
            querySelector: () => makeStubElement('qs'),
            createElement: tag => makeStubElement(tag),
            createElementNS: (_ns, tag) => makeStubElement(tag),
            addEventListener() {}
        },
        homeHistory: { read: () => [], clear: () => {}, pages: {} },
        SethiWayMembers: { readWatchlist: () => [], hasStoredSession: () => false, session: null },
        ...extra
    };
    sandbox.window = sandbox;
    return { sandbox, getEl, els };
}

function makeSeries(dates, closes) {
    return { dates, closes };
}

function loadScript(sandbox, filename) {
    const code = fs.readFileSync(path.join(ROOT, filename), 'utf8');
    vm.runInNewContext(code, sandbox, { filename });
}

async function runTests() {
    const results = [];
    async function test(name, fn) {
        try {
            await fn();
            results.push({ name, pass: true });
            console.log('PASS:', name);
        } catch (err) {
            results.push({ name, pass: false, error: err.message });
            console.log('FAIL:', name, '->', err.message);
        }
    }

    // 1. Date and staleness utilities (fixed clock Sat 26 Dec 2026 14:00 UTC)
    await test('Date utils handle Christmas/Boxing Day 24 Dec close, weekends, holidays and stale dates', async () => {
        const clock = makeFakeClock(FIXED_NOW);
        const { sandbox } = makeSandbox(clock, async () => { throw new Error('unexpected fetch'); });
        loadScript(sandbox, 'portfolio-preview.js');
        const u = sandbox.SethiWayDateUtils;
        assert.ok(u, 'SethiWayDateUtils must be exposed');

        assert.equal(u.missedWeekdays('2026-12-24', '2026-12-26'), 1);
        assert.equal(u.isStaleDay('2026-12-24', FIXED_NOW), false, '24 Dec on 26 Dec is valid holiday/weekend close');
        assert.equal(u.isStaleDay('2026-12-23', FIXED_NOW), false, '23 Dec on 26 Dec has 2 missed weekdays');
        assert.equal(u.isStaleDay('2026-12-21', FIXED_NOW), true, '21 Dec on 26 Dec has 4 missed weekdays');
        assert.equal(u.isStaleDay('2026-12-18', FIXED_NOW), true, '18 Dec on 26 Dec is 8 calendar days / 5 missed weekdays');
        // Normal Monday after weekend
        assert.equal(u.isStaleDay('2026-12-18', Date.parse('2026-12-21T09:00:00Z')), false);
        // UK extended Christmas weekend: Tue 29 Dec vs Wed 30 Dec
        assert.equal(u.isStaleDay('2026-12-24', Date.parse('2026-12-29T10:00:00Z')), false);
        assert.equal(u.isStaleDay('2026-12-24', Date.parse('2026-12-30T10:00:00Z')), true);
        // Invalid calendar dates
        assert.equal(u.parseIsoDay('2026-02-31'), null);
        assert.equal(u.parseIsoDay('2026-13-01'), null);
        assert.equal(u.parseIsoDay('not-a-date'), null);
        assert.equal(u.isStaleDay('2026-02-31', FIXED_NOW), true);

        // Snapshot timestamps
        assert.equal(u.classifySnapshotTimestamp('2026-12-24T21:00:00Z', FIXED_NOW).state, 'fresh');
        assert.equal(u.classifySnapshotTimestamp('2026-12-18T16:00:00Z', FIXED_NOW).state, 'stale');
        assert.match(u.classifySnapshotTimestamp('2026-12-18T16:00:00Z', FIXED_NOW).label, /^Stale · /);
        assert.equal(u.classifySnapshotTimestamp(null, FIXED_NOW).state, 'missing');
        assert.equal(u.classifySnapshotTimestamp('garbage', FIXED_NOW).state, 'invalid');
        assert.equal(u.classifySnapshotTimestamp('2026-12-26T14:03:00Z', FIXED_NOW).state, 'fresh', '3 min clock skew allowed');
        assert.equal(u.classifySnapshotTimestamp('2026-12-27T10:00:00Z', FIXED_NOW).state, 'future');
    });

    // 2. Cold start > 8s succeeds in homeCloses (old 8s limit used to kill it)
    await test('homeCloses survives 12s Render cold start (above legacy 8s timeout)', async () => {
        const clock = makeFakeClock(FIXED_NOW);
        let calls = 0;
        const { sandbox } = makeSandbox(clock, (_url, { signal }) => {
            calls++;
            return new Promise((resolve, reject) => {
                const tid = clock.setTimeout(() => {
                    resolve({
                        ok: true,
                        json: async () => makeSeries(['2026-12-23', '2026-12-24', '2026-12-26', '2026-12-27', '2026-02-31'], [6000, 6050, 6099, 6100, 6111])
                    });
                }, 12000);
                signal?.addEventListener('abort', () => {
                    clock.clearTimeout(tid);
                    reject(new DOMException('aborted', 'AbortError'));
                }, { once: true });
            });
        });
        loadScript(sandbox, 'portfolio-preview.js');
        const ctrl = new AbortController();
        const p = sandbox.homeCloses('^GSPC', ctrl.signal);
        await clock.flush(12500);
        const rows = await p;
        assert.equal(calls, 1);
        assert.deepEqual(clock.plain(rows), [['2026-12-23', 6000], ['2026-12-24', 6050]], 'Must drop today, future and invalid calendar dates');
    });

    // 3. Deduplication + ref-counted cancellation
    await test('In-flight history fetches deduplicate and only abort when last waiter cancels', async () => {
        const clock = makeFakeClock(FIXED_NOW);
        let calls = 0;
        let underlyingAborted = false;
        const { sandbox } = makeSandbox(clock, (_url, { signal }) => {
            calls++;
            return new Promise((resolve, reject) => {
                const tid = clock.setTimeout(() => {
                    resolve({ ok: true, json: async () => makeSeries(['2026-12-23', '2026-12-24'], [420, 425]) });
                }, 5000);
                signal?.addEventListener('abort', () => {
                    underlyingAborted = true;
                    clock.clearTimeout(tid);
                    reject(new DOMException('aborted', 'AbortError'));
                }, { once: true });
            });
        });
        loadScript(sandbox, 'portfolio-preview.js');
        const c1 = new AbortController();
        const c2 = new AbortController();
        const p1 = sandbox.homeCloses('MSFT', c1.signal);
        const p2 = sandbox.homeCloses('MSFT', c2.signal);
        assert.equal(calls, 1, 'Simultaneous callers must share one HTTP request');
        c1.abort();
        await clock.flush(100);
        assert.equal(await p1, null);
        assert.equal(underlyingAborted, false, 'Aborting one waiter must not cancel the other waiter');
        await clock.flush(5100);
        assert.deepEqual(clock.plain(await p2), [['2026-12-23', 420], ['2026-12-24', 425]]);

        // Now test full cancellation when all waiters abort
        underlyingAborted = false;
        const c3 = new AbortController();
        const p3 = sandbox.homeCloses('^FTSE', c3.signal);
        c3.abort();
        await clock.flush(100);
        assert.equal(await p3, null);
        assert.equal(underlyingAborted, true, 'Aborting the sole waiter must abort underlying fetch');
    });

    // 4. Stale cache TTL (30s) vs fresh cache TTL (5m) and failed force retry keeps cache unpoisoned
    await test('Stale history expires after 30s, fresh after 5m, and failures never poison cache', async () => {
        const clock = makeFakeClock(FIXED_NOW);
        let calls = 0;
        let mode = 'fail';
        const { sandbox } = makeSandbox(clock, async () => {
            calls++;
            if (mode === 'fail') return { ok: false, status: 503 };
            if (mode === 'stale') return { ok: true, json: async () => makeSeries(['2026-12-17', '2026-12-18'], [100, 101]) };
            return { ok: true, json: async () => makeSeries(['2026-12-23', '2026-12-24'], [102, 103]) };
        });
        loadScript(sandbox, 'portfolio-preview.js');
        assert.equal(await sandbox.homeCloses('^DJI', new AbortController().signal), null);
        mode = 'stale';
        const staleRows = await sandbox.homeCloses('^DJI', new AbortController().signal);
        assert.equal(staleRows.at(-1)[0], '2026-12-18');
        assert.equal(calls, 2);
        // Within 30s -> cached
        await clock.flush(15000);
        await sandbox.homeCloses('^DJI', new AbortController().signal);
        assert.equal(calls, 2);
        // After 30s -> expired, re-fetches!
        mode = 'fresh';
        await clock.flush(20000);
        const freshRows = await sandbox.homeCloses('^DJI', new AbortController().signal);
        assert.equal(freshRows.at(-1)[0], '2026-12-24');
        assert.equal(calls, 3);
        // Within 5m -> cached
        await clock.flush(60000);
        await sandbox.homeCloses('^DJI', new AbortController().signal);
        assert.equal(calls, 3);
        // Force retry failing does not poison fresh cache within TTL
        mode = 'fail';
        const forced = await sandbox.homeCloses('^DJI', new AbortController().signal, { force: true });
        assert.equal(forced, null);
        assert.equal(calls, 4);
        const stillGood = await sandbox.homeCloses('^DJI', new AbortController().signal);
        assert.equal(stillGood.at(-1)[0], '2026-12-24');
        assert.equal(calls, 4, 'Failed forced retry must not overwrite valid cached closes with null');
    });

    // 5. London pence conversion & founder base_currency guard
    await test('AZN.L pence conversion and non-GBP founder guard', async () => {
        const clock = makeFakeClock(FIXED_NOW);
        const { sandbox } = makeSandbox(clock, async url => {
            if (url.includes('AZN.L')) return { ok: true, json: async () => makeSeries(['2026-12-23', '2026-12-24'], [11800, 11950]) };
            return { ok: true, json: async () => ({ dates: ['2026-12-23', '2026-12-24'], portfolio: [100, 102], base_currency: 'USD' }) };
        });
        loadScript(sandbox, 'portfolio-preview.js');
        const azn = await sandbox.homeCloses('AZN.L', new AbortController().signal);
        assert.deepEqual(clock.plain(azn), [['2026-12-23', 118], ['2026-12-24', 119.5]]);
        const founder = await sandbox.homeCloses('SethiPortfolio', new AbortController().signal);
        assert.equal(founder, null);
    });

    // 6. home.js failure is NOT cached, worker pool avoids lane starvation, force retry jumps queue
    await test('home.js drops failed promises, avoids lane starvation and isolates account switches', async () => {
        const clock = makeFakeClock(FIXED_NOW);
        const callLog = [];
        const deferred = new Map();
        const { sandbox, getEl } = makeSandbox(clock, async () => { throw new Error('unused'); });
        loadScript(sandbox, 'portfolio-preview.js');
        sandbox.homeCloses = (symbol, signal) => {
            callLog.push(symbol);
            return new Promise(resolve => {
                deferred.set(symbol + '#' + callLog.length, resolve);
                signal?.addEventListener('abort', () => resolve(null), { once: true });
            });
        };
        loadScript(sandbox, 'home.js');
        sandbox.startHome({ id: 'user-a', user_metadata: { first_name: 'Alice' } });
        await clock.flush(0);
        // 3 of 4 indices start immediately (pool concurrency 3), 4th (^DJI) waits
        assert.deepEqual(clock.plain(callLog), ['^GSPC', '^IXIC', '^FTSE']);
        // ^IXIC fails immediately while ^GSPC hangs -> ^DJI starts immediately (NOT stuck behind ^GSPC!)
        deferred.get('^IXIC#2')(null);
        await clock.flush(0);
        assert.deepEqual(clock.plain(callLog), ['^GSPC', '^IXIC', '^FTSE', '^DJI']);
        const ixicCard = getEl('markets').children.find(c => c.dataset.symbol === '^IXIC');
        assert.equal(ixicCard.dataset.state, 'error');
        assert.equal(ixicCard.children[2].textContent, 'Closes unavailable');
        assert.equal(ixicCard.children[4].hidden, false, 'Retry button must be visible on error');
        // Retry ^IXIC without reload -> MUST hit homeCloses again (not cached null!)
        ixicCard.children[4].dispatch('click');
        await clock.flush(0);
        // ^FTSE resolves so retry slot runs immediately
        deferred.get('^FTSE#3')([['2026-12-23', 8400], ['2026-12-24', 8450]]);
        await clock.flush(0);
        assert.equal(callLog.filter(s => s === '^IXIC').length, 2, 'Failed ^IXIC must be retried, not served from poisoned cache');
        // Account switch while ^GSPC and ^DJI are still pending
        sandbox.stopHome();
        sandbox.startHome({ id: 'user-b', user_metadata: { first_name: 'Bob' } });
        await clock.flush(0);
        // Late session A response must NOT pollute session B
        deferred.get('^GSPC#1')([['2026-12-23', 1000], ['2026-12-24', 1010]]);
        await clock.flush(0);
        const bobCalls = callLog.slice(5);
        assert.ok(bobCalls.includes('^GSPC') && bobCalls.includes('^IXIC') && bobCalls.includes('^FTSE'));
    });

    // 7. sethiway-members.js partial batch resilience and non-finite pct_change guard
    await test('sethiway-members.js retains healthy chunk on partial batch failure and guards pct_change', async () => {
        const clock = makeFakeClock(FIXED_NOW);
        const tickers = Array.from({ length: 35 }, (_, i) => 'T' + i);
        let chunkIdx = 0;
        const fakeClient = {
            from() {
                return {
                    select() { return this; },
                    in(_col, chunk) {
                        this._chunk = chunk;
                        return this;
                    },
                    async abortSignal(sig) {
                        assert.ok(sig, 'abortSignal must be passed');
                        chunkIdx++;
                        if (chunkIdx === 2) return { data: null, error: new Error('chunk 2 timeout') };
                        return {
                            data: this._chunk.map((t, i) => ({
                                ticker: t,
                                quote_payload: { current_price: 100 + i, pct_change: i === 0 ? NaN : 1.25 },
                                quote_updated_at: '2026-12-24T21:00:00Z',
                                analysis_updated_at: '2026-12-26T12:00:00Z',
                                valuation: '20.5'
                            })),
                            error: null
                        };
                    }
                };
            }
        };
        const { sandbox } = makeSandbox(clock, async () => { throw new Error('unused'); });
        sandbox.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: null }, error: null }), onAuthStateChange() {} }, from: (...a) => fakeClient.from(...a) }) };
        // Stub script append so connect() resolves immediately with fakeClient
        sandbox.document.head.append = script => {
            clock.setTimeout(() => script.onload(), 0);
        };
        loadScript(sandbox, 'sethiway-members.js');
        const p = sandbox.SethiWayMembers.readMarketSnapshots(tickers, new AbortController().signal);
        await clock.flush(10);
        const map = await p;
        assert.equal(map instanceof Map, true);
        assert.equal(map.size, 30);
        assert.equal(map.partialFailure, true);
        assert.deepEqual(clock.plain(map.failedTickers), tickers.slice(30));
        assert.equal(map.get('T0').change, null, 'Non-finite pct_change must become null');
        assert.equal(map.get('T0').updatedAt, '2026-12-24T21:00:00Z', 'Must never substitute analysis_updated_at');

        // Total failure still rejects
        chunkIdx = 1;
        fakeClient.from = () => ({ select() { return this; }, in() { return this; }, abortSignal: async () => ({ data: null, error: new Error('down') }) });
        await assert.rejects(() => sandbox.SethiWayMembers.readMarketSnapshots(['MSFT']), /down/);
    });

    // 8. Non-aborting stub from session 1 cannot stall session 2 pool
    await test('Session 2 market strip starts cleanly even if session 1 stub ignores AbortSignal', async () => {
        const clock = makeFakeClock(FIXED_NOW);
        const calls = [];
        const { sandbox, getEl } = makeSandbox(clock, async () => { throw new Error('unused'); });
        loadScript(sandbox, 'portfolio-preview.js');
        let sessionNum = 1;
        sandbox.homeCloses = symbol => {
            calls.push([sessionNum, symbol]);
            if (sessionNum === 1) return new Promise(() => {}); // hangs forever, ignores signal
            return Promise.resolve([['2026-12-23', 500], ['2026-12-24', 510]]);
        };
        loadScript(sandbox, 'home.js');
        sandbox.startHome({ id: 'a' });
        await clock.flush(0);
        assert.equal(calls.filter(([s]) => s === 1).length, 3);
        sessionNum = 2;
        sandbox.stopHome();
        sandbox.startHome({ id: 'b' });
        await clock.flush(0);
        assert.equal(calls.filter(([s]) => s === 2).length, 4);
        assert.ok(getEl('markets').children.filter(c => c.dataset.symbol).length === 4);
        assert.ok(getEl('markets').children.filter(c => c.dataset.symbol).every(c => c.dataset.state === 'ready'));
    });

    const failed = results.filter(r => !r.pass);
    console.log(`\nSummary: ${results.length - failed.length}/${results.length} passed`);
    if (failed.length) process.exitCode = 1;
}

runTests();
