'use strict';

function pad2(n) {
  return String(n).padStart(2, '0');
}

function addMonths(year, monthIndex, count) {
  const total = year * 12 + monthIndex + count;
  return { y: Math.floor(total / 12), m: total % 12 };
}

function buildMonthlySeries(startY, startM, count, fn, descending = true) {
  const rows = [];
  for (let i = 0; i < count; i += 1) {
    const { y, m } = addMonths(startY, startM, i);
    const date = `${y}-${pad2(m + 1)}-01`;
    rows.push({ date, value: Number(fn(i, y, m).toFixed(2)) });
  }
  return descending ? rows.reverse() : rows;
}

function buildDailySeries(startDateStr, count, fn, descending = true) {
  const rows = [];
  const baseMs = Date.parse(`${startDateStr}T00:00:00Z`);
  for (let i = 0; i < count; i += 1) {
    const d = new Date(baseMs + i * 86400000);
    const date = d.toISOString().slice(0, 10);
    rows.push({ date, value: Number(fn(i).toFixed(2)) });
  }
  return descending ? rows.reverse() : rows;
}

function buildMacroFixture() {
  // 6 years of synthetic data (2021-01 to 2026-11 max).
  // Deliberately stagger unemployment latest dates to verify aligned comparison windows.
  const usUnemp = buildMonthlySeries(2021, 0, 71, (i) => 3.7 + Math.sin(i / 6) * 0.4 + (i > 50 ? 0.2 : 0)); // through 2026-11
  const ukUnemp = buildMonthlySeries(2021, 0, 70, (i) => 4.1 + Math.cos(i / 7) * 0.3); // through 2026-10
  const deUnemp = buildMonthlySeries(2021, 0, 69, (i) => 3.2 + Math.sin(i / 8) * 0.25); // through 2026-09

  const usWages = buildMonthlySeries(2021, 0, 71, (i) => 4.6 - i * 0.015 + Math.sin(i / 5) * 0.2);
  const usJolts = buildMonthlySeries(2021, 0, 70, (i) => 9800 - i * 32 + Math.cos(i / 4) * 180);
  const usNfp = buildMonthlySeries(2021, 0, 71, (i) => (i % 17 === 0 ? -45 : 165 + Math.sin(i / 3) * 80));

  const fedFunds = buildMonthlySeries(2021, 0, 71, (i) => (i < 14 ? 0.25 : i < 32 ? 0.25 + (i - 14) * 0.28 : 4.25 - (i - 32) * 0.02));
  const ecbRate = buildMonthlySeries(2021, 0, 70, (i) => (i < 18 ? 0.0 : i < 34 ? (i - 18) * 0.25 : 3.25 - (i - 34) * 0.02));

  const us10y = buildMonthlySeries(2021, 0, 71, (i) => 2.1 + Math.sin(i / 9) * 0.9 + (i > 24 ? 1.4 : 0));
  const uk10y = buildMonthlySeries(2021, 0, 70, (i) => 2.0 + Math.cos(i / 9) * 0.8 + (i > 24 ? 1.6 : 0));
  const ger10y = buildMonthlySeries(2021, 0, 69, (i) => 0.8 + Math.sin(i / 10) * 0.7 + (i > 24 ? 1.1 : 0));

  const cpi = buildMonthlySeries(2021, 0, 71, (i) => 5.4 - i * 0.04 + Math.sin(i / 6) * 0.6);
  const pce = buildMonthlySeries(2021, 0, 70, (i) => 4.5 - i * 0.03 + Math.cos(i / 7) * 0.4);
  const ppi = buildMonthlySeries(2021, 0, 69, (i) => 6.0 - i * 0.055 + Math.sin(i / 4) * 0.9);

  const realYield = buildMonthlySeries(2021, 0, 71, (i) => -0.4 + Math.min(2.3, i * 0.045));
  const breakeven = buildMonthlySeries(2021, 0, 71, (i) => 2.35 + Math.sin(i / 8) * 0.2);

  const inversionSpread = buildMonthlySeries(2021, 0, 71, (i) => (i > 18 && i < 48 ? -0.45 + Math.sin(i / 5) * 0.2 : 0.35 + Math.cos(i / 6) * 0.15));

  const quarterlyDates = (count, fn) => {
    const rows = [];
    for (let i = 0; i < count; i += 1) {
      const { y, m } = addMonths(2021, 0, i * 3);
      rows.push({ date: `${y}-${pad2(m + 1)}-01`, value: Number(fn(i).toFixed(2)) });
    }
    return rows.reverse();
  };

  const usGdp = quarterlyDates(23, (i) => 2.6 + Math.sin(i / 2) * 0.8);
  const ukGdp = quarterlyDates(23, (i) => 1.3 + Math.cos(i / 2) * 0.7);
  const euGdp = quarterlyDates(23, (i) => 1.1 + Math.sin(i / 3) * 0.5);

  const indPro = buildMonthlySeries(2021, 0, 70, (i) => (i % 9 === 0 ? -0.8 : 1.1 + Math.sin(i / 5) * 1.4));
  const retail = buildMonthlySeries(2021, 0, 70, (i) => 2.8 + Math.cos(i / 6) * 1.5);
  const sentiment = buildMonthlySeries(2021, 0, 71, (i) => 68.5 + Math.sin(i / 7) * 8.2);

  const broadUsd = buildMonthlySeries(2021, 0, 71, (i) => 118 + Math.sin(i / 8) * 6.5);
  const gbpUsd = buildMonthlySeries(2021, 0, 71, (i) => 1.27 + Math.cos(i / 7) * 0.06);
  const eurUsd = buildMonthlySeries(2021, 0, 71, (i) => 1.09 + Math.sin(i / 9) * 0.05);
  const usdJpy = buildMonthlySeries(2021, 0, 71, (i) => 138 + i * 0.25 + Math.sin(i / 5) * 4);

  const oil = buildMonthlySeries(2021, 0, 71, (i) => 74 + Math.sin(i / 6) * 11);
  const gold = buildMonthlySeries(2021, 0, 71, (i) => 1820 + i * 11.5 + Math.cos(i / 5) * 45);
  const creditSpread = buildMonthlySeries(2021, 0, 71, (i) => 3.4 + Math.sin(i / 8) * 0.65);

  const termSeries = (base) => buildDailySeries('2026-01-01', 280, (i) => base + Math.sin(i / 30) * 0.25);

  return {
    jobs: {
      US_Unemp: usUnemp,
      UK_Unemp: ukUnemp,
      DE_Unemp: deUnemp,
      US_Wages: usWages,
      US_JOLTS: usJolts,
      US_NFP: usNfp,
      Unemployment_Metadata: {
        US: { label: 'US', latest_date: usUnemp[0].date },
        UK: { label: 'UK', latest_date: ukUnemp[0].date },
        DE: { label: 'Germany', latest_date: deUnemp[0].date }
      }
    },
    rates: {
      Fed_Funds: fedFunds,
      ECB_Rate: ecbRate,
      US_10Y: us10y,
      UK_10Y: uk10y,
      GER_10Y: ger10y,
      CPI: cpi,
      PCE: pce,
      PPI: ppi,
      Real_Yield: realYield,
      Breakeven: breakeven
    },
    gdp: {
      US_GDP: usGdp,
      UK_GDP: ukGdp,
      EU_GDP: euGdp,
      IndPro: indPro,
      Retail_Sales: retail,
      Sentiment: sentiment
    },
    fx: {
      broad_usd: broadUsd,
      gbp_usd: gbpUsd,
      eur_usd: eurUsd,
      usd_jpy: usdJpy
    },
    yieldCurveData: {
      Term_Structure: {
        '3M': termSeries(3.85),
        '2Y': termSeries(3.95),
        '5Y': termSeries(4.05),
        '10Y': termSeries(4.28),
        '30Y': termSeries(4.56)
      },
      Inversion_Spread: inversionSpread
    },
    commData: {
      Oil: oil,
      Gold: gold,
      Credit_Spread: creditSpread
    },
    sig: {
      Sahm_Rule: { value: 0.23, status: 'Normal' },
      Yield_Spread: { us_spread: 0.33 },
      Taylor_Rule: { actual_rate: 3.75, policy_bias: 'Neutral' },
      USD_Strength: { value: '122.4', status: '+0.8% (30d)' },
      Risk_Barometer: { score: 34, regime: 'Constructive', badge_color: 'bg-emerald-50 text-emerald-700', bar_color: 'bg-emerald-500' }
    },
    cal: {
      past: [
        { release_id: 10, date: '2026-12-10' },
        { release_id: 50, date: '2026-12-04' }
      ],
      future: [
        { release_id: 53, date: '2026-12-29' },
        { release_id: 322, date: '2027-01-14' }
      ]
    },
    ai: {
      executive_summary: 'Synthetic macro fixture overview: labour conditions remain broadly steady while inflation trends closer to target across the sample window. Figures shown are fictional test data for layout and control verification.',
      jobs: 'Synthetic labour synthesis: US, UK and Germany unemployment rates are aligned to the common monthly window ending September 2026 because each statistical office publishes on a different schedule. US wage growth moderates gradually while job openings ease from earlier peaks and payroll additions stay mostly positive. Expanding this commentary checks that the Job Market heading stays vertically centred beside the taller text panel on laptop and desktop screens, and stacks cleanly on narrow phones without overflowing.',
      inflation: 'Synthetic inflation and rates synthesis: Headline CPI, Core PCE and wholesale PPI move progressively lower over the multi-year sample, while real yields turn positive against stable ten-year breakevens. Sovereign ten-year curves share matched observation dates across the US, UK and Germany. Expanding this commentary verifies that the Inflation, Rates & Yields heading remains vertically centred beside the full paragraph.',
      gdp: 'Synthetic growth synthesis: Real GDP growth across the US, UK and euro area stays positive on matched quarterly observations, supported by resilient retail sales and recovering industrial production. Consumer sentiment reflects gradual easing in price pressure. Expanding this text verifies vertical alignment of the GDP & Output heading.',
      fx: 'Synthetic currency synthesis: The broad US dollar index oscillates within a contained band while cable, fiber and yen reflect interest-rate differentials over the synthetic horizon. Expanding this text verifies vertical centring of the Currencies & FX heading on wide screens and clean stacking on phones.',
      commodities: 'Synthetic commodities and credit synthesis: Crude oil fluctuates within a cyclical range, gold trends higher alongside real-rate shifts, and high-yield credit spreads remain orderly. Expanding this panel verifies vertical alignment of the Commodities & Credit Risk heading.'
    }
  };
}

function buildMissingFixture() {
  const full = buildMacroFixture();
  return {
    jobs: {
      US_Unemp: full.jobs.US_Unemp,
      UK_Unemp: full.jobs.UK_Unemp
      // DE_Unemp, US_Wages, US_JOLTS, US_NFP intentionally missing
    },
    rates: {
      Fed_Funds: full.rates.Fed_Funds,
      ECB_Rate: full.rates.ECB_Rate
      // CPI, PCE, PPI, spreads, real yields intentionally missing
    },
    gdp: {},
    fx: {
      broad_usd: full.fx.broad_usd
    },
    yieldCurveData: {
      Term_Structure: {} // empty maturities
    },
    commData: {},
    sig: {},
    cal: { past: [], future: [] },
    ai: {
      executive_summary: 'Synthetic partial-data fixture.'
    }
  };
}

function buildSnapshotRows(fixture, ageHours = 2) {
  const ts = new Date(Date.now() - ageHours * 3600 * 1000).toISOString();
  const map = [
    ['pillar-jobs', fixture.jobs],
    ['pillar-rates', fixture.rates],
    ['pillar-gdp', fixture.gdp],
    ['pillar-fx', fixture.fx],
    ['quant-signals', fixture.sig],
    ['calendar-timeline', fixture.cal],
    ['pillar-yield-curve', fixture.yieldCurveData],
    ['pillar-commodities', fixture.commData]
  ];
  return map.map(([key, payload]) => ({
    snapshot_key: key,
    payload,
    generated_at: ts,
    updated_at: ts,
    ttl_seconds: 3600,
    source_status: 'cached'
  }));
}

module.exports = {
  buildMacroFixture,
  buildMissingFixture,
  buildSnapshotRows
};
