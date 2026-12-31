'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {
    getDateKeyInTimeZone,
    addCalendarDays,
    compareActivityWindows,
    formatPercentChange,
    formatSignedDelta,
    formatInteger
} = require('../../admin-activity/admin-activity.js');
const { SCENARIOS } = require('../../admin-activity/fixtures.js');

test('complete two seven-day windows exclude today partial record and compute exact trends', () => {
    const result = compareActivityWindows(SCENARIOS.steadyGrowth.records, {
        now: SCENARIOS.steadyGrowth.now,
        timeZone: 'Europe/London'
    });

    assert.equal(result.todayDateKey, '2026-12-30');
    assert.equal(result.lastCompleteDateKey, '2026-12-29');
    assert.equal(result.windows.previous.startDateKey, '2026-12-16');
    assert.equal(result.windows.previous.endDateKey, '2026-12-22');
    assert.equal(result.windows.current.startDateKey, '2026-12-23');
    assert.equal(result.windows.current.endDateKey, '2026-12-29');
    assert.equal(result.excluded.partialToday.length, 1);
    assert.equal(result.excluded.partialToday[0].dateKey, '2026-12-30');

    const events = result.metrics.find(m => m.key === 'events');
    // Previous: 180+195+210+140+135+220+220 = 1300
    // Current:  230+205+160+175+240+265+285 = 1560
    assert.equal(events.previous.total, 1300);
    assert.equal(events.current.total, 1560);
    assert.equal(events.previous.observedDays, 7);
    assert.equal(events.current.observedDays, 7);
    assert.equal(events.absoluteDelta, 260);
    assert.ok(Math.abs(events.percentChange - 20) < 1e-9);
    assert.equal(events.direction, 'up');
    assert.equal(events.status, 'complete');
    assert.equal(events.isCompleteComparison, true);
    assert.equal(formatPercentChange(events.percentChange), '+20.0%');
});

test('negative trends format cleanly and compute exact deltas', () => {
    const records = [];
    for (let i = 16; i <= 22; i += 1) {
        records.push({ date: `2026-12-${i}`, events: 200 });
    }
    for (let i = 23; i <= 29; i += 1) {
        records.push({ date: `2026-12-${i}`, events: 150 });
    }
    const result = compareActivityWindows(records, {
        now: '2026-12-30T10:00:00Z',
        timeZone: 'Europe/London',
        metrics: [{ key: 'events', label: 'Total events' }]
    });
    const events = result.metrics[0];
    assert.equal(events.previous.total, 1400);
    assert.equal(events.current.total, 1050);
    assert.equal(events.absoluteDelta, -350);
    assert.equal(events.percentChange, -25);
    assert.equal(events.direction, 'down');
    assert.equal(formatSignedDelta(events.absoluteDelta), '-350');
    assert.equal(formatPercentChange(events.percentChange), '-25.0%');
});

test('missing dates and explicitly partial days inside window are flagged and never zero-filled', () => {
    const result = compareActivityWindows(SCENARIOS.missingDatesAndPartial.records, {
        now: SCENARIOS.missingDatesAndPartial.now,
        timeZone: 'Europe/London'
    });

    const events = result.metrics.find(m => m.key === 'events');
    // Previous has 2026-12-18 missing -> 6 observed days: 160+170+150+145+185+190 = 1000
    assert.equal(events.previous.observedDays, 6);
    assert.equal(events.previous.missingDays, 1);
    assert.deepEqual(events.previous.missingDates, ['2026-12-18']);
    assert.equal(events.previous.total, 1000);
    assert.equal(events.previous.isComplete, false);

    // Current has 2026-12-24 missing and 2026-12-26 partial -> 5 complete observed days: 205+120+215+225+240 = 1005
    assert.equal(events.current.observedDays, 5);
    assert.equal(events.current.missingDays, 1);
    assert.equal(events.current.partialDays, 1);
    assert.deepEqual(events.current.missingDates, ['2026-12-24']);
    assert.deepEqual(events.current.partialDates, ['2026-12-26']);
    assert.equal(events.current.total, 1005);
    assert.equal(events.current.isComplete, false);
    assert.equal(events.status, 'partial_window');
    assert.equal(events.isCompleteComparison, false);
    assert.ok(Math.abs(events.current.averagePerObservedDay - 201) < 1e-9);
    assert.equal(result.excluded.explicitlyPartialInWindow.length, 1);
});

test('zero baselines do not divide by zero or emit NaN or Infinity', () => {
    const result = compareActivityWindows(SCENARIOS.zeroBaseline.records, {
        now: SCENARIOS.zeroBaseline.now,
        timeZone: 'Europe/London'
    });

    const activeMembers = result.metrics.find(m => m.key === 'active_members');
    assert.equal(activeMembers.previous.observedDays, 7);
    assert.equal(activeMembers.previous.total, 0);
    assert.equal(activeMembers.current.total, 30);
    assert.equal(activeMembers.absoluteDelta, 30);
    assert.equal(activeMembers.percentChange, null);
    assert.equal(activeMembers.direction, 'up');
    assert.equal(activeMembers.status, 'zero_baseline');
    assert.equal(formatPercentChange(activeMembers.percentChange), '—');

    const quantRuns = result.metrics.find(m => m.key === 'quant_runs');
    assert.equal(quantRuns.previous.total, 0);
    assert.equal(quantRuns.current.total, 0);
    assert.equal(quantRuns.absoluteDelta, 0);
    assert.equal(quantRuns.percentChange, null);
    assert.equal(quantRuns.direction, 'flat');
    assert.equal(quantRuns.status, 'zero_baseline');
});

test('empty previous window reports insufficient_data and null totals rather than zero', () => {
    const result = compareActivityWindows(SCENARIOS.insufficientHistory.records, {
        now: SCENARIOS.insufficientHistory.now,
        timeZone: 'Europe/London'
    });

    const events = result.metrics.find(m => m.key === 'events');
    assert.equal(events.previous.observedDays, 0);
    assert.equal(events.previous.total, null);
    assert.equal(events.current.observedDays, 3);
    assert.equal(events.current.total, 284);
    assert.equal(events.absoluteDelta, null);
    assert.equal(events.percentChange, null);
    assert.equal(events.direction, 'unavailable');
    assert.equal(events.status, 'insufficient_data');
    assert.equal(formatInteger(events.previous.total), '—');
});

test('time zones shift timestamped buckets and last complete calendar day accurately', () => {
    const scenario = SCENARIOS.timezoneBoundary;

    const london = compareActivityWindows(scenario.records, {
        now: scenario.now, // 2026-12-30T21:30:00Z -> 2026-12-30 in London
        timeZone: 'Europe/London'
    });
    assert.equal(london.todayDateKey, '2026-12-30');
    assert.equal(london.lastCompleteDateKey, '2026-12-29');
    assert.equal(london.excluded.partialToday.length, 2); // 00:30Z and 16:00Z on 30 Dec

    const tokyo = compareActivityWindows(scenario.records, {
        now: scenario.now, // 2026-12-30T21:30:00Z -> 2026-12-31 06:30 JST
        timeZone: 'Asia/Tokyo'
    });
    assert.equal(tokyo.todayDateKey, '2026-12-31');
    assert.equal(tokyo.lastCompleteDateKey, '2026-12-30');
    // 2026-12-29T23:30:00Z (160, 08:30 JST) + 2026-12-30T00:30:00Z (50, 09:30 JST) = 210 on 2026-12-30 JST
    // 2026-12-30T16:00:00Z (70, 01:00 JST on 31 Dec) is excluded as today's partial day in Tokyo
    const tokyoLastDay = tokyo.windows.current.dayRecords.find(d => d.dateKey === '2026-12-30');
    assert.equal(tokyoLastDay.metricStates.events.value, 210);
    assert.equal(tokyo.excluded.partialToday.length, 1);

    const newYork = compareActivityWindows(scenario.records, {
        now: scenario.now, // 2026-12-30T21:30:00Z -> 2026-12-30 16:30 EST
        timeZone: 'America/New_York'
    });
    assert.equal(newYork.todayDateKey, '2026-12-30');
    assert.equal(newYork.lastCompleteDateKey, '2026-12-29');
    // 2026-12-29T23:30:00Z (160, 18:30 EST) + 2026-12-30T00:30:00Z (50, 19:30 EST) = 210 on 2026-12-29 EST
    const nyLastDay = newYork.windows.current.dayRecords.find(d => d.dateKey === '2026-12-29');
    assert.equal(nyLastDay.metricStates.events.value, 210);
    assert.equal(newYork.excluded.partialToday.length, 1);

    // At 2026-12-30T03:00:00Z, London is 30 Dec (03:00 GMT) while New York is 29 Dec (22:00 EST)
    const earlyUtc = '2026-12-30T03:00:00Z';
    const nyEarly = compareActivityWindows(scenario.records, {
        now: earlyUtc,
        timeZone: 'America/New_York'
    });
    assert.equal(nyEarly.todayDateKey, '2026-12-29');
    assert.equal(nyEarly.lastCompleteDateKey, '2026-12-28');
});

test('UK BST spring forward, autumn back and year rollover preserve exact 7-day spans', () => {
    // Spring forward 29 March 2026 (23h day in Europe/London)
    assert.equal(getDateKeyInTimeZone('2026-03-29T00:30:00Z', 'Europe/London'), '2026-03-29');
    assert.equal(getDateKeyInTimeZone('2026-03-29T23:30:00Z', 'Europe/London'), '2026-03-30');
    const spring = compareActivityWindows([], {
        now: '2026-04-02T12:00:00Z',
        timeZone: 'Europe/London'
    });
    assert.equal(spring.windows.current.dateKeys.length, 7);
    assert.equal(spring.windows.previous.dateKeys.length, 7);
    assert.equal(spring.windows.current.startDateKey, '2026-03-26');
    assert.equal(spring.windows.current.endDateKey, '2026-04-01');
    assert.equal(spring.windows.previous.startDateKey, '2026-03-19');
    assert.equal(spring.windows.previous.endDateKey, '2026-03-25');

    // Autumn back 25 October 2026 (25h day in Europe/London)
    const autumn = compareActivityWindows([], {
        now: '2026-10-28T12:00:00Z',
        timeZone: 'Europe/London'
    });
    assert.equal(autumn.windows.current.startDateKey, '2026-10-21');
    assert.equal(autumn.windows.current.endDateKey, '2026-10-27');

    // Year rollover
    assert.equal(addCalendarDays('2026-12-28', 6), '2027-01-03');
    const newYear = compareActivityWindows([], {
        now: '2027-01-03T10:00:00Z',
        timeZone: 'Europe/London'
    });
    assert.equal(newYear.windows.current.startDateKey, '2026-12-27');
    assert.equal(newYear.windows.current.endDateKey, '2027-01-02');
    assert.equal(newYear.windows.previous.startDateKey, '2026-12-20');
    assert.equal(newYear.windows.previous.endDateKey, '2026-12-26');
});

test('malformed dates, negative counts and invalid time zones are rejected safely', () => {
    const records = [
        { date: '2026-02-30', events: 10 }, // impossible calendar date
        { date: 'not-a-date', events: 20 },
        { date: '2026-12-29', events: -5, recorded_browsers: 12 }, // negative events rejected, browsers kept
        { date: '2026-12-28', events: 50, recorded_browsers: 18 }
    ];
    const result = compareActivityWindows(records, {
        now: '2026-12-30T10:00:00Z',
        timeZone: 'Europe/London',
        metrics: [
            { key: 'events', label: 'Events' },
            { key: 'recorded_browsers', label: 'Recorded browsers' }
        ]
    });

    assert.equal(result.excluded.invalidRows.length, 2);
    const events = result.metrics.find(m => m.key === 'events');
    const browsers = result.metrics.find(m => m.key === 'recorded_browsers');
    assert.equal(events.current.invalidDays, 1);
    assert.equal(events.current.observedDays, 1);
    assert.equal(events.current.total, 50);
    assert.equal(browsers.current.observedDays, 2);
    assert.equal(browsers.current.total, 30);

    assert.throws(() => compareActivityWindows([], { timeZone: 'Mars/Olympus_Mons' }), RangeError);
});
