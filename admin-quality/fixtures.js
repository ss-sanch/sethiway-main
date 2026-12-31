(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.SethiWayAdminQualityFixtures = factory();
    }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    const REFERENCE_NOW = '2026-12-31T08:00:00Z';

    const FIXTURES = {
        mixed_defects: {
            label: 'Mixed defects (all 4 categories)',
            description: 'Synthetic admin snapshot containing duplicate daily rows, malformed timestamps, missing counts and stale snapshots.',
            now: REFERENCE_NOW,
            payload: {
                generated_at: '2026-12-31T07:55:00Z',
                metrics: {
                    overview_members: {
                        label: 'Overview & Members',
                        captured_at: '2026-12-31T07:45:00Z',
                        max_age_minutes: 60,
                        counts: {
                            verified_members: 142,
                            active_members_30d: -2,
                            recorded_browsers_30d: null,
                            total_events: 3890
                        }
                    },
                    daily_activity: {
                        label: 'Daily Activity Aggregates',
                        captured_at: '2026-12-31T07:30:00Z',
                        max_age_minutes: 1440,
                        daily_aggregates: [
                            { date: '2026-12-28', events: 412, active_browsers: 109, updated_at: '2026-12-29T00:05:00Z' },
                            { date: '2026-12-29', events: 389, active_browsers: 97, updated_at: '2026-12-30T00:05:00Z' },
                            { date: '2026-12-29', events: 415, active_browsers: 97, updated_at: '2026-12-30T00:12:00Z' },
                            { date: '2026-12-30', events: 430, active_browsers: null, updated_at: '2026-12-31T00:05:00Z' }
                        ]
                    },
                    top_tickers: {
                        label: 'Most Searched Tickers',
                        captured_at: '2026-12-31T04:35:00Z',
                        max_age_minutes: 60,
                        counts: {
                            tracked_tickers: 4,
                            total_searches: 260
                        },
                        rows: [
                            { ticker: 'AAPL', count: 148, updated_at: '2026-12-31T04:35:00Z' },
                            { ticker: 'MSFT', count: null, updated_at: '2026-12-31T04:35:00Z' },
                            { ticker: 'AZN.L', count: 0, updated_at: '2026-12-31T04:35:00Z' },
                            { ticker: 'NVDA', count: '', updated_at: '2026-12-31T04:35:00Z' }
                        ]
                    },
                    stock_loads: {
                        label: 'SethiStock Load Performance',
                        captured_at: '2026-12-31T07:50:00Z',
                        max_age_minutes: 30,
                        counts: {
                            samples: 64,
                            timeouts: 0
                        },
                        recent_timestamps: [
                            '2026-12-31T07:49:10Z',
                            '2026-02-29T10:00:00Z',
                            '31/12/2026 07:48'
                        ]
                    },
                    service_health: {
                        label: 'Service Health',
                        captured_at: '2026-12-31T07:12:00Z',
                        max_age_minutes: 15,
                        counts: {
                            operational_services: 2,
                            degraded_services: 0
                        }
                    }
                }
            }
        },
        healthy_with_zeros: {
            label: 'Healthy snapshot (valid zeros preserved)',
            description: 'All five metrics fresh and valid, including genuine zero counts.',
            now: REFERENCE_NOW,
            payload: {
                generated_at: '2026-12-31T07:58:00Z',
                metrics: {
                    overview_members: {
                        label: 'Overview & Members',
                        captured_at: '2026-12-31T07:50:00Z',
                        max_age_minutes: 60,
                        counts: {
                            verified_members: 142,
                            active_members_30d: 48,
                            recorded_browsers_30d: 920,
                            total_events: 4010
                        }
                    },
                    daily_activity: {
                        label: 'Daily Activity Aggregates',
                        captured_at: '2026-12-31T07:30:00Z',
                        max_age_minutes: 1440,
                        daily_aggregates: [
                            { date: '2026-12-28', events: 0, active_browsers: 0, updated_at: '2026-12-29T00:05:00Z' },
                            { date: '2026-12-29', events: 389, active_browsers: 97, updated_at: '2026-12-30T00:05:00Z' },
                            { date: '2026-12-30', events: 430, active_browsers: 114, updated_at: '2026-12-31T00:05:00Z' }
                        ]
                    },
                    top_tickers: {
                        label: 'Most Searched Tickers',
                        captured_at: '2026-12-31T07:45:00Z',
                        max_age_minutes: 60,
                        counts: {
                            tracked_tickers: 3,
                            total_searches: 260
                        },
                        rows: [
                            { ticker: 'AAPL', count: 148, updated_at: '2026-12-31T07:45:00Z' },
                            { ticker: 'MSFT', count: 112, updated_at: '2026-12-31T07:45:00Z' },
                            { ticker: 'BARC.L', count: 0, updated_at: '2026-12-31T07:45:00Z' }
                        ]
                    },
                    stock_loads: {
                        label: 'SethiStock Load Performance',
                        captured_at: '2026-12-31T07:52:00Z',
                        max_age_minutes: 30,
                        counts: {
                            samples: 86,
                            timeouts: 0
                        },
                        recent_timestamps: [
                            '2026-12-31T07:51:12Z',
                            '2026-12-31T07:48:04Z'
                        ]
                    },
                    service_health: {
                        label: 'Service Health',
                        captured_at: '2026-12-31T07:56:00Z',
                        max_age_minutes: 15,
                        counts: {
                            operational_services: 2,
                            degraded_services: 0
                        }
                    }
                }
            }
        },
        duplicate_daily_bst: {
            label: 'Duplicate daily aggregates (UK timezone boundary)',
            description: 'Tests exact duplicates and conflicting duplicates caused by BST/UTC midnight rollover.',
            now: '2026-07-16T08:00:00Z',
            payload: {
                generated_at: '2026-07-16T07:55:00Z',
                metrics: {
                    daily_activity: {
                        label: 'Daily Activity Aggregates',
                        captured_at: '2026-07-16T07:55:00Z',
                        max_age_minutes: 1440,
                        daily_aggregates: [
                            { date: '2026-07-14', events: 210, active_browsers: 64, updated_at: '2026-07-15T00:05:00Z' },
                            { date: '2026-07-14', events: 210, active_browsers: 64, updated_at: '2026-07-15T00:06:00Z' },
                            { date: '2026-07-14T23:30:00Z', events: 310, active_browsers: 82, updated_at: '2026-07-16T00:05:00Z' },
                            { date: '2026-07-15', events: 345, active_browsers: 88, updated_at: '2026-07-16T00:10:00Z' }
                        ]
                    }
                }
            }
        },
        malformed_timestamps: {
            label: 'Malformed & future timestamps',
            description: 'Tests impossible calendar dates, missing timezones, non-ISO formatting and future timestamps.',
            now: REFERENCE_NOW,
            payload: {
                generated_at: '2026-12-31T07:55:00Z',
                metrics: {
                    stock_loads: {
                        label: 'SethiStock Load Performance',
                        captured_at: '2026-12-31T07:50:00',
                        max_age_minutes: 30,
                        counts: { samples: 24, timeouts: 1 },
                        recent_timestamps: [
                            '2026-04-31T12:00:00Z',
                            '2027-01-01T09:00:00Z',
                            ''
                        ]
                    },
                    top_tickers: {
                        label: 'Most Searched Tickers',
                        captured_at: '2026-12-31T07:50:00Z',
                        max_age_minutes: 60,
                        rows: [
                            { ticker: 'AAPL', count: 55, updated_at: 'not-a-timestamp' }
                        ]
                    }
                }
            }
        },
        missing_counts_vs_zero: {
            label: 'Missing counts vs valid zero',
            description: 'Distinguishes null, blank, negative and decimal values from valid zero counts.',
            now: REFERENCE_NOW,
            payload: {
                generated_at: '2026-12-31T07:55:00Z',
                metrics: {
                    overview_members: {
                        label: 'Overview & Members',
                        captured_at: '2026-12-31T07:55:00Z',
                        max_age_minutes: 60,
                        counts: {
                            verified_members: 0,
                            active_members_30d: null,
                            recorded_browsers_30d: '',
                            total_events: 12.5
                        }
                    },
                    top_tickers: {
                        label: 'Most Searched Tickers',
                        captured_at: '2026-12-31T07:55:00Z',
                        max_age_minutes: 60,
                        rows: [
                            { ticker: 'SHEL.L', count: 0, updated_at: '2026-12-31T07:55:00Z' },
                            { ticker: 'TSLA', count: -4, updated_at: '2026-12-31T07:55:00Z' }
                        ]
                    }
                }
            }
        },
        stale_snapshots: {
            label: 'Stale & unverified snapshots',
            description: 'Compares fresh, stale warning, critically stale error and missing snapshot capture times.',
            now: REFERENCE_NOW,
            payload: {
                generated_at: '2026-12-31T07:55:00Z',
                metrics: {
                    service_health: {
                        label: 'Service Health',
                        captured_at: '2026-12-31T07:50:00Z',
                        max_age_minutes: 15,
                        counts: { operational_services: 2, degraded_services: 0 }
                    },
                    stock_loads: {
                        label: 'SethiStock Load Performance',
                        captured_at: '2026-12-31T07:10:00Z',
                        max_age_minutes: 30,
                        counts: { samples: 40, timeouts: 0 }
                    },
                    top_tickers: {
                        label: 'Most Searched Tickers',
                        captured_at: '2026-12-31T01:00:00Z',
                        max_age_minutes: 60,
                        counts: { tracked_tickers: 5, total_searches: 180 }
                    },
                    overview_members: {
                        label: 'Overview & Members',
                        captured_at: null,
                        max_age_minutes: 60,
                        counts: { verified_members: 142, active_members_30d: 48 }
                    }
                }
            }
        }
    };

    return FIXTURES;
}));
