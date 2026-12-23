#!/usr/bin/env node
/**
 * SW-54: Offline Node logic & reconciliation audit for sethiportfolio.html
 * Tests and diagnosis only — executes actual functions extracted from sethiportfolio.html.
 * Exit 0 when all invariants pass and documented baseline defects reproduce.
 * Pass --strict to exit 1 when any baseline defect is still present.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const REPO_ROOT = path.resolve(__dirname, '../..');
const HTML_PATH = path.join(REPO_ROOT, 'sethiportfolio.html');
const FIXTURE_PATH = path.join(__dirname, 'fixtures/sw54-risk-coverage-fixtures.json');
const RESULTS_PATH = path.join(__dirname, 'results/sw54-node-results.json');
const STRICT = process.argv.includes('--strict');

const html = fs.readFileSync(HTML_PATH, 'utf8');
const fixtures = JSON.parse(fs.readFileSync(FIXTURE_PATH, 'utf8'));

// Extract the main inline <script> block (the large application script before sethiway-history.js).
const scriptMatches = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/gi)];
const appScript = scriptMatches
    .map(m => m[1])
    .find(code => code.includes('function renderExposureMap') && code.includes('function renderRiskAnalytics'));

if (!appScript) {
    throw new Error('Could not locate main inline application script in sethiportfolio.html');
}

// Validate syntax of extracted script cleanly before execution.
new vm.Script(appScript, { filename: 'sethiportfolio.html:<inline-script>' });

// Minimal DOM mock tailored to sethiportfolio.html runtime needs.
function makeClassList(initial = '') {
    const set = new Set(String(initial).split(/\s+/).filter(Boolean));
    return {
        add: (...c) => c.forEach(x => set.add(x)),
        remove: (...c) => c.forEach(x => set.delete(x)),
        toggle: (x, force) => {
            if (force === true) { set.add(x); return true; }
            if (force === false) { set.delete(x); return false; }
            if (set.has(x)) { set.delete(x); return false; }
            set.add(x); return true;
        },
        contains: x => set.has(x),
        toString: () => [...set].join(' '),
    };
}

function parseTableRows(innerHTML) {
    // Parse <tr>...</tr> elements written by renderHoldings so rows/children/dataset/hidden work.
    const rows = [];
    const trMatches = String(innerHTML || '').matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/gi);
    for (const m of trMatches) {
        const el = makeElement('tr');
        el.innerHTML = m[1];
        rows.push(el);
    }
    return rows;
}

function makeElement(id = '', tag = 'div') {
    let _innerHTML = '';
    let _textContent = '';
    const attrs = new Map();
    const listeners = new Map();
    const el = {
        id,
        tagName: tag.toUpperCase(),
        hidden: false,
        disabled: false,
        value: '',
        className: '',
        title: '',
        style: {},
        dataset: {},
        classList: makeClassList(),
        children: [],
        get rows() { return el.children; },
        get innerHTML() { return _innerHTML; },
        set innerHTML(val) {
            _innerHTML = String(val ?? '');
            _textContent = _innerHTML.replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>');
            if (id === 'holdings-table') {
                el.children = parseTableRows(_innerHTML);
            }
        },
        get textContent() { return _textContent; },
        set textContent(val) {
            _textContent = String(val ?? '');
            _innerHTML = _textContent;
        },
        setAttribute: (k, v) => attrs.set(k, String(v)),
        getAttribute: k => attrs.has(k) ? attrs.get(k) : null,
        addEventListener: (ev, fn) => {
            if (!listeners.has(ev)) listeners.set(ev, []);
            listeners.get(ev).push(fn);
        },
        dispatchEvent: ev => {
            (listeners.get(ev.type || ev) || []).forEach(fn => fn(ev));
        },
        click: () => {
            (listeners.get('click') || []).forEach(fn => fn({ target: el }));
        },
        contains: other => other === el,
        scrollIntoView: () => {},
        querySelector: () => null,
        querySelectorAll: () => [],
        appendChild: child => { el.children.push(child); return child; },
        insertBefore: (node) => node,
        prepend: () => {},
        get nextElementSibling() { return null; },
    };
    return el;
}

function createHarness() {
    const elements = new Map();
    const getEl = id => {
        if (!elements.has(id)) elements.set(id, makeElement(id));
        return elements.get(id);
    };
    const plotlyCalls = [];
    const fetchCalls = [];
    const plotlyMock = {
        react: (id, data, layout, config) => {
            plotlyCalls.push({ method: 'react', id, data, layout, config });
        },
        newPlot: (id, data, layout, config) => {
            plotlyCalls.push({ method: 'newPlot', id, data, layout, config });
        },
        Plots: { resize: () => {} },
    };

    const documentMock = {
        body: { style: {} },
        getElementById: getEl,
        querySelector: () => null,
        querySelectorAll: () => [],
        createElement: tag => makeElement('', tag),
        addEventListener: () => {},
    };

    const windowMock = {
        location: { hash: '' },
        addEventListener: () => {},
        dispatchEvent: () => {},
        SethiWayMembers: { readWatchlist: () => [] },
    };

    // Strip auto-init calls at the very bottom so we can drive functions deterministically.
    const trimmedScript = appScript
        .replace(/initialisePortfolioLab\(\);[\s\S]*?loadPortfolio\(\);/, '// auto-init suppressed by SW-54 harness');

    const sandbox = {
        console: { log: () => {}, warn: () => {}, error: () => {} },
        window: windowMock,
        document: documentMock,
        history: { replaceState: () => {} },
        location: windowMock.location,
        Plotly: plotlyMock,
        Intl,
        Math,
        Number,
        String,
        Array,
        Object,
        Map,
        Set,
        Date,
        JSON,
        RegExp,
        Error,
        Promise,
        AbortController,
        setTimeout: (fn) => { return 0; },
        clearTimeout: () => {},
        setInterval: () => 0,
        clearInterval: () => {},
        localStorage: { getItem: () => null, setItem: () => {} },
        fetch: async (url) => {
            fetchCalls.push(url);
            return { ok: false, status: 503, json: async () => ({ detail: 'Offline harness' }) };
        },
    };
    vm.createContext(sandbox);
    vm.runInContext(trimmedScript, sandbox, { filename: 'sethiportfolio.html:<harness>' });

    return { sandbox, getEl, plotlyCalls, fetchCalls, lastPlot: id => [...plotlyCalls].reverse().find(c => c.id === id) };
}

const invariants = [];
const defects = [];

function recordInvariant(id, title, fn) {
    try {
        const detail = fn();
        invariants.push({ id, title, status: 'PASS', detail: detail || 'ok' });
    } catch (err) {
        invariants.push({ id, title, status: 'FAIL', detail: err.message });
    }
}

function recordDefect(id, title, fn) {
    try {
        const detail = fn();
        defects.push({ id, title, status: 'REPRODUCED', detail });
    } catch (err) {
        defects.push({ id, title, status: 'NOT_REPRODUCED', detail: err.message });
    }
}

// --- INVARIANTS ---

recordInvariant('INV-01', 'Synthetic fixture weights + cash reconcile to 100.00% NAV and 100.00% invested capital', () => {
    const hs = fixtures.core.snapshot.holdings;
    const cashW = fixtures.core.snapshot.cash_weight_pct;
    const sumNav = hs.reduce((s, h) => s + h.weight_pct, 0) + cashW;
    assert(Math.abs(sumNav - 100.0) < 1e-6, `NAV weights sum ${sumNav}`);
    const invSum = fixtures.risk.full.attribution.components.reduce((s, c) => s + c.invested_weight_pct, 0);
    const riskSum = fixtures.risk.full.attribution.components.reduce((s, c) => s + c.contribution_pct, 0);
    assert(Math.abs(invSum - 100.0) < 0.01, `Invested weight sum ${invSum}`);
    assert(Math.abs(riskSum - 100.0) < 0.01, `Risk contribution sum ${riskSum}`);
    return { holdings: hs.length, sumNav: Number(sumNav.toFixed(4)), cashWeightPct: cashW, invSum: Number(invSum.toFixed(4)), riskSum: Number(riskSum.toFixed(4)) };
});

recordInvariant('INV-02', 'Collapsed holdings table keeps all 20 rows in DOM (5 visible, 15 hidden) — not missing', () => {
    const h = createHarness();
    h.sandbox.renderHoldings(fixtures.core.snapshot);
    const table = h.getEl('holdings-table');
    const toggle = h.getEl('holdings-table-toggle');
    assert.strictEqual(table.rows.length, 20, `Expected 20 DOM rows, got ${table.rows.length}`);
    const visible = table.rows.filter(r => !r.hidden).length;
    const hidden = table.rows.filter(r => r.hidden).length;
    assert.strictEqual(visible, 5);
    assert.strictEqual(hidden, 15);
    assert.strictEqual(toggle.hidden, false);
    assert.strictEqual(toggle.getAttribute('aria-expanded'), 'false');
    assert(toggle.innerHTML.includes('Show all 20 holdings'), toggle.innerHTML);
    assert.strictEqual(h.getEl('holdings-count').textContent, '20 positions');
    const pie = h.lastPlot('weights-chart');
    assert.strictEqual(pie.data[0].labels.length, 21, 'Pie should have 20 holdings + Cash');
    assert.strictEqual(pie.data[0].labels[20], 'Cash');
    return { domRows: table.rows.length, visibleWhenCollapsed: visible, hiddenWhenCollapsed: hidden, pieSlices: pie.data[0].labels.length };
});

recordInvariant('INV-03', 'Search filter reaches collapsed rows without altering pie chart or holdings count', () => {
    const h = createHarness();
    h.sandbox.renderHoldings(fixtures.core.snapshot);
    // 'synt' collides with 'Alpha Synthetic Tech PLC' (SYNA) plus ticker SYNT -> 2 matches
    h.getEl('holding-search').value = 'synt';
    h.sandbox.filterHoldings();
    const table = h.getEl('holdings-table');
    const syntMatches = table.rows.filter(r => !r.hidden);
    assert.strictEqual(syntMatches.length, 2);
    assert.strictEqual(h.getEl('holding-count').textContent, '2 of 20 positions');

    // Unique match for collapsed row 20 (SYNT) by name
    h.getEl('holding-search').value = 'upsilon';
    h.sandbox.filterHoldings();
    const matches = table.rows.filter(r => !r.hidden);
    assert.strictEqual(matches.length, 1);
    assert(matches[0].dataset.holding.includes('synt'));
    assert.strictEqual(h.getEl('holding-count').textContent, '1 of 20 positions');
    assert.strictEqual(h.getEl('holdings-table-toggle').hidden, true);
    assert.strictEqual(h.getEl('holdings-count').textContent, '20 positions');
    assert.strictEqual(h.lastPlot('weights-chart').data[0].labels.length, 21);

    // Clear search -> collapses back to 5 visible, 15 hidden
    h.getEl('holding-search').value = '';
    h.sandbox.filterHoldings();
    assert.strictEqual(table.rows.filter(r => !r.hidden).length, 5);
    assert.strictEqual(h.getEl('holdings-table-toggle').hidden, false);
    return {
        substringCollisionQuery: 'synt',
        substringCollisionMatches: 2,
        collapsedMatch: 'SYNT via "upsilon" (row 20)',
        countText: '1 of 20 positions',
        restoredVisible: 5,
    };
});

recordInvariant('INV-04', 'Full coverage renders 100.0% sector & geography with zero metadata failures', () => {
    const h = createHarness();
    h.sandbox.renderExposureMap(fixtures.exposures.full);
    assert.strictEqual(h.getEl('exposure-sector-coverage').textContent, '100.0%');
    assert.strictEqual(h.getEl('exposure-geography-coverage').textContent, '100.0%');
    assert.strictEqual(h.getEl('exposure-fund-share').textContent, '15.0%');
    assert(!h.getEl('exposure-status').textContent.includes('metadata fallback'));
    return {
        status: h.getEl('exposure-status').textContent,
        sectorCoverage: h.getEl('exposure-sector-coverage').textContent,
        geoCoverage: h.getEl('exposure-geography-coverage').textContent,
        fundShare: h.getEl('exposure-fund-share').textContent,
    };
});

recordInvariant('INV-05', 'Partial coverage renders accurate percentages, metadata fallback tickers and shortened ETF geo label', () => {
    const h = createHarness();
    h.sandbox.renderExposureMap(fixtures.exposures.partial);
    assert.strictEqual(h.getEl('exposure-sector-coverage').textContent, '92.0%');
    assert.strictEqual(h.getEl('exposure-geography-coverage').textContent, '83.0%');
    assert(h.getEl('exposure-status').textContent.includes('metadata fallback: SYNF.L, SYNS'));
    const geoPlot = h.lastPlot('exposure-geography-chart');
    assert(geoPlot.data[0].y.includes('ETF / Fund — no look-through'), `Shortened label missing: ${geoPlot.data[0].y}`);
    assert(geoPlot.data[0].customdata.includes('ETF / Fund — geographic look-through unavailable'));
    return {
        status: h.getEl('exposure-status').textContent,
        shortenedGeoLabel: 'ETF / Fund — no look-through',
        originalHoverLabel: 'ETF / Fund — geographic look-through unavailable',
    };
});

recordInvariant('INV-06', 'Zero coverage with empty exposure arrays renders 0.0% and unavailable chart copy while keeping currency', () => {
    const h = createHarness();
    h.sandbox.renderExposureMap(fixtures.exposures.zero_empty);
    assert.strictEqual(h.getEl('exposure-sector-coverage').textContent, '0.0%');
    assert.strictEqual(h.getEl('exposure-geography-coverage').textContent, '0.0%');
    assert.strictEqual(h.getEl('exposure-largest-sector').textContent, '—');
    assert(h.getEl('exposure-sector-chart').innerHTML.includes('Exposure classification is unavailable.'));
    assert(h.getEl('exposure-geography-chart').innerHTML.includes('Exposure classification is unavailable.'));
    assert(h.lastPlot('exposure-currency-chart').data[0].y.includes('GBP'));
    return { sectorChart: 'unavailable copy', currencyBars: h.lastPlot('exposure-currency-chart').data[0].y.length };
});

recordInvariant('INV-07', 'Cash-only portfolio (0 holdings, 100% cash) renders Cash slice and zero positions safely', () => {
    const h = createHarness();
    h.sandbox.renderHoldings(fixtures.core_cash_only.snapshot);
    assert.strictEqual(h.getEl('largest-position').textContent, 'Cash');
    assert.strictEqual(h.getEl('holdings-count').textContent, '0 positions');
    assert.strictEqual(h.getEl('holding-search').hidden, true);
    const pie = h.lastPlot('weights-chart');
    assert.deepStrictEqual(pie.data[0].labels, ['Cash']);
    assert.deepStrictEqual(pie.data[0].values, [100]);
    return { largest: 'Cash', pieLabels: pie.data[0].labels };
});

recordInvariant('INV-08', 'Correlation matrix fixture is symmetric with unit diagonal and matches 20 snapshot symbols', () => {
    const snapIds = new Set(fixtures.core.snapshot.holdings.map(x => x.symbol));
    const corr = fixtures.risk.full.correlation;
    assert.strictEqual(corr.tickers.length, 20);
    for (const t of corr.tickers) {
        assert(snapIds.has(t), `Missing ticker ${t}`);
        assert.strictEqual(corr.matrix[t][t], 1.0);
        for (const t2 of corr.tickers) {
            assert.strictEqual(corr.matrix[t][t2], corr.matrix[t2][t]);
        }
    }
    return { tickers: corr.tickers.length, symmetric: true };
});

// --- BASELINE DEFECTS REPRODUCED ---

recordDefect('DEF-01', 'exposurePercent() and riskPercent() coerce null/"" to 0.0% instead of "—"', () => {
    const h = createHarness();
    assert.strictEqual(h.sandbox.exposurePercent(null), '0.0%');
    assert.strictEqual(h.sandbox.exposurePercent(''), '0.0%');
    assert.strictEqual(h.sandbox.exposurePercent(undefined), '—');
    assert.strictEqual(h.sandbox.riskPercent(null), '0.0%');
    assert.strictEqual(h.sandbox.riskPercent(''), '0.0%');
    h.sandbox.renderExposureMap(fixtures.exposures.missing_null);
    assert.strictEqual(h.getEl('exposure-sector-coverage').textContent, '0.0%');
    assert.strictEqual(h.getEl('exposure-geography-coverage').textContent, '0.0%');
    assert.strictEqual(h.getEl('exposure-fund-share').textContent, '0.0%');
    return {
        exposurePercentNull: '0.0%',
        exposurePercentEmpty: '0.0%',
        riskPercentNull: '0.0%',
        domSectorCoverageWhenNull: h.getEl('exposure-sector-coverage').textContent,
        domGeoCoverageWhenNull: h.getEl('exposure-geography-coverage').textContent,
        domFundShareWhenSecurityTypeOmitted: h.getEl('exposure-fund-share').textContent,
    };
});

recordDefect('DEF-02', 'Omitted exposures.security_type fabricates "0.0%" for ETF / Fund Share instead of "—"', () => {
    const h = createHarness();
    h.sandbox.renderExposureMap(fixtures.exposures.missing_undefined);
    assert.strictEqual(h.getEl('exposure-sector-coverage').textContent, '—');
    assert.strictEqual(h.getEl('exposure-geography-coverage').textContent, '—');
    assert.strictEqual(h.getEl('exposure-fund-share').textContent, '0.0%');
    return {
        sectorCoverage: h.getEl('exposure-sector-coverage').textContent,
        geographyCoverage: h.getEl('exposure-geography-coverage').textContent,
        fundShare: h.getEl('exposure-fund-share').textContent,
    };
});

recordDefect('DEF-03', 'Zero genuine coverage displays "Unclassified" as Largest Sector', () => {
    const h = createHarness();
    h.sandbox.renderExposureMap(fixtures.exposures.zero_genuine);
    assert.strictEqual(h.getEl('exposure-largest-sector').textContent, 'Unclassified');
    assert.strictEqual(h.getEl('exposure-largest-sector-note').textContent, '100.0% of invested capital');
    return {
        largestSector: h.getEl('exposure-largest-sector').textContent,
        note: h.getEl('exposure-largest-sector-note').textContent,
        failureCountInStatus: fixtures.exposures.zero_genuine.coverage.metadata_failures.length,
    };
});

recordDefect('DEF-04', 'renderExposureBars() silently truncates >12 sector rows with no UI notice and clamps height at 390px', () => {
    const h = createHarness();
    const totalRows = fixtures.exposures.full.exposures.sector.length;
    assert(totalRows > 12);
    h.sandbox.renderExposureMap(fixtures.exposures.full);
    const sectorPlot = h.lastPlot('exposure-sector-chart');
    const shownCount = sectorPlot.data[0].y.length;
    assert.strictEqual(shownCount, 12);
    const dropped = fixtures.exposures.full.exposures.sector.slice(12).map(r => r.label);
    assert(!h.getEl('exposure-method').textContent.includes('12 of'));
    return {
        totalSectorRows: totalRows,
        renderedBars: shownCount,
        droppedRows: dropped,
        clampedHeightPx: h.getEl('exposure-sector-chart').style.height,
        truncationNoticeShown: false,
    };
});

recordDefect('DEF-05', 'Risk Contribution chart (top 15 by |VaR|) and Correlation Matrix (top 18 by weight) show different ticker subsets', () => {
    const h = createHarness();
    h.sandbox.renderRiskAnalytics(fixtures.risk.full);
    const contribPlot = h.lastPlot('risk-contribution-chart');
    const corrPlot = h.lastPlot('risk-correlation-chart');
    const contribTickers = contribPlot.data[0].y;
    const corrTickers = corrPlot.data[0].x;
    assert.strictEqual(contribTickers.length, 15);
    assert.strictEqual(corrTickers.length, 18);
    assert(contribTickers.includes('SYNT'), 'SYNT (13% VaR, 1.7% invested weight) must be in top-15 risk contributors');
    assert(!corrTickers.includes('SYNT'), 'SYNT must be dropped from top-18 weight-sorted correlation matrix');
    const inContribOnly = contribTickers.filter(t => !corrTickers.includes(t));
    const inCorrOnly = corrTickers.filter(t => !contribTickers.includes(t));
    return {
        snapshotCount: 20,
        riskContribCount: contribTickers.length,
        corrMatrixCount: corrTickers.length,
        inContribOnly,
        inCorrOnly,
        contribNote: h.getEl('risk-contribution-note').textContent,
        corrNote: h.getEl('risk-correlation-note').textContent,
    };
});

recordDefect('DEF-06', 'renderRiskAnalytics() coerces null concentration/correlation KPIs to 0.0 / 0.00 / 0.0% and falls back to components.length & components[0]', () => {
    const h = createHarness();
    h.sandbox.renderRiskAnalytics(fixtures.risk.mismatch);
    assert.strictEqual(h.getEl('risk-effective').textContent, '0.0');
    assert.strictEqual(h.getEl('risk-avg-correlation').textContent, '0.00');
    assert.strictEqual(h.getEl('risk-diversification').textContent, '0.0%');
    assert.strictEqual(h.getEl('risk-top-name').textContent, 'SYNB', 'Fallback picks unsorted components[0]');
    assert(h.getEl('risk-status').textContent.includes('18 invested holdings'), 'holding_count=0 falls back to components.length');
    assert(!h.getEl('risk-status').textContent.includes('20'), 'No reconciliation warning vs 20 snapshot holdings');
    return {
        effectiveHoldings: h.getEl('risk-effective').textContent,
        avgCorrelation: h.getEl('risk-avg-correlation').textContent,
        diversification: h.getEl('risk-diversification').textContent,
        topRiskFallback: h.getEl('risk-top-name').textContent,
        displayedCount: h.getEl('risk-status').textContent,
        snapshotCountWarning: false,
    };
});

recordDefect('DEF-07', 'renderHoldings() hides Cash slice at exact 0.01% boundary and renderExposureBars() drops rows <= 0.005%', () => {
    const h = createHarness();
    h.sandbox.renderHoldings(fixtures.core_cash_boundary.snapshot);
    const pie = h.lastPlot('weights-chart');
    assert(!pie.data[0].labels.includes('Cash'), '0.01% cash excluded by strict > 0.01');
    h.sandbox.renderExposureMap(fixtures.exposures.sub_threshold);
    const sectorPlot = h.lastPlot('exposure-sector-chart');
    assert(sectorPlot.data[0].y.includes('Borderline Kept'));
    assert(!sectorPlot.data[0].y.includes('Hidden Dust'));
    return { cashAt001ShownInPie: false, sector006Shown: true, sector004Shown: false };
});

recordDefect('DEF-08', 'Cross-endpoint ID reconciliation gap: Exposure Map has no per-holding IDs, Risk uses "ticker" vs snapshot "symbol", Holdings uses holdings[0] for Largest Position', () => {
    const h = createHarness();
    h.sandbox.renderHoldings(fixtures.core_unsorted.snapshot);
    assert(h.getEl('largest-position').textContent.startsWith('SYNB'), 'Unsorted holdings[0] defect (tracked under SW-17)');
    const expKeys = Object.keys(fixtures.exposures.full);
    const expHasPerHoldingIds = Array.isArray(fixtures.exposures.full.holdings);
    const snapKeyField = 'symbol';
    const riskKeyField = 'ticker';
    return {
        largestWhenUnsorted: h.getEl('largest-position').textContent,
        exposureTopKeys: expKeys,
        exposureHasPerHoldingIds: expHasPerHoldingIds,
        snapshotKeyField: snapKeyField,
        riskKeyField: riskKeyField,
        attributionKeyField: 'symbol',
        fxKeyField: 'symbol',
    };
});

recordDefect('DEF-09', 'Fixed margin l:115 in renderExposureBars() and uniformtext minsize:10 on 21-slice donut risk label clipping/crowding', () => {
    const h = createHarness();
    h.sandbox.renderHoldings(fixtures.core.snapshot);
    h.sandbox.renderExposureMap(fixtures.exposures.long_labels);
    const pie = h.lastPlot('weights-chart');
    const geo = h.lastPlot('exposure-geography-chart');
    const sec = h.lastPlot('exposure-sector-chart');
    const maxGeoLen = Math.max(...geo.data[0].y.map(s => s.length));
    const maxSecLen = Math.max(...sec.data[0].y.map(s => s.length));
    assert.strictEqual(sec.layout.margin.l, 115);
    assert.strictEqual(pie.layout.uniformtext.mode, 'show');
    assert.strictEqual(pie.layout.uniformtext.minsize, 10);
    return {
        exposureMarginLeftPx: sec.layout.margin.l,
        exposureMarginRightPx: sec.layout.margin.r,
        longestSectorLabelChars: maxSecLen,
        longestGeoLabelCharsAfterReplace: maxGeoLen,
        pieSliceCount: pie.data[0].labels.length,
        pieUniformtext: pie.layout.uniformtext,
    };
});

recordDefect('DEF-10', 'exposure-method uses innerHTML with data.methodology & metadata_failures (vs textContent in exposure-status)', () => {
    const hasInnerHtml = appScript.includes("getElementById('exposure-method').innerHTML = `<strong>Method:</strong> ${data.methodology");
    const hasTextContent = appScript.includes("getElementById('exposure-status').textContent =");
    assert(hasInnerHtml && hasTextContent);
    return { exposureMethodUsesInnerHtml: true, exposureStatusUsesTextContent: true, note: 'Static diagnosis only; no untrusted payload executed.' };
});

recordDefect('DEF-11', 'Static check for SW-37 loading gaps: no AbortController/timeout/cache on /exposures or /risk-analytics, and core finally re-invokes ensurePortfolioLabData', () => {
    const expFn = appScript.match(/async function loadExposureMap\(\)[\s\S]*?\n    \}/)?.[0] || '';
    const riskFn = appScript.match(/async function loadRiskAnalytics\(\)[\s\S]*?\n    \}/)?.[0] || '';
    const loadPortfolioFn = appScript.match(/async function loadPortfolio\(\)[\s\S]*?\n    \}/)?.[0] || '';
    assert(!expFn.includes('AbortController') && !riskFn.includes('AbortController'));
    assert(loadPortfolioFn.includes('if (currentPortfolioLabTab) ensurePortfolioLabData(currentPortfolioLabTab);'));
    assert(appScript.includes("setTimeout(() => {") && appScript.includes("window.dispatchEvent(new Event('resize'));"));
    return {
        exposureHasAbortController: false,
        riskHasAbortController: false,
        exposureCachedInLocalStorage: false,
        riskCachedInLocalStorage: false,
        loadPortfolioFinallyReinvokesTabLoader: true,
        riskTabGuardsPortfolioRefreshing: false,
        whatIfTabGuardsPortfolioRefreshing: appScript.includes('if (portfolioSnapshot && !portfolioRefreshing) initRebalanceEditor'),
    };
});

const invPass = invariants.filter(x => x.status === 'PASS').length;
const defRepro = defects.filter(x => x.status === 'REPRODUCED').length;

fs.mkdirSync(path.dirname(RESULTS_PATH), { recursive: true });
const report = {
    task: 'SW-54',
    base_sha: 'a3079e0196cfd2ca05afdd69acc8982d3f4608f9',
    mode: STRICT ? 'strict' : 'baseline-audit',
    invariants_passed: invPass,
    invariants_total: invariants.length,
    defects_reproduced: defRepro,
    defects_total: defects.length,
    invariants,
    defects,
};
fs.writeFileSync(RESULTS_PATH, JSON.stringify(report, null, 2) + '\n', 'utf8');

console.log(`SW-54 Node audit: ${invPass}/${invariants.length} invariants PASS, ${defRepro}/${defects.length} baseline defects REPRODUCED`);
for (const r of invariants) console.log(`  [${r.status}] ${r.id}: ${r.title}`);
for (const r of defects) console.log(`  [${r.status}] ${r.id}: ${r.title}`);

if (invPass !== invariants.length) process.exit(1);
if (STRICT && defRepro > 0) process.exit(1);
