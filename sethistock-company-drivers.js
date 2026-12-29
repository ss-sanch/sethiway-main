// Revenue Drivers · loaded on demand from the Revenue card.
(() => {
    'use strict';
    const DRIVER_API = typeof API_URL === 'string' ? API_URL : 'https://sethistock-api.onrender.com';
    const PERIODS = ['quarterly', 'annual'];
    const MEMORY_TTL_MS = 30 * 60 * 1000;
    const MEMORY_MAX = 120;
    const MAX_PARALLEL = 3;
    const PREFETCH_PARALLEL = 2;
    const SUPPORTED = new Set(['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'NVDA', 'TSLA', 'NFLX', 'JPM', 'V']);

    // Phase 4B deliberately narrows the old Company Drivers surface to metrics that
    // explain revenue mix or the operating volume directly behind revenue. Generic
    // profitability/capital metrics now belong in Key Financial Metrics instead.
    const REVENUE_DRIVER_KEYS = {
        AAPL: ['iphone_revenue', 'services_revenue', 'wearables_home_accessories_revenue'],
        MSFT: ['intelligent_cloud_revenue', 'microsoft_cloud_revenue', 'gaming_revenue', 'azure_growth'],
        GOOGL: ['google_search_revenue', 'youtube_ads_revenue', 'google_cloud_revenue'],
        AMZN: ['aws_revenue', 'advertising_services_revenue', 'international_revenue'],
        META: ['family_of_apps_revenue', 'reality_labs_revenue', 'ad_impressions_growth', 'average_price_per_ad_growth'],
        NVDA: ['data_center_revenue', 'gaming_revenue', 'automotive_revenue'],
        TSLA: ['automotive_revenue', 'vehicle_deliveries', 'energy_storage_deployments'],
        NFLX: ['paid_memberships', 'average_revenue_per_membership', 'ad_tier_scale'],
        JPM: ['net_interest_income', 'deposits', 'loans'],
        V: ['payments_volume', 'processed_transactions', 'cross_border_volume_growth', 'payments_credentials']
    };

    let activeTicker = '';
    let activePeriod = 'quarterly';
    let requestId = 0;
    let controller = null;
    let metadataController = null;
    let latestRegistry = null;
    let latestCoverage = null;
    let prefetchGeneration = 0;
    const historyCache = new Map();
    const warming = new Map();
    const metaCache = new Map();

    const qs = (selector, root = document) => root.querySelector(selector);
    const qsa = (selector, root = document) => Array.from(root.querySelectorAll(selector));

    function canonicalTicker(value) {
        const symbol = String(value || '').trim().toUpperCase();
        return symbol === 'GOOG' ? 'GOOGL' : symbol;
    }

    function supportsTicker(value) {
        return SUPPORTED.has(canonicalTicker(value));
    }

    function escapeHtml(value) {
        return String(value ?? '')
            .replaceAll('&', '&amp;')
            .replaceAll('<', '&lt;')
            .replaceAll('>', '&gt;')
            .replaceAll('"', '&quot;')
            .replaceAll("'", '&#039;');
    }

    function finiteNumber(value) {
        // Null and blank disclosures must never be interpreted as a genuine zero.
        if (value == null || (typeof value === 'string' && !value.trim())) return null;
        const number = Number(value);
        return Number.isFinite(number) ? number : null;
    }

    function sourceLabel(sourceMode, observation) {
        const mode = String(sourceMode || observation?.extraction_method || '').toLowerCase();
        if (mode.includes('table')) return 'SEC filing table';
        if (mode.includes('derived')) return 'Derived SEC series';
        if (mode.includes('inline') || mode.includes('xbrl')) return 'Inline XBRL';
        return 'SEC filing';
    }

    function formatDate(value) {
        if (!value) return '';
        const date = new Date(`${String(value).slice(0, 10)}T00:00:00Z`);
        if (Number.isNaN(date.getTime())) return String(value);
        return new Intl.DateTimeFormat('en-GB', {
            day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC'
        }).format(date);
    }

    function compactNumber(value, maximumFractionDigits = 2) {
        const number = finiteNumber(value);
        if (number === null) return 'N/A';
        return new Intl.NumberFormat('en-GB', {
            notation: 'compact', maximumFractionDigits
        }).format(number);
    }

    function displayValue(metric, value) {
        const number = finiteNumber(value);
        if (number === null) return 'N/A';
        const format = metric?.display_format;
        const unit = String(metric?.unit || '').toLowerCase();
        if (format === 'percentage' || unit === 'percent') return `${number.toFixed(Math.abs(number) < 10 ? 1 : 0)}%`;
        if (format === 'currency' || unit === 'usd') {
            const sign = number < 0 ? '-' : '';
            return `${sign}$${compactNumber(Math.abs(number))}`;
        }
        if (format === 'multiple') return `${number.toFixed(1)}x`;
        const suffix = metric?.unit && !['count', 'usd'].includes(unit) ? ` ${metric.unit}` : '';
        return `${compactNumber(number)}${suffix}`;
    }

    function periodDate(row) {
        return row?.end || row?.instant || row?.report_date || null;
    }

    function comparablePrior(observations, latest) {
        const latestDate = new Date(`${periodDate(latest)}T00:00:00Z`);
        if (Number.isNaN(latestDate.getTime())) return null;
        const day = 24 * 60 * 60 * 1000;
        const target = latestDate.getTime() - 365.25 * day;
        // A missing quarter must not silently turn a comparison into QoQ or
        // a six-/nine-month change labelled as YoY.
        const toleranceDays = activePeriod === 'annual' ? 75 : 45;
        const latestType = String(latest?.period_type || '').toLowerCase();
        let best = null;
        let bestDistance = Infinity;
        for (const row of observations) {
            if (row === latest) continue;
            const type = String(row?.period_type || '').toLowerCase();
            if (latestType && type && type !== latestType) continue;
            if (row.start && latest.start) {
                const startDistance = Date.parse(latest.start) - Date.parse(row.start) - 365.25 * day;
                if (!Number.isFinite(startDistance) || Math.abs(startDistance) > toleranceDays * day) continue;
            }
            const dateValue = periodDate(row);
            if (!dateValue) continue;
            const date = new Date(`${dateValue}T00:00:00Z`).getTime();
            if (!Number.isFinite(date) || date >= latestDate.getTime()) continue;
            const distance = Math.abs(date - target);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = row;
            }
        }
        return bestDistance <= toleranceDays * day ? best : null;
    }

    function yoyChange(metric, observations) {
        if (!Array.isArray(observations) || observations.length < 2) return null;
        const latest = observations[observations.length - 1];
        const prior = comparablePrior(observations, latest);
        const current = finiteNumber(latest?.value);
        const previous = finiteNumber(prior?.value);
        if (current === null || previous === null) return null;
        if (metric?.display_format === 'percentage' || metric?.unit === 'percent') return { value: current - previous, suffix: 'pp' };
        if (previous <= 0) return null;
        return { value: ((current - previous) / Math.abs(previous)) * 100, suffix: '%' };
    }

    function changeText(change) {
        if (!change) return '—';
        const sign = change.value > 0 ? '+' : '';
        return `${sign}${change.value.toFixed(1)}${change.suffix}`;
    }

    function remember(map, key, value) {
        map.delete(key);
        map.set(key, { value, savedAt: Date.now() });
        while (map.size > MEMORY_MAX) map.delete(map.keys().next().value);
    }

    function recall(map, key) {
        const cached = map.get(key);
        if (!cached || Date.now() - cached.savedAt > MEMORY_TTL_MS) return null;
        return cached.value;
    }

    function json(url,signal) {
        const load=()=>network(url,signal);
        return window.readFiling ? window.readFiling(url,load,signal) : load();
    }
    async function network(url, signal) {
        if (typeof AbortSignal.timeout === 'function' && typeof AbortSignal.any === 'function') {
            const deadline = AbortSignal.timeout(75000);
            signal = signal ? AbortSignal.any([signal,deadline]) : deadline;
        }
        if (typeof fetchJsonWithRetry === 'function') return fetchJsonWithRetry(url, { signal }, 1);
        const response = await fetch(url, { signal });
        let payload = null;
        try { payload = await response.json(); } catch (_) {}
        if (!response.ok) {
            const error = new Error(payload?.detail || `Request failed (${response.status})`);
            error.status = response.status;
            throw error;
        }
        return payload;
    }

    function selectedMetrics(registry, coverage, requireVerified = true) {
        const ticker = canonicalTicker(registry?.ticker || activeTicker);
        const allowed = new Set(REVENUE_DRIVER_KEYS[ticker] || []);
        const coverageMap = new Map((coverage?.metrics || []).map(row => [row.key, row]));
        return (registry?.metrics || []).filter(metric => {
            if (!allowed.has(metric.key)) return false;
            return !requireVerified || coverageMap.get(metric.key)?.verified === true;
        });
    }

    async function getMetadata(ticker, signal) {
        const cached = recall(metaCache, ticker);
        if (cached) return cached;
        const [registry, coverage] = await Promise.all([
            json(`${DRIVER_API}/api/drivers/${encodeURIComponent(ticker)}`, signal),
            json(`${DRIVER_API}/api/drivers/${encodeURIComponent(ticker)}/coverage`, signal)
        ]);
        const value = { registry, coverage };
        remember(metaCache, ticker, value);
        return value;
    }

    async function getHistory(ticker, metricKey, period, signal) {
        const cacheKey = `${ticker}|${metricKey}|${period}`;
        const cached = recall(historyCache, cacheKey);
        if (cached) return cached;
        // A change of frequency may arrive while the idle prefetch is still running.
        if (warming.has(cacheKey)) return warming.get(cacheKey);
        const query = new URLSearchParams({ filings: '16', period, limit: '40' });
        const payload = await json(`${DRIVER_API}/api/drivers/${encodeURIComponent(ticker)}/history/${encodeURIComponent(metricKey)}?${query.toString()}`, signal);
        if (payload?.verified === false || payload?.ticker !== ticker || payload?.period !== period ||
            payload?.metric !== metricKey || !Array.isArray(payload.observations)) throw Error('History mismatch');
        remember(historyCache, cacheKey, payload);
        return payload;
    }

    async function mapConcurrent(items, limit, worker) {
        const results = new Array(items.length);
        let index = 0;
        async function runner() {
            while (index < items.length) {
                const current = index++;
                try { results[current] = await worker(items[current], current); }
                catch (error) { results[current] = { error }; }
            }
        }
        await Promise.all(Array.from({ length: Math.min(limit, items.length) }, () => runner()));
        return results;
    }

    async function prefetchPeriod(ticker, registry, coverage, period, generation) {
        const metrics = selectedMetrics(registry, coverage, true);
        if (!metrics.length) return;
        await mapConcurrent(metrics, PREFETCH_PARALLEL, async metric => {
            if (generation !== prefetchGeneration || activeTicker !== ticker) return null;
            const key = `${ticker}|${metric.key}|${period}`;
            if (activePeriod === period || warming.has(key)) return null;
            const request = getHistory(ticker, metric.key, period);
            warming.set(key, request);
            try { return await request; } finally { warming.delete(key); }
        });
    }

    function scheduleAdjacentPeriodPrefetch(ticker, registry, coverage, generation) {
        const run = () => prefetchPeriod(ticker, registry, coverage, 'annual', generation);
        if (typeof requestIdleCallback === 'function') requestIdleCallback(() => run().catch(() => null), { timeout: 1400 });
        else setTimeout(() => run().catch(() => null), 500);
    }

    const dialog = document.createElement('dialog');
    dialog.id = 'company-drivers';
    dialog.setAttribute('aria-labelledby', 'driver-view-title');
    dialog.innerHTML = `
        <div class="rd-head">
            <h2 id="driver-view-title"></h2>
            <div class="rd-switch" role="group" aria-label="Reporting frequency">
                <button data-driver-period="quarterly">Quarterly</button>
                <button data-driver-period="annual">Annual</button>
            </div>
            <button id="driver-close-button" aria-label="Close revenue drivers">×</button>
        </div>
        <div class="rd-scroll">
            <div id="driver-status" role="status"></div>
            <div class="rd-cards"></div>
            <div class="rd-panel" hidden>
                <div class="rd-tools">
                    <div class="rd-switch" role="group" aria-label="Chart view">
                        <button data-mode="stack">Segments</button><button data-mode="values">History</button>
                        <button data-mode="growth">YoY growth</button>
                        <button data-mode="mix">Revenue mix</button>
                    </div>
                    <button class="rd-expand" aria-label="Expand chart" aria-pressed="false"><svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3h5v5M17 3l-5 5M8 17H3v-5m0 5 5-5"/></svg></button>
                </div>
                <div class="rd-filter"></div><div class="rd-caption"></div>
                <div class="rd-chart" role="slider" tabindex="0" aria-label="Reporting period"></div>
                <div class="rd-key"></div>
                <div class="rd-note"></div>
                <details class="rd-sources">
                    <summary>Data &amp; sources</summary><div></div>
                </details>
            </div>
        </div>`;
    const css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = 'sethistock-drivers.css?v=sw78d';
    document.head.append(css);
    document.body.append(dialog);
    const el = selector => qs(selector, dialog);
    const esc = escapeHtml;
    const chart = el('.rd-chart');
    const colours = ['var(--rd-orange)','var(--rd-violet)','var(--rd-teal)','var(--rd-blue)'];
    const names = {
        aws_revenue:'AWS', advertising_services_revenue:'Advertising',
        google_search_revenue:'Google Search', youtube_ads_revenue:'YouTube ads',
        wearables_home_accessories_revenue:'Wearables, home & accessories'
    };
    const label = d => esc(names[d.metric.key] || d.metric.label.replace(/ Revenue$/i,''));
    const revenue = d => d.metric.key.endsWith('_revenue') && d.metric.unit === 'USD';
    const rate = d => d.metric.display_format === 'percentage' || d.metric.unit === 'percent';
    const tone = n => n > 0 ? 'up' : n < 0 ? 'down' : '';
    const stamp = d => Date.parse(d + 'T00:00:00Z');
    const shortDate = date => new Date(stamp(date)).toLocaleDateString('en-GB',
        {month: 'short', year:'numeric', timeZone:'UTC'});
    let series = [], selected = '', mode = 'values', totals = [], totalState = '';
    let inspect = null, index = 0, dates = [], previousFocus;
    const current = () => series.find(d => d.metric.key === selected && d.rows.length);
    const latest = d => d.rows.at(-1);
    const rowAt = (d, date) => d.rows.find(r => r.date === date);
    const pct = n => (100*n).toFixed(1) + '%';

    function normalise(metric, payload) {
        const rows = new Map();
        for (const row of payload.observations) {
            const date = periodDate(row), value = finiteNumber(row.value);
            if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isFinite(stamp(date)) || value === null) continue;
            if (activePeriod === 'quarterly' && row.period_type === 'annual') continue;
            if (activePeriod === 'annual' && row.period_type === 'quarter') continue;
            if (String(rows.get(date)?.filing_date || '') <= String(row.filing_date || '')) rows.set(date, {...row,date,value});
        }
        const sorted = [...rows.values()].sort((a,b) => a.date.localeCompare(b.date));
        // Point-in-time measures can have several disclosures within a year.
        const points = activePeriod === 'annual' && sorted.every(r => r.instant)
            ? [...new Map(sorted.map(r => [r.date.slice(0,4),r])).values()] : sorted;
        return points.map((row,i) => ({...row, change:yoyChange(metric,points.slice(0,i+1))}));
    }

    // Only selected disjoint product or reporting lines may be stacked.
    // For Amazon and Microsoft, compare one line against consolidated sales.
    const omitted=new Set();
    function groupFor(d) {
        if(activeTicker==='AMZN' && d.metric.key!=='international_revenue')
            return series.filter(item=>item.rows.length&&['aws_revenue','advertising_services_revenue'].includes(item.metric.key));
        return ['AAPL','GOOGL','META','NVDA'].includes(activeTicker)?series.filter(item=>item.rows.length&&revenue(item)):[d];
    }
    function mixAt(d, row) {
        if (!row?.start || !revenue(d)) return null;
        const total = totals.find(t => t.start === row.start && t.end === row.end &&
            t.unit === 'USD' && finiteNumber(t.value) > 0);
        if (!total) return null;
        const disjoint = ['AAPL','GOOGL','META','NVDA'].includes(activeTicker);
        const parts = (mode==='stack'?groupFor(d):disjoint ? series.filter(revenue) : [d]).flatMap(item => {
            const point = rowAt(item,row.date);
            if (!point || point.start !== total.start || point.value < 0 ||
                (point.unit_ref && point.unit_ref.toLowerCase() !== 'usd')) return [];
            return [{name:label(item), colour:item.colour, value:point.value}];
        });
        const rest = total.value - parts.reduce((sum,p) => sum+p.value,0);
        if (rest < 0 || !parts.some(p => p.colour === d.colour)) return null;
        if (rest) parts.push({name:'Other revenue',colour:'var(--rd-rest)',value:rest});
        return {parts,total};
    }

    function status() {
        const pending = series.some(d => d.loading);
        const failed = series.some(d => d.error);
        el('#driver-status').innerHTML = pending ? 'Loading filing data…' :
            failed ? 'Some figures could not be loaded. <button data-retry>Retry</button>' :
            current() ? '' : 'No comparable figures reported for this frequency.';
    }

    function cards() {
        const focus = document.activeElement?.dataset?.key;
        el('.rd-cards').innerHTML = series.map(d => {
            const r = latest(d);
            const active = selected === d.metric.key;
            return `<button data-key="${esc(d.metric.key)}" style="--ink:${d.colour}" aria-pressed="${active}" ${r?'':'disabled'}>
                <span class="rd-label"><i></i>${label(d)}</span>
                ${r ? `<span class="rd-number">${esc(displayValue(d.metric,r.value))}</span>
                <span class="rd-delta ${tone(r.change?.value)}">${r.change ? changeText(r.change)+' YoY' : 'No YoY'} </span>
                <span class="rd-date">${shortDate(r.date)}</span>` :
                `<span class="rd-date">${d.loading?'Loading…':d.error?'Unavailable':'No matching data'}</span>`}
            </button>`;
        }).join('');
        if (focus) el('[data-key="'+CSS.escape(focus)+'"]')?.focus({preventScroll:true});
    }

    function show() {
        if (!selected && series.length) selected=series[0].metric.key;
        if (!current() && !series.some(d => d.loading && d.metric.key === selected))
            selected = series.find(d => d.rows.length)?.metric.key || '';
        status();
        cards();
        const d = current();
        el('.rd-panel').hidden = !d;
        if (!d) return;
        const filters=el('.rd-filter');
        filters.replaceChildren();
        el('[data-mode=stack]').hidden=!revenue(d);
        if(!revenue(d)&&mode==='stack') mode='values';
        if (!revenue(d) && mode === 'mix') mode = 'values';
        el('[data-mode=mix]').hidden = !revenue(d);
        qsa('[data-mode]',dialog).forEach(b => b.setAttribute('aria-pressed',b.dataset.mode === mode));
        const list = mode === 'growth' ? series.filter(item => item.rows.length &&
            rate(item) === rate(d) && revenue(item) === revenue(d)) : [d];
        dates = [...new Set(list.flatMap(item => item.rows.map(r => r.date)))].sort();
        if (mode === 'growth') {
            // Leave genuine gaps intact but start at the first measurable comparison.
            const first = dates.findIndex(date => list.some(item => rowAt(item,date)?.change));
            if (first > 0) dates = dates.slice(first);
        }
        const plot = mode === 'growth' ? list.map(item => ({
            item, points: dates.map(date => rowAt(item,date)?.change?.value ?? null)
        })) : [{item:d,points:d.rows.map(r => r.value)}];
        const mixes = mode === 'mix' ? d.rows.map(r => mixAt(d,r)) : [];
        if(mode==='stack') {
            const group=groupFor(d);
            const labels=group.map(item=>({name:label(item),colour:item.colour}));
            labels.push({name:'Other revenue',colour:'var(--rd-rest)'});

            filters.innerHTML=labels.map((item,i)=>`<button ${series.some(item=>item.loading)?'disabled':''} data-part="${i}" style="--swatch:${item.colour}" aria-pressed="${!omitted.has(i)}">${item.name}</button>`).join('')+'<button data-all>Show all</button>';
            const rows=[];
            for(const row of d.rows) {
                const full=mixAt(d,row);
                const complete=full && group.every(item=>full.parts.some(p=>p.colour===item.colour));
                if(!full || (!complete && omitted.size && (!omitted.has(group.length) || group.some((item,i)=>!omitted.has(i) && !full.parts.some(p=>p.colour===item.colour))))) { mixes.push(null);continue; }
                const parts=full.parts.filter(part=>!omitted.has(labels.findIndex(l=>l.colour===part.colour)));
                const value=parts.reduce((n,p)=>n+p.value,0);
                const point={...row,value};
                rows.push(point);
                mixes.push({parts,total:{...full.total,value},change:yoyChange(d.metric,rows),share:value/full.total.value});
            }
            while(mixes.length && !mixes.at(-1)) { mixes.pop(); dates.pop(); }
            plot[0].points=mixes.map(m=>m?.total.value??null);
        }
        const empty = mode === 'mix' ? !mixes.some(Boolean) : !plot.some(s => s.points.some(Number.isFinite));
        const note = el('.rd-note');
        const ranked = series.filter(item => revenue(item) && latest(item)?.date === dates.at(-1) &&
            latest(item)?.start === latest(d).start && latest(item)?.change)
            .sort((a,b) => latest(b).change.value - latest(a).change.value);
        const lead = ranked.length>1 ? latest(ranked[0]).change.value - latest(ranked[1]).change.value : 0;
        note.innerHTML = mode==='stack' ? 'Toggle segments to recalculate revenue and YoY. Other revenue includes undisclosed lines. Gaps indicate missing comparable figures.' + (activeTicker==='AMZN'?' International is a separate geographic view.':'') : mode === 'mix' ?
            (['AMZN','MSFT'].includes(activeTicker) ? 'These categories overlap. Each is shown separately against total revenue.' :
            'Other revenue includes any lines without matching figures for the period.') :
            mode === 'growth' && rate(d) ? 'Year-on-year change in percentage points. Only percentage measures are compared.' :
            revenue(d) && !series.some(item => item.loading) && lead >= 0.1 && latest(ranked[0]).change.value > 0 ?
            `<b>${label(ranked[0])}</b> led the displayed segments in ${shortDate(dates.at(-1))}, ${lead.toFixed(1)} percentage points ahead of ${label(ranked[1])}.` : '';
        draw(plot,mixes,empty);
        sources(d);
    }

    function sources(d) {
        const link = r => /^https:\/\/(www\.)?sec\.gov\//i.test(r.source_url)
            ? `<a href="${esc(r.source_url)}" target="_blank" rel="noopener noreferrer">Filing ↗</a>` : '—';
        el('.rd-sources div').innerHTML = `<p>${esc(d.metric.label)} · ${esc(sourceLabel(d.payload.source_mode,latest(d)))}
            ${d.payload.cache_state ? ' · Cache: '+esc(d.payload.cache_state) : ''}
            ${d.payload.cache_synced_at ? ' ('+esc(formatDate(d.payload.cache_synced_at))+')' : ''}</p>
            <table><thead><tr><th>Period end</th><th>Value</th><th>YoY</th><th>SEC</th></tr></thead>
            <tbody>${d.rows.slice().reverse().map(r => `<tr><td>${formatDate(r.date)}${r.derived?' (derived)':''}</td>
                <td>${esc(displayValue(d.metric,r.value))}</td><td>${changeText(r.change)}</td><td>${link(r)}</td></tr>`).join('')}</tbody></table>
            ${['stack','mix'].includes(mode)?'Totals use SEC Company Facts in USD for matching start and end dates.':''}`;
    }
    // Keep the time axis continuous. Do not connect missing reporting periods.
    function draw(plot,mixes,empty) {
        inspect = null;
        const stack=mode==='stack';
        const d = current(), growth = mode === 'growth', mix = mode === 'mix';
        const key = el('.rd-key'), caption = el('.rd-caption');
        chart.hidden = empty;
        if (empty) {
            chart.replaceChildren();
            key.innerHTML = '';
            caption.innerHTML = !mix && !stack ? 'No matching prior-year figures.' :
                totalState === 'loading' ? 'Matching company totals…' :
                totalState === 'failed' ? 'Company totals unavailable. <button data-retry>Retry</button>' :
                'No total matches the reported dates and currency.';
            return;
        }
        const width = Math.max(210,chart.clientWidth), height = chart.clientHeight;
        const left = width < 460 ? 48 : 69, right = width-6, top = 12, bottom = height-34;
        const values = plot.flatMap(s => s.points).filter(Number.isFinite);
        const raw = (Math.max(0,...values)-Math.min(0,...values))/4 || 1;
        const scale = 10**Math.floor(Math.log10(raw));
        const step = mix ? 25 : [1,1.5,2,2.5,3,4,5,6,8,10].find(t => t*scale >= raw)*scale;
        const min = mix ? 0 : Math.floor(Math.min(0,...values)/step)*step;
        const max = mix ? 100 : Math.ceil(Math.max(0,...values)/step)*step || (min<0?0:step);
        const y = v => bottom-(bottom-top)*(v-min)/(max-min);
        const times = dates.map(stamp), period = (activePeriod==='annual'?365.25:91.31)*86400000;
        const span = times.at(-1)-times[0]+period;
        const slot = (right-left)*period/span, bar = Math.max(2,Math.min(76,slot*.68));
        const x = i => left+slot/2+(right-left)*(times[i]-times[0])/span;
        const suffix = rate(d) ? 'pp' : '%';
        const tick = v => growth ? Number(v.toFixed(2))+suffix : mix ? v+'%' :
            (d.metric.unit==='USD'?'$':'')+compactNumber(v,2)+(rate(d)?'%':'');
        let svg = '';
        for (let k=0;k<=Math.round((max-min)/step);k++) {
            const v=min+k*step, cy=y(v);
            svg += `<path d="M${left} ${cy}H${right}" class="rd-rule" ${v?'stroke-dasharray="3 4"':''}/>
                <text x="${left-8}" y="${cy+4}" text-anchor="end">${tick(v)}</text>`;
        }
        let last = Infinity;
        const marker = i => Math.min(right-(width<460?26:32),Math.max(left+18,x(i)));
        for (let i=dates.length-1;i>=0;i--) {
            const cx = marker(i);
            if (last-cx < (width<460?67:84)) continue;
            svg += `<text x="${cx}" y="${height-8}" text-anchor="middle">${shortDate(dates[i])}</text>`;
            last=cx;
        }
        if (growth) {
            for (const {item,points} of plot) {
                let path='', dots='';
                points.forEach((v,i) => {
                    if (v===null) return;
                    const join = i && points[i-1]!==null && times[i]-times[i-1]<period*1.5;
                    path += (join?'L':'M')+x(i)+' '+y(v);
                    dots += `<circle data-point="${i}" cx="${x(i)}" cy="${y(v)}" r="${width<460?2.3:3.4}" fill="${item.colour}"/>`;
                });
                svg += `<path fill="none" stroke="${item.colour}" stroke-width="${item===d?3.5:2.3}" stroke-linejoin="round" d="${path}"/>${dots}`;
            }
        } else {
            dates.forEach((_,i) => {
                const parts = mix || stack ? mixes[i]?.parts || [] : [{colour:d.colour,value:values[i]}];
                let base=0;
                for (const p of parts) {
                    const val = mix ? p.value/mixes[i].total.value*100 : p.value;
                    const a=y(base), b=y(base+val);
                    svg += `<rect x="${x(i)-bar/2}" y="${Math.min(a,b)}" width="${bar}" height="${Math.abs(a-b)}"
                        rx="${mix||stack?1:Math.min(5,bar/5)}" data-bar="${i}" fill="${p.colour}"/>`;
                    base+=val;
                }
            });
        }
        chart.innerHTML = `<svg aria-hidden="true" width="100%" height="100%"><g class="rd-series">${svg}</g>
            <path class="rd-cursor" d="M0 ${top}V${bottom}"/></svg>`;
        chart.setAttribute('aria-valuemin',1);
        chart.setAttribute('aria-valuemax',dates.length);
        const entry = (name,value,colour) => `<span style="--ink:${colour}"><i></i>${name} <b>${value}</b></span>`;
        inspect = i => {
            index = Math.max(0,Math.min(dates.length-1,i));
            const date=dates[index], r=rowAt(d,date), group=mixes[index];
            const value = mix || stack ? (group ? displayValue(d.metric,group.total.value) : '—') :
                (growth ? changeText(r?.change) : r ? displayValue(d.metric,r.value) : '—');
            const heading = stack ? (omitted.size?'Selected revenue':'Total revenue') : growth ? 'Year-on-year change' : mix ? 'Total revenue' : esc(d.metric.label);
            const readout = growth || (!mix && !stack && r === latest(d)) ? '' : ` <strong>${esc(value)}</strong>`;
            caption.innerHTML = `<span>${heading}${readout}</span><span>${formatDate(date)}</span>`;
            const prior = r && comparablePrior(d.rows,r);
            const comparison = prior ? `${shortDate(prior.date)} <b>${esc(displayValue(d.metric,prior.value))}</b>` : 'Prior year unavailable';
            key.innerHTML = stack ? group ? `<strong class="${tone(group.change?.value)}">${changeText(group.change)} YoY</strong> · ${pct(group.share)} of revenue`+group.parts.map(p=>entry(p.name,displayValue(d.metric,p.value),p.colour)).join('') : 'Matching total unavailable' : growth ? plot.map(s => entry(label(s.item),changeText(rowAt(s.item,date)?.change),s.item.colour)).join('') :
                mix ? group ? group.parts.map(p => entry(p.name,pct(p.value/group.total.value),p.colour)).join('') : 'Matching total unavailable' :
                `<span>${comparison}${r === latest(d) ? '' : ` · <b class="${tone(r?.change?.value)}">${changeText(r?.change)} YoY</b>`}</span>
                <span>${r?.derived?'Derived from filings':esc(d.metric.description || '')}</span>`;
            el('.rd-cursor').setAttribute('transform','translate('+x(index)+' 0)');
            qsa('[data-bar]',chart).forEach(rect => rect.classList.toggle('rd-hot',Number(rect.dataset.bar)===index));
            qsa('[data-point]',chart).forEach(dot => dot.classList.toggle('rd-hot',Number(dot.dataset.point)===index));
            chart.setAttribute('aria-valuenow',index+1);
            chart.setAttribute('aria-valuetext',caption.textContent+' '+value+' '+key.textContent);
        };
        chart.onpointermove = chart.onpointerdown = e => {
            const cx=e.clientX-chart.getBoundingClientRect().left;
            const nearest=dates.reduce((j,_,i)=>Math.abs(x(i)-cx)<Math.abs(x(j)-cx)?i:j,0);
            if (nearest!==index) inspect?.(nearest);
        };
        chart.onpointerleave = e => { if(e.pointerType==='mouse') inspect?.(dates.length-1); };
        inspect(dates.length-1);
    }

    chart.onkeydown = e => {
        const next = {ArrowRight:index+1,ArrowLeft:index-1,Home:0,End:dates.length-1}[e.key];
        if (Number.isInteger(next)) { e.preventDefault(); inspect?.(next); }
    };
    let frame;
    new ResizeObserver(() => {
        cancelAnimationFrame(frame);
        frame=requestAnimationFrame(() => {
            if (dialog.open && current() && !chart.hidden) {
                const prev=index;
                show();
                inspect?.(prev);
            }
        });
    }).observe(chart);

    function syncPeriodButtons() {
        qsa('[data-driver-period]',dialog).forEach(b => b.setAttribute('aria-pressed',b.dataset.driverPeriod===activePeriod));
    }

    function reset() {
        requestId++;
        controller?.abort();
        metadataController?.abort();
        omitted.clear(); series=[]; totals=[]; inspect=null; totalState='';
        el('.rd-cards').replaceChildren();
        el('.rd-panel').hidden=true;
        el('.rd-sources').open=false;
        el('.rd-scroll').scrollTop=0;
    }

    async function renderDrivers(ticker, registry, coverage, period) {
        reset();
        const id=requestId;
        controller=new AbortController();
        const signal=controller.signal;
        activePeriod=period;
        syncPeriodButtons();
        const metrics=selectedMetrics(registry,coverage).sort((a,b) =>
            REVENUE_DRIVER_KEYS[ticker].indexOf(a.key) - REVENUE_DRIVER_KEYS[ticker].indexOf(b.key));
        series=metrics.map(metric => ({metric, rows:[], loading:true,
            colour:colours[REVENUE_DRIVER_KEYS[ticker].indexOf(metric.key)]}));
        show();
        // Prefer the first business line, but never block on a slow disclosure.
        let grace;
        const fallback = () => {
            if (id !== requestId || current()) return;
            const ready = series.find(d => d.rows.length);
            if (ready) { selected = ready.metric.key; show(); }
        };
        if (series.some(revenue)) {
            totalState='loading';
            const url=DRIVER_API+'/api/sec/'+ticker+'/fundamentals/series?period='+period+'&metrics=revenue&limit=40';
            const cached = recall(historyCache,url);
            (cached ? Promise.resolve(cached) : json(url,signal)).then(data => {
                if (requestId!==id) return;
                const rev=data?.metrics?.revenue;
                if (data.ticker!==ticker || data.period!==period || rev?.unit!=='USD' || !Array.isArray(rev.series)) throw Error();
                if (!cached) remember(historyCache,url,data);
                totals=rev.series;
                totalState='ready';
            }).catch(() => { if(requestId===id) totalState='failed'; })
              .finally(() => { if(requestId===id && ['stack','mix'].includes(mode)) show(); });
        }
        await mapConcurrent(series,MAX_PARALLEL,async d => {
            if (id!==requestId) return;
            try {
                const payload=await getHistory(ticker,d.metric.key,period,signal);
                if (id!==requestId) return;
                d.payload=payload;
                d.rows=normalise(d.metric,payload);
            } catch (_) { d.error=true; }
            if (id!==requestId) return;
            d.loading=false;
            show();
            if (!current() && d.rows.length && !grace) grace = setTimeout(fallback, 2200);
        });
        clearTimeout(grace);
    }

    async function loadCompanyDrivers(ticker) {
        const symbol=canonicalTicker(ticker);
        if (!supportsTicker(symbol)) { closeDrivers(); return false; }
        reset();
        activeTicker=symbol;
        dialog.dataset.expectedTicker=symbol;
        latestRegistry=latestCoverage=null;
        const id=requestId, generation=++prefetchGeneration;
        el('h2').textContent=symbol+' Revenue Drivers';
        el('#driver-status').textContent='Loading '+symbol+' filings…';
        metadataController=new AbortController();
        try {
            const {registry,coverage}=await getMetadata(symbol,metadataController.signal);
            if (id!==requestId) return;
            if (canonicalTicker(registry.ticker)!==symbol || canonicalTicker(coverage.ticker)!==symbol) throw Error();
            latestRegistry=registry;
            latestCoverage=coverage;
            el('h2').textContent=(registry.company || symbol)+' Revenue Drivers';
            await renderDrivers(symbol,registry,coverage,activePeriod);
            if (generation===prefetchGeneration && activePeriod==='quarterly')
                scheduleAdjacentPeriodPrefetch(symbol,registry,coverage,generation);
        } catch (_) {
            if (generation===prefetchGeneration) el('#driver-status').innerHTML='Filings unavailable. <button data-retry>Retry</button>';
        }
    }

    function closeDrivers() {
        reset();
        prefetchGeneration++;
        activeTicker='';
        latestRegistry=latestCoverage=null;
        if (dialog.open) dialog.close();
        document.body.classList.remove('rd-open');
        previousFocus?.focus?.({preventScroll:true});
    }

    async function openDrivers(ticker) {
        const symbol=canonicalTicker(ticker || (typeof state==='object' && state.ticker));
        if (!supportsTicker(symbol)) return false;
        if (!dialog.open) {
            previousFocus=document.activeElement;
            dialog.showModal();
            document.body.classList.add('rd-open');
        }
        dialog.classList.remove('rd-wide');
        el('.rd-expand').setAttribute('aria-pressed','false');
        el('.rd-expand').setAttribute('aria-label','Expand chart');
        activePeriod='quarterly'; selected=''; omitted.clear(); mode='stack';
        syncPeriodButtons();
        el('#driver-close-button').focus();
        await loadCompanyDrivers(symbol);
        return true;
    }

    window.addEventListener('sethistock:analysis-start', () => { if (dialog.open) closeDrivers(); });
    dialog.oncancel=e => {e.preventDefault();closeDrivers();};
    dialog.onclick=e => {
        const b=e.target.closest('button');
        if (!b) {
            const rect=dialog.getBoundingClientRect();
            if (e.target===dialog && (e.clientX<rect.left || e.clientX>rect.right ||
                e.clientY<rect.top || e.clientY>rect.bottom)) closeDrivers();
            return;
        }
        if (b.id==='driver-close-button') return closeDrivers();
        if (b.dataset.driverPeriod) {
            if (activePeriod!==b.dataset.driverPeriod) window.SethiStockCompanyDrivers.setPeriod(b.dataset.driverPeriod);
            return;
        }
        if (b.hasAttribute('data-retry')) return loadCompanyDrivers(activeTicker);
        if (b.matches('.rd-expand')) {
            const wide=dialog.classList.toggle('rd-wide');
            b.setAttribute('aria-pressed',wide);
            b.setAttribute('aria-label',wide?'Restore chart':'Expand chart');
            return;
        }
        if(b.hasAttribute('data-part')){
            if(series.some(item=>item.loading)) return;
            const i=Number(b.dataset.part);
            if(omitted.has(i)) omitted.delete(i);
            else if(omitted.size<groupFor(current()).length) omitted.add(i);
            show();
            el('[data-part="'+i+'"]')?.focus({preventScroll:true});
            return;
        }
        if(b.hasAttribute('data-all')||b.dataset.key) omitted.clear();
        if (b.dataset.mode) mode=b.dataset.mode;
        if (b.dataset.key) selected=b.dataset.key;
        show();
    };
    window.SethiStockCompanyDrivers = {
        warm(ticker) {
            const symbol=canonicalTicker(ticker);
            if(supportsTicker(symbol)) getMetadata(symbol).catch(()=>{});
        },
        get ticker() { return activeTicker; },
        get period() { return activePeriod; },
        get verifiedCount() { return latestCoverage?.verified_count || 0; },
        supports: supportsTicker,
        open: openDrivers,
        close: closeDrivers,
        load: loadCompanyDrivers,
        setPeriod(period) {
            if (!PERIODS.includes(period)) return Promise.resolve(null);
            activePeriod = period;
            syncPeriodButtons();
            if (!activeTicker || !latestRegistry || !latestCoverage) return Promise.resolve(null);
            return renderDrivers(activeTicker, latestRegistry, latestCoverage, period);
        }
    };
})();
