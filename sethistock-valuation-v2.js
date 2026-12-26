(() => {
    'use strict';

    if (window.__sethiStockValuationV2Installed) return;
    window.__sethiStockValuationV2Installed = true;

    const VERSION = '4d1';
    const MODEL = {
        mode: 'reverse',
        terminal: 'exit',
        sensitivity: 'exit',
        seededTicker: null,
        last: null,
        macroRealYield: 2.0
    };

    const clamp = (value, min, max) => Math.min(max, Math.max(min, Number(value)));
    const finite = value => Number.isFinite(Number(value));
    const num = (id, fallback = 0) => {
        const element = document.getElementById(id);
        const value = element ? Number(element.value) : NaN;
        return Number.isFinite(value) ? value : fallback;
    };
    const setText = (id, value) => {
        const element = document.getElementById(id);
        if (element) element.textContent = value;
    };
    const setValue = (id, value) => {
        const element = document.getElementById(id);
        if (element && finite(value)) element.value = Number(value);
    };
    const pct = (value, digits = 1) => finite(value) ? `${Number(value).toFixed(digits)}%` : 'N/A';
    const multiple = value => finite(value) ? `${Number(value).toFixed(1)}x` : 'N/A';
    const price = value => finite(value) && Number(value) >= 0 ? `$${Number(value).toFixed(2)}` : 'N/A';
    const money = value => {
        if (!finite(value)) return 'N/A';
        const amount = Number(value);
        const sign = amount < 0 ? '-' : '';
        const abs = Math.abs(amount);
        if (abs >= 1e12) return `${sign}$${(abs / 1e12).toFixed(2)}T`;
        if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(2)}B`;
        if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(1)}M`;
        return `${sign}$${abs.toFixed(0)}`;
    };
    const signedPct = value => finite(value) ? `${Number(value) >= 0 ? '+' : ''}${Number(value).toFixed(1)}%` : 'N/A';

    function parseCompactMoney(text) {
        const raw = String(text || '').replace(/,/g, '').trim();
        const match = raw.match(/\$?(-?[\d.]+)\s*([TMBK])?/i);
        if (!match) return null;
        const value = Number(match[1]);
        if (!Number.isFinite(value)) return null;
        const factor = ({ T: 1e12, B: 1e9, M: 1e6, K: 1e3 })[(match[2] || '').toUpperCase()] || 1;
        return value * factor;
    }

    function parseNumberText(id) {
        const raw = document.getElementById(id)?.textContent || '';
        const match = raw.replace(/,/g, '').match(/-?[\d.]+/);
        return match ? Number(match[0]) : null;
    }

    function currentState() {
        try {
            if (typeof state === 'object' && state) return state;
        } catch (_) {}
        return {};
    }

    function stockInputs() {
        const s = currentState();
        const livePrice = Number(s.price) || parseNumberText('display-price') || 0;
        const shares = Number(s.shares) || 0;
        const fcf = Number(s.fcf) || 0;
        const beta = parseNumberText('stat-beta') || 1.0;
        const marketCap = parseCompactMoney(document.getElementById('stat-mkt')?.textContent) || (livePrice > 0 && shares > 0 ? livePrice * shares : 0);
        const evEbitda = parseNumberText('stat-ev');
        const balanceLabel = String(document.getElementById('stat-balance-label')?.textContent || '').toLowerCase();
        const balanceRatioRaw = parseNumberText('stat-balance');
        const netDebtEbitda = finite(balanceRatioRaw) ? (balanceLabel.includes('cash') ? -Math.abs(balanceRatioRaw) : Number(balanceRatioRaw)) : null;

        let ebitda = Number(s.ebitda) || 0;
        if (!(ebitda > 0) && marketCap > 0 && finite(evEbitda) && finite(netDebtEbitda)) {
            const denominator = Number(evEbitda) - Number(netDebtEbitda);
            if (denominator > 0.5) ebitda = marketCap / denominator;
        }
        if (!(ebitda > 0) && fcf > 0) ebitda = fcf / 0.55;

        const netDebt = ebitda > 0 && finite(netDebtEbitda) ? ebitda * Number(netDebtEbitda) : 0;
        return {
            ticker: String(s.ticker || document.getElementById('display-ticker')?.textContent || '').trim().toUpperCase(),
            price: livePrice,
            shares,
            fcf,
            beta,
            marketCap,
            evEbitda,
            netDebtEbitda,
            netDebt,
            ebitda
        };
    }

    function markup() {
        return `
            <div class="sw31-header">
                <div class="sw31-header-title">
                    <h3>Valuation</h3>
                    <p class="sw31-subtitle">A clear DCF view by default, with the full valuation workbench one click away.</p>
                </div>
            </div>

            <details id="valuation-guide" class="sw31-disclosure">
                <summary>How these valuation models work</summary>
                <div class="sw31-disclosure-body">
                    <div class="sw31-disclosure-grid">
                        <div class="sw31-disclosure-item">
                            <h5>Standard view</h5>
                            <p>A forward DCF with the core assumptions exposed, plus Bear, Base and Bull scenarios, a 5&times;5 sensitivity grid and the fair value range chart.</p>
                        </div>
                        <div class="sw31-disclosure-item">
                            <h5>Advanced view</h5>
                            <p>Adds Reverse DCF, terminal-method controls, the full discount-rate engine, indicative WACC, sensitivity toggles and the LBO Lab.</p>
                        </div>
                        <div class="sw31-disclosure-item">
                            <h5>Market-implied growth</h5>
                            <p>Solves for the constant FCF CAGR required for the DCF to match today's share price under the selected discount rate and terminal assumptions.</p>
                        </div>
                        <div class="sw31-disclosure-item">
                            <h5>Discount rate and WACC</h5>
                            <p id="val-rate-note">Current FCF is Operating Cash Flow minus CapEx, so Cost of Equity (nominal risk-free rate plus Beta &times; ERP) is the default discount basis. Macro real yield is inherited from the existing SethiMacro bridge when available. WACC uses an editable debt-weight proxy and should be treated as indicative until a full FCFF capital-structure model is added.</p>
                        </div>
                        <div class="sw31-disclosure-item">
                            <h5>Scenarios and sensitivity</h5>
                            <p>Bear, Base and Bull cases and both 5&times;5 matrices are recomputed locally from the same assumptions rather than arbitrary bands. Zero extra valuation requests are made.</p>
                        </div>
                        <div class="sw31-disclosure-item">
                            <h5>Reset assumptions</h5>
                            <p>Restores the current company's starting seeded DCF and discount-rate inputs (including Exit Multiple terminal method and Cost of Equity basis) without changing your view mode.</p>
                        </div>
                    </div>
                </div>
            </details>

            <input id="disc-num" type="hidden" value="7.0"><input id="disc-sld" type="hidden" value="7.0">

            <div class="sw31-snapshot-grid">
                ${snapshotCard('Current Price', 'val-snap-price', 'text-gray-900')}
                ${snapshotCard('Implied FCF CAGR', 'val-snap-implied', 'text-blue-700')}
                ${snapshotCard('Base Fair Value', 'val-snap-base', 'text-gray-900')}
                ${snapshotCard('Upside / Downside', 'val-snap-upside', 'text-gray-900')}
                ${snapshotCard('Discount Rate', 'val-snap-rate', 'text-indigo-700')}
            </div>

            <section class="sw31-workbench sw31-card">
                <div class="sw31-workbench-head">
                    <div>
                        <h4>DCF Workbench</h4>
                        <p id="valuation-mode-copy" class="sw31-note">Solve the FCF growth rate today's share price requires.</p>
                    </div>
                    <div class="sw31-segmented" role="group" aria-label="DCF mode">
                        <button type="button" data-valuation-mode="reverse" class="valuation-mode-btn sw31-seg-btn">Reverse DCF</button>
                        <button type="button" data-valuation-mode="forward" class="valuation-mode-btn sw31-seg-btn">Forward DCF</button>
                    </div>
                </div>

                <div class="sw31-assumptions-results">
                    <div class="sw31-assumptions-col">
                        <div class="sw31-subcard sw31-core-card">
                            <div class="sw31-subcard-head">
                                <p class="sw31-eyebrow">Core assumptions</p>
                                <button type="button" id="val-reset-btn" class="sw31-reset-btn">Reset assumptions</button>
                            </div>
                            <p id="val-reset-status" class="sw31-sr-only" role="status" aria-live="polite"></p>
                            <div class="sw31-input-grid">
                                ${inputBox('Projection Years', 'val-years', 5, 1, 15, 1, '')}
                                <div id="val-growth-field">${inputBox('FCF Growth', 'val-growth', 10, -40, 80, 0.5, '%')}</div>
                                ${inputBox('Exit Multiple', 'val-exit-multiple', 18, 3, 60, 0.5, 'x')}
                                ${inputBox('Terminal Growth', 'val-perp-growth', 2.5, -1, 7, 0.1, '%')}
                            </div>
                            <div class="sw31-terminal-wrap">
                                <p class="sw31-eyebrow">Terminal method</p>
                                <div class="sw31-terminal-grid" role="group" aria-label="Terminal method">
                                    <button type="button" data-terminal="exit" class="valuation-terminal-btn sw31-choice-btn">Exit Multiple</button>
                                    <button type="button" data-terminal="gordon" class="valuation-terminal-btn sw31-choice-btn">Gordon Growth</button>
                                </div>
                            </div>
                        </div>

                        <div class="sw31-subcard sw31-rate-card rounded-xl">
                            <div class="sw31-subcard-head">
                                <div>
                                    <p class="sw31-eyebrow">Discount-rate engine</p>
                                    <p class="sw31-note">Cost of Equity default; indicative WACC alongside.</p>
                                </div>
                                <div class="sw31-segmented sw31-segmented--compact" role="group" aria-label="Discount rate basis">
                                    <button type="button" data-rate-basis="coe" class="valuation-rate-btn sw31-seg-btn">CoE</button>
                                    <button type="button" data-rate-basis="wacc" class="valuation-rate-btn sw31-seg-btn">WACC</button>
                                </div>
                            </div>
                            <div class="sw31-input-grid">
                                ${inputBox('Real Yield', 'val-real-yield', 2.0, -2, 8, 0.1, '%')}
                                ${inputBox('Inflation Exp.', 'val-inflation', 2.5, 0, 8, 0.1, '%')}
                                ${inputBox('Beta', 'val-beta', 1.0, 0.1, 3, 0.05, 'x')}
                                ${inputBox('Equity Risk Prem.', 'val-erp', 5.0, 2, 10, 0.1, '%')}
                                ${inputBox('Debt Weight', 'val-debt-weight', 10, 0, 70, 1, '%')}
                                ${inputBox('Pre-tax Cost Debt', 'val-cost-debt', 5.5, 1, 20, 0.1, '%')}
                                ${inputBox('Tax Rate', 'val-tax', 21, 0, 40, 1, '%')}
                            </div>
                            <div class="sw31-mini-grid">
                                ${miniStat('Nominal Rf', 'val-rf')}
                                ${miniStat('Cost Equity', 'val-coe')}
                                ${miniStat('Indicative WACC', 'val-wacc')}
                            </div>
                        </div>
                    </div>

                    <div class="sw31-results-col">
                        <p id="dcf-warning" class="sw31-warning hidden" role="alert">Insufficient positive FCF, share count or price to run the valuation engine.</p>

                        <div id="val-reverse-result" class="sw31-implied-card">
                            <p class="sw31-eyebrow sw31-eyebrow--blue">Market-implied expectation</p>
                            <div class="sw31-implied-row">
                                <div class="sw31-implied-figure"><span id="val-implied-growth">--</span><span class="sw31-implied-unit">FCF CAGR</span></div>
                                <span id="val-implied-context" class="sw31-implied-context">--</span>
                            </div>
                        </div>

                        <div class="sw31-target-grid">
                            ${targetCard('Exit Multiple DCF', 'val-target-exit', 'text-blue-700')}
                            ${targetCard('Gordon Growth DCF', 'val-target-gordon', 'text-emerald-700')}
                        </div>

                        <section class="sw31-scenarios-card">
                            <div class="sw31-subcard-head">
                                <div>
                                    <h4>Scenario Valuation</h4>
                                    <p class="sw31-note">Bear, Base and Bull flex growth, discount rate and terminal assumptions coherently.</p>
                                </div>
                                <span id="val-scenario-method" class="sw31-method-label">Exit Multiple</span>
                            </div>
                            <div id="valuation-scenarios" class="sw31-scenarios-list"></div>
                            <div class="sw31-base-footer">
                                <span>Base assumptions</span>
                                <span id="val-base-assumptions">--</span>
                            </div>
                        </section>
                    </div>
                </div>
            </section>

            <div class="sw31-bottom-grid">
                <section class="sw31-card sw31-sensitivity-card">
                    <div class="sw31-workbench-head">
                        <div>
                            <h4>Sensitivity Analysis</h4>
                            <p class="sw31-note">25 live valuations around the selected base assumptions.</p>
                        </div>
                        <div class="sw31-segmented sw31-segmented--compact" role="group" aria-label="Sensitivity axes">
                            <button type="button" data-sensitivity="exit" class="valuation-sensitivity-btn sw31-seg-btn">Rate &times; Exit</button>
                            <button type="button" data-sensitivity="gordon" class="valuation-sensitivity-btn sw31-seg-btn">Rate &times; Growth</button>
                        </div>
                    </div>
                    <div id="valuation-sensitivity" class="sw31-matrix-scroll"></div>
                </section>

                <section class="sw31-card sw31-range-card">
                    <div class="sw31-card-head-simple">
                        <h4>Fair Value Range</h4>
                        <p class="sw31-note">Ranges come from actual model sensitivities and scenarios rather than arbitrary &plusmn;15% bands.</p>
                    </div>
                    <div id="football-field" class="sw31-football-field"></div>
                </section>
            </div>

            <div class="sw31-lbo-slot"></div>

            <details id="valuation-lbo-details" class="sw31-lbo-details">
                <summary class="sw31-lbo-summary">
                    <div>
                        <h4>LBO Lab &rarr;</h4>
                        <p class="sw31-note">A simplified sponsor-return model using EBITDA, separate entry/exit multiples and cash-sweep debt paydown.</p>
                    </div>
                    <span class="sw31-eyebrow">Open / Close</span>
                </summary>
                <div class="sw31-lbo-body">
                    <div class="grid grid-cols-1 xl:grid-cols-3 gap-6">
                        <div class="xl:col-span-2 grid grid-cols-2 md:grid-cols-3 gap-3">
                            ${inputBox('Entry Multiple', 'lbo-entry-mult', 15, 3, 40, 0.5, 'x')}
                            ${inputBox('Exit Multiple', 'lbo-exit-mult', 15, 3, 40, 0.5, 'x')}
                            ${inputBox('Debt Funding', 'lbo-debt-pct', 55, 0, 85, 1, '%')}
                            ${inputBox('Interest Rate', 'lbo-interest', 7, 1, 20, 0.25, '%')}
                            ${inputBox('EBITDA Growth', 'lbo-ebitda-growth', 8, -20, 40, 0.5, '%')}
                            ${inputBox('FCF Conversion', 'lbo-fcf-conversion', 55, 5, 95, 1, '%')}
                            ${inputBox('Holding Period', 'lbo-years', 5, 1, 10, 1, ' yrs')}
                        </div>
                        <div class="grid grid-cols-2 xl:grid-cols-1 gap-3">
                            ${targetCard('Implied IRR', 'lbo-irr', 'text-gray-900')}
                            ${targetCard('Multiple on Money', 'lbo-mom', 'text-gray-900')}
                            ${miniStat('Exit Debt', 'lbo-exit-debt')}
                            ${miniStat('Debt Paid Down', 'lbo-debt-paid')}
                        </div>
                    </div>
                    <div id="lbo-baseline-note" class="sw31-lbo-note"></div>
                </div>
            </details>
        `;
    }

    function snapshotCard(label, id, colour) {
        return `<div class="sw31-snap-card"><p class="sw31-eyebrow">${label}</p><p id="${id}" class="sw31-snap-val ${colour}">--</p></div>`;
    }
    function targetCard(label, id, colour) {
        return `<div class="sw31-target-card"><p class="sw31-eyebrow">${label}</p><p id="${id}" class="sw31-target-val ${colour}">--</p></div>`;
    }
    function miniStat(label, id) {
        return `<div class="sw31-mini-stat"><p class="sw31-eyebrow">${label}</p><p id="${id}" class="sw31-mini-val">--</p></div>`;
    }
    function inputBox(label, id, value, min, max, step, suffix) {
        const suffixHtml = suffix ? `<span class="sw31-input-unit">${suffix}</span>` : '';
        return `<label class="sw31-field"><span class="sw31-field-label">${label}</span><div class="sw31-input-wrap"><input id="${id}" type="number" min="${min}" max="${max}" step="${step}" value="${value}" class="sw31-input">${suffixHtml}</div></label>`;
    }

    function buildUI() {
        const root = document.getElementById('valuation');
        if (!root) return false;
        root.innerHTML = markup();
        root.dataset.valuationV2 = VERSION;
        root.dataset.sw31 = '1';
        bindUI();
        syncButtons();
        return true;
    }

    const DCF_INPUT_IDS = [
        'val-years', 'val-growth', 'val-exit-multiple', 'val-perp-growth',
        'val-real-yield', 'val-inflation', 'val-beta', 'val-erp',
        'val-debt-weight', 'val-cost-debt', 'val-tax'
    ];
    const DCF_STATIC_DEFAULTS = {
        'val-years': '5', 'val-growth': '10', 'val-exit-multiple': '18', 'val-perp-growth': '2.5',
        'val-real-yield': '2.0', 'val-inflation': '2.5', 'val-beta': '1.0', 'val-erp': '5.0',
        'val-debt-weight': '10', 'val-cost-debt': '5.5', 'val-tax': '21'
    };

    function snapshotSeededInputs() {
        const snap = {};
        DCF_INPUT_IDS.forEach(id => {
            const el = document.getElementById(id);
            if (el) snap[id] = el.value;
        });
        MODEL.seededInputs = snap;
    }

    function resetAssumptions() {
        const source = MODEL.seededInputs || DCF_STATIC_DEFAULTS;
        DCF_INPUT_IDS.forEach(id => {
            const el = document.getElementById(id);
            if (el && source[id] !== undefined) {
                el.value = source[id];
                if (id === 'val-growth') delete el.dataset.forwardGrowth;
            }
        });
        MODEL.terminal = 'exit';
        MODEL.rateBasis = 'coe';
        MODEL.sensitivity = 'exit';
        setText('val-reset-status', 'Valuation assumptions reset to starting values.');
        syncButtons();
        render();
        const stdRate = document.getElementById('val-standard-rate');
        const coeText = document.getElementById('val-coe')?.textContent || '';
        const coeVal = parseFloat(coeText);
        if (stdRate && Number.isFinite(coeVal)) stdRate.value = coeVal.toFixed(1);
    }

    function bindUI() {
        document.getElementById('val-reset-btn')?.addEventListener('click', resetAssumptions);
        document.querySelectorAll('[data-valuation-mode]').forEach(button => button.addEventListener('click', () => {
            MODEL.mode = button.dataset.valuationMode;
            syncButtons();
            render();
        }));
        document.querySelectorAll('[data-terminal]').forEach(button => button.addEventListener('click', () => {
            MODEL.terminal = button.dataset.terminal;
            syncButtons();
            render();
        }));
        document.querySelectorAll('[data-sensitivity]').forEach(button => button.addEventListener('click', () => {
            MODEL.sensitivity = button.dataset.sensitivity;
            syncButtons();
            renderSensitivity();
        }));
        document.querySelectorAll('[data-rate-basis]').forEach(button => button.addEventListener('click', () => {
            MODEL.rateBasis = button.dataset.rateBasis;
            syncButtons();
            render();
        }));
        document.getElementById('valuation')?.addEventListener('input', event => {
            if (event.target.matches('input[type="number"]')) {
                setText('val-reset-status', '');
                render();
            }
        });
        document.getElementById('valuation-lbo-details')?.addEventListener('toggle', renderLBO);
    }

    function syncButtons() {
        const setActive = (selector, key, value) => document.querySelectorAll(selector).forEach(button => {
            const active = button.dataset[key] === value;
            button.className = `${button.className.replace(/\sbg-blue-600|\stext-white|\sborder-blue-600|\sbg-white|\stext-gray-500|\sis-active/g, '')} ${active ? 'bg-blue-600 text-white border-blue-600 is-active' : 'bg-white text-gray-500 border-gray-200'}`;
            button.setAttribute('aria-pressed', String(active));
        });
        setActive('[data-valuation-mode]', 'valuationMode', MODEL.mode);
        setActive('[data-terminal]', 'terminal', MODEL.terminal);
        setActive('[data-sensitivity]', 'sensitivity', MODEL.sensitivity);
        MODEL.rateBasis = MODEL.rateBasis || 'coe';
        setActive('[data-rate-basis]', 'rateBasis', MODEL.rateBasis);
        const growth = document.getElementById('val-growth-field');
        if (growth) growth.classList.toggle('opacity-40', MODEL.mode === 'reverse');
        if (growth) growth.querySelector('input')?.toggleAttribute('disabled', MODEL.mode === 'reverse');
        setText('valuation-mode-copy', MODEL.mode === 'reverse' ? `Solve the FCF growth rate today's share price requires.` : 'Project your own FCF growth assumption into an implied fair value.');
        setText('val-scenario-method', MODEL.terminal === 'exit' ? 'Exit Multiple' : 'Gordon Growth');
    }

    function seedFromTicker(force = false) {
        const stock = stockInputs();
        if (!stock.ticker || (!force && MODEL.seededTicker === stock.ticker)) return;
        MODEL.seededTicker = stock.ticker;

        setValue('val-beta', clamp(stock.beta || 1, 0.1, 3));
        const legacyRate = num('disc-num', 7.0);
        MODEL.macroRealYield = clamp(legacyRate - 5.0, -1, 6);
        setValue('val-real-yield', MODEL.macroRealYield);

        const observedGrowth = parseNumberText('stat-rev-growth');
        const growth = finite(observedGrowth) ? clamp(observedGrowth, 3, 25) : 10;
        setValue('val-growth', growth);
        setValue('lbo-ebitda-growth', clamp(growth * 0.65, 2, 15));

        if (finite(stock.evEbitda) && stock.evEbitda > 3) {
            const exit = clamp(stock.evEbitda, 5, 35);
            setValue('val-exit-multiple', exit);
            setValue('lbo-entry-mult', exit);
            setValue('lbo-exit-mult', exit);
        }

        if (stock.marketCap > 0 && stock.netDebt > 0) {
            const debtWeight = clamp(stock.netDebt / (stock.marketCap + stock.netDebt) * 100, 3, 45);
            setValue('val-debt-weight', debtWeight);
        } else {
            setValue('val-debt-weight', 8);
        }
        if (stock.ebitda > 0 && stock.fcf > 0) {
            setValue('lbo-fcf-conversion', clamp(stock.fcf / stock.ebitda * 100, 15, 85));
        }
        snapshotSeededInputs();
        render();
    }

    function rateEngine() {
        const realYield = num('val-real-yield', MODEL.macroRealYield);
        const inflation = num('val-inflation', 2.5);
        const beta = num('val-beta', 1.0);
        const erp = num('val-erp', 5.0);
        const debtWeight = clamp(num('val-debt-weight', 10), 0, 90) / 100;
        const costDebt = num('val-cost-debt', 5.5) / 100;
        const tax = clamp(num('val-tax', 21), 0, 60) / 100;
        const nominalRf = (realYield + inflation) / 100;
        const costEquity = nominalRf + beta * (erp / 100);
        const wacc = (1 - debtWeight) * costEquity + debtWeight * costDebt * (1 - tax);
        const selected = MODEL.rateBasis === 'wacc' ? wacc : costEquity;
        setText('val-rf', pct(nominalRf * 100));
        setText('val-coe', pct(costEquity * 100));
        setText('val-wacc', pct(wacc * 100));
        return { realYield, inflation, nominalRf, beta, erp, debtWeight, costDebt, tax, costEquity, wacc, selected };
    }

    function dcfValue({ fcf, shares, growth, rate, years, terminal = 'exit', exitMultiple, perpGrowth }) {
        if (!(fcf > 0) || !(shares > 0) || !(rate > -0.95) || years < 1) return null;
        let projected = fcf;
        let pv = 0;
        for (let year = 1; year <= years; year += 1) {
            projected *= (1 + growth);
            pv += projected / Math.pow(1 + rate, year);
        }
        let terminalValue = null;
        if (terminal === 'gordon') {
            if (!(rate > perpGrowth)) return null;
            terminalValue = projected * (1 + perpGrowth) / (rate - perpGrowth);
        } else {
            terminalValue = projected * exitMultiple;
        }
        const equityValue = pv + terminalValue / Math.pow(1 + rate, years);
        const implied = equityValue / shares;
        return Number.isFinite(implied) && implied >= 0 ? implied : null;
    }

    function solveImpliedGrowth(stock, rate, years, terminal, exitMultiple, perpGrowth) {
        if (!(stock.price > 0) || !(stock.fcf > 0) || !(stock.shares > 0)) return null;
        const valueAt = growth => dcfValue({ fcf: stock.fcf, shares: stock.shares, growth, rate, years, terminal, exitMultiple, perpGrowth });
        let low = -0.80;
        let high = 1.50;
        let lowValue = valueAt(low);
        let highValue = valueAt(high);
        if (!finite(lowValue) || !finite(highValue)) return null;
        if (stock.price < lowValue || stock.price > highValue) return null;
        for (let iteration = 0; iteration < 80; iteration += 1) {
            const mid = (low + high) / 2;
            const value = valueAt(mid);
            if (!finite(value)) return null;
            if (value < stock.price) low = mid;
            else high = mid;
        }
        return (low + high) / 2;
    }

    function scenarioSet(stock, rate, years, growth, exitMultiple, perpGrowth) {
        const configs = [
            { name: 'Bear', tone: 'red', growth: growth - 0.05, rate: rate + 0.0125, multiple: exitMultiple - 2, perp: perpGrowth - 0.005 },
            { name: 'Base', tone: 'blue', growth, rate, multiple: exitMultiple, perp: perpGrowth },
            { name: 'Bull', tone: 'green', growth: growth + 0.05, rate: Math.max(0.01, rate - 0.0125), multiple: exitMultiple + 2, perp: perpGrowth + 0.005 }
        ];
        return configs.map(config => {
            const value = dcfValue({
                fcf: stock.fcf,
                shares: stock.shares,
                growth: config.growth,
                rate: config.rate,
                years,
                terminal: MODEL.terminal,
                exitMultiple: Math.max(1, config.multiple),
                perpGrowth: config.perp
            });
            return { ...config, value, upside: stock.price > 0 && finite(value) ? (value / stock.price - 1) * 100 : null };
        });
    }

    function renderScenarios(scenarios) {
        const container = document.getElementById('valuation-scenarios');
        if (!container) return;
        const tones = {
            red: ['sw31-scenario--bear', 'border-red-100', 'bg-red-50', 'text-red-700'],
            blue: ['sw31-scenario--base', 'border-blue-100', 'bg-blue-50', 'text-blue-700'],
            green: ['sw31-scenario--bull', 'border-emerald-100', 'bg-emerald-50', 'text-emerald-700']
        };
        container.innerHTML = scenarios.map(scenario => {
            const tone = tones[scenario.tone];
            const upClass = finite(scenario.upside) && scenario.upside >= 0 ? 'sw31-pos text-emerald-600' : 'sw31-neg text-red-600';
            return `<div class="sw31-scenario ${tone[0]} ${tone[1]} ${tone[2]}"><div class="sw31-scenario-top"><div><p class="sw31-eyebrow ${tone[3]}">${scenario.name}</p><p class="sw31-scenario-val">${price(scenario.value)}</p></div><div class="sw31-scenario-upside"><p class="${upClass}">${signedPct(scenario.upside)}</p><p class="sw31-eyebrow">vs current</p></div></div><div class="sw31-scenario-meta"><span>Growth ${pct(scenario.growth * 100)}</span><span>Rate ${pct(scenario.rate * 100)}</span><span>${MODEL.terminal === 'exit' ? `Exit ${multiple(scenario.multiple)}` : `PGR ${pct(scenario.perp * 100)}`}</span></div></div>`;
        }).join('');
    }

    function matrixValues(stock, baseRate, years, baseGrowth, exitMultiple, perpGrowth, mode) {
        const rates = [-0.02, -0.01, 0, 0.01, 0.02].map(delta => Math.max(0.005, baseRate + delta));
        const columns = mode === 'exit'
            ? [-2, -1, 0, 1, 2].map(delta => Math.max(1, exitMultiple + delta))
            : [-0.01, -0.005, 0, 0.005, 0.01].map(delta => perpGrowth + delta);
        const rows = rates.map(rate => columns.map(column => dcfValue({
            fcf: stock.fcf,
            shares: stock.shares,
            growth: baseGrowth,
            rate,
            years,
            terminal: mode,
            exitMultiple: mode === 'exit' ? column : exitMultiple,
            perpGrowth: mode === 'gordon' ? column : perpGrowth
        })));
        return { rates, columns, rows };
    }

    function renderSensitivity() {
        if (!MODEL.last) return;
        const { stock, rate, years, growth, exitMultiple, perpGrowth } = MODEL.last;
        const matrix = matrixValues(stock, rate, years, growth, exitMultiple, perpGrowth, MODEL.sensitivity);
        const container = document.getElementById('valuation-sensitivity');
        if (!container) return;
        const header = matrix.columns.map(column => `<th class="sw31-mx-th">${MODEL.sensitivity === 'exit' ? multiple(column) : pct(column * 100)}</th>`).join('');
        const rows = matrix.rows.map((values, rowIndex) => `<tr><th class="sw31-mx-rowhead">${pct(matrix.rates[rowIndex] * 100)}</th>${values.map(value => {
            const upside = stock.price > 0 && finite(value) ? (value / stock.price - 1) * 100 : null;
            const tone = !finite(upside) ? 'sw31-mx-na' : upside >= 15 ? 'sw31-mx-pos' : upside <= -15 ? 'sw31-mx-neg' : 'sw31-mx-flat';
            return `<td class="sw31-mx-cell ${tone}"><div class="sw31-mx-price">${price(value)}</div><div class="sw31-mx-pct">${signedPct(upside)}</div></td>`;
        }).join('')}</tr>`).join('');
        container.innerHTML = `<table class="sw31-matrix"><thead><tr><th class="sw31-mx-corner">Rate &darr;</th>${header}</tr></thead><tbody>${rows}</tbody></table>`;
    }

    function renderFootballField(scenarios, exitMatrix, gordonMatrix, stock) {
        const element = document.getElementById('football-field');
        if (!element) return;
        if (typeof Plotly === 'undefined' || typeof Plotly.react !== 'function') {
            element.innerHTML = '<div data-chart-unavailable="1" class="sw31-chart-fallback">Fair value range chart unavailable (charting library not loaded).</div>';
            return;
        }
        const values = array => array.flat().filter(finite).map(Number);
        const exitValues = values(exitMatrix.rows);
        const gordonValues = values(gordonMatrix.rows);
        const scenarioValues = scenarios.map(item => item.value).filter(finite).map(Number);
        const low52 = Number(currentState()?.stats?.fiftyTwoWeekLow);
        const high52 = Number(currentState()?.stats?.fiftyTwoWeekHigh);
        const ranges = [];
        if (finite(low52) && finite(high52) && high52 > low52) ranges.push({ label: '52W Range', low: low52, high: high52, colour: '#94a3b8' });
        if (scenarioValues.length) ranges.push({ label: 'Bear → Bull', low: Math.min(...scenarioValues), high: Math.max(...scenarioValues), colour: '#2563eb' });
        if (exitValues.length) ranges.push({ label: 'Exit Sensitivity', low: Math.min(...exitValues), high: Math.max(...exitValues), colour: '#0f766e' });
        if (gordonValues.length) ranges.push({ label: 'Gordon Sensitivity', low: Math.min(...gordonValues), high: Math.max(...gordonValues), colour: '#16a34a' });
        if (!ranges.length) {
            Plotly.purge(element);
            element.innerHTML = '<div class="h-full flex items-center justify-center text-sm font-bold text-gray-400">Valuation ranges unavailable</div>';
            return;
        }
        const trace = {
            type: 'bar', orientation: 'h',
            y: ranges.map(item => item.label),
            x: ranges.map(item => item.high - item.low),
            base: ranges.map(item => item.low),
            marker: { color: ranges.map(item => item.colour) },
            text: ranges.map(item => `${price(item.low)} – ${price(item.high)}`),
            hovertemplate: '<b>%{y}</b><br>%{text}<extra></extra>',
            width: 0.46
        };
        const baseScenario = scenarios.find(item => item.name === 'Base');
        const shapes = stock.price > 0 ? [{ type: 'line', x0: stock.price, x1: stock.price, y0: -0.55, y1: ranges.length - 0.45, line: { color: '#ef4444', width: 2, dash: 'dash' } }] : [];
        if (baseScenario && finite(baseScenario.value)) shapes.push({ type: 'line', x0: baseScenario.value, x1: baseScenario.value, y0: -0.55, y1: ranges.length - 0.45, line: { color: '#2563eb', width: 2, dash: 'dot' } });
        Plotly.react(element, [trace], {
            margin: { t: 16, b: 35, l: 115, r: 10 }, paper_bgcolor: 'transparent', plot_bgcolor: 'transparent',
            xaxis: { showgrid: true, gridcolor: '#f1f5f9', tickprefix: '$', zeroline: false },
            yaxis: { showgrid: false, tickfont: { size: 11, color: '#475569' } },
            shapes,
            annotations: stock.price > 0 ? [{ x: stock.price, y: ranges.length - 0.35, text: 'Current', showarrow: false, font: { size: 9, color: '#ef4444' } }] : []
        }, { displayModeBar: false, responsive: true });
    }

    function renderLBO() {
        const details = document.getElementById('valuation-lbo-details');
        if (!details?.open) return;
        const stock = stockInputs();
        const ebitda = stock.ebitda;
        if (!(ebitda > 0)) {
            setText('lbo-irr', 'N/A'); setText('lbo-mom', 'N/A');
            setText('lbo-baseline-note', 'A usable EBITDA baseline is unavailable for this security.');
            return;
        }
        const entryMult = num('lbo-entry-mult', stock.evEbitda || 15);
        const exitMult = num('lbo-exit-mult', entryMult);
        const debtPct = clamp(num('lbo-debt-pct', 55), 0, 95) / 100;
        const interest = num('lbo-interest', 7) / 100;
        const growth = num('lbo-ebitda-growth', 8) / 100;
        const conversion = clamp(num('lbo-fcf-conversion', 55), 0, 100) / 100;
        const years = Math.max(1, Math.round(num('lbo-years', 5)));
        const entryEV = ebitda * entryMult;
        const entryDebt = entryEV * debtPct;
        const entryEquity = entryEV - entryDebt;
        let currentDebt = entryDebt;
        let currentEbitda = ebitda;
        for (let year = 1; year <= years; year += 1) {
            currentEbitda *= (1 + growth);
            const interestExpense = currentDebt * interest;
            const cashSweep = Math.max(0, currentEbitda * conversion - interestExpense);
            currentDebt = Math.max(0, currentDebt - cashSweep);
        }
        const exitEV = currentEbitda * exitMult;
        const exitEquity = exitEV - currentDebt;
        const mom = entryEquity > 0 && exitEquity > 0 ? exitEquity / entryEquity : null;
        const irr = finite(mom) ? (Math.pow(mom, 1 / years) - 1) * 100 : null;
        setText('lbo-irr', pct(irr));
        setText('lbo-mom', finite(mom) ? `${mom.toFixed(2)}x` : 'N/A');
        setText('lbo-exit-debt', money(currentDebt));
        setText('lbo-debt-paid', money(entryDebt - currentDebt));
        const source = finite(stock.evEbitda) && finite(stock.netDebtEbitda) ? 'EBITDA is derived from live Market Cap, EV/EBITDA and Net Debt/EBITDA.' : 'EBITDA uses the best available fallback from current FCF.';
        setText('lbo-baseline-note', `${source} This remains a simplified sponsor-return model: FCF conversion is used as the cash-sweep proxy and does not model detailed working capital, taxes or mandatory amortisation.`);
    }

    function render() {
        const root = document.getElementById('valuation');
        if (!root?.dataset.valuationV2) return;
        const stock = stockInputs();
        const warning = document.getElementById('dcf-warning');
        const valid = stock.price > 0 && stock.fcf > 0 && stock.shares > 0;
        warning?.classList.toggle('hidden', valid);
        if (!valid) {
            ['val-snap-price','val-snap-implied','val-snap-base','val-snap-upside','val-target-exit','val-target-gordon'].forEach(id => setText(id, 'N/A'));
            return;
        }

        const legacyRate = num('disc-num', 7.0);
        if (Math.abs((legacyRate - 5.0) - MODEL.macroRealYield) > 0.05 && legacyRate > 2 && legacyRate < 20) {
            MODEL.macroRealYield = clamp(legacyRate - 5.0, -2, 8);
            setValue('val-real-yield', MODEL.macroRealYield);
        }

        const rates = rateEngine();
        const rate = rates.selected;
        const years = Math.max(1, Math.round(num('val-years', 5)));
        const forwardGrowth = num('val-growth', 10) / 100;
        const exitMultiple = num('val-exit-multiple', 18);
        const perpGrowth = num('val-perp-growth', 2.5) / 100;
        const impliedGrowth = solveImpliedGrowth(stock, rate, years, MODEL.terminal, exitMultiple, perpGrowth);
        const modelGrowth = MODEL.mode === 'reverse' && finite(impliedGrowth) ? impliedGrowth : forwardGrowth;
        const exitValue = dcfValue({ fcf: stock.fcf, shares: stock.shares, growth: modelGrowth, rate, years, terminal: 'exit', exitMultiple, perpGrowth });
        const gordonValue = dcfValue({ fcf: stock.fcf, shares: stock.shares, growth: modelGrowth, rate, years, terminal: 'gordon', exitMultiple, perpGrowth });
        const baseValue = MODEL.terminal === 'exit' ? exitValue : gordonValue;
        const upside = finite(baseValue) ? (baseValue / stock.price - 1) * 100 : null;
        const scenarios = scenarioSet(stock, rate, years, modelGrowth, exitMultiple, perpGrowth);
        const exitMatrix = matrixValues(stock, rate, years, modelGrowth, exitMultiple, perpGrowth, 'exit');
        const gordonMatrix = matrixValues(stock, rate, years, modelGrowth, exitMultiple, perpGrowth, 'gordon');

        MODEL.last = { stock, rates, rate, years, growth: modelGrowth, exitMultiple, perpGrowth, impliedGrowth, exitValue, gordonValue, baseValue, scenarios };

        setText('val-snap-price', price(stock.price));
        setText('val-snap-implied', finite(impliedGrowth) ? pct(impliedGrowth * 100) : 'Outside range');
        setText('val-snap-base', price(baseValue));
        setText('val-snap-upside', signedPct(upside));
        setText('val-snap-rate', `${pct(rate * 100)} ${MODEL.rateBasis === 'wacc' ? 'WACC' : 'CoE'}`);
        setText('val-implied-growth', finite(impliedGrowth) ? pct(impliedGrowth * 100) : 'N/A');
        setText('val-implied-context', `${years}Y · ${pct(rate * 100)} · ${MODEL.terminal === 'exit' ? multiple(exitMultiple) : pct(perpGrowth * 100)}`);
        setText('val-target-exit', price(exitValue));
        setText('val-target-gordon', price(gordonValue));
        setText('val-base-assumptions', `${pct(modelGrowth * 100)} growth · ${pct(rate * 100)} rate`);

        renderScenarios(scenarios);
        renderSensitivity();
        renderFootballField(scenarios, exitMatrix, gordonMatrix, stock);
        renderLBO();
        syncButtons();
    }

    function observeFootballResize() {
        const chart = document.getElementById('football-field');
        if (!window.ResizeObserver || !chart) return;
        const observer = new ResizeObserver(() => {
            const canvas = chart.querySelector('.svg-container');
            if (!canvas || !chart.clientWidth || !chart.clientHeight || !window.Plotly?.Plots?.resize) return;
            if (Math.abs(chart.clientWidth - canvas.clientWidth) <= 1 &&
                Math.abs(chart.clientHeight - canvas.clientHeight) <= 1) return;
            window.Plotly.Plots.resize(chart)?.catch(() => {
                if (chart.clientWidth && chart.isConnected) console.warn('Fair value range chart resize could not finish.');
            });
        });
        observer.observe(chart);
    }

    function install() {
        if (!buildUI()) return;
        window.calculateDCF = render;
        window.drawFootballField = () => render();
        window.renderLiveSensitivityMatrix = renderSensitivity;
        window.calculateLBO = renderLBO;
        window.SethiStockValuationV2 = { render, seedFromTicker, resetAssumptions, version: VERSION };
        window.addEventListener('sethistock:analysis-ready', () => setTimeout(() => seedFromTicker(true), 80));
        window.addEventListener('sethistock:financial-history-ready', () => setTimeout(() => render(), 40));
        observeFootballResize();
        setTimeout(() => seedFromTicker(true), 0);
    }

    install();
})();
