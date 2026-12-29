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

    // Keep research within the tab and separate it from other members and device watchlists.
    const memoryByUser = new Map();
    function recentKey() {
        return RECENT_KEY + ':' + (window.SethiWayMembers?.session?.user?.id || 'guest');
    }


    function normaliseTicker(raw) {
        const ticker = String(raw || '').trim().toUpperCase();
        return TICKER_RE.test(ticker) ? ticker : '';
    }

    function readStorage(key) {
        try {
            return (key === WATCHLIST_KEY ? localStorage : sessionStorage).getItem(key);
        } catch {
            return null;
        }
    }

    function writeStorage(key, value) {
        try {
            sessionStorage.setItem(key, value);
            return true;
        } catch {
            return false;
        }
    }

    function removeStorage(key) {
        try {
            sessionStorage.removeItem(key);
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
        recentEntries = [],
        watchlist = [],
        signedIn = false,
        hasStoredSession = false,
        watchlistError = null
    } = {}) {
        const cleanWatchlist = normaliseWatchlist(watchlist);
        const savedSet = new Set(cleanWatchlist);

        const candidates = parseRecentEntries(recentEntries, now);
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
        const heading = hasRecent ? 'Recent research in this tab' : 'Start researching';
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
        const storedRecent = safeJson(readStorage(recentKey()), null);
        const recentEntries = Array.isArray(storedRecent) ? storedRecent : memoryByUser.get(recentKey()) || [];
        const watchlist = members && typeof members.readWatchlist === 'function'
            ? members.readWatchlist()
            : safeJson(readStorage(WATCHLIST_KEY), []);
        return {
            now: Date.now(),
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
        const stored = safeJson(readStorage(recentKey()), null);
        const existing = parseRecentEntries(Array.isArray(stored) ? stored : memoryByUser.get(recentKey()) || [], now);
        const next = [{ ticker, hash, updatedAt: now }, ...existing.filter(item => item.ticker !== ticker)]
            .slice(0, MAX_RECENT_STORED);
        memoryByUser.set(recentKey(), next);
        writeStorage(recentKey(), JSON.stringify(next));
        render();
        return true;
    }

    function clearRecent() {
        const hadFocus = document.activeElement?.id === 'start-clear-recent';
        memoryByUser.delete(recentKey());
        removeStorage(recentKey());
        render();
        if (hadFocus) document.getElementById('ticker-input')?.focus();
    }

    function focusWatchlist() {
        const first = document.querySelector('#watchlist-container button');
        if (!first) return;
        const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
        first.scrollIntoView?.({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'nearest', inline: 'nearest' });
        first.focus();
    }

    function bind() {
        document.getElementById('start-clear-recent')?.addEventListener('click', clearRecent);
        document.getElementById('start-focus-watchlist')?.addEventListener('click', focusWatchlist);
        window.addEventListener('sethiway:member-change', render);
        window.addEventListener('storage', event => {
            if (!event.key || event.key === WATCHLIST_KEY) {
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
        WATCHLIST_KEY,
        MAX_RECENT_VISIBLE,
        buildViewModel,
        formatVisitDate,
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

// Keep an overflowing watchlist reachable by mouse as well as touch and keyboard.
(() => {
    const rail = document.getElementById('watchlist-container');
    if (!rail || !window.ResizeObserver) return;
    function arrow(direction) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'watchlist-scroll';
        button.setAttribute('aria-label', direction < 0 ? 'Earlier saved tickers' : 'More saved tickers');
        button.textContent = direction < 0 ? '‹' : '›';
        button.hidden = true;
        button.addEventListener('click', () => rail.scrollBy({
            left: direction * Math.max(65, rail.clientWidth * 0.8),
            behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'
        }));
        return button;
    }
    const previous = arrow(-1);
    const next = arrow(1);
    rail.before(previous);
    rail.after(next);
    function update() {
        previous.disabled = rail.scrollLeft <= 1;
        next.disabled = rail.scrollLeft + rail.clientWidth >= rail.scrollWidth - 1;
    }
    function fit() {
        previous.hidden = next.hidden = true;
        const overflow = rail.clientWidth && rail.scrollWidth > rail.clientWidth + 1;
        previous.hidden = next.hidden = !overflow;
        update();
    }
    rail.addEventListener('scroll', update, {passive:true});
    new ResizeObserver(fit).observe(rail.parentElement);
    new MutationObserver(fit).observe(rail, {childList:true});
    fit();
})();

// Guard section links until a stock dashboard is visible so empty pages do not dead-jump.
(() => {
    const header = document.querySelector('.site-header');
    const dashboard = document.getElementById('dashboard');
    const searchForm = document.getElementById('search-form');
    const input = document.getElementById('ticker-input');
    const hint = document.getElementById('stock-nav-hint');
    if (!header || !dashboard || !searchForm || !input || !hint) return;

    const SECTION_HASHES = new Set(['#key-metrics', '#comparisons', '#valuation', '#extra']);
    const HINT_MESSAGE = 'Choose a stock first';
    const sectionLinks = Array.from(header.querySelectorAll('a[href]')).filter(
        link => SECTION_HASHES.has(link.getAttribute('href'))
    );
    if (!sectionLinks.length) return;

    const mobileMenu = document.getElementById('site-header-menu');

    function isSectionAvailable(link) {
        const targetId = link.getAttribute('href').slice(1);
        const target = document.getElementById(targetId);
        if (!target) return false;
        if (dashboard.hidden || dashboard.classList.contains('hidden')) return false;
        return target.getClientRects().length > 0;
    }

    function showHint() {
        if (hint.textContent !== HINT_MESSAGE) hint.textContent = HINT_MESSAGE;
    }

    function clearHint() {
        if (hint.textContent !== '') hint.textContent = '';
    }

    function syncSectionLinks() {
        let anyAvailable = false;
        for (const link of sectionLinks) {
            if (isSectionAvailable(link)) {
                link.removeAttribute('data-stock-required');
                anyAvailable = true;
            } else {
                link.setAttribute('data-stock-required', 'true');
            }
        }
        if (anyAvailable) clearHint();
    }

    function focusSearch(fromPopover) {
        const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
        const headerBottom = header.getBoundingClientRect().bottom;
        const formRect = searchForm.getBoundingClientRect();
        const hintRect = hint.getBoundingClientRect();
        const bottomEdge = Math.max(formRect.bottom, hintRect.bottom);
        if (formRect.top < headerBottom + 8 || bottomEdge > window.innerHeight - 8) {
            window.scrollTo({ top: 0, behavior: reducedMotion ? 'auto' : 'smooth' });
        }
        input.focus({ preventScroll: true });
        if (fromPopover) {
            // Re-assert focus if popover dismissal restores it to the Menu trigger asynchronously.
            setTimeout(() => {
                const active = document.activeElement;
                if (!active || active === document.body || active.getAttribute?.('popovertarget') === mobileMenu?.id) {
                    input.focus({ preventScroll: true });
                }
            }, 0);
        }
    }

    header.addEventListener('click', event => {
        if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        const link = event.target.closest?.('a[href]');
        if (!link || !sectionLinks.includes(link)) return;
        if (isSectionAvailable(link)) {
            clearHint();
            return;
        }
        event.preventDefault();
        showHint();
        focusSearch(Boolean(mobileMenu?.contains(link)));
    });

    for (const button of header.querySelectorAll('.site-header__secondary, .site-header__mobile-extra')) {
        button.addEventListener('click', clearHint);
    }
    input.addEventListener('input', clearHint);
    searchForm.addEventListener('submit', clearHint);
    window.addEventListener('sethistock:analysis-start', clearHint);

    if (typeof MutationObserver !== 'undefined') {
        new MutationObserver(syncSectionLinks).observe(dashboard, {
            attributes: true,
            attributeFilter: ['class', 'hidden']
        });
    }
    for (const name of [
        'sethistock:analysis-start',
        'sethistock:snapshot-ready',
        'sethistock:quote-ready',
        'sethistock:analysis-partial',
        'sethistock:analysis-ready'
    ]) {
        window.addEventListener(name, syncSectionLinks);
    }
    syncSectionLinks();
})();
