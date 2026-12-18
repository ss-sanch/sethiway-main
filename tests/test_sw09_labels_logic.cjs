#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const REPO_ROOT = path.resolve(__dirname, '..');

function readHtml(file) {
    return fs.readFileSync(path.join(REPO_ROOT, file), 'utf8');
}

function decodeHtmlEntities(text) {
    return text
        .replace(/&amp;/g, '&')
        .replace(/&lt;/g, '<')
        .replace(/&gt;/g, '>')
        .replace(/&quot;/g, '"')
        .replace(/&#39;/g, "'");
}

function extractTitle(html) {
    const match = html.match(/<title>([^<]+)<\/title>/i);
    assert(match, 'Expected a <title> element');
    return decodeHtmlEntities(match[1].trim());
}

function extractInlineScripts(html) {
    const scripts = [];
    const re = /<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi;
    let match;
    while ((match = re.exec(html)) !== null) {
        scripts.push(match[1]);
    }
    return scripts;
}

// 1. Validate inline script syntax across index.html and the four tool pages.
for (const file of ['index.html', 'sethimacro.html', 'sethistock.html', 'sethiportfolio.html', 'sethiquant.html']) {
    const html = readHtml(file);
    const scripts = extractInlineScripts(html);
    assert(scripts.length >= 1, `Expected at least one inline script in ${file}`);
    scripts.forEach((code, idx) => {
        new vm.Script(code, { filename: `${file}#script-${idx + 1}` });
    });
}

// 2. Verify consistent plain-English <title> tags and absence of legacy jargon.
const expectedTitles = {
    'index.html': 'SethiWay | Connected Financial Research Platform',
    'sethimacro.html': 'SethiMacro | Economy & Macro Research',
    'sethistock.html': 'SethiStock | Company Research & Valuation',
    'sethiportfolio.html': 'SethiPortfolio | Portfolio Tracking & Performance',
    'sethiquant.html': 'SethiQuant | Risk Analysis & Strategy Testing',
    'account.html': 'My Workspace | SethiWay',
    'sethiportfolio-admin.html': 'SethiPortfolio Admin | SethiWay',
    'admin.html': 'SethiWay Admin | Owner Dashboard',
    'market-risk-lab-v2.html': 'SethiQuant | Market Risk Lab V2',
    'privacy.html': 'Privacy Policy | SethiWay',
    'terms.html': 'Terms of Service | SethiWay'
};

const forbiddenTitles = [
    'Global Terminal',
    'Proprietary Analytics',
    'Investment Journal',
    'Quantitative Engine',
    'Telemetry Command Center',
    'Sethiway'
];

for (const [file, expectedTitle] of Object.entries(expectedTitles)) {
    const actualTitle = extractTitle(readHtml(file));
    assert.equal(actualTitle, expectedTitle, `Unexpected <title> in ${file}`);
    for (const banned of forbiddenTitles) {
        assert(!actualTitle.includes(banned), `${file} title still contains legacy text: ${banned}`);
    }
}

// 3. Verify the four homepage tool cards: preserved brands, links, and plain-English verb CTAs.
const indexHtml = readHtml('index.html');
const workflowStart = indexHtml.indexOf('<div id="workflow"');
const workflowEnd = indexHtml.indexOf('</section>', workflowStart);
assert(workflowStart !== -1 && workflowEnd !== -1, 'Could not locate #workflow section');
const workflowHtml = indexHtml.slice(workflowStart, workflowEnd);

const expectedCardCtas = [
    { href: 'sethimacro.html', label: 'Explore the economy →', title: 'Open SethiMacro', verb: 'Explore', brand: 'MACRO.' },
    { href: 'sethistock.html', label: 'Research a company →', title: 'Open SethiStock', verb: 'Research', brand: 'STOCK.' },
    { href: 'sethiportfolio.html', label: 'Track a portfolio →', title: 'Open SethiPortfolio', verb: 'Track', brand: 'PORTFOLIO.' },
    { href: 'sethiquant.html', label: 'Test portfolio risk →', title: 'Open SethiQuant', verb: 'Test', brand: 'QUANT.' }
];

const seenVerbs = new Set();
for (const card of expectedCardCtas) {
    assert(workflowHtml.includes(`>${card.brand}</span>`), `Missing preserved brand banner SETHI${card.brand}`);
    const ctaRe = new RegExp(
        `<a\\s+href="${card.href.replace('.', '\\.')}"[^>]*title="${card.title}"[^>]*>([^<]+)<\\/a>`
    );
    const match = workflowHtml.match(ctaRe);
    assert(match, `Missing CTA link for ${card.href} with title="${card.title}"`);
    assert.equal(match[1].trim(), card.label);
    assert(match[1].trim().startsWith(card.verb + ' '), `CTA "${match[1]}" should start with verb "${card.verb}"`);
    seenVerbs.add(card.verb);
}
assert.equal(seenVerbs.size, 4, 'All four homepage tool actions should use distinct plain-English verbs');

// Preserve all 12 sub-links in #workflow.
const expectedSubLinks = [
    ['sethimacro.html#job-market', 'Job Market'],
    ['sethimacro.html#inflation-rates', 'Inflation & Rates'],
    ['sethimacro.html#currencies', 'Currencies'],
    ['sethistock.html#key-metrics', 'Key Metrics'],
    ['sethistock.html#price-chart', 'Price Chart'],
    ['sethistock.html#valuation', 'Valuations'],
    ['sethiportfolio.html#performance', 'Performance'],
    ['sethiportfolio.html#portfolio-lab', 'Portfolio Lab'],
    ['sethiportfolio.html#decisions', 'Decisions'],
    ['sethiquant.html#section-options', 'Options'],
    ['sethiquant.html#section-backtest', 'Backtesting'],
    ['sethiquant.html#section-var', 'Market Risk Lab']
];

for (const [href, label] of expectedSubLinks) {
    const escapedHref = href.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const re = new RegExp(`href="${escapedHref}"[^>]*>([^<]+)<\\/a>`);
    const match = workflowHtml.match(re);
    assert(match, `Missing preserved sub-link ${href}`);
    assert.equal(decodeHtmlEntities(match[1].trim()), label);
}

// 4. Verify every cross-page link and fragment in index.html exists in its target HTML file.
const pageCache = new Map();
function getTargetHtml(pageName) {
    if (!pageCache.has(pageName)) {
        pageCache.set(pageName, readHtml(pageName));
    }
    return pageCache.get(pageName);
}

const linkHrefRe = /href="(sethi[a-z]+\.html(?:#[a-z0-9-]+)?)"/gi;
let hrefMatch;
while ((hrefMatch = linkHrefRe.exec(indexHtml)) !== null) {
    const [pageName, frag] = hrefMatch[1].split('#');
    const target = getTargetHtml(pageName);
    if (frag) {
        const idRe = new RegExp(`id=["']${frag.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}["']`);
        assert(idRe.test(target), `Missing target fragment #${frag} in ${pageName}`);
    }
}

// 5. Execute platformCommands / buildVisibleCommands in Node VM to verify Command Palette search links.
const inlineScript = extractInlineScripts(indexHtml)[0];
const cmdStart = inlineScript.indexOf('const platformCommands = [');
const cmdEnd = inlineScript.indexOf('function renderCommandPaletteResults()', cmdStart);
assert(cmdStart !== -1 && cmdEnd !== -1, 'Could not locate Command Palette logic in index.html');
const cmdSlice = inlineScript.slice(cmdStart, cmdEnd);

const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(`${cmdSlice}\nthis.__platformCommands = platformCommands;\nthis.__buildVisibleCommands = buildVisibleCommands;`, sandbox);

assert.equal(sandbox.__platformCommands.length, 19, 'All 19 Command Palette links must remain present');
for (const cmd of sandbox.__platformCommands) {
    const [pageName, frag] = cmd.href.split('#');
    const target = getTargetHtml(pageName);
    if (frag) {
        const idRe = new RegExp(`id=["']${frag.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}["']`);
        assert(idRe.test(target), `Command Palette link ${cmd.href} missing #${frag} in ${pageName}`);
    }
}

const macroMatches = sandbox.__buildVisibleCommands('economy');
assert(macroMatches.some(c => c.href === 'sethimacro.html' && c.detail === 'Economy and macro research'));

const stockMatches = sandbox.__buildVisibleCommands('company');
assert(stockMatches.some(c => c.href === 'sethistock.html' && c.detail === 'Company research and valuation'));

const portfolioMatches = sandbox.__buildVisibleCommands('tracking');
assert(portfolioMatches.some(c => c.href === 'sethiportfolio.html' && c.detail === 'Portfolio tracking and performance'));

const quantMatches = sandbox.__buildVisibleCommands('strategy');
assert(quantMatches.some(c => c.href === 'sethiquant.html' && c.detail === 'Risk analysis and strategy testing'));

const tickerMatches = sandbox.__buildVisibleCommands('MSFT');
assert(tickerMatches.some(c => c.href === 'sethistock.html?ticker=MSFT&source=command-palette' && c.label === 'Analyse MSFT'));

console.log('SW-09 Node label, page title, link and Command Palette checks passed.');
