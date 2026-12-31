'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');

const Validator = require('../../admin-quality/validator.js');
const Fixtures = require('../../admin-quality/fixtures.js');

function deepFreeze(value) {
    if (!value || typeof value !== 'object') return value;
    Object.freeze(value);
    Object.keys(value).forEach((key) => {
        deepFreeze(value[key]);
    });
    return value;
}

function cloneJsonWithNonFinite(value) {
    return JSON.stringify(value, (_k, v) => {
        if (v === undefined) return '__UNDEFINED__';
        if (typeof v === 'number' && !Number.isFinite(v)) return '__NONFINITE_' + String(v);
        return v;
    });
}

test('validator never mutates input payloads across all synthetic fixtures', () => {
    for (const [key, fixture] of Object.entries(Fixtures)) {
        const cloned = structuredClone(fixture.payload);
        deepFreeze(cloned);
        const beforeSnapshot = cloneJsonWithNonFinite(cloned);

        const report = Validator.validateAdminQuality(cloned, { now: fixture.now });
        const afterSnapshot = cloneJsonWithNonFinite(cloned);

        assert.equal(report.dataMutated, false, `${key}: dataMutated must be false`);
        assert.equal(afterSnapshot, beforeSnapshot, `${key}: payload must remain byte-for-byte identical`);
    }
});

test('healthy fixture with genuine zero counts produces zero warnings and preserves valid zeros', () => {
    const fixture = Fixtures.healthy_with_zeros;
    const report = Validator.validateAdminQuality(fixture.payload, { now: fixture.now });

    assert.equal(report.overallStatus, 'healthy');
    assert.equal(report.totals.metricsChecked, 5);
    assert.equal(report.totals.metricsWithWarnings, 0);
    assert.equal(report.totals.totalIssues, 0);
    assert.equal(report.totals.validZeroCounts, 5);

    for (const metric of report.metrics) {
        assert.equal(metric.status, 'healthy');
        assert.match(metric.warning, /No data-quality warnings detected/i);
        assert.equal(metric.recoveryAction.id, 'none');
        assert.ok(metric.recoveryAction.steps.length >= 1);
    }
});

test('mixed defects fixture reports all four defect categories with per-metric warnings and recovery actions', () => {
    const fixture = Fixtures.mixed_defects;
    const report = Validator.validateAdminQuality(fixture.payload, { now: fixture.now });

    assert.equal(report.overallStatus, 'error');
    assert.equal(report.totals.metricsChecked, 5);
    assert.equal(report.totals.metricsWithWarnings, 5);
    assert.ok(report.totals.duplicateDaily >= 1);
    assert.ok(report.totals.malformedTimestamps >= 2);
    assert.ok(report.totals.missingCounts >= 5);
    assert.ok(report.totals.staleSnapshots >= 2);
    assert.equal(report.totals.validZeroCounts, 3);

    const byKey = Object.fromEntries(report.metrics.map((m) => [m.key, m]));
    assert.equal(byKey.daily_activity.recoveryAction.id, 'reaggregate_daily_window');
    assert.equal(byKey.stock_loads.recoveryAction.id, 'audit_timestamp_serialisation');
    assert.equal(byKey.overview_members.recoveryAction.id, 'audit_missing_counts');
    assert.equal(byKey.service_health.recoveryAction.id, 'request_snapshot_refresh');
    assert.match(byKey.top_tickers.warning, /missing or invalid count/i);
    assert.match(byKey.top_tickers.warning, /stale snapshot/i);
});

test('duplicate daily aggregates detect exact, conflicting and UK BST boundary duplicates without merging multi-series rows', () => {
    const fixture = Fixtures.duplicate_daily_bst;
    const report = Validator.validateAdminQuality(fixture.payload, { now: fixture.now });

    assert.equal(report.totals.duplicateDaily, 2);
    const dupIssues = report.issues.filter((i) => i.category === 'duplicate_daily');
    assert.equal(dupIssues.length, 2);

    const july14 = dupIssues.find((i) => i.details.dateKey === '2026-07-14');
    const july15 = dupIssues.find((i) => i.details.dateKey === '2026-07-15');
    assert.ok(july14, 'Expected 2026-07-14 exact duplicate');
    assert.equal(july14.code, 'exact_duplicate_daily');
    assert.equal(july14.severity, 'warning');
    assert.deepEqual(july14.details.indices, [0, 1]);

    assert.ok(july15, 'Expected 2026-07-15 BST boundary conflicting duplicate');
    assert.equal(july15.code, 'conflicting_duplicate_daily');
    assert.equal(july15.severity, 'error');
    assert.deepEqual(july15.details.indices, [2, 3]);

    // Multi-series rows on the same date must not collide
    const multiSeriesPayload = {
        metrics: {
            daily_activity: {
                captured_at: '2026-12-31T07:55:00Z',
                daily_aggregates: [
                    { date: '2026-12-30', metric: 'searches', count: 120 },
                    { date: '2026-12-30', metric: 'logins', count: 15 }
                ]
            }
        }
    };
    const multiReport = Validator.validateAdminQuality(multiSeriesPayload, { now: '2026-12-31T08:00:00Z' });
    assert.equal(multiReport.totals.duplicateDaily, 0);
});

test('timestamp parser rejects impossible calendar dates, missing timezones and non-ISO formats while allowing leap day 2024', () => {
    assert.equal(Validator.parseIsoTimestamp('2024-02-29T10:00:00Z').valid, true);
    assert.equal(Validator.parseIsoTimestamp('2026-02-29T10:00:00Z').reason, 'impossible_calendar_date');
    assert.equal(Validator.parseIsoTimestamp('2026-04-31T12:00:00Z').reason, 'impossible_calendar_date');
    assert.equal(Validator.parseIsoTimestamp('2026-12-31T07:50:00').reason, 'missing_timezone');
    assert.equal(Validator.parseIsoTimestamp('31/12/2026 07:48').reason, 'malformed_format');
    assert.equal(Validator.parseIsoTimestamp('').reason, 'empty_timestamp');

    const fixture = Fixtures.malformed_timestamps;
    const report = Validator.validateAdminQuality(fixture.payload, { now: fixture.now });
    assert.equal(report.totals.malformedTimestamps, 5);
    assert.ok(report.issues.some((i) => i.code === 'future_timestamp'));
    assert.ok(report.issues.some((i) => i.code === 'invalid_snapshot_timestamp' && i.details.reason === 'missing_timezone'));
});

test('missing counts distinguish null, undefined, blank, non-numeric, negative and decimal values from valid zero', () => {
    assert.equal(Validator.inspectCountValue(0).valid, true);
    assert.equal(Validator.inspectCountValue(0).isZero, true);
    assert.equal(Validator.inspectCountValue(undefined).reason, 'missing_undefined');
    assert.equal(Validator.inspectCountValue(NaN).reason, 'non_finite');

    const fixture = Fixtures.missing_counts_vs_zero;
    const report = Validator.validateAdminQuality(fixture.payload, { now: fixture.now });
    assert.equal(report.totals.validZeroCounts, 2);
    assert.equal(report.totals.missingCounts, 4);

    const codes = report.issues.filter((i) => i.category === 'missing_count').map((i) => i.code).sort();
    assert.deepEqual(codes, ['missing_blank', 'missing_null', 'negative_count', 'non_integer']);
});

test('stale snapshots apply per-metric SLA thresholds and catch missing snapshot timestamps', () => {
    const fixture = Fixtures.stale_snapshots;
    const report = Validator.validateAdminQuality(fixture.payload, { now: fixture.now });
    const byKey = Object.fromEntries(report.metrics.map((m) => [m.key, m]));

    assert.equal(byKey.service_health.status, 'healthy');
    assert.equal(byKey.service_health.snapshot.isStale, false);

    assert.equal(byKey.stock_loads.status, 'warning');
    assert.equal(byKey.stock_loads.snapshot.isStale, true);

    assert.equal(byKey.top_tickers.status, 'error');
    assert.equal(byKey.top_tickers.snapshot.isStale, true);

    assert.equal(byKey.overview_members.status, 'error');
    assert.equal(byKey.overview_members.snapshot.validTimestamp, false);
});

test('invalid non-object payloads fail safely without throwing or mutating', () => {
    for (const badInput of [null, undefined, 'bad', 42, []]) {
        const report = Validator.validateAdminQuality(badInput, { now: '2026-12-31T08:00:00Z' });
        assert.equal(report.overallStatus, 'error');
        assert.equal(report.dataMutated, false);
        assert.ok(report.topLevelError);
    }
});
