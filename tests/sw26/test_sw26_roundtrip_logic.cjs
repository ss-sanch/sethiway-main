#!/usr/bin/env node
'use strict';

/**
 * SW-26 Node logic verification: SethiPortfolio -> Market Risk Lab round-trip.
 *
 * Extracts real code blocks from sethiportfolio.html and sethiquant.html on
 * gemini/sw-16-import (46689f30cbf2aac4eb4b9dfde17435bba70a3548) without modifying
 * application files. Compares holdings, invested capital, normalisation, storage
 * persistence, and validation parity across:
 *   - 60/40 (MSFT 60%, AAPL 40%, 0% cash)
 *   - Reversed 40/60 (AAPL 40%, MSFT 60%, 0% cash)
 *   - 60/20 + 20 cash (MSFT 60%, AAPL 20%, 20% cash)
 *   - Invalid under-100 zero cash (MSFT 60%, AAPL 20%, 0% cash)
 *   - Invalid null weight (MSFT 60%, AAPL null, 0% cash)
 *
 * Exits non-zero if any round-trip invariant fails or a documented discrepancy
 * stops reproducing unexpectedly.
 */

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '../..');
const FIXTURES = JSON.parse(
    fs.readFileSync(path.join(__dirname, 'fixtures/sw26-roundtrip-fixtures.json'), 'utf8')
);
const PORTFOLIO_HTML = fs.readFileSync(path.join(ROOT, 'sethiportfolio.html'), 'utf8');
const QUANT_HTML = fs.readFileSync(path.join(ROOT, 'sethiquant.html'), 'utf8');

function extractSlice(source, startMarker, endMarker, label) {
    const start = source.indexOf(startMarker);
    if (start === -1) throw new Error(`Start marker not found for ${label}: ${startMarker}`);
    const end = source.indexOf(endMarker, start);
    if (end === -1) throw new Error(`End marker not found for ${label}: ${endMarker}`);
    return source.slice(start, end);
}

function loadPortfolioHelpers() {
    const fmtBlock = extractSlice(PORTFOLIO_HTML, '    const fmtGBP =', '    function rangeStartIndex', 'fmt helpers');
    const holdingsBlock = extractSlice(PORTFOLIO_HTML, '    function renderHoldings(snapshot)', '\n\n    function exposurePercent', 'renderHoldings');
    const hasDataBlock = extractSlice(PORTFOLIO_HTML, '    function hasPortfolioData(payload, performance)', '    function readPortfolioCache', 'hasPortfolioData');

    const elements = new Map();
    const getEl = id => {
        if (!elements.has(id)) {
            elements.set(id, { id, textContent: '', innerHTML: '' });
        }
        return elements.get(id);
    };
    let lastPieCall = null;
    const context = {
        Intl,
        Number,
        Array,
        Object,
        String,
        Math,
        encodeURIComponent,
        document: { getElementById: getEl },
        Plotly: {
            react: (id, data, layout, config) => {
                lastPieCall = { id, data: JSON.parse(JSON.stringify(data)), layout, config };
            },
        },
        updateExpandableList: () => {},
        console,
    };
    vm.createContext(context);
    vm.runInContext(`${fmtBlock}\n${holdingsBlock}\n${hasDataBlock}`, context);
    return {
        renderHoldings: snapshot => {
            elements.clear();
            lastPieCall = null;
            context.renderHoldings(snapshot);
            return {
                largestPosition: getEl('largest-position').textContent,
                holdingsCount: getEl('holdings-count').textContent,
                holdingsTableHtml: getEl('holdings-table').innerHTML,
                pieTrace: lastPieCall ? lastPieCall.data[0] : null,
            };
        },
        hasPortfolioData: (payload, performance) => context.hasPortfolioData(payload, performance),
    };
}

function loadQuantHelpers() {
    const riskReLine = extractSlice(QUANT_HTML, '        const RISK_TICKER_RE =', '        const DEFAULT_STARTER_POSITIONS', 'RISK_TICKER_RE');
    const parseTickerBlock = extractSlice(QUANT_HTML, '        function parseValidatedRiskTicker(raw)', '        const validatedTickerQuery', 'parseValidatedRiskTicker');
    const storageBlock = extractSlice(QUANT_HTML, '        function readSavedRiskPositions()', '        function hasExistingRiskPositions', 'risk storage helpers');
    const validateBlock = extractSlice(QUANT_HTML, '        function parseFiniteImportNumber(raw)', '        function hasPriorValidRiskBook', 'validatePortfolioImportSnapshot');

    const store = new Map();
    const context = {
        Number,
        Array,
        Object,
        String,
        Set,
        Math,
        Date,
        JSON,
        sessionStorage: {
            getItem: k => (store.has(k) ? store.get(k) : null),
            setItem: (k, v) => store.set(k, String(v)),
            removeItem: k => store.delete(k),
        },
    };
    vm.createContext(context);
    vm.runInContext(`${riskReLine}\n${parseTickerBlock}\n${storageBlock}\n${validateBlock}`, context);
    return {
        validate: payload => JSON.parse(JSON.stringify(context.validatePortfolioImportSnapshot(payload))),
        save: (source, pos) => context.saveRiskPositions(source, pos),
        readSaved: () => JSON.parse(JSON.stringify(context.readSavedRiskPositions())),
        rawStorage: key => (store.has(key) ? store.get(key) : null),
        clearStorage: () => store.clear(),
    };
}

function extractHandoffLinks() {
    const matches = [...PORTFOLIO_HTML.matchAll(/href="(sethiquant\.html\?[^"]+)"/g)];
    return matches.map(m => m[1]);
}

const results = [];
const discrepancies = [];

function record(name, status, detail) {
    results.push({ name, status, detail });
    console.log(`[${status}] ${name}: ${detail}`);
}

function run() {
    const portfolio = loadPortfolioHelpers();
    const quant = loadQuantHelpers();
    const perf = FIXTURES.performance;

    // 1. Check handoff links in sethiportfolio.html
    const links = extractHandoffLinks();
    assert.deepEqual(links, [
        'sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var',
        'sethiquant.html?portfolio=fundamental&source=sethiportfolio-analytics#section-var',
    ]);
    record('handoff_links', 'PASS', `2 links carry portfolio=fundamental and #section-var (${links.join(', ')})`);

    // Check whether sethiquant.html reads the `source` query parameter
    const readsSourceParam = QUANT_HTML.includes("urlParams.get('source')") || QUANT_HTML.includes('urlParams.get("source")');
    assert.equal(readsSourceParam, false);
    discrepancies.push({
        id: 'D4',
        area: 'Query param telemetry/context',
        detail: 'sethiportfolio.html passes source=sethiportfolio-risk / source=sethiportfolio-analytics, but sethiquant.html never reads urlParams.get("source").',
    });
    record('handoff_source_param', 'DISCREPANCY', 'D4: sethiquant.html ignores ?source= from sethiportfolio.html links');

    // 2. 60/40 comparison
    const p6040 = FIXTURES.portfolios.sixty_forty;
    assert.equal(portfolio.hasPortfolioData(p6040, perf), true);
    const view6040 = portfolio.renderHoldings(p6040.snapshot);
    const imp6040 = quant.validate(p6040);
    assert.equal(view6040.largestPosition, 'MSFT · 60.00%');
    assert.equal(view6040.holdingsCount, '2 positions');
    assert.deepEqual(view6040.pieTrace.labels, ['MSFT', 'AAPL']);
    assert.deepEqual(view6040.pieTrace.values, [60, 40]);
    assert.deepEqual(imp6040.positions, [['MSFT', 60], ['AAPL', 40]]);
    assert.equal(imp6040.investedWeight, 100);
    assert.equal(imp6040.cashWeight, 0);
    assert.equal(imp6040.riskyCapital, 100000);
    record('roundtrip_60_40', 'PASS', 'Portfolio MSFT 60% / AAPL 40% (£100,000) == Risk Lab MSFT 60% / AAPL 40% (£100,000); largest=MSFT · 60.00%');

    // 3. Reversed order 40/60 comparison
    const pRev = FIXTURES.portfolios.reversed_forty_sixty;
    assert.equal(portfolio.hasPortfolioData(pRev, perf), true);
    const viewRev = portfolio.renderHoldings(pRev.snapshot);
    const impRev = quant.validate(pRev);
    assert.deepEqual(viewRev.pieTrace.labels, ['AAPL', 'MSFT']);
    assert.deepEqual(viewRev.pieTrace.values, [40, 60]);
    assert.deepEqual(impRev.positions, [['AAPL', 40], ['MSFT', 60]]);
    assert.equal(impRev.riskyCapital, 100000);
    // Reproduces holdings[0] bug on this base (SW-17 is on a separate branch)
    assert.equal(viewRev.largestPosition, 'AAPL · 40.00%');
    discrepancies.push({
        id: 'D1',
        area: 'sethiportfolio.html line 1430 (largest-position)',
        input: 'AAPL 40%, MSFT 60%, cash 0%, portfolio_value £100,000',
        expected: 'MSFT · 60.00%',
        observed: viewRev.largestPosition,
    });
    record('roundtrip_reversed_40_60_weights', 'PASS', 'Risk Lab preserves order [AAPL 40%, MSFT 60%], £100,000 invested capital');
    record('roundtrip_reversed_40_60_largest_card', 'DISCREPANCY', `D1: sethiportfolio.html shows "${viewRev.largestPosition}" instead of "MSFT · 60.00%" (uses holdings[0]; SW-17 not on SW-16 base)`);

    // 4. 60/20 + 20 cash comparison
    const pCash = FIXTURES.portfolios.sixty_twenty_plus_twenty_cash;
    assert.equal(portfolio.hasPortfolioData(pCash, perf), true);
    const viewCash = portfolio.renderHoldings(pCash.snapshot);
    const impCash = quant.validate(pCash);
    assert.equal(viewCash.largestPosition, 'MSFT · 60.00%');
    assert.deepEqual(viewCash.pieTrace.labels, ['MSFT', 'AAPL', 'Cash']);
    assert.deepEqual(viewCash.pieTrace.values, [60, 20, 20]);
    assert.deepEqual(impCash.positions, [['MSFT', 75], ['AAPL', 25]]);
    assert.equal(impCash.investedWeight, 80);
    assert.equal(impCash.cashWeight, 20);
    assert.equal(impCash.riskyCapital, 80000);

    // Verify GBP capital equivalence per holding
    for (const h of pCash.snapshot.holdings) {
        const portfolioGbp = (pCash.snapshot.portfolio_value * h.weight_pct) / 100;
        const imported = impCash.positions.find(([sym]) => sym === h.symbol);
        const riskLabGbp = (impCash.riskyCapital * imported[1]) / 100;
        assert.equal(riskLabGbp, portfolioGbp, `Capital mismatch for ${h.symbol}`);
    }
    record('roundtrip_60_20_plus_20_cash', 'PASS', 'Total NAV £100,000 with 20% cash -> Risk Lab invested capital £80,000, MSFT 75% (£60,000) / AAPL 25% (£20,000)');

    // 5. Session persistence drops portfolio_value (£80,000 -> default £100,000 on revisit without ?portfolio=)
    quant.clearStorage();
    quant.save('imported', impCash.positions);
    const rawSaved = JSON.parse(quant.rawStorage('sethiway_risk_lab_positions_v1'));
    assert.deepEqual(rawSaved.positions, [['MSFT', 75], ['AAPL', 25]]);
    assert.equal(rawSaved.source, 'imported');
    assert.equal(Object.hasOwn(rawSaved, 'portfolio_value'), false);
    assert.equal(Object.hasOwn(rawSaved, 'portfolioValue'), false);
    assert.equal(Object.hasOwn(rawSaved, 'riskyCapital'), false);
    discrepancies.push({
        id: 'D2',
        area: 'sethiquant.html saveRiskPositions / sessionStorage',
        input: '60/20 + 20% cash (£80,000 invested), revisit sethiquant.html without ?portfolio=',
        expected: 'Restores MSFT 75% / AAPL 25% with £80,000 invested capital',
        observed: 'sessionStorage stores only {source, positions, updatedAt}; #portfolio-value reverts to HTML default 100000 (£100,000).',
    });
    record('session_persistence_invested_capital', 'DISCREPANCY', 'D2: saveRiskPositions omits invested capital; revisit without ?portfolio= restores 75/25 against default £100,000');

    // 6. Cross-page validation mismatch on incomplete 80% zero-cash snapshot
    const pUnder100 = FIXTURES.portfolios.invalid_under_100_zero_cash;
    const portfolioAcceptsUnder100 = portfolio.hasPortfolioData(pUnder100, perf);
    assert.equal(portfolioAcceptsUnder100, true);
    assert.throws(
        () => quant.validate(pUnder100),
        /Portfolio weights are below 100% \(80\.0%; must total 100%\)\./
    );
    discrepancies.push({
        id: 'D3',
        area: 'sethiportfolio.html hasPortfolioData vs sethiquant.html validatePortfolioImportSnapshot',
        input: 'MSFT 60%, AAPL 20%, cash_weight_pct 0%, portfolio_value £100,000',
        expected: 'Consistent rejection or warning across both pages',
        observed: 'sethiportfolio.html accepts and renders the 80% snapshot with no error/cash slice, while sethiquant.html rejects it.',
    });
    record('validation_parity_under_100', 'DISCREPANCY', 'D3: sethiportfolio.html accepts 60/20 zero-cash snapshot (80%); sethiquant.html rejects it');

    // 7. Null weight rejected by both pages
    const pNull = FIXTURES.portfolios.invalid_null_weight;
    assert.equal(portfolio.hasPortfolioData(pNull, perf), false);
    assert.throws(
        () => quant.validate(pNull),
        /Holdings were returned with missing or invalid weights \(AAPL\)\./
    );
    record('validation_parity_null_weight', 'PASS', 'Both sethiportfolio.html (hasPortfolioData=false) and sethiquant.html reject AAPL weight_pct: null');

    // 8. Verify no portfolio write calls exist in sethiquant.html
    const portfolioFetchMatches = [...QUANT_HTML.matchAll(/fetch\([^)]*\/api\/portfolio[^)]*(?:,\s*\{([^}]*)\})?\)/g)];
    assert.equal(portfolioFetchMatches.length, 1);
    const fetchOptions = portfolioFetchMatches[0][1] || '';
    assert.equal(/method\s*:\s*['"](?!GET)/i.test(fetchOptions), false);
    record('no_portfolio_writes_in_quant_source', 'PASS', 'sethiquant.html makes only 1 GET request to /api/portfolio/{slug} (0 write methods)');

    // 9. Confirm sethiportfolio.html hero/holdings cards have no dedicated invested-capital readout
    const heroAndHoldings = extractSlice(PORTFOLIO_HTML, '<!-- ABOVE-THE-FOLD PORTFOLIO HERO -->', '<!-- PORTFOLIO LAB -->', 'hero and holdings');
    const hasInvestedCapitalReadout = /id="invested-capital"|Invested Capital|Invested Value/i.test(heroAndHoldings);
    assert.equal(hasInvestedCapitalReadout, false);
    discrepancies.push({
        id: 'D5',
        area: 'sethiportfolio.html vs sethiquant.html capital label',
        input: '60/20 + 20% cash (£100,000 total NAV, £80,000 invested)',
        expected: 'Clear distinction between total NAV and invested capital across both pages',
        observed: 'sethiportfolio.html displays total NAV (£100,000) and NAV weights (60%/20%/20% Cash); sethiquant.html shows £80,000 under generic label "Value (£)" with cash exclusion noted only in #portfolio-import-banner.',
    });
    record('invested_capital_labelling', 'DISCREPANCY', 'D5: sethiportfolio.html shows NAV £100,000 (60%/20%); sethiquant.html shows £80,000 under "Value (£)" (75%/25%)');

    console.log('');
    console.log(`SW-26 Node round-trip checks complete: ${results.filter(r => r.status === 'PASS').length} PASS invariants, ${discrepancies.length} documented discrepancies reproduced.`);
}

run();
