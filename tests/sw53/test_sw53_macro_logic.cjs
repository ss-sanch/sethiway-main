#!/usr/bin/env node
/**
 * SW-53 — SethiMacro consistency & vintage diagnosis (offline Node suite).
 *
 * Reads sethimacro.html directly (no app modifications) and reproduces:
 *   1. Daily-vs-monthly lookback mismatches (Broad USD, 10Y–2Y)
 *   2. Legitimate publication-lag period differences (US/UK/DE unemployment, CPI/PCE/PPI)
 *   3. Calendar-gap lookback drift (index -4 spans 4 months, labelled "3M")
 *   4. Cross-endpoint contradictions (sig.Macro_Regime vs deriveMacroRegime)
 *   5. Array-order & fallback hazards (broad_usd=[], EU_Unemp labelled Germany, ascending CPI)
 *   6. Null KPI formatting ("null%"), neutral USD colour, future clock skew
 *   7. Timezone-dependent month shift (UTC vs America/Los_Angeles)
 *   8. Modal description contradictions (#modal-spread, #modal-dxy, #modal-unemp)
 *
 * Run: node tests/sw53/test_sw53_macro_logic.cjs
 */

'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '../..');
const HTML = fs.readFileSync(path.join(ROOT, 'sethimacro.html'), 'utf8');
const FIXTURES = JSON.parse(
  fs.readFileSync(path.join(__dirname, 'fixtures/sw53-macro-fixtures.json'), 'utf8')
);

function extractInlineScript(html) {
  const m = html.match(/<!-- GLOBAL DATA ENGINE SCRIPT -->\s*<script>([\s\S]*?)<\/script>/);
  assert.ok(m, 'Could not locate inline data engine script in sethimacro.html');
  return m[1];
}

function extractFunction(src, name) {
  const re = new RegExp(`function\\s+${name}\\s*\\(`);
  const match = re.exec(src);
  assert.ok(match, `Function ${name} not found in sethimacro.html`);
  let idx = match.index;
  let braceStart = src.indexOf('{', idx);
  let depth = 0;
  for (let i = braceStart; i < src.length; i++) {
    if (src[i] === '{') depth++;
    else if (src[i] === '}') {
      depth--;
      if (depth === 0) return src.slice(idx, i + 1);
    }
  }
  throw new Error(`Unclosed braces in ${name}`);
}

const scriptSrc = extractInlineScript(HTML);
const FIXED_NOW_MS = Date.parse(FIXTURES.meta.fixedNowIso);

// Build minimal VM exposing real functions from sethimacro.html
function makeSandbox() {
  class FixedDate extends Date {
    constructor(...args) {
      if (args.length === 0) super(FIXED_NOW_MS);
      else super(...args);
    }
    static now() { return FIXED_NOW_MS; }
  }
  const fnNames = [
    'formatMacroAge',
    'sortedMacroSeries',
    'macroSeriesStats',
    'average',
    'signedText',
    'levelText',
    'directionSignal',
    'deriveMacroRegime'
  ];
  const code = fnNames.map(n => extractFunction(scriptSrc, n)).join('\n\n');
  const ctx = { Date: FixedDate, Math, Number, String, Array, Map, Set, Object, JSON, console };
  vm.createContext(ctx);
  vm.runInContext(code, ctx);
  return ctx;
}

const sb = makeSandbox();
const checks = [];

function check(id, classification, detail, fn) {
  fn();
  checks.push({ id, classification, detail, status: 'PASS' });
  console.log(`[PASS] ${id} (${classification}) — ${detail}`);
}

const freshCore = {
  jobs: FIXTURES.fresh['pillar-jobs'],
  rates: FIXTURES.fresh['pillar-rates'],
  gdp: FIXTURES.fresh['pillar-gdp'],
  fx: FIXTURES.fresh['pillar-fx'],
  sig: FIXTURES.fresh['quant-signals'],
  yieldCurveData: FIXTURES.fresh['pillar-yield-curve'],
  commData: FIXTURES.fresh['pillar-commodities']
};

const staleCore = {
  jobs: FIXTURES.stale['pillar-jobs'],
  rates: FIXTURES.stale['pillar-rates'],
  gdp: FIXTURES.stale['pillar-gdp'],
  fx: FIXTURES.stale['pillar-fx'],
  sig: FIXTURES.stale['quant-signals'],
  yieldCurveData: FIXTURES.stale['pillar-yield-curve'],
  commData: FIXTURES.stale['pillar-commodities']
};

const edgeCore = {
  jobs: FIXTURES.edge['pillar-jobs'],
  rates: FIXTURES.edge['pillar-rates'],
  gdp: FIXTURES.edge['pillar-gdp'],
  fx: FIXTURES.edge['pillar-fx'],
  sig: FIXTURES.edge['quant-signals'],
  yieldCurveData: FIXTURES.edge['pillar-yield-curve'],
  commData: FIXTURES.edge['pillar-commodities']
};

// 1. Broad USD: daily series with lookback=1 labelled "1M" vs rolling 30-day KPI
check('SW53-L01', 'DEFECT_LOOKBACK_MISMATCH', 'Broad USD daily lookback=1 gives +0.2% (1 trading day) vs +1.9% (30 calendar days)', () => {
  const s1 = sb.macroSeriesStats(freshCore.fx.broad_usd, 1);
  assert.equal(s1.latest, 126.4);
  assert.equal(s1.latestDate, '2026-12-22');
  assert.equal(s1.previous, 126.1); // 2026-12-21, 1 trading day prior!
  assert.equal(sb.signedText(s1.pct, 1, '%'), '↑ +0.2%');

  const d30 = freshCore.fx.broad_usd.find(r => r.date === '2026-11-23').value;
  const pct30 = ((s1.latest - d30) / d30) * 100;
  assert.equal(pct30.toFixed(1), '1.9');
  assert.equal(freshCore.sig.USD_Strength.status, '+1.9%');
  assert.ok(HTML.includes('change: `${pct(s)} · 1M`'), 'Expected hardcoded 1M label in chart-dxy strip');
  assert.ok(HTML.includes('rolling 30-day percentage change'), 'Expected 30-day claim in #modal-dxy');
});

// 2. 10Y-2Y: daily series with lookback=3 labelled "3M" vs actual 3M delta
check('SW53-L02', 'DEFECT_LOOKBACK_MISMATCH', '10Y–2Y daily lookback=3 gives +9bp (3 trading days) vs +40bp (3 calendar months)', () => {
  const s3 = sb.macroSeriesStats(freshCore.yieldCurveData.Inversion_Spread, 3);
  assert.equal(s3.latest, 0.28);
  assert.equal(s3.previous, 0.19); // 2026-12-17, 3 trading days prior!
  assert.equal(sb.signedText(s3.delta * 100, 0, 'bp'), '↑ +9bp');

  const oldest = freshCore.yieldCurveData.Inversion_Spread[freshCore.yieldCurveData.Inversion_Spread.length - 1];
  const delta3mBp = (s3.latest - oldest.value) * 100;
  assert.equal(Math.round(delta3mBp), 40);
  assert.ok(HTML.includes('change: `${bp(spread)} · 3M`'), 'Expected hardcoded 3M label on Inversion_Spread strip');
});

// 3. 10Y-2Y vs Term_Structure vs rates.US_10Y frequency difference
check('SW53-L03', 'LEGIT_DIFFERENT_PERIOD', 'Term_Structure 10Y (4.38% on 2026-12-22) differs from monthly rates.US_10Y (4.25% on 2026-11-01)', () => {
  const ts10 = freshCore.yieldCurveData.Term_Structure['10Y'][0];
  const ts2 = freshCore.yieldCurveData.Term_Structure['2Y'][0];
  const impliedSpread = Number((ts10.value - ts2.value).toFixed(2));
  assert.equal(impliedSpread, 0.28);
  assert.equal(ts10.value, 4.38);
  const monthly10 = sb.macroSeriesStats(freshCore.rates.US_10Y, 1);
  assert.equal(monthly10.latest, 4.25);
  assert.equal(monthly10.latestDate, '2026-11-01');
  assert.notEqual(ts10.value, monthly10.latest);
  assert.notEqual(ts10.date, monthly10.latestDate);
});

// 4. Unemployment: legitimate publication-lag difference (aligned Sep 2026 vs US Nov 2026)
check('SW53-L04', 'LEGIT_DIFFERENT_PERIOD', 'US unemployment aligned window ends Sep 2026 (4.0%) vs full US series Nov 2026 (4.2%)', () => {
  const unalignedUs = sb.macroSeriesStats(freshCore.jobs.US_Unemp, 3);
  assert.equal(unalignedUs.latest, 4.2);
  assert.equal(unalignedUs.latestDate, '2026-11-01');
  assert.equal(Number(unalignedUs.delta.toFixed(2)), 0.2);

  const maps = [freshCore.jobs.US_Unemp, freshCore.jobs.UK_Unemp, freshCore.jobs.DE_Unemp].map(rows =>
    new Map(sb.sortedMacroSeries(rows).map(r => [r.date.slice(0, 7), r.value]))
  );
  const common = [...maps[0].keys()].filter(m => maps[1].has(m) && maps[2].has(m)).sort();
  assert.equal(common[common.length - 1], '2026-09');
  assert.equal(maps[0].get('2026-09'), 4.0);
  const priorMonth = common[Math.max(0, common.length - 4)];
  assert.equal(priorMonth, '2026-06');
  assert.equal(Number((maps[0].get('2026-09') - maps[0].get(priorMonth)).toFixed(1)), 0.1);
});

// 5. Unemployment calendar gap: missing UK Jul 2026 makes index-4 span 4 calendar months
check('SW53-L05', 'DEFECT_CALENDAR_GAP', 'Missing UK 2026-07 causes aligned index-4 lookback to compare 2026-09 against 2026-05 (4 months labelled 3M)', () => {
  const maps = [edgeCore.jobs.US_Unemp, edgeCore.jobs.UK_Unemp, edgeCore.jobs.EU_Unemp].map(rows =>
    new Map(sb.sortedMacroSeries(rows).map(r => [r.date.slice(0, 7), r.value]))
  );
  const common = [...maps[0].keys()].filter(m => maps[1].has(m) && maps[2].has(m)).sort();
  const latestMonth = common[common.length - 1];
  const priorMonth = common[Math.max(0, common.length - 4)];
  assert.equal(latestMonth, '2026-09');
  assert.equal(priorMonth, '2026-05'); // 4 calendar months earlier, NOT 3!
  assert.ok(HTML.includes('commonUnemploymentMonths[Math.max(0, commonUnemploymentMonths.length - 4)]'));
});

// 6. CPI vs PCE publication lag inside same chart card
check('SW53-L06', 'LEGIT_DIFFERENT_PERIOD', 'Inflation strip mixes CPI/PPI Nov 2026 with Core PCE Oct 2026 without per-series dates', () => {
  const cpi = sb.macroSeriesStats(freshCore.rates.CPI, 3);
  const pce = sb.macroSeriesStats(freshCore.rates.PCE, 3);
  const ppi = sb.macroSeriesStats(freshCore.rates.PPI, 3);
  assert.equal(cpi.latestDate, '2026-11-01');
  assert.equal(pce.latestDate, '2026-10-01');
  assert.equal(ppi.latestDate, '2026-11-01');
  const regime = sb.deriveMacroRegime(freshCore);
  const cpiComp = regime.inflation_components.find(c => c.name === 'Headline CPI YoY');
  assert.ok(cpiComp);
  assert.equal('latestDate' in cpiComp, false, 'deriveMacroRegime omits latestDate from component objects');
});

// 7. Mixed cache: fresh pillars + stale sig.Macro_Regime produces direct contradiction
check('SW53-L07', 'DEFECT_MIXED_CACHE_CONTRADICTION', 'Fresh rates.CPI (2.70% Heating) contradicts stale sig.Macro_Regime (2.30% Cooling)', () => {
  const mixed = { ...freshCore, sig: staleCore.sig };
  const derived = sb.deriveMacroRegime(mixed);
  const preferred = mixed.sig.Macro_Regime || derived; // exact line 1289 rule
  assert.equal(derived.inflation_components[0].latest, 2.7);
  assert.equal(derived.inflation_state, 'Heating');
  assert.equal(preferred.inflation_components[0].latest, 2.3);
  assert.equal(preferred.inflation_state, 'Cooling');
  assert.notEqual(preferred.inflation_score, derived.inflation_score);
});

// 8. Empty broad_usd = [] blocks fallback to fx.dxy
check('SW53-L08', 'DEFECT_FALLBACK_BUG', 'Truthy empty array fx.broad_usd=[] prevents fallback to fx.dxy', () => {
  const chosen = edgeCore.fx.broad_usd || edgeCore.fx.dxy; // exact line 1393/1540/1905 expression
  assert.deepEqual(chosen, []);
  assert.equal(sb.macroSeriesStats(chosen, 1), null);
  assert.equal(sb.macroSeriesStats(edgeCore.fx.dxy, 1).latest, 104.2);
});

// 9. Ascending CPI reverses fedTarget endpoints and relies on reverse() assumption
check('SW53-L09', 'DEFECT_SORT_ASSUMPTION', 'Ascending CPI produces reversed fedTarget endpoints [latest, earliest] via .reverse()', () => {
  const cpiRev = [...edgeCore.rates.CPI].reverse();
  const ppiRev = [...edgeCore.rates.PPI].reverse();
  assert.equal(cpiRev[0].date, '2026-11-01');
  assert.equal(cpiRev[cpiRev.length - 1].date, '2026-08-01');
  assert.equal(ppiRev[0].date, '2026-01-01'); // Fed Target omits Jan–Jul 2026!
  assert.ok(HTML.includes('const fedTarget = { x: [cpi[0].date, cpi[cpi.length-1].date]'));
});

// 10. Future timestamp clamped to "just now"
check('SW53-L10', 'DEFECT_CLOCK_SKEW', 'Future snapshot timestamp (+24h) is clamped to "just now" by formatMacroAge()', () => {
  const futureAge = sb.formatMacroAge(FIXTURES.meta.futureSnapshotIso);
  assert.equal(futureAge, 'just now');
  const staleAge = sb.formatMacroAge(FIXTURES.meta.staleSnapshotIso);
  assert.equal(staleAge, '3d ago');
});

// 11. Modal & label contradictions
check('SW53-L11', 'DEFECT_MODAL_LABEL_CONTRADICTION', 'KPI #modal-spread describes US 10Y vs UK 10Y Gilt while KPI card shows US 10Y - 2Y', () => {
  const kpiBlock = HTML.slice(HTML.indexOf('<!-- 3. Yield Spread -->'), HTML.indexOf('<!-- 4. Fed Policy Gap -->'));
  assert.ok(kpiBlock.includes('10Y-2Y Yield Spread'));
  assert.ok(kpiBlock.includes('US 10Y - 2Y'));
  assert.ok(kpiBlock.includes("toggleModal('modal-spread')"));

  const modalBlock = HTML.slice(HTML.indexOf('id="modal-spread"'), HTML.indexOf('id="modal-fed"'));
  assert.ok(modalBlock.includes('Global Yield Spread'));
  assert.ok(modalBlock.includes('UK 10-Year Gilt'));

  const unempModal = HTML.slice(HTML.indexOf('id="modal-unemp"'), HTML.indexOf('id="modal-wages"'));
  assert.ok(unempModal.includes('Eurozone'));
  assert.ok(HTML.includes("name: 'Germany'"));
  assert.ok(HTML.includes('label: "Germany · aligned"'));
  assert.ok(HTML.includes('jobs.DE_Unemp || jobs.EU_Unemp'));
});

// 12. Timezone shift in monthLabel / unemp-freshness (omits timeZone: "UTC")
check('SW53-L12', 'DEFECT_TIMEZONE_SHIFT', 'toLocaleDateString without timeZone:"UTC" shifts 2026-10-01 to Sep 2026 in America/Los_Angeles', () => {
  const utcLabel = new Date('2026-10-01T00:00:00Z').toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' });
  const laLabel = new Date('2026-10-01T00:00:00Z').toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'America/Los_Angeles' });
  assert.equal(utcLabel, 'Oct 2026');
  assert.equal(laLabel, 'Sept 2026');
  assert.ok(HTML.includes("toLocaleDateString(\"en-GB\", { month: \"short\", year: \"numeric\" })"));
  assert.ok(HTML.includes("toLocaleDateString('en-GB', {month:'short', year:'numeric'})"));
});

// 13. Status chip falsely reports "live" if >=1 of 7 core endpoints succeeds
check('SW53-L13', 'DEFECT_STATUS_LIE', 'refreshMacroData() sets mode="live" whenever liveSuccesses >= 1 (even 1 of 7)', () => {
  assert.ok(HTML.includes('renderMacroData(merged, liveSuccesses ? "live" : "partial");'));
  assert.ok(HTML.includes('if (execBox && execBox.querySelector(".animate-pulse"))'));
  assert.ok(HTML.includes('const cachedRes = await fetch(`${SNAPSHOT_API_URL}?${params.toString()}`'));
  assert.ok(HTML.includes('renderMacroAI(rows[0].payload)'), 'Discards generated_at and updated_at from macro-ai snapshot');
});

// 14. Null KPI coercion & neutral USD colour
check('SW53-L14', 'DEFECT_NULL_COERCION', 'Null Yield_Spread.us_spread passes !== "N/A" and prints "null%"; "0.0%" USD status renders red', () => {
  const raw = edgeCore.sig.Yield_Spread.us_spread;
  const rendered = raw !== 'N/A' ? `${raw}%` : 'N/A'; // exact line 1576
  assert.equal(rendered, 'null%');
  const usdClass = String(edgeCore.sig.USD_Strength.status || '').includes('+') ? 'text-green-600' : 'text-red-600'; // exact line 1587
  assert.equal(usdClass, 'text-red-600');
});

const summary = {
  suite: 'SW-53 Node logic audit',
  fixedNowIso: FIXTURES.meta.fixedNowIso,
  total: checks.length,
  passed: checks.length,
  checks
};

const outDir = path.join(__dirname, 'results');
fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(path.join(outDir, 'sw53-node-results.json'), JSON.stringify(summary, null, 2));
console.log(`\nALL ${checks.length}/${checks.length} SW-53 NODE DIAGNOSIS CHECKS REPRODUCED AND PASSED`);
