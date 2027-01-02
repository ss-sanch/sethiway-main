(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.SethiAdminRetention = factory();
    }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    const DEFAULT_MIN_SAMPLE_SIZE = 10;
    const LONDON_TIMEZONE = 'Europe/London';
    const WEEK_1_OFFSET_DAYS = 7;
    const WEEK_4_OFFSET_DAYS = 28;
    const WINDOW_LENGTH_DAYS = 7;

    const UK_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

    function parseCivilDate(value) {
        if (typeof value !== 'string') return null;
        const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value.trim());
        if (!match) return null;
        const year = Number(match[1]);
        const month = Number(match[2]);
        const day = Number(match[3]);
        if (month < 1 || month > 12 || day < 1 || day > 31) return null;
        const utc = new Date(Date.UTC(year, month - 1, day));
        if (
            utc.getUTCFullYear() !== year ||
            utc.getUTCMonth() !== month - 1 ||
            utc.getUTCDate() !== day
        ) {
            return null;
        }
        return {
            year,
            month,
            day,
            iso: `${match[1]}-${match[2]}-${match[3]}`,
            epochDay: Math.floor(utc.getTime() / 86400000)
        };
    }

    function parseIsoTimestamp(value) {
        if (typeof value !== 'string') return null;
        const trimmed = value.trim();
        if (!trimmed) return null;
        if (/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) {
            const parsed = parseCivilDate(trimmed);
            return parsed ? { civilIso: parsed.iso, date: null } : null;
        }
        const match = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d+))?)?(Z|[+-]\d{2}:?\d{2})?$/i.exec(trimmed);
        if (!match) return null;

        const civil = parseCivilDate(`${match[1]}-${match[2]}-${match[3]}`);
        if (!civil) return null;

        const hour = Number(match[4]);
        const minute = Number(match[5]);
        const second = match[6] !== undefined ? Number(match[6]) : 0;
        if (hour > 23 || minute > 59 || second > 59) return null;

        let offset = match[8] || '';
        if (offset) {
            if (offset === 'z' || offset === 'Z') {
                offset = 'Z';
            } else {
                const offMatch = /^([+-])(\d{2}):?(\d{2})$/.exec(offset);
                if (!offMatch) return null;
                const offH = Number(offMatch[2]);
                const offM = Number(offMatch[3]);
                if (offH > 23 || offM > 59) return null;
                offset = `${offMatch[1]}${offMatch[2]}:${offMatch[3]}`;
            }
        }

        const secPart = match[6] !== undefined ? `:${match[6]}` : ':00';
        const fracPart = match[7] !== undefined ? `.${match[7].slice(0, 3).padEnd(3, '0')}` : '';
        const normalised = `${civil.iso}T${match[4]}:${match[5]}${secPart}${fracPart}${offset}`;
        const date = new Date(normalised);
        if (Number.isNaN(date.getTime())) return null;
        return { civilIso: null, date };
    }

    function toLondonCivilDate(input) {
        let date = null;
        if (input instanceof Date) {
            if (Number.isNaN(input.getTime())) return null;
            date = input;
        } else if (typeof input === 'string') {
            const parsed = parseIsoTimestamp(input);
            if (!parsed) return null;
            if (parsed.civilIso) return parsed.civilIso;
            date = parsed.date;
        } else {
            return null;
        }
        const parts = new Intl.DateTimeFormat('en-CA', {
            timeZone: LONDON_TIMEZONE,
            year: 'numeric',
            month: '2-digit',
            day: '2-digit'
        }).formatToParts(date);
        const map = {};
        for (const part of parts) {
            if (part.type !== 'literal') map[part.type] = part.value;
        }
        if (!map.year || !map.month || !map.day) return null;
        const iso = `${map.year}-${map.month}-${map.day}`;
        return parseCivilDate(iso) ? iso : null;
    }

    function addCivilDays(dateStr, days) {
        const parsed = parseCivilDate(dateStr);
        if (!parsed || !Number.isInteger(days)) return null;
        const utc = new Date((parsed.epochDay + days) * 86400000);
        const y = String(utc.getUTCFullYear()).padStart(4, '0');
        const m = String(utc.getUTCMonth() + 1).padStart(2, '0');
        const d = String(utc.getUTCDate()).padStart(2, '0');
        return `${y}-${m}-${d}`;
    }

    function daysBetweenCivilDates(startStr, endStr) {
        const start = parseCivilDate(startStr);
        const end = parseCivilDate(endStr);
        if (!start || !end) return null;
        return end.epochDay - start.epochDay;
    }

    function formatUkDate(dateStr) {
        const parsed = parseCivilDate(dateStr);
        if (!parsed) return 'Invalid date';
        return `${parsed.day} ${UK_MONTHS[parsed.month - 1]} ${parsed.year}`;
    }

    function formatPercent(rate) {
        if (typeof rate !== 'number' || !Number.isFinite(rate)) return '—';
        return `${rate.toFixed(1)}%`;
    }

    function validateAggregateCount(value) {
        if (value === null || value === undefined || value === '') {
            return { kind: 'missing', value: null };
        }
        if (typeof value !== 'number' || !Number.isFinite(value) || !Number.isInteger(value) || value < 0) {
            return { kind: 'invalid', value: null };
        }
        return { kind: 'ok', value };
    }

    function evaluateWindow(params) {
        const {
            cohortStart,
            cohortSizeRaw,
            returnedRaw,
            offsetDays,
            windowDays = WINDOW_LENGTH_DAYS,
            asOfDate,
            minSampleSize = DEFAULT_MIN_SAMPLE_SIZE,
            windowLabel = 'Window'
        } = params || {};

        const parsedStart = parseCivilDate(cohortStart);
        const asOfCivil = asOfDate !== undefined ? toLondonCivilDate(asOfDate) : null;
        const parsedAsOf = parseCivilDate(asOfCivil);
        const sizeCheck = validateAggregateCount(cohortSizeRaw);
        const retCheck = validateAggregateCount(returnedRaw);

        if (!parsedStart || !parsedAsOf) {
            return {
                status: 'invalid',
                maturity: 'unknown',
                isMature: false,
                isTinySample: false,
                isMissing: false,
                isInvalid: true,
                rate: null,
                formattedRate: '—',
                returned: null,
                cohortSize: sizeCheck.value,
                windowStart: null,
                windowEnd: null,
                reason: !parsedStart ? 'Invalid or missing cohort start date' : 'Invalid reference date'
            };
        }

        const windowStart = addCivilDays(parsedStart.iso, offsetDays);
        const windowEnd = addCivilDays(parsedStart.iso, offsetDays + windowDays);
        const daysElapsed = parsedAsOf.epochDay - parsedStart.epochDay;

        if (daysElapsed < 0) {
            return {
                status: 'immature',
                maturity: 'future_cohort',
                isMature: false,
                isTinySample: false,
                isMissing: false,
                isInvalid: false,
                rate: null,
                formattedRate: '—',
                returned: retCheck.value,
                cohortSize: sizeCheck.value,
                windowStart,
                windowEnd,
                reason: `Future cohort; ${windowLabel} opens ${formatUkDate(windowStart)}`
            };
        }

        if (sizeCheck.kind === 'invalid') {
            return {
                status: 'invalid',
                maturity: daysElapsed >= offsetDays + windowDays ? 'mature' : 'immature',
                isMature: false,
                isTinySample: false,
                isMissing: false,
                isInvalid: true,
                rate: null,
                formattedRate: '—',
                returned: null,
                cohortSize: null,
                windowStart,
                windowEnd,
                reason: 'Invalid cohort size'
            };
        }

        if (sizeCheck.kind === 'missing') {
            return {
                status: 'missing',
                maturity: daysElapsed >= offsetDays + windowDays ? 'mature' : 'immature',
                isMature: false,
                isTinySample: false,
                isMissing: true,
                isInvalid: false,
                rate: null,
                formattedRate: '—',
                returned: retCheck.value,
                cohortSize: null,
                windowStart,
                windowEnd,
                reason: 'Missing cohort size'
            };
        }

        const cohortSize = sizeCheck.value;

        if (retCheck.kind === 'invalid') {
            return {
                status: 'invalid',
                maturity: daysElapsed >= offsetDays + windowDays ? 'mature' : 'immature',
                isMature: false,
                isTinySample: cohortSize > 0 && cohortSize < minSampleSize,
                isMissing: false,
                isInvalid: true,
                rate: null,
                formattedRate: '—',
                returned: null,
                cohortSize,
                windowStart,
                windowEnd,
                reason: `Invalid ${windowLabel.toLowerCase()} return count`
            };
        }

        if (retCheck.kind === 'ok' && retCheck.value > cohortSize) {
            return {
                status: 'invalid',
                maturity: daysElapsed >= offsetDays + windowDays ? 'mature' : 'immature',
                isMature: false,
                isTinySample: cohortSize > 0 && cohortSize < minSampleSize,
                isMissing: false,
                isInvalid: true,
                rate: null,
                formattedRate: '—',
                returned: retCheck.value,
                cohortSize,
                windowStart,
                windowEnd,
                reason: `Return count (${retCheck.value}) exceeds cohort size (${cohortSize})`
            };
        }

        if (cohortSize === 0) {
            return {
                status: 'zero_baseline',
                maturity: daysElapsed >= offsetDays + windowDays ? 'mature' : 'immature',
                isMature: false,
                isTinySample: false,
                isMissing: false,
                isInvalid: false,
                rate: null,
                formattedRate: '—',
                returned: retCheck.value,
                cohortSize: 0,
                windowStart,
                windowEnd,
                reason: 'Zero cohort members; return rate undefined'
            };
        }

        const isTinySample = cohortSize < minSampleSize;

        if (daysElapsed < offsetDays) {
            return {
                status: 'immature',
                maturity: 'not_started',
                isMature: false,
                isTinySample,
                isMissing: false,
                isInvalid: false,
                rate: null,
                formattedRate: '—',
                returned: retCheck.value,
                cohortSize,
                windowStart,
                windowEnd,
                reason: `${windowLabel} opens ${formatUkDate(windowStart)}`
            };
        }

        if (daysElapsed < offsetDays + windowDays) {
            const partialNote = retCheck.kind === 'ok'
                ? ` (${retCheck.value} of ${cohortSize} partial)`
                : '';
            return {
                status: 'immature',
                maturity: 'in_progress',
                isMature: false,
                isTinySample,
                isMissing: false,
                isInvalid: false,
                rate: null,
                formattedRate: '—',
                returned: retCheck.value,
                cohortSize,
                windowStart,
                windowEnd,
                reason: `${windowLabel} closes ${formatUkDate(windowEnd)}${partialNote}`
            };
        }

        if (retCheck.kind === 'missing') {
            return {
                status: 'missing',
                maturity: 'mature',
                isMature: true,
                isTinySample,
                isMissing: true,
                isInvalid: false,
                rate: null,
                formattedRate: '—',
                returned: null,
                cohortSize,
                windowStart,
                windowEnd,
                reason: `Missing ${windowLabel.toLowerCase()} return count`
            };
        }

        const returned = retCheck.value;
        const rate = (returned / cohortSize) * 100;
        const roundedRate = Math.round(rate * 10) / 10;

        return {
            status: isTinySample ? 'tiny_sample' : 'valid',
            maturity: 'mature',
            isMature: true,
            isTinySample,
            isMissing: false,
            isInvalid: false,
            rate: roundedRate,
            formattedRate: formatPercent(roundedRate),
            returned,
            cohortSize,
            windowStart,
            windowEnd,
            reason: isTinySample
                ? `Tiny sample (${cohortSize} < ${minSampleSize}); rate may fluctuate`
                : `Mature window (${formatUkDate(windowStart)} – ${formatUkDate(addCivilDays(windowEnd, -1))})`
        };
    }

    function summariseWindow(rows, key, options) {
        const { minSampleSize, excludeTinyFromSummary } = options;
        let totalReturned = 0;
        let totalCohortSize = 0;
        let cohortCount = 0;
        let excludedTinyCount = 0;

        for (const row of rows) {
            if (row.duplicateCohort) continue;
            const win = row[key];
            if (!win.isMature || win.isMissing || win.isInvalid || win.status === 'zero_baseline' || win.rate === null) {
                continue;
            }
            if (excludeTinyFromSummary && win.isTinySample) {
                excludedTinyCount++;
                continue;
            }
            totalReturned += win.returned;
            totalCohortSize += win.cohortSize;
            cohortCount++;
        }

        if (cohortCount === 0 || totalCohortSize === 0) {
            return {
                status: 'unavailable',
                rate: null,
                formattedRate: '—',
                totalReturned: 0,
                totalCohortSize: 0,
                cohortCount: 0,
                excludedTinyCount,
                isTinySample: false
            };
        }

        const rawRate = (totalReturned / totalCohortSize) * 100;
        const roundedRate = Math.round(rawRate * 10) / 10;
        const isTinySample = totalCohortSize < minSampleSize;

        return {
            status: isTinySample ? 'tiny_sample' : 'valid',
            rate: roundedRate,
            formattedRate: formatPercent(roundedRate),
            totalReturned,
            totalCohortSize,
            cohortCount,
            excludedTinyCount,
            isTinySample
        };
    }

    function analyseRetentionCohorts(cohorts, options) {
        const opts = options || {};
        const minSampleSize = Number.isInteger(opts.minSampleSize) && opts.minSampleSize > 0
            ? opts.minSampleSize
            : DEFAULT_MIN_SAMPLE_SIZE;
        const excludeTinyFromSummary = Boolean(opts.excludeTinyFromSummary);
        const asOfDate = toLondonCivilDate(opts.asOfDate !== undefined ? opts.asOfDate : new Date());

        const inputList = Array.isArray(cohorts) ? cohorts : [];
        const seenIds = new Set();
        const seenStarts = new Set();

        const evaluated = inputList.map((raw, index) => {
            const item = raw && typeof raw === 'object' ? raw : {};
            const parsedStart = parseCivilDate(item.cohortStart);
            const cohortId = typeof item.cohortId === 'string' && item.cohortId.trim()
                ? item.cohortId.trim()
                : (parsedStart ? parsedStart.iso : `row-${index + 1}`);

            const duplicateById = seenIds.has(cohortId);
            const duplicateByStart = Boolean(parsedStart && seenStarts.has(parsedStart.iso));
            const duplicateCohort = duplicateById || duplicateByStart;
            seenIds.add(cohortId);
            if (parsedStart) seenStarts.add(parsedStart.iso);

            const sizeCheck = validateAggregateCount(item.cohortSize);
            const week1 = evaluateWindow({
                cohortStart: item.cohortStart,
                cohortSizeRaw: item.cohortSize,
                returnedRaw: item.week1Returned,
                offsetDays: WEEK_1_OFFSET_DAYS,
                windowDays: WINDOW_LENGTH_DAYS,
                asOfDate,
                minSampleSize,
                windowLabel: 'Week 1'
            });
            const week4 = evaluateWindow({
                cohortStart: item.cohortStart,
                cohortSizeRaw: item.cohortSize,
                returnedRaw: item.week4Returned,
                offsetDays: WEEK_4_OFFSET_DAYS,
                windowDays: WINDOW_LENGTH_DAYS,
                asOfDate,
                minSampleSize,
                windowLabel: 'Week 4'
            });

            const flags = [];
            if (duplicateCohort) flags.push('duplicate');
            if (sizeCheck.kind === 'invalid' || week1.isInvalid || week4.isInvalid) flags.push('invalid');
            if (sizeCheck.kind === 'missing' || week1.isMissing || week4.isMissing) flags.push('missing');
            if (sizeCheck.kind === 'ok' && sizeCheck.value === 0) flags.push('zero_baseline');
            if (sizeCheck.kind === 'ok' && sizeCheck.value > 0 && sizeCheck.value < minSampleSize) flags.push('tiny_sample');
            if (week1.status === 'immature' || week4.status === 'immature') flags.push('immature');

            return {
                cohortId,
                cohortStart: parsedStart ? parsedStart.iso : (typeof item.cohortStart === 'string' ? item.cohortStart : null),
                label: typeof item.label === 'string' && item.label.trim()
                    ? item.label.trim()
                    : (parsedStart ? formatUkDate(parsedStart.iso) : 'Invalid cohort'),
                cohortSize: sizeCheck.kind === 'ok' ? sizeCheck.value : null,
                cohortSizeStatus: sizeCheck.kind,
                week1,
                week4,
                flags,
                duplicateCohort,
                sourceIndex: index
            };
        });

        // Sort newest cohort first; keep invalid-date rows at the end in source order.
        evaluated.sort((a, b) => {
            if (a.cohortStart && b.cohortStart) {
                if (a.cohortStart !== b.cohortStart) return a.cohortStart > b.cohortStart ? -1 : 1;
                return a.sourceIndex - b.sourceIndex;
            }
            if (a.cohortStart) return -1;
            if (b.cohortStart) return 1;
            return a.sourceIndex - b.sourceIndex;
        });

        let matureWeek1Count = 0;
        let matureWeek4Count = 0;
        let immatureWeek1Count = 0;
        let immatureWeek4Count = 0;
        let missingCohortCount = 0;
        let tinySampleCount = 0;
        let invalidCohortCount = 0;
        let zeroBaselineCount = 0;
        let duplicateCount = 0;

        for (const row of evaluated) {
            if (row.duplicateCohort) {
                duplicateCount++;
                continue;
            }
            if (row.flags.includes('invalid')) invalidCohortCount++;
            if (row.flags.includes('missing')) missingCohortCount++;
            if (row.flags.includes('tiny_sample')) tinySampleCount++;
            if (row.flags.includes('zero_baseline')) zeroBaselineCount++;

            if (row.week1.isMature && !row.week1.isMissing && !row.week1.isInvalid && row.week1.status !== 'zero_baseline') {
                matureWeek1Count++;
            } else if (row.week1.status === 'immature') {
                immatureWeek1Count++;
            }

            if (row.week4.isMature && !row.week4.isMissing && !row.week4.isInvalid && row.week4.status !== 'zero_baseline') {
                matureWeek4Count++;
            } else if (row.week4.status === 'immature') {
                immatureWeek4Count++;
            }
        }

        const week1Summary = summariseWindow(evaluated, 'week1', { minSampleSize, excludeTinyFromSummary });
        const week4Summary = summariseWindow(evaluated, 'week4', { minSampleSize, excludeTinyFromSummary });

        const warnings = [];
        if (!asOfDate) {
            warnings.push('Invalid reference date; retention rates suppressed.');
        }
        if (evaluated.length === 0) {
            warnings.push('No cohort aggregates are present in this dataset.');
        } else {
            if (immatureWeek1Count > 0 || immatureWeek4Count > 0) {
                warnings.push(
                    `Immature windows excluded from averages (${immatureWeek1Count} Week 1, ${immatureWeek4Count} Week 4).`
                );
            }
            if (missingCohortCount > 0) {
                warnings.push(`${missingCohortCount} cohort(s) have missing baseline or return counts.`);
            }
            if (tinySampleCount > 0) {
                warnings.push(
                    `${tinySampleCount} cohort(s) have fewer than ${minSampleSize} members (marked Tiny sample).`
                );
            }
            if (zeroBaselineCount > 0) {
                warnings.push(`${zeroBaselineCount} cohort(s) have zero starting members.`);
            }
            if (invalidCohortCount > 0) {
                warnings.push(`${invalidCohortCount} cohort(s) contain invalid counts or dates and were excluded.`);
            }
            if (duplicateCount > 0) {
                warnings.push(`${duplicateCount} duplicate cohort row(s) were ignored in summary totals.`);
            }
        }

        return {
            asOfDate,
            asOfLabel: formatUkDate(asOfDate),
            timezone: LONDON_TIMEZONE,
            minSampleSize,
            excludeTinyFromSummary,
            cohorts: evaluated,
            summary: {
                totalCohorts: evaluated.length,
                matureWeek1Count,
                matureWeek4Count,
                immatureWeek1Count,
                immatureWeek4Count,
                missingCohortCount,
                tinySampleCount,
                invalidCohortCount,
                zeroBaselineCount,
                duplicateCount,
                week1: week1Summary,
                week4: week4Summary
            },
            warnings
        };
    }

    return {
        DEFAULT_MIN_SAMPLE_SIZE,
        LONDON_TIMEZONE,
        WEEK_1_OFFSET_DAYS,
        WEEK_4_OFFSET_DAYS,
        WINDOW_LENGTH_DAYS,
        parseCivilDate,
        toLondonCivilDate,
        addCivilDays,
        daysBetweenCivilDates,
        formatUkDate,
        formatPercent,
        evaluateWindow,
        analyseRetentionCohorts
    };
}));
