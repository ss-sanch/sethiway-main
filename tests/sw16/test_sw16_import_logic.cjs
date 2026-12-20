#!/usr/bin/env node
/**
 * SW-16 Node logic test: extracts the real portfolio import validation,
 * recovery, starter-selection, and submit-guard code directly from
 * sethiquant.html and checks every SW-11 / SW-16 case without network access.
 */
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const repoRoot = path.resolve(__dirname, '..', '..');
const quantHtml = fs.readFileSync(path.join(repoRoot, 'sethiquant.html'), 'utf8');
const fixtures = JSON.parse(
    fs.readFileSync(path.join(__dirname, 'fixtures', 'sw16-portfolio-fixtures.json'), 'utf8')
);

function extractBetween(text, startMarker, endMarker) {
    const start = text.indexOf(startMarker);
    assert.notEqual(start, -1, `Missing start marker: ${startMarker}`);
    const end = text.indexOf(endMarker, start);
    assert.notEqual(end, -1, `Missing end marker: ${endMarker}`);
    return text.slice(start, end);
}

const riskHelpersSnippet = extractBetween(
    quantHtml,
    'const RISK_TICKER_RE',
    'function readRawRiskPositionRows'
);
const positionRenderSnippet = extractBetween(
    quantHtml,
    'function updatePositionsWeightSummary',
    'function importMarkowitzWeights'
);
const importSnippet = extractBetween(
    quantHtml,
    'function parseFiniteImportNumber',
    '// Initial render and explicit ticker/portfolio initialisation on page load'
);
const submitSnippet = extractBetween(
    quantHtml,
    "document.getElementById('risk-form').addEventListener('submit'",
    '// Feedback Form Engine (Web3Forms)'
);

function clone(value) {
    return JSON.parse(JSON.stringify(value));
}

function makeClassList(initial = []) {
    const set = new Set(initial);
    return {
        add(...names) { names.forEach(n => set.add(n)); },
        remove(...names) { names.forEach(n => set.delete(n)); },
        toggle(name, force) {
            const add = force === undefined ? !set.has(name) : Boolean(force);
            if (add) set.add(name); else set.delete(name);
            return add;
        },
        contains(name) { return set.has(name); },
        toArray() { return [...set]; }
    };
}

function makeEl(id, overrides = {}) {
    return {
        id,
        value: '',
        textContent: '',
        innerText: '',
        innerHTML: '',
        hidden: false,
        disabled: false,
        scrollTop: 0,
        className: '',
        attrs: {},
        listeners: {},
        children: [],
        inputs: [],
        classList: makeClassList(),
        setAttribute(k, v) { this.attrs[k] = String(v); },
        getAttribute(k) { return this.attrs[k]; },
        addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); },
        focus() { this.focused = true; },
        querySelectorAll(sel) {
            return sel === 'input' ? this.inputs : [];
        },
        ...overrides
    };
}

function createQuantHarness(fetchImpl, options = {}) {
    const sessionStore = new Map();
    const requests = [];
    const elements = new Map();

    const register = (id, overrides) => {
        const el = makeEl(id, overrides);
        elements.set(id, el);
        return el;
    };

    register('risk-import-portfolio');
    register('portfolio-import-banner', { hidden: true });
    register('portfolio-import-actions', { hidden: true });
    register('portfolio-import-retry');
    register('portfolio-import-use-starter');
    register('risk-prefill-banner', { hidden: true });
    register('risk-prefill-badge');
    register('risk-prefill-message');
    register('risk-prefill-reset', { hidden: true });
    register('portfolio-value', { value: '100000' });
    register('confidence', { value: '0.99' });
    register('horizon', { value: '10' });
    register('lookback', { value: '2y' });
    register('positions-weight-total');
    register('run-btn', { textContent: 'Run baseline analysis' });
    register('run-baseline-btn', { textContent: 'Run baseline analysis' });
    register('run-comparison-btn', { textContent: 'Run comparison' });
    register('remove-risk-comparison');
    register('open-portfolio-optimiser');
    register('workflow-open-optimiser');
    register('risk-error', { classList: makeClassList(['hidden']) });
    register('risk-diagnostics', { hidden: true });
    register('risk-comparison', { hidden: true });
    register('risk-comparison-results', { hidden: true });
    register('risk-comparison-status');
    register('risk-form');
    register('mc-var-label');
    register('mc-var');
    register('mc-es');
    register('hist-var');
    register('hist-es');
    register('model-gap');
    register('derivatives-chart');
    register('risk-next-step', { hidden: true });

    const positionsEl = register('positions');

    function syncPositionInputsFromHtml() {
        const matches = [...positionsEl.innerHTML.matchAll(/id="(ticker|weight)-(\d+)"[^>]*value="([^"]*)"/g)];
        const rows = [];
        positionsEl.inputs = [];
        for (const m of matches) {
            const [, kind, idxStr, val] = m;
            const idx = Number(idxStr);
            const id = `${kind}-${idx}`;
            const el = makeEl(id, { value: val });
            elements.set(id, el);
            positionsEl.inputs.push(el);
            rows[idx] = rows[idx] || {};
            rows[idx][kind] = el;
        }
        positionsEl.children = rows.filter(Boolean);
    }

    const originalDescriptor = Object.getOwnPropertyDescriptor(positionsEl, 'innerHTML');
    let _innerHtml = '';
    Object.defineProperty(positionsEl, 'innerHTML', {
        get() { return _innerHtml; },
        set(val) {
            _innerHtml = String(val);
            for (const key of [...elements.keys()]) {
                if (/^(ticker|weight)-\d+$/.test(key)) elements.delete(key);
            }
            syncPositionInputsFromHtml();
        }
    });
    void originalDescriptor;

    const sandbox = {
        URLSearchParams,
        AbortSignal: { timeout: () => undefined },
        API_BASE: 'https://sethistock-api.onrender.com/api',
        window: { location: { search: options.search || '', hash: '' } },
        document: { getElementById: (id) => elements.get(id) || null },
        sessionStorage: {
            getItem: (k) => (sessionStore.has(k) ? sessionStore.get(k) : null),
            setItem: (k, v) => sessionStore.set(k, String(v)),
            removeItem: (k) => sessionStore.delete(k)
        },
        console: { error() {}, log() {} },
        fetch: async (url, init = {}) => {
            requests.push({ url, method: init.method || 'GET', body: init.body || null });
            return fetchImpl(url, init);
        },
        latestRiskData: null,
        comparisonAllocation: null,
        activeRiskOptions: [],
        customRiskStress: null,
        removeAllocationComparison() { sandbox.comparisonAllocation = null; },
        requestPortfolioRisk: async (payload) => {
            requests.push({ url: 'https://sethistock-api.onrender.com/api/quant/risk/portfolio', method: 'POST', body: JSON.stringify(payload) });
            return makeSyntheticRiskResponse(payload);
        },
        formatMoney: (v) => `£${Math.round(v || 0).toLocaleString('en-GB')}`,
        Plotly: { newPlot() {} },
        showRiskDetail() {},
        resizeQuantPlots() {},
        syncRiskWorkflow() {},
        readRawRiskPositionRows() {
            return positionsEl.children.map((_, i) => {
                const tEl = elements.get(`ticker-${i}`);
                const wEl = elements.get(`weight-${i}`);
                const ticker = String(tEl?.value || '').trim().toUpperCase();
                const rawWeight = String(wEl?.value ?? '').trim();
                const weightPct = rawWeight === '' ? NaN : parseFloat(rawWeight);
                return { ticker, rawWeight, weightPct };
            });
        },
        readRiskPositions() {
            return sandbox.readRawRiskPositionRows()
                .map(row => ({ ticker: row.ticker, weight: row.weightPct / 100 }))
                .filter(p => p.ticker && Number.isFinite(p.weight) && p.weight > 0);
        }
    };

    vm.runInNewContext(
        `${riskHelpersSnippet}\n${positionRenderSnippet}\n${importSnippet}\n${submitSnippet}\nrenderPositions(activePositions);`,
        sandbox
    );

    return {
        sandbox,
        requests,
        sessionStore,
        getEl: (id) => elements.get(id),
        getDisplayedPositions: () => sandbox.readRawRiskPositionRows().map(r => ({ ticker: r.ticker, weight_pct: r.weightPct })),
        getRiskPosts: () => requests.filter(r => r.url.endsWith('/quant/risk/portfolio')).map(r => JSON.parse(r.body)),
        async submitRiskForm() {
            const form = elements.get('risk-form');
            for (const fn of form.listeners.submit || []) {
                await fn({ preventDefault() {}, submitter: elements.get('run-btn') });
            }
        }
    };
}

function makeSyntheticRiskResponse(payload) {
    return {
        models: {
            historical: { var_loss: 5000, expected_shortfall_loss: 6500 },
            monte_carlo: { var_loss: 5200, expected_shortfall_loss: 6800 }
        },
        distribution: { monte_carlo_pnl_sample: [-7000, -5200, 0, 3000] },
        attribution: {
            portfolio_var: 5200,
            diversification_pct: 12.0,
            components: payload.positions.map((p, idx) => ({
                ticker: p.ticker,
                component_var: 2600 - idx * 200,
                contribution_pct: p.weight * 100,
                standalone_var: 3000,
                marginal_var_per_1000: 50,
                weight_pct: p.weight * 100
            }))
        },
        stress_testing: { scenarios: [] },
        derivatives: { active: false, options: [] },
        diagnostics: { historical_observations: 252, correlation_matrix: {} }
    };
}

function okJson(payload) {
    return { ok: true, status: 200, json: async () => clone(payload) };
}

async function run() {
    const results = [];
    async function test(name, fn) {
        await fn();
        results.push({ name, status: 'PASS' });
    }

    // 1. Valid MSFT 60 / AAPL 40 preserves exact order, weights, value, and source fixture
    await test('baseline_msft60_aapl40', async () => {
        const src = clone(fixtures.portfolios.baseline_msft60_aapl40);
        const before = JSON.stringify(src);
        const h = createQuantHarness(async () => okJson(src));
        await h.sandbox.importRiskPortfolio('fundamental');
        assert.deepEqual(h.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 60 },
            { ticker: 'AAPL', weight_pct: 40 }
        ]);
        assert.equal(h.getEl('portfolio-value').value, 100000);
        assert.equal(h.getEl('portfolio-import-banner').textContent, '2 holdings imported');
        assert.equal(h.getEl('run-btn').disabled, false);
        assert.equal(h.getEl('portfolio-import-actions').hidden, true);
        await h.submitRiskForm();
        const posts = h.getRiskPosts();
        assert.equal(posts.length, 1);
        assert.deepEqual(posts[0].positions, [
            { ticker: 'MSFT', weight: 0.6 },
            { ticker: 'AAPL', weight: 0.4 }
        ]);
        assert.equal(posts[0].portfolio_value, 100000);
        assert.equal(JSON.stringify(src), before);
    });

    // 2. Valid reversed AAPL 40 / MSFT 60 preserves exact order and weights
    await test('reversed_aapl40_msft60', async () => {
        const src = clone(fixtures.portfolios.reversed_aapl40_msft60);
        const h = createQuantHarness(async () => okJson(src));
        await h.sandbox.importRiskPortfolio('fundamental');
        assert.deepEqual(h.getDisplayedPositions(), [
            { ticker: 'AAPL', weight_pct: 40 },
            { ticker: 'MSFT', weight_pct: 60 }
        ]);
        await h.submitRiskForm();
        const posts = h.getRiskPosts();
        assert.equal(posts.length, 1);
        assert.deepEqual(posts[0].positions, [
            { ticker: 'AAPL', weight: 0.4 },
            { ticker: 'MSFT', weight: 0.6 }
        ]);
    });

    // 3. Invalid weight cases on first import all reject whole snapshot and block submission
    const invalidCases = [
        ['missing_one_weight_omitted', fixtures.portfolios.missing_one_weight_omitted, /AAPL/],
        ['missing_one_weight_null', fixtures.portfolios.missing_one_weight_null, /AAPL/],
        ['missing_both_weights', fixtures.portfolios.missing_both_weights, /MSFT.*AAPL/],
        ['three_holdings_one_null_weight', fixtures.portfolios.three_holdings_one_null_weight, /NVDA/],
        ['zero_weight', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 100 }, { symbol: 'AAPL', weight_pct: 0 }] } }, /AAPL/],
        ['negative_weight', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: -10 }] } }, /AAPL/],
        ['string_invalid_weight', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: 'bad' }] } }, /AAPL/],
        ['empty_string_weight', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: '' }] } }, /AAPL/],
        ['boolean_weight', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: true }] } }, /AAPL/],
        ['over_100_single_weight', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 120 }, { symbol: 'AAPL', weight_pct: 40 }] } }, /MSFT/],
        ['weights_plus_cash_exceed_100', { snapshot: { portfolio_value: 100000, cash_weight_pct: 5, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: 40 }] } }, /exceed 100%/i],
        ['duplicate_symbol_case_insensitive', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'msft', weight_pct: 40 }] } }, /Duplicate ticker/i],
        ['invalid_symbol', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'BAD!!!', weight_pct: 40 }] } }, /Invalid ticker/i],
        ['invalid_cash_weight', { snapshot: { portfolio_value: 100000, cash_weight_pct: -2, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: 40 }] } }, /cash weight/i],
        ['invalid_portfolio_value_zero', { snapshot: { portfolio_value: 0, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: 40 }] } }, /portfolio value/i],
        ['invalid_portfolio_value_null', { snapshot: { portfolio_value: null, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: 40 }] } }, /portfolio value/i],
        ['under_100_msft60_zero_cash', fixtures.portfolios.under_100_msft60_zero_cash, /below 100%.*60\.0%/i],
        ['under_100_msft60_aapl20_zero_cash', fixtures.portfolios.under_100_msft60_aapl20_zero_cash, /below 100%.*80\.0%/i],
        ['under_100_msft60_omitted_cash', { snapshot: { portfolio_value: 100000, holdings: [{ symbol: 'MSFT', weight_pct: 60 }] } }, /below 100%.*60\.0%/i],
        ['under_100_msft60_aapl20_omitted_cash', { snapshot: { portfolio_value: 100000, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: 20 }] } }, /below 100%.*80\.0%/i],
        ['under_100_with_cash', { snapshot: { portfolio_value: 100000, cash_weight_pct: 30, holdings: [{ symbol: 'MSFT', weight_pct: 60 }] } }, /below 100%.*90\.0% including cash/i],
        ['over_100_zero_cash', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: 41 }] } }, /exceed 100%.*101\.0%/i],
        ['boundary_99_49_zero_cash', fixtures.portfolios.boundary_99_49_zero_cash, /below 100%.*99\.49%/i],
        ['boundary_100_51_zero_cash', fixtures.portfolios.boundary_100_51_zero_cash, /exceed 100%.*100\.51%/i],
        ['boundary_99_49_with_cash', { snapshot: { portfolio_value: 100000, cash_weight_pct: 39.49, holdings: [{ symbol: 'MSFT', weight_pct: 60 }] } }, /below 100%.*99\.49% including cash/i],
        ['boundary_100_51_with_cash', { snapshot: { portfolio_value: 100000, cash_weight_pct: 40.51, holdings: [{ symbol: 'MSFT', weight_pct: 60 }] } }, /exceed 100%.*100\.51% including cash/i],
        ['empty_holdings', { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [] } }, /No live holdings/i],
        ['missing_snapshot', {}, /No live portfolio snapshot/i],
        ['null_payload', null, /No live portfolio snapshot/i]
    ];

    for (const [name, payload, pattern] of invalidCases) {
        await test(`invalid_${name}`, async () => {
            const h = createQuantHarness(async () => ({ ok: true, status: 200, json: async () => payload }));
            await h.sandbox.importRiskPortfolio('fundamental');
            const banner = h.getEl('portfolio-import-banner').textContent;
            assert.match(banner, /Import failed\./);
            assert.match(banner, pattern);
            assert.equal(h.getEl('portfolio-import-banner').getAttribute('role'), 'alert');
            assert.equal(h.getEl('run-btn').disabled, true);
            assert.equal(h.getEl('run-baseline-btn').disabled, true);
            assert.equal(h.getEl('open-portfolio-optimiser').disabled, true);
            assert.equal(h.getEl('portfolio-import-actions').hidden, false);
            assert.equal(h.sessionStore.size, 0);
            assert.equal(h.getEl('positions').inputs.every(inp => inp.disabled), true);
            assert.match(h.getEl('positions-weight-total').textContent, /Analysis blocked/);
            await h.submitRiskForm();
            assert.equal(h.getRiskPosts().length, 0, 'Must not submit starter or partial book');
        });
    }

    // 4. Non-finite JS numbers (NaN / Infinity) caught directly in validator
    await test('validator_rejects_nan_and_infinity', async () => {
        const h = createQuantHarness(async () => okJson(fixtures.portfolios.baseline_msft60_aapl40));
        assert.throws(() => h.sandbox.validatePortfolioImportSnapshot({
            snapshot: { portfolio_value: 100000, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: NaN }] }
        }), /AAPL/);
        assert.throws(() => h.sandbox.validatePortfolioImportSnapshot({
            snapshot: { portfolio_value: 100000, holdings: [{ symbol: 'MSFT', weight_pct: Infinity }, { symbol: 'AAPL', weight_pct: 40 }] }
        }), /MSFT/);
    });

    // 5. Singular holding grammar & cash exclusion maths preserved
    await test('single_holding_grammar_and_cash_maths', async () => {
        const h1 = createQuantHarness(async () => okJson(fixtures.portfolios.single_holding_valid));
        await h1.sandbox.importRiskPortfolio('fundamental');
        assert.equal(h1.getEl('portfolio-import-banner').textContent, '1 holding imported');
        assert.equal(h1.getEl('portfolio-value').value, 50000);

        const h2 = createQuantHarness(async () => okJson(fixtures.portfolios.valid_with_cash));
        await h2.sandbox.importRiskPortfolio('fundamental');
        assert.deepEqual(h2.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 60 },
            { ticker: 'AAPL', weight_pct: 40 }
        ]);
        assert.equal(h2.getEl('portfolio-value').value, 80000);
        assert.match(h2.getEl('portfolio-import-banner').textContent, /2 holdings imported · 20\.0% cash excluded/);
    });

    // 5b. Valid MSFT 60 + 40 cash
    await test('valid_msft60_cash40', async () => {
        const h = createQuantHarness(async () => okJson(fixtures.portfolios.valid_msft60_cash40));
        await h.sandbox.importRiskPortfolio('fundamental');
        assert.deepEqual(h.getDisplayedPositions(), [{ ticker: 'MSFT', weight_pct: 100 }]);
        assert.equal(h.getEl('portfolio-value').value, 60000);
        assert.equal(h.getEl('portfolio-import-banner').textContent, '1 holding imported · 40.0% cash excluded');
        assert.equal(h.getEl('run-btn').disabled, false);
        await h.submitRiskForm();
        const posts = h.getRiskPosts();
        assert.equal(posts.length, 0);
        assert.match(h.getEl('risk-error').textContent, /between 2 and 50 assets\. Current portfolio: 1\./);
    });

    // 5c. Inclusive rounding boundaries (99.5% and 100.5% accepted, with and without cash)
    await test('rounding_boundaries_accepted', async () => {
        const cases = [
            {
                label: 'zero_cash_99_5',
                payload: fixtures.portfolios.boundary_99_5_zero_cash,
                expectedPositions: [{ ticker: 'MSFT', weight_pct: 59.799 }, { ticker: 'AAPL', weight_pct: 40.201 }],
                expectedValue: 99500
            },
            {
                label: 'zero_cash_100_5',
                payload: fixtures.portfolios.boundary_100_5_zero_cash,
                expectedPositions: [{ ticker: 'MSFT', weight_pct: 60.199 }, { ticker: 'AAPL', weight_pct: 39.801 }],
                expectedValue: 100500
            },
            {
                label: 'cash_99_5',
                payload: { snapshot: { portfolio_value: 100000, cash_weight_pct: 39.5, holdings: [{ symbol: 'MSFT', weight_pct: 60 }] } },
                expectedPositions: [{ ticker: 'MSFT', weight_pct: 100 }],
                expectedValue: 60000
            },
            {
                label: 'cash_100_5',
                payload: { snapshot: { portfolio_value: 100000, cash_weight_pct: 40.5, holdings: [{ symbol: 'MSFT', weight_pct: 60 }] } },
                expectedPositions: [{ ticker: 'MSFT', weight_pct: 100 }],
                expectedValue: 60000
            },
            {
                label: 'three_holdings_99_5',
                payload: { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 33.3 }, { symbol: 'AAPL', weight_pct: 33.3 }, { symbol: 'NVDA', weight_pct: 32.9 }] } },
                expectedValue: 99500
            },
            {
                label: 'three_holdings_100_5',
                payload: { snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 33.4 }, { symbol: 'AAPL', weight_pct: 33.4 }, { symbol: 'NVDA', weight_pct: 33.7 }] } },
                expectedValue: 100500
            }
        ];

        for (const c of cases) {
            const h = createQuantHarness(async () => okJson(c.payload));
            await h.sandbox.importRiskPortfolio('fundamental');
            assert.equal(h.getEl('run-btn').disabled, false, `${c.label} should be accepted`);
            assert.equal(h.getEl('portfolio-import-actions').hidden, true, `${c.label} should not show blocked actions`);
            assert.equal(h.getEl('portfolio-value').value, c.expectedValue, `${c.label} value mismatch`);
            if (c.expectedPositions) {
                assert.deepEqual(h.getDisplayedPositions(), c.expectedPositions, `${c.label} positions mismatch`);
            }
            const sum = h.getDisplayedPositions().reduce((acc, p) => acc + p.weight_pct, 0);
            assert.ok(Math.abs(sum - 100) <= 0.001, `${c.label} normalised sum ${sum}`);
        }
    });

    // 6. HTTP 500 on first import blocks submission, retry succeeds with exact 60/40
    await test('http_500_blocks_then_retry_succeeds', async () => {
        let attempt = 0;
        const h = createQuantHarness(async () => {
            attempt += 1;
            if (attempt === 1) return { ok: false, status: 500, json: async () => ({ detail: 'Upstream failure' }) };
            return okJson(fixtures.portfolios.baseline_msft60_aapl40);
        }, { search: '?portfolio=custom-slug' });
        await h.sandbox.importRiskPortfolio('custom-slug');
        assert.match(h.getEl('portfolio-import-banner').textContent, /Portfolio request failed \(500\)/);
        assert.equal(h.getEl('run-btn').disabled, true);
        await h.submitRiskForm();
        assert.equal(h.getRiskPosts().length, 0);
        await h.sandbox.retryRiskPortfolioImport();
        assert.match(h.requests[1].url, /\/api\/portfolio\/custom-slug$/);
        assert.equal(h.getEl('run-btn').disabled, false);
        assert.equal(h.getEl('portfolio-import-actions').hidden, true);
        assert.deepEqual(h.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 60 },
            { ticker: 'AAPL', weight_pct: 40 }
        ]);
        await h.submitRiskForm();
        assert.equal(h.getRiskPosts().length, 1);
        assert.deepEqual(h.getRiskPosts()[0].positions, [
            { ticker: 'MSFT', weight: 0.6 },
            { ticker: 'AAPL', weight: 0.4 }
        ]);
    });

    // 6b. Under-100% zero-cash import blocks submission, retry succeeds with valid 60/40
    await test('under_100_blocks_then_retry_succeeds', async () => {
        let attempt = 0;
        const h = createQuantHarness(async () => {
            attempt += 1;
            if (attempt === 1) return okJson(fixtures.portfolios.under_100_msft60_zero_cash);
            return okJson(fixtures.portfolios.baseline_msft60_aapl40);
        });
        await h.sandbox.importRiskPortfolio('fundamental');
        assert.match(h.getEl('portfolio-import-banner').textContent, /below 100%.*60\.0%/i);
        assert.equal(h.getEl('run-btn').disabled, true);
        await h.submitRiskForm();
        assert.equal(h.getRiskPosts().length, 0);
        await h.sandbox.retryRiskPortfolioImport();
        assert.equal(h.getEl('run-btn').disabled, false);
        assert.deepEqual(h.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 60 },
            { ticker: 'AAPL', weight_pct: 40 }
        ]);
        await h.submitRiskForm();
        assert.equal(h.getRiskPosts().length, 1);
        assert.deepEqual(h.getRiskPosts()[0].positions, [
            { ticker: 'MSFT', weight: 0.6 },
            { ticker: 'AAPL', weight: 0.4 }
        ]);
    });

    // 7. Network loss blocks submission; explicit Use starter portfolio unblocks intentionally
    await test('network_loss_blocks_then_explicit_starter', async () => {
        const h = createQuantHarness(async () => { throw new TypeError('Failed to fetch'); });
        await h.sandbox.importRiskPortfolio('fundamental');
        assert.match(h.getEl('portfolio-import-banner').textContent, /Failed to fetch/);
        assert.equal(h.getEl('run-btn').disabled, true);
        await h.submitRiskForm();
        assert.equal(h.getRiskPosts().length, 0);

        h.sandbox.useStarterPortfolioAfterImportFailure();
        assert.equal(h.getEl('run-btn').disabled, false);
        assert.equal(h.getEl('portfolio-import-actions').hidden, true);
        assert.match(h.getEl('portfolio-import-banner').textContent, /Using starter portfolio/);
        assert.equal(h.getEl('portfolio-import-banner').getAttribute('role'), 'status');
        await h.submitRiskForm();
        assert.equal(h.getRiskPosts().length, 1);
        assert.deepEqual(h.getRiskPosts()[0].positions.map(p => p.ticker), ['AAPL', 'NVDA', 'JPM', 'GLD']);
    });

    // 8. Failed re-import (HTTP 500, network loss, null weight, MSFT 60 zero cash, MSFT 60 + AAPL 20 zero cash) preserves prior valid positions & diagnostics
    await test('failed_reimport_preserves_prior_valid_positions', async () => {
        let mode = 'ok';
        const h = createQuantHarness(async () => {
            if (mode === 'ok') return okJson(fixtures.portfolios.baseline_msft60_aapl40);
            if (mode === 'null') return okJson(fixtures.portfolios.missing_one_weight_null);
            if (mode === 'under60') return okJson(fixtures.portfolios.under_100_msft60_zero_cash);
            if (mode === 'under80') return okJson(fixtures.portfolios.under_100_msft60_aapl20_zero_cash);
            if (mode === 'net') throw new TypeError('Failed to fetch');
            return { ok: false, status: 500, json: async () => ({ detail: 'Boom' }) };
        });
        await h.sandbox.importRiskPortfolio('fundamental');
        await h.submitRiskForm();
        assert.equal(h.getRiskPosts().length, 1);
        assert.equal(h.getEl('risk-diagnostics').hidden, false);

        for (const nextMode of ['500', 'null', 'under60', 'under80', 'net']) {
            mode = nextMode;
            await h.sandbox.importRiskPortfolio('fundamental');
            assert.deepEqual(h.getDisplayedPositions(), [
                { ticker: 'MSFT', weight_pct: 60 },
                { ticker: 'AAPL', weight_pct: 40 }
            ]);
            assert.equal(h.getEl('portfolio-value').value, 100000);
            assert.equal(h.getEl('risk-diagnostics').hidden, false);
            assert.equal(h.getEl('run-btn').disabled, false);
            assert.equal(h.getEl('portfolio-import-actions').hidden, true);
            assert.equal(h.getRiskPosts().length, 1);
            assert.match(h.getEl('portfolio-import-banner').textContent, /Previous imported positions kept unchanged\./);
            if (nextMode === 'under60') {
                assert.match(h.getEl('portfolio-import-banner').textContent, /below 100%.*60\.0%/i);
            } else if (nextMode === 'under80') {
                assert.match(h.getEl('portfolio-import-banner').textContent, /below 100%.*80\.0%/i);
            }
        }
    });

    console.log(JSON.stringify({ suite: 'SW-16 Node import logic', total: results.length, passed: results.length, failed: 0, results }, null, 2));
}

run().catch(err => {
    console.error(err);
    process.exit(1);
});
