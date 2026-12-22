#!/usr/bin/env node
/**
 * SW-27 Node logic test: extracts the real invested-capital persistence,
 * excluded-cash labelling, legacy/corrupt confirmation, blocked-storage, and
 * submit-guard code directly from sethiquant.html and tests every SW-27 case
 * using the SW-26 synthetic fixtures with zero external network access.
 */
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const repoRoot = path.resolve(__dirname, '..', '..');
const quantHtml = fs.readFileSync(path.join(repoRoot, 'sethiquant.html'), 'utf8');
const fixtures = JSON.parse(
    fs.readFileSync(path.join(__dirname, 'fixtures', 'sw26-roundtrip-fixtures.json'), 'utf8')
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
    'function readRawRiskPositionRows',
    'function preparePortfolioOptimiser'
);
const optimiserGuardSnippet = extractBetween(
    quantHtml,
    'function preparePortfolioOptimiser',
    'const tickers = [...new Set(readRiskPositions'
);
const importAndInitSnippet = extractBetween(
    quantHtml,
    'function parseFiniteImportNumber',
    'function formatMoney'
);
const submitSnippet = extractBetween(
    quantHtml,
    "document.getElementById('risk-form').addEventListener('submit'",
    '// Feedback Form Engine (Web3Forms)'
);

function clone(v) {
    return JSON.parse(JSON.stringify(v));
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
        contains(name) { return set.has(name); }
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
        focused: false,
        classList: makeClassList(),
        setAttribute(k, v) { this.attrs[k] = String(v); },
        getAttribute(k) { return this.attrs[k]; },
        removeAttribute(k) { delete this.attrs[k]; },
        addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); },
        dispatch(type, event = {}) { (this.listeners[type] || []).forEach(fn => fn(event)); },
        focus() { this.focused = true; },
        querySelectorAll(sel) { return sel === 'input' ? this.inputs : []; },
        scrollIntoView() {},
        ...overrides
    };
}

function makeSharedStore() {
    const map = new Map();
    return {
        map,
        api: {
            getItem: k => (map.has(k) ? map.get(k) : null),
            setItem: (k, v) => map.set(k, String(v)),
            removeItem: k => map.delete(k)
        }
    };
}

function createQuantPage(options = {}) {
    const {
        fetchImpl = async () => ({ ok: false, status: 500, json: async () => ({}) }),
        search = '',
        storage = makeSharedStore().api
    } = options;

    const elements = new Map();
    const requests = [];

    const reg = (id, overrides) => {
        const el = makeEl(id, overrides);
        elements.set(id, el);
        return el;
    };

    reg('risk-import-portfolio');
    reg('portfolio-import-banner', { hidden: true });
    reg('portfolio-import-actions', { hidden: true });
    reg('portfolio-import-retry');
    reg('portfolio-import-use-starter');
    reg('portfolio-capital-banner', { hidden: true });
    reg('portfolio-capital-actions', { hidden: true });
    reg('portfolio-capital-confirm');
    reg('portfolio-capital-reimport');
    reg('portfolio-capital-use-starter', { hidden: true });
    reg('portfolio-capital-note');
    reg('risk-prefill-banner', { hidden: true });
    reg('risk-prefill-badge');
    reg('risk-prefill-message');
    reg('risk-prefill-reset', { hidden: true });
    reg('portfolio-value', { value: '100000' });
    reg('confidence', { value: '0.99' });
    reg('horizon', { value: '10' });
    reg('lookback', { value: '2y' });
    reg('positions-weight-total');
    reg('run-btn', { textContent: 'Run baseline analysis' });
    reg('run-baseline-btn', { textContent: 'Run baseline analysis' });
    reg('run-comparison-btn', { textContent: 'Run comparison' });
    reg('remove-risk-comparison');
    reg('open-portfolio-optimiser');
    reg('workflow-open-optimiser');
    reg('risk-error', { classList: makeClassList(['hidden']) });
    reg('risk-diagnostics', { hidden: true });
    reg('risk-form');

    const positionsContainer = reg('positions');
    Object.defineProperty(positionsContainer, 'innerHTML', {
        get() { return this._html || ''; },
        set(html) {
            this._html = String(html);
            for (const key of [...elements.keys()]) {
                if (/^(ticker|weight)-\d+$/.test(key)) elements.delete(key);
            }
            const tickers = [...this._html.matchAll(/id="(ticker-\d+)" value="([^"]*)"/g)];
            const weights = [...this._html.matchAll(/id="(weight-\d+)" type="number" value="([^"]*)"/g)];
            this.children = [];
            this.inputs = [];
            for (let i = 0; i < tickers.length; i += 1) {
                const tEl = makeEl(tickers[i][1], { value: tickers[i][2] });
                const wEl = makeEl(weights[i][1], { value: weights[i][2] });
                elements.set(tEl.id, tEl);
                elements.set(wEl.id, wEl);
                this.children.push({ index: i });
                this.inputs.push(tEl, wEl);
            }
        }
    });

    const sandbox = {
        console: { log() {}, warn() {}, error() {} },
        Intl,
        Math,
        Number,
        String,
        Array,
        Object,
        Set,
        Date,
        JSON,
        URLSearchParams,
        AbortSignal: { timeout: () => undefined },
        window: { location: { search, hash: '#section-var' }, addEventListener() {} },
        sessionStorage: storage,
        document: { getElementById: id => elements.get(id) || null },
        latestRiskData: null,
        comparisonAllocation: null,
        activeRiskOptions: [],
        customRiskStress: null,
        currentAllocation: null,
        removeAllocationComparison() { sandbox.comparisonAllocation = null; },
        alert(msg) { sandbox._lastAlert = msg; },
        fetch: async (url, init = {}) => {
            requests.push({ url: String(url), method: init.method || 'GET', body: init.body ? JSON.parse(init.body) : null });
            if (String(url).includes('/api/quant/risk/portfolio')) {
                return { ok: true, status: 200, json: async () => ({ ok: true }) };
            }
            return fetchImpl(url, init);
        },
        requestPortfolioRisk: async payload => {
            requests.push({ url: '/api/quant/risk/portfolio', method: 'POST', body: clone(payload) });
            return {
                diagnostics: { historical_observations: 500 },
                parametric: { var: 5000 },
                historical: { var: 4800 },
                monte_carlo: { var: 5100 }
            };
        },
        renderRiskResults() { elements.get('risk-diagnostics').hidden = false; }
    };

    const fullCode = `${riskHelpersSnippet}\n${positionRenderSnippet}\n${optimiserGuardSnippet}\nreturn false;\n}\n${importAndInitSnippet}\n${submitSnippet}`;
    vm.runInNewContext(fullCode, sandbox);

    return {
        sandbox,
        requests,
        getEl: id => elements.get(id),
        getDisplayedPositions() {
            return positionsContainer.children.map((_, i) => ({
                ticker: elements.get(`ticker-${i}`).value,
                weight_pct: Number(elements.get(`weight-${i}`).value)
            }));
        },
        getRiskPosts() {
            return requests.filter(r => r.url.includes('/api/quant/risk/portfolio'));
        },
        async flush() {
            for (let i = 0; i < 6; i += 1) await Promise.resolve();
        },
        async submitRiskForm() {
            const listeners = elements.get('risk-form').listeners.submit || [];
            for (const fn of listeners) {
                await fn({ preventDefault() {}, submitter: elements.get('run-btn') });
            }
        }
    };
}

function okJson(payload) {
    return { ok: true, status: 200, json: async () => clone(payload) };
}

const results = [];
async function test(name, fn) {
    await fn();
    results.push({ name, status: 'PASS' });
}

async function run() {
    // 1. SW-27 core round-trip: 60/20 + 20% cash -> reopen without query params -> £80,000 & 75/25
    await test('cash_portfolio_persists_and_restores_80000_and_75_25', async () => {
        const shared = makeSharedStore();
        const p1 = createQuantPage({
            search: '?portfolio=fundamental',
            storage: shared.api,
            fetchImpl: async () => okJson(fixtures.portfolios.sixty_twenty_plus_twenty_cash)
        });
        await p1.flush();

        assert.equal(p1.getEl('portfolio-value').value, 80000);
        assert.deepEqual(p1.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 75 },
            { ticker: 'AAPL', weight_pct: 25 }
        ]);
        assert.equal(p1.getEl('portfolio-import-banner').textContent, '2 holdings imported · 20.0% cash excluded');
        const note1 = p1.getEl('portfolio-capital-note').textContent;
        assert.match(note1, /Invested capital: £80,000/);
        assert.match(note1, /Excludes £20,000 cash/);
        assert.match(note1, /20\.0% of £100,000 total value/);

        const rawSaved = JSON.parse(shared.map.get('sethiway_risk_lab_positions_v1'));
        assert.equal(rawSaved.portfolioValue, 80000);
        assert.equal(rawSaved.totalPortfolioValue, 100000);
        assert.equal(rawSaved.cashWeightPct, 20);
        assert.equal(rawSaved.cashExcludedValue, 20000);

        // Reopen WITHOUT query parameters
        const p2 = createQuantPage({ search: '', storage: shared.api });
        await p2.flush();
        assert.equal(p2.getEl('portfolio-value').value, 80000);
        assert.deepEqual(p2.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 75 },
            { ticker: 'AAPL', weight_pct: 25 }
        ]);
        assert.equal(p2.getEl('portfolio-capital-banner').hidden, true);
        assert.equal(p2.getEl('portfolio-capital-actions').hidden, true);
        assert.equal(p2.getEl('run-btn').disabled, false);
        assert.match(p2.getEl('portfolio-capital-note').textContent, /Restored invested capital: £80,000.*Excludes £20,000 cash.*£100,000 total value/);

        await p2.submitRiskForm();
        const posts = p2.getRiskPosts();
        assert.equal(posts.length, 1);
        assert.equal(posts[0].body.portfolio_value, 80000);
        assert.deepEqual(posts[0].body.positions, [
            { ticker: 'MSFT', weight: 0.75 },
            { ticker: 'AAPL', weight: 0.25 }
        ]);
        assert.equal(posts[0].body.confidence, 0.99);
        assert.equal(posts[0].body.horizon_days, 10);
        assert.equal(posts[0].body.lookback, '2y');
        assert.equal(posts[0].body.simulations, 10000);
        assert.equal(posts[0].body.seed, 42);
    });

    // 2. 60/40 zero cash persists and restores £100,000 clearly labelled no cash excluded
    await test('zero_cash_60_40_persists_and_restores_100000', async () => {
        const shared = makeSharedStore();
        const p1 = createQuantPage({
            search: '?portfolio=fundamental',
            storage: shared.api,
            fetchImpl: async () => okJson(fixtures.portfolios.sixty_forty)
        });
        await p1.flush();
        assert.equal(p1.getEl('portfolio-value').value, 100000);
        assert.match(p1.getEl('portfolio-capital-note').textContent, /Invested capital: £100,000.*Total portfolio value: £100,000.*no cash excluded/i);

        const p2 = createQuantPage({ search: '', storage: shared.api });
        await p2.flush();
        assert.equal(p2.getEl('portfolio-value').value, 100000);
        assert.deepEqual(p2.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 60 },
            { ticker: 'AAPL', weight_pct: 40 }
        ]);
        assert.match(p2.getEl('portfolio-capital-note').textContent, /Restored invested capital: £100,000.*no cash excluded/i);
        await p2.submitRiskForm();
        const posts = p2.getRiskPosts();
        assert.equal(posts.length, 1);
        assert.equal(posts[0].body.portfolio_value, 100000);
        assert.deepEqual(posts[0].body.positions, [
            { ticker: 'MSFT', weight: 0.6 },
            { ticker: 'AAPL', weight: 0.4 }
        ]);
    });

    // 3. Reversed 40/60 zero cash preserves order & capital
    await test('reversed_40_60_preserves_order_and_capital', async () => {
        const shared = makeSharedStore();
        const p1 = createQuantPage({
            search: '?portfolio=fundamental',
            storage: shared.api,
            fetchImpl: async () => okJson(fixtures.portfolios.reversed_forty_sixty)
        });
        await p1.flush();
        const p2 = createQuantPage({ search: '', storage: shared.api });
        await p2.flush();
        assert.equal(p2.getEl('portfolio-value').value, 100000);
        assert.deepEqual(p2.getDisplayedPositions(), [
            { ticker: 'AAPL', weight_pct: 40 },
            { ticker: 'MSFT', weight_pct: 60 }
        ]);
    });

    // 4. Rounding boundary 100.5% zero cash preserves £100,500 invested vs £100,000 total
    await test('rounding_boundary_100_5_restores_100500', async () => {
        const shared = makeSharedStore();
        const payload = {
            snapshot: {
                portfolio_value: 100000,
                cash_weight_pct: 0,
                holdings: [{ symbol: 'MSFT', weight_pct: 60.5 }, { symbol: 'AAPL', weight_pct: 40 }]
            }
        };
        const p1 = createQuantPage({
            search: '?portfolio=fundamental',
            storage: shared.api,
            fetchImpl: async () => okJson(payload)
        });
        await p1.flush();
        assert.equal(p1.getEl('portfolio-value').value, 100500);
        const p2 = createQuantPage({ search: '', storage: shared.api });
        await p2.flush();
        assert.equal(p2.getEl('portfolio-value').value, 100500);
        assert.match(p2.getEl('portfolio-capital-note').textContent, /£100,500.*£100,000.*no cash excluded/);
    });

    // 5. Legacy record lacking portfolioValue blocks submission until explicit confirmation
    await test('legacy_record_missing_capital_requires_explicit_confirmation', async () => {
        const shared = makeSharedStore();
        shared.map.set('sethiway_risk_lab_positions_v1', JSON.stringify({
            source: 'imported',
            positions: [['MSFT', 75], ['AAPL', 25]],
            updatedAt: 1700000000000
        }));

        const p = createQuantPage({ search: '', storage: shared.api });
        await p.flush();
        assert.equal(p.getEl('portfolio-value').value, '');
        assert.equal(p.getEl('portfolio-value').getAttribute('aria-invalid'), 'true');
        assert.equal(p.getEl('portfolio-capital-banner').hidden, false);
        assert.match(p.getEl('portfolio-capital-banner').textContent, /missing.*not defaulted to £100,000/i);
        assert.equal(p.getEl('portfolio-capital-actions').hidden, false);
        assert.equal(p.getEl('portfolio-capital-confirm').hidden, false);
        assert.equal(p.getEl('portfolio-capital-use-starter').hidden, true);
        assert.equal(p.getEl('run-btn').disabled, true);
        assert.equal(p.getEl('run-baseline-btn').disabled, true);
        assert.equal(p.getEl('open-portfolio-optimiser').disabled, true);
        assert.equal(p.getEl('positions').inputs.every(inp => inp.disabled), true);
        assert.equal(p.getEl('portfolio-value').disabled, false);

        // Direct submit blocked
        await p.submitRiskForm();
        assert.equal(p.getRiskPosts().length, 0);
        assert.match(p.getEl('risk-error').textContent, /Confirm invested capital/i);

        // Optimiser blocked
        assert.equal(p.sandbox.preparePortfolioOptimiser(), undefined);

        // Confirm with empty/zero/negative stays blocked
        for (const badVal of ['', '0', '-500', 'abc']) {
            p.getEl('portfolio-value').value = badVal;
            assert.equal(p.sandbox.confirmRiskInvestedCapital(), false);
            assert.equal(p.getEl('run-btn').disabled, true);
        }

        // Typing 80000 without clicking Confirm still blocks submission
        p.getEl('portfolio-value').value = '80000';
        p.getEl('portfolio-value').dispatch('input');
        assert.equal(p.getEl('run-btn').disabled, true);
        await p.submitRiskForm();
        assert.equal(p.getRiskPosts().length, 0);

        // Clicking Confirm unlocks, persists £80,000, and submits £80,000
        assert.equal(p.sandbox.confirmRiskInvestedCapital(), true);
        assert.equal(p.getEl('portfolio-capital-banner').hidden, true);
        assert.equal(p.getEl('portfolio-capital-actions').hidden, true);
        assert.equal(p.getEl('portfolio-value').getAttribute('aria-invalid'), undefined);
        assert.equal(p.getEl('run-btn').disabled, false);
        assert.equal(p.getEl('positions').inputs.every(inp => !inp.disabled), true);
        assert.match(p.getEl('portfolio-capital-note').textContent, /£80,000.*confirmed/i);

        const savedAfter = JSON.parse(shared.map.get('sethiway_risk_lab_positions_v1'));
        assert.equal(savedAfter.portfolioValue, 80000);
        await p.submitRiskForm();
        assert.equal(p.getRiskPosts().length, 1);
        assert.equal(p.getRiskPosts()[0].body.portfolio_value, 80000);
        assert.deepEqual(p.getRiskPosts()[0].body.positions, [
            { ticker: 'MSFT', weight: 0.75 },
            { ticker: 'AAPL', weight: 0.25 }
        ]);
    });

    // 6. Legacy record with ?ticker=MSFT must NOT overwrite positions or drop confirmation guard
    await test('legacy_record_protected_from_ticker_query', async () => {
        const shared = makeSharedStore();
        shared.map.set('sethiway_risk_lab_positions_v1', JSON.stringify({
            source: 'imported',
            positions: [['MSFT', 75], ['AAPL', 25]],
            updatedAt: 1700000000000
        }));
        const p = createQuantPage({ search: '?ticker=NVDA', storage: shared.api });
        await p.flush();
        assert.deepEqual(p.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 75 },
            { ticker: 'AAPL', weight_pct: 25 }
        ]);
        assert.equal(p.getEl('run-btn').disabled, true);
        assert.match(p.getEl('risk-prefill-badge').textContent, /Existing portfolio kept/i);
    });

    // 7. Corrupt portfolioValue field variants all require explicit confirmation
    const badCapitals = [null, 0, -500, '', '   ', 'abc', true, false, [], {}];
    for (const badCapital of badCapitals) {
        await test(`corrupt_capital_value_${JSON.stringify(badCapital)}`, async () => {
            const shared = makeSharedStore();
            shared.map.set('sethiway_risk_lab_positions_v1', JSON.stringify({
                source: 'imported',
                positions: [['MSFT', 75], ['AAPL', 25]],
                portfolioValue: badCapital,
                updatedAt: 1700000000000
            }));
            const p = createQuantPage({ search: '', storage: shared.api });
            await p.flush();
            assert.equal(p.getEl('portfolio-value').value, '');
            assert.equal(p.getEl('run-btn').disabled, true);
            assert.equal(p.getEl('portfolio-capital-banner').hidden, false);
            assert.match(p.getEl('portfolio-capital-banner').textContent, /invalid.*not defaulted to £100,000/i);
            await p.submitRiskForm();
            assert.equal(p.getRiskPosts().length, 0);
        });
    }

    // 8. Corrupt JSON / unreadable record blocks submission, hides confirm, offers re-import & starter
    const corruptRawRecords = [
        '{bad json',
        'null',
        JSON.stringify({ source: 'unknown', positions: [['MSFT', 100]] }),
        JSON.stringify({ source: 'imported', positions: [] })
    ];
    for (let i = 0; i < corruptRawRecords.length; i += 1) {
        await test(`corrupt_record_structure_${i}`, async () => {
            const shared = makeSharedStore();
            shared.map.set('sethiway_risk_lab_positions_v1', corruptRawRecords[i]);
            const p = createQuantPage({
                search: '',
                storage: shared.api,
                fetchImpl: async () => okJson(fixtures.portfolios.sixty_twenty_plus_twenty_cash)
            });
            await p.flush();
            assert.equal(p.getEl('portfolio-value').value, '');
            assert.equal(p.getEl('portfolio-value').disabled, true);
            assert.equal(p.getEl('run-btn').disabled, true);
            assert.equal(p.getEl('portfolio-capital-banner').hidden, false);
            assert.match(p.getEl('portfolio-capital-banner').textContent, /could not be read/i);
            assert.equal(p.getEl('portfolio-capital-confirm').hidden, true);
            assert.equal(p.getEl('portfolio-capital-use-starter').hidden, false);
            await p.submitRiskForm();
            assert.equal(p.getRiskPosts().length, 0);

            // Re-import recovers cleanly
            await p.sandbox.retryRiskPortfolioImport();
            assert.equal(p.getEl('portfolio-capital-banner').hidden, true);
            assert.equal(p.getEl('run-btn').disabled, false);
            assert.equal(p.getEl('portfolio-value').disabled, false);
            assert.equal(p.getEl('portfolio-value').value, 80000);
            assert.deepEqual(p.getDisplayedPositions(), [
                { ticker: 'MSFT', weight_pct: 75 },
                { ticker: 'AAPL', weight_pct: 25 }
            ]);
        });
    }

    // 9. Corrupt record + failed re-import keeps blocked and avoids duplicate action rows, then explicit starter unlocks
    await test('corrupt_record_failed_reimport_then_starter', async () => {
        const shared = makeSharedStore();
        shared.map.set('sethiway_risk_lab_positions_v1', '{bad');
        const p = createQuantPage({
            search: '',
            storage: shared.api,
            fetchImpl: async () => ({ ok: false, status: 500, json: async () => ({}) })
        });
        await p.flush();
        await p.sandbox.retryRiskPortfolioImport();
        assert.equal(p.getEl('run-btn').disabled, true);
        assert.equal(p.getEl('portfolio-import-actions').hidden, false);
        assert.equal(p.getEl('portfolio-capital-actions').hidden, true, 'Must not show duplicate recovery button rows');
        await p.submitRiskForm();
        assert.equal(p.getRiskPosts().length, 0);

        p.sandbox.useStarterPortfolioAfterImportFailure();
        assert.equal(p.getEl('run-btn').disabled, false);
        assert.equal(p.getEl('portfolio-capital-banner').hidden, true);
        assert.equal(p.getEl('portfolio-value').value, '100000');
        assert.equal(p.getEl('portfolio-value').disabled, false);
    });

    // 10. Legacy record + failed re-import keeps positions & stays blocked
    await test('legacy_record_failed_reimport_stays_blocked', async () => {
        const shared = makeSharedStore();
        shared.map.set('sethiway_risk_lab_positions_v1', JSON.stringify({
            source: 'imported',
            positions: [['MSFT', 75], ['AAPL', 25]],
            updatedAt: 1700000000000
        }));
        let mode = '500';
        const p = createQuantPage({
            search: '',
            storage: shared.api,
            fetchImpl: async () => {
                if (mode === '500') return { ok: false, status: 500, json: async () => ({}) };
                if (mode === 'under80') return okJson(fixtures.portfolios.invalid_under_100_zero_cash);
                if (mode === 'null') return okJson(fixtures.portfolios.invalid_null_weight);
                throw new TypeError('Failed to fetch');
            }
        });
        await p.flush();
        for (const m of ['500', 'under80', 'null', 'net']) {
            mode = m;
            await p.sandbox.retryRiskPortfolioImport();
            assert.equal(p.getEl('run-btn').disabled, true, `Must stay blocked after ${m}`);
            assert.equal(p.getEl('portfolio-value').value, '');
            assert.equal(p.getEl('portfolio-capital-banner').hidden, false);
            assert.equal(p.getEl('portfolio-capital-actions').hidden, false);
            assert.deepEqual(p.getDisplayedPositions(), [
                { ticker: 'MSFT', weight_pct: 75 },
                { ticker: 'AAPL', weight_pct: 25 }
            ]);
            assert.match(p.getEl('portfolio-import-banner').textContent, /confirm invested capital/i);
            await p.submitRiskForm();
            assert.equal(p.getRiskPosts().length, 0);
        }
    });

    // 11. Valid 60/20 + 20% cash book + failed re-import preserves £80,000, cash note, and sessionStorage
    await test('valid_cash_book_failed_reimport_preserves_80000_and_storage', async () => {
        const shared = makeSharedStore();
        let mode = 'ok';
        const p = createQuantPage({
            search: '?portfolio=fundamental',
            storage: shared.api,
            fetchImpl: async () => {
                if (mode === 'ok') return okJson(fixtures.portfolios.sixty_twenty_plus_twenty_cash);
                if (mode === '500') return { ok: false, status: 500, json: async () => ({}) };
                if (mode === 'under80') return okJson(fixtures.portfolios.invalid_under_100_zero_cash);
                if (mode === 'null') return okJson(fixtures.portfolios.invalid_null_weight);
                throw new TypeError('Failed to fetch');
            }
        });
        await p.flush();
        const savedBefore = shared.map.get('sethiway_risk_lab_positions_v1');

        for (const m of ['500', 'under80', 'null', 'net']) {
            mode = m;
            await p.sandbox.importRiskPortfolio('fundamental');
            assert.equal(p.getEl('portfolio-value').value, 80000);
            assert.deepEqual(p.getDisplayedPositions(), [
                { ticker: 'MSFT', weight_pct: 75 },
                { ticker: 'AAPL', weight_pct: 25 }
            ]);
            assert.match(p.getEl('portfolio-capital-note').textContent, /£80,000.*Excludes £20,000 cash/);
            assert.equal(shared.map.get('sethiway_risk_lab_positions_v1'), savedBefore);
            assert.equal(p.getEl('run-btn').disabled, false);
        }
        await p.submitRiskForm();
        assert.equal(p.getRiskPosts().length, 1);
        assert.equal(p.getRiskPosts()[0].body.portfolio_value, 80000);
    });

    // 12. Snapshot omitting portfolio_value requires confirmation and does not default to £100,000
    await test('import_omitting_portfolio_value_requires_confirmation', async () => {
        const shared = makeSharedStore();
        const payload = {
            snapshot: {
                cash_weight_pct: 0,
                holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: 40 }]
            }
        };
        const p = createQuantPage({
            search: '?portfolio=fundamental',
            storage: shared.api,
            fetchImpl: async () => okJson(payload)
        });
        await p.flush();
        assert.equal(p.getEl('portfolio-value').value, '');
        assert.equal(p.getEl('run-btn').disabled, true);
        assert.equal(p.getEl('portfolio-capital-banner').hidden, false);
        assert.match(p.getEl('portfolio-import-banner').textContent, /Invested capital missing/i);
        const saved = JSON.parse(shared.map.get('sethiway_risk_lab_positions_v1'));
        assert.equal(Object.hasOwn(saved, 'portfolioValue'), false);
        await p.submitRiskForm();
        assert.equal(p.getRiskPosts().length, 0);
    });

    // 13. Blocked sessionStorage (both read/write throw) works in-tab with clear non-persistence warning
    await test('blocked_storage_import_works_in_tab_with_warning', async () => {
        const throwingStorage = {
            getItem() { throw new Error('SecurityError'); },
            setItem() { throw new Error('SecurityError'); },
            removeItem() { throw new Error('SecurityError'); }
        };
        const p1 = createQuantPage({
            search: '?portfolio=fundamental',
            storage: throwingStorage,
            fetchImpl: async () => okJson(fixtures.portfolios.sixty_twenty_plus_twenty_cash)
        });
        await p1.flush();
        assert.equal(p1.getEl('portfolio-value').value, 80000);
        assert.deepEqual(p1.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 75 },
            { ticker: 'AAPL', weight_pct: 25 }
        ]);
        assert.equal(p1.getEl('run-btn').disabled, false);
        assert.match(p1.getEl('portfolio-capital-note').textContent, /£80,000.*Excludes £20,000 cash/);
        assert.match(p1.getEl('portfolio-capital-note').textContent, /Session storage unavailable/i);
        await p1.submitRiskForm();
        assert.equal(p1.getRiskPosts().length, 1);
        assert.equal(p1.getRiskPosts()[0].body.portfolio_value, 80000);

        // Reopen without query params while storage is blocked -> safe starter fallback, no crash
        const p2 = createQuantPage({ search: '', storage: throwingStorage });
        await p2.flush();
        assert.equal(p2.getEl('portfolio-value').value, '100000');
        assert.equal(p2.getEl('portfolio-capital-banner').hidden, true);
        assert.equal(p2.getEl('run-btn').disabled, false);
        assert.match(p2.getEl('portfolio-capital-note').textContent, /Session storage unavailable/i);
    });

    // 14. Custom holdings edits and Markowitz replacement preserve £80,000 & clear stale cash breakdown
    await test('custom_edits_and_value_edits_preserve_capital_without_stale_cash', async () => {
        const shared = makeSharedStore();
        const p1 = createQuantPage({
            search: '?portfolio=fundamental',
            storage: shared.api,
            fetchImpl: async () => okJson(fixtures.portfolios.sixty_twenty_plus_twenty_cash)
        });
        await p1.flush();

        // Edit weights to 50/50
        p1.getEl('weight-0').value = '50';
        p1.getEl('weight-1').value = '50';
        p1.getEl('positions').dispatch('input');
        const noteAfterCustom = p1.getEl('portfolio-capital-note').textContent;
        assert.match(noteAfterCustom, /£80,000/);
        assert.doesNotMatch(noteAfterCustom, /20\.0% of £100,000/);

        const p2 = createQuantPage({ search: '', storage: shared.api });
        await p2.flush();
        assert.equal(p2.getEl('portfolio-value').value, 80000);
        assert.deepEqual(p2.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 50 },
            { ticker: 'AAPL', weight_pct: 50 }
        ]);

        // Manual edit of invested capital persists cleanly
        p2.getEl('portfolio-value').value = '95000';
        p2.getEl('portfolio-value').dispatch('input');
        const p3 = createQuantPage({ search: '', storage: shared.api });
        await p3.flush();
        assert.equal(p3.getEl('portfolio-value').value, 95000);
        assert.deepEqual(p3.getDisplayedPositions(), [
            { ticker: 'MSFT', weight_pct: 50 },
            { ticker: 'AAPL', weight_pct: 50 }
        ]);
        await p3.submitRiskForm();
        assert.equal(p3.getRiskPosts()[0].body.portfolio_value, 95000);

        // Markowitz replacement preserves £95,000
        p3.sandbox.currentAllocation = { MSFT: 40, AAPL: 60 };
        p3.sandbox.importMarkowitzWeights();
        const savedOpt = JSON.parse(shared.map.get('sethiway_risk_lab_positions_v1'));
        assert.equal(savedOpt.source, 'optimised');
        assert.equal(savedOpt.portfolioValue, 95000);
        assert.equal(savedOpt.cashWeightPct, undefined);
    });

    // 15. Re-import replacing 60/20 + 20% cash with 60/40 clears stale cash note
    await test('reimport_replaces_cash_book_with_zero_cash_cleanly', async () => {
        const shared = makeSharedStore();
        let mode = 'cash';
        const p = createQuantPage({
            search: '?portfolio=fundamental',
            storage: shared.api,
            fetchImpl: async () => okJson(
                mode === 'cash'
                    ? fixtures.portfolios.sixty_twenty_plus_twenty_cash
                    : fixtures.portfolios.sixty_forty
            )
        });
        await p.flush();
        assert.match(p.getEl('portfolio-capital-note').textContent, /£80,000.*Excludes £20,000 cash/);
        mode = 'zero';
        await p.sandbox.importRiskPortfolio('fundamental');
        assert.equal(p.getEl('portfolio-value').value, 100000);
        assert.match(p.getEl('portfolio-capital-note').textContent, /£100,000.*no cash excluded/i);
        assert.doesNotMatch(p.getEl('portfolio-capital-note').textContent, /£20,000 cash/);
    });

    console.log(JSON.stringify({ suite: 'SW-27 Node invested capital logic', total: results.length, passed: results.length, failed: 0, results }, null, 2));
}

run().catch(err => {
    console.error(err);
    process.exit(1);
});
