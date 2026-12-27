#!/usr/bin/env node
'use strict';

/**
 * Offline Node logic checks for SW-36 (SethiStock refresh, cache hygiene and deadline helpers).
 * Extracts functions directly from sethistock.html and executes sethistock-ui-stability.js
 * against a minimal local DOM/fetch mock. No network calls.
 *
 * Usage:
 *   node tests/sw36/test_sw36_refresh_logic.cjs            # strict verification (exits 1 on failure)
 *   node tests/sw36/test_sw36_refresh_logic.cjs --baseline # reports baseline failures without failing process
 */

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const ROOT = path.resolve(__dirname, '..', '..');
const HTML = fs.readFileSync(path.join(ROOT, 'sethistock.html'), 'utf8');
const STABILITY_JS = fs.readFileSync(path.join(ROOT, 'sethistock-ui-stability.js'), 'utf8');
const FIXTURES = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'msft_fixtures.json'), 'utf8'));
const IS_BASELINE = process.argv.includes('--baseline');
const FIXED_NOW_MS = Date.parse('2026-12-24T01:56:00Z');

class FixedDate extends Date {
  constructor(...args) {
    if (args.length === 0) super(FIXED_NOW_MS);
    else super(...args);
  }
  static now() { return FIXED_NOW_MS; }
}

function extractMainScript(html) {
  const match = html.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(match, 'Could not find main inline script in sethistock.html');
  return match[1];
}

function loadHelpers() {
  const script = extractMainScript(HTML);
  const start = script.indexOf('const FULL_ANALYSIS_TIMEOUT_MS');
  const end = script.indexOf('function getSethiStockVisitorId');
  assert.ok(start > 0 && end > start, 'Could not locate helper slice in sethistock.html');
  const helperChunk = script.slice(start, end);

  const elements = new Map();
  const makeEl = (id) => ({
    id,
    textContent: '',
    innerText: '',
    innerHTML: '',
    title: '',
    dataset: {},
    classList: {
      set: new Set(),
      add(...xs) { xs.forEach(x => this.set.add(x)); },
      remove(...xs) { xs.forEach(x => this.set.delete(x)); },
      contains(x) { return this.set.has(x); }
    },
    setAttribute() {},
    removeAttribute() {}
  });
  ['_originalGetElementById'].forEach(() => {});
  const sandbox = {
    console,
    Date: FixedDate,
    Math,
    Number,
    String,
    Boolean,
    Array,
    Object,
    Intl,
    URLSearchParams,
    Error,
    AbortController,
    setTimeout,
    clearTimeout,
    performance: { now: () => 0 },
    window: { __sethiStockAnalysisSequence: 1 },
    document: {
      getElementById(id) {
        if (!elements.has(id)) elements.set(id, makeEl(id));
        return elements.get(id);
      }
    },
    _originalGetElementById(id) {
      if (!elements.has(id)) elements.set(id, makeEl(id));
      return elements.get(id);
    },
    API_URL: 'https://sethistock-api.onrender.com',
    SNAPSHOT_API_URL: 'https://example.invalid/snapshot',
    SNAPSHOT_API_KEY: 'synthetic',
    fetch: async () => { throw new Error('unexpected fetch'); },
    renderOverviewStats() {},
    injectFinancialHTML() {},
    drawFinancials() {},
    normaliseChartData: (d) => d || { dates: [], opens: [], highs: [], lows: [], closes: [] },
    rememberChart() {},
    renderPeriodReturn() {},
    drawPriceChart() {},
    loadInsiders() {},
    calibrateMacroBridge() {},
    calculateDCF() {},
    updateWatchlistBtn() {},
    state: { ticker: 'MSFT', period: '1y', interval: '1d', price: 0, fcf: 0, shares: 0, stats: null, chartData: null },
    CustomEvent: function(type, init) { this.type = type; this.detail = init?.detail; }
  };
  sandbox.window.dispatchEvent = () => {};
  vm.createContext(sandbox);
  // Stop right before the top-level window.__sethiStockWakeProbe call.
  const trimmed = helperChunk.replace(/window\.__sethiStockWakeProbeStartedAt[\s\S]*?(?=const sleep =)/, '');
  vm.runInContext(trimmed, sandbox);
  return sandbox;
}

function loadStabilityWithMockFetch(mockFetchImpl) {
  class FakeResponse {
    constructor(body, init = {}) {
      this._body = String(body ?? '');
      this.status = init.status ?? 200;
      this.statusText = init.statusText ?? 'OK';
      this.ok = this.status >= 200 && this.status < 300;
      this.headers = new Map(Object.entries(init.headers || {}));
    }
    clone() { return new FakeResponse(this._body, { status: this.status, statusText: this.statusText, headers: Object.fromEntries(this.headers) }); }
    async text() { return this._body; }
    async json() { return JSON.parse(this._body); }
  }
  const windowObj = {
    fetch: mockFetchImpl,
    addEventListener() {},
    Plotly: null
  };
  const docObj = {
    readyState: 'complete',
    head: { appendChild() {} },
    getElementById() { return null; },
    createElement() { return { id: '', textContent: '', dataset: {} }; },
    addEventListener() {}
  };
  const sandbox = {
    console,
    Date: FixedDate,
    Math,
    Number,
    String,
    Boolean,
    Array,
    Object,
    Set,
    Map,
    JSON,
    RegExp,
    encodeURIComponent,
    setTimeout: () => 0,
    clearTimeout() {},
    setInterval: () => 0,
    clearInterval() {},
    MutationObserver: function() { this.observe = () => {}; },
    Response: FakeResponse,
    window: windowObj,
    document: docObj
  };
  vm.createContext(sandbox);
  vm.runInContext(STABILITY_JS, sandbox);
  return { window: windowObj, FakeResponse };
}

const results = [];
async function check(name, fn) {
  try {
    await fn();
    results.push({ name, passed: true });
    console.log(`[PASS] ${name}`);
  } catch (err) {
    results.push({ name, passed: false, error: err.message });
    console.log(`[FAIL] ${name}: ${err.message}`);
  }
}

(async () => {
  const h = loadHelpers();

  await check('timeout_constants_not_extended', () => {
    const t = vm.runInContext('({ full: FULL_ANALYSIS_TIMEOUT_MS, wake: SERVER_WAKE_TIMEOUT_MS, quote: QUOTE_TIMEOUT_MS })', h);
    assert.strictEqual(t.full, 12000);
    assert.strictEqual(t.wake, 8000);
    assert.strictEqual(t.quote, 8000);
  });

  await check('fetchJsonWithDeadline_reports_accurate_12s_budget', async () => {
    h.fetch = (url, opts) => new Promise((_, reject) => {
      opts.signal.addEventListener('abort', () => {
        const e = new Error('aborted');
        e.name = 'AbortError';
        reject(e);
      });
    });
    let caught = null;
    try {
      await h.fetchJsonWithDeadline('https://example.invalid/api/stock/MSFT', {}, 20);
    } catch (err) {
      caught = err;
    }
    assert.ok(caught, 'Expected timeout error');
    assert.strictEqual(caught.code, 'ANALYSIS_TIMEOUT');
    assert.ok(!/30-second/i.test(caught.message), `Stale 30-second budget message: ${caught.message}`);
    assert.ok(/1-second budget/i.test(caught.message), `Expected dynamic budget message for 20ms timeout: ${caught.message}`);
    assert.ok(/const budgetSeconds = Math\.max\(1, Math\.round\(timeoutMs \/ 1000\)\);/.test(HTML),
      'Expected timeout message to compute budgetSeconds dynamically from timeoutMs');
  });

  await check('isCachedOrStalePayload_detects_all_stale_flags', () => {
    assert.strictEqual(h.isCachedOrStalePayload({ cached: true }), true);
    assert.strictEqual(h.isCachedOrStalePayload({ is_cached: true }), true);
    assert.strictEqual(h.isCachedOrStalePayload({ served_from_cache: true }), true);
    assert.strictEqual(h.isCachedOrStalePayload({ stale: true }), true);
    assert.strictEqual(h.isCachedOrStalePayload({ is_stale: true }), true);
    assert.strictEqual(h.isCachedOrStalePayload({ source: 'snapshot' }), true);
    assert.strictEqual(h.isCachedOrStalePayload({ _meta: { source: 'cached' } }), true);
    assert.strictEqual(h.isCachedOrStalePayload(FIXTURES.msft_stock_live), false);
  });

  await check('resolveAnalysisMarketState_preserves_live_quote_over_cached_analysis', () => {
    const priorLive = {
      price: 431.20,
      change: 5.40,
      pctChange: 1.27,
      isCached: false,
      timestamp: '2026-12-24T01:55:00Z',
      unknownQuoteTime: false
    };
    const resolved = h.resolveAnalysisMarketState({
      analysisPayload: FIXTURES.msft_stock_cached_flag,
      priorQuoteState: priorLive
    });
    assert.strictEqual(resolved.price, 431.20, `Cached analysis overwrote live quote price: ${resolved.price}`);
    assert.strictEqual(resolved.isCached, false, 'Cached analysis downgraded live quote to cached');
    assert.strictEqual(resolved.timestamp, '2026-12-24T01:55:00Z');
  });

  await check('resolveAnalysisMarketState_preserves_cached_timestamp_when_analysis_price_missing', () => {
    const priorCached = {
      price: 408.50,
      change: -2.10,
      pctChange: -0.51,
      isCached: true,
      timestamp: '2026-12-20T10:30:00Z',
      unknownQuoteTime: false
    };
    const resolved = h.resolveAnalysisMarketState({
      analysisPayload: { current_price: 0, chart_updated_at: '2026-12-24T01:59:00Z' },
      priorQuoteState: priorCached
    });
    assert.strictEqual(resolved.price, 408.50);
    assert.strictEqual(resolved.isCached, true);
    assert.strictEqual(resolved.mode, 'cached-fallback');
    assert.strictEqual(resolved.timestamp, '2026-12-20T10:30:00Z');
  });

  await check('resolveAnalysisMarketState_marks_cached_complete_when_analysis_has_is_cached', () => {
    const resolved = h.resolveAnalysisMarketState({
      analysisPayload: FIXTURES.msft_stock_cached_flag,
      priorQuoteState: null
    });
    assert.strictEqual(resolved.isCached, true);
    assert.strictEqual(resolved.mode, 'cached-complete');
    assert.strictEqual(resolved.timestamp, '2026-12-20T10:30:00Z');
  });

  await check('stability_cache_rejects_is_cached_and_snapshot_source', async () => {
    let calls = 0;
    const { window: w, FakeResponse } = loadStabilityWithMockFetch(async () => {
      calls += 1;
      const body = calls === 1 ? FIXTURES.msft_stock_cached_flag : FIXTURES.msft_stock_live;
      return new FakeResponse(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' } });
    });
    await w.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
    const second = await (await w.fetch('https://sethistock-api.onrender.com/api/stock/MSFT')).json();
    assert.strictEqual(calls, 2, `Expected cached payload not to be stored; calls=${calls}`);
    assert.strictEqual(second.current_price, 431.20);
  });

  await check('stability_clearResponseCache_respects_ticker_boundary', async () => {
    let calls = 0;
    const { window: w, FakeResponse } = loadStabilityWithMockFetch(async () => {
      calls += 1;
      return new FakeResponse(JSON.stringify(FIXTURES.msft_stock_live), { status: 200, headers: { 'content-type': 'application/json' } });
    });
    await w.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
    w.SethiStockClearResponseCache('MS');
    await w.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
    assert.strictEqual(calls, 1, `Clearing prefix ticker MS should not evict MSFT cache; calls=${calls}`);
    w.SethiStockClearResponseCache('MSFT');
    await w.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
    assert.strictEqual(calls, 2, `Clearing MSFT must evict MSFT cache; calls=${calls}`);
  });

  await check('static_source_no_blocking_wake_gate', () => {
    assert.ok(!/if\s*\(\s*shouldGateForServer\s*\)\s*\{[\s\S]{0,600}await new Promise/.test(HTML),
      'Main submit flow still blocks live requests behind shouldGateForServer wake promise');
  });

  await check('static_source_no_duplicate_chart_retry', () => {
    assert.ok(!/chartPromise\.then\(\(\)\s*=>\s*\{[\s\S]{0,220}fetchChart\(/.test(HTML),
      'Duplicate chartPromise.then -> fetchChart retry still present');
  });

  await check('static_source_no_serial_snapshot_gate', () => {
    assert.ok(!/const cachedSnapshot = await cachedSnapshotPromise;/.test(HTML),
      'Main submit flow still awaits snapshot serially before starting live quote/stock');
  });

  await check('static_source_no_unabortable_snapshot_macro_bridge', () => {
    const hydrateSlice = HTML.slice(HTML.indexOf('function hydrateCachedSnapshot'), HTML.indexOf('async function probeRenderState'));
    assert.ok(!/calibrateMacroBridge\(analysisSequence\)/.test(hydrateSlice),
      'hydrateCachedSnapshot still triggers un-abortable duplicate calibrateMacroBridge');
  });

  const passed = results.filter(r => r.passed).length;
  const failed = results.length - passed;
  console.log(`SW-36 NODE SUMMARY: ${passed}/${results.length} passed, ${failed} failed`);
  if (!IS_BASELINE && failed > 0) process.exit(1);
})();
