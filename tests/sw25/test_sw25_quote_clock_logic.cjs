#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const REPO_ROOT = path.resolve(__dirname, '..', '..');
const HTML_PATH = path.join(REPO_ROOT, 'sethistock.html');
const FROZEN_NOW_ISO = '2026-12-21T12:00:00Z';
const FROZEN_NOW_MS = Date.parse(FROZEN_NOW_ISO);

function createClassList() {
    const set = new Set();
    return {
        add(...items) {
            items.forEach(item => set.add(item));
        },
        remove(...items) {
            items.forEach(item => set.delete(item));
        },
        contains(item) {
            return set.has(item);
        }
    };
}

function createFakeElement(id) {
    return {
        id,
        textContent: '',
        innerHTML: '',
        title: '',
        dataset: {},
        classList: createClassList(),
        removeAttribute(attr) {
            if (attr === 'title') this.title = '';
        }
    };
}

function stripTags(html) {
    return String(html || '').replace(/<[^>]*>/g, '').trim();
}

function loadHelpersWithFrozenClock(nowMs) {
    const html = fs.readFileSync(HTML_PATH, 'utf8');
    const scriptMatches = Array.from(html.matchAll(/<script(?:\s+[^>]*)?>([\s\S]*?)<\/script>/gi));
    const mainScript = scriptMatches
        .map(match => match[1])
        .find(src => src.includes('function extractPayloadTimestamp') && src.includes('function resolveAnalysisMarketState'));

    assert.ok(mainScript, 'Expected main inline script with timestamp helpers in sethistock.html');

    const startIdx = mainScript.indexOf('function formatSnapshotAge');
    const endIdx = mainScript.indexOf('function hideErrorBanner');
    assert.ok(startIdx >= 0 && endIdx > startIdx, 'Expected helper block range in sethistock.html');

    const helperBlock = mainScript.slice(startIdx, endIdx);
    const labelEl = createFakeElement('market-data-label');
    const chipEl = createFakeElement('market-data-status');
    const elements = {
        'market-data-label': labelEl,
        'market-data-status': chipEl
    };

    const RealDate = Date;
    function FrozenDate(...args) {
        if (!new.target) return new RealDate(nowMs).toString();
        if (args.length === 0) return new RealDate(nowMs);
        return new RealDate(...args);
    }
    FrozenDate.now = () => nowMs;
    FrozenDate.parse = RealDate.parse.bind(RealDate);
    FrozenDate.UTC = RealDate.UTC.bind(RealDate);
    FrozenDate.prototype = RealDate.prototype;

    const sandbox = {
        Date: FrozenDate,
        Number,
        String,
        Boolean,
        Array,
        Object,
        Math,
        Intl,
        _originalGetElementById(id) {
            return elements[id] || null;
        },
        document: {
            getElementById(id) {
                return elements[id] || null;
            }
        }
    };

    vm.runInNewContext(
        helperBlock +
        '\n;this.__exported = { QUOTE_TIMESTAMP_MAX_FUTURE_SKEW_MS, formatSnapshotAge, formatMarketTimestamp, parsePlausibleQuoteTimestampMs, isPlausibleQuoteTimestamp, isValidTimestampValue, hasQuoteTimestampField, extractPayloadTimestamp, resolveAnalysisMarketState, setMarketDataStatus };',
        sandbox
    );

    return { helpers: sandbox.__exported, labelEl, chipEl };
}

function run() {
    const { helpers, labelEl, chipEl } = loadHelpersWithFrozenClock(FROZEN_NOW_MS);
    const futureOneDay = '2026-12-22T12:00:00Z';
    const futureFiveMin = '2026-12-21T12:05:00Z';
    const futureFiveMinOneSec = '2026-12-21T12:05:01Z';
    const futureOneHour = '2026-12-21T13:00:00Z';
    const olderQuoteUtc = '2026-12-15T10:30:00Z';
    const newerFutureChartUtc = '2026-12-22T16:00:00Z';
    const validRecentUtc = '2026-12-21T11:55:00Z';
    const validOffsetUtc = '2026-12-15T05:30:00-05:00';

    assert.equal(helpers.QUOTE_TIMESTAMP_MAX_FUTURE_SKEW_MS, 5 * 60 * 1000);

    // 1. Quote one day ahead is rejected everywhere and shows unknown quote time.
    assert.equal(helpers.isPlausibleQuoteTimestamp(futureOneDay), false);
    assert.equal(helpers.parsePlausibleQuoteTimestampMs(futureOneDay), null);
    assert.equal(helpers.formatSnapshotAge(futureOneDay), '');
    assert.equal(helpers.formatMarketTimestamp(futureOneDay), '');

    assert.equal(
        helpers.extractPayloadTimestamp({
            ticker: 'MSFT',
            current_price: 421.1,
            cached: true,
            updated_at: futureOneDay,
            fetched_at: olderQuoteUtc
        }),
        null,
        'Future updated_at must return null and must not fall back to fetched_at'
    );
    assert.equal(
        helpers.extractPayloadTimestamp(
            { quote_updated_at: futureOneDay, updated_at: olderQuoteUtc, current_price: 421.1, cached: true },
            { quote_updated_at: olderQuoteUtc, chart_updated_at: '2026-12-21T11:00:00Z' }
        ),
        null,
        'Future explicit quote_updated_at must not be masked by fallback timestamps'
    );

    const futureCachedResolved = helpers.resolveAnalysisMarketState({
        analysisPayload: {
            ticker: 'MSFT',
            current_price: 421.1,
            change: -1.25,
            pct_change: -0.3,
            _meta: { served_from_cache: true, cached_at: futureOneDay }
        }
    });
    assert.equal(futureCachedResolved.price, 421.1);
    assert.equal(futureCachedResolved.isCached, true);
    assert.equal(futureCachedResolved.mode, 'cached-complete');
    assert.equal(futureCachedResolved.timestamp, null);
    assert.equal(futureCachedResolved.unknownQuoteTime, true);

    const futurePriorResolved = helpers.resolveAnalysisMarketState({
        analysisPayload: { ticker: 'MSFT', current_price: null },
        priorQuoteState: {
            price: 421.1,
            change: -1.25,
            pctChange: -0.3,
            isCached: true,
            timestamp: futureOneDay,
            unknownQuoteTime: false
        }
    });
    assert.equal(futurePriorResolved.price, 421.1);
    assert.equal(futurePriorResolved.isCached, true);
    assert.equal(futurePriorResolved.mode, 'cached-fallback');
    assert.equal(futurePriorResolved.timestamp, null);
    assert.equal(futurePriorResolved.unknownQuoteTime, true);

    const futureLiveResolved = helpers.resolveAnalysisMarketState({
        analysisPayload: {
            ticker: 'MSFT',
            current_price: 428.5,
            change: 4.15,
            pct_change: 0.98,
            updated_at: futureOneDay,
            _meta: { served_from_cache: false }
        }
    });
    assert.equal(futureLiveResolved.price, 428.5);
    assert.equal(futureLiveResolved.isCached, false);
    assert.equal(futureLiveResolved.mode, 'live');
    assert.equal(futureLiveResolved.timestamp, null);
    assert.equal(futureLiveResolved.unknownQuoteTime, true);

    for (const [mode, expectedLabel, expectedText] of [
        ['cached', 'Market Data', 'Cached · quote time unknown · updating'],
        ['cached-fallback', 'Market Data', 'Cached · quote time unknown'],
        ['cached-complete', 'Market Data', 'Cached · quote time unknown'],
        ['price-live', 'Live Market Data', 'Live price · quote time unknown · analytics updating'],
        ['price-live-partial', 'Live Market Data', 'Live price · quote time unknown · analytics unavailable'],
        ['live', 'Live Market Data', 'Live · quote time unknown']
    ]) {
        helpers.setMarketDataStatus(mode, futureOneDay);
        assert.equal(labelEl.textContent, expectedLabel, `${mode}: wrong label`);
        const rendered = mode === 'cached' || mode === 'price-live' || mode === 'live'
            ? stripTags(chipEl.innerHTML)
            : chipEl.textContent;
        assert.equal(rendered, expectedText, `${mode}: wrong status text`);
        assert.equal(chipEl.dataset.timestamp, undefined, `${mode}: future data-timestamp must be cleared`);
        assert.equal(chipEl.title, '', `${mode}: future title must be cleared`);
        assert.doesNotMatch(rendered, /22 Dec|just now/i, `${mode}: leaked future date or just now`);
    }

    // 2. Clock skew tolerance boundary (5 min allowed without "just now"; >5 min rejected).
    assert.equal(helpers.isPlausibleQuoteTimestamp(futureFiveMin), true);
    assert.equal(helpers.formatSnapshotAge(futureFiveMin), '');
    assert.equal(helpers.formatMarketTimestamp(futureFiveMin), '21 Dec 2026, 12:05 UTC');
    helpers.setMarketDataStatus('cached-fallback', futureFiveMin);
    assert.equal(chipEl.textContent, 'Cached · 21 Dec 2026, 12:05 UTC');
    assert.equal(chipEl.dataset.timestamp, futureFiveMin);
    assert.doesNotMatch(chipEl.textContent, /just now/i);

    for (const rejectedFuture of [futureFiveMinOneSec, futureOneHour, futureOneDay]) {
        assert.equal(helpers.isPlausibleQuoteTimestamp(rejectedFuture), false, `Must reject ${rejectedFuture}`);
        helpers.setMarketDataStatus('cached-fallback', rejectedFuture);
        assert.equal(chipEl.textContent, 'Cached · quote time unknown');
        assert.equal(chipEl.dataset.timestamp, undefined);
    }

    // 3. Invalid, calendar-rollover and missing dates.
    const invalidDates = [
        null,
        undefined,
        '',
        '   ',
        'not-a-date',
        '2026-13-01T00:00:00Z',
        '2026-02-30T10:00:00Z',
        '2026-02-29T10:00:00Z',
        '2026-12-15T25:00:00Z',
        '2026-12-15T10:30:00+25:00',
        '2026',
        '12345',
        1797854400000
    ];
    for (const bad of invalidDates) {
        assert.equal(helpers.isPlausibleQuoteTimestamp(bad), false, `Expected invalid date rejected: ${String(bad)}`);
        assert.equal(helpers.formatMarketTimestamp(bad), '', `Expected empty formatted time for ${String(bad)}`);
        assert.equal(helpers.formatSnapshotAge(bad), '', `Expected empty age for ${String(bad)}`);
        helpers.setMarketDataStatus('cached-fallback', bad);
        assert.equal(chipEl.textContent, 'Cached · quote time unknown', `Expected unknown status for ${String(bad)}`);
        assert.equal(chipEl.dataset.timestamp, undefined);
        assert.equal(labelEl.textContent, 'Market Data');
    }

    // Valid leap-year date still accepted.
    assert.equal(helpers.isValidTimestampValue('2024-02-29T10:00:00Z'), true);
    assert.equal(helpers.isPlausibleQuoteTimestamp('2024-02-29T10:00:00Z'), true);

    // Invalid live timestamp shows unknown quote time; absent live timestamp preserves SW-02 "Live".
    const invalidLive = helpers.resolveAnalysisMarketState({
        analysisPayload: { ticker: 'MSFT', current_price: 428.5, updated_at: '2026-02-30T10:00:00Z' }
    });
    assert.equal(invalidLive.unknownQuoteTime, true);
    helpers.setMarketDataStatus(invalidLive.mode, invalidLive.timestamp, { unknownQuoteTime: invalidLive.unknownQuoteTime });
    assert.equal(stripTags(chipEl.innerHTML), 'Live · quote time unknown');

    const untimestampedLive = helpers.resolveAnalysisMarketState({
        analysisPayload: { ticker: 'MSFT', current_price: 428.5 }
    });
    assert.equal(untimestampedLive.unknownQuoteTime, false);
    helpers.setMarketDataStatus(untimestampedLive.mode, untimestampedLive.timestamp, { unknownQuoteTime: untimestampedLive.unknownQuoteTime });
    assert.equal(stripTags(chipEl.innerHTML), 'Live');

    // Invalid explicit quote_updated_at must not fall back to another field.
    assert.equal(
        helpers.extractPayloadTimestamp(
            { quote_updated_at: 'not-a-date', current_price: 421.1, cached: true },
            { quote_updated_at: olderQuoteUtc, updated_at: olderQuoteUtc }
        ),
        null
    );

    // 4. Older cached quote with newer or future chart time keeps quote time.
    const olderWithFutureChart = {
        ticker: 'MSFT',
        quote_updated_at: olderQuoteUtc,
        chart_updated_at: newerFutureChartUtc,
        analysis_updated_at: newerFutureChartUtc,
        updated_at: newerFutureChartUtc,
        quote_payload: { ticker: 'MSFT', current_price: 421.1, cached: true }
    };
    const preservedTs = helpers.extractPayloadTimestamp(olderWithFutureChart.quote_payload, olderWithFutureChart);
    assert.equal(preservedTs, olderQuoteUtc);
    helpers.setMarketDataStatus('cached-fallback', preservedTs, { unknownQuoteTime: false });
    assert.equal(chipEl.textContent, 'Cached · 15 Dec 2026, 10:30 UTC (6d ago)');
    assert.equal(chipEl.dataset.timestamp, olderQuoteUtc);
    assert.doesNotMatch(chipEl.textContent, /22 Dec|16:00/);

    // Chart-only snapshot with future chart_updated_at must return null and not fall back to row updated_at.
    assert.equal(
        helpers.extractPayloadTimestamp(
            { ticker: 'MSFT', current_price: 421.1, cached: true },
            { chart_updated_at: newerFutureChartUtc, updated_at: olderQuoteUtc }
        ),
        null
    );

    // 5. Valid UTC quote (past, exact now, offset).
    assert.equal(helpers.formatSnapshotAge(FROZEN_NOW_ISO), 'just now');
    helpers.setMarketDataStatus('cached-fallback', FROZEN_NOW_ISO);
    assert.equal(chipEl.textContent, 'Cached · 21 Dec 2026, 12:00 UTC (just now)');
    assert.equal(chipEl.dataset.timestamp, FROZEN_NOW_ISO);

    helpers.setMarketDataStatus('cached-complete', validRecentUtc);
    assert.equal(chipEl.textContent, 'Cached · 21 Dec 2026, 11:55 UTC (5m ago)');
    assert.equal(chipEl.dataset.timestamp, validRecentUtc);

    helpers.setMarketDataStatus('live', validRecentUtc);
    assert.equal(labelEl.textContent, 'Live Market Data');
    assert.equal(stripTags(chipEl.innerHTML), 'Live · 21 Dec 2026, 11:55 UTC');
    assert.equal(chipEl.dataset.timestamp, validRecentUtc);

    helpers.setMarketDataStatus('cached-fallback', validOffsetUtc);
    assert.equal(chipEl.textContent, 'Cached · 15 Dec 2026, 10:30 UTC (6d ago)');
    assert.equal(chipEl.dataset.timestamp, validOffsetUtc);

    console.log('SW-25 Node quote clock logic checks passed (5 suites).');
}

run();
