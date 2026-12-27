// Offline historical examples, independent of quotes, accounts and the valuation engine.
// Microsoft consolidated income statements, USD millions, year ended 30 June.
// The report links below cover FY2016–18, 2019–21, 2022–23 and 2024–25.
(() => {
    const card = document.querySelector('.company-example');
    const microsoft = [
        [91154, 96571, 110360, 125843, 143015, 168088, 198270, 211915, 245122, 281724],
        [26078, 29025, 35058, 42959, 52959, 69916, 83383, 88523, 109433, 128528],
        [20539, 25489, 16571, 39240, 44281, 61271, 72738, 72361, 88136, 101832]
    ];
    // Annual US GAAP figures in USD millions from SEC Company Facts, fiscal 2016–25.
    const companies = [
        { name: 'Microsoft', ticker: 'MSFT', values: microsoft },
        { name: 'Apple', ticker: 'AAPL', cik: '0000320193', values: [
            [215639,229234,265595,260174,274515,365817,394328,383285,391035,416161],
            [60024,61344,70898,63930,66288,108949,119437,114301,123216,133050],
            [45687,48351,59531,55256,57411,94680,99803,96995,93736,112010]
        ] },
        { name: 'Alphabet', ticker: 'GOOGL', cik: '0001652044', values: [
            [90272,110855,136819,161857,182527,257637,282836,307394,350018,402836],
            [23716,26178,27524,34231,41224,78714,74842,84293,112390,129039],
            [19478,12662,30736,34343,40269,76033,59972,73795,100118,132170]
        ] }
    ];
    let measures = microsoft;
    let current = 0;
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
        if (companies[current].cik) {
            source.href = 'https://www.sec.gov/edgar/browse/?CIK=' + companies[current].cik + '&owner=exclude';
            source.textContent = 'SEC filings ↗';
        }
        show(i);
    }

    function chart(index) {
        measure = index;
        const max = current ? [450000, 150000, 150000][index] : [300000, 150000, 120000][index];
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
    const controls = [...card.querySelectorAll('.company-switch button')];
    const toggle = controls.pop();
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    let playing = !motion.matches;
    let timer;
    let explicitPlay = false;
    function selectCompany(index) {
        current = index;
        const { name, ticker, values } = companies[index];
        measures = values;
        card.dataset.ticker = ticker;
        const heading = card.querySelector('#example-name');
        const symbol = document.createElement('span');
        symbol.textContent = ticker;
        heading.replaceChildren(name + ' ', symbol);
        const mark = card.querySelector('.ms-mark');
        mark.textContent = index ? name[0] : '';
        const link = card.querySelector('.company-head a');
        link.href = 'sethistock.html?ticker=' + ticker;
        link.setAttribute('aria-label', 'Open ' + name + ' in SethiStock');
        controls.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
        chart(measure);
    }
    function schedule() {
        clearTimeout(timer);
        if (!playing || document.hidden || (!explicitPlay && card.matches(':hover, :focus-within'))) return;
        timer = setTimeout(() => {
            selectCompany((current + 1) % companies.length);
            schedule();
        }, 12000);
    }
    function setPlaying(enabled) {
        playing = enabled;
        const label = enabled ? 'Pause company rotation' : 'Play company rotation';
        toggle.setAttribute('aria-label', label);
        toggle.title = label;
        toggle.textContent = enabled ? 'Ⅱ' : '▶';
        schedule();
    }
    controls.forEach((button, i) => button.addEventListener('click', () => {
        setPlaying(false);
        selectCompany(i);
    }));
    toggle.addEventListener('click', () => {
        explicitPlay = !playing;
        setPlaying(explicitPlay);
    });
    motion.addEventListener('change', () => setPlaying(!motion.matches));
    document.addEventListener('visibilitychange', schedule);
    for (const event of ['pointerenter','pointerleave','focusin','focusout']) {
        card.addEventListener(event, () => {
            if (event === 'focusin' || event === 'pointerenter') explicitPlay = false;
            queueMicrotask(schedule);
        });
    }
    card.addEventListener('pointermove', e => {
        if (explicitPlay && e.target !== toggle) {
            explicitPlay = false;
            schedule();
        }
    });
    selectCompany(0);
    setPlaying(playing);
})();
