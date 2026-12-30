'use strict';

const assert = require('node:assert/strict');
const { makeSyntheticEdition, E } = require('./fixtures.js');
const { calculate, prizes } = require('../../streaks.js');

const findings = [];

// 1. UK midnight & DST calendar transitions in markets/edition.js
// Spring forward 2026: Sunday 29 March (01:00 UTC -> 02:00 BST). Next UK midnight is 22:59:59Z -> 23:00:00Z.
assert.equal(E.day(Date.parse('2026-03-28T23:59:59Z')), '2026-03-28');
assert.equal(E.day(Date.parse('2026-03-29T00:00:00Z')), '2026-03-29');
assert.equal(E.day(Date.parse('2026-03-29T00:59:59Z')), '2026-03-29');
assert.equal(E.day(Date.parse('2026-03-29T01:00:00Z')), '2026-03-29');
assert.equal(E.day(Date.parse('2026-03-29T22:59:59Z')), '2026-03-29');
assert.equal(E.day(Date.parse('2026-03-29T23:00:00Z')), '2026-03-30');

// Autumn fall-back 2026: Sunday 25 October (01:00 UTC = 02:00 BST -> 01:00 GMT).
assert.equal(E.day(Date.parse('2026-10-24T22:59:59Z')), '2026-10-24');
assert.equal(E.day(Date.parse('2026-10-24T23:00:00Z')), '2026-10-25');
assert.equal(E.day(Date.parse('2026-10-25T00:59:59Z')), '2026-10-25');
assert.equal(E.day(Date.parse('2026-10-25T01:00:00Z')), '2026-10-25');
assert.equal(E.day(Date.parse('2026-10-25T23:59:59Z')), '2026-10-25');
assert.equal(E.day(Date.parse('2026-10-26T00:00:00Z')), '2026-10-26');

// Year-end rollover
assert.equal(E.day(Date.parse('2026-12-31T23:59:59Z')), '2026-12-31');
assert.equal(E.day(Date.parse('2027-01-01T00:00:00Z')), '2027-01-01');
assert.equal(E.offset('2026-12-31', 1), '2027-01-01');
assert.equal(E.offset('2027-01-01', -1), '2026-12-31');
assert.equal(E.offset('2026-03-29', 1), '2026-03-30');
assert.equal(E.offset('2026-10-25', 1), '2026-10-26');

// validDay calendar boundaries
assert.equal(E.validDay('2024-02-29'), true);
assert.equal(E.validDay('2026-02-29'), false);
assert.equal(E.validDay('2026-02-30'), false);
assert.equal(E.validDay('2026-04-31'), false);
assert.equal(E.validDay('2026-13-01'), false);

// 2. Edition validation across valid BST/GMT cutoffs and invalid mutations
// BST edition (2026-03-30) with cutoff at 2026-03-29T23:05:00Z (which is 2026-03-30 00:05 BST in London)
const bstEdition = makeSyntheticEdition({
    day: '2026-03-30',
    cutoff: '2026-03-29T23:05:00Z',
    sourceDate: '2026-03-30'
});
E.validate(bstEdition, '2026-03-30', Date.parse('2026-03-30T00:00:00Z'));

// Weekend edition on Saturday/Sunday requires weekend/holiday mode
const satDaily = makeSyntheticEdition({ day: '2026-03-28', cutoff: '2026-03-28T06:00:00Z', mode: 'daily', sourceDate: '2026-03-28' });
assert.throws(() => E.validate(satDaily, '2026-03-28', Date.parse('2026-03-28T10:00:00Z')), /weekend needs a recap/);
const satWeekend = makeSyntheticEdition({ day: '2026-03-28', cutoff: '2026-03-28T06:00:00Z', mode: 'weekend', sourceDate: '2026-03-23' });
E.validate(satWeekend, '2026-03-28', Date.parse('2026-03-28T10:00:00Z'));

// Rejection matrix for invalid synthetic editions
const baseEdition = makeSyntheticEdition({ day: '2026-12-29', cutoff: '2026-12-29T06:00:00Z', sourceDate: '2026-12-29' });
const nowMs = Date.parse('2026-12-29T12:00:00Z');
const invalidMutations = [
    ['wrong day', d => { d.day = '2026-12-30'; }],
    ['unknown mode', d => { d.mode = 'monthly'; }],
    ['future cutoff', d => { d.cutoff = '2026-12-29T12:00:01Z'; }],
    ['cutoff missing Z', d => { d.cutoff = '2026-12-29T06:00:00+00:00'; }],
    ['cutoff two days prior', d => { d.cutoff = '2026-12-27T23:59:59Z'; }],
    ['stale source for daily (-3 days)', d => { d.sources.eq.date = '2026-12-26'; }],
    ['future source date', d => { d.sources.eq.date = '2026-12-30'; }],
    ['http source url', d => { d.sources.eq.url = 'http://equities.example.com/report'; }],
    ['source url with credentials', d => { d.sources.eq.url = 'https://user:pass@equities.example.com/report'; }],
    ['duplicate prompt', d => { d.topics.Rates[0].standard.prompt = d.topics.Equities[0].standard.prompt; }],
    ['case/whitespace duplicate option', d => { d.topics.FX[0].standard.options[1] = ' ' + d.topics.FX[0].standard.options[0].toUpperCase() + ' '; }],
    ['fewer than 3 distinct lead hosts', d => {
        d.sources.rt.url = 'https://equities.example.com/rates';
        d.sources.fx.url = 'https://equities.example.com/fx';
        d.sources.cm.url = 'https://equities.example.com/cm';
    }],
    ['empty figures', d => { d.topics.Macro[0].figures = {}; }],
    ['more than 3 figures', d => { d.topics.Macro[0].figures = { a: '1', b: '2', c: '3', d: '4' }; }],
    ['missing story in topic', d => { d.topics.Macro.pop(); }]
];
for (const [label, mutate] of invalidMutations) {
    const copy = structuredClone(baseEdition);
    mutate(copy);
    assert.throws(() => E.validate(copy, '2026-12-29', nowMs), `Expected validation error for ${label}`);
}

// Probe known edge case: impossible calendar date in cutoff (2026-02-30 overflows in Date.parse to 2026-03-02)
{
    const overflowEdition = makeSyntheticEdition({
        day: '2026-03-02',
        cutoff: '2026-02-30T12:00:00Z',
        sourceDate: '2026-03-02'
    });
    let accepted = false;
    try {
        E.validate(overflowEdition, '2026-03-02', Date.parse('2026-03-02T15:00:00Z'));
        accepted = true;
    } catch {
        accepted = false;
    }
    if (accepted) {
        findings.push('SW87-F1: markets/edition.js validate() accepts impossible calendar date in cutoff (e.g. 2026-02-30T12:00:00Z overflows to 2026-03-02 in Date.parse)');
    }
}

// All 64 topic/level combinations deterministic and focus-order independent
for (let mask = 0; mask < 32; mask++) {
    for (const level of E.levels) {
        const focus = E.topics.filter((_, i) => mask & (1 << i));
        const built = E.build(baseEdition, { focus, level });
        assert.equal(built.length, 5);
        assert.deepEqual(E.build(baseEdition, { focus: focus.slice().reverse(), level }), built);
        assert.equal(new Set(built.map(x => x.q.prompt)).size, 5);
        assert(built.every(x => x.answers[x.correct] === x.q.options[0]));
    }
}

// 3. streaks.js: multiple freezes, pre-launch vs post-launch gaps, and one multiplier per day
const launch = Date.UTC(2026, 11, 29) / 86400000;
const makeDaily = days => new Map(days.map(([offset, xp]) => [launch + offset, xp]));

// 3a. Multi-freeze bridging: 30-day streak earns 1 freeze (day 5) + 1 freeze (day 20) + 2 freezes (day 30) = 4 freezes
{
    const days = Array.from({ length: 30 }, (_, i) => [i, 10]);
    // Miss day 30 and day 31 (2 consecutive missed days); resume on day 32
    days.push([32, 10]);
    const res = calculate(makeDaily(days), launch + 32);
    assert.equal(res.streak, 31);
    assert.equal(res.best, 31);
    assert.equal(res.freezes, 2); // 4 earned - 2 spent
    assert.deepEqual([...res.frozen], [launch + 30, launch + 31]);

    // Check unfinished day 35 after missing day 33 and day 34 (2 more freezes used by bridge(today))
    const pending = calculate(makeDaily(days), launch + 35);
    assert.equal(pending.streak, 31);
    assert.equal(pending.freezes, 0);
    assert.equal(pending.frozen.has(launch + 34), true);
    assert.equal(pending.frozen.has(launch + 33), true);
}

// 3b. Pre-launch gap (before 2026-12-29) does NOT spend freezes
{
    // 5 days well before launch (launch-10 .. launch-6), miss launch-5, play launch-4
    const days = [-10, -9, -8, -7, -6, -4].map(o => [o, 10]);
    const res = calculate(makeDaily(days), launch - 4);
    assert.equal(res.streak, 1);
    assert.equal(res.best, 5);
    assert.equal(res.freezes, 1); // Freeze earned at day 5 was NOT spent before launch
    assert.equal(res.frozen.size, 0);
}

// 3c. Unbridgeable gap when freezes > 0 (e.g. 5-day streak -> 1 freeze, misses 2 days)
{
    const days = [0, 1, 2, 3, 4].map(o => [o, 10]);
    const res = calculate(makeDaily(days), launch + 7);
    assert.equal(res.streak, 0);
    assert.equal(res.best, 5);
    if (res.freezes === 0 && res.frozen.has(launch + 5)) {
        findings.push('SW87-F2: streaks.js calculate() consumes available freezes and marks days frozen even when a gap is wider than available freezes and resets streak to 0');
    }
}

// 3d. One XP multiplier per day + earlier/later same-day play + invalid/tampered spent guards
{
    const days = Array.from({ length: 20 }, (_, i) => [i, 10]);
    // Day 0: 10 base + 2x => 20; Day 19: 35 base + 3x => 105 (bonus 70)
    // Tampered entries: day 2 tries 4x (invalid), day 5 tries 3x before day 20 earned any 3x token!
    const spent = {
        [launch]: 2,
        [launch + 2]: 4,
        [launch + 5]: 3,
        [launch + 19]: 3
    };
    const res = calculate(makeDaily(days.map(([o, xp]) => [o, o === 19 ? 35 : xp])), launch + 19, spent);
    assert.equal(res.used[launch], 2);
    assert.equal(res.used[launch + 2], undefined);
    assert.equal(res.used[launch + 5], undefined);
    assert.equal(res.used[launch + 19], 3);
    assert.equal(res.bonus, 10 + 70);
    assert.equal(res.timers[2], 2); // 1 (day 1) + 2 (day 10) - 1 spent = 2
    assert.equal(res.timers[3], 0); // 1 (day 20) - 1 spent = 0
}

// 3e. Spending a multiplier on a day with 0 base XP is ignored
{
    const res = calculate(makeDaily([[0, 10]]), launch + 1, { [launch + 1]: 2 });
    assert.equal(res.bonus, 0);
    assert.equal(res.timers[2], 1);
    assert.equal(res.used[launch + 1], undefined);
}

console.log('SW-87 Node logic checks passed.');
if (findings.length) {
    console.log('Findings observed:');
    for (const f of findings) console.log(' -', f);
}
