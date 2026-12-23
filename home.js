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
    // Leave room for the portfolio requests. Share cached closes with the comparison chart.
    let lanes = [];
    let nextLane = 0;
    function historyFor(symbol) {
        if (trends.has(symbol)) return trends.get(symbol);
        const signal = controller.signal;
        const lane = nextLane++ % lanes.length;
        const result = lanes[lane].then(() => signal.aborted ? null : window.homeCloses(symbol,signal)).catch(() => null);
        trends.set(symbol, result);
        lanes[lane] = result;
        return result;
    }
    window.homeSpark = async (symbol, row, preview) => {
        await Promise.resolve();
        if (preview || !row.isConnected || !controller || !/^[A-Z0-9.^-]{1,20}$/.test(symbol) ||
            [...row.parentNode.children].indexOf(row) >= 7) return;
        if (navigator.connection?.saveData) return;
        // Quotes and portfolio history take priority over decorative trends.
        const session = controller;
        await new Promise(resolve => setTimeout(resolve, 350));
        if (!row.isConnected || session.signal.aborted) return;
        const data = await historyFor(symbol);
        if (!data || !row.isConnected) return;
        const trend = spark(data);
        row.title = 'Trend · up to 22 sessions ending ' + short(data.at(-1)[0]);
        trend.style.color = row.querySelector('.text-red-700') ? 'var(--down)' : 'var(--up)';
        row.lastElementChild.before(trend);
    };
    function marketStrip() {
        const strip = el('markets');
        strip.replaceChildren();
        indices.forEach(async ([symbol,label]) => {
            const card = make('article','');
            const value = make('strong','—');
            card.append(make('b',label),value,make('small','Loading closes…'));
            strip.append(card);
            const rows = await historyFor(symbol);
            if (!card.isConnected) return;
            if (!rows) { card.lastChild.textContent = 'Closes unavailable'; return; }
            const [date,price] = rows.at(-1);
            const move = (price/rows.at(-2)[1]-1)*100;
            value.textContent = fmt.format(price);
            const change = make('span',(move>0?'+':'') + move.toFixed(2)+'%');
            change.className = move < 0 ? 'fall' : 'rise';
            card.lastChild.textContent = 'Close · ' + short(date);
            const line = spark(rows);
            line.style.color = move < 0 ? 'var(--down)' : 'var(--up)';
            card.append(change,line);
            card.title = 'Daily change at last available close · up to 22 sessions';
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
        controller?.abort();
        calendarRequest?.abort();
        trends.clear();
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
        controller = new AbortController();
        lanes = [Promise.resolve(),Promise.resolve(),Promise.resolve()];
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
