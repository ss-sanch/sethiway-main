(() => {
    'use strict';

    if (window.__sethiStockValuationV2InfoFixInstalled) return;
    window.__sethiStockValuationV2InfoFixInstalled = true;

    const VERSION = 'sw31';

    function removeLegacyModal() {
        document.querySelector('#valuation-v2-info-modal')?.remove();
    }

    function openGuide() {
        removeLegacyModal();
        const guide = document.querySelector('#valuation-guide');
        if (!guide) return;
        guide.open = true;
        guide.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        requestAnimationFrame(() => guide.querySelector('summary')?.focus());
    }

    function closeGuide() {
        const guide = document.querySelector('#valuation-guide');
        if (!guide) return;
        guide.open = false;
        guide.querySelector('summary')?.focus();
    }

    removeLegacyModal();

    window.SethiStockValuationV2InfoFix = {
        open: openGuide,
        close: closeGuide,
        rebuild: removeLegacyModal,
        version: VERSION
    };
})();