#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const REPO_ROOT = path.resolve(__dirname, '..', '..');
const HTML_PATH = path.join(REPO_ROOT, 'sethiportfolio.html');
const FIXTURES_PATH = path.join(__dirname, 'fixtures', 'sw28-portfolio-totals-fixtures.json');
const SW16_COMMIT = '46689f30cbf2aac4eb4b9dfde17435bba70a3548';

const html = fs.readFileSync(HTML_PATH, 'utf8');
const fixtures = JSON.parse(fs.readFileSync(FIXTURES_PATH, 'utf8'));

function checkInlineScriptsSyntax(sourceHtml) {
    const scriptRegex = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
    let count = 0;
    let match;
    while ((match = scriptRegex.exec(sourceHtml)) !== null) {
        const attrs = match[1] || '';
        if (/\bsrc\s*=/i.test(attrs)) continue;
        new vm.Script(match[2], { filename: `sethiportfolio.html#script-${count + 1}` });
        count += 1;
    }
    assert.ok(count > 0, 'Expected at least one inline script block in sethiportfolio.html');
    return count;
}

function extractFunctionSource(source, name) {
    const marker = `function ${name}(`;
    const start = source.indexOf(marker);
    assert.notEqual(start, -1, `Could not find ${marker}`);
    let parenDepth = 0;
    let paramsEnd = -1;
    for (let i = start + marker.length - 1; i < source.length; i += 1) {
        if (source[i] === '(') parenDepth += 1;
        else if (source[i] === ')') {
            parenDepth -= 1;
            if (parenDepth === 0) {
                paramsEnd = i;
                break;
            }
        }
    }
    assert.notEqual(paramsEnd, -1, `Could not find parameter list end for ${name}`);
    const braceStart = source.indexOf('{', paramsEnd);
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
        if (inLineComment) { if (ch === '\n') inLineComment = false; continue; }
        if (inBlockComment) { if (ch === '*' && next === '/') { inBlockComment = false; i += 1; } continue; }
        if (escaped) { escaped = false; continue; }
        if (inSingle) { if (ch === '\\') escaped = true; else if (ch === "'") inSingle = false; continue; }
        if (inDouble) { if (ch === '\\') escaped = true; else if (ch === '"') inDouble = false; continue; }
        if (inTemplate) { if (ch === '\\') escaped = true; else if (ch === '`') inTemplate = false; continue; }
        if (ch === '/' && next === '/') { inLineComment = true; i += 1; continue; }
        if (ch === '/' && next === '*') { inBlockComment = true; i += 1; continue; }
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
        for (const key of Object.keys(value)) deepFreeze(value[key]);
    }
    return value;
}

function buildSnapshot(testCase) {
    const holdings = testCase.holdings.map(entry => {
        const base = { ...fixtures.holdings_catalog[entry.ref] };
        if (Object.hasOwn(entry, 'symbol_override')) base.symbol = entry.symbol_override;
        if (entry.omit_weight) delete base.weight_pct;
        else base.weight_pct = entry.weight_pct;
        return base;
    });
    const snapshot = { ...fixtures.base_snapshot, holdings };
    if (testCase.omit_cash) delete snapshot.cash_weight_pct;
    else snapshot.cash_weight_pct = testCase.cash_weight_pct;
    if (Object.hasOwn(testCase, 'portfolio_value_override')) {
        snapshot.portfolio_value = testCase.portfolio_value_override;
    }
    return snapshot;
}

function makeMockElement(attrs = {}) {
    const attrMap = new Map(Object.entries(attrs));
    const classes = new Set();
    const listeners = new Map();
    const dataset = {};
    if (attrs['data-href']) dataset.href = attrs['data-href'];
    return {
        textContent: '',
        innerHTML: '',
        hidden: false,
        dataset,
        classList: {
            add: c => classes.add(c),
            remove: c => classes.delete(c),
            contains: c => classes.has(c),
        },
        setAttribute: (k, v) => attrMap.set(k, String(v)),
        getAttribute: k => (attrMap.has(k) ? attrMap.get(k) : null),
        removeAttribute: k => attrMap.delete(k),
        hasAttribute: k => attrMap.has(k),
        addEventListener: (type, fn) => {
            if (!listeners.has(type)) listeners.set(type, []);
            listeners.get(type).push(fn);
        },
        dispatchClick() {
            let defaultPrevented = false;
            let stopped = false;
            const event = {
                currentTarget: this,
                preventDefault: () => { defaultPrevented = true; },
                stopPropagation: () => { stopped = true; },
            };
            for (const fn of (listeners.get('click') || [])) fn(event);
            return { defaultPrevented, stopped };
        },
    };
}

function createHarness() {
    const elements = new Map([
        ['weights-chart', makeMockElement()],
        ['largest-position', makeMockElement()],
        ['holdings-count', makeMockElement()],
        ['holdings-table', makeMockElement()],
        ['allocation-validation-note', makeMockElement()],
        ['risk-handoff-note', makeMockElement()],
        ['analytics-risk-handoff-note', makeMockElement()],
        ['risk-lab-handoff', makeMockElement({ 'data-href': 'sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var' })],
        ['analytics-risk-lab-handoff', makeMockElement({ 'data-href': 'sethiquant.html?portfolio=fundamental&source=sethiportfolio-analytics#section-var' })],
    ]);

    const context = {
        console,
        Number,
        String,
        Array,
        Object,
        Boolean,
        Math,
        Set,
        encodeURIComponent,
        document: {
            getElementById(id) {
                if (!elements.has(id)) elements.set(id, makeMockElement());
                return elements.get(id);
            },
        },
        Plotly: { react() {} },
        fmtMoney: (value, currency) => (Number.isFinite(value) ? `${currency || 'GBP'} ${value.toFixed(2)}` : '—'),
        fmtPct: value => (Number.isFinite(value) ? `${value.toFixed(2)}%` : '—'),
        updateExpandableList() {},
    };
    vm.createContext(context);

    const tickerLineMatch = html.match(/const RISK_LAB_TICKER_RE = [^;]+;/);
    assert.ok(tickerLineMatch, 'Missing RISK_LAB_TICKER_RE in sethiportfolio.html');

    const code = [
        tickerLineMatch[0],
        extractFunctionSource(html, 'isFinitePercent'),
        extractFunctionSource(html, 'getLargestPositionSummary'),
        extractFunctionSource(html, 'parseRiskLabNumber'),
        extractFunctionSource(html, 'parseRiskLabTicker'),
        extractFunctionSource(html, 'validateRiskLabSnapshot'),
        extractFunctionSource(html, 'guardDisabledRiskHandoff'),
        extractFunctionSource(html, 'updateRiskLabHandoffState'),
        extractFunctionSource(html, 'renderHoldings'),
        extractFunctionSource(html, 'hasPortfolioData'),
    ].join('\n\n');
    vm.runInContext(code, context, { filename: 'sethiportfolio-sw28-extracted.js' });
    return { context, elements };
}

function loadSw16Validator() {
    let quantHtml;
    try {
        quantHtml = execFileSync('git', ['show', `${SW16_COMMIT}:sethiquant.html`], { cwd: REPO_ROOT, encoding: 'utf8' });
    } catch (_) {
        return null;
    }
    const tickerLineMatch = quantHtml.match(/const RISK_TICKER_RE = [^;]+;/);
    assert.ok(tickerLineMatch, 'Missing RISK_TICKER_RE in SW-16 sethiquant.html');
    const context = { Number, String, Array, Object, Math, Set };
    vm.createContext(context);
    const code = [
        tickerLineMatch[0],
        extractFunctionSource(quantHtml, 'parseValidatedRiskTicker'),
        extractFunctionSource(quantHtml, 'parseFiniteImportNumber'),
        extractFunctionSource(quantHtml, 'validatePortfolioImportSnapshot'),
    ].join('\n\n');
    vm.runInContext(code, context, { filename: 'sw16-reference.js' });
    return context.validatePortfolioImportSnapshot;
}

function assertHandoffsState(elements, expectValid, expectedReason) {
    const linkIds = [
        ['risk-lab-handoff', 'risk-handoff-note', 'sethiquant.html?portfolio=fundamental&source=sethiportfolio-risk#section-var'],
        ['analytics-risk-lab-handoff', 'analytics-risk-handoff-note', 'sethiquant.html?portfolio=fundamental&source=sethiportfolio-analytics#section-var'],
    ];
    for (const [linkId, noteId, expectedHref] of linkIds) {
        const link = elements.get(linkId);
        const note = elements.get(noteId);
        if (expectValid) {
            assert.equal(link.getAttribute('href'), expectedHref, `${linkId} href restored`);
            assert.equal(link.hasAttribute('aria-disabled'), false, `${linkId} aria-disabled cleared`);
            assert.equal(link.hasAttribute('aria-describedby'), false, `${linkId} aria-describedby cleared`);
            assert.equal(link.hasAttribute('tabindex'), false, `${linkId} tabindex cleared`);
            assert.equal(link.hasAttribute('role'), false, `${linkId} role cleared`);
            assert.equal(link.classList.contains('risk-handoff-disabled'), false, `${linkId} disabled class cleared`);
            assert.equal(note.hidden, true, `${noteId} hidden when valid`);
            assert.equal(note.textContent, '', `${noteId} cleared when valid`);
            assert.equal(link.dispatchClick().defaultPrevented, false, `${linkId} click allowed when valid`);
        } else {
            assert.equal(link.hasAttribute('href'), false, `${linkId} href removed`);
            assert.equal(link.getAttribute('aria-disabled'), 'true', `${linkId} aria-disabled=true`);
            assert.equal(link.getAttribute('aria-describedby'), noteId, `${linkId} aria-describedby linked`);
            assert.equal(link.getAttribute('tabindex'), '-1', `${linkId} tabindex=-1`);
            assert.equal(link.getAttribute('role'), 'link', `${linkId} role=link`);
            assert.equal(link.classList.contains('risk-handoff-disabled'), true, `${linkId} disabled class set`);
            assert.equal(note.hidden, false, `${noteId} visible when invalid`);
            assert.equal(note.getAttribute('role'), 'alert', `${noteId} role=alert when invalid`);
            assert.ok(note.textContent.includes(expectedReason), `${noteId} includes reason: ${note.textContent}`);
            assert.equal(link.dispatchClick().defaultPrevented, true, `${linkId} click prevented when invalid`);
        }
    }
    const holdingsNote = elements.get('allocation-validation-note');
    assert.equal(holdingsNote.hidden, expectValid, 'allocation-validation-note visibility');
    if (!expectValid) {
        assert.equal(holdingsNote.getAttribute('role'), 'alert');
        assert.ok(holdingsNote.textContent.includes(expectedReason), `holdings note includes reason: ${holdingsNote.textContent}`);
    } else {
        assert.equal(holdingsNote.textContent, '');
    }
}

function run() {
    const inlineCount = checkInlineScriptsSyntax(html);
    console.log(`PASS syntax check (${inlineCount} inline script block(s))`);

    const sw16Validate = loadSw16Validator();
    assert.ok(sw16Validate, `Expected git commit ${SW16_COMMIT} to be available for parity check`);

    const { context, elements } = createHarness();
    let passed = 0;

    for (const tc of fixtures.cases) {
        const snapshot = buildSnapshot(tc);
        const beforeJson = JSON.stringify(snapshot);
        deepFreeze(snapshot);

        const actual = context.validateRiskLabSnapshot(snapshot);
        assert.equal(actual.valid, tc.expect_risk_valid, `${tc.id}: valid`);
        assert.equal(actual.reason, tc.expected_reason, `${tc.id}: reason`);

        // Parity assertion against SW-16 reference implementation
        let sw16Valid = true;
        let sw16Reason = '';
        try {
            sw16Validate({ snapshot });
        } catch (err) {
            sw16Valid = false;
            sw16Reason = err.message;
        }
        assert.equal(actual.valid, sw16Valid, `${tc.id}: SW-16 parity (valid)`);
        assert.equal(actual.reason, sw16Reason, `${tc.id}: SW-16 parity (reason)`);

        const coreValid = context.hasPortfolioData({ portfolio: fixtures.portfolio, snapshot }, fixtures.performance);
        assert.equal(coreValid, tc.expect_core_valid, `${tc.id}: hasPortfolioData unchanged`);

        context.renderHoldings(snapshot);
        assert.equal(elements.get('largest-position').textContent, tc.expected_largest, `${tc.id}: largest-position`);
        const rowSymbols = [...elements.get('holdings-table').innerHTML.matchAll(/title="Analyse ([^"]+) in SethiStock"/g)].map(m => m[1]);
        assert.deepEqual(rowSymbols, tc.expected_order, `${tc.id}: original row order preserved`);
        assert.equal(JSON.stringify(snapshot), beforeJson, `${tc.id}: snapshot not mutated`);
        assertHandoffsState(elements, tc.expect_risk_valid, tc.expected_reason);

        passed += 1;
        console.log(`PASS ${tc.id} (SW-16 parity verified)`);
    }

    const jsOnlyCases = [
        { id: 'js_null_snapshot', snapshot: null, expectedReason: 'No live portfolio snapshot was returned.' },
        { id: 'js_array_snapshot', snapshot: [], expectedReason: 'No live portfolio snapshot was returned.' },
        { id: 'js_missing_holdings', snapshot: { portfolio_value: 100000 }, expectedReason: 'No live holdings were returned.' },
        { id: 'js_nan_weight', snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 60 }, { symbol: 'AAPL', weight_pct: Number.NaN }] }, expectedReason: 'Holdings were returned with missing or invalid weights (AAPL).' },
        { id: 'js_inf_weight', snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: Number.POSITIVE_INFINITY }, { symbol: 'AAPL', weight_pct: 40 }] }, expectedReason: 'Holdings were returned with missing or invalid weights (MSFT).' },
        { id: 'js_string_weight_rejected', snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: '60' }, { symbol: 'AAPL', weight_pct: 40 }] }, expectedReason: 'Holdings were returned with missing or invalid weights (MSFT).' },
        { id: 'js_boolean_weight_rejected', snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: true }, { symbol: 'AAPL', weight_pct: 99 }] }, expectedReason: 'Holdings were returned with missing or invalid weights (MSFT).' },
        { id: 'js_null_holding_row', snapshot: { portfolio_value: 100000, cash_weight_pct: 0, holdings: [null, { symbol: 'MSFT', weight_pct: 100 }] }, expectedReason: 'Invalid ticker symbol(s) returned (holding 1).' },
        { id: 'js_nan_cash_rejected', snapshot: { portfolio_value: 100000, cash_weight_pct: Number.NaN, holdings: [{ symbol: 'MSFT', weight_pct: 100 }] }, expectedReason: 'Snapshot returned an invalid cash weight.' },
        { id: 'js_negative_portfolio_value', snapshot: { portfolio_value: -100, cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 100 }] }, expectedReason: 'Snapshot returned an invalid portfolio value.' },
        { id: 'js_string_portfolio_value', snapshot: { portfolio_value: '100000', cash_weight_pct: 0, holdings: [{ symbol: 'MSFT', weight_pct: 100 }] }, expectedReason: 'Snapshot returned an invalid portfolio value.' },
        { id: 'js_valid_omitted_portfolio_value', snapshot: { cash_weight_pct: 40, holdings: [{ symbol: 'MSFT', weight_pct: 60 }] }, expectedValid: true, expectedReason: '' },
    ];

    for (const tc of jsOnlyCases) {
        if (tc.snapshot && typeof tc.snapshot === 'object') deepFreeze(tc.snapshot);
        const res = context.validateRiskLabSnapshot(tc.snapshot);
        const expectValid = Boolean(tc.expectedValid);
        assert.equal(res.valid, expectValid, `${tc.id}: valid`);
        assert.equal(res.reason, tc.expectedReason, `${tc.id}: reason`);
        context.updateRiskLabHandoffState(res);
        assertHandoffsState(elements, expectValid, tc.expectedReason);
        passed += 1;
        console.log(`PASS ${tc.id}`);
    }

    // Pending state keeps handoffs disabled with status role and holdings warning hidden
    context.updateRiskLabHandoffState({ valid: false, reason: 'Verifying portfolio weights before enabling Risk Lab.' }, { pending: true });
    assert.equal(elements.get('risk-lab-handoff').hasAttribute('href'), false);
    assert.equal(elements.get('analytics-risk-lab-handoff').hasAttribute('href'), false);
    assert.equal(elements.get('risk-handoff-note').getAttribute('role'), 'status');
    assert.equal(elements.get('analytics-risk-handoff-note').getAttribute('role'), 'status');
    assert.equal(elements.get('allocation-validation-note').hidden, true);
    passed += 1;
    console.log('PASS pending_state_disabled_with_status_role');

    // Recover from disabled back to valid cleanly
    const validSnap = buildSnapshot(fixtures.cases.find(c => c.id === 'msft60_aapl20_cash20'));
    context.renderHoldings(validSnap);
    assertHandoffsState(elements, true, '');
    passed += 1;
    console.log('PASS recovery_from_invalid_to_valid');

    console.log(`\nSW-28 Node logic suite: ${passed} / ${passed} PASS`);
}

run();
