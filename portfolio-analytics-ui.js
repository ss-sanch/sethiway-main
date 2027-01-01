/* Interactive Backtest & Analytics view for SethiPortfolio (#backtest).
 * Strictly hypothetical: never mutates saved virtual portfolios or writes to account storage.
 */
const PortfolioAnalyticsUI = (() => {
  'use strict';

  const P = PortfolioSeries;
  const A = PortfolioAnalytics;
  const API_STOCK = 'https://sethistock-api.onrender.com/api/stock/';

  const esc = s => String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
  const money = (v, d = 2) => v == null || !Number.isFinite(v)
    ? '—'
    : v.toLocaleString('en-GB', { style: 'currency', currency: 'GBP', minimumFractionDigits: d, maximumFractionDigits: d });
  const sign = v => (v > 0 ? '+' : v < 0 ? '−' : '');
  const signedMoney = (v, d = 2) => (v == null || !Number.isFinite(v) ? '—' : sign(v) + money(Math.abs(v), d));
  const pct = (v, d = 2) => (v == null || !Number.isFinite(v) ? '—' : sign(v) + (Math.abs(v) * 100).toFixed(d) + '%');
  const plainPct = (v, d = 1) => (v == null || !Number.isFinite(v) ? '—' : v.toFixed(d) + '%');
  const pp = (v, d = 2) => (v == null || !Number.isFinite(v) ? '—' : sign(v) + Math.abs(v).toFixed(d) + ' pp');
  const tone = v => (v == null || !Number.isFinite(v) || Math.abs(v) < 1e-9 ? '' : v > 0 ? 'up' : 'down');
  const fmtDay = d => (!d ? '—' : new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }));
  const fmtAxis = (d, longSpan) => new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', {
    timeZone: 'UTC',
    ...(longSpan ? { month: 'short', year: '2-digit' } : { day: 'numeric', month: 'short' })
  });
  const isoToday = () => new Date().toISOString().slice(0, 10);

  const BENCH_PRESETS = [
    ['SPY', 'S&P 500 (SPY)'],
    ['VWRP.L', 'FTSE All-World (VWRP.L)'],
    ['ISF.L', 'FTSE 100 (ISF.L)'],
    ['QQQ', 'Nasdaq-100 (QQQ)'],
    ['VT', 'Total world (VT)'],
    ['VUAG.L', 'S&P 500 GBP (VUAG.L)'],
    ['', 'No benchmark']
  ];

  let state = null;
  let dividendCache = new Map();
  let activeCleanup = null;

  function defaultState(ctx) {
    const base = ctx.active();
    return {
      sourceKey: ctx.shelf.list.length ? 'p:' + ctx.shelf.index : 'sample',
      sourceName: base.name,
      customised: false,
      amount: 10000,
      rows: Object.entries(base.w)
        .filter(([t]) => t !== 'CASH')
        .map(([t, v]) => ({ t, v: Number(v.toFixed(4)) })),
      preset: '5Y',
      startDate: '',
      endDate: '',
      freqMode: 'auto', // 'auto' | 'daily' | 'monthly'
      benchmark: 'SPY',
      rebalance: 'none',
      riskFreePct: 0,
      rollingWindow: 12,
      growthUnit: '£',
      rollingTab: 'vol', // 'vol' | 'sharpe'
      expBasis: 'start', // 'start' | 'end'
      contribSort: 'totalGain',
      contribDir: -1,
      dividendStatus: 'idle', // 'idle' | 'loading' | 'loaded' | 'error'
      dividendError: ''
    };
  }

  function cloneWeightsFromRows(rows) {
    const w = {};
    let total = 0;
    for (const r of rows) {
      const val = Number(r.v);
      if (!P.permitted(r.t) || r.t === 'CASH') return { error: 'Unsupported holding in scratchpad.' };
      if (!Number.isFinite(val) || val <= 0) return { error: 'Enter a positive percentage weight for ' + r.t + ' or remove it.' };
      w[r.t] = (w[r.t] || 0) + val;
      total += val;
    }
    if (total > 100 + 1e-6) return { error: 'Weights total ' + total.toFixed(2) + '%. Reduce holdings so the total is at most 100%.' };
    const cash = Math.max(0, 100 - total);
    if (cash > 1e-6) w.CASH = cash;
    if (!Object.keys(w).length) w.CASH = 100;
    // Normalise tiny floating rounding residual so PortfolioSeries.valid passes strictly.
    const sumW = P.sum(Object.values(w));
    if (Math.abs(sumW - 100) > 1e-10) {
      const firstKey = Object.keys(w)[0];
      w[firstKey] += 100 - sumW;
    }
    return { w, cashPct: cash };
  }

  function resolveSource(key, ctx) {
    if (key === 'sample') return ctx.sample;
    if (key.startsWith('p:')) return ctx.shelf.list[Number(key.slice(2))] || ctx.active();
    if (key.startsWith('m:')) {
      const m = P.models[Number(key.slice(2))];
      return m ? { name: m[0], amount: 10000, w: m[3] } : ctx.active();
    }
    return ctx.active();
  }

  function resolveBenchmark(key, ctx) {
    if (!key) return null;
    if (key.startsWith('p:')) {
      const p = ctx.shelf.list[Number(key.slice(2))];
      return p ? { name: p.name, w: p.w } : null;
    }
    if (key.startsWith('m:')) {
      const m = P.models[Number(key.slice(2))];
      return m ? { name: m[0], w: m[3] } : null;
    }
    return P.permitted(key) && key !== 'CASH' ? key : null;
  }

  function useMonthlyFeed() {
    if (state.freqMode === 'daily') return false;
    if (state.freqMode === 'monthly') return true;
    if (state.preset && ['3Y', '5Y', '10Y', 'Max'].includes(state.preset)) return true;
    if (state.startDate) {
      const endMs = state.endDate ? Date.parse(state.endDate + 'T00:00:00Z') : Date.now();
      const startMs = Date.parse(state.startDate + 'T00:00:00Z');
      if (Number.isFinite(startMs) && Number.isFinite(endMs) && (endMs - startMs) > 370 * 86400000) return true;
    }
    return false;
  }

  function computePresetStart(latestIso, preset) {
    if (!preset || preset === 'Max') return null;
    const monthsMap = { '6M': 6, '1Y': 12, '3Y': 36, '5Y': 60, '10Y': 120 };
    const months = monthsMap[preset];
    if (!months) return null;
    const end = new Date(latestIso + 'T00:00:00Z');
    const dayNum = end.getUTCDate();
    end.setUTCDate(1);
    end.setUTCMonth(end.getUTCMonth() - months);
    const monthEnd = new Date(Date.UTC(end.getUTCFullYear(), end.getUTCMonth() + 1, 0)).getUTCDate();
    end.setUTCDate(Math.min(dayNum, monthEnd));
    return end.toISOString().slice(0, 10);
  }

  function allowedRollingWindows(freq) {
    return freq === 12
      ? [[6, '6 months'], [12, '12 months'], [24, '24 months'], [36, '36 months']]
      : [[21, '21 days (~1M)'], [63, '63 days (~3M)'], [126, '126 days (~6M)']];
  }

  function ensureValidRollingWindow(freq) {
    const opts = allowedRollingWindows(freq).map(([n]) => n);
    if (!opts.includes(state.rollingWindow)) {
      state.rollingWindow = freq === 12 ? 12 : 63;
    }
  }

  function drawLineChart(el, cfg) {
    if (!el || !cfg || !cfg.days?.length) return;
    const width = el.clientWidth;
    const height = el.clientHeight;
    if (!width || !height) return;

    const { days, series, formatY, formatTip, areaFill, areaBase = 'bottom', markers = [], zeroLine = false } = cfg;
    const allVals = series.flatMap(s => s.values).filter(v => v !== null && Number.isFinite(v));
    if (!allVals.length) {
      el.innerHTML = '<div class="bt-empty-box">No valid observations to chart.</div>';
      return;
    }

    let lo = Math.min(...allVals);
    let hi = Math.max(...allVals);
    if (zeroLine) {
      lo = Math.min(lo, 0);
      hi = Math.max(hi, 0);
    }
    const span = Math.max(hi - lo, Math.abs(hi) * 1e-6, 1e-6);
    const rough = span / 4;
    const pow = 10 ** Math.floor(Math.log10(rough));
    const step = ([1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find(m => m * pow >= rough) || 10) * pow;
    const min = Math.floor(lo / step) * step;
    const max = Math.max(Math.ceil(hi / step) * step, min + step);

    const sampleTicks = [min, max, (min + max) / 2].map(v => formatY(v, step));
    const maxTickChars = Math.max(...sampleTicks.map(s => s.length));
    const L = Math.max(44, maxTickChars * 7.2 + 10);
    const R = width - 10;
    const T = 12;
    const B = height - 26;
    const nDays = days.length;
    const x = i => (nDays <= 1 ? L : L + (i / (nDays - 1)) * (R - L));
    const y = v => T + ((max - v) / (max - min)) * (B - T);

    let grid = '';
    const steps = Math.min(8, Math.round((max - min) / step));
    for (let j = 0; j <= steps; j++) {
      const val = min + j * step;
      const py = y(val);
      const isZero = zeroLine && Math.abs(val) < step * 1e-4;
      grid += `<path d="M${L} ${py.toFixed(1)}H${R}" stroke="${isZero ? 'var(--muted)' : 'var(--border)'}" stroke-dasharray="${isZero ? '' : '3 4'}" opacity="${isZero ? .55 : 1}"/>` +
        `<text x="${(L - 7).toFixed(1)}" y="${(py + 4).toFixed(1)}" text-anchor="end">${esc(formatY(val, step))}</text>`;
    }

    const longSpan = (Date.parse(days[nDays - 1]) - Date.parse(days[0])) > 200 * 86400000;
    const xTicks = Math.min(nDays - 1, width < 400 ? 3 : width < 620 ? 4 : 6);
    for (let j = 0; j <= xTicks; j++) {
      const idx = Math.round(((nDays - 1) * j) / xTicks);
      const anchor = j === 0 ? 'start' : j === xTicks ? 'end' : 'middle';
      grid += `<text x="${x(idx).toFixed(1)}" y="${height - 5}" text-anchor="${anchor}">${esc(fmtAxis(days[idx], longSpan))}</text>`;
    }

    let markerSvg = '';
    if (markers.length) {
      const dateIndex = new Map(days.map((d, i) => [d, i]));
      markerSvg = '<g class="bt-rebal-ticks">' + markers.map(m => {
        const idx = dateIndex.get(m);
        if (idx == null) return '';
        const px = x(idx).toFixed(1);
        return `<line x1="${px}" y1="${(B - 7).toFixed(1)}" x2="${px}" y2="${B.toFixed(1)}"/>`;
      }).join('') + '</g>';
    }

    const gradId = 'bt-grad-' + Math.random().toString(36).slice(2, 8);
    const paths = series.slice().reverse().map(s => {
      const segments = [];
      let current = [];
      s.values.forEach((v, i) => {
        if (v === null || !Number.isFinite(v)) {
          if (current.length) { segments.push(current); current = []; }
        } else {
          current.push([i, v]);
        }
      });
      if (current.length) segments.push(current);

      let svg = '';
      for (const seg of segments) {
        const dPath = seg.map(([i, v], k) => (k ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(v).toFixed(1)).join('');
        if (s.primary && areaFill && seg.length >= 2) {
          const baseY = areaBase === 'zero' ? y(0) : B;
          const firstX = x(seg[0][0]).toFixed(1);
          const lastX = x(seg[seg.length - 1][0]).toFixed(1);
          svg += `<path d="${dPath}L${lastX},${baseY.toFixed(1)}L${firstX},${baseY.toFixed(1)}Z" fill="url(#${gradId})"/>`;
        }
        const dash = s.dash ? `stroke-dasharray="${s.dash}"` : '';
        svg += `<path d="${dPath}" fill="none" stroke="${s.colour}" stroke-width="${s.primary ? 2.4 : 1.8}" stroke-linecap="round" stroke-linejoin="round" ${dash}/>`;
      }
      const lastValid = segments.at(-1)?.at(-1);
      if (lastValid) {
        svg += `<circle cx="${x(lastValid[0]).toFixed(1)}" cy="${y(lastValid[1]).toFixed(1)}" r="${s.primary ? 4 : 3}" fill="${s.colour}" stroke="var(--paper)" stroke-width="1.8"/>`;
      }
      return svg;
    }).join('');

    const gradStops = areaBase === 'zero'
      ? `<stop offset="0%" stop-color="${areaFill || 'var(--down)'}" stop-opacity=".04"/><stop offset="100%" stop-color="${areaFill || 'var(--down)'}" stop-opacity=".26"/>`
      : `<stop offset="0%" stop-color="${areaFill || 'var(--blue)'}" stop-opacity=".22"/><stop offset="100%" stop-color="${areaFill || 'var(--blue)'}" stop-opacity=".015"/>`;

    el.innerHTML = `<svg width="100%" height="100%" aria-hidden="true">
      <defs><linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">${gradStops}</linearGradient></defs>
      ${grid}${markerSvg}${paths}<g class="bt-hair"></g></svg><div class="bt-tip" hidden></div>`;

    const hair = el.querySelector('.bt-hair');
    const tip = el.querySelector('.bt-tip');
    let pos = nDays - 1;

    function showPoint(idx, visible = true) {
      pos = Math.max(0, Math.min(nDays - 1, idx));
      const dLabel = fmtDay(days[pos]);
      const summary = series.map(s => s.label + ' ' + formatTip(s.values[pos])).join(', ');
      el.setAttribute('aria-valuenow', String(pos));
      el.setAttribute('aria-valuetext', dLabel + ' · ' + summary);
      tip.hidden = !visible;
      if (!visible) {
        hair.innerHTML = '';
        return;
      }
      const px = x(pos).toFixed(1);
      const dots = series.map(s => {
        const v = s.values[pos];
        if (v === null || !Number.isFinite(v)) return '';
        return `<circle cx="${px}" cy="${y(v).toFixed(1)}" r="3.8" fill="${s.colour}" stroke="var(--paper)" stroke-width="1.5"/>`;
      }).join('');
      hair.innerHTML = `<path d="M${px} ${T}V${B}" stroke="var(--muted)" stroke-dasharray="3 3"/>${dots}`;
      tip.innerHTML = `<strong>${esc(dLabel)}</strong>` + series.map(s =>
        `<div class="bt-tip-row"><span><i style="--c:${s.colour};margin:0"></i>${esc(s.label)}</span><b>${esc(formatTip(s.values[pos]))}</b></div>`
      ).join('');
      const leftPx = x(pos) > width / 2 ? x(pos) - tip.offsetWidth - 10 : x(pos) + 10;
      tip.style.left = Math.max(0, Math.min(width - tip.offsetWidth, leftPx)) + 'px';
    }

    showPoint(pos, false);
    el.onpointermove = el.onpointerdown = e => {
      const rect = el.getBoundingClientRect();
      const idx = Math.round(((e.clientX - rect.left - L) / Math.max(1, R - L)) * (nDays - 1));
      showPoint(idx, true);
    };
    el.onpointerleave = el.onblur = () => showPoint(pos, false);
    el.onkeydown = e => {
      const map = { ArrowLeft: pos - 1, ArrowRight: pos + 1, Home: 0, End: nDays - 1, Escape: pos };
      if (Object.hasOwn(map, e.key)) {
        e.preventDefault();
        showPoint(map[e.key], e.key !== 'Escape');
      }
    };
  }

  async function fetchTrailingYields(tickers, signal) {
    const out = {};
    const today = isoToday();
    await Promise.all(tickers.map(async t => {
      if (t === 'CASH') return;
      const cacheKey = 'sw-div-v1:' + t;
      const mem = dividendCache.get(t);
      if (mem && mem.today === today && mem.expires > Date.now()) {
        out[t] = mem.entry;
        return;
      }
      try {
        const stored = JSON.parse(sessionStorage.getItem(cacheKey) || 'null');
        if (stored && stored.today === today && stored.expires > Date.now()) {
          dividendCache.set(t, stored);
          out[t] = stored.entry;
          return;
        }
      } catch {}
      try {
        const res = await fetch(API_STOCK + encodeURIComponent(t), {
          signal: AbortSignal.any([signal, AbortSignal.timeout(25000)])
        });
        if (!res.ok) throw Error();
        const payload = await res.json();
        const stats = payload?.key_stats || payload?.stats || payload || {};
        const entry = {
          yield: stats.div_yield ?? stats.dividend_yield ?? null,
          exDividend: stats.next_dividend ?? stats.ex_dividend_date ?? null
        };
        const packed = { today, expires: Date.now() + 900000, entry };
        dividendCache.set(t, packed);
        try { sessionStorage.setItem(cacheKey, JSON.stringify(packed)); } catch {}
        out[t] = entry;
      } catch {
        out[t] = { yield: null, exDividend: null };
      }
    }));
    return out;
  }

  function renderConfigPanel(ctx, weightInfo, validationError) {
    const savedOptions = ctx.shelf.list.length
      ? ctx.shelf.list.map((p, i) => `<option value="p:${i}" ${state.sourceKey === 'p:' + i ? 'selected' : ''}>Saved: ${esc(p.name)}</option>`).join('')
      : `<option value="sample" ${state.sourceKey === 'sample' ? 'selected' : ''}>Example: ${esc(ctx.sample.name)}</option>`;
    const modelOptions = P.models.map(([name], i) => `<option value="m:${i}" ${state.sourceKey === 'm:' + i ? 'selected' : ''}>Curated: ${esc(name)}</option>`).join('');

    const existingSet = new Set(state.rows.map(r => r.t));
    const addOptions = Object.keys(P.assets)
      .filter(t => P.permitted(t) && t !== 'CASH' && !existingSet.has(t))
      .map(t => `<option value="${esc(t)}">${esc(t)} · ${esc(P.assets[t][0])}</option>`)
      .join('');

    const benchOptions = [
      ...BENCH_PRESETS.map(([k, label]) => `<option value="${esc(k)}" ${state.benchmark === k ? 'selected' : ''}>${esc(label)}</option>`),
      ...ctx.shelf.list.map((p, i) => `<option value="p:${i}" ${state.benchmark === 'p:' + i ? 'selected' : ''}>Saved: ${esc(p.name)}</option>`),
      ...P.models.map(([name], i) => `<option value="m:${i}" ${state.benchmark === 'm:' + i ? 'selected' : ''}>Curated: ${esc(name)}</option>`)
    ].join('');

    const freq = useMonthlyFeed() ? 12 : 252;
    ensureValidRollingWindow(freq);
    const rollOpts = allowedRollingWindows(freq)
      .map(([n, label]) => `<option value="${n}" ${state.rollingWindow === n ? 'selected' : ''}>${esc(label)}</option>`)
      .join('');

    const cashPct = weightInfo.cashPct ?? 0;
    const cashGbp = Number.isFinite(state.amount) ? (state.amount * cashPct) / 100 : 0;
    const investedPct = Math.max(0, 100 - cashPct);

    return `<section class="panel" aria-label="Backtest configuration">
      <div class="bt-config">
        <div class="bt-col">
          <div class="bt-section-head">
            <h2>1. Hypothetical portfolio</h2>
            ${state.customised ? '<button type="button" class="link" data-bt="reset-source">Reset to ' + esc(state.sourceName) + '</button>' : ''}
          </div>
          <div class="bt-field-grid">
            <label class="bt-field">Load weights from
              <select id="bt-source">${savedOptions}${modelOptions}</select>
            </label>
            <label class="bt-field">Starting capital (£)
              <input id="bt-amount" type="number" min="1" max="100000000" step="100" value="${Number.isFinite(state.amount) ? state.amount : 10000}">
            </label>
          </div>
          <div class="bt-weights-box">
            <div class="bt-section-head">
              <span style="font-size:12.5px;font-weight:650;color:var(--muted)">Target weights (%) · custom scratchpad</span>
              <button type="button" class="link" data-bt="equal">Split equally</button>
            </div>
            <div class="bt-weights-list">
              ${state.rows.length ? state.rows.map((r, i) => `
                <div class="bt-weight-row">
                  <div class="bt-weight-info"><b>${esc(r.t)}</b><small>${esc(P.assets[r.t][0])} · ${esc(P.currency(r.t))}</small></div>
                  <div class="bt-weight-input">
                    <input type="number" min="0" max="100" step="0.1" value="${r.v === '' ? '' : r.v}" data-bt-weight="${i}" aria-label="${esc(r.t)} target weight percentage">
                    <span>%</span>
                  </div>
                  <button type="button" class="bare" data-bt="remove-row:${i}" aria-label="Remove ${esc(r.t)}">×</button>
                </div>
              `).join('') : '<div class="bt-empty-box">100% GBP cash. Add a holding below to test an invested allocation.</div>'}
            </div>
            <div class="bt-add-row">
              <select id="bt-add-select" aria-label="Add holding to backtest">
                <option value="">Add a supported holding…</option>
                ${addOptions}
              </select>
              <button type="button" class="outline" data-bt="add-row">Add</button>
            </div>
            <div class="bt-cash-row">
              <span>Unallocated cash (0% interest)</span>
              <b class="${weightInfo.error ? 'down' : ''}">${weightInfo.error ? 'Over 100%' : plainPct(cashPct, 1) + ' · ' + money(cashGbp, 0)}</b>
            </div>
            <div class="track"><i style="width:${Math.min(100, investedPct)}%"></i></div>
          </div>
        </div>

        <div class="bt-col">
          <div class="bt-section-head">
            <h2>2. Simulation settings</h2>
            <div class="segment" role="group" aria-label="Quick date presets">
              ${['6M', '1Y', '3Y', '5Y', '10Y', 'Max'].map(p =>
                `<button type="button" data-bt="preset:${p}" aria-pressed="${state.preset === p}">${p}</button>`
              ).join('')}
            </div>
          </div>
          <div class="bt-field-grid">
            <label class="bt-field">Start date (optional)
              <input id="bt-start" type="date" value="${esc(state.startDate)}">
            </label>
            <label class="bt-field">End date (optional)
              <input id="bt-end" type="date" value="${esc(state.endDate)}">
            </label>
          </div>
          <div class="bt-field-grid">
            <label class="bt-field">Benchmark
              <select id="bt-benchmark">${benchOptions}</select>
            </label>
            <label class="bt-field">Data frequency
              <select id="bt-freq">
                <option value="auto" ${state.freqMode === 'auto' ? 'selected' : ''}>Auto (Daily ≤1Y, Monthly &gt;1Y)</option>
                <option value="daily" ${state.freqMode === 'daily' ? 'selected' : ''}>Daily closes (up to 1Y)</option>
                <option value="monthly" ${state.freqMode === 'monthly' ? 'selected' : ''}>Monthly closes (long history)</option>
              </select>
            </label>
          </div>
          <div class="bt-field">
            <span>Rebalancing</span>
            <div class="segment" role="group" aria-label="Rebalancing frequency">
              ${[['none', 'None'], ['monthly', 'Monthly'], ['quarterly', 'Quarterly'], ['annual', 'Annual']].map(([k, label]) =>
                `<button type="button" data-bt="rebalance:${k}" aria-pressed="${state.rebalance === k}">${label}</button>`
              ).join('')}
            </div>
          </div>
          <div class="bt-field-grid">
            <label class="bt-field">Risk-free rate (% p.a. for Sharpe)
              <input id="bt-rf" type="number" min="-5" max="25" step="0.25" value="${state.riskFreePct}">
            </label>
            <label class="bt-field">Rolling analytics window
              <select id="bt-roll">${rollOpts}</select>
            </label>
          </div>
          <div class="bt-run-bar">
            <p class="bt-error" id="bt-error" role="alert">${esc(validationError || '')}</p>
            <button type="button" class="primary" data-bt="run">Run simulation</button>
          </div>
        </div>
      </div>
    </section>`;
  }

  function renderNotices(res) {
    const d = res.diagnostics;
    const items = [];
    if (d.ipoConstrained) {
      const names = d.ipoConstrainedBy.map(x => `${x.symbol} (first available ${fmtDay(x.firstDate)})`).join(', ');
      items.push(`<div class="bt-notice info"><strong>IPO / listing date constraint:</strong> Start date adjusted from ${fmtDay(d.requestedStart)} to ${fmtDay(d.actualStart)}, constrained by ${esc(names)}. Pre-listing history is never backfilled.</div>`);
    }
    if (d.isStale) {
      const lag = d.staleTickers.map(x => `${x.symbol} (${fmtDay(x.lastDate)})`).join(', ');
      items.push(`<div class="bt-notice warn"><strong>Stale price warning:</strong> Latest shared close is ${fmtDay(d.actualEnd)}${lag ? ' · Lagging series: ' + esc(lag) : ''}. <button type="button" class="link" data-bt="refresh">Refresh live prices</button></div>`);
    }
    if (d.hasSignificantGaps) {
      const firstGap = d.gaps[0];
      items.push(`<div class="bt-notice warn"><strong>Missing-date gap detected:</strong> ${d.gaps.length} gap${d.gaps.length === 1 ? '' : 's'} exceeding ${d.maxGapDays} calendar days (largest ${d.maxGapObserved} days, e.g. ${fmtDay(firstGap.from)} → ${fmtDay(firstGap.to)}). Affected volatility and Sharpe figures are omitted rather than interpolated.</div>`);
    }
    const holidayNote = d.excludedHolidayCount > 0
      ? ` · ${d.excludedHolidayCount} non-overlapping exchange-holiday date${d.excludedHolidayCount === 1 ? '' : 's'} excluded (no forward-fill distortion)`
      : '';
    items.push(`<div class="bt-notice"><strong>Window &amp; basis:</strong> ${fmtDay(d.actualStart)} – ${fmtDay(d.actualEnd)} (${d.observationCount} ${d.frequency === 12 ? 'monthly' : 'daily'} shared closes in GBP${holidayNote}). ${esc(res.assumptions.priceBasis)}</div>`);
    return `<div class="bt-notices">${items.join('')}</div>`;
  }

  function renderKpis(res) {
    const p = res.portfolio.summary;
    const b = res.benchmark?.summary;
    const bh = res.buyHold?.summary;
    const dd = p.drawdown;
    const recText = dd.maxDrawdown >= 0
      ? 'No drawdown in window'
      : dd.recoveryDate
        ? `Peak ${fmtDay(dd.peakDate)} · Recovered ${fmtDay(dd.recoveryDate)}`
        : `Peak ${fmtDay(dd.peakDate)} · Not yet recovered`;

    const benchCard = res.buyHold
      ? `<div class="bt-kpi">
          <span class="bt-kpi-label">Rebalancing impact</span>
          <strong class="bt-kpi-val ${tone(p.endValue - bh.endValue)}">${signedMoney(p.endValue - bh.endValue)}</strong>
          <span class="bt-kpi-sub">${res.portfolio.rebalanceCount} rebalances · ${(res.portfolio.totalOneWayTurnover * 100).toFixed(1)}% one-way turnover vs buy &amp; hold (${money(bh.endValue)})</span>
        </div>`
      : b
        ? `<div class="bt-kpi">
            <span class="bt-kpi-label">vs ${esc(res.config.benchmark)}</span>
            <strong class="bt-kpi-val ${tone(p.relative.excessReturn)}">${pp(p.relative.excessReturn * 100)}</strong>
            <span class="bt-kpi-sub">Benchmark ${pct(b.totalReturn)}${p.relative.beta != null ? ` · Beta ${p.relative.beta.toFixed(2)}` : ''}${p.relative.trackingError != null ? ` · TE ${(p.relative.trackingError * 100).toFixed(1)}%` : ''}</span>
          </div>`
        : `<div class="bt-kpi">
            <span class="bt-kpi-label">Positive periods</span>
            <strong class="bt-kpi-val">${plainPct(p.positivePeriodsPct, 1)}</strong>
            <span class="bt-kpi-sub">Best ${p.bestPeriod ? pct(p.bestPeriod.return, 1) : '—'} · Worst ${p.worstPeriod ? pct(p.worstPeriod.return, 1) : '—'}</span>
          </div>`;

    return `<section class="bt-kpis" aria-label="Simulation summary metrics">
      <div class="bt-kpi">
        <span class="bt-kpi-label">Ending value (from ${money(p.startValue, 0)})</span>
        <strong class="bt-kpi-val">${money(p.endValue)}</strong>
        <span class="bt-kpi-sub"><b class="${tone(p.gain)}">${pct(p.totalReturn)}</b> (${signedMoney(p.gain)})</span>
      </div>
      <div class="bt-kpi">
        <span class="bt-kpi-label">Annualised return (CAGR)</span>
        <strong class="bt-kpi-val ${tone(p.cagr)}">${p.cagr == null ? '—' : pct(p.cagr)}</strong>
        <span class="bt-kpi-sub">${p.cagr == null ? 'Shown for spans of ~1 year or longer' : b && b.cagr != null ? `${pp((p.cagr - b.cagr) * 100)} vs ${esc(res.config.benchmark)}` : `${p.years.toFixed(1)} years elapsed`}</span>
      </div>
      <div class="bt-kpi">
        <span class="bt-kpi-label">Max drawdown</span>
        <strong class="bt-kpi-val ${dd.maxDrawdown < 0 ? 'down' : ''}">${pct(dd.maxDrawdown)}</strong>
        <span class="bt-kpi-sub">${esc(recText)}</span>
      </div>
      <div class="bt-kpi">
        <span class="bt-kpi-label">Annualised volatility</span>
        <strong class="bt-kpi-val">${p.annualVol == null ? '—' : (p.annualVol * 100).toFixed(2) + '%'}</strong>
        <span class="bt-kpi-sub">${p.riskValid ? `Sample σ × ${res.config.frequency === 12 ? '√12' : '√252'}` : esc(p.riskOmittedReason)}</span>
      </div>
      <div class="bt-kpi">
        <span class="bt-kpi-label">Sharpe ratio (Rf ${(res.config.riskFreeRate * 100).toFixed(2)}%)</span>
        <strong class="bt-kpi-val">${p.sharpe == null ? '—' : p.sharpe.toFixed(2)}</strong>
        <span class="bt-kpi-sub">${p.sortino != null ? 'Sortino ' + p.sortino.toFixed(2) : 'Requires non-zero valid volatility'}${p.calmar != null ? ' · Calmar ' + p.calmar.toFixed(2) : ''}</span>
      </div>
      ${benchCard}
    </section>`;
  }

  function renderGrowthAndDrawdown(res) {
    const p = res.portfolio.summary;
    const dd = p.drawdown;
    const b = res.benchmark;
    const bh = res.buyHold;
    const legendItems = [
      `<span class="key"><i class="bt-key-dot" style="--c:var(--blue)"></i>${esc(res.config.name)} <b>${pct(p.totalReturn)}</b></span>`,
      b ? `<span class="key"><i class="bt-key-dot dash" style="--c:var(--muted)"></i>${esc(res.config.benchmark)} <b>${pct(b.summary.totalReturn)}</b></span>` : '',
      bh ? `<span class="key"><i class="bt-key-dot dot" style="--c:#11b399"></i>Buy &amp; hold <b>${pct(bh.summary.totalReturn)}</b></span>` : ''
    ].filter(Boolean).join('');

    return `<section class="panel bt-chart-panel">
      <div class="bt-chart-head">
        <div>
          <h2>Growth of ${money(res.config.amount, 0)}</h2>
          <p>${esc(res.assumptions.rebalancing)}${res.portfolio.rebalanceCount ? ` · ${res.portfolio.rebalanceCount} rebalance dates marked along axis` : ''}</p>
        </div>
        <div class="segment" role="group" aria-label="Growth chart unit">
          <button type="button" data-bt="gunit:£" aria-pressed="${state.growthUnit === '£'}">£</button>
          <button type="button" data-bt="gunit:%" aria-pressed="${state.growthUnit === '%'}">%</button>
        </div>
      </div>
      <div class="keys">${legendItems}</div>
      <div id="bt-growth-plot" class="bt-svg-plot" tabindex="0" role="slider" aria-label="Portfolio growth chart. Use arrow keys to inspect dates." aria-valuemin="0" aria-valuemax="${res.days.length - 1}"></div>
    </section>

    <section class="panel bt-chart-panel">
      <div class="bt-chart-head">
        <div>
          <h2>Drawdown (underwater)</h2>
          <p>Percentage decline from each running peak in GBP (strictly causal — no look-ahead).</p>
        </div>
      </div>
      <div class="keys">
        <span class="key"><i class="bt-key-dot" style="--c:var(--down)"></i>${esc(res.config.name)} <b>${pct(dd.maxDrawdown)}</b></span>
        ${b ? `<span class="key"><i class="bt-key-dot dash" style="--c:var(--muted)"></i>${esc(res.config.benchmark)} <b>${pct(b.summary.maxDrawdown)}</b></span>` : ''}
      </div>
      <div id="bt-dd-plot" class="bt-svg-plot compact" tabindex="0" role="slider" aria-label="Drawdown chart. Use arrow keys to inspect dates." aria-valuemin="0" aria-valuemax="${res.days.length - 1}"></div>
      <div class="bt-dd-meta">
        <div><span>Max drawdown</span><b class="${dd.maxDrawdown < 0 ? 'down' : ''}">${pct(dd.maxDrawdown)}</b></div>
        <div><span>Peak → trough</span><b>${dd.peakDate ? `${fmtDay(dd.peakDate)} → ${fmtDay(dd.troughDate)}` : '—'}</b></div>
        <div><span>Recovery date</span><b>${dd.maxDrawdown >= 0 ? 'No drawdown' : (dd.recoveryDate ? fmtDay(dd.recoveryDate) : 'Not yet recovered')}</b></div>
        <div><span>Current drawdown</span><b>${pct(dd.currentDrawdown)}</b></div>
      </div>
    </section>`;
  }

  function renderContributions(res) {
    const sortKey = state.contribSort;
    const dir = state.contribDir;
    const parts = res.portfolio.parts.slice().sort((a, b) => {
      if (sortKey === 'ticker') return dir * a.ticker.localeCompare(b.ticker);
      return dir * ((a[sortKey] ?? 0) - (b[sortKey] ?? 0));
    });
    const maxAbs = Math.max(1, ...parts.map(p => Math.abs(p.totalGain)));
    const totalLocal = P.sum(parts.map(p => p.localGain));
    const totalFx = P.sum(parts.map(p => p.fxGain));
    const totalGain = P.sum(parts.map(p => p.totalGain));

    const cols = [
      ['ticker', 'Holding'],
      ['targetWeightPct', 'Target'],
      ['endWeightPct', 'End weight'],
      ['standaloneReturn', 'GBP return'],
      ['localGain', 'Price effect'],
      ['fxGain', 'FX effect'],
      ['', 'Impact'],
      ['totalGain', 'Contribution']
    ];

    return `<section class="panel tablepanel" style="margin-top:0">
      <div class="bt-chart-head" style="margin-bottom:14px">
        <div>
          <h2>Contribution by holding</h2>
          <p>Exact additive £ contribution across all ${res.days.length - 1} periods${res.portfolio.rebalanceCount ? ' (reconciled across ' + res.portfolio.rebalanceCount + ' rebalances)' : ''}. FX effect includes the local-price interaction.</p>
        </div>
      </div>
      <div class="scroll">
        <table>
          <thead><tr>${cols.map(([k, label]) =>
            `<th>${k ? `<button type="button" class="bare" data-bt="csort:${k}">${label}${sortKey === k ? (dir < 0 ? ' ↓' : ' ↑') : ''}</button>` : label}</th>`
          ).join('')}</tr></thead>
          <tbody>
            ${parts.map(p => `<tr>
              <td><b>${esc(p.ticker === 'CASH' ? 'GBP Cash' : p.ticker)}</b><small>${esc(p.meta.name)}</small></td>
              <td>${plainPct(p.targetWeightPct, 1)}</td>
              <td>${plainPct(p.endWeightPct, 1)}<small>${pp(p.weightDriftPp, 1)}</small></td>
              <td class="${tone(p.standaloneReturn)}">${pct(p.standaloneReturn, 1)}</td>
              <td class="${tone(p.localGain)}">${signedMoney(p.localGain)}</td>
              <td class="${tone(p.fxGain)}">${signedMoney(p.fxGain)}</td>
              <td><div class="impact"><em class="${tone(p.totalGain)}" style="width:${(Math.abs(p.totalGain) / maxAbs) * 50}%"></em></div></td>
              <td class="${tone(p.totalGain)}"><b>${signedMoney(p.totalGain)}</b><small>${pp(p.contributionPct, 2)}</small></td>
            </tr>`).join('')}
            <tr class="bt-table-total">
              <td>Total portfolio</td>
              <td>100.0%</td>
              <td>100.0%</td>
              <td class="${tone(res.portfolio.summary.totalReturn)}">${pct(res.portfolio.summary.totalReturn, 2)}</td>
              <td class="${tone(totalLocal)}">${signedMoney(totalLocal)}</td>
              <td class="${tone(totalFx)}">${signedMoney(totalFx)}</td>
              <td></td>
              <td class="${tone(totalGain)}">${signedMoney(totalGain)}<small>${pp((totalGain / res.config.amount) * 100, 2)}</small></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>`;
  }

  function renderRolling(res) {
    const roll = res.portfolio.rolling;
    const isVol = state.rollingTab === 'vol';
    const vals = (isVol ? roll.volatility : roll.sharpe).filter(v => v !== null && Number.isFinite(v));
    const latest = vals.length ? vals[vals.length - 1] : null;
    const minVal = vals.length ? Math.min(...vals) : null;
    const maxVal = vals.length ? Math.max(...vals) : null;
    const fmt = v => (v == null ? '—' : isVol ? (v * 100).toFixed(2) + '%' : v.toFixed(2));

    return `<section class="panel bt-chart-panel">
      <div class="bt-chart-head">
        <div>
          <h2>Rolling ${isVol ? 'volatility' : 'Sharpe ratio'}</h2>
          <p>${roll.assumptions.window}-${res.config.frequency === 12 ? 'month' : 'day'} trailing window · ${esc(roll.assumptions.stdDevBasis)} × ${esc(roll.assumptions.annualisationFactor)} · Risk-free rate ${(roll.assumptions.riskFreeRate * 100).toFixed(2)}% p.a.</p>
        </div>
        <div class="segment" role="group" aria-label="Rolling metric">
          <button type="button" data-bt="rtab:vol" aria-pressed="${isVol}">Volatility</button>
          <button type="button" data-bt="rtab:sharpe" aria-pressed="${!isVol}">Sharpe</button>
        </div>
      </div>
      ${roll.validPoints >= 2 ? `
        <div class="keys">
          <span class="key"><i class="bt-key-dot" style="--c:var(--blue)"></i>${esc(res.config.name)} <b>${fmt(latest)}</b></span>
          ${res.benchmark?.rolling?.validPoints >= 2 ? `<span class="key"><i class="bt-key-dot dash" style="--c:var(--muted)"></i>${esc(res.config.benchmark)}</span>` : ''}
        </div>
        <div id="bt-rolling-plot" class="bt-svg-plot compact" tabindex="0" role="slider" aria-label="Rolling ${isVol ? 'volatility' : 'Sharpe'} chart. Use arrow keys to inspect dates." aria-valuemin="0" aria-valuemax="${roll.dates.length - 1}"></div>
        <div class="bt-dd-meta" style="grid-template-columns:repeat(3,minmax(0,1fr))">
          <div><span>Latest</span><b>${fmt(latest)}</b></div>
          <div><span>Window low</span><b>${fmt(minVal)}</b></div>
          <div><span>Window high</span><b>${fmt(maxVal)}</b></div>
        </div>
      ` : `<div class="bt-empty-box">${esc(roll.insufficientReason || 'Insufficient contiguous observations for this rolling window.')}</div>`}
    </section>`;
  }

  function renderCorrelation(res) {
    const corr = res.correlation;
    const cellBg = v => {
      if (v == null) return 'background:var(--soft);color:var(--muted)';
      const alpha = Math.min(0.42, 0.06 + Math.abs(v) * 0.34);
      const col = v >= 0 ? '#2867ef' : '#008c6e';
      return `background:color-mix(in srgb,${col} ${(alpha * 100).toFixed(0)}%,var(--paper))`;
    };

    return `<section class="panel bt-chart-panel">
      <div class="bt-chart-head">
        <div>
          <h2>Correlation matrix</h2>
          <p>Pairwise Pearson correlation of ${res.config.frequency === 12 ? 'monthly' : 'daily'} GBP returns (${corr.observationCount} periods)${corr.excludedCash ? ' · Cash excluded (zero variance)' : ''}.</p>
        </div>
        ${corr.averagePairwise != null ? `<span class="bt-pill">Avg pairwise: ${corr.averagePairwise.toFixed(2)}</span>` : ''}
      </div>
      ${corr.insufficientReason
        ? `<div class="bt-empty-box">${esc(corr.insufficientReason)}</div>`
        : `${corr.lowSample ? '<div class="bt-notice warn">Small sample (' + corr.observationCount + ' periods). Treat correlations with caution.</div>' : ''}
        <div class="scroll" tabindex="0" aria-label="Correlation matrix">
          <table class="bt-corr-table">
            <thead><tr><th>Holding</th>${corr.tickers.map(t => `<th>${esc(t)}</th>`).join('')}</tr></thead>
            <tbody>
              ${corr.tickers.map((t, i) => `<tr>
                <td>${esc(t)}</td>
                ${corr.matrix[i].map((v, j) => i === j
                  ? `<td class="bt-corr-cell bt-corr-diag">${v == null ? '—' : '1.00'}</td>`
                  : `<td class="bt-corr-cell" style="${cellBg(v)}">${v == null ? '—' : v.toFixed(2)}</td>`
                ).join('')}
              </tr>`).join('')}
            </tbody>
          </table>
        </div>`}
    </section>`;
  }

  function renderExposures(res) {
    const basis = state.expBasis === 'end' && res.exposures.end ? res.exposures.end : res.exposures.start;
    const c = basis.concentration;
    const drift = res.exposures.maxDrift;
    const renderBars = list => list.length
      ? list.map(item => `<div class="bt-bar-item">
          <div class="bt-bar-label"><span>${esc(item.label)}</span><b>${plainPct(item.pct, 1)}</b></div>
          <div class="bt-bar-track"><div class="bt-bar-fill" style="width:${Math.min(100, Math.max(0, item.pct)).toFixed(1)}%"></div></div>
        </div>`).join('')
      : '<p class="sub">No invested holdings.</p>';

    return `<section class="panel bt-chart-panel">
      <div class="bt-chart-head">
        <div>
          <h2>Sector, geographic &amp; concentration exposures</h2>
          <p>Based on ${state.expBasis === 'end' ? 'ending (drifted)' : 'starting (target)'} weights. ETFs are categorised at fund level without constituent look-through.</p>
        </div>
        <div class="segment" role="group" aria-label="Exposure weight basis">
          <button type="button" data-bt="exp:start" aria-pressed="${state.expBasis === 'start'}">Start weights</button>
          <button type="button" data-bt="exp:end" aria-pressed="${state.expBasis === 'end'}">End weights</button>
        </div>
      </div>
      <div class="bt-conc-strip">
        <div><span>Effective holdings</span><b>${c.effectiveHoldings ? c.effectiveHoldings.toFixed(2) : '—'}</b></div>
        <div><span>HHI (invested)</span><b>${c.hhi ? c.hhi.toFixed(3) : '—'}</b></div>
        <div><span>Top holding</span><b>${c.top1Ticker ? `${esc(c.top1Ticker)} · ${plainPct(c.top1Pct, 1)}` : '—'}</b></div>
        <div><span>Top 3 / Top 5</span><b>${plainPct(c.top3Pct, 1)} / ${plainPct(c.top5Pct, 1)}</b></div>
        <div><span>Largest drift</span><b>${drift ? `${esc(drift.ticker)} ${pp(drift.driftPp, 1)}` : '—'}</b></div>
      </div>
      <div class="bt-exp-grid">
        <div class="bt-exp-group"><h3>Sector / asset class (% invested)</h3>${renderBars(basis.sectors)}</div>
        <div class="bt-exp-group"><h3>Geography (% invested)</h3>${renderBars(basis.geographies)}</div>
        <div class="bt-exp-group"><h3>Quote currency (% total)</h3>${renderBars(basis.currencies)}</div>
      </div>
      ${basis.flags.length ? `<ul class="bt-flags">${basis.flags.map(f => `<li>${esc(f)}</li>`).join('')}</ul>` : ''}
    </section>`;
  }

  function renderDividends(res, yieldMap) {
    const endWeights = Object.fromEntries(res.portfolio.parts.map(p => [p.ticker, p.endWeightPct]));
    const divInfo = A.computeIndicativeDividends(endWeights, res.portfolio.summary.endValue, yieldMap);
    const hist = res.portfolio.historicalDividends;

    return `<section class="panel bt-chart-panel">
      <div class="bt-chart-head">
        <div>
          <h2>Dividend income</h2>
          <p>Trailing annual dividend estimate where supported by SethiStock — kept strictly separate from adjusted-close historical returns.</p>
        </div>
        <button type="button" class="outline" data-bt="load-div" ${state.dividendStatus === 'loading' ? 'disabled' : ''}>
          ${state.dividendStatus === 'loading' ? 'Loading yields…' : state.dividendStatus === 'loaded' ? 'Refresh trailing yields' : 'Load trailing yields'}
        </button>
      </div>
      <div class="bt-notice info">
        <strong>No double counting:</strong> ${esc(divInfo.doubleCountNote)}
      </div>
      ${hist.supported ? `<div class="bt-notice"><strong>Historical cash dividends recorded:</strong> ${money(hist.totalGbp)} across ${hist.events.length} distributions (${hist.reinvested ? 'reinvested' : 'accumulated in cash'}).</div>` : ''}
      ${state.dividendStatus === 'loaded' ? `
        <div class="bt-div-summary">
          <div class="bt-div-stat">
            <span>Indicative annual income (${divInfo.fullCoverage ? 'full coverage' : 'covered holdings only'})</span>
            <b>${divInfo.estimatedAnnualIncomeGbp == null ? 'Unavailable' : money(divInfo.estimatedAnnualIncomeGbp)}</b>
          </div>
          <div class="bt-div-stat">
            <span>Weighted trailing yield (covered)</span>
            <b>${divInfo.weightedYieldOnCoveredPct == null ? '—' : plainPct(divInfo.weightedYieldOnCoveredPct, 2)}</b>
          </div>
          <div class="bt-div-stat">
            <span>Yield coverage</span>
            <b>${divInfo.coveredCount} of ${divInfo.totalInvestedCount} holdings (${plainPct(divInfo.coveredInvestedSharePct, 0)})</b>
          </div>
        </div>
        <div class="scroll">
          <table>
            <thead><tr><th>Holding</th><th>End value</th><th>Trailing yield</th><th>Indicative annual (£)</th><th>Ex-dividend</th></tr></thead>
            <tbody>
              ${divInfo.rows.map(r => `<tr>
                <td><b>${esc(r.ticker)}</b><small>${esc(r.name)}</small></td>
                <td>${money(r.allocationGbp)}</td>
                <td>${r.yieldPct == null ? 'Unavailable' : plainPct(r.yieldPct, 2)}</td>
                <td>${r.annualIncomeGbp == null ? '—' : money(r.annualIncomeGbp)}</td>
                <td>${esc(r.exDividend || '—')}</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      ` : state.dividendStatus === 'error'
        ? `<div class="bt-empty-box">${esc(state.dividendError || 'Trailing dividend yields are currently unavailable. No figures were fabricated.')}</div>`
        : `<div class="bt-empty-box">Historical cash dividend streams are not emitted separately by the adjusted-close chart feed (reinvested dividends are already embedded in returns). Select <strong>Load trailing yields</strong> to query SethiStock for indicative current annual dividend income where supported.</div>`}
    </section>`;
  }

  function renderMethodology(res) {
    const a = res.assumptions;
    return `<section class="panel bt-method">
      <details>
        <summary>Methodology, data integrity &amp; limitations</summary>
        <div class="bt-method-grid">
          <div><strong>FX &amp; London pence</strong><p>USD and EUR quotes convert to GBP using matching-date FX rates (USDGBP=X, EURGBP=X). London stocks quoted in pence (AZN.L, ISF.L) are divided by 100. Local price and FX effects are reconciled additively.</p></div>
          <div><strong>Splits &amp; dividends (no double counting)</strong><p>${esc(a.priceBasis)} Where unadjusted data with explicit splits or cash dividends is tested, splits adjust share units and cash dividends are tracked separately without ever double-counting adjusted closes.</p></div>
          <div><strong>Missing dates, IPOs &amp; stale data</strong><p>Shared trading calendars avoid forward-fill volatility distortion. Late-listing holdings (IPOs/ETF launches) clamp the start date with a clear notice — pre-listing history is never fabricated. Stale closes and date gaps are flagged explicitly.</p></div>
          <div><strong>No look-ahead &amp; assumptions</strong><p>${esc(a.lookAhead)} ${esc(a.costsAndTax)} ${esc(a.riskMetrics)}</p></div>
        </div>
      </details>
    </section>`;
  }

  function mount(container, ctx, signal, force = false) {
    if (activeCleanup) { activeCleanup(); activeCleanup = null; }
    if (!state) state = defaultState(ctx);
    // Keep default synced if user switched saved portfolio and hasn't customised yet.
    if (!state.customised) {
      const currentKey = ctx.shelf.list.length ? 'p:' + ctx.shelf.index : 'sample';
      if (state.sourceKey !== currentKey) {
        const nextBase = ctx.active();
        state.sourceKey = currentKey;
        state.sourceName = nextBase.name;
        state.rows = Object.entries(nextBase.w).filter(([t]) => t !== 'CASH').map(([t, v]) => ({ t, v: Number(v.toFixed(4)) }));
      }
    }

    let lastResult = null;
    let lastData = null;
    let lastDataKey = '';
    let yieldMap = {};
    let resizeObs = null;
    let fetchCtrl = null;

    function paintCharts() {
      if (!lastResult) return;
      const res = lastResult;

      // 1. Growth chart
      const growthEl = container.querySelector('#bt-growth-plot');
      if (growthEl) {
        const asPct = state.growthUnit === '%';
        const toY = arr => arr.map(v => (asPct ? v / res.config.amount - 1 : v));
        const series = [
          { label: res.config.name, values: toY(res.portfolio.path), colour: 'var(--blue)', primary: true }
        ];
        if (res.benchmark) {
          series.push({ label: res.config.benchmark, values: toY(res.benchmark.path), colour: 'var(--muted)', dash: '5 4' });
        }
        if (res.buyHold) {
          series.push({ label: 'Buy & hold', values: toY(res.buyHold.path), colour: '#11b399', dash: '2 4' });
        }
        drawLineChart(growthEl, {
          days: res.days,
          series,
          areaFill: 'var(--blue)',
          areaBase: 'bottom',
          markers: res.portfolio.rebalances.map(r => r.date),
          zeroLine: asPct,
          formatY: (v, step) => asPct ? (v * 100).toFixed(step < 0.01 ? 1 : 0) + '%' : money(v, step < 1 ? 2 : 0),
          formatTip: v => (v == null ? '—' : asPct ? pct(v, 2) : money(v, 2))
        });
      }

      // 2. Drawdown chart
      const ddEl = container.querySelector('#bt-dd-plot');
      if (ddEl) {
        const series = [
          { label: res.config.name, values: res.portfolio.summary.drawdown.series, colour: 'var(--down)', primary: true }
        ];
        if (res.benchmark) {
          series.push({ label: res.config.benchmark, values: res.benchmark.summary.drawdown.series, colour: 'var(--muted)', dash: '5 4' });
        }
        drawLineChart(ddEl, {
          days: res.days,
          series,
          areaFill: 'var(--down)',
          areaBase: 'zero',
          zeroLine: true,
          formatY: (v, step) => (v * 100).toFixed(step < 0.01 ? 1 : 0) + '%',
          formatTip: v => (v == null ? '—' : pct(v, 2))
        });
      }

      // 3. Rolling Volatility / Sharpe chart
      const rollEl = container.querySelector('#bt-rolling-plot');
      if (rollEl && res.portfolio.rolling.validPoints >= 2) {
        const isVol = state.rollingTab === 'vol';
        const series = [
          {
            label: res.config.name,
            values: isVol ? res.portfolio.rolling.volatility : res.portfolio.rolling.sharpe,
            colour: 'var(--blue)',
            primary: true
          }
        ];
        if (res.benchmark?.rolling?.validPoints >= 2) {
          series.push({
            label: res.config.benchmark,
            values: isVol ? res.benchmark.rolling.volatility : res.benchmark.rolling.sharpe,
            colour: 'var(--muted)',
            dash: '5 4'
          });
        }
        drawLineChart(rollEl, {
          days: res.portfolio.rolling.dates,
          series,
          areaFill: 'var(--blue)',
          areaBase: isVol ? 'bottom' : 'zero',
          zeroLine: !isVol,
          formatY: (v, step) => isVol ? (v * 100).toFixed(step < 0.01 ? 1 : 0) + '%' : v.toFixed(step < 0.5 ? 2 : 1),
          formatTip: v => (v == null ? '—' : isVol ? (v * 100).toFixed(2) + '%' : v.toFixed(2))
        });
      }
    }

    function renderResultsArea(html) {
      const box = container.querySelector('#bt-results');
      if (!box) return;
      box.innerHTML = html;
      resizeObs?.disconnect();
      resizeObs = new ResizeObserver(paintCharts);
      for (const id of ['#bt-growth-plot', '#bt-dd-plot', '#bt-rolling-plot']) {
        const el = container.querySelector(id);
        if (el) resizeObs.observe(el);
      }
      paintCharts();
    }

    function renderFullShell(validationError = '') {
      const weightInfo = cloneWeightsFromRows(state.rows);
      const bannerStatus = state.customised
        ? `<span class="bt-pill custom">Custom hypothetical weights</span>`
        : `<span class="bt-pill">Hypothetical backtest</span>`;
      container.innerHTML = `<div class="bt-stack">
        <div class="bt-banner" role="note">
          <div class="bt-banner-main">
            ${bannerStatus}
            <span class="bt-banner-text"><strong>Separate from your virtual holdings.</strong> Historical simulations and custom weight edits here never overwrite your saved portfolios.</span>
          </div>
          <span class="bt-banner-text">Source: <strong>${esc(state.sourceName)}</strong>${state.customised ? ' (modified)' : ''}</span>
        </div>
        ${renderConfigPanel(ctx, weightInfo, validationError || weightInfo.error || '')}
        <div id="bt-results" class="bt-stack"></div>
      </div>`;
    }

    function paintResult(res) {
      lastResult = res;
      renderResultsArea(
        renderNotices(res) +
        renderKpis(res) +
        `<div class="bt-charts-grid">${renderGrowthAndDrawdown(res)}</div>` +
        renderContributions(res) +
        `<div class="bt-two-col">${renderRolling(res)}${renderCorrelation(res)}</div>` +
        renderExposures(res) +
        renderDividends(res, yieldMap) +
        renderMethodology(res)
      );
    }

    async function execute(forceRefresh = false) {
      fetchCtrl?.abort();
      fetchCtrl = new AbortController();
      const localSignal = AbortSignal.any([signal, fetchCtrl.signal]);

      const errEl = container.querySelector('#bt-error');
      const setErr = msg => { if (errEl) errEl.textContent = msg; };
      setErr('');

      const weightInfo = cloneWeightsFromRows(state.rows);
      if (weightInfo.error) {
        setErr(weightInfo.error);
        return;
      }
      if (!Number.isFinite(state.amount) || state.amount < 1 || state.amount > 1e8) {
        setErr('Enter a starting amount between £1 and £100,000,000.');
        return;
      }
      if (!Number.isFinite(state.riskFreePct) || state.riskFreePct < -5 || state.riskFreePct > 25) {
        setErr('Risk-free rate must be between −5% and +25%.');
        return;
      }
      if (state.startDate && state.endDate && state.startDate >= state.endDate) {
        setErr('Start date must be earlier than end date.');
        return;
      }

      const monthly = useMonthlyFeed();
      const freq = monthly ? 12 : 252;
      ensureValidRollingWindow(freq);
      const bench = resolveBenchmark(state.benchmark, ctx);
      const benchTickers = bench ? (typeof bench === 'string' ? [bench] : Object.keys(bench.w)) : [];
      const allTickers = [...new Set([...Object.keys(weightInfo.w), ...benchTickers])];
      if (!allTickers.some(t => t !== 'CASH')) allTickers.push('SPY'); // Calendar fallback for 100% cash.

      const runWithData = data => {
        const latestAvailable = Object.values(data)
          .filter(m => m instanceof Map && m.size > 0)
          .map(m => [...m.keys()].sort().at(-1))
          .sort()[0];
        const startDate = state.startDate || (latestAvailable ? computePresetStart(latestAvailable, state.preset) : null);
        const endDate = state.endDate || null;

        return A.runBacktest({
          name: state.customised ? state.sourceName + ' (custom)' : state.sourceName,
          amount: state.amount,
          w: weightInfo.w,
          rebalance: state.rebalance,
          benchmark: bench,
          startDate,
          endDate,
          frequency: freq,
          riskFreeRate: state.riskFreePct / 100,
          rollingWindow: state.rollingWindow
        }, data);
      };

      const dataKey = (monthly ? 'm:' : 'd:') + allTickers.slice().sort().join(',');
      if (!forceRefresh && lastData && lastDataKey === dataKey) {
        try {
          paintResult(runWithData(lastData));
          return;
        } catch (err) {
          renderResultsArea(`<section class="panel empty">
            <h2>Backtest unavailable</h2>
            <p role="alert">${esc(err.message || 'Could not align price history for this selection.')}</p>
            <div class="actions">
              <button type="button" class="primary" data-bt="refresh">Retry</button>
              ${monthly ? '<button type="button" class="outline" data-bt="preset:1Y">Try 1Y daily</button>' : '<button type="button" class="outline" data-bt="preset:5Y">Try 5Y monthly</button>'}
            </div>
          </section>`);
          return;
        }
      }

      let displayed = false;
      ctx.setSource('Loading history…');
      container.setAttribute('aria-busy', 'true');
      renderResultsArea('<div class="panel empty waiting" role="status">Running historical backtest…</div>');

      try {
        const saved = !forceRefresh && P.saved(allTickers, monthly ? 'monthly' : 'daily');
        if (saved) {
          lastData = saved;
          lastDataKey = dataKey;
          const res = runWithData(saved);
          paintResult(res);
          displayed = true;
          ctx.setSource('Updating prices…');
          container.setAttribute('aria-busy', 'false');
        }
        const { data } = await P.prices(allTickers, localSignal, false, forceRefresh, monthly);
        if (localSignal.aborted) return;
        lastData = data;
        lastDataKey = dataKey;
        const res = runWithData(data);
        paintResult(res);
        ctx.setSource('Market history');
      } catch (err) {
        if (localSignal.aborted) return;
        if (displayed) {
          ctx.setSource('Saved history');
          return;
        }
        renderResultsArea(`<section class="panel empty">
          <h2>Backtest unavailable</h2>
          <p role="alert">${esc(err.message || 'Could not align price history for this selection.')}</p>
          <div class="actions">
            <button type="button" class="primary" data-bt="refresh">Retry</button>
            ${monthly ? '<button type="button" class="outline" data-bt="preset:1Y">Try 1Y daily</button>' : '<button type="button" class="outline" data-bt="preset:5Y">Try 5Y monthly</button>'}
          </div>
        </section>`);
      } finally {
        if (!localSignal.aborted) container.setAttribute('aria-busy', 'false');
      }
    }

    const onClick = async e => {
      const btn = e.target.closest('[data-bt]');
      if (!btn) return;
      const raw = btn.dataset.bt;
      const [cmd, arg] = raw.split(':');

      if (cmd === 'run') {
        execute(false);
      } else if (cmd === 'refresh') {
        execute(true);
      } else if (cmd === 'reset-source') {
        const base = resolveSource(state.sourceKey, ctx);
        state.sourceName = base.name;
        state.customised = false;
        state.rows = Object.entries(base.w).filter(([t]) => t !== 'CASH').map(([t, v]) => ({ t, v: Number(v.toFixed(4)) }));
        state.dividendStatus = 'idle';
        renderFullShell();
        execute(false);
      } else if (cmd === 'equal') {
        if (!state.rows.length) return;
        const each = Number((100 / state.rows.length).toFixed(4));
        state.rows.forEach((r, i) => {
          r.v = i === state.rows.length - 1 ? Number((100 - each * (state.rows.length - 1)).toFixed(4)) : each;
        });
        state.customised = true;
        renderFullShell();
        execute(false);
      } else if (cmd === 'add-row') {
        const sel = container.querySelector('#bt-add-select');
        const ticker = sel?.value;
        if (!ticker || !P.permitted(ticker) || state.rows.some(r => r.t === ticker)) return;
        const used = P.sum(state.rows.map(r => Number(r.v) || 0));
        const suggested = Math.max(1, Math.min(10, Number((100 - used).toFixed(1))));
        state.rows.push({ t: ticker, v: used < 100 ? suggested : 5 });
        state.customised = true;
        state.dividendStatus = 'idle';
        renderFullShell();
      } else if (cmd === 'remove-row') {
        state.rows.splice(Number(arg), 1);
        state.customised = true;
        state.dividendStatus = 'idle';
        renderFullShell();
        execute(false);
      } else if (cmd === 'preset') {
        state.preset = arg;
        state.startDate = '';
        state.endDate = '';
        state.freqMode = 'auto';
        ensureValidRollingWindow(useMonthlyFeed() ? 12 : 252);
        renderFullShell();
        execute(false);
      } else if (cmd === 'rebalance') {
        state.rebalance = arg;
        renderFullShell();
        if (lastData) {
          execute(false);
        }
      } else if (cmd === 'gunit') {
        state.growthUnit = arg;
        if (lastResult) paintResult(lastResult);
      } else if (cmd === 'rtab') {
        state.rollingTab = arg;
        if (lastResult) paintResult(lastResult);
      } else if (cmd === 'exp') {
        state.expBasis = arg;
        if (lastResult) paintResult(lastResult);
      } else if (cmd === 'csort') {
        if (state.contribSort === arg) state.contribDir = -state.contribDir;
        else { state.contribSort = arg; state.contribDir = arg === 'ticker' ? 1 : -1; }
        if (lastResult) paintResult(lastResult);
      } else if (cmd === 'load-div') {
        if (!lastResult) return;
        state.dividendStatus = 'loading';
        state.dividendError = '';
        paintResult(lastResult);
        try {
          const tickers = Object.keys(lastResult.config.w).filter(t => t !== 'CASH');
          yieldMap = await fetchTrailingYields(tickers, signal);
          if (signal.aborted) return;
          state.dividendStatus = 'loaded';
          paintResult(lastResult);
        } catch {
          if (signal.aborted) return;
          state.dividendStatus = 'error';
          state.dividendError = 'Unable to retrieve live trailing dividend yields from SethiStock.';
          paintResult(lastResult);
        }
      }
    };

    const onChange = e => {
      const id = e.target.id;
      if (id === 'bt-source') {
        state.sourceKey = e.target.value;
        const base = resolveSource(state.sourceKey, ctx);
        state.sourceName = base.name;
        state.customised = false;
        state.rows = Object.entries(base.w).filter(([t]) => t !== 'CASH').map(([t, v]) => ({ t, v: Number(v.toFixed(4)) }));
        state.dividendStatus = 'idle';
        renderFullShell();
        execute(false);
      } else if (id === 'bt-benchmark') {
        state.benchmark = e.target.value;
        execute(false);
      } else if (id === 'bt-freq') {
        state.freqMode = e.target.value;
        ensureValidRollingWindow(useMonthlyFeed() ? 12 : 252);
        renderFullShell();
        execute(false);
      } else if (id === 'bt-start' || id === 'bt-end') {
        state.startDate = container.querySelector('#bt-start')?.value || '';
        state.endDate = container.querySelector('#bt-end')?.value || '';
        if (state.startDate || state.endDate) state.preset = '';
        ensureValidRollingWindow(useMonthlyFeed() ? 12 : 252);
        renderFullShell();
        execute(false);
      } else if (id === 'bt-roll') {
        const next = Number(e.target.value);
        if (next === state.rollingWindow) return;
        state.rollingWindow = next;
        execute(false);
      } else if (id === 'bt-rf') {
        const next = Number(e.target.value);
        if (next === state.riskFreePct) return;
        state.riskFreePct = next;
        execute(false);
      } else if (id === 'bt-amount') {
        const next = Number(e.target.value);
        if (next === state.amount) return;
        state.amount = next;
        renderFullShell();
        execute(false);
      }
    };

    const onInput = e => {
      if (e.target.id === 'bt-rf') {
        const next = Number(e.target.value);
        if (Number.isFinite(next) && next >= -5 && next <= 25 && next !== state.riskFreePct) {
          state.riskFreePct = next;
          if (lastData) execute(false);
        }
        return;
      }
      if (e.target.dataset.btWeight !== undefined) {
        const idx = Number(e.target.dataset.btWeight);
        state.rows[idx].v = e.target.value === '' ? '' : Number(e.target.value);
        state.customised = true;
        const info = cloneWeightsFromRows(state.rows);
        const cashRow = container.querySelector('.bt-cash-row b');
        const track = container.querySelector('.bt-weights-box .track i');
        const err = container.querySelector('#bt-error');
        if (cashRow) {
          cashRow.className = info.error ? 'down' : '';
          cashRow.textContent = info.error
            ? 'Over 100%'
            : plainPct(info.cashPct, 1) + ' · ' + money((state.amount * info.cashPct) / 100, 0);
        }
        if (track) track.style.width = Math.min(100, Math.max(0, 100 - (info.cashPct ?? 0))) + '%';
        if (err) err.textContent = info.error || '';
      }
    };

    container.addEventListener('click', onClick);
    container.addEventListener('change', onChange);
    container.addEventListener('input', onInput);

    const cleanup = () => {
      fetchCtrl?.abort();
      resizeObs?.disconnect();
      container.removeEventListener('click', onClick);
      container.removeEventListener('change', onChange);
      container.removeEventListener('input', onInput);
    };
    signal.addEventListener('abort', cleanup, { once: true });
    activeCleanup = cleanup;

    renderFullShell();
    execute(force);
  }

  function resetState() {
    state = null;
  }

  return { mount, resetState };
})();
