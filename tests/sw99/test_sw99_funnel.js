'use strict';

const assert = require('node:assert/strict');
const {
  COUNTING_BASES,
  SYNTHETIC_DATASETS,
  evaluateFunnel,
  parseAggregateCount
} = require('../../admin-funnel/funnel-model.js');

function runTests() {
  // 1. Valid same-cohort baseline fixture
  const baseline = SYNTHETIC_DATASETS.find((d) => d.id === 'cohort-baseline');
  assert.ok(baseline, 'baseline dataset should exist');
  const baselineSnapshot = JSON.stringify(baseline);
  const res1 = evaluateFunnel(baseline);

  assert.equal(res1.isSameCohort, true);
  assert.equal(res1.integrityStatus, 'valid');
  assert.equal(res1.disabledRatioCount, 0);
  assert.equal(res1.impossibleRatioCount, 0);
  assert.equal(res1.stages[0].formattedCount, '1,200');
  assert.equal(res1.stages[0].cumulativeRatio.formatted, '100.0%');
  assert.equal(res1.stages[1].stepRatio.formatted, '65.0%');
  assert.equal(res1.stages[1].cumulativeRatio.formatted, '65.0%');
  assert.equal(res1.stages[2].stepRatio.formatted, '30.0%');
  assert.equal(res1.stages[2].cumulativeRatio.formatted, '19.5%');
  assert.equal(res1.stages[3].stepRatio.formatted, '50.0%');
  assert.equal(res1.stages[3].cumulativeRatio.formatted, '9.8%');
  assert.equal(JSON.stringify(baseline), baselineSnapshot, 'input fixture must not be mutated');

  // 2. Unrelated event counts fixture disables all conversion ratios
  const unrelated = SYNTHETIC_DATASETS.find((d) => d.id === 'unrelated-events');
  const res2 = evaluateFunnel(unrelated);
  assert.equal(res2.isSameCohort, false);
  assert.equal(res2.integrityStatus, 'unrelated');
  assert.equal(res2.disabledRatioCount, 8);
  for (const stage of res2.stages) {
    assert.equal(stage.stepRatio.status, 'disabled');
    assert.equal(stage.stepRatio.code, 'unrelated_events');
    assert.equal(stage.cumulativeRatio.status, 'disabled');
    assert.equal(stage.cumulativeRatio.code, 'unrelated_events');
  }

  // 3. Even if unrelated event counts happen to decrease monotonically, ratios remain disabled
  const res3 = evaluateFunnel({
    countingBasis: COUNTING_BASES.UNRELATED_EVENTS,
    counts: { visits: 1000, toolOpens: 500, firstWatchlistSave: 200, returnVisits: 100 }
  });
  assert.equal(res3.integrityStatus, 'unrelated');
  assert.equal(res3.disabledRatioCount, 8);

  // 4. Corrupted same-cohort fixture with >100% ratios disables impossible ratios
  const impossible = SYNTHETIC_DATASETS.find((d) => d.id === 'impossible-cohort');
  const res4 = evaluateFunnel(impossible);
  assert.equal(res4.integrityStatus, 'impossible');
  assert.equal(res4.impossibleRatioCount, 2);
  assert.equal(res4.stages[1].stepRatio.status, 'disabled');
  assert.equal(res4.stages[1].stepRatio.code, 'impossible_ratio');
  assert.equal(res4.stages[1].cumulativeRatio.status, 'disabled');
  assert.equal(res4.stages[2].stepRatio.status, 'disabled');
  assert.equal(res4.stages[3].stepRatio.status, 'disabled');
  assert.equal(res4.stages[3].stepRatio.code, 'impossible_ratio');

  // 5. Partial late-stage impossible ratio preserves earlier valid steps and disables only affected stage
  const res5 = evaluateFunnel({
    countingBasis: COUNTING_BASES.SAME_COHORT,
    counts: { visits: 1000, toolOpens: 600, firstWatchlistSave: 200, returnVisits: 250 }
  });
  assert.equal(res5.integrityStatus, 'impossible');
  assert.equal(res5.stages[1].stepRatio.formatted, '60.0%');
  assert.equal(res5.stages[2].stepRatio.formatted, '33.3%');
  assert.equal(res5.stages[2].cumulativeRatio.formatted, '20.0%');
  assert.equal(res5.stages[3].stepRatio.status, 'disabled');
  assert.equal(res5.stages[3].stepRatio.code, 'impossible_ratio');
  assert.equal(res5.stages[3].cumulativeRatio.status, 'disabled');

  // 6. Zero intermediate stage (85 -> 0 -> 0 -> 0): no division by zero
  const res6 = evaluateFunnel({
    countingBasis: COUNTING_BASES.SAME_COHORT,
    counts: { visits: 85, toolOpens: 0, firstWatchlistSave: 0, returnVisits: 0 }
  });
  assert.equal(res6.integrityStatus, 'valid');
  assert.equal(res6.stages[1].stepRatio.formatted, '0.0%');
  assert.equal(res6.stages[1].cumulativeRatio.formatted, '0.0%');
  assert.equal(res6.stages[2].stepRatio.status, 'disabled');
  assert.equal(res6.stages[2].stepRatio.code, 'zero_denominator');
  assert.equal(res6.stages[2].cumulativeRatio.formatted, '0.0%');
  assert.equal(res6.stages[3].stepRatio.status, 'disabled');
  assert.equal(res6.stages[3].cumulativeRatio.formatted, '0.0%');

  // 7. Zero visits baseline disables ratios and detects >0 downstream as impossible
  const res7 = evaluateFunnel({
    countingBasis: COUNTING_BASES.SAME_COHORT,
    counts: { visits: 0, toolOpens: 5, firstWatchlistSave: 0, returnVisits: 0 }
  });
  assert.equal(res7.integrityStatus, 'impossible');
  assert.equal(res7.stages[0].stepRatio.status, 'disabled');
  assert.equal(res7.stages[1].stepRatio.code, 'impossible_ratio');

  // 8. Missing, negative, decimal and non-numeric inputs are rejected cleanly
  assert.equal(parseAggregateCount(null).status, 'missing');
  assert.equal(parseAggregateCount('').status, 'missing');
  assert.equal(parseAggregateCount(-1).status, 'invalid');
  assert.equal(parseAggregateCount(12.5).status, 'invalid');
  assert.equal(parseAggregateCount('abc').status, 'invalid');
  assert.equal(parseAggregateCount(Number.NaN).status, 'invalid');
  assert.equal(parseAggregateCount('120').value, 120);

  const edge = SYNTHETIC_DATASETS.find((d) => d.id === 'zero-and-missing');
  const res8 = evaluateFunnel(edge);
  assert.equal(res8.integrityStatus, 'incomplete');
  assert.equal(res8.stages[2].formattedCount, 'Missing');
  assert.equal(res8.stages[2].stepRatio.status, 'disabled');
  assert.equal(res8.stages[3].cumulativeRatio.status, 'disabled');

  const resNeg = evaluateFunnel({
    countingBasis: COUNTING_BASES.SAME_COHORT,
    counts: { visits: 100, toolOpens: -5, firstWatchlistSave: 10, returnVisits: 5 }
  });
  assert.equal(resNeg.integrityStatus, 'incomplete');
  assert.equal(resNeg.stages[1].formattedCount, 'Invalid');
  assert.equal(resNeg.stages[1].stepRatio.status, 'disabled');

  // 9. Small sample caution
  const resSmall = evaluateFunnel({
    countingBasis: COUNTING_BASES.SAME_COHORT,
    counts: { visits: 24, toolOpens: 12, firstWatchlistSave: 6, returnVisits: 3 }
  });
  assert.equal(resSmall.smallSample, true);
  assert.equal(resSmall.integrityStatus, 'small_sample');
  assert.equal(resSmall.stages[3].cumulativeRatio.formatted, '12.5%');

  console.log('SW-99 unit tests passed (9 test groups)');
}

runTests();
