(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.SethiWayAdminActivityFixtures = factory();
    }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    const REFERENCE_NOW = '2026-12-30T18:30:00Z';

    const SCENARIOS = {
        steadyGrowth: {
            label: 'Complete 14-day history (today partial excluded)',
            now: REFERENCE_NOW,
            defaultTimeZone: 'Europe/London',
            records: [
                { date: '2026-12-16', events: 180, recorded_browsers: 74, active_members: 18, stock_searches: 92, quant_runs: 14 },
                { date: '2026-12-17', events: 195, recorded_browsers: 80, active_members: 20, stock_searches: 98, quant_runs: 16 },
                { date: '2026-12-18', events: 210, recorded_browsers: 86, active_members: 21, stock_searches: 105, quant_runs: 15 },
                { date: '2026-12-19', events: 140, recorded_browsers: 60, active_members: 14, stock_searches: 68, quant_runs: 10 },
                { date: '2026-12-20', events: 135, recorded_browsers: 58, active_members: 15, stock_searches: 64, quant_runs: 9 },
                { date: '2026-12-21', events: 220, recorded_browsers: 90, active_members: 22, stock_searches: 112, quant_runs: 18 },
                { date: '2026-12-22', events: 220, recorded_browsers: 92, active_members: 24, stock_searches: 111, quant_runs: 18 },
                { date: '2026-12-23', events: 230, recorded_browsers: 96, active_members: 25, stock_searches: 118, quant_runs: 20 },
                { date: '2026-12-24', events: 205, recorded_browsers: 84, active_members: 22, stock_searches: 104, quant_runs: 17 },
                { date: '2026-12-25', events: 160, recorded_browsers: 65, active_members: 16, stock_searches: 74, quant_runs: 11 },
                { date: '2026-12-26', events: 175, recorded_browsers: 72, active_members: 19, stock_searches: 82, quant_runs: 12 },
                { date: '2026-12-27', events: 240, recorded_browsers: 99, active_members: 26, stock_searches: 121, quant_runs: 21 },
                { date: '2026-12-28', events: 265, recorded_browsers: 108, active_members: 29, stock_searches: 138, quant_runs: 24 },
                { date: '2026-12-29', events: 285, recorded_browsers: 116, active_members: 31, stock_searches: 147, quant_runs: 25 },
                // In-progress day: must be excluded from complete 7-day comparison
                { date: '2026-12-30', events: 95, recorded_browsers: 41, active_members: 12, stock_searches: 49, quant_runs: 8 }
            ]
        },

        missingDatesAndPartial: {
            label: 'Missing dates & partial day inside window',
            now: REFERENCE_NOW,
            defaultTimeZone: 'Europe/London',
            records: [
                { date: '2026-12-16', events: 160, recorded_browsers: 64, active_members: 14, stock_searches: 80, quant_runs: 10 },
                { date: '2026-12-17', events: 170, recorded_browsers: 68, active_members: 15, stock_searches: 86, quant_runs: 12 },
                // 2026-12-18 missing
                { date: '2026-12-19', events: 150, recorded_browsers: 62, active_members: 13, stock_searches: 75, quant_runs: 9 },
                { date: '2026-12-20', events: 145, recorded_browsers: 59, active_members: 12, stock_searches: 72, quant_runs: 8 },
                { date: '2026-12-21', events: 185, recorded_browsers: 75, active_members: 16, stock_searches: 95, quant_runs: 11 },
                { date: '2026-12-22', events: 190, recorded_browsers: 78, active_members: 17, stock_searches: 98, quant_runs: 12 },
                { date: '2026-12-23', events: 205, recorded_browsers: 84, active_members: 19, stock_searches: 104, quant_runs: 14 },
                // 2026-12-24 missing
                { date: '2026-12-25', events: 120, recorded_browsers: 48, active_members: 11, stock_searches: 58, quant_runs: 7 },
                { date: '2026-12-26', events: 140, recorded_browsers: 55, active_members: 12, stock_searches: 68, quant_runs: 8, partial: true },
                { date: '2026-12-27', events: 215, recorded_browsers: 88, active_members: 20, stock_searches: 112, quant_runs: 15 },
                { date: '2026-12-28', events: 225, recorded_browsers: 92, active_members: 21, stock_searches: 118, quant_runs: 16 },
                { date: '2026-12-29', events: 240, recorded_browsers: 96, active_members: 23, stock_searches: 124, quant_runs: 17 },
                { date: '2026-12-30', events: 72, recorded_browsers: 30, active_members: 8, stock_searches: 34, quant_runs: 4 }
            ]
        },

        zeroBaseline: {
            label: 'Zero baselines in previous window',
            now: REFERENCE_NOW,
            defaultTimeZone: 'Europe/London',
            records: [
                { date: '2026-12-16', events: 100, recorded_browsers: 45, active_members: 0, stock_searches: 50, quant_runs: 0 },
                { date: '2026-12-17', events: 110, recorded_browsers: 48, active_members: 0, stock_searches: 55, quant_runs: 0 },
                { date: '2026-12-18', events: 105, recorded_browsers: 46, active_members: 0, stock_searches: 52, quant_runs: 0 },
                { date: '2026-12-19', events: 95, recorded_browsers: 40, active_members: 0, stock_searches: 46, quant_runs: 0 },
                { date: '2026-12-20', events: 90, recorded_browsers: 38, active_members: 0, stock_searches: 44, quant_runs: 0 },
                { date: '2026-12-21', events: 120, recorded_browsers: 52, active_members: 0, stock_searches: 60, quant_runs: 0 },
                { date: '2026-12-22', events: 115, recorded_browsers: 50, active_members: 0, stock_searches: 58, quant_runs: 0 },
                { date: '2026-12-23', events: 130, recorded_browsers: 56, active_members: 4, stock_searches: 64, quant_runs: 0 },
                { date: '2026-12-24', events: 125, recorded_browsers: 54, active_members: 3, stock_searches: 62, quant_runs: 0 },
                { date: '2026-12-25', events: 100, recorded_browsers: 44, active_members: 2, stock_searches: 48, quant_runs: 0 },
                { date: '2026-12-26', events: 110, recorded_browsers: 47, active_members: 3, stock_searches: 53, quant_runs: 0 },
                { date: '2026-12-27', events: 140, recorded_browsers: 60, active_members: 5, stock_searches: 70, quant_runs: 0 },
                { date: '2026-12-28', events: 145, recorded_browsers: 63, active_members: 6, stock_searches: 74, quant_runs: 0 },
                { date: '2026-12-29', events: 150, recorded_browsers: 65, active_members: 7, stock_searches: 78, quant_runs: 0 }
            ]
        },

        timezoneBoundary: {
            label: 'Timestamped UTC boundary shift (try London vs New York vs Tokyo)',
            now: '2026-12-30T21:30:00Z',
            defaultTimeZone: 'Europe/London',
            records: [
                // 15–28 Dec baseline
                { timestamp: '2026-12-15T12:00:00Z', events: 90, recorded_browsers: 40, active_members: 10, stock_searches: 45, quant_runs: 5 },
                { timestamp: '2026-12-16T12:00:00Z', events: 100, recorded_browsers: 42, active_members: 11, stock_searches: 50, quant_runs: 6 },
                { timestamp: '2026-12-17T12:00:00Z', events: 110, recorded_browsers: 44, active_members: 12, stock_searches: 55, quant_runs: 7 },
                { timestamp: '2026-12-18T12:00:00Z', events: 115, recorded_browsers: 45, active_members: 12, stock_searches: 58, quant_runs: 7 },
                { timestamp: '2026-12-19T12:00:00Z', events: 95, recorded_browsers: 38, active_members: 9, stock_searches: 47, quant_runs: 5 },
                { timestamp: '2026-12-20T12:00:00Z', events: 92, recorded_browsers: 37, active_members: 9, stock_searches: 44, quant_runs: 5 },
                { timestamp: '2026-12-21T12:00:00Z', events: 120, recorded_browsers: 49, active_members: 13, stock_searches: 60, quant_runs: 8 },
                { timestamp: '2026-12-22T12:00:00Z', events: 125, recorded_browsers: 51, active_members: 14, stock_searches: 63, quant_runs: 8 },
                { timestamp: '2026-12-23T12:00:00Z', events: 130, recorded_browsers: 53, active_members: 15, stock_searches: 66, quant_runs: 9 },
                { timestamp: '2026-12-24T12:00:00Z', events: 112, recorded_browsers: 46, active_members: 12, stock_searches: 56, quant_runs: 7 },
                { timestamp: '2026-12-25T12:00:00Z', events: 85, recorded_browsers: 34, active_members: 8, stock_searches: 41, quant_runs: 4 },
                { timestamp: '2026-12-26T12:00:00Z', events: 105, recorded_browsers: 43, active_members: 11, stock_searches: 52, quant_runs: 6 },
                { timestamp: '2026-12-27T12:00:00Z', events: 135, recorded_browsers: 55, active_members: 16, stock_searches: 68, quant_runs: 9 },
                { timestamp: '2026-12-28T12:00:00Z', events: 145, recorded_browsers: 58, active_members: 17, stock_searches: 74, quant_runs: 10 },
                // 29 Dec late UTC falls on 29 Dec in London/New York, but 30 Dec in Tokyo (UTC+9)
                { timestamp: '2026-12-29T23:30:00Z', events: 160, recorded_browsers: 64, active_members: 19, stock_searches: 82, quant_runs: 12 },
                // 30 Dec early UTC falls on 29 Dec in New York (19:30 EST) and 30 Dec in London/Tokyo
                { timestamp: '2026-12-30T00:30:00Z', events: 50, recorded_browsers: 20, active_members: 6, stock_searches: 25, quant_runs: 3 },
                // 30 Dec afternoon UTC falls on 30 Dec in London/New York, and 31 Dec (today) in Tokyo
                { timestamp: '2026-12-30T16:00:00Z', events: 70, recorded_browsers: 28, active_members: 8, stock_searches: 35, quant_runs: 4 }
            ]
        },

        insufficientHistory: {
            label: 'Insufficient history (no prior window)',
            now: REFERENCE_NOW,
            defaultTimeZone: 'Europe/London',
            records: [
                { date: '2026-12-27', events: 84, recorded_browsers: 36, active_members: 9, stock_searches: 41, quant_runs: 5 },
                { date: '2026-12-28', events: 96, recorded_browsers: 42, active_members: 11, stock_searches: 49, quant_runs: 6 },
                { date: '2026-12-29', events: 104, recorded_browsers: 46, active_members: 12, stock_searches: 54, quant_runs: 7 },
                { date: '2026-12-30', events: 38, recorded_browsers: 18, active_members: 4, stock_searches: 19, quant_runs: 2 }
            ]
        }
    };

    return {
        REFERENCE_NOW,
        SCENARIOS
    };
}));
