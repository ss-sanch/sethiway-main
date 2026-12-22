(() => {
    const pages = {
        'sethistock.html': 'SethiStock', 'sethimacro.html': 'SethiMacro',
        'sethiportfolio.html': 'SethiPortfolio', 'sethiquant.html': 'SethiQuant'
    };
    const page = location.pathname.split('/').pop();
    const key = id => 'sw-recent-1:' + id;
    function read(id) {
        try {
            return JSON.parse(localStorage.getItem(key(id)) || '[]').filter(item =>
                Object.hasOwn(pages, item.page) && /^([A-Z0-9.^-]{1,20})?$/.test(item.ticker) &&
                /^(#[a-z0-9-]{1,60})?$/i.test(item.section) && typeof item.page === 'string' &&
                typeof item.ticker === 'string' && typeof item.section === 'string').slice(0, 4);
        } catch { return []; }
    }
    // Never replay arbitrary saved URLs or another member's browser history.
    function remember() {
        const id = window.SethiWayMembers?.session?.user?.id;
        if (!id || !Object.hasOwn(pages, page)) return;
        const symbol = new URLSearchParams(location.search).get('ticker')?.toUpperCase();
        const ticker = page === 'sethistock.html' && /^[A-Z0-9.^-]{1,20}$/.test(symbol || '') ? symbol : '';
        const section = /^#[a-z0-9-]{1,60}$/i.test(location.hash) ? location.hash : '';
        const rest = read(id).filter(i => i.page !== page || i.ticker !== ticker);
        try { localStorage.setItem(key(id), JSON.stringify([{page, section, ticker}, ...rest].slice(0, 4))); } catch {}
    }
    window.homeHistory = {read, pages, clear(id) {
        try { localStorage.removeItem(key(id)); } catch {}
    }};
    for (const event of ['hashchange','popstate','sethiway:member-change','pagehide']) addEventListener(event, remember);
    remember();

    const row = document.querySelector('.site-header__row');
    const sections = row?.querySelector('.site-header__sections');
    if (sections) {
        function fit() {
            row.classList.remove('condensed');
            const rect = sections.getBoundingClientRect();
            if (rect.width && (rect.left < row.querySelector('.site-header__brand').getBoundingClientRect().right + 8 ||
                rect.right > row.querySelector('.site-header__actions').getBoundingClientRect().left - 8)) row.classList.add('condensed');
        }
        new ResizeObserver(fit).observe(row.querySelector('.site-header__actions'));
        addEventListener('resize', fit);
        document.fonts.ready.then(fit);
    }
})();
