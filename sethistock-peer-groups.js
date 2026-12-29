// SW-79 pilot. The group describes the overlap, not the scope of the financials.
(() => {
    const groups = {
        AMZN: [
            ['E-commerce', ['WMT','BABA','EBAY'], 'Retailers and marketplaces competing for online orders.'],
            ['Cloud computing', ['MSFT','GOOGL','ORCL'], 'Cloud infrastructure and services competing with AWS.'],
            ['Digital advertising', ['GOOGL','META','PINS'], 'Platforms competing for advertisers’ budgets.'],
            ['Large-cap technology', ['MSFT','GOOGL','AAPL','META'], 'Large technology businesses with several income streams.']
        ]
    };
    const canonical = symbol => symbol === 'GOOG' ? 'GOOGL' : symbol;
    window.configurePeerGroups = (ticker, defaults, render) => {
        const head = document.querySelector('#peer-table-head');
        const panel = head.closest('table').parentElement;
        document.querySelector('#peer-groups')?.remove();
        if (!Object.hasOwn(groups, ticker)) return render(defaults);
        const root = document.createElement('section');
        root.id = 'peer-groups';
        root.setAttribute('aria-label','Peer selection');
        root.className = 'mb-4 text-sm';
        root.innerHTML = `<div class="flex flex-wrap items-center gap-2">
            <label for="peer-group" class="font-bold">Compare by</label>
            <select id="peer-group" class="border rounded-lg px-3 py-2" style="background:var(--sw-inset);color:var(--sw-fg);max-width:100%"></select>
            </div><p class="my-3" style="color:var(--sw-secondary)"></p>
            <div class="flex flex-wrap items-center gap-2">
                <div class="flex flex-wrap gap-2" data-chips></div>
                <form class="flex gap-1">
                    <input aria-label="Peer ticker" class="rounded-lg px-2 py-1 w-24 border" style="background:var(--sw-inset);color:var(--sw-fg)" placeholder="Ticker" maxlength="12" required>
                    <button class="rounded-lg px-2 py-1 font-bold" style="color:var(--quant)">+ Add</button>
                </form>
            </div><div role="status" class="mt-2"></div>`;
        panel.before(root);
        const select = root.querySelector('select');
        const chips = root.querySelector('[data-chips]');
        const input = root.querySelector('input');
        const status = root.querySelector('[role=status]');
        groups[ticker].forEach(([label],i)=>select.add(new Option(label,String(i))));
        let peers;
        const redraw = () => {
            chips.replaceChildren();
            status.textContent = '';
            peers.forEach(symbol => {
                const b = document.createElement('button');
                b.type = 'button';
                b.textContent = symbol + ' ×';
                b.className = 'rounded-lg px-2 py-1 font-semibold';
                b.style.background = 'var(--sw-high)';
                b.setAttribute('aria-label','Remove '+symbol);
                b.onclick = () => {
                    peers = peers.filter(s => s !== symbol);
                    redraw();
                    input.focus();
                };
                chips.append(b);
            });
            return render(peers.slice());
        };
        const choose = () => {
            const [,symbols,why] = groups[ticker][select.selectedIndex];
            root.querySelector('p').textContent = why+' Figures cover whole companies. Reporting dates may differ.';
            peers = symbols.slice();
            input.value = '';
            return redraw();
        };
        select.onchange = choose;
        root.querySelector('form').onsubmit = event => {
            event.preventDefault();
            const next = canonical(input.value.trim().toUpperCase());
            if (!/^[A-Z][A-Z0-9-]{0,9}$/.test(next) || ['SPY','DIA','QQQ'].includes(next))
                return status.textContent = 'Enter a US-listed company ticker.';
            if (next === ticker || peers.includes(next)) return status.textContent = 'Already included.';
            if (peers.length >= 4) return status.textContent = 'Remove one company first.';
            peers.push(next);
            input.value = '';
            redraw();
            input.focus();
        };
        window.addEventListener('sethistock:analysis-start', () => root.remove(), {once:true});
        return choose();
    };
})();
