#!/usr/bin/env node
'use strict';

/**
 * SW-52 — Offline Node logic & diagnostic suite for sethiportfolio.html.
 *
 * Extracts the real inline <script> from sethiportfolio.html at the pinned base
 * (a3079e0196cfd2ca05afdd69acc8982d3f4608f9) and executes it inside node:vm
 * with synthetic local fixtures only. No network calls or app edits.
 *
 * Modes:
 *   default   Verifies invariants and confirms exact baseline defects on main (exit 0).
 *   --strict  Exits 1 if any confirmed defect (D1–D10) still reproduces.
 */

const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');

const REPO_ROOT = path.resolve(__dirname, '..', '..');
const HTML_PATH = path.join(REPO_ROOT, 'sethiportfolio.html');
const FIXTURE_PATH = path.join(__dirname, 'fixtures', 'sw52-snapshot-fixtures.json');

const STRICT_MODE = process.argv.includes('--strict');
const fixtures = JSON.parse(fs.readFileSync(FIXTURE_PATH, 'utf8'));
const html = fs.readFileSync(HTML_PATH, 'utf8');

function extractMainInlineScript(sourceHtml) {
    const matches = [...sourceHtml.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/gi)];
    const candidate = matches.find(m => m[1].includes('const PORTFOLIO_CACHE_KEY') && m[1].includes('async function loadPortfolio()'));
    if (!candidate) {
        throw new Error('Could not locate main inline <script> in sethiportfolio.html');
    }
    return candidate[1];
}

const MAIN_SCRIPT = extractMainInlineScript(html);

function makeElement(id = '', dataset = {}, tagName = 'DIV') {
    const attrs = new Map();
    const classes = new Set();
    const listeners = new Map();
    const children = [];
    const el = {
        id,
        tagName,
        dataset: { ...dataset },
        style: {},
        hidden: false,
        disabled: false,
        value: '',
        innerHTML: '',
        textContent: '',
        title: '',
        rows: children,
        children,
        classList: {
            add: (...cls) => cls.forEach(c => classes.add(c)),
            remove: (...cls) => cls.forEach(c => classes.delete(c)),
            toggle: (c, force) => {
                const add = force === undefined ? !classes.has(c) : Boolean(force);
                if (add) classes.add(c); else classes.delete(c);
                return add;
            },
            contains: c => classes.has(c)
        },
        set className(val) {
            classes.clear();
            String(val || '').split(/\s+/).filter(Boolean).forEach(c => classes.add(c));
        },
        get className() {
            return [...classes].join(' ');
        },
        setAttribute(k, v) { attrs.set(k, String(v)); },
        getAttribute(k) { return attrs.has(k) ? attrs.get(k) : null; },
        removeAttribute(k) { attrs.delete(k); },
        addEventListener(type, fn) {
            if (!listeners.has(type)) listeners.set(type, []);
            listeners.get(type).push(fn);
        },
        contains(target) { return target === el; },
        querySelector() { return null; },
        querySelectorAll() { return []; },
        appendChild(child) { children.push(child); return child; },
        insertBefore(child) { children.push(child); return child; },
        prepend(child) { children.unshift(child); return child; },
        scrollIntoView() {},
        nextElementSibling: null
    };
    return el;
}

function createHarness(options = {}) {
    const fixedNow = Date.parse(options.fixedClockIso || fixtures.meta.fixedClockIso);
    const elements = new Map();
    const plotlyCalls = [];
    const fetchCalls = [];
    const store = new Map(Object.entries(options.initialStorage || {}));
    const rangeButtons = ['1M', '3M', 'YTD', 'SI'].map(r => makeElement('', { range: r }, 'BUTTON'));
    const seriesCards = ['portfolio', 'sp500', 'nasdaq', 'vwrl'].map(k => makeElement('', { seriesCard: k }, 'DIV'));
    const rebalanceRows = [];
    const consoleErrors = [];
    const consoleWarns = [];

    function getEl(id) {
        if (!elements.has(id)) {
            const el = makeElement(id);
            if (id === 'holdings-table') {
                Object.defineProperty(el, 'innerHTML', {
                    get() { return el._html || ''; },
                    set(val) {
                        el._html = String(val || '');
                        el.children.length = 0;
                        const rowMatches = el._html.match(/<tr[\s\S]*?<\/tr>/gi) || [];
                        rowMatches.forEach((rowHtml, idx) => {
                            const row = makeElement(`holdings-row-${idx}`, {}, 'TR');
                            row._html = rowHtml;
                            el.children.push(row);
                        });
                    }
                });
            }
            if (id === 'rebalance-weight-list') {
                Object.defineProperty(el, 'innerHTML', {
                    get() { return el._html || ''; },
                    set(val) {
                        el._html = String(val || '');
                        rebalanceRows.length = 0;
                        const matches = [...el._html.matchAll(/data-symbol="([^"]+)"[\s\S]*?value="([^"]+)"[^>]*data-current="([^"]+)"/g)];
                        matches.forEach(m => {
                            const input = makeElement('', { rebalanceTarget: '', current: m[3] }, 'INPUT');
                            input.value = m[2];
                            const row = makeElement('', { rebalanceRow: '', symbol: m[1] }, 'DIV');
                            row.querySelector = sel => sel === '[data-rebalance-target]' ? input : null;
                            rebalanceRows.push({ row, input });
                        });
                    }
                });
            }
            elements.set(id, el);
        }
        return elements.get(id);
    }

    // Pre-create elements referenced at script top-level or DOM lookups
    [
        'loading-progress', 'loading-progress-bar', 'series-menu', 'series-menu-btn',
        'series-count', 'holding-search', 'holding-count', 'holdings-table',
        'holdings-table-toggle', 'journal-list', 'journal-list-toggle', 'journal-count',
        'change-log', 'change-log-toggle', 'journal-modal', 'data-status',
        'portfolio-name', 'portfolio-description', 'portfolio-value', 'total-return',
        'vs-sp500', 'since-date', 'holdings-status', 'largest-position', 'holdings-count',
        'period-return-portfolio', 'period-return-sp500', 'period-return-nasdaq', 'period-return-vwrl',
        'portfolio-brief-date', 'portfolio-brief-benchmark', 'portfolio-brief-drivers',
        'attribution-table', 'attribution-reconciliation', 'attribution-return',
        'attribution-pnl', 'attribution-period', 'attribution-top-name', 'attribution-top-value',
        'attribution-bottom-name', 'attribution-bottom-value', 'attribution-chart',
        'benchmark-context', 'benchmark-excess', 'benchmark-beta', 'benchmark-alpha',
        'benchmark-tracking', 'benchmark-ir', 'benchmark-correlation', 'benchmark-up-capture',
        'benchmark-down-capture', 'benchmark-active-chart', 'benchmark-regression-chart',
        'benchmark-regression-note', 'rebalance-weight-list', 'rebalance-cash-input',
        'rebalance-current-cash', 'rebalance-total', 'rebalance-total-note',
        'rebalance-run-btn', 'rebalance-status', 'exposure-status', 'exposure-largest-sector',
        'exposure-largest-sector-note', 'exposure-largest-currency', 'exposure-largest-currency-note',
        'exposure-fund-share', 'exposure-sector-coverage', 'exposure-geography-coverage',
        'exposure-method', 'risk-status', 'risk-top-name', 'risk-top-value', 'risk-top5',
        'risk-effective', 'risk-effective-note', 'risk-diversification', 'risk-avg-correlation',
        'risk-contribution-note', 'risk-correlation-note', 'risk-concentration-insight',
        'risk-gap-insight', 'risk-correlation-insight', 'risk-method', 'performance-chart',
        'weights-chart', 'exposure-sector-chart', 'exposure-currency-chart', 'exposure-geography-chart',
        'risk-contribution-chart', 'risk-correlation-chart', 'decisions', 'portfolio-lab-context'
    ].forEach(getEl);

    const RealDate = Date;
    class FixedDate extends RealDate {
        constructor(...args) {
            if (args.length === 0) super(fixedNow);
            else super(...args);
        }
        static now() { return fixedNow; }
    }

    const storageApi = {
        getItem(k) {
            if (options.throwStorage) throw new Error('SecurityError: storage blocked');
            return store.has(k) ? store.get(k) : null;
        },
        setItem(k, v) {
            if (options.throwStorage) throw new Error('SecurityError: storage blocked');
            store.set(k, String(v));
        },
        removeItem(k) { store.delete(k); }
    };

    const documentMock = {
        body: { style: {} },
        getElementById: getEl,
        addEventListener() {},
        createElement: tag => makeElement('', {}, tag.toUpperCase()),
        querySelector: () => null,
        querySelectorAll(sel) {
            if (sel === '.range-btn') return rangeButtons;
            if (sel === '[data-series-card]') return seriesCards;
            if (sel === '[data-rebalance-row]') return rebalanceRows.map(x => x.row);
            if (sel === '[data-rebalance-target]') return rebalanceRows.map(x => x.input);
            if (sel === '#performance + section .portfolio-data-card, #holdings + section .portfolio-data-card') return [];
            return [];
        }
    };

    const fetchMock = options.fetchImpl || (async url => {
        fetchCalls.push(String(url));
        return { ok: false, status: 500, async json() { return { detail: 'Unmocked URL in SW-52 Node harness' }; } };
    });

    const sandbox = {
        console: {
            log() {},
            warn: (...args) => consoleWarns.push(args.join(' ')),
            error: (...args) => consoleErrors.push(args.join(' '))
        },
        Date: FixedDate,
        Intl,
        Math,
        Number,
        String,
        Boolean,
        Array,
        Object,
        Map,
        Set,
        JSON,
        Promise,
        Error,
        AbortController,
        URLSearchParams,
        encodeURIComponent,
        setTimeout: (fn) => { return 1; },
        clearTimeout() {},
        setInterval: () => 1,
        clearInterval() {},
        Event: class Event { constructor(type) { this.type = type; } },
        document: documentMock,
        window: {
            location: { hash: '' },
            addEventListener() {},
            dispatchEvent() {},
            SethiWayMembers: { readWatchlist: () => [] }
        },
        history: { replaceState() {} },
        localStorage: storageApi,
        Plotly: {
            react(id, traces, layout, config) { plotlyCalls.push({ fn: 'react', id, traces, layout, config }); },
            newPlot(id, traces, layout, config) { plotlyCalls.push({ fn: 'newPlot', id, traces, layout, config }); },
            Plots: { resize() {} }
        },
        fetch: (...args) => {
            fetchCalls.push(String(args[0]));
            return fetchMock(...args);
        }
    };

    // Suppress automatic initial loadPortfolio() call so each test drives exact sequences
    const instrumentedScript = MAIN_SCRIPT.replace(
        /loadPortfolio\(\);\s*$/,
        '/* initial loadPortfolio suppressed by SW-52 harness */'
    );

    const context = vm.createContext(sandbox);
    vm.runInContext(instrumentedScript, context, { filename: 'sethiportfolio.html' });

    return {
        context,
        el: getEl,
        store,
        rebalanceRows,
        plotlyCalls,
        fetchCalls,
        consoleErrors,
        consoleWarns,
        eval: code => vm.runInContext(code, context)
    };
}

function makeResponse(body, ok = true, status = 200) {
    return { ok, status, async json() { return JSON.parse(JSON.stringify(body)); } };
}

function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
}

const CACHE_KEY = 'sethiPortfolio:core:v1:fundamental';
const fixedNowMs = Date.parse(fixtures.meta.fixedClockIso);

const invariants = [];
const defects = [];

function recordInvariant(id, name, fn) {
    fn();
    invariants.push({ id, name, status: 'PASS' });
    console.log(`PASS [INVARIANT ${id}] ${name}`);
}

function recordDefect(id, name, fn) {
    const detail = fn();
    defects.push({ id, name, detail, status: 'REPRODUCED' });
    console.log(`DEFECT [${id}] ${name} — ${detail}`);
}

async function run() {
    // --- INVARIANTS ---
    recordInvariant('I1', 'Fixed-price T0 baseline produces consistent SI hero, period returns, brief, and benchmark excess', () => {
        const h = createHarness();
        h.context.showPortfolioData(clone(fixtures.t0.payload), clone(fixtures.t0.performance));
        assert.equal(h.el('portfolio-value').textContent, '£108,000');
        assert.equal(h.el('total-return').textContent, '+8.00%');
        assert.equal(h.el('vs-sp500').textContent, '+3.00pp');
        assert.equal(h.el('period-return-portfolio').textContent, '+8.00%');
        assert.equal(h.el('period-return-sp500').textContent, '+5.00%');
        assert.equal(h.el('portfolio-brief-date').textContent, '18 Nov 2026 to 18 Dec 2026');
        const stats = h.eval('benchmarkStats("sp500")');
        assert.ok(Math.abs(stats.excess - 3.0) < 1e-9, `expected 3.0pp, got ${stats.excess}`);
    });

    recordInvariant('I2', '1M calendar-month baseline handles weekday and Sunday cutoffs and differs from 21d rolling lag on T0', () => {
        const h = createHarness();
        h.context.showPortfolioData(clone(fixtures.t0.payload), clone(fixtures.t0.performance));
        const t0Start = h.eval('rangeStartIndex("1M")');
        const t0StartDate = h.eval(`portfolioData.dates[${t0Start}]`);
        const t0Lag21Date = h.eval('portfolioData.dates[portfolioData.dates.length - 22]');
        assert.equal(t0StartDate, '2026-11-18');
        assert.equal(t0Lag21Date, '2026-11-19');

        h.context.showPortfolioData(clone(fixtures.t1.payload), clone(fixtures.t1.performance));
        const t1Start = h.eval('rangeStartIndex("1M")');
        assert.equal(h.eval(`portfolioData.dates[${t1Start}]`), '2026-11-23');

        h.context.showPortfolioData(clone(fixtures.stale_older.payload), clone(fixtures.stale_older.performance));
        const oldStart = h.eval('rangeStartIndex("1M")');
        assert.equal(h.eval(`portfolioData.dates[${oldStart}]`), '2026-11-11');
    });

    recordInvariant('I3', '1M selection switches period returns while SI hero totals stay SI and Portfolio Brief stays hardcoded to 1M', () => {
        const h = createHarness();
        h.context.showPortfolioData(clone(fixtures.t0.payload), clone(fixtures.t0.performance));
        const siPortfolio = h.el('period-return-portfolio').textContent;
        h.eval('setRange("1M")');
        const oneMPortfolio = h.el('period-return-portfolio').textContent;
        assert.equal(siPortfolio, '+8.00%');
        assert.notEqual(oneMPortfolio, siPortfolio);
        assert.equal(h.el('total-return').textContent, '+8.00%');
        assert.equal(h.el('vs-sp500').textContent, '+3.00pp');
        assert.equal(h.el('portfolio-brief-date').textContent, '18 Nov 2026 to 18 Dec 2026');
    });

    recordInvariant('I4', 'Portfolio Brief rejects T1 attribution dates against T0 performance dates', () => {
        const h = createHarness();
        h.context.showPortfolioData(clone(fixtures.t0.payload), clone(fixtures.t0.performance));
        h.eval(`attributionData = ${JSON.stringify(fixtures.t1.attribution)}; attributionLoaded = true; renderPortfolioBrief();`);
        assert.equal(h.el('portfolio-brief-drivers').textContent, 'Attribution unavailable for these dates.');
    });

    await (async () => {
        const saved = {
            savedAt: fixedNowMs + fixtures.meta.freshSavedAtOffsetMs,
            payload: clone(fixtures.t0.payload),
            performance: clone(fixtures.t0.performance)
        };
        const h = createHarness({ initialStorage: { [CACHE_KEY]: JSON.stringify(saved) } });
        await h.context.loadPortfolio();
        assert.equal(h.fetchCalls.length, 0);
        assert.equal(h.el('portfolio-value').textContent, '£108,000');
        assert.match(h.el('data-status').textContent, /^Saved data · checked /);
        invariants.push({ id: 'I5', name: 'Fresh cache (<5 min) skips network fetches and displays saved T0 snapshot', status: 'PASS' });
        console.log('PASS [INVARIANT I5] Fresh cache (<5 min) skips network fetches and displays saved T0 snapshot');
    })();

    await (async () => {
        const saved = {
            savedAt: fixedNowMs + fixtures.meta.expiredSavedAtOffsetMs,
            payload: clone(fixtures.t0.payload),
            performance: clone(fixtures.t0.performance)
        };
        const h = createHarness({
            initialStorage: { [CACHE_KEY]: JSON.stringify(saved) },
            fetchImpl: async () => makeResponse({ detail: 'Simulated 500' }, false, 500)
        });
        await h.context.loadPortfolio();
        assert.equal(h.el('portfolio-value').textContent, '£108,000');
        assert.match(h.el('data-status').textContent, /update unavailable/);
        invariants.push({ id: 'I6', name: 'Expired cache survives HTTP 500 refresh failure with update-unavailable status', status: 'PASS' });
        console.log('PASS [INVARIANT I6] Expired cache survives HTTP 500 refresh failure with update-unavailable status');
    })();

    recordInvariant('I7', 'SW-28 scope contrast: main hasPortfolioData() accepts 50% + 30% + 0% cash (80% total)', () => {
        const h = createHarness();
        const accepted = h.context.hasPortfolioData(clone(fixtures.sw28_incomplete.payload), clone(fixtures.sw28_incomplete.performance));
        assert.equal(accepted, true, 'main accepts incomplete 80% snapshot; SW-28 separately gates Risk Lab handoffs');
    });

    // --- CONFIRMED DEFECTS ON MAIN (a3079e0) ---
    recordDefect('D1', 'Hero #vs-sp500 mixes cash-flow-sensitive simple return with TWR benchmark index', () => {
        const h = createHarness();
        h.context.showPortfolioData(clone(fixtures.cash_flow_definition.payload), clone(fixtures.cash_flow_definition.performance));
        const totalRet = h.el('total-return').textContent;
        const periodRet = h.el('period-return-portfolio').textContent;
        const vsSp500 = h.el('vs-sp500').textContent;
        const benchExcess = h.eval('benchmarkStats("sp500").excess').toFixed(2) + 'pp';
        assert.equal(totalRet, '+29.60%');
        assert.equal(periodRet, '+8.00%');
        assert.equal(vsSp500, '+19.60pp');
        assert.equal(benchExcess, '-2.00pp');
        return `#total-return=${totalRet}, #period-return-portfolio(SI)=${periodRet}, #vs-sp500=${vsSp500}, benchmarkStats.excess=-${benchExcess.replace('-', '')} (21.60pp divergence)`;
    });

    recordDefect('D2', 'Trailing null in performance series coerced via Number(null)=0 to -100.00% in period returns', () => {
        const h = createHarness();
        h.context.showPortfolioData(clone(fixtures.partial_quotes.payload), clone(fixtures.partial_quotes.performance));
        const portPeriod = h.el('period-return-portfolio').textContent;
        const spPeriod = h.el('period-return-sp500').textContent;
        const vsSp = h.el('vs-sp500').textContent;
        assert.equal(portPeriod, '-100.00%');
        assert.equal(spPeriod, '-100.00%');
        assert.equal(vsSp, '—');
        return `#period-return-portfolio=${portPeriod}, #period-return-sp500=${spPeriod}, while #vs-sp500=${vsSp}`;
    });

    recordDefect('D3', 'Non-numeric leading quote silently shifts endpoint; leading null hides return as em-dash', () => {
        const h = createHarness();
        h.context.showPortfolioData(clone(fixtures.partial_quotes.payload), clone(fixtures.partial_quotes.performance));
        const nqSi = h.el('period-return-nasdaq').textContent;
        const vwSi = h.el('period-return-vwrl').textContent;
        const dates = fixtures.partial_quotes.performance.dates;
        const vwVals = fixtures.partial_quotes.performance.benchmarks['VWRL.L'].values;
        const expectedShifted = ((vwVals[vwVals.length - 1] / vwVals[1]) - 1) * 100;
        const expectedStr = `${expectedShifted >= 0 ? '+' : ''}${expectedShifted.toFixed(2)}%`;
        assert.equal(nqSi, '—');
        assert.equal(vwSi, expectedStr);
        assert.notEqual(vwVals[1], 100);
        return `QQQ dates[0]=${dates[0]} is null → "—" (because Number(null)===0); VWRL.L dates[0] is "N/A" → silently shifted to dates[1]=${dates[1]} (${vwVals[1]}) → ${vwSi}`;
    });

    recordDefect('D4', 'Missing holding quotes and null pricing_timestamp fabricated as 0 / 0.00% / Epoch date', () => {
        const h = createHarness();
        const accepted = h.context.hasPortfolioData(clone(fixtures.partial_quotes.payload), clone(fixtures.partial_quotes.performance));
        assert.equal(accepted, true);
        h.context.showPortfolioData(clone(fixtures.partial_quotes.payload), clone(fixtures.partial_quotes.performance));
        const htmlRows = h.el('holdings-table').innerHTML;
        const statusText = h.el('holdings-status').textContent;
        assert.match(htmlRows, /\$0\.00/);
        assert.match(htmlRows, /£0\.00/);
        assert.match(htmlRows, /\+0\.00%/);
        assert.match(htmlRows, /text-red-600">0\.00%/);
        assert.match(statusText, /1970/);
        return `hasPortfolioData=true; ACME null fields rendered as $0.00 / £0.00 / +0.00%; BRKT undefined return rendered red 0.00%; pricing_timestamp=null → "${statusText}"`;
    });

    recordDefect('D5', 'Mismatched timestamp and base_currency between /fundamental and /fundamental/performance accepted silently', () => {
        const h = createHarness();
        const accepted = h.context.hasPortfolioData(clone(fixtures.mismatched_core.payload), clone(fixtures.mismatched_core.performance));
        assert.equal(accepted, true);
        h.context.showPortfolioData(clone(fixtures.mismatched_core.payload), clone(fixtures.mismatched_core.performance));
        const heroVal = h.el('portfolio-value').textContent;
        const vsSp = h.el('vs-sp500').textContent;
        const holdingsStatus = h.el('holdings-status').textContent;
        const briefBenchmark = h.el('portfolio-brief-benchmark').textContent;
        const holdingsHtml = h.el('holdings-table').innerHTML;
        assert.equal(heroVal, '£112,000');
        assert.equal(vsSp, '+7.00pp');
        assert.match(holdingsStatus, /22\/12\/2026/);
        assert.match(briefBenchmark, /in GBP/);
        assert.match(holdingsHtml, /\$6,400\.00/);
        return `hero=${heroVal} (hardcoded GBP), vsSp500=${vsSp} (22 Dec minus 18 Dec), holdingsStatus="${holdingsStatus}", brief="in GBP", holdings P&L="$6,400.00" (USD)`;
    });

    await (async () => {
        const savedT0 = {
            savedAt: fixedNowMs + fixtures.meta.expiredSavedAtOffsetMs,
            payload: clone(fixtures.t0.payload),
            performance: clone(fixtures.t0.performance)
        };
        const h = createHarness({
            initialStorage: { [CACHE_KEY]: JSON.stringify(savedT0) },
            fetchImpl: async url => {
                if (url.endsWith('/fundamental')) return makeResponse(fixtures.stale_older.payload);
                if (url.endsWith('/performance')) return makeResponse(fixtures.stale_older.performance);
                return makeResponse({}, false, 404);
            }
        });
        await h.context.loadPortfolio();
        const storedAfter = JSON.parse(h.store.get(CACHE_KEY));
        assert.equal(h.el('portfolio-value').textContent, '£103,000');
        assert.equal(storedAfter.payload.snapshot.pricing_timestamp, '2026-12-11T16:00:00Z');
        assert.equal(storedAfter.savedAt, fixedNowMs);
        const detail = `cached 2026-12-18 (£108,000) overwritten by older 2026-12-11 (£103,000); localStorage.savedAt bumped to ${fixtures.meta.fixedClockIso}`;
        defects.push({ id: 'D6', name: 'Stale live response silently overwrites newer cached snapshot and refreshes savedAt', detail, status: 'REPRODUCED' });
        console.log(`DEFECT [D6] Stale live response silently overwrites newer cached snapshot — ${detail}`);
    })();

    await (async () => {
        const savedT0 = {
            savedAt: fixedNowMs + fixtures.meta.expiredSavedAtOffsetMs,
            payload: clone(fixtures.t0.payload),
            performance: clone(fixtures.t0.performance)
        };
        let resolveCore;
        const coreGate = new Promise(r => { resolveCore = r; });
        const h = createHarness({
            initialStorage: { [CACHE_KEY]: JSON.stringify(savedT0) },
            fetchImpl: async url => {
                if (url.endsWith('/fundamental')) {
                    await coreGate;
                    return makeResponse(fixtures.t1.payload);
                }
                if (url.endsWith('/performance')) {
                    await coreGate;
                    return makeResponse(fixtures.t1.performance);
                }
                if (url.endsWith('/attribution')) return makeResponse(fixtures.t0.attribution);
                if (url.endsWith('/exposures')) return makeResponse(fixtures.t1.exposures);
                if (url.endsWith('/risk-analytics')) return makeResponse(fixtures.t1.risk);
                return makeResponse({}, false, 404);
            }
        });
        const refreshPromise = h.context.loadPortfolio();
        // While Core T1 is pending, load Attribution (T0) and Risk (T1)
        await h.context.loadAttributionOnDemand();
        h.context.renderAttribution();
        await h.context.ensurePortfolioLabData('risk');
        const midHero = h.el('portfolio-value').textContent;
        const midRisk = h.el('risk-status').textContent;
        assert.equal(midHero, '£108,000');
        assert.match(midRisk, /^3 invested holdings/);

        resolveCore();
        await refreshPromise;
        // After Core T1 settles, Attribution remains T0 and still renders without date warning!
        h.context.renderAttribution();
        const afterHero = h.el('portfolio-value').textContent;
        const afterAttrPeriod = h.el('attribution-period').textContent;
        assert.equal(afterHero, '£112,000');
        assert.match(afterAttrPeriod, /^01 Sept? 2026 → 18 Dec 2026$/);
        const detail = `during refresh: hero=${midHero} (T0) vs risk="${midRisk.split('·')[0].trim()}" (T1); after refresh: hero=${afterHero} (T1) vs renderAttribution period="${afterAttrPeriod}" (T0)`;
        defects.push({ id: 'D7', name: 'Mixed Core vs Lab snapshots during delayed refresh; Lab globals never invalidate and renderAttribution lacks date guard', detail, status: 'REPRODUCED' });
        console.log(`DEFECT [D7] Mixed Core vs Lab snapshots during delayed refresh — ${detail}`);
    })();

    recordDefect('D8', 'Time zone mismatch: #data-status pins Europe/London while #holdings-status uses browser local TZ', () => {
        const hasLondonDataStatus = /timeZone:\s*'Europe\/London'/.test(MAIN_SCRIPT);
        const holdingsStatusLine = MAIN_SCRIPT.split('\n').find(l => l.includes("getElementById('holdings-status').textContent"));
        assert.equal(hasLondonDataStatus, true);
        assert.ok(holdingsStatusLine && !holdingsStatusLine.includes('timeZone'));
        return `holdings-status omits timeZone option: ${holdingsStatusLine.trim()}`;
    });

    recordDefect('D9', 'Cache freshness TTL uses browser savedAt instead of quote age (pricing_timestamp)', () => {
        const h = createHarness({
            initialStorage: {
                [CACHE_KEY]: JSON.stringify({
                    savedAt: fixedNowMs + fixtures.meta.freshSavedAtOffsetMs,
                    payload: clone(fixtures.stale_older.payload),
                    performance: clone(fixtures.stale_older.performance)
                })
            }
        });
        assert.equal(h.eval('Boolean(readPortfolioCache())'), true);
        return 'readPortfolioCache() accepts 2026-12-11 pricing_timestamp on 2026-12-22 because savedAt is 60s old';
    });

    await (async () => {
        const savedT0 = {
            savedAt: fixedNowMs + fixtures.meta.expiredSavedAtOffsetMs,
            payload: clone(fixtures.t0.payload),
            performance: clone(fixtures.t0.performance)
        };
        let resolveCore;
        const coreGate = new Promise(r => { resolveCore = r; });
        const h = createHarness({
            initialStorage: { [CACHE_KEY]: JSON.stringify(savedT0) },
            fetchImpl: async url => {
                if (url.endsWith('/fundamental')) { await coreGate; return makeResponse(fixtures.t1.payload); }
                if (url.endsWith('/performance')) { await coreGate; return makeResponse(fixtures.t1.performance); }
                return makeResponse({}, false, 404);
            }
        });
        h.eval('currentPortfolioLabTab = "whatif";');
        const refreshPromise = h.context.loadPortfolio();
        // Simulate pre-existing user target edits before refresh resolves
        h.context.initRebalanceEditor(clone(fixtures.t0.payload.snapshot));
        h.rebalanceRows[0].input.value = '42.00';
        resolveCore();
        await refreshPromise;
        // finally calls ensurePortfolioLabData('whatif') -> initRebalanceEditor overwrites edits!
        assert.equal(h.rebalanceRows[0].input.value, '45.00');
        assert.equal(h.rebalanceRows.length, 3);
        const detail = 'user edit ACME=42.00% silently replaced by T1 ACME=45.00% (3 rows) when delayed refresh resolved';
        defects.push({ id: 'D10', name: 'Delayed refresh completion calls initRebalanceEditor() and overwrites in-progress What-If edits', detail, status: 'REPRODUCED' });
        console.log(`DEFECT [D10] Delayed refresh overwrites What-If edits — ${detail}`);
    })();

    console.log(`\nSW-52 Node summary: ${invariants.length} invariants PASS, ${defects.length} confirmed defects REPRODUCED on main a3079e0.`);
    if (STRICT_MODE && defects.length > 0) {
        console.error(`--strict mode: failing because ${defects.length} defects remain unfixed.`);
        process.exit(1);
    }
}

run().catch(err => {
    console.error(err);
    process.exit(1);
});
