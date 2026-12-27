// SethiStock UI stability layer — ticker-transition guards, compact Driver charts,
// loading affordances and a tiny repeat-analysis memory cache.
(() => {
    'use strict';

    const STOCK_CACHE_TTL_MS = 2 * 60 * 1000;
    const DRIVER_CHART_HEIGHT = 180;
    const DRIVER_SUPPORTED = new Set(['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'NVDA', 'TSLA', 'NFLX', 'JPM', 'V']);
    const stockResponseCache = new Map();
    let expectedTicker = '';
    let latestAnalysisSequence = 0;

    const normaliseTicker = value => String(value || '').trim().toUpperCase();
    const canonicalDriverTicker = value => {
        const ticker = normaliseTicker(value);
        return ticker === 'GOOG' ? 'GOOGL' : ticker;
    };

    function ensureStyles() {
        if (document.getElementById('sethistock-stability-styles')) return;
        const style = document.createElement('style');
        style.id = 'sethistock-stability-styles';
        style.textContent = `
            .sethi-inline-spinner {
                display:inline-block;
                width:12px;
                height:12px;
                border:2px solid currentColor;
                border-right-color:transparent;
                border-radius:9999px;
                animation:sethi-spin .7s linear infinite;
                flex:0 0 auto;
            }
            @keyframes sethi-spin { to { transform:rotate(360deg); } }
            #driver-chart-grid .driver-card { overflow:hidden !important; }
            #driver-chart-grid [id^="driver-chart-"] {
                height:${DRIVER_CHART_HEIGHT}px !important;
                min-height:${DRIVER_CHART_HEIGHT}px !important;
                max-height:${DRIVER_CHART_HEIGHT}px !important;
                overflow:hidden !important;
            }
            #driver-chart-grid [id^="driver-chart-"] .js-plotly-plot,
            #driver-chart-grid [id^="driver-chart-"] .plot-container,
            #driver-chart-grid [id^="driver-chart-"] .svg-container {
                height:${DRIVER_CHART_HEIGHT}px !important;
                max-height:${DRIVER_CHART_HEIGHT}px !important;
            }
            @media (prefers-reduced-motion: reduce) {
                .sethi-inline-spinner { animation:none; }
            }
        `;
        document.head.appendChild(style);
    }

    function decorateFinancialHistoryStatus() {
        const status = document.getElementById('financial-history-status');
        if (!status) return false;

        const update = () => {
            const text = status.textContent.trim();
            const loading = /^Loading\b/i.test(text);
            if (loading) {
                if (!status.querySelector('.sethi-inline-spinner')) {
                    status.innerHTML = `<span class="sethi-inline-spinner" aria-hidden="true"></span><span>${escapeHtml(text)}</span>`;
                }
                status.style.display = 'flex';
                status.style.alignItems = 'center';
                status.style.justifyContent = 'flex-end';
                status.style.gap = '7px';
            } else {
                status.style.display = '';
                status.style.alignItems = '';
                status.style.justifyContent = '';
                status.style.gap = '';
            }
        };

        const observer = new MutationObserver(update);
        observer.observe(status, { childList: true, characterData: true, subtree: true });
        update();
        return true;
    }

    function escapeHtml(value) {
        return String(value ?? '')
            .replaceAll('&', '&amp;')
            .replaceAll('<', '&lt;')
            .replaceAll('>', '&gt;')
            .replaceAll('"', '&quot;')
            .replaceAll("'", '&#039;');
    }

    function purgeDriverPlots(root) {
        if (!root || typeof Plotly === 'undefined' || typeof Plotly.purge !== 'function') return;
        root.querySelectorAll('[id^="driver-chart-"]').forEach(chart => {
            try { Plotly.purge(chart); } catch (_) {}
        });
    }

    function resetDriverSurface(ticker) {
        const section = document.getElementById('company-drivers');
        if (!section || section.is_null_shield || !section.dataset) return;
        const symbol = normaliseTicker(ticker);
        section.dataset.expectedTicker = canonicalDriverTicker(symbol);

        const grid = document.getElementById('driver-chart-grid');
        purgeDriverPlots(grid);
        if (grid) {
            grid.innerHTML = '';
            grid.classList.add('hidden');
        }
        document.getElementById('driver-summary')?.classList.add('hidden');
        const unavailable = document.getElementById('driver-unavailable');
        if (unavailable) {
            unavailable.innerHTML = '';
            unavailable.classList.add('hidden');
        }

        const theme = document.getElementById('driver-theme');
        if (theme) theme.textContent = 'Company-specific operating KPIs from verified SEC filing histories.';

        const empty = document.getElementById('driver-empty');
        if (empty) {
            empty.classList.remove('hidden');
            empty.innerHTML = `
                <div class="flex items-center justify-center gap-2 text-blue-600">
                    <span class="sethi-inline-spinner" aria-hidden="true"></span>
                    <p class="text-sm font-bold">Waiting for ${escapeHtml(symbol || 'stock')} analysis…</p>
                </div>
                <p class="text-xs text-gray-400 mt-2">Cached Driver cards will synchronise automatically after this ticker finishes loading.</p>`;
        }

        const status = document.getElementById('driver-status');
        if (status) {
            status.textContent = `Waiting for ${symbol || 'stock'} analysis…`;
            status.className = 'text-[11px] font-bold uppercase tracking-widest text-blue-600';
        }
    }

    function currentStateTicker() {
        const fromState = typeof state === 'object' ? normaliseTicker(state?.ticker) : '';
        const fromDisplay = normaliseTicker(document.getElementById('display-ticker')?.textContent);
        return fromState || fromDisplay;
    }

    function analysisReady() {
        const button = document.getElementById('search-btn');
        const dashboard = document.getElementById('dashboard');
        return Boolean(currentStateTicker()) && !button?.disabled && dashboard?.classList.contains('opacity-100');
    }


    function bindTickerTransitionGuard() {
        if (window.__sethiStockDriverLifecycleGuardBound) return;
        window.__sethiStockDriverLifecycleGuardBound = true;

        window.addEventListener('sethistock:analysis-start', event => {
            const sequence = Number(event?.detail?.sequence || 0);
            if (sequence) latestAnalysisSequence = sequence;
            const requested = normaliseTicker(event?.detail?.ticker);
            if (!requested) return;
            expectedTicker = requested;
            resetDriverSurface(requested);
        });

        window.addEventListener('sethistock:analysis-ready', event => {
            const sequence = Number(event?.detail?.sequence || 0);
            if (sequence && latestAnalysisSequence && sequence !== latestAnalysisSequence) return;
            if (sequence) latestAnalysisSequence = sequence;
            const resolved = normaliseTicker(event?.detail?.ticker);
            if (resolved) expectedTicker = resolved;
        });

        document.addEventListener('click', event => {
            const link = event.target.closest?.('a[href="#company-drivers"]');
            if (!link) return;
            setTimeout(() => {
                const ticker = currentStateTicker();
                const driverTicker = canonicalDriverTicker(ticker);
                const drivers = window.SethiStockCompanyDrivers;
                const statusText = document.getElementById('driver-status')?.textContent || '';
                if (ticker && DRIVER_SUPPORTED.has(driverTicker) && drivers && (drivers.ticker !== driverTicker || /waiting|temporarily unavailable/i.test(statusText))) {
                    resetDriverSurface(ticker);
                    drivers.load(driverTicker).catch(() => null);
                }
            }, 0);
        });

        // If an old async Driver request tries to repaint while a new stock is loading,
        // keep the stale surface hidden until the Driver module adopts the resolved ticker.
        const guard = setInterval(() => {
            if (!expectedTicker) return;
            const drivers = window.SethiStockCompanyDrivers;
            const section = document.getElementById('company-drivers');
            if (!drivers || !section) return;

            const guardTicker = analysisReady() ? currentStateTicker() : expectedTicker;
            const expectedDriverTicker = canonicalDriverTicker(guardTicker);
            if (DRIVER_SUPPORTED.has(expectedDriverTicker) && drivers.ticker && drivers.ticker !== expectedDriverTicker) {
                const grid = document.getElementById('driver-chart-grid');
                if (grid && !grid.classList.contains('hidden')) resetDriverSurface(guardTicker);
            }
            if (analysisReady() && drivers.ticker === canonicalDriverTicker(currentStateTicker())) {
                expectedTicker = '';
            }
        }, 300);
        window.addEventListener('pagehide', () => clearInterval(guard), { once: true });
    }

    function installDriverPlotGuard() {
        if (window.__sethiDriverPlotGuardInstalled) return;
        let attempts = 0;
        const tryInstall = () => {
            if (!window.Plotly?.react) {
                attempts += 1;
                if (attempts < 100) setTimeout(tryInstall, 100);
                return;
            }
            if (window.__sethiDriverPlotGuardInstalled) return;
            window.__sethiDriverPlotGuardInstalled = true;
            const nativeReact = window.Plotly.react.bind(window.Plotly);
            window.Plotly.react = (target, data, layout = {}, config = {}) => {
                const element = typeof target === 'string' ? document.getElementById(target) : target;
                if (!element?.id?.startsWith('driver-chart-')) return nativeReact(target, data, layout, config);

                const compactLayout = {
                    ...layout,
                    height: DRIVER_CHART_HEIGHT,
                    width: undefined,
                    autosize: true,
                    margin: { t: 8, r: 8, b: 34, l: 46 },
                    xaxis: {
                        ...(layout.xaxis || {}),
                        nticks: 6,
                        automargin: true,
                        tickfont: { ...((layout.xaxis || {}).tickfont || {}), size: 9 }
                    },
                    yaxis: {
                        ...(layout.yaxis || {}),
                        automargin: true,
                        tickfont: { ...((layout.yaxis || {}).tickfont || {}), size: 9 }
                    }
                };
                return nativeReact(element, data, compactLayout, config).then(result => {
                    try { window.Plotly.Plots?.resize(element); } catch (_) {}
                    return result;
                });
            };
        };
        tryInstall();
    }

    function clearResponseCache(ticker = '') {
        const symbol = normaliseTicker(ticker);
        if (!symbol) {
            stockResponseCache.clear();
            return;
        }
        const escaped = encodeURIComponent(symbol).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const pattern = new RegExp(`/api/stock/${escaped}(?:\\?|$)`, 'i');
        for (const key of stockResponseCache.keys()) {
            if (pattern.test(key)) stockResponseCache.delete(key);
        }
    }

    window.SethiStockClearResponseCache = clearResponseCache;

    const QUOTE_TIMESTAMP_MAX_FUTURE_SKEW_MS = 5 * 60 * 1000;
    const QUOTE_MAX_LIVE_AGE_MS = 15 * 60 * 1000;
    const QUOTE_MAX_LAST_CLOSE_AGE_MS = 5 * 24 * 60 * 60 * 1000;
    const QUOTE_MAX_UNFLAGGED_AGE_MS = QUOTE_MAX_LAST_CLOSE_AGE_MS;
    const ISO_TIMESTAMP_RE = /^(\d{4})-(\d{2})-(\d{2})(?:[T\s](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d+))?)?(?:Z|([+-])(\d{2}):?(\d{2}))?)?$/i;
    const LIVE_SOURCE_VALUES = new Set(['live', 'realtime', 'real-time', 'real_time']);
    const LAST_CLOSE_SOURCE_VALUES = new Set(['close', 'last_close', 'last-close', 'previous_close', 'previous-close', 'eod']);
    const MARKET_SHUT_STATUS_VALUES = new Set(['closed', 'holiday', 'weekend', 'after_hours', 'after-hours', 'pre_market', 'pre-market', 'market_closed']);
    const NON_LIVE_SOURCE_VALUES = new Set(['cache', 'cached', 'snapshot', 'stale', 'fallback', 'delayed', 'historical', 'offline', 'static', ...LAST_CLOSE_SOURCE_VALUES]);

    function isTruthyFlag(value) {
        return value === true || value === 1 || (typeof value === 'string' && value.trim().toLowerCase() === 'true');
    }

    function hasProvidedTimestamp(value) {
        return value !== null && value !== undefined && !(typeof value === 'string' && value.trim() === '');
    }

    function isValidTimestampValue(value) {
        if (typeof value !== 'string') return false;
        const trimmed = value.trim();
        if (!trimmed || /^\d+(?:\.\d+)?$/.test(trimmed)) return false;
        const isoMatch = ISO_TIMESTAMP_RE.exec(trimmed);
        if (isoMatch) {
            const year = Number(isoMatch[1]);
            const month = Number(isoMatch[2]);
            const day = Number(isoMatch[3]);
            if (month < 1 || month > 12 || day < 1 || day > 31) return false;
            const calCheck = new Date(Date.UTC(year, month - 1, day));
            if (
                calCheck.getUTCFullYear() !== year ||
                calCheck.getUTCMonth() !== month - 1 ||
                calCheck.getUTCDate() !== day
            ) {
                return false;
            }
            if (isoMatch[4] !== undefined) {
                const hour = Number(isoMatch[4]);
                const minute = Number(isoMatch[5]);
                const second = isoMatch[6] !== undefined ? Number(isoMatch[6]) : 0;
                if (hour > 23 || minute > 59 || second > 59) return false;
            }
            if (isoMatch[8] !== undefined) {
                const offsetHour = Number(isoMatch[9]);
                const offsetMinute = Number(isoMatch[10]);
                if (offsetHour > 23 || offsetMinute > 59) return false;
            }
        }
        return Number.isFinite(Date.parse(trimmed));
    }

    function isCachedOrStalePayload(parsed, nowMs = Date.now()) {
        if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return true;
        const meta = parsed._meta && typeof parsed._meta === 'object' ? parsed._meta : {};
        const sources = [
            String(meta.source || '').trim().toLowerCase(),
            String(parsed.source || '').trim().toLowerCase()
        ].filter(Boolean);
        const marketStatuses = [
            String(meta.market_status || '').trim().toLowerCase(),
            String(meta.market_state || '').trim().toLowerCase(),
            String(parsed.market_status || '').trim().toLowerCase(),
            String(parsed.market_state || '').trim().toLowerCase()
        ].filter(Boolean);
        if (
            isTruthyFlag(parsed.cached) ||
            isTruthyFlag(parsed.is_cached) ||
            isTruthyFlag(parsed.served_from_cache) ||
            isTruthyFlag(parsed.client_cache) ||
            isTruthyFlag(parsed.stale) ||
            isTruthyFlag(parsed.is_stale) ||
            isTruthyFlag(parsed.delayed) ||
            isTruthyFlag(parsed.is_delayed) ||
            isTruthyFlag(parsed.is_fallback) ||
            isTruthyFlag(parsed.fallback) ||
            isTruthyFlag(meta.served_from_cache) ||
            isTruthyFlag(meta.cached) ||
            isTruthyFlag(meta.is_cached) ||
            isTruthyFlag(meta.client_cache) ||
            isTruthyFlag(meta.stale) ||
            isTruthyFlag(meta.is_stale) ||
            isTruthyFlag(meta.delayed) ||
            isTruthyFlag(meta.is_delayed) ||
            isTruthyFlag(meta.is_fallback) ||
            isTruthyFlag(meta.fallback) ||
            parsed.market_open === false ||
            parsed.is_market_open === false ||
            meta.market_open === false ||
            meta.is_market_open === false ||
            hasProvidedTimestamp(parsed.cached_at) ||
            hasProvidedTimestamp(meta.cached_at) ||
            marketStatuses.some(st => MARKET_SHUT_STATUS_VALUES.has(st)) ||
            sources.some(src => NON_LIVE_SOURCE_VALUES.has(src))
        ) {
            return true;
        }
        const candidates = [
            parsed.quote_updated_at,
            meta.quote_updated_at,
            parsed.quote_timestamp,
            meta.quote_timestamp,
            parsed.price_updated_at,
            meta.price_updated_at,
            parsed.as_of,
            meta.as_of,
            parsed.updated_at,
            meta.updated_at,
            parsed.timestamp,
            meta.timestamp
        ];
        let checkedTimestamp = false;
        for (const candidate of candidates) {
            if (!hasProvidedTimestamp(candidate)) continue;
            checkedTimestamp = true;
            if (!isValidTimestampValue(candidate)) return true;
            const ts = Date.parse(candidate.trim());
            if (!Number.isFinite(ts) || !Number.isFinite(nowMs)) return true;
            if (ts > nowMs + QUOTE_TIMESTAMP_MAX_FUTURE_SKEW_MS) return true;
            if ((nowMs - ts) > QUOTE_MAX_LIVE_AGE_MS) return true;
            break;
        }
        if (!checkedTimestamp) return true;
        const hasExplicitLiveSource = sources.some(src => LIVE_SOURCE_VALUES.has(src));
        const hasUnknownSource = sources.some(src => !LIVE_SOURCE_VALUES.has(src) && !NON_LIVE_SOURCE_VALUES.has(src));
        const explicitNotCached = parsed.served_from_cache === false || meta.served_from_cache === false;
        return hasUnknownSource || (!hasExplicitLiveSource && !explicitNotCached);
    }

    function installRepeatAnalysisCache() {
        if (window.__sethiStockRepeatCacheInstalled || typeof window.fetch !== 'function') return;
        window.__sethiStockRepeatCacheInstalled = true;
        const nativeFetch = window.fetch.bind(window);

        window.fetch = async (input, init = {}) => {
            const url = typeof input === 'string' ? input : String(input?.url || '');
            const method = String(init?.method || 'GET').toUpperCase();
            const isStockAnalysis = method === 'GET' && /\/api\/stock\/[A-Z0-9.%5E_-]+(?:\?|$)/i.test(url);
            if (!isStockAnalysis) return nativeFetch(input, init);

            const cached = stockResponseCache.get(url);
            if (init?.cache !== 'no-store' && cached && Date.now() - cached.savedAt < STOCK_CACHE_TTL_MS) {
                const cachedAtIso = new Date(cached.savedAt).toISOString();
                const replayHeaders = {
                    ...cached.headers,
                    'x-sethistock-client-cache': 'hit',
                    'x-sethistock-cached-at': cachedAtIso
                };
                let replayBody = cached.body;
                try {
                    const parsedReplay = JSON.parse(cached.body);
                    if (parsedReplay && typeof parsedReplay === 'object' && !Array.isArray(parsedReplay)) {
                        const existingMeta = parsedReplay._meta && typeof parsedReplay._meta === 'object' ? parsedReplay._meta : {};
                        replayBody = JSON.stringify({
                            ...parsedReplay,
                            is_cached: true,
                            _meta: {
                                ...existingMeta,
                                served_from_cache: true,
                                client_cache: true,
                                source: 'cache',
                                cached_at: cachedAtIso
                            }
                        });
                        delete replayHeaders['content-length'];
                    }
                } catch (_) {}
                return new Response(replayBody, {
                    status: cached.status,
                    statusText: cached.statusText,
                    headers: replayHeaders
                });
            }

            const response = await nativeFetch(input, init);
            if (response.ok) {
                try {
                    const clone = response.clone();
                    const body = await clone.text();
                    let shouldCache = true;
                    try {
                        const parsed = JSON.parse(body);
                        const rawPrice = parsed?.current_price;
                        const validPrice = rawPrice !== null && rawPrice !== undefined && rawPrice !== '' &&
                            typeof rawPrice !== 'boolean' && Number.isFinite(Number(rawPrice)) && Number(rawPrice) > 0;
                        const meta = parsed?._meta && typeof parsed._meta === 'object' ? parsed._meta : {};
                        if (!validPrice || meta.analysis_degraded || isCachedOrStalePayload(parsed)) {
                            shouldCache = false;
                        }
                    } catch (_) {
                        shouldCache = false;
                    }
                    if (shouldCache) {
                        const headers = {};
                        clone.headers.forEach((value, key) => { headers[key] = value; });
                        stockResponseCache.set(url, {
                            body,
                            status: clone.status,
                            statusText: clone.statusText,
                            headers,
                            savedAt: Date.now()
                        });
                        while (stockResponseCache.size > 12) stockResponseCache.delete(stockResponseCache.keys().next().value);
                    }
                } catch (_) {}
            }
            return response;
        };
    }

    function boot() {
        ensureStyles();
        bindTickerTransitionGuard();
        installDriverPlotGuard();
        installRepeatAnalysisCache();

        if (!decorateFinancialHistoryStatus()) {
            let tries = 0;
            const timer = setInterval(() => {
                tries += 1;
                if (decorateFinancialHistoryStatus() || tries >= 80) clearInterval(timer);
            }, 250);
        }
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, { once: true });
    else boot();
})();