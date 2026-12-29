"""Synthetic offline fixtures and preview build helpers for SW-73."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
from urllib.parse import parse_qs, urlsplit


ALLOWED_EXTERNAL_HOSTS = {
    'sethistock-api.onrender.com',
    'sethimacro.sethiway.com',
    'sethimacro.onrender.com',
    'gqqftksplktxfrilltsx.supabase.co',
    'api.web3forms.com',
    'cdn.plot.ly',
    'cdn.tailwindcss.com',
    'cdn.jsdelivr.net',
    'fonts.googleapis.com',
    'fonts.gstatic.com',
}


PLOTLY_STUB_JS = """
window.Plotly = {
  newPlot(target, data, layout, config) {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (el) {
      el.classList.add('js-plotly-plot');
      el.dataset.plotlyTraces = String(Array.isArray(data) ? data.length : 0);
      el.innerHTML = '<div class="plot-container"><div class="svg-container" style="width:100%;height:180px;"></div></div>';
    }
    return Promise.resolve(el);
  },
  react(target, data, layout, config) {
    return window.Plotly.newPlot(target, data, layout, config);
  },
  purge(target) {
    const el = typeof target === 'string' ? document.getElementById(target) : target;
    if (el) el.innerHTML = '';
  },
  Plots: {
    resize(target) {
      return Promise.resolve(target);
    }
  }
};
""".strip()


TAILWIND_STUB_JS = """
window.tailwind = window.tailwind || { config: {} };
""".strip()


SUPABASE_STUB_JS = """
window.supabase = {
  createClient() {
    return {
      auth: {
        async getSession() { return { data: { session: null }, error: null }; },
        onAuthStateChange() { return { data: { subscription: { unsubscribe() {} } } }; },
        async signOut() { return { error: null }; }
      },
      from() {
        return {
          select() { return this; },
          eq() { return this; },
          order() { return this; },
          in() { return this; },
          limit() { return this; },
          abortSignal() { return this; },
          async insert() { return { data: [], error: null }; },
          async maybeSingle() { return { data: null, error: null }; },
          then(resolve) { return Promise.resolve({ data: [], error: null }).then(resolve); }
        };
      },
      rpc: async () => ({ data: false, error: null })
    };
  }
};
""".strip()


def _dates(count: int, step_days: int = 1, end_offset_days: int = -1) -> list[str]:
    base = datetime(2026, 12, 28, tzinfo=timezone.utc) + timedelta(days=end_offset_days)
    out: list[str] = []
    for i in range(count - 1, -1, -1):
        day = base - timedelta(days=i * step_days)
        out.append(day.strftime('%Y-%m-%d'))
    return out


def _series(count: int, start: float, step: float, step_days: int = 30) -> list[dict]:
    days = _dates(count, step_days=step_days, end_offset_days=-2)
    return [{'date': d, 'value': round(start + idx * step, 2)} for idx, d in enumerate(days)]


def stock_payload(ticker: str, now_iso: str = '2026-12-28T15:30:00Z') -> dict:
    symbol = ticker.upper()
    catalog = {
        'MSFT': ('Microsoft Corporation', 428.60, 3.65, 0.86, '$3.18T', 31.2, 82, ['AAPL', 'GOOGL']),
        'AAPL': ('Apple Inc.', 241.73, -1.02, -0.42, '$3.66T', 28.6, 78, ['MSFT', 'GOOGL']),
        'GOOGL': ('Alphabet Inc.', 189.32, 1.19, 0.63, '$2.33T', 21.4, 80, ['MSFT', 'META']),
        'NVDA': ('NVIDIA Corporation', 152.39, 2.56, 1.71, '$3.74T', 34.8, 86, ['AMD', 'MSFT']),
    }
    name, price, change, pct, mkt_cap, pe, score, peers = catalog.get(
        symbol, (f'{symbol} Holdings Ltd', 120.50, 1.10, 0.92, '$48.0B', 19.5, 71, ['MSFT'])
    )
    chart_dates = _dates(30, step_days=1, end_offset_days=-1)
    chart_closes = [round(price * (0.94 + 0.06 * (i / 29)), 2) for i in range(30)]
    return {
        'ticker': symbol,
        'name': name,
        'current_price': price,
        'change': change,
        'pct_change': pct,
        'quote_timestamp': now_iso,
        'summary': f'{name} synthetic overview for offline SW-73 preview testing.',
        'fcf': 72000000000,
        'shares': 7430000000,
        'peers': peers,
        'chart_preview': {'dates': chart_dates, 'closes': chart_closes},
        'stats': {
            'mkt_cap': mkt_cap,
            'pe': f'{pe:.1f}',
            'pb': '9.4',
            'eps': '$12.40',
            'div_yield': '0.72%',
            'fcf_yield': '3.10%',
            'roe': '34.5%',
            'net_margin': '35.2%',
            'debt_to_equity': '0.42',
            'beta': '1.05',
            'fifty_two_week_high': f'${price * 1.12:.2f}',
            'fifty_two_week_low': f'${price * 0.78:.2f}',
            'next_earnings': '2027-01-29 AMC',
            'next_dividend': '2027-02-18',
            'sethi_score': score,
            'sethi_score_breakdown': {
                'Positive Net Income': True,
                'Consistent Revenue Growth': True,
                'Positive Free Cash Flow': True,
                'Return on Equity (ROE) > 15%': True,
                'Net Profit Margin > 10%': True,
                'Debt-to-Equity Ratio < 1.0': True,
                'Free Cash Flow Yield > 5%': False,
                'P/E Ratio < 25': pe < 25,
                'P/B Ratio < 5': False,
                'Pays a Dividend': True,
            },
        },
        'risk_profile': {'daily_var_95': -2.14, 'annualized_volatility': 24.6},
        'dupont_analysis': {
            'net_profit_margin': 35.2,
            'asset_turnover': 0.56,
            'equity_multiplier': 1.75,
            'calculated_roe': 34.5,
        },
        'financials': {
            'years': ['2022', '2023', '2024', '2025'],
            'revenue': [198.27, 211.92, 245.12, 281.72],
            'net': [72.74, 72.36, 88.14, 101.83],
            'net_margin': [36.7, 34.1, 36.0, 36.1],
            'ocf': [89.0, 87.6, 118.5, 136.2],
            'fcf': [65.1, 59.5, 74.1, 78.4],
            'capex': [23.9, 28.1, 44.5, 57.8],
            'cash': [104.8, 111.3, 75.5, 80.2],
            'debt': [61.3, 59.9, 67.1, 63.4],
            'shares': [7.50, 7.46, 7.44, 7.43],
        },
        'insiders': [
            {'name': 'Alex Sample', 'position': 'Director', 'transaction': 'Buy', 'shares': 500, 'value': 214300},
        ],
        '_meta': {'served_from_cache': False, 'analysis_degraded': False, 'request_ms': 42},
    }


def quote_payload(ticker: str, now_iso: str = '2026-12-28T15:30:00Z') -> dict:
    stock = stock_payload(ticker, now_iso=now_iso)
    return {
        'ticker': stock['ticker'],
        'current_price': stock['current_price'],
        'change': stock['change'],
        'pct_change': stock['pct_change'],
        'market_cap': stock['stats']['mkt_cap'],
        'quote_timestamp': now_iso,
        'cached': False,
    }


def chart_payload(ticker: str) -> dict:
    stock = stock_payload(ticker)
    return {
        'ticker': stock['ticker'],
        'dates': stock['chart_preview']['dates'],
        'closes': stock['chart_preview']['closes'],
        'opens': stock['chart_preview']['closes'],
        'highs': [round(c * 1.01, 2) for c in stock['chart_preview']['closes']],
        'lows': [round(c * 0.99, 2) for c in stock['chart_preview']['closes']],
        'volumes': [12500000] * len(stock['chart_preview']['dates']),
    }


def quant_risk_payload(positions: list[dict], portfolio_value: float = 100000.0) -> dict:
    components = []
    for item in positions:
        ticker = item['ticker']
        weight = float(item['weight'])
        comp_var = round(portfolio_value * 0.045 * weight, 2)
        components.append({
            'ticker': ticker,
            'weight_pct': round(weight * 100, 2),
            'component_var': comp_var,
            'contribution_pct': round(weight * 100, 2),
            'standalone_var': round(comp_var * 1.22, 2),
            'marginal_var_per_1000': round(45.0 * (0.8 + weight), 2),
        })
    tickers = [c['ticker'] for c in components]
    matrix = {t: {u: (1.0 if t == u else 0.42) for u in tickers} for t in tickers}
    return {
        'models': {
            'historical': {'var_loss': 4120.0, 'expected_shortfall_loss': 5640.0},
            'monte_carlo': {'var_loss': 4490.0, 'expected_shortfall_loss': 6120.0},
        },
        'attribution': {
            'portfolio_var': 4350.0,
            'diversification_pct': 18.4,
            'components': components,
        },
        'distribution': {'monte_carlo_pnl_sample': [-6500, -4800, -3200, -1400, 200, 1500, 2900, 4100]},
        'stress_testing': {
            'scenarios': [
                {'name': 'Severe Sell-off', 'equity_pnl': -18400, 'options_pnl': 0, 'total_pnl': -18400},
                {'name': 'Rates Shock', 'equity_pnl': -9200, 'options_pnl': 0, 'total_pnl': -9200},
            ]
        },
        'derivatives': {'active': False, 'options': []},
        'diagnostics': {'historical_observations': 502, 'correlation_matrix': matrix},
    }


def macro_endpoints() -> dict[str, dict]:
    monthly = _series(12, 4.0, 0.05, step_days=30)
    monthly_desc = list(reversed(monthly))
    daily_desc = list(reversed(_series(260, 4.15, 0.002, step_days=1)))
    return {
        'pillar-jobs': {
            'US_Unemp': list(reversed(_series(12, 3.8, 0.03, step_days=30))),
            'UK_Unemp': list(reversed(_series(12, 4.1, 0.02, step_days=30))),
            'DE_Unemp': list(reversed(_series(12, 5.7, 0.01, step_days=30))),
            'US_NFP': list(reversed(_series(12, 165.0, -3.5, step_days=30))),
            'US_JOLTS': list(reversed(_series(12, 8200.0, -40.0, step_days=30))),
            'US_Wages': list(reversed(_series(12, 4.1, -0.04, step_days=30))),
            'Unemployment_Metadata': {
                'US': {'label': 'US', 'latest_date': '2026-11-01'},
                'UK': {'label': 'UK', 'latest_date': '2026-10-01'},
                'DE': {'label': 'DE', 'latest_date': '2026-11-01'},
            },
        },
        'pillar-rates': {
            'Fed_Funds': list(reversed(_series(12, 4.75, -0.05, step_days=30))),
            'ECB_Rate': list(reversed(_series(12, 3.25, -0.05, step_days=30))),
            'US_10Y': list(reversed(_series(12, 4.25, 0.02, step_days=30))),
            'UK_10Y': list(reversed(_series(12, 4.35, 0.02, step_days=30))),
            'GER_10Y': list(reversed(_series(12, 2.40, 0.01, step_days=30))),
            'CPI': list(reversed(_series(12, 2.9, -0.04, step_days=30))),
            'PCE': list(reversed(_series(12, 2.6, -0.03, step_days=30))),
            'PPI': list(reversed(_series(12, 2.2, -0.02, step_days=30))),
            'Breakeven': list(reversed(_series(12, 2.35, 0.01, step_days=30))),
            'Real_Yield': list(reversed(_series(12, 1.95, 0.01, step_days=30))),
        },
        'pillar-gdp': {
            'US_GDP': list(reversed(_series(8, 2.3, 0.04, step_days=90))),
            'UK_GDP': list(reversed(_series(8, 1.1, 0.05, step_days=90))),
            'EU_GDP': list(reversed(_series(8, 0.9, 0.04, step_days=90))),
            'IndPro': list(reversed(_series(12, 0.6, 0.05, step_days=30))),
            'Retail_Sales': list(reversed(_series(12, 2.1, 0.04, step_days=30))),
            'Sentiment': list(reversed(_series(12, 71.0, 0.3, step_days=30))),
        },
        'pillar-fx': {
            'broad_usd': monthly_desc,
            'gbp_usd': list(reversed(_series(12, 1.26, 0.002, step_days=30))),
            'eur_usd': list(reversed(_series(12, 1.07, 0.002, step_days=30))),
            'usd_jpy': list(reversed(_series(12, 151.0, -0.2, step_days=30))),
        },
        'quant-signals': {
            'Sahm_Rule': {'value': 0.23, 'status': 'Below 0.50% threshold'},
            'Yield_Spread': {'us_spread': 0.28},
            'Taylor_Rule': {'actual_rate': 4.25, 'policy_bias': 'Mildly Restrictive'},
            'USD_Strength': {'value': '124.2', 'status': '+0.4% 1M'},
            'Risk_Barometer': {
                'score': 62,
                'regime': 'Balanced',
                'badge_color': 'bg-blue-100 text-blue-700',
                'bar_color': 'bg-blue-600',
            },
        },
        'pillar-yield-curve': {
            'Term_Structure': {
                '3M': daily_desc,
                '2Y': daily_desc,
                '5Y': daily_desc,
                '10Y': daily_desc,
                '30Y': daily_desc,
            },
            'Inversion_Spread': list(reversed(_series(12, -0.15, 0.04, step_days=30))),
        },
        'pillar-commodities': {
            'Oil': list(reversed(_series(12, 72.5, -0.3, step_days=30))),
            'Gold': list(reversed(_series(12, 2610.0, 12.0, step_days=30))),
            'Credit_Spread': list(reversed(_series(12, 3.10, -0.02, step_days=30))),
        },
        'calendar-timeline': {
            'past': [
                {'release_id': 10, 'date': '2026-12-12'},
                {'release_id': 50, 'date': '2026-12-19'},
            ],
            'future': [
                {'release_id': 50, 'date': '2027-01-09'},
                {'release_id': 10, 'date': '2027-01-14'},
                {'release_id': 295, 'date': '2027-02-05'},
            ],
        },
        'macro-ai': {
            'executive_summary': 'Synthetic offline summary: growth steady and disinflation gradual.',
            'jobs': 'Unemployment stable across major regions in synthetic fixtures.',
            'inflation': 'Headline CPI trending modestly lower.',
            'gdp': 'Moderate expansion in synthetic quarterly fixtures.',
            'fx': 'Sterling range-bound against broad USD.',
            'commodities': 'Credit spreads contained.',
        },
    }


def portfolio_endpoints() -> dict[str, dict]:
    dates = _dates(20, step_days=7, end_offset_days=-1)
    p_vals = [round(100 + i * 0.9, 2) for i in range(20)]
    sp_vals = [round(100 + i * 0.65, 2) for i in range(20)]
    qqq_vals = [round(100 + i * 0.85, 2) for i in range(20)]
    vwrl_vals = [round(100 + i * 0.55, 2) for i in range(20)]
    holdings = [
        {
            'symbol': 'MSFT',
            'name': 'Microsoft',
            'quantity': 68,
            'avg_cost': 380.0,
            'current_price': 428.6,
            'currency': 'USD',
            'market_value_gbp': 22730.0,
            'weight_pct': 36.4,
            'unrealised_pnl_gbp': 3120.0,
            'unrealised_return_pct': 15.9,
            'sector': 'Technology',
            'country': 'United States',
        },
        {
            'symbol': 'AAPL',
            'name': 'Apple',
            'quantity': 40,
            'avg_cost': 210.0,
            'current_price': 241.73,
            'currency': 'USD',
            'market_value_gbp': 17540.0,
            'weight_pct': 28.1,
            'unrealised_pnl_gbp': 2180.0,
            'unrealised_return_pct': 14.2,
            'sector': 'Technology',
            'country': 'United States',
        },
        {
            'symbol': 'VWRP.L',
            'name': 'Vanguard FTSE All-World',
            'quantity': 120,
            'avg_cost': 110.0,
            'current_price': 119.84,
            'currency': 'GBP',
            'market_value_gbp': 14380.0,
            'weight_pct': 23.0,
            'unrealised_pnl_gbp': 1180.0,
            'unrealised_return_pct': 8.9,
            'sector': 'Diversified ETF',
            'country': 'Global',
        },
    ]
    return {
        'core': {
            'portfolio': {
                'name': 'SethiPortfolio Fundamental',
                'description': 'Synthetic preview portfolio fixture.',
                'initial_capital': 55000.0,
                'inception_date': '2025-01-15',
            },
            'snapshot': {
                'portfolio_value': 62450.0,
                'cash_gbp': 7800.0,
                'cash_weight_pct': 12.5,
                'base_currency': 'GBP',
                'pricing_timestamp': '2026-12-28T15:30:00Z',
                'holdings': holdings,
            },
        },
        'performance': {
            'dates': dates,
            'portfolio': p_vals,
            'base_currency': 'GBP',
            'benchmarks': {
                '^SP500TR': {'values': sp_vals},
                'QQQ': {'values': qqq_vals},
                'VWRL.L': {'values': vwrl_vals},
            },
        },
        'attribution': {
            'periods': {
                'all': {
                    'total_return_pct': 13.5,
                    'contributors': [
                        {'symbol': 'MSFT', 'contribution_pct': 6.1, 'weight_pct': 36.4},
                        {'symbol': 'AAPL', 'contribution_pct': 4.3, 'weight_pct': 28.1},
                        {'symbol': 'VWRP.L', 'contribution_pct': 3.1, 'weight_pct': 23.0},
                    ],
                }
            }
        },
        'exposures': {
            'portfolio': {'invested_weight_pct': 87.5, 'cash_weight_pct': 12.5},
            'coverage': {'sector_lookthrough_pct': 100.0, 'geography_lookthrough_pct': 100.0},
            'exposures': {
                'sector': [
                    {'label': 'Information Technology', 'weight_pct': 64.5},
                    {'label': 'Broad Equities', 'weight_pct': 23.0},
                ],
                'currency': [
                    {'label': 'USD', 'weight_pct': 64.5},
                    {'label': 'GBP', 'weight_pct': 35.5},
                ],
                'geography': [
                    {'label': 'United States', 'weight_pct': 74.0},
                    {'label': 'Rest of World', 'weight_pct': 26.0},
                ],
                'security_type': [
                    {'label': 'Equity', 'weight_pct': 64.5},
                    {'label': 'ETF / Fund', 'weight_pct': 23.0},
                ],
            },
            'failures': [],
            'methodology': 'Synthetic offline classification.',
        },
        'fx-analytics': {
            'portfolio': {'foreign_currency_count': 1, 'foreign_quote_weight_pct': 64.5, 'foreign_quote_value': 40270.0},
            'decomposition': {
                'fx_effect': -420.0,
                'local_price_effect': 5720.0,
                'reconciliation_error': 0.0,
                'largest_fx_effect': {'symbol': 'MSFT', 'fx_effect': -250.0, 'currency': 'USD', 'fx_rate_change_since_entry_pct': -1.1},
            },
            'holdings': [
                {'symbol': 'MSFT', 'local_price_effect': 3370.0, 'fx_effect': -250.0},
                {'symbol': 'AAPL', 'local_price_effect': 2350.0, 'fx_effect': -170.0},
            ],
            'scenarios': [
                {'gbp_move_pct': -2, 'nav_impact_pct': 1.31, 'pnl_impact': 820.0},
                {'gbp_move_pct': 1, 'nav_impact_pct': -0.64, 'pnl_impact': -400.0},
                {'gbp_move_pct': 2, 'nav_impact_pct': -1.27, 'pnl_impact': -795.0},
            ],
            'currencies': [{'currency': 'USD', 'dates': dates, 'rebased': [100 + i * 0.05 for i in range(20)]}],
            'methodology': 'Synthetic FX decomposition.',
        },
        'risk-analytics': {
            'portfolio': {'holding_count': 3},
            'parameters': {'observations': 252, 'confidence': 0.99, 'horizon_days': 10, 'lookback': '1y'},
            'concentration': {
                'top_5_invested_weight_pct': 100.0,
                'effective_holdings': 2.8,
                'weighted_average_correlation': 0.45,
                'top_risk_contributor': {'ticker': 'MSFT', 'contribution_pct': 44.2, 'invested_weight_pct': 41.6},
                'largest_risk_weight_gap': {'ticker': 'MSFT', 'contribution_pct': 44.2, 'invested_weight_pct': 41.6, 'risk_minus_weight_pp': 2.6},
                'highest_correlation_pair': {'left': 'MSFT', 'right': 'AAPL', 'correlation': 0.68},
                'lowest_correlation_pair': {'left': 'AAPL', 'right': 'VWRP.L', 'correlation': 0.34},
            },
            'attribution': {
                'diversification_pct': 18.4,
                'components': [
                    {'ticker': 'MSFT', 'contribution_pct': 44.2, 'invested_weight_pct': 41.6},
                    {'ticker': 'AAPL', 'contribution_pct': 35.8, 'invested_weight_pct': 32.1},
                    {'ticker': 'VWRP.L', 'contribution_pct': 20.0, 'invested_weight_pct': 26.3},
                ],
            },
            'correlation': {
                'tickers': ['MSFT', 'AAPL', 'VWRP.L'],
                'matrix': {
                    'MSFT': {'MSFT': 1.0, 'AAPL': 0.68, 'VWRP.L': 0.41},
                    'AAPL': {'MSFT': 0.68, 'AAPL': 1.0, 'VWRP.L': 0.34},
                    'VWRP.L': {'MSFT': 0.41, 'AAPL': 0.34, 'VWRP.L': 1.0},
                },
            },
            'methodology': 'Synthetic Euler VaR attribution.',
        },
        'journal': {'entries': []},
        'transactions': {'transactions': []},
    }


def make_route_handler(
    *,
    fail_stock_tickers: set[str] | None = None,
    blocked_requests_log: list[str] | None = None,
    telemetry_log: list[str] | None = None,
    form_log: list[str] | None = None,
    intercepted_requests_log: list[dict[str, str]] | None = None,
):
    """Return a Playwright route handler that blocks all live external services."""
    fail_tickers = {t.upper() for t in (fail_stock_tickers or set())}
    macro = macro_endpoints()
    portfolio = portfolio_endpoints()

    def _record_external(url: str, host: str, action: str) -> None:
        if intercepted_requests_log is not None:
            intercepted_requests_log.append({'url': url, 'host': host, 'action': action})

    def handle(route):
        req = route.request
        url = req.url
        parsed = urlsplit(url)
        host = (parsed.hostname or '').lower()

        if host in ('127.0.0.1', 'localhost'):
            return route.continue_()

        if host == 'cdn.plot.ly':
            _record_external(url, host, 'fulfilled_stub')
            return route.fulfill(content_type='application/javascript', body=PLOTLY_STUB_JS)
        if host == 'cdn.tailwindcss.com':
            _record_external(url, host, 'fulfilled_stub')
            return route.fulfill(content_type='application/javascript', body=TAILWIND_STUB_JS)
        if host == 'cdn.jsdelivr.net' and 'supabase' in parsed.path:
            _record_external(url, host, 'fulfilled_stub')
            return route.fulfill(content_type='application/javascript', body=SUPABASE_STUB_JS)
        if host in ('fonts.googleapis.com', 'fonts.gstatic.com'):
            _record_external(url, host, 'fulfilled_stub')
            return route.fulfill(content_type='text/css', body='')

        if host == 'api.web3forms.com':
            if form_log is not None:
                form_log.append(url)
            _record_external(url, host, 'aborted_form')
            return route.abort()

        if '/telemetry/' in parsed.path or 'markowitz_telemetry' in parsed.path:
            if telemetry_log is not None:
                telemetry_log.append(url)
            _record_external(url, host, 'fulfilled_telemetry_sink')
            return route.fulfill(status=200, content_type='application/json', body='{}')

        if host == 'sethistock-api.onrender.com':
            path = parsed.path
            if path == '/api/runtime/status':
                _record_external(url, host, 'fulfilled_fixture')
                return route.fulfill(
                    status=200,
                    content_type='application/json',
                    body=json.dumps({'process_uptime_seconds': 640, 'status': 'ok'}),
                )
            if path == '/autocomplete':
                q = parse_qs(parsed.query).get('q', [''])[0].strip().upper()
                items = [
                    {'symbol': 'MSFT', 'name': 'Microsoft Corporation'},
                    {'symbol': 'AAPL', 'name': 'Apple Inc.'},
                    {'symbol': 'GOOGL', 'name': 'Alphabet Inc.'},
                    {'symbol': 'NVDA', 'name': 'NVIDIA Corporation'},
                ]
                filtered = [item for item in items if q in item['symbol'] or q in item['name'].upper()]
                _record_external(url, host, 'fulfilled_fixture')
                return route.fulfill(status=200, content_type='application/json', body=json.dumps({'results': filtered}))
            if path.startswith('/api/quote/'):
                ticker = path.rsplit('/', 1)[-1].upper()
                _record_external(url, host, 'fulfilled_fixture')
                if ticker in fail_tickers:
                    return route.fulfill(status=503, content_type='application/json', body='{"detail":"Synthetic outage"}')
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(quote_payload(ticker)))
            if path.startswith('/api/stock/'):
                ticker = path.rsplit('/', 1)[-1].upper()
                _record_external(url, host, 'fulfilled_fixture')
                if ticker in fail_tickers:
                    return route.fulfill(status=503, content_type='application/json', body='{"detail":"Synthetic outage"}')
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(stock_payload(ticker)))
            if path.startswith('/api/chart/'):
                ticker = path.rsplit('/', 1)[-1].upper()
                _record_external(url, host, 'fulfilled_fixture')
                if ticker in fail_tickers:
                    return route.fulfill(status=503, content_type='application/json', body='{"detail":"Synthetic outage"}')
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(chart_payload(ticker)))
            if path == '/api/peers':
                tickers = [t.strip().upper() for t in parse_qs(parsed.query).get('tickers', [''])[0].split(',') if t.strip()]
                results = [
                    {'ticker': t, 'current_price': stock_payload(t)['current_price'], 'stats': stock_payload(t)['stats']}
                    for t in tickers
                ]
                _record_external(url, host, 'fulfilled_fixture')
                return route.fulfill(status=200, content_type='application/json', body=json.dumps({'results': results}))
            if path.startswith('/api/research/'):
                _record_external(url, host, 'fulfilled_fixture')
                return route.fulfill(status=200, content_type='application/json', body=json.dumps({'sections': {}}))
            if path == '/api/quant/risk/portfolio' and req.method == 'POST':
                body = json.loads(req.post_data or '{}')
                _record_external(url, host, 'fulfilled_fixture')
                return route.fulfill(
                    status=200,
                    content_type='application/json',
                    body=json.dumps(quant_risk_payload(body.get('positions', []), float(body.get('portfolio_value', 100000)))),
                )
            if path == '/api/quant/risk-free-rate':
                _record_external(url, host, 'fulfilled_fixture')
                return route.fulfill(status=200, content_type='application/json', body=json.dumps({'risk_free_rate': 4.25}))
            if path.startswith('/api/portfolio/fundamental'):
                tail = path.removeprefix('/api/portfolio/fundamental').lstrip('/')
                payload = portfolio['core'] if not tail else portfolio.get(tail, {})
                _record_external(url, host, 'fulfilled_fixture')
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(payload))

        if host in ('sethimacro.sethiway.com', 'sethimacro.onrender.com'):
            key = parsed.path.removeprefix('/api/').strip('/')
            if key in macro:
                _record_external(url, host, 'fulfilled_fixture')
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(macro[key]))

        if host == 'gqqftksplktxfrilltsx.supabase.co':
            _record_external(url, host, 'fulfilled_fixture')
            return route.fulfill(status=200, content_type='application/json', body='[]')

        if blocked_requests_log is not None and host not in ALLOWED_EXTERNAL_HOSTS:
            blocked_requests_log.append(url)
        _record_external(url, host, 'aborted_blocked')
        return route.abort()

    return handle


def copy_disposable_source(
    repo_root: Path,
    dest_src: Path,
    build_script_path: Path | None = None,
) -> Path:
    """Copy repo_root into dest_src as real files (no symlinks) for isolated preview builds."""
    shutil.copytree(
        repo_root,
        dest_src,
        symlinks=False,
        ignore=shutil.ignore_patterns('.git', 'review-dist', '__pycache__', '*.pyc'),
    )
    if build_script_path is not None:
        shutil.copyfile(build_script_path, dest_src / 'review' / 'build.py')
    return dest_src


@contextmanager
def temporary_preview_build(
    repo_root: Path,
    *,
    build_script_path: Path | None = None,
    with_checkout_sentinel: bool = False,
):
    """Build preview output from a real disposable copy into an explicit isolated output directory."""
    with tempfile.TemporaryDirectory(prefix='sw73_preview_') as tmp:
        tmp_root = Path(tmp).resolve()
        src_copy = copy_disposable_source(repo_root, tmp_root / 'source', build_script_path)
        assert not (src_copy / 'review').is_symlink(), 'Disposable review dir must not be a symlink'
        assert not (src_copy / 'review' / 'build.py').is_symlink(), 'Disposable build.py must not be a symlink'

        sentinel_dir = src_copy / 'review-dist'
        sentinel_file = sentinel_dir / 'SENTINEL.txt'
        sentinel_content = 'sw73-checkout-sentinel-do-not-modify\n'
        if with_checkout_sentinel:
            sentinel_dir.mkdir(parents=True, exist_ok=True)
            sentinel_file.write_text(sentinel_content, encoding='utf-8')

        build_py = src_copy / 'review' / 'build.py'
        build_text = build_py.read_text(encoding='utf-8')
        supports_explicit_paths = '--source' in build_text and '--output' in build_text
        isolated_out = tmp_root / 'isolated-preview-dist'

        if supports_explicit_paths:
            subprocess.run(
                [
                    sys.executable,
                    str(build_py),
                    '--source',
                    str(src_copy),
                    '--output',
                    str(isolated_out),
                ],
                cwd=src_copy,
                check=True,
            )
        else:
            build_src = (
                copy_disposable_source(repo_root, tmp_root / 'source-legacy-build', build_script_path)
                if with_checkout_sentinel
                else src_copy
            )
            subprocess.run([sys.executable, str(build_src / 'review' / 'build.py')], cwd=build_src, check=True)
            shutil.move(str(build_src / 'review-dist'), str(isolated_out))

        if with_checkout_sentinel:
            assert sentinel_file.is_file(), 'Source checkout sentinel was deleted during preview build'
            assert sentinel_file.read_text(encoding='utf-8') == sentinel_content, (
                'Source checkout sentinel was modified during preview build'
            )
            assert not (isolated_out / 'SENTINEL.txt').exists(), (
                'Source checkout sentinel leaked into isolated preview output'
            )

        yield isolated_out


@contextmanager
def serve_directory(directory: Path):
    """Serve a static preview directory over loopback HTTP."""
    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(('127.0.0.1', 0), QuietHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{port}'
    finally:
        server.shutdown()
        server.server_close()
