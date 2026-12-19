'use strict';

const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..', '..');
const fixtures = JSON.parse(
    fs.readFileSync(path.join(__dirname, 'fixtures', 'sw11-portfolio-fixtures.json'), 'utf8')
);
const sethiQuantHtml = fs.readFileSync(path.join(ROOT, 'sethiquant.html'), 'utf8');
const sethiPortfolioHtml = fs.readFileSync(path.join(ROOT, 'sethiportfolio.html'), 'utf8');

function extractBetween(source, startMarker, endMarker, label) {
    const start = source.indexOf(startMarker);
    if (start === -1) throw new Error(`Start marker not found for ${label}: ${startMarker}`);
    const end = source.indexOf(endMarker, start + startMarker.length);
    if (end === -1) throw new Error(`End marker not found for ${label}: ${endMarker}`);
    return source.slice(start, end);
}

function makeClassList() {
    const classes = new Set();
    return {
        add: (...names) => names.forEach(n => classes.add(n)),
        remove: (...names) => names.forEach(n => classes.delete(n)),
        toggle: (name, force) => {
            if (force === undefined) {
                if (classes.has(name)) { classes.delete(name); return false; }
                classes.add(name); return true;
            }
            if (force) classes.add(name); else classes.delete(name);
            return Boolean(force);
        },
        contains: name => classes.has(name),
        toArray: () => [...classes]
    };
}

function makeElement(id, initialValue = '') {
    let html = '';
    const el = {
        id,
        value: String(initialValue),
        textContent: '',
        innerText: '',
        hidden: false,
        disabled: false,
        scrollTop: 0,
        children: [],
        classList: makeClassList(),
        focusCalled: false,
        focus() { this.focusCalled = true; },
        addEventListener(type, fn) {
            this._listeners = this._listeners || {};
            this._listeners[type] = this._listeners[type] || [];
            this._listeners[type].push(fn);
        },
        get innerHTML() { return html; },
        set innerHTML(val) {
            html = String(val);
            if (id === 'positions') {
                const rows = [];
                const re = /id="ticker-(\d+)"\s+value="([^"]*)"[\s\S]*?id="weight-\1"[^>]*value="([^"]*)"/g;
                let match;
                while ((match = re.exec(html)) !== null) {
                    const idx = Number(match[1]);
                    const tickerEl = makeElement(`ticker-${idx}`, match[2]);
                    const weightEl = makeElement(`weight-${idx}`, match[3]);
                    rows.push({ idx, tickerEl, weightEl });
                }
                el.children = rows;
                el._syncChildRegistry && el._syncChildRegistry(rows);
            }
        }
    };
    return el;
}

function createQuantHarness(fetchImpl) {
    const elements = new Map();
    const dynamicIds = new Set();
    const getOrCreate = (id, value = '') => {
        if (!elements.has(id)) elements.set(id, makeElement(id, value));
        return elements.get(id);
    };

    const positionsEl = getOrCreate('positions');
    positionsEl._syncChildRegistry = rows => {
        for (const oldId of dynamicIds) elements.delete(oldId);
        dynamicIds.clear();
        for (const row of rows) {
            elements.set(row.tickerEl.id, row.tickerEl);
            elements.set(row.weightEl.id, row.weightEl);
            dynamicIds.add(row.tickerEl.id);
            dynamicIds.add(row.weightEl.id);
        }
    };

    getOrCreate('portfolio-value', '100000');
    getOrCreate('confidence', '0.99');
    getOrCreate('horizon', '10');
    getOrCreate('lookback', '2y');
    getOrCreate('portfolio-import-banner').hidden = true;
    getOrCreate('risk-error').classList.add('hidden');
    getOrCreate('risk-diagnostics').hidden = true;
    getOrCreate('risk-start').hidden = false;
    getOrCreate('risk-next-step').hidden = true;
    getOrCreate('risk-comparison').hidden = true;
    getOrCreate('risk-comparison-results').hidden = true;
    getOrCreate('risk-comparison-status');
    getOrCreate('workflow-compare-link');
    getOrCreate('risk-workflow');
    getOrCreate('run-btn').textContent = 'Run baseline analysis';
    getOrCreate('run-baseline-btn').textContent = 'Run baseline analysis';
    getOrCreate('run-comparison-btn').textContent = 'Run comparison';
    getOrCreate('remove-risk-comparison');
    getOrCreate('risk-import-portfolio');
    getOrCreate('open-portfolio-optimiser');
    getOrCreate('workflow-open-optimiser');
    getOrCreate('mc-var-label');
    getOrCreate('mc-var');
    getOrCreate('mc-es');
    getOrCreate('hist-var');
    getOrCreate('hist-es');
    getOrCreate('model-gap');
    getOrCreate('derivatives-chart');
    getOrCreate('risk-form');

    const consoleErrors = [];
    const requests = [];
    const context = {
        console: {
            log: () => {},
            warn: () => {},
            error: (...args) => consoleErrors.push(args.map(String).join(' '))
        },
        document: {
            getElementById: id => getOrCreate(id)
        },
        window: { location: { search: '', hash: '' } },
        URLSearchParams,
        Intl,
        AbortSignal: { timeout: () => undefined },
        Math,
        Number,
        String,
        Array,
        Object,
        JSON,
        Set,
        encodeURIComponent,
        parseFloat,
        parseInt,
        fetch: async (url, init = {}) => {
            requests.push({ url: String(url), method: init.method || 'GET', body: init.body || null });
            return fetchImpl(String(url), init);
        },
        Plotly: { newPlot: () => {} },
        resizeQuantPlots: () => {}
    };

    const apiLine = extractBetween(sethiQuantHtml, 'const API_BASE =', ';', 'API_BASE') + ';';
    const positionsSlice = extractBetween(
        sethiQuantHtml,
        'let activePositions =',
        'function importMarkowitzWeights()',
        'activePositions and renderPositions'
    );
    const readPositionsSlice = extractBetween(
        sethiQuantHtml,
        'function readRiskPositions()',
        'function preparePortfolioOptimiser()',
        'readRiskPositions'
    );
    const workflowSlice = extractBetween(
        sethiQuantHtml,
        'function syncRiskWorkflow()',
        '// Initial render on page load',
        'workflow helpers'
    );
    const importSlice = extractBetween(
        sethiQuantHtml,
        '// Initial render on page load',
        'const portfolioSlug =',
        'importRiskPortfolio'
    );
    const submitSlice = extractBetween(
        sethiQuantHtml,
        'function formatMoney(v)',
        '// Feedback Form Engine',
        'risk-form submit handler'
    );

    const scriptSource = [
        'let latestRiskData = null;',
        'let comparisonAllocation = null;',
        'let activeRiskOptions = [];',
        'let customRiskStress = null;',
        'function showRiskDetail() {}',
        'function applyAllocation() { throw new Error("not used"); }',
        'function showProposedWeights() {}',
        apiLine,
        positionsSlice,
        readPositionsSlice,
        workflowSlice,
        importSlice,
        submitSlice
    ].join('\n');

    vm.runInNewContext(scriptSource, context, { filename: 'sethiquant-extracted.js' });

    const submitRiskForm = async () => {
        const form = getOrCreate('risk-form');
        const handler = form._listeners?.submit?.[0];
        if (!handler) throw new Error('risk-form submit handler missing');
        await handler({ preventDefault() {}, submitter: getOrCreate('run-btn') });
    };

    return {
        context,
        elements,
        requests,
        consoleErrors,
        getEl: id => getOrCreate(id),
        importRiskPortfolio: slug => context.importRiskPortfolio(slug),
        readRiskPositions: () => JSON.parse(JSON.stringify(context.readRiskPositions())),
        getDisplayedPositions: () => getOrCreate('positions').children.map(row => ({
            ticker: row.tickerEl.value,
            weight_pct: Number(row.weightEl.value)
        })),
        submitRiskForm
    };
}

function makeSyntheticRiskResponse(payload) {
    const components = payload.positions.map(p => ({
        ticker: p.ticker,
        component_var: 12000 * p.weight,
        contribution_pct: p.weight * 100,
        standalone_var: 14000 * p.weight,
        marginal_var_per_1000: 120,
        weight_pct: p.weight * 100
    }));
    return {
        ok: true,
        status: 200,
        json: async () => ({
            models: {
                historical: { var_loss: 11500, expected_shortfall_loss: 15200 },
                monte_carlo: { var_loss: 12000, expected_shortfall_loss: 16100 }
            },
            attribution: { portfolio_var: 12000, diversification_pct: 12.5, components },
            distribution: { monte_carlo_pnl_sample: [-15000, -12000, -5000, 0, 5000, 10000] },
            stress_testing: {
                worst_scenario: 'Severe Sell-off',
                worst_pnl: -21000,
                scenarios: [{ name: 'Severe Sell-off', equity_pnl: -21000, options_pnl: 0, total_pnl: -21000 }]
            },
            derivatives: { active: false, options: [] },
            diagnostics: { historical_observations: 500, correlation_matrix: {} }
        })
    };
}

function extractHasPortfolioData() {
    const snippet = extractBetween(
        sethiPortfolioHtml,
        'function hasPortfolioData(payload, performance)',
        'function readPortfolioCache()',
        'hasPortfolioData'
    );
    return vm.runInNewContext(`${snippet}; hasPortfolioData;`, { Array, Number });
}

function deepClone(value) {
    return JSON.parse(JSON.stringify(value));
}

async function run() {
    const results = [];
    const record = (name, passed, expected, actual, defect = false) => {
        results.push({ name, status: passed ? 'PASS' : 'FAIL', defect, expected, actual });
    };

    const hasPortfolioData = extractHasPortfolioData();

    // 1. Baseline MSFT 60% / AAPL 40%
    {
        const source = deepClone(fixtures.portfolios.baseline_msft60_aapl40);
        const beforeJson = JSON.stringify(source);
        const h = createQuantHarness(async (url, init) => {
            if (url.includes('/api/portfolio/')) return { ok: true, status: 200, json: async () => source };
            return makeSyntheticRiskResponse(JSON.parse(init.body));
        });
        await h.importRiskPortfolio('fundamental');
        const displayed = h.getDisplayedPositions();
        await h.submitRiskForm();
        const riskPost = h.requests.find(r => r.url.endsWith('/quant/risk/portfolio'));
        const submitted = riskPost ? JSON.parse(riskPost.body) : null;
        const portfolioMutated = JSON.stringify(source) !== beforeJson;
        const expected = { displayed: [{ ticker: 'MSFT', weight_pct: 60 }, { ticker: 'AAPL', weight_pct: 40 }], submittedWeights: [{ ticker: 'MSFT', weight: 0.6 }, { ticker: 'AAPL', weight: 0.4 }], portfolioValue: 100000, portfolioUnchanged: true };
        const actual = { displayed, submittedWeights: submitted?.positions || null, portfolioValue: submitted?.portfolio_value ?? null, portfolioUnchanged: !portfolioMutated, banner: h.getEl('portfolio-import-banner').textContent };
        const ok = JSON.stringify(displayed) === JSON.stringify(expected.displayed)
            && JSON.stringify(actual.submittedWeights) === JSON.stringify(expected.submittedWeights)
            && actual.portfolioValue === 100000
            && !portfolioMutated
            && hasPortfolioData(source, fixtures.performance) === true;
        record('baseline_msft60_aapl40', ok, expected, actual, !ok);
    }

    // 2. Reversed order AAPL 40% / MSFT 60%
    {
        const source = deepClone(fixtures.portfolios.reversed_aapl40_msft60);
        const beforeJson = JSON.stringify(source);
        const h = createQuantHarness(async (url, init) => {
            if (url.includes('/api/portfolio/')) return { ok: true, status: 200, json: async () => source };
            return makeSyntheticRiskResponse(JSON.parse(init.body));
        });
        await h.importRiskPortfolio('fundamental');
        const displayed = h.getDisplayedPositions();
        await h.submitRiskForm();
        const riskPost = h.requests.find(r => r.url.endsWith('/quant/risk/portfolio'));
        const submitted = riskPost ? JSON.parse(riskPost.body) : null;
        const portfolioMutated = JSON.stringify(source) !== beforeJson;
        const expected = { displayed: [{ ticker: 'AAPL', weight_pct: 40 }, { ticker: 'MSFT', weight_pct: 60 }], submittedWeights: [{ ticker: 'AAPL', weight: 0.4 }, { ticker: 'MSFT', weight: 0.6 }], portfolioValue: 100000, portfolioUnchanged: true };
        const actual = { displayed, submittedWeights: submitted?.positions || null, portfolioValue: submitted?.portfolio_value ?? null, portfolioUnchanged: !portfolioMutated };
        const ok = JSON.stringify(displayed) === JSON.stringify(expected.displayed)
            && JSON.stringify(actual.submittedWeights) === JSON.stringify(expected.submittedWeights)
            && actual.portfolioValue === 100000
            && !portfolioMutated;
        record('reversed_aapl40_msft60_risklab', ok, expected, actual, !ok);
    }

    // 3. One missing weight (omitted)
    {
        const source = deepClone(fixtures.portfolios.missing_one_weight_omitted);
        const h = createQuantHarness(async (url) => {
            if (url.includes('/api/portfolio/')) return { ok: true, status: 200, json: async () => source };
            throw new Error('Unexpected risk request');
        });
        await h.importRiskPortfolio('fundamental');
        const displayed = h.getDisplayedPositions();
        const banner = h.getEl('portfolio-import-banner').textContent;
        const value = Number(h.getEl('portfolio-value').value);
        const portfolioGuardAccepted = hasPortfolioData(source, fixtures.performance);
        await h.submitRiskForm();
        const errorText = h.getEl('risk-error').textContent;
        const expected = 'Reject incomplete portfolio or warn that AAPL was dropped; do not silently rescale MSFT to 100% or shrink portfolio value from 100000 to 60000';
        const actual = { sethiPortfolioHasPortfolioData: portfolioGuardAccepted, displayed, value, banner, readRiskPositions: h.readRiskPositions(), submitError: errorText };
        const ok = value === 100000 && displayed.length !== 1 && /AAPL|missing|incomplete/i.test(banner);
        record('missing_one_weight_omitted', ok, expected, actual, true);
    }

    // 4. One missing weight (null)
    {
        const source = deepClone(fixtures.portfolios.missing_one_weight_null);
        const h = createQuantHarness(async (url) => {
            if (url.includes('/api/portfolio/')) return { ok: true, status: 200, json: async () => source };
            throw new Error('Unexpected risk request');
        });
        await h.importRiskPortfolio('fundamental');
        const displayed = h.getDisplayedPositions();
        const banner = h.getEl('portfolio-import-banner').textContent;
        const value = Number(h.getEl('portfolio-value').value);
        const portfolioGuardAccepted = hasPortfolioData(source, fixtures.performance);
        await h.submitRiskForm();
        const errorText = h.getEl('risk-error').textContent;
        const expected = 'Reject incomplete portfolio or warn that AAPL has null weight; do not silently rescale MSFT to 100% or shrink portfolio value from 100000 to 60000';
        const actual = { sethiPortfolioHasPortfolioData: portfolioGuardAccepted, displayed, value, banner, readRiskPositions: h.readRiskPositions(), submitError: errorText };
        const ok = value === 100000 && displayed.length !== 1 && /AAPL|missing|null|incomplete/i.test(banner);
        record('missing_one_weight_null', ok, expected, actual, true);
    }

    // 5. Both holdings missing weights -> starter position substitution
    {
        const source = deepClone(fixtures.portfolios.missing_both_weights);
        const h = createQuantHarness(async (url, init) => {
            if (url.includes('/api/portfolio/')) return { ok: true, status: 200, json: async () => source };
            return makeSyntheticRiskResponse(JSON.parse(init.body));
        });
        await h.importRiskPortfolio('fundamental');
        const displayed = h.getDisplayedPositions();
        const banner = h.getEl('portfolio-import-banner').textContent;
        const runBtnDisabled = h.getEl('run-btn').disabled;
        await h.submitRiskForm();
        const riskPost = h.requests.find(r => r.url.endsWith('/quant/risk/portfolio'));
        const submitted = riskPost ? JSON.parse(riskPost.body) : null;
        const expected = 'Report missing/invalid weights and prevent silent submission of starter positions (AAPL 30%, NVDA 25%, JPM 25%, GLD 20%)';
        const actual = { banner, runBtnDisabled, displayed, submittedRiskRequestCount: h.requests.filter(r => r.url.endsWith('/quant/risk/portfolio')).length, submittedPositions: submitted?.positions || null };
        const ok = !submitted && /missing|invalid|weight/i.test(banner);
        record('missing_both_weights_starter_substitution', ok, expected, actual, true);
    }

    // 6. Failed import HTTP 500 -> starter position substitution
    {
        const h = createQuantHarness(async (url, init) => {
            if (url.includes('/api/portfolio/')) return { ok: false, status: 500, json: async () => ({ detail: 'Upstream failure' }) };
            return makeSyntheticRiskResponse(JSON.parse(init.body));
        });
        await h.importRiskPortfolio('fundamental');
        const displayed = h.getDisplayedPositions();
        const banner = h.getEl('portfolio-import-banner').textContent;
        const runBtnDisabled = h.getEl('run-btn').disabled;
        await h.submitRiskForm();
        const riskPost = h.requests.find(r => r.url.endsWith('/quant/risk/portfolio'));
        const submitted = riskPost ? JSON.parse(riskPost.body) : null;
        const expected = 'Do not silently allow starter positions (AAPL 30%, NVDA 25%, JPM 25%, GLD 20%) to be submitted as the requested portfolio after HTTP 500';
        const actual = { banner, runBtnDisabled, displayed, submittedPositions: submitted?.positions || null, portfolioValue: submitted?.portfolio_value ?? null };
        const ok = !submitted;
        record('failed_import_http_500_starter_substitution', ok, expected, actual, true);
    }

    // 7. Failed import network error -> starter position substitution
    {
        const h = createQuantHarness(async (url, init) => {
            if (url.includes('/api/portfolio/')) throw new TypeError('Failed to fetch');
            return makeSyntheticRiskResponse(JSON.parse(init.body));
        });
        await h.importRiskPortfolio('fundamental');
        const displayed = h.getDisplayedPositions();
        const banner = h.getEl('portfolio-import-banner').textContent;
        const runBtnDisabled = h.getEl('run-btn').disabled;
        await h.submitRiskForm();
        const riskPost = h.requests.find(r => r.url.endsWith('/quant/risk/portfolio'));
        const submitted = riskPost ? JSON.parse(riskPost.body) : null;
        const expected = 'Do not silently allow starter positions to be submitted after network abort';
        const actual = { banner, runBtnDisabled, displayed, submittedPositions: submitted?.positions || null, portfolioValue: submitted?.portfolio_value ?? null };
        const ok = !submitted;
        record('failed_import_network_error_starter_substitution', ok, expected, actual, true);
    }

    console.log(JSON.stringify({ suite: 'SW-11 Node logic audit', results }, null, 2));
    const failures = results.filter(r => r.status === 'FAIL');
    if (failures.length > 0) {
        process.exitCode = 1;
    }
}

run().catch(err => {
    console.error(err);
    process.exit(2);
});
