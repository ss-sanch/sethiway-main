// Match the navigation to the visible section even when data changes its height.
(() => {
    const header = document.querySelector('.site-header');
    if (!header) return;
    const links = [...header.querySelectorAll('.site-header__link')];
    if (!links.length) return;
    const items = header.querySelectorAll('.site-header__link, .site-header__mobile-link');
    const sections = links.filter(link => link.hash).map(link => ({
        hash: link.hash,
        target: document.getElementById(link.hash.slice(1))
    })).filter(section => section.target);
    let current;
    let pending = false;

    function update() {
        pending = false;
        const cutoff = header.getBoundingClientRect().bottom + 60;
        const atEnd = window.scrollY > 0 && window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2;
        let next = links[0].hash || '';
        let nearest = -Infinity;
        for (const {hash, target} of sections) {
            const rect = target.getBoundingClientRect();
            if (rect.width && (rect.top <= cutoff || atEnd) && rect.top >= nearest) {
                nearest = rect.top;
                next = hash;
            }
        }
        if (current === next) return;
        current = next;
        for (const link of items) {
            if ((link.hash || '') === current) link.setAttribute('aria-current', 'location');
            else link.removeAttribute('aria-current');
        }
    }
    function schedule() {
        if (!pending) requestAnimationFrame(update);
        pending = true;
    }
    window.addEventListener('scroll', schedule, {passive: true});
    window.addEventListener('resize', schedule);
    window.addEventListener('pageshow', schedule);
    if (typeof ResizeObserver !== 'undefined') new ResizeObserver(schedule).observe(document.body);
    update();
})();
