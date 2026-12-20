#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const REPO_ROOT = path.resolve(__dirname, '..');
const HTML_PATH = path.join(REPO_ROOT, 'sethistock.html');
const FIXTURES_PATH = path.join(REPO_ROOT, 'tests', 'fixtures', 'sw02-recovery-fixtures.json');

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
        },
        toArray() {
            return Array.from(set);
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

function loadHelpersFromHtml() {
    const html = fs.readFileSync(HTML_PATH, 'utf8');
    const scriptMatches = Array.from(html.matchAll(/<script(?:\s+[^>]*)?>([\s\S]*?)<\/script>/gi));
    const mainScript = scriptMatches
        .map(match => match[1])
        .find(src => src.includes('function extractPayloadTimestamp') && src.includes('function resolveAnalysisMarketState'));

    assert.ok(mainScript, 'Expected main inline script with SW-02 price/status helpers in sethistock.html');

    const startIdx = mainScript.indexOf('function formatSnapshotAge');
    const endIdx = mainScript.indexOf('function hideErrorBanner');
    assert.ok(startIdx >= 0 && endIdx > startIdx, 'Expected helper function range in sethistock.html');

    const helperBlock = mainScript.slice(startIdx, endIdx);
    const labelEl = createFakeElement('market-data-label');
    const chipEl = createFakeElement('market-data-status');
    const elements = {
        'market-data-label': labelEl,
        'market-data-status': chipEl
    };

    const sandbox = {
        Date,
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
        '\n;this.__exported = { formatSnapshotAge, formatMarketTimestamp, parsePositivePrice, isValidTimestampValue, pickFirstValidTimestamp, formatPriceChange, isCachedOrStalePayload, hasNonQuoteTimestamp, extractPayloadTimestamp, resolveAnalysisMarketState, setMarketDataStatus };',
        sandbox
    );

    return { helpers: sandbox.__exported, labelEl, chipEl };
}

function run() {
    const fixtures = JSON.parse(fs.readFileSync(FIXTURES_PATH, 'utf8'));
    const { helpers, labelEl, chipEl } = loadHelpersFromHtml();

    const cachedQuote = fixtures.quotes.MSFT_CACHED;
    const cachedTs = helpers.extractPayloadTimestamp(cachedQuote);
    assert.equal(cachedTs, '2026-12-15T10:30:00Z');
    assert.equal(helpers.isCachedOrStalePayload(cachedQuote), true);

    const priorCachedQuote = {
        price: cachedQuote.current_price,
        change: cachedQuote.change,
        pctChange: cachedQuote.pct_change,
        isCached: true,
        timestamp: cachedTs,
        unknownQuoteTime: false
    };

    // 1. MSFT_CACHED first, then normal MSFT analysis with missing, null, or zero current_price
    for (const variant of ['missing', 'null', 'zero']) {
        const analysis = JSON.parse(JSON.stringify(fixtures.stocks.MSFT));
        if (variant === 'missing') delete analysis.current_price;
        else if (variant === 'null') analysis.current_price = null;
        else analysis.current_price = 0;

        const resolved = helpers.resolveAnalysisMarketState({
            analysisPayload: analysis,
            priorQuoteState: priorCachedQuote
        });

        assert.equal(resolved.ok, true, `${variant}: resolved must succeed via cached fallback`);
        assert.equal(resolved.usedFallbackPrice, true, `${variant}: must record fallback price`);
        assert.equal(resolved.price, 421.1, `${variant}: must retain $421.10 cached price`);
        assert.equal(resolved.isCached, true, `${variant}: must retain cached source`);
        assert.equal(resolved.mode, 'cached-fallback', `${variant}: must use cached-fallback mode`);
        assert.equal(resolved.timestamp, '2026-12-15T10:30:00Z', `${variant}: must retain 10:30 UTC timestamp`);

        helpers.setMarketDataStatus(resolved.mode, resolved.timestamp, { unknownQuoteTime: resolved.unknownQuoteTime });
        assert.equal(labelEl.textContent, 'Market Data', `${variant}: label must stay Market Data`);
        assert.equal(chipEl.dataset.statusMode, 'cached-fallback');
        assert.equal(chipEl.dataset.timestamp, '2026-12-15T10:30:00Z');
        assert.match(chipEl.textContent, /^Cached · 15 Dec 2026, 10:30 UTC/);
        assert.doesNotMatch(chipEl.textContent, /Live/i);
    }

    // 2. MSFT_CACHED first, then valid fresh $428.50 analysis replaces cached price cleanly
    {
        const freshAnalysis = JSON.parse(JSON.stringify(fixtures.stocks.MSFT));
        const resolvedFresh = helpers.resolveAnalysisMarketState({
            analysisPayload: freshAnalysis,
            priorQuoteState: priorCachedQuote
        });
        assert.equal(resolvedFresh.ok, true);
        assert.equal(resolvedFresh.usedFallbackPrice, false);
        assert.equal(resolvedFresh.price, 428.5);
        assert.equal(resolvedFresh.isCached, false);
        assert.equal(resolvedFresh.mode, 'live');
        assert.equal(resolvedFresh.timestamp, null);

        helpers.setMarketDataStatus(resolvedFresh.mode, resolvedFresh.timestamp, { unknownQuoteTime: resolvedFresh.unknownQuoteTime });
        assert.equal(labelEl.textContent, 'Live Market Data');
        assert.equal(chipEl.dataset.statusMode, 'live');
        assert.equal(chipEl.dataset.timestamp, undefined);
        assert.match(chipEl.innerHTML, />Live</);
    }

    // 3. Timestamp helper: newer 16:00 chart or analysis timestamp never advances 10:30 quote
    {
        const snap = fixtures.snapshots.MSFT_QUOTE_1030_CHART_1600;
        assert.equal(
            helpers.extractPayloadTimestamp(snap.quote_payload, snap),
            '2026-12-15T10:30:00Z',
            '16:00 chart/analysis timestamp must not advance 10:30 quote time'
        );
        assert.equal(
            helpers.extractPayloadTimestamp(snap.analysis_payload, snap),
            '2026-12-15T10:30:00Z',
            'snapshot quote_updated_at 10:30 must win over 16:00 chart/analysis timestamps'
        );
        assert.equal(
            helpers.extractPayloadTimestamp(cachedQuote, {
                chart_updated_at: '2026-12-15T16:00:00Z',
                analysis_updated_at: '2026-12-15T16:00:00Z',
                updated_at: '2026-12-15T16:00:00Z'
            }),
            '2026-12-15T10:30:00Z',
            'payload updated_at 10:30 must win over snapshot chart/analysis/row 16:00 timestamps'
        );
        assert.equal(
            helpers.extractPayloadTimestamp({
                current_price: 421.1,
                quote_updated_at: '2026-12-15T10:30:00Z',
                chart_updated_at: '2026-12-15T16:00:00Z',
                analysis_updated_at: '2026-12-15T16:00:00Z',
                updated_at: '2026-12-15T16:00:00Z'
            }),
            '2026-12-15T10:30:00Z',
            'explicit quote_updated_at 10:30 must win over newer payload timestamps'
        );
    }

    // 4. With only a chart timestamp, return null and display unknown quote time
    {
        const chartOnlySnap = fixtures.snapshots.MSFT_CHART_ONLY_1600;
        const ts = helpers.extractPayloadTimestamp(chartOnlySnap.quote_payload, chartOnlySnap);
        assert.equal(ts, null, 'chart-only snapshot must return null quote timestamp');
        assert.equal(
            helpers.extractPayloadTimestamp({ chart_updated_at: '2026-12-15T16:00:00Z' }),
            null,
            'chart-only payload must return null quote timestamp'
        );
        assert.equal(
            helpers.extractPayloadTimestamp(null, {
                chart_updated_at: '2026-12-15T16:00:00Z',
                updated_at: '2026-12-15T16:00:00Z'
            }),
            null,
            'row updated_at alongside chart_updated_at without quote_updated_at must return null'
        );

        helpers.setMarketDataStatus('cached-fallback', ts, { unknownQuoteTime: true });
        assert.equal(labelEl.textContent, 'Market Data');
        assert.equal(chipEl.dataset.timestamp, undefined);
        assert.equal(chipEl.textContent, 'Cached · quote time unknown');
        assert.doesNotMatch(chipEl.textContent, /16:00/);
        assert.doesNotMatch(chipEl.textContent, /Live/i);
    }

    // 5. Normal analysis with null price after live quote retains live quote + its quote timestamp
    {
        const analysis = JSON.parse(JSON.stringify(fixtures.stocks.MSFT));
        analysis.current_price = null;
        analysis.chart_updated_at = '2026-12-15T16:00:00Z';

        const resolved = helpers.resolveAnalysisMarketState({
            analysisPayload: analysis,
            priorQuoteState: {
                price: 428.5,
                change: 4.15,
                pctChange: 0.98,
                isCached: false,
                timestamp: '2026-12-15T10:30:00Z',
                unknownQuoteTime: false
            }
        });
        assert.equal(resolved.price, 428.5);
        assert.equal(resolved.isCached, false);
        assert.equal(resolved.timestamp, '2026-12-15T10:30:00Z');
        assert.equal(resolved.mode, 'live');
    }

    console.log('SW-02 Node price/status/timestamp regression checks passed.');
}

run();
