'use strict';

const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const REPO_ROOT = path.resolve(__dirname, '../..');
const FOOTER_SCRIPT_PATH = path.join(REPO_ROOT, 'footer-year.js');
const BASE_SHA = 'fdabe2de594db3ba6095fb84b1d073258c5cca7e';

const PUBLIC_FOOTER_PAGES = [
    'index.html',
    'privacy.html',
    'terms.html',
    'sethimacro.html',
    'sethiportfolio.html',
    'sethiquant.html',
    'sethistock.html',
];

const UNTOUCHED_HTML_PAGES = [
    'account.html',
    'admin.html',
    'market-risk-lab-v2.html',
    'sethigames.html',
    'sethiportfolio-admin.html',
];

const { UK_TIME_ZONE, YEAR_SELECTOR, getUkYear, updateFooterYears } = require(FOOTER_SCRIPT_PATH);

const results = [];
function run(name, fn) {
    fn();
    results.push({ name, status: 'PASS' });
    console.log(`PASS: ${name}`);
}

run('exports expected constants', () => {
    assert.equal(UK_TIME_ZONE, 'Europe/London');
    assert.equal(YEAR_SELECTOR, 'footer [data-footer-year]');
});

run('returns 2026 on 31 Dec 2026 23:59:59 UTC (UK GMT)', () => {
    assert.equal(getUkYear(new Date('2026-12-31T23:59:59Z')), '2026');
    assert.equal(getUkYear(new Date('2026-12-31T12:00:00Z')), '2026');
});

run('returns 2027 on 1 Jan 2027 00:00:00 UTC (UK GMT)', () => {
    assert.equal(getUkYear(new Date('2027-01-01T00:00:00Z')), '2027');
    assert.equal(getUkYear(new Date('2027-01-01T00:00:00.001Z')), '2027');
    assert.equal(getUkYear('2027-01-01T00:00:00Z'), '2027');
});

run('returns correct UK year during BST and subsequent year', () => {
    assert.equal(getUkYear(new Date('2027-07-01T00:00:00Z')), '2027');
    assert.equal(getUkYear(new Date('2028-01-01T00:00:00Z')), '2028');
});

run('returns null for invalid dates', () => {
    assert.equal(getUkYear(new Date('not-a-date')), null);
    assert.equal(getUkYear('invalid'), null);
});

run('uses UK year regardless of process TZ (Tokyo, New York, UTC)', () => {
    const snippet = [
        `const mod = require(${JSON.stringify(FOOTER_SCRIPT_PATH)});`,
        `console.log(JSON.stringify({`,
        `  dec31: mod.getUkYear(new Date('2026-12-31T23:59:59Z')),`,
        `  jan01: mod.getUkYear(new Date('2027-01-01T00:00:00Z')),`,
        `}));`,
    ].join('\n');

    for (const tz of ['Asia/Tokyo', 'America/New_York', 'UTC', 'Europe/London']) {
        const out = execFileSync(process.execPath, ['-e', snippet], {
            env: { ...process.env, TZ: tz },
            encoding: 'utf8',
        }).trim();
        const parsed = JSON.parse(out);
        assert.deepEqual(parsed, { dec31: '2026', jan01: '2027' }, `Failed under TZ=${tz}`);
    }
});

run('falls back to UTC year if Intl.DateTimeFormat throws', () => {
    const original = Intl.DateTimeFormat;
    Intl.DateTimeFormat = function broken() {
        throw new Error('tz unavailable');
    };
    try {
        assert.equal(getUkYear(new Date('2026-12-31T23:59:59Z')), '2026');
        assert.equal(getUkYear(new Date('2027-01-01T00:00:00Z')), '2027');
    } finally {
        Intl.DateTimeFormat = original;
    }
});

run('updateFooterYears updates only queried footer year nodes and preserves fallback on invalid date', () => {
    const nodes = [{ textContent: '2026' }, { textContent: '2026' }];
    let lastSelector = null;
    const mockRoot = {
        querySelectorAll(selector) {
            lastSelector = selector;
            return nodes;
        },
    };

    assert.equal(updateFooterYears(mockRoot, new Date('2026-12-31T23:59:59Z')), '2026');
    assert.equal(lastSelector, 'footer [data-footer-year]');
    assert.deepEqual(nodes.map((n) => n.textContent), ['2026', '2026']);

    assert.equal(updateFooterYears(mockRoot, new Date('2027-01-01T00:00:00Z')), '2027');
    assert.deepEqual(nodes.map((n) => n.textContent), ['2027', '2027']);

    assert.equal(updateFooterYears(mockRoot, new Date('invalid')), null);
    assert.deepEqual(nodes.map((n) => n.textContent), ['2027', '2027']);
});

run('all 7 public footer HTML pages load footer-year.js and use consistent SethiWay spelling in footer', () => {
    for (const file of PUBLIC_FOOTER_PAGES) {
        const html = fs.readFileSync(path.join(REPO_ROOT, file), 'utf8');
        assert.match(html, /<script defer src="footer-year\.js"><\/script>/, `${file} missing script tag`);
        const footerMatches = [...html.matchAll(/<footer\b[^>]*>([\s\S]*?)<\/footer>/gi)];
        assert.equal(footerMatches.length, 1, `${file} expected exactly 1 footer`);
        const footer = footerMatches[0][1];
        assert.match(footer, /(?:©|&copy;) <span data-footer-year>2026<\/span> SethiWay\./, `${file} footer copyright markup mismatch`);
        assert.equal(/Sethiway/.test(footer), false, `${file} footer still contains Sethiway lowercase w`);
    }
});

run('financial years and legal effective dates remain intact', () => {
    const indexHtml = fs.readFileSync(path.join(REPO_ROOT, 'index.html'), 'utf8');
    assert.match(indexHtml, /<small>FY2025<\/small>/);
    assert.match(indexHtml, /aria-label="Financial years 2016 to 2025"/);

    for (const legalFile of ['privacy.html', 'terms.html']) {
        const html = fs.readFileSync(path.join(REPO_ROOT, legalFile), 'utf8');
        assert.match(html, /<strong>Last updated 24 August 2026<\/strong>/);
    }
});

run('untouched HTML pages remain identical to base SHA', () => {
    for (const file of UNTOUCHED_HTML_PAGES) {
        const base = execFileSync('git', ['show', `${BASE_SHA}:${file}`], {
            cwd: REPO_ROOT,
            encoding: 'utf8',
        });
        const current = fs.readFileSync(path.join(REPO_ROOT, file), 'utf8');
        assert.equal(current, base, `${file} unexpectedly modified`);
    }
});

run('all 7 HTML diffs stay strictly limited to script include and footer lines', () => {
    for (const file of PUBLIC_FOOTER_PAGES) {
        const diff = execFileSync('git', ['diff', '--unified=0', BASE_SHA, '--', file], {
            cwd: REPO_ROOT,
            encoding: 'utf8',
        });
        const changedLines = diff
            .split('\n')
            .filter((line) => (line.startsWith('+') || line.startsWith('-')) && !line.startsWith('+++') && !line.startsWith('---'));
        const allowed = changedLines.every((line) =>
            line.includes('footer-year.js') ||
            line.includes('data-footer-year') ||
            line.includes('Sethiway') ||
            line.includes('SethiWay')
        );
        assert.equal(allowed, true, `${file} contains unexpected diff lines:\n${changedLines.join('\n')}`);
        const expectedCount = file === 'index.html' ? 3 : 5;
        assert.equal(changedLines.length, expectedCount, `${file} expected ${expectedCount} +/- lines, got ${changedLines.length}`);
    }
});

console.log(`\nSUMMARY: ${results.length}/${results.length} Node checks passed.`);
