(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.SethiWayAdminSearchFixtures = factory();
    }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    return {
        adequate_with_ties: {
            label: 'Adequate sample with ties',
            data: {
                window_label: '30-day synthetic aggregate',
                top_tickers: [
                    { ticker: 'MSFT', count: 42 },
                    { ticker: 'AAPL', count: 42 },
                    { ticker: 'NVDA', count: 19 },
                    { ticker: 'AMZN', count: 19 },
                    { ticker: 'VOD.L', count: 11 },
                    { ticker: 'GOOGL', count: 8 },
                    { ticker: 'META', count: 5 },
                    { ticker: 'TSLA', count: 4 }
                ]
            }
        },
        small_sample: {
            label: 'Small sample (11 searches)',
            data: {
                window_label: '7-day synthetic aggregate',
                top_tickers: [
                    { ticker: 'AAPL', count: 5 },
                    { ticker: 'MSFT', count: 2 },
                    { ticker: 'NVDA', count: 2 },
                    { ticker: 'AZN.L', count: 2 }
                ]
            }
        },
        missing_and_invalid: {
            label: 'Missing counts & duplicate merge',
            data: {
                window_label: 'Mixed aggregate snapshot',
                top_tickers: [
                    { ticker: 'msft', count: 18 },
                    { ticker: 'MSFT', count: 6 },
                    { ticker: 'AAPL', count: 14 },
                    { ticker: 'BP.L', count: null },
                    { ticker: 'LLOY.L', count: undefined },
                    { ticker: 'TSLA', count: 0 },
                    { ticker: 'NVDA', count: -4 },
                    { ticker: '   ', count: 9 }
                ]
            }
        },
        missing_only: {
            label: 'Missing counts only',
            data: {
                window_label: 'Incomplete aggregate feed',
                top_tickers: [
                    { ticker: 'AAPL', count: null },
                    { ticker: 'MSFT', count: '' },
                    { ticker: 'VOD.L', count: -1 }
                ]
            }
        },
        long_symbols_and_ties: {
            label: 'Long symbols & #3 boundary tie',
            data: {
                window_label: 'Extended symbol synthetic fixture',
                top_tickers: [
                    { ticker: 'BRK.B', count: 15 },
                    { ticker: 'LON:SHEL-EXTENDED-SYNTH', count: 12 },
                    { ticker: 'NASDAQ:GOOGL', count: 10 },
                    { ticker: 'NYSE:UNH-CLASS-A', count: 10 },
                    { ticker: 'HSBA.L', count: 7 }
                ]
            }
        },
        empty: {
            label: 'Empty aggregate list',
            data: {
                window_label: 'Empty synthetic snapshot',
                top_tickers: []
            }
        }
    };
}));
