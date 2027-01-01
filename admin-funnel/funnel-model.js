(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.AdminFunnel = factory();
  }
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const FUNNEL_STAGES = Object.freeze([
    {
      key: 'visits',
      label: 'Visits',
      shortLabel: 'Visits',
      description: 'Starting browser visits in the observation window.'
    },
    {
      key: 'toolOpens',
      label: 'Tool opens',
      shortLabel: 'Tool opens',
      description: 'Visits that opened a SethiWay tool (Stock, Macro, Portfolio, Quant or Games).'
    },
    {
      key: 'firstWatchlistSave',
      label: 'First watchlist save',
      shortLabel: 'Watchlist save',
      description: 'Visitors who saved their first ticker to a watchlist.'
    },
    {
      key: 'returnVisits',
      label: 'Return visits',
      shortLabel: 'Return visits',
      description: 'Visitors from the starting cohort who returned in a follow-up visit.'
    }
  ]);

  const COUNTING_BASES = Object.freeze({
    SAME_COHORT: 'same_cohort',
    UNRELATED_EVENTS: 'unrelated_events'
  });

  const SMALL_COHORT_THRESHOLD = 30;

  const SYNTHETIC_DATASETS = Object.freeze([
    {
      id: 'cohort-baseline',
      name: 'Matched cohort · Dec week 3',
      periodLabel: '14–20 Dec 2026 (synthetic cohort)',
      countingBasis: COUNTING_BASES.SAME_COHORT,
      windowNote: 'Same starting cohort followed through a 7-day activation and return window. Aggregate counts only.',
      counts: {
        visits: 1200,
        toolOpens: 780,
        firstWatchlistSave: 234,
        returnVisits: 117
      }
    },
    {
      id: 'unrelated-events',
      name: 'Unrelated event counts · Dec week 4',
      periodLabel: '21–27 Dec 2026 (synthetic event totals)',
      countingBasis: COUNTING_BASES.UNRELATED_EVENTS,
      windowNote: 'Separate weekly event totals across mixed visitors and repeat sessions. Denominators do not match a single cohort.',
      counts: {
        visits: 420,
        toolOpens: 1150,
        firstWatchlistSave: 310,
        returnVisits: 580
      }
    },
    {
      id: 'impossible-cohort',
      name: 'Corrupted cohort · Impossible ratios',
      periodLabel: 'Synthetic integrity fixture',
      countingBasis: COUNTING_BASES.SAME_COHORT,
      windowNote: 'Tagged as a single cohort, but downstream counts exceed earlier stages (>100%). Impossible ratios are disabled.',
      counts: {
        visits: 400,
        toolOpens: 520,
        firstWatchlistSave: 140,
        returnVisits: 180
      }
    },
    {
      id: 'zero-and-missing',
      name: 'Zero & missing counts · Edge fixture',
      periodLabel: 'Synthetic sparse fixture',
      countingBasis: COUNTING_BASES.SAME_COHORT,
      windowNote: 'Cohort with zero tool opens and a missing watchlist aggregate. Zero-denominator and missing ratios stay disabled.',
      counts: {
        visits: 85,
        toolOpens: 0,
        firstWatchlistSave: null,
        returnVisits: 0
      }
    }
  ]);

  function formatCount(value) {
    return Number(value).toLocaleString('en-GB');
  }

  function formatPct(value) {
    if (typeof value !== 'number' || !Number.isFinite(value)) return 'Disabled';
    return value.toFixed(1) + '%';
  }

  function parseAggregateCount(raw) {
    if (raw === null || raw === undefined) {
      return { valid: false, status: 'missing', value: null, reason: 'Aggregate count is missing.' };
    }
    if (typeof raw === 'string') {
      const trimmed = raw.trim();
      if (trimmed === '') {
        return { valid: false, status: 'missing', value: null, reason: 'Aggregate count is missing.' };
      }
      if (!/^-?\d+(\.\d+)?$/.test(trimmed)) {
        return { valid: false, status: 'invalid', value: null, reason: 'Aggregate count must be a whole number.' };
      }
      const parsed = Number(trimmed);
      return parseAggregateCount(parsed);
    }
    if (typeof raw !== 'number' || !Number.isFinite(raw)) {
      return { valid: false, status: 'invalid', value: null, reason: 'Aggregate count must be a finite whole number.' };
    }
    if (!Number.isInteger(raw)) {
      return { valid: false, status: 'invalid', value: null, reason: 'Aggregate count must be a whole number without decimals.' };
    }
    if (raw < 0) {
      return { valid: false, status: 'invalid', value: null, reason: 'Aggregate count cannot be negative.' };
    }
    return { valid: true, status: 'ok', value: raw, reason: null };
  }

  function disabledRatio(code, reason) {
    return {
      status: 'disabled',
      pct: null,
      formatted: 'Disabled',
      code,
      reason
    };
  }

  function validRatio(numerator, denominator) {
    const pct = (numerator / denominator) * 100;
    return {
      status: 'valid',
      pct,
      formatted: formatPct(pct),
      code: 'ok',
      reason: null
    };
  }

  function resolveCountingBasis(rawBasis) {
    if (rawBasis === COUNTING_BASES.SAME_COHORT) {
      return COUNTING_BASES.SAME_COHORT;
    }
    if (rawBasis === COUNTING_BASES.UNRELATED_EVENTS) {
      return COUNTING_BASES.UNRELATED_EVENTS;
    }
    if (rawBasis === undefined || rawBasis === null || (typeof rawBasis === 'string' && rawBasis.trim() === '')) {
      return 'missing';
    }
    return 'unknown';
  }

  function evaluateFunnel(input) {
    const source = input && typeof input === 'object' ? input : {};
    const basis = resolveCountingBasis(source.countingBasis);
    const rawCounts = source.counts && typeof source.counts === 'object' ? source.counts : {};

    const parsedStages = FUNNEL_STAGES.map((stage) => {
      const parsed = parseAggregateCount(rawCounts[stage.key]);
      return {
        ...stage,
        parsed,
        count: parsed.valid ? parsed.value : null,
        formattedCount: parsed.valid
          ? formatCount(parsed.value)
          : parsed.status === 'missing' ? 'Missing' : 'Invalid'
      };
    });

    const isSameCohort = basis === COUNTING_BASES.SAME_COHORT;
    const baseStage = parsedStages[0];
    let chainBroken = false;
    let impossibleRatioCount = 0;
    let missingOrInvalidCount = 0;
    let disabledRatioCount = 0;

    for (const s of parsedStages) {
      if (!s.parsed.valid) missingOrInvalidCount += 1;
    }

    const evaluatedStages = parsedStages.map((stage, index) => {
      const prevStage = index > 0 ? parsedStages[index - 1] : null;
      let stepRatio;
      let cumulativeRatio;
      let stageState = 'ok';
      let stageNote = 'Matched cohort count.';

      if (!stage.parsed.valid) {
        stageState = stage.parsed.status;
        stageNote = stage.parsed.reason;
      }

      if (!isSameCohort) {
        const isExplicitUnrelated = basis === COUNTING_BASES.UNRELATED_EVENTS;
        const disabledCode = isExplicitUnrelated
          ? 'unrelated_events'
          : basis === 'missing' ? 'missing_basis' : 'unknown_basis';
        const stepReason = isExplicitUnrelated
          ? 'Disabled: counts come from unrelated event totals rather than a single matched cohort.'
          : 'Disabled: explicit same-cohort counting basis is required before computing step conversion.';
        const cumReason = isExplicitUnrelated
          ? 'Disabled: unrelated event counts do not share a cohort baseline.'
          : 'Disabled: explicit same-cohort counting basis is required before computing cohort share.';

        stepRatio = disabledRatio(disabledCode, stepReason);
        cumulativeRatio = disabledRatio(disabledCode, cumReason);
        if (stage.parsed.valid) {
          stageState = isExplicitUnrelated ? 'unrelated' : 'unverified';
          stageNote = isExplicitUnrelated
            ? 'Standalone aggregate event count (not linked to a single cohort).'
            : 'Raw aggregate count preserved; conversion disabled without explicit same-cohort basis.';
        }
      } else if (index === 0) {
        if (!stage.parsed.valid) {
          stepRatio = disabledRatio(stage.parsed.status, stage.parsed.reason);
          cumulativeRatio = disabledRatio(stage.parsed.status, stage.parsed.reason);
          chainBroken = true;
        } else if (stage.count === 0) {
          stepRatio = disabledRatio('zero_baseline', 'Disabled: 0 visits in this cohort.');
          cumulativeRatio = disabledRatio('zero_baseline', 'Disabled: 0 visits in this cohort.');
          stageState = 'zero_baseline';
          stageNote = 'Cohort has 0 starting visits, so downstream ratios cannot be computed.';
          chainBroken = true;
        } else {
          stepRatio = {
            status: 'baseline',
            pct: 100,
            formatted: 'Baseline',
            code: 'baseline',
            reason: null
          };
          cumulativeRatio = {
            status: 'baseline',
            pct: 100,
            formatted: '100.0%',
            code: 'baseline',
            reason: null
          };
          stageNote = stage.count < SMALL_COHORT_THRESHOLD
            ? `Cohort baseline (${formatCount(stage.count)} visits — small sample below ${SMALL_COHORT_THRESHOLD}).`
            : 'Cohort baseline (100.0%).';
        }
      } else {
        // Steps 1..3 in same-cohort mode
        if (!stage.parsed.valid) {
          stepRatio = disabledRatio(stage.parsed.status, `Step conversion disabled: ${stage.label} is ${stage.parsed.status}.`);
          cumulativeRatio = disabledRatio(stage.parsed.status, `Share of visits disabled: ${stage.label} is ${stage.parsed.status}.`);
          chainBroken = true;
        } else if (!prevStage.parsed.valid) {
          stepRatio = disabledRatio(
            'missing_previous',
            `Step conversion disabled: previous stage (${prevStage.label}) is ${prevStage.parsed.status}.`
          );
          if (!chainBroken && baseStage.parsed.valid && baseStage.count > 0 && stage.count <= baseStage.count) {
            cumulativeRatio = validRatio(stage.count, baseStage.count);
            stageNote = `Step ratio disabled because ${prevStage.label} is ${prevStage.parsed.status}.`;
          } else if (baseStage.parsed.valid && baseStage.count > 0 && stage.count > baseStage.count) {
            cumulativeRatio = disabledRatio(
              'impossible_ratio',
              `Impossible ratio disabled: ${stage.label} (${formatCount(stage.count)}) exceeds Visits (${formatCount(baseStage.count)}).`
            );
            impossibleRatioCount += 1;
            stageState = 'impossible';
            stageNote = cumulativeRatio.reason;
          } else {
            cumulativeRatio = disabledRatio(
              'upstream_broken',
              `Share of visits disabled: cohort sequence is incomplete at ${prevStage.label}.`
            );
            stageNote = cumulativeRatio.reason;
          }
          chainBroken = true;
        } else if (stage.count > prevStage.count) {
          // Impossible step > 100%
          const reason = `Impossible ratio disabled: ${stage.label} (${formatCount(stage.count)}) exceeds ${prevStage.label} (${formatCount(prevStage.count)}).`;
          stepRatio = disabledRatio('impossible_ratio', reason);
          cumulativeRatio = disabledRatio(
            'impossible_ratio',
            stage.count > (baseStage.count || 0)
              ? `Impossible ratio disabled: ${stage.label} (${formatCount(stage.count)}) exceeds Visits (${formatCount(baseStage.count || 0)}).`
              : `Impossible ratio disabled: ${stage.label} exceeds previous stage (${prevStage.label}), breaking cohort order.`
          );
          impossibleRatioCount += 1;
          stageState = 'impossible';
          stageNote = reason;
          chainBroken = true;
        } else if (chainBroken) {
          // Upstream stage already violated cohort sequence or baseline was zero/missing
          if (prevStage.count === 0) {
            stepRatio = disabledRatio(
              'zero_denominator',
              `Step conversion disabled: ${prevStage.label} is 0 (cannot divide by zero).`
            );
          } else {
            stepRatio = disabledRatio(
              'upstream_broken',
              `Step conversion disabled: an earlier stage broke same-cohort limits.`
            );
          }
          if (baseStage.parsed.valid && baseStage.count > 0 && stage.count <= baseStage.count && impossibleRatioCount === 0 && missingOrInvalidCount === 0) {
            // Valid cumulative 0% after a 0-count intermediate stage
            cumulativeRatio = validRatio(stage.count, baseStage.count);
            stageNote = `${prevStage.label} is 0, so step conversion is disabled; share of starting visits remains ${cumulativeRatio.formatted}.`;
          } else {
            cumulativeRatio = disabledRatio(
              'upstream_broken',
              'Share of visits disabled because an earlier cohort stage is missing, zero or impossible.'
            );
            stageNote = cumulativeRatio.reason;
          }
        } else if (prevStage.count === 0) {
          stepRatio = disabledRatio(
            'zero_denominator',
            `Step conversion disabled: ${prevStage.label} is 0 (cannot divide by zero).`
          );
          cumulativeRatio = validRatio(stage.count, baseStage.count);
          stageState = 'zero_denominator';
          stageNote = `Cannot compute step conversion from 0 ${prevStage.label.toLowerCase()}.`;
          chainBroken = true;
        } else {
          stepRatio = validRatio(stage.count, prevStage.count);
          cumulativeRatio = validRatio(stage.count, baseStage.count);
          const dropOff = prevStage.count - stage.count;
          stageNote = `${formatCount(dropOff)} did not progress from ${prevStage.label.toLowerCase()}.`;
        }
      }

      if (stepRatio.status === 'disabled') disabledRatioCount += 1;
      if (cumulativeRatio.status === 'disabled') disabledRatioCount += 1;

      let barWidthPct = 0;
      let showCohortBar = false;
      if (
        isSameCohort &&
        stage.parsed.valid &&
        baseStage.parsed.valid &&
        baseStage.count > 0 &&
        stage.count <= baseStage.count &&
        stageState !== 'impossible' &&
        cumulativeRatio.status !== 'disabled'
      ) {
        barWidthPct = Math.max(0, Math.min(100, (stage.count / baseStage.count) * 100));
        showCohortBar = true;
      }

      return {
        key: stage.key,
        label: stage.label,
        shortLabel: stage.shortLabel,
        description: stage.description,
        count: stage.count,
        formattedCount: stage.formattedCount,
        validCount: stage.parsed.valid,
        stepRatio,
        cumulativeRatio,
        barWidthPct: Number(barWidthPct.toFixed(1)),
        showCohortBar,
        stageState,
        stageNote
      };
    });

    let integrityStatus = 'valid';
    let integrityTitle = 'Same-cohort conversion verified';
    let integrityMessage = 'All stages track the same starting cohort monotonically from Visits to Return visits.';

    if (basis === COUNTING_BASES.UNRELATED_EVENTS) {
      integrityStatus = 'unrelated';
      integrityTitle = 'Unrelated event counts — conversion ratios disabled';
      integrityMessage = 'These counts are separate aggregate event totals across mixed visitors and repeat actions. Conversion rates and cohort bars are disabled while raw counts remain visible.';
    } else if (!isSameCohort) {
      integrityStatus = 'unverified';
      integrityTitle = basis === 'missing'
        ? 'Counting basis missing — conversion ratios disabled'
        : 'Unknown counting basis — conversion ratios disabled';
      integrityMessage = 'Explicit same-cohort evidence is required before showing conversion percentages or cohort bars. Raw aggregate counts remain visible.';
    } else if (impossibleRatioCount > 0) {
      integrityStatus = 'impossible';
      integrityTitle = 'Impossible cohort ratios detected and disabled';
      integrityMessage = 'One or more downstream stages exceed an earlier stage (above 100%). Affected conversion ratios are disabled until cohort matching is corrected.';
    } else if (missingOrInvalidCount > 0 || !baseStage.parsed.valid || baseStage.count === 0) {
      integrityStatus = 'incomplete';
      integrityTitle = 'Incomplete or zero-baseline cohort';
      integrityMessage = 'One or more aggregate counts are missing, invalid or zero. Affected ratios are disabled instead of fabricating 0% or dividing by zero.';
    } else if (baseStage.count < SMALL_COHORT_THRESHOLD) {
      integrityStatus = 'small_sample';
      integrityTitle = 'Same-cohort conversion · Small sample caution';
      integrityMessage = `Cohort has ${formatCount(baseStage.count)} starting visits (below ${SMALL_COHORT_THRESHOLD}). Percentages are shown with caution.`;
    }

    const overallRetention = evaluatedStages[3].cumulativeRatio;
    const toolOpenRate = evaluatedStages[1].stepRatio;
    const watchlistActivationRate = evaluatedStages[2].cumulativeRatio;

    return {
      id: source.id || 'custom',
      name: source.name || 'Custom aggregate check',
      periodLabel: source.periodLabel || 'Synthetic local input',
      countingBasis: basis,
      isSameCohort,
      windowNote: source.windowNote || '',
      smallSample: isSameCohort && baseStage.parsed.valid && baseStage.count > 0 && baseStage.count < SMALL_COHORT_THRESHOLD,
      integrityStatus,
      integrityTitle,
      integrityMessage,
      impossibleRatioCount,
      missingOrInvalidCount,
      disabledRatioCount,
      summary: {
        visits: evaluatedStages[0].formattedCount,
        toolOpenRate,
        watchlistActivationRate,
        overallRetention
      },
      stages: evaluatedStages
    };
  }

  return {
    FUNNEL_STAGES,
    COUNTING_BASES,
    SMALL_COHORT_THRESHOLD,
    SYNTHETIC_DATASETS,
    parseAggregateCount,
    formatCount,
    formatPct,
    evaluateFunnel
  };
}));
