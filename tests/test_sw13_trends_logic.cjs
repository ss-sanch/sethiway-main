// Node VM regression checks for SW-13 SethiStock Cash Translation (Revenue vs FCF & FCF Margin).
// Runs locally against tests/fixtures/sw13-trends-fixtures.json with zero network requests.
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const fixtures = JSON.parse(
    fs.readFileSync(path.join(root, 'tests', 'fixtures', 'sw13-trends-fixtures.json'), 'utf8')
);
const financialSource = fs.readFileSync(path.join(root, 'sethistock-financial-history.js'), 'utf8');
const htmlSource = fs.readFileSync(path.join(root, 'sethistock.html'), 'utf8');

const hook = '    window.SethiStockFinancialHistory = {';
assert.equal(financialSource.split(hook).length - 1, 1, 'SethiStockFinancialHistory hook must be unique');

const instrumentedSource = financialSource.replace(
    hook,
    [
        '    window.__sw13Test = {',
        '        finiteNumber,',
        '        metricDisplayValue,',
        '        formatCurrencyAmount,',
        '        computeFcfMargin,',
        '        formatFcfMargin,',
        '        buildLegacyView,',
        '        transformSecPayload,',
        '        buildFcfTranslationModel,',
        '        filterPointsToWindow',
        '    };',
        hook
    ].join('\n')
);

const noop = () => {};
const documentStub = {
    readyState: 'complete',
    getElementById: () => null,
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener: noop,
    createElement: () => ({ style: {}, dataset: {}, addEventListener: noop, appendChild: noop }),
    body: { classList: { add: noop, remove: noop }, appendChild: noop }
};
const windowStub = {
    addEventListener: noop
};

const context = {
    document: documentStub,
    window: windowStub,
    state: { ticker: 'MSFT', financialPeriod: 'annual' },
    API_URL: 'https://invalid.local',
    URLSearchParams,
    AbortController,
    Intl,
    Date,
    Math,
    Number,
    String,
    Array,
    Map,
    Set,
    console,
    setTimeout,
    clearTimeout,
    requestAnimationFrame: noop
};
vm.runInNewContext(instrumentedSource, context, { filename: 'sethistock-financial-history.js' });

const helpers = windowStub.__sw13Test;
assert.ok(helpers, 'SW-13 pure test helpers must be exposed in VM');

// 1. Missing values vs zero & negative values.
for (const missing of [null, undefined, '', '   ', 'N/A', false, true, Number.NaN, Infinity, -Infinity]) {
    assert.equal(helpers.finiteNumber(missing), null, `Expected null for missing value ${String(missing)}`);
    assert.equal(helpers.formatCurrencyAmount(missing, 'USD'), 'Missing');
}
assert.equal(helpers.finiteNumber(0), 0);
assert.equal(helpers.finiteNumber('0'), 0);
assert.equal(helpers.finiteNumber(-10), -10);
assert.equal(helpers.finiteNumber('-10'), -10);
assert.equal(helpers.finiteNumber(200), 200);

assert.equal(helpers.formatCurrencyAmount(0, 'USD'), '$0');
assert.equal(helpers.formatCurrencyAmount(200, 'USD'), '$200');
assert.equal(helpers.formatCurrencyAmount(-10, 'USD'), '-$10');
assert.equal(helpers.metricDisplayValue('fcf', -10), '-$10');
assert.equal(helpers.metricDisplayValue('fcf', 0), '$0');

// 2. Explicit FCF margin formula (100 * FCF / revenue) & required edge cases.
const negCase = helpers.computeFcfMargin(200, -10);
assert.equal(negCase.available, true);
assert.equal(negCase.marginPct, -5);
assert.equal(helpers.formatFcfMargin(negCase.marginPct), '-5%');

const zeroFcfCase = helpers.computeFcfMargin(200, 0);
assert.equal(zeroFcfCase.available, true);
assert.equal(zeroFcfCase.marginPct, 0);
assert.equal(helpers.formatFcfMargin(zeroFcfCase.marginPct), '0%');

const tinyNegCase = helpers.computeFcfMargin(10000, -5);
assert.equal(tinyNegCase.available, true);
assert.equal(helpers.formatFcfMargin(tinyNegCase.marginPct), '-0.05%');
assert.notEqual(helpers.formatFcfMargin(helpers.computeFcfMargin(1000000, -1).marginPct), '0%');

for (const badRev of [0, -1, -25]) {
    const res = helpers.computeFcfMargin(badRev, -10);
    assert.equal(res.available, false);
    assert.equal(res.marginPct, null);
    assert.equal(res.reasonCode, 'non_positive_revenue');
    assert.equal(helpers.formatFcfMargin(res.marginPct), 'Unavailable');
}

const missingFcf = helpers.computeFcfMargin(200, null);
assert.equal(missingFcf.available, false);
assert.equal(missingFcf.marginPct, null);
assert.equal(missingFcf.reasonCode, 'missing_fcf');

const missingRev = helpers.computeFcfMargin(null, -10);
assert.equal(missingRev.available, false);
assert.equal(missingRev.marginPct, null);
assert.equal(missingRev.reasonCode, 'missing_revenue');

const unitMismatch = helpers.computeFcfMargin(200, 50, { revenueUnit: 'USD', fcfUnit: 'EUR' });
assert.equal(unitMismatch.available, false);
assert.equal(unitMismatch.reasonCode, 'unit_mismatch');

// 3. MSFT Annual, Quarterly, TTM & Windowing alignment.
const msftAnnualView = helpers.transformSecPayload(fixtures.tickers.MSFT.sec.annual);
const msftAnnualMax = helpers.buildFcfTranslationModel(msftAnnualView, 'max');
assert.equal(msftAnnualMax.period, 'annual');
assert.equal(msftAnnualMax.revenueUnit, 'USD');
assert.equal(msftAnnualMax.fcfUnit, 'USD');
assert.equal(msftAnnualMax.rows.length, 6);
assert.equal(msftAnnualMax.rows[5].end, '2025-06-30');
assert.equal(msftAnnualMax.rows[5].label, 'FY2025');
assert.equal(msftAnnualMax.rows[5].hasExactDate, true);
assert.equal(helpers.formatFcfMargin(msftAnnualMax.rows[5].margin.marginPct), '28.8%');

const msftAnnual3y = helpers.buildFcfTranslationModel(msftAnnualView, '3');
assert.equal(msftAnnual3y.rows.length, 4); // 2022-06-30 .. 2025-06-30

const msftQuarterlyView = helpers.transformSecPayload(fixtures.tickers.MSFT.sec.quarterly);
const msftQuarterlyMax = helpers.buildFcfTranslationModel(msftQuarterlyView, 'max');
assert.equal(msftQuarterlyMax.period, 'quarterly');
assert.equal(msftQuarterlyMax.rows.length, 6);
assert.deepEqual(
    Array.from(msftQuarterlyMax.rows.map(r => r.end)),
    ['2024-03-31', '2024-06-30', '2024-09-30', '2024-12-31', '2025-03-31', '2025-06-30']
);
const msftQuarterly1y = helpers.buildFcfTranslationModel(msftQuarterlyView, '1');
assert.equal(msftQuarterly1y.rows.length, 5); // 2024-06-30 .. 2025-06-30

const msftTtmView = helpers.transformSecPayload(fixtures.tickers.MSFT.sec.ttm);
const msftTtmMax = helpers.buildFcfTranslationModel(msftTtmView, 'max');
assert.equal(msftTtmMax.period, 'ttm');
assert.equal(msftTtmMax.rows.length, 4);

// 4. NEGF fixture: 200 revenue & -10 FCF -> -5%, plus 150 rev & 0 FCF -> 0%.
const negfAnnualModel = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(fixtures.tickers.NEGF.sec.annual),
    'max'
);
assert.equal(negfAnnualModel.rows.length, 3);
assert.equal(negfAnnualModel.rows[1].fcf, 0);
assert.equal(helpers.formatFcfMargin(negfAnnualModel.rows[1].margin.marginPct), '0%');
assert.equal(negfAnnualModel.rows[2].revenue, 200);
assert.equal(negfAnnualModel.rows[2].fcf, -10);
assert.equal(negfAnnualModel.rows[2].margin.marginPct, -5);
assert.equal(helpers.formatFcfMargin(negfAnnualModel.rows[2].margin.marginPct), '-5%');

const negfQuarterlyModel = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(fixtures.tickers.NEGF.sec.quarterly),
    'max'
);
assert.equal(negfQuarterlyModel.rows.length, 2);
assert.equal(helpers.formatFcfMargin(negfQuarterlyModel.rows[1].margin.marginPct), '-5%');

// 5. SPRS sparse history: missing vs zero, negative revenue, zero revenue, single-period quarterly.
const sprsAnnualModel = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(fixtures.tickers.SPRS.sec.annual),
    'max'
);
assert.equal(sprsAnnualModel.rows.length, 5);
// FY2020: rev 0, fcf -10 -> margin unavailable (non-positive revenue)
assert.equal(sprsAnnualModel.rows[0].revenue, 0);
assert.equal(sprsAnnualModel.rows[0].fcf, -10);
assert.equal(sprsAnnualModel.rows[0].margin.available, false);
assert.equal(sprsAnnualModel.rows[0].margin.reasonCode, 'non_positive_revenue');
// FY2021: rev -25, fcf -5 -> margin unavailable (non-positive revenue)
assert.equal(sprsAnnualModel.rows[1].revenue, -25);
assert.equal(sprsAnnualModel.rows[1].fcf, -5);
assert.equal(sprsAnnualModel.rows[1].margin.available, false);
assert.equal(sprsAnnualModel.rows[1].margin.reasonCode, 'non_positive_revenue');
// FY2022: rev 200, fcf null -> Missing FCF (not 0), margin unavailable
assert.equal(sprsAnnualModel.rows[2].revenue, 200);
assert.equal(sprsAnnualModel.rows[2].fcf, null);
assert.equal(sprsAnnualModel.rows[2].margin.available, false);
assert.equal(sprsAnnualModel.rows[2].margin.reasonCode, 'missing_fcf');
// FY2024: rev null, fcf -10 -> Missing Revenue (not 0), margin unavailable
assert.equal(sprsAnnualModel.rows[3].revenue, null);
assert.equal(sprsAnnualModel.rows[3].fcf, -10);
assert.equal(sprsAnnualModel.rows[3].margin.available, false);
assert.equal(sprsAnnualModel.rows[3].margin.reasonCode, 'missing_revenue');
// FY2025: rev 200, fcf 0 -> Genuine $0 FCF, margin 0%
assert.equal(sprsAnnualModel.rows[4].revenue, 200);
assert.equal(sprsAnnualModel.rows[4].fcf, 0);
assert.equal(sprsAnnualModel.rows[4].margin.available, true);
assert.equal(sprsAnnualModel.rows[4].margin.marginPct, 0);
assert.equal(helpers.formatFcfMargin(sprsAnnualModel.rows[4].margin.marginPct), '0%');

const sprsQuarterlyModel = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(fixtures.tickers.SPRS.sec.quarterly),
    'max'
);
assert.equal(sprsQuarterlyModel.rows.length, 1);
assert.equal(helpers.formatFcfMargin(sprsQuarterlyModel.rows[0].margin.marginPct), '-5%');
assert.match(negfAnnualModel.summary.verdictText, /negative \(-\$10\)/);
assert.doesNotMatch(sprsAnnualModel.summary.verdictText, /both fell/i);
assert.match(sprsAnnualModel.summary.verdictText, /FCF improved to \$0/);

const zeroAnnualModel = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(fixtures.tickers.ZERO.sec.annual),
    'max'
);
assert.match(zeroAnnualModel.summary.verdictText, /held steady, while FCF fell/);
assert.equal(zeroAnnualModel.summary.validMarginCount, 0);

// 6. Legacy fallback does not invent December 31 fiscal dates for year-only inputs.
const legacyView = helpers.buildLegacyView({
    years: ['2024', '2025'],
    revenue: [0, 200],
    fcf: [-10, -10]
});
const legacyModel = helpers.buildFcfTranslationModel(legacyView, 'max');
assert.equal(legacyModel.rows.length, 2);
assert.equal(legacyModel.rows[0].hasExactDate, false);
assert.equal(legacyModel.rows[0].fiscalDateDisplay, '2024');
assert.equal(legacyModel.rows[0].margin.available, false);
assert.equal(legacyModel.rows[1].revenue, 200);
assert.equal(legacyModel.rows[1].fcf, -10);
assert.equal(helpers.formatFcfMargin(legacyModel.rows[1].margin.marginPct), '-5%');

// 7. Verify sethistock.html cachedFinancialSeries keeps zero/missing revenue rows when FCF exists
// and keeps existing valuation functions intact.
const cachedFnMatch = htmlSource.match(/function cachedFinancialSeries\(financials\)\s*\{[\s\S]*?\n        \}/);
assert.ok(cachedFnMatch, 'cachedFinancialSeries must exist in sethistock.html');
const cachedCtx = {};
vm.runInNewContext(cachedFnMatch[0], cachedCtx);
const cleanedZeroAndNull = cachedCtx.cachedFinancialSeries({
    years: ['2022', '2023', '2024', '2025'],
    revenue: [0, null, 0, 200],
    fcf: [0, -10, -10, -10],
    net: [0, 0, 0, 0],
    ocf: [0, 0, 0, 0],
    capex: [0, 0, 0, 0],
    cash: [0, 0, 0, 0],
    debt: [0, 0, 0, 0],
    shares: [0, 0, 0, 0]
});
assert.deepEqual(Array.from(cleanedZeroAndNull.years), ['2023', '2024', '2025']);
assert.deepEqual(Array.from(cleanedZeroAndNull.revenue), [null, 0, 200]);
assert.deepEqual(Array.from(cleanedZeroAndNull.fcf), [-10, -10, -10]);
assert.equal(cachedCtx.cachedFinancialSeries(undefined).years.length, 0);

assert.match(htmlSource, /function calculateDCF\(\)/);
assert.match(htmlSource, /function calculateLBO\(\)/);
assert.match(htmlSource, /function renderLiveSensitivityMatrix\(\)/);

// 8. Period-end compatibility: conflicting dates under one FY label, both input orders,
// matching dates, sparse quarterly periods, and zero FCF.
function reverseSecPayloadOrder(payload) {
    const cloned = structuredClone(payload);
    const entries = Object.entries(cloned.metrics).reverse();
    cloned.metrics = {};
    for (const [k, v] of entries) {
        cloned.metrics[k] = {
            ...v,
            series: Array.isArray(v.series) ? v.series.slice().reverse() : v.series
        };
    }
    return cloned;
}

// 8a. Exact reviewer mutation: NEGF FY2025 FCF end changed to 2025-06-30 while Revenue stays 2025-12-31.
const negfMismatchA = structuredClone(fixtures.tickers.NEGF.sec.annual);
negfMismatchA.metrics.free_cash_flow.series[2].end = '2025-06-30';
const modelMismatchA = helpers.buildFcfTranslationModel(helpers.transformSecPayload(negfMismatchA), 'max');
assert.equal(modelMismatchA.rows.length, 4);
assert.deepEqual(
    Array.from(modelMismatchA.rows.map(r => r.end)),
    ['2023-12-31', '2024-12-31', '2025-06-30', '2025-12-31']
);
assert.deepEqual(
    Array.from(modelMismatchA.rows.map(r => r.categoryLabel)),
    ['2023', '2024', '2025-06-30', '2025-12-31']
);
assert.equal(modelMismatchA.rows[1].fcf, 0);
assert.equal(helpers.formatFcfMargin(modelMismatchA.rows[1].margin.marginPct), '0%');
assert.equal(modelMismatchA.rows[2].label, 'FY2025');
assert.equal(modelMismatchA.rows[2].revenue, null);
assert.equal(modelMismatchA.rows[2].fcf, -10);
assert.equal(modelMismatchA.rows[2].margin.available, false);
assert.equal(modelMismatchA.rows[2].margin.reasonCode, 'missing_revenue');
assert.equal(modelMismatchA.rows[3].label, 'FY2025');
assert.equal(modelMismatchA.rows[3].revenue, 200);
assert.equal(modelMismatchA.rows[3].fcf, null);
assert.equal(modelMismatchA.rows[3].margin.available, false);
assert.equal(modelMismatchA.rows[3].margin.reasonCode, 'missing_fcf');
assert.ok(modelMismatchA.rows.every(r => r.margin.marginPct !== -5), 'Incompatible FY2025 period ends must never produce -5%');
assert.equal(modelMismatchA.summary.validMarginCount, 2);
assert.equal(modelMismatchA.summary.latestHasPeriodMismatch, true);
assert.equal(modelMismatchA.summary.verdictTone, 'warning');
assert.match(modelMismatchA.summary.verdictText, /Unmatched period ends.*2025-12-31.*2025-06-30/);
assert.doesNotMatch(modelMismatchA.summary.verdictText, /trailed/i);

// Both input orders (reverse metrics object keys & reverse series arrays) produce identical model output.
const modelMismatchARev = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(reverseSecPayloadOrder(negfMismatchA)),
    'max'
);
assert.deepEqual(modelMismatchARev.rows, modelMismatchA.rows);
assert.deepEqual(modelMismatchARev.summary, modelMismatchA.summary);

// 8b. Reversed conflicting dates: Revenue ends 2025-06-30 (200), FCF ends 2025-12-31 (-10), both FY2025.
const negfMismatchB = structuredClone(fixtures.tickers.NEGF.sec.annual);
negfMismatchB.metrics.revenue.series[2].end = '2025-06-30';
const modelMismatchB = helpers.buildFcfTranslationModel(helpers.transformSecPayload(negfMismatchB), 'max');
const modelMismatchBRev = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(reverseSecPayloadOrder(negfMismatchB)),
    'max'
);
assert.deepEqual(modelMismatchBRev.rows, modelMismatchB.rows);
assert.deepEqual(modelMismatchBRev.summary, modelMismatchB.summary);
assert.equal(modelMismatchB.rows.length, 4);
assert.equal(modelMismatchB.rows[2].end, '2025-06-30');
assert.equal(modelMismatchB.rows[2].revenue, 200);
assert.equal(modelMismatchB.rows[2].fcf, null);
assert.equal(modelMismatchB.rows[2].margin.reasonCode, 'missing_fcf');
assert.equal(modelMismatchB.rows[3].end, '2025-12-31');
assert.equal(modelMismatchB.rows[3].revenue, null);
assert.equal(modelMismatchB.rows[3].fcf, -10);
assert.equal(modelMismatchB.rows[3].margin.reasonCode, 'missing_revenue');
assert.match(modelMismatchB.summary.verdictText, /Unmatched period ends.*2025-06-30.*2025-12-31/);

// 8c. Multiple disclosures under one FY label within the same metric: matched date pairs, unmatched stays preserved.
const multiSameFyPayload = {
    ticker: 'MULT',
    period: 'annual',
    period_engine_version: '2d-v1',
    source: 'Synthetic Multi-FY Fixture',
    metrics: {
        revenue: {
            unit: 'USD',
            series: [
                { end: '2025-06-30', label: 'FY2025', value: 180 },
                { end: '2025-12-31', label: 'FY2025', value: 200 }
            ]
        },
        free_cash_flow: {
            unit: 'USD',
            series: [
                { end: '2025-12-31', label: 'FY2025', value: -10 }
            ]
        }
    }
};
const multiSameFyFwd = helpers.buildFcfTranslationModel(helpers.transformSecPayload(multiSameFyPayload), 'max');
const multiSameFyRev = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(reverseSecPayloadOrder(multiSameFyPayload)),
    'max'
);
assert.deepEqual(multiSameFyRev.rows, multiSameFyFwd.rows);
assert.equal(multiSameFyFwd.rows.length, 2);
assert.equal(multiSameFyFwd.rows[0].end, '2025-06-30');
assert.equal(multiSameFyFwd.rows[0].revenue, 180);
assert.equal(multiSameFyFwd.rows[0].fcf, null);
assert.equal(multiSameFyFwd.rows[0].margin.available, false);
assert.equal(multiSameFyFwd.rows[1].end, '2025-12-31');
assert.equal(multiSameFyFwd.rows[1].revenue, 200);
assert.equal(multiSameFyFwd.rows[1].fcf, -10);
assert.equal(helpers.formatFcfMargin(multiSameFyFwd.rows[1].margin.marginPct), '-5%');

// Matching dates (200 & -10 -> -5%, plus 150 & 0 -> 0%) in reverse input order must match forward order.
const negfReversedMatching = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(reverseSecPayloadOrder(fixtures.tickers.NEGF.sec.annual)),
    'max'
);
assert.deepEqual(negfReversedMatching.rows, negfAnnualModel.rows);
assert.deepEqual(negfReversedMatching.summary, negfAnnualModel.summary);

// 8d. Sparse quarterly periods with unmatched quarter ends, zero FCF (0%), and matching -5%.
const sparseQuarterlyPayload = {
    ticker: 'QMIS',
    period: 'quarterly',
    period_engine_version: '2d-v1',
    source: 'Synthetic Sparse Quarterly Fixture',
    metrics: {
        revenue: {
            unit: 'USD',
            series: [
                { end: '2025-03-31', label: 'Q1 2025', value: 100 },
                { end: '2025-09-30', label: 'Q3 2025', value: 150 },
                { end: '2025-12-31', label: 'Q4 2025', value: 200 }
            ]
        },
        free_cash_flow: {
            unit: 'USD',
            series: [
                { end: '2025-06-30', label: 'Q2 2025', value: -5 },
                { end: '2025-09-30', label: 'Q3 2025', value: 0 },
                { end: '2025-12-31', label: 'Q4 2025', value: -10 }
            ]
        }
    }
};
const qSparseFwd = helpers.buildFcfTranslationModel(helpers.transformSecPayload(sparseQuarterlyPayload), 'max');
const qSparseRev = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(reverseSecPayloadOrder(sparseQuarterlyPayload)),
    'max'
);
assert.deepEqual(qSparseRev.rows, qSparseFwd.rows);
assert.equal(qSparseFwd.rows.length, 4);
assert.equal(qSparseFwd.rows[0].margin.reasonCode, 'missing_fcf');
assert.equal(qSparseFwd.rows[1].margin.reasonCode, 'missing_revenue');
assert.equal(qSparseFwd.rows[2].fcf, 0);
assert.equal(helpers.formatFcfMargin(qSparseFwd.rows[2].margin.marginPct), '0%');
assert.equal(helpers.formatFcfMargin(qSparseFwd.rows[3].margin.marginPct), '-5%');

// Sparse quarterly where the latest quarter ends on different dates for revenue vs FCF.
const sparseQuarterlyUnmatchedLatest = {
    ticker: 'QEND',
    period: 'quarterly',
    period_engine_version: '2d-v1',
    source: 'Synthetic Unmatched Latest Quarter',
    metrics: {
        revenue: {
            unit: 'USD',
            series: [
                { end: '2025-06-30', label: 'Q2 2025', value: 150 },
                { end: '2025-12-31', label: 'Q4 2025', value: 200 }
            ]
        },
        free_cash_flow: {
            unit: 'USD',
            series: [
                { end: '2025-06-30', label: 'Q2 2025', value: 0 },
                { end: '2025-09-30', label: 'Q3 2025', value: -10 }
            ]
        }
    }
};
const qUnmatchedModel = helpers.buildFcfTranslationModel(
    helpers.transformSecPayload(sparseQuarterlyUnmatchedLatest),
    'max'
);
assert.equal(qUnmatchedModel.rows.length, 3);
assert.equal(helpers.formatFcfMargin(qUnmatchedModel.rows[0].margin.marginPct), '0%');
assert.equal(qUnmatchedModel.rows[1].margin.reasonCode, 'missing_revenue');
assert.equal(qUnmatchedModel.rows[2].margin.reasonCode, 'missing_fcf');
assert.equal(qUnmatchedModel.summary.latestHasPeriodMismatch, true);
assert.match(qUnmatchedModel.summary.verdictText, /Unmatched period ends.*2025-12-31.*2025-09-30/);

// 8e. Undated legacy slot never falsely pairs with an exact-dated slot in the same year.
const mixedDatedLegacyView = {
    period: 'annual',
    metricUnits: { revenue: 'USD', fcf: 'USD' },
    revenueSlots: [{ end: '2025-12-31', hasExactDate: false, label: '2025', value: 200 }],
    fcfSlots: [{ end: '2025-06-30', hasExactDate: true, label: 'FY2025', value: -10 }]
};
const mixedDatedModel = helpers.buildFcfTranslationModel(mixedDatedLegacyView, 'max');
assert.equal(mixedDatedModel.rows.length, 2);
assert.ok(mixedDatedModel.rows.every(r => !r.margin.available));
assert.equal(new Set(mixedDatedModel.rows.map(r => r.categoryLabel)).size, 2);

console.log('SW-13 Node Cash Translation logic checks passed.');

