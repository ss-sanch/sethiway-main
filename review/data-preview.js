/*
 * SethiWay Preview Data Adapter (SW-74)
 *
 * Preview-only client adapter for public SethiWay tools when served from
 * preview.sethiway.com, Render preview hosts, or local static preview servers.
 *
 * Guarantees:
 * - No proxy rewrites and no loosening of origin or authentication controls.
 * - Preserves real data provenance (live vs cached snapshot vs local saved data)
 *   and real timestamps; never fabricates or disguises mock/stale figures.
 * - Keeps production telemetry and form submissions disabled in preview.
 * - Surfaces clear UK English unavailable/blocked statuses and accessible retry
 *   controls when cross-origin requests fail, time out, or are blocked.
 */
(function (root) {
    'use strict';

    const VERSION = 'sw74-1';
    const FUTURE_SKEW_MS = 5 * 60 * 1000;
    const STALE_AGE_MS = 72 * 60 * 60 * 1000;

    const CROSS_ORIGIN_AUDIT = Object.freeze([
        {
            id: 'sethistock-api-stock',
            origin: 'https://sethistock-api.onrender.com',
            tools: ['stock', 'hub'],
            endpoints: [
                '/api/runtime/status',
                '/api/quote/{ticker}',
                '/api/stock/{ticker}',
                '/api/chart/{ticker}',
                '/api/peers',
                '/api/research/{ticker}',
                '/api/sec/{ticker}/fundamentals/series',
                '/autocomplete'
            ],
            methods: ['GET'],
            credentials: 'omit',
            authControl: 'Public read-only backend endpoints; CORS governed by server origin policy.',
            previewRiskFromPreviewDomain: 'Blocked if Render backend CORS allowlist excludes https://preview.sethiway.com or *.onrender.com; also subject to Render cold starts and 5xx.',
            provenanceRule: 'Must never mark failed/blocked responses as live; preserve Supabase cached snapshot timestamps or show unavailable + retry.'
        },
        {
            id: 'sethistock-api-portfolio',
            origin: 'https://sethistock-api.onrender.com',
            tools: ['portfolio'],
            endpoints: [
                '/api/portfolio/{slug}',
                '/api/portfolio/{slug}/performance',
                '/api/portfolio/{slug}/exposures',
                '/api/portfolio/{slug}/attribution',
                '/api/portfolio/{slug}/fx-analytics',
                '/api/portfolio/{slug}/risk-analytics',
                '/api/portfolio/{slug}/rebalance-simulator',
                '/api/portfolio/{slug}/journal',
                '/api/portfolio/{slug}/transactions'
            ],
            methods: ['GET', 'POST'],
            credentials: 'omit',
            authControl: 'Public read-only portfolio endpoints and stateless rebalance simulation; CORS governed by server origin policy.',
            previewRiskFromPreviewDomain: 'Blocked if CORS excludes preview origin or backend is cold/down; leaves KPI cards stuck on "Loading..." without adapter.',
            provenanceRule: 'Preserve localStorage savedAt provenance when present; clear "Loading..." placeholders and offer retry when unavailable.'
        },
        {
            id: 'sethistock-api-quant',
            origin: 'https://sethistock-api.onrender.com',
            tools: ['quant'],
            endpoints: [
                '/api/quant/risk-free-rate',
                '/api/chart/{ticker}',
                '/api/quant/black-scholes',
                '/api/quant/binomial-american',
                '/api/quant/markowitz',
                '/api/quant/markowitz-ai',
                '/api/quant/backtest',
                '/api/quant/risk/portfolio',
                '/api/portfolio/{slug}'
            ],
            methods: ['GET', 'POST'],
            credentials: 'omit',
            authControl: 'Public quantitative computation endpoints; CORS governed by server origin policy.',
            previewRiskFromPreviewDomain: 'CORS rejection or network failure yields raw "Failed to fetch" and misleading "Check tickers" copy without adapter.',
            provenanceRule: 'Identify default 5.00% risk-free fallback clearly when live rate is unavailable; preserve user inputs for retry.'
        },
        {
            id: 'sethimacro-api',
            origin: 'https://sethimacro.sethiway.com',
            tools: ['macro', 'home'],
            endpoints: [
                '/api/pillar-jobs',
                '/api/pillar-rates',
                '/api/pillar-gdp',
                '/api/pillar-fx',
                '/api/quant-signals',
                '/api/pillar-yield-curve',
                '/api/pillar-commodities',
                '/api/calendar-timeline',
                '/api/macro-ai'
            ],
            methods: ['GET'],
            credentials: 'omit',
            authControl: 'Public macro endpoints; CORS governed by sethimacro.sethiway.com server policy.',
            previewRiskFromPreviewDomain: 'If all core endpoints and Supabase snapshots fail or are blocked, SethiMacro stays locked behind #global-loader and reports false "Partial data".',
            provenanceRule: 'Distinguish full live, partial live, cached snapshot (with real generated_at/updated_at), and total unavailability; never fabricate data.'
        },
        {
            id: 'sethimacro-render-bridge',
            origin: 'https://sethimacro.onrender.com',
            tools: ['stock'],
            endpoints: ['/api/pillar-rates'],
            methods: ['GET'],
            credentials: 'omit',
            authControl: 'Optional DCF real-yield calibration bridge.',
            previewRiskFromPreviewDomain: 'May fail CORS or cold-start independently of sethistock-api; DCF defaults safely to manual discount rate.',
            provenanceRule: 'Non-blocking fallback to user/default DCF discount rate.'
        },
        {
            id: 'supabase-public-snapshots',
            origin: 'https://gqqftksplktxfrilltsx.supabase.co',
            tools: ['stock', 'macro'],
            endpoints: [
                '/rest/v1/sethistock_public_snapshots',
                '/rest/v1/sethimacro_public_snapshots'
            ],
            methods: ['GET'],
            credentials: 'omit',
            authControl: 'Publishable anon key with read-only public RLS snapshots; no origin loosening.',
            previewRiskFromPreviewDomain: 'Permits cross-origin GET with apikey header; may fail offline or under network filters.',
            provenanceRule: 'Always label snapshot rows as Cached with original quote_updated_at/generated_at/updated_at timestamp (or unknown if missing).'
        },
        {
            id: 'supabase-member-auth',
            origin: 'https://gqqftksplktxfrilltsx.supabase.co',
            tools: ['home', 'stock', 'macro', 'portfolio', 'quant', 'games'],
            endpoints: ['/auth/v1/*', '/rest/v1/sethiway_member_watchlist'],
            methods: ['GET', 'POST', 'DELETE'],
            credentials: 'omit',
            authControl: 'SethiWayMembers.connect() enforces strict hostname allowlist (sethiway.com, www.sethiway.com, localhost, 127.0.0.1, [::1]); rejected on preview.sethiway.com and *.onrender.com.',
            previewRiskFromPreviewDomain: 'Intentionally blocked on hosted previews to protect member auth cookies/tokens and redirect allowlists.',
            provenanceRule: 'Do not loosen hostname checks or mimic authenticated member sessions on public tools.'
        },
        {
            id: 'telemetry',
            origin: 'https://sethistock-api.onrender.com',
            tools: ['hub', 'stock', 'macro', 'portfolio', 'quant'],
            endpoints: [
                '/api/telemetry/log',
                '/api/telemetry/sethistock-load',
                'https://gqqftksplktxfrilltsx.supabase.co/rest/v1/markowitz_telemetry'
            ],
            methods: ['POST'],
            credentials: 'omit',
            authControl: 'Production telemetry endpoints.',
            previewRiskFromPreviewDomain: 'Must remain suppressed in preview so test runs and preview visitors do not pollute production analytics.',
            provenanceRule: 'Suppress cleanly with synthetic empty acknowledgement; never alter user-facing financial data.'
        },
        {
            id: 'web3forms-feedback',
            origin: 'https://api.web3forms.com',
            tools: ['hub', 'stock', 'macro', 'portfolio', 'quant'],
            endpoints: ['/submit'],
            methods: ['POST'],
            credentials: 'omit',
            authControl: 'Production feedback form submission endpoint (disabled in preview build).',
            previewRiskFromPreviewDomain: 'Must remain disabled in preview so test runs and preview visitors do not submit real feedback emails.',
            provenanceRule: 'Suppress cleanly in preview without sending external POST requests.'
        }
    ]);

    const EXPLICIT_PREVIEW_HOSTS = new Set([
        'preview.sethiway.com',
        'sethiway-preview.onrender.com',
        'localhost',
        '127.0.0.1',
        '[::1]',
        '::1'
    ]);

    function isPreviewHost(hostname) {
        const host = String(hostname || '').trim().toLowerCase();
        if (!host) return false;
        return EXPLICIT_PREVIEW_HOSTS.has(host);
    }

    function isExplicitPreviewLocation(loc) {
        if (!loc) return false;
        const protocol = String(loc.protocol || '').toLowerCase();
        if (protocol !== 'http:' && protocol !== 'https:') return false;
        return isPreviewHost(loc.hostname);
    }

    function auditCrossOriginRequests(sourceOrigin) {
        const originText = String(sourceOrigin || 'https://preview.sethiway.com');
        let hostname = '';
        let protocol = '';
        try {
            const parsed = new URL(originText);
            hostname = parsed.hostname;
            protocol = String(parsed.protocol || '').toLowerCase();
        } catch (_) {
            hostname = originText.replace(/^https?:\/\//i, '').split('/')[0];
            protocol = /^https:/i.test(originText) ? 'https:' : (/^http:/i.test(originText) ? 'http:' : 'https:');
        }
        const schemeAllowed = protocol === 'http:' || protocol === 'https:';
        return {
            sourceOrigin: originText,
            isPreviewOrigin: schemeAllowed && isPreviewHost(hostname),
            sameOriginFallbackSupported: false,
            usesProxy: false,
            loosensAuthOrOriginControls: false,
            entries: CROSS_ORIGIN_AUDIT.map(entry => ({
                ...entry,
                crossOriginFromSource: !originText.startsWith(entry.origin)
            }))
        };
    }

    function parseUrl(rawUrl, baseHref) {
        try {
            return new URL(String(rawUrl || ''), baseHref || 'https://preview.sethiway.com/');
        } catch (_) {
            return null;
        }
    }

    function classifyEndpoint(rawUrl, method, baseHref) {
        const parsed = parseUrl(rawUrl, baseHref);
        const upperMethod = String(method || 'GET').toUpperCase();
        if (!parsed) {
            return {
                origin: '',
                pathname: String(rawUrl || ''),
                method: upperMethod,
                tool: 'unknown',
                kind: 'unknown',
                isTelemetry: false,
                isPublicSnapshot: false,
                isAuthOrUserWrite: false,
                isCore: false
            };
        }

        const origin = parsed.origin;
        const path = parsed.pathname;

        if (
            path.includes('/telemetry/') ||
            (origin === 'https://gqqftksplktxfrilltsx.supabase.co' && path.includes('/rest/v1/markowitz_telemetry')) ||
            origin === 'https://api.web3forms.com'
        ) {
            return {
                origin,
                pathname: path,
                method: upperMethod,
                tool: 'shared',
                kind: 'telemetry_or_form',
                isTelemetry: true,
                isPublicSnapshot: false,
                isAuthOrUserWrite: false,
                isCore: false
            };
        }

        if (origin === 'https://gqqftksplktxfrilltsx.supabase.co') {
            if (path.includes('/rest/v1/sethimacro_public_snapshots')) {
                const isAi = parsed.searchParams.get('snapshot_key') === 'eq.macro-ai';
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'macro',
                    kind: isAi ? 'macro-snapshot-ai' : 'macro-snapshot',
                    isTelemetry: false,
                    isPublicSnapshot: true,
                    isAuthOrUserWrite: false,
                    isCore: !isAi
                };
            }
            if (path.includes('/rest/v1/sethistock_public_snapshots')) {
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'stock',
                    kind: 'stock-snapshot',
                    isTelemetry: false,
                    isPublicSnapshot: true,
                    isAuthOrUserWrite: false,
                    isCore: true
                };
            }
            return {
                origin,
                pathname: path,
                method: upperMethod,
                tool: 'auth',
                kind: 'supabase-auth-or-member',
                isTelemetry: false,
                isPublicSnapshot: false,
                isAuthOrUserWrite: true,
                isCore: false
            };
        }

        if (origin === 'https://sethimacro.sethiway.com' && path.startsWith('/api/')) {
            const slug = path.slice('/api/'.length);
            const coreSlugs = new Set([
                'pillar-jobs',
                'pillar-rates',
                'pillar-gdp',
                'pillar-fx',
                'quant-signals',
                'pillar-yield-curve',
                'pillar-commodities'
            ]);
            return {
                origin,
                pathname: path,
                method: upperMethod,
                tool: 'macro',
                kind: slug || 'macro-api',
                isTelemetry: false,
                isPublicSnapshot: false,
                isAuthOrUserWrite: false,
                isCore: coreSlugs.has(slug)
            };
        }

        if (origin === 'https://sethimacro.onrender.com' && path.startsWith('/api/')) {
            return {
                origin,
                pathname: path,
                method: upperMethod,
                tool: 'stock',
                kind: 'macro-bridge',
                isTelemetry: false,
                isPublicSnapshot: false,
                isAuthOrUserWrite: false,
                isCore: false
            };
        }

        if (origin === 'https://sethistock-api.onrender.com') {
            if (path.startsWith('/api/portfolio/')) {
                const sub = path.slice('/api/portfolio/'.length).split('/');
                const leaf = sub[1] || 'core';
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: upperMethod === 'GET' && sub.length === 1 ? 'portfolio-or-quant' : 'portfolio',
                    kind: 'portfolio-' + leaf,
                    isTelemetry: false,
                    isPublicSnapshot: false,
                    isAuthOrUserWrite: false,
                    isCore: leaf === 'core' || leaf === 'performance'
                };
            }
            if (path.startsWith('/api/quant/')) {
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'quant',
                    kind: 'quant-' + path.slice('/api/quant/'.length),
                    isTelemetry: false,
                    isPublicSnapshot: false,
                    isAuthOrUserWrite: false,
                    isCore: true
                };
            }
            if (path === '/autocomplete') {
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'stock',
                    kind: 'autocomplete',
                    isTelemetry: false,
                    isPublicSnapshot: false,
                    isAuthOrUserWrite: false,
                    isCore: false
                };
            }
            if (path === '/api/runtime/status') {
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'stock',
                    kind: 'stock-runtime-status',
                    isTelemetry: false,
                    isPublicSnapshot: false,
                    isAuthOrUserWrite: false,
                    isCore: false
                };
            }
            if (path.startsWith('/api/stock/') || path.startsWith('/api/quote/')) {
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'stock',
                    kind: path.startsWith('/api/quote/') ? 'stock-quote' : 'stock-analysis',
                    isTelemetry: false,
                    isPublicSnapshot: false,
                    isAuthOrUserWrite: false,
                    isCore: true
                };
            }
            if (path.startsWith('/api/chart/')) {
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'stock-or-quant',
                    kind: 'chart',
                    isTelemetry: false,
                    isPublicSnapshot: false,
                    isAuthOrUserWrite: false,
                    isCore: false
                };
            }
            if (path.startsWith('/api/research/')) {
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'stock',
                    kind: 'stock-research',
                    isTelemetry: false,
                    isPublicSnapshot: false,
                    isAuthOrUserWrite: false,
                    isCore: false
                };
            }
            if (path.startsWith('/api/sec/')) {
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'stock',
                    kind: 'stock-drivers',
                    isTelemetry: false,
                    isPublicSnapshot: false,
                    isAuthOrUserWrite: false,
                    isCore: false
                };
            }
            if (path.startsWith('/api/peers')) {
                return {
                    origin,
                    pathname: path,
                    method: upperMethod,
                    tool: 'stock',
                    kind: 'stock-peers',
                    isTelemetry: false,
                    isPublicSnapshot: false,
                    isAuthOrUserWrite: false,
                    isCore: false
                };
            }
        }

        return {
            origin,
            pathname: path,
            method: upperMethod,
            tool: 'external',
            kind: 'other',
            isTelemetry: false,
            isPublicSnapshot: false,
            isAuthOrUserWrite: false,
            isCore: false
        };
    }

    function classifyFailure(error, response) {
        if (response && !response.ok) {
            const status = Number(response.status) || 0;
            return {
                outcome: 'http_error',
                status,
                retryable: status >= 500 || status === 429 || status === 408 || status === 403,
                reason: status === 403
                    ? 'Request blocked (HTTP 403).'
                    : status === 404
                        ? 'Resource not found (HTTP 404).'
                        : status >= 500
                            ? `Upstream service returned HTTP ${status}.`
                            : `Request failed (HTTP ${status}).`
            };
        }
        if (error) {
            const name = String(error.name || '');
            const msg = String(error.message || '');
            if (name === 'TimeoutError' || error.code === 'ANALYSIS_TIMEOUT' || error.code === 'SERVER_WAKE_TIMEOUT') {
                return {
                    outcome: 'timeout',
                    status: null,
                    retryable: true,
                    reason: 'Request timed out waiting for the data service.'
                };
            }
            if (name === 'AbortError') {
                return {
                    outcome: 'aborted',
                    status: null,
                    retryable: false,
                    reason: 'Request cancelled or timed out.'
                };
            }
            return {
                outcome: 'blocked_or_network',
                status: null,
                retryable: true,
                reason: msg && msg !== 'Failed to fetch' && msg !== 'Load failed'
                    ? msg
                    : 'Cross-origin or network request could not reach the data service in this preview.'
            };
        }
        return {
            outcome: 'ok',
            status: response ? response.status : 200,
            retryable: false,
            reason: ''
        };
    }

    function daysInMonth(year, month) {
        if (month === 2) {
            const isLeap = (year % 4 === 0 && year % 100 !== 0) || (year % 400 === 0);
            return isLeap ? 29 : 28;
        }
        if (month === 4 || month === 6 || month === 9 || month === 11) return 30;
        return 31;
    }

    function parseStrictTimestamp(rawTimestamp) {
        if (rawTimestamp === null || rawTimestamp === undefined) return NaN;
        if (typeof rawTimestamp !== 'string') return NaN;
        const trimmed = rawTimestamp.trim();
        if (!trimmed) return NaN;

        // 1. Strict ISO-8601 date or datetime: YYYY-MM-DD([T ]HH:MM(:SS(.sss...)?)?(Z|[+-]HH:?MM)?)?
        const isoMatch = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d+))?)?(Z|([+-])(\d{2}):?(\d{2}))?)?$/i.exec(trimmed);
        if (isoMatch) {
            const year = Number(isoMatch[1]);
            const month = Number(isoMatch[2]);
            const day = Number(isoMatch[3]);
            if (month < 1 || month > 12) return NaN;
            if (day < 1 || day > daysInMonth(year, month)) return NaN;

            if (isoMatch[4] === undefined) {
                return Date.UTC(year, month - 1, day, 0, 0, 0, 0);
            }

            const hour = Number(isoMatch[4]);
            const minute = Number(isoMatch[5]);
            const second = isoMatch[6] !== undefined ? Number(isoMatch[6]) : 0;
            const fracStr = isoMatch[7] || '';
            const msPart = fracStr ? Number(fracStr.slice(0, 3).padEnd(3, '0')) : 0;

            if (hour < 0 || hour > 23 || minute < 0 || minute > 59 || second < 0 || second > 59) {
                return NaN;
            }

            const tz = isoMatch[8];
            if (!tz) {
                const localDate = new Date(year, month - 1, day, hour, minute, second, msPart);
                if (
                    localDate.getFullYear() !== year ||
                    localDate.getMonth() !== month - 1 ||
                    localDate.getDate() !== day ||
                    localDate.getHours() !== hour ||
                    localDate.getMinutes() !== minute ||
                    localDate.getSeconds() !== second
                ) {
                    return NaN;
                }
                return localDate.getTime();
            }

            let offsetMinutes = 0;
            if (tz.toUpperCase() !== 'Z') {
                const sign = isoMatch[9] === '-' ? -1 : 1;
                const tzHour = Number(isoMatch[10]);
                const tzMin = Number(isoMatch[11]);
                if (tzHour > 23 || tzMin > 59) return NaN;
                offsetMinutes = sign * (tzHour * 60 + tzMin);
            }

            return Date.UTC(year, month - 1, day, hour, minute, second, msPart) - offsetMinutes * 60 * 1000;
        }

        // 2. Strict RFC-2822 / HTTP-date with exact calendar day validation
        const rfcMatch = /^(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun),?\s+)?(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})(?:\s+(\d{2}):(\d{2})(?::(\d{2}))?\s+(GMT|UTC|([+-])(\d{2})(\d{2})))?$/i.exec(trimmed);
        if (rfcMatch) {
            const months = {
                jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6,
                jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12
            };
            const day = Number(rfcMatch[1]);
            const month = months[rfcMatch[2].toLowerCase()];
            const year = Number(rfcMatch[3]);
            if (!month || day < 1 || day > daysInMonth(year, month)) return NaN;

            const hour = rfcMatch[4] !== undefined ? Number(rfcMatch[4]) : 0;
            const minute = rfcMatch[5] !== undefined ? Number(rfcMatch[5]) : 0;
            const second = rfcMatch[6] !== undefined ? Number(rfcMatch[6]) : 0;
            if (hour > 23 || minute > 59 || second > 59) return NaN;

            let offsetMinutes = 0;
            if (rfcMatch[8]) {
                const sign = rfcMatch[8] === '-' ? -1 : 1;
                const tzHour = Number(rfcMatch[9]);
                const tzMin = Number(rfcMatch[10]);
                if (tzHour > 23 || tzMin > 59) return NaN;
                offsetMinutes = sign * (tzHour * 60 + tzMin);
            }
            return Date.UTC(year, month - 1, day, hour, minute, second, 0) - offsetMinutes * 60 * 1000;
        }

        return NaN;
    }

    function formatProvenanceTimestamp(rawTimestamp, nowMs) {
        const now = Number.isFinite(nowMs) ? nowMs : Date.now();
        if (rawTimestamp === null || rawTimestamp === undefined || String(rawTimestamp).trim() === '') {
            return { valid: false, state: 'missing', label: 'snapshot time unknown' };
        }
        const trimmed = String(rawTimestamp).trim();
        const ms = typeof rawTimestamp === 'string' ? parseStrictTimestamp(trimmed) : NaN;
        if (!Number.isFinite(ms)) {
            return { valid: false, state: 'invalid', label: 'snapshot time unavailable' };
        }
        let formatted = '';
        try {
            formatted = new Intl.DateTimeFormat('en-GB', {
                day: '2-digit',
                month: 'short',
                year: 'numeric',
                hour: '2-digit',
                minute: '2-digit',
                hour12: false,
                timeZone: 'UTC'
            }).format(new Date(ms)) + ' UTC';
        } catch (_) {
            formatted = new Date(ms).toISOString().replace('T', ' ').slice(0, 16) + ' UTC';
        }
        if (ms > now + FUTURE_SKEW_MS) {
            return { valid: false, state: 'future', label: `unverified timestamp (${formatted})` };
        }
        if (now - ms > STALE_AGE_MS) {
            return { valid: true, state: 'stale', label: `${formatted} (stale)` };
        }
        return { valid: true, state: 'fresh', label: formatted };
    }

    const coreHelpers = {
        VERSION,
        CROSS_ORIGIN_AUDIT,
        isPreviewHost,
        isExplicitPreviewLocation,
        auditCrossOriginRequests,
        classifyEndpoint,
        classifyFailure,
        parseStrictTimestamp,
        formatProvenanceTimestamp
    };

    if (typeof module !== 'undefined' && module.exports && (typeof window === 'undefined' || typeof document === 'undefined')) {
        module.exports = coreHelpers;
        return;
    }

    // Never install hooks, globals, or DOM writes outside explicit preview targets.
    if (!isExplicitPreviewLocation(root.location)) {
        return;
    }

    const doc = root.document;
    if (!doc) {
        root.SethiWayPreviewData = coreHelpers;
        return;
    }

    const pageTool = String(doc.documentElement?.dataset?.tool || '').toLowerCase();
    const requestLog = [];
    const MAX_LOG = 120;

    function pushLog(entry) {
        requestLog.push(entry);
        if (requestLog.length > MAX_LOG) requestLog.shift();
    }

    function ensureStyles() {
        if (doc.querySelector('#sw-preview-data-styles')) return;
        const head = doc.head || doc.documentElement;
        if (!head) return;
        const style = doc.createElement('style');
        style.id = 'sw-preview-data-styles';
        style.textContent = `
            .sw-preview-banner {
                box-sizing: border-box;
                width: 100%;
                max-width: 1600px;
                margin: 0 auto 14px;
                padding: 12px 16px;
                border-radius: 12px;
                border: 1px solid var(--sw-line, #dae3ef);
                background: var(--sw-card, #ffffff);
                color: var(--sw-fg, #101d31);
                display: flex;
                flex-wrap: wrap;
                align-items: center;
                justify-content: space-between;
                gap: 10px 16px;
                font-family: Inter, system-ui, -apple-system, sans-serif;
                font-size: 13px;
                line-height: 1.45;
                box-shadow: 0 2px 8px rgba(15, 23, 42, 0.05);
            }
            .sw-preview-banner[hidden],
            .sw-preview-inline-action[hidden] {
                display: none !important;
            }
            .sw-preview-banner[data-tone="error"] {
                border-color: #fca5a5;
                background: #fef2f2;
                color: #7f1d1d;
            }
            .sw-preview-banner[data-tone="warning"] {
                border-color: #fcd34d;
                background: #fffbeb;
                color: #78350f;
            }
            html[data-theme="dark"] .sw-preview-banner[data-tone="error"] {
                border-color: #7f1d1d;
                background: #28151c;
                color: #ffd5dc;
            }
            html[data-theme="dark"] .sw-preview-banner[data-tone="warning"] {
                border-color: #785517;
                background: #261e12;
                color: #ffe3a8;
            }
            .sw-preview-banner__copy {
                min-width: 0;
                flex: 1 1 220px;
                overflow-wrap: anywhere;
            }
            .sw-preview-banner__title {
                display: block;
                font-size: 12px;
                font-weight: 800;
                letter-spacing: 0.04em;
                text-transform: uppercase;
                margin-bottom: 2px;
            }
            .sw-preview-retry-btn {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                padding: 7px 14px;
                border-radius: 8px;
                border: 1px solid #2563eb;
                background: #2563eb;
                color: #ffffff;
                font-size: 12px;
                font-weight: 700;
                line-height: 1.2;
                cursor: pointer;
                flex-shrink: 0;
                max-width: 100%;
                transition: background-color 0.15s ease, opacity 0.15s ease;
            }
            .sw-preview-retry-btn:hover:not(:disabled) {
                background: #1d4ed8;
            }
            .sw-preview-retry-btn:disabled {
                opacity: 0.6;
                cursor: wait;
            }
            .sw-preview-retry-btn:focus-visible {
                outline: 3px solid #649ffd;
                outline-offset: 2px;
            }
            .sw-preview-inline-action {
                display: inline-flex;
                flex-wrap: wrap;
                align-items: center;
                gap: 8px;
                margin-top: 6px;
                max-width: 100%;
            }
            .sw-preview-inline-btn {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                padding: 5px 11px;
                border-radius: 7px;
                border: 1px solid var(--sw-line, #cbd5e1);
                background: var(--sw-card, #ffffff);
                color: var(--sw-link, #2563eb);
                font-size: 12px;
                font-weight: 700;
                line-height: 1.2;
                cursor: pointer;
                max-width: 100%;
            }
            .sw-preview-inline-btn:hover:not(:disabled) {
                background: var(--sw-high, #eff6ff);
            }
            .sw-preview-inline-btn:disabled {
                opacity: 0.6;
                cursor: wait;
            }
            .sw-preview-inline-btn:focus-visible {
                outline: 3px solid #649ffd;
                outline-offset: 2px;
            }
            .sw-preview-note {
                font-size: 12px;
                line-height: 1.4;
                color: var(--sw-secondary, #475569);
                margin-top: 6px;
                overflow-wrap: anywhere;
            }
            html[data-theme="dark"] .sw-preview-note {
                color: var(--muted, #afc0da);
            }
        `;
        head.appendChild(style);
    }

    if (doc.readyState === 'loading') {
        doc.addEventListener('DOMContentLoaded', ensureStyles, { once: true });
    } else {
        ensureStyles();
    }

    // Track per-tool request outcomes
    const macroState = {
        snapshotAttempted: false,
        snapshotLoaded: false,
        snapshotOldestTs: null,
        snapshotTimestampState: 'missing',
        coreOutcomes: new Map(), // kind -> { outcome, status, reason }
        calendarOutcome: null,
        aiOutcome: null,
        aiSnapshotLoaded: false,
        pendingReconcile: null
    };

    const portfolioState = {
        coreOutcomes: new Map(),
        labOutcomes: new Map(),
        pendingReconcile: null
    };

    const stockState = {
        snapshotHit: false,
        snapshotTs: null,
        lastFailure: null,
        chartFailure: null,
        researchFailure: null,
        driversFailure: null,
        pendingReconcile: null
    };

    const quantState = {
        rfrOutcome: null,
        opChartOutcome: null,
        opFormOutcome: null,
        mkwFormOutcome: null,
        mkwAiOutcome: null,
        btFormOutcome: null,
        importOutcome: null,
        riskFormOutcome: null,
        pendingReconcile: null
    };

    function scheduleReconcile(stateObj, fn, delayMs) {
        if (stateObj.pendingReconcile) clearTimeout(stateObj.pendingReconcile);
        const token = {};
        stateObj.reconcileToken = token;
        Promise.resolve()
            .then(() => Promise.resolve())
            .then(() => {
                if (stateObj.reconcileToken !== token) return;
                if (doc.body) fn();
            });
        stateObj.pendingReconcile = setTimeout(() => {
            stateObj.pendingReconcile = null;
            if (doc.body) fn();
        }, delayMs || 0);
    }

    // ------------------------------
    // SethiMacro Preview Reconciliation
    // ------------------------------
    const MACRO_CORE_KEYS = [
        'pillar-jobs',
        'pillar-rates',
        'pillar-gdp',
        'pillar-fx',
        'quant-signals',
        'pillar-yield-curve',
        'pillar-commodities'
    ];

    function reconcileMacro() {
        ensureStyles();
        const statusChip = doc.querySelector('#macro-data-status');
        const loader = doc.querySelector('#global-loader');
        const progContainer = doc.querySelector('#progress-container');
        const dashContent = doc.querySelector('#macro-dashboard-content');
        const aiExec = doc.querySelector('#ai-executive');

        const settledCore = MACRO_CORE_KEYS.filter(k => macroState.coreOutcomes.has(k));
        if (!settledCore.length && !macroState.snapshotAttempted) return;

        // Wait until all 7 core endpoints have settled before making final status judgment
        // unless snapshot already resolved and some core calls are still in flight.
        const coreOkCount = settledCore.filter(k => macroState.coreOutcomes.get(k)?.outcome === 'ok').length;
        const coreFailed = settledCore.filter(k => macroState.coreOutcomes.get(k)?.outcome !== 'ok');
        const allCoreSettled = settledCore.length === MACRO_CORE_KEYS.length;

        if (!allCoreSettled) return;

        const dismissMacroLoader = () => {
            if (typeof root.unlockMacroDashboard === 'function') {
                root.unlockMacroDashboard();
            }
            if (loader) loader.style.display = 'none';
            if (progContainer) progContainer.classList.add('opacity-0');
            if (dashContent) {
                dashContent.classList.remove('opacity-30', 'pointer-events-none');
                dashContent.classList.add('opacity-100');
            }
        };

        dismissMacroLoader();

        const hasSnapshot = Boolean(
            macroState.snapshotLoaded ||
            (root.__macroSnapshotData && Object.keys(root.__macroSnapshotData).length > 0 && coreOkCount === 0)
        );

        const bannerHost = dashContent?.parentElement || doc.body;
        let banner = doc.querySelector('#preview-macro-banner');

        if (coreOkCount === 0 && !hasSnapshot) {
            // Total outage / CORS block: unlock stuck loader and replace misleading "Partial data" status
            if (statusChip) {
                statusChip.classList.remove(
                    'hidden',
                    'bg-amber-50', 'text-amber-700', 'border-amber-200',
                    'bg-blue-50', 'text-blue-700', 'border-blue-200',
                    'bg-emerald-50', 'text-emerald-700', 'border-emerald-200',
                    'bg-gray-50', 'text-gray-600', 'border-gray-200'
                );
                statusChip.classList.add('bg-amber-50', 'text-amber-700', 'border-amber-200');
                statusChip.replaceChildren();
                const dot = doc.createElement('span');
                dot.className = 'w-1.5 h-1.5 rounded-full bg-amber-500';
                dot.setAttribute('aria-hidden', 'true');
                const txt = doc.createElement('span');
                txt.textContent = 'Data unavailable · preview cannot reach macro service';
                statusChip.append(dot, txt);
            }
            if (aiExec && (aiExec.querySelector('.animate-pulse') || String(aiExec.textContent).includes('quantitative macro data remains available'))) {
                aiExec.textContent = 'AI synthesis and quantitative macro data are currently unavailable.';
            }
            if (!banner && dashContent && bannerHost) {
                banner = doc.createElement('div');
                banner.id = 'preview-macro-banner';
                banner.className = 'sw-preview-banner';
                banner.setAttribute('role', 'status');
                bannerHost.insertBefore(banner, dashContent);
            }
            if (banner) {
                banner.dataset.tone = 'error';
                banner.hidden = false;
                renderMacroBanner(
                    banner,
                    'Macro data unavailable',
                    'Live macro endpoints and public snapshots could not be reached or were blocked by cross-origin policy in this preview. No figures have been fabricated.',
                    'Retry Macro Data',
                    false
                );
            }
            return;
        }

        if (coreOkCount === 0 && hasSnapshot) {
            const tsInfo = formatProvenanceTimestamp(macroState.snapshotOldestTs);
            if (statusChip) {
                statusChip.classList.remove(
                    'hidden',
                    'bg-blue-50', 'text-blue-700', 'border-blue-200',
                    'bg-emerald-50', 'text-emerald-700', 'border-emerald-200',
                    'bg-gray-50', 'text-gray-600', 'border-gray-200'
                );
                statusChip.classList.add('bg-amber-50', 'text-amber-700', 'border-amber-200');
                statusChip.replaceChildren();
                const dot = doc.createElement('span');
                dot.className = 'w-1.5 h-1.5 rounded-full bg-amber-500';
                dot.setAttribute('aria-hidden', 'true');
                const txt = doc.createElement('span');
                txt.textContent = `Cached snapshot · ${tsInfo.label} · live refresh unavailable`;
                statusChip.append(dot, txt);
            }
            if (!banner && dashContent && bannerHost) {
                banner = doc.createElement('div');
                banner.id = 'preview-macro-banner';
                banner.className = 'sw-preview-banner';
                banner.setAttribute('role', 'status');
                bannerHost.insertBefore(banner, dashContent);
            }
            if (banner) {
                banner.dataset.tone = 'warning';
                banner.hidden = false;
                renderMacroBanner(
                    banner,
                    'Showing cached macro snapshot',
                    `Displayed figures come from the cached public snapshot (${tsInfo.label}). Live macro endpoints were unavailable or blocked in this preview.`,
                    'Retry Live Refresh',
                    true
                );
            }
            return;
        }

        if (coreOkCount > 0 && coreFailed.length > 0) {
            const tsInfo = hasSnapshot ? formatProvenanceTimestamp(macroState.snapshotOldestTs) : null;
            if (statusChip) {
                statusChip.classList.remove(
                    'hidden',
                    'bg-emerald-50', 'text-emerald-700', 'border-emerald-200',
                    'bg-blue-50', 'text-blue-700', 'border-blue-200'
                );
                statusChip.classList.add('bg-amber-50', 'text-amber-700', 'border-amber-200');
                statusChip.replaceChildren();
                const dot = doc.createElement('span');
                dot.className = 'w-1.5 h-1.5 rounded-full bg-amber-500';
                dot.setAttribute('aria-hidden', 'true');
                const txt = doc.createElement('span');
                txt.textContent = `Partial live data (${coreOkCount}/${MACRO_CORE_KEYS.length})${tsInfo ? ' · cached fallback: ' + tsInfo.label : ''}`;
                statusChip.append(dot, txt);
            }
            if (!banner && dashContent && bannerHost) {
                banner = doc.createElement('div');
                banner.id = 'preview-macro-banner';
                banner.className = 'sw-preview-banner';
                banner.setAttribute('role', 'status');
                bannerHost.insertBefore(banner, dashContent);
            }
            if (banner) {
                banner.dataset.tone = 'warning';
                banner.hidden = false;
                renderMacroBanner(
                    banner,
                    'Partial macro data loaded',
                    `${coreOkCount} of ${MACRO_CORE_KEYS.length} live macro endpoints succeeded; ${coreFailed.length} failed or were blocked.${tsInfo ? ' Missing sections may reflect cached snapshot data (' + tsInfo.label + ').' : ''}`,
                    'Retry Macro Data',
                    true
                );
            }
            return;
        }

        // All 7 core live endpoints succeeded
        if (macroState.calendarOutcome && macroState.calendarOutcome.outcome !== 'ok') {
            if (!banner && dashContent && bannerHost) {
                banner = doc.createElement('div');
                banner.id = 'preview-macro-banner';
                banner.className = 'sw-preview-banner';
                banner.setAttribute('role', 'status');
                bannerHost.insertBefore(banner, dashContent);
            }
            if (banner) {
                banner.dataset.tone = 'warning';
                banner.hidden = false;
                renderMacroBanner(
                    banner,
                    'Macro calendar unavailable',
                    'Core macro indicators are live, but the macro calendar endpoint was unavailable or blocked.',
                    'Retry Macro Data',
                    true
                );
            }
        } else if (banner) {
            banner.hidden = true;
        }
    }

    function renderMacroBanner(banner, titleText, bodyText, btnLabel, hasExistingData) {
        const hadRetryFocus = doc.activeElement?.id === 'preview-macro-retry';
        banner.replaceChildren();
        const copy = doc.createElement('div');
        copy.className = 'sw-preview-banner__copy';
        const title = doc.createElement('strong');
        title.className = 'sw-preview-banner__title';
        title.textContent = titleText;
        const body = doc.createElement('span');
        body.textContent = bodyText;
        copy.append(title, body);

        const retryBtn = doc.createElement('button');
        retryBtn.type = 'button';
        retryBtn.id = 'preview-macro-retry';
        retryBtn.className = 'sw-preview-retry-btn';
        retryBtn.textContent = btnLabel;
        retryBtn.addEventListener('click', async () => {
            if (retryBtn.disabled) return;
            const shouldRestoreFocus = doc.activeElement === retryBtn;
            retryBtn.disabled = true;
            retryBtn.textContent = 'Retrying…';
            macroState.coreOutcomes.clear();
            macroState.calendarOutcome = null;
            try {
                if (!hasExistingData && typeof root.initialiseMacro === 'function') {
                    const loader = doc.querySelector('#global-loader');
                    if (loader) {
                        loader.style.display = 'flex';
                        loader.classList.remove('opacity-0', 'scale-95');
                    }
                    await root.initialiseMacro();
                } else if (typeof root.refreshMacroData === 'function') {
                    await root.refreshMacroData(true);
                }
                if ((!macroState.aiOutcome || macroState.aiOutcome.outcome !== 'ok') && typeof root.initialiseMacroAI === 'function') {
                    await root.initialiseMacroAI();
                }
            } finally {
                if (doc.contains(retryBtn)) {
                    retryBtn.disabled = false;
                    retryBtn.textContent = btnLabel;
                }
                reconcileMacro();
                const currentBtn = doc.querySelector('#preview-macro-retry');
                if (shouldRestoreFocus && currentBtn && !banner.hidden) {
                    currentBtn.focus();
                }
            }
        });

        banner.append(copy, retryBtn);
        if (hadRetryFocus && !banner.hidden) {
            retryBtn.focus();
        }
    }

    // ------------------------------
    // SethiPortfolio Preview Reconciliation
    // ------------------------------
    function ensurePortfolioRetryControl(statusEl, labelText, onClick) {
        if (!statusEl || !statusEl.parentElement) return null;
        let wrap = statusEl.parentElement.querySelector('.sw-preview-inline-action[data-for="' + (statusEl.id || 'status') + '"]');
        if (!wrap) {
            wrap = doc.createElement('div');
            wrap.className = 'sw-preview-inline-action';
            wrap.dataset.for = statusEl.id || 'status';
            statusEl.insertAdjacentElement('afterend', wrap);
        }
        let btn = wrap.querySelector('button');
        if (!btn) {
            btn = doc.createElement('button');
            btn.type = 'button';
            btn.className = 'sw-preview-inline-btn';
            btn.addEventListener('click', async () => {
                if (btn.disabled) return;
                const shouldRestoreFocus = doc.activeElement === btn;
                btn.disabled = true;
                const prev = btn.textContent;
                btn.textContent = 'Retrying…';
                try {
                    await onClick();
                } finally {
                    btn.disabled = false;
                    btn.textContent = prev;
                    if (shouldRestoreFocus && doc.contains(btn) && !wrap.hidden) {
                        btn.focus();
                    }
                }
            });
            wrap.appendChild(btn);
        }
        btn.textContent = labelText;
        wrap.hidden = false;
        return btn;
    }

    function hidePortfolioRetryControl(statusEl) {
        const wrap = statusEl?.parentElement?.querySelector('.sw-preview-inline-action[data-for="' + (statusEl.id || 'status') + '"]');
        if (wrap) wrap.hidden = true;
    }

    function reconcilePortfolio() {
        ensureStyles();
        const dataStatus = doc.querySelector('#data-status');
        const core = portfolioState.coreOutcomes.get('portfolio-core');
        const perf = portfolioState.coreOutcomes.get('portfolio-performance');

        if (core && perf) {
            const coreFailed = core.outcome !== 'ok' || perf.outcome !== 'ok';
            if (coreFailed) {
                const failure = core.outcome !== 'ok' ? core : perf;
                const statusText = String(dataStatus?.textContent || '');
                const showingSaved = statusText.includes('Showing saved data');
                if (!showingSaved) {
                    // Replace stuck "Loading..." KPI placeholders so nothing hangs
                    ['#portfolio-value', '#total-return', '#vs-sp500', '#since-date'].forEach(sel => {
                        const el = doc.querySelector(sel);
                        if (el && el.textContent.trim().startsWith('Loading')) {
                            el.textContent = '—';
                        }
                    });
                    const descEl = doc.querySelector('#portfolio-description');
                    if (descEl && descEl.textContent.trim().startsWith('Loading')) {
                        descEl.textContent = 'Portfolio overview is unavailable while data requests cannot be reached.';
                    }
                    const holdStatus = doc.querySelector('#holdings-status');
                    if (holdStatus && holdStatus.textContent.trim().startsWith('Loading')) {
                        holdStatus.textContent = 'Holdings unavailable';
                    }
                    const briefDrivers = doc.querySelector('#portfolio-brief-drivers');
                    if (briefDrivers && briefDrivers.textContent.trim().startsWith('Loading')) {
                        briefDrivers.textContent = 'Attribution unavailable while portfolio data is offline.';
                    }
                    if (dataStatus) {
                        dataStatus.textContent = failure.outcome === 'blocked_or_network'
                            ? 'Live portfolio data unavailable (cross-origin request failed or blocked in preview).'
                            : `Live portfolio data unavailable (${failure.reason}).`;
                    }
                }
                const retryBtn = ensurePortfolioRetryControl(
                    dataStatus,
                    showingSaved ? 'Retry live update' : 'Retry Portfolio',
                    async () => {
                        portfolioState.coreOutcomes.delete('portfolio-core');
                        portfolioState.coreOutcomes.delete('portfolio-performance');
                        if (typeof root.loadPortfolio === 'function') await root.loadPortfolio();
                    }
                );
                if (retryBtn) retryBtn.id = 'preview-portfolio-retry';
            } else {
                hidePortfolioRetryControl(dataStatus);
            }
        }

        // Secondary Portfolio Lab tabs
        const labHandlers = [
            ['portfolio-exposures', '#exposure-status', 'Retry exposures', () => root.loadExposureMap?.()],
            ['portfolio-fx-analytics', '#fx-status', 'Retry FX analytics', () => root.loadFxAnalytics?.()],
            ['portfolio-risk-analytics', '#risk-status', 'Retry risk analytics', () => root.loadRiskAnalytics?.()],
            ['portfolio-attribution', '#portfolio-brief-drivers', 'Retry attribution', () => root.loadAttributionOnDemand?.()],
            ['portfolio-journal', '#journal-count', 'Retry decisions', () => root.loadInvestmentDecisions?.()],
            ['portfolio-transactions', '#journal-count', 'Retry decisions', () => root.loadInvestmentDecisions?.()]
        ];

        for (const [kind, selector, btnLabel, fn] of labHandlers) {
            const outcome = portfolioState.labOutcomes.get(kind);
            const target = doc.querySelector(selector);
            if (!outcome || !target) continue;
            if (outcome.outcome !== 'ok') {
                ensurePortfolioRetryControl(target, btnLabel, async () => {
                    portfolioState.labOutcomes.delete(kind);
                    await fn();
                });
            } else {
                hidePortfolioRetryControl(target);
            }
        }

        const rebalanceOutcome = portfolioState.labOutcomes.get('portfolio-rebalance-simulator');
        if (rebalanceOutcome && rebalanceOutcome.outcome !== 'ok') {
            const rebStatus = doc.querySelector('#rebalance-status');
            if (rebStatus && rebalanceOutcome.outcome === 'blocked_or_network') {
                rebStatus.textContent = 'Unable to reach rebalance simulator (request failed or blocked in preview). Your target weights are unchanged — press Analyse Rebalance to retry.';
            }
        }
    }

    // ------------------------------
    // SethiStock Preview Reconciliation
    // ------------------------------
    function reconcileStock() {
        ensureStyles();
        const banner = doc.querySelector('#error-banner');
        const msgEl = doc.querySelector('#error-message');
        if (banner && !banner.classList.contains('hidden') && msgEl && stockState.lastFailure) {
            if (stockState.lastFailure.outcome === 'blocked_or_network') {
                const current = String(msgEl.textContent || '');
                if (!current.includes('cross-origin') && !current.includes('preview')) {
                    msgEl.textContent = `${current} (Cross-origin request unavailable or blocked in this preview.)`.trim();
                }
            }
        }

        if (stockState.chartFailure && stockState.chartFailure.outcome !== 'ok') {
            const priceChart = doc.querySelector('#price-chart');
            if (priceChart && priceChart.textContent.includes('Unable to load') && !priceChart.querySelector('#preview-stock-chart-retry')) {
                const retryBtn = doc.createElement('button');
                retryBtn.type = 'button';
                retryBtn.id = 'preview-stock-chart-retry';
                retryBtn.className = 'sw-preview-inline-btn';
                retryBtn.textContent = 'Retry chart';
                retryBtn.addEventListener('click', () => {
                    stockState.chartFailure = null;
                    const activeTf = doc.querySelector('#timeframe-controls .tf-btn.active');
                    if (activeTf) activeTf.click();
                    else doc.querySelector('#retry-analysis-btn')?.click();
                });
                const wrap = doc.createElement('div');
                wrap.className = 'sw-preview-inline-action';
                wrap.appendChild(retryBtn);
                priceChart.appendChild(wrap);
            }
        }

        if (stockState.researchFailure && stockState.researchFailure.outcome !== 'ok') {
            const researchStatus = doc.querySelector('#research-status');
            if (researchStatus && researchStatus.textContent.includes('unavailable')) {
                const btn = ensurePortfolioRetryControl(researchStatus, 'Retry research', async () => {
                    stockState.researchFailure = null;
                    const ticker = doc.querySelector('#display-ticker')?.textContent?.trim();
                    if (ticker && ticker !== '--') {
                        root.SethiStockResearchPromises?.delete?.(ticker);
                        await root.getSethiStockResearch?.(ticker).catch(() => null);
                    }
                });
                if (btn) btn.id = 'preview-stock-research-retry';
            }
        }
    }

    // ------------------------------
    // SethiQuant Preview Reconciliation
    // ------------------------------
    function reconcileQuant() {
        ensureStyles();
        if (quantState.rfrOutcome && quantState.rfrOutcome.outcome !== 'ok') {
            const opForm = doc.querySelector('#op-form');
            if (opForm && opForm.parentElement && !doc.querySelector('#preview-quant-rfr-note')) {
                const note = doc.createElement('p');
                note.id = 'preview-quant-rfr-note';
                note.className = 'sw-preview-note';
                note.textContent = 'Using default 5.00% risk-free rate (live rate unavailable or blocked in preview).';
                opForm.insertAdjacentElement('afterend', note);
            }
        }

        if (quantState.opChartOutcome && quantState.opChartOutcome.outcome !== 'ok') {
            const opChart = doc.querySelector('#op-chart');
            if (opChart && opChart.textContent.includes('Failed to load chart data') && !opChart.querySelector('#preview-quant-chart-retry')) {
                const btn = doc.createElement('button');
                btn.type = 'button';
                btn.id = 'preview-quant-chart-retry';
                btn.className = 'sw-preview-inline-btn';
                btn.style.marginLeft = '10px';
                btn.textContent = 'Retry chart';
                btn.addEventListener('click', () => {
                    quantState.opChartOutcome = null;
                    doc.querySelector('#op-ticker')?.dispatchEvent(new Event('change', { bubbles: true }));
                });
                opChart.appendChild(btn);
            }
        }

        const rewriteFailedFetch = (selector, failure, friendly) => {
            if (!failure || failure.outcome === 'ok') return;
            const el = doc.querySelector(selector);
            if (!el) return;
            const txt = String(el.textContent || '').trim();
            if (txt === 'Failed to fetch' || txt === 'Load failed' || txt.startsWith('Import failed. Failed to fetch') || failure.outcome === 'blocked_or_network' || failure.outcome === 'timeout' || (failure.status && failure.status >= 500)) {
                if (!el.classList.contains('hidden') && !el.hidden) {
                    el.textContent = friendly;
                }
            }
        };

        rewriteFailedFetch(
            '#op-error',
            quantState.opFormOutcome,
            'Options pricing service is unavailable or blocked in this preview. Your inputs are preserved — click Calculate Pricing to retry.'
        );

        if (quantState.mkwFormOutcome && quantState.mkwFormOutcome.outcome !== 'ok') {
            const mkwFailure = quantState.mkwFormOutcome;
            if (mkwFailure.outcome === 'blocked_or_network' || mkwFailure.outcome === 'timeout' || (mkwFailure.status && mkwFailure.status >= 500)) {
                rewriteFailedFetch(
                    '#mkw-error',
                    mkwFailure,
                    'Portfolio optimisation service is unavailable or blocked in this preview. Please retry.'
                );
                const weightsContainer = doc.querySelector('#mkw-weights-container');
                if (weightsContainer && weightsContainer.textContent.includes('Check tickers')) {
                    weightsContainer.replaceChildren();
                    const msg = doc.createElement('div');
                    msg.className = 'text-sm text-red-400 italic col-span-full text-center py-4';
                    msg.textContent = 'Optimisation service unavailable or blocked in preview.';
                    weightsContainer.appendChild(msg);
                }
            }
        }

        if (quantState.mkwAiOutcome && quantState.mkwAiOutcome.outcome !== 'ok') {
            const outAi = doc.querySelector('#out-markowitz-ai');
            if (outAi && outAi.textContent.includes('Synthesis failed to generate')) {
                outAi.replaceChildren();
                const li = doc.createElement('li');
                li.className = 'text-red-500';
                li.textContent = 'AI synthesis is unavailable or blocked in this preview. Click Generate Synthesis to retry.';
                outAi.appendChild(li);
            }
        }

        rewriteFailedFetch(
            '#bt-error',
            quantState.btFormOutcome,
            'Backtest service is unavailable or blocked in this preview. Please retry.'
        );

        if (quantState.importOutcome && quantState.importOutcome.outcome !== 'ok') {
            const impBanner = doc.querySelector('#portfolio-import-banner');
            if (impBanner && !impBanner.hidden) {
                if (quantState.importOutcome.outcome === 'blocked_or_network') {
                    impBanner.textContent = 'Import failed: portfolio service is unavailable or blocked in this preview.';
                }
                const btn = ensurePortfolioRetryControl(impBanner, 'Retry import', async () => {
                    quantState.importOutcome = null;
                    await root.importRiskPortfolio?.('fundamental');
                });
                if (btn) btn.id = 'preview-quant-import-retry';
            }
        } else {
            hidePortfolioRetryControl(doc.querySelector('#portfolio-import-banner'));
        }

        rewriteFailedFetch(
            '#risk-error',
            quantState.riskFormOutcome,
            'Market Risk Lab service is unavailable or blocked in this preview. Your positions are preserved — click Run to retry.'
        );
    }

    function recordOutcome(info, outcomeInfo, meta = {}) {
        pushLog({
            origin: info.origin,
            pathname: info.pathname,
            method: info.method,
            tool: info.tool,
            kind: info.kind,
            outcome: outcomeInfo.outcome,
            status: outcomeInfo.status,
            provenance: meta.provenance || (outcomeInfo.outcome === 'ok' ? (info.isPublicSnapshot ? 'cached' : 'live') : 'unavailable'),
            timestamp: new Date().toISOString()
        });

        if (pageTool === 'macro' && info.tool === 'macro') {
            if (info.kind === 'macro-snapshot') {
                macroState.snapshotAttempted = true;
                if (outcomeInfo.outcome === 'ok' && meta.snapshotCount > 0) {
                    macroState.snapshotLoaded = true;
                    macroState.snapshotOldestTs = meta.snapshotOldestTs || null;
                    macroState.snapshotTimestampState = formatProvenanceTimestamp(meta.snapshotOldestTs).state;
                }
            } else if (info.kind === 'macro-snapshot-ai') {
                if (outcomeInfo.outcome === 'ok' && meta.snapshotCount > 0) macroState.aiSnapshotLoaded = true;
            } else if (info.kind === 'calendar-timeline') {
                macroState.calendarOutcome = outcomeInfo;
            } else if (info.kind === 'macro-ai') {
                macroState.aiOutcome = outcomeInfo;
            } else if (MACRO_CORE_KEYS.includes(info.kind)) {
                macroState.coreOutcomes.set(info.kind, outcomeInfo);
            }
            scheduleReconcile(macroState, reconcileMacro, 20);
        } else if (pageTool === 'portfolio' && (info.tool === 'portfolio' || info.tool === 'portfolio-or-quant')) {
            if (info.isCore) {
                portfolioState.coreOutcomes.set(info.kind, outcomeInfo);
            } else {
                portfolioState.labOutcomes.set(info.kind, outcomeInfo);
            }
            scheduleReconcile(portfolioState, reconcilePortfolio, 20);
        } else if (pageTool === 'stock' && (info.tool === 'stock' || info.tool === 'stock-or-quant')) {
            if (info.kind === 'stock-snapshot') {
                if (outcomeInfo.outcome === 'ok' && meta.snapshotCount > 0) {
                    stockState.snapshotHit = true;
                }
            } else if (info.kind === 'chart') {
                stockState.chartFailure = outcomeInfo.outcome === 'ok' ? null : outcomeInfo;
            } else if (info.kind === 'stock-research') {
                stockState.researchFailure = outcomeInfo.outcome === 'ok' ? null : outcomeInfo;
            } else if (info.kind === 'stock-analysis' || info.kind === 'stock-quote' || info.kind === 'stock-runtime-status') {
                if (outcomeInfo.outcome === 'ok') stockState.lastFailure = null;
                else if (outcomeInfo.outcome !== 'aborted') stockState.lastFailure = outcomeInfo;
            }
            scheduleReconcile(stockState, reconcileStock, 30);
        } else if (pageTool === 'quant' && (info.tool === 'quant' || info.tool === 'stock-or-quant' || info.tool === 'portfolio-or-quant')) {
            if (info.kind === 'quant-risk-free-rate') quantState.rfrOutcome = outcomeInfo;
            else if (info.kind === 'chart') quantState.opChartOutcome = outcomeInfo;
            else if (info.kind === 'quant-black-scholes' || info.kind === 'quant-binomial-american') quantState.opFormOutcome = outcomeInfo;
            else if (info.kind === 'quant-markowitz') quantState.mkwFormOutcome = outcomeInfo;
            else if (info.kind === 'quant-markowitz-ai') quantState.mkwAiOutcome = outcomeInfo;
            else if (info.kind === 'quant-backtest') quantState.btFormOutcome = outcomeInfo;
            else if (info.kind === 'portfolio-core') quantState.importOutcome = outcomeInfo;
            else if (info.kind === 'quant-risk/portfolio') quantState.riskFormOutcome = outcomeInfo;
            scheduleReconcile(quantState, reconcileQuant, 20);
        }
    }

    // Do not replace home-demo.js fetch handler on account.html
    if (pageTool !== 'home' && typeof root.fetch === 'function') {
        const baseFetch = root.fetch.bind(root);
        root.fetch = async function previewFetch(input, init) {
            const urlText = typeof input === 'string' ? input : (input && input.url) || '';
            const method = (init && init.method) || (input && typeof input !== 'string' && input.method) || 'GET';
            const info = classifyEndpoint(urlText, method, root.location?.href);

            if (info.isTelemetry) {
                recordOutcome(info, { outcome: 'suppressed', status: 200, retryable: false, reason: 'Suppressed in preview' }, { provenance: 'suppressed' });
                return new Response('{}', {
                    status: 200,
                    headers: { 'Content-Type': 'application/json' }
                });
            }

            try {
                const response = await baseFetch(input, init);
                if (!response.ok) {
                    const fail = classifyFailure(null, response);
                    recordOutcome(info, fail);
                    return response;
                }

                const meta = {};
                if (info.isPublicSnapshot && typeof response.clone === 'function') {
                    try {
                        const rows = await response.clone().json();
                        if (Array.isArray(rows)) {
                            meta.snapshotCount = rows.length;
                            const rawCandidates = rows
                                .map(r => [r?.generated_at, r?.quote_updated_at, r?.updated_at].find(v => typeof v === 'string' && v.trim() !== '') || '')
                                .filter(Boolean);
                            const validTimestamps = rawCandidates
                                .map(raw => parseStrictTimestamp(raw))
                                .filter(Number.isFinite);
                            if (validTimestamps.length) {
                                meta.snapshotOldestTs = new Date(Math.min(...validTimestamps)).toISOString();
                            } else if (rawCandidates.length) {
                                meta.snapshotOldestTs = rawCandidates[0].trim();
                            }
                            meta.provenance = rows.length ? 'cached' : 'unavailable';
                        }
                    } catch (_) {}
                }
                recordOutcome(info, { outcome: 'ok', status: response.status, retryable: false, reason: '' }, meta);
                return response;
            } catch (error) {
                const fail = classifyFailure(error, null);
                recordOutcome(info, fail);
                throw error;
            }
        };
    }

    root.SethiWayPreviewData = Object.assign({}, coreHelpers, {
        getPageTool: () => pageTool,
        getRequestLog: () => requestLog.slice(),
        getState: () => ({
            pageTool,
            macro: {
                snapshotAttempted: macroState.snapshotAttempted,
                snapshotLoaded: macroState.snapshotLoaded,
                snapshotOldestTs: macroState.snapshotOldestTs,
                snapshotTimestampState: macroState.snapshotTimestampState,
                coreOutcomes: Object.fromEntries(macroState.coreOutcomes),
                calendarOutcome: macroState.calendarOutcome,
                aiOutcome: macroState.aiOutcome
            },
            portfolio: {
                coreOutcomes: Object.fromEntries(portfolioState.coreOutcomes),
                labOutcomes: Object.fromEntries(portfolioState.labOutcomes)
            },
            stock: { ...stockState, pendingReconcile: undefined },
            quant: { ...quantState, pendingReconcile: undefined }
        }),
        reconcileNow: () => {
            if (pageTool === 'macro') reconcileMacro();
            else if (pageTool === 'portfolio') reconcilePortfolio();
            else if (pageTool === 'stock') reconcileStock();
            else if (pageTool === 'quant') reconcileQuant();
        }
    });
})(typeof globalThis !== 'undefined' ? globalThis : window);
