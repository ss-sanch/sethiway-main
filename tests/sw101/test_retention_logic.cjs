'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const retention = require(path.resolve(__dirname, '../../admin-retention/retention.js'));
const fixtures = require(path.resolve(__dirname, '../../admin-retention/fixtures.js'));

function deepFreeze(obj) {
    if (obj && typeof obj === 'object') {
        Object.freeze(obj);
        for (const value of Object.values(obj)) {
            deepFreeze(value);
        }
    }
    return obj;
}

test('parses civil dates and converts Europe/London timestamps across midnight/DST', () => {
    assert.equal(retention.parseCivilDate('2026-02-30'), null);
    assert.equal(retention.parseCivilDate('2028-02-29').iso, '2028-02-29');
    assert.equal(retention.parseCivilDate('2026-02-29'), null);

    // 2026-12-31 23:30 UTC-01:00 is 2027-01-01 00:30 UTC / Europe/London
    assert.equal(retention.toLondonCivilDate('2026-12-31T23:30:00-01:00'), '2027-01-01');
    // 2026-07-01 23:30 UTC is 2026-07-02 00:30 BST in Europe/London
    assert.equal(retention.toLondonCivilDate('2026-07-01T23:30:00Z'), '2026-07-02');
    assert.equal(retention.formatUkDate('2027-01-01'), '1 Jan 2027');
});

test('enforces exact maturity boundaries for Week 1 (day 14) and Week 4 (day 35)', () => {
    const baseCohort = {
        cohortId: '2026-W49',
        cohortStart: '2026-11-30',
        cohortSize: 100,
        week1Returned: 40,
        week4Returned: 25
    };

    // Day 6: Week 1 not started
    const day6 = retention.analyseRetentionCohorts([baseCohort], { asOfDate: '2026-12-06' });
    assert.equal(day6.cohorts[0].week1.status, 'immature');
    assert.equal(day6.cohorts[0].week1.maturity, 'not_started');
    assert.equal(day6.cohorts[0].week1.rate, null);
    assert.equal(day6.cohorts[0].week4.status, 'immature');

    // Day 13: Week 1 still in progress (must not be marked mature)
    const day13 = retention.analyseRetentionCohorts([baseCohort], { asOfDate: '2026-12-13' });
    assert.equal(day13.cohorts[0].week1.status, 'immature');
    assert.equal(day13.cohorts[0].week1.maturity, 'in_progress');
    assert.equal(day13.cohorts[0].week1.rate, null);
    assert.match(day13.cohorts[0].week1.reason, /14 Dec 2026/);

    // Day 14: Week 1 matures, Week 4 not started
    const day14 = retention.analyseRetentionCohorts([baseCohort], { asOfDate: '2026-12-14' });
    assert.equal(day14.cohorts[0].week1.status, 'valid');
    assert.equal(day14.cohorts[0].week1.isMature, true);
    assert.equal(day14.cohorts[0].week1.rate, 40);
    assert.equal(day14.cohorts[0].week1.formattedRate, '40.0%');
    assert.equal(day14.cohorts[0].week4.status, 'immature');
    assert.equal(day14.cohorts[0].week4.maturity, 'not_started');

    // Day 34: Week 4 still in progress
    const day34 = retention.analyseRetentionCohorts([baseCohort], { asOfDate: '2027-01-03' });
    assert.equal(day34.cohorts[0].week1.status, 'valid');
    assert.equal(day34.cohorts[0].week4.status, 'immature');
    assert.equal(day34.cohorts[0].week4.maturity, 'in_progress');
    assert.equal(day34.cohorts[0].week4.rate, null);

    // Day 35: Week 4 matures
    const day35 = retention.analyseRetentionCohorts([baseCohort], { asOfDate: '2027-01-04' });
    assert.equal(day35.cohorts[0].week4.status, 'valid');
    assert.equal(day35.cohorts[0].week4.isMature, true);
    assert.equal(day35.cohorts[0].week4.rate, 25);
    assert.equal(day35.cohorts[0].week4.formattedRate, '25.0%');
});

test('marks tiny samples and supports excluding them from summary totals', () => {
    const cohorts = [
        { cohortId: 'C1', cohortStart: '2026-10-12', cohortSize: 100, week1Returned: 40, week4Returned: 20 },
        { cohortId: 'C2', cohortStart: '2026-10-19', cohortSize: 9, week1Returned: 9, week4Returned: 9 },
        { cohortId: 'C3', cohortStart: '2026-10-26', cohortSize: 10, week1Returned: 5, week4Returned: 2 }
    ];

    const withTiny = retention.analyseRetentionCohorts(cohorts, {
        asOfDate: '2027-01-01',
        minSampleSize: 10,
        excludeTinyFromSummary: false
    });

    const c2 = withTiny.cohorts.find((c) => c.cohortId === 'C2');
    const c3 = withTiny.cohorts.find((c) => c.cohortId === 'C3');
    assert.equal(c2.week1.status, 'tiny_sample');
    assert.equal(c2.week1.isTinySample, true);
    assert.equal(c2.week1.rate, 100);
    assert.equal(c3.week1.status, 'valid');
    assert.equal(c3.week1.isTinySample, false);

    // Weighted W1: (40 + 9 + 5) / (100 + 9 + 10) = 54 / 119 = 45.4%
    assert.equal(withTiny.summary.week1.rate, 45.4);
    assert.equal(withTiny.summary.week1.cohortCount, 3);

    const withoutTiny = retention.analyseRetentionCohorts(cohorts, {
        asOfDate: '2027-01-01',
        minSampleSize: 10,
        excludeTinyFromSummary: true
    });
    // Weighted W1 excluding C2: (40 + 5) / (100 + 10) = 45 / 110 = 40.9%
    assert.equal(withoutTiny.summary.week1.rate, 40.9);
    assert.equal(withoutTiny.summary.week1.cohortCount, 2);
    assert.equal(withoutTiny.summary.week1.excludedTinyCount, 1);

    // Summary itself marked tiny_sample if aggregate mature cohort size < threshold
    const onlyTiny = retention.analyseRetentionCohorts(
        [{ cohortId: 'T1', cohortStart: '2026-10-12', cohortSize: 5, week1Returned: 2, week4Returned: 1 }],
        { asOfDate: '2027-01-01', minSampleSize: 10 }
    );
    assert.equal(onlyTiny.summary.week1.status, 'tiny_sample');
    assert.equal(onlyTiny.summary.week1.isTinySample, true);
});

test('handles missing data, zero baselines, invalid counts, invalid dates, duplicates and empty arrays without NaN', () => {
    const cohorts = [
        { cohortId: 'M1', cohortStart: '2026-10-05', cohortSize: null, week1Returned: 5, week4Returned: 2 },
        { cohortId: 'M2', cohortStart: '2026-10-12', cohortSize: 50, week1Returned: 20, week4Returned: undefined },
        { cohortId: 'Z1', cohortStart: '2026-10-19', cohortSize: 0, week1Returned: 0, week4Returned: 0 },
        { cohortId: 'I1', cohortStart: '2026-10-26', cohortSize: 20, week1Returned: 21, week4Returned: -2 },
        { cohortId: 'I2', cohortStart: '2026-02-30', cohortSize: 40, week1Returned: 10, week4Returned: 5 },
        { cohortId: 'M2', cohortStart: '2026-10-12', cohortSize: 50, week1Returned: 50, week4Returned: 50 }
    ];

    const res = retention.analyseRetentionCohorts(cohorts, { asOfDate: '2027-01-01' });

    const m1 = res.cohorts.find((c) => c.cohortId === 'M1');
    assert.equal(m1.week1.status, 'missing');
    assert.equal(m1.week1.formattedRate, '—');

    const m2 = res.cohorts.find((c) => c.cohortId === 'M2' && !c.duplicateCohort);
    assert.equal(m2.week1.status, 'valid');
    assert.equal(m2.week1.rate, 40);
    assert.equal(m2.week4.status, 'missing');
    assert.equal(m2.week4.formattedRate, '—');

    const z1 = res.cohorts.find((c) => c.cohortId === 'Z1');
    assert.equal(z1.week1.status, 'zero_baseline');
    assert.equal(z1.week1.rate, null);

    const i1 = res.cohorts.find((c) => c.cohortId === 'I1');
    assert.equal(i1.week1.status, 'invalid');
    assert.equal(i1.week4.status, 'invalid');

    const i2 = res.cohorts.find((c) => c.cohortId === 'I2');
    assert.equal(i2.week1.status, 'invalid');

    // Only M2's Week 1 (20 / 50 = 40.0%) is valid and non-duplicate
    assert.equal(res.summary.week1.rate, 40);
    assert.equal(res.summary.week1.totalCohortSize, 50);
    assert.equal(res.summary.week4.status, 'unavailable');
    assert.equal(res.summary.duplicateCount, 1);

    const empty = retention.analyseRetentionCohorts([], { asOfDate: '2027-01-01' });
    assert.equal(empty.summary.totalCohorts, 0);
    assert.equal(empty.summary.week1.formattedRate, '—');
    assert.equal(empty.summary.week4.formattedRate, '—');
});

test('all built-in synthetic scenarios run deterministically without mutating frozen inputs', () => {
    for (const scenario of Object.values(fixtures.SCENARIOS)) {
        const frozenCohorts = deepFreeze(JSON.parse(JSON.stringify(scenario.cohorts)));
        const out = retention.analyseRetentionCohorts(frozenCohorts, {
            asOfDate: scenario.asOfDate,
            minSampleSize: scenario.minSampleSize
        });
        assert.equal(out.asOfDate, scenario.asOfDate);
        assert.equal(out.cohorts.length, scenario.cohorts.length);
        for (const row of out.cohorts) {
            if (row.week1.rate !== null) assert.ok(Number.isFinite(row.week1.rate));
            if (row.week4.rate !== null) assert.ok(Number.isFinite(row.week4.rate));
        }
    }

    const standardOut = retention.analyseRetentionCohorts(fixtures.SCENARIOS.standard.cohorts, {
        asOfDate: fixtures.SCENARIOS.standard.asOfDate
    });
    // W1: (54+42+3+32+44+38)/(120+100+6+80+110+95) = 213/511 = 41.7%
    assert.equal(standardOut.summary.week1.formattedRate, '41.7%');
    // W4: (30+22+1+25)/(120+100+6+110) = 78/336 = 23.2%
    assert.equal(standardOut.summary.week4.formattedRate, '23.2%');
    assert.equal(standardOut.summary.matureWeek1Count, 6);
    assert.equal(standardOut.summary.matureWeek4Count, 4);
    assert.equal(standardOut.summary.immatureWeek1Count, 2);
    assert.equal(standardOut.summary.immatureWeek4Count, 3);
});

test('rejects impossible reporting timestamps before conversion and suppresses rates on invalid input', () => {
    // Impossible calendar dates in ISO timestamps must not overflow to March
    assert.equal(retention.toLondonCivilDate('2027-02-30T12:00:00Z'), null);
    assert.equal(retention.toLondonCivilDate('2026-02-29T12:00:00Z'), null);
    assert.equal(retention.toLondonCivilDate('2027-04-31T00:00:00Z'), null);
    assert.equal(retention.toLondonCivilDate('2027-02-30T23:30:00-01:00'), null);
    assert.equal(retention.toLondonCivilDate('2027-02-15T25:00:00Z'), null);
    assert.equal(retention.toLondonCivilDate('Feb 30, 2027'), null);
    assert.equal(retention.toLondonCivilDate(null), null);
    assert.equal(retention.toLondonCivilDate(''), null);

    // Valid leap day and Europe/London offset rollover still work
    assert.equal(retention.toLondonCivilDate('2028-02-29T12:00:00Z'), '2028-02-29');
    assert.equal(retention.toLondonCivilDate('2028-02-29T23:30:00-01:00'), '2028-03-01');
    assert.equal(retention.toLondonCivilDate('2026-12-31T23:30:00-01:00'), '2027-01-01');
    assert.equal(retention.toLondonCivilDate('2026-07-01T23:30:00Z'), '2026-07-02');

    // Exact review case: 80 starting 15 February 2027 with 20 returns
    const febCohort = [
        { cohortId: '2027-W07', cohortStart: '2027-02-15', cohortSize: 80, week1Returned: 20, week4Returned: null }
    ];

    // Impossible timestamp 2027-02-30T12:00:00Z must be rejected and suppress all rates
    const invalidAsOf = retention.analyseRetentionCohorts(febCohort, { asOfDate: '2027-02-30T12:00:00Z' });
    assert.equal(invalidAsOf.asOfDate, null);
    assert.equal(invalidAsOf.cohorts[0].week1.status, 'invalid');
    assert.equal(invalidAsOf.cohorts[0].week1.rate, null);
    assert.equal(invalidAsOf.cohorts[0].week1.formattedRate, '—');
    assert.equal(invalidAsOf.cohorts[0].week4.status, 'invalid');
    assert.equal(invalidAsOf.cohorts[0].week4.rate, null);
    assert.equal(invalidAsOf.summary.week1.rate, null);
    assert.equal(invalidAsOf.summary.week1.formattedRate, '—');
    assert.equal(invalidAsOf.summary.week4.rate, null);
    assert.ok(invalidAsOf.warnings.some((w) => /Invalid reference date/i.test(w)));

    // evaluateWindow directly with impossible timestamp also suppresses rate
    const directInvalid = retention.evaluateWindow({
        cohortStart: '2027-02-15',
        cohortSizeRaw: 80,
        returnedRaw: 20,
        offsetDays: 7,
        asOfDate: '2027-02-30T12:00:00Z',
        windowLabel: 'Week 1'
    });
    assert.equal(directInvalid.status, 'invalid');
    assert.equal(directInvalid.rate, null);
    assert.equal(directInvalid.formattedRate, '—');

    // Invalid cohortStart timestamp suppresses rate
    const invalidCohortStart = retention.analyseRetentionCohorts(
        [{ cohortId: 'BAD-TS', cohortStart: '2027-02-30T12:00:00Z', cohortSize: 80, week1Returned: 20, week4Returned: 10 }],
        { asOfDate: '2027-03-10' }
    );
    assert.equal(invalidCohortStart.cohorts[0].week1.status, 'invalid');
    assert.equal(invalidCohortStart.cohorts[0].week1.rate, null);
    assert.equal(invalidCohortStart.summary.week1.rate, null);

    // 28 February remains immature (day 13), 1 March gives 25.0% (day 14)
    const feb28 = retention.analyseRetentionCohorts(febCohort, { asOfDate: '2027-02-28T23:59:59Z' });
    assert.equal(feb28.cohorts[0].week1.status, 'immature');
    assert.equal(feb28.cohorts[0].week1.isMature, false);
    assert.equal(feb28.cohorts[0].week1.rate, null);
    assert.equal(feb28.cohorts[0].week1.formattedRate, '—');
    assert.equal(feb28.summary.week1.rate, null);

    const mar01 = retention.analyseRetentionCohorts(febCohort, { asOfDate: '2027-03-01T12:00:00Z' });
    assert.equal(mar01.cohorts[0].week1.status, 'valid');
    assert.equal(mar01.cohorts[0].week1.isMature, true);
    assert.equal(mar01.cohorts[0].week1.rate, 25);
    assert.equal(mar01.cohorts[0].week1.formattedRate, '25.0%');
    assert.equal(mar01.summary.week1.rate, 25);
    assert.equal(mar01.summary.week1.formattedRate, '25.0%');
});

test('verifies 21 December and leap-day cohorts across exact maturity boundaries', () => {
    const dec21 = [
        { cohortId: '2026-W52', cohortStart: '2026-12-21', cohortSize: 80, week1Returned: 20, week4Returned: 8 }
    ];
    const jan3 = retention.analyseRetentionCohorts(dec21, { asOfDate: '2027-01-03' });
    assert.equal(jan3.cohorts[0].week1.rate, null);
    assert.equal(jan3.cohorts[0].week4.rate, null);
    assert.equal(jan3.summary.week1.rate, null);

    const jan4 = retention.analyseRetentionCohorts(dec21, { asOfDate: '2027-01-04' });
    assert.equal(jan4.cohorts[0].week1.rate, 25);
    assert.equal(jan4.cohorts[0].week4.rate, null);
    assert.equal(jan4.summary.week1.formattedRate, '25.0%');

    const jan25 = retention.analyseRetentionCohorts(dec21, { asOfDate: '2027-01-25' });
    assert.equal(jan25.cohorts[0].week1.rate, 25);
    assert.equal(jan25.cohorts[0].week4.rate, 10);
    assert.equal(jan25.summary.week4.formattedRate, '10.0%');

    // Valid leap-day cohort (2028-02-29) matures for Week 1 on 2028-03-14 (day 14)
    const leapCohort = [
        { cohortId: '2028-LEAP', cohortStart: '2028-02-29', cohortSize: 40, week1Returned: 10, week4Returned: 4 }
    ];
    const mar13 = retention.analyseRetentionCohorts(leapCohort, { asOfDate: '2028-03-13T12:00:00Z' });
    assert.equal(mar13.cohorts[0].week1.status, 'immature');
    assert.equal(mar13.cohorts[0].week1.rate, null);

    const mar14 = retention.analyseRetentionCohorts(leapCohort, { asOfDate: '2028-03-14T12:00:00Z' });
    assert.equal(mar14.cohorts[0].week1.status, 'valid');
    assert.equal(mar14.cohorts[0].week1.rate, 25);
});

