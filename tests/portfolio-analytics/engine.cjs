/* Deterministic unit tests for SethiPortfolio backtesting and analytics engine. */
'use strict';

const assert = require('node:assert/strict');
global.window = global;
require('../../portfolio-history.js');
const P = require('../../portfolio-series.js');
const C = require('../../connect-model.js');
const A = require('../../portfolio-analytics.js');

const close = (a, b, tol = 1e-6, msg = '') =>
  assert.ok(Number.isFinite(a) && Math.abs(a - b) < tol, `${msg ? msg + ': ' : ''}${a} vs ${b}`);

// 1. Multi-currency £10,000 Buy & Hold (USD + EUR + GBP + Cash) & exact contribution reconciliation
{
  const days = ['2024-12-31', '2025-06-30', '2025-12-31'];
  const m = vals => new Map(vals.map((v, i) => [days[i], v]));
  const data = {
    MSFT: m([100, 90, 120]),
    'ASML.AS': m([200, 220, 240]),
    'AZN.L': m([60, 66, 75]),
    'USDGBP=X': m([0.80, 0.80, 0.72]),
    'EURGBP=X': m([0.85, 0.85, 0.90]),
    SPY: m([500, 520, 550])
  };
  const book = { name: 'Multi-FX', amount: 10000, w: { MSFT: 40, 'ASML.AS': 30, 'AZN.L': 20, CASH: 10 } };
  const res = A.runBacktest({ ...book, benchmark: 'SPY', frequency: 12, today: '2026-01-15' }, data);

  // MSFT: £4,000 -> local +20% (+£800), FX -10% on £4,800 (-£480) => end £4,320 (+£320)
  // ASML.AS: £3,000 -> local +20% (+£600), FX +5/85 on £3,600 => end £3,000 * 1.2 * (0.90/0.85) = £3,811.764706
  // AZN.L: £2,000 -> local +25% (+£500), FX 0 => end £2,500 (+£500)
  // CASH: £1,000 -> end £1,000 (0)
  const expectedAsmlEnd = 3000 * 1.2 * (0.90 / 0.85);
  const expectedTotal = 4320 + expectedAsmlEnd + 2500 + 1000;
  close(res.portfolio.summary.endValue, expectedTotal, 1e-6, 'Multi-FX end value');

  const msft = res.portfolio.parts.find(p => p.ticker === 'MSFT');
  close(msft.localGain, 800, 1e-6, 'MSFT local gain');
  close(msft.fxGain, -480, 1e-6, 'MSFT FX gain');
  close(msft.totalGain, 320, 1e-6, 'MSFT total gain');

  const sumContrib = res.portfolio.parts.reduce((s, p) => s + p.totalGain, 0);
  close(sumContrib, res.portfolio.summary.gain, 1e-6, 'Contributions reconcile exactly to total gain');
  assert.equal(res.portfolio.rebalanceCount, 0);
}

// 2. London pence conversion via PortfolioSeries.parseHistory
{
  const parsedAzn = P.parseHistory({ dates: ['2025-12-01', '2025-12-02', '2025-12-03'], closes: [10000, 11000, 12000] }, 'AZN.L', false, '2025-12-04');
  const parsedIsf = P.parseHistory({ dates: ['2025-12-01', '2025-12-02', '2025-12-03'], closes: [800, 840, 880] }, 'ISF.L', false, '2025-12-04');
  const res = A.runBacktest({ name: 'UK Pence', amount: 10000, w: { 'AZN.L': 50, 'ISF.L': 50 }, frequency: 252, today: '2025-12-04' }, { 'AZN.L': parsedAzn, 'ISF.L': parsedIsf });
  close(res.portfolio.summary.endValue, 11500, 1e-6, 'UK pence portfolio return (+20% / +10% avg = +15%)');
}

// 3. Rebalancing math (Monthly, Quarterly, Annual) + exact turnover & contribution reconciliation
{
  const days = ['2024-01-31', '2024-02-29', '2024-03-31'];
  const m = vals => new Map(vals.map((v, i) => [days[i], v]));
  // Asset A doubles then halves (net 0%); Asset B flat (0%).
  const data = { 'AZN.L': m([100, 200, 100]), 'VWRP.L': m([100, 100, 100]) };
  const book = { name: 'Rebal Test', amount: 10000, w: { 'AZN.L': 50, 'VWRP.L': 50 } };

  const bh = A.runBacktest({ ...book, rebalance: 'none', frequency: 12, today: '2024-04-10' }, data);
  close(bh.portfolio.summary.endValue, 10000, 1e-6, 'Buy & hold returns to £10,000');

  const reb = A.runBacktest({ ...book, rebalance: 'monthly', frequency: 12, today: '2024-04-10' }, data);
  // After Feb: £10,000 A + £5,000 B = £15,000 -> rebalanced to £7,500 A + £7,500 B (turnover = 2500/15000 = 1/6)
  // After Mar: £3,750 A + £7,500 B = £11,250 (+12.5% rebalancing bonus)
  close(reb.portfolio.summary.endValue, 11250, 1e-6, 'Monthly rebalanced ending value');
  close(reb.buyHold.summary.endValue, 10000, 1e-6, 'Baseline buy & hold attached');
  assert.equal(reb.portfolio.rebalanceCount, 1);
  assert.equal(reb.portfolio.rebalances[0].date, '2024-02-29');
  close(reb.portfolio.totalOneWayTurnover, 2500 / 15000, 1e-7, 'Exact one-way turnover');
  const sumParts = reb.portfolio.parts.reduce((s, p) => s + p.totalGain, 0);
  close(sumParts, 1250, 1e-6, 'Rebalanced contributions sum exactly to £1,250');

  // Quarterly trigger on 6-month series (Jan -> Jun): should rebalance ONLY on 2024-03-31
  const qDays = ['2024-01-31', '2024-02-29', '2024-03-31', '2024-04-30', '2024-05-31', '2024-06-30'];
  const qData = {
    'AZN.L': new Map(qDays.map((d, i) => [d, 100 + i * 10])),
    'VWRP.L': new Map(qDays.map(d => [d, 100]))
  };
  const qRes = A.runBacktest({ ...book, rebalance: 'quarterly', frequency: 12, today: '2024-07-10' }, qData);
  assert.deepEqual(qRes.portfolio.rebalances.map(r => r.date), ['2024-03-31']);

  // Annual trigger on 2-year monthly series: should rebalance ONLY on Dec 2024 (not Dec 2023 start, not Dec 2025 final close)
  const aDays = Array.from({ length: 25 }, (_, i) => new Date(Date.UTC(2023, 12 + i, 0)).toISOString().slice(0, 10));
  const aData = {
    'AZN.L': new Map(aDays.map((d, i) => [d, 100 + i * 5])),
    'VWRP.L': new Map(aDays.map(d => [d, 100]))
  };
  const aRes = A.runBacktest({ ...book, rebalance: 'annual', frequency: 12, today: '2026-01-15' }, aData);
  assert.deepEqual(aRes.portfolio.rebalances.map(r => r.date), ['2024-12-31']);
}

// 4. Splits handling (unadjusted vs adjusted — zero double adjustment)
{
  const days = ['2025-01-02', '2025-01-03', '2025-01-06'];
  const unadjData = { 'AZN.L': new Map([[days[0], 400], [days[1], 100], [days[2], 110]]) };
  const splits = { 'AZN.L': new Map([['2025-01-03', 4]]) };
  const unadjRes = A.runBacktest({
    name: 'Split Unadj', amount: 10000, w: { 'AZN.L': 100 },
    frequency: 252, priceBasis: 'unadjusted', splits, today: '2025-01-10'
  }, unadjData);
  // 4-for-1 split on 2025-01-03: 400 -> 100 is 0% change; 100 -> 110 is +10% => £11,000, 0% drawdown!
  close(unadjRes.portfolio.summary.endValue, 11000, 1e-6, 'Split-adjusted unadjusted price end value');
  close(unadjRes.portfolio.summary.maxDrawdown, 0, 1e-9, 'No fake -75% crash on 4-for-1 split');
  assert.equal(unadjRes.portfolio.parts[0].splitsApplied, 1);

  // If closes are already adjusted (100, 100, 110) and split map is also passed, do NOT multiply units again!
  const adjData = { 'AZN.L': new Map([[days[0], 100], [days[1], 100], [days[2], 110]]) };
  const adjRes = A.runBacktest({
    name: 'Split Adj', amount: 10000, w: { 'AZN.L': 100 },
    frequency: 252, priceBasis: 'adjusted', splits, today: '2025-01-10'
  }, adjData);
  close(adjRes.portfolio.summary.endValue, 11000, 1e-6, 'Adjusted closes never double-apply splits');
  assert.equal(adjRes.portfolio.splitDoubleAdjustPrevented, true);
}

// 5. Dividends without double counting (unadjusted cash, unadjusted reinvested, adjusted guard, indicative yields)
{
  const days = ['2025-03-03', '2025-03-04', '2025-03-05'];
  // MSFT in USD, FX 0.80 throughout; start £10,000 at $100 * 0.80 = £80/share => 125 shares
  // Ex-div on 2025-03-04: $4/share = 125 * 4 * 0.80 = £400 dividend!
  const data = {
    MSFT: new Map([[days[0], 100], [days[1], 96], [days[2], 105.6]]), // +10% after ex-div drop
    'USDGBP=X': new Map(days.map(d => [d, 0.80]))
  };
  const dividends = { MSFT: new Map([['2025-03-04', 4]]) };

  // 5a. Unadjusted + cash accumulation:
  // Day 1: 125 shares * $96 * 0.80 = £9,600 stock + £400 cash = £10,000
  // Day 2: 125 shares * $105.6 * 0.80 = £10,560 stock + £400 cash = £10,960
  const divCash = A.runBacktest({
    name: 'Div Cash', amount: 10000, w: { MSFT: 100 },
    frequency: 252, priceBasis: 'unadjusted', dividends, reinvestDividends: false, today: '2025-03-10'
  }, data);
  close(divCash.portfolio.summary.endValue, 10960, 1e-6, 'Unadjusted + cash dividend');
  close(divCash.portfolio.historicalDividends.totalGbp, 400, 1e-6, 'Dividend cash total');
  close(divCash.portfolio.parts[0].totalGain, 960, 1e-6, 'Contribution includes dividend gain');

  // 5b. Unadjusted + reinvested dividends:
  // Day 1: £400 buys 400 / (96 * 0.80) shares => total value £10,000 all in MSFT
  // Day 2: +10% on £10,000 => £11,000!
  const divReinv = A.runBacktest({
    name: 'Div Reinv', amount: 10000, w: { MSFT: 100 },
    frequency: 252, priceBasis: 'unadjusted', dividends, reinvestDividends: true, today: '2025-03-10'
  }, data);
  close(divReinv.portfolio.summary.endValue, 11000, 1e-6, 'Unadjusted + reinvested dividend');

  // 5c. Adjusted closes with dividends ALSO passed -> MUST NOT double count!
  const adjNoDiv = A.runBacktest({
    name: 'Adj', amount: 10000, w: { MSFT: 100 },
    frequency: 252, priceBasis: 'adjusted', today: '2025-03-10'
  }, data);
  const adjWithDiv = A.runBacktest({
    name: 'Adj Guard', amount: 10000, w: { MSFT: 100 },
    frequency: 252, priceBasis: 'adjusted', dividends, today: '2025-03-10'
  }, data);
  close(adjWithDiv.portfolio.summary.endValue, adjNoDiv.portfolio.summary.endValue, 1e-9, 'Adjusted closes refuse dividend double counting');
  assert.equal(adjWithDiv.portfolio.historicalDividends.doubleCountPrevented, true);

  // 5d. Indicative trailing dividend yields — strict parsing, zero fabrication
  assert.equal(A.parseDividendYield('2.50%'), 0.025);
  assert.equal(A.parseDividendYield('N/A'), null);
  assert.equal(A.parseDividendYield('--'), null);
  assert.equal(A.parseDividendYield(-0.05), null);
  const ind = A.computeIndicativeDividends({ KO: 50, NVDA: 30, 'VWRP.L': 20 }, 10000, {
    KO: { yield: '3.0%', exDividend: '15 Mar 2026' },
    NVDA: { yield: '0.04%', exDividend: 'N/A' },
    'VWRP.L': { yield: 'N/A', exDividend: null }
  });
  assert.equal(ind.coveredCount, 2);
  assert.equal(ind.totalInvestedCount, 3);
  assert.equal(ind.fullCoverage, false);
  close(ind.coveredWeightPct, 80, 1e-6);
  close(ind.estimatedAnnualIncomeGbp, 5000 * 0.03 + 3000 * 0.0004, 1e-6, 'Partial coverage dividend income');
  assert.equal(ind.rows.find(r => r.ticker === 'VWRP.L').annualIncomeGbp, null);
}

// 6. Missing dates (cross-exchange holidays & gaps), IPO clamping, stale data, partial-day exclusion
{
  const azn = new Map([
    ['2025-05-01', 100], ['2025-05-02', 101],
    // 2025-05-05 UK bank holiday missing from AZN.L
    ['2025-05-06', 102], ['2025-05-07', 103]
  ]);
  const msft = new Map([
    ['2025-05-01', 200], ['2025-05-02', 202], ['2025-05-05', 203], ['2025-05-06', 204], ['2025-05-07', 205],
    ['2025-05-08', 210] // == today -> must be excluded (no partial current-day bar!)
  ]);
  const fx = new Map([
    ['2025-05-01', 0.8], ['2025-05-02', 0.8], ['2025-05-05', 0.8], ['2025-05-06', 0.8], ['2025-05-07', 0.8], ['2025-05-08', 0.8]
  ]);
  const res = A.runBacktest({
    name: 'Holiday', amount: 10000, w: { 'AZN.L': 50, MSFT: 50 },
    frequency: 252, today: '2025-05-08'
  }, { 'AZN.L': azn, MSFT: msft, 'USDGBP=X': fx });
  assert.deepEqual(res.days, ['2025-05-01', '2025-05-02', '2025-05-06', '2025-05-07']);
  assert.equal(res.diagnostics.excludedHolidayCount, 1);
  assert.equal(res.diagnostics.isStale, false);

  // Stale detection when today is 10 days later
  const staleRes = A.runBacktest({
    name: 'Stale', amount: 10000, w: { 'AZN.L': 50, MSFT: 50 },
    frequency: 252, today: '2025-05-20'
  }, { 'AZN.L': azn, MSFT: msft, 'USDGBP=X': fx });
  assert.equal(staleRes.diagnostics.isStale, true);
  assert.ok(staleRes.diagnostics.staleTickers.some(s => s.symbol === 'AZN.L'));

  // IPO constraint: UBER starts in 2019-05-31 while MSFT starts in 2015-01-31
  const mDates = Array.from({ length: 72 }, (_, i) => new Date(Date.UTC(2015, i + 1, 0)).toISOString().slice(0, 10));
  const ipoData = {
    MSFT: new Map(mDates.map((d, i) => [d, 50 + i])),
    UBER: new Map(mDates.slice(52).map((d, i) => [d, 40 + i])), // starts 2019-05-31
    'USDGBP=X': new Map(mDates.map(d => [d, 0.8]))
  };
  const ipoRes = A.runBacktest({
    name: 'IPO', amount: 10000, w: { MSFT: 50, UBER: 50 },
    startDate: '2016-01-01', frequency: 12, today: '2021-01-15'
  }, ipoData);
  assert.equal(ipoRes.diagnostics.ipoConstrained, true);
  assert.equal(ipoRes.diagnostics.actualStart, '2019-05-31');
  assert.equal(ipoRes.diagnostics.ipoConstrainedBy[0].symbol, 'UBER');

  // End date strictly before IPO throws clear error naming UBER
  assert.throws(
    () => A.runBacktest({ name: 'Pre-IPO', amount: 10000, w: { MSFT: 50, UBER: 50 }, startDate: '2016-01-01', endDate: '2018-12-31', frequency: 12, today: '2021-01-15' }, ipoData),
    /UBER/
  );

  // Gap detection suppresses volatility & Sharpe
  const gappedDates = mDates.filter((_, i) => i !== 10); // drop one month -> ~61-day gap
  const gappedData = { 'AZN.L': new Map(gappedDates.map((d, i) => [d, 100 + i * 2])) };
  const gapRes = A.runBacktest({ name: 'Gap', amount: 10000, w: { 'AZN.L': 100 }, frequency: 12, today: '2021-01-15' }, gappedData);
  assert.equal(gapRes.diagnostics.hasSignificantGaps, true);
  assert.equal(gapRes.portfolio.summary.annualVol, null);
  assert.equal(gapRes.portfolio.summary.sharpe, null);
  assert.ok(gapRes.portfolio.rolling.volatility.includes(null), 'Rolling volatility nulls out gapped windows');
}

// 7. STRICT NO-LOOK-AHEAD INVARIANCE TEST
{
  const mDates = Array.from({ length: 36 }, (_, i) => new Date(Date.UTC(2022, i + 1, 0)).toISOString().slice(0, 10));
  const cut = 20; // T1 = mDates[19]
  const baseData = {
    MSFT: new Map(mDates.slice(0, cut).map((d, i) => [d, 100 * (1.03 ** i)])),
    'AZN.L': new Map(mDates.slice(0, cut).map((d, i) => [d, 100 * ((i % 2 === 0 ? 1.02 : 0.98) ** Math.ceil(i / 2))])),
    'USDGBP=X': new Map(mDates.slice(0, cut).map((d, i) => [d, 0.8 + i * 0.002]))
  };
  // Append extreme future crash + FX spike after T1
  const extendedData = {
    MSFT: new Map([...baseData.MSFT, ...mDates.slice(cut).map((d, i) => [d, 10 + i * 0.5])]),
    'AZN.L': new Map([...baseData['AZN.L'], ...mDates.slice(cut).map((d, i) => [d, 500 + i * 20])]),
    'USDGBP=X': new Map([...baseData['USDGBP=X'], ...mDates.slice(cut).map(d => [d, 0.50])])
  };
  const cfg = { name: 'Causal', amount: 10000, w: { MSFT: 60, 'AZN.L': 40 }, rebalance: 'quarterly', frequency: 12, rollingWindow: 6, today: '2026-01-15' };
  const rShort = A.runBacktest(cfg, baseData);
  const rLong = A.runBacktest(cfg, extendedData);

  for (let i = 0; i < cut; i++) {
    assert.equal(rLong.portfolio.path[i], rShort.portfolio.path[i], `Path invariant at index ${i}`);
    assert.equal(rLong.portfolio.summary.drawdown.series[i], rShort.portfolio.summary.drawdown.series[i], `Drawdown invariant at index ${i}`);
  }
  for (let i = 0; i < rShort.portfolio.rolling.dates.length; i++) {
    assert.equal(rLong.portfolio.rolling.volatility[i], rShort.portfolio.rolling.volatility[i], `Rolling vol invariant at ${i}`);
    assert.equal(rLong.portfolio.rolling.sharpe[i], rShort.portfolio.rolling.sharpe[i], `Rolling Sharpe invariant at ${i}`);
  }
  const longRebalsBeforeCut = rLong.portfolio.rebalances.filter(r => r.date < mDates[cut - 1]);
  assert.deepEqual(longRebalsBeforeCut, rShort.portfolio.rebalances, 'Rebalance history strictly causal');
}

// 8. Closed-form Volatility, Sharpe (Rf=0 and Rf=4%), Drawdown recovery & Correlation
{
  const m = Array.from({ length: 25 }, (_, i) => new Date(Date.UTC(2023, i + 1, 0)).toISOString().slice(0, 10));
  const azn = new Map(m.map((d, i) => [d, 100 * (1.02 ** Math.ceil(i / 2)) * (0.99 ** Math.floor(i / 2))]));
  const inv = new Map(m.map((d, i) => [d, 100 * (0.98 ** Math.ceil(i / 2)) * (1.01 ** Math.floor(i / 2))]));
  const res0 = A.runBacktest({ name: 'Rf0', amount: 10000, w: { 'AZN.L': 100 }, frequency: 12, riskFreeRate: 0, rollingWindow: 12, today: '2026-01-15' }, { 'AZN.L': azn });
  const expectedVol = 0.015 * Math.sqrt((24 / 23) * 12);
  close(res0.portfolio.summary.annualVol, expectedVol, 1e-7, 'Exact annualised volatility');
  close(res0.portfolio.summary.sharpe, (0.005 * 12) / expectedVol, 1e-7, 'Exact Sharpe at Rf=0');
  close(res0.portfolio.summary.maxDrawdown, -0.01, 1e-7, 'Exact max drawdown');
  assert.ok(res0.portfolio.summary.drawdown.recoveryDate !== null, 'Drawdown recovered');

  const res4 = A.runBacktest({ name: 'Rf4', amount: 10000, w: { 'AZN.L': 100 }, frequency: 12, riskFreeRate: 0.04, rollingWindow: 12, today: '2026-01-15' }, { 'AZN.L': azn });
  close(res4.portfolio.summary.sharpe, (0.005 * 12 - 0.04) / expectedVol, 1e-7, 'Exact Sharpe at Rf=4%');

  // Perfect anti-correlation (-1.00) and cash exclusion
  const corr = A.correlationMatrix(['AZN.L', 'VWRP.L', 'CASH'], { 'AZN.L': azn, 'VWRP.L': inv }, m);
  assert.equal(corr.excludedCash, true);
  assert.deepEqual(corr.tickers, ['AZN.L', 'VWRP.L']);
  close(corr.matrix[0][1], -1, 1e-7, 'Exact -1.00 anti-correlation');
  close(corr.averagePairwise, -1, 1e-7, 'Average pairwise correlation');
}

// 9. Exposures, HHI & Effective Holdings parity with ConnectModel.mix
{
  const book = { name: 'Mix', amount: 10000, w: { MSFT: 30, 'AZN.L': 25, 'ASML.AS': 20, 'VWRP.L': 15, CASH: 10 } };
  const exp = A.computeExposures(book.w);
  const cm = C.mix(book);
  close(exp.start.concentration.effectiveHoldings, cm.effective, 1e-9, 'Effective holdings matches ConnectModel.mix');
  close(exp.start.investedPct, 90, 1e-9);
  close(exp.start.cashPct, 10, 1e-9);
  assert.ok(exp.start.geographies.some(g => g.label === 'United Kingdom'));
  assert.ok(exp.start.geographies.some(g => g.label === 'Netherlands'));
  assert.ok(exp.start.geographies.some(g => g.label === 'Global (multi-region fund)'));
}

// 10. Packaged PortfolioHistory integration across all 6 curated models & Growth portfolio
{
  const growth = { name: 'Growth portfolio', amount: 10000, w: { MSFT: 22, NVDA: 18, AMZN: 15, 'VWRP.L': 15, JPM: 12, META: 10, CASH: 8 } };
  const monthlyData = P.saved([...Object.keys(growth.w), 'SPY'], 'monthly');
  const mRes = A.runBacktest({ ...growth, benchmark: 'SPY', rebalance: 'quarterly', frequency: 12, startDate: '2015-01-01', today: '2026-12-30' }, monthlyData);
  assert.equal(mRes.diagnostics.ipoConstrained, true);
  assert.equal(mRes.diagnostics.ipoConstrainedBy[0].symbol, 'VWRP.L');
  close(mRes.portfolio.parts.reduce((s, p) => s + p.totalGain, 0), mRes.portfolio.summary.gain, 1e-6, 'Packaged monthly Growth reconciles');

  for (const [name, , , weights] of P.models) {
    const dailyData = P.saved([...Object.keys(weights), 'SPY'], 'daily');
    const dRes = A.runBacktest({ name, amount: 10000, w: weights, benchmark: 'SPY', rebalance: 'monthly', frequency: 252, today: '2026-12-30' }, dailyData);
    assert.ok(Number.isFinite(dRes.portfolio.summary.endValue) && dRes.portfolio.summary.endValue > 0, name);
    close(dRes.portfolio.parts.reduce((s, p) => s + p.totalGain, 0), dRes.portfolio.summary.gain, 1e-5, name + ' contribution reconciliation');
  }
}

console.log('Passed all deterministic backtest, FX, pence, rebalancing, split, dividend, missing-date, IPO, stale, no-look-ahead, rolling, correlation, exposure and packaged-history tests.');
