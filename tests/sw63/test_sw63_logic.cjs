#!/usr/bin/env node
/**
 * SW-63 independent offline Node VM regression and gap audit for submitted SW-36.
 *
 * Reads git blobs directly from:
 * - SW-36 head: d8c605dfcfa6859db9e18ec3a4e01db0f81af0bd
 * - SW-36 base: a3079e0196cfd2ca05afdd69acc8982d3f4608f9
 * - Current main: fdabe2de594db3ba6095fb84b1d073258c5cca7e
 *
 * No application files are edited or duplicated in this branch.
 * All data is synthetic and offline. Fixed clock: 2026-12-26T14:00:00Z.
 */

'use strict';

const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const SW36_SHA = 'd8c605dfcfa6859db9e18ec3a4e01db0f81af0bd';
const SW36_BASE_SHA = 'a3079e0196cfd2ca05afdd69acc8982d3f4608f9';
const MAIN_SHA = 'fdabe2de594db3ba6095fb84b1d073258c5cca7e';
const FIXED_NOW_MS = Date.parse('2026-12-26T14:00:00Z');

const REPO_ROOT = path.resolve(__dirname, '..', '..');
const FIXTURES = JSON.parse(
    fs.readFileSync(path.join(__dirname, 'fixtures', 'stock_freshness_fixtures.json'), 'utf8')
);

function gitShow(rev, filePath) {
    return execFileSync('git', ['show', `${rev}:${filePath}`], {
        cwd: REPO_ROOT,
        encoding: 'utf8',
        maxBuffer: 16 * 1024 * 1024
    });
}

function extractBetween(source, startMarker, endMarker) {
    const start = source.indexOf(startMarker);
    assert.notEqual(start, -1, `Missing start marker: ${startMarker}`);
    const end = source.indexOf(endMarker, start);
    assert.notEqual(end, -1, `Missing end marker: ${endMarker}`);
    return source.slice(start, end);
}

function buildStockHelperContext(htmlSource, nowMs = FIXED_NOW_MS) {
    const helpersSlice = extractBetween(
        htmlSource,
        'function formatSnapshotAge(rawTimestamp)',
        'function hideErrorBanner()'
    );
    const deadlineSlice = extractBetween(
        htmlSource,
        'async function fetchJsonWithRetry(url, options = {}, retries = 1)',
        'function getSethiStockVisitorId()'
    );

    const elements = new Map();
    const makeEl = (id) => ({
        id,
        textContent: '',
        innerText: '',
        innerHTML: '',
        title: '',
        dataset: {},
        classList: {
            _set: new Set(),
            add(...cls) { cls.forEach(c => this._set.add(c)); },
            remove(...cls) { cls.forEach(c => this._set.delete(c)); },
            contains(c) { return this._set.has(c); }
        },
        removeAttribute(name) { if (name === 'title') this.title = ''; }
    });
    ['market-data-label', 'market-data-status'].forEach(id => elements.set(id, makeEl(id)));

    class FixedDate extends Date {
        constructor(...args) {
            if (args.length === 0) super(nowMs);
            else super(...args);
        }
        static now() { return nowMs; }
    }

    const sandbox = {
        console,
        Date: FixedDate,
        Intl,
        Number,
        String,
        Boolean,
        Array,
        Object,
        Math,
        URLSearchParams,
        AbortController,
        setTimeout,
        clearTimeout,
        Promise,
        FULL_ANALYSIS_TIMEOUT_MS: 12000,
        QUOTE_TIMEOUT_MS: 8000,
        SERVER_WAKE_TIMEOUT_MS: 8000,
        _originalGetElementById: (id) => elements.get(id) || null,
        document: { getElementById: (id) => elements.get(id) || null },
        fetch: async () => { throw new Error('unexpected fetch'); },
        __elements: elements
    };
    vm.createContext(sandbox);
    vm.runInContext(
        `const sleep = (ms) => new Promise(r => setTimeout(r, ms));\n${helpersSlice}\n${deadlineSlice}`,
        sandbox,
        { filename: 'sethistock-sw36-helpers.vm.js' }
    );
    return sandbox;
}

function buildStabilityContext(jsSource, initialFetch) {
    const classList = () => ({ add() {}, remove() {}, contains() { return false; } });
    const fakeEl = () => ({
        id: '',
        textContent: '',
        innerHTML: '',
        dataset: {},
        style: {},
        classList: classList(),
        appendChild() {},
        addEventListener() {},
        querySelector() { return null; },
        querySelectorAll() { return []; },
        closest() { return null; }
    });
    const fakeDocument = {
        readyState: 'complete',
        head: fakeEl(),
        body: fakeEl(),
        getElementById() { return null; },
        createElement() { return fakeEl(); },
        querySelector() { return null; },
        querySelectorAll() { return []; },
        addEventListener() {}
    };
    const fakeWindow = {
        fetch: initialFetch,
        location: { pathname: '/sethistock.html', search: '', hash: '' },
        addEventListener() {}
    };
    const sandbox = {
        window: fakeWindow,
        document: fakeDocument,
        Response,
        Headers,
        URL,
        URLSearchParams,
        Map,
        Set,
        RegExp,
        Date,
        JSON,
        Number,
        String,
        Boolean,
        Array,
        Object,
        Promise,
        setInterval: () => 1,
        clearInterval() {},
        setTimeout,
        clearTimeout,
        console,
        encodeURIComponent
    };
    vm.createContext(sandbox);
    vm.runInContext(jsSource, sandbox, { filename: 'sethistock-ui-stability.sw36.js' });
    return sandbox;
}

async function main() {
    const args = process.argv.slice(2);
    const jsonOutIdx = args.indexOf('--json-out');
    const jsonOutPath = jsonOutIdx !== -1 ? args[jsonOutIdx + 1] : null;
    const strictGaps = args.includes('--strict-gaps');

    const sw36Html = gitShow(SW36_SHA, 'sethistock.html');
    const sw36Stability = gitShow(SW36_SHA, 'sethistock-ui-stability.js');
    const sw36History = gitShow(SW36_SHA, 'sethiway-history.js');
    const sw36FinHistory = gitShow(SW36_SHA, 'sethistock-financial-history.js');
    const mainHtml = gitShow(MAIN_SHA, 'sethistock.html');
    const baseHtml = gitShow(SW36_BASE_SHA, 'sethistock.html');

    const records = [];
    const recordPass = (id, evidence) => records.push({ id, classification: 'VERIFIED_PASS', evidence });
    const recordGap = (id, severity, owner, route, evidence) =>
        records.push({ id, classification: 'CONFIRMED_GAP', severity, owner, route, evidence });

    // 1. Verify four-ticker cache boundary & URL matching in sethistock-ui-stability.js
    {
        const calls = [];
        const fakeFetch = async (url) => {
            calls.push(url);
            return new Response(
                JSON.stringify({
                    ticker: url.split('/').pop(),
                    current_price: 100.5,
                    quote_updated_at: '2026-12-26T13:59:00Z',
                    _meta: { served_from_cache: false, source: 'live' }
                }),
                { status: 200, headers: { 'Content-Type': 'application/json' } }
            );
        };
        const ctx = buildStabilityContext(sw36Stability, fakeFetch);
        for (const sym of ['MSFT', 'AAPL', 'NVDA', 'AZN.L']) {
            await ctx.window.fetch(`https://sethistock-api.onrender.com/api/stock/${encodeURIComponent(sym)}`);
        }
        assert.equal(calls.length, 4, 'Expected 4 initial network calls');
        // Clear short prefix "MS" and "AZN" — must NOT evict MSFT or AZN.L
        ctx.window.SethiStockClearResponseCache('MS');
        ctx.window.SethiStockClearResponseCache('AZN');
        for (const sym of ['MSFT', 'AAPL', 'NVDA', 'AZN.L']) {
            await ctx.window.fetch(`https://sethistock-api.onrender.com/api/stock/${encodeURIComponent(sym)}`);
        }
        assert.equal(calls.length, 4, 'Prefix clears must not evict MSFT or AZN.L');
        // Clear exact AZN.L — must evict only AZN.L
        ctx.window.SethiStockClearResponseCache('AZN.L');
        await ctx.window.fetch('https://sethistock-api.onrender.com/api/stock/AZN.L');
        await ctx.window.fetch('https://sethistock-api.onrender.com/api/stock/MSFT');
        assert.equal(calls.length, 5, 'Exact AZN.L clear should refetch AZN.L only');
        recordPass('four_ticker_cache_regex_and_exact_clear', {
            tickers: ['MSFT', 'AAPL', 'NVDA', 'AZN.L'],
            calls_after_initial: 4,
            calls_after_prefix_clear: 4,
            calls_after_aznl_clear: 5
        });
    }

    // 2. GAP: Repeat memory cache replays /api/stock response with no cached flag
    {
        let networkHits = 0;
        const fakeFetch = async () => {
            networkHits += 1;
            return new Response(
                JSON.stringify({
                    ticker: 'AAPL',
                    current_price: networkHits === 1 ? 248.6 : 251.1,
                    quote_updated_at: '2026-12-26T13:58:00Z',
                    _meta: { served_from_cache: false, source: 'live' }
                }),
                { status: 200, headers: { 'Content-Type': 'application/json' } }
            );
        };
        const ctx = buildStabilityContext(sw36Stability, fakeFetch);
        const first = await ctx.window.fetch('https://sethistock-api.onrender.com/api/stock/AAPL').then(r => r.json());
        const secondRes = await ctx.window.fetch('https://sethistock-api.onrender.com/api/stock/AAPL');
        const second = await secondRes.json();
        const third = await ctx.window.fetch('https://sethistock-api.onrender.com/api/stock/AAPL', { cache: 'no-store' }).then(r => r.json());
        const helpers = buildStockHelperContext(sw36Html);
        const replayClassifiedAsCached = helpers.isCachedOrStalePayload(second);
        assert.equal(networkHits, 2);
        assert.equal(first.current_price, 248.6);
        assert.equal(second.current_price, 248.6);
        assert.equal(third.current_price, 251.1);
        assert.equal(replayClassifiedAsCached, false);
        recordGap(
            'repeat_cache_replay_lacks_cached_marker',
            'P1',
            'client (sethistock-ui-stability.js)',
            '/api/stock/{ticker}',
            {
                ttl_ms: 120000,
                network_hits_for_3_reads: networkHits,
                replayed_price: second.current_price,
                fresh_price_on_no_store: third.current_price,
                isCachedOrStalePayload_on_replay: replayClassifiedAsCached,
                client_cache_header_present: secondRes.headers.has('x-sethistock-client-cache')
            }
        );
    }

    // 3. Stale/cached flag detection — PASS for SW-36 flags + GAP for source='stale'/'fallback', delayed, and unflagged old timestamps
    {
        const ctx = buildStockHelperContext(sw36Html);
        assert.equal(ctx.isCachedOrStalePayload({ is_cached: true }), true);
        assert.equal(ctx.isCachedOrStalePayload({ _meta: { served_from_cache: true } }), true);
        assert.equal(ctx.isCachedOrStalePayload({ _meta: { source: 'snapshot' } }), true);
        recordPass('cached_flag_detection_explicit_booleans', {
            detected: ['is_cached', '_meta.served_from_cache', '_meta.source=snapshot']
        });

        const missedCases = [
            { label: 'source=stale', payload: FIXTURES.tickers.NVDA.unflagged_stale_source_analysis },
            { label: 'source=fallback', payload: { current_price: 100, _meta: { source: 'fallback' } } },
            { label: 'delayed=true', payload: { current_price: 100, delayed: true } },
            { label: '8d_old_unflagged_ts', payload: { current_price: 100, quote_updated_at: '2026-12-18T16:30:00Z', _meta: { source: 'live' } } }
        ].map(c => ({ label: c.label, detected: ctx.isCachedOrStalePayload(c.payload) }));
        assert.ok(missedCases.every(c => c.detected === false));
        recordGap(
            'isCachedOrStalePayload_misses_stale_fallback_delayed_and_old_ts',
            'P1',
            'client (sethistock.html & sethistock-ui-stability.js)',
            '/api/quote/{ticker}, /api/stock/{ticker}',
            { fixed_clock_utc: '2026-12-26T14:00:00Z', missed_cases: missedCases }
        );
    }

    // 4. Timestamp validation — PASS for snapshot row precedence + GAP for future & invalid calendar dates (SW-25 not in SW-36)
    {
        const ctx = buildStockHelperContext(sw36Html);
        const snapWithoutQuoteTs = {
            ticker: 'MSFT',
            analysis_updated_at: '2026-12-20T10:30:00Z',
            chart_updated_at: '2026-12-20T10:30:00Z',
            updated_at: '2026-12-20T10:30:00Z',
            quote_payload: { ticker: 'MSFT', current_price: 408.5 }
        };
        assert.equal(ctx.extractPayloadTimestamp(snapWithoutQuoteTs.quote_payload, snapWithoutQuoteTs), null);
        recordPass('snapshot_does_not_substitute_analysis_or_chart_timestamp_for_quote', {
            extracted_quote_timestamp: null
        });

        const futureValid = ctx.isValidTimestampValue(FIXTURES.meta.future_timestamp);
        ctx.setMarketDataStatus('live', FIXTURES.meta.future_timestamp);
        const futureChip = ctx.__elements.get('market-data-status').innerHTML;

        const invalidDateValid = ctx.isValidTimestampValue(FIXTURES.meta.invalid_calendar_timestamp);
        const invalidFormatted = ctx.formatMarketTimestamp(FIXTURES.meta.invalid_calendar_timestamp);

        assert.equal(futureValid, true);
        assert.ok(futureChip.includes('01 Jan 2099'));
        assert.equal(invalidDateValid, true);
        assert.ok(invalidFormatted.includes('03 Mar 2026'));
        recordGap(
            'clock_guards_missing_future_and_invalid_calendar_dates',
            'P1',
            'client (SW-36 base lacks SW-25 clock guards)',
            '/api/quote/{ticker}, /api/stock/{ticker}, supabase snapshot',
            {
                future_input: FIXTURES.meta.future_timestamp,
                isValidTimestampValue_future: futureValid,
                rendered_live_chip_future: futureChip,
                invalid_date_input: FIXTURES.meta.invalid_calendar_timestamp,
                isValidTimestampValue_invalid: invalidDateValid,
                rolled_over_output: invalidFormatted
            }
        );
    }

    // 5. resolveAnalysisMarketState — PASS live-over-cached + GAP older cached overwrites newer snapshot + GAP non-finite change -> 0
    {
        const ctx = buildStockHelperContext(sw36Html);
        const liveWins = ctx.resolveAnalysisMarketState({
            analysisPayload: FIXTURES.tickers.MSFT.cached_analysis,
            priorQuoteState: {
                price: 432.1, change: 3.4, pctChange: 0.79, isCached: false,
                timestamp: '2026-12-26T13:59:00Z', unknownQuoteTime: false
            }
        });
        assert.equal(liveWins.price, 432.1);
        assert.equal(liveWins.mode, 'price-live-partial');
        recordPass('resolveAnalysisMarketState_preserves_earlier_live_quote', {
            mode: liveWins.mode, price: liveWins.price, usedCachedAnalysisWithLiveQuote: liveWins.usedCachedAnalysisWithLiveQuote
        });

        const olderOverwritesNewer = ctx.resolveAnalysisMarketState({
            analysisPayload: FIXTURES.tickers.NVDA.older_cached_analysis,
            priorQuoteState: {
                price: 142.3, change: 2.4, pctChange: 1.72, isCached: true,
                timestamp: '2026-12-24T21:00:00Z', unknownQuoteTime: false
            }
        });
        assert.equal(olderOverwritesNewer.price, 136.4);
        assert.equal(olderOverwritesNewer.timestamp, '2026-12-18T16:30:00Z');
        recordGap(
            'older_cached_analysis_overwrites_newer_cached_snapshot',
            'P1',
            'client (sethistock.html resolveAnalysisMarketState)',
            '/api/stock/{ticker} vs supabase snapshot',
            {
                newer_snapshot_price: 142.3,
                newer_snapshot_ts: '2026-12-24T21:00:00Z',
                returned_price: olderOverwritesNewer.price,
                returned_ts: olderOverwritesNewer.timestamp
            }
        );

        const nonFiniteChange = ctx.resolveAnalysisMarketState({
            analysisPayload: FIXTURES.tickers.NVDA.unflagged_stale_source_analysis,
            priorQuoteState: null
        });
        assert.equal(nonFiniteChange.change, 0);
        assert.equal(nonFiniteChange.pctChange, 0);
        assert.equal(nonFiniteChange.mode, 'live');
        recordGap(
            'non_finite_change_coerced_to_zero_and_styled_positive',
            'P2',
            'client (sethistock.html resolveAnalysisMarketState & price display)',
            '/api/quote/{ticker}, /api/stock/{ticker}',
            {
                input_change: 'N/A',
                input_pct_change: 'N/A',
                resolved_change: nonFiniteChange.change,
                resolved_pctChange: nonFiniteChange.pctChange,
                resolved_mode: nonFiniteChange.mode
            }
        );
    }

    // 6. GAP: fetchChart marks cached/historical charts as isLive: true and ignores _meta / chart dates
    {
        const hasRememberLiveTrue = /rememberChart\s*\(\s*key\s*,\s*clean\s*,\s*\{\s*isLive:\s*true\s*\}\s*\)/.test(sw36Html);
        const fetchChartSlice = extractBetween(sw36Html, 'async function fetchChart(options = {})', 'let pendingPriceChart');
        const checksChartCacheFlag = /isCachedOrStalePayload\s*\(\s*raw\s*\)|_meta/.test(fetchChartSlice);
        const checksCanonicalTickerMismatch = /ticker\s*!==\s*String\(state\.ticker/.test(fetchChartSlice);
        assert.equal(hasRememberLiveTrue, true);
        assert.equal(checksChartCacheFlag, false);
        assert.equal(checksCanonicalTickerMismatch, true);
        recordGap(
            'fetchChart_marks_cached_and_historical_charts_as_live_and_drops_alias',
            'P1',
            'client (sethistock.html fetchChart)',
            '/api/chart/{ticker}?period=1y&interval=1d',
            {
                always_sets_isLive_true: hasRememberLiveTrue,
                inspects_raw_cache_or_meta_flags: checksChartCacheFlag,
                drops_chart_if_state_ticker_canonicalised: checksCanonicalTickerMismatch
            }
        );
    }

    // 7. GAP: Inverse race guard in quoteHydrationPromise discards arriving live quote after faster cached /api/stock
    {
        const quoteThenSlice = extractBetween(sw36Html, 'quoteHydrationPromise = fetchJsonWithDeadline(', '.catch(() => null);');
        const returnsIfFullReady = /if\s*\(\s*fullAnalysisReady\s*\)\s*return;/.test(quoteThenSlice);
        assert.equal(returnsIfFullReady, true);
        recordGap(
            'quote_hydration_discards_live_quote_after_faster_cached_analysis',
            'P1',
            'client (sethistock.html quoteHydrationPromise)',
            '/api/quote/{ticker} vs /api/stock/{ticker}',
            {
                has_early_return_on_fullAnalysisReady: returnsIfFullReady,
                impact: 'If cached /api/stock settles before live /api/quote, the live quote is ignored.'
            }
        );
    }

    // 8. GAP: UK ticker currency hardcoded to USD ($) across snapshot, quote, analysis, EPS and peer table
    {
        const hardcodedCount = (sw36Html.match(/`\$\$\{[^}]*toFixed\(2\)\}`|formatPriceChange\([^,]+,\s*'\$'\)/g) || []).length;
        const usesCurrencyField = /quoteData\.currency|data\.currency|quote\.currency|GBp|GBP|pence/.test(sw36Html);
        assert.ok(hardcodedCount >= 4);
        assert.equal(usesCurrencyField, false);
        recordGap(
            'uk_ticker_currency_hardcoded_usd_ignores_gbp_pence',
            'P0',
            'client + backend contract (sethistock.html + API)',
            '/api/quote/AZN.L, /api/stock/AZN.L, /api/peers',
            {
                hardcoded_usd_format_sites: hardcodedCount,
                references_currency_or_gbp_field: usesCurrencyField
            }
        );
    }

    // 9. GAP: fetchJsonWithDeadline error text, sethiway-history 50s wrapper, page-open wake probe & permanent research cache
    {
        const ctx = buildStockHelperContext(sw36Html);
        ctx.fetch = async (url, opts) => new Promise((resolve, reject) => {
            opts.signal.addEventListener('abort', () => {
                const e = new Error('aborted'); e.name = 'AbortError'; reject(e);
            }, { once: true });
        });
        let quoteTimeoutMsg = '';
        try {
            await ctx.fetchJsonWithDeadline('https://sethistock-api.onrender.com/api/quote/MSFT', {}, 25);
        } catch (err) {
            quoteTimeoutMsg = err.message;
        }
        assert.ok(/Detailed analytics exceeded/.test(quoteTimeoutMsg));
        const has50sHistoryWrapper = /50000/.test(sw36History) && /\/api\/stock\//.test(sw36History);
        const pageOpenProbe = /window\.__sethiStockWakeProbe\s*=\s*probeRenderState\(\)/.test(sw36Html);
        const researchCacheClearedOnRetry = /SethiStockResearchPromises\.delete|sharedResearchPromises\.clear/.test(sw36Html);
        const finHistoryHasActiveKey = /activeRequestKey/.test(sw36FinHistory);
        assert.equal(finHistoryHasActiveKey, true);
        recordPass('financial_history_deduplicates_active_period_request', { activeRequestKey_present: finHistoryHasActiveKey });
        recordGap(
            'wrapper_stacking_timeout_copy_wake_probe_and_research_cache',
            'P2',
            'client (sethistock.html & sethiway-history.js)',
            '/api/quote/*, /api/stock/*, /api/runtime/status, /api/research/*',
            {
                quote_timeout_error_message: quoteTimeoutMsg,
                sethiway_history_50s_stock_wrapper_present: has50sHistoryWrapper,
                unconditional_page_open_runtime_status_probe: pageOpenProbe,
                research_promise_cache_cleared_on_retry: researchCacheClearedOnRetry
            }
        );
    }

    // 10. Integration check: main (fdabe2d) lacks SW-36 and diverges on sethistock.html <head>/nav
    {
        const mainHasSerialWakeGate = /if\s*\(\s*shouldGateForServer\s*\)/.test(mainHtml);
        const sw36HasSerialWakeGate = /if\s*\(\s*shouldGateForServer\s*\)/.test(sw36Html);
        const baseHasSerialWakeGate = /if\s*\(\s*shouldGateForServer\s*\)/.test(baseHtml);
        const mainHasAppearance = /appearance\.js/.test(mainHtml) && /appearance\.css/.test(mainHtml);
        const mainHasHomeNav = /home-nav\.js/.test(mainHtml) && /home-nav\.css/.test(mainHtml);
        const sw36HasAppearance = /appearance\.js/.test(sw36Html);
        assert.equal(baseHasSerialWakeGate, true);
        assert.equal(mainHasSerialWakeGate, true);
        assert.equal(sw36HasSerialWakeGate, false);
        assert.equal(mainHasAppearance, true);
        assert.equal(mainHasHomeNav, true);
        assert.equal(sw36HasAppearance, false);
        recordPass('integration_baseline_confirmed_main_lacks_sw36', {
            base_sha: SW36_BASE_SHA,
            sw36_sha: SW36_SHA,
            main_sha: MAIN_SHA,
            main_has_serial_wake_gate: mainHasSerialWakeGate,
            sw36_has_serial_wake_gate: sw36HasSerialWakeGate,
            main_has_appearance_and_home_nav: mainHasAppearance && mainHasHomeNav,
            sw36_has_appearance: sw36HasAppearance
        });
    }

    const passes = records.filter(r => r.classification === 'VERIFIED_PASS');
    const gaps = records.filter(r => r.classification === 'CONFIRMED_GAP');
    const report = {
        suite: 'SW-63 independent Node audit of SW-36',
        synthetic: true,
        fixed_clock_utc: '2026-12-26T14:00:00Z',
        sw36_sha: SW36_SHA,
        sw36_base_sha: SW36_BASE_SHA,
        main_sha: MAIN_SHA,
        summary: {
            verified_passes: passes.length,
            confirmed_gaps: gaps.length,
            total_checks: records.length
        },
        records
    };

    for (const r of records) {
        if (r.classification === 'VERIFIED_PASS') {
            console.log(`[PASS] ${r.id}`);
        } else {
            console.log(`[GAP ${r.severity}] ${r.id} (${r.owner} · ${r.route})`);
        }
    }
    console.log(`SW-63 NODE AUDIT SUMMARY: ${passes.length} verified passes, ${gaps.length} confirmed gaps`);

    if (jsonOutPath) {
        fs.mkdirSync(path.dirname(jsonOutPath), { recursive: true });
        fs.writeFileSync(jsonOutPath, JSON.stringify(report, null, 2) + '\n', 'utf8');
    }

    if (strictGaps && gaps.length > 0) {
        process.exit(1);
    }
}

main().catch((err) => {
    console.error(err);
    process.exit(1);
});
