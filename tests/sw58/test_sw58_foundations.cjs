'use strict';

const assert = require('assert');
const F = require('../../academy-foundations.js');

let passed = 0;
function check(name, fn) {
    fn();
    passed += 1;
}

// 1. Structure & curriculum coverage
check('At least 12 lessons with unique IDs and sequential orders', () => {
    assert(F.LESSONS.length >= 12, `Expected >= 12 lessons, got ${F.LESSONS.length}`);
    assert.strictEqual(F.LESSONS.length, 12);
    const ids = new Set();
    F.LESSONS.forEach((l, idx) => {
        assert(!ids.has(l.id), `Duplicate lesson ID ${l.id}`);
        ids.add(l.id);
        assert.strictEqual(l.order, idx + 1);
        assert(l.title && l.summary);
        assert([1, 2, 3].includes(l.level));
        assert.strictEqual(l.levelLabel, F.LEVEL_LABELS[l.level]);
    });
});

check('All six required topics covered with at least 2 lessons each', () => {
    const required = ['Budgeting', 'Saving', 'Debt', 'Inflation', 'Returns', 'Diversification'];
    for (const topic of required) {
        const count = F.LESSONS.filter(l => l.topic === topic).length;
        assert(count >= 2, `Expected >= 2 lessons for ${topic}, got ${count}`);
    }
});

check('Three stages span graduated difficulty (Level 1 -> Level 3)', () => {
    assert.strictEqual(F.STAGES.length, 3);
    const stageIds = F.STAGES.map(s => s.id);
    for (const sid of stageIds) {
        assert(F.LESSONS.some(l => l.stage === sid), `Empty stage ${sid}`);
    }
    const maxStage1 = Math.max(...F.LESSONS.filter(l => l.stage === 'basics').map(l => l.level));
    const maxStage3 = Math.max(...F.LESSONS.filter(l => l.stage === 'wealth').map(l => l.level));
    assert(maxStage3 > maxStage1, 'Stage 3 should reach a higher difficulty level than Stage 1');
});

check('Every lesson has 3 graduated questions with unique options and worked feedback', () => {
    const qIds = new Set();
    const bannedUS = /\b(color|analyze|percent|dollars?|checkbook|checking account)\b|\$/i;
    for (const l of F.LESSONS) {
        assert.strictEqual(l.questions.length, 3, `${l.id} should have 3 questions`);
        assert.deepStrictEqual(
            l.questions.map(q => q.difficulty),
            ['Warm-up', 'Worked', 'Applied'],
            `${l.id} should progress Warm-up -> Worked -> Applied`
        );
        for (const q of l.questions) {
            assert(!qIds.has(q.id), `Duplicate question ID ${q.id}`);
            qIds.add(q.id);
            assert.strictEqual(q.choices.length, 3, `${q.id} should have 3 choices`);
            assert.strictEqual(new Set(q.choices).size, 3, `${q.id} has duplicate choices: ${q.choices}`);
            assert(q.choices.every(c => typeof c === 'string' && c.trim().length > 0));
            assert(q.hint && q.hint.trim().length > 10, `${q.id} missing hint`);
            assert(Array.isArray(q.steps) && q.steps.length >= 2, `${q.id} needs >= 2 worked steps`);
            assert(q.takeaway && q.takeaway.trim().length > 10, `${q.id} missing takeaway`);
            assert(Array.isArray(q.facts) && q.facts.length >= 2, `${q.id} missing facts`);

            const combined = [q.title, q.hint, q.takeaway, ...q.choices, ...q.steps].join(' ');
            assert(!bannedUS.test(combined), `Non-UK wording or $ found in ${q.id}: ${combined.match(bannedUS)?.[0]}`);
        }
    }
});

// 2. Formatting & independent math checks for every single calculation
const C = F.CALC;
check('UK currency and percentage formatting', () => {
    assert.strictEqual(C.pounds(450), '£450');
    assert.strictEqual(C.pounds(1250), '£1,250');
    assert.strictEqual(C.pounds(21.1), '£21.10');
    assert.strictEqual(C.pounds(909.09), '£909.09');
    assert.strictEqual(C.pounds(-100), '−£100');
    assert.strictEqual(C.pct(-12), '−12%');
    assert.strictEqual(C.pct(2, 0, true), '+2%');
    assert.strictEqual(C.pct(5.882, 1), '5.9%');
});

check('Budgeting calculations match independent values', () => {
    assert.strictEqual(C.netPayLeft(2000, 1250, 300), 450);
    assert.strictEqual(C.fiftyThirtyTwenty(2400, 0.2), 480);
    assert.strictEqual(C.sinkingFundMonthly(720), 60);
    assert.strictEqual(C.netCashFlow(2100, 1380, 820), -100);
    assert.strictEqual(C.annualSavings(14.99, 10.01), 300);
    assert.strictEqual(C.wantsCutNeeded(2500, 1500, 150, 650, 300), 100);
});

check('Saving calculations match independent values', () => {
    assert.strictEqual(C.emergencyTarget(1400, 3), 4200);
    assert.strictEqual(C.runwayMonths(3600, 1200), 3);
    assert.strictEqual(C.monthsToTarget(4500, 1500, 250), 12);
    assert.strictEqual(C.simpleInterest(5000, 0.04), 200);
    assert.strictEqual(C.tieredInterest(5000, 2000, 0.05, 0.02), 160);
    assert.strictEqual(C.tieredInterest(1500, 2000, 0.05, 0.02), 75);
    assert.strictEqual(C.twoDepositCompound(100, 0.1), 231);
});

check('Debt calculations match independent values', () => {
    assert.strictEqual(C.monthlyInterestApprox(1200, 0.02), 24);
    assert.strictEqual(C.balanceReduction(100, 24), 76);
    assert.strictEqual(C.instalmentExtra(900, 12, 85), 120);
    assert.strictEqual(C.debtVsSavingNet(1000, 0.20, 0.04), 160);
    assert.strictEqual(C.monthTwoInterestSaved(100, 0.02, 0.01), 1);
});

check('Inflation calculations match independent values', () => {
    assert.strictEqual(C.inflatedPrice(80, 0.05), 84);
    assert.strictEqual(C.purchasingPower(1000, 0.10), 909.09);
    assert.strictEqual(C.cumulativeInflation(0.04, 0.05), 9.2);
    assert.strictEqual(C.realReturnApprox(0.04, 0.03), 1);
    assert.strictEqual(C.realReturnExact(0.10, 0.10), 0);
    assert.strictEqual(C.realReturnExact(0.08, 0.02), 5.9);
});

check('Returns & volatility calculations match independent values', () => {
    assert.strictEqual(C.totalReturnPct(100, 106, 4), 10);
    assert.strictEqual(C.feeGapOneYear(10000, 0.012, 0.002), 100);
    assert.strictEqual(C.compoundFeeGap(1000, 0.06, 0.05, 2), 21.1);
    assert.strictEqual(C.twoStepValue(1000, -0.20, 0.20), 960);
    assert.strictEqual(C.recoveryNeededPct(0.50), 100);
    assert.deepStrictEqual(C.twoPeriodCompare(100, 0.40, -0.20, 0.08, 0.08), {
        valA: 112,
        valB: 116.64,
        diff: 4.64
    });
});

check('Diversification & rebalancing calculations match independent values', () => {
    assert.strictEqual(C.weightedReturnPct([[0.5, 10], [0.5, -6]]), 2);
    assert.strictEqual(C.singleImpactPct(0.20, 50), 10);
    assert.strictEqual(C.weightedReturnPct([[0.2, -100], [0.8, 10]]), -12);
    assert.deepStrictEqual(C.rebalancedSharesPct(6000, 0.25, 4000), {
        newShares: 7500,
        total: 11500,
        weightPct: 65
    });
    assert.deepStrictEqual(C.rebalanceMove(6000, 0.25, 4000, 0.60), {
        newShares: 7500,
        total: 11500,
        targetShares: 6900,
        move: 600
    });
});

check('Every question choices[0] matches expected computed answer text', () => {
    const expected = {
        'budget-1-q1': '£450',
        'budget-1-q2': '£480',
        'budget-1-q3': '£60',
        'budget-2-q1': '−£100',
        'budget-2-q2': '£300',
        'budget-2-q3': 'Cut wants by £100',
        'saving-1-q1': '£4,200',
        'saving-1-q2': '3 months',
        'saving-1-q3': '12 months',
        'saving-2-q1': '£200',
        'saving-2-q2': '£160',
        'saving-2-q3': '£231',
        'debt-1-q1': '£24',
        'debt-1-q2': '£76',
        'debt-1-q3': '£120',
        'debt-2-q1': 'Card A (22% APR)',
        'debt-2-q2': '£160',
        'debt-2-q3': '£1',
        'inflation-1-q1': '£84',
        'inflation-1-q2': '£909.09',
        'inflation-1-q3': '9.2%',
        'inflation-2-q1': '1%',
        'inflation-2-q2': '0%',
        'inflation-2-q3': '5.9%',
        'returns-1-q1': '10%',
        'returns-1-q2': '£100',
        'returns-1-q3': '£21.10',
        'returns-2-q1': '£960',
        'returns-2-q2': '100%',
        'returns-2-q3': 'Asset Y by £4.64',
        'diversify-1-q1': '+2%',
        'diversify-1-q2': '10%',
        'diversify-1-q3': '−12%',
        'diversify-2-q1': 'Their holdings overlap and tend to fall together',
        'diversify-2-q2': '65%',
        'diversify-2-q3': '£600'
    };
    const allIds = Object.keys(expected);
    assert.strictEqual(allIds.length, 36);
    for (const qId of allIds) {
        const info = F.getQuestion(qId);
        assert(info, `Missing question ${qId}`);
        assert.strictEqual(info.question.choices[0], expected[qId], `Mismatch on ${qId}`);
    }
});

// 3. Sanitiser & defensive state handling
check('sanitiseFoundations rejects corrupt inputs safely', () => {
    for (const bad of [null, undefined, 'str', 42, [], { completed: [], mistakes: 'x', resume: [] }]) {
        assert.deepStrictEqual(F.sanitiseFoundations(bad), { completed: {}, mistakes: [], resume: null });
    }
});

check('sanitiseFoundations filters unknown IDs, bad steps, dupes, and clamps caps', () => {
    const tooMany = Array.from({ length: 50 }, (_, i) => ({
        qId: F.LESSONS[i % 12].questions[Math.floor(i / 12) % 3].id,
        lastChosen: 'x'.repeat(200),
        wrongCount: -5,
        day: 'bad'
    }));
    tooMany.unshift({ qId: 'not-real', lastChosen: '£0' });
    const out = F.sanitiseFoundations({
        completed: {
            'budget-1': { day: 20450, xp: 9999, best: 99, attempts: 0 },
            'saving-1': true,
            '__proto__': { day: 1, best: 3, attempts: 1 },
            'unknown-lesson': { day: 20450, best: 3, attempts: 1 }
        },
        mistakes: tooMany,
        resume: {
            lessonId: 'debt-1',
            step: 2,
            correct: 9,
            wrongIds: ['debt-1-q1', 'budget-1-q1', 'debt-1-q1'],
            wrongChoices: { 'debt-1-q1': '£288', 'budget-1-q1': '£750' },
            updatedDay: 20450
        }
    });
    assert.deepStrictEqual(Object.keys(out.completed).sort(), ['budget-1', 'saving-1']);
    assert.strictEqual(out.completed['budget-1'].xp, 10);
    assert.strictEqual(out.completed['budget-1'].best, 3);
    assert.strictEqual(out.completed['budget-1'].attempts, 1);
    assert(out.mistakes.length <= F.MAX_MISTAKES);
    assert(out.mistakes.every(m => m.qId !== 'not-real'));
    assert(out.mistakes.every(m => m.lastChosen.length <= 140 && m.wrongCount >= 1 && m.day === 0));
    assert.strictEqual(new Set(out.mistakes.map(m => m.qId)).size, out.mistakes.length);
    assert.deepStrictEqual(out.resume, {
        lessonId: 'debt-1',
        step: 2,
        correct: 2,
        wrongIds: ['debt-1-q1'],
        wrongChoices: { 'debt-1-q1': '£288' },
        updatedDay: 20450
    });
});

check('sanitiseFoundations rejects out-of-range resume steps and unknown lessons', () => {
    assert.strictEqual(F.sanitiseFoundations({ resume: { lessonId: 'budget-1', step: 3 } }).resume, null);
    assert.strictEqual(F.sanitiseFoundations({ resume: { lessonId: 'budget-1', step: -1 } }).resume, null);
    assert.strictEqual(F.sanitiseFoundations({ resume: { lessonId: 'fake', step: 0 } }).resume, null);
});

console.log(`SW-58 Node suite: ${passed} / ${passed} checks PASSED`);
