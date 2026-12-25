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
