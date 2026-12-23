// All three cases are fictional. The first six observations are known at the start.
// Each subsequent report is revealed only after the player commits to a weight.
(() => {
    'use strict';

    const cases = {
        cloud: {
            name: 'Cloud software',
            revenue: [80, 90, 94, 109, 121, 137, 166, 181, 188],
            cash: [17, 18, 21, 25, 23, 15, 9, 20, 34],
            returns: [[-18, -4], [8, 5], [19, 3]],
            reports: [
                ['Can the growth pay for itself?', 'Sales are climbing, but the company is spending heavily on data centres. Check how much cash was left over last quarter.', 'Borrowing costs are rising.', 'The company plans to borrow to fund its next expansion.'],
                ['Customers sign up. Cash falls again.', 'The new data centres attracted customers faster than expected. The cost of opening them cut quarterly free cash flow to £9m.', 'The policy rate rose again.', 'Management has now fixed its borrowing costs for two years.'],
                ['Growth is slowing. Cash is recovering.', 'The company finished building its data centres. Sales growth slowed this quarter, while free cash flow more than doubled.', 'Interest rates held steady.', 'Two large corporate customers are due to renew their contracts next quarter.'],
                ['Renewals are in.', 'Both customers renewed at lower prices. Revenue grew modestly and cash generation improved as construction spending fell.', 'What changed?', 'Free cash flow recovered before the shares regained their starting value. Compare the outcome with a fixed allocation.']
            ]
        },
        airline: {
            name: 'Airline',
            revenue: [344, 368, 421, 355, 369, 414, 490, 403, 382],
            cash: [28, 35, 49, 19, 27, 29, 63, 24, 12],
            returns: [[14, 2], [-12, 4], [-9, -2]],
            reports: [
                ['More passengers, less cash per seat?', 'Bookings are ahead of last summer. A shift to longer routes has increased both ticket sales and fuel consumption.', 'Fuel prices are volatile.', 'The airline locked in most of its summer fuel at a fixed price. That agreement ends next quarter.'],
                ['A record summer.', 'Full flights and fixed fuel costs helped the airline generate £63m of cash. A competitor is now offering cheaper tickets on its busiest routes.', 'The fuel contract expires.', 'Replacing it at today’s price would raise the airline’s fuel bill.'],
                ['Keeping the planes full.', 'The airline matched its rival’s fares. Revenue still beat last year’s fourth quarter, but higher fuel costs ate into the gains.', 'Oil prices have eased.', 'The airline has also announced a major maintenance programme for its older planes.'],
                ['Maintenance takes its toll.', 'Several aircraft spent longer in the hangar than planned. Lower fuel prices helped, but cancelled flights and repairs cut cash generation.', 'What changed?', 'The summer peak hid two risks. The fuel agreement was temporary and the fleet needed expensive work.']
            ]
        },
        retail: {
            name: 'Sports retailer',
            revenue: [185, 191, 204, 240, 202, 208, 201, 247, 220],
            cash: [12, 16, 14, 34, 13, 6, 3, 39, 19],
            returns: [[-11, 1], [21, 6], [-4, 3]],
            reports: [
                ['A warehouse full of trainers.', 'The retailer bought extra stock for a new product launch. Sales are growing, but cash is tied up in unsold inventory.', 'Household budgets are tight.', 'Competitors have started discounting footwear. The retailer is still charging full price.'],
                ['A costly clearance sale.', 'The new range sold slowly. Discounts cleared much of the stock, but quarterly free cash flow fell to £3m.', 'Holiday orders are arriving.', 'The company has reduced its orders and negotiated longer payment terms with suppliers.'],
                ['A holiday rebound.', 'The retailer generated £39m of free cash flow. Some of that cash is earmarked for supplier payments delayed until next quarter.', 'Suppliers want payment.', 'Management says it will keep less inventory on hand and open fewer stores.'],
                ['Cash settles back down.', 'Delayed bills have been paid. Revenue and cash flow both beat the same quarter last year, but new store openings fell short of expectations.', 'What changed?', 'Moving a payment across a reporting date boosted one quarter’s cash flow. The next report helped separate timing from trading performance.']
            ]
        }
    };

    const el = id => document.getElementById(id);
    const weights = [0, 5, 10, 20];
    const startingValue = 100000;
    const rounds = [];
    let active = cases.cloud;
    let allocation = null;
    let total = startingValue;
    let index = startingValue;
    let metric = 'revenue';
    let phase = 'choice';
    let pendingCase;
    let previousRun;

    const pounds = value => '£' + Math.round(Math.abs(value)).toLocaleString('en-GB');
    const signed = value => (Math.round(Math.abs(value)) === 0 ? '' : value < 0 ? '−' : '+') + pounds(value);
    const pct = value => (value > 0 ? '+' : '') + Number(value.toFixed(2)) + '%';
    const colour = value => value === 0 ? '' : value < 0 ? 'down' : 'up';

    function portfolioReturn(weight, [stockReturn, indexReturn]) {
        return (weight * stockReturn + (100 - weight) * indexReturn) / 100;
    }

    function showChart() {
        const last = 5 + rounds.length;
        const series = active[metric];
        const points = series.slice(last - 5, last + 1);
        const unit = metric === 'cash' ? 5 : 20;
        const ceiling = Math.ceil(Math.max(...points) * 1.24 / unit) * unit;
        const growth = (series[last] / series[last - 1] - 1) * 100;
        el('rev').setAttribute('aria-pressed', String(metric === 'revenue'));
        el('fcf').setAttribute('aria-pressed', String(metric === 'cash'));
        el('current').textContent = pounds(series[last]) + 'm';
        el('change').textContent = pct(growth) + ' vs last quarter';
        el('change').className = colour(growth);
        const labels = [];
        el('bars').innerHTML = points.map((value, j) => {
            const quarter = last - 5 + j;
            const period = 'Y' + (1 + Math.floor(quarter / 4)) + ' Q' + (1 + quarter % 4);
            const height = 100 * value / ceiling;
            labels.push(period + ' ' + pounds(value) + 'm');
            return '<div class="col"><b style="bottom:calc(' + height + '% + 3px)">' + value +
                '</b><div class="bar" style="height:' + height + '%"></div><small>' + period + '</small></div>';
        }).join('');
        el('bars').setAttribute('aria-label', (metric === 'cash' ? 'Free cash flow' : 'Revenue') + ', ' + labels.join(', '));
    }

    function render() {
        const n = rounds.length;
        el('stage').textContent = n === 3 ? 'Replay complete' : phase === 'results' ?
            'Quarter ' + n + ' results' : 'Decision ' + (n + 1) + ' of 3';
        el('progress').innerHTML = [0, 1, 2].map(i =>
            '<i class="' + (i < n ? 'done' : i === n ? 'current' : '') + '"></i>').join('');
        el('total').textContent = pounds(total);
        el('bench').textContent = pounds(index);
        el('gap').textContent = signed(total - index);
        el('sector').textContent = active.name;
        const report = active.reports[n];
        ['headline', 'brief', 'context', 'contextNote'].forEach((key, i) => el(key).textContent = report[i]);
        showChart();
        el('choice').hidden = phase !== 'choice';
        el('result').hidden = phase === 'choice';
        if (phase === 'choice') {
            el('last-choice').hidden = !previousRun;
            el('last-choice').textContent = previousRun
                ? 'Last time you chose ' + previousRun.weights[n] + '% for this quarter.' : '';
            choose(null);
        }
    }

    function choose(weight) {
        allocation = weight;
        for (const button of document.querySelectorAll('.weights button')) {
            button.setAttribute('aria-pressed', String(Number(button.dataset.w) === weight));
        }
        const holding = total * weight / 100;
        el('fill').style.width = (weight || 0) + '%';
        el('position').textContent = weight === null ? '—' : pounds(holding);
        el('rest').textContent = weight === null ? '—' : pounds(total - holding);
        el('impact').textContent = weight === null ? 'Choose a weight to see the impact of a 20% share price fall.' :
            weight === 0 ? 'Your portfolio would track the index this quarter.' :
            'If the shares fell 20% and the index stayed flat, you would lose ' + pounds(holding * 0.20) + '.';
        el('reveal').disabled = weight === null;
    }

    function list(rows) {
        el('returns').replaceChildren();
        for (const [label, value, style] of rows) {
            const item = document.createElement('div');
            const title = document.createElement('dt');
            const amount = document.createElement('dd');
            title.textContent = label;
            amount.textContent = value;
            if (style === 'selected') item.className = style;
            else if (style) amount.className = style;
            item.append(title, amount);
            el('returns').append(item);
        }
    }

    function moveTo(key) {
        el(key).focus({ preventScroll: true });
        document.querySelector('.track').scrollIntoView({ block: 'start' });
    }

    function reveal() {
        const n = rounds.length;
        if (phase !== 'choice' || allocation === null || n >= 3) return;
        const [stock, market] = active.returns[n];
        const rate = portfolioReturn(allocation, active.returns[n]);
        // Compare this quarter with investing the same starting balance in the index.
        const difference = total * (rate - market) / 100;
        total *= 1 + rate / 100;
        index *= 1 + market / 100;
        const note = el('note').value.trim();
        rounds.push({ weight: allocation, rate });
        const summary = document.createElement('section');
        summary.innerHTML = '<div class="between"><strong>Quarter ' + (n + 1) + ' · ' + allocation +
            '% weight</strong><b class="' + colour(rate) + '">' + pct(rate) +
            '</b></div><p class="small muted">Company ' + pct(stock) + ' · Index ' + pct(market) + '</p>';
        if (note) {
            const text = document.createElement('p');
            text.className = 'small note';
            text.textContent = note;
            summary.append(text);
        }
        el('history').append(summary);
        phase = 'results';
        render();
        el('resultLabel').textContent = 'Quarter ' + (n + 1) + ' of 3';
        el('resultTitle').textContent = allocation === 0 ? 'You matched the index.' :
            pounds(difference) + (difference > 0 ? ' ahead this quarter.' : ' behind this quarter.');
        el('explain').textContent = 'The shares returned ' + pct(stock) + ' and the index returned ' +
            pct(market) + '. You put ' + allocation + '% into the company.';
        list([['Company', pct(stock), colour(stock)], ['Index', pct(market), colour(market)],
            ['Your return', pct(rate), colour(rate)], ['Portfolio value', pounds(total)], ['Benchmark value', pounds(index)]]);
        el('summary').textContent = note ? 'Your reasoning · ' + note :
            'The quarterly comparison uses the same starting balance for both choices. The top bar shows your overall result.';
        el('next').textContent = n === 2 ? 'Compare strategies →' : 'Make decision ' + (n + 2) + ' →';
        moveTo('resultTitle');
    }

    function finish() {
        phase = 'finished';
        el('resultLabel').textContent = 'Three-quarter review';
        window.dispatchEvent(new Event('sethiway:replay-finished'));
        el('resultTitle').textContent = Math.abs(total - index) < 0.5 ? 'You matched the index.' :
            pounds(total - index) + (total > index ? ' ahead of the index.' : ' behind the index.');
        el('explain').textContent = 'How would you have done by sticking to one allocation for all three quarters?';
        const fixed = weights.map(w => {
            const value = active.returns.reduce((balance, pair) =>
                balance * (1 + portfolioReturn(w, pair) / 100), startingValue);
            return [w === 0 ? 'Index only' : w + '% every quarter', pounds(value)];
        });
        list([['Your decisions', pounds(total), 'selected'], ...fixed]);
        const path = choices => choices.map(w => w + '%').join(' → ');
        const current = 'Your weights were ' + path(rounds.map(r => r.weight)) + '.';
        if (previousRun) {
            const difference = total - previousRun.total;
            const comparison = Math.abs(difference) < .5 ? 'You matched your previous result' :
                'You finished ' + pounds(difference) + (difference > 0 ? ' ahead of' : ' behind') + ' your previous result';
            el('summary').textContent = current + ' ' + comparison + ' of ' + pounds(previousRun.total) +
                ' (' + path(previousRun.weights) + ').';
        } else {
            el('summary').textContent = current + ' Replay to see what changes when you adjust one decision.';
        }
        el('next').textContent = 'Replay this case';
        const keys = Object.keys(cases);
        const next = keys[(keys.indexOf(el('scenario').value) + 1) % keys.length];
        el('another').dataset.next = next;
        el('another').textContent = 'Try ' + cases[next].name.toLowerCase() + ' →';
        el('another').hidden = false;
        moveTo('resultTitle');
    }

    function reset(key, replay = false) {
        el('replay-award').textContent = '';
        previousRun = replay ? {total, weights: rounds.map(r => r.weight)} : null;
        el('scenario').value = key;
        active = cases[key];
        phase = 'choice';
        rounds.length = 0;
        total = index = startingValue;
        metric = 'revenue';
        el('note').value = '';
        el('history').replaceChildren();
        el('another').hidden = true;
        render();
        window.scrollTo(0, 0);
    }

    function requestReset(key) {
        if (phase === 'finished' || (!rounds.length && !el('note').value.trim() && allocation === null)) {
            reset(key);
            return;
        }
        pendingCase = key;
        el('confirm-reset').showModal();
    }

    for (const weight of weights) {
        const button = document.createElement('button');
        button.dataset.w = weight;
        button.textContent = weight + '%';
        button.onclick = () => choose(weight);
        document.querySelector('.weights').append(button);
    }
    el('rev').onclick = () => { metric = 'revenue'; showChart(); };
    el('fcf').onclick = () => { metric = 'cash'; showChart(); };
    el('reveal').onclick = reveal;
    el('help').onclick = () => el('rules').showModal();
    el('close-help').onclick = () => el('rules').close();
    el('restart').onclick = () => requestReset(el('scenario').value);
    el('scenario').onchange = event => {
        const key = event.target.value;
        event.target.value = Object.keys(cases).find(k => cases[k] === active);
        requestReset(key);
    };
    el('cancel-reset').onclick = () => el('confirm-reset').close();
    el('do-reset').onclick = () => {
        el('confirm-reset').close();
        reset(pendingCase);
        el('headline').focus({ preventScroll: true });
    };
    el('another').onclick = () => {
        reset(el('another').dataset.next);
        el('headline').focus({ preventScroll: true });
    };
    el('next').onclick = () => {
        if (phase === 'finished') {
            reset(el('scenario').value, true);
            el('headline').focus({ preventScroll: true });
        } else if (rounds.length === 3) finish();
        else {
            phase = 'choice';
            el('note').value = '';
            render();
            moveTo('headline');
        }
    };
    reset('cloud');
})();
