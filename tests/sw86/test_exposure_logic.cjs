'use strict';

const assert = require('node:assert/strict');
const {
    VERSION,
    analysePortfolio,
    simulateReduceToCash,
    formatGbp,
    formatPct
} = require('../../portfolio-exposure/exposure-panel.js');
const fixtures = require('../../portfolio-exposure/fixtures.js');

const EPS = 1e-6;

function approxEqual(actual, expected, msg) {
    assert.ok(
        Math.abs(actual - expected) <= EPS,
        (msg ? msg + ': ' : '') + 'expected ' + expected + ', got ' + actual
    );
}

let passed = 0;
function test(name, fn) {
    fn();
    passed += 1;
}

test('exports version and core API functions', () => {
    assert.equal(typeof VERSION, 'string');
    assert.equal(typeof analysePortfolio, 'function');
    assert.equal(typeof simulateReduceToCash, 'function');
    assert.equal(typeof formatGbp, 'function');
    assert.equal(typeof formatPct, 'function');
});

test('sums and denominator separation on balanced portfolio with duplicate tickers', () => {
    const res = analysePortfolio(fixtures.balancedGlobal.portfolio);

    // Raw lots: 7 -> aggregated: 6 (MSFT merged from lot-msft-1 £14k + lot-msft-2 £10k = £24k)
    assert.equal(res.totals.rawValidLotCount, 7);
    assert.equal(res.totals.aggregatedCount, 6);
    assert.equal(res.totals.positivePositionCount, 6);
    assert.equal(res.duplicateTickers.length, 1);
    assert.equal(res.duplicateTickers[0].ticker, 'MSFT');
    assert.deepEqual(res.duplicateTickers[0].ids, ['lot-msft-1', 'lot-msft-2']);

    // Invested = 24k + 16k + 18k + 12k + 12k + 10k = 92,000; Cash = 8,000; Total = 100,000
    approxEqual(res.totals.investedValueGbp, 92000);
    approxEqual(res.totals.cashGbp, 8000);
    approxEqual(res.totals.totalValueGbp, 100000);
    approxEqual(res.totals.investedPctOfTotal, 92);
    approxEqual(res.totals.cashPctOfTotal, 8);

    // Largest holding is MSFT (£24,000)
    assert.equal(res.largestHolding.ticker, 'MSFT');
    assert.equal(res.largestHolding.lotCount, 2);
    approxEqual(res.largestHolding.weightOfInvestedPct, (24000 / 92000) * 100);
    approxEqual(res.largestHolding.weightOfTotalPct, 24);

    // Top 5 share: 24k + 18k + 16k + 12k + 12k = 82,000 (NVDA 10k is 6th)
    assert.equal(res.top5Share.count, 5);
    approxEqual(res.top5Share.valueGbp, 82000);
    approxEqual(res.top5Share.ofInvestedPct, (82000 / 92000) * 100);
    approxEqual(res.top5Share.ofTotalPct, 82);

    // Sector exposure sums to 100% of invested book (92,000), excludes cash
    const sectorSumGbp = res.sectorExposure.reduce((s, r) => s + r.marketValueGbp, 0);
    const sectorSumPct = res.sectorExposure.reduce((s, r) => s + r.weightPct, 0);
    approxEqual(sectorSumGbp, 92000);
    approxEqual(sectorSumPct, 100);

    // Currency exposure sums to 100% of total portfolio (100,000), includes £8,000 cash in GBP
    const currencySumGbp = res.currencyExposure.reduce((s, r) => s + r.marketValueGbp, 0);
    const currencySumPct = res.currencyExposure.reduce((s, r) => s + r.weightPct, 0);
    approxEqual(currencySumGbp, 100000);
    approxEqual(currencySumPct, 100);
    const gbpRow = res.currencyExposure.find(r => r.label === 'GBP');
    assert.ok(gbpRow);
    approxEqual(gbpRow.holdingsValueGbp, 30000); // VWRP.L 18k + AZN.L 12k
    approxEqual(gbpRow.cashValueGbp, 8000);
    approxEqual(gbpRow.marketValueGbp, 38000);
    approxEqual(gbpRow.weightPct, 38);

    // Effective positions: 1 / sum(w_i^2)
    const expectedHhi = (24**2 + 18**2 + 16**2 + 12**2 + 12**2 + 10**2) / (92**2);
    approxEqual(res.concentration.hhi, expectedHhi);
    approxEqual(res.concentration.effectivePositions, 1 / expectedHhi);
});

test('effective positions equals N for equal-weighted holdings and 1 for single holding', () => {
    const equal4 = analysePortfolio({
        cashGbp: 2000,
        holdings: [
            { id: '1', ticker: 'A', marketValueGbp: 1000, sector: 'Tech', currency: 'USD' },
            { id: '2', ticker: 'B', marketValueGbp: 1000, sector: 'Tech', currency: 'USD' },
            { id: '3', ticker: 'C', marketValueGbp: 1000, sector: 'Health', currency: 'GBP' },
            { id: '4', ticker: 'D', marketValueGbp: 1000, sector: 'Finance', currency: 'GBP' },
            { id: '5', ticker: 'ZERO', marketValueGbp: 0, sector: 'Finance', currency: 'GBP' }
        ]
    });
    approxEqual(equal4.concentration.effectivePositions, 4);
    assert.equal(equal4.totals.positivePositionCount, 4);
    assert.equal(equal4.totals.zeroPositionCount, 1);

    const single = analysePortfolio({
        cashGbp: 5000,
        holdings: [{ id: '1', ticker: 'SOLO', marketValueGbp: 5000, sector: 'Tech', currency: 'USD' }]
    });
    approxEqual(single.concentration.effectivePositions, 1);
    assert.equal(single.top5Share.count, 1);
    approxEqual(single.top5Share.ofInvestedPct, 100);
    approxEqual(single.top5Share.ofTotalPct, 50);
});

test('tie detection and deterministic alphabetical ordering', () => {
    const tied = analysePortfolio({
        cashGbp: 0,
        holdings: [
            { id: '1', ticker: 'ZETA', marketValueGbp: 5000, sector: 'Tech', currency: 'USD' },
            { id: '2', ticker: 'ALPHA', marketValueGbp: 5000, sector: 'Tech', currency: 'USD' }
        ]
    });
    assert.equal(tied.largestHolding.ticker, 'ALPHA');
    assert.equal(tied.largestHolding.tieCount, 2);
});

test('missing sector and currency metadata tracks unknown coverage separately per denominator', () => {
    const res = analysePortfolio(fixtures.concentratedMissing.portfolio);
    // Invested = 50k + 20k + 10k + 10k = 90k; Cash = 10k; Total = 100k
    approxEqual(res.totals.investedValueGbp, 90000);
    approxEqual(res.totals.totalValueGbp, 100000);

    // Unknown sector: PRIV.L (20k) + MYST (10k) = 30k out of 90k invested = 33.3333%
    approxEqual(res.unknownCoverage.sector.unknownValueGbp, 30000);
    approxEqual(res.unknownCoverage.sector.unknownPct, (30000 / 90000) * 100);
    approxEqual(res.unknownCoverage.sector.knownPct, (60000 / 90000) * 100);
    assert.equal(res.unknownCoverage.sector.missingPositionCount, 2);

    // Unknown currency: PRIV.L (20k) out of 100k total = 20%
    approxEqual(res.unknownCoverage.currency.unknownValueGbp, 20000);
    approxEqual(res.unknownCoverage.currency.unknownPct, 20);
    approxEqual(res.unknownCoverage.currency.knownPct, 80);
    assert.equal(res.unknownCoverage.currency.missingPositionCount, 1);
    assert.equal(res.unknownCoverage.anyUnknownPositionCount, 2);
});

test('normalises unknown sentinel labels and merges partial duplicate metadata safely', () => {
    const res = analysePortfolio({
        holdings: [
            { id: '1', ticker: ' aapl ', marketValueGbp: 6000, sector: 'Unknown', currency: 'usd' },
            { id: '2', ticker: 'AAPL', marketValueGbp: 4000, sector: 'Technology', currency: 'N/A' }
        ]
    });
    assert.equal(res.totals.cashGbp, 0);
    assert.equal(res.positions.length, 1);
    assert.equal(res.positions[0].ticker, 'AAPL');
    assert.equal(res.positions[0].sector, 'Technology');
    assert.equal(res.positions[0].currency, 'USD');
    approxEqual(res.positions[0].marketValueGbp, 10000);
});

test('flags conflicting sector or currency on duplicate tickers as Unknown with warning', () => {
    const res = analysePortfolio({
        cashGbp: 0,
        holdings: [
            { id: '1', ticker: 'XYZ', marketValueGbp: 3000, sector: 'Technology', currency: 'USD' },
            { id: '2', ticker: 'XYZ', marketValueGbp: 2000, sector: 'Financials', currency: 'GBP' }
        ]
    });
    assert.equal(res.positions.length, 1);
    assert.equal(res.positions[0].sector, null);
    assert.equal(res.positions[0].currency, null);
    assert.equal(res.positions[0].sectorConflict, true);
    assert.equal(res.positions[0].currencyConflict, true);
    assert.ok(res.warnings.some(w => w.code === 'conflicting_sector'));
    assert.ok(res.warnings.some(w => w.code === 'conflicting_currency'));
});

test('all-cash portfolio handles empty or zero holdings cleanly without NaN', () => {
    const res1 = analysePortfolio(fixtures.allCash.portfolio);
    assert.equal(res1.status.isAllCash, true);
    assert.equal(res1.status.isEmpty, false);
    approxEqual(res1.totals.totalValueGbp, 25000);
    approxEqual(res1.totals.investedValueGbp, 0);
    approxEqual(res1.totals.cashPctOfTotal, 100);
    assert.equal(res1.largestHolding, null);
    assert.equal(res1.top5Share.ofInvestedPct, null);
    assert.equal(res1.concentration.effectivePositions, 0);
    assert.equal(res1.sectorExposure.length, 0);
    assert.equal(res1.currencyExposure.length, 1);
    assert.equal(res1.currencyExposure[0].label, 'GBP');
    approxEqual(res1.currencyExposure[0].weightPct, 100);

    const res2 = analysePortfolio({
        cashGbp: 1000,
        holdings: [{ id: 'z1', ticker: 'ZRO', marketValueGbp: 0, sector: 'Tech', currency: 'USD' }]
    });
    assert.equal(res2.status.isAllCash, true);
    assert.equal(res2.totals.zeroPositionCount, 1);
    assert.equal(res2.largestHolding, null);
});

test('zero/empty portfolio guards against division by zero', () => {
    const res = analysePortfolio(fixtures.zeroEmpty.portfolio);
    assert.equal(res.status.isEmpty, true);
    assert.equal(res.status.isAllCash, false);
    approxEqual(res.totals.totalValueGbp, 0);
    assert.equal(res.totals.cashPctOfTotal, null);
    assert.equal(res.largestHolding, null);
    assert.equal(res.top5Share.ofInvestedPct, null);
    assert.equal(res.concentration.effectivePositions, 0);
    assert.equal(res.sectorExposure.length, 0);
    assert.equal(res.currencyExposure.length, 0);
});

test('invalid holding rows and invalid cash are excluded and surfaced in warnings', () => {
    const res = analysePortfolio(fixtures.edgeAndInvalid.portfolio);
    // Valid rows: AAPL (15k + 5k = 20k), ZERO.L (0) + cash 5k = 25k total
    approxEqual(res.totals.investedValueGbp, 20000);
    approxEqual(res.totals.cashGbp, 5000);
    approxEqual(res.totals.totalValueGbp, 25000);
    assert.equal(res.invalidHoldings.length, 3);
    assert.deepEqual(
        res.invalidHoldings.map(r => r.reason),
        ['negative_value', 'non_numeric_value', 'missing_ticker']
    );

    const badRoot = analysePortfolio({
        cashGbp: -50,
        holdings: 'not-an-array'
    });
    assert.equal(badRoot.totals.cashGbp, 0);
    assert.equal(badRoot.totals.cashInvalid, true);
    assert.ok(badRoot.warnings.some(w => w.code === 'negative_cash'));
    assert.ok(badRoot.warnings.some(w => w.code === 'invalid_holdings_list'));

    const weirdInputs = analysePortfolio({
        cashGbp: Infinity,
        holdings: [
            null,
            ['array'],
            { id: 'b1', ticker: 'B1', marketValueGbp: true },
            { id: 'b2', ticker: 'B2', marketValueGbp: NaN },
            { id: 'b3', ticker: 'B3' }
        ]
    });
    assert.equal(weirdInputs.totals.cashInvalid, true);
    assert.equal(weirdInputs.invalidHoldings.length, 5);
});

test('simulateReduceToCash preserves total value and updates metrics cleanly', () => {
    // Trim MSFT (£24,000 across 2 lots) by 50% (£12,000) into cash
    const sim = simulateReduceToCash(fixtures.balancedGlobal.portfolio, {
        ticker: 'MSFT',
        reducePct: 50
    });
    assert.equal(sim.reduction.hasChanges, true);
    assert.equal(sim.reduction.totalPreserved, true);
    approxEqual(sim.before.totals.totalValueGbp, 100000);
    approxEqual(sim.after.totals.totalValueGbp, 100000);
    approxEqual(sim.reduction.appliedGbp, 12000);
    approxEqual(sim.reduction.afterPositionGbp, 12000);
    approxEqual(sim.after.totals.cashGbp, 20000);
    approxEqual(sim.after.totals.investedValueGbp, 80000);

    // Largest holding shifts from MSFT (24% of total) to VWRP.L (£18,000 = 18% of total, 22.5% of invested)
    assert.equal(sim.before.largestHolding.ticker, 'MSFT');
    assert.equal(sim.after.largestHolding.ticker, 'VWRP.L');
    approxEqual(sim.after.largestHolding.weightOfTotalPct, 18);
    approxEqual(sim.after.largestHolding.weightOfInvestedPct, (18000 / 80000) * 100);

    // Effective positions increases when largest concentrated holding is trimmed
    assert.ok(sim.after.concentration.effectivePositions > sim.before.concentration.effectivePositions);

    // USD exposure drops from 62% (24+16+12+10 = 62k) to 50% (50k), GBP rises from 38% to 50%
    const usdBefore = sim.before.currencyExposure.find(r => r.label === 'USD');
    const usdAfter = sim.after.currencyExposure.find(r => r.label === 'USD');
    const gbpAfter = sim.after.currencyExposure.find(r => r.label === 'GBP');
    approxEqual(usdBefore.weightPct, 62);
    approxEqual(usdAfter.weightPct, 50);
    approxEqual(gbpAfter.weightPct, 50);
});

test('simulateReduceToCash 100% exit on sole holding transitions cleanly to all-cash', () => {
    const sole = {
        cashGbp: 2500,
        holdings: [{ id: 's1', ticker: 'AAPL', marketValueGbp: 7500, sector: 'Technology', currency: 'USD' }]
    };
    const sim = simulateReduceToCash(sole, { ticker: 'AAPL', reduceGbp: 999999 });
    assert.equal(sim.reduction.totalPreserved, true);
    approxEqual(sim.reduction.appliedGbp, 7500);
    approxEqual(sim.after.totals.totalValueGbp, 10000);
    approxEqual(sim.after.totals.cashGbp, 10000);
    approxEqual(sim.after.totals.investedValueGbp, 0);
    assert.equal(sim.after.status.isAllCash, true);
    assert.equal(sim.after.largestHolding, null);
    assert.equal(sim.after.concentration.effectivePositions, 0);
    assert.equal(sim.after.sectorExposure.length, 0);
    approxEqual(sim.after.currencyExposure[0].weightPct, 100);
});

test('simulateReduceToCash ignores negative/NaN/unknown ticker gracefully', () => {
    const simNeg = simulateReduceToCash(fixtures.balancedGlobal.portfolio, { ticker: 'MSFT', reduceGbp: -500 });
    assert.equal(simNeg.reduction.hasChanges, false);
    assert.equal(simNeg.reduction.totalPreserved, true);

    const simMissing = simulateReduceToCash(fixtures.balancedGlobal.portfolio, { ticker: 'NOPE', reducePct: 50 });
    assert.equal(simMissing.reduction.found, false);
    assert.equal(simMissing.reduction.hasChanges, false);
    assert.equal(simMissing.reduction.totalPreserved, true);
});

console.log('SW-86 logic tests passed: ' + passed + '/' + passed);
