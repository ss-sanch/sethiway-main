'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {
    buildSearchBreakdown,
    sortDisplayRows
} = require('../../admin-search/admin-search.js');
const fixtures = require('../../admin-search/fixtures.js');

test('handles ties with competition ranking, deterministic alphabetical order and tied leaders', () => {
    const reversedInput = {
        window_label: 'Reversed tie check',
        top_tickers: [
            { ticker: 'VOD.L', count: 11 },
            { ticker: 'NVDA', count: 19 },
            { ticker: 'MSFT', count: 42 },
            { ticker: 'AMZN', count: 19 },
            { ticker: 'AAPL', count: 42 }
        ]
    };

    const result = buildSearchBreakdown(reversedInput);
    assert.equal(result.sampleStatus, 'adequate');
    assert.equal(result.totalKnownSearches, 133);
    assert.deepEqual(
        result.ranked.map(r => [r.rank, r.ticker, r.count, r.isTied]),
        [
            [1, 'AAPL', 42, true],
            [1, 'MSFT', 42, true],
            [3, 'AMZN', 19, true],
            [3, 'NVDA', 19, true],
            [5, 'VOD.L', 11, false]
        ]
    );
    assert.deepEqual(result.leaders.map(l => l.ticker), ['AAPL', 'MSFT']);
    assert.equal(result.tieGroups.length, 2);
    assert.ok(result.warnings.some(w => w.code === 'leader_tie'));
    assert.ok(Math.abs(result.ranked[0].sharePct - (42 / 133) * 100) < 1e-9);
});

test('never substitutes zero for missing or invalid counts and keeps real zero distinct', () => {
    const result = buildSearchBreakdown(fixtures.missing_and_invalid.data);

    // msft(18) + MSFT(6) = 24, AAPL = 14, TSLA = 0 -> total = 38
    assert.equal(result.totalKnownSearches, 38);
    assert.equal(result.sampleStatus, 'adequate');
    assert.equal(result.rankedCount, 3);
    assert.equal(result.missingCountTickers, 3); // BP.L (null), LLOY.L (undefined), NVDA (-4)
    assert.equal(result.invalidTickerRows, 1); // whitespace ticker
    assert.equal(result.duplicateMergedCount, 1);

    const msft = result.ranked.find(r => r.ticker === 'MSFT');
    assert.equal(msft.count, 24);
    assert.equal(msft.duplicateMerged, true);

    const tsla = result.ranked.find(r => r.ticker === 'TSLA');
    assert.equal(tsla.count, 0);
    assert.equal(tsla.countStatus, 'zero');
    assert.equal(tsla.sharePct, 0);

    for (const missingRow of result.missing) {
        assert.equal(missingRow.count, null);
        assert.equal(missingRow.rank, null);
        assert.equal(missingRow.sharePct, null);
        assert.equal(missingRow.countStatus, 'missing');
    }

    assert.ok(result.warnings.some(w => w.code === 'missing_counts'));
    assert.ok(result.warnings.some(w => w.code === 'invalid_ticker_rows'));
});

test('handles partial duplicate merge where one ticker row has valid count and another is missing', () => {
    const result = buildSearchBreakdown([
        { ticker: 'SHEL.L', count: 12 },
        { ticker: 'shel.l', count: null },
        { ticker: 'AZN.L', count: 20 }
    ]);

    assert.equal(result.partialCountTickers, 1);
    const shel = result.ranked.find(r => r.ticker === 'SHEL.L');
    assert.equal(shel.count, 12);
    assert.equal(shel.countStatus, 'partial');
    assert.equal(shel.missingRows, 1);
    assert.ok(result.warnings.some(w => w.code === 'missing_counts'));
});

test('flags small samples cleanly and allows configurable threshold', () => {
    const small = buildSearchBreakdown(fixtures.small_sample.data);
    assert.equal(small.sampleStatus, 'small');
    assert.equal(small.totalKnownSearches, 11);
    assert.ok(small.warnings.some(w => w.code === 'small_sample'));
    assert.deepEqual(
        small.ranked.map(r => [r.rank, r.ticker, r.isTied]),
        [
            [1, 'AAPL', false],
            [2, 'AZN.L', true],
            [2, 'MSFT', true],
            [2, 'NVDA', true]
        ]
    );

    const lowered = buildSearchBreakdown(fixtures.small_sample.data, { smallSampleThreshold: 10 });
    assert.equal(lowered.sampleStatus, 'adequate');
});

test('handles missing-only, zero-searches and empty datasets safely', () => {
    const missingOnly = buildSearchBreakdown(fixtures.missing_only.data);
    assert.equal(missingOnly.sampleStatus, 'missing_only');
    assert.equal(missingOnly.totalKnownSearches, 0);
    assert.equal(missingOnly.leaders.length, 0);
    assert.equal(missingOnly.top3SharePct, null);
    assert.ok(missingOnly.warnings.some(w => w.code === 'missing_only'));

    const zeroOnly = buildSearchBreakdown([
        { ticker: 'AAPL', count: 0 },
        { ticker: 'MSFT', count: 0 }
    ]);
    assert.equal(zeroOnly.sampleStatus, 'zero_searches');
    assert.equal(zeroOnly.leaders.length, 0);
    assert.equal(zeroOnly.top3SharePct, null);
    assert.equal(zeroOnly.ranked[0].sharePct, null);
    assert.ok(zeroOnly.warnings.some(w => w.code === 'zero_searches'));

    const empty = buildSearchBreakdown(fixtures.empty.data);
    assert.equal(empty.sampleStatus, 'empty');
    assert.equal(empty.allRows.length, 0);
    assert.equal(empty.top3SharePct, null);

    const nullInput = buildSearchBreakdown(null);
    assert.equal(nullInput.sampleStatus, 'empty');
});

test('rejects or strips individual user history fields without exposing personal data', () => {
    const rejected = buildSearchBreakdown({
        recent_logs: [{ user_id: 'u-123', email: 'person@example.com', ticker: 'MSFT' }]
    });
    assert.equal(rejected.sampleStatus, 'rejected_history');
    assert.equal(rejected.allRows.length, 0);
    assert.ok(rejected.warnings.some(w => w.code === 'individual_history_rejected'));

    const mixedRow = buildSearchBreakdown([
        { ticker: 'MSFT', count: 35, user_id: 'u-999', email: 'private@example.com', browser_id: 'b-1' }
    ]);
    assert.equal(mixedRow.strippedSensitiveFields, 3);
    assert.equal(mixedRow.ranked.length, 1);
    assert.equal('user_id' in mixedRow.ranked[0], false);
    assert.equal('email' in mixedRow.ranked[0], false);
    assert.equal('browser_id' in mixedRow.ranked[0], false);
    assert.ok(mixedRow.warnings.some(w => w.code === 'sensitive_fields_ignored'));
});

test('detects ties crossing the top-3 boundary and sorts display rows keeping missing rows last', () => {
    const breakdown = buildSearchBreakdown(fixtures.long_symbols_and_ties.data);
    assert.equal(breakdown.boundaryTieAtTop3, true);
    assert.ok(breakdown.warnings.some(w => w.code === 'top3_boundary_tie'));

    const mixed = buildSearchBreakdown(fixtures.missing_and_invalid.data);
    const byTickerAsc = sortDisplayRows(mixed.allRows, 'ticker', 'asc');
    assert.deepEqual(
        byTickerAsc.map(r => r.ticker),
        ['AAPL', 'MSFT', 'TSLA', 'BP.L', 'LLOY.L', 'NVDA']
    );
});
