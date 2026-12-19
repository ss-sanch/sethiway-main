#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const REPO_ROOT = path.resolve(__dirname, '..', '..');
const HTML_PATH = path.join(REPO_ROOT, 'sethiportfolio.html');
const FIXTURES_PATH = path.join(__dirname, 'fixtures', 'sw17-largest-fixtures.json');

const html = fs.readFileSync(HTML_PATH, 'utf8');
const fixtures = JSON.parse(fs.readFileSync(FIXTURES_PATH, 'utf8'));

function checkInlineScriptsSyntax(sourceHtml) {
    const scriptRegex = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
    let count = 0;
    let match;
    while ((match = scriptRegex.exec(sourceHtml)) !== null) {
        const attrs = match[1] || '';
        if (/\bsrc\s*=/i.test(attrs)) continue;
        const body = match[2];
        new vm.Script(body, { filename: `sethiportfolio.html#script-${count + 1}` });
        count += 1;
    }
    assert.ok(count > 0, 'Expected at least one inline script block in sethiportfolio.html');
    return count;
}

function extractFunctionSource(source, name) {
    const marker = `function ${name}(`;
    const start = source.indexOf(marker);
    assert.notEqual(start, -1, `Could not find ${marker} in sethiportfolio.html`);
    const braceStart = source.indexOf('{', start);
    assert.notEqual(braceStart, -1, `Could not find opening brace for ${name}`);

    let depth = 0;
    let inSingle = false;
    let inDouble = false;
    let inTemplate = false;
    let inLineComment = false;
    let inBlockComment = false;
    let escaped = false;

    for (let i = braceStart; i < source.length; i += 1) {
        const ch = source[i];
        const next = source[i + 1];

        if (inLineComment) {
            if (ch === '\n') inLineComment = false;
            continue;
        }
        if (inBlockComment) {
            if (ch === '*' && next === '/') {
                inBlockComment = false;
                i += 1;
            }
            continue;
        }
        if (escaped) {
            escaped = false;
            continue;
        }
        if (inSingle) {
            if (ch === '\\') escaped = true;
            else if (ch === "'") inSingle = false;
            continue;
        }
        if (inDouble) {
            if (ch === '\\') escaped = true;
            else if (ch === '"') inDouble = false;
            continue;
        }
        if (inTemplate) {
            if (ch === '\\') escaped = true;
            else if (ch === '`') inTemplate = false;
            continue;
        }

        if (ch === '/' && next === '/') {
            inLineComment = true;
            i += 1;
            continue;
        }
        if (ch === '/' && next === '*') {
            inBlockComment = true;
            i += 1;
            continue;
        }
        if (ch === "'") { inSingle = true; continue; }
        if (ch === '"') { inDouble = true; continue; }
        if (ch === '`') { inTemplate = true; continue; }

        if (ch === '{') depth += 1;
        else if (ch === '}') {
            depth -= 1;
            if (depth === 0) return source.slice(start, i + 1);
        }
    }
    throw new Error(`Unterminated function body for ${name}`);
}

function deepFreeze(value) {
    if (value && typeof value === 'object' && !Object.isFrozen(value)) {
        Object.freeze(value);
        for (const key of Object.keys(value)) {
            deepFreeze(value[key]);
        }
    }
    return value;
}

function buildSnapshot(testCase) {
    const holdings = testCase.holdings.map(entry => {
        const base = { ...fixtures.holdings_catalog[entry.ref] };
        if (Object.prototype.hasOwnProperty.call(entry, 'symbol_override')) {
            base.symbol = entry.symbol_override;
        }
        if (entry.omit_weight) {
            delete base.weight_pct;
        } else {
            base.weight_pct = entry.weight_pct;
        }
        return base;
    });
    return {
        ...fixtures.base_snapshot,
        cash_weight_pct: testCase.cash_weight_pct,
        holdings,
    };
}

function createHarness() {
    const elements = new Map();
    const makeEl = () => ({ textContent: '', innerHTML: '', children: [] });
    for (const id of ['weights-chart', 'largest-position', 'holdings-count', 'holdings-table']) {
        elements.set(id, makeEl());
    }
    const plotlyCalls = [];
    const expandCalls = [];
    const context = {
        console,
        Number,
        String,
        Array,
        Object,
        Math,
        encodeURIComponent,
        document: {
            getElementById(id) {
                if (!elements.has(id)) elements.set(id, makeEl());
                return elements.get(id);
            },
        },
        Plotly: {
            react(id, traces) {
                plotlyCalls.push({ id, traces });
            },
        },
        fmtMoney(value, currency) {
            return Number.isFinite(value) ? `${currency || 'GBP'} ${value.toFixed(2)}` : '—';
        },
        fmtPct(value) {
            return Number.isFinite(value) ? `${value.toFixed(2)}%` : '—';
        },
        updateExpandableList(id, count) {
            expandCalls.push({ id, count });
        },
    };
    vm.createContext(context);
    const code = [
        extractFunctionSource(html, 'isFinitePercent'),
        extractFunctionSource(html, 'getLargestPositionSummary'),
        extractFunctionSource(html, 'renderHoldings'),
        extractFunctionSource(html, 'hasPortfolioData'),
    ].join('\n\n');
    vm.runInContext(code, context, { filename: 'sethiportfolio-sw17-extracted.js' });
    return { context, elements, plotlyCalls, expandCalls };
}

function run() {
    const inlineCount = checkInlineScriptsSyntax(html);
    console.log(`PASS syntax check (${inlineCount} inline script block(s))`);

    let passed = 0;
    const { context, elements, plotlyCalls } = createHarness();

    for (const testCase of fixtures.cases) {
        const snapshot = buildSnapshot(testCase);
        const beforeJson = JSON.stringify(snapshot);
        deepFreeze(snapshot);

        plotlyCalls.length = 0;
        elements.get('largest-position').textContent = '';
        elements.get('holdings-count').textContent = '';
        elements.get('holdings-table').innerHTML = '';
        elements.get('weights-chart').innerHTML = '';

        const summary = context.getLargestPositionSummary(snapshot);
        assert.equal(summary.text, testCase.expected_text, `${testCase.id}: summary.text`);
        assert.equal(summary.status, testCase.expected_status, `${testCase.id}: summary.status`);

        const coreValid = context.hasPortfolioData(
            { portfolio: fixtures.portfolio, snapshot },
            fixtures.performance
        );
        assert.equal(coreValid, testCase.expect_core_valid, `${testCase.id}: hasPortfolioData`);

        context.renderHoldings(snapshot);
        assert.equal(
            elements.get('largest-position').textContent,
            testCase.expected_text,
            `${testCase.id}: #largest-position DOM text`
        );
        assert.equal(
            elements.get('holdings-count').textContent,
            `${snapshot.holdings.length} position${snapshot.holdings.length === 1 ? '' : 's'}`,
            `${testCase.id}: #holdings-count DOM text`
        );
        assert.equal(JSON.stringify(snapshot), beforeJson, `${testCase.id}: input snapshot must remain unchanged`);

        const rowSymbols = [...elements.get('holdings-table').innerHTML.matchAll(/title="Analyse ([^"]+) in SethiStock"/g)].map(m => m[1]);
        assert.deepEqual(rowSymbols, testCase.expected_order, `${testCase.id}: table row order preserved`);

        if (testCase.expected_status === 'single' || testCase.expected_status === 'tie') {
            assert.ok(plotlyCalls.length === 1, `${testCase.id}: expected Plotly.react call`);
            const chartLabels = plotlyCalls[0].traces[0].labels.filter(label => label !== 'Cash');
            const expectedPositiveOrder = snapshot.holdings
                .filter(h => typeof h?.weight_pct === 'number' && Number.isFinite(h.weight_pct) && h.weight_pct > 0 && h.weight_pct <= 100)
                .map(h => h.symbol.trim());
            assert.deepEqual(chartLabels, expectedPositiveOrder, `${testCase.id}: chart label order preserved`);
        } else if (testCase.expected_status === 'unavailable' || testCase.expected_status === 'empty') {
            assert.equal(/%/.test(summary.text), false, `${testCase.id}: must not fabricate percentage`);
            assert.equal(/NaN|Infinity/i.test(elements.get('holdings-table').innerHTML), false, `${testCase.id}: table must not contain NaN/Infinity`);
        } else if (testCase.expected_status === 'cash') {
            assert.equal(/%/.test(summary.text), false, `${testCase.id}: Cash fallback must not fabricate percentage`);
        }

        passed += 1;
        console.log(`PASS ${testCase.id}: ${summary.text}`);
    }

    const jsOnlyCases = [
        { id: 'js_nan_weight', snapshot: { holdings: [{ symbol: 'AAPL', weight_pct: Number.NaN }] }, expectedText: 'Unavailable', expectedStatus: 'unavailable' },
        { id: 'js_pos_infinity', snapshot: { holdings: [{ symbol: 'AAPL', weight_pct: Number.POSITIVE_INFINITY }] }, expectedText: 'Unavailable', expectedStatus: 'unavailable' },
        { id: 'js_neg_infinity', snapshot: { holdings: [{ symbol: 'AAPL', weight_pct: Number.NEGATIVE_INFINITY }] }, expectedText: 'Unavailable', expectedStatus: 'unavailable' },
        { id: 'js_mixed_nan_and_valid', snapshot: { holdings: [{ symbol: 'AAPL', weight_pct: Number.NaN }, { symbol: 'MSFT', weight_pct: 60 }] }, expectedText: 'Unavailable', expectedStatus: 'unavailable' },
        { id: 'js_undefined_weight', snapshot: { holdings: [{ symbol: 'AAPL', weight_pct: undefined }, { symbol: 'MSFT', weight_pct: 60 }] }, expectedText: 'Unavailable', expectedStatus: 'unavailable' },
        { id: 'js_object_weight', snapshot: { holdings: [{ symbol: 'AAPL', weight_pct: {} }] }, expectedText: 'Unavailable', expectedStatus: 'unavailable' },
        { id: 'js_array_weight', snapshot: { holdings: [{ symbol: 'AAPL', weight_pct: [60] }] }, expectedText: 'Unavailable', expectedStatus: 'unavailable' },
        { id: 'js_null_holding', snapshot: { holdings: [null, { symbol: 'MSFT', weight_pct: 60 }] }, expectedText: 'Unavailable', expectedStatus: 'unavailable' },
        { id: 'js_null_snapshot', snapshot: null, expectedText: '—', expectedStatus: 'unavailable' },
        { id: 'js_undefined_snapshot', snapshot: undefined, expectedText: '—', expectedStatus: 'unavailable' },
        { id: 'js_missing_holdings_array', snapshot: { cash_weight_pct: 100 }, expectedText: '—', expectedStatus: 'unavailable' },
        { id: 'js_holdings_null', snapshot: { holdings: null }, expectedText: '—', expectedStatus: 'unavailable' },
    ];

    for (const tc of jsOnlyCases) {
        if (tc.snapshot && typeof tc.snapshot === 'object') deepFreeze(tc.snapshot);
        plotlyCalls.length = 0;
        const summary = context.getLargestPositionSummary(tc.snapshot);
        assert.equal(summary.text, tc.expectedText, `${tc.id}: summary.text`);
        assert.equal(summary.status, tc.expectedStatus, `${tc.id}: summary.status`);
        assert.equal(/%/.test(summary.text), false, `${tc.id}: no fabricated percentage`);

        context.renderHoldings(tc.snapshot);
        assert.equal(elements.get('largest-position').textContent, tc.expectedText, `${tc.id}: DOM text`);
        assert.equal(/NaN|Infinity/i.test(elements.get('holdings-table').innerHTML), false, `${tc.id}: no NaN/Infinity in table`);

        passed += 1;
        console.log(`PASS ${tc.id}: ${summary.text}`);
    }

    console.log(`\nSW-17 Node logic suite: ${passed} / ${passed} PASS`);
}

run();
