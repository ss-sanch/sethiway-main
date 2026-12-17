'use strict';

/**
 * Offline Node regression checks for SW-08 SethiMacro payload freshness logic,
 * timestamp validation, unknown-freshness guards, and unit preservation.
 */

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const HTML_PATH = path.join(ROOT, 'sethimacro.html');
const FIXTURES_PATH = path.join(ROOT, 'tests', 'fixtures', 'sw08-macro-fixtures.json');

function makeClassList(initial = []) {
    const set = new Set(initial);
    return {
        add(...tokens) {
            tokens.forEach(t => { if (t) set.add(t); });
        },
        remove(...tokens) {
            tokens.forEach(t => set.delete(t));
        },
        toggle(token, force) {
            if (force === undefined) {
                if (set.has(token)) { set.delete(token); return false; }
                set.add(token); return true;
            }
            if (force) set.add(token);
            else set.delete(token);
            return Boolean(force);
        },
        contains(token) {
            return set.has(token);
        },
        toArray() {
            return [...set];
        }
    };
}

function makeFakeElement(id, initialClasses = [], parent = null) {
    const el = {
        id,
        hidden: initialClasses.includes('hidden'),
        innerText: '',
        textContent: '',
        innerHTML: '',
        title: '',
        style: {},
        dataset: {},
        classList: makeClassList(initialClasses),
        parentElement: parent,
        children: [],
        set className(val) {
            this._className = String(val || '');
            this.classList = makeClassList(this._className.split(/\s+/).filter(Boolean));
        },
        get className() {
            return this._className || this.classList.toArray().join(' ');
        },
        insertAdjacentElement(position, newEl) {
            if (position === 'beforebegin') {
                newEl._insertedBefore = this.id;
                if (this.parentElement && !this.parentElement.children.includes(newEl)) {
                    this.parentElement.children.push(newEl);
                }
            }
            return newEl;
        },
        remove() {
            this._removed = true;
            if (this.id) registry.delete(this.id);
        },
        querySelector() {
            return null;
        },
        setAttribute(name, value) {
            this[`attr:${name}`] = String(value);
        },
        getAttribute(name) {
            return this[`attr:${name}`] ?? null;
        }
    };
    return el;
}

const registry = new Map();

function resetDomRegistry() {
    registry.clear();
    const ids = [
        'macro-data-status',
        'macro-availability-banner',
        'macro-availability-title',
        'macro-availability-message',
        'macro-retry-btn',
        'global-loader',
        'loading-text',
        'progress-bar',
        'progress-container',
        'macro-dashboard-content',
        'kpi-risk-val', 'kpi-risk-badge', 'barometer-fill', 'kpi-risk-freshness',
        'kpi-sahm-val', 'kpi-sahm-stat', 'kpi-sahm-freshness',
        'kpi-spread-val', 'kpi-spread-freshness',
        'kpi-fed-val', 'kpi-fed-stat', 'kpi-fed-freshness',
        'kpi-dxy-val', 'kpi-dxy-stat', 'kpi-dxy-freshness',
        'ai-executive', 'ai-executive-freshness',
        'ai-jobs', 'ai-jobs-freshness',
        'ai-inflation', 'ai-inflation-freshness',
        'ai-gdp', 'ai-gdp-freshness',
        'ai-fx', 'ai-fx-freshness',
        'ai-commodities', 'ai-commodities-freshness',
        'timeline-past', 'timeline-future', 'calendar-freshness', 'calendar-unavailable-note',
        'macro-intelligence-freshness', 'regime-freshness', 'momentum-freshness',
        'regime-label', 'regime-dot', 'regime-growth-score', 'regime-inflation-score',
        'regime-growth-state', 'regime-inflation-state', 'regime-coverage', 'regime-components',
        'pillar-jobs-freshness', 'pillar-rates-freshness', 'pillar-gdp-freshness',
        'pillar-fx-freshness', 'pillar-commodities-freshness',
        'cross-asset-pulse-freshness', 'cross-asset-pulse-grid',
        'unemp-freshness',
        'chart-unemp', 'chart-wages', 'chart-jolts', 'chart-nfp',
        'chart-cb-rates', 'chart-spreads', 'chart-inflation', 'chart-real-yields',
        'chart-term-structure', 'chart-yield-spread',
        'chart-gdp', 'chart-indpro', 'chart-retail', 'chart-sentiment',
        'chart-dxy', 'chart-gbp', 'chart-eur', 'chart-jpy',
        'chart-oil', 'chart-gold', 'chart-credit'
    ];
    for (const id of ids) {
        const initClasses = (id === 'macro-data-status' || id === 'macro-availability-banner' || id === 'calendar-unavailable-note')
            ? ['hidden']
            : [];
        registry.set(id, makeFakeElement(id, initClasses));
    }
}

function loadSethiMacroVm(fixedNowMs) {
    const html = fs.readFileSync(HTML_PATH, 'utf8');
    const scriptMatches = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)];
    let inlineCount = 0;
    let mainScript = null;
    for (const match of scriptMatches) {
        if (/\bsrc\s*=/.test(match[1])) continue;
        inlineCount += 1;
        new vm.Script(match[2], { filename: `sethimacro.html#inline-${inlineCount}` });
        if (match[2].includes('function classifyMacroFreshness')) {
            mainScript = match[2];
        }
    }
    assert.ok(inlineCount >= 1, 'Expected at least 1 inline script in sethimacro.html');
    assert.ok(mainScript, 'Expected SW-08 freshness helpers inside main inline script');

    // Strip auto-execution tail so tests control calls deterministically
    const autoInitMarker = '        initialiseMacro();';
    const cutIdx = mainScript.indexOf(autoInitMarker);
    assert.ok(cutIdx > 0, 'Expected initialiseMacro() call in sethimacro.html');
    const testableScript = mainScript.slice(0, cutIdx);

    resetDomRegistry();
    const plotlyCalls = [];
    const plotlyPurges = [];

    const RealDate = Date;
    class MockDate extends RealDate {
        constructor(...args) {
            if (args.length === 0) super(fixedNowMs);
            else super(...args);
        }
        static now() { return fixedNowMs; }
    }

    const storage = new Map();
    const sandbox = {
        Date: MockDate,
        Number,
        String,
        Boolean,
        Array,
        Object,
        Math,
        Intl,
        Map,
        Set,
        JSON,
        URLSearchParams,
        AbortController,
        Promise,
        console,
        crypto: { randomUUID: () => '00000000-0000-4000-8000-000000000000' },
        localStorage: {
            getItem: (k) => storage.get(k) ?? null,
            setItem: (k, v) => storage.set(k, String(v))
        },
        setTimeout: () => 1,
        clearTimeout: () => {},
        setInterval: () => 1,
        clearInterval: () => {},
        fetch: () => Promise.reject(new Error('Network disabled in offline Node VM test')),
        window: {},
        Plotly: {
            newPlot(id, traces, layout, config) {
                plotlyCalls.push({ id, traces, layout, config });
            },
            purge(el) {
                plotlyPurges.push(el?.id || null);
            }
        },
        document: {
            getElementById(id) {
                return registry.get(id) || null;
            },
            createElement(tag) {
                const node = makeFakeElement('');
                node.tagName = tag.toUpperCase();
                let _id = '';
                Object.defineProperty(node, 'id', {
                    get() { return _id; },
                    set(v) {
                        _id = v;
                        if (v) registry.set(v, node);
                    }
                });
                return node;
            }
        }
    };
    sandbox.window = sandbox;

    vm.runInNewContext(
        testableScript +
        '\n;this.__api = { parseValidMacroTimestamp, formatMacroTimestamp, formatMacroAge, hasUsableDatasetData, extractMacroPayloadMeta, classifyMacroFreshness, summarizeMacroFreshness, getDatasetFreshness, deriveMacroRegime, renderMacroRegime, renderCrossAssetPulse, renderChartMetricStrips, renderMacroData, renderMacroAI };',
        sandbox
    );

    return { api: sandbox.__api, registry, plotlyCalls, plotlyPurges, sandbox };
}

function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
}

function run() {
    const fixtures = JSON.parse(fs.readFileSync(FIXTURES_PATH, 'utf8'));
    const NOW = fixtures.reference_now_ms;
    const { api, registry, plotlyCalls } = loadSethiMacroVm(NOW);

    // 1. Timestamp parsing & formatting guards
    assert.equal(api.parseValidMacroTimestamp('', NOW), null);
    assert.equal(api.parseValidMacroTimestamp(null, NOW), null);
    assert.equal(api.parseValidMacroTimestamp(1234567890, NOW), null);
    assert.equal(api.parseValidMacroTimestamp('0', NOW), null);
    assert.equal(api.parseValidMacroTimestamp('not-a-timestamp', NOW), null);
    assert.equal(api.parseValidMacroTimestamp(fixtures.timestamps.invalid_calendar_iso, NOW), null);
    assert.equal(api.parseValidMacroTimestamp('1970-01-01T00:00:00Z', NOW), null);
    assert.equal(api.parseValidMacroTimestamp(fixtures.timestamps.future_iso, NOW), null);

    // Small clock skew (<= 5 min ahead) clamps cleanly to "just now"
    const slightSkew = new Date(NOW + 120 * 1000).toISOString();
    assert.ok(api.parseValidMacroTimestamp(slightSkew, NOW));
    assert.equal(api.formatMacroAge(slightSkew, NOW), 'just now');

    const freshTs = fixtures.timestamps.fresh_live_iso;
    assert.equal(api.formatMacroTimestamp(freshTs, NOW), '17 Dec 2026, 07:55 UTC');
    assert.equal(api.formatMacroAge(freshTs, NOW), '5m ago');

    // 2. Classification: fresh, stale (age, TTL, explicit flag), cached, unknown (never claims fresh), unavailable
    const freshMeta = api.extractMacroPayloadMeta({ ...fixtures.datasets.jobs, generated_at: freshTs }, null, { sourceType: 'live', available: true }, NOW);
    const freshClass = api.classifyMacroFreshness(freshMeta, NOW);
    assert.equal(freshClass.state, 'fresh');
    assert.match(freshClass.detail, /^Fresh · 17 Dec 2026, 07:55 UTC \(5m ago\)$/);

    const staleByAgeMeta = api.extractMacroPayloadMeta({ ...fixtures.datasets.jobs, generated_at: fixtures.timestamps.stale_iso }, null, { sourceType: 'live', available: true }, NOW);
    const staleByAgeClass = api.classifyMacroFreshness(staleByAgeMeta, NOW);
    assert.equal(staleByAgeClass.state, 'stale');
    assert.match(staleByAgeClass.detail, /^Stale · 14 Dec 2026, 08:00 UTC \(3d ago\)$/);

    // TTL exceeded even under 24h (e.g. 20m old with 600s TTL)
    const staleByTtlMeta = api.extractMacroPayloadMeta(
        { ...fixtures.datasets.jobs, generated_at: '2026-12-17T07:40:00Z', ttl_seconds: 600 },
        null,
        { sourceType: 'live', available: true },
        NOW
    );
    assert.equal(api.classifyMacroFreshness(staleByTtlMeta, NOW).state, 'stale');

    // Explicit stale flag without timestamp -> Stale · time unknown (never Fresh)
    const staleNoTs = api.classifyMacroFreshness(
        api.extractMacroPayloadMeta({ ...fixtures.datasets.jobs, stale: true }, null, { sourceType: 'live', available: true }, NOW),
        NOW
    );
    assert.equal(staleNoTs.state, 'stale');
    assert.equal(staleNoTs.detail, 'Stale · time unknown');

    // Cached snapshot within TTL -> Cached (never Fresh)
    const cachedSnap = api.classifyMacroFreshness(
        api.extractMacroPayloadMeta(
            fixtures.datasets.rates,
            { generated_at: fixtures.timestamps.cached_within_ttl_iso, ttl_seconds: 3600 },
            { sourceType: 'snapshot', explicitCached: true, available: true },
            NOW
        ),
        NOW
    );
    assert.equal(cachedSnap.state, 'cached');
    assert.match(cachedSnap.detail, /^Cached · 17 Dec 2026, 07:35 UTC \(25m ago\)$/);

    // Timeless HTTP 200 payload (has observation dates like 2026-11-01, but NO payload timestamp) -> Unknown (never Fresh)
    const unknownLive = api.classifyMacroFreshness(
        api.extractMacroPayloadMeta(fixtures.datasets.gdp, null, { sourceType: 'live', available: true }, NOW),
        NOW
    );
    assert.equal(unknownLive.state, 'unknown');
    assert.equal(unknownLive.detail, 'Freshness unknown');

    // Invalid indicator timestamp MUST NOT inherit parent's fresh timestamp
    const badIndicator = api.extractMacroPayloadMeta(
        { ...fixtures.datasets.sig, generated_at: freshTs },
        null,
        { sourceType: 'live', available: true, indicator: { value: 0.23, updated_at: '2026-02-30T00:00:00Z' } },
        NOW
    );
    assert.equal(api.classifyMacroFreshness(badIndicator, NOW).state, 'unknown');

    // Empty payloads must not count as usable
    assert.equal(api.hasUsableDatasetData('jobs', {}), false);
    assert.equal(api.hasUsableDatasetData('jobs', { US_Unemp: [], US_Wages: [] }), false);
    assert.equal(api.hasUsableDatasetData('sig', { Sahm_Rule: { value: 'N/A' } }), false);
    assert.equal(api.hasUsableDatasetData('cal', { past: [], future: [] }), false);

    // 3. Summarize mixed & homogeneous states
    const mixedSum = api.summarizeMacroFreshness([freshClass, staleByAgeClass, unknownLive, cachedSnap], NOW);
    assert.equal(mixedSum.state, 'mixed');
    assert.match(mixedSum.detail, /1 fresh, 1 cached, 1 stale, 1 unknown/);
    assert.equal(mixedSum.iso, '2026-12-14T08:00:00.000Z');

    const nestedMixedSum = api.summarizeMacroFreshness([mixedSum, freshClass], NOW);
    assert.equal(nestedMixedSum.state, 'mixed');
    assert.match(nestedMixedSum.detail, /1 fresh, 1 mixed/);

    // 4. Full renderMacroData + unit preservation on FRESH fixture
    {
        resetDomRegistry();
        plotlyCalls.length = 0;
        const freshData = deepClone(fixtures.datasets);
        const freshMetaMap = {};
        for (const key of ['jobs', 'rates', 'gdp', 'fx', 'sig', 'yieldCurveData', 'commData', 'cal']) {
            freshMetaMap[key] = api.extractMacroPayloadMeta(
                { ...freshData[key], generated_at: freshTs },
                null,
                { sourceType: 'live', available: true, updating: false },
                NOW
            );
        }
        api.renderMacroData(freshData, 'live', null, freshMetaMap, NOW);
        api.renderMacroAI({ ...freshData.macro_ai, generated_at: freshTs }, null, NOW);

        // Status & banner
        assert.equal(registry.get('macro-data-status').dataset.freshnessState, 'fresh');
        assert.match(registry.get('macro-data-status').innerHTML, /Fresh · .*17 Dec 2026, 07:55 UTC.*5m ago/);
        assert.equal(registry.get('macro-availability-banner').hidden, true);

        // KPI values & units preserved
        assert.equal(registry.get('kpi-risk-val').innerText, 38);
        assert.equal(registry.get('kpi-sahm-val').innerText, '0.23%');
        assert.equal(registry.get('kpi-spread-val').innerText, '0.35%');
        assert.equal(registry.get('kpi-fed-val').innerText, '4.25%');
        assert.equal(registry.get('kpi-dxy-val').innerText, 124.6);

        // KPI freshness badges
        for (const id of ['kpi-risk-freshness', 'kpi-sahm-freshness', 'kpi-spread-freshness', 'kpi-fed-freshness', 'kpi-dxy-freshness']) {
            assert.equal(registry.get(id).dataset.freshnessState, 'fresh', `${id} must be fresh`);
            assert.match(registry.get(id).innerHTML, /17 Dec 2026, 07:55 UTC/);
        }

        // AI badges
        for (const id of ['ai-executive-freshness', 'ai-jobs-freshness', 'ai-inflation-freshness', 'ai-gdp-freshness', 'ai-fx-freshness', 'ai-commodities-freshness']) {
            assert.equal(registry.get(id).dataset.freshnessState, 'fresh', `${id} must be fresh`);
        }

        // Metric strips preserve exact existing units
        assert.match(registry.get('chart-unemp-metric-strip').innerHTML, /4\.1%/);
        assert.match(registry.get('chart-unemp-metric-strip').innerHTML, /pp · 3M/);
        assert.match(registry.get('chart-wages-metric-strip').innerHTML, /4\.05%/);
        assert.match(registry.get('chart-wages-metric-strip').innerHTML, /\+0\.15pp · 3M/);
        assert.match(registry.get('chart-jolts-metric-strip').innerHTML, /7\.52m/); // 7520 / 1000 -> m
        assert.match(registry.get('chart-nfp-metric-strip').innerHTML, /185k/);
        assert.match(registry.get('chart-cb-rates-metric-strip').innerHTML, /4\.25%/);
        assert.match(registry.get('chart-spreads-metric-strip').innerHTML, /\+10bp · 1M/);
        assert.match(registry.get('chart-inflation-metric-strip').innerHTML, /2\.60%/);
        assert.match(registry.get('chart-real-yields-metric-strip').innerHTML, /\+6bp · 1M/);
        assert.match(registry.get('chart-yield-spread-metric-strip').innerHTML, /\+40bp · 3M/);
        assert.match(registry.get('chart-term-structure-metric-strip').innerHTML, /3\.85%/);
        assert.match(registry.get('chart-gdp-metric-strip').innerHTML, /2\.45%/);
        assert.match(registry.get('chart-gdp-metric-strip').innerHTML, /pp · 1Q/);
        assert.match(registry.get('chart-indpro-metric-strip').innerHTML, /1\.15%/);
        assert.match(registry.get('chart-retail-metric-strip').innerHTML, /3\.40%/);
        assert.match(registry.get('chart-sentiment-metric-strip').innerHTML, /71\.8/);
        assert.match(registry.get('chart-dxy-metric-strip').innerHTML, /124\.6/);
        assert.match(registry.get('chart-gbp-metric-strip').innerHTML, /1\.285/);
        assert.match(registry.get('chart-eur-metric-strip').innerHTML, /1\.072/);
        assert.match(registry.get('chart-jpy-metric-strip').innerHTML, /151\.45/);
        assert.match(registry.get('chart-oil-metric-strip').innerHTML, /\$71\.4/);
        assert.match(registry.get('chart-gold-metric-strip').innerHTML, /\$2645/);
        assert.match(registry.get('chart-credit-metric-strip').innerHTML, /3\.18%/);
        assert.match(registry.get('chart-credit-metric-strip').innerHTML, /-12bp · 1M/);

        // Cross-Asset Pulse preserves units + UTC month ("Nov 2026", not shifted to Oct!) + freshness
        const pulseHtml = registry.get('cross-asset-pulse-grid').innerHTML;
        assert.match(pulseHtml, /Nov 2026/);
        assert.match(pulseHtml, /\$2645/);
        assert.match(pulseHtml, /\$71\.4/);
        assert.match(pulseHtml, /-12bp/);
        assert.match(pulseHtml, /Fresh · .*5m ago/);

        // Unemployment aligned observation note preserves UTC months (US: Nov 2026 · UK: Oct 2026 · Germany: Nov 2026)
        assert.match(registry.get('unemp-freshness').innerText, /Aligned comparison window: Jun 2026–Oct 2026/);
        assert.match(registry.get('unemp-freshness').innerText, /US: Nov 2026 · UK: Oct 2026 · Germany: Nov 2026/);

        // All 21 charts plotted
        assert.equal(plotlyCalls.length, 21);
    }

    // 5. Timeless unknown fixture MUST NOT claim fresh or live anywhere
    {
        resetDomRegistry();
        const unknownData = deepClone(fixtures.datasets);
        const unknownMetaMap = {};
        for (const key of ['jobs', 'rates', 'gdp', 'fx', 'sig', 'yieldCurveData', 'commData', 'cal']) {
            unknownMetaMap[key] = api.extractMacroPayloadMeta(unknownData[key], null, { sourceType: 'live', available: true }, NOW);
        }
        api.renderMacroData(unknownData, 'live', null, unknownMetaMap, NOW);
        api.renderMacroAI(unknownData.macro_ai, null, NOW);

        assert.equal(registry.get('macro-data-status').dataset.freshnessState, 'unknown');
        assert.match(registry.get('macro-data-status').innerHTML, /Freshness unknown/);
        assert.doesNotMatch(registry.get('macro-data-status').innerHTML, /Fresh ·|Live/i);
        assert.equal(registry.get('kpi-sahm-freshness').dataset.freshnessState, 'unknown');
        assert.equal(registry.get('ai-executive-freshness').dataset.freshnessState, 'unknown');
        assert.equal(registry.get('pillar-jobs-freshness').dataset.freshnessState, 'unknown');
    }

    // 6. Mixed fixture: fresh + cached + stale + unknown + unavailable (plus per-indicator split)
    {
        resetDomRegistry();
        const mixedData = deepClone(fixtures.datasets);
        delete mixedData.cal; // cal unavailable
        mixedData.jobs.US_Wages = []; // single series unavailable inside jobs
        mixedData.sig.Sahm_Rule.updated_at = fixtures.timestamps.stale_iso; // stale KPI inside fresh sig
        mixedData.sig.Taylor_Rule = { actual_rate: 'N/A', policy_bias: 'Unavailable' }; // unavailable KPI

        const mixedMetaMap = {
            jobs: api.extractMacroPayloadMeta({ ...mixedData.jobs, generated_at: freshTs }, null, { sourceType: 'live', available: true }, NOW),
            fx: api.extractMacroPayloadMeta({ ...mixedData.fx, generated_at: freshTs }, null, { sourceType: 'live', available: true }, NOW),
            sig: api.extractMacroPayloadMeta({ ...mixedData.sig, generated_at: freshTs }, null, { sourceType: 'live', available: true }, NOW),
            rates: api.extractMacroPayloadMeta(mixedData.rates, { generated_at: fixtures.timestamps.stale_iso, ttl_seconds: 3600 }, { sourceType: 'snapshot', explicitCached: true, available: true }, NOW),
            commData: api.extractMacroPayloadMeta({ ...mixedData.commData, generated_at: fixtures.timestamps.stale_iso }, null, { sourceType: 'live', available: true }, NOW),
            yieldCurveData: api.extractMacroPayloadMeta(mixedData.yieldCurveData, { generated_at: fixtures.timestamps.cached_within_ttl_iso, ttl_seconds: 3600 }, { sourceType: 'snapshot', explicitCached: true, available: true }, NOW),
            gdp: api.extractMacroPayloadMeta(mixedData.gdp, null, { sourceType: 'live', available: true }, NOW),
            cal: { available: false, updating: false, loading: false }
        };

        api.renderMacroData(mixedData, 'live', null, mixedMetaMap, NOW);

        assert.equal(registry.get('macro-data-status').dataset.freshnessState, 'mixed');
        assert.match(registry.get('macro-data-status').innerHTML, /Mixed freshness/);
        assert.equal(registry.get('kpi-sahm-freshness').dataset.freshnessState, 'stale');
        assert.equal(registry.get('kpi-fed-freshness').dataset.freshnessState, 'unavailable');
        assert.equal(registry.get('kpi-fed-val').innerText, '--');
        assert.equal(registry.get('kpi-spread-freshness').dataset.freshnessState, 'fresh');
        assert.equal(registry.get('chart-wages-freshness').dataset.freshnessState, 'unavailable');
        assert.match(registry.get('chart-wages').innerHTML, /US wage growth data unavailable/);
        assert.equal(registry.get('chart-unemp-freshness').dataset.freshnessState, 'fresh');
        assert.equal(registry.get('pillar-jobs-freshness').dataset.freshnessState, 'mixed');
        assert.equal(registry.get('pillar-rates-freshness').dataset.freshnessState, 'mixed');
        assert.equal(registry.get('chart-cb-rates-freshness').dataset.freshnessState, 'stale');
        assert.equal(registry.get('chart-term-structure-freshness').dataset.freshnessState, 'cached');
        assert.equal(registry.get('pillar-gdp-freshness').dataset.freshnessState, 'unknown');
        assert.equal(registry.get('cross-asset-pulse-freshness').dataset.freshnessState, 'mixed');
        assert.equal(registry.get('macro-intelligence-freshness').dataset.freshnessState, 'mixed');
        assert.equal(registry.get('calendar-freshness').dataset.freshnessState, 'unavailable');
        assert.equal(registry.get('calendar-unavailable-note').hidden, false);
        assert.equal(registry.get('macro-availability-banner').hidden, false);
    }

    // 7. Totally unavailable fixture
    {
        resetDomRegistry();
        const unavailableMetaMap = {};
        for (const key of ['jobs', 'rates', 'gdp', 'fx', 'sig', 'yieldCurveData', 'commData', 'cal']) {
            unavailableMetaMap[key] = { available: false, updating: false, loading: false };
        }
        api.renderMacroData({}, 'partial', null, unavailableMetaMap, NOW);

        assert.equal(registry.get('macro-data-status').dataset.freshnessState, 'unavailable');
        assert.equal(registry.get('macro-availability-banner').hidden, false);
        assert.equal(registry.get('kpi-risk-val').innerText, '--');
        assert.equal(registry.get('kpi-risk-freshness').dataset.freshnessState, 'unavailable');
        assert.equal(registry.get('regime-label').innerText, 'Data unavailable');
        assert.match(registry.get('regime-components').innerHTML, /unavailable/i);
        assert.match(registry.get('cross-asset-pulse-grid').innerHTML, /unavailable/i);
        assert.match(registry.get('chart-oil').innerHTML, /unavailable/i);
    }

    console.log('SW-08 Node SethiMacro freshness & unit preservation checks passed.');
}

run();
