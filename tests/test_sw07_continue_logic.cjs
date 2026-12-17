// Offline Node regression checks for SW-07 Homepage Continue shortcut logic in index.html.
// Extracts inline helpers directly from index.html and evaluates them in an isolated Node VM.
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const fixtures = JSON.parse(
    fs.readFileSync(path.join(root, 'tests', 'fixtures', 'sw07-continue-fixtures.json'), 'utf8')
);

// 1. Verify every inline script block in index.html parses cleanly.
const scriptMatches = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)];
let inlineCount = 0;
let mainScript = null;
for (const match of scriptMatches) {
    if (/\bsrc\s*=/.test(match[1])) continue;
    inlineCount += 1;
    new vm.Script(match[2], { filename: `index.html#inline-${inlineCount}` });
    if (match[2].includes('CONTINUE_STORAGE_KEY')) mainScript = match[2];
}
assert.ok(inlineCount >= 1, 'Expected at least 1 inline script in index.html');
assert.ok(mainScript, 'Expected Continue shortcut logic inside inline script in index.html');

// Verify markup guards in index.html.
assert.match(html, /<div id="hub-continue"\s+hidden\b/, '#hub-continue must include native hidden attribute');
assert.match(html, /id="hub-continue-visit"/, '#hub-continue-visit must exist');
assert.match(html, /<time id="hub-continue-visit-time"/, '#hub-continue-visit-time semantic <time> must exist');
assert.match(html, /Visit time only \(not price time\)/i, 'Visit time must be distinguished from price time');
assert.match(html, /id="hub-continue-clear"/, '#hub-continue-clear button must exist');
assert.match(html, /id="hub-continue-status"[^>]*aria-live="polite"/, '#hub-continue-status live region must exist');
assert.doesNotMatch(html, /sethiway-history\.js/, 'index.html must not add history tracking script');
assert.doesNotMatch(html, /\/api\/telemetry\//, 'index.html must not add telemetry tracking');

// 2. Extract the Continue shortcut block and test it in an isolated VM with mocked DOM & storage.
const startMarker = "    const CONTINUE_STORAGE_KEY = 'sethiwayLastDestination';";
const endMarker = "    const form = document.getElementById('idea-form');";
const startIdx = mainScript.indexOf(startMarker);
const endIdx = mainScript.indexOf(endMarker);
assert.ok(startIdx !== -1 && endIdx > startIdx, 'Could not locate Continue section boundaries');
const continueBlock = mainScript.slice(startIdx, endIdx);

function makeElement(id) {
    const classes = new Set(id === 'hub-continue' ? ['hidden'] : []);
    const attrs = new Map();
    if (id === 'hub-continue') attrs.set('hidden', '');
    const listeners = new Map();
    return {
        id,
        hidden: id === 'hub-continue',
        textContent: '',
        focusedCount: 0,
        attrs,
        classList: {
            add(...tokens) { tokens.forEach(t => classes.add(t)); },
            remove(...tokens) { tokens.forEach(t => classes.delete(t)); },
            contains(token) { return classes.has(token); }
        },
        setAttribute(name, value) { attrs.set(name, String(value)); },
        getAttribute(name) { return attrs.has(name) ? attrs.get(name) : null; },
        removeAttribute(name) { attrs.delete(name); },
        addEventListener(type, fn) {
            if (!listeners.has(type)) listeners.set(type, []);
            listeners.get(type).push(fn);
        },
        dispatch(type, event = {}) {
            for (const fn of listeners.get(type) || []) fn(event);
        },
        focus() {
            this.focusedCount += 1;
            activeElement = this;
        }
    };
}

let activeElement = null;
const elements = new Map([
    ['hub-continue', makeElement('hub-continue')],
    ['hub-continue-link', makeElement('hub-continue-link')],
    ['hub-continue-label', makeElement('hub-continue-label')],
    ['hub-continue-visit-time', makeElement('hub-continue-visit-time')],
    ['hub-continue-clear', makeElement('hub-continue-clear')],
    ['hub-continue-status', makeElement('hub-continue-status')],
    ['launcher-ticker', makeElement('launcher-ticker')]
]);

const store = new Map([
    ['sethiWatchlist', JSON.stringify(['MSFT', 'AAPL'])]
]);
const windowListeners = new Map();
let fetchCalls = 0;

const RealDate = Date;
const FIXED_NOW = fixtures.reference_now_ms;
class MockDate extends RealDate {
    constructor(...args) {
        if (args.length === 0) super(FIXED_NOW);
        else super(...args);
    }
    static now() { return FIXED_NOW; }
}

const context = {
    URL,
    Intl,
    Date: MockDate,
    Number,
    String,
    JSON,
    Array,
    Map,
    Set,
    Math,
    fetch: () => {
        fetchCalls += 1;
        throw new Error('Unexpected fetch call from Continue logic');
    },
    localStorage: {
        getItem(key) { return store.has(key) ? store.get(key) : null; },
        setItem(key, value) { store.set(key, String(value)); },
        removeItem(key) { store.delete(key); },
        clear() { store.clear(); }
    },
    document: {
        getElementById(id) { return elements.get(id) || null; }
    },
    window: {
        addEventListener(type, fn) {
            if (!windowListeners.has(type)) windowListeners.set(type, []);
            windowListeners.get(type).push(fn);
        }
    },
    launcherTicker: elements.get('launcher-ticker')
};

const instrumented = [
    continueBlock,
    `window.__sw07 = {
        isValidAllowedDestinationHref,
        parseDestinationTimestamp,
        formatLastVisitDate,
        getLastSethiwayDestination,
        renderHubContinue,
        clearHubContinueHistory
    };`
].join('\n');

vm.runInNewContext(instrumented, context, { filename: 'sw07-continue-logic.js' });
const api = context.window.__sw07;
assert.ok(api, 'Expected __sw07 exports');

// 3. First visit: no sethiwayLastDestination -> hidden & empty.
assert.equal(api.getLastSethiwayDestination(), null);
assert.equal(elements.get('hub-continue').hidden, true);
assert.equal(elements.get('hub-continue').classList.contains('hidden'), true);
assert.equal(elements.get('hub-continue').classList.contains('flex'), false);
assert.equal(elements.get('hub-continue-link').getAttribute('href'), '#');
assert.equal(elements.get('hub-continue-visit-time').textContent, '');

// 4. Valid destinations across tools & tickers.
for (const key of ['valid_msft', 'valid_aapl_iso', 'valid_lse_encoded', 'valid_index_caret', 'valid_macro']) {
    const sample = fixtures.history_cases[key];
    store.set('sethiwayLastDestination', JSON.stringify(sample));
    api.renderHubContinue();
    const parsed = api.getLastSethiwayDestination();
    assert.ok(parsed, `Expected ${key} to be accepted`);
    assert.equal(parsed.href, sample.href);
    assert.equal(parsed.label, sample.label);
    assert.equal(parsed.visitText, sample.expected_visit_text);
    assert.equal(parsed.visitIso, sample.expected_visit_iso);

    assert.equal(elements.get('hub-continue').hidden, false);
    assert.equal(elements.get('hub-continue').classList.contains('hidden'), false);
    assert.equal(elements.get('hub-continue').classList.contains('flex'), true);
    assert.equal(elements.get('hub-continue-link').getAttribute('href'), sample.href);
    assert.equal(elements.get('hub-continue-label').textContent, sample.label);
    assert.equal(elements.get('hub-continue-visit-time').textContent, sample.expected_visit_text);
    assert.equal(elements.get('hub-continue-visit-time').getAttribute('datetime'), sample.expected_visit_iso);
}

// 5. Missing, invalid, expired, future dates and unsafe hrefs must hide safely without crashing or "Invalid Date".
const rejectKeys = [
    'missing_date', 'null_date', 'empty_date', 'invalid_string_date',
    'impossible_calendar_date', 'zero_date', 'negative_date',
    'overflow_number_date', 'future_date', 'expired_date',
    'invalid_xss_href', 'disallowed_admin_href', 'missing_label'
];
for (const key of rejectKeys) {
    // First populate a valid entry to ensure renderHubContinue actively resets and hides it.
    store.set('sethiwayLastDestination', JSON.stringify(fixtures.history_cases.valid_msft));
    api.renderHubContinue();
    assert.equal(elements.get('hub-continue').hidden, false);

    store.set('sethiwayLastDestination', JSON.stringify(fixtures.history_cases[key]));
    api.renderHubContinue();
    assert.equal(api.getLastSethiwayDestination(), null, `${key} should be rejected`);
    assert.equal(elements.get('hub-continue').hidden, true, `${key} must hide #hub-continue`);
    assert.equal(elements.get('hub-continue').classList.contains('hidden'), true);
    assert.equal(elements.get('hub-continue').classList.contains('flex'), false);
    assert.equal(elements.get('hub-continue-link').getAttribute('href'), '#');
    assert.equal(elements.get('hub-continue-label').textContent, '');
    assert.equal(elements.get('hub-continue-visit-time').textContent, '');
    assert.equal(elements.get('hub-continue-visit-time').getAttribute('datetime'), null);
}

// Malformed JSON in storage.
store.set('sethiwayLastDestination', '{not-valid-json');
api.renderHubContinue();
assert.equal(elements.get('hub-continue').hidden, true);

// Direct formatter guards.
for (const bad of [null, undefined, '', 'bad', NaN, Infinity, -1, 0, 1e20, {}]) {
    assert.equal(api.formatLastVisitDate(bad), '');
}
assert.equal(api.formatLastVisitDate(Date.UTC(2026, 11, 16, 0, 5)), '16 Dec 2026, 00:05 UTC');

// 6. Clear history removes only sethiwayLastDestination, preserves watchlist, moves focus to #launcher-ticker.
store.set('sethiwayLastDestination', JSON.stringify(fixtures.history_cases.valid_msft));
api.renderHubContinue();
assert.equal(elements.get('hub-continue').hidden, false);

const focusBefore = elements.get('launcher-ticker').focusedCount;
elements.get('hub-continue-clear').dispatch('click');
assert.equal(store.has('sethiwayLastDestination'), false, 'sethiwayLastDestination must be removed');
assert.equal(store.get('sethiWatchlist'), JSON.stringify(['MSFT', 'AAPL']), 'Watchlist must remain intact');
assert.equal(elements.get('hub-continue').hidden, true);
assert.equal(elements.get('hub-continue-status').textContent, 'Continue history cleared.');
assert.equal(elements.get('launcher-ticker').focusedCount, focusBefore + 1, 'Focus must move to launcher input');
assert.equal(activeElement.id, 'launcher-ticker');

// 7. Storage & pageshow events sync state.
store.set('sethiwayLastDestination', JSON.stringify(fixtures.history_cases.valid_msft));
for (const fn of windowListeners.get('pageshow') || []) fn({});
assert.equal(elements.get('hub-continue').hidden, false);

store.clear();
for (const fn of windowListeners.get('storage') || []) fn({ key: null });
assert.equal(elements.get('hub-continue').hidden, true);

assert.equal(fetchCalls, 0, 'No tracking/network requests may be made by Continue logic');
console.log(`SW-07 Node Continue shortcut logic checks passed (${inlineCount} inline script parsed, all edge cases verified).`);
