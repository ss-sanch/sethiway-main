/* SethiWay portfolio concentration and exposure module (SW-86).
 * Standalone vanilla JS + CSS component designed for integration into SW-85.
 * Zero external dependencies; works in browsers (window.SethiPortfolioExposure) and Node (CommonJS).
 */
(function (root, factory) {
    'use strict';
    const api = factory();
    if (typeof module !== 'undefined' && module.exports) {
        module.exports = api;
    }
    if (root && typeof root === 'object') {
        root.SethiPortfolioExposure = api;
    }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    const VERSION = '1.0.0';
    const EPSILON = 1e-9;

    const gbpFormatter = new Intl.NumberFormat('en-GB', {
        style: 'currency',
        currency: 'GBP',
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });

    const gbpWholeFormatter = new Intl.NumberFormat('en-GB', {
        style: 'currency',
        currency: 'GBP',
        minimumFractionDigits: 0,
        maximumFractionDigits: 0
    });

    function roundTo(value, decimals) {
        const factor = Math.pow(10, decimals);
        return Math.round((value + Number.EPSILON) * factor) / factor;
    }

    function formatGbp(value) {
        if (!Number.isFinite(value)) return '—';
        const abs = Math.abs(value);
        if (abs > 0 && abs < 1000 && Math.abs(value - Math.round(value)) > 0.005) {
            return gbpFormatter.format(value);
        }
        if (Math.abs(value - Math.round(value)) > 0.005) {
            return gbpFormatter.format(value);
        }
        return gbpWholeFormatter.format(Math.round(value));
    }

    function formatPct(value, digits) {
        if (!Number.isFinite(value)) return '—';
        const d = Number.isInteger(digits) ? digits : 1;
        return value.toFixed(d) + '%';
    }

    function formatEffective(value) {
        if (!Number.isFinite(value) || value <= 0) return '—';
        return value.toFixed(2);
    }

    function normaliseOptionalLabel(raw, upper) {
        if (raw === null || raw === undefined) return null;
        const text = String(raw).trim();
        if (!text) return null;
        const lowered = text.toLowerCase();
        if (lowered === 'unknown' || lowered === 'n/a' || lowered === 'na' || lowered === 'none' || lowered === '-' || lowered === '—') {
            return null;
        }
        return upper ? text.toUpperCase() : text;
    }

    function pickDefined(obj, keys) {
        for (let i = 0; i < keys.length; i++) {
            const key = keys[i];
            if (Object.prototype.hasOwnProperty.call(obj, key) && obj[key] !== undefined) {
                return obj[key];
            }
        }
        return undefined;
    }

    function parseNonNegativeNumber(raw) {
        if (raw === undefined || raw === null || raw === '') {
            return { ok: false, reason: 'missing_value' };
        }
        if (typeof raw === 'boolean') {
            return { ok: false, reason: 'non_numeric_value' };
        }
        const num = typeof raw === 'number' ? raw : Number(String(raw).trim());
        if (!Number.isFinite(num)) {
            return { ok: false, reason: 'non_numeric_value' };
        }
        if (num < 0) {
            return { ok: false, reason: 'negative_value' };
        }
        return { ok: true, value: num };
    }

    function buildBreakdown(groups, denominatorGbp, includeCashField) {
        const rows = [];
        let unknownValueGbp = 0;
        for (let i = 0; i < groups.length; i++) {
            const g = groups[i];
            const weightPct = denominatorGbp > EPSILON ? (g.marketValueGbp / denominatorGbp) * 100 : null;
            if (g.isUnknown) {
                unknownValueGbp += g.marketValueGbp;
            }
            const row = {
                label: g.label,
                marketValueGbp: g.marketValueGbp,
                weightPct: weightPct,
                isUnknown: g.isUnknown,
                positionCount: g.positionCount,
                tickers: g.tickers.slice()
            };
            if (includeCashField) {
                row.holdingsValueGbp = g.holdingsValueGbp;
                row.cashValueGbp = g.cashValueGbp;
            }
            rows.push(row);
        }
        rows.sort(function (a, b) {
            if (Math.abs(b.marketValueGbp - a.marketValueGbp) > EPSILON) {
                return b.marketValueGbp - a.marketValueGbp;
            }
            if (a.isUnknown !== b.isUnknown) return a.isUnknown ? 1 : -1;
            return a.label.localeCompare(b.label);
        });
        const unknownPct = denominatorGbp > EPSILON ? (unknownValueGbp / denominatorGbp) * 100 : null;
        const knownValueGbp = Math.max(0, denominatorGbp - unknownValueGbp);
        const knownPct = denominatorGbp > EPSILON ? Math.max(0, 100 - unknownPct) : null;
        return {
            rows: rows,
            unknownValueGbp: unknownValueGbp,
            unknownPct: unknownPct,
            knownValueGbp: knownValueGbp,
            knownPct: knownPct
        };
    }

    function analysePortfolio(rawInput) {
        const input = rawInput && typeof rawInput === 'object' ? rawInput : {};
        const warnings = [];
        const invalidHoldings = [];

        // Validate cash
        const rawCash = pickDefined(input, ['cashGbp', 'cash_gbp', 'cash']);
        let cashGbp = 0;
        let cashInvalid = false;
        const cashProvided = rawCash !== undefined && rawCash !== null && rawCash !== '';
        if (cashProvided) {
            const parsedCash = parseNonNegativeNumber(rawCash);
            if (parsedCash.ok) {
                cashGbp = parsedCash.value;
            } else {
                cashInvalid = true;
                warnings.push({
                    code: parsedCash.reason === 'negative_value' ? 'negative_cash' : 'invalid_cash',
                    message: parsedCash.reason === 'negative_value'
                        ? 'Negative cash balance ignored and treated as £0.'
                        : 'Invalid non-numeric cash balance ignored and treated as £0.',
                    raw: rawCash
                });
            }
        }
        const cashCurrency = normaliseOptionalLabel(pickDefined(input, ['cashCurrency', 'cash_currency']), true) || 'GBP';

        // Validate holdings list
        const rawHoldings = input.holdings;
        let holdingsList = [];
        if (rawHoldings !== undefined && rawHoldings !== null) {
            if (Array.isArray(rawHoldings)) {
                holdingsList = rawHoldings;
            } else {
                warnings.push({
                    code: 'invalid_holdings_list',
                    message: 'Holdings input was not an array and was treated as empty.'
                });
            }
        }

        const groupsByTicker = new Map();
        let rawValidLotCount = 0;

        for (let i = 0; i < holdingsList.length; i++) {
            const row = holdingsList[i];
            if (!row || typeof row !== 'object' || Array.isArray(row)) {
                invalidHoldings.push({
                    index: i,
                    id: null,
                    ticker: null,
                    reason: 'invalid_row',
                    detail: 'Row is not a holding object.'
                });
                continue;
            }

            const rawId = pickDefined(row, ['id', 'holdingId', 'holding_id']);
            const id = (rawId !== undefined && rawId !== null && String(rawId).trim() !== '')
                ? String(rawId).trim()
                : 'lot-' + (i + 1);

            const rawTicker = pickDefined(row, ['ticker', 'symbol']);
            const ticker = rawTicker !== undefined && rawTicker !== null
                ? String(rawTicker).trim().toUpperCase()
                : '';

            if (!ticker) {
                invalidHoldings.push({
                    index: i,
                    id: id,
                    ticker: null,
                    reason: 'missing_ticker',
                    detail: 'Missing ticker symbol.'
                });
                continue;
            }

            const rawValue = pickDefined(row, ['marketValueGbp', 'market_value_gbp', 'valueGbp', 'value']);
            const parsedVal = parseNonNegativeNumber(rawValue);
            if (!parsedVal.ok) {
                invalidHoldings.push({
                    index: i,
                    id: id,
                    ticker: ticker,
                    reason: parsedVal.reason,
                    detail: parsedVal.reason === 'missing_value'
                        ? 'Missing GBP market value.'
                        : parsedVal.reason === 'negative_value'
                            ? 'Negative GBP market value is invalid.'
                            : 'Non-numeric GBP market value is invalid.'
                });
                continue;
            }

            const sector = normaliseOptionalLabel(row.sector, false);
            const currency = normaliseOptionalLabel(row.currency, true);
            const name = normaliseOptionalLabel(row.name, false);

            rawValidLotCount += 1;

            let group = groupsByTicker.get(ticker);
            if (!group) {
                group = {
                    ticker: ticker,
                    name: name || null,
                    ids: [],
                    lots: [],
                    lotCount: 0,
                    marketValueGbp: 0,
                    sectorsObserved: new Set(),
                    currenciesObserved: new Set()
                };
                groupsByTicker.set(ticker, group);
            }

            if (!group.name && name) {
                group.name = name;
            }
            if (group.ids.indexOf(id) === -1) {
                group.ids.push(id);
            }
            group.lots.push({
                id: id,
                marketValueGbp: parsedVal.value,
                sector: sector,
                currency: currency,
                name: name
            });
            group.lotCount += 1;
            group.marketValueGbp += parsedVal.value;
            if (sector) group.sectorsObserved.add(sector);
            if (currency) group.currenciesObserved.add(currency);
        }

        if (invalidHoldings.length > 0) {
            warnings.push({
                code: 'invalid_holdings_excluded',
                message: invalidHoldings.length + ' invalid holding row' + (invalidHoldings.length === 1 ? '' : 's') + ' excluded from totals.'
            });
        }

        // Resolve aggregated positions
        const aggregatedPositions = [];
        const duplicateTickers = [];
        let investedValueGbp = 0;

        groupsByTicker.forEach(function (group) {
            let resolvedSector = null;
            let sectorConflict = false;
            if (group.sectorsObserved.size === 1) {
                resolvedSector = group.sectorsObserved.values().next().value;
            } else if (group.sectorsObserved.size > 1) {
                sectorConflict = true;
                warnings.push({
                    code: 'conflicting_sector',
                    ticker: group.ticker,
                    message: group.ticker + ' has conflicting sectors across lots (' + Array.from(group.sectorsObserved).join(', ') + '); classified as Unknown.'
                });
            }

            let resolvedCurrency = null;
            let currencyConflict = false;
            if (group.currenciesObserved.size === 1) {
                resolvedCurrency = group.currenciesObserved.values().next().value;
            } else if (group.currenciesObserved.size > 1) {
                currencyConflict = true;
                warnings.push({
                    code: 'conflicting_currency',
                    ticker: group.ticker,
                    message: group.ticker + ' has conflicting currencies across lots (' + Array.from(group.currenciesObserved).join(', ') + '); classified as Unknown.'
                });
            }

            if (group.lotCount > 1) {
                duplicateTickers.push({
                    ticker: group.ticker,
                    lotCount: group.lotCount,
                    ids: group.ids.slice()
                });
            }

            investedValueGbp += group.marketValueGbp;
            aggregatedPositions.push({
                ticker: group.ticker,
                name: group.name,
                ids: group.ids.slice(),
                lots: group.lots.map(function (l) { return Object.assign({}, l); }),
                lotCount: group.lotCount,
                marketValueGbp: group.marketValueGbp,
                sector: resolvedSector,
                currency: resolvedCurrency,
                sectorConflict: sectorConflict,
                currencyConflict: currencyConflict,
                weightOfInvestedPct: null,
                weightOfTotalPct: null
            });
        });

        const totalValueGbp = investedValueGbp + cashGbp;

        // Deterministic sort: highest GBP value first, then alphabetical ticker
        aggregatedPositions.sort(function (a, b) {
            if (Math.abs(b.marketValueGbp - a.marketValueGbp) > EPSILON) {
                return b.marketValueGbp - a.marketValueGbp;
            }
            return a.ticker.localeCompare(b.ticker);
        });

        const positivePositions = [];
        const zeroPositions = [];
        for (let i = 0; i < aggregatedPositions.length; i++) {
            const pos = aggregatedPositions[i];
            pos.weightOfInvestedPct = investedValueGbp > EPSILON ? (pos.marketValueGbp / investedValueGbp) * 100 : null;
            pos.weightOfTotalPct = totalValueGbp > EPSILON ? (pos.marketValueGbp / totalValueGbp) * 100 : null;
            if (pos.marketValueGbp > EPSILON) {
                positivePositions.push(pos);
            } else {
                zeroPositions.push(pos);
            }
        }

        const isEmpty = totalValueGbp <= EPSILON && aggregatedPositions.length === 0;
        const isAllCash = investedValueGbp <= EPSILON && cashGbp > EPSILON;

        // Largest holding
        let largestHolding = null;
        if (positivePositions.length > 0) {
            const top = positivePositions[0];
            let tieCount = 0;
            for (let i = 0; i < positivePositions.length; i++) {
                if (Math.abs(positivePositions[i].marketValueGbp - top.marketValueGbp) <= EPSILON) {
                    tieCount += 1;
                } else {
                    break;
                }
            }
            largestHolding = {
                ticker: top.ticker,
                name: top.name,
                ids: top.ids.slice(),
                lotCount: top.lotCount,
                marketValueGbp: top.marketValueGbp,
                weightOfInvestedPct: top.weightOfInvestedPct,
                weightOfTotalPct: top.weightOfTotalPct,
                sector: top.sector,
                currency: top.currency,
                tieCount: tieCount
            };
        }

        // Top 5 share
        const top5Positions = positivePositions.slice(0, 5);
        let top5ValueGbp = 0;
        for (let i = 0; i < top5Positions.length; i++) {
            top5ValueGbp += top5Positions[i].marketValueGbp;
        }
        const top5Share = {
            count: top5Positions.length,
            tickers: top5Positions.map(function (p) { return p.ticker; }),
            valueGbp: top5ValueGbp,
            ofInvestedPct: investedValueGbp > EPSILON ? (top5ValueGbp / investedValueGbp) * 100 : null,
            ofTotalPct: totalValueGbp > EPSILON ? (top5ValueGbp / totalValueGbp) * 100 : null
        };

        // Effective number of positions (inverse HHI over invested holdings)
        let hhi = null;
        let effectivePositions = 0;
        if (investedValueGbp > EPSILON && positivePositions.length > 0) {
            let sumSquares = 0;
            for (let i = 0; i < positivePositions.length; i++) {
                const w = positivePositions[i].marketValueGbp / investedValueGbp;
                sumSquares += w * w;
            }
            hhi = sumSquares;
            effectivePositions = sumSquares > EPSILON ? 1 / sumSquares : 0;
        }

        // Sector breakdown (denominator: invested book)
        const sectorMap = new Map();
        for (let i = 0; i < positivePositions.length; i++) {
            const p = positivePositions[i];
            const isUnknown = !p.sector;
            const key = isUnknown ? '__UNKNOWN__' : p.sector;
            let entry = sectorMap.get(key);
            if (!entry) {
                entry = {
                    label: isUnknown ? 'Unknown' : p.sector,
                    isUnknown: isUnknown,
                    marketValueGbp: 0,
                    positionCount: 0,
                    tickers: []
                };
                sectorMap.set(key, entry);
            }
            entry.marketValueGbp += p.marketValueGbp;
            entry.positionCount += 1;
            entry.tickers.push(p.ticker);
        }
        const sectorBreakdown = buildBreakdown(Array.from(sectorMap.values()), investedValueGbp, false);

        // Currency breakdown (denominator: total portfolio including cash)
        const currencyMap = new Map();
        for (let i = 0; i < positivePositions.length; i++) {
            const p = positivePositions[i];
            const isUnknown = !p.currency;
            const key = isUnknown ? '__UNKNOWN__' : p.currency;
            let entry = currencyMap.get(key);
            if (!entry) {
                entry = {
                    label: isUnknown ? 'Unknown' : p.currency,
                    isUnknown: isUnknown,
                    marketValueGbp: 0,
                    holdingsValueGbp: 0,
                    cashValueGbp: 0,
                    positionCount: 0,
                    tickers: []
                };
                currencyMap.set(key, entry);
            }
            entry.marketValueGbp += p.marketValueGbp;
            entry.holdingsValueGbp += p.marketValueGbp;
            entry.positionCount += 1;
            entry.tickers.push(p.ticker);
        }
        if (cashGbp > EPSILON) {
            let cashEntry = currencyMap.get(cashCurrency);
            if (!cashEntry) {
                cashEntry = {
                    label: cashCurrency,
                    isUnknown: false,
                    marketValueGbp: 0,
                    holdingsValueGbp: 0,
                    cashValueGbp: 0,
                    positionCount: 0,
                    tickers: []
                };
                currencyMap.set(cashCurrency, cashEntry);
            }
            cashEntry.marketValueGbp += cashGbp;
            cashEntry.cashValueGbp += cashGbp;
        }
        const currencyBreakdown = buildBreakdown(Array.from(currencyMap.values()), totalValueGbp, true);

        let missingSectorCount = 0;
        let missingCurrencyCount = 0;
        let anyUnknownPositionCount = 0;
        for (let i = 0; i < positivePositions.length; i++) {
            const p = positivePositions[i];
            if (!p.sector) missingSectorCount += 1;
            if (!p.currency) missingCurrencyCount += 1;
            if (!p.sector || !p.currency) anyUnknownPositionCount += 1;
        }

        const unknownCoverage = {
            sector: {
                denominator: 'invested',
                baseValueGbp: investedValueGbp,
                unknownValueGbp: sectorBreakdown.unknownValueGbp,
                unknownPct: sectorBreakdown.unknownPct,
                knownValueGbp: sectorBreakdown.knownValueGbp,
                knownPct: sectorBreakdown.knownPct,
                missingPositionCount: missingSectorCount
            },
            currency: {
                denominator: 'total',
                baseValueGbp: totalValueGbp,
                unknownValueGbp: currencyBreakdown.unknownValueGbp,
                unknownPct: currencyBreakdown.unknownPct,
                knownValueGbp: currencyBreakdown.knownValueGbp,
                knownPct: currencyBreakdown.knownPct,
                missingPositionCount: missingCurrencyCount
            },
            anyUnknownPositionCount: anyUnknownPositionCount
        };

        return {
            version: VERSION,
            totals: {
                totalValueGbp: totalValueGbp,
                investedValueGbp: investedValueGbp,
                cashGbp: cashGbp,
                cashCurrency: cashCurrency,
                cashProvided: cashProvided,
                cashInvalid: cashInvalid,
                cashPctOfTotal: totalValueGbp > EPSILON ? (cashGbp / totalValueGbp) * 100 : null,
                investedPctOfTotal: totalValueGbp > EPSILON ? (investedValueGbp / totalValueGbp) * 100 : null,
                rawValidLotCount: rawValidLotCount,
                aggregatedCount: aggregatedPositions.length,
                positivePositionCount: positivePositions.length,
                zeroPositionCount: zeroPositions.length
            },
            status: {
                isEmpty: isEmpty,
                isAllCash: isAllCash
            },
            largestHolding: largestHolding,
            top5Share: top5Share,
            concentration: {
                hhi: hhi,
                effectivePositions: effectivePositions,
                denominator: 'invested'
            },
            sectorExposure: sectorBreakdown.rows,
            currencyExposure: currencyBreakdown.rows,
            unknownCoverage: unknownCoverage,
            positions: aggregatedPositions,
            duplicateTickers: duplicateTickers,
            invalidHoldings: invalidHoldings,
            warnings: warnings,
            denominators: {
                investedBook: {
                    label: 'Invested book',
                    valueGbp: investedValueGbp,
                    appliesTo: ['largestHolding', 'top5Share', 'effectivePositions', 'sectorExposure', 'unknownCoverage.sector'],
                    explanation: 'Sum of valid holding market values in GBP, excluding cash. Cash has no equity sector or security weight.'
                },
                totalPortfolio: {
                    label: 'Total portfolio (incl. cash)',
                    valueGbp: totalValueGbp,
                    appliesTo: ['cashPctOfTotal', 'currencyExposure', 'unknownCoverage.currency', 'weightOfTotalPct'],
                    explanation: 'Invested holdings plus cash in GBP. Used for currency exposure (including cash) and whole-portfolio share.'
                }
            }
        };
    }

    function cloneRawInput(rawInput) {
        const input = rawInput && typeof rawInput === 'object' ? rawInput : {};
        return {
            cashGbp: pickDefined(input, ['cashGbp', 'cash_gbp', 'cash']),
            cashCurrency: pickDefined(input, ['cashCurrency', 'cash_currency']),
            holdings: Array.isArray(input.holdings)
                ? input.holdings.map(function (h) { return h && typeof h === 'object' && !Array.isArray(h) ? Object.assign({}, h) : h; })
                : input.holdings
        };
    }

    function simulateReduceToCash(rawInput, options) {
        const opts = options && typeof options === 'object' ? options : {};
        const before = analysePortfolio(rawInput);

        const targetTickerRaw = opts.ticker !== undefined && opts.ticker !== null ? String(opts.ticker).trim().toUpperCase() : '';
        const targetPos = before.positions.find(function (p) { return p.ticker === targetTickerRaw; }) || null;

        if (!targetPos || targetPos.marketValueGbp <= EPSILON) {
            return {
                before: before,
                after: before,
                reduction: {
                    ticker: targetTickerRaw || null,
                    found: Boolean(targetPos),
                    requestedGbp: 0,
                    appliedGbp: 0,
                    appliedPct: 0,
                    beforePositionGbp: targetPos ? targetPos.marketValueGbp : 0,
                    afterPositionGbp: targetPos ? targetPos.marketValueGbp : 0,
                    beforeCashGbp: before.totals.cashGbp,
                    afterCashGbp: before.totals.cashGbp,
                    totalPreserved: true,
                    hasChanges: false
                }
            };
        }

        let requestedGbp = 0;
        const hasGbp = opts.reduceGbp !== undefined && opts.reduceGbp !== null && opts.reduceGbp !== '';
        const hasPct = opts.reducePct !== undefined && opts.reducePct !== null && opts.reducePct !== '';

        if (hasGbp) {
            const parsedGbp = Number(opts.reduceGbp);
            requestedGbp = Number.isFinite(parsedGbp) ? parsedGbp : 0;
        } else if (hasPct) {
            const parsedPct = Number(opts.reducePct);
            const safePct = Number.isFinite(parsedPct) ? Math.max(0, Math.min(100, parsedPct)) : 0;
            requestedGbp = targetPos.marketValueGbp * (safePct / 100);
        }

        const appliedGbp = Math.max(0, Math.min(targetPos.marketValueGbp, Number.isFinite(requestedGbp) ? requestedGbp : 0));
        const appliedPct = targetPos.marketValueGbp > EPSILON ? (appliedGbp / targetPos.marketValueGbp) * 100 : 0;

        if (appliedGbp <= EPSILON) {
            return {
                before: before,
                after: before,
                reduction: {
                    ticker: targetPos.ticker,
                    found: true,
                    requestedGbp: requestedGbp,
                    appliedGbp: 0,
                    appliedPct: 0,
                    beforePositionGbp: targetPos.marketValueGbp,
                    afterPositionGbp: targetPos.marketValueGbp,
                    beforeCashGbp: before.totals.cashGbp,
                    afterCashGbp: before.totals.cashGbp,
                    totalPreserved: true,
                    hasChanges: false
                }
            };
        }

        // Build clean modified input preserving original valid lot structure & invalid rows
        const modified = cloneRawInput(rawInput);
        const remainingRatio = Math.max(0, (targetPos.marketValueGbp - appliedGbp) / targetPos.marketValueGbp);
        const targetAfterGbp = Math.max(0, targetPos.marketValueGbp - appliedGbp);

        if (Array.isArray(modified.holdings)) {
            const matchingIndices = [];
            for (let i = 0; i < modified.holdings.length; i++) {
                const row = modified.holdings[i];
                if (!row || typeof row !== 'object' || Array.isArray(row)) continue;
                const rowTicker = String(pickDefined(row, ['ticker', 'symbol']) || '').trim().toUpperCase();
                if (rowTicker !== targetPos.ticker) continue;
                const rawVal = pickDefined(row, ['marketValueGbp', 'market_value_gbp', 'valueGbp', 'value']);
                const parsed = parseNonNegativeNumber(rawVal);
                if (parsed.ok) {
                    matchingIndices.push({ index: i, value: parsed.value });
                }
            }

            let assignedTotal = 0;
            for (let j = 0; j < matchingIndices.length; j++) {
                const item = matchingIndices[j];
                const row = modified.holdings[item.index];
                let newVal;
                if (j === matchingIndices.length - 1) {
                    newVal = Math.max(0, targetAfterGbp - assignedTotal);
                } else {
                    newVal = Math.max(0, item.value * remainingRatio);
                    assignedTotal += newVal;
                }
                // Write back using the normalised canonical property and remove aliases on the clone so pickDefined is unambiguous
                delete row.market_value_gbp;
                delete row.valueGbp;
                delete row.value;
                row.marketValueGbp = newVal;
            }
        }

        delete modified.cash_gbp;
        delete modified.cash;
        modified.cashGbp = before.totals.cashGbp + appliedGbp;

        const after = analysePortfolio(modified);
        const afterPos = after.positions.find(function (p) { return p.ticker === targetPos.ticker; });
        const afterPositionGbp = afterPos ? afterPos.marketValueGbp : 0;
        const totalPreserved = Math.abs(after.totals.totalValueGbp - before.totals.totalValueGbp) <= 1e-6;

        return {
            before: before,
            after: after,
            reduction: {
                ticker: targetPos.ticker,
                found: true,
                requestedGbp: requestedGbp,
                appliedGbp: appliedGbp,
                appliedPct: appliedPct,
                beforePositionGbp: targetPos.marketValueGbp,
                afterPositionGbp: afterPositionGbp,
                beforeCashGbp: before.totals.cashGbp,
                afterCashGbp: after.totals.cashGbp,
                totalPreserved: totalPreserved,
                hasChanges: true
            }
        };
    }

    // DOM helpers (never use innerHTML with dynamic data)
    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
    }

    function formatSignedGbpDelta(delta) {
        if (!Number.isFinite(delta) || Math.abs(delta) <= 0.005) return 'No change';
        const sign = delta > 0 ? '+' : '−';
        return sign + formatGbp(Math.abs(delta));
    }

    function formatSignedPctDelta(delta, suffix) {
        if (!Number.isFinite(delta) || Math.abs(delta) < 0.05) return '0.0 pp' + (suffix ? ' ' + suffix : '');
        const sign = delta > 0 ? '+' : '−';
        return sign + Math.abs(delta).toFixed(1) + ' pp' + (suffix ? ' ' + suffix : '');
    }

    let instanceCounter = 0;

    function createConcentrationPanel(options) {
        if (typeof document === 'undefined') {
            throw new Error('createConcentrationPanel requires a browser DOM environment.');
        }

        const opts = options && typeof options === 'object' ? options : {};
        const instanceId = ++instanceCounter;
        const uid = 'sw-exp-' + instanceId + '-';

        const rootEl = el('section', 'sw-exposure');
        rootEl.setAttribute('aria-labelledby', uid + 'heading');

        let rawInput = opts.portfolio || { holdings: [], cashGbp: 0 };
        let selectedTicker = '';
        let reduceGbp = 0;
        let simResult = simulateReduceToCash(rawInput, { ticker: '', reduceGbp: 0 });

        // Header
        const header = el('header', 'sw-exp-header');
        const titleWrap = el('div', 'sw-exp-title-wrap');
        const eyebrow = el('p', 'sw-exp-eyebrow');
        eyebrow.append(el('span', 'sw-exp-dot'), el('span', '', 'SethiPortfolio · Concentration & exposure'));
        const heading = el('h2', 'sw-exp-heading', opts.title || 'Portfolio concentration & exposure');
        heading.id = uid + 'heading';
        const subtitle = el('p', 'sw-exp-subtitle');
        titleWrap.append(eyebrow, heading, subtitle);

        const summaryBadges = el('div', 'sw-exp-totals');
        header.append(titleWrap, summaryBadges);
        rootEl.append(header);

        // Warnings / Duplicate notice banner
        const noticesWrap = el('div', 'sw-exp-notices');
        noticesWrap.setAttribute('aria-live', 'polite');
        rootEl.append(noticesWrap);

        // KPI grid
        const kpiGrid = el('div', 'sw-exp-kpi-grid');
        rootEl.append(kpiGrid);

        // Denominator explanation
        const explainer = el('details', 'sw-exp-explainer');
        const explainerSummary = el('summary', 'sw-exp-explainer-summary', 'How denominators and duplicates work');
        const explainerBody = el('div', 'sw-exp-explainer-body');
        explainer.append(explainerSummary, explainerBody);
        rootEl.append(explainer);

        // Reduce position into cash simulator
        const simSection = el('section', 'sw-exp-sim');
        simSection.setAttribute('aria-labelledby', uid + 'sim-heading');
        const simHeader = el('div', 'sw-exp-sim-header');
        const simHeadingWrap = el('div');
        const simHeading = el('h3', 'sw-exp-section-title', 'Reduce a position into cash');
        simHeading.id = uid + 'sim-heading';
        const simSub = el('p', 'sw-exp-section-note', 'Test trimming a holding into cash while preserving total portfolio value.');
        simHeadingWrap.append(simHeading, simSub);
        const simBadge = el('span', 'sw-exp-preserved-pill');
        simHeader.append(simHeadingWrap, simBadge);

        const simControls = el('div', 'sw-exp-sim-controls');

        const tickerField = el('div', 'sw-exp-field');
        const tickerLabel = el('label', 'sw-exp-label', 'Position to reduce');
        tickerLabel.setAttribute('for', uid + 'ticker-select');
        const tickerSelect = el('select', 'sw-exp-select');
        tickerSelect.id = uid + 'ticker-select';
        tickerField.append(tickerLabel, tickerSelect);

        const amountField = el('div', 'sw-exp-field');
        const amountLabel = el('label', 'sw-exp-label', 'Reduce amount (GBP)');
        amountLabel.setAttribute('for', uid + 'gbp-input');
        const amountInput = el('input', 'sw-exp-input');
        amountInput.id = uid + 'gbp-input';
        amountInput.type = 'number';
        amountInput.min = '0';
        amountInput.step = 'any';
        amountInput.inputMode = 'decimal';
        amountField.append(amountLabel, amountInput);

        const sliderField = el('div', 'sw-exp-field sw-exp-field-slider');
        const sliderLabelRow = el('div', 'sw-exp-slider-label-row');
        const sliderLabel = el('label', 'sw-exp-label', 'Share of position');
        sliderLabel.setAttribute('for', uid + 'pct-slider');
        const sliderReadout = el('span', 'sw-exp-slider-readout', '0%');
        sliderLabelRow.append(sliderLabel, sliderReadout);
        const pctSlider = el('input', 'sw-exp-range');
        pctSlider.id = uid + 'pct-slider';
        pctSlider.type = 'range';
        pctSlider.min = '0';
        pctSlider.max = '100';
        pctSlider.step = '1';
        pctSlider.value = '0';
        sliderField.append(sliderLabelRow, pctSlider);

        const presetGroup = el('div', 'sw-exp-preset-group');
        presetGroup.setAttribute('role', 'group');
        presetGroup.setAttribute('aria-label', 'Quick reduction presets');
        const presetButtons = [
            { label: '25%', pct: 25 },
            { label: '50%', pct: 50 },
            { label: '100% exit', pct: 100 },
            { label: 'Reset', pct: 0, isReset: true }
        ].map(function (cfg) {
            const btn = el('button', 'sw-exp-btn' + (cfg.isReset ? ' sw-exp-btn-secondary' : ''), cfg.label);
            btn.type = 'button';
            btn.dataset.pct = String(cfg.pct);
            if (cfg.isReset) btn.dataset.reset = 'true';
            return btn;
        });
        presetGroup.append.apply(presetGroup, presetButtons);

        simControls.append(tickerField, amountField, sliderField, presetGroup);

        const simLiveStatus = el('p', 'sw-exp-sim-status');
        simLiveStatus.setAttribute('aria-live', 'polite');

        const beforeAfterGrid = el('div', 'sw-exp-compare-grid');
        simSection.append(simHeader, simControls, simLiveStatus, beforeAfterGrid);
        rootEl.append(simSection);

        // Breakdowns (Sector + Currency)
        const breakdownGrid = el('div', 'sw-exp-breakdown-grid');
        const sectorCard = el('section', 'sw-exp-card');
        sectorCard.setAttribute('aria-labelledby', uid + 'sector-heading');
        const currencyCard = el('section', 'sw-exp-card');
        currencyCard.setAttribute('aria-labelledby', uid + 'currency-heading');
        breakdownGrid.append(sectorCard, currencyCard);
        rootEl.append(breakdownGrid);

        // Aggregated positions breakdown
        const positionsCard = el('section', 'sw-exp-card sw-exp-positions-card');
        positionsCard.setAttribute('aria-labelledby', uid + 'positions-heading');
        rootEl.append(positionsCard);

        function syncTargetSelection(analysis) {
            const posList = analysis.positions.filter(function (p) { return p.marketValueGbp > EPSILON; });
            const hasSelected = posList.some(function (p) { return p.ticker === selectedTicker; });
            if (!hasSelected) {
                selectedTicker = posList.length > 0 ? posList[0].ticker : '';
                reduceGbp = 0;
            } else {
                const current = posList.find(function (p) { return p.ticker === selectedTicker; });
                if (current && reduceGbp > current.marketValueGbp) {
                    reduceGbp = current.marketValueGbp;
                }
            }
        }

        function updateSimulationAndRender(notify) {
            const beforeOnly = analysePortfolio(rawInput);
            syncTargetSelection(beforeOnly);
            simResult = simulateReduceToCash(rawInput, { ticker: selectedTicker, reduceGbp: reduceGbp });
            render();
            if (notify && typeof opts.onSimulationChange === 'function') {
                opts.onSimulationChange(simResult);
            }
        }

        function renderKpiCard(labelText, valueText, detailText, toneClass) {
            const card = el('article', 'sw-exp-kpi' + (toneClass ? ' ' + toneClass : ''));
            card.append(
                el('div', 'sw-exp-kpi-label', labelText),
                el('div', 'sw-exp-kpi-value', valueText),
                el('div', 'sw-exp-kpi-detail', detailText)
            );
            return card;
        }

        function renderBreakdownCard(cardEl, titleId, titleText, denominatorText, rows, emptyText, isCurrency) {
            cardEl.replaceChildren();
            const head = el('div', 'sw-exp-card-head');
            const h = el('h3', 'sw-exp-section-title', titleText);
            h.id = titleId;
            const denom = el('span', 'sw-exp-denom-pill', denominatorText);
            head.append(h, denom);
            cardEl.append(head);

            if (!rows || rows.length === 0) {
                cardEl.append(el('p', 'sw-exp-empty', emptyText));
                return;
            }

            const list = el('ul', 'sw-exp-bars');
            for (let i = 0; i < rows.length; i++) {
                const row = rows[i];
                const li = el('li', 'sw-exp-bar-item' + (row.isUnknown ? ' is-unknown' : ''));
                const topRow = el('div', 'sw-exp-bar-meta');
                const nameWrap = el('span', 'sw-exp-bar-name');
                nameWrap.append(document.createTextNode(row.label));
                if (row.isUnknown) {
                    nameWrap.append(el('span', 'sw-exp-tag-unknown', 'Unclassified'));
                } else if (isCurrency && row.cashValueGbp > EPSILON) {
                    nameWrap.append(el('span', 'sw-exp-tag-cash', 'incl. ' + formatGbp(row.cashValueGbp) + ' cash'));
                }
                const figures = el('span', 'sw-exp-bar-figures', formatGbp(row.marketValueGbp) + ' · ' + formatPct(row.weightPct));
                topRow.append(nameWrap, figures);

                const track = el('div', 'sw-exp-bar-track');
                const fill = el('div', 'sw-exp-bar-fill' + (row.isUnknown ? ' is-unknown' : ''));
                const pctWidth = Number.isFinite(row.weightPct) ? Math.max(0, Math.min(100, row.weightPct)) : 0;
                fill.style.width = pctWidth.toFixed(2) + '%';
                track.append(fill);

                li.append(topRow, track);
                list.append(li);
            }
            cardEl.append(list);
        }

        function render() {
            const before = simResult.before;
            const after = simResult.after;
            const red = simResult.reduction;
            const active = red.hasChanges ? after : before;

            // Header subtitle & summary badges
            if (active.status.isEmpty) {
                subtitle.textContent = 'No holdings or cash entered yet.';
            } else if (active.status.isAllCash) {
                subtitle.textContent = 'All-cash portfolio · 0 invested holdings · ' + formatGbp(active.totals.cashGbp) + ' cash';
            } else {
                const lotInfo = active.totals.rawValidLotCount !== active.totals.aggregatedCount
                    ? ' (merged from ' + active.totals.rawValidLotCount + ' lots)'
                    : '';
                subtitle.textContent = active.totals.positivePositionCount + ' invested position' + (active.totals.positivePositionCount === 1 ? '' : 's')
                    + lotInfo + ' · ' + formatGbp(active.totals.investedValueGbp) + ' invested · ' + formatGbp(active.totals.cashGbp) + ' cash';
            }

            summaryBadges.replaceChildren(
                el('span', 'sw-exp-total-chip', 'Total: ' + formatGbp(active.totals.totalValueGbp)),
                el('span', 'sw-exp-total-chip is-muted', 'Invested: ' + formatGbp(active.totals.investedValueGbp)),
                el('span', 'sw-exp-total-chip is-muted', 'Cash: ' + formatGbp(active.totals.cashGbp) + (active.totals.cashPctOfTotal !== null ? ' (' + formatPct(active.totals.cashPctOfTotal) + ')' : ''))
            );

            // Notices (duplicates + invalid rows + warnings)
            noticesWrap.replaceChildren();
            if (before.duplicateTickers.length > 0) {
                const dupText = 'Duplicate tickers aggregated: ' + before.duplicateTickers.map(function (d) {
                    return d.ticker + ' (' + d.lotCount + ' lots: ' + d.ids.join(', ') + ')';
                }).join('; ') + '.';
                noticesWrap.append(el('div', 'sw-exp-notice is-info', dupText));
            }
            if (before.warnings.length > 0) {
                for (let w = 0; w < before.warnings.length; w++) {
                    const warn = before.warnings[w];
                    const msgWrap = el('div', 'sw-exp-notice is-warn');
                    msgWrap.append(el('strong', '', 'Data notice: '), document.createTextNode(warn.message));
                    if (warn.code === 'invalid_holdings_excluded' && before.invalidHoldings.length > 0) {
                        const list = el('ul', 'sw-exp-invalid-list');
                        for (let k = 0; k < before.invalidHoldings.length; k++) {
                            const inv = before.invalidHoldings[k];
                            const label = (inv.ticker || 'Row #' + (inv.index + 1)) + (inv.id ? ' [' + inv.id + ']' : '') + ': ' + inv.detail;
                            list.append(el('li', '', label));
                        }
                        msgWrap.append(list);
                    }
                    noticesWrap.append(msgWrap);
                }
            }

            // KPI cards (showing active state, plus before -> after note when simulating)
            kpiGrid.replaceChildren();

            // 1. Largest holding
            let largestVal = '—';
            let largestDetail = 'No invested holdings';
            if (active.largestHolding) {
                const lh = active.largestHolding;
                largestVal = lh.ticker + ' · ' + formatPct(lh.weightOfInvestedPct);
                const tieNote = lh.tieCount > 1 ? ' (tied ' + lh.tieCount + ' ways)' : '';
                largestDetail = formatGbp(lh.marketValueGbp) + ' · of invested book' + tieNote + ' (' + formatPct(lh.weightOfTotalPct) + ' of total)';
            } else if (active.status.isAllCash) {
                largestVal = 'All cash';
                largestDetail = formatGbp(active.totals.cashGbp) + ' in ' + active.totals.cashCurrency + ' (0 invested)';
            }
            kpiGrid.append(renderKpiCard('Largest holding', largestVal, largestDetail, active.largestHolding && active.largestHolding.weightOfInvestedPct >= 40 ? 'is-alert' : ''));

            // 2. Top 5 share
            let top5Val = '—';
            let top5Detail = 'No invested holdings';
            if (active.top5Share.count > 0) {
                top5Val = formatPct(active.top5Share.ofInvestedPct);
                const countLabel = active.top5Share.count < 5
                    ? 'All ' + active.top5Share.count + ' of ' + active.top5Share.count + ' holdings'
                    : 'Top 5 of ' + active.totals.positivePositionCount + ' holdings';
                top5Detail = countLabel + ' of invested (' + formatPct(active.top5Share.ofTotalPct) + ' of total)';
            }
            kpiGrid.append(renderKpiCard('Top 5 share', top5Val, top5Detail, ''));

            // 3. Effective number of positions
            let effVal = active.totals.positivePositionCount > 0 ? formatEffective(active.concentration.effectivePositions) : '—';
            let effDetail = active.totals.positivePositionCount > 0
                ? 'Inverse-HHI across ' + active.totals.positivePositionCount + ' invested position' + (active.totals.positivePositionCount === 1 ? '' : 's')
                : 'Requires at least 1 positive holding';
            kpiGrid.append(renderKpiCard('Effective positions', effVal, effDetail, ''));

            // 4. Unknown coverage
            const secUnk = active.unknownCoverage.sector.unknownPct;
            const curUnk = active.unknownCoverage.currency.unknownPct;
            let unkVal = '—';
            let unkDetail = 'No holdings or cash to classify';
            let unkTone = '';
            if (!active.status.isEmpty) {
                if (active.status.isAllCash) {
                    unkVal = '0.0% unknown';
                    unkDetail = 'Currency: 100.0% known (' + active.totals.cashCurrency + ') · Sector: N/A (all cash)';
                } else {
                    const hasAnyUnknown = (secUnk && secUnk > EPSILON) || (curUnk && curUnk > EPSILON);
                    unkVal = hasAnyUnknown
                        ? 'Sec ' + formatPct(secUnk) + ' · Cur ' + formatPct(curUnk)
                        : '0.0% unknown';
                    unkDetail = hasAnyUnknown
                        ? active.unknownCoverage.anyUnknownPositionCount + ' position' + (active.unknownCoverage.anyUnknownPositionCount === 1 ? '' : 's') + ' missing sector or currency'
                        : '100.0% sector & currency classified';
                    if (hasAnyUnknown) unkTone = 'is-warn';
                }
            }
            kpiGrid.append(renderKpiCard('Unknown coverage', unkVal, unkDetail, unkTone));

            // Denominator explanation body
            explainerBody.replaceChildren(
                el('p', '', 'Invested book (' + formatGbp(active.totals.investedValueGbp) + '): sum of valid holding GBP market values, excluding cash. Used for Largest holding, Top 5 share, Effective positions (1 ÷ Σw²), and Sector exposure because cash has no equity sector.'),
                el('p', '', 'Total portfolio (' + formatGbp(active.totals.totalValueGbp) + '): invested book plus cash (' + formatGbp(active.totals.cashGbp) + '). Used for Currency exposure (cash is counted in ' + active.totals.cashCurrency + ') and whole-portfolio position weights.'),
                el('p', '', 'Duplicate tickers: rows sharing the same ticker symbol are summed into one aggregated position before calculating concentration, top-5 share, and effective positions.')
            );

            // Simulator controls
            const selectable = before.positions.filter(function (p) { return p.marketValueGbp > EPSILON; });
            tickerSelect.replaceChildren();
            if (selectable.length === 0) {
                const opt = el('option', '', 'No invested holdings to reduce');
                opt.value = '';
                tickerSelect.append(opt);
                tickerSelect.disabled = true;
                amountInput.disabled = true;
                amountInput.value = '0';
                pctSlider.disabled = true;
                pctSlider.value = '0';
                sliderReadout.textContent = '0%';
                for (let b = 0; b < presetButtons.length; b++) presetButtons[b].disabled = true;
                simBadge.textContent = before.status.isAllCash ? 'All cash' : 'No positions';
                simBadge.className = 'sw-exp-preserved-pill is-muted';
                simLiveStatus.textContent = before.status.isAllCash
                    ? 'Portfolio is already 100% cash (' + formatGbp(before.totals.cashGbp) + ').'
                    : 'Add positive holdings to simulate reducing a position into cash.';
            } else {
                tickerSelect.disabled = false;
                amountInput.disabled = false;
                pctSlider.disabled = false;
                for (let i = 0; i < selectable.length; i++) {
                    const p = selectable[i];
                    const opt = el('option', '', p.ticker + ' — ' + formatGbp(p.marketValueGbp) + ' (' + formatPct(p.weightOfInvestedPct) + ' invested)');
                    opt.value = p.ticker;
                    tickerSelect.append(opt);
                }
                tickerSelect.value = selectedTicker;
                const currentTarget = selectable.find(function (p) { return p.ticker === selectedTicker; }) || selectable[0];
                amountInput.max = String(currentTarget.marketValueGbp);
                if (document.activeElement !== amountInput) {
                    amountInput.value = red.appliedGbp > EPSILON ? String(roundTo(red.appliedGbp, 2)) : '0';
                }
                const pctInt = Math.round(red.appliedPct);
                pctSlider.value = String(pctInt);
                sliderReadout.textContent = formatPct(red.appliedPct, 0);

                for (let b = 0; b < presetButtons.length; b++) {
                    const btn = presetButtons[b];
                    const isReset = btn.dataset.reset === 'true';
                    btn.disabled = isReset ? !red.hasChanges : false;
                    const btnPct = Number(btn.dataset.pct);
                    btn.setAttribute('aria-pressed', String(!isReset && red.hasChanges && Math.abs(red.appliedPct - btnPct) < 0.5));
                }

                if (red.hasChanges) {
                    simBadge.textContent = 'Total preserved · ' + formatGbp(after.totals.totalValueGbp);
                    simBadge.className = 'sw-exp-preserved-pill is-active';
                    simLiveStatus.textContent = 'Simulating −' + formatGbp(red.appliedGbp) + ' (' + formatPct(red.appliedPct, 1) + ') from ' + red.ticker + ' into cash. Total value remains ' + formatGbp(after.totals.totalValueGbp) + '.';
                } else {
                    simBadge.textContent = 'Total preserved · ' + formatGbp(before.totals.totalValueGbp);
                    simBadge.className = 'sw-exp-preserved-pill';
                    simLiveStatus.textContent = 'Select a holding and reduction amount to compare before and after.';
                }
            }

            // Before vs After comparison grid
            beforeAfterGrid.replaceChildren();
            if (!before.status.isEmpty) {
                const compareRows = [
                    {
                        label: 'Total portfolio value',
                        before: formatGbp(before.totals.totalValueGbp),
                        after: formatGbp(after.totals.totalValueGbp),
                        delta: red.hasChanges ? 'Unchanged (preserved)' : 'Baseline'
                    },
                    {
                        label: 'Cash balance',
                        before: formatGbp(before.totals.cashGbp) + ' (' + formatPct(before.totals.cashPctOfTotal) + ')',
                        after: formatGbp(after.totals.cashGbp) + ' (' + formatPct(after.totals.cashPctOfTotal) + ')',
                        delta: formatSignedGbpDelta(after.totals.cashGbp - before.totals.cashGbp)
                    },
                    {
                        label: red.ticker ? red.ticker + ' position' : 'Selected position',
                        before: red.found ? formatGbp(red.beforePositionGbp) : '—',
                        after: red.found ? formatGbp(red.afterPositionGbp) : '—',
                        delta: red.found ? formatSignedGbpDelta(red.afterPositionGbp - red.beforePositionGbp) : '—'
                    },
                    {
                        label: 'Largest holding (of total)',
                        before: before.largestHolding ? before.largestHolding.ticker + ' · ' + formatPct(before.largestHolding.weightOfTotalPct) : 'All cash',
                        after: after.largestHolding ? after.largestHolding.ticker + ' · ' + formatPct(after.largestHolding.weightOfTotalPct) : 'All cash',
                        delta: before.largestHolding && after.largestHolding
                            ? formatSignedPctDelta(after.largestHolding.weightOfTotalPct - before.largestHolding.weightOfTotalPct, 'of total')
                            : (before.largestHolding && !after.largestHolding ? 'Moved to all cash' : 'No change')
                    },
                    {
                        label: 'Effective positions (invested)',
                        before: before.totals.positivePositionCount > 0 ? formatEffective(before.concentration.effectivePositions) : '—',
                        after: after.totals.positivePositionCount > 0 ? formatEffective(after.concentration.effectivePositions) : '—',
                        delta: before.totals.positivePositionCount > 0 && after.totals.positivePositionCount > 0
                            ? (Math.abs(after.concentration.effectivePositions - before.concentration.effectivePositions) < 0.005
                                ? 'No change'
                                : ((after.concentration.effectivePositions - before.concentration.effectivePositions > 0 ? '+' : '−') + Math.abs(after.concentration.effectivePositions - before.concentration.effectivePositions).toFixed(2)))
                            : (after.status.isAllCash && !before.status.isAllCash ? '0 invested' : '—')
                    }
                ];

                for (let r = 0; r < compareRows.length; r++) {
                    const item = compareRows[r];
                    const rowCard = el('div', 'sw-exp-compare-card');
                    rowCard.append(
                        el('div', 'sw-exp-compare-label', item.label),
                        el('div', 'sw-exp-compare-values', item.before + ' → ' + item.after),
                        el('div', 'sw-exp-compare-delta', item.delta)
                    );
                    beforeAfterGrid.append(rowCard);
                }
            }

            // Sector & Currency breakdowns (show active state)
            renderBreakdownCard(
                sectorCard,
                uid + 'sector-heading',
                'Sector exposure',
                'Invested · ' + formatGbp(active.totals.investedValueGbp),
                active.sectorExposure,
                'No invested holdings — sector exposure applies only to invested holdings (cash excluded).',
                false
            );

            renderBreakdownCard(
                currencyCard,
                uid + 'currency-heading',
                'Currency exposure',
                'Total incl. cash · ' + formatGbp(active.totals.totalValueGbp),
                active.currencyExposure,
                'No holdings or cash entered yet.',
                true
            );

            // Aggregated positions list/table
            positionsCard.replaceChildren();
            const posHead = el('div', 'sw-exp-card-head');
            const posTitle = el('h3', 'sw-exp-section-title', 'Aggregated holdings');
            posTitle.id = uid + 'positions-heading';
            const posDenom = el('span', 'sw-exp-denom-pill', active.positions.length + ' unique ticker' + (active.positions.length === 1 ? '' : 's'));
            posHead.append(posTitle, posDenom);
            positionsCard.append(posHead);

            if (active.positions.length === 0) {
                positionsCard.append(el('p', 'sw-exp-empty', active.status.isAllCash
                    ? 'No invested positions. Cash of ' + formatGbp(active.totals.cashGbp) + ' (' + active.totals.cashCurrency + ') represents 100.0% of total portfolio.'
                    : 'No valid holdings to display.'));
            } else {
                const list = el('div', 'sw-exp-pos-table');
                list.setAttribute('role', 'table');
                list.setAttribute('aria-label', 'Aggregated holdings breakdown');

                const headerRow = el('div', 'sw-exp-pos-row is-head');
                headerRow.setAttribute('role', 'row');
                ['Holding', 'Sector', 'Currency', 'Value (GBP)', '% Invested', '% Total'].forEach(function (colTitle) {
                    const cell = el('div', 'sw-exp-pos-cell', colTitle);
                    cell.setAttribute('role', 'columnheader');
                    headerRow.append(cell);
                });
                list.append(headerRow);

                for (let i = 0; i < active.positions.length; i++) {
                    const p = active.positions[i];
                    const rowEl = el('div', 'sw-exp-pos-row' + (p.marketValueGbp <= EPSILON ? ' is-zero' : ''));
                    rowEl.setAttribute('role', 'row');

                    const cTicker = el('div', 'sw-exp-pos-cell sw-exp-pos-ticker');
                    cTicker.setAttribute('role', 'cell');
                    const tickerStrong = el('strong', '', p.ticker);
                    cTicker.append(tickerStrong);
                    if (p.lotCount > 1) {
                        cTicker.append(el('span', 'sw-exp-lot-pill', p.lotCount + ' lots'));
                    }
                    if (p.name) {
                        cTicker.append(el('span', 'sw-exp-pos-sub', p.name));
                    }

                    const cSector = el('div', 'sw-exp-pos-cell' + (!p.sector ? ' is-muted' : ''), p.sector || 'Unknown');
                    cSector.setAttribute('role', 'cell');
                    cSector.dataset.label = 'Sector';

                    const cCurrency = el('div', 'sw-exp-pos-cell' + (!p.currency ? ' is-muted' : ''), p.currency || 'Unknown');
                    cCurrency.setAttribute('role', 'cell');
                    cCurrency.dataset.label = 'Currency';

                    const cVal = el('div', 'sw-exp-pos-cell sw-exp-num', formatGbp(p.marketValueGbp));
                    cVal.setAttribute('role', 'cell');
                    cVal.dataset.label = 'Value';

                    const cInv = el('div', 'sw-exp-pos-cell sw-exp-num', formatPct(p.weightOfInvestedPct));
                    cInv.setAttribute('role', 'cell');
                    cInv.dataset.label = '% Invested';

                    const cTot = el('div', 'sw-exp-pos-cell sw-exp-num', formatPct(p.weightOfTotalPct));
                    cTot.setAttribute('role', 'cell');
                    cTot.dataset.label = '% Total';

                    rowEl.append(cTicker, cSector, cCurrency, cVal, cInv, cTot);
                    list.append(rowEl);
                }
                positionsCard.append(list);
            }
        }

        // Event bindings
        tickerSelect.addEventListener('change', function () {
            selectedTicker = tickerSelect.value;
            reduceGbp = 0;
            updateSimulationAndRender(true);
        });

        amountInput.addEventListener('input', function () {
            const val = Number(amountInput.value);
            const target = simResult.before.positions.find(function (p) { return p.ticker === selectedTicker; });
            const maxGbp = target ? target.marketValueGbp : 0;
            reduceGbp = Number.isFinite(val) ? Math.max(0, Math.min(maxGbp, val)) : 0;
            updateSimulationAndRender(true);
        });

        pctSlider.addEventListener('input', function () {
            const pct = Number(pctSlider.value);
            const target = simResult.before.positions.find(function (p) { return p.ticker === selectedTicker; });
            const maxGbp = target ? target.marketValueGbp : 0;
            reduceGbp = Number.isFinite(pct) ? maxGbp * (Math.max(0, Math.min(100, pct)) / 100) : 0;
            updateSimulationAndRender(true);
        });

        for (let b = 0; b < presetButtons.length; b++) {
            presetButtons[b].addEventListener('click', function (evt) {
                const btn = evt.currentTarget;
                const pct = Number(btn.dataset.pct);
                const target = simResult.before.positions.find(function (p) { return p.ticker === selectedTicker; });
                const maxGbp = target ? target.marketValueGbp : 0;
                reduceGbp = pct === 0 ? 0 : maxGbp * (pct / 100);
                updateSimulationAndRender(true);
            });
        }

        // Initial render
        updateSimulationAndRender(false);

        if (opts.container && typeof opts.container.append === 'function') {
            opts.container.replaceChildren(rootEl);
        }

        return {
            element: rootEl,
            setPortfolio: function (nextPortfolio, setOpts) {
                rawInput = nextPortfolio || { holdings: [], cashGbp: 0 };
                if (!setOpts || !setOpts.preserveSimulation) {
                    selectedTicker = '';
                    reduceGbp = 0;
                }
                updateSimulationAndRender(false);
            },
            resetSimulation: function () {
                reduceGbp = 0;
                updateSimulationAndRender(true);
            },
            getState: function () {
                return {
                    input: cloneRawInput(rawInput),
                    before: simResult.before,
                    after: simResult.after,
                    activeAnalysis: simResult.reduction.hasChanges ? simResult.after : simResult.before,
                    simulation: simResult.reduction
                };
            },
            destroy: function () {
                if (rootEl.parentNode) {
                    rootEl.parentNode.removeChild(rootEl);
                }
            }
        };
    }

    function mountConcentrationPanel(container, options) {
        const target = typeof container === 'string' && typeof document !== 'undefined'
            ? document.querySelector(container)
            : container;
        if (!target) {
            throw new Error('mountConcentrationPanel requires a valid DOM container element or selector.');
        }
        return createConcentrationPanel(Object.assign({}, options || {}, { container: target }));
    }

    return {
        VERSION: VERSION,
        analysePortfolio: analysePortfolio,
        simulateReduceToCash: simulateReduceToCash,
        createConcentrationPanel: createConcentrationPanel,
        mountConcentrationPanel: mountConcentrationPanel,
        formatGbp: formatGbp,
        formatPct: formatPct
    };
});
