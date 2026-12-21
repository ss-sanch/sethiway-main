// Only presentation state lives here. The existing stock controller populates every figure.
(() => {
    const tabs = Array.from(document.querySelectorAll('.stats-tabs [role="tab"]'));
    function select(active) {
        tabs.forEach(tab => {
            const current = tab === active;
            tab.setAttribute('aria-selected', String(current));
            tab.tabIndex = current ? 0 : -1;
            document.getElementById(tab.getAttribute('aria-controls')).hidden = !current;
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
