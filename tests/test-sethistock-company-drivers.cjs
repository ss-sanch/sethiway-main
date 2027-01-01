// Regression checks for the public Phase 3E Revenue Drivers module.
// No browser or network required: evaluate helpers and the failed-card state in a Node VM.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const original = fs.readFileSync(path.join(root, 'sethistock-company-drivers.js'), 'utf8');
const hook = '    window.SethiStockCompanyDrivers = {';
assert.equal(original.split(hook).length - 1, 1, 'The module API hook must be unique');
const source = original.replace(hook, [
    '    window.__driverTest = { finiteNumber, comparablePrior, yoyChange,',
    '        fail(metric) { series = [{metric, rows:[], error:true, loading:false}]; show(); },',
    '        get requestId() { return requestId; } };',
    hook
].join('\n'));

// The dialog is mounted when the module loads. Keep nodes stable across renders.
const nodes = new Map();
function node(selector) {
    if (!nodes.has(selector)) nodes.set(selector, {
        innerHTML: '', dataset: {}, classList: { remove() {} },
        setAttribute() {}, append() {}, replaceChildren() { this.innerHTML = ''; },
        querySelector: node, querySelectorAll: () => []
    });
    return nodes.get(selector);
}
const document = {
    head: node('head'), body: node('body'), createElement: node,
    querySelector: node, querySelectorAll: () => []
};
const window = { addEventListener() {} };
const context = { document, window, URLSearchParams, AbortController, Intl, Date,
    ResizeObserver: class { observe() {} },
    CSS: { escape: value => value }, console, setTimeout };
vm.runInNewContext(source, context, { filename: 'sethistock-company-drivers.js' });
const helpers = window.__driverTest;
assert.ok(helpers, 'Driver test hooks were not installed');

// Blank disclosures must never become misleading zero points.
for (const value of [null, undefined, '', '  ', 'N/A', Number.NaN, Infinity]) {
    assert.equal(helpers.finiteNumber(value), null);
}
assert.equal(helpers.finiteNumber('0'), 0);
assert.equal(helpers.finiteNumber(0), 0);
assert.equal(helpers.finiteNumber('125000'), 125000);

// A true quarter/year match supports YoY; an adjacent quarter does not.
const latest = { end: '2026-06-30', period_type: 'quarter', value: 200 };
const previous = { end: '2025-06-30', period_type: 'quarter', value: 100 };
assert.equal(helpers.yoyChange({ display_format: 'currency' }, [previous, latest]).value, 100);
assert.equal(helpers.comparablePrior(
    [{ end: '2025-03-31', period_type: 'quarter', value: 100 }, latest], latest
), null);
assert.equal(helpers.comparablePrior(
    [{ end: '2025-06-30', period_type: 'annual', value: 100 }, latest], latest
), null);
assert.equal(helpers.yoyChange({ display_format: 'currency' },
    [{ end: '2025-06-30', period_type: 'quarter', value: null }, latest]), null);
assert.equal(helpers.yoyChange({ display_format: 'percentage' },
    [{ ...previous, value: 12 }, { ...latest, value: 15 }]).value, 3);

// A non-calendar fiscal-year end is still valid in annual mode.
window.SethiStockCompanyDrivers.setPeriod('annual');
const yearEnd = { end: '2026-01-25', period_type: 'annual', value: 110 };
const precedingYearEnd = { end: '2025-01-26', period_type: 'annual', value: 100 };
assert.equal(helpers.yoyChange({ display_format: 'currency' },
    [precedingYearEnd, yearEnd]).value, 10);

// Failed individual histories cannot leave their chart skeleton spinning.
helpers.fail({ key: 'sample', label: 'Sample driver' });
assert.match(node('.rd-cards').innerHTML, /Sample driver/);
assert.match(node('.rd-cards').innerHTML, /Unavailable/);
assert.doesNotMatch(node('.rd-cards').innerHTML, /Loading/);
assert.match(node('#driver-status').innerHTML, /could not be loaded/);
assert.match(node('#driver-status').innerHTML, /data-retry/);
assert.equal(node('.rd-panel').hidden, true);

// Closing the modal invalidates outstanding asynchronous loads.
const beforeClose = helpers.requestId;
window.SethiStockCompanyDrivers.close();
assert.equal(helpers.requestId, beforeClose + 1);

// Keep the existing low-cost, on-demand integration intact.
const financial = fs.readFileSync(path.join(root, 'sethistock-financial-history.js'), 'utf8');
const history = fs.readFileSync(path.join(root, 'sethiway-history.js'), 'utf8');
assert.match(financial, /id="financial-segment-button"/);
assert.match(financial, /SethiStockOpenRevenueDrivers/);
assert.match(history, /sethistock-company-drivers\.js/);
console.log('Phase 3E Company Drivers regression checks passed.');

