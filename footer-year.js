// Updates public footer copyright years using the UK calendar year (Europe/London).
(() => {
    'use strict';

    const UK_TIME_ZONE = 'Europe/London';
    const YEAR_SELECTOR = 'footer [data-footer-year]';

    function getUkYear(date = new Date()) {
        const target = date instanceof Date ? date : new Date(date);
        if (Number.isNaN(target.getTime())) return null;
        try {
            const parts = new Intl.DateTimeFormat('en-GB', {
                timeZone: UK_TIME_ZONE,
                year: 'numeric',
                numberingSystem: 'latn',
            }).formatToParts(target);
            const year = parts.find((part) => part.type === 'year')?.value || '';
            return /^\d{4}$/.test(year) ? year : null;
        } catch {
            const fallback = target.getUTCFullYear();
            return fallback >= 1000 && fallback <= 9999 ? String(fallback) : null;
        }
    }

    function updateFooterYears(root = document, date = new Date()) {
        const year = getUkYear(date);
        if (!year || !root || typeof root.querySelectorAll !== 'function') return year;
        for (const node of root.querySelectorAll(YEAR_SELECTOR)) {
            node.textContent = year;
        }
        return year;
    }

    if (typeof document !== 'undefined') {
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => updateFooterYears(document));
        } else {
            updateFooterYears(document);
        }
    }

    if (typeof module !== 'undefined' && module.exports) {
        module.exports = { UK_TIME_ZONE, YEAR_SELECTOR, getUkYear, updateFooterYears };
    }
})();
