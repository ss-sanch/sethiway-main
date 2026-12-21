// Dedicated SW-19 Node verification for returning-visitor Continue state,
// visit date vs quote timestamp handling, absent timestamps, and failed searches.
// Evaluates exact functions extracted from index.html, sethistock.html and
// sethiway-history.js with a deterministic synthetic clock and zero network calls.
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../..');
const indexSource = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const stockSource = fs.readFileSync(path.join(root, 'sethistock.html'), 'utf8');
const historySource = fs.readFileSync(path.join(root, 'sethiway-history.js'), 'utf8');

const T_QUOTE_OLD = '2026-12-10T18:00:00.000Z';
const T_VISIT_DAY1 = Date.parse('2026-12-15T18:00:00.000Z');
const T_AAPL_READY = Date.parse('2026-12-15T18:01:00.000Z');
const T_ANALYSIS_NEW = '2026-12-19T18:00:00.000Z';
const T_RETURN_DAY6 = Date.parse('2026-12-20T18:00:00.000Z');
const T_QUOTE_FUTURE = '2026-12-22T18:00:00.000Z';
const THIRTY_DAYS_MS = 1000 * 60 * 60 * 24 * 30;

// Extract exact functions from source files so tests cannot drift silently.
const validatorMatch = indexSource.match(/function getLastSethiwayDestination\(\) \{[\s\S]*?\n    \}/);
const renderContinueMatch = indexSource.match(/function renderHubContinue\(\) \{[\s\S]*?\n    \}/);
const formatAgeMatch = stockSource.match(/function formatSnapshotAge\(rawTimestamp\) \{[\s\S]*?\n        \}/);
const setStatusMatch = stockSource.match(/function setMarketDataStatus\(mode, timestamp = null\) \{[\s\S]*?\n        \}/);
const newestTsMatch = stockSource.match(/const newestTimestamp = \[snapshot\.quote_updated_at[\s\S]*?\|\| snapshot\.updated_at;/);

assert.ok(validatorMatch, 'index.html must define getLastSethiwayDestination()');
assert.ok(renderContinueMatch, 'index.html must define renderHubContinue()');
assert.ok(formatAgeMatch, 'sethistock.html must define formatSnapshotAge()');
assert.ok(setStatusMatch, 'sethistock.html must define setMarketDataStatus()');
assert.ok(newestTsMatch, 'sethistock.html must compute newestTimestamp in hydrateCachedSnapshot()');

function makeClassList(initial = []) {
    const set = new Set(initial);
    return {
        add(...names) { names.forEach(n => set.add(n)); },
        remove(...names) { names.forEach(n => set.delete(n)); },
        contains(name) { return set.has(name); },
        toArray() { return [...set].sort(); }
    };
}

function makeDateClass(fixedNowMs) {
    return class FixedDate extends Date {
        constructor(...args) {
            super(...(args.length ? args : [fixedNowMs]));
        }
        static now() { return fixedNowMs; }
        static parse(value) { return Date.parse(value); }
    };
}

function evalHubContinue(rawStorageValue, nowMs) {
    const hubContinue = { classList: makeClassList(['hidden']) };
    const hubContinueLink = { href: '#' };
    const hubContinueLabel = { textContent: '' };
    const context = {
        Date: makeDateClass(nowMs),
        Number,
        String,
        JSON,
        hubContinue,
        hubContinueLink,
        hubContinueLabel,
        localStorage: {
            getItem(key) { return key === 'sethiwayLastDestination' ? rawStorageValue : null; }
        }
    };
    vm.runInNewContext(
        `${validatorMatch[0]}\n${renderContinueMatch[0]}\ndestination = getLastSethiwayDestination();\nrenderHubContinue();`,
        context,
        { filename: 'index.html' }
    );
    return {
        destination: context.destination ? { ...context.destination } : null,
        hidden: hubContinue.classList.contains('hidden'),
        href: hubContinueLink.href,
        label: hubContinueLabel.textContent
    };
}

function evalStockStatus(mode, timestamp, nowMs) {
    const labelEl = { textContent: 'Live Market Data' };
    const chipEl = {
        classList: makeClassList(['hidden']),
        innerHTML: '',
        _textContent: '',
        get textContent() { return this._textContent || this.innerHTML.replace(/<[^>]+>/g, ''); },
        set textContent(value) { this._textContent = value; this.innerHTML = value; }
    };
    const context = {
        Date: makeDateClass(nowMs),
        Math,
        Number,
        document: {
            getElementById(id) {
                if (id === 'market-data-label') return labelEl;
                if (id === 'market-data-status') return chipEl;
                return null;
            }
        }
    };
    vm.runInNewContext(
        `${formatAgeMatch[0]}\n${setStatusMatch[0]}\nageText = formatSnapshotAge(${JSON.stringify(timestamp)});\nsetMarketDataStatus(${JSON.stringify(mode)}, ${JSON.stringify(timestamp)});`,
        context,
        { filename: 'sethistock.html' }
    );
    return {
        ageText: context.ageText,
        label: labelEl.textContent,
        chipText: chipEl.textContent.trim(),
        chipHidden: chipEl.classList.contains('hidden')
    };
}

function evalNewestTimestamp(snapshot) {
    const context = { Date, Number, snapshot };
    vm.runInNewContext(`${newestTsMatch[0]}\nresult = newestTimestamp;`, context, { filename: 'sethistock.html' });
    return context.result;
}

function createHistoryHarness({ pathname = '/sethistock.html', search = '?ticker=MSFT&source=card', hash = '#valuation', nowMs = T_VISIT_DAY1, initialStore = {} } = {}) {
    let clock = nowMs;
    const store = new Map(Object.entries(initialStore));
    const listeners = new Map();
    const location = { pathname, search, hash };
    const windowObj = {
        location,
        history: {
            state: null,
            replaceState(_state, _title, url) {
                const parsed = new URL(url, 'http://127.0.0.1:8000');
                location.pathname = parsed.pathname;
                location.search = parsed.search;
                location.hash = parsed.hash;
            }
        },
        addEventListener(type, fn) {
            if (!listeners.has(type)) listeners.set(type, []);
            listeners.get(type).push(fn);
        },
        dispatchEvent(event) {
            (listeners.get(event.type) || []).forEach(fn => fn(event));
        }
    };
    const context = {
        window: windowObj,
        document: {
            querySelector() { return { addEventListener() {} }; },
            createElement() { return { dataset: {}, addEventListener() {} }; },
            body: { appendChild() {} },
            getElementById() { return { value: '' }; }
        },
        localStorage: {
            getItem(key) { return store.has(key) ? store.get(key) : null; },
            setItem(key, value) { store.set(String(key), String(value)); },
            removeItem(key) { store.delete(key); }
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
    vm.runInNewContext(historySource, context, { filename: 'sethiway-history.js' });
    return {
        location,
        setClock(ms) { clock = ms; },
        getRaw() { return store.get('sethiwayLastDestination') ?? null; },
        getSaved() {
            const raw = store.get('sethiwayLastDestination');
            return raw ? JSON.parse(raw) : null;
        },
        emitStart(ticker, sequence) {
            windowObj.__sethiStockAnalysisSequence = sequence;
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

const mismatches = [];
const results = [];

function recordMismatch(id, summary, expected, actual) {
    mismatches.push({ id, summary, expected, actual });
}

// L1: MSFT -> AAPL live save & index.html Continue omits visit date.
{
    const h = createHistoryHarness({ search: '?ticker=MSFT&source=card', hash: '#valuation', nowMs: T_VISIT_DAY1 });
    h.emitStart('MSFT', 1);
    h.emitReady('MSFT', 1);
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=MSFT&source=card#valuation');
    assert.equal(h.getSaved().updatedAt, T_VISIT_DAY1);

    h.setClock(T_AAPL_READY);
    h.emitStart('AAPL', 2);
    h.emitReady('AAPL', 2);
    const savedAapl = h.getSaved();
    assert.equal(savedAapl.href, 'sethistock.html?ticker=AAPL&source=card#valuation');
    assert.equal(savedAapl.label, 'SethiStock · AAPL · Valuations');
    assert.equal(savedAapl.updatedAt, T_AAPL_READY);

    const cont = evalHubContinue(h.getRaw(), T_RETURN_DAY6);
    assert.equal(cont.hidden, false);
    assert.equal(cont.href, 'sethistock.html?ticker=AAPL&source=card#valuation');
    assert.equal(cont.label, 'SethiStock · AAPL · Valuations');
    assert.deepEqual(Object.keys(cont.destination).sort(), ['href', 'label']);
    assert.equal(/\d{4}|Dec|ago|day/i.test(cont.label), false);
    recordMismatch(
        'M-L1',
        'index.html getLastSethiwayDestination() discards updatedAt and renders no visit date in #hub-continue.',
        'Visit date (e.g. 15 Dec 2026 / 5d ago) returned or rendered alongside Continue target.',
        `destination keys=${JSON.stringify(Object.keys(cont.destination).sort())}, label="${cont.label}"`
    );
    results.push('L1 PASS');
}

// L2: Returning via Continue immediately overwrites saved updatedAt before analysis completes.
{
    const seed = JSON.stringify({
        href: 'sethistock.html?ticker=AAPL&source=card#valuation',
        label: 'SethiStock · AAPL · Valuations',
        updatedAt: T_AAPL_READY
    });
    const returned = createHistoryHarness({
        search: '?ticker=AAPL&source=card',
        hash: '#valuation',
        nowMs: T_RETURN_DAY6,
        initialStore: { sethiwayLastDestination: seed }
    });
    assert.equal(returned.getSaved().updatedAt, T_RETURN_DAY6);
    recordMismatch(
        'M-L2',
        'sethiway-history.js:134 overwrites updatedAt on page load before analysis succeeds, advancing visit date even if reload fails.',
        `updatedAt stays ${new Date(T_AAPL_READY).toISOString()} until sethistock:analysis-ready succeeds.`,
        `updatedAt overwritten immediately to ${new Date(returned.getSaved().updatedAt).toISOString()}`
    );
    results.push('L2 PASS');
}

// L3: Cached quote older than visit — timestamp masking, label mismatch, and fallback timestamp loss.
{
    const snapshotAllOld = {
        quote_updated_at: T_QUOTE_OLD,
        chart_updated_at: T_QUOTE_OLD,
        analysis_updated_at: T_QUOTE_OLD,
        updated_at: T_QUOTE_OLD
    };
    const tsOld = evalNewestTimestamp(snapshotAllOld);
    assert.equal(tsOld, T_QUOTE_OLD);
    const statusOld = evalStockStatus('cached', tsOld, T_RETURN_DAY6);
    assert.equal(statusOld.ageText, '10d ago');
    assert.equal(statusOld.label, 'Live Market Data');
    assert.equal(statusOld.chipText, 'Cached · 10d ago · updating');

    const snapshotMixed = {
        quote_updated_at: T_QUOTE_OLD,
        chart_updated_at: T_ANALYSIS_NEW,
        analysis_updated_at: T_ANALYSIS_NEW,
        updated_at: T_ANALYSIS_NEW
    };
    const tsMixed = evalNewestTimestamp(snapshotMixed);
    assert.equal(tsMixed, T_ANALYSIS_NEW);
    const statusMixed = evalStockStatus('cached', tsMixed, T_RETURN_DAY6);
    assert.equal(statusMixed.ageText, '1d ago');
    assert.equal(statusMixed.chipText, 'Cached · 1d ago · updating');
    recordMismatch(
        'M-L3a',
        'hydrateCachedSnapshot() selects the newest timestamp across quote/chart/analysis, masking a 10d-old quote behind a 1d-old analysis.',
        `Display quote age from quote_updated_at (${T_QUOTE_OLD} -> 10d ago).`,
        `newestTimestamp=${tsMixed} -> "${statusMixed.chipText}"`
    );
    recordMismatch(
        'M-L3b',
        'setMarketDataStatus("cached", ...) keeps #market-data-label as "Live Market Data" next to a cached chip.',
        'Label distinguishes cached/historical data from live data.',
        `label="${statusOld.label}", chip="${statusOld.chipText}"`
    );

    const statusFallback = evalStockStatus('cached-fallback', tsOld, T_RETURN_DAY6);
    assert.equal(statusFallback.label, 'Market Data');
    assert.equal(statusFallback.chipText, 'Cached data');
    recordMismatch(
        'M-L3c',
        'setMarketDataStatus("cached-fallback") ignores timestamp and drops cached quote age completely.',
        'Preserve snapshot quote age/date (e.g. "Cached data · 10d ago") on fallback.',
        `label="${statusFallback.label}", chip="${statusFallback.chipText}"`
    );

    const statusLive = evalStockStatus('live', T_QUOTE_OLD, T_RETURN_DAY6);
    assert.equal(statusLive.label, 'Live Market Data');
    assert.equal(statusLive.chipText, 'Live');
    recordMismatch(
        'M-L3d',
        'setMarketDataStatus("live") displays no quote timestamp.',
        'Show quote timestamp/as-of time beside Live status when available.',
        `label="${statusLive.label}", chip="${statusLive.chipText}"`
    );
    results.push('L3 PASS');
}

// L4: Absent, malformed, future timestamps, and 30-day Continue TTL boundary.
{
    const absentAll = { quote_updated_at: null, chart_updated_at: null, analysis_updated_at: null, updated_at: null };
    const tsAbsent = evalNewestTimestamp(absentAll);
    assert.equal(tsAbsent, null);
    const statusAbsent = evalStockStatus('cached', tsAbsent, T_RETURN_DAY6);
    assert.equal(statusAbsent.ageText, '');
    assert.equal(statusAbsent.chipText, 'Cached · updating');
    recordMismatch(
        'M-L4a',
        'When all snapshot timestamps are absent, cached chip silently omits age without stating timestamp unavailable.',
        'Explicitly indicate "time unavailable" / "date unknown".',
        `label="${statusAbsent.label}", chip="${statusAbsent.chipText}"`
    );

    const absentQuoteOnly = {
        quote_updated_at: null,
        chart_updated_at: null,
        analysis_updated_at: T_ANALYSIS_NEW,
        updated_at: null
    };
    const tsSubstituted = evalNewestTimestamp(absentQuoteOnly);
    assert.equal(tsSubstituted, T_ANALYSIS_NEW);
    recordMismatch(
        'M-L4b',
        'When quote_updated_at is absent, hydrateCachedSnapshot() silently substitutes analysis_updated_at without labelling it as analysis time.',
        'Flag quote timestamp unavailable or distinguish analysis time from quote time.',
        `substituted=${tsSubstituted}`
    );

    const statusMalformed = evalStockStatus('cached', 'not-a-date', T_RETURN_DAY6);
    assert.equal(statusMalformed.ageText, '');
    assert.equal(statusMalformed.chipText, 'Cached · updating');

    const statusFuture = evalStockStatus('cached', T_QUOTE_FUTURE, T_RETURN_DAY6);
    assert.equal(statusFuture.ageText, 'just now');
    recordMismatch(
        'M-L4c',
        'formatSnapshotAge() clamps future timestamps (+2d ahead) to "just now" via Math.max(0, Date.now() - ts).',
        'Flag future/clock-skew timestamp rather than reporting "just now".',
        `input=${T_QUOTE_FUTURE}, output="${statusFuture.ageText}"`
    );

    const futureDest = evalHubContinue(JSON.stringify({
        href: 'sethistock.html?ticker=AAPL#valuation',
        label: 'SethiStock · AAPL · Valuations',
        updatedAt: Date.parse(T_QUOTE_FUTURE)
    }), T_RETURN_DAY6);
    assert.equal(futureDest.hidden, false);
    recordMismatch(
        'M-L4d',
        'getLastSethiwayDestination() accepts future updatedAt values because Date.now() - updatedAt < 30d has no lower bound.',
        'Reject or clamp implausibly future visit timestamps.',
        `accepted future updatedAt=${T_QUOTE_FUTURE}`
    );

    const almostExpired = evalHubContinue(JSON.stringify({
        href: 'sethistock.html?ticker=AAPL#valuation',
        label: 'SethiStock · AAPL · Valuations',
        updatedAt: T_RETURN_DAY6 - THIRTY_DAYS_MS + 60_000
    }), T_RETURN_DAY6);
    const expired = evalHubContinue(JSON.stringify({
        href: 'sethistock.html?ticker=AAPL#valuation',
        label: 'SethiStock · AAPL · Valuations',
        updatedAt: T_RETURN_DAY6 - THIRTY_DAYS_MS
    }), T_RETURN_DAY6);
    assert.equal(almostExpired.hidden, false);
    assert.equal(expired.hidden, true);
    results.push('L4 PASS');
}

// L5: Failed second search preserves MSFT; direct load of failed URL writes FAILCO immediately.
{
    const h = createHistoryHarness({ search: '?ticker=MSFT&source=card', hash: '#valuation', nowMs: T_VISIT_DAY1 });
    h.emitStart('MSFT', 1);
    h.emitReady('MSFT', 1);

    h.setClock(T_RETURN_DAY6);
    h.emitStart('AAPL', 2);
    h.emitEvent('sethistock:snapshot-ready', { ticker: 'AAPL', sequence: 2, updatedAt: T_QUOTE_OLD });
    h.emitEvent('sethistock:analysis-partial', { ticker: 'AAPL', sequence: 2, reason: 'timeout' });
    assert.equal(h.getSaved().href, 'sethistock.html?ticker=MSFT&source=card#valuation');
    assert.equal(h.getSaved().label, 'SethiStock · MSFT · Valuations');
    assert.equal(h.getSaved().updatedAt, T_VISIT_DAY1);
    assert.equal(h.location.search, '?ticker=MSFT&source=card');

    const failedInitial = createHistoryHarness({ search: '?ticker=FAILCO', hash: '#valuation', nowMs: T_RETURN_DAY6 });
    assert.equal(failedInitial.getSaved().href, 'sethistock.html?ticker=FAILCO#valuation');
    recordMismatch(
        'M-L5',
        'Failed direct URL load writes FAILCO into sethiwayLastDestination immediately on script init before analysis succeeds (contrast with protected failed second search).',
        'Only persist ticker destinations after verified analysis-ready.',
        `saved on init=${failedInitial.getSaved().href}`
    );
    results.push('L5 PASS');
}

console.log(`SW-19 Node logic checks passed (${results.length} suites: ${results.join(', ')}).`);
console.log(`Recorded ${mismatches.length} mismatch(es) without editing app code:`);
for (const m of mismatches) {
    console.log(`- [${m.id}] ${m.summary} | expected: ${m.expected} | actual: ${m.actual}`);
}
