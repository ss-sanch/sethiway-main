// Only presentation state lives here. The existing stock controller populates every figure.
(() => {
    const tabs = Array.from(document.querySelectorAll('.stats-tabs [role="tab"]'));
    function select(active) {
        tabs.forEach(tab => {
            const current = tab === active;
            tab.setAttribute('aria-selected', String(current));
            tab.tabIndex = current ? 0 : -1;
            document.getElementById(tab.getAttribute('aria-controls')).inert = !current;
        });
    }
    tabs.forEach((tab, i) => {
        tab.addEventListener('click', () => select(tab));
        tab.addEventListener('keydown', event => {
            const index = {Home: 0, End: tabs.length - 1, ArrowLeft: i - 1, ArrowRight: i + 1}[event.key];
            if (index === undefined) return;
            event.preventDefault();
            const next = tabs[(index + tabs.length) % tabs.length];
            select(next);
            next.focus();
        });
    });
    for (const selector of ['#timeframe-controls', '#type-controls']) {
        const group = document.querySelector(selector);
        const update = () => group.querySelectorAll('button').forEach(button => {
            button.setAttribute('aria-pressed', String(button.classList.contains('active')));
        });
        new MutationObserver(update).observe(group, {subtree:true, attributes:true, attributeFilter:['class']});
        update();
    }
})();

// Plotly can initialise to 700px while the dashboard is hidden during a quote request.
// Resize from the visible container, including after a new ticker or orientation change.
(() => {
    const chart = document.querySelector('#price-chart');
    if (!window.ResizeObserver || !chart) return;
    const observer = new ResizeObserver(() => {
        const canvas = chart.querySelector('.svg-container');
        if (!canvas || !chart.clientWidth || !chart.clientHeight || !window.Plotly?.Plots?.resize) return;
        if (Math.abs(chart.clientWidth - canvas.clientWidth) <= 1 &&
            Math.abs(chart.clientHeight - canvas.clientHeight) <= 1) return;
        window.Plotly.Plots.resize(chart)?.catch(() => {
            // Synchronous ticker switches can hide the panel while Plotly is resizing.
            if (chart.clientWidth && chart.isConnected) console.warn('Price chart resize could not finish.');
        });
    });
    observer.observe(chart);
})();

// Compact pre-search panel backed strictly by existing local state and confirmed analyses.
(() => {
    const RECENT_KEY = 'sethiStockRecent';
    const LAST_DEST_KEY = 'sethiwayLastDestination';
    const WATCHLIST_KEY = 'sethiWatchlist';
    const MAX_RECENT_VISIBLE = 4;
    const MAX_RECENT_STORED = 5;
    const MAX_AGE_MS = 30 * 24 * 60 * 60 * 1000;
    const FUTURE_SKEW_MS = 5 * 60 * 1000;
    const TICKER_RE = /^[A-Z0-9.^=-]{1,20}$/;
    const EXAMPLES = [
        { ticker: 'MSFT', name: 'Microsoft' },
        { ticker: 'AAPL', name: 'Apple' },
        { ticker: 'NVDA', name: 'Nvidia' },
        { ticker: 'AMZN', name: 'Amazon' }
    ];
    const EXAMPLE_NAMES = new Map(EXAMPLES.map(item => [item.ticker, item.name]));

    let memoryRecent = [];

    function normaliseTicker(raw) {
        const ticker = String(raw || '').trim().toUpperCase();
        return TICKER_RE.test(ticker) ? ticker : '';
    }

    function readStorage(key) {
        try {
            return typeof localStorage !== 'undefined' ? localStorage.getItem(key) : null;
        } catch {
            return null;
        }
    }

    function writeStorage(key, value) {
        try {
            if (typeof localStorage === 'undefined') return false;
            localStorage.setItem(key, value);
            return true;
        } catch {
            return false;
        }
    }

    function removeStorage(key) {
        try {
            if (typeof localStorage === 'undefined') return false;
            localStorage.removeItem(key);
            return true;
        } catch {
            return false;
        }
    }

    function safeJson(raw, fallback) {
        if (!raw) return fallback;
        try {
            return JSON.parse(raw);
        } catch {
            return fallback;
        }
    }

    function isFreshTimestamp(value, now) {
        const ts = Number(value);
        if (!Number.isFinite(ts) || ts <= 0) return false;
        if (ts > now + FUTURE_SKEW_MS) return false;
        if (now - ts >= MAX_AGE_MS) return false;
        return true;
    }

    function formatVisitDate(timestamp, now) {
        if (!isFreshTimestamp(timestamp, now)) return '';
        const date = new Date(Number(timestamp));
        const currentYear = new Date(now).getUTCFullYear();
        const opts = date.getUTCFullYear() === currentYear
            ? { day: 'numeric', month: 'short', timeZone: 'UTC' }
            : { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' };
        try {
            return new Intl.DateTimeFormat('en-GB', opts).format(date);
        } catch {
            return date.toISOString().slice(0, 10);
        }
    }

    function normaliseWatchlist(rawList) {
        if (!Array.isArray(rawList)) return [];
        const seen = new Set();
        const out = [];
        for (const item of rawList) {
            const ticker = normaliseTicker(item);
            if (!ticker || seen.has(ticker)) continue;
            seen.add(ticker);
            out.push(ticker);
        }
        return out;
    }

    function parseStockDestination(entry, now) {
        if (!entry || typeof entry !== 'object') return null;
        const href = String(entry.href || '').trim();
        const match = href.match(/^sethistock\.html\?([^#]*)(#.*)?$/i);
        if (!match) return null;
        const params = new URLSearchParams(match[1]);
        const ticker = normaliseTicker(params.get('ticker'));
        if (!ticker) return null;
        const updatedAt = Number(entry.updatedAt);
        if (!isFreshTimestamp(updatedAt, now)) return null;
        const hash = match[2] === '#price-chart' ? '#price-chart' : '';
        return { ticker, hash, updatedAt };
    }

    function parseRecentEntries(entries, now) {
        if (!Array.isArray(entries)) return [];
        const parsed = [];
        for (const entry of entries) {
            if (!entry || typeof entry !== 'object') continue;
            const ticker = normaliseTicker(entry.ticker);
            if (!ticker) continue;
            const updatedAt = Number(entry.updatedAt);
            if (!isFreshTimestamp(updatedAt, now)) continue;
            const hash = entry.hash === '#price-chart' ? '#price-chart' : '';
            parsed.push({ ticker, hash, updatedAt });
        }
        return parsed;
    }

    function buildStockHref(ticker, hash) {
        return `sethistock.html?ticker=${encodeURIComponent(ticker)}${hash === '#price-chart' ? '#price-chart' : ''}`;
    }

    function buildViewModel({
        now = Date.now(),
        lastDestination = null,
        priorDestination = null,
        recentEntries = [],
        watchlist = [],
        signedIn = false,
        hasStoredSession = false,
        watchlistError = null
    } = {}) {
        const cleanWatchlist = normaliseWatchlist(watchlist);
        const savedSet = new Set(cleanWatchlist);

        const candidates = [];
        for (const candidate of [lastDestination, priorDestination]) {
            const dest = parseStockDestination(candidate, now);
            if (dest) candidates.push(dest);
        }
        candidates.push(...parseRecentEntries(recentEntries, now));
        candidates.sort((a, b) => b.updatedAt - a.updatedAt);

        const seenRecent = new Set();
        const recent = [];
        for (const item of candidates) {
            if (seenRecent.has(item.ticker)) continue;
            seenRecent.add(item.ticker);
            const dateLabel = formatVisitDate(item.updatedAt, now);
            const sectionLabel = item.hash === '#price-chart' ? 'Price chart' : '';
            const metaParts = [];
            if (sectionLabel) metaParts.push(sectionLabel);
            if (savedSet.has(item.ticker)) metaParts.push('Saved');
            if (dateLabel) metaParts.push(`Visited ${dateLabel}`);
            recent.push({
                ticker: item.ticker,
                name: EXAMPLE_NAMES.get(item.ticker) || '',
                href: buildStockHref(item.ticker, item.hash),
                hash: item.hash,
                updatedAt: item.updatedAt,
                saved: savedSet.has(item.ticker),
                dateLabel,
                meta: metaParts.join(' · ')
            });
            if (recent.length >= MAX_RECENT_VISIBLE) break;
        }

        const excludedForExamples = new Set([...seenRecent, ...savedSet]);
        const examples = EXAMPLES
            .filter(item => !excludedForExamples.has(item.ticker))
            .map(item => ({
                ticker: item.ticker,
                name: item.name,
                href: buildStockHref(item.ticker, '')
            }));

        const count = cleanWatchlist.length;
        const noun = count === 1 ? 'ticker' : 'tickers';
        let savedState;
        if (signedIn && watchlistError) {
            savedState = {
                visible: true,
                mode: 'error',
                count,
                summary: String(watchlistError),
                showFocusWatchlist: false,
                accountLabel: 'My Workspace',
                accountHref: 'account.html'
            };
        } else if (signedIn) {
            savedState = {
                visible: true,
                mode: 'signed-in',
                count,
                summary: count > 0
                    ? `${count} ${noun} saved in your account`
                    : 'No saved tickers in your account yet.',
                showFocusWatchlist: count > 0,
                accountLabel: 'My Workspace',
                accountHref: 'account.html'
            };
        } else if (count > 0 && hasStoredSession) {
            savedState = {
                visible: true,
                mode: 'session-pending',
                count,
                summary: `${count} ${noun} shown in your watchlist`,
                showFocusWatchlist: true,
                accountLabel: 'Account',
                accountHref: 'account.html'
            };
        } else if (count > 0) {
            savedState = {
                visible: true,
                mode: 'guest',
                count,
                summary: `${count} ${noun} saved on this device`,
                showFocusWatchlist: true,
                accountLabel: 'Sign in to sync',
                accountHref: 'account.html'
            };
        } else {
            savedState = {
                visible: false,
                mode: 'none',
                count: 0,
                summary: '',
                showFocusWatchlist: false,
                accountLabel: 'Sign in to sync',
                accountHref: 'account.html'
            };
        }

        const hasRecent = recent.length > 0;
        const isReturning = hasRecent || savedState.visible;
        const heading = hasRecent ? 'Recent research' : 'Start researching';
        const lead = isReturning
            ? ''
            : 'Search above for a share price, financials and valuation, or open an example.';

        return {
            state: isReturning ? 'returning' : 'empty',
            heading,
            lead,
            recent,
            saved: savedState,
            examples,
            examplesLabel: isReturning ? 'Try an example' : 'Examples',
            showClearRecent: hasRecent,
            showEmptyNote: !isReturning && count === 0
        };
    }

    function readCurrentSources() {
        const members = window.SethiWayMembers;
        const lastDestination = safeJson(readStorage(LAST_DEST_KEY), null);
        const priorDestination = window.__sethiStockPriorDestination || null;
        const storedRecent = safeJson(readStorage(RECENT_KEY), null);
        const recentEntries = Array.isArray(storedRecent) ? storedRecent : memoryRecent;
        const watchlist = members && typeof members.readWatchlist === 'function'
            ? members.readWatchlist()
            : safeJson(readStorage(WATCHLIST_KEY), []);
        return {
            now: Date.now(),
            lastDestination,
            priorDestination,
            recentEntries,
            watchlist,
            signedIn: Boolean(members?.session),
            hasStoredSession: Boolean(members?.hasStoredSession?.()),
            watchlistError: members?.watchlistError || null
        };
    }

    function createExampleLink(item, compact) {
        const li = document.createElement('li');
        const link = document.createElement('a');
        link.href = item.href;
        if (compact) {
            link.textContent = `${item.name} `;
            const ticker = document.createElement('small');
            ticker.textContent = `${item.ticker} `;
            const arrow = document.createElement('span');
            arrow.setAttribute('aria-hidden', 'true');
            arrow.textContent = '→';
            ticker.append(arrow);
            link.append(ticker);
        } else {
            const name = document.createElement('span');
            name.textContent = item.name;
            const meta = document.createElement('small');
            meta.textContent = `${item.ticker} `;
            const arrow = document.createElement('span');
            arrow.setAttribute('aria-hidden', 'true');
            arrow.textContent = '→';
            meta.append(arrow);
            link.append(name, meta);
        }
        li.append(link);
        return li;
    }

    function render() {
        const section = document.getElementById('stock-start');
        if (!section) return null;

        const vm = buildViewModel(readCurrentSources());
        section.dataset.state = vm.state;

        const headingEl = document.getElementById('start-heading');
        if (headingEl) headingEl.textContent = vm.heading;

        const leadEl = document.getElementById('start-lead');
        if (leadEl) {
            leadEl.textContent = vm.lead;
            leadEl.hidden = !vm.lead;
        }

        const clearBtn = document.getElementById('start-clear-recent');
        if (clearBtn) clearBtn.hidden = !vm.showClearRecent;

        const recentGroup = document.getElementById('start-recent-group');
        const recentList = document.getElementById('start-recent-list');
        if (recentGroup && recentList) {
            recentList.replaceChildren(...vm.recent.map(item => {
                const li = document.createElement('li');
                const link = document.createElement('a');
                link.href = item.href;
                link.className = 'stock-start__recent-link';

                const primary = document.createElement('span');
                primary.className = 'stock-start__recent-main';
                const ticker = document.createElement('strong');
                ticker.textContent = item.ticker;
                primary.append(ticker);
                if (item.name) {
                    const name = document.createElement('span');
                    name.className = 'stock-start__recent-name';
                    name.textContent = item.name;
                    primary.append(name);
                }

                const tail = document.createElement('span');
                tail.className = 'stock-start__recent-tail';
                if (item.meta) {
                    const meta = document.createElement('small');
                    meta.textContent = item.meta;
                    tail.append(meta);
                }
                const arrow = document.createElement('span');
                arrow.className = 'stock-start__arrow';
                arrow.setAttribute('aria-hidden', 'true');
                arrow.textContent = '→';
                tail.append(arrow);

                link.append(primary, tail);
                li.append(link);
                return li;
            }));
            recentGroup.hidden = vm.recent.length === 0;
        }

        const savedGroup = document.getElementById('start-saved-group');
        const savedSummary = document.getElementById('start-saved-summary');
        const focusBtn = document.getElementById('start-focus-watchlist');
        const accountLink = document.getElementById('start-account-link');
        if (savedGroup && savedSummary && focusBtn && accountLink) {
            savedGroup.hidden = !vm.saved.visible;
            savedSummary.textContent = vm.saved.summary;
            savedSummary.dataset.mode = vm.saved.mode;
            focusBtn.hidden = !vm.saved.showFocusWatchlist;
            accountLink.href = vm.saved.accountHref;
            accountLink.replaceChildren(vm.saved.accountLabel + ' ');
            const arrow = document.createElement('span');
            arrow.setAttribute('aria-hidden', 'true');
            arrow.textContent = '→';
            accountLink.append(arrow);
        }

        const examplesGroup = document.getElementById('start-examples-group');
        const examplesLabel = document.getElementById('start-examples-label');
        const examplesList = document.getElementById('start-examples-list');
        if (examplesGroup && examplesList) {
            if (examplesLabel) examplesLabel.textContent = vm.examplesLabel;
            const compact = vm.state === 'returning';
            examplesList.replaceChildren(...vm.examples.map(item => createExampleLink(item, compact)));
            examplesGroup.hidden = vm.examples.length === 0;
        }

        const emptyNote = document.getElementById('start-empty-note');
        if (emptyNote) emptyNote.hidden = !vm.showEmptyNote;

        return vm;
    }

    function recordRecent(rawTicker, options = {}) {
        const ticker = normaliseTicker(rawTicker);
        if (!ticker) return false;
        const now = Number.isFinite(Number(options.now)) ? Number(options.now) : Date.now();
        const hash = options.hash === '#price-chart' ? '#price-chart' : '';
        const stored = safeJson(readStorage(RECENT_KEY), null);
        const existing = parseRecentEntries(Array.isArray(stored) ? stored : memoryRecent, now);
        const next = [{ ticker, hash, updatedAt: now }, ...existing.filter(item => item.ticker !== ticker)]
            .slice(0, MAX_RECENT_STORED);
        memoryRecent = next;
        writeStorage(RECENT_KEY, JSON.stringify(next));
        render();
        return true;
    }

    function clearRecent() {
        const hadFocus = document.activeElement?.id === 'start-clear-recent';
        memoryRecent = [];
        window.__sethiStockPriorDestination = null;
        removeStorage(RECENT_KEY);
        const dest = safeJson(readStorage(LAST_DEST_KEY), null);
        if (dest && parseStockDestination(dest, Date.now())) {
            removeStorage(LAST_DEST_KEY);
        } else if (dest && /^sethistock\.html\?/i.test(String(dest.href || '')) && /[?&]ticker=/i.test(String(dest.href || ''))) {
            removeStorage(LAST_DEST_KEY);
        }
        render();
        if (hadFocus) document.getElementById('ticker-input')?.focus();
    }

    function promotePriorDestination() {
        const prior = parseStockDestination(window.__sethiStockPriorDestination, Date.now());
        if (!prior) return;
        const stored = safeJson(readStorage(RECENT_KEY), null);
        const existing = parseRecentEntries(Array.isArray(stored) ? stored : memoryRecent, Date.now());
        const same = existing.find(item => item.ticker === prior.ticker);
        if (same && same.updatedAt >= prior.updatedAt) return;
        const next = [prior, ...existing.filter(item => item.ticker !== prior.ticker)]
            .sort((a, b) => b.updatedAt - a.updatedAt)
            .slice(0, MAX_RECENT_STORED);
        memoryRecent = next;
        writeStorage(RECENT_KEY, JSON.stringify(next));
    }

    function focusWatchlist() {
        const first = document.querySelector('#watchlist-container button');
        if (!first) return;
        const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
        first.scrollIntoView?.({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'nearest', inline: 'nearest' });
        first.focus();
    }

    function bind() {
        promotePriorDestination();
        document.getElementById('start-clear-recent')?.addEventListener('click', clearRecent);
        document.getElementById('start-focus-watchlist')?.addEventListener('click', focusWatchlist);
        window.addEventListener('sethiway:member-change', render);
        window.addEventListener('storage', event => {
            if (!event.key || [WATCHLIST_KEY, LAST_DEST_KEY, RECENT_KEY].includes(event.key)) {
                render();
            }
        });
        window.addEventListener('sethistock:analysis-ready', event => {
            recordRecent(event?.detail?.ticker, { hash: window.location.hash });
        });
        render();
    }

    const api = {
        RECENT_KEY,
        LAST_DEST_KEY,
        WATCHLIST_KEY,
        MAX_RECENT_VISIBLE,
        buildViewModel,
        formatVisitDate,
        parseStockDestination,
        recordRecent,
        clearRecent,
        refresh: render
    };

    if (typeof window !== 'undefined') {
        window.SethiStockStart = api;
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', bind, { once: true });
        } else {
            bind();
        }
    }
    if (typeof module === 'object' && module.exports) {
        module.exports = api;
    }
})();

