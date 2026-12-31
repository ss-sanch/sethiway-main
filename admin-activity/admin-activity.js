(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.SethiWayAdminActivity = factory();
    }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    const DEFAULT_TIME_ZONE = 'Europe/London';
    const DEFAULT_WINDOW_DAYS = 7;

    const DEFAULT_METRICS = Object.freeze([
        { key: 'events', label: 'Total events' },
        { key: 'recorded_browsers', label: 'Recorded browsers' },
        { key: 'active_members', label: 'Active members' },
        { key: 'stock_searches', label: 'Stock searches' },
        { key: 'quant_runs', label: 'Quant runs' }
    ]);

    const DATE_KEY_PATTERN = /^(\d{4})-(\d{2})-(\d{2})$/;
    const formatterCache = new Map();

    function assertValidTimeZone(timeZone) {
        const tz = typeof timeZone === 'string' && timeZone.trim() ? timeZone.trim() : DEFAULT_TIME_ZONE;
        try {
            new Intl.DateTimeFormat('en-GB', { timeZone: tz });
            return tz;
        } catch (err) {
            throw new RangeError(`Invalid IANA time zone: ${timeZone}`);
        }
    }

    function getDateFormatter(timeZone) {
        if (!formatterCache.has(timeZone)) {
            formatterCache.set(timeZone, new Intl.DateTimeFormat('en-GB', {
                timeZone,
                year: 'numeric',
                month: '2-digit',
                day: '2-digit'
            }));
        }
        return formatterCache.get(timeZone);
    }

    function isValidCalendarDate(year, month, day) {
        if (!Number.isInteger(year) || !Number.isInteger(month) || !Number.isInteger(day)) return false;
        if (month < 1 || month > 12 || day < 1 || day > 31) return false;
        const probe = new Date(Date.UTC(year, month - 1, day));
        return (
            probe.getUTCFullYear() === year &&
            probe.getUTCMonth() === month - 1 &&
            probe.getUTCDate() === day
        );
    }

    function parseDateKey(dateKey) {
        if (typeof dateKey !== 'string') return null;
        const match = DATE_KEY_PATTERN.exec(dateKey.trim());
        if (!match) return null;
        const year = Number(match[1]);
        const month = Number(match[2]);
        const day = Number(match[3]);
        if (!isValidCalendarDate(year, month, day)) return null;
        return { year, month, day };
    }

    function formatUtcDateKey(date) {
        const year = String(date.getUTCFullYear()).padStart(4, '0');
        const month = String(date.getUTCMonth() + 1).padStart(2, '0');
        const day = String(date.getUTCDate()).padStart(2, '0');
        return `${year}-${month}-${day}`;
    }

    function addCalendarDays(dateKey, deltaDays) {
        const parsed = parseDateKey(dateKey);
        if (!parsed) {
            throw new RangeError(`Invalid calendar date key: ${dateKey}`);
        }
        if (!Number.isInteger(deltaDays)) {
            throw new RangeError(`deltaDays must be an integer, received ${deltaDays}`);
        }
        const shifted = new Date(Date.UTC(parsed.year, parsed.month - 1, parsed.day + deltaDays));
        return formatUtcDateKey(shifted);
    }

    function getDateKeyInTimeZone(instant, timeZone = DEFAULT_TIME_ZONE) {
        const tz = assertValidTimeZone(timeZone);
        const date = instant instanceof Date ? new Date(instant.getTime()) : new Date(instant);
        if (Number.isNaN(date.getTime())) {
            throw new RangeError(`Invalid instant: ${instant}`);
        }
        const parts = getDateFormatter(tz).formatToParts(date);
        const lookup = Object.create(null);
        for (const part of parts) {
            if (part.type !== 'literal') lookup[part.type] = part.value;
        }
        const key = `${lookup.year}-${lookup.month}-${lookup.day}`;
        if (!parseDateKey(key)) {
            throw new RangeError(`Could not resolve calendar date for instant in ${tz}`);
        }
        return key;
    }

    function formatShortDateLabel(dateKey) {
        const parsed = parseDateKey(dateKey);
        if (!parsed) return String(dateKey || '—');
        const date = new Date(Date.UTC(parsed.year, parsed.month - 1, parsed.day));
        return new Intl.DateTimeFormat('en-GB', {
            timeZone: 'UTC',
            day: 'numeric',
            month: 'short',
            year: 'numeric'
        }).format(date);
    }

    function formatDateRangeLabel(startDateKey, endDateKey) {
        const start = parseDateKey(startDateKey);
        const end = parseDateKey(endDateKey);
        if (!start || !end) return '—';
        const startDate = new Date(Date.UTC(start.year, start.month - 1, start.day));
        const endDate = new Date(Date.UTC(end.year, end.month - 1, end.day));
        const startFmt = new Intl.DateTimeFormat('en-GB', {
            timeZone: 'UTC',
            day: 'numeric',
            month: 'short',
            ...(start.year !== end.year ? { year: 'numeric' } : {})
        }).format(startDate);
        const endFmt = new Intl.DateTimeFormat('en-GB', {
            timeZone: 'UTC',
            day: 'numeric',
            month: 'short',
            year: 'numeric'
        }).format(endDate);
        return `${startFmt} – ${endFmt}`;
    }

    function resolveRowDateKey(row, timeZone) {
        if (!row || typeof row !== 'object') {
            return { ok: false, reason: 'Row is not an object' };
        }
        const timestampCandidate = row.timestamp ?? row.recorded_at ?? row.created_at;
        if (timestampCandidate !== undefined && timestampCandidate !== null && String(timestampCandidate).trim() !== '') {
            const parsed = new Date(timestampCandidate);
            if (Number.isNaN(parsed.getTime())) {
                return { ok: false, reason: `Malformed timestamp: ${timestampCandidate}` };
            }
            return { ok: true, dateKey: getDateKeyInTimeZone(parsed, timeZone), source: 'timestamp' };
        }

        const dateCandidate = row.date ?? row.day;
        if (typeof dateCandidate === 'string' && dateCandidate.trim()) {
            const trimmed = dateCandidate.trim();
            if (parseDateKey(trimmed)) {
                return { ok: true, dateKey: trimmed, source: 'date' };
            }
            if (/[T\s]\d{2}:\d{2}/.test(trimmed)) {
                const parsed = new Date(trimmed);
                if (!Number.isNaN(parsed.getTime())) {
                    return { ok: true, dateKey: getDateKeyInTimeZone(parsed, timeZone), source: 'timestamp' };
                }
            }
            return { ok: false, reason: `Malformed date: ${dateCandidate}` };
        }

        return { ok: false, reason: 'Missing date or timestamp' };
    }

    function readMetricValue(row, key) {
        if (row.metrics && typeof row.metrics === 'object' && Object.prototype.hasOwnProperty.call(row.metrics, key)) {
            return row.metrics[key];
        }
        if (Object.prototype.hasOwnProperty.call(row, key)) {
            return row[key];
        }
        return undefined;
    }

    function isRowPartial(row) {
        return row.partial === true || row.is_complete === false || row.complete === false;
    }

    function normalizeMetricsList(metrics) {
        if (!Array.isArray(metrics) || metrics.length === 0) {
            return DEFAULT_METRICS.map(m => ({ ...m }));
        }
        return metrics.map(item => {
            if (typeof item === 'string') {
                return { key: item, label: item };
            }
            return {
                key: String(item.key),
                label: String(item.label || item.key)
            };
        });
    }

    function summariseWindowForMetric(dayRecords, metricKey) {
        let total = 0;
        let observedDays = 0;
        let missingDays = 0;
        let partialDays = 0;
        let invalidDays = 0;
        const missingDates = [];
        const partialDates = [];
        const invalidDates = [];

        for (const day of dayRecords) {
            if (day.status === 'missing') {
                missingDays += 1;
                missingDates.push(day.dateKey);
                continue;
            }
            if (day.status === 'partial') {
                partialDays += 1;
                partialDates.push(day.dateKey);
                continue;
            }
            const metricState = day.metricStates[metricKey];
            if (!metricState || metricState.status === 'missing') {
                missingDays += 1;
                missingDates.push(day.dateKey);
                continue;
            }
            if (metricState.status === 'invalid') {
                invalidDays += 1;
                invalidDates.push(day.dateKey);
                continue;
            }
            total += metricState.value;
            observedDays += 1;
        }

        const windowLength = dayRecords.length;
        const isComplete = observedDays === windowLength && missingDays === 0 && partialDays === 0 && invalidDays === 0;
        return {
            total: observedDays > 0 ? total : null,
            averagePerObservedDay: observedDays > 0 ? total / observedDays : null,
            averagePerWindowDay: observedDays > 0 ? total / windowLength : null,
            observedDays,
            expectedDays: windowLength,
            missingDays,
            partialDays,
            invalidDays,
            missingDates,
            partialDates,
            invalidDates,
            isComplete
        };
    }

    function computeTrend(currentSummary, previousSummary) {
        const isCompleteComparison = currentSummary.isComplete && previousSummary.isComplete;

        if (currentSummary.observedDays === 0 || previousSummary.observedDays === 0) {
            const missingSide =
                currentSummary.observedDays === 0 && previousSummary.observedDays === 0
                    ? 'both windows'
                    : currentSummary.observedDays === 0
                        ? 'the current window'
                        : 'the previous window';
            return {
                absoluteDelta: null,
                percentChange: null,
                dailyAverageDelta: null,
                dailyAveragePercentChange: null,
                direction: 'unavailable',
                status: 'insufficient_data',
                isCompleteComparison: false,
                note: `No complete days recorded in ${missingSide}.`
            };
        }

        const absoluteDelta = currentSummary.total - previousSummary.total;
        const dailyAverageDelta = currentSummary.averagePerObservedDay - previousSummary.averagePerObservedDay;

        if (previousSummary.total === 0) {
            const direction = currentSummary.total > 0 ? 'up' : 'flat';
            const coverageNote = isCompleteComparison
                ? ''
                : ` Coverage is partial (${currentSummary.observedDays}/${currentSummary.expectedDays} current, ${previousSummary.observedDays}/${previousSummary.expectedDays} previous).`;
            return {
                absoluteDelta,
                percentChange: null,
                dailyAverageDelta,
                dailyAveragePercentChange: null,
                direction,
                status: 'zero_baseline',
                isCompleteComparison,
                note: (
                    currentSummary.total === 0
                        ? 'Both windows recorded 0; percentage change is undefined.'
                        : 'Previous window baseline is 0; percentage change is undefined.'
                ) + coverageNote
            };
        }

        const percentChange = (absoluteDelta / previousSummary.total) * 100;
        const dailyAveragePercentChange = (dailyAverageDelta / previousSummary.averagePerObservedDay) * 100;
        const direction = absoluteDelta > 0 ? 'up' : absoluteDelta < 0 ? 'down' : 'flat';

        if (!isCompleteComparison) {
            return {
                absoluteDelta,
                percentChange,
                dailyAverageDelta,
                dailyAveragePercentChange,
                direction,
                status: 'partial_window',
                isCompleteComparison: false,
                note: `Partial window comparison (${currentSummary.observedDays}/${currentSummary.expectedDays} current days vs ${previousSummary.observedDays}/${previousSummary.expectedDays} previous days).`
            };
        }

        return {
            absoluteDelta,
            percentChange,
            dailyAverageDelta,
            dailyAveragePercentChange,
            direction,
            status: 'complete',
            isCompleteComparison: true,
            note: 'Both seven-day windows are complete.'
        };
    }

    function compareActivityWindows(records, options = {}) {
        const timeZone = assertValidTimeZone(options.timeZone || DEFAULT_TIME_ZONE);
        const windowDays = options.windowDays === undefined ? DEFAULT_WINDOW_DAYS : options.windowDays;
        if (!Number.isInteger(windowDays) || windowDays < 1) {
            throw new RangeError(`windowDays must be a positive integer, received ${windowDays}`);
        }

        const nowInstant = options.now !== undefined ? new Date(options.now) : new Date();
        if (Number.isNaN(nowInstant.getTime())) {
            throw new RangeError(`Invalid reference timestamp: ${options.now}`);
        }

        const metrics = normalizeMetricsList(options.metrics);
        const todayDateKey = getDateKeyInTimeZone(nowInstant, timeZone);
        const lastCompleteDateKey = addCalendarDays(todayDateKey, -1);

        const currentEnd = lastCompleteDateKey;
        const currentStart = addCalendarDays(currentEnd, -(windowDays - 1));
        const previousEnd = addCalendarDays(currentStart, -1);
        const previousStart = addCalendarDays(previousEnd, -(windowDays - 1));

        const currentDateKeys = Array.from({ length: windowDays }, (_, idx) => addCalendarDays(currentStart, idx));
        const previousDateKeys = Array.from({ length: windowDays }, (_, idx) => addCalendarDays(previousStart, idx));
        const inWindowSet = new Set([...previousDateKeys, ...currentDateKeys]);

        const buckets = new Map();
        const excluded = {
            partialToday: [],
            futureOrOutOfRange: [],
            explicitlyPartialInWindow: [],
            invalidRows: []
        };

        const inputRows = Array.isArray(records) ? records : [];
        for (let index = 0; index < inputRows.length; index += 1) {
            const row = inputRows[index];
            const resolved = resolveRowDateKey(row, timeZone);
            if (!resolved.ok) {
                excluded.invalidRows.push({ index, reason: resolved.reason, row });
                continue;
            }

            const dateKey = resolved.dateKey;
            if (dateKey === todayDateKey) {
                excluded.partialToday.push({ dateKey, row });
                continue;
            }
            if (dateKey > todayDateKey || !inWindowSet.has(dateKey)) {
                excluded.futureOrOutOfRange.push({ dateKey, row });
                continue;
            }

            if (!buckets.has(dateKey)) {
                buckets.set(dateKey, {
                    dateKey,
                    hasPartialRow: false,
                    rows: []
                });
            }
            const bucket = buckets.get(dateKey);
            bucket.rows.push(row);
            if (isRowPartial(row)) {
                bucket.hasPartialRow = true;
                excluded.explicitlyPartialInWindow.push({ dateKey, row });
            }
        }

        function buildDayRecord(dateKey, windowName) {
            const bucket = buckets.get(dateKey);
            if (!bucket) {
                return {
                    dateKey,
                    window: windowName,
                    status: 'missing',
                    rowCount: 0,
                    metricStates: Object.create(null)
                };
            }
            if (bucket.hasPartialRow) {
                return {
                    dateKey,
                    window: windowName,
                    status: 'partial',
                    rowCount: bucket.rows.length,
                    metricStates: Object.create(null)
                };
            }

            const metricStates = Object.create(null);
            for (const metric of metrics) {
                let sum = 0;
                let hasValid = false;
                let hasInvalid = false;

                for (const row of bucket.rows) {
                    const raw = readMetricValue(row, metric.key);
                    if (raw === undefined || raw === null || raw === '') {
                        continue;
                    }
                    const num = typeof raw === 'number' ? raw : Number(raw);
                    if (!Number.isFinite(num) || num < 0) {
                        hasInvalid = true;
                        break;
                    }
                    sum += num;
                    hasValid = true;
                }

                if (hasInvalid) {
                    metricStates[metric.key] = { status: 'invalid', value: null };
                } else if (!hasValid) {
                    metricStates[metric.key] = { status: 'missing', value: null };
                } else {
                    metricStates[metric.key] = { status: 'observed', value: sum };
                }
            }

            return {
                dateKey,
                window: windowName,
                status: 'observed',
                rowCount: bucket.rows.length,
                metricStates
            };
        }

        const previousDayRecords = previousDateKeys.map(key => buildDayRecord(key, 'previous'));
        const currentDayRecords = currentDateKeys.map(key => buildDayRecord(key, 'current'));

        const metricResults = metrics.map(metric => {
            const currentSummary = summariseWindowForMetric(currentDayRecords, metric.key);
            const previousSummary = summariseWindowForMetric(previousDayRecords, metric.key);
            const trend = computeTrend(currentSummary, previousSummary);
            return {
                key: metric.key,
                label: metric.label,
                current: currentSummary,
                previous: previousSummary,
                absoluteDelta: trend.absoluteDelta,
                percentChange: trend.percentChange,
                dailyAverageDelta: trend.dailyAverageDelta,
                dailyAveragePercentChange: trend.dailyAveragePercentChange,
                direction: trend.direction,
                status: trend.status,
                isCompleteComparison: trend.isCompleteComparison,
                note: trend.note
            };
        });

        const warnings = [];
        const missingCurrentDates = currentDayRecords.filter(d => d.status === 'missing').map(d => d.dateKey);
        const missingPreviousDates = previousDayRecords.filter(d => d.status === 'missing').map(d => d.dateKey);
        if (missingCurrentDates.length || missingPreviousDates.length) {
            warnings.push(
                `Missing daily aggregates (${missingCurrentDates.length} in current window, ${missingPreviousDates.length} in previous window). Missing dates are not fabricated as zero.`
            );
        }
        if (excluded.partialToday.length > 0) {
            warnings.push(
                `Excluded ${excluded.partialToday.length} in-progress record(s) for ${todayDateKey} (${timeZone}) so only complete days are compared.`
            );
        }
        if (excluded.explicitlyPartialInWindow.length > 0) {
            const partialDaysList = [...new Set(excluded.explicitlyPartialInWindow.map(item => item.dateKey))];
            warnings.push(
                `Excluded ${partialDaysList.length} partial-marked day(s) inside the window (${partialDaysList.join(', ')}).`
            );
        }
        if (excluded.invalidRows.length > 0) {
            warnings.push(
                `Ignored ${excluded.invalidRows.length} malformed record(s) with invalid dates or timestamps.`
            );
        }
        if (metricResults.some(m => m.status === 'zero_baseline')) {
            warnings.push(
                'One or more metrics have a zero baseline in the previous window; percentage change is shown as undefined.'
            );
        }

        return {
            timeZone,
            windowDays,
            referenceNowIso: nowInstant.toISOString(),
            todayDateKey,
            lastCompleteDateKey,
            windows: {
                current: {
                    startDateKey: currentStart,
                    endDateKey: currentEnd,
                    label: formatDateRangeLabel(currentStart, currentEnd),
                    dateKeys: currentDateKeys,
                    dayRecords: currentDayRecords
                },
                previous: {
                    startDateKey: previousStart,
                    endDateKey: previousEnd,
                    label: formatDateRangeLabel(previousStart, previousEnd),
                    dateKeys: previousDateKeys,
                    dayRecords: previousDayRecords
                }
            },
            excluded,
            metrics: metricResults,
            warnings
        };
    }

    function formatInteger(value) {
        if (value === null || value === undefined || !Number.isFinite(value)) return '—';
        return Math.round(value).toLocaleString('en-GB');
    }

    function formatDailyAverage(value) {
        if (value === null || value === undefined || !Number.isFinite(value)) return '—';
        return `${value.toLocaleString('en-GB', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}/day`;
    }

    function formatSignedDelta(value) {
        if (value === null || value === undefined || !Number.isFinite(value)) return '—';
        if (value === 0) return '0';
        const sign = value > 0 ? '+' : '-';
        return `${sign}${Math.abs(Math.round(value)).toLocaleString('en-GB')}`;
    }

    function formatPercentChange(value) {
        if (value === null || value === undefined || !Number.isFinite(value)) return '—';
        if (value === 0) return '0.0%';
        const sign = value > 0 ? '+' : '-';
        return `${sign}${Math.abs(value).toFixed(1)}%`;
    }

    function statusBadgeMeta(metric) {
        if (metric.status === 'insufficient_data') {
            return { text: 'Insufficient data', tone: 'muted' };
        }
        if (metric.status === 'zero_baseline') {
            return metric.isCompleteComparison
                ? { text: 'Zero baseline', tone: 'warn' }
                : { text: 'Zero baseline · Partial', tone: 'warn' };
        }
        if (metric.status === 'partial_window') {
            return {
                text: `Partial (${metric.current.observedDays}/${metric.current.expectedDays} vs ${metric.previous.observedDays}/${metric.previous.expectedDays})`,
                tone: 'warn'
            };
        }
        return { text: `${metric.current.observedDays}/${metric.current.expectedDays} days`, tone: 'ok' };
    }

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function renderActivityComparison(container, result, options = {}) {
        if (!container) throw new Error('Target container element is required');
        if (!result || !result.windows || !Array.isArray(result.metrics)) {
            throw new Error('Valid comparison result is required');
        }

        const headingText = options.title || '7-day Activity Comparison';
        const showDailyBreakdown = options.showDailyBreakdown !== false;

        const rootEl = el('section', 'sw-aa');
        rootEl.setAttribute('aria-label', headingText);

        // Header bar
        const header = el('div', 'sw-aa__header');
        const titleWrap = el('div', 'sw-aa__title-wrap');
        const title = el('h2', 'sw-aa__title', headingText);
        const subtitle = el(
            'p',
            'sw-aa__subtitle',
            `Current: ${result.windows.current.label} · Previous: ${result.windows.previous.label}`
        );
        titleWrap.append(title, subtitle);

        const metaWrap = el('div', 'sw-aa__meta');
        metaWrap.append(
            el('span', 'sw-aa__pill', `Time zone: ${result.timeZone}`),
            el('span', 'sw-aa__pill', `Latest complete day: ${formatShortDateLabel(result.lastCompleteDateKey)}`)
        );
        header.append(titleWrap, metaWrap);
        rootEl.append(header);

        // Warnings / diagnostics banner
        if (result.warnings.length > 0) {
            const notice = el('div', 'sw-aa__notice');
            notice.setAttribute('role', 'status');
            notice.setAttribute('aria-live', 'polite');
            const noticeTitle = el('p', 'sw-aa__notice-title', 'Data completeness notes');
            const noticeList = el('ul', 'sw-aa__notice-list');
            for (const msg of result.warnings) {
                noticeList.append(el('li', '', msg));
            }
            notice.append(noticeTitle, noticeList);
            rootEl.append(notice);
        }

        // Compact accessible comparison table
        const tableWrap = el('div', 'sw-aa__table-wrap');
        tableWrap.setAttribute('tabindex', '0');
        tableWrap.setAttribute('role', 'region');
        tableWrap.setAttribute('aria-label', 'Seven-day activity comparison table');

        const table = el('table', 'sw-aa__table');
        const caption = el(
            'caption',
            'sw-aa__caption',
            `Comparison of complete seven-day activity windows in ${result.timeZone}: ${result.windows.current.label} versus ${result.windows.previous.label}.`
        );
        table.append(caption);

        const thead = el('thead');
        const headRow = el('tr');
        for (const colLabel of ['Metric', 'Current 7 days', 'Previous 7 days', 'Trend', 'Coverage']) {
            const th = el('th', 'sw-aa__th', colLabel);
            th.setAttribute('scope', 'col');
            headRow.append(th);
        }
        thead.append(headRow);
        table.append(thead);

        const tbody = el('tbody');
        for (const metric of result.metrics) {
            const tr = el('tr', 'sw-aa__row');

            const metricCell = el('th', 'sw-aa__metric-cell');
            metricCell.setAttribute('scope', 'row');
            metricCell.append(el('span', 'sw-aa__metric-name', metric.label));
            if (metric.status !== 'complete') {
                metricCell.append(el('span', 'sw-aa__metric-note', metric.note));
            }

            const currentCell = el('td', 'sw-aa__num-cell');
            currentCell.append(
                el('span', 'sw-aa__primary-num', formatInteger(metric.current.total)),
                el('span', 'sw-aa__sub-num', metric.current.observedDays > 0
                    ? `${formatDailyAverage(metric.current.averagePerObservedDay)} (${metric.current.observedDays}/${metric.current.expectedDays}d)`
                    : 'No complete days')
            );

            const previousCell = el('td', 'sw-aa__num-cell');
            previousCell.append(
                el('span', 'sw-aa__primary-num', formatInteger(metric.previous.total)),
                el('span', 'sw-aa__sub-num', metric.previous.observedDays > 0
                    ? `${formatDailyAverage(metric.previous.averagePerObservedDay)} (${metric.previous.observedDays}/${metric.previous.expectedDays}d)`
                    : 'No complete days')
            );

            const trendCell = el('td', 'sw-aa__trend-cell');
            const trendTone =
                metric.direction === 'up'
                    ? 'sw-aa__trend--up'
                    : metric.direction === 'down'
                        ? 'sw-aa__trend--down'
                        : 'sw-aa__trend--flat';
            const arrow = metric.direction === 'up' ? '▲ ' : metric.direction === 'down' ? '▼ ' : '';

            if (metric.status === 'insufficient_data') {
                trendCell.append(
                    el('span', 'sw-aa__trend sw-aa__trend--flat', '—'),
                    el('span', 'sw-aa__sub-num', 'Insufficient data')
                );
            } else if (metric.status === 'zero_baseline') {
                trendCell.append(
                    el('span', `sw-aa__trend ${trendTone}`, `${arrow}${formatSignedDelta(metric.absoluteDelta)}`),
                    el('span', 'sw-aa__sub-num', metric.current.total === 0 ? '0 baseline (flat)' : 'Undefined % (0 baseline)')
                );
            } else {
                const pctText = `${arrow}${formatPercentChange(metric.percentChange)}`;
                trendCell.append(
                    el('span', `sw-aa__trend ${trendTone}`, pctText),
                    el('span', 'sw-aa__sub-num', metric.status === 'partial_window'
                        ? `${formatSignedDelta(metric.absoluteDelta)} raw · ${formatPercentChange(metric.dailyAveragePercentChange)}/day`
                        : `${formatSignedDelta(metric.absoluteDelta)} total`)
                );
            }

            const statusCell = el('td', 'sw-aa__status-cell');
            const badge = statusBadgeMeta(metric);
            statusCell.append(el('span', `sw-aa__badge sw-aa__badge--${badge.tone}`, badge.text));

            tr.append(metricCell, currentCell, previousCell, trendCell, statusCell);
            tbody.append(tr);
        }
        table.append(tbody);
        tableWrap.append(table);
        rootEl.append(tableWrap);

        // Optional collapsible daily breakdown (14 days + excluded partial today)
        if (showDailyBreakdown) {
            const details = el('details', 'sw-aa__details');
            if (options.expandDailyBreakdown) details.open = true;
            const summary = el(
                'summary',
                'sw-aa__summary',
                `Daily breakdown (${result.windowDays * 2} calendar days in ${result.timeZone})`
            );
            details.append(summary);

            const dailyWrap = el('div', 'sw-aa__table-wrap sw-aa__daily-wrap');
            dailyWrap.setAttribute('tabindex', '0');
            dailyWrap.setAttribute('role', 'region');
            dailyWrap.setAttribute('aria-label', 'Daily activity breakdown table');

            const dailyTable = el('table', 'sw-aa__table sw-aa__table--compact');
            const dailyHead = el('thead');
            const dailyHeadRow = el('tr');
            for (const col of ['Date', 'Window', 'Status', ...result.metrics.map(m => m.label)]) {
                const th = el('th', 'sw-aa__th', col);
                th.setAttribute('scope', 'col');
                dailyHeadRow.append(th);
            }
            dailyHead.append(dailyHeadRow);
            dailyTable.append(dailyHead);

            const dailyBody = el('tbody');
            const allDays = [
                ...result.windows.current.dayRecords.slice().reverse(),
                ...result.windows.previous.dayRecords.slice().reverse()
            ];
            for (const day of allDays) {
                const tr = el('tr', 'sw-aa__row');
                const dateTh = el('th', 'sw-aa__date-cell', day.dateKey);
                dateTh.setAttribute('scope', 'row');
                const winTd = el('td', 'sw-aa__text-cell', day.window === 'current' ? 'Current 7d' : 'Previous 7d');
                const stText = day.status === 'observed' ? 'Complete' : day.status === 'partial' ? 'Partial (excluded)' : 'Missing';
                const stTone = day.status === 'observed' ? 'ok' : 'warn';
                const stTd = el('td', 'sw-aa__status-cell');
                stTd.append(el('span', `sw-aa__badge sw-aa__badge--${stTone}`, stText));

                tr.append(dateTh, winTd, stTd);
                for (const metric of result.metrics) {
                    const state = day.metricStates[metric.key];
                    const valText = state && state.status === 'observed' ? formatInteger(state.value) : '—';
                    tr.append(el('td', 'sw-aa__num-cell', valText));
                }
                dailyBody.append(tr);
            }
            dailyTable.append(dailyBody);
            dailyWrap.append(dailyTable);
            details.append(dailyWrap);
            rootEl.append(details);
        }

        container.replaceChildren(rootEl);
        return rootEl;
    }

    function createAdminActivityPanel(container, initialConfig = {}) {
        let state = {
            records: initialConfig.records || [],
            now: initialConfig.now,
            timeZone: initialConfig.timeZone || DEFAULT_TIME_ZONE,
            windowDays: initialConfig.windowDays || DEFAULT_WINDOW_DAYS,
            metrics: initialConfig.metrics || DEFAULT_METRICS,
            title: initialConfig.title,
            showDailyBreakdown: initialConfig.showDailyBreakdown,
            expandDailyBreakdown: initialConfig.expandDailyBreakdown
        };
        let lastResult = null;

        function update(nextConfig = {}) {
            state = { ...state, ...nextConfig };
            lastResult = compareActivityWindows(state.records, {
                now: state.now,
                timeZone: state.timeZone,
                windowDays: state.windowDays,
                metrics: state.metrics
            });
            renderActivityComparison(container, lastResult, {
                title: state.title,
                showDailyBreakdown: state.showDailyBreakdown,
                expandDailyBreakdown: state.expandDailyBreakdown
            });
            return lastResult;
        }

        update();

        return {
            update,
            getResult: () => lastResult,
            destroy: () => container.replaceChildren()
        };
    }

    return {
        DEFAULT_TIME_ZONE,
        DEFAULT_WINDOW_DAYS,
        DEFAULT_METRICS,
        getDateKeyInTimeZone,
        addCalendarDays,
        compareActivityWindows,
        renderActivityComparison,
        createAdminActivityPanel,
        formatInteger,
        formatDailyAverage,
        formatSignedDelta,
        formatPercentChange
    };
}));
