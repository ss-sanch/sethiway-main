(() => {
    const el = id => document.getElementById(id);
    const make = (tag, text) => {
        const node = document.createElement(tag);
        node.textContent = text;
        return node;
    };
    const fmt = new Intl.NumberFormat('en-GB', {maximumFractionDigits:2, minimumFractionDigits:2});
    const short = date => new Date(date).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
    const indices = [['^GSPC','S&P 500'],['^IXIC','Nasdaq Composite'],['^FTSE','FTSE 100'],['^DJI','Dow Jones']];
    let controller;
    const trends = new Map();
    function spark(series) {
        const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
        svg.setAttribute('aria-hidden','true');
        svg.setAttribute('viewBox','0 0 100 38');
        svg.setAttribute('preserveAspectRatio','none');
        const values = series.slice(-22).map(row => row[1]);
        const lo = Math.min(...values), span = Math.max(...values) - lo;
        const path = values.map((v,i) => (i ? 'L' : 'M') + 100*i/(values.length-1) + ',' + (span ? 34-30*(v-lo)/span : 19)).join(' ');
        const id = 'line' + (++spark.count);
        svg.style.color = values.at(-1) >= values[0] ? 'var(--up)' : 'var(--down)';
        svg.innerHTML = `<defs><linearGradient id="${id}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".23"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
            <path d="${path} L100 38 H0Z" fill="url(#${id})"/><path d="${path}" stroke="currentColor" stroke-width="1.8" vector-effect="non-scaling-stroke" stroke-linejoin="round" fill="none"/>`;
        return svg;
    }
    spark.count = 0;
    const getDateUtils = () => window.SethiWayDateUtils || {
        parseIsoDay: v => (typeof v === 'string' && /^\d{4}-\d{2}-\d{2}/.test(v) ? v.slice(0, 10) : null),
        utcToday: (nowMs = Date.now()) => new Date(nowMs).toISOString().slice(0, 10),
        isStaleDay: () => false
    };
    const validSeries = rows => {
        if (!Array.isArray(rows) || rows.length < 2) return false;
        const { parseIsoDay, utcToday } = getDateUtils();
        const today = utcToday();
        const prev = rows.at(-2), last = rows.at(-1);
        if (!Array.isArray(prev) || !Array.isArray(last)) return false;
        const prevDay = parseIsoDay(prev[0]), lastDay = parseIsoDay(last[0]);
        return Boolean(prevDay && lastDay && lastDay <= today &&
            Number.isFinite(prev[1]) && prev[1] > 0 &&
            Number.isFinite(last[1]) && last[1] > 0);
    };
    const CACHE_TTL_MS = 300000;
    const STALE_CACHE_TTL_MS = 30000;
    const MAX_CONCURRENT = 3;
    let sessionId = 0;
    let activePool = { id: 0, active: 0, queue: [] };

    function pumpQueue(pool = activePool) {
        while (pool.id === sessionId && pool.active < MAX_CONCURRENT && pool.queue.length) {
            const job = pool.queue.shift();
            if (job.session !== sessionId || job.signal.aborted) {
                job.resolve(null);
                continue;
            }
            pool.active++;
            Promise.resolve()
                .then(() => job.signal.aborted ? null : window.homeCloses(job.symbol, job.signal, job.force ? { force: true } : undefined))
                .catch(() => null)
                .then(rows => job.resolve(rows))
                .finally(() => {
                    pool.active = Math.max(0, pool.active - 1);
                    if (pool.id === sessionId) pumpQueue(pool);
                });
        }
    }

    function drainQueue() {
        const pending = activePool.queue;
        activePool = { id: sessionId, active: 0, queue: [] };
        for (const job of pending) job.resolve(null);
    }

    function historyFor(symbol, options = {}) {
        const force = Boolean(options && options.force);
        if (!controller || controller.signal.aborted) return Promise.resolve(null);
        const mySession = sessionId;
        const pool = activePool;
        const signal = controller.signal;
        const { utcToday, isStaleDay } = getDateUtils();
        const today = utcToday();
        const cached = trends.get(symbol);
        if (!force && cached) {
            if (cached.pending) return cached.promise;
            if (cached.today === today && Date.now() >= cached.fetchedAt && Date.now() < cached.expires) {
                return cached.promise;
            }
            trends.delete(symbol);
        }
        const entry = { pending: true, promise: null, today, fetchedAt: 0, expires: 0 };
        const promise = new Promise(resolve => {
            const job = { symbol, session: mySession, signal, force, resolve };
            if (force) pool.queue.unshift(job);
            else pool.queue.push(job);
            pumpQueue(pool);
        }).then(rows => {
            const ok = mySession === sessionId && !signal.aborted && validSeries(rows);
            if (!ok) {
                if (mySession === sessionId && trends.get(symbol) === entry) trends.delete(symbol);
                return null;
            }
            const nowMs = Date.now();
            const stale = isStaleDay(rows.at(-1)[0], nowMs);
            entry.pending = false;
            entry.today = utcToday(nowMs);
            entry.fetchedAt = nowMs;
            entry.expires = nowMs + (stale ? STALE_CACHE_TTL_MS : CACHE_TTL_MS);
            return rows;
        });
        entry.promise = promise;
        trends.set(symbol, entry);
        return promise;
    }

    window.homeSpark = async (symbol, row, preview) => {
        await Promise.resolve();
        if (preview || !row.isConnected || !controller || !/^[A-Z0-9.^-]{1,20}$/.test(symbol) ||
            [...row.parentNode.children].indexOf(row) >= 7) return;
        if (navigator.connection?.saveData) return;
        // Quotes and portfolio history take priority over decorative trends.
        const mySession = sessionId;
        const myController = controller;
        await new Promise(resolve => setTimeout(resolve, 350));
        if (mySession !== sessionId || !row.isConnected || myController.signal.aborted || row.querySelector('svg')) return;
        const data = await historyFor(symbol);
        if (mySession !== sessionId || !validSeries(data) || !row.isConnected || myController.signal.aborted || row.querySelector('svg')) return;
        const trend = spark(data);
        const endDate = data.at(-1)[0];
        const stale = getDateUtils().isStaleDay(endDate);
        row.title = (stale ? 'Stale trend · ' : 'Trend · ') + 'up to 22 sessions ending ' + short(endDate);
        if (row.querySelector('.text-red-700')) trend.style.color = 'var(--down)';
        else if (row.querySelector('.text-emerald-700')) trend.style.color = 'var(--up)';
        row.lastElementChild.before(trend);
    };

    function marketStrip() {
        const strip = el('markets');
        strip.replaceChildren();
        indices.forEach(([symbol, label]) => {
            const card = make('article', '');
            card.dataset.symbol = symbol;
            card.dataset.state = 'loading';
            const heading = make('b', label);
            const value = make('strong', '—');
            const status = make('small', 'Loading closes…');
            const change = make('span', '');
            change.hidden = true;
            const retryBtn = make('button', 'Retry');
            retryBtn.type = 'button';
            retryBtn.className = 'market-retry';
            retryBtn.hidden = true;
            retryBtn.setAttribute('aria-label', 'Retry ' + label + ' closes');
            card.append(heading, value, status, change, retryBtn);
            strip.append(card);

            const state = { symbol, label, card, value, status, change, retryBtn, sparkEl: null, lastGood: null, inFlight: false };
            const load = async (force = false, fromUser = false) => {
                if (state.inFlight || !controller) return;
                const mySession = sessionId;
                const myController = controller;
                state.inFlight = true;
                card.setAttribute('aria-busy', 'true');
                retryBtn.hidden = true;
                if (state.lastGood) {
                    status.textContent = 'Refreshing… · Close ' + short(state.lastGood.date);
                } else {
                    card.dataset.state = 'loading';
                    value.textContent = '—';
                    change.hidden = true;
                    status.textContent = 'Loading closes…';
                }
                const rows = await historyFor(symbol, { force });
                if (mySession !== sessionId || myController.signal.aborted || !card.isConnected) return;
                state.inFlight = false;
                card.removeAttribute('aria-busy');
                if (!validSeries(rows)) {
                    if (state.lastGood) {
                        card.dataset.state = 'stale';
                        status.textContent = 'Refresh failed · Close ' + short(state.lastGood.date);
                        card.title = 'Refresh failed. Showing last valid close from ' + short(state.lastGood.date) + '.';
                    } else {
                        card.dataset.state = 'error';
                        value.textContent = '—';
                        change.hidden = true;
                        if (state.sparkEl) {
                            state.sparkEl.remove();
                            state.sparkEl = null;
                        }
                        status.textContent = 'Closes unavailable';
                        card.title = label + ' closes could not be loaded.';
                    }
                    retryBtn.hidden = false;
                    if (fromUser) retryBtn.focus();
                    return;
                }
                const [date, price] = rows.at(-1);
                const move = (price / rows.at(-2)[1] - 1) * 100;
                const stale = getDateUtils().isStaleDay(date);
                state.lastGood = { date, price, move };
                value.textContent = fmt.format(price);
                change.textContent = (move > 0 ? '+' : '') + move.toFixed(2) + '%';
                change.className = move < 0 ? 'fall' : 'rise';
                change.hidden = false;
                const line = spark(rows);
                line.style.color = move < 0 ? 'var(--down)' : 'var(--up)';
                if (state.sparkEl) state.sparkEl.replaceWith(line);
                else retryBtn.before(line);
                state.sparkEl = line;
                if (stale) {
                    card.dataset.state = 'stale';
                    status.textContent = 'Stale close · ' + short(date);
                    card.title = 'Older than expected daily close · last available ' + short(date) + ' · up to 22 sessions';
                    retryBtn.hidden = false;
                } else {
                    card.dataset.state = 'ready';
                    status.textContent = 'Close · ' + short(date);
                    card.title = 'Daily change at last available close (' + short(date) + ') · up to 22 sessions';
                    retryBtn.hidden = true;
                }
            };
            retryBtn.addEventListener('click', () => load(true, true));
            load(false, false);
        });
    }
    const releases = {
        10:['inflation','US CPI'], 356:['inflation','UK CPI'], 254:['inflation','Euro area inflation'],
        46:['inflation','US producer prices'], 322:['rates','ECB rate decision'],
        295:['rates','Bank of England rate decision'], 50:['jobs','US payrolls']
    };
    let calendarRequest;
    window.homeCalendar = async (topics, userId) => {
        calendarRequest?.abort();
        const list = el('releases');
        list.replaceChildren();
        window.HomeBrief?.macro(topics.length ? 'Calendar unavailable.' : 'Choose macro topics.');
        if (!topics.length || userId === 'member-preview') return;
        const request = calendarRequest = new AbortController();
        try {
            const result = await fetch('https://sethimacro.sethiway.com/api/calendar-timeline', {
                signal: AbortSignal.any([request.signal,AbortSignal.timeout(12000)])
            });
            if (!result.ok) throw Error();
            const {future} = await result.json();
            if (request.signal.aborted) return;
            const today = new Date().toISOString().slice(0,10);
            const matches = future.filter(e => releases[e.release_id] && topics.includes(releases[e.release_id][0]) &&
                typeof e.date === 'string' && /^\d{4}-\d\d-\d\d/.test(e.date) && isFinite(Date.parse(e.date)) && e.date.slice(0,10)>=today)
                .sort((a,b) => Date.parse(a.date)-Date.parse(b.date)).slice(0,3);
            window.HomeBrief?.macro(matches.map(e => releases[e.release_id][1]+' '+e.date.slice(0,10)).join(' / ') || 'No upcoming topic releases.');
            for (const e of matches) {
                const li = make('li','');
                li.append(make('time',short(e.date)),make('b',releases[e.release_id][1]));
                list.append(li);
            }
            if (!matches.length) list.append(make('li','No upcoming releases found for your topics.'));
        } catch {
            if (!request.signal.aborted) list.replaceChildren(make('li','Calendar unavailable. Your topics are below.'));
        }
    };
    function position(trigger, menu) {
        const target = el(menu);
        target.addEventListener('beforetoggle', () => {
            const {bottom, right} = el(trigger).getBoundingClientRect();
            target.style.top = Math.max(8,Math.min(innerHeight-220,bottom+7)) + 'px';
            target.style.left = Math.max(8,Math.min(right-244,innerWidth-252)) + 'px';
        });
    }
    position('profile-trigger','profile-menu');
    position('quick','quick-panel');

    function welcome(user) {
        const bar = el('welcome');
        bar.hidden = true;
        if (!user || window.SethiWayMembers.readWatchlist().length ||
            el('paper-value').textContent !== '£0') return;
        const key = 'sw-welcome:' + user.id;
        try { if (localStorage.getItem(key)) return; } catch {}
        bar.hidden = false;
        const dismiss = () => {
            bar.hidden = true;
            try { localStorage.setItem(key,'done'); } catch {}
        };
        el('dismiss-welcome').onclick = dismiss;
        for (const [id, field] of [['first-ticker','workspace-ticker'],['first-portfolio','paper-edit'],['first-pins','customise-workspace']]) {
            el(id).onclick = () => {
                const target = el(field);
                if (target.closest('[hidden]')) {
                    if (!el('workspace-modules').hasAttribute('data-editing')) el('customise-workspace').click();
                    target.closest('[data-module]').querySelector('[data-module-settings] input').focus();
                    return;
                }
                if (id==='first-pins') {
                    if (!el('workspace-modules').hasAttribute('data-editing')) target.click();
                    const tools = el('tool-controls').closest('details');
                    tools.open = true;
                    tools.querySelector('summary').focus();
                } else if (id==='first-portfolio') target.click();
                else target.focus();
                dismiss();
            };
        }
    }
    window.stopHome = () => {
        el('profile-menu').hidePopover?.();
        el('profile-trigger').hidden = true;
        el('profile-email').textContent = '';
        el('welcome').hidden = true;
        sessionId++;
        controller?.abort();
        calendarRequest?.abort();
        trends.clear();
        drainQueue();
        el('recent').replaceChildren();
        el('markets').replaceChildren();
        el('positions').open = false;
        window.stopHomePortfolio?.();
    };
    function openShortcut() {
        if (el('workspace').hidden) return;
        el('profile-menu').hidePopover?.();
        const section = location.hash.slice(1);
        const key = section === 'watchlist' ? 'stocks' : section === 'portfolio' ? 'portfolio' : '';
        if (!key && section !== 'customise') return;
        const panel = key && document.querySelector('[data-module="' + key + '"]');
        const edit = el('customise-workspace');
        const hidden = panel && panel.querySelector('[data-module-content]').hidden;
        if ((!key || hidden) && !el('workspace-modules').hasAttribute('data-editing')) edit.click();
        const target = !key ? edit : hidden ? panel.querySelector('input') : panel.querySelector('h2');
        if (target.tagName === 'H2') target.tabIndex = -1;
        target.focus({preventScroll:true});
        target.scrollIntoView({block:'center'});
    }
    addEventListener('hashchange',openShortcut);
    el('profile-menu').addEventListener('click',event => {
        if (event.target.hash === location.hash && location.hash) openShortcut();
    });
    window.startHome = user => {
        sessionId++;
        controller?.abort();
        trends.clear();
        drainQueue();
        controller = new AbortController();
        const now = new Date();
        const name = String(user?.user_metadata?.first_name || user?.user_metadata?.full_name || user?.user_metadata?.name || '').trim().split(/\s+/)[0];
        const greeting = now.getHours()<12 ? 'Good morning' : now.getHours()<18 ? 'Good afternoon' : 'Good evening';
        const input = el('personal-name');
        const nicknameKey = 'sw-first-name:' + user?.id;
        input.value = '';
        if (user) try { input.value = localStorage.getItem(nicknameKey) || ''; } catch {}
        function greet() {
            const chosen = input.value.trim() || name;
            el('hello').textContent = greeting + (chosen ? ', ' + chosen.slice(0,30) : '');
        }
        greet();
        el('profile-trigger').hidden = !user;
        el('profile-trigger').textContent = (name || user?.email || 'Me').slice(0,1).toUpperCase();
        el('profile-email').textContent = user?.email || 'Signed in';
        welcome(user);
        requestAnimationFrame(openShortcut);
        input.oninput = () => {
            greet();
            if (user) try { localStorage.setItem(nicknameKey, input.value.trim()); } catch {
                el('workspace-save-status').textContent = 'Your browser could not save this name.';
            }
        };
        el('today').textContent = now.toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'long',year:'numeric'});
        marketStrip();
        const recent = el('recent');
        const draw = () => {
            recent.replaceChildren();
            const history = user ? window.homeHistory.read(user.id) : [];
            el('clear-recent').hidden = !history.length;
            for (const {page,ticker,section} of history) {
                const link = make('a',window.homeHistory.pages[page]);
                link.href = page + (ticker ? '?ticker='+encodeURIComponent(ticker) : '') + section;
                link.append(make('b',[ticker,section.replace(/^#(section-)?/,'').replaceAll('-',' ')].filter(Boolean).join(' · ') || 'Overview'));
                recent.append(link);
            }
            if (!history.length) {
                const link = make('a','Research a stock →');
                link.href = 'sethistock.html';
                recent.append(make('p','Tools you visit on this browser while signed in will appear here.'),link);
            }
        };
        el('clear-recent').onclick = () => { if (user) window.homeHistory.clear(user.id); draw(); };
        draw();
    };
})();
