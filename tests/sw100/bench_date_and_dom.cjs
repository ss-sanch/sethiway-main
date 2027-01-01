'use strict';

/**
 * Isolated Node.js microbenchmark reproducing admin.html's hot render loops
 * (lines 577-693) to quantify Intl.DateTimeFormat instantiation overhead and
 * unbounded string template construction across synthetic row counts.
 */

const { performance } = require('node:perf_hooks');

function escapeAdminText(value) {
    return String(value).replace(/[&<>"']/g, character => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    })[character]);
}

function formatLoadMs(value) {
    const ms = Number(value);
    if (!Number.isFinite(ms) || ms < 0) return '--';
    if (ms < 1000) return `${Math.round(ms)}ms`;
    if (ms < 10000) return `${(ms / 1000).toFixed(2)}s`;
    return `${(ms / 1000).toFixed(1)}s`;
}

function buildRows(n) {
    const baseMs = Date.UTC(2026, 11, 30, 14, 30, 0);
    const tickers = ['MSFT', 'AAPL', 'NVDA', 'GOOGL', 'AMZN', 'AZN.L'];
    const stockLoads = [];
    const recentLogs = [];
    const mkwLogs = [];
    for (let i = 0; i < n; i++) {
        const ts = new Date(baseMs - i * 42000).toISOString();
        const t = tickers[i % tickers.length];
        stockLoads.push({
            created_at: ts,
            ticker: t,
            snapshot_hit: i % 2 === 0,
            snapshot_ms: 32,
            quote_ms: 150 + (i % 8) * 35,
            full_ms: 620 + (i % 10) * 60,
            backend_ms: 110,
            server_state: i % 5 === 0 ? 'cold' : 'warm',
            server_wake_ms: i % 5 === 0 ? 1900 : 18,
            cache_hit: i % 3 !== 0,
            status: 'full',
        });
        recentLogs.push({
            created_at: ts,
            project: 'SethiStock',
            action: 'search',
            ticker: t,
        });
        mkwLogs.push({
            timestamp: ts,
            searched_assets: 'MSFT, AAPL, NVDA, GOOGL',
            max_sharpe_ratio: '1.42',
            expected_return: '11.3',
            volatility: '14.1',
            optimal_weights: { MSFT: 34, AAPL: 28, NVDA: 22, GOOGL: 16 },
        });
    }
    return { stockLoads, recentLogs, mkwLogs };
}

function renderCurrentAdminLoops({ stockLoads, recentLogs, mkwLogs }) {
    const stockHtml = stockLoads.map(log => {
        const when = new Date(log.created_at);
        const timeStr = when.toLocaleString('en-GB', {
            day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit'
        });
        const source = log.cache_hit === true ? 'Cache' : 'Cold';
        return `<tr><td>${timeStr}</td><td>${escapeAdminText(log.ticker)}</td><td>${formatLoadMs(log.quote_ms)}</td><td>${formatLoadMs(log.full_ms)}</td><td>${source}</td></tr>`;
    }).join('');

    const logsHtml = recentLogs.map(log => {
        const timeStr = new Date(log.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        return `<tr><td>${timeStr}</td><td>${escapeAdminText(log.project)}</td><td>${escapeAdminText(log.action)}</td><td>${escapeAdminText(log.ticker || '--')}</td></tr>`;
    }).join('');

    const mkwHtml = mkwLogs.map(log => {
        const timeStr = new Date(log.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        const weightsHtml = Object.entries(log.optimal_weights)
            .map(([t, w]) => `<span>${escapeAdminText(t)}: ${Number(w).toFixed(0)}%</span>`)
            .join('');
        return `<tr><td>${timeStr}</td><td>${escapeAdminText(log.searched_assets)}</td><td>${escapeAdminText(log.max_sharpe_ratio)}</td><td>${weightsHtml}</td></tr>`;
    }).join('');

    return stockHtml.length + logsHtml.length + mkwHtml.length;
}

const fmtStockTime = new Intl.DateTimeFormat('en-GB', {
    day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit'
});
const fmtShortTime = new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit', minute: '2-digit'
});

function renderCachedIntlLoops({ stockLoads, recentLogs, mkwLogs }, capRows = null) {
    const stocks = capRows ? stockLoads.slice(0, capRows.stock) : stockLoads;
    const logs = capRows ? recentLogs.slice(0, capRows.logs) : recentLogs;
    const mkw = capRows ? mkwLogs.slice(0, capRows.mkw) : mkwLogs;

    const stockHtml = stocks.map(log => {
        const timeStr = fmtStockTime.format(new Date(log.created_at));
        const source = log.cache_hit === true ? 'Cache' : 'Cold';
        return `<tr><td>${timeStr}</td><td>${escapeAdminText(log.ticker)}</td><td>${formatLoadMs(log.quote_ms)}</td><td>${formatLoadMs(log.full_ms)}</td><td>${source}</td></tr>`;
    }).join('');

    const logsHtml = logs.map(log => {
        const timeStr = fmtShortTime.format(new Date(log.created_at));
        return `<tr><td>${timeStr}</td><td>${escapeAdminText(log.project)}</td><td>${escapeAdminText(log.action)}</td><td>${escapeAdminText(log.ticker || '--')}</td></tr>`;
    }).join('');

    const mkwHtml = mkw.map(log => {
        const timeStr = fmtShortTime.format(new Date(log.timestamp));
        const weightsHtml = Object.entries(log.optimal_weights)
            .map(([t, w]) => `<span>${escapeAdminText(t)}: ${Number(w).toFixed(0)}%</span>`)
            .join('');
        return `<tr><td>${timeStr}</td><td>${escapeAdminText(log.searched_assets)}</td><td>${escapeAdminText(log.max_sharpe_ratio)}</td><td>${weightsHtml}</td></tr>`;
    }).join('');

    return stockHtml.length + logsHtml.length + mkwHtml.length;
}

function median(values) {
    const sorted = [...values].sort((a, b) => a - b);
    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function bench(fn, input, runs = 5) {
    // Warm-up once
    fn(input);
    const times = [];
    let bytes = 0;
    for (let i = 0; i < runs; i++) {
        const t0 = performance.now();
        bytes = fn(input);
        times.push(performance.now() - t0);
    }
    return { medianMs: Number(median(times).toFixed(3)), bytes };
}

const results = [];
for (const n of [25, 250, 1000, 3000]) {
    const data = buildRows(n);
    const current = bench(renderCurrentAdminLoops, data);
    const cachedIntl = bench(d => renderCachedIntlLoops(d, null), data);
    const cappedAndCached = bench(d => renderCachedIntlLoops(d, { stock: 50, logs: 25, mkw: 50 }), data);
    results.push({
        rowsPerTable: n,
        currentUnboundMs: current.medianMs,
        cachedIntlUnboundMs: cachedIntl.medianMs,
        speedupCachedIntl: Number((current.medianMs / Math.max(0.001, cachedIntl.medianMs)).toFixed(2)),
        capped50_25_50Ms: cappedAndCached.medianMs,
        speedupCapped: Number((current.medianMs / Math.max(0.001, cappedAndCached.medianMs)).toFixed(2)),
        htmlCharsUnbound: current.bytes,
        htmlCharsCapped: cappedAndCached.bytes,
    });
}

console.log(JSON.stringify({ nodeVersion: process.version, results }, null, 2));
