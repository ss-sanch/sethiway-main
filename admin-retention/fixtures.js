(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.SethiAdminRetentionFixtures = factory();
    }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    const SCENARIOS = {
        standard: {
            id: 'standard',
            name: 'Mixed realistic cohorts (1 Jan 2027)',
            description: 'Synthetic weekly member aggregates showing mature cohorts, immature Week 1/Week 4 windows, missing telemetry, a zero baseline and a tiny sample.',
            asOfDate: '2027-01-01',
            minSampleSize: 10,
            cohorts: [
                {
                    cohortId: '2026-W42',
                    cohortStart: '2026-10-12',
                    cohortSize: 120,
                    week1Returned: 54,
                    week4Returned: 30
                },
                {
                    cohortId: '2026-W43',
                    cohortStart: '2026-10-19',
                    cohortSize: 100,
                    week1Returned: 42,
                    week4Returned: 22
                },
                {
                    cohortId: '2026-W44',
                    cohortStart: '2026-10-26',
                    cohortSize: 6,
                    week1Returned: 3,
                    week4Returned: 1
                },
                {
                    cohortId: '2026-W45',
                    cohortStart: '2026-11-02',
                    cohortSize: 80,
                    week1Returned: 32,
                    week4Returned: null
                },
                {
                    cohortId: '2026-W46',
                    cohortStart: '2026-11-09',
                    cohortSize: 0,
                    week1Returned: 0,
                    week4Returned: 0
                },
                {
                    cohortId: '2026-W48',
                    cohortStart: '2026-11-23',
                    cohortSize: 110,
                    week1Returned: 44,
                    week4Returned: 25
                },
                {
                    cohortId: '2026-W49',
                    cohortStart: '2026-11-30',
                    cohortSize: 95,
                    week1Returned: 38,
                    week4Returned: 4
                },
                {
                    cohortId: '2026-W52',
                    cohortStart: '2026-12-21',
                    cohortSize: 64,
                    week1Returned: 11,
                    week4Returned: null
                },
                {
                    cohortId: '2026-W53',
                    cohortStart: '2026-12-28',
                    cohortSize: 42,
                    week1Returned: null,
                    week4Returned: null
                }
            ]
        },
        edgeCases: {
            id: 'edgeCases',
            name: 'Missing, tiny and corrupt edge cases',
            description: 'Synthetic stress fixture covering missing baseline counts, impossible counts above 100%, negative numbers, invalid calendar dates and duplicate cohort rows.',
            asOfDate: '2027-01-01',
            minSampleSize: 10,
            cohorts: [
                {
                    cohortId: '2026-W41',
                    cohortStart: '2026-10-05',
                    cohortSize: null,
                    week1Returned: 12,
                    week4Returned: 5
                },
                {
                    cohortId: '2026-W44',
                    cohortStart: '2026-10-26',
                    cohortSize: 8,
                    week1Returned: 4,
                    week4Returned: 2
                },
                {
                    cohortId: '2026-W45-ERR',
                    cohortStart: '2026-11-02',
                    cohortSize: 20,
                    week1Returned: 25,
                    week4Returned: -1
                },
                {
                    cohortId: '2026-W45-DUP',
                    cohortStart: '2026-11-02',
                    cohortSize: 20,
                    week1Returned: 10,
                    week4Returned: 5
                },
                {
                    cohortId: '2026-BAD-DATE',
                    cohortStart: '2026-02-30',
                    cohortSize: 50,
                    week1Returned: 20,
                    week4Returned: 10
                }
            ]
        },
        allImmature: {
            id: 'allImmature',
            name: 'Launch fortnight (all immature)',
            description: 'Early post-launch cohorts where neither Week 1 nor Week 4 windows have completed yet.',
            asOfDate: '2027-01-01',
            minSampleSize: 10,
            cohorts: [
                {
                    cohortId: '2026-W52',
                    cohortStart: '2026-12-21',
                    cohortSize: 52,
                    week1Returned: 9,
                    week4Returned: null
                },
                {
                    cohortId: '2026-W53',
                    cohortStart: '2026-12-28',
                    cohortSize: 38,
                    week1Returned: null,
                    week4Returned: null
                }
            ]
        },
        empty: {
            id: 'empty',
            name: 'Empty aggregate dataset',
            description: 'Verifies clean empty-state messaging when no aggregate cohorts are available.',
            asOfDate: '2027-01-01',
            minSampleSize: 10,
            cohorts: []
        }
    };

    return {
        SCENARIOS,
        getScenario(id) {
            return SCENARIOS[id] || SCENARIOS.standard;
        }
    };
}));
