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

const visualCss = read('visual.css');
const headerCss = read('sethiway-header.css');
const hubCss = read('hub.css');
const stockCss = read('stock-workspace.css');

function extractBlockVars(css, selectorRegex) {
    const match = css.match(selectorRegex);
    assert(match, `Missing block matching ${selectorRegex}`);
    const vars = {};
    for (const m of match[1].matchAll(/(--[a-z-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\s*;/g)) {
        let hex = m[2].toLowerCase();
        if (hex.length === 4) {
            hex = '#' + hex[1] + hex[1] + hex[2] + hex[2] + hex[3] + hex[3];
        }
        vars[m[1]] = hex;
    }
    return vars;
}

const lightVars = extractBlockVars(visualCss, /:root\s*\{([\s\S]*?)\}/);
const darkVars = extractBlockVars(visualCss, /:root\[data-theme=dark\]\s*\{([\s\S]*?)\}/);

check('Light and dark palette tokens defined in visual.css', () => {
    const expectedLight = {
        '--stock': '#00765b',
        '--macro': '#c92f48',
        '--portfolio': '#956200',
        '--quant': '#205cd4',
        '--games': '#7141ce',
    };
    const expectedDark = {
        '--stock': '#44deae',
        '--macro': '#ff7687',
        '--portfolio': '#ffca62',
        '--quant': '#77afff',
        '--games': '#bc9bff',
    };
    for (const [k, v] of Object.entries(expectedLight)) {
        assert(lightVars[k] === v, `Light ${k}: expected ${v}, got ${lightVars[k]}`);
    }
    for (const [k, v] of Object.entries(expectedDark)) {
        assert(darkVars[k] === v, `Dark ${k}: expected ${v}, got ${darkVars[k]}`);
    }
    return '5 light + 5 dark tokens verified';
});

check('WCAG AA (>=4.5:1) contrast for all 5 tool accents in light theme', () => {
    const bgs = ['#ffffff', '#f3f6fb', '#f5f8fb', '#e8f0ff', '#f3f4f6'];
    const keys = ['--macro', '--stock', '--portfolio', '--quant', '--games'];
    let minRatio = Infinity;
    for (const k of keys) {
        for (const bg of bgs) {
            const ratio = contrast(lightVars[k], bg);
            minRatio = Math.min(minRatio, ratio);
            assert(ratio >= 4.5, `Light ${k} (${lightVars[k]}) on ${bg} is ${ratio.toFixed(2)}:1 (<4.5:1)`);
        }
    }
    return `minRatio=${minRatio.toFixed(2)}:1 across ${keys.length * bgs.length} light pairs`;
});

check('WCAG AA (>=4.5:1) contrast for all 5 tool accents in dark theme and dark hub header', () => {
    const bgs = ['#080f1e', '#131f34', '#1b3152', '#0c182c'];
    const keys = ['--macro', '--stock', '--portfolio', '--quant', '--games'];
    let minRatio = Infinity;
    for (const k of keys) {
        for (const bg of bgs) {
            const ratio = contrast(darkVars[k], bg);
            minRatio = Math.min(minRatio, ratio);
            assert(ratio >= 4.5, `Dark ${k} (${darkVars[k]}) on ${bg} is ${ratio.toFixed(2)}:1 (<4.5:1)`);
        }
    }
    return `minRatio=${minRatio.toFixed(2)}:1 across ${keys.length * bgs.length} dark pairs`;
});

check('visual.css styles all five [data-tool] identities, menus, hub cards, Games banner, examples and palette', () => {
    for (const t of ['stock', 'macro', 'portfolio', 'quant', 'games']) {
        assert(visualCss.includes(`[data-tool=${t}] { --identity:var(--${t}) }`), `missing [data-tool=${t}]`);
        assert(visualCss.includes(`a[href="sethi${t}.html"] {--menu-tool-accent:var(--${t})}`), `missing menu accent for sethi${t}.html`);
        assert(visualCss.includes(`[data-tool=${t}] {--palette-accent:var(--${t})}`), `missing command palette accent for ${t}`);
    }
    assert(visualCss.includes('.hub #recently-added a[href^="sethistock.html"]'), 'missing Try an example Stock accent');
    assert(visualCss.includes('.hub #recently-added a[href^="sethiportfolio.html"]'), 'missing Try an example Portfolio accent');
    assert(visualCss.includes('.hub #recently-added a[href^="sethiquant.html"]'), 'missing Try an example Quant accent');
    assert(visualCss.includes('.hub .game-feature {background:radial-gradient'), 'missing violet Games banner glow');
    return 'visual.css rules verified';
});

check('hub.css and sethiway-header.css remove legacy Quant purple #7451cf and Macro blue #306bce', () => {
    assert(!hubCss.includes('#7451cf'), 'legacy Quant purple #7451cf still present in hub.css');
    assert(!hubCss.includes('#306bce'), 'legacy Macro blue #306bce still present in hub.css');
    assert(!hubCss.includes('#bf671b'), 'legacy Portfolio orange #bf671b still present in hub.css');
    assert(hubCss.includes('--games,#7c3aed'), 'hub.css missing Games violet fallback');
    assert(headerCss.includes('.tool-title--games h1 span { color: var(--games, #7c3aed) }'), 'sethiway-header.css missing Games fallback');
    assert(stockCss.includes('.stock-toolbar h1 span { color:var(--stock,#00765b) }'), 'stock-workspace.css missing green fallback');
    return 'legacy accents removed';
});

check('All five tool pages preserve data-tool, h1 titles and accented #site-header-menu items', () => {
    const pages = [
        { file: 'sethimacro.html', tool: 'macro', h1: '<h1>Sethi<span>Macro</span></h1>', menu: ['Stock', 'Portfolio', 'Quant', 'Games'] },
        { file: 'sethistock.html', tool: 'stock', h1: '<h1>Sethi<span>Stock</span></h1>', menu: ['Macro', 'Portfolio', 'Quant', 'Games'] },
        { file: 'sethiportfolio.html', tool: 'portfolio', h1: '<h1>Sethi<span class="portfolio-name-accent">Portfolio</span></h1>', menu: ['Macro', 'Stock', 'Quant', 'Games'] },
        { file: 'sethiquant.html', tool: 'quant', h1: '<h1>Sethi<span>Quant</span></h1>', menu: ['Macro', 'Stock', 'Portfolio', 'Games'] },
        { file: 'sethigames.html', tool: 'games', h1: '<h1>Sethi<span>Games</span></h1>', menu: ['Macro', 'Stock', 'Portfolio', 'Quant'] },
    ];
    for (const p of pages) {
        const html = read(p.file);
        assert(html.includes(`data-tool="${p.tool}"`), `${p.file} missing data-tool="${p.tool}"`);
        assert(html.includes('visual.css?v=71'), `${p.file} missing visual.css?v=71`);
        assert(html.includes(p.h1), `${p.file} missing expected title ${p.h1}`);
        for (const t of p.menu) {
            assert(html.includes(`class="site-header__tool-link">Sethi<span>${t}</span></a>`), `${p.file} missing accented menu item Sethi${t}`);
        }
    }
    return '5/5 tool pages verified';
});

check('SethiGames CSP remains strict with zero inline scripts and zero external hosts', () => {
    const html = read('sethigames.html');
    assert(html.includes("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; base-uri 'none'; form-action 'none'"), 'CSP altered');
    assert(!/<script(?![^>]*src=)/i.test(html), 'inline script added to sethigames.html');
    return 'CSP intact';
});

check('Index and account pages preserve SW-71 layout, 5 games, SW-68 footers and accented menus', () => {
    const indexHtml = read('index.html');
    for (const t of ['Macro', 'Stock', 'Portfolio', 'Quant']) {
        assert(indexHtml.includes(`<h3>Sethi<span>${t}</span></h3>`), `index.html missing card title Sethi${t}`);
        assert(indexHtml.includes(`class="site-header__link">Sethi<span>${t}</span></a>`), `index.html desktop nav missing Sethi${t}`);
        assert(indexHtml.includes(`class="site-header__mobile-link">Sethi<span>${t}</span></a>`), `index.html mobile menu missing Sethi${t}`);
    }
    assert(indexHtml.includes('<h2 id="game-title">Sethi<b>Games</b> <span>5 games</span></h2>'), '5 games banner title altered');
    assert(indexHtml.includes('data-footer-year'), 'SW-68 footer year marker missing on index.html');
    assert(indexHtml.includes('badge.dataset.tool = badge.textContent.toLowerCase();'), 'missing command palette data-tool');
    const inlineScripts = [...indexHtml.matchAll(/<script(?![^>]*src=)[^>]*>([\s\S]*?)<\/script>/gi)];
    assert(inlineScripts.length >= 1, 'no inline scripts found in index.html');
    inlineScripts.forEach((m, idx) => new vm.Script(m[1], { filename: `index-inline-${idx}.js` }));

    const accountHtml = read('account.html');
    for (const t of ['Stock', 'Macro', 'Portfolio', 'Quant']) {
        assert(accountHtml.includes(`>Sethi<span>${t}</span></a>`), `account.html #home-tools missing Sethi${t}`);
    }
    return 'index.html and account.html verified';
});

const failed = checks.filter((c) => !c.ok);
for (const c of checks) {
    console.log(`${c.ok ? 'PASS' : 'FAIL'} | ${c.name} — ${c.detail}`);
}
console.log(`\nSummary: ${checks.length - failed.length}/${checks.length} PASS, ${failed.length} FAIL`);
process.exit(failed.length ? 1 : 0);
