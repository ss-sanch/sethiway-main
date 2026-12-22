// A fixed, offline example, independent of quotes, accounts and the valuation engine.
// Microsoft consolidated income statements, USD millions, year ended 30 June.
// The report links below cover FY2016–18, 2019–21, 2022–23 and 2024–25.
(() => {
    const card = document.querySelector('.company-example');
    const measures = [
        [91154, 96571, 110360, 125843, 143015, 168088, 198270, 211915, 245122, 281724],
        [26078, 29025, 35058, 42959, 52959, 69916, 83383, 88523, 109433, 128528],
        [20539, 25489, 16571, 39240, 44281, 61271, 72738, 72361, 88136, 101832]
    ];
    const tabs = [...card.querySelectorAll('.series-picker button')];
    const plot = card.querySelector('.columns');
    const scale = card.querySelector('.scale');
    const [amount, change, year] = card.querySelector('.reading').children;
    const source = card.querySelector('.source-line a');
    const bars = measures[0].map((_, i) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.innerHTML = '<span></span><small>' + (2016 + i) + '</small>';
        plot.append(button);
        button.addEventListener('pointerenter', e => {
            if (e.pointerType === 'mouse') show(i);
        });
        button.addEventListener('click', () => choose(i));
        button.addEventListener('focus', () => show(i));
        button.addEventListener('keydown', e => {
            const next = {ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: 9}[e.key];
            if (next === undefined) return;
            e.preventDefault();
            choose(Math.min(9, Math.max(0, next)));
            bars[selected].focus();
        });
        return button;
    });
    let measure = 0;
    let selected = 9;

    function reading(i) {
        const values = measures[measure];
        const pct = i ? (values[i] / values[i-1] - 1) * 100 : null;
        return {
            value: '$' + (values[i] / 1000).toFixed(2) + 'B',
            growth: i ? (pct >= 0 ? '+' : '') + pct.toFixed(1) + '% YoY' : '',
            down: pct < 0
        };
    }

    function show(i) {
        const data = reading(i);
        amount.textContent = data.value;
        change.textContent = data.growth;
        change.classList.toggle('down', data.down);
        year.textContent = 'FY' + (2016 + i);
        bars.forEach((bar, j) => bar.classList.toggle('lit', i === j));
    }

    function choose(i) {
        selected = i;
        bars.forEach((bar, j) => {
            bar.tabIndex = i === j ? 0 : -1;
            bar.setAttribute('aria-pressed', String(i === j));
        });
        const report = i < 3 ? 18 : i < 6 ? 21 : i < 8 ? 23 : 25;
        source.href = 'https://www.microsoft.com/investor/reports/ar' + report + '/index.html';
        source.textContent = 'FY20' + report + ' report ↗';
        show(i);
    }

    function chart(index) {
        measure = index;
        const max = [300000, 150000, 120000][index];
        scale.replaceChildren();
        for (let j = 3; j >= 0; j--) {
            const line = document.createElement('span');
            line.textContent = j ? '$' + (j * max / 3000) + 'B' : '$0';
            scale.append(line);
        }
        tabs.forEach((button, j) => button.setAttribute('aria-pressed', String(j === index)));
        bars.forEach((bar, i) => {
            const { value, growth } = reading(i);
            bar.firstElementChild.style.height = (100 * measures[index][i] / max) + '%';
            bar.setAttribute('aria-label', [tabs[index].textContent, 'FY' + (2016 + i), value, growth].filter(Boolean).join(', '));
        });
        choose(selected);
    }
    tabs.forEach((button, index) => button.addEventListener('click', () => chart(index)));
    plot.addEventListener('pointerleave', () => show(selected));
    plot.addEventListener('focusout', () => show(selected));
    chart(0);
})();
