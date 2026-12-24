'use strict';

// Purely synthetic fictional fixtures for SW-37 offline tests.
// Contains no real account holdings, credentials or personal data.

const BASE_TIME = Date.parse('2026-12-24T08:00:00Z');
const API_BASE = 'https://sethistock-api.onrender.com/api/portfolio/fundamental';

function generateDates(count = 40, endIso = '2026-12-23') {
    const dates = [];
    const end = new Date(`${endIso}T00:00:00Z`);
    let cursor = new Date(end);
    while (dates.length < count) {
        const day = cursor.getUTCDay();
        if (day !== 0 && day !== 6) dates.push(cursor.toISOString().slice(0, 10));
        cursor.setUTCDate(cursor.getUTCDate() - 1);
    }
    return dates.reverse();
}

const DATES = generateDates(40, '2026-12-23');

const CORE_PAYLOAD = {
    portfolio: {
        slug: 'fundamental',
        name: 'Synthetic Fundamental Portfolio',
        description: 'Fictional test portfolio used solely for SW-37 offline loading and reliability checks.',
        initial_capital: 100000,
        inception_date: '2025-01-15',
        base_currency: 'GBP'
    },
    snapshot: {
        portfolio_value: 112500,
        base_currency: 'GBP',
        cash_value: 11250,
        cash_weight_pct: 10.0,
        pricing_timestamp: '2026-12-23T16:30:00Z',
        holdings: [
            {
                symbol: 'ACME',
                name: 'Acme Industrial Systems',
                quantity: 120,
                weight_pct: 32.0,
                average_cost: 250.0,
                current_price: 300.0,
                currency: 'GBP',
                unrealised_return_pct: 20.0,
                unrealised_pnl: 6000.0
            },
            {
                symbol: 'NOVA',
                name: 'Nova Cloud Platforms',
                quantity: 200,
                weight_pct: 28.0,
                average_cost: 140.0,
                current_price: 157.5,
                currency: 'USD',
                unrealised_return_pct: 12.5,
                unrealised_pnl: 3500.0
            },
            {
                symbol: 'BRDG',
                name: 'Bridgeport Healthcare plc',
                quantity: 300,
                weight_pct: 18.0,
                average_cost: 60.0,
                current_price: 67.5,
                currency: 'GBP',
                unrealised_return_pct: 12.5,
                unrealised_pnl: 2250.0
            },
            {
                symbol: 'CLD',
                name: 'Caledonia Logistics Group',
                quantity: 150,
                weight_pct: 12.0,
                average_cost: 85.0,
                current_price: 90.0,
                currency: 'GBP',
                unrealised_return_pct: 5.88,
                unrealised_pnl: 750.0
            }
        ]
    }
};

const UPDATED_CORE_PAYLOAD = {
    ...CORE_PAYLOAD,
    snapshot: {
        ...CORE_PAYLOAD.snapshot,
        portfolio_value: 114000,
        pricing_timestamp: '2026-12-24T07:55:00Z',
        holdings: CORE_PAYLOAD.snapshot.holdings.map((h, i) =>
            i === 0
                ? { ...h, current_price: 312.5, unrealised_return_pct: 25.0, unrealised_pnl: 7500.0 }
                : h
        )
    }
};

const NULL_NUMERIC_CORE_PAYLOAD = {
    portfolio: { ...CORE_PAYLOAD.portfolio, inception_date: 'not-a-date' },
    snapshot: {
        ...CORE_PAYLOAD.snapshot,
        pricing_timestamp: 'invalid-ts',
        holdings: [
            {
                symbol: 'ACME',
                name: 'Acme Industrial Systems',
                quantity: 120,
                weight_pct: 90.0,
                average_cost: null,
                current_price: null,
                currency: 'GBP',
                unrealised_return_pct: null,
                unrealised_pnl: null
            }
        ]
    }
};

function linearSeries(start, end, len) {
    return Array.from({ length: len }, (_, i) => Number((start + (end - start) * (i / (len - 1))).toFixed(2)));
}

const PERFORMANCE_PAYLOAD = {
    base_currency: 'GBP',
    dates: DATES,
    portfolio: linearSeries(100, 112.5, DATES.length),
    benchmarks: {
        '^SP500TR': { values: linearSeries(100, 108.0, DATES.length) },
        'QQQ': { values: linearSeries(100, 110.2, DATES.length) },
        'VWRL.L': { values: linearSeries(100, 106.4, DATES.length) }
    }
};

const UPDATED_PERFORMANCE_PAYLOAD = {
    ...PERFORMANCE_PAYLOAD,
    portfolio: linearSeries(100, 114.0, DATES.length),
    benchmarks: {
        '^SP500TR': { values: linearSeries(100, 108.5, DATES.length) },
        'QQQ': { values: linearSeries(100, 110.8, DATES.length) },
        'VWRL.L': { values: linearSeries(100, 106.9, DATES.length) }
    }
};

const EXPOSURES_PAYLOAD = {
    portfolio: { holding_count: 4 },
    coverage: {
        sector_lookthrough_pct: 100.0,
        geography_lookthrough_pct: 100.0,
        metadata_failures: []
    },
    largest: {
        sector: { label: 'Industrials', weight_pct: 48.9 },
        currency: { label: 'GBP', weight_pct: 72.0 }
    },
    exposures: {
        security_type: [{ label: 'Equity', weight_pct: 90.0 }],
        sector: [
            { label: 'Industrials', weight_pct: 48.9 },
            { label: 'Technology', weight_pct: 31.1 },
            { label: 'Healthcare', weight_pct: 20.0 }
        ],
        currency: [
            { label: 'GBP', weight_pct: 72.0 },
            { label: 'USD', weight_pct: 28.0 }
        ],
        geography: [
            { label: 'United Kingdom', weight_pct: 68.9 },
            { label: 'United States', weight_pct: 31.1 }
        ]
    },
    methodology: 'Synthetic look-through classification fixture.'
};

const RISK_PAYLOAD = {
    portfolio: { holding_count: 4 },
    parameters: { observations: 40, confidence: 0.99, horizon_days: 10, lookback: '2y' },
    concentration: {
        top_risk_contributor: { ticker: 'ACME', contribution_pct: 38.0, invested_weight_pct: 35.6 },
        top_5_invested_weight_pct: 100.0,
        effective_holdings: 3.4,
        weighted_average_correlation: 0.35,
        largest_risk_weight_gap: { ticker: 'ACME', contribution_pct: 38.0, invested_weight_pct: 35.6, risk_minus_weight_pp: 2.4 },
        highest_correlation_pair: { left: 'ACME', right: 'NOVA', correlation: 0.52 },
        lowest_correlation_pair: { left: 'BRDG', right: 'CLD', correlation: 0.14 }
    },
    attribution: {
        diversification_pct: 18.5,
        components: [
            { ticker: 'ACME', contribution_pct: 38.0, invested_weight_pct: 35.6 },
            { ticker: 'NOVA', contribution_pct: 33.0, invested_weight_pct: 31.1 },
            { ticker: 'BRDG', contribution_pct: 17.0, invested_weight_pct: 20.0 },
            { ticker: 'CLD', contribution_pct: 12.0, invested_weight_pct: 13.3 }
        ]
    },
    correlation: {
        tickers: ['ACME', 'NOVA', 'BRDG', 'CLD'],
        matrix: {
            ACME: { ACME: 1.0, NOVA: 0.52, BRDG: 0.25, CLD: 0.30 },
            NOVA: { ACME: 0.52, NOVA: 1.0, BRDG: 0.20, CLD: 0.28 },
            BRDG: { ACME: 0.25, NOVA: 0.20, BRDG: 1.0, CLD: 0.14 },
            CLD: { ACME: 0.30, NOVA: 0.28, BRDG: 0.14, CLD: 1.0 }
        }
    },
    methodology: 'Synthetic Euler VaR fixture.'
};

const FX_PAYLOAD = {
    portfolio: { foreign_currency_count: 1, foreign_quote_weight_pct: 28.0, foreign_quote_value: 31500 },
    decomposition: {
        fx_effect: -420,
        local_price_effect: 3920,
        reconciliation_error: 0,
        largest_fx_effect: { symbol: 'NOVA', currency: 'USD', fx_effect: -420, fx_rate_change_since_entry_pct: -1.3 }
    },
    currencies: [
        { currency: 'USD', periods: { SI: { start_date: DATES[0], change_pct: -1.3 }, '1M': { start_date: DATES[18], change_pct: -0.4 } } }
    ],
    holdings: [
        { symbol: 'NOVA', local_price_effect: 3920, fx_effect: -420 }
    ],
    scenarios: [
        { gbp_move_pct: -5, nav_impact_pct: 1.4, pnl_impact: 1575 },
        { gbp_move_pct: 1, nav_impact_pct: -0.28, pnl_impact: -315 },
        { gbp_move_pct: 5, nav_impact_pct: -1.4, pnl_impact: -1575 }
    ],
    history: {
        USD: { dates: DATES, rates: linearSeries(0.80, 0.79, DATES.length) }
    },
    methodology: 'Synthetic FX translation fixture.'
};

const ATTRIBUTION_PAYLOAD = {
    periods: {
        '1M': {
            start_date: DATES[DATES.length - 22],
            end_date: DATES[DATES.length - 1],
            portfolio_return_pct: 3.1,
            total_pnl: 3380,
            component_contribution_pp: 3.1,
            reconciliation_error: 0.0,
            components: [
                { symbol: 'ACME', name: 'Acme Industrial Systems', average_weight_pct: 32.0, pnl: 1800, contribution_pp: 1.65 },
                { symbol: 'NOVA', name: 'Nova Cloud Platforms', average_weight_pct: 28.0, pnl: 1200, contribution_pp: 1.1 },
                { symbol: 'BRDG', name: 'Bridgeport Healthcare plc', average_weight_pct: 18.0, pnl: 500, contribution_pp: 0.46 },
                { symbol: 'CLD', name: 'Caledonia Logistics Group', average_weight_pct: 12.0, pnl: -120, contribution_pp: -0.11 }
            ]
        },
        SI: {
            start_date: DATES[0],
            end_date: DATES[DATES.length - 1],
            portfolio_return_pct: 12.5,
            total_pnl: 12500,
            component_contribution_pp: 12.5,
            reconciliation_error: 0.0,
            components: [
                { symbol: 'ACME', name: 'Acme Industrial Systems', average_weight_pct: 32.0, pnl: 6000, contribution_pp: 6.0 },
                { symbol: 'NOVA', name: 'Nova Cloud Platforms', average_weight_pct: 28.0, pnl: 3500, contribution_pp: 3.5 },
                { symbol: 'BRDG', name: 'Bridgeport Healthcare plc', average_weight_pct: 18.0, pnl: 2250, contribution_pp: 2.25 },
                { symbol: 'CLD', name: 'Caledonia Logistics Group', average_weight_pct: 12.0, pnl: 750, contribution_pp: 0.75 }
            ]
        }
    }
};

const JOURNAL_PAYLOAD = {
    journal: [
        {
            id: 'note-1',
            effective_date: '2026-12-10',
            category: 'Review',
            title: 'Synthetic quarterly review note',
            summary: 'Fictional summary note for SW-37 testing.',
            body: 'Full synthetic journal body text.',
            related_transaction_id: 'tx-1'
        }
    ]
};

const TRANSACTIONS_PAYLOAD = {
    transactions: [
        {
            id: 'tx-1',
            trade_date: '2026-12-10',
            side: 'BUY',
            quantity: 20,
            price: 300.0,
            currency: 'GBP',
            note: 'Synthetic test entry.',
            instruments: { symbol: 'ACME', currency: 'GBP' }
        }
    ]
};

module.exports = {
    BASE_TIME,
    API_BASE,
    DATES,
    CORE_PAYLOAD,
    UPDATED_CORE_PAYLOAD,
    NULL_NUMERIC_CORE_PAYLOAD,
    PERFORMANCE_PAYLOAD,
    UPDATED_PERFORMANCE_PAYLOAD,
    EXPOSURES_PAYLOAD,
    RISK_PAYLOAD,
    FX_PAYLOAD,
    ATTRIBUTION_PAYLOAD,
    JOURNAL_PAYLOAD,
    TRANSACTIONS_PAYLOAD
};
