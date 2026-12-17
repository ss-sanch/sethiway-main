#!/usr/bin/env node
/**
 * SW-05 Node logic checks: exercises the actual ticker-validation, URL handoff,
 * and Market Risk Lab hypothetical-prefill helpers extracted from
 * sethistock.html and sethiquant.html.
 */
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const repoRoot = path.resolve(__dirname, '..');

function extractBetween(text, startMarker, endMarker) {
    const start = text.indexOf(startMarker);
    assert.notEqual(start, -1, `Missing start marker: ${startMarker}`);
    const end = text.indexOf(endMarker, start);
    assert.notEqual(end, -1, `Missing end marker: ${endMarker}`);
    return text.slice(start, end);
}

// 1. Test SethiStock ticker/query validation & Risk Lab URL builder
{
    const stockHtml = fs.readFileSync(path.join(repoRoot, 'sethistock.html'), 'utf8');
    const snippet = extractBetween(
        stockHtml,
        'const SETHISTOCK_VALID_TICKER_RE',
        'function formatSnapshotAge'
    );

    const elements = new Map();
    const linkEl = {
        href: 'sethiquant.html#section-var',
        hidden: true,
        dataset: {},
        attrs: {},
        classList: {
            set: new Set(['hidden']),
            add(...cls) { cls.forEach(c => this.set.add(c)); },
            remove(...cls) { cls.forEach(c => this.set.delete(c)); },
            contains(c) { return this.set.has(c); }
        },
        setAttribute(k, v) { this.attrs[k] = v; },
        removeAttribute(k) { delete this.attrs[k]; }
    };
    elements.set('test-risk-link', linkEl);

    const sandbox = {
        window: { __sethiStockAnalysisSequence: 1 },
        _originalGetElementById: (id) => elements.get(id) || null,
        document: {},
        encodeURIComponent,
    };
    vm.runInNewContext(snippet, sandbox);

    assert.equal(sandbox.isValidStockTicker('MSFT'), true);
    assert.equal(sandbox.isValidStockTicker(' msft '), true);
    assert.equal(sandbox.isValidStockTicker('BRK.B'), true);
    assert.equal(sandbox.isValidStockTicker('VWRP.L'), true);
    assert.equal(sandbox.isValidStockTicker('^GSPC'), true);
    assert.equal(sandbox.isValidStockTicker('USDGBP=X'), true);

    for (const bad of ['', '   ', 'INVALID!!!', '<script>', 'MSFT?a=1', 'FOO BAR', '---', 'A'.repeat(21)]) {
        assert.equal(sandbox.isValidStockTicker(bad), false, `Expected invalid ticker: ${JSON.stringify(bad)}`);
    }

    assert.equal(sandbox.isAcceptableStockQuery('MSFT'), true);
    assert.equal(sandbox.isAcceptableStockQuery('Apple'), true);
    assert.equal(sandbox.isAcceptableStockQuery('AT&T'), true);
    assert.equal(sandbox.isAcceptableStockQuery('Alphabet Inc.'), true);
    for (const badQuery of ['', '   ', 'INVALID!!!', '<script>alert(1)</script>', 'MSFT;drop', '---']) {
        assert.equal(sandbox.isAcceptableStockQuery(badQuery), false, `Expected rejected query: ${JSON.stringify(badQuery)}`);
    }

    assert.equal(sandbox.buildMarketRiskLabHref('msft'), 'sethiquant.html?ticker=MSFT#section-var');
    assert.equal(sandbox.buildMarketRiskLabHref('VWRP.L'), 'sethiquant.html?ticker=VWRP.L#section-var');
    assert.equal(sandbox.buildMarketRiskLabHref('INVALID!!!'), 'sethiquant.html#section-var');
    assert.equal(sandbox.buildMarketRiskLabHref(''), 'sethiquant.html#section-var');

    // Sequence guard: stale sequence must not override newer search
    sandbox.window.__sethiStockAnalysisSequence = 2;
    sandbox.setValidatedRiskTicker('MSFT', 1);
    assert.equal(linkEl.hidden, true);
    assert.equal(linkEl.href, 'sethiquant.html#section-var');

    sandbox.setValidatedRiskTicker('MSFT', 2);
    assert.equal(linkEl.hidden, false);
    assert.equal(linkEl.href, 'sethiquant.html?ticker=MSFT#section-var');
    assert.equal(linkEl.dataset.validatedTicker, 'MSFT');

    sandbox.setValidatedRiskTicker('', 2);
    assert.equal(linkEl.hidden, true);
    assert.equal(linkEl.href, 'sethiquant.html#section-var');
    assert.equal(linkEl.dataset.validatedTicker, undefined);
}

// 2. Test SethiQuant Market Risk Lab prefill & portfolio protection helpers
{
    const quantHtml = fs.readFileSync(path.join(repoRoot, 'sethiquant.html'), 'utf8');
    const snippet = extractBetween(
        quantHtml,
        'const RISK_TICKER_RE',
        'function readRawRiskPositionRows'
    );

    const store = new Map();
    const bannerEl = { hidden: true, className: '' };
    const badgeEl = { textContent: '', className: '' };
    const messageEl = { textContent: '' };
    const resetBtnEl = { textContent: '', hidden: true };
    const positionsEl = { innerHTML: '', children: [] };
    const weightSummaryEl = { textContent: '', className: '' };
    const riskErrorEl = { classList: { add() {} } };

    const domMap = {
        'risk-prefill-banner': bannerEl,
        'risk-prefill-badge': badgeEl,
        'risk-prefill-message': messageEl,
        'risk-prefill-reset': resetBtnEl,
        'positions': positionsEl,
        'positions-weight-total': weightSummaryEl,
        'risk-error': riskErrorEl,
    };

    const sandbox = {
        URLSearchParams,
        window: { location: { search: '?ticker=MSFT' } },
        sessionStorage: {
            getItem: (k) => (store.has(k) ? store.get(k) : null),
            setItem: (k, v) => store.set(k, String(v)),
            removeItem: (k) => store.delete(k),
        },
        document: {
            getElementById: (id) => domMap[id] || null,
        },
        renderPositions(arr) {
            positionsEl.rendered = arr;
        },
    };

    vm.runInNewContext(snippet, sandbox);

    // Hypothetical positions for MSFT: 4 distinct tickers, sum = 100
    const msftHypo = sandbox.buildHypotheticalRiskPositions('msft');
    assert.equal(msftHypo.length, 4);
    assert.equal(msftHypo[0][0], 'MSFT');
    assert.equal(new Set(msftHypo.map(r => r[0])).size, 4);
    assert.equal(msftHypo.reduce((s, r) => s + r[1], 0), 100);

    // Hypothetical positions for AAPL (already in diversifiers): no duplicate AAPL, sum = 100
    const aaplHypo = sandbox.buildHypotheticalRiskPositions('AAPL');
    assert.equal(aaplHypo.length, 4);
    assert.equal(aaplHypo[0][0], 'AAPL');
    assert.equal(new Set(aaplHypo.map(r => r[0])).size, 4);
    assert.equal(aaplHypo.reduce((s, r) => s + r[1], 0), 100);

    // Invalid ticker rejected
    assert.equal(sandbox.buildHypotheticalRiskPositions('INVALID!!!'), null);
    assert.equal(sandbox.applyHypotheticalTickerExample('INVALID!!!'), false);
    assert.equal(bannerEl.hidden, false);
    assert.match(badgeEl.textContent, /Invalid ticker/i);

    // Valid MSFT prefill when no existing positions
    assert.equal(sandbox.applyHypotheticalTickerExample('MSFT'), true);
    assert.equal(positionsEl.rendered[0][0], 'MSFT');
    assert.match(badgeEl.textContent, /Hypothetical example/i);
    assert.equal(store.size, 0, 'Hypothetical example must not be saved as real holdings');

    // Reset back to starter
    sandbox.resetRiskStarterPortfolio();
    assert.equal(positionsEl.rendered[0][0], 'AAPL');
    assert.equal(bannerEl.hidden, true);

    // Existing saved positions must never be overwritten
    sandbox.saveRiskPositions('imported', [['NVDA', 60], ['VWRP.L', 40]]);
    assert.equal(sandbox.hasExistingRiskPositions(), true);
    assert.equal(sandbox.applyHypotheticalTickerExample('MSFT'), false);
    assert.equal(positionsEl.rendered[0][0], 'AAPL', 'Existing portfolio guard prevented overwrite');
    assert.match(badgeEl.textContent, /Existing portfolio kept/i);
}

console.log('SW-05 Node ticker validation & Risk Lab prefill checks passed.');
