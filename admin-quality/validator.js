(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.SethiWayAdminQualityValidator = factory();
    }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    const DEFAULT_THRESHOLDS = Object.freeze({
        defaultStaleMinutes: 60,
        dailyStaleMinutes: 1440,
        healthStaleMinutes: 15,
        clockSkewMinutes: 5,
        metricStaleMinutes: Object.freeze({
            overview_members: 60,
            daily_activity: 1440,
            top_tickers: 60,
            stock_loads: 30,
            service_health: 15
        })
    });

    const METRIC_LABELS = Object.freeze({
        overview_members: 'Overview & Members',
        daily_activity: 'Daily Activity Aggregates',
        top_tickers: 'Most Searched Tickers',
        stock_loads: 'SethiStock Load Performance',
        service_health: 'Service Health'
    });

    const NON_COUNT_ROW_KEYS = new Set([
        'date',
        'day',
        'metric',
        'label',
        'ticker',
        'symbol',
        'name',
        'status',
        'note',
        'updated_at',
        'captured_at',
        'snapshot_at',
        'timestamp',
        'created_at'
    ]);

    const DATE_ONLY_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
    const ISO_DATETIME_RE = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?(Z|([+-])(\d{2}):(\d{2}))?$/i;

    function isLeapYear(year) {
        return (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0;
    }

    function daysInMonth(year, month) {
        if (month === 2) return isLeapYear(year) ? 29 : 28;
        if (month === 4 || month === 6 || month === 9 || month === 11) return 30;
        return 31;
    }

    function parseIsoTimestamp(value, options) {
        const opts = options || {};
        const allowDateOnly = Boolean(opts.allowDateOnly);
        const allowEpochMs = Boolean(opts.allowEpochMs);

        if (value === null || value === undefined) {
            return { valid: false, ms: null, hasTime: false, hasZone: false, dateKey: null, reason: 'missing_timestamp' };
        }

        if (typeof value === 'number') {
            if (!allowEpochMs || !Number.isFinite(value)) {
                return { valid: false, ms: null, hasTime: false, hasZone: false, dateKey: null, reason: 'invalid_type' };
            }
            // Reasonable epoch ms range: 2000-01-01 to 2100-01-01
            if (value < 946684800000 || value > 4102444800000) {
                return { valid: false, ms: null, hasTime: false, hasZone: false, dateKey: null, reason: 'out_of_range_epoch' };
            }
            return { valid: true, ms: Math.trunc(value), hasTime: true, hasZone: true, dateKey: toLondonDateKey(value), reason: null };
        }

        if (typeof value !== 'string') {
            return { valid: false, ms: null, hasTime: false, hasZone: false, dateKey: null, reason: 'invalid_type' };
        }

        const trimmed = value.trim();
        if (!trimmed) {
            return { valid: false, ms: null, hasTime: false, hasZone: false, dateKey: null, reason: 'empty_timestamp' };
        }

        const dateOnlyMatch = DATE_ONLY_RE.exec(trimmed);
        if (dateOnlyMatch) {
            const year = Number(dateOnlyMatch[1]);
            const month = Number(dateOnlyMatch[2]);
            const day = Number(dateOnlyMatch[3]);
            if (month < 1 || month > 12 || day < 1 || day > daysInMonth(year, month)) {
                return { valid: false, ms: null, hasTime: false, hasZone: false, dateKey: null, reason: 'impossible_calendar_date' };
            }
            if (!allowDateOnly) {
                return { valid: false, ms: null, hasTime: false, hasZone: false, dateKey: trimmed, reason: 'missing_time_and_timezone' };
            }
            const ms = Date.UTC(year, month - 1, day, 0, 0, 0, 0);
            return { valid: true, ms, hasTime: false, hasZone: false, dateKey: trimmed, reason: null };
        }

        const dtMatch = ISO_DATETIME_RE.exec(trimmed);
        if (!dtMatch) {
            return { valid: false, ms: null, hasTime: false, hasZone: false, dateKey: null, reason: 'malformed_format' };
        }

        const year = Number(dtMatch[1]);
        const month = Number(dtMatch[2]);
        const day = Number(dtMatch[3]);
        const hour = Number(dtMatch[4]);
        const minute = Number(dtMatch[5]);
        const second = Number(dtMatch[6]);
        const fracRaw = dtMatch[7] || '';
        const zoneToken = dtMatch[8] || '';

        if (month < 1 || month > 12 || day < 1 || day > daysInMonth(year, month)) {
            return { valid: false, ms: null, hasTime: true, hasZone: Boolean(zoneToken), dateKey: null, reason: 'impossible_calendar_date' };
        }
        if (hour > 23 || minute > 59 || second > 59) {
            return { valid: false, ms: null, hasTime: true, hasZone: Boolean(zoneToken), dateKey: null, reason: 'invalid_time_component' };
        }
        if (!zoneToken) {
            return { valid: false, ms: null, hasTime: true, hasZone: false, dateKey: null, reason: 'missing_timezone' };
        }

        let offsetMs = 0;
        if (zoneToken.toUpperCase() !== 'Z') {
            const sign = dtMatch[9] === '-' ? -1 : 1;
            const offsetHours = Number(dtMatch[10]);
            const offsetMinutes = Number(dtMatch[11]);
            if (offsetHours > 23 || offsetMinutes > 59) {
                return { valid: false, ms: null, hasTime: true, hasZone: true, dateKey: null, reason: 'invalid_timezone_offset' };
            }
            offsetMs = sign * ((offsetHours * 60) + offsetMinutes) * 60000;
        }

        const millis = fracRaw ? Number(fracRaw.slice(0, 3).padEnd(3, '0')) : 0;
        const utcMs = Date.UTC(year, month - 1, day, hour, minute, second, millis) - offsetMs;
        return {
            valid: true,
            ms: utcMs,
            hasTime: true,
            hasZone: true,
            dateKey: toLondonDateKey(utcMs),
            reason: null
        };
    }

    function toLondonDateKey(ms) {
        if (!Number.isFinite(ms)) return null;
        return new Intl.DateTimeFormat('en-CA', {
            timeZone: 'Europe/London',
            year: 'numeric',
            month: '2-digit',
            day: '2-digit'
        }).format(new Date(ms));
    }

    function formatLondonDateTime(ms) {
        if (!Number.isFinite(ms)) return 'Unknown';
        return new Intl.DateTimeFormat('en-GB', {
            timeZone: 'Europe/London',
            day: '2-digit',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
            hour12: false
        }).format(new Date(ms)) + ' UK';
    }

    function formatAgeMinutes(ageMinutes) {
        if (!Number.isFinite(ageMinutes)) return 'Unknown age';
        if (ageMinutes < 1) return 'Just now';
        if (ageMinutes < 60) return Math.round(ageMinutes) + 'm old';
        const totalMinutes = Math.round(ageMinutes);
        const hours = Math.floor(totalMinutes / 60);
        const mins = totalMinutes % 60;
        if (hours >= 48) {
            const days = Math.floor(hours / 24);
            const remHours = hours % 24;
            return remHours ? days + 'd ' + remHours + 'h old' : days + 'd old';
        }
        return mins ? hours + 'h ' + mins + 'm old' : hours + 'h old';
    }

    function inspectCountValue(value) {
        if (value === null) {
            return { valid: false, isZero: false, value: null, reason: 'missing_null' };
        }
        if (value === undefined) {
            return { valid: false, isZero: false, value: null, reason: 'missing_undefined' };
        }
        if (typeof value === 'string') {
            if (value.trim() === '') {
                return { valid: false, isZero: false, value: null, reason: 'missing_blank' };
            }
            return { valid: false, isZero: false, value: null, reason: 'non_numeric' };
        }
        if (typeof value !== 'number') {
            return { valid: false, isZero: false, value: null, reason: 'non_numeric' };
        }
        if (!Number.isFinite(value)) {
            return { valid: false, isZero: false, value: null, reason: 'non_finite' };
        }
        if (value < 0) {
            return { valid: false, isZero: false, value: null, reason: 'negative_count' };
        }
        if (!Number.isInteger(value)) {
            return { valid: false, isZero: false, value: null, reason: 'non_integer' };
        }
        return { valid: true, isZero: value === 0, value, reason: null };
    }

    function describeCountReason(reason) {
        switch (reason) {
            case 'missing_null': return 'null (missing, not zero)';
            case 'missing_undefined': return 'undefined (missing)';
            case 'missing_blank': return 'blank string (missing)';
            case 'non_numeric': return 'non-numeric value';
            case 'non_finite': return 'non-finite number';
            case 'negative_count': return 'negative count';
            case 'non_integer': return 'non-integer count';
            default: return 'invalid count';
        }
    }

    function describeTimestampReason(reason) {
        switch (reason) {
            case 'missing_timestamp': return 'missing timestamp';
            case 'empty_timestamp': return 'blank timestamp';
            case 'invalid_type': return 'invalid timestamp type';
            case 'out_of_range_epoch': return 'out-of-range epoch timestamp';
            case 'impossible_calendar_date': return 'impossible calendar date';
            case 'invalid_time_component': return 'invalid time component';
            case 'missing_timezone': return 'missing timezone offset';
            case 'missing_time_and_timezone': return 'date-only value where full timestamp expected';
            case 'invalid_timezone_offset': return 'invalid timezone offset';
            case 'malformed_format': return 'unparseable timestamp format';
            case 'future_timestamp': return 'timestamp is ahead of reference clock';
            default: return 'malformed timestamp';
        }
    }

    function formatRawPreview(value) {
        if (value === undefined) return 'undefined';
        if (value === null) return 'null';
        if (typeof value === 'number' && !Number.isFinite(value)) return String(value);
        if (typeof value === 'string') return JSON.stringify(value);
        try {
            return JSON.stringify(value);
        } catch (_err) {
            return String(value);
        }
    }

    function resolveThresholds(options) {
        const custom = (options && options.thresholds) || {};
        const customPerMetric = custom.metricStaleMinutes || {};
        return {
            defaultStaleMinutes: Number.isFinite(custom.defaultStaleMinutes) && custom.defaultStaleMinutes > 0
                ? custom.defaultStaleMinutes
                : DEFAULT_THRESHOLDS.defaultStaleMinutes,
            dailyStaleMinutes: Number.isFinite(custom.dailyStaleMinutes) && custom.dailyStaleMinutes > 0
                ? custom.dailyStaleMinutes
                : DEFAULT_THRESHOLDS.dailyStaleMinutes,
            healthStaleMinutes: Number.isFinite(custom.healthStaleMinutes) && custom.healthStaleMinutes > 0
                ? custom.healthStaleMinutes
                : DEFAULT_THRESHOLDS.healthStaleMinutes,
            clockSkewMinutes: Number.isFinite(custom.clockSkewMinutes) && custom.clockSkewMinutes >= 0
                ? custom.clockSkewMinutes
                : DEFAULT_THRESHOLDS.clockSkewMinutes,
            metricStaleMinutes: Object.assign({}, DEFAULT_THRESHOLDS.metricStaleMinutes, customPerMetric)
        };
    }

    function normalizeMetricsList(payload) {
        const entries = [];
        const seenKeys = new Set();

        if (payload.metrics && typeof payload.metrics === 'object' && !Array.isArray(payload.metrics)) {
            Object.keys(payload.metrics).forEach(function (key) {
                const rawMetric = payload.metrics[key];
                if (rawMetric && typeof rawMetric === 'object') {
                    seenKeys.add(key);
                    entries.push({ key, data: rawMetric });
                }
            });
        } else if (Array.isArray(payload.metrics)) {
            payload.metrics.forEach(function (item, index) {
                if (item && typeof item === 'object') {
                    const key = typeof item.key === 'string' && item.key.trim() ? item.key.trim() : 'metric_' + index;
                    seenKeys.add(key);
                    entries.push({ key, data: item });
                }
            });
        }

        if (Array.isArray(payload.daily_aggregates) && !seenKeys.has('daily_activity')) {
            entries.push({
                key: 'daily_activity',
                data: {
                    label: METRIC_LABELS.daily_activity,
                    captured_at: payload.generated_at !== undefined ? payload.generated_at : payload.captured_at,
                    daily_aggregates: payload.daily_aggregates
                }
            });
            seenKeys.add('daily_activity');
        }

        if (Array.isArray(payload.top_tickers) && !seenKeys.has('top_tickers')) {
            entries.push({
                key: 'top_tickers',
                data: {
                    label: METRIC_LABELS.top_tickers,
                    captured_at: payload.generated_at !== undefined ? payload.generated_at : payload.captured_at,
                    rows: payload.top_tickers
                }
            });
            seenKeys.add('top_tickers');
        }

        return entries;
    }

    function buildPerMetricWarning(metricLabel, issueCounts, issues) {
        if (issueCounts.total === 0) {
            return 'No data-quality warnings detected for ' + metricLabel + '.';
        }
        const parts = [];
        if (issueCounts.duplicateDaily > 0) {
            const conflicting = issues.filter(function (i) {
                return i.category === 'duplicate_daily' && i.code === 'conflicting_duplicate_daily';
            }).length;
            parts.push(
                issueCounts.duplicateDaily + ' duplicate daily aggregate' + (issueCounts.duplicateDaily === 1 ? '' : 's') +
                (conflicting > 0 ? ' (' + conflicting + ' conflicting)' : '')
            );
        }
        if (issueCounts.malformedTimestamps > 0) {
            parts.push(
                issueCounts.malformedTimestamps + ' malformed timestamp' + (issueCounts.malformedTimestamps === 1 ? '' : 's')
            );
        }
        if (issueCounts.missingCounts > 0) {
            parts.push(
                issueCounts.missingCounts + ' missing or invalid count' + (issueCounts.missingCounts === 1 ? '' : 's')
            );
        }
        if (issueCounts.staleSnapshots > 0) {
            const staleDetail = issues.find(function (i) { return i.category === 'stale_snapshot'; });
            if (staleDetail && staleDetail.code === 'stale_snapshot' && staleDetail.details && staleDetail.details.ageLabel) {
                parts.push('stale snapshot (' + staleDetail.details.ageLabel + ' vs ' + staleDetail.details.maxAgeMinutes + 'm limit)');
            } else {
                parts.push('unverified snapshot freshness');
            }
        }
        return parts.join('; ') + '.';
    }

    function buildRecoveryAction(metricKey, metricLabel, issues) {
        if (!issues.length) {
            return {
                id: 'none',
                priorityCategory: 'none',
                label: 'Inspect metric snapshot',
                summary: 'All checks passed. View raw read-only snapshot details if needed.',
                steps: [
                    'No corrective action is needed; keep monitoring on the regular refresh cycle.'
                ],
                affectedLocations: [],
                nonDestructiveNote: 'Inspection is read-only and does not alter source data.'
            };
        }

        const priorityOrder = ['duplicate_daily', 'malformed_timestamp', 'missing_count', 'stale_snapshot'];
        const sorted = issues.slice().sort(function (a, b) {
            const sevRank = (a.severity === 'error' ? 0 : 1) - (b.severity === 'error' ? 0 : 1);
            if (sevRank !== 0) return sevRank;
            return priorityOrder.indexOf(a.category) - priorityOrder.indexOf(b.category);
        });
        const primary = sorted[0];
        const affectedLocations = issues.map(function (item) { return item.location; });

        if (primary.category === 'duplicate_daily') {
            return {
                id: 'reaggregate_daily_window',
                priorityCategory: 'duplicate_daily',
                label: 'Inspect duplicates & re-aggregate',
                summary: 'Keep raw rows intact and trigger an idempotent daily rollup rebuild for the duplicated UK calendar dates.',
                steps: [
                    'Leave the captured payload unchanged so evidence of conflicting totals is preserved.',
                    'Compare the duplicated rows (' + primary.location + ') against the upstream event store in Europe/London time.',
                    'Run an idempotent daily aggregate rebuild for the affected date key only, then re-validate.'
                ],
                affectedLocations,
                nonDestructiveNote: 'Recovery guidance and inspection do not alter source data.'
            };
        }

        if (primary.category === 'malformed_timestamp') {
            return {
                id: 'audit_timestamp_serialisation',
                priorityCategory: 'malformed_timestamp',
                label: 'Inspect malformed timestamps',
                summary: 'Verify upstream ISO-8601 UTC/offset serialisation and device clock bounds without rewriting existing records.',
                steps: [
                    'Review the rejected timestamp values (' + primary.location + ') in the read-only payload inspector.',
                    'Confirm the producer emits strict ISO-8601 date-times with explicit timezone offsets (Z or ±HH:MM) and valid calendar dates.',
                    'Re-export the snapshot from the source service once timestamp formatting or clock drift is corrected.'
                ],
                affectedLocations,
                nonDestructiveNote: 'Recovery guidance and inspection do not alter source data.'
            };
        }

        if (primary.category === 'missing_count') {
            return {
                id: 'audit_missing_counts',
                priorityCategory: 'missing_count',
                label: 'Audit missing counts',
                summary: 'Distinguish missing telemetry from genuine zeros and re-query the upstream counter for affected fields.',
                steps: [
                    'Do not substitute 0 for null, blank or negative values in ' + metricLabel + '.',
                    'Inspect the affected fields (' + primary.location + ') to confirm whether ingestion failed or was truncated.',
                    'Request a fresh aggregate read from the telemetry backend and re-run validation.'
                ],
                affectedLocations,
                nonDestructiveNote: 'Recovery guidance and inspection do not alter source data.'
            };
        }

        return {
            id: 'request_snapshot_refresh',
            priorityCategory: 'stale_snapshot',
            label: 'Request snapshot refresh',
            summary: 'Re-query the source telemetry snapshot for ' + metricLabel + ' while retaining the last timestamped state.',
            steps: [
                'Keep the stale warning visible alongside the last verified capture timestamp.',
                'Check upstream job health and trigger a manual snapshot refresh for ' + metricKey + '.',
                'Re-validate the newly returned snapshot before clearing the staleness warning.'
            ],
            affectedLocations,
            nonDestructiveNote: 'Recovery guidance and inspection do not alter source data.'
        };
    }

    function validateSingleMetric(metricKey, metricData, nowMs, thresholds) {
        const label = (typeof metricData.label === 'string' && metricData.label.trim())
            ? metricData.label.trim()
            : (METRIC_LABELS[metricKey] || metricKey);

        const issues = [];
        let validZeroCount = 0;
        let issueSeq = 0;

        function pushIssue(category, severity, code, message, location, rawValue, details) {
            issueSeq += 1;
            issues.push({
                id: metricKey + ':' + category + ':' + issueSeq,
                category,
                severity,
                metricKey,
                metricLabel: label,
                code,
                message,
                location,
                rawValue: formatRawPreview(rawValue),
                details: details || {}
            });
        }

        // 1. Snapshot freshness & snapshot timestamp validation
        const defaultMaxAge = metricKey === 'daily_activity'
            ? thresholds.dailyStaleMinutes
            : metricKey === 'service_health'
                ? thresholds.healthStaleMinutes
                : (thresholds.metricStaleMinutes[metricKey] || thresholds.defaultStaleMinutes);

        const maxAgeMinutes = Number.isFinite(metricData.max_age_minutes) && metricData.max_age_minutes > 0
            ? metricData.max_age_minutes
            : defaultMaxAge;

        const capturedAtField = metricData.captured_at !== undefined
            ? 'captured_at'
            : metricData.updated_at !== undefined
                ? 'updated_at'
                : metricData.snapshot_at !== undefined
                    ? 'snapshot_at'
                    : 'captured_at';
        const capturedAtRaw = metricData[capturedAtField];
        const parsedSnap = parseIsoTimestamp(capturedAtRaw, { allowDateOnly: false, allowEpochMs: true });

        let ageMinutes = null;
        let isStale = false;
        let freshnessLabel = 'Unverified';
        let snapshotStatus = 'unknown';

        if (!parsedSnap.valid) {
            pushIssue(
                'malformed_timestamp',
                'error',
                'invalid_snapshot_timestamp',
                'Snapshot timestamp is ' + describeTimestampReason(parsedSnap.reason) + '.',
                metricKey + '.' + capturedAtField,
                capturedAtRaw,
                { reason: parsedSnap.reason }
            );
            pushIssue(
                'stale_snapshot',
                'warning',
                'unverified_snapshot_freshness',
                'Snapshot freshness cannot be verified without a valid capture timestamp.',
                metricKey + '.' + capturedAtField,
                capturedAtRaw,
                { maxAgeMinutes }
            );
            freshnessLabel = 'Unverified timestamp';
            snapshotStatus = 'unknown';
        } else {
            const ageMs = nowMs - parsedSnap.ms;
            ageMinutes = ageMs / 60000;
            if (ageMinutes < -thresholds.clockSkewMinutes) {
                const aheadMinutes = Math.round(Math.abs(ageMinutes));
                pushIssue(
                    'malformed_timestamp',
                    'warning',
                    'future_snapshot_timestamp',
                    'Snapshot timestamp is ' + aheadMinutes + 'm ahead of the reference clock.',
                    metricKey + '.' + capturedAtField,
                    capturedAtRaw,
                    { aheadMinutes }
                );
                freshnessLabel = 'Future timestamp (+' + aheadMinutes + 'm)';
                snapshotStatus = 'future';
            } else if (ageMinutes > maxAgeMinutes) {
                isStale = true;
                const ageLabel = formatAgeMinutes(ageMinutes);
                const severity = ageMinutes > maxAgeMinutes * 3 ? 'error' : 'warning';
                pushIssue(
                    'stale_snapshot',
                    severity,
                    'stale_snapshot',
                    'Snapshot is ' + ageLabel + ', exceeding the ' + maxAgeMinutes + 'm limit.',
                    metricKey + '.' + capturedAtField,
                    capturedAtRaw,
                    { ageMinutes: Math.round(ageMinutes), maxAgeMinutes, ageLabel }
                );
                freshnessLabel = 'Stale · ' + ageLabel;
                snapshotStatus = 'stale';
            } else {
                const ageLabel = formatAgeMinutes(ageMinutes);
                freshnessLabel = 'Fresh · ' + ageLabel;
                snapshotStatus = 'fresh';
            }
        }

        // 2. Summary counts validation
        if (metricData.counts && typeof metricData.counts === 'object' && !Array.isArray(metricData.counts)) {
            Object.keys(metricData.counts).forEach(function (countKey) {
                const rawVal = metricData.counts[countKey];
                const inspection = inspectCountValue(rawVal);
                if (!inspection.valid) {
                    pushIssue(
                        'missing_count',
                        'error',
                        inspection.reason,
                        'Count "' + countKey + '" is ' + describeCountReason(inspection.reason) + '.',
                        metricKey + '.counts.' + countKey,
                        rawVal,
                        { field: countKey, reason: inspection.reason }
                    );
                } else if (inspection.isZero) {
                    validZeroCount += 1;
                }
            });
        }

        // 3. Row-level counts & timestamps (e.g. top_tickers rows)
        if (Array.isArray(metricData.rows)) {
            metricData.rows.forEach(function (row, index) {
                if (!row || typeof row !== 'object') return;
                const rowLabel = row.ticker || row.name || ('row ' + index);
                if ('count' in row || !('events' in row)) {
                    const countField = 'count' in row ? 'count' : ('value' in row ? 'value' : null);
                    if (countField) {
                        const inspection = inspectCountValue(row[countField]);
                        if (!inspection.valid) {
                            pushIssue(
                                'missing_count',
                                'error',
                                inspection.reason,
                                'Row "' + rowLabel + '" has ' + describeCountReason(inspection.reason) + '.',
                                metricKey + '.rows[' + index + '].' + countField,
                                row[countField],
                                { rowLabel, reason: inspection.reason }
                            );
                        } else if (inspection.isZero) {
                            validZeroCount += 1;
                        }
                    }
                }
                const tsKey = row.updated_at !== undefined ? 'updated_at' : (row.timestamp !== undefined ? 'timestamp' : null);
                if (tsKey) {
                    const parsedRowTs = parseIsoTimestamp(row[tsKey], { allowDateOnly: false, allowEpochMs: true });
                    if (!parsedRowTs.valid) {
                        pushIssue(
                            'malformed_timestamp',
                            'error',
                            parsedRowTs.reason,
                            'Row "' + rowLabel + '" has ' + describeTimestampReason(parsedRowTs.reason) + '.',
                            metricKey + '.rows[' + index + '].' + tsKey,
                            row[tsKey],
                            { rowLabel, reason: parsedRowTs.reason }
                        );
                    } else if ((nowMs - parsedRowTs.ms) / 60000 < -thresholds.clockSkewMinutes) {
                        pushIssue(
                            'malformed_timestamp',
                            'warning',
                            'future_timestamp',
                            'Row "' + rowLabel + '" timestamp is ahead of the reference clock.',
                            metricKey + '.rows[' + index + '].' + tsKey,
                            row[tsKey],
                            { rowLabel }
                        );
                    }
                }
            });
        }

        // 4. Recent timestamps array (e.g. stock_loads)
        if (Array.isArray(metricData.recent_timestamps)) {
            metricData.recent_timestamps.forEach(function (ts, index) {
                const parsedTs = parseIsoTimestamp(ts, { allowDateOnly: false, allowEpochMs: true });
                if (!parsedTs.valid) {
                    pushIssue(
                        'malformed_timestamp',
                        'error',
                        parsedTs.reason,
                        'Record [' + index + '] has ' + describeTimestampReason(parsedTs.reason) + '.',
                        metricKey + '.recent_timestamps[' + index + ']',
                        ts,
                        { index, reason: parsedTs.reason }
                    );
                } else if ((nowMs - parsedTs.ms) / 60000 < -thresholds.clockSkewMinutes) {
                    pushIssue(
                        'malformed_timestamp',
                        'warning',
                        'future_timestamp',
                        'Record [' + index + '] timestamp is ahead of the reference clock.',
                        metricKey + '.recent_timestamps[' + index + ']',
                        ts,
                        { index }
                    );
                }
            });
        }

        // 5. Daily aggregates: duplicate UK dates, malformed dates/timestamps, missing counts
        if (Array.isArray(metricData.daily_aggregates)) {
            const groupedByDate = Object.create(null);

            metricData.daily_aggregates.forEach(function (row, index) {
                if (!row || typeof row !== 'object') {
                    pushIssue(
                        'malformed_timestamp',
                        'error',
                        'invalid_daily_row',
                        'Daily aggregate [' + index + '] is not an object.',
                        metricKey + '.daily_aggregates[' + index + ']',
                        row,
                        { index }
                    );
                    return;
                }

                const rawDate = row.date !== undefined ? row.date : row.day;
                const parsedDate = parseIsoTimestamp(rawDate, { allowDateOnly: true, allowEpochMs: false });
                let dateKey = null;

                if (!parsedDate.valid) {
                    pushIssue(
                        'malformed_timestamp',
                        'error',
                        parsedDate.reason,
                        'Daily aggregate [' + index + '] has ' + describeTimestampReason(parsedDate.reason) + '.',
                        metricKey + '.daily_aggregates[' + index + '].date',
                        rawDate,
                        { index, reason: parsedDate.reason }
                    );
                } else {
                    dateKey = parsedDate.dateKey;
                    if (parsedDate.hasTime && (nowMs - parsedDate.ms) / 60000 < -thresholds.clockSkewMinutes) {
                        pushIssue(
                            'malformed_timestamp',
                            'warning',
                            'future_timestamp',
                            'Daily aggregate [' + index + '] timestamp is ahead of the reference clock.',
                            metricKey + '.daily_aggregates[' + index + '].date',
                            rawDate,
                            { index }
                        );
                    }
                }

                if ('updated_at' in row) {
                    const parsedUpdated = parseIsoTimestamp(row.updated_at, { allowDateOnly: false, allowEpochMs: true });
                    if (!parsedUpdated.valid) {
                        pushIssue(
                            'malformed_timestamp',
                            'error',
                            parsedUpdated.reason,
                            'Daily aggregate [' + index + '] updated_at has ' + describeTimestampReason(parsedUpdated.reason) + '.',
                            metricKey + '.daily_aggregates[' + index + '].updated_at',
                            row.updated_at,
                            { index, reason: parsedUpdated.reason }
                        );
                    } else if ((nowMs - parsedUpdated.ms) / 60000 < -thresholds.clockSkewMinutes) {
                        pushIssue(
                            'malformed_timestamp',
                            'warning',
                            'future_timestamp',
                            'Daily aggregate [' + index + '] updated_at is ahead of the reference clock.',
                            metricKey + '.daily_aggregates[' + index + '].updated_at',
                            row.updated_at,
                            { index }
                        );
                    }
                }

                // Inspect every count field on the daily row
                const rowCountsSnapshot = {};
                Object.keys(row).forEach(function (fieldKey) {
                    if (NON_COUNT_ROW_KEYS.has(fieldKey)) return;
                    const val = row[fieldKey];
                    const inspection = inspectCountValue(val);
                    rowCountsSnapshot[fieldKey] = inspection.valid ? inspection.value : formatRawPreview(val);
                    if (!inspection.valid) {
                        pushIssue(
                            'missing_count',
                            'error',
                            inspection.reason,
                            'Daily aggregate on ' + (dateKey || ('row ' + index)) + ' has ' + describeCountReason(inspection.reason) + ' for "' + fieldKey + '".',
                            metricKey + '.daily_aggregates[' + index + '].' + fieldKey,
                            val,
                            { index, dateKey, field: fieldKey, reason: inspection.reason }
                        );
                    } else if (inspection.isZero) {
                        validZeroCount += 1;
                    }
                });

                if (dateKey) {
                    const seriesKey = typeof row.metric === 'string' && row.metric.trim() ? row.metric.trim() : 'daily';
                    const groupKey = seriesKey + '::' + dateKey;
                    if (!groupedByDate[groupKey]) {
                        groupedByDate[groupKey] = {
                            seriesKey,
                            dateKey,
                            entries: []
                        };
                    }
                    groupedByDate[groupKey].entries.push({
                        index,
                        rawDate,
                        counts: rowCountsSnapshot
                    });
                }
            });

            Object.keys(groupedByDate).forEach(function (groupKey) {
                const group = groupedByDate[groupKey];
                if (group.entries.length <= 1) return;

                const signatures = group.entries.map(function (entry) {
                    const sortedKeys = Object.keys(entry.counts).sort();
                    return JSON.stringify(sortedKeys.map(function (k) { return [k, entry.counts[k]]; }));
                });
                const uniqueSignatures = new Set(signatures);
                const conflicting = uniqueSignatures.size > 1;
                const indices = group.entries.map(function (e) { return e.index; });
                const seriesNote = group.seriesKey !== 'daily' ? ' (' + group.seriesKey + ')' : '';

                pushIssue(
                    'duplicate_daily',
                    conflicting ? 'error' : 'warning',
                    conflicting ? 'conflicting_duplicate_daily' : 'exact_duplicate_daily',
                    (conflicting ? 'Conflicting duplicate' : 'Duplicate') + ' daily aggregates for ' + group.dateKey + seriesNote +
                    ' at rows [' + indices.join(', ') + '].',
                    metricKey + '.daily_aggregates[' + indices.join(',') + ']',
                    group.entries.map(function (e) { return { row: e.index, date: e.rawDate, counts: e.counts }; }),
                    {
                        dateKey: group.dateKey,
                        seriesKey: group.seriesKey,
                        indices,
                        rowCount: group.entries.length,
                        conflicting
                    }
                );
            });
        }

        const issueCounts = {
            duplicateDaily: issues.filter(function (i) { return i.category === 'duplicate_daily'; }).length,
            malformedTimestamps: issues.filter(function (i) { return i.category === 'malformed_timestamp'; }).length,
            missingCounts: issues.filter(function (i) { return i.category === 'missing_count'; }).length,
            staleSnapshots: issues.filter(function (i) { return i.category === 'stale_snapshot'; }).length,
            total: issues.length
        };

        const hasError = issues.some(function (i) { return i.severity === 'error'; });
        const status = issues.length === 0 ? 'healthy' : (hasError ? 'error' : 'warning');

        return {
            key: metricKey,
            label,
            status,
            issueCounts,
            validZeroCount,
            snapshot: {
                capturedAtRaw: capturedAtRaw === undefined ? null : capturedAtRaw,
                capturedAtFormatted: parsedSnap.valid ? formatLondonDateTime(parsedSnap.ms) : 'Invalid or missing',
                validTimestamp: parsedSnap.valid,
                ageMinutes: ageMinutes !== null ? Math.round(ageMinutes) : null,
                maxAgeMinutes,
                isStale,
                status: snapshotStatus,
                freshnessLabel
            },
            warning: buildPerMetricWarning(label, issueCounts, issues),
            recoveryAction: buildRecoveryAction(metricKey, label, issues),
            issues
        };
    }

    function validateAdminQuality(payload, options) {
        const opts = options || {};
        const thresholds = resolveThresholds(opts);

        let nowMs = Date.now();
        let clockError = null;
        if (opts.now !== undefined && opts.now !== null) {
            const parsedNow = parseIsoTimestamp(opts.now, { allowDateOnly: false, allowEpochMs: true });
            if (parsedNow.valid) {
                nowMs = parsedNow.ms;
            } else {
                clockError = 'Invalid reference clock option: ' + describeTimestampReason(parsedNow.reason);
            }
        }

        if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
            return {
                checkedAt: new Date(nowMs).toISOString(),
                checkedAtFormatted: formatLondonDateTime(nowMs),
                dataMutated: false,
                overallStatus: 'error',
                topLevelError: 'Telemetry payload must be a non-null JSON object.',
                clockError,
                totals: {
                    metricsChecked: 0,
                    metricsWithWarnings: 0,
                    duplicateDaily: 0,
                    malformedTimestamps: 0,
                    missingCounts: 0,
                    staleSnapshots: 0,
                    totalIssues: 1,
                    validZeroCounts: 0
                },
                metrics: [],
                issues: [{
                    id: 'payload:invalid',
                    category: 'missing_count',
                    severity: 'error',
                    metricKey: 'payload',
                    metricLabel: 'Telemetry Payload',
                    code: 'invalid_payload',
                    message: 'Telemetry payload must be a non-null JSON object.',
                    location: 'payload',
                    rawValue: formatRawPreview(payload),
                    details: {}
                }]
            };
        }

        const metricEntries = normalizeMetricsList(payload);
        const metrics = metricEntries.map(function (entry) {
            return validateSingleMetric(entry.key, entry.data, nowMs, thresholds);
        });

        const allIssues = [];
        metrics.forEach(function (m) {
            m.issues.forEach(function (issue) {
                allIssues.push(issue);
            });
        });

        const totals = {
            metricsChecked: metrics.length,
            metricsWithWarnings: metrics.filter(function (m) { return m.issueCounts.total > 0; }).length,
            duplicateDaily: metrics.reduce(function (acc, m) { return acc + m.issueCounts.duplicateDaily; }, 0),
            malformedTimestamps: metrics.reduce(function (acc, m) { return acc + m.issueCounts.malformedTimestamps; }, 0),
            missingCounts: metrics.reduce(function (acc, m) { return acc + m.issueCounts.missingCounts; }, 0),
            staleSnapshots: metrics.reduce(function (acc, m) { return acc + m.issueCounts.staleSnapshots; }, 0),
            totalIssues: allIssues.length,
            validZeroCounts: metrics.reduce(function (acc, m) { return acc + m.validZeroCount; }, 0)
        };

        const anyError = metrics.some(function (m) { return m.status === 'error'; }) || Boolean(clockError);
        const anyWarning = metrics.some(function (m) { return m.status === 'warning'; });
        const overallStatus = anyError ? 'error' : (anyWarning ? 'warning' : 'healthy');

        return {
            checkedAt: new Date(nowMs).toISOString(),
            checkedAtFormatted: formatLondonDateTime(nowMs),
            dataMutated: false,
            overallStatus,
            topLevelError: null,
            clockError,
            totals,
            metrics,
            issues: allIssues
        };
    }

    return {
        DEFAULT_THRESHOLDS,
        parseIsoTimestamp,
        toLondonDateKey,
        formatLondonDateTime,
        inspectCountValue,
        validateAdminQuality
    };
}));
