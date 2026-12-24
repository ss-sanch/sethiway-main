'use strict';

const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const { execSync } = require('node:child_process');
const { buildMacroFixture, buildMissingFixture } = require('./fixtures.cjs');

const BASE_SHA = 'a3079e0196cfd2ca05afdd69acc8982d3f4608f9';
const isBaseline = process.argv.includes('--baseline');
const repoRoot = path.resolve(__dirname, '../..');

const html = isBaseline
  ? execSync(`git show ${BASE_SHA}:sethimacro.html`, { cwd: repoRoot, encoding: 'utf8', maxBuffer: 10 * 1024 * 1024 })
  : fs.readFileSync(path.join(repoRoot, 'sethimacro.html'), 'utf8');

function extractInlineScript(source) {
  const matches = [...source.matchAll(/<script(?:\s+[^>]*)?>([\s\S]*?)<\/script>/gi)];
  const inline = matches.find((m) => !/\bsrc\s*=/.test(m[0]) && m[1].includes('renderMacroData'));
  assert.ok(inline, 'Main inline script not found');
  return inline[1];
}

function makeFakeElement(id = '') {
  const classes = new Set();
  const attrs = new Map();
  let htmlContent = '';
  let textContent = '';
  return {
    id,
    style: {},
    dataset: {},
    classList: {
      add: (...names) => names.forEach((n) => classes.add(n)),
      remove: (...names) => names.forEach((n) => classes.delete(n)),
      contains: (n) => classes.has(n),
      toggle: (n, force) => {
        if (typeof force === 'boolean') {
          if (force) classes.add(n);
          else classes.delete(n);
          return force;
        }
        if (classes.has(n)) {
          classes.delete(n);
          return false;
        }
        classes.add(n);
        return true;
      }
    },
    get className() { return [...classes].join(' '); },
    set className(val) {
      classes.clear();
      String(val || '').split(/\s+/).filter(Boolean).forEach((c) => classes.add(c));
    },
    set innerHTML(v) { htmlContent = String(v); },
    get innerHTML() { return htmlContent; },
    set innerText(v) { textContent = String(v); htmlContent = String(v); },
    get innerText() { return textContent; },
    set textContent(v) { textContent = String(v); htmlContent = String(v); },
    get textContent() { return textContent; },
    setAttribute: (k, v) => attrs.set(k, String(v)),
    getAttribute: (k) => attrs.get(k) ?? null,
    removeAttribute: (k) => attrs.delete(k),
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener: () => {},
    insertAdjacentElement: (_pos, el) => el,
    focus: () => {},
    closest: () => null
  };
}

function createHarness() {
  const elements = new Map();
  const plotlyCalls = [];
  const fetchCalls = [];
  const getEl = (id) => {
    if (!elements.has(id)) elements.set(id, makeFakeElement(id));
    return elements.get(id);
  };

  // Pre-seed known IDs referenced by renderMacroData
  [
    'macro-data-status', 'progress-bar', 'progress-container', 'global-loader',
    'loading-text', 'macro-dashboard-content', 'kpi-risk-val', 'kpi-risk-badge',
    'barometer-fill', 'kpi-sahm-val', 'kpi-sahm-stat', 'kpi-spread-val',
    'kpi-fed-val', 'kpi-fed-stat', 'kpi-dxy-val', 'kpi-dxy-stat',
    'timeline-past', 'timeline-future', 'regime-label', 'regime-dot',
    'regime-growth-score', 'regime-inflation-score', 'regime-growth-state',
    'regime-inflation-state', 'regime-coverage', 'regime-components',
    'cross-asset-pulse-grid', 'unemp-freshness', 'wages-freshness',
    'jolts-freshness', 'nfp-freshness', 'term-structure-note',
    'ai-executive', 'ai-jobs', 'ai-inflation', 'ai-gdp', 'ai-fx', 'ai-commodities',
    'chart-unemp', 'chart-wages', 'chart-jolts', 'chart-nfp',
    'chart-cb-rates', 'chart-spreads', 'chart-inflation', 'chart-real-yields',
    'chart-term-structure', 'chart-yield-spread', 'chart-gdp', 'chart-indpro',
    'chart-retail', 'chart-sentiment', 'chart-dxy', 'chart-gbp', 'chart-eur',
    'chart-jpy', 'chart-oil', 'chart-gold', 'chart-credit'
  ].forEach((id) => getEl(id));

  const document = {
    getElementById: (id) => getEl(id),
    createElement: (tag) => {
      const el = makeFakeElement(tag);
      Object.defineProperty(el, 'id', {
        get() { return this._id || ''; },
        set(val) { this._id = val; elements.set(val, this); }
      });
      return el;
    },
    querySelectorAll: () => [],
    addEventListener: () => {},
    activeElement: null
  };

  const sandbox = {
    console: { log: () => {}, warn: () => {}, error: () => {} },
    document,
    window: null,
    localStorage: { getItem: () => null, setItem: () => {} },
    crypto: { randomUUID: () => 'test-uuid' },
    URLSearchParams,
    Date,
    Math,
    Number,
    String,
    Array,
    Object,
    Map,
    Set,
    AbortController: class { constructor() { this.signal = {}; } abort() {} },
    setTimeout: () => 1,
    clearTimeout: () => {},
    setInterval: () => 1,
    clearInterval: () => {},
    fetch: async (url) => {
      fetchCalls.push(url);
      return { ok: false, status: 503, json: async () => ({}) };
    },
    Plotly: {
      newPlot: (id, traces, layout, config) => {
        plotlyCalls.push({ id, traces, layout, config });
      },
      purge: () => {},
      Plots: { resize: () => {} }
    }
  };
  sandbox.window = sandbox;

  const script = extractInlineScript(html);
  // Neutralise auto-init so we control exact invocations deterministically.
  const testableScript = script
    .replace(/initialiseMacro\(\);\s*/g, '')
    .replace(/initialiseMacroAI\(\);\s*/g, '');
  vm.runInNewContext(testableScript, sandbox, { filename: 'sethimacro-inline.js' });

  return { sandbox, elements, plotlyCalls, fetchCalls, script };
}

const results = [];
function test(name, fn) {
  try {
    fn();
    results.push({ name, ok: true });
    console.log(`PASS: ${name}`);
  } catch (err) {
    results.push({ name, ok: false, error: err.message });
    console.log(`FAIL: ${name} -> ${err.message}`);
  }
}

test('1. Inline script parses cleanly', () => {
  const script = extractInlineScript(html);
  new vm.Script(script, { filename: 'sethimacro-inline.js' });
});

test('2. Pillar headers use vertical centring on lg+ screens', () => {
  const starts = (html.match(/lg:items-start/g) || []).length;
  assert.equal(starts, 0, `Found ${starts} occurrences of lg:items-start in pillar headers`);
  assert.match(html, /class="[^"]*\bmacro-pillar-header\b/, 'Expected .macro-pillar-header class');
});

test('3. No small grey boxes in chart metric strips', () => {
  const { sandbox, elements } = createHarness();
  sandbox.renderMacroData(buildMacroFixture(), 'live');
  const stripHtml = elements.get('chart-unemp-metric-strip')?.innerHTML || '';
  const wageHtml = elements.get('chart-wages-metric-strip')?.innerHTML || '';
  assert.ok(stripHtml.length > 0, 'chart-unemp metric strip missing');
  assert.ok(wageHtml.length > 0, 'chart-wages metric strip missing');
  assert.doesNotMatch(stripHtml, /bg-gray-50|border-gray-200|rounded-lg/, 'Small grey box classes still present on unemployment strip');
  assert.doesNotMatch(wageHtml, /bg-gray-50|border-gray-200|rounded-lg/, 'Small grey box classes still present on wages strip');
  assert.doesNotMatch(stripHtml, /· aligned/i, 'Repeated "aligned" pill label still present on each country');
  assert.doesNotMatch(wageHtml, />Wages</i, 'Duplicate "Wages" label still present under US Wage Growth title');
});

test('4. Adjacent chart margins match and legend has safe top margin', () => {
  const { sandbox, plotlyCalls } = createHarness();
  sandbox.renderMacroData(buildMacroFixture(), 'live');
  const byId = new Map(plotlyCalls.map((c) => [c.id, c]));
  const unemp = byId.get('chart-unemp');
  const wages = byId.get('chart-wages');
  const jolts = byId.get('chart-jolts');
  const nfp = byId.get('chart-nfp');
  assert.ok(unemp && wages && jolts && nfp, 'Missing one of the four labour charts');
  assert.deepEqual(unemp.layout.margin, wages.layout.margin, 'Unemp and Wages margins differ');
  assert.deepEqual(jolts.layout.margin, nfp.layout.margin, 'JOLTS and NFP margins differ');
  assert.ok(unemp.layout.margin.t >= 34, `Legend top margin too small (${unemp.layout.margin.t}px)`);
  assert.equal(unemp.layout.legend?.xanchor, 'center', 'Legend should be centred');
  assert.equal(unemp.config?.responsive, true, 'Plotly responsive config missing');
});

test('5. Labour and inflation period controls exist and filter without network calls', () => {
  const { sandbox, plotlyCalls, fetchCalls } = createHarness();
  assert.equal(typeof sandbox.setMacroPeriod, 'function', 'setMacroPeriod helper missing');
  const fixture = buildMacroFixture();
  sandbox.window.__macroSnapshotData = fixture;
  sandbox.renderMacroData(fixture, 'live');
  const allUnempCount = plotlyCalls.filter((c) => c.id === 'chart-unemp').at(-1).traces[0].x.length;
  const allInflationCount = plotlyCalls.filter((c) => c.id === 'chart-inflation').at(-1).traces[0].x.length;

  fetchCalls.length = 0;
  sandbox.setMacroPeriod('jobs', '1Y');
  const y1Unemp = plotlyCalls.filter((c) => c.id === 'chart-unemp').at(-1);
  assert.ok(y1Unemp.traces[0].x.length < allUnempCount, '1Y filter did not shorten unemployment series');
  assert.ok(y1Unemp.traces[0].x.length >= 12 && y1Unemp.traces[0].x.length <= 13, `Unexpected 1Y count: ${y1Unemp.traces[0].x.length}`);
  assert.deepEqual(y1Unemp.traces[0].x, y1Unemp.traces[1].x, 'US and UK unemployment dates lost alignment');
  assert.deepEqual(y1Unemp.traces[0].x, y1Unemp.traces[2].x, 'US and DE unemployment dates lost alignment');

  sandbox.setMacroPeriod('inflation', '3Y');
  const y3Inf = plotlyCalls.filter((c) => c.id === 'chart-inflation').at(-1);
  assert.ok(y3Inf.traces[0].x.length < allInflationCount, '3Y filter did not shorten inflation series');
  assert.ok(y3Inf.traces[0].x.length >= 36 && y3Inf.traces[0].x.length <= 37, `Unexpected 3Y inflation count: ${y3Inf.traces[0].x.length}`);
  assert.equal(fetchCalls.length, 0, 'Changing chart period made network requests');
});

test('6. Leap-year boundary and ascending/descending series sorting', () => {
  const { sandbox } = createHarness();
  assert.equal(typeof sandbox.sliceSeriesByPeriod, 'function', 'sliceSeriesByPeriod helper missing');
  const rows = [
    { date: '2023-02-27', value: 1 },
    { date: '2023-02-28', value: 2 },
    { date: '2024-02-29', value: 3 }
  ];
  const sliced = sandbox.sliceSeriesByPeriod(rows, '1Y');
  assert.equal(sliced[0].date, '2023-02-28', `Expected 2023-02-28 start, got ${sliced[0]?.date}`);
  assert.equal(sliced.at(-1).date, '2024-02-29');

  const ascending = [{ date: '2026-01-01', value: 1 }, { date: '2026-02-01', value: 2 }];
  const descending = [{ date: '2026-02-01', value: 2 }, { date: '2026-01-01', value: 1 }];
  assert.deepEqual(sandbox.sortedMacroSeries(ascending), sandbox.sortedMacroSeries(descending));
});

test('7. Missing series render calm empty states without throwing', () => {
  const { sandbox, elements } = createHarness();
  const missing = buildMissingFixture();
  sandbox.renderMacroData(missing, 'partial');
  assert.match(elements.get('chart-unemp').innerHTML, /unavailable/i, 'Missing unemployment country showed no empty message');
  assert.match(elements.get('chart-wages').innerHTML, /unavailable/i, 'Missing wages showed no empty message');
  assert.match(elements.get('chart-term-structure').innerHTML, /unavailable/i, 'Empty term structure showed no empty message');
  assert.match(elements.get('chart-inflation').innerHTML, /unavailable/i, 'Missing inflation showed no empty message');
});

test('8. Cached warning retains age and never disguises cached data as live', () => {
  const { sandbox, elements } = createHarness();
  const twoHoursAgo = new Date(Date.now() - 2 * 3600 * 1000).toISOString();
  sandbox.window.__macroSnapshotTimestamp = twoHoursAgo;
  sandbox.renderMacroData(buildMacroFixture(), 'cached', twoHoursAgo);
  const cachedText = elements.get('macro-data-status').innerHTML;
  assert.match(cachedText, /Cached/i);
  assert.match(cachedText, /2h ago/i);
  assert.doesNotMatch(cachedText, /Live data/i);

  sandbox.setMacroDataStatus('partial', twoHoursAgo);
  const partialText = elements.get('macro-data-status').innerHTML;
  assert.match(partialText, /2h ago/i, 'Partial fallback lost cached age timestamp');
  assert.doesNotMatch(partialText, /Live data/i);
});

test('9. Duplicate labels removed from single-series metric strips', () => {
  const { sandbox, elements } = createHarness();
  sandbox.renderMacroData(buildMacroFixture(), 'live');
  assert.doesNotMatch(elements.get('chart-jolts-metric-strip').innerHTML, />Openings</i);
  assert.doesNotMatch(elements.get('chart-indpro-metric-strip').innerHTML, />YoY</i);
  assert.doesNotMatch(elements.get('chart-retail-metric-strip').innerHTML, />YoY</i);
  assert.doesNotMatch(elements.get('chart-dxy-metric-strip').innerHTML, />Broad USD</i);
  assert.doesNotMatch(elements.get('chart-oil-metric-strip').innerHTML, />WTI</i);
  assert.doesNotMatch(elements.get('chart-gold-metric-strip').innerHTML, />Gold</i);
  assert.doesNotMatch(elements.get('chart-credit-metric-strip').innerHTML, />HY OAS</i);
});

test('10. Regime calculation preserved on synthetic fixture', () => {
  const { sandbox } = createHarness();
  const regime = sandbox.deriveMacroRegime(buildMacroFixture());
  assert.equal(regime.available_growth_signals, 4);
  assert.equal(regime.available_inflation_signals, 3);
  assert.equal(typeof regime.growth_score, 'number');
  assert.equal(typeof regime.inflation_score, 'number');
  assert.equal(regime.partial, false);
});

const passed = results.filter((r) => r.ok).length;
console.log(`\nSummary (${isBaseline ? 'baseline ' + BASE_SHA.slice(0, 7) : 'verify'}): ${passed}/${results.length} PASS, ${results.length - passed} FAIL`);
process.exit(passed === results.length ? 0 : 1);
