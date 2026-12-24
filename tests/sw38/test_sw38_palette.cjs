#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..', '..');

function read(rel) {
    return fs.readFileSync(path.join(root, rel), 'utf8');
}

function luminance(hex) {
    const clean = hex.replace('#', '');
    const rgb = [0, 2, 4].map((i) => parseInt(clean.slice(i, i + 2), 16) / 255);
    const lin = rgb.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
}

function contrast(fg, bg) {
    const [hi, lo] = [luminance(fg), luminance(bg)].sort((a, b) => b - a);
    return (hi + 0.05) / (lo + 0.05);
}

const checks = [];
function check(name, fn) {
    try {
        const detail = fn();
        checks.push({ name, ok: true, detail: detail || 'ok' });
    } catch (err) {
        checks.push({ name, ok: false, detail: err.message });
    }
}

function assert(cond, msg) {
    if (!cond) throw new Error(msg);
}

const headerCss = read('sethiway-header.css');
const hubCss = read('hub.css');
const stockCss = read('stock-workspace.css');
const gamesCss = read('sethigames.css');

const tokens = {};
for (const m of headerCss.matchAll(/(--tool-[a-z-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;/g)) {
    tokens[m[1]] = m[2].toLowerCase();
}

check('Shared palette tokens defined in sethiway-header.css', () => {
    const expected = {
        '--tool-macro': '#c81e1e',
        '--tool-macro-text': '#c81e1e',
        '--tool-stock': '#00876c',
        '--tool-stock-text': '#007a61',
        '--tool-portfolio': '#9a5b00',
        '--tool-portfolio-text': '#9a5b00',
        '--tool-quant': '#2563eb',
        '--tool-quant-text': '#2563eb',
        '--tool-games': '#7c3aed',
        '--tool-games-text': '#7c3aed',
        '--tool-games-on-dark': '#c4b5fd',
        '--tool-games-dot-on-dark': '#a78bfa',
    };
    for (const [k, v] of Object.entries(expected)) {
        assert(tokens[k] === v, `Expected ${k}=${v}, got ${tokens[k]}`);
    }
    return Object.keys(expected).length + ' tokens matched';
});

check('WCAG AA (>=4.5:1) contrast for all tool text accents across light states', () => {
    const bgs = ['#ffffff', '#f5f8fb', '#f9fafb', '#f3f4f6', '#eff6ff'];
    const toolKeys = [
        '--tool-macro-text',
        '--tool-stock-text',
        '--tool-portfolio-text',
        '--tool-quant-text',
        '--tool-games-text',
    ];
    let minRatio = Infinity;
    for (const key of toolKeys) {
        const fg = tokens[key];
        for (const bg of bgs) {
            const ratio = contrast(fg, bg);
            minRatio = Math.min(minRatio, ratio);
            assert(ratio >= 4.5, `${key} (${fg}) on ${bg} is ${ratio.toFixed(2)}:1 (<4.5:1)`);
        }
    }
    return `minRatio=${minRatio.toFixed(2)}:1 across ${toolKeys.length * bgs.length} pairs`;
});

check('WCAG AA (>=4.5:1) contrast for Games accent on dark hub header and banner', () => {
    const onNight = contrast(tokens['--tool-games-on-dark'], '#0a1830');
    const onGlow = contrast(tokens['--tool-games-on-dark'], '#432287');
    const dotOnNight = contrast(tokens['--tool-games-dot-on-dark'], '#0a1830');
    assert(onNight >= 4.5, `onNight ${onNight.toFixed(2)}`);
    assert(onGlow >= 4.5, `onGlow ${onGlow.toFixed(2)}`);
    assert(dotOnNight >= 3.0, `dotOnNight ${dotOnNight.toFixed(2)}`);
    return `night=${onNight.toFixed(2)}, glow=${onGlow.toFixed(2)}, dot=${dotOnNight.toFixed(2)}`;
});

check('Hub CSS replaces blue Macro and purple Quant card accents', () => {
    assert(hubCss.includes('.tool-macro { --accent:var(--tool-macro,#c81e1e)'), 'missing .tool-macro');
    assert(hubCss.includes('.tool-quant { --accent:var(--tool-quant,#2563eb)'), 'missing .tool-quant blue');
    assert(!hubCss.includes('#7451cf'), 'legacy Quant purple #7451cf still present in hub.css');
    assert(hubCss.includes('.tool h3 span { color:var(--accent-text,var(--accent)) }'), 'missing card title span rule');
    assert(hubCss.includes('.game-intro h2 .game-brand-accent'), 'missing Games banner accent rule');
    assert(hubCss.includes('button>span:first-child[data-tool="games"]'), 'missing command palette Games accent rule');
    return 'hub.css rules verified';
});

check('Stock CSS preserves gain/loss colours and primary blue focus/CTA', () => {
    assert(stockCss.includes('.stock-toolbar h1 span { color:var(--tool-stock-text,#007a61) }'), 'missing green Stock title');
    assert(stockCss.includes(':is(#display-pct,#period-pct-pill).bg-green-500 { color:#007651; background:#ddf8ed }'), 'gain pill altered');
    assert(stockCss.includes(':is(#display-pct,#period-pct-pill).bg-red-500 { color:#b02d42; background:#ffebef }'), 'loss pill altered');
    assert(stockCss.includes('#search-btn { background:var(--blue); color:white;'), 'primary search button altered');
    return 'stock-workspace.css preserved';
});

check('Games CSS preserves blue replay controls and gain/loss colours', () => {
    assert(gamesCss.includes('--blue:#245ee8'), 'Games action blue altered');
    assert(gamesCss.includes('--up:#007553'), 'Games gain colour altered');
    assert(gamesCss.includes('--down:#b33342'), 'Games loss colour altered');
    assert(gamesCss.includes('.primary{background:var(--blue);color:white;'), 'Games primary button altered');
    return 'sethigames.css preserved';
});

check('All five tool pages load sethiway-header.css?v=4 and use two-tone titles and menus', () => {
    const pages = [
        { file: 'sethimacro.html', cls: 'tool-title--macro', h1: '<h1>Sethi<span>Macro</span></h1>', menu: ['Stock', 'Portfolio', 'Quant', 'Games'] },
        { file: 'sethistock.html', cls: null, h1: '<h1>Sethi<span>Stock</span></h1>', menu: ['Macro', 'Portfolio', 'Quant', 'Games'] },
        { file: 'sethiportfolio.html', cls: 'tool-title--portfolio', h1: '<h1>Sethi<span class="portfolio-name-accent">Portfolio</span></h1>', menu: ['Macro', 'Stock', 'Quant', 'Games'] },
        { file: 'sethiquant.html', cls: 'tool-title--quant', h1: '<h1>Sethi<span>Quant</span></h1>', menu: ['Macro', 'Stock', 'Portfolio', 'Games'] },
        { file: 'sethigames.html', cls: 'tool-title--games', h1: '<h1>Sethi<span>Games</span></h1>', menu: ['Macro', 'Stock', 'Portfolio', 'Quant'] },
    ];
    for (const p of pages) {
        const html = read(p.file);
        assert(html.includes('sethiway-header.css?v=4'), `${p.file} missing header CSS cache key v=4`);
        if (p.cls) assert(html.includes(p.cls), `${p.file} missing ${p.cls}`);
        assert(html.includes(p.h1), `${p.file} missing expected title ${p.h1}`);
        for (const tool of p.menu) {
            const expectedLink = `class="site-header__tool-link">Sethi<span>${tool}</span></a>`;
            assert(html.includes(expectedLink), `${p.file} missing accented menu item for Sethi${tool}`);
        }
    }
    return '5/5 tool pages verified';
});

check('SethiGames CSP remains intact with no inline scripts or external hosts', () => {
    const html = read('sethigames.html');
    assert(html.includes("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; base-uri 'none'; form-action 'none'"), 'CSP changed');
    assert(!/<script(?![^>]*src=)/i.test(html), 'inline script added to sethigames.html');
    return 'CSP intact';
});

check('Index HTML markup and inline scripts parse cleanly', () => {
    const html = read('index.html');
    assert(html.includes('sethiway-header.css?v=4'), 'missing header v=4');
    assert(html.includes('hub.css?v=sw38'), 'missing hub.css?v=sw38');
    for (const t of ['Macro', 'Stock', 'Portfolio', 'Quant']) {
        assert(html.includes(`<h3>Sethi<span>${t}</span></h3>`), `missing card title Sethi${t}`);
    }
    assert(html.includes('<span class="game-wordmark">Sethi<span class="game-brand-accent">Games</span></span> <span class="game-badge">Market Replay</span>'), 'missing Games wordmark wrapper');
    assert(html.includes('badge.dataset.tool = badge.textContent.toLowerCase();'), 'missing command palette data-tool');
    const inlineScripts = [...html.matchAll(/<script(?![^>]*src=)[^>]*>([\s\S]*?)<\/script>/gi)];
    assert(inlineScripts.length >= 1, 'no inline scripts found in index.html');
    inlineScripts.forEach((m, idx) => new vm.Script(m[1], { filename: `index-inline-${idx}.js` }));
    return `${inlineScripts.length} inline script(s) parsed cleanly`;
});

const failed = checks.filter((c) => !c.ok);
for (const c of checks) {
    console.log(`${c.ok ? 'PASS' : 'FAIL'} | ${c.name} — ${c.detail}`);
}
console.log(`\nSummary: ${checks.length - failed.length}/${checks.length} PASS, ${failed.length} FAIL`);
process.exit(failed.length ? 1 : 0);
