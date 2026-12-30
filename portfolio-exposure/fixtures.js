/* Synthetic portfolio fixtures for the SW-86 runnable demo and offline tests.
 * All holdings and balances are fictional.
 */
(function (root, factory) {
    'use strict';
    const data = factory();
    if (typeof module !== 'undefined' && module.exports) {
        module.exports = data;
    }
    if (root && typeof root === 'object') {
        root.SethiPortfolioExposureFixtures = data;
    }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    return {
        balancedGlobal: {
            label: 'Global + duplicates',
            description: 'Seven synthetic lots across six tickers (including two MSFT lots) plus GBP cash.',
            portfolio: {
                cashGbp: 8000,
                cashCurrency: 'GBP',
                holdings: [
                    { id: 'lot-msft-1', ticker: 'MSFT', name: 'Microsoft', marketValueGbp: 14000, sector: 'Technology', currency: 'USD' },
                    { id: 'lot-msft-2', ticker: 'msft', name: 'Microsoft', marketValueGbp: 10000, sector: 'Technology', currency: 'USD' },
                    { id: 'lot-aapl-1', ticker: 'AAPL', name: 'Apple', marketValueGbp: 16000, sector: 'Technology', currency: 'USD' },
                    { id: 'lot-vwrp-1', ticker: 'VWRP.L', name: 'Vanguard FTSE All-World', marketValueGbp: 18000, sector: 'Global Equity ETF', currency: 'GBP' },
                    { id: 'lot-azn-1', ticker: 'AZN.L', name: 'AstraZeneca', marketValueGbp: 12000, sector: 'Healthcare', currency: 'GBP' },
                    { id: 'lot-jpm-1', ticker: 'JPM', name: 'JPMorgan Chase', marketValueGbp: 12000, sector: 'Financials', currency: 'USD' },
                    { id: 'lot-nvda-1', ticker: 'NVDA', name: 'NVIDIA', marketValueGbp: 10000, sector: 'Technology', currency: 'USD' }
                ]
            }
        },
        concentratedMissing: {
            label: 'Concentrated + unknown',
            description: 'Heavy top holding and positions missing sector or currency metadata.',
            portfolio: {
                cashGbp: 10000,
                cashCurrency: 'GBP',
                holdings: [
                    { id: 'c-1', ticker: 'NVDA', name: 'NVIDIA', marketValueGbp: 50000, sector: 'Technology', currency: 'USD' },
                    { id: 'c-2', ticker: 'PRIV.L', name: 'Unclassified Holding', marketValueGbp: 20000, sector: null, currency: null },
                    { id: 'c-3', ticker: 'EURB.DE', name: 'Euro Bond Fund', marketValueGbp: 10000, sector: 'Fixed Income', currency: 'EUR' },
                    { id: 'c-4', ticker: 'MYST', name: 'Sector Pending Co', marketValueGbp: 10000, sector: '', currency: 'USD' }
                ]
            }
        },
        allCash: {
            label: 'All cash',
            description: 'Cash-only portfolio with zero invested holdings.',
            portfolio: {
                cashGbp: 25000,
                cashCurrency: 'GBP',
                holdings: []
            }
        },
        edgeAndInvalid: {
            label: 'Edge & invalid rows',
            description: 'Includes zero-value lot, duplicate ticker, negative value, NaN value and missing ticker.',
            portfolio: {
                cashGbp: 5000,
                cashCurrency: 'GBP',
                holdings: [
                    { id: 'e-1', ticker: ' aapl ', name: 'Apple', marketValueGbp: 15000, sector: 'Technology', currency: 'USD' },
                    { id: 'e-2', ticker: 'AAPL', marketValueGbp: 5000, sector: null, currency: 'USD' },
                    { id: 'e-3', ticker: 'ZERO.L', name: 'Zeroed Position', marketValueGbp: 0, sector: 'Industrials', currency: 'GBP' },
                    { id: 'e-bad-neg', ticker: 'BAD1', marketValueGbp: -1200, sector: 'Energy', currency: 'USD' },
                    { id: 'e-bad-nan', ticker: 'BAD2', marketValueGbp: 'not-a-number', sector: 'Energy', currency: 'USD' },
                    { id: 'e-bad-tkr', ticker: '', marketValueGbp: 3000, sector: 'Utilities', currency: 'GBP' }
                ]
            }
        },
        zeroEmpty: {
            label: 'Zero / empty',
            description: 'Empty portfolio with £0 invested and £0 cash.',
            portfolio: {
                cashGbp: 0,
                cashCurrency: 'GBP',
                holdings: []
            }
        }
    };
});
