// Display only. Read the same included positions as the risk calculation.
(() => {
    const container = document.getElementById('positions');
    const key = document.getElementById('allocation-key');
    const total = document.getElementById('allocation-total');
    if (!container || !key || !total || typeof readRiskPositions !== 'function') return;
    const ring = total.closest('.allocation-ring');
    const colours = ['#488aff','#11bda4','#a586ff','#f5b555','#ed798e','#31b8da'];
    const format = new Intl.NumberFormat('en-GB', { style: 'percent', maximumFractionDigits: 4 });

    function draw() {
        const items = readRiskPositions().filter(item => Number.isFinite(item.weight));
        const sum = items.reduce((n, item) => n + item.weight, 0);
        let offset = 0;
        const stops = [];
        key.replaceChildren(...items.map(({ticker, weight}, i) => {
            const colour = colours[i % colours.length];
            const entry = document.createElement('li');
            const name = document.createElement('span');
            const value = document.createElement('strong');
            name.textContent = ticker;
            value.textContent = format.format(weight);
            entry.style.setProperty('--series', colour);
            entry.append(name, value);
            const end = offset + 100 * weight / Math.max(1, sum);
            stops.push(colour + ' ' + offset + '% ' + end + '%');
            offset = end;
            return entry;
        }));
        stops.push('var(--track) ' + offset + '% 100%');
        ring.style.backgroundImage = 'conic-gradient(' + stops.join(',') + ')';
        total.textContent = format.format(sum);
        ring.classList.toggle('off-target', Math.abs(sum - 1) > 0.0000001);
        document.getElementById('allocation-caption').textContent = ring.classList.contains('off-target') ? 'Target 100%' : 'Allocated';
    }
    container.addEventListener('input', draw);
    new MutationObserver(draw).observe(container, {childList:true});
    draw();
})();
