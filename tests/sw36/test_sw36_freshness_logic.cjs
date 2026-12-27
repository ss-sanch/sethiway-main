#!/usr/bin/env node
'use strict';

/**
 * SW-36 revision Node VM regression checks against SW-63 synthetic fixtures and SW-25 clock guards.
 *
 * Fixed clock: 2026-12-26T14:00:00Z (Boxing Day; latest completed US/UK trading session is 2026-12-24).
 * Zero network calls, zero live data, zero secrets.
 */

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..', '..');
const HTML = fs.readFileSync(path.join(ROOT, 'sethistock.html'), 'utf8');
const STABILITY_JS = fs.readFileSync(path.join(ROOT, 'sethistock-ui-stability.js'), 'utf8');
const FIXTURES = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'sw63_stock_freshness_fixtures.json'), 'utf8'));
const MIDDAY_FIXTURES = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'sw36_midday_freshness_fixtures.json'), 'utf8'));
const FIXED_NOW_MS = Date.parse('2026-12-26T14:00:00Z');
const MIDDAY_NOW_MS = Date.parse(MIDDAY_FIXTURES.meta.midday_clock_utc);

function extractBetween(source, startMarker, endMarker) {
  const start = source.indexOf(startMarker);
  assert.notEqual(start, -1, `Missing start marker: ${startMarker}`);
  const end = source.indexOf(endMarker, start);
  assert.notEqual(end, -1, `Missing end marker: ${endMarker}`);
  return source.slice(start, end);
}

function buildStockContext(nowMs = FIXED_NOW_MS) {
  const constantsSlice = extractBetween(
    HTML,
    'const FULL_ANALYSIS_TIMEOUT_MS',
    'function hideErrorBanner()'
  );
  const fetchSlice = extractBetween(
    HTML,
    'async function fetchJsonWithRetry(url, options = {}, retries = 1)',
    'function getSethiStockVisitorId()'
  );

  const elements = new Map();
  const makeEl = (id) => ({
    id,
    textContent: '',
    innerText: '',
    innerHTML: '',
    title: '',
    dataset: {},
    className: '',
    classList: {
      _set: new Set(),
      add(...cls) { cls.forEach(c => this._set.add(c)); },
      remove(...cls) { cls.forEach(c => this._set.delete(c)); },
      contains(c) { return this._set.has(c); }
    },
    setAttribute(name, val) { if (name === 'title') this.title = String(val); },
    removeAttribute(name) { if (name === 'title') this.title = ''; }
  });
  ['market-data-label', 'market-data-status', 'display-change', 'display-pct'].forEach(id => {
    elements.set(id, makeEl(id));
  });

  class FixedDate extends Date {
    constructor(...args) {
      if (args.length === 0) super(nowMs);
      else super(...args);
    }
    static now() { return nowMs; }
  }

  const sandbox = {
    console,
    Date: FixedDate,
    Intl,
    Number,
    String,
    Boolean,
    Array,
    Object,
    Math,
    Set,
    Map,
    RegExp,
    URLSearchParams,
    AbortController,
    Error,
    setTimeout,
    clearTimeout,
    Promise,
    _originalGetElementById: (id) => elements.get(id) || null,
    document: { getElementById: (id) => elements.get(id) || null },
    fetch: async () => { throw new Error('unexpected fetch'); },
    __elements: elements
  };
  vm.createContext(sandbox);
  vm.runInContext(
    `const sleep = (ms) => new Promise(r => setTimeout(r, ms));\n${constantsSlice}\n${fetchSlice}`,
    sandbox,
    { filename: 'sethistock-sw36-revision.vm.js' }
  );
  return sandbox;
}

function buildStabilityContext(initialFetch, nowMs = FIXED_NOW_MS) {
  class FixedDate extends Date {
    constructor(...args) {
      if (args.length === 0) super(nowMs);
      else super(...args);
    }
    static now() { return nowMs; }
  }
  const fakeEl = () => ({
    id: '',
    textContent: '',
    innerHTML: '',
    dataset: {},
    style: {},
    classList: { add() {}, remove() {}, contains() { return false; } },
    appendChild() {},
    addEventListener() {},
    querySelector() { return null; },
    querySelectorAll() { return []; },
    closest() { return null; }
  });
  const fakeDocument = {
    readyState: 'complete',
    head: fakeEl(),
    body: fakeEl(),
    getElementById() { return null; },
    createElement() { return fakeEl(); },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    addEventListener() {}
  };
  const fakeWindow = {
    fetch: initialFetch,
    location: { pathname: '/sethistock.html', search: '', hash: '' },
    addEventListener() {}
  };
  const sandbox = {
    window: fakeWindow,
    document: fakeDocument,
    Response,
    Headers,
    URL,
    URLSearchParams,
    Map,
    Set,
    RegExp,
    Date: FixedDate,
    JSON,
    Number,
    String,
    Boolean,
    Array,
    Object,
    Promise,
    setInterval: () => 1,
    clearInterval() {},
    setTimeout,
    clearTimeout,
    console,
    encodeURIComponent
  };
  vm.createContext(sandbox);
  vm.runInContext(STABILITY_JS, sandbox, { filename: 'sethistock-ui-stability.vm.js' });
  return sandbox;
}

const checks = [];
async function test(id, fn) {
  try {
    await fn();
    checks.push({ id, passed: true });
    console.log(`[PASS] ${id}`);
  } catch (err) {
    checks.push({ id, passed: false, error: err.message });
    console.log(`[FAIL] ${id}: ${err.message}`);
  }
}

(async () => {
  await test('freshness_classifier_detects_stale_fallback_delayed_and_old_ts', () => {
    const ctx = buildStockContext();
    const nonLivePayloads = [
      { label: 'source=stale', p: FIXTURES.tickers.NVDA.unflagged_stale_source_analysis },
      { label: 'meta.source=stale', p: { current_price: 100, _meta: { source: 'stale' } } },
      { label: 'source=fallback', p: { current_price: 100, source: 'fallback' } },
      { label: 'meta.source=fallback', p: { current_price: 100, _meta: { source: 'fallback' } } },
      { label: 'is_fallback=true', p: { current_price: 100, is_fallback: true } },
      { label: 'fallback=true', p: { current_price: 100, fallback: true } },
      { label: 'source=delayed', p: { current_price: 100, source: 'delayed' } },
      { label: 'meta.source=delayed', p: FIXTURES.tickers['AZN.L'].live_quote_gbp_pence },
      { label: 'delayed=true', p: { current_price: 100, delayed: true } },
      { label: 'meta.is_delayed=true', p: { current_price: 100, _meta: { is_delayed: true } } },
      { label: 'source=historical', p: { current_price: 100, _meta: { source: 'historical' } } },
      { label: 'client_cache=true', p: { current_price: 100, _meta: { client_cache: true, source: 'live' } } },
      { label: '8d_old_unflagged_ts', p: { current_price: 100, quote_updated_at: '2026-12-18T16:30:00Z', _meta: { source: 'live' } } },
      { label: 'future_2099_ts', p: FIXTURES.tickers.NVDA.future_quote },
      { label: 'impossible_2026_02_31_ts', p: FIXTURES.tickers.NVDA.invalid_date_analysis },
      { label: 'cached_chart', p: FIXTURES.tickers.NVDA.cached_chart }
    ];
    for (const item of nonLivePayloads) {
      assert.equal(ctx.isCachedOrStalePayload(item.p), true, `Expected non-live for ${item.label}`);
    }
    assert.equal(ctx.isCachedOrStalePayload(FIXTURES.tickers.MSFT.live_quote), false, 'Fresh MSFT quote must be live');
    const holidayCloseKind = ctx.getPayloadFreshnessKind({
      current_price: 100,
      quote_updated_at: '2026-12-24T16:35:00Z',
      _meta: { source: 'live', served_from_cache: false }
    });
    assert.equal(holidayCloseKind, 'last_close', 'Holiday weekend close (45h old) must be last_close, never live');
    assert.equal(ctx.isCachedOrStalePayload({
      current_price: 100,
      quote_updated_at: '2026-12-24T16:35:00Z',
      _meta: { source: 'live', served_from_cache: false }
    }), true, 'Holiday weekend close (45h old) must not be treated as live');
  });

  await test('sw25_clock_guards_reject_future_skew_rollover_and_numeric_dates', () => {
    const ctx = buildStockContext();
    assert.equal(ctx.isPlausibleQuoteTimestamp('2026-12-26T14:05:00Z'), true, '+5m clock skew allowed');
    assert.equal(ctx.formatSnapshotAge('2026-12-26T14:05:00Z'), '', 'Future +5m must never say just now');
    assert.equal(ctx.isPlausibleQuoteTimestamp('2026-12-26T14:05:01Z'), false, '+5m1s rejected');
    assert.equal(ctx.isPlausibleQuoteTimestamp('2026-12-26T15:00:00Z'), false, '+1h rejected');
    assert.equal(ctx.isPlausibleQuoteTimestamp(FIXTURES.meta.future_timestamp), false, '2099 rejected');
    assert.equal(ctx.formatMarketTimestamp(FIXTURES.meta.future_timestamp), '', '2099 formatted blank');

    for (const bad of ['2026-02-29T10:00:00Z', '2026-02-30T10:00:00Z', '2026-02-31T10:00:00Z', '2026-13-01T00:00:00Z', '2026', '12345', 12345]) {
      assert.equal(ctx.isValidTimestampValue(bad), false, `Expected invalid timestamp: ${String(bad)}`);
    }
    assert.equal(ctx.isValidTimestampValue('2024-02-29T10:00:00Z'), true, 'Leap day 2024-02-29 must be valid');

    const badWithFallback = {
      current_price: 145.0,
      quote_updated_at: '2099-01-01T00:00:00Z',
      fetched_at: '2026-12-26T13:55:00Z',
      cached_at: '2026-12-26T13:50:00Z'
    };
    assert.equal(ctx.extractPayloadTimestamp(badWithFallback), null, 'Invalid primary quote ts must not fall through to fetched_at/cached_at');
    assert.equal(ctx.hasQuoteTimestampField(badWithFallback), true, 'hasQuoteTimestampField must report provided invalid ts');

    const snapNoQuoteTs = {
      ticker: 'MSFT',
      analysis_updated_at: '2026-12-20T10:30:00Z',
      chart_updated_at: '2026-12-20T10:30:00Z',
      updated_at: '2026-12-20T10:30:00Z',
      quote_payload: { ticker: 'MSFT', current_price: 408.5 }
    };
    assert.equal(ctx.extractPayloadTimestamp(snapNoQuoteTs.quote_payload, snapNoQuoteTs), null, 'Must never substitute chart/analysis time for quote time');
  });

  await test('status_chip_never_renders_live_for_old_future_or_impossible_timestamps', () => {
    const ctx = buildStockContext();
    const chip = ctx.__elements.get('market-data-status');
    const label = ctx.__elements.get('market-data-label');

    ctx.setMarketDataStatus('live', FIXTURES.meta.future_timestamp);
    assert.ok(!/live/i.test(chip.textContent + chip.innerHTML), `Future rendered Live: ${chip.textContent}`);
    assert.ok(!/2099/.test(chip.textContent + chip.innerHTML), 'Future year 2099 must not appear');
    assert.equal(chip.dataset.timestamp, undefined, 'Future must clear data-timestamp');
    assert.equal(chip.dataset.statusMode, 'unverified');
    assert.equal(label.textContent, 'Unverified Data');

    ctx.setMarketDataStatus('live', null);
    assert.ok(!/live/i.test(chip.textContent + chip.innerHTML), 'null timestamp must never render Live');
    assert.equal(chip.dataset.statusMode, 'unverified');
    assert.equal(chip.textContent, 'Quote time unknown');

    ctx.setMarketDataStatus('live', '   ');
    assert.ok(!/live/i.test(chip.textContent + chip.innerHTML), 'blank timestamp must never render Live');
    assert.equal(chip.dataset.statusMode, 'unverified');

    ctx.setMarketDataStatus('live', '2026-12-24T16:00:00Z');
    assert.ok(!/live/i.test(chip.textContent + chip.innerHTML), 'Holiday close must never render Live');
    assert.equal(chip.dataset.statusMode, 'last-close');
    assert.ok(/Last close · 24 Dec 2026, 16:00 UTC/.test(chip.textContent));

    ctx.setMarketDataStatus('live', FIXTURES.meta.invalid_calendar_timestamp);
    assert.ok(!/live/i.test(chip.textContent + chip.innerHTML), 'Impossible date rendered Live');
    assert.ok(!/03 Mar/i.test(chip.textContent + chip.innerHTML), 'Impossible date rolled over to 03 Mar');
    assert.equal(chip.dataset.timestamp, undefined, 'Impossible date must clear data-timestamp');

    ctx.setMarketDataStatus('live', FIXTURES.meta.stale_timestamp);
    assert.ok(!/live/i.test(chip.textContent + chip.innerHTML), '8d-old timestamp rendered Live');
    assert.equal(chip.dataset.statusMode, 'stale');
    assert.ok(/Stale/i.test(chip.textContent));

    ctx.setMarketDataStatus('price-live-partial', FIXTURES.meta.fresh_quote_timestamp, { cachedAnalysis: true });
    assert.ok(/analytics cached/i.test(chip.textContent), 'Cached analysis partial chip must match warning banner copy');

    ctx.setMarketDataStatus('live', FIXTURES.meta.fresh_quote_timestamp);
    assert.equal(chip.dataset.statusMode, 'live');
    assert.ok(/Live · 26 Dec 2026, 13:59 UTC/.test(chip.innerHTML));
  });

  await test('repeat_cache_replay_marks_header_and_body_and_no_store_refetches', async () => {
    let networkHits = 0;
    const fakeFetch = async () => {
      networkHits += 1;
      return new Response(
        JSON.stringify({
          ticker: 'AAPL',
          current_price: networkHits === 1 ? 248.6 : 251.1,
          quote_updated_at: '2026-12-26T13:58:00Z',
          _meta: { served_from_cache: false, source: 'live' }
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      );
    };
    const stability = buildStabilityContext(fakeFetch);
    const helpers = buildStockContext();

    const first = await stability.window.fetch('https://sethistock-api.onrender.com/api/stock/AAPL');
    const firstJson = await first.json();
    assert.equal(first.headers.has('x-sethistock-client-cache'), false);
    assert.equal(helpers.isCachedOrStalePayload(firstJson), false);

    const second = await stability.window.fetch('https://sethistock-api.onrender.com/api/stock/AAPL');
    assert.equal(second.headers.get('x-sethistock-client-cache'), 'hit');
    const secondJson = await second.json();
    assert.equal(secondJson.current_price, 248.6);
    assert.equal(secondJson.is_cached, true);
    assert.equal(secondJson._meta.client_cache, true);
    assert.equal(secondJson._meta.source, 'cache');
    assert.equal(helpers.isCachedOrStalePayload(secondJson), true);

    const third = await stability.window.fetch('https://sethistock-api.onrender.com/api/stock/AAPL', { cache: 'no-store' });
    const thirdJson = await third.json();
    assert.equal(networkHits, 2);
    assert.equal(thirdJson.current_price, 251.1);
    assert.equal(helpers.isCachedOrStalePayload(thirdJson), false);

    // Header-only replay marker must also be upgraded by fetchJsonWithRetry
    helpers.fetch = async () => new Response(
      JSON.stringify({ ticker: 'AAPL', current_price: 248.6, quote_updated_at: '2026-12-26T13:58:00Z', _meta: { source: 'live' } }),
      { status: 200, headers: { 'Content-Type': 'application/json', 'x-sethistock-client-cache': 'hit' } }
    );
    const retryPayload = await helpers.fetchJsonWithRetry('https://sethistock-api.onrender.com/api/stock/AAPL', {}, 0);
    assert.equal(helpers.isCachedOrStalePayload(retryPayload), true);
  });

  await test('stability_cache_rejects_stale_fallback_delayed_and_old_ts_and_prefix_clear', async () => {
    const cases = [
      FIXTURES.tickers.NVDA.unflagged_stale_source_analysis,
      { ticker: 'X', current_price: 100, _meta: { source: 'fallback' } },
      { ticker: 'X', current_price: 100, delayed: true },
      { ticker: 'X', current_price: 100, quote_updated_at: '2026-12-18T16:30:00Z', _meta: { source: 'live' } },
      FIXTURES.tickers.NVDA.future_quote,
      FIXTURES.tickers.NVDA.invalid_date_analysis
    ];
    for (const badPayload of cases) {
      let calls = 0;
      const ctx = buildStabilityContext(async () => {
        calls += 1;
        const body = calls === 1 ? badPayload : FIXTURES.tickers.MSFT.live_analysis;
        return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
      });
      await ctx.window.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
      await ctx.window.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
      assert.equal(calls, 2, `Non-live payload must not be cached: ${JSON.stringify(badPayload._meta || badPayload.source || badPayload.quote_updated_at)}`);
    }

    const calls = [];
    const boundaryCtx = buildStabilityContext(async (url) => {
      calls.push(url);
      return new Response(JSON.stringify(FIXTURES.tickers.MSFT.live_analysis), { status: 200, headers: { 'Content-Type': 'application/json' } });
    });
    for (const sym of ['MSFT', 'AAPL', 'NVDA', 'AZN.L']) {
      await boundaryCtx.window.fetch(`https://sethistock-api.onrender.com/api/stock/${encodeURIComponent(sym)}`);
    }
    boundaryCtx.window.SethiStockClearResponseCache('MS');
    boundaryCtx.window.SethiStockClearResponseCache('AZN');
    for (const sym of ['MSFT', 'AAPL', 'NVDA', 'AZN.L']) {
      await boundaryCtx.window.fetch(`https://sethistock-api.onrender.com/api/stock/${encodeURIComponent(sym)}`);
    }
    assert.equal(calls.length, 4);
    boundaryCtx.window.SethiStockClearResponseCache('AZN.L');
    await boundaryCtx.window.fetch('https://sethistock-api.onrender.com/api/stock/AZN.L');
    await boundaryCtx.window.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
    assert.equal(calls.length, 5);
  });

  await test('resolveAnalysisMarketState_order_newer_snapshot_stale_and_non_finite_change', () => {
    const ctx = buildStockContext();

    // Live quote survives later cached analysis
    const liveWins = ctx.resolveAnalysisMarketState({
      analysisPayload: FIXTURES.tickers.MSFT.cached_analysis,
      priorQuoteState: {
        price: 432.1, change: 3.4, pctChange: 0.79, isCached: false,
        timestamp: '2026-12-26T13:59:00Z', unknownQuoteTime: false
      }
    });
    assert.equal(liveWins.price, 432.1);
    assert.equal(liveWins.mode, 'price-live-partial');
    assert.equal(liveWins.usedCachedAnalysisWithLiveQuote, true);

    // Newer cached snapshot survives older cached analysis
    const newerSnapWins = ctx.resolveAnalysisMarketState({
      analysisPayload: FIXTURES.tickers.NVDA.older_cached_analysis,
      priorQuoteState: {
        price: 142.3, change: 2.4, pctChange: 1.72, isCached: true,
        timestamp: '2026-12-24T21:00:00Z', unknownQuoteTime: false
      }
    });
    assert.equal(newerSnapWins.price, 142.3);
    assert.equal(newerSnapWins.timestamp, '2026-12-24T21:00:00Z');
    assert.equal(newerSnapWins.keptNewerCachedQuote, true);
    assert.equal(newerSnapWins.isCached, true);

    // Stale source + change: 'N/A' stays null and stale
    const staleNvda = ctx.resolveAnalysisMarketState({
      analysisPayload: FIXTURES.tickers.NVDA.unflagged_stale_source_analysis,
      priorQuoteState: null
    });
    assert.equal(staleNvda.mode, 'stale');
    assert.equal(staleNvda.isCached, true);
    assert.equal(staleNvda.change, null);
    assert.equal(staleNvda.pctChange, null);
    const changeEl = ctx.__elements.get('display-change');
    const pctEl = ctx.__elements.get('display-pct');
    ctx.renderQuoteChange(changeEl, pctEl, staleNvda.change, staleNvda.pctChange, '$');
    assert.equal(changeEl.innerText, 'Change N/A');
    assert.ok(!/green/.test(changeEl.className + pctEl.className));

    // Delayed AZN.L never becomes live
    const delayedAzn = ctx.resolveAnalysisMarketState({
      analysisPayload: FIXTURES.tickers['AZN.L'].live_analysis_gbp_pence,
      priorQuoteState: null
    });
    assert.equal(delayedAzn.mode, 'delayed');
    assert.equal(delayedAzn.isCached, true);
    assert.equal(delayedAzn.currencyInfo.code, 'GBp');

    // Impossible date never becomes live
    const invalidDateRes = ctx.resolveAnalysisMarketState({
      analysisPayload: FIXTURES.tickers.NVDA.invalid_date_analysis,
      priorQuoteState: null
    });
    assert.equal(invalidDateRes.isCached, true);
    assert.equal(invalidDateRes.timestamp, null);
    assert.equal(invalidDateRes.unknownQuoteTime, true);
    assert.notEqual(invalidDateRes.mode, 'live');
  });

  await test('uk_currency_formatting_gbp_pence_pounds_and_unconfirmed_lse', () => {
    const ctx = buildStockContext();

    const gbpPence = ctx.resolveCurrencyInfo(FIXTURES.tickers['AZN.L'].live_quote_gbp_pence, 'AZN.L');
    assert.equal(gbpPence.code, 'GBp');
    assert.equal(ctx.formatCurrencyAmount(11420.0, gbpPence), '11,420.00p');
    assert.equal(ctx.formatPriceChange(180.0, gbpPence), '+180.00p');
    assert.equal(ctx.formatPriceChange(-180.0, gbpPence), '-180.00p');
    assert.ok(!ctx.formatCurrencyAmount(11420.0, gbpPence).includes('$'));

    const gbpPounds = ctx.resolveCurrencyInfo({ ticker: 'AZN.L', currency: 'GBP', exchange: 'LSE' }, 'AZN.L');
    assert.equal(gbpPounds.code, 'GBP');
    assert.equal(ctx.formatCurrencyAmount(114.2, gbpPounds), '£114.20');
    assert.equal(ctx.formatPriceChange(1.8, gbpPounds), '+£1.80');
    assert.ok(!ctx.formatCurrencyAmount(114.2, gbpPounds).includes('$'));

    const lseUnknown = ctx.resolveCurrencyInfo({ ticker: 'SHEL.L' }, 'SHEL.L');
    assert.equal(lseUnknown.unknown, true);
    assert.equal(ctx.formatCurrencyAmount(2560, lseUnknown), '2560.00');
    assert.ok(!ctx.formatCurrencyAmount(2560, lseUnknown).includes('$'));

    const usd = ctx.resolveCurrencyInfo(FIXTURES.tickers.MSFT.live_quote, 'MSFT');
    assert.equal(ctx.formatCurrencyAmount(432.1, usd), '$432.10');
    assert.equal(ctx.formatPriceChange(3.4, usd), '+$3.40');

    const eur = ctx.resolveCurrencyInfo({ ticker: 'ASML.AS', currency: 'EUR' }, 'ASML.AS');
    assert.equal(ctx.formatCurrencyAmount(680.5, eur), '€680.50');
    assert.equal(ctx.formatPriceChange(-5.25, eur), '-€5.25');
  });

  await test('fetchChart_and_quoteHydration_and_timeout_copy_fixes', async () => {
    assert.ok(!/rememberChart\s*\(\s*key\s*,\s*clean\s*,\s*\{\s*isLive:\s*true\s*\}\s*\)/.test(HTML), 'fetchChart must not mark charts isLive unconditionally');
    const fetchChartSlice = extractBetween(HTML, 'async function fetchChart(options = {})', 'let pendingPriceChart');
    assert.ok(/getPayloadFreshnessKind\s*\(\s*raw\s*\)/.test(fetchChartSlice), 'fetchChart must inspect raw freshness flags');
    assert.ok(/matchesActiveTicker\s*\(\s*raw\?\.ticker\s*\)/.test(fetchChartSlice), 'fetchChart must accept canonical aliases');

    const quoteThenSlice = extractBetween(HTML, 'quoteHydrationPromise = fetchJsonWithDeadline(', '.catch(() => null);');
    assert.ok(!/if\s*\(\s*fullAnalysisReady\s*\)\s*return;/.test(quoteThenSlice), 'quoteHydrationPromise must not unconditionally discard live quote after cached analysis');

    const ctx = buildStockContext();
    assert.equal(ctx.formatChartBarDate('2026-12-24'), '24 Dec 2026');
    assert.equal(ctx.formatChartBarDate('2026-02-31'), '');

    ctx.fetch = async (url, opts) => new Promise((_, reject) => {
      opts.signal.addEventListener('abort', () => {
        const e = new Error('aborted');
        e.name = 'AbortError';
        reject(e);
      }, { once: true });
    });
    const expectMsg = async (url, expectedPrefix) => {
      let msg = '';
      try { await ctx.fetchJsonWithDeadline(url, {}, 20); } catch (err) { msg = err.message; }
      assert.equal(msg, `${expectedPrefix} exceeded the 1-second budget.`);
    };
    await expectMsg('https://sethistock-api.onrender.com/api/quote/MSFT', 'Live quote request');
    await expectMsg('https://sethistock-api.onrender.com/api/chart/MSFT', 'Price chart request');
    await expectMsg('https://sethistock-api.onrender.com/api/stock/MSFT', 'Detailed analytics');
  });

  await test('midday_positive_freshness_evidence_and_fail_closed_classifier', async () => {
    const ctx = buildStockContext(MIDDAY_NOW_MS);
    const stability = buildStabilityContext(async () => { throw new Error('unexpected fetch'); }, MIDDAY_NOW_MS);
    const c = MIDDAY_FIXTURES.classifier_cases;

    // Null and non-object inputs must fail closed.
    for (const bad of [null, undefined, 'live', 100, []]) {
      assert.equal(ctx.getPayloadFreshnessKind(bad, MIDDAY_NOW_MS), 'unverified', `Expected unverified for ${String(bad)}`);
      assert.equal(ctx.isCachedOrStalePayload(bad, MIDDAY_NOW_MS), true);
    }

    // Missing, blank, whitespace, null time, fetch/cache-only time, unknown source and missing positive evidence.
    const unverifiedCases = [
      'bare_price_only',
      'blank_time',
      'whitespace_time',
      'null_time',
      'live_claim_missing_time',
      'fresh_time_without_positive_evidence',
      'fresh_time_unknown_source',
      'fetched_at_only_live_claim'
    ];
    for (const key of unverifiedCases) {
      assert.equal(ctx.getPayloadFreshnessKind(c[key], MIDDAY_NOW_MS), 'unverified', `Expected unverified for ${key}`);
      assert.equal(ctx.isCachedOrStalePayload(c[key], MIDDAY_NOW_MS), true, `Expected non-live for ${key}`);
    }
    assert.equal(ctx.getPayloadFreshnessKind(c.cached_at_only_live_claim, MIDDAY_NOW_MS), 'cached');
    assert.equal(ctx.getPayloadFreshnessKind(c.delayed_bool_overrides_live, MIDDAY_NOW_MS), 'delayed');
    assert.equal(ctx.getPayloadFreshnessKind(c.delayed_string_overrides_live, MIDDAY_NOW_MS), 'delayed');

    // Holiday/weekend previous close (24 Dec 16:00 UTC as of 27 Dec 12:00 UTC), market shut, and just past 15m live window.
    for (const key of ['holiday_close_flagged_live', 'holiday_close_unflagged', 'market_open_false_recent', 'market_status_holiday_recent', 'just_past_live_window']) {
      assert.equal(ctx.getPayloadFreshnessKind(c[key], MIDDAY_NOW_MS), 'last_close', `Expected last_close for ${key}`);
      assert.equal(ctx.isCachedOrStalePayload(c[key], MIDDAY_NOW_MS), true, `Expected non-live for ${key}`);
    }
    assert.equal(ctx.getPayloadFreshnessKind(c.stale_8d_old, MIDDAY_NOW_MS), 'stale');

    // Positive freshness evidence within the 15-minute window (+5m skew tolerance).
    for (const key of ['live_boundary_15m', 'fresh_live_quote', 'fresh_live_served_not_cached', 'fresh_skew_allowed']) {
      assert.equal(ctx.getPayloadFreshnessKind(c[key], MIDDAY_NOW_MS), 'live', `Expected live for ${key}`);
      assert.equal(ctx.isCachedOrStalePayload(c[key], MIDDAY_NOW_MS), false, `Expected live flag false for ${key}`);
    }
    assert.equal(ctx.formatSnapshotAge(MIDDAY_FIXTURES.meta.skew_allowed_timestamp), '', '+3m skew must never say just now');
    assert.equal(ctx.getPayloadFreshnessKind({
      current_price: 435.5,
      quote_updated_at: MIDDAY_FIXTURES.meta.skew_rejected_timestamp,
      _meta: { source: 'live', served_from_cache: false }
    }, MIDDAY_NOW_MS), 'unverified');

    // Verify sethistock-ui-stability.js cache gate matches fail-closed rules (never caches unverified, holiday close, delayed, or stale).
    for (const nonLiveKey of [...unverifiedCases, 'cached_at_only_live_claim', 'delayed_bool_overrides_live', 'delayed_string_overrides_live', 'holiday_close_flagged_live', 'holiday_close_unflagged', 'market_open_false_recent', 'just_past_live_window', 'stale_8d_old']) {
      let calls = 0;
      const stCtx = buildStabilityContext(async () => {
        calls += 1;
        return new Response(JSON.stringify(c[nonLiveKey]), { status: 200, headers: { 'Content-Type': 'application/json' } });
      }, MIDDAY_NOW_MS);
      await stCtx.window.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
      await stCtx.window.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
      assert.equal(calls, 2, `Stability cache must reject non-live payload: ${nonLiveKey}`);
    }
    // Fresh live payload IS cached on repeat read.
    let liveCalls = 0;
    const liveStCtx = buildStabilityContext(async () => {
      liveCalls += 1;
      return new Response(JSON.stringify(c.fresh_live_quote), { status: 200, headers: { 'Content-Type': 'application/json' } });
    }, MIDDAY_NOW_MS);
    await liveStCtx.window.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
    await liveStCtx.window.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
    assert.equal(liveCalls, 1, 'Fresh live payload should be served from repeat cache on second read');
  });

  await test('midday_dual_order_resolution_and_historical_chart_never_live', () => {
    const ctx = buildStockContext(MIDDAY_NOW_MS);
    assert.ok(!/isLive\s*:\s*!chartIsCached/.test(HTML), 'fetchChart must never set chart isLive:true');
    assert.ok(!/isLive\s*:\s*true/.test(HTML), 'No historical chart metadata should set isLive:true');

    // Holiday last close (24 Dec 16:00) over cached analysis (20 Dec 10:30)
    const lastCloseWins = ctx.resolveAnalysisMarketState({
      analysisPayload: MIDDAY_FIXTURES.msft.cached_analysis_older,
      priorQuoteState: {
        price: 432.1,
        change: 3.4,
        pctChange: 0.79,
        isCached: true,
        freshnessKind: 'last_close',
        timestamp: '2026-12-24T16:00:00Z',
        unknownQuoteTime: false
      },
      nowMs: MIDDAY_NOW_MS
    });
    assert.equal(lastCloseWins.price, 432.1);
    assert.equal(lastCloseWins.mode, 'last-close');
    assert.equal(lastCloseWins.timestamp, '2026-12-24T16:00:00Z');
    assert.equal(lastCloseWins.analyticsNote, 'analytics cached');

    // Live quote + blank-time analysis
    const liveOverBlank = ctx.resolveAnalysisMarketState({
      analysisPayload: MIDDAY_FIXTURES.msft.blank_time_analysis,
      priorQuoteState: {
        price: 435.5,
        change: 6.8,
        pctChange: 1.59,
        isCached: false,
        freshnessKind: 'live',
        timestamp: '2026-12-27T11:58:00Z',
        unknownQuoteTime: false
      },
      nowMs: MIDDAY_NOW_MS
    });
    assert.equal(liveOverBlank.price, 435.5);
    assert.equal(liveOverBlank.mode, 'price-live-partial');
    assert.equal(liveOverBlank.analyticsNote, 'analytics time unknown');

    // Standalone blank-time analysis must be unverified, never live.
    const blankOnly = ctx.resolveAnalysisMarketState({
      analysisPayload: MIDDAY_FIXTURES.msft.blank_time_analysis,
      priorQuoteState: null,
      nowMs: MIDDAY_NOW_MS
    });
    assert.equal(blankOnly.mode, 'unverified');
    assert.equal(blankOnly.isCached, true);
    assert.equal(blankOnly.timestamp, null);
    assert.equal(blankOnly.unknownQuoteTime, true);

    // Chip text for last-close with cached analytics must preserve date and never mention Live.
    const chip = ctx.__elements.get('market-data-status');
    const label = ctx.__elements.get('market-data-label');
    ctx.setMarketDataStatus(lastCloseWins.mode, lastCloseWins.timestamp, {
      analyticsNote: lastCloseWins.analyticsNote,
      nowMs: MIDDAY_NOW_MS
    });
    assert.equal(label.textContent, 'Last Close');
    assert.ok(!/live/i.test(chip.textContent + chip.innerHTML));
    assert.ok(/Last close · 24 Dec 2026, 16:00 UTC/.test(chip.textContent));
    assert.ok(/analytics cached/i.test(chip.textContent));
  });

  const passed = checks.filter(c => c.passed).length;
  const failed = checks.length - passed;
  console.log(`SW-36 FRESHNESS LOGIC SUMMARY: ${passed}/${checks.length} passed, ${failed} failed`);
  if (failed > 0) process.exit(1);
})();
