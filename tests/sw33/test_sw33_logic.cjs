'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const htmlPath = path.join(__dirname, '..', '..', 'sethiportfolio.html');
const html = fs.readFileSync(htmlPath, 'utf8');

// Extract inline <script> blocks (skip external src scripts) and syntax-check all of them.
const scriptMatches = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)];
assert.ok(scriptMatches.length >= 1, 'Expected at least one inline script block in sethiportfolio.html');
scriptMatches.forEach((match, idx) => {
  new vm.Script(match[1], { filename: `sethiportfolio-inline-${idx + 1}.js` });
});

const mainScript = scriptMatches[0][1];
const startMarker = 'function finiteHoldingNumber(value)';
const endMarker = 'function updateHoldingsSortUI(';
const startIdx = mainScript.indexOf(startMarker);
const endIdx = mainScript.indexOf(endMarker);
assert.ok(startIdx !== -1 && endIdx > startIdx, 'Could not locate SW-33 sorting helper functions');

const helpersCode = mainScript.slice(startIdx, endIdx);
const sandbox = { Number, String, Array, Object };
vm.createContext(sandbox);
vm.runInContext(helpersCode, sandbox, { filename: 'sw33-helpers.js' });

const {
  finiteHoldingNumber,
  escapeHoldingHtml,
  getHoldingSortValue,
  compareHoldingEntries,
  formatLargestPositionText,
} = sandbox;

// finiteHoldingNumber must never substitute zero for missing or invalid values.
assert.equal(finiteHoldingNumber(0), 0);
assert.equal(finiteHoldingNumber(-12.34), -12.34);
assert.equal(finiteHoldingNumber('15.5'), 15.5);
assert.equal(finiteHoldingNumber('  -0.25  '), -0.25);
for (const invalid of [null, undefined, '', '   ', NaN, Infinity, -Infinity, true, false, {}, [], 'N/A']) {
  assert.equal(finiteHoldingNumber(invalid), null, `Expected null for ${String(invalid)}`);
}

// formatLargestPositionText must never throw or fabricate 0.00% when holdings[0].weight_pct is unavailable.
assert.equal(formatLargestPositionText(undefined), 'Cash');
assert.equal(formatLargestPositionText(null), 'Cash');
assert.equal(formatLargestPositionText({ symbol: 'WNULL', weight_pct: null }), 'WNULL · —');
assert.equal(formatLargestPositionText({ symbol: 'WUNDEF' }), 'WUNDEF · —');
assert.equal(formatLargestPositionText({ symbol: 'WNAN', weight_pct: Number.NaN }), 'WNAN · —');
assert.equal(formatLargestPositionText({ symbol: 'WBLANK', weight_pct: '   ' }), 'WBLANK · —');
assert.equal(formatLargestPositionText({ weight_pct: null }), 'Position · —');
assert.equal(formatLargestPositionText({ symbol: 'ZERO', weight_pct: 0 }), 'ZERO · 0.00%');
assert.equal(formatLargestPositionText({ symbol: 'TIE1', weight_pct: 12.5 }), 'TIE1 · 12.50%');

// escapeHoldingHtml escapes markup-significant characters.
assert.equal(
  escapeHoldingHtml(`AT&T <Holdings> "A" 'B'`),
  'AT&amp;T &lt;Holdings&gt; &quot;A&quot; &#39;B&#39;'
);

// Sorting checks: ties, negatives, zero vs unavailable, fractional precision and source immutability.
const source = [
  Object.freeze({ symbol: 'TIE1', weight_pct: 12.5, unrealised_return_pct: 12.0 }),
  Object.freeze({ symbol: 'MISS1', weight_pct: 5.0, unrealised_return_pct: null }),
  Object.freeze({ symbol: 'NEG_BIG', weight_pct: 12.504, unrealised_return_pct: -25.4 }),
  Object.freeze({ symbol: 'ZERO', weight_pct: 12.501, unrealised_return_pct: 0 }),
  Object.freeze({ symbol: 'TIE2', weight_pct: 12.5, unrealised_return_pct: 12.0 }),
  Object.freeze({ symbol: 'MISS2', weight_pct: null, unrealised_return_pct: undefined }),
  Object.freeze({ symbol: 'NEG_SM', weight_pct: 20.0, unrealised_return_pct: -0.5 }),
  Object.freeze({ symbol: 'BLANK', weight_pct: '', unrealised_return_pct: '   ' }),
];
Object.freeze(source);

function sortList(list, key, direction) {
  const entries = list.map((holding, index) => ({ holding, index }));
  if (key && direction) {
    entries.sort((a, b) => compareHoldingEntries(a, b, key, direction));
  }
  return entries.map(e => e.holding.symbol);
}

function sortSymbols(key, direction) {
  return sortList(source, key, direction);
}

// Default order preserved.
assert.deepEqual(sortSymbols(null, null), [
  'TIE1', 'MISS1', 'NEG_BIG', 'ZERO', 'TIE2', 'MISS2', 'NEG_SM', 'BLANK',
]);

// Weight descending: fractional precision, stable ties, unavailable strictly last in source order.
assert.deepEqual(sortSymbols('weight', 'desc'), [
  'NEG_SM', 'NEG_BIG', 'ZERO', 'TIE1', 'TIE2', 'MISS1', 'MISS2', 'BLANK',
]);

// Weight ascending: smallest finite first, stable ties, unavailable still strictly last.
assert.deepEqual(sortSymbols('weight', 'asc'), [
  'MISS1', 'TIE1', 'TIE2', 'ZERO', 'NEG_BIG', 'NEG_SM', 'MISS2', 'BLANK',
]);

// Return descending: ties stay TIE1 then TIE2, zero above negatives, unavailable strictly last.
assert.deepEqual(sortSymbols('return', 'desc'), [
  'TIE1', 'TIE2', 'ZERO', 'NEG_SM', 'NEG_BIG', 'MISS1', 'MISS2', 'BLANK',
]);

// Return ascending: most negative first, zero between negatives and positives, ties stable, unavailable last.
assert.deepEqual(sortSymbols('return', 'asc'), [
  'NEG_BIG', 'NEG_SM', 'ZERO', 'TIE1', 'TIE2', 'MISS1', 'MISS2', 'BLANK',
]);

// Null first holding and all-missing holdings preserve source order for missing entries in both directions.
const nullFirst = [
  Object.freeze({ symbol: 'FIRST_NULL', weight_pct: null, unrealised_return_pct: -5 }),
  Object.freeze({ symbol: 'ZERO_W', weight_pct: 0, unrealised_return_pct: 0 }),
  Object.freeze({ symbol: 'TIE_A', weight_pct: 10, unrealised_return_pct: 4 }),
  Object.freeze({ symbol: 'TIE_B', weight_pct: 10, unrealised_return_pct: 4 }),
  Object.freeze({ symbol: 'LAST_NAN', weight_pct: Number.NaN, unrealised_return_pct: null }),
];
assert.deepEqual(sortList(nullFirst, 'weight', 'desc'), ['TIE_A', 'TIE_B', 'ZERO_W', 'FIRST_NULL', 'LAST_NAN']);
assert.deepEqual(sortList(nullFirst, 'weight', 'asc'), ['ZERO_W', 'TIE_A', 'TIE_B', 'FIRST_NULL', 'LAST_NAN']);

const allMissing = [
  Object.freeze({ symbol: 'M1', weight_pct: null, unrealised_return_pct: null }),
  Object.freeze({ symbol: 'M2', weight_pct: undefined, unrealised_return_pct: '' }),
  Object.freeze({ symbol: 'M3', weight_pct: '  ', unrealised_return_pct: Number.NaN }),
  Object.freeze({ symbol: 'M4', weight_pct: 'N/A', unrealised_return_pct: undefined }),
];
for (const key of ['weight', 'return']) {
  for (const dir of ['desc', 'asc']) {
    assert.deepEqual(sortList(allMissing, key, dir), ['M1', 'M2', 'M3', 'M4']);
  }
}

// getHoldingSortValue returns null for unsupported keys.
assert.equal(getHoldingSortValue(source[0], 'price'), null);

console.log('SW-33 logic checks passed (inline syntax, finite parsing, largest formatting, escaping, null-first, all-missing, ties, negatives, zero vs unavailable, immutability).');
