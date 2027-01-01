/* Pure historical backtesting and analytics engine for SethiPortfolio.
 * Reuses PortfolioSeries assets, FX rules and validation.
 * Zero DOM dependencies, strictly causal (no look-ahead), no fabricated values.
 */
const PortfolioAnalytics = (P => {
  'use strict';

  const DAY_MS = 86400000;
  const YEAR_DAYS = 365.2425;

  // Factual issuer domicile / fund geographic focus for the fixed PortfolioSeries universe.
  // Funds do not look through to underlying constituents; this limitation is surfaced in the UI.
  const GEOGRAPHY = {
    'AZN.L': ['United Kingdom', 'United Kingdom', 'Equity', false],
    'ASML.AS': ['Netherlands', 'Europe (ex-UK)', 'Equity', false],
    TSM: ['Taiwan', 'Asia-Pacific', 'Equity', false],
    LIN: ['Ireland / UK', 'Europe (ex-UK)', 'Equity', false],
    'ISF.L': ['United Kingdom', 'United Kingdom', 'Broad ETF', true],
    'VUAG.L': ['United States', 'North America', 'Broad ETF', true],
    SPY: ['United States', 'North America', 'Broad ETF', true],
    QQQ: ['United States', 'North America', 'Broad ETF', true],
    'VWRP.L': ['Global (multi-region fund)', 'Global / Multi-region', 'Broad ETF', true],
    VT: ['Global (multi-region fund)', 'Global / Multi-region', 'Broad ETF', true],
    BND: ['United States', 'North America', 'Bond ETF', true],
    TLT: ['United States', 'North America', 'Bond ETF', true],
    GLD: ['Global (physical commodity)', 'Global / Multi-region', 'Commodity ETF', true],
    CASH: ['United Kingdom (GBP cash)', 'United Kingdom', 'Cash', false]
  };

  function assetMeta(ticker) {
    if (!Object.hasOwn(P.assets, ticker)) throw Error('Unsupported symbol: ' + ticker);
    const [name, rawCategory] = P.assets[ticker];
    const sector = P.sectors[rawCategory] || rawCategory;
    const currency = P.currency(ticker);
    if (Object.hasOwn(GEOGRAPHY, ticker)) {
      const [geography, region, assetType, isFund] = GEOGRAPHY[ticker];
      return { ticker, name, rawCategory, sector, currency, geography, region, assetType, isFund };
    }
    if (Object.hasOwn(P.sectors, ticker)) {
      return {
        ticker, name, rawCategory, sector, currency,
        geography: 'United States',
        region: 'North America',
        assetType: 'Sector ETF',
        isFund: true
      };
    }
    return {
      ticker, name, rawCategory, sector, currency,
      geography: 'United States',
      region: 'North America',
      assetType: 'Equity',
      isFund: false
    };
  }

  function isoToday(nowMs = Date.now()) {
    return new Date(nowMs).toISOString().slice(0, 10);
  }

  function parseIsoDay(value) {
    if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
    const ms = Date.parse(value + 'T00:00:00Z');
    if (!Number.isFinite(ms)) return null;
    return new Date(ms).toISOString().slice(0, 10) === value ? value : null;
  }

  function calendarDaysBetween(a, b) {
    return Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / DAY_MS);
  }

  function missedWeekdays(isoDay, todayIso) {
    if (!isoDay || !todayIso || isoDay >= todayIso) return 0;
    let cursor = Date.parse(isoDay + 'T00:00:00Z') + DAY_MS;
    const endMs = Date.parse(todayIso + 'T00:00:00Z');
    let count = 0;
    let steps = 0;
    while (cursor < endMs && steps < 366) {
      const dow = new Date(cursor).getUTCDay();
      if (dow !== 0 && dow !== 6) count++;
      cursor += DAY_MS;
      steps++;
    }
    return count;
  }

  function isStaleObservation(isoDay, frequency, todayIso) {
    if (!isoDay || !todayIso) return true;
    if (isoDay > todayIso) return true;
    const diff = calendarDaysBetween(isoDay, todayIso);
    if (frequency === 12) return diff > 35;
    return missedWeekdays(isoDay, todayIso) >= 3 || diff > 7;
  }

  function requiredSymbols(tickers) {
    const set = new Set();
    for (const t of tickers) {
      if (t === 'CASH') continue;
      if (!Object.hasOwn(P.assets, t) || t === 'founder') {
        throw Error('Unsupported holding: ' + t);
      }
      set.add(t);
      const fxPair = P.pair(t);
      if (fxPair) set.add(fxPair);
    }
    return [...set];
  }

  /**
   * Aligns shared trading dates across all required holdings, benchmark and FX pairs.
   * Strictly excludes partial/future bars (>= today), detects IPO start constraints,
   * cross-exchange holiday exclusions, missing-date gaps and stale series.
   */
  function alignWindow(data, tickers, options = {}) {
    const frequency = options.frequency === 12 ? 12 : 252;
    const today = parseIsoDay(options.today) || isoToday();
    const startDate = options.startDate ? parseIsoDay(options.startDate) : null;
    const endDate = options.endDate ? parseIsoDay(options.endDate) : null;
    if (options.startDate && !startDate) throw Error('Enter a valid start date (YYYY-MM-DD).');
    if (options.endDate && !endDate) throw Error('Enter a valid end date (YYYY-MM-DD).');
    if (startDate && endDate && startDate >= endDate) {
      throw Error('Start date must be earlier than end date.');
    }

    const req = requiredSymbols(tickers);
    const maxGapDays = options.maxGapDays ?? (frequency === 12 ? 35 : 5);

    if (!req.length) {
      // All-cash portfolio: still needs a date grid if benchmark or explicit dates exist.
      const fallback = Object.keys(data || {}).find(k => data[k] instanceof Map && data[k].size >= 2);
      if (!fallback) throw Error('No price calendar available for an all-cash backtest.');
      req.push(fallback);
    }

    const seriesMeta = {};
    const validMaps = {};
    for (const sym of req) {
      const m = data?.[sym];
      if (!(m instanceof Map) || m.size < 2) {
        const label = P.assets[sym]?.[0] || (sym.endsWith('=X') ? sym.slice(0, 3) + '/GBP FX' : sym);
        throw Error('Missing price history for ' + label + '.');
      }
      const clean = new Map();
      for (const [d, v] of m) {
        const day = parseIsoDay(d);
        if (!day || day >= today) continue; // Strictly no partial current-day or future bars.
        if (!Number.isFinite(v) || v <= 0) {
          throw Error('Invalid price observation for ' + sym + ' on ' + d + '.');
        }
        clean.set(day, v);
      }
      const sortedDates = [...clean.keys()].sort();
      if (sortedDates.length < 2) {
        throw Error('Insufficient historical prices for ' + sym + '.');
      }
      validMaps[sym] = clean;
      seriesMeta[sym] = {
        firstDate: sortedDates[0],
        lastDate: sortedDates[sortedDates.length - 1],
        count: sortedDates.length
      };
    }

    const earliestCommon = req.map(s => seriesMeta[s].firstDate).sort().at(-1);
    const latestCommon = req.map(s => seriesMeta[s].lastDate).sort()[0];
    const latestAny = req.map(s => seriesMeta[s].lastDate).sort().at(-1);

    if (earliestCommon >= latestCommon) {
      const late = req.filter(s => seriesMeta[s].firstDate === earliestCommon);
      throw Error('No overlapping history across these holdings. ' + late.join(', ') + ' begins on ' + earliestCommon + '.');
    }

    const allShared = [...validMaps[req[0]].keys()]
      .filter(d => req.every(s => validMaps[s].has(d)))
      .sort();

    if (allShared.length < 2) {
      throw Error('No shared closing dates across the selected holdings and exchange rates.');
    }

    const effectiveStart = startDate && startDate > earliestCommon ? startDate : earliestCommon;
    const effectiveEnd = endDate && endDate < latestCommon ? endDate : latestCommon;

    if (endDate && endDate <= earliestCommon) {
      const late = req.filter(s => seriesMeta[s].firstDate === earliestCommon);
      throw Error('The selected end date precedes available history for ' + late.join(', ') + ' (first available ' + earliestCommon + ').');
    }
    if (startDate && startDate >= latestCommon) {
      const earlyEnd = req.filter(s => seriesMeta[s].lastDate === latestCommon);
      throw Error('The selected start date is after the latest available close for ' + earlyEnd.join(', ') + ' (' + latestCommon + ').');
    }

    const days = allShared.filter(d => d >= effectiveStart && d <= effectiveEnd);
    if (days.length < 2) {
      throw Error('Too few shared dates in the selected window. Widen the date range or change holdings.');
    }

    // Count cross-exchange / missing dates within the actual simulated span [days[0], days.at(-1)].
    const unionDates = new Set();
    for (const sym of req) {
      for (const d of validMaps[sym].keys()) {
        if (d >= days[0] && d <= days[days.length - 1]) unionDates.add(d);
      }
    }
    const excludedHolidayCount = Math.max(0, unionDates.size - days.length);

    // Detect gaps exceeding tolerance.
    const gaps = [];
    let maxGapObserved = 0;
    for (let i = 1; i < days.length; i++) {
      const delta = calendarDaysBetween(days[i - 1], days[i]);
      if (delta > maxGapObserved) maxGapObserved = delta;
      if (delta > maxGapDays) {
        gaps.push({ from: days[i - 1], to: days[i], calendarDays: delta });
      }
    }

    const ipoConstrained = Boolean(startDate && startDate < earliestCommon);
    const ipoConstrainedBy = req
      .filter(s => seriesMeta[s].firstDate === earliestCommon)
      .map(s => ({ symbol: s, firstDate: seriesMeta[s].firstDate }));

    const endConstrained = Boolean(endDate && endDate > latestCommon);
    const endConstrainedBy = req
      .filter(s => seriesMeta[s].lastDate === latestCommon)
      .map(s => ({ symbol: s, lastDate: seriesMeta[s].lastDate }));

    const laggingTickers = req
      .filter(s => seriesMeta[s].lastDate < latestAny)
      .map(s => ({ symbol: s, lastDate: seriesMeta[s].lastDate }));

    const staleTickers = req
      .filter(s => isStaleObservation(seriesMeta[s].lastDate, frequency, today))
      .map(s => ({ symbol: s, lastDate: seriesMeta[s].lastDate }));

    const isStale = isStaleObservation(days[days.length - 1], frequency, today) || staleTickers.length > 0;

    return {
      days,
      cleanData: validMaps,
      requiredSymbols: req,
      diagnostics: {
        today,
        frequency,
        requestedStart: startDate,
        requestedEnd: endDate,
        earliestCommon,
        latestCommon,
        actualStart: days[0],
        actualEnd: days[days.length - 1],
        observationCount: days.length,
        excludedHolidayCount,
        maxGapDays,
        maxGapObserved,
        gaps,
        hasSignificantGaps: gaps.length > 0,
        ipoConstrained,
        ipoConstrainedBy,
        endConstrained,
        endConstrainedBy,
        laggingTickers,
        staleTickers,
        isStale,
        seriesMeta
      }
    };
  }

  function periodBucket(isoDay, mode) {
    const year = isoDay.slice(0, 4);
    const month = Number(isoDay.slice(5, 7));
    if (mode === 'monthly') return isoDay.slice(0, 7);
    if (mode === 'quarterly') return year + '-Q' + Math.ceil(month / 3);
    if (mode === 'annual') return year;
    return '';
  }

  /**
   * Strictly causal rebalance trigger using ONLY current and previous observation dates.
   * On monthly series, each bar is a month-end: rebalance at every month-end (monthly),
   * Mar/Jun/Sep/Dec (quarterly), or Dec (annual).
   * On daily series, rebalance on the first shared trading day of each new month/quarter/year.
   */
  function shouldRebalanceOn(date, prevDate, frequency, mode) {
    if (!mode || mode === 'none' || !prevDate) return false;
    if (frequency === 12) {
      const m = Number(date.slice(5, 7));
      if (mode === 'monthly') return true;
      if (mode === 'quarterly') return m === 3 || m === 6 || m === 9 || m === 12;
      if (mode === 'annual') return m === 12;
      return false;
    }
    return periodBucket(date, mode) !== periodBucket(prevDate, mode);
  }

  function drawdownStats(path, days) {
    let peak = path[0];
    let peakIndex = 0;
    let maxDD = 0;
    let maxPeakIndex = 0;
    let maxTroughIndex = 0;
    const series = new Array(path.length);

    for (let i = 0; i < path.length; i++) {
      const v = path[i];
      if (v >= peak) {
        peak = v;
        peakIndex = i;
        series[i] = 0;
      } else {
        const dd = v / peak - 1;
        series[i] = dd;
        if (dd < maxDD) {
          maxDD = dd;
          maxPeakIndex = peakIndex;
          maxTroughIndex = i;
        }
      }
    }

    let recoveryIndex = null;
    if (maxDD < 0) {
      const targetPeak = path[maxPeakIndex];
      for (let i = maxTroughIndex + 1; i < path.length; i++) {
        if (path[i] >= targetPeak - 1e-12) {
          recoveryIndex = i;
          break;
        }
      }
    }

    return {
      series,
      maxDrawdown: maxDD,
      peakDate: maxDD < 0 ? days[maxPeakIndex] : null,
      troughDate: maxDD < 0 ? days[maxTroughIndex] : null,
      recoveryDate: recoveryIndex !== null ? days[recoveryIndex] : null,
      peakToTroughDays: maxDD < 0 ? calendarDaysBetween(days[maxPeakIndex], days[maxTroughIndex]) : 0,
      recoveryDays: recoveryIndex !== null ? calendarDaysBetween(days[maxPeakIndex], days[recoveryIndex]) : null,
      currentDrawdown: series[series.length - 1]
    };
  }

  function sampleStats(arr) {
    const n = arr.length;
    if (n < 2) return { mean: n === 1 ? arr[0] : null, std: null, variance: null };
    let total = 0;
    for (let i = 0; i < n; i++) total += arr[i];
    const mean = total / n;
    let ss = 0;
    for (let i = 0; i < n; i++) {
      const diff = arr[i] - mean;
      ss += diff * diff;
    }
    const variance = ss / (n - 1);
    return { mean, variance, std: Math.sqrt(Math.max(0, variance)) };
  }

  function rollingMetrics(returns, days, frequency, window, riskFreeRate = 0, maxGapDays = null) {
    const gapLimit = maxGapDays ?? (frequency === 12 ? 35 : 5);
    const w = Math.floor(window);
    const assumptions = {
      frequency,
      window: w,
      riskFreeRate,
      stdDevBasis: 'Sample (N − 1)',
      annualisationFactor: frequency === 12 ? '√12 (monthly)' : '√252 (daily)',
      maxGapDays: gapLimit
    };

    if (!Number.isInteger(w) || w < 5 || returns.length < w) {
      return {
        dates: [],
        volatility: [],
        sharpe: [],
        validPoints: 0,
        insufficientReason: 'Requires at least ' + Math.max(5, w) + ' return observations for this rolling window (currently ' + returns.length + ').',
        assumptions
      };
    }

    // Pre-mark gap flags for each return step i (days[i] -> days[i + 1]).
    const stepHasGap = new Array(returns.length);
    for (let i = 0; i < returns.length; i++) {
      stepHasGap[i] = calendarDaysBetween(days[i], days[i + 1]) > gapLimit;
    }

    const outDates = [];
    const outVol = [];
    const outSharpe = [];
    let validPoints = 0;

    for (let end = w - 1; end < returns.length; end++) {
      const start = end - w + 1;
      let gapped = false;
      for (let k = start; k <= end; k++) {
        if (stepHasGap[k]) {
          gapped = true;
          break;
        }
      }
      outDates.push(days[end + 1]);
      if (gapped) {
        outVol.push(null);
        outSharpe.push(null);
        continue;
      }
      const slice = returns.slice(start, end + 1);
      const { mean, std } = sampleStats(slice);
      const annVol = std * Math.sqrt(frequency);
      const annMean = mean * frequency;
      const sharpe = annVol > 1e-9 ? (annMean - riskFreeRate) / annVol : null;
      outVol.push(annVol);
      outSharpe.push(sharpe);
      validPoints++;
    }

    return {
      dates: outDates,
      volatility: outVol,
      sharpe: outSharpe,
      validPoints,
      insufficientReason: validPoints === 0 ? 'Rolling metrics omitted because date gaps exceed ' + gapLimit + ' calendar days across the window.' : null,
      assumptions
    };
  }

  function summaryMetrics(path, returns, days, frequency, riskFreeRate, hasSignificantGaps, benchmarkReturns = null, benchmarkCagr = null) {
    const startVal = path[0];
    const endVal = path[path.length - 1];
    const totalReturn = endVal / startVal - 1;
    const years = calendarDaysBetween(days[0], days[days.length - 1]) / YEAR_DAYS;
    const cagr = years >= 0.98 && endVal > 0 ? (endVal / startVal) ** (1 / years) - 1 : null;
    const dd = drawdownStats(path, days);

    const sufficientDensity = frequency === 12 || returns.length >= years * 225;
    const riskValid = returns.length >= 20 && !hasSignificantGaps && sufficientDensity;
    const { mean, std } = sampleStats(returns);
    const annualVol = riskValid && std !== null ? std * Math.sqrt(frequency) : null;
    const sharpe = annualVol !== null && annualVol > 1e-9 ? (mean * frequency - riskFreeRate) / annualVol : null;

    let sortino = null;
    if (riskValid && annualVol !== null && annualVol > 1e-9) {
      const targetPerPeriod = riskFreeRate / frequency;
      let downSq = 0;
      for (let i = 0; i < returns.length; i++) {
        const shortfall = Math.min(0, returns[i] - targetPerPeriod);
        downSq += shortfall * shortfall;
      }
      const downDev = Math.sqrt(downSq / returns.length) * Math.sqrt(frequency);
      if (downDev > 1e-9) sortino = (mean * frequency - riskFreeRate) / downDev;
    }

    const calmar = cagr !== null && dd.maxDrawdown < -1e-9 ? cagr / Math.abs(dd.maxDrawdown) : null;

    let bestPeriod = null;
    let worstPeriod = null;
    let positives = 0;
    for (let i = 0; i < returns.length; i++) {
      const r = returns[i];
      if (r > 0) positives++;
      if (!bestPeriod || r > bestPeriod.return) bestPeriod = { date: days[i + 1], return: r };
      if (!worstPeriod || r < worstPeriod.return) worstPeriod = { date: days[i + 1], return: r };
    }

    let relative = null;
    if (Array.isArray(benchmarkReturns) && benchmarkReturns.length === returns.length && returns.length >= 1) {
      const benchTotal = benchmarkReturns.reduce((acc, r) => acc * (1 + r), 1) - 1;
      let beta = null;
      let trackingError = null;
      let infoRatio = null;
      if (returns.length >= 2 && riskValid) {
        const excessSeries = returns.map((r, i) => r - benchmarkReturns[i]);
        const bStats = sampleStats(benchmarkReturns);
        const exStats = sampleStats(excessSeries);
        let cov = 0;
        for (let i = 0; i < returns.length; i++) {
          cov += (returns[i] - mean) * (benchmarkReturns[i] - bStats.mean);
        }
        cov /= (returns.length - 1);
        beta = bStats.variance > 1e-12 ? cov / bStats.variance : null;
        trackingError = exStats.std !== null ? exStats.std * Math.sqrt(frequency) : null;
        infoRatio = trackingError !== null && trackingError > 1e-9 ? (exStats.mean * frequency) / trackingError : null;
      }
      relative = {
        excessReturn: totalReturn - benchTotal,
        excessCagr: cagr !== null && benchmarkCagr !== null ? cagr - benchmarkCagr : null,
        beta,
        trackingError,
        informationRatio: infoRatio
      };
    }

    return {
      startValue: startVal,
      endValue: endVal,
      gain: endVal - startVal,
      totalReturn,
      years,
      cagr,
      annualVol,
      sharpe,
      sortino,
      calmar,
      maxDrawdown: dd.maxDrawdown,
      drawdown: dd,
      bestPeriod,
      worstPeriod,
      positivePeriodsPct: returns.length ? (positives / returns.length) * 100 : null,
      riskValid,
      riskOmittedReason: riskValid ? null : (hasSignificantGaps
        ? 'Omitted due to date gaps in the selected window.'
        : returns.length < 20
          ? 'Requires at least 20 return observations (currently ' + returns.length + ').'
          : 'Insufficient trading-day density for reliable annualised volatility.'),
      relative
    };
  }

  function simulatePortfolio(book, cleanData, days, options = {}) {
    const frequency = options.frequency === 12 ? 12 : 252;
    const rebalance = ['none', 'monthly', 'quarterly', 'annual'].includes(options.rebalance) ? options.rebalance : 'none';
    const priceBasis = options.priceBasis === 'unadjusted' ? 'unadjusted' : 'adjusted';
    const splits = options.splits || null;
    const dividends = options.dividends || null;
    const reinvestDividends = Boolean(options.reinvestDividends);

    const tickers = Object.keys(book.w);
    const targetWeight = Object.fromEntries(tickers.map(t => [t, book.w[t] / 100]));

    const gbpPrice = (t, d) => {
      if (t === 'CASH') return { local: 1, fx: 1, gbp: 1 };
      const local = cleanData[t].get(d);
      const fxSym = P.pair(t);
      const fxRate = fxSym ? cleanData[fxSym].get(d) : 1;
      return { local, fx: fxRate, gbp: local * fxRate };
    };

    const units = {};
    const accum = {};
    const holdingPaths = {};
    for (const t of tickers) {
      const startVal = book.amount * targetWeight[t];
      const p0 = gbpPrice(t, days[0]);
      units[t] = startVal / p0.gbp;
      accum[t] = {
        ticker: t,
        targetWeightPct: book.w[t],
        startValue: startVal,
        localGain: 0,
        fxGain: 0,
        dividendGain: 0,
        totalGain: 0,
        splitsApplied: 0,
        dividendEvents: 0
      };
      holdingPaths[t] = [startVal];
    }

    let dividendCashPool = 0; // Used only when priceBasis === 'unadjusted' && !reinvestDividends && CASH not in book.w
    const hasCashBucket = Object.hasOwn(book.w, 'CASH');
    const dividendEventsLog = [];
    const dividendsByYear = {};
    let dividendDoubleCountPrevented = false;
    let splitDoubleAdjustPrevented = false;

    const path = [book.amount];
    const returns = [];
    const rebalances = [];
    let totalOneWayTurnover = 0;

    // Check if splits or dividends were supplied alongside adjusted closes.
    if (priceBasis === 'adjusted') {
      if (dividends && Object.values(dividends).some(m => m instanceof Map && m.size > 0)) {
        dividendDoubleCountPrevented = true;
      }
      if (splits && Object.values(splits).some(m => m instanceof Map && m.size > 0)) {
        splitDoubleAdjustPrevented = true;
      }
    }

    for (let i = 1; i < days.length; i++) {
      const prevD = days[i - 1];
      const currD = days[i];

      // 1. Causal rebalancing at close of prevD before evolving prevD -> currD.
      if (i >= 2 && shouldRebalanceOn(prevD, days[i - 2], frequency, rebalance)) {
        const preTotal = path[i - 1];
        let absWeightShift = 0;
        for (const t of tickers) {
          const pPrev = gbpPrice(t, prevD);
          const preVal = units[t] * pPrev.gbp;
          const postVal = preTotal * targetWeight[t];
          absWeightShift += Math.abs(postVal - preVal) / preTotal;
          units[t] = postVal / pPrev.gbp;
        }
        if (dividendCashPool > 0) {
          absWeightShift += dividendCashPool / preTotal;
          dividendCashPool = 0;
        }
        const oneWay = absWeightShift / 2;
        totalOneWayTurnover += oneWay;
        rebalances.push({ date: prevD, portfolioValue: preTotal, oneWayTurnover: oneWay });
      }

      // 2. Apply corporate actions & evolve prevD -> currD.
      let totalVal = dividendCashPool;
      for (const t of tickers) {
        const pPrev = gbpPrice(t, prevD);
        const pCurr = gbpPrice(t, currD);
        const prevVal = units[t] * pPrev.gbp;

        // Splits: apply ONLY when prices are unadjusted.
        let splitFactor = 1;
        if (priceBasis === 'unadjusted' && t !== 'CASH' && splits?.[t] instanceof Map) {
          for (const [sDate, ratio] of splits[t]) {
            if (sDate > prevD && sDate <= currD && Number.isFinite(ratio) && ratio > 0) {
              splitFactor *= ratio;
              accum[t].splitsApplied++;
            }
          }
          if (splitFactor !== 1) units[t] *= splitFactor;
        }

        const localReturn = t === 'CASH' ? 0 : (splitFactor * pCurr.local) / pPrev.local - 1;
        const fxReturn = t === 'CASH' ? 0 : pCurr.fx / pPrev.fx - 1;
        const localEffect = prevVal * localReturn;
        const fxEffect = prevVal * (1 + localReturn) * fxReturn;

        accum[t].localGain += localEffect;
        accum[t].fxGain += fxEffect;

        // Dividends: credit ONLY when priceBasis === 'unadjusted'.
        let divGbp = 0;
        if (priceBasis === 'unadjusted' && t !== 'CASH' && dividends?.[t] instanceof Map) {
          for (const [exDate, perShare] of dividends[t]) {
            if (exDate > prevD && exDate <= currD && Number.isFinite(perShare) && perShare > 0) {
              const cash = units[t] * perShare * pCurr.fx;
              divGbp += cash;
              accum[t].dividendEvents++;
              const yr = exDate.slice(0, 4);
              dividendsByYear[yr] = (dividendsByYear[yr] || 0) + cash;
              dividendEventsLog.push({ date: exDate, ticker: t, perShare, fx: pCurr.fx, amountGbp: cash });
            }
          }
        }

        let currVal = units[t] * pCurr.gbp;
        if (divGbp > 0) {
          accum[t].dividendGain += divGbp;
          if (reinvestDividends) {
            units[t] += divGbp / pCurr.gbp;
            currVal += divGbp;
          } else if (hasCashBucket) {
            units.CASH += divGbp;
          } else {
            dividendCashPool += divGbp;
            totalVal += divGbp;
          }
        }

        accum[t].totalGain += localEffect + fxEffect + divGbp;
        holdingPaths[t].push(currVal);
        totalVal += currVal;
      }

      // If dividends were credited to an existing CASH bucket on this step, reflect them in totalVal & CASH path.
      if (hasCashBucket && priceBasis === 'unadjusted' && !reinvestDividends) {
        const cashVal = units.CASH;
        const prevRecorded = holdingPaths.CASH[holdingPaths.CASH.length - 1];
        if (cashVal !== prevRecorded) {
          totalVal += cashVal - prevRecorded;
          holdingPaths.CASH[holdingPaths.CASH.length - 1] = cashVal;
        }
      }

      if (!Number.isFinite(totalVal) || totalVal <= 0) {
        throw Error('Simulation encountered a non-positive valuation on ' + currD + '.');
      }
      returns.push(totalVal / path[i - 1] - 1);
      path.push(totalVal);
    }

    const endTotal = path[path.length - 1];
    const parts = tickers.map(t => {
      const pFirst = gbpPrice(t, days[0]);
      const pLast = gbpPrice(t, days[days.length - 1]);
      // Standalone GBP return (split-adjusted if unadjusted splits were applied)
      let splitTotal = 1;
      if (priceBasis === 'unadjusted' && t !== 'CASH' && splits?.[t] instanceof Map) {
        for (const [sDate, ratio] of splits[t]) {
          if (sDate > days[0] && sDate <= days[days.length - 1] && Number.isFinite(ratio) && ratio > 0) {
            splitTotal *= ratio;
          }
        }
      }
      const standaloneReturn = t === 'CASH' ? 0 : (splitTotal * pLast.gbp) / pFirst.gbp - 1;
      const endValue = holdingPaths[t][holdingPaths[t].length - 1];
      const endWeightPct = (endValue / endTotal) * 100;
      const a = accum[t];
      return {
        ...a,
        meta: assetMeta(t),
        endValue,
        endWeightPct,
        weightDriftPp: endWeightPct - a.targetWeightPct,
        contributionPct: (a.totalGain / book.amount) * 100,
        standaloneReturn,
        path: holdingPaths[t]
      };
    });

    const totalDividendsGbp = Object.values(dividendsByYear).reduce((a, b) => a + b, 0);

    return {
      name: book.name,
      amount: book.amount,
      rebalance,
      priceBasis,
      path,
      returns,
      parts,
      rebalances,
      rebalanceCount: rebalances.length,
      totalOneWayTurnover,
      dividendCashPool,
      historicalDividends: {
        supported: priceBasis === 'unadjusted' && dividendEventsLog.length > 0,
        priceBasis,
        reinvested: reinvestDividends,
        totalGbp: totalDividendsGbp,
        byYear: dividendsByYear,
        events: dividendEventsLog,
        doubleCountPrevented: dividendDoubleCountPrevented
      },
      splitDoubleAdjustPrevented
    };
  }

  function correlationMatrix(tickers, cleanData, days, options = {}) {
    const excludedCash = tickers.includes('CASH');
    const unique = [...new Set(tickers.filter(t => t !== 'CASH'))];
    const minObs = options.minObservations ?? 10;

    if (unique.length < 2) {
      return {
        tickers: unique,
        matrix: [],
        observationCount: Math.max(0, days.length - 1),
        averagePairwise: null,
        excludedCash,
        insufficientReason: 'Add at least two invested holdings to compute pairwise correlations.'
      };
    }

    const nRet = days.length - 1;
    if (nRet < minObs) {
      return {
        tickers: unique,
        matrix: [],
        observationCount: nRet,
        averagePairwise: null,
        excludedCash,
        insufficientReason: 'Requires at least ' + minObs + ' shared return periods for correlation (currently ' + nRet + ').'
      };
    }

    const gbpReturns = {};
    const stats = {};
    for (const t of unique) {
      const fxSym = P.pair(t);
      const arr = new Array(nRet);
      for (let i = 1; i < days.length; i++) {
        const p0 = cleanData[t].get(days[i - 1]) * (fxSym ? cleanData[fxSym].get(days[i - 1]) : 1);
        const p1 = cleanData[t].get(days[i]) * (fxSym ? cleanData[fxSym].get(days[i]) : 1);
        arr[i - 1] = p1 / p0 - 1;
      }
      gbpReturns[t] = arr;
      stats[t] = sampleStats(arr);
    }

    const matrix = unique.map((ti, i) => unique.map((tj, j) => {
      const si = stats[ti];
      const sj = stats[tj];
      if (!si.std || si.std < 1e-12 || !sj.std || sj.std < 1e-12) return null;
      if (i === j) return 1;
      let cov = 0;
      const ri = gbpReturns[ti];
      const rj = gbpReturns[tj];
      for (let k = 0; k < nRet; k++) {
        cov += (ri[k] - si.mean) * (rj[k] - sj.mean);
      }
      cov /= (nRet - 1);
      const corr = cov / (si.std * sj.std);
      return Math.max(-1, Math.min(1, corr));
    }));

    // Average off-diagonal correlation across portfolio holdings (excluding optional benchmark suffix if passed).
    const coreCount = options.coreCount ?? unique.length;
    let sumCorr = 0;
    let pairCount = 0;
    for (let i = 0; i < coreCount; i++) {
      for (let j = i + 1; j < coreCount; j++) {
        if (matrix[i][j] !== null) {
          sumCorr += matrix[i][j];
          pairCount++;
        }
      }
    }

    return {
      tickers: unique,
      matrix,
      observationCount: nRet,
      lowSample: nRet < 20,
      averagePairwise: pairCount > 0 ? sumCorr / pairCount : null,
      excludedCash,
      insufficientReason: null
    };
  }

  function computeExposures(startWeights, endWeights = null) {
    const computeSlice = weights => {
      const entries = Object.entries(weights).filter(([, w]) => Number.isFinite(w) && w > 0);
      const total = P.sum(entries.map(([, w]) => w)) || 100;
      const norm = entries.map(([t, w]) => [t, (w / total) * 100]);
      const investedEntries = norm.filter(([t]) => t !== 'CASH').sort((a, b) => b[1] - a[1]);
      const cashPct = norm.find(([t]) => t === 'CASH')?.[1] || 0;
      const investedPct = P.sum(investedEntries.map(([, w]) => w));

      const groupBy = (list, baseTotal, keyFn) => {
        const map = new Map();
        for (const [t, w] of list) {
          const k = keyFn(t);
          map.set(k, (map.get(k) || 0) + (baseTotal > 0 ? (w / baseTotal) * 100 : 0));
        }
        return [...map.entries()]
          .map(([label, pct]) => ({ label, pct }))
          .sort((a, b) => b.pct - a.pct);
      };

      const sectors = groupBy(investedEntries, investedPct, t => assetMeta(t).sector);
      const geographies = groupBy(investedEntries, investedPct, t => assetMeta(t).geography);
      const regions = groupBy(investedEntries, investedPct, t => assetMeta(t).region);
      const currencies = groupBy(norm, 100, t => assetMeta(t).currency);

      const fundPctOfInvested = investedPct > 0
        ? (P.sum(investedEntries.filter(([t]) => assetMeta(t).isFund).map(([, w]) => w)) / investedPct) * 100
        : 0;
      const directPctOfInvested = Math.max(0, 100 - fundPctOfInvested);

      const investedShares = investedEntries.map(([, w]) => (investedPct > 0 ? w / investedPct : 0));
      const hhi = P.sum(investedShares.map(s => s * s));
      const effectiveHoldings = hhi > 0 ? 1 / hhi : 0;

      const top1Pct = investedEntries[0]?.[1] || 0;
      const top3Pct = P.sum(investedEntries.slice(0, 3).map(([, w]) => w));
      const top5Pct = P.sum(investedEntries.slice(0, 5).map(([, w]) => w));

      const flags = [];
      if (investedEntries[0] && investedEntries[0][1] >= 25) {
        flags.push('Largest holding (' + investedEntries[0][0] + ') is ' + investedEntries[0][1].toFixed(1) + '% of total portfolio.');
      }
      if (investedEntries.length >= 3 && top3Pct >= 60) {
        flags.push('Top 3 holdings account for ' + top3Pct.toFixed(1) + '% of total portfolio.');
      }
      if (sectors[0] && sectors[0].pct >= 40 && sectors[0].label !== 'Broad market') {
        flags.push('Largest sector (' + sectors[0].label + ') is ' + sectors[0].pct.toFixed(1) + '% of invested capital.');
      }
      if (fundPctOfInvested > 0) {
        flags.push(fundPctOfInvested.toFixed(1) + '% of invested capital is in ETFs/funds shown by fund category without constituent look-through.');
      }

      return {
        holdingCount: investedEntries.length,
        investedPct,
        cashPct,
        directPctOfInvested,
        fundPctOfInvested,
        sectors,
        geographies,
        regions,
        currencies,
        concentration: {
          top1Ticker: investedEntries[0]?.[0] || null,
          top1Pct,
          top3Pct,
          top5Pct,
          hhi,
          effectiveHoldings
        },
        flags
      };
    };

    const start = computeSlice(startWeights);
    const end = endWeights ? computeSlice(endWeights) : null;
    let maxDrift = null;
    if (endWeights) {
      for (const t of new Set([...Object.keys(startWeights), ...Object.keys(endWeights)])) {
        const d = (endWeights[t] || 0) - (startWeights[t] || 0);
        if (!maxDrift || Math.abs(d) > Math.abs(maxDrift.driftPp)) {
          maxDrift = { ticker: t, driftPp: d };
        }
      }
    }
    return { start, end, maxDrift };
  }

  /**
   * Parses SethiStock trailing dividend yield strings (e.g. "0.72%", "2.5", 0.025) strictly.
   * Returns decimal yield (e.g. 0.0072 for 0.72%) or null if unavailable/invalid. Never fabricates.
   */
  function parseDividendYield(raw) {
    if (raw === null || raw === undefined || raw === '' || raw === 'N/A' || raw === '--' || raw === '—') {
      return null;
    }
    if (typeof raw === 'number') {
      if (!Number.isFinite(raw) || raw < 0 || raw > 1) return null;
      return raw;
    }
    if (typeof raw === 'string') {
      const cleaned = raw.trim();
      const hasPct = cleaned.endsWith('%');
      const num = Number(hasPct ? cleaned.slice(0, -1).trim() : cleaned);
      if (!Number.isFinite(num) || num < 0) return null;
      const dec = hasPct ? num / 100 : (num > 1 ? num / 100 : num);
      return dec <= 1 ? dec : null;
    }
    return null;
  }

  /**
   * Computes indicative current annual dividend income from verified trailing yields.
   * Strictly separated from historical adjusted-close returns to avoid double counting.
   */
  function computeIndicativeDividends(weights, portfolioValue, yieldByTicker = {}) {
    const entries = Object.entries(weights).filter(([t, w]) => t !== 'CASH' && Number.isFinite(w) && w > 0);
    const investedPct = P.sum(entries.map(([, w]) => w));
    let coveredWeightPct = 0;
    let coveredCount = 0;
    let totalAnnualIncomeGbp = 0;

    const rows = entries.map(([ticker, weightPct]) => {
      const entry = yieldByTicker?.[ticker];
      const rawYield = entry && typeof entry === 'object' ? entry.yield : entry;
      const yieldDec = parseDividendYield(rawYield);
      const exDividend = entry && typeof entry === 'object' && typeof entry.exDividend === 'string' && !['', 'N/A', '--'].includes(entry.exDividend.trim())
        ? entry.exDividend.trim() : null;
      const allocationGbp = (portfolioValue * weightPct) / 100;
      const annualIncomeGbp = yieldDec !== null ? allocationGbp * yieldDec : null;
      if (yieldDec !== null) {
        coveredWeightPct += weightPct;
        coveredCount++;
        totalAnnualIncomeGbp += annualIncomeGbp;
      }
      return {
        ticker,
        name: P.assets[ticker]?.[0] || ticker,
        weightPct,
        allocationGbp,
        yieldDecimal: yieldDec,
        yieldPct: yieldDec !== null ? yieldDec * 100 : null,
        annualIncomeGbp,
        exDividend,
        status: yieldDec !== null ? 'supported' : 'unavailable'
      };
    });

    const coveredInvestedSharePct = investedPct > 0 ? (coveredWeightPct / investedPct) * 100 : 0;
    const weightedYieldOnCoveredPct = coveredWeightPct > 0
      ? (totalAnnualIncomeGbp / ((portfolioValue * coveredWeightPct) / 100)) * 100
      : null;
    const weightedYieldOnPortfolioPct = coveredCount > 0 && portfolioValue > 0
      ? (totalAnnualIncomeGbp / portfolioValue) * 100
      : null;

    return {
      portfolioValue,
      coveredCount,
      totalInvestedCount: entries.length,
      coveredWeightPct,
      coveredInvestedSharePct,
      fullCoverage: entries.length > 0 && coveredCount === entries.length,
      estimatedAnnualIncomeGbp: coveredCount > 0 ? totalAnnualIncomeGbp : null,
      weightedYieldOnCoveredPct,
      weightedYieldOnPortfolioPct,
      rows,
      doubleCountNote: 'Historical backtest returns use adjusted closing prices that already include reinvested dividends. Trailing dividend yield is an indicative current snapshot and is never added on top of historical returns.'
    };
  }

  /**
   * Master entry point: validates inputs, aligns common dates, runs the portfolio simulation
   * (plus optional buy-and-hold baseline when rebalancing is active, and optional benchmark),
   * and computes drawdown, rolling volatility/Sharpe, correlations and exposures.
   */
  function runBacktest(config, data, options = {}) {
    if (!config || typeof config !== 'object') throw Error('Missing backtest configuration.');
    const book = {
      name: String(config.name || 'Custom backtest').trim().slice(0, 40) || 'Custom backtest',
      amount: Number(config.amount ?? 10000),
      w: config.w
    };
    if (!P.valid(book)) {
      throw Error('Check the starting amount (£1–£100m) and ensure supported weights total 100%.');
    }

    const frequency = config.frequency === 12 ? 12 : 252;
    const rebalance = ['none', 'monthly', 'quarterly', 'annual'].includes(config.rebalance) ? config.rebalance : 'none';
    const riskFreeRate = Number.isFinite(config.riskFreeRate) ? config.riskFreeRate : 0;
    if (riskFreeRate < -0.05 || riskFreeRate > 0.25) {
      throw Error('Risk-free rate assumption must be between −5% and +25%.');
    }

    let benchmarkBook = null;
    if (config.benchmark) {
      if (typeof config.benchmark === 'string') {
        if (!P.permitted(config.benchmark) || config.benchmark === 'CASH') {
          throw Error('Unsupported benchmark: ' + config.benchmark);
        }
        benchmarkBook = { name: P.assets[config.benchmark][0], amount: book.amount, w: { [config.benchmark]: 100 }, ticker: config.benchmark };
      } else if (typeof config.benchmark === 'object' && P.valid({ ...config.benchmark, amount: book.amount })) {
        benchmarkBook = { name: config.benchmark.name, amount: book.amount, w: config.benchmark.w, ticker: null };
      } else {
        throw Error('Invalid benchmark configuration.');
      }
    }

    const portfolioTickers = Object.keys(book.w);
    const benchmarkTickers = benchmarkBook ? Object.keys(benchmarkBook.w) : [];
    const allTickers = [...new Set([...portfolioTickers, ...benchmarkTickers])];

    const aligned = alignWindow(data, allTickers, {
      startDate: config.startDate || null,
      endDate: config.endDate || null,
      frequency,
      today: options.today || config.today || null,
      maxGapDays: config.maxGapDays
    });

    const { days, cleanData, diagnostics } = aligned;

    const sim = simulatePortfolio(book, cleanData, days, {
      frequency,
      rebalance,
      priceBasis: config.priceBasis || 'adjusted',
      splits: config.splits || null,
      dividends: config.dividends || null,
      reinvestDividends: Boolean(config.reinvestDividends)
    });

    // When rebalancing is enabled, also compute buy-and-hold baseline on the exact same dates to quantify rebalance impact.
    const buyHold = rebalance !== 'none'
      ? simulatePortfolio({ ...book, name: book.name + ' (Buy & hold)' }, cleanData, days, {
          frequency,
          rebalance: 'none',
          priceBasis: config.priceBasis || 'adjusted',
          splits: config.splits || null,
          dividends: config.dividends || null,
          reinvestDividends: Boolean(config.reinvestDividends)
        })
      : null;

    const benchmarkSim = benchmarkBook
      ? simulatePortfolio(benchmarkBook, cleanData, days, {
          frequency,
          rebalance: 'none',
          priceBasis: config.priceBasis || 'adjusted',
          splits: config.splits || null,
          dividends: config.dividends || null,
          reinvestDividends: Boolean(config.reinvestDividends)
        })
      : null;

    const benchmarkSummary = benchmarkSim
      ? summaryMetrics(benchmarkSim.path, benchmarkSim.returns, days, frequency, riskFreeRate, diagnostics.hasSignificantGaps)
      : null;

    const portfolioSummary = summaryMetrics(
      sim.path,
      sim.returns,
      days,
      frequency,
      riskFreeRate,
      diagnostics.hasSignificantGaps,
      benchmarkSim ? benchmarkSim.returns : null,
      benchmarkSummary ? benchmarkSummary.cagr : null
    );

    const buyHoldSummary = buyHold
      ? summaryMetrics(buyHold.path, buyHold.returns, days, frequency, riskFreeRate, diagnostics.hasSignificantGaps)
      : null;

    const defaultWindow = frequency === 12
      ? (sim.returns.length >= 24 ? 12 : 6)
      : (sim.returns.length >= 63 ? 63 : 21);
    const chosenWindow = Number.isInteger(config.rollingWindow) && config.rollingWindow >= 5
      ? config.rollingWindow
      : defaultWindow;

    const rolling = rollingMetrics(sim.returns, days, frequency, chosenWindow, riskFreeRate, diagnostics.maxGapDays);
    const benchmarkRolling = benchmarkSim
      ? rollingMetrics(benchmarkSim.returns, days, frequency, chosenWindow, riskFreeRate, diagnostics.maxGapDays)
      : null;

    const corrTickers = portfolioTickers.filter(t => t !== 'CASH');
    const coreCount = corrTickers.length;
    if (benchmarkBook?.ticker && !corrTickers.includes(benchmarkBook.ticker)) {
      corrTickers.push(benchmarkBook.ticker);
    }
    const correlation = correlationMatrix(
      portfolioTickers.includes('CASH') ? [...corrTickers, 'CASH'] : corrTickers,
      cleanData,
      days,
      { coreCount }
    );

    const endWeights = Object.fromEntries(sim.parts.map(p => [p.ticker, p.endWeightPct]));
    const exposures = computeExposures(book.w, endWeights);

    return {
      hypothetical: true,
      config: {
        name: book.name,
        amount: book.amount,
        w: book.w,
        rebalance,
        frequency,
        riskFreeRate,
        rollingWindow: chosenWindow,
        benchmark: benchmarkBook ? benchmarkBook.name : null,
        benchmarkTicker: benchmarkBook?.ticker || null,
        priceBasis: sim.priceBasis
      },
      days,
      diagnostics,
      portfolio: {
        ...sim,
        summary: portfolioSummary,
        rolling
      },
      buyHold: buyHold ? { ...buyHold, summary: buyHoldSummary } : null,
      benchmark: benchmarkSim ? { ...benchmarkSim, summary: benchmarkSummary, rolling: benchmarkRolling } : null,
      correlation,
      exposures,
      assumptions: {
        currency: 'GBP',
        priceBasis: sim.priceBasis === 'adjusted'
          ? 'Provider-adjusted closes (splits and reinvested dividends included; no extra dividends added).'
          : 'Unadjusted closes with explicit split and cash dividend handling.',
        rebalancing: rebalance === 'none'
          ? 'Buy and hold — starting fractional units held without rebalancing.'
          : rebalance[0].toUpperCase() + rebalance.slice(1) + ' rebalancing at closing prices using only information known on that date (zero look-ahead).',
        costsAndTax: 'Zero trading commissions, stamp duty, bid-ask spread, platform fees or taxes. Cash earns 0% interest.',
        riskMetrics: 'Sample standard deviation (N − 1), annualised by ' + (frequency === 12 ? '√12' : '√252') + ', risk-free rate ' + (riskFreeRate * 100).toFixed(2) + '% p.a.',
        lookAhead: 'Strictly causal: partial/current-day bars excluded, no pre-IPO backfilling, no future-price interpolation.'
      }
    };
  }

  return {
    assetMeta,
    alignWindow,
    shouldRebalanceOn,
    drawdownStats,
    rollingMetrics,
    correlationMatrix,
    computeExposures,
    parseDividendYield,
    computeIndicativeDividends,
    runBacktest
  };
})(typeof module === 'object' && module.exports ? require('./portfolio-series.js') : PortfolioSeries);

if (typeof module === 'object' && module.exports) module.exports = PortfolioAnalytics;
