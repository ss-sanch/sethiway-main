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
        { name: 'Apple', ticker: 'AAPL', cik: '0000320193', fallback: 'A', values: [
            [215639,229234,265595,260174,274515,365817,394328,383285,391035,416161],
            [60024,61344,70898,63930,66288,108949,119437,114301,123216,133050],
            [45687,48351,59531,55256,57411,94680,99803,96995,93736,112010]
        ] },
        { name: 'Alphabet', ticker: 'GOOGL', cik: '0001652044', fallback: 'G', values: [
            [90272,110855,136819,161857,182527,257637,282836,307394,350018,402836],
            [23716,26178,27524,34231,41224,78714,74842,84293,112390,129039],
            [19478,12662,30736,34343,40269,76033,59972,73795,100118,132170]
        ] }
    ];
    let measures = microsoft;
    let current = 0;
    const head = card.querySelector('.company-head');
    const tabs = [...card.querySelectorAll('.series-picker button')];
    const readingEl = card.querySelector('.reading');
    const chartBody = card.querySelector('.chart-body');
    const plot = card.querySelector('.columns');
    const scale = card.querySelector('.scale');
    const sourceLine = card.querySelector('.source-line');
    const [amount, change, year] = readingEl.children;
    const source = sourceLine.querySelector('a');
    const bars = measures[0].map((_, i) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.innerHTML = '<span></span><small>' + (2016 + i) + '</small>';
        plot.append(button);
        button.addEventListener('pointerenter', e => {
            if (e.pointerType === 'mouse') show(i);
        });
        button.addEventListener('click', () => {
            choose(i);
            schedule();
        });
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
    tabs.forEach((button, index) => button.addEventListener('click', () => {
        chart(index);
        schedule();
    }));
    plot.addEventListener('pointerleave', () => show(selected));
    plot.addEventListener('focusout', () => show(selected));
    const controls = [...card.querySelectorAll('.company-switch button')];
    const toggle = controls.pop();
    const quiz = card.querySelector('.dm-spot');
    const stockParts = [head, readingEl, chartBody, sourceLine, card.querySelector('.series-picker')];
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    let pausedByUser = false;
    let playing = !motion.matches;
    let timer = null;
    let explicitPlay = false;
    let hasInitialized = false;
    let markRequest = 0;
    let activeAnimations = [];
    let ghostCleanupTimer = null;

    function stopTransition() {
        clearTimeout(ghostCleanupTimer);
        ghostCleanupTimer = null;
        activeAnimations.forEach(animation => {
            try { animation.cancel(); } catch {}
        });
        activeAnimations = [];
        card.querySelectorAll('.sw-example-ghost').forEach(node => node.remove());
        card.classList.remove('is-company-switching');
    }

    function placeGhostPart(ghost, sourceEl, node) {
        node.style.left = sourceEl.offsetLeft + 'px';
        node.style.top = sourceEl.offsetTop + 'px';
        node.style.width = sourceEl.offsetWidth + 'px';
        node.style.height = sourceEl.offsetHeight + 'px';
        ghost.append(node);
    }

    function buildGhost() {
        const ghost = document.createElement('div');
        ghost.className = 'sw-example-ghost';
        ghost.setAttribute('aria-hidden', 'true');
        ghost.inert = true;

        const ghostHead = document.createElement('div');
        ghostHead.className = 'sw-ghost-head';
        const liveMark = head.querySelector('.ms-mark');
        const ghostMark = document.createElement('span');
        ghostMark.className = 'sw-ghost-mark';
        if (card.dataset.ticker === 'MSFT') {
            ghostMark.classList.add('is-msft');
        } else {
            ghostMark.dataset.ticker = card.dataset.ticker || '';
            if (liveMark.classList.contains('is-fallback')) {
                ghostMark.classList.add('is-fallback');
                ghostMark.textContent = liveMark.textContent;
            } else {
                const liveImg = liveMark.querySelector('img');
                if (liveImg) {
                    const imgClone = liveImg.cloneNode(false);
                    ghostMark.append(imgClone);
                } else {
                    ghostMark.classList.add('is-fallback');
                    ghostMark.textContent = liveMark.textContent;
                }
            }
        }
        const liveHeading = head.querySelector('#example-name');
        const ghostTitle = document.createElement('div');
        ghostTitle.className = 'sw-ghost-title';
        for (const child of liveHeading.childNodes) {
            ghostTitle.append(child.cloneNode(true));
        }
        const liveAction = head.querySelector('a');
        const ghostAction = document.createElement('span');
        ghostAction.className = 'sw-ghost-action';
        for (const child of liveAction.childNodes) {
            ghostAction.append(child.cloneNode(true));
        }
        ghostHead.append(ghostMark, ghostTitle, ghostAction);
        placeGhostPart(ghost, head, ghostHead);

        const ghostReading = document.createElement('div');
        ghostReading.className = 'sw-ghost-reading';
        for (const child of readingEl.children) {
            ghostReading.append(child.cloneNode(true));
        }
        placeGhostPart(ghost, readingEl, ghostReading);

        const ghostChart = document.createElement('div');
        ghostChart.className = 'sw-ghost-chart';
        const ghostScale = document.createElement('div');
        ghostScale.className = 'sw-ghost-scale';
        for (const child of scale.children) {
            ghostScale.append(child.cloneNode(true));
        }
        const ghostCols = document.createElement('div');
        ghostCols.className = 'sw-ghost-columns';
        bars.forEach(bar => {
            const col = document.createElement('div');
            col.className = 'sw-ghost-col' + (bar.classList.contains('lit') ? ' lit' : '');
            const span = document.createElement('span');
            span.style.height = bar.firstElementChild.style.height;
            const label = document.createElement('small');
            label.textContent = bar.lastElementChild.textContent;
            col.append(span, label);
            ghostCols.append(col);
        });
        ghostChart.append(ghostScale, ghostCols);
        placeGhostPart(ghost, chartBody, ghostChart);

        const ghostSource = document.createElement('div');
        ghostSource.className = 'sw-ghost-source';
        for (const child of sourceLine.children) {
            const span = document.createElement('span');
            span.textContent = child.textContent;
            ghostSource.append(span);
        }
        placeGhostPart(ghost, sourceLine, ghostSource);
        return ghost;
    }

    function runTransition(ghost) {
        if (typeof card.animate !== 'function') {
            ghost.remove();
            return;
        }
        card.append(ghost);
        const removeGhost = () => ghost.remove();
        const outAnim = ghost.animate(
            [
                { opacity: 1, transform: 'translateX(0px)' },
                { opacity: 0, transform: 'translateX(-10px)' }
            ],
            { duration: 200, easing: 'cubic-bezier(0.4, 0, 0.2, 1)', fill: 'forwards' }
        );
        outAnim.addEventListener('finish', removeGhost, { once: true });
        outAnim.addEventListener('cancel', removeGhost, { once: true });
        activeAnimations.push(outAnim);
        ghostCleanupTimer = setTimeout(removeGhost, 260);

        [head, readingEl, scale, sourceLine].forEach(el => {
            const anim = el.animate(
                [
                    { opacity: 0, transform: 'translateX(10px)' },
                    { opacity: 1, transform: 'translateX(0px)' }
                ],
                { duration: 260, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' }
            );
            activeAnimations.push(anim);
        });

        bars.forEach((bar, i) => {
            const fill = bar.firstElementChild;
            const yearLabel = bar.lastElementChild;
            const barAnim = fill.animate(
                [
                    { transform: 'scaleY(0.12)', opacity: 0.25 },
                    { transform: 'scaleY(1)', opacity: 1 }
                ],
                {
                    duration: 260,
                    delay: i * 12,
                    easing: 'cubic-bezier(0.2, 0.7, 0.2, 1)',
                    fill: 'backwards'
                }
            );
            const labelAnim = yearLabel.animate(
                [{ opacity: 0 }, { opacity: 1 }],
                { duration: 220, delay: i * 8, easing: 'ease-out', fill: 'backwards' }
            );
            activeAnimations.push(barAnim, labelAnim);
        });
    }

    function renderMark(company) {
        const mark = card.querySelector('.ms-mark');
        const requestId = ++markRequest;
        mark.classList.remove('is-fallback');
        const applyFallback = () => {
            if (requestId !== markRequest) return;
            mark.classList.add('is-fallback');
            mark.textContent = company.fallback || company.ticker[0];
        };
        const logo = company.logo || card.getAttribute('data-logo-' + company.ticker.toLowerCase()) || '';
        if (!logo) {
            if (company.fallback) applyFallback();
            else mark.replaceChildren();
            return;
        }
        const img = document.createElement('img');
        img.src = logo;
        img.alt = '';
        img.width = 24;
        img.height = 24;
        img.decoding = 'async';
        img.addEventListener('error', applyFallback, { once: true });
        img.addEventListener('load', () => {
            if (requestId === markRequest && !img.naturalWidth) applyFallback();
        }, { once: true });
        mark.replaceChildren(img);
        if (img.complete && !img.naturalWidth) applyFallback();
    }

    function selectCompany(index, options = {}) {
        const showQuiz = quiz && index === companies.length;
        const wasQuiz = current === companies.length;
        const animate = Boolean(!showQuiz && !wasQuiz && options.animate && hasInitialized && index !== current && !motion.matches);
        stopTransition();
        const ghost = animate ? buildGhost() : null;

        current = index;
        if (quiz) {
            quiz.hidden = !showQuiz;
            stockParts.forEach(part => {part.inert = !!showQuiz;});
            card.classList.toggle('daily-featured',!!showQuiz);
            card.setAttribute('aria-labelledby',showQuiz?'quiz-slide-name':'example-name');
            if (showQuiz) {
                controls.forEach((button,i)=>button.setAttribute('aria-pressed',String(i===index)));
                return;
            }
        }
        const company = companies[index];
        const { name, ticker, values } = company;
        measures = values;
        card.dataset.ticker = ticker;
        const heading = card.querySelector('#example-name');
        const symbol = document.createElement('span');
        symbol.textContent = ticker;
        heading.replaceChildren(name + ' ', symbol);
        renderMark(company);
        const link = card.querySelector('.company-head a');
        link.href = 'sethistock.html?ticker=' + ticker;
        link.setAttribute('aria-label', 'Open ' + name + ' in SethiStock');
        controls.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));

        if (animate) card.classList.add('is-company-switching');
        chart(measure);
        if (animate) {
            void plot.offsetHeight;
            card.classList.remove('is-company-switching');
            runTransition(ghost);
        }
        hasInitialized = true;
    }

    function schedule() {
        clearTimeout(timer);
        timer = null;
        if (!playing || document.hidden || (!explicitPlay && card.matches(':hover, :focus-within'))) return;
        timer = setTimeout(() => {
            selectCompany((current + 1) % controls.length, { animate: true });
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
        explicitPlay = false;
        selectCompany(i, { animate: hasInitialized && i !== current });
        if (!pausedByUser && !motion.matches) {
            setPlaying(true);
        } else {
            setPlaying(false);
        }
    }));
    toggle.addEventListener('click', () => {
        const nextPlaying = !playing;
        pausedByUser = !nextPlaying;
        explicitPlay = nextPlaying;
        setPlaying(nextPlaying);
    });
    motion.addEventListener('change', () => {
        if (motion.matches) {
            explicitPlay = false;
            setPlaying(false);
        } else if (!pausedByUser) {
            setPlaying(true);
        }
    });
    document.addEventListener('visibilitychange', schedule);
    for (const event of ['pointerenter','pointerleave','focusin','focusout']) {
        card.addEventListener(event, e => {
            if (event === 'pointerenter') explicitPlay = false;
            if (event === 'focusin' && e.target !== toggle) explicitPlay = false;
            queueMicrotask(schedule);
        });
    }
    card.addEventListener('pointermove', e => {
        if (explicitPlay && !toggle.contains(e.target)) {
            explicitPlay = false;
            schedule();
        }
    });
    selectCompany(0);
    setPlaying(playing);
})();
