(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.SethiWayAdminSearch = factory();
    }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    const DEFAULT_SMALL_SAMPLE_THRESHOLD = 30;
    const DEFAULT_MIN_LEADER_COUNT = 5;
    const SENSITIVE_HISTORY_KEYS = new Set([
        'user_id',
        'userId',
        'email',
        'browser_id',
        'browserId',
        'session_id',
        'sessionId',
        'ip',
        'ip_address',
        'user_agent',
        'userAgent',
        'history',
        'searches_by_user',
        'recent_logs'
    ]);

    function escapeHtml(value) {
        return String(value).replace(/[&<>"']/g, function (ch) {
            return {
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#39;'
            }[ch];
        });
    }

    function formatInteger(value) {
        if (!Number.isFinite(value)) return '—';
        return Math.round(value).toLocaleString('en-GB');
    }

    function formatPercent(value, decimals) {
        const dp = Number.isInteger(decimals) ? decimals : 1;
        if (!Number.isFinite(value)) return '—';
        return value.toFixed(dp) + '%';
    }

    function normaliseTicker(raw) {
        if (typeof raw !== 'string') return '';
        return raw.trim().toUpperCase();
    }

    function parseAggregateCount(raw) {
        if (raw === null || raw === undefined || raw === '' || typeof raw === 'boolean' || typeof raw === 'object') {
            return { valid: false, value: null, reason: 'missing' };
        }
        const num = typeof raw === 'number' ? raw : Number(String(raw).trim());
        if (!Number.isFinite(num) || num < 0 || !Number.isInteger(num)) {
            return { valid: false, value: null, reason: 'invalid' };
        }
        return { valid: true, value: num, reason: null };
    }

    function compareTickerAsc(a, b) {
        if (a < b) return -1;
        if (a > b) return 1;
        return 0;
    }

    function extractInputRows(input) {
        if (input === null || input === undefined) {
            return { rows: [], windowLabel: '', rejectedIndividualHistory: false, inputError: false };
        }
        if (Array.isArray(input)) {
            return { rows: input, windowLabel: '', rejectedIndividualHistory: false, inputError: false };
        }
        if (typeof input === 'object') {
            if (Array.isArray(input.top_tickers)) {
                return {
                    rows: input.top_tickers,
                    windowLabel: typeof input.window_label === 'string' ? input.window_label.trim() : '',
                    rejectedIndividualHistory: false,
                    inputError: false
                };
            }
            if (Array.isArray(input.tickers)) {
                return {
                    rows: input.tickers,
                    windowLabel: typeof input.window_label === 'string' ? input.window_label.trim() : '',
                    rejectedIndividualHistory: false,
                    inputError: false
                };
            }
            if (Array.isArray(input.recent_logs) || Array.isArray(input.user_history)) {
                return {
                    rows: [],
                    windowLabel: '',
                    rejectedIndividualHistory: true,
                    inputError: true
                };
            }
        }
        return { rows: [], windowLabel: '', rejectedIndividualHistory: false, inputError: true };
    }

    /**
     * Build a standalone breakdown of existing aggregate most-searched ticker counts.
     * Never stores or exposes individual user histories.
     */
    function buildSearchBreakdown(input, options) {
        const opts = options && typeof options === 'object' ? options : {};
        const smallSampleThreshold = Number.isFinite(opts.smallSampleThreshold) && opts.smallSampleThreshold > 0
            ? Math.floor(opts.smallSampleThreshold)
            : DEFAULT_SMALL_SAMPLE_THRESHOLD;
        const minLeaderCount = Number.isFinite(opts.minLeaderCount) && opts.minLeaderCount > 0
            ? Math.floor(opts.minLeaderCount)
            : DEFAULT_MIN_LEADER_COUNT;

        const extracted = extractInputRows(input);
        const aggregated = new Map();
        let invalidTickerRows = 0;
        let strippedSensitiveFields = 0;
        let duplicateMergedCount = 0;

        for (let i = 0; i < extracted.rows.length; i += 1) {
            const entry = extracted.rows[i];
            if (!entry || typeof entry !== 'object') {
                invalidTickerRows += 1;
                continue;
            }

            const keys = Object.keys(entry);
            for (let k = 0; k < keys.length; k += 1) {
                if (SENSITIVE_HISTORY_KEYS.has(keys[k])) {
                    strippedSensitiveFields += 1;
                }
            }

            const ticker = normaliseTicker(entry.ticker !== undefined ? entry.ticker : entry.symbol);
            if (!ticker) {
                invalidTickerRows += 1;
                continue;
            }

            const rawCount = entry.count !== undefined
                ? entry.count
                : (entry.searches !== undefined ? entry.searches : entry.search_count);
            const parsed = parseAggregateCount(rawCount);

            if (!aggregated.has(ticker)) {
                aggregated.set(ticker, {
                    ticker: ticker,
                    knownSum: parsed.valid ? parsed.value : 0,
                    knownRows: parsed.valid ? 1 : 0,
                    missingRows: parsed.valid ? 0 : 1,
                    invalidCountRows: parsed.reason === 'invalid' ? 1 : 0,
                    rowCount: 1
                });
            } else {
                const existing = aggregated.get(ticker);
                existing.rowCount += 1;
                duplicateMergedCount += 1;
                if (parsed.valid) {
                    existing.knownSum += parsed.value;
                    existing.knownRows += 1;
                } else {
                    existing.missingRows += 1;
                    if (parsed.reason === 'invalid') {
                        existing.invalidCountRows += 1;
                    }
                }
            }
        }

        const knownItems = [];
        const missingItems = [];

        aggregated.forEach(function (item) {
            if (item.knownRows > 0) {
                knownItems.push({
                    ticker: item.ticker,
                    count: item.knownSum,
                    countStatus: item.missingRows > 0 ? 'partial' : (item.knownSum === 0 ? 'zero' : 'known'),
                    knownRows: item.knownRows,
                    missingRows: item.missingRows,
                    invalidCountRows: item.invalidCountRows,
                    duplicateMerged: item.rowCount > 1
                });
            } else {
                missingItems.push({
                    ticker: item.ticker,
                    count: null,
                    countStatus: 'missing',
                    knownRows: 0,
                    missingRows: item.missingRows,
                    invalidCountRows: item.invalidCountRows,
                    duplicateMerged: item.rowCount > 1
                });
            }
        });

        knownItems.sort(function (a, b) {
            if (b.count !== a.count) return b.count - a.count;
            return compareTickerAsc(a.ticker, b.ticker);
        });

        missingItems.sort(function (a, b) {
            return compareTickerAsc(a.ticker, b.ticker);
        });

        let totalKnownSearches = 0;
        let maxCount = 0;
        let partialCountTickers = 0;
        let zeroCountTickers = 0;
        for (let i = 0; i < knownItems.length; i += 1) {
            totalKnownSearches += knownItems[i].count;
            if (knownItems[i].count > maxCount) maxCount = knownItems[i].count;
            if (knownItems[i].missingRows > 0) partialCountTickers += 1;
            if (knownItems[i].count === 0) zeroCountTickers += 1;
        }

        // Assign standard competition ranking (1, 1, 3...) and tie group metadata.
        const tieGroups = [];
        let idx = 0;
        let runningShare = 0;
        while (idx < knownItems.length) {
            const start = idx;
            const groupCount = knownItems[start].count;
            const rank = start + 1;
            let end = start + 1;
            while (end < knownItems.length && knownItems[end].count === groupCount) {
                end += 1;
            }
            const groupSize = end - start;
            const isTied = groupSize > 1;
            const groupTickers = [];
            for (let j = start; j < end; j += 1) {
                groupTickers.push(knownItems[j].ticker);
            }
            if (isTied) {
                tieGroups.push({
                    rank: rank,
                    count: groupCount,
                    tickers: groupTickers.slice()
                });
            }
            for (let j = start; j < end; j += 1) {
                const row = knownItems[j];
                const sharePct = totalKnownSearches > 0 ? (row.count / totalKnownSearches) * 100 : null;
                if (sharePct !== null) {
                    runningShare += sharePct;
                }
                row.rank = rank;
                row.isTied = isTied;
                row.tieGroupSize = groupSize;
                row.tiedWith = groupTickers.filter(function (t) { return t !== row.ticker; });
                row.sharePct = sharePct;
                row.cumulativeSharePct = totalKnownSearches > 0 ? Math.min(100, runningShare) : null;
                row.barPct = maxCount > 0 ? (row.count / maxCount) * 100 : 0;
            }
            idx = end;
        }

        for (let i = 0; i < missingItems.length; i += 1) {
            missingItems[i].rank = null;
            missingItems[i].isTied = false;
            missingItems[i].tieGroupSize = 0;
            missingItems[i].tiedWith = [];
            missingItems[i].sharePct = null;
            missingItems[i].cumulativeSharePct = null;
            missingItems[i].barPct = 0;
        }

        const leaders = knownItems.filter(function (item) {
            return item.rank === 1 && item.count > 0;
        });

        const positiveTickers = knownItems.filter(function (item) {
            return item.count > 0;
        });

        let top3SharePct = null;
        if (totalKnownSearches > 0) {
            let sumTop3 = 0;
            const limit = Math.min(3, knownItems.length);
            for (let i = 0; i < limit; i += 1) {
                sumTop3 += knownItems[i].count;
            }
            top3SharePct = (sumTop3 / totalKnownSearches) * 100;
        }

        const boundaryTieAtTop3 = knownItems.length > 3 && knownItems[2].count === knownItems[3].count && knownItems[2].count > 0;

        let sampleStatus = 'adequate';
        let sampleLabel = 'Adequate sample';
        if (extracted.rejectedIndividualHistory) {
            sampleStatus = 'rejected_history';
            sampleLabel = 'Aggregate input required';
        } else if (knownItems.length === 0 && missingItems.length === 0) {
            sampleStatus = 'empty';
            sampleLabel = 'No search data';
        } else if (knownItems.length === 0 && missingItems.length > 0) {
            sampleStatus = 'missing_only';
            sampleLabel = 'Missing counts only';
        } else if (totalKnownSearches === 0) {
            sampleStatus = 'zero_searches';
            sampleLabel = 'Zero searches recorded';
        } else if (totalKnownSearches < smallSampleThreshold) {
            sampleStatus = 'small';
            sampleLabel = 'Small sample';
        }

        const warnings = [];
        if (extracted.rejectedIndividualHistory) {
            warnings.push({
                code: 'individual_history_rejected',
                severity: 'warning',
                message: 'Individual user histories are not accepted here. Supply aggregate top_tickers counts only.'
            });
        } else if (extracted.inputError) {
            warnings.push({
                code: 'invalid_input',
                severity: 'warning',
                message: 'Input did not match the expected aggregate ticker list format.'
            });
        }

        if (strippedSensitiveFields > 0) {
            warnings.push({
                code: 'sensitive_fields_ignored',
                severity: 'info',
                message: 'Non-aggregate fields were ignored to ensure no individual user histories are displayed.'
            });
        }

        if (sampleStatus === 'small') {
            warnings.push({
                code: 'small_sample',
                severity: 'warning',
                message: 'Small sample: ' + formatInteger(totalKnownSearches) + ' known ' +
                    (totalKnownSearches === 1 ? 'search' : 'searches') +
                    ' across ' + formatInteger(positiveTickers.length) + ' active ' +
                    (positiveTickers.length === 1 ? 'ticker' : 'tickers') +
                    ' (threshold ' + formatInteger(smallSampleThreshold) + '). Percentage shares can swing sharply on low volume.'
            });
        } else if (sampleStatus === 'zero_searches') {
            warnings.push({
                code: 'zero_searches',
                severity: 'info',
                message: 'All ' + formatInteger(knownItems.length) + ' tickers have 0 recorded searches; percentage shares are shown as unavailable (—).'
            });
        } else if (sampleStatus === 'missing_only') {
            warnings.push({
                code: 'missing_only',
                severity: 'warning',
                message: 'All ' + formatInteger(missingItems.length) + ' ticker entries are missing valid counts; totals and shares cannot be calculated.'
            });
        }

        if (leaders.length === 1 && leaders[0].count < minLeaderCount && sampleStatus === 'adequate') {
            warnings.push({
                code: 'low_leader_volume',
                severity: 'info',
                message: 'Top ticker ' + leaders[0].ticker + ' has only ' + formatInteger(leaders[0].count) + ' searches.'
            });
        }

        if (leaders.length > 1) {
            warnings.push({
                code: 'leader_tie',
                severity: 'info',
                message: leaders.length + ' tickers are tied for 1st place (' +
                    leaders.map(function (l) { return l.ticker; }).join(', ') +
                    ' at ' + formatInteger(leaders[0].count) + ' searches each).'
            });
        } else if (tieGroups.length > 0) {
            warnings.push({
                code: 'ties_present',
                severity: 'info',
                message: tieGroups.length + ' tie ' + (tieGroups.length === 1 ? 'group' : 'groups') +
                    ' detected; standard competition ranking (1, 1, 3…) is applied.'
            });
        }

        if (missingItems.length > 0 || partialCountTickers > 0) {
            const parts = [];
            if (missingItems.length > 0) {
                parts.push(formatInteger(missingItems.length) + ' ticker' + (missingItems.length === 1 ? '' : 's') + ' with missing counts excluded from rank and share totals');
            }
            if (partialCountTickers > 0) {
                parts.push(formatInteger(partialCountTickers) + ' duplicate-merged ticker' + (partialCountTickers === 1 ? '' : 's') + ' missing a row count');
            }
            warnings.push({
                code: 'missing_counts',
                severity: 'warning',
                message: 'Missing count data: ' + parts.join('; ') + '. Missing counts are never replaced with zero.'
            });
        }

        if (invalidTickerRows > 0) {
            warnings.push({
                code: 'invalid_ticker_rows',
                severity: 'warning',
                message: formatInteger(invalidTickerRows) + ' malformed ' + (invalidTickerRows === 1 ? 'row' : 'rows') + ' without a valid ticker symbol skipped.'
            });
        }

        if (duplicateMergedCount > 0) {
            warnings.push({
                code: 'duplicate_tickers_merged',
                severity: 'info',
                message: formatInteger(duplicateMergedCount) + ' duplicate ticker ' + (duplicateMergedCount === 1 ? 'entry' : 'entries') + ' combined case-insensitively.'
            });
        }

        if (boundaryTieAtTop3) {
            warnings.push({
                code: 'top3_boundary_tie',
                severity: 'info',
                message: 'A tie crosses the 3rd-place boundary; Top 3 share sums the first three alphabetical/ranked rows.'
            });
        }

        return {
            windowLabel: extracted.windowLabel,
            smallSampleThreshold: smallSampleThreshold,
            sampleStatus: sampleStatus,
            sampleLabel: sampleLabel,
            totalKnownSearches: totalKnownSearches,
            rankedCount: knownItems.length,
            positiveTickerCount: positiveTickers.length,
            zeroCountTickers: zeroCountTickers,
            missingCountTickers: missingItems.length,
            partialCountTickers: partialCountTickers,
            invalidTickerRows: invalidTickerRows,
            duplicateMergedCount: duplicateMergedCount,
            strippedSensitiveFields: strippedSensitiveFields,
            leaders: leaders,
            tieGroups: tieGroups,
            top3SharePct: top3SharePct,
            boundaryTieAtTop3: boundaryTieAtTop3,
            ranked: knownItems,
            missing: missingItems,
            allRows: knownItems.concat(missingItems),
            warnings: warnings
        };
    }

    function sortDisplayRows(rows, sortBy, sortDir) {
        const dir = sortDir === 'asc' ? 1 : -1;
        const ranked = [];
        const missing = [];
        for (let i = 0; i < rows.length; i += 1) {
            if (rows[i].count === null) missing.push(rows[i]);
            else ranked.push(rows[i]);
        }

        ranked.sort(function (a, b) {
            if (sortBy === 'ticker') {
                return dir * compareTickerAsc(a.ticker, b.ticker);
            }
            if (sortBy === 'rank') {
                if (a.rank !== b.rank) return dir * (a.rank - b.rank);
                return compareTickerAsc(a.ticker, b.ticker);
            }
            if (sortBy === 'share') {
                const sa = a.sharePct === null ? -1 : a.sharePct;
                const sb = b.sharePct === null ? -1 : b.sharePct;
                if (sa !== sb) return dir * (sa - sb);
                return compareTickerAsc(a.ticker, b.ticker);
            }
            // Default: 'count'
            if (a.count !== b.count) return dir * (a.count - b.count);
            return compareTickerAsc(a.ticker, b.ticker);
        });

        missing.sort(function (a, b) {
            if (sortBy === 'ticker') return dir * compareTickerAsc(a.ticker, b.ticker);
            return compareTickerAsc(a.ticker, b.ticker);
        });

        return ranked.concat(missing);
    }

    function createAdminSearchPanel(container, initialData, initialOptions) {
        if (!container) {
            throw new Error('Container element is required');
        }

        let currentInput = initialData || { top_tickers: [] };
        let currentOptions = Object.assign({}, initialOptions || {});
        const state = {
            query: '',
            topLimit: 'all',
            includeMissing: true,
            sortBy: 'count',
            sortDir: 'desc',
            announcement: ''
        };

        const instanceId = 'sws-' + Math.random().toString(36).slice(2, 8);

        function getSortState(col) {
            if (state.sortBy !== col) return 'none';
            return state.sortDir === 'asc' ? 'ascending' : 'descending';
        }

        function sortIndicator(col) {
            if (state.sortBy !== col) return '↕';
            return state.sortDir === 'asc' ? '↑' : '↓';
        }

        function render(preserveFocusId) {
            const breakdown = buildSearchBreakdown(currentInput, currentOptions);
            const needle = state.query.trim().toUpperCase();

            // Base rows filtered by missing toggle and top limit (preserving missing rows if toggle enabled)
            let working = breakdown.ranked.slice();
            if (state.topLimit !== 'all') {
                const limitNum = Number(state.topLimit);
                if (Number.isFinite(limitNum) && limitNum > 0) {
                    working = working.slice(0, limitNum);
                }
            }
            if (state.includeMissing) {
                working = working.concat(breakdown.missing);
            }
            if (needle) {
                working = working.filter(function (row) {
                    return row.ticker.indexOf(needle) !== -1;
                });
            }

            const displayRows = sortDisplayRows(working, state.sortBy, state.sortDir);

            const leaderValue = breakdown.leaders.length
                ? breakdown.leaders.map(function (l) { return l.ticker; }).join(', ')
                : '—';
            const leaderSub = breakdown.leaders.length > 1
                ? formatInteger(breakdown.leaders[0].count) + ' each · ' + breakdown.leaders.length + ' tied for #1'
                : breakdown.leaders.length === 1
                    ? formatInteger(breakdown.leaders[0].count) + ' searches · ' + formatPercent(breakdown.leaders[0].sharePct)
                    : (breakdown.sampleStatus === 'missing_only' ? 'Counts unavailable' : 'No leader yet');

            const missingSummarySub = breakdown.missingCountTickers > 0
                ? formatInteger(breakdown.rankedCount) + ' ranked · ' + formatInteger(breakdown.missingCountTickers) + ' missing count'
                : formatInteger(breakdown.positiveTickerCount) + ' active · ' + formatInteger(breakdown.zeroCountTickers) + ' zero';

            const statusBadgeClass = breakdown.sampleStatus === 'adequate'
                ? 'sws-badge--ok'
                : (breakdown.sampleStatus === 'small' || breakdown.sampleStatus === 'missing_only')
                    ? 'sws-badge--warn'
                    : 'sws-badge--neutral';

            const captionParts = [
                'Aggregate ticker search breakdown',
                breakdown.windowLabel ? '(' + breakdown.windowLabel + ')' : '',
                '— showing ' + displayRows.length + ' of ' + breakdown.allRows.length + ' tickers'
            ].filter(Boolean).join(' ');

            const rowsHtml = displayRows.length
                ? displayRows.map(function (row) {
                    const isMissing = row.count === null;
                    const rankText = isMissing
                        ? '—'
                        : (row.isTied ? '=' + row.rank : String(row.rank));
                    const rankTitle = isMissing
                        ? 'Unranked (missing count)'
                        : (row.isTied ? 'Rank ' + row.rank + ' (tied with ' + row.tiedWith.join(', ') + ')' : 'Rank ' + row.rank);

                    const countDisplay = isMissing
                        ? '<span class="sws-missing-pill">Missing count</span>'
                        : '<div class="sws-count-cell">' +
                            '<span class="sws-count-num">' + escapeHtml(formatInteger(row.count)) + '</span>' +
                            '<span class="sws-bar-track" aria-hidden="true"><span class="sws-bar-fill" style="width:' +
                            Math.max(row.count > 0 ? 4 : 0, Math.min(100, row.barPct)).toFixed(1) + '%"></span></span>' +
                          '</div>';

                    const shareDisplay = row.sharePct === null ? '—' : formatPercent(row.sharePct);
                    const statusChips = [];
                    if (isMissing) {
                        statusChips.push('<span class="sws-chip sws-chip--warn">Unavailable</span>');
                    } else {
                        if (row.isTied) {
                            statusChips.push('<span class="sws-chip sws-chip--tie" title="Tied with ' + escapeHtml(row.tiedWith.join(', ')) + '">Tied (' + row.tieGroupSize + ')</span>');
                        }
                        if (row.countStatus === 'partial') {
                            statusChips.push('<span class="sws-chip sws-chip--warn">Partial merge</span>');
                        } else if (row.count === 0) {
                            statusChips.push('<span class="sws-chip sws-chip--neutral">Zero searches</span>');
                        } else if (breakdown.sampleStatus === 'small') {
                            statusChips.push('<span class="sws-chip sws-chip--muted">Low volume</span>');
                        } else {
                            statusChips.push('<span class="sws-chip sws-chip--ok">Ranked</span>');
                        }
                    }

                    return '<tr class="' + (isMissing ? 'sws-row--missing' : '') + '">' +
                        '<td class="sws-cell-rank" aria-label="' + escapeHtml(rankTitle) + '"><span class="sws-rank-text">' + escapeHtml(rankText) + '</span></td>' +
                        '<th scope="row" class="sws-cell-ticker">' + escapeHtml(row.ticker) + '</th>' +
                        '<td class="sws-cell-count">' + countDisplay + '</td>' +
                        '<td class="sws-cell-share">' + escapeHtml(shareDisplay) + '</td>' +
                        '<td class="sws-cell-status">' + statusChips.join(' ') + '</td>' +
                    '</tr>';
                }).join('')
                : '<tr class="sws-empty-row"><td colspan="5">' +
                    (needle
                        ? 'No tickers match "' + escapeHtml(needle) + '". Clear the filter to view all aggregate tickers.'
                        : (!state.includeMissing && breakdown.missingCountTickers > 0
                            ? 'Only missing-count rows exist in this sample. Enable "Include missing counts" to inspect them.'
                            : 'No aggregate ticker search counts are available for this selection.')) +
                  '</td></tr>';

            const noticesHtml = breakdown.warnings.length
                ? '<ul class="sws-notices" aria-label="Data quality and sample notices">' +
                    breakdown.warnings.map(function (w) {
                        return '<li class="sws-notice sws-notice--' + escapeHtml(w.severity) + '">' +
                            '<span class="sws-notice__tag">' + escapeHtml(w.severity === 'warning' ? 'Caution' : 'Note') + '</span>' +
                            '<span>' + escapeHtml(w.message) + '</span>' +
                        '</li>';
                    }).join('') +
                  '</ul>'
                : '';

            container.innerHTML =
                '<section class="sws-panel" aria-labelledby="' + instanceId + '-heading">' +
                    '<header class="sws-header">' +
                        '<div>' +
                            '<p class="sws-eyebrow">Admin Search Breakdown · Aggregate Telemetry</p>' +
                            '<h2 id="' + instanceId + '-heading" class="sws-title">Most Searched Tickers' +
                                (breakdown.windowLabel ? ' <span class="sws-window">· ' + escapeHtml(breakdown.windowLabel) + '</span>' : '') +
                            '</h2>' +
                            '<p class="sws-subtitle">Aggregate counts only. Individual user histories are excluded.</p>' +
                        '</div>' +
                        '<div class="sws-status-wrap">' +
                            '<span class="sws-badge ' + statusBadgeClass + '">' + escapeHtml(breakdown.sampleLabel) + '</span>' +
                        '</div>' +
                    '</header>' +

                    '<dl class="sws-kpis" aria-label="Search summary">' +
                        '<div class="sws-kpi">' +
                            '<dt>Top searched ticker(s)</dt>' +
                            '<dd class="sws-kpi__val" data-kpi="leader">' + escapeHtml(leaderValue) + '</dd>' +
                            '<dd class="sws-kpi__sub">' + escapeHtml(leaderSub) + '</dd>' +
                        '</div>' +
                        '<div class="sws-kpi">' +
                            '<dt>Known searches</dt>' +
                            '<dd class="sws-kpi__val" data-kpi="total">' + escapeHtml(formatInteger(breakdown.totalKnownSearches)) + '</dd>' +
                            '<dd class="sws-kpi__sub">' + (breakdown.missingCountTickers > 0 ? 'Excludes missing-count rows' : 'Sum of valid aggregate counts') + '</dd>' +
                        '</div>' +
                        '<div class="sws-kpi">' +
                            '<dt>Tickers in breakdown</dt>' +
                            '<dd class="sws-kpi__val" data-kpi="tickers">' + escapeHtml(formatInteger(breakdown.allRows.length)) + '</dd>' +
                            '<dd class="sws-kpi__sub">' + escapeHtml(missingSummarySub) + '</dd>' +
                        '</div>' +
                        '<div class="sws-kpi">' +
                            '<dt>Top 3 share</dt>' +
                            '<dd class="sws-kpi__val" data-kpi="top3">' + escapeHtml(formatPercent(breakdown.top3SharePct)) + '</dd>' +
                            '<dd class="sws-kpi__sub">' + (breakdown.boundaryTieAtTop3 ? 'Tie crosses #3 boundary' : 'Share of known searches') + '</dd>' +
                        '</div>' +
                    '</dl>' +

                    noticesHtml +

                    '<div class="sws-controls" role="group" aria-label="Table filters and display">' +
                        '<div class="sws-control">' +
                            '<label for="' + instanceId + '-filter">Filter ticker</label>' +
                            '<div class="sws-filter-row">' +
                                '<input id="' + instanceId + '-filter" type="search" value="' + escapeHtml(state.query) + '" placeholder="e.g. MSFT" autocomplete="off" spellcheck="false" />' +
                                (state.query
                                    ? '<button type="button" class="sws-btn sws-btn--ghost" data-action="clear-filter">Clear</button>'
                                    : '') +
                            '</div>' +
                        '</div>' +
                        '<div class="sws-control">' +
                            '<label for="' + instanceId + '-limit">Show rows</label>' +
                            '<select id="' + instanceId + '-limit">' +
                                '<option value="all"' + (state.topLimit === 'all' ? ' selected' : '') + '>All ranked tickers</option>' +
                                '<option value="5"' + (state.topLimit === '5' ? ' selected' : '') + '>Top 5 ranked</option>' +
                                '<option value="10"' + (state.topLimit === '10' ? ' selected' : '') + '>Top 10 ranked</option>' +
                            '</select>' +
                        '</div>' +
                        '<label class="sws-checkbox" for="' + instanceId + '-missing">' +
                            '<input id="' + instanceId + '-missing" type="checkbox"' + (state.includeMissing ? ' checked' : '') + ' />' +
                            '<span>Include missing counts (' + escapeHtml(formatInteger(breakdown.missingCountTickers)) + ')</span>' +
                        '</label>' +
                    '</div>' +

                    '<p id="' + instanceId + '-live" class="sws-sr-status" role="status" aria-live="polite">' +
                        escapeHtml(state.announcement || ('Showing ' + displayRows.length + ' of ' + breakdown.allRows.length + ' tickers.')) +
                    '</p>' +

                    '<div class="sws-table-wrap" role="region" aria-labelledby="' + instanceId + '-heading" tabindex="0">' +
                        '<table class="sws-table">' +
                            '<caption class="sws-caption">' + escapeHtml(captionParts) + '</caption>' +
                            '<thead>' +
                                '<tr>' +
                                    '<th scope="col" aria-sort="' + getSortState('rank') + '">' +
                                        '<button type="button" class="sws-sort-btn" data-sort="rank">Rank <span aria-hidden="true">' + sortIndicator('rank') + '</span></button>' +
                                    '</th>' +
                                    '<th scope="col" aria-sort="' + getSortState('ticker') + '">' +
                                        '<button type="button" class="sws-sort-btn" data-sort="ticker">Ticker <span aria-hidden="true">' + sortIndicator('ticker') + '</span></button>' +
                                    '</th>' +
                                    '<th scope="col" aria-sort="' + getSortState('count') + '">' +
                                        '<button type="button" class="sws-sort-btn" data-sort="count">Searches <span aria-hidden="true">' + sortIndicator('count') + '</span></button>' +
                                    '</th>' +
                                    '<th scope="col" aria-sort="' + getSortState('share') + '">' +
                                        '<button type="button" class="sws-sort-btn" data-sort="share">Share <span aria-hidden="true">' + sortIndicator('share') + '</span></button>' +
                                    '</th>' +
                                    '<th scope="col">Status</th>' +
                                '</tr>' +
                            '</thead>' +
                            '<tbody>' + rowsHtml + '</tbody>' +
                        '</table>' +
                    '</div>' +
                '</section>';

            bindEvents();

            if (preserveFocusId) {
                const target = document.getElementById(preserveFocusId);
                if (target) {
                    target.focus();
                    if (target.tagName === 'INPUT' && (target.type === 'search' || target.type === 'text') && typeof target.setSelectionRange === 'function') {
                        const len = target.value.length;
                        target.setSelectionRange(len, len);
                    }
                }
            }
        }

        function bindEvents() {
            const filterEl = document.getElementById(instanceId + '-filter');
            const limitEl = document.getElementById(instanceId + '-limit');
            const missingEl = document.getElementById(instanceId + '-missing');
            const clearBtn = container.querySelector('[data-action="clear-filter"]');
            const sortBtns = container.querySelectorAll('[data-sort]');

            if (filterEl) {
                filterEl.addEventListener('input', function (ev) {
                    state.query = ev.target.value;
                    state.announcement = state.query.trim()
                        ? 'Filtered tickers by ' + state.query.trim().toUpperCase() + '.'
                        : 'Cleared ticker filter.';
                    render(instanceId + '-filter');
                });
            }

            if (clearBtn) {
                clearBtn.addEventListener('click', function () {
                    state.query = '';
                    state.announcement = 'Cleared ticker filter.';
                    render(instanceId + '-filter');
                });
            }

            if (limitEl) {
                limitEl.addEventListener('change', function (ev) {
                    state.topLimit = ev.target.value;
                    state.announcement = ev.target.value === 'all'
                        ? 'Showing all ranked tickers.'
                        : 'Showing top ' + ev.target.value + ' ranked tickers.';
                    render(instanceId + '-limit');
                });
            }

            if (missingEl) {
                missingEl.addEventListener('change', function (ev) {
                    state.includeMissing = Boolean(ev.target.checked);
                    state.announcement = state.includeMissing
                        ? 'Including missing-count rows.'
                        : 'Hiding missing-count rows.';
                    render(instanceId + '-missing');
                });
            }

            for (let i = 0; i < sortBtns.length; i += 1) {
                sortBtns[i].addEventListener('click', function (ev) {
                    const col = ev.currentTarget.getAttribute('data-sort');
                    if (state.sortBy === col) {
                        state.sortDir = state.sortDir === 'asc' ? 'desc' : 'asc';
                    } else {
                        state.sortBy = col;
                        state.sortDir = (col === 'ticker' || col === 'rank') ? 'asc' : 'desc';
                    }
                    state.announcement = 'Sorted by ' + col + ' (' + (state.sortDir === 'asc' ? 'ascending' : 'descending') + ').';
                    render();
                    const refocus = container.querySelector('[data-sort="' + col + '"]');
                    if (refocus) refocus.focus();
                });
            }
        }

        render();

        return {
            update: function (nextData, nextOptions) {
                currentInput = nextData || { top_tickers: [] };
                if (nextOptions && typeof nextOptions === 'object') {
                    currentOptions = Object.assign({}, currentOptions, nextOptions);
                }
                state.announcement = 'Updated aggregate ticker breakdown.';
                render();
            },
            getState: function () {
                return Object.assign({}, state);
            },
            getBreakdown: function () {
                return buildSearchBreakdown(currentInput, currentOptions);
            }
        };
    }

    return {
        DEFAULT_SMALL_SAMPLE_THRESHOLD: DEFAULT_SMALL_SAMPLE_THRESHOLD,
        DEFAULT_MIN_LEADER_COUNT: DEFAULT_MIN_LEADER_COUNT,
        buildSearchBreakdown: buildSearchBreakdown,
        sortDisplayRows: sortDisplayRows,
        createAdminSearchPanel: createAdminSearchPanel,
        formatInteger: formatInteger,
        formatPercent: formatPercent
    };
}));
