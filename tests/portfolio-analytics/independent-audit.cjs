/* Second independent calculation audit using first-principles hand-computed examples.
 * Covers:
 *  1. GBP FX direction (GBP strengthening vs weakening, USD/EUR/GBP/GBX, benchmark FX)
 *  2. Missing dates (cross-exchange holidays, multi-bar gaps, clean vs gapped rolling windows)
 *  3. Rebalancing (3-period multi-currency monthly rebal, daily boundary rebal, exact turnover & reconciliation)
 *  4. Portfolio vs benchmark (hand-computed excess return, excess CAGR, Beta, Tracking Error, Info Ratio)
 *  5. Zero volatility (all-cash at Rf=0% & Rf=4%, flat equity correlation, identical benchmark zero TE)
 *  6. No look-ahead (path, drawdown, rebalances, rolling vol/Sharpe truncation invariance + ex-div cash timing)
 */
'use strict';

const assert = require('node:assert/strict');
const P = require('../../portfolio-series.js');
const A = require('../../portfolio-analytics.js');

const approx = (actual, expected, tol = 1e-7, label = '') =>
  assert.ok(
    typeof actual === 'number' && Number.isFinite(actual) && Math.abs(actual - expected) < tol,
    `${label}: expected ${expected}, got ${actual}`
  );

// ---------------------------------------------------------------------------
// 1. GBP FX DIRECTION (USDGBP=X & EURGBP=X = GBP per 1 foreign unit)
// ---------------------------------------------------------------------------
{
  const days = ['2025-01-02', '2025-01-03'];
  const mk = (a, b) => new Map([[days[0], a], [days[1], b]]);

  // 1a. GBP strengthens vs USD: USDGBP=X drops 0.80 -> 0.75 (-6.25%). Flat $100 stock must LOSE £625.
  const strongerGbp = A.runBacktest(
    { name: 'Stronger GBP', amount: 10000, w: { MSFT: 100 }, benchmark: 'SPY', frequency: 252, today: '2025-01-06' },
    { MSFT: mk(100, 100), SPY: mk(500, 500), 'USDGBP=X': mk(0.80, 0.75) }
  );
  approx(strongerGbp.portfolio.summary.endValue, 9375, 1e-7, 'Stronger GBP reduces USD holding to £9,375');
  approx(strongerGbp.portfolio.summary.totalReturn, -0.0625, 1e-9, 'Stronger GBP -6.25% return');
  approx(strongerGbp.portfolio.parts[0].localGain, 0, 1e-9, 'Flat USD price -> £0 local gain');
  approx(strongerGbp.portfolio.parts[0].fxGain, -625, 1e-7, 'Stronger GBP -> -£625 FX loss');
  approx(strongerGbp.benchmark.summary.endValue, 9375, 1e-7, 'USD benchmark also translated to GBP');
  approx(strongerGbp.portfolio.summary.relative.excessReturn, 0, 1e-9, 'Zero excess vs equally flat USD benchmark');

  // 1b. GBP weakens vs USD: USDGBP=X rises 0.80 -> 0.88 (+10%). Flat $100 stock must GAIN £1,000.
  const weakerGbp = A.runBacktest(
    { name: 'Weaker GBP', amount: 10000, w: { MSFT: 100 }, frequency: 252, today: '2025-01-06' },
    { MSFT: mk(100, 100), 'USDGBP=X': mk(0.80, 0.88) }
  );
  approx(weakerGbp.portfolio.summary.endValue, 11000, 1e-7, 'Weaker GBP boosts USD holding to £11,000');
  approx(weakerGbp.portfolio.parts[0].fxGain, 1000, 1e-7, 'Weaker GBP -> +£1,000 FX gain');

  // 1c. Combined local +20% ($100 -> $120) and GBP strengthening (0.80 -> 0.75, -6.25%)
  // Total GBP factor = 1.20 * (0.75/0.80) = 1.125 -> £11,250. Local = +£2,000, FX incl. interaction = -£750.
  const combo = A.runBacktest(
    { name: 'FX Combo', amount: 10000, w: { MSFT: 100 }, frequency: 252, today: '2025-01-06' },
    { MSFT: mk(100, 120), 'USDGBP=X': mk(0.80, 0.75) }
  );
  approx(combo.portfolio.summary.endValue, 11250, 1e-7, 'Combined USD+FX end value');
  approx(combo.portfolio.parts[0].localGain, 2000, 1e-7, 'Combined local gain');
  approx(combo.portfolio.parts[0].fxGain, -750, 1e-7, 'Combined FX gain incl. interaction');

  // 1d. EUR strengthening vs GBP (EURGBP=X rises 0.85 -> 0.935, +10%) on ASML.AS + GBP-native AZN.L
  const eurMix = A.runBacktest(
    { name: 'EUR+GBP', amount: 10000, w: { 'ASML.AS': 60, 'AZN.L': 40 }, frequency: 252, today: '2025-01-06' },
    { 'ASML.AS': mk(800, 800), 'AZN.L': mk(100, 105), 'EURGBP=X': mk(0.85, 0.935) }
  );
  // ASML: £6,000 * 1.10 = £6,600 (+£600 FX, £0 local); AZN.L: £4,000 * 1.05 = £4,200 (+£200 local, £0 FX)
  approx(eurMix.portfolio.summary.endValue, 10800, 1e-7, 'EUR+GBP total end value');
  approx(eurMix.portfolio.parts.find(x => x.ticker === 'ASML.AS').fxGain, 600, 1e-7, 'ASML FX gain');
  approx(eurMix.portfolio.parts.find(x => x.ticker === 'AZN.L').fxGain, 0, 1e-9, 'AZN.L GBP native zero FX');
}

// ---------------------------------------------------------------------------
// 2. MISSING DATES (CROSS-EXCHANGE HOLIDAYS + MULTI-MONTH GAP & ROLLING MASK)
// ---------------------------------------------------------------------------
{
  // 2a. Non-overlapping UK, US and EU holidays: strictly shared dates only, exact holiday exclusion count
  const dAzn = new Map([['2025-05-01', 100], ['2025-05-02', 102], ['2025-05-06', 104], ['2025-05-07', 106]]); // misses May 5 (UK)
  const dMsft = new Map([['2025-05-01', 200], ['2025-05-02', 204], ['2025-05-05', 205], ['2025-05-06', 208]]); // misses May 7 (simulated)
  const dFx = new Map([['2025-05-01', 0.8], ['2025-05-02', 0.8], ['2025-05-05', 0.8], ['2025-05-06', 0.8], ['2025-05-07', 0.8]]);
  const hol = A.runBacktest(
    { name: 'Holidays', amount: 10000, w: { 'AZN.L': 50, MSFT: 50 }, frequency: 252, today: '2025-05-09' },
    { 'AZN.L': dAzn, MSFT: dMsft, 'USDGBP=X': dFx }
  );
  // Shared dates: May 1, May 2, May 6 (May 5 excluded within [May 1, May 6]; May 7 outside actualEnd)
  assert.deepEqual(hol.days, ['2025-05-01', '2025-05-02', '2025-05-06']);
  assert.equal(hol.diagnostics.excludedHolidayCount, 1);
  assert.equal(hol.diagnostics.hasSignificantGaps, false); // May 2 (Fri) -> May 6 (Tue) is 4 cal days <= 5

  // 2b. Skipped month in 25-month series: gap flagged, full-period risk null, rolling nulls ONLY gapped windows
  const allMonths = Array.from({ length: 26 }, (_, i) => new Date(Date.UTC(2023, i + 1, 0)).toISOString().slice(0, 10));
  const withGap = allMonths.filter((_, i) => i !== 12); // drops Jan 2024 -> Dec 2023 to Feb 2024 = 60 cal days
  const gapPrices = new Map(withGap.map((d, i) => [d, 100 * (1.02 ** Math.ceil(i / 2)) * (0.99 ** Math.floor(i / 2))]));
  const gapRes = A.runBacktest(
    { name: 'Monthly Gap', amount: 10000, w: { 'AZN.L': 100 }, frequency: 12, rollingWindow: 6, today: '2026-01-15' },
    { 'AZN.L': gapPrices }
  );
  assert.equal(gapRes.diagnostics.hasSignificantGaps, true);
  assert.equal(gapRes.diagnostics.gaps.length, 1);
  assert.equal(gapRes.diagnostics.gaps[0].calendarDays, 60);
  assert.equal(gapRes.portfolio.summary.annualVol, null);
  assert.equal(gapRes.portfolio.summary.sharpe, null);
  assert.equal(gapRes.portfolio.summary.sortino, null);
  // Windows strictly before the gap (first 6 windows) are valid; 6 windows overlapping the gap are null; windows after are valid!
  assert.ok(gapRes.portfolio.rolling.volatility[0] !== null, 'Pre-gap rolling window is valid');
  const nullCount = gapRes.portfolio.rolling.volatility.filter(v => v === null).length;
  assert.equal(nullCount, 6, 'Exactly 6 rolling windows overlap the single gap step');
  assert.ok(gapRes.portfolio.rolling.volatility.at(-1) !== null, 'Post-gap rolling window recovers cleanly');
}

// ---------------------------------------------------------------------------
// 3. REBALANCING (HAND-COMPUTED 3-PERIOD MULTI-CURRENCY + DAILY BOUNDARIES)
// ---------------------------------------------------------------------------
{
  const days = ['2024-01-31', '2024-02-29', '2024-03-31', '2024-04-30'];
  const mk = vals => new Map(vals.map((v, i) => [days[i], v]));
  const data = {
    MSFT: mk([100, 120, 100, 110]),
    'USDGBP=X': mk([0.80, 0.75, 0.80, 0.85]),
    'AZN.L': mk([50, 50, 60, 54])
  };
  const res = A.runBacktest(
    { name: '3P MultiFX Rebal', amount: 10000, w: { MSFT: 50, 'AZN.L': 30, CASH: 20 }, rebalance: 'monthly', frequency: 12, today: '2024-05-10' },
    data
  );

  // Hand-computed step-by-step:
  const v1 = 5000 * 1.125 + 3000 + 2000; // 10625
  const t1 = 312.5 / v1;
  const v2 = (0.5 * v1) * (8 / 9) + (0.3 * v1) * 1.2 + (0.2 * v1); // 10672.222222...
  const t2 = (0.3 * v1 * 1.2 - 0.3 * v2) / v2;
  const v3 = (0.5 * v2) * (1.1 * 1.0625) + (0.3 * v2) * 0.9 + (0.2 * v2); // 11252.524305555...

  approx(res.portfolio.path[1], v1, 1e-7, 'Step 1 value');
  approx(res.portfolio.path[2], v2, 1e-7, 'Step 2 value after Rebal 1');
  approx(res.portfolio.path[3], v3, 1e-7, 'Step 3 value after Rebal 2');
  assert.equal(res.portfolio.rebalanceCount, 2);
  assert.deepEqual(res.portfolio.rebalances.map(r => r.date), ['2024-02-29', '2024-03-31']);
  approx(res.portfolio.rebalances[0].oneWayTurnover, t1, 1e-8, 'Rebal 1 one-way turnover');
  approx(res.portfolio.rebalances[1].oneWayTurnover, t2, 1e-8, 'Rebal 2 one-way turnover');
  approx(res.portfolio.totalOneWayTurnover, t1 + t2, 1e-8, 'Total one-way turnover');

  // Exact additive reconciliation of local + FX gains across all 3 periods and 2 rebalances:
  const sumLocalFx = res.portfolio.parts.reduce((s, p) => s + p.localGain + p.fxGain, 0);
  const sumTotal = res.portfolio.parts.reduce((s, p) => s + p.totalGain, 0);
  approx(sumLocalFx, v3 - 10000, 1e-7, 'Sum(local+fx) reconciles to £ gain');
  approx(sumTotal, v3 - 10000, 1e-7, 'Sum(totalGain) reconciles to £ gain');

  // Daily-bar causal boundary check across month/quarter/year boundaries:
  const dDays = ['2024-12-30', '2024-12-31', '2025-01-02', '2025-01-03', '2025-03-31', '2025-04-01', '2025-04-02'];
  const dData = {
    'AZN.L': new Map(dDays.map((d, i) => [d, 100 + i * 10])),
    'VWRP.L': new Map(dDays.map(d => [d, 100]))
  };
  const qDaily = A.runBacktest(
    { name: 'Q Daily', amount: 10000, w: { 'AZN.L': 50, 'VWRP.L': 50 }, rebalance: 'quarterly', frequency: 252, today: '2025-04-05' },
    dData
  );
  // First trading day of Q1 2025 (2025-01-02) and Q2 2025 (2025-04-01) — strictly causal using prevD vs days[i-2]
  assert.deepEqual(qDaily.portfolio.rebalances.map(r => r.date), ['2025-01-02', '2025-04-01']);

  const aDaily = A.runBacktest(
    { name: 'A Daily', amount: 10000, w: { 'AZN.L': 50, 'VWRP.L': 50 }, rebalance: 'annual', frequency: 252, today: '2025-04-05' },
    dData
  );
  assert.deepEqual(aDaily.portfolio.rebalances.map(r => r.date), ['2025-01-02']);
}

// ---------------------------------------------------------------------------
// 4. PORTFOLIO VS BENCHMARK (BETA, TRACKING ERROR, INFO RATIO, EXCESS RETURN & CAGR)
// ---------------------------------------------------------------------------
{
  // 25 month-ends (24 monthly returns):
  // Benchmark SPY (FX=1.0) alternates +4% and -2% (mean +1%, dev ±3%)
  // Portfolio AZN.L has r_p = 1.5 * r_b + 0.005 -> alternates +6.5% and -2.5%
  const months = Array.from({ length: 25 }, (_, i) => new Date(Date.UTC(2023, i + 1, 0)).toISOString().slice(0, 10));
  const spyVals = [100];
  const aznVals = [100];
  for (let i = 1; i < months.length; i++) {
    const rb = i % 2 === 1 ? 0.04 : -0.02;
    const rp = 1.5 * rb + 0.005;
    spyVals.push(spyVals[i - 1] * (1 + rb));
    aznVals.push(aznVals[i - 1] * (1 + rp));
  }
  const res = A.runBacktest(
    { name: 'Active', amount: 10000, w: { 'AZN.L': 100 }, benchmark: 'SPY', frequency: 12, riskFreeRate: 0.03, today: '2026-01-15' },
    {
      'AZN.L': new Map(months.map((d, i) => [d, aznVals[i]])),
      SPY: new Map(months.map((d, i) => [d, spyVals[i]])),
      'USDGBP=X': new Map(months.map(d => [d, 1.0]))
    }
  );

  const expectedBenchTotal = ((1.04 * 0.98) ** 12) - 1;
  const expectedPortTotal = ((1.065 * 0.975) ** 12) - 1;
  const expectedTe = 0.015 * Math.sqrt((24 / 23) * 12);
  const expectedIr = (0.01 * 12) / expectedTe;

  approx(res.portfolio.summary.relative.excessReturn, expectedPortTotal - expectedBenchTotal, 1e-8, 'Exact excess return');
  approx(res.portfolio.summary.relative.beta, 1.5, 1e-8, 'Exact Beta = 1.50');
  approx(res.portfolio.summary.relative.trackingError, expectedTe, 1e-8, 'Exact Tracking Error');
  approx(res.portfolio.summary.relative.informationRatio, expectedIr, 1e-8, 'Exact Information Ratio');
  approx(res.portfolio.summary.relative.excessCagr, res.portfolio.summary.cagr - res.benchmark.summary.cagr, 1e-9, 'Exact excess CAGR');

  // Identical portfolio and benchmark -> Beta = 1, TE = 0, IR = null (no NaN/Infinity)
  const same = A.runBacktest(
    { name: 'Tracker', amount: 10000, w: { SPY: 100 }, benchmark: 'SPY', frequency: 12, today: '2026-01-15' },
    { SPY: new Map(months.map((d, i) => [d, spyVals[i]])), 'USDGBP=X': new Map(months.map(d => [d, 1.0])) }
  );
  approx(same.portfolio.summary.relative.excessReturn, 0, 1e-9, 'Tracker excess return 0');
  approx(same.portfolio.summary.relative.beta, 1, 1e-8, 'Tracker Beta 1');
  approx(same.portfolio.summary.relative.trackingError, 0, 1e-12, 'Tracker TE 0');
  assert.equal(same.portfolio.summary.relative.informationRatio, null, 'Tracker IR is null when TE=0');
}

// ---------------------------------------------------------------------------
// 5. ZERO VOLATILITY (ALL-CASH AT Rf=0% & Rf=4%, FLAT EQUITY, FLAT BENCHMARK)
// ---------------------------------------------------------------------------
{
  const months = Array.from({ length: 25 }, (_, i) => new Date(Date.UTC(2023, i + 1, 0)).toISOString().slice(0, 10));
  const spy = new Map(months.map((d, i) => [d, 100 * (1.02 ** Math.ceil(i / 2)) * (0.99 ** Math.floor(i / 2))]));
  const flat = new Map(months.map(d => [d, 100]));
  const fx = new Map(months.map(d => [d, 0.8]));

  for (const rf of [0, 0.04]) {
    const cashRes = A.runBacktest(
      { name: 'All Cash', amount: 10000, w: { CASH: 100 }, benchmark: 'SPY', frequency: 12, riskFreeRate: rf, rollingWindow: 12, today: '2026-01-15' },
      { SPY: spy, 'USDGBP=X': fx }
    );
    approx(cashRes.portfolio.summary.endValue, 10000, 1e-9, `Cash end value Rf=${rf}`);
    approx(cashRes.portfolio.summary.annualVol, 0, 1e-12, `Cash vol=0 Rf=${rf}`);
    assert.equal(cashRes.portfolio.summary.sharpe, null, `Cash Sharpe must be null at Rf=${rf}`);
    assert.equal(cashRes.portfolio.summary.sortino, null, `Cash Sortino must be null at Rf=${rf}`);
    assert.equal(cashRes.portfolio.summary.calmar, null, `Cash Calmar must be null at Rf=${rf}`);
    approx(cashRes.portfolio.summary.relative.beta, 0, 1e-12, `Cash Beta=0 vs volatile SPY`);
    assert.ok(cashRes.portfolio.rolling.volatility.every(v => v === 0), 'Rolling vol all 0 for cash');
    assert.ok(cashRes.portfolio.rolling.sharpe.every(v => v === null), `Rolling Sharpe all null for cash at Rf=${rf}`);
  }

  // Flat equity vs flat benchmark: Beta null, Sharpe null, Sortino null, Correlation null (zero NaN/Infinity anywhere)
  const flatRes = A.runBacktest(
    { name: 'Flat', amount: 10000, w: { 'AZN.L': 50, 'VWRP.L': 50 }, benchmark: 'SPY', frequency: 12, riskFreeRate: 0.05, today: '2026-01-15' },
    { 'AZN.L': flat, 'VWRP.L': spy, SPY: flat, 'USDGBP=X': fx }
  );
  assert.equal(flatRes.portfolio.summary.relative.beta, null, 'Beta is null when benchmark has zero variance');
  assert.equal(flatRes.correlation.matrix[0][1], null, 'Correlation with zero-variance asset is null');
  assert.equal(flatRes.correlation.matrix[0][0], null, 'Self-correlation of zero-variance asset is null');
}

// ---------------------------------------------------------------------------
// 6. NO LOOK-AHEAD + SAME-DAY EX-DIVIDEND CASH ACCOUNTING
// ---------------------------------------------------------------------------
{
  // 6a. Verify unadjusted cash dividend without CASH in book.w credits on ex-div date itself (no 1-bar fake dip)
  // AND works when paid on the final bar!
  const days = ['2025-03-03', '2025-03-04', '2025-03-05'];
  const data = {
    MSFT: new Map([[days[0], 100], [days[1], 96], [days[2], 96]]),
    'USDGBP=X': new Map(days.map(d => [d, 0.80]))
  };
  const divs = { MSFT: new Map([['2025-03-04', 4], ['2025-03-05', 2]]) };
  const res = A.runBacktest({
    name: 'ExDiv Timing', amount: 10000, w: { MSFT: 100 },
    frequency: 252, priceBasis: 'unadjusted', dividends: divs, reinvestDividends: false, today: '2025-03-10'
  }, data);
  // 125 shares: Day 1 stock £9,600 + £400 cash = £10,000 (0% drawdown!); Day 2 stock £9,600 + £600 cash = £10,200
  approx(res.portfolio.path[1], 10000, 1e-7, 'Ex-div cash credited on exact ex-div bar (no fake dip)');
  approx(res.portfolio.summary.maxDrawdown, 0, 1e-9, 'No artificial ex-div drawdown');
  approx(res.portfolio.path[2], 10200, 1e-7, 'Final-bar dividend included in end value');

  // 6b. Strict truncation invariance on daily rebalanced series with future wild crash + future date >= today
  const dDates = [];
  for (let i = 0; i < 65; i++) {
    const dt = new Date(Date.UTC(2025, 0, 2 + i));
    if (dt.getUTCDay() !== 0 && dt.getUTCDay() !== 6) dDates.push(dt.toISOString().slice(0, 10));
  }
  const cut = 32;
  const shortAzn = new Map(dDates.slice(0, cut).map((d, i) => [d, 100 + i * 0.8 + (i % 3 === 0 ? 1.5 : -0.7)]));
  const shortMsft = new Map(dDates.slice(0, cut).map((d, i) => [d, 200 - i * 0.4 + (i % 2 === 0 ? 2 : -1)]));
  const shortFx = new Map(dDates.slice(0, cut).map((d, i) => [d, 0.78 + i * 0.001]));

  const longAzn = new Map([...shortAzn, ...dDates.slice(cut).map(d => [d, 10])]);
  const longMsft = new Map([...shortMsft, ...dDates.slice(cut).map(d => [d, 900])]);
  const longFx = new Map([...shortFx, ...dDates.slice(cut).map(d => [d, 0.50])]);

  const baseCfg = { name: 'Daily Causal', amount: 10000, w: { 'AZN.L': 55, MSFT: 45 }, rebalance: 'monthly', frequency: 252, rollingWindow: 21, today: '2025-05-01' };
  const sRes = A.runBacktest(baseCfg, { 'AZN.L': shortAzn, MSFT: shortMsft, 'USDGBP=X': shortFx });
  const lRes = A.runBacktest(baseCfg, { 'AZN.L': longAzn, MSFT: longMsft, 'USDGBP=X': longFx });

  for (let i = 0; i < cut; i++) {
    assert.equal(lRes.portfolio.path[i], sRes.portfolio.path[i], `Daily path causal at ${i}`);
    assert.equal(lRes.portfolio.summary.drawdown.series[i], sRes.portfolio.summary.drawdown.series[i], `Daily DD causal at ${i}`);
  }
  for (let i = 0; i < sRes.portfolio.rolling.dates.length; i++) {
    assert.equal(lRes.portfolio.rolling.volatility[i], sRes.portfolio.rolling.volatility[i], `Daily rolling vol causal at ${i}`);
    assert.equal(lRes.portfolio.rolling.sharpe[i], sRes.portfolio.rolling.sharpe[i], `Daily rolling Sharpe causal at ${i}`);
  }
  const longRebPrefix = lRes.portfolio.rebalances.filter(r => r.date < dDates[cut - 1]);
  assert.deepEqual(longRebPrefix, sRes.portfolio.rebalances, 'Daily rebalances strictly causal');
}

console.log('Passed independent hand-computed audit: GBP FX direction, missing dates, multi-FX & daily rebalancing, benchmark analytics, zero volatility, ex-div timing and strict no-look-ahead.');
