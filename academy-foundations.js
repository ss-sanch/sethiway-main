(function (root, factory) {
    'use strict';
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) root.SethiFoundations = api;
})(typeof window !== 'undefined' ? window : null, function () {
    'use strict';

    const round2 = x => Math.round((Number(x) + Number.EPSILON) * 100) / 100;
    const round1 = x => Math.round((Number(x) + Number.EPSILON) * 10) / 10;

    function pounds(x) {
        const n = round2(x);
        const sign = n < 0 ? '−' : '';
        const abs = Math.abs(n);
        const formatted = abs.toLocaleString('en-GB', {
            minimumFractionDigits: Number.isInteger(abs) ? 0 : 2,
            maximumFractionDigits: 2
        });
        return sign + '£' + formatted;
    }

    function pct(x, dp = 0, showPlus = false) {
        const factor = 10 ** dp;
        const n = Math.round((Number(x) + Number.EPSILON) * factor) / factor;
        const sign = n < 0 ? '−' : (showPlus && n > 0 ? '+' : '');
        const body = Math.abs(n).toFixed(dp);
        return sign + body + '%';
    }

    const CALC = {
        pounds,
        pct,
        netPayLeft: (pay, essentials, savings) => round2(pay - essentials - savings),
        fiftyThirtyTwenty: (pay, share) => round2(pay * share),
        sinkingFundMonthly: (annualBill) => round2(annualBill / 12),
        netCashFlow: (income, fixedCosts, variableCosts) => round2(income - fixedCosts - variableCosts),
        annualSavings: (subA, subB) => round2((subA + subB) * 12),
        wantsCutNeeded: (income, fixedCosts, sinkingFund, wants, targetSavings) =>
            round2(wants - (income - fixedCosts - sinkingFund - targetSavings)),
        emergencyTarget: (essentialsMonthly, months) => round2(essentialsMonthly * months),
        runwayMonths: (savings, essentialsMonthly) => round1(savings / essentialsMonthly),
        monthsToTarget: (target, current, monthlySave) => Math.ceil((target - current) / monthlySave),
        simpleInterest: (principal, rate) => round2(principal * rate),
        tieredInterest: (balance, cap, highRate, lowRate) =>
            round2(Math.min(balance, cap) * highRate + Math.max(0, balance - cap) * lowRate),
        twoDepositCompound: (deposit, rate) =>
            round2(deposit * (1 + rate) ** 2 + deposit * (1 + rate)),
        monthlyInterestApprox: (balance, monthlyRate) => round2(balance * monthlyRate),
        balanceReduction: (payment, interest) => round2(payment - interest),
        instalmentExtra: (cashPrice, months, monthlyPayment) => round2(months * monthlyPayment - cashPrice),
        debtVsSavingNet: (amount, debtRate, savingsRate) => round2(amount * (debtRate - savingsRate)),
        monthTwoInterestSaved: (extra, highMonthlyRate, lowMonthlyRate) =>
            round2(extra * (highMonthlyRate - lowMonthlyRate)),
        inflatedPrice: (price, rate) => round2(price * (1 + rate)),
        purchasingPower: (amount, rate) => round2(amount / (1 + rate)),
        cumulativeInflation: (r1, r2) => round1(((1 + r1) * (1 + r2) - 1) * 100),
        realReturnApprox: (nominal, inflation) => round1((nominal - inflation) * 100),
        realReturnExact: (nominal, inflation) => round1(((1 + nominal) / (1 + inflation) - 1) * 100),
        totalReturnPct: (buy, end, dividend) => round1(((end - buy + dividend) / buy) * 100),
        feeGapOneYear: (start, highFee, lowFee) => round2(start * (highFee - lowFee)),
        compoundFeeGap: (start, highNetRate, lowNetRate, years) =>
            round2(start * (1 + highNetRate) ** years - start * (1 + lowNetRate) ** years),
        twoStepValue: (start, r1, r2) => round2(start * (1 + r1) * (1 + r2)),
        recoveryNeededPct: (dropRate) => round1((1 / (1 - dropRate) - 1) * 100),
        twoPeriodCompare: (start, a1, a2, b1, b2) => {
            const valA = round2(start * (1 + a1) * (1 + a2));
            const valB = round2(start * (1 + b1) * (1 + b2));
            return { valA, valB, diff: round2(valB - valA) };
        },
        weightedReturnPct: (weightsAndReturns) =>
            round1(weightsAndReturns.reduce((sum, [w, r]) => sum + w * r, 0)),
        singleImpactPct: (weight, dropPct) => round1(weight * dropPct),
        rebalancedSharesPct: (shares, sharesReturn, bonds) => {
            const newShares = round2(shares * (1 + sharesReturn));
            const total = round2(newShares + bonds);
            return { newShares, total, weightPct: Math.round((newShares / total) * 100) };
        },
        rebalanceMove: (shares, sharesReturn, bonds, targetShareWeight) => {
            const newShares = round2(shares * (1 + sharesReturn));
            const total = round2(newShares + bonds);
            const targetShares = round2(total * targetShareWeight);
            return { newShares, total, targetShares, move: round2(newShares - targetShares) };
        }
    };

    const STAGES = [
        {
            id: 'basics',
            title: 'Stage 1 · Money basics',
            subtitle: 'Plan monthly spending and build a resilient cash buffer.',
            levelRange: 'Level 1'
        },
        {
            id: 'costs',
            title: 'Stage 2 · Debt & prices',
            subtitle: 'Spot the true cost of borrowing and protect purchasing power.',
            levelRange: 'Level 2'
        },
        {
            id: 'wealth',
            title: 'Stage 3 · Growing & protecting',
            subtitle: 'Measure real returns, tame volatility and avoid concentration.',
            levelRange: 'Level 2–3'
        }
    ];

    const TOPICS = [
        { id: 'Budgeting', pen: '#017c60', wash: '#ccfae7', path: 'M4 6h16M4 12h16M4 18h10M18 16v4M16 18h4' },
        { id: 'Saving', pen: '#117469', wash: '#d0f7f2', path: 'M12 3v18M8 7h6a3 3 0 0 1 0 6H9a3 3 0 0 0 0 6h7' },
        { id: 'Debt', pen: '#ac3950', wash: '#ffe2e9', path: 'M3 7h18v10H3zM3 11h18M7 14h4' },
        { id: 'Inflation', pen: '#a15406', wash: '#ffedbb', path: 'M4 18L10 12L14 15L20 7M15 7h5v5' },
        { id: 'Returns', pen: '#2457d6', wash: '#deebff', path: 'M4 19V5M4 19h16M8 15v-4M13 15V9M18 15V6' },
        { id: 'Diversification', pen: '#693ad1', wash: '#ebe3ff', path: 'M12 3a9 9 0 1 0 9 9h-9zM15 3.5A9 9 0 0 1 20.5 9H15z' }
    ];

    const LEVEL_LABELS = {
        1: 'Level 1 · Starter',
        2: 'Level 2 · Intermediate',
        3: 'Level 3 · Applied'
    };

    const q = (id, difficulty, title, facts, hint, choices, steps, takeaway, friend = 'pip') => ({
        id,
        difficulty,
        title,
        facts,
        hint,
        choices,
        steps,
        takeaway,
        friend
    });

    // Build all 12 lessons from verified calculations. choices[0] is always the correct option.
    function buildLessons() {
        const b1q1 = CALC.netPayLeft(2000, 1250, 300);
        const b1q2 = CALC.fiftyThirtyTwenty(2400, 0.2);
        const b1q3 = CALC.sinkingFundMonthly(720);

        const b2q1 = CALC.netCashFlow(2100, 1380, 820);
        const b2q2 = CALC.annualSavings(14.99, 10.01);
        const b2q3 = CALC.wantsCutNeeded(2500, 1500, 150, 650, 300);

        const s1q1 = CALC.emergencyTarget(1400, 3);
        const s1q2 = CALC.runwayMonths(3600, 1200);
        const s1q3 = CALC.monthsToTarget(4500, 1500, 250);

        const s2q1 = CALC.simpleInterest(5000, 0.04);
        const s2q2 = CALC.tieredInterest(5000, 2000, 0.05, 0.02);
        const s2q3 = CALC.twoDepositCompound(100, 0.1);

        const d1q1 = CALC.monthlyInterestApprox(1200, 0.02);
        const d1q2 = CALC.balanceReduction(100, d1q1);
        const d1q3 = CALC.instalmentExtra(900, 12, 85);

        const d2q2 = CALC.debtVsSavingNet(1000, 0.20, 0.04);
        const d2q3 = CALC.monthTwoInterestSaved(100, 0.02, 0.01);

        const i1q1 = CALC.inflatedPrice(80, 0.05);
        const i1q2 = CALC.purchasingPower(1000, 0.10);
        const i1q3 = CALC.cumulativeInflation(0.04, 0.05);

        const i2q1 = CALC.realReturnApprox(0.04, 0.03);
        const i2q2 = CALC.realReturnExact(0.10, 0.10);
        const i2q3 = CALC.realReturnExact(0.08, 0.02);

        const r1q1 = CALC.totalReturnPct(100, 106, 4);
        const r1q2 = CALC.feeGapOneYear(10000, 0.012, 0.002);
        const r1q3 = CALC.compoundFeeGap(1000, 0.06, 0.05, 2);

        const r2q1 = CALC.twoStepValue(1000, -0.20, 0.20);
        const r2q2 = CALC.recoveryNeededPct(0.50);
        const r2q3 = CALC.twoPeriodCompare(100, 0.40, -0.20, 0.08, 0.08);

        const v1q1 = CALC.weightedReturnPct([[0.5, 10], [0.5, -6]]);
        const v1q2 = CALC.singleImpactPct(0.20, 50);
        const v1q3 = CALC.weightedReturnPct([[0.2, -100], [0.8, 10]]);

        const v2q2 = CALC.rebalancedSharesPct(6000, 0.25, 4000);
        const v2q3 = CALC.rebalanceMove(6000, 0.25, 4000, 0.60);

        return [
            {
                id: 'budget-1',
                order: 1,
                stage: 'basics',
                topic: 'Budgeting',
                level: 1,
                levelLabel: LEVEL_LABELS[1],
                minutes: 2,
                title: 'Needs, wants & monthly plans',
                summary: 'Split take-home pay across essentials, saving and flexible spending.',
                questions: [
                    q(
                        'budget-1-q1', 'Warm-up',
                        'After essentials and planned saving, how much is left for wants?',
                        [['Take-home pay', pounds(2000)], ['Essentials', pounds(1250)], ['Saving target', pounds(300)]],
                        'Pay yourself first by subtracting essentials and planned saving from take-home pay.',
                        [pounds(b1q1), pounds(750), pounds(550)],
                        [
                            'Subtract essentials: £2,000 − £1,250 = £750.',
                            'Subtract planned saving: £750 − £300 = £450.'
                        ],
                        'Treating saving as a fixed line item avoids relying on whatever happens to remain at month end.',
                        'pip'
                    ),
                    q(
                        'budget-1-q2', 'Worked',
                        'Using the 50/30/20 guide, how much goes to saving and extra debt payments?',
                        [['Monthly net pay', pounds(2400)], ['Guide split', '50% / 30% / 20%']],
                        'The 20% slice covers saving goals and extra debt reduction.',
                        [pounds(b1q2), pounds(720), pounds(1200)],
                        [
                            '10% of £2,400 is £240.',
                            'Double it for 20%: £240 × 2 = £480.'
                        ],
                        'The 50/30/20 split is a starting rule of thumb (£1,200 needs, £720 wants, £480 saving/debt), not a rigid law.',
                        'mint'
                    ),
                    q(
                        'budget-1-q3', 'Applied',
                        'How much should you set aside monthly for a £720 annual insurance bill?',
                        [['Annual bill', pounds(720)], ['Months to save', '12']],
                        'Divide an irregular yearly cost across 12 equal monthly amounts (a sinking fund).',
                        [pounds(b1q3), pounds(72), pounds(120)],
                        [
                            'Divide the annual bill by 12 months.',
                            '£720 ÷ 12 = £60 per month.'
                        ],
                        'Sinking funds turn predictable annual surprises into calm monthly budget items.',
                        'pip'
                    )
                ]
            },
            {
                id: 'budget-2',
                order: 2,
                stage: 'basics',
                topic: 'Budgeting',
                level: 2,
                levelLabel: LEVEL_LABELS[2],
                minutes: 2,
                title: 'Cash flow & budget gaps',
                summary: 'Measure net monthly cash flow and spot small recurring leaks.',
                questions: [
                    q(
                        'budget-2-q1', 'Warm-up',
                        'What is this household’s net monthly cash flow?',
                        [['Income', pounds(2100)], ['Fixed bills', pounds(1380)], ['Variable spend', pounds(820)]],
                        'Add all spending together and subtract it from monthly income.',
                        [pounds(b2q1), pounds(100), pounds(-200)],
                        [
                            'Total spending: £1,380 + £820 = £2,200.',
                            'Net cash flow: £2,100 − £2,200 = −£100.'
                        ],
                        'Negative cash flow means savings shrink or debt grows by £100 each month until income or spending shifts.',
                        'mint'
                    ),
                    q(
                        'budget-2-q2', 'Worked',
                        'Cancelling two unused subscriptions frees up how much over one year?',
                        [['Streaming', pounds(14.99) + '/mo'], ['App bundle', pounds(10.01) + '/mo']],
                        'Combine both monthly fees first, then multiply by 12 months.',
                        [pounds(b2q2), pounds(25), pounds(240)],
                        [
                            'Monthly total: £14.99 + £10.01 = £25.',
                            'Annual total: £25 × 12 = £300.'
                        ],
                        'Small monthly charges often feel harmless until you view their full annual cost.',
                        'pip'
                    ),
                    q(
                        'budget-2-q3', 'Applied',
                        'To raise monthly saving from £200 to £300, which cut to wants balances the budget?',
                        [['Income', pounds(2500)], ['Fixed + sinking', pounds(1650)], ['Current wants', pounds(650)]],
                        'Find how much remains after fixed costs, sinking fund and the new £300 saving target.',
                        [`Cut wants by ${pounds(b2q3)}`, 'Cut wants by £50', 'Cut wants by £200'],
                        [
                            'Available after £1,650 and £300 saving: £2,500 − £1,950 = £550.',
                            'Wants must fall from £650 to £550, a cut of £100.'
                        ],
                        'Raising saving works best when tied to one concrete spending line rather than guesswork.',
                        'mint'
                    )
                ]
            },
            {
                id: 'saving-1',
                order: 3,
                stage: 'basics',
                topic: 'Saving',
                level: 1,
                levelLabel: LEVEL_LABELS[1],
                minutes: 2,
                title: 'Emergency fund runway',
                summary: 'Size an accessible safety net around essential monthly bills.',
                questions: [
                    q(
                        'saving-1-q1', 'Warm-up',
                        'What is the target for a 3-month emergency fund covering essentials?',
                        [['Essentials / month', pounds(1400)], ['Wants / month', pounds(600)], ['Target cover', '3 months']],
                        'Emergency targets are usually based on core essentials, not flexible wants.',
                        [pounds(s1q1), pounds(6000), pounds(2800)],
                        [
                            'Use essentials only: £1,400 per month.',
                            'Multiply by 3 months: £1,400 × 3 = £4,200.'
                        ],
                        'In an income shock, discretionary spending can pause immediately; rent, utilities and food cannot.',
                        'pip'
                    ),
                    q(
                        'saving-1-q2', 'Worked',
                        'How many months of essential runway does this cash buffer cover?',
                        [['Easy-access cash', pounds(3600)], ['Essentials / month', pounds(1200)]],
                        'Divide total accessible savings by monthly essential bills.',
                        [`${s1q2} months`, '2 months', '4 months'],
                        [
                            'Runway = cash buffer ÷ essential monthly bills.',
                            '£3,600 ÷ £1,200 = 3 months.'
                        ],
                        'Measuring savings in months makes the goal easier to compare as living costs change.',
                        'mint'
                    ),
                    q(
                        'saving-1-q3', 'Applied',
                        'Ignoring interest, how long to finish a £4,500 target from £1,500 saved?',
                        [['Goal', pounds(4500)], ['Already saved', pounds(1500)], ['Monthly saving', pounds(250)]],
                        'Work out the remaining gap first, then divide by the monthly deposit.',
                        [`${s1q3} months`, '18 months', '6 months'],
                        [
                            'Remaining gap: £4,500 − £1,500 = £3,000.',
                            'Months required: £3,000 ÷ £250 = 12 months.'
                        ],
                        'Count what you already hold so a multi-month target stays realistic and motivating.',
                        'pip'
                    )
                ]
            },
            {
                id: 'saving-2',
                order: 4,
                stage: 'basics',
                topic: 'Saving',
                level: 2,
                levelLabel: LEVEL_LABELS[2],
                minutes: 3,
                title: 'Interest rates & regular deposits',
                summary: 'Compare idle cash, tiered savings rates and annual deposits.',
                questions: [
                    q(
                        'saving-2-q1', 'Warm-up',
                        'How much annual interest is missed by leaving £5,000 at 0% instead of 4%?',
                        [['Cash balance', pounds(5000)], ['Alternative rate', '4% simple']],
                        'Multiply the balance by the annual rate as a decimal (0.04).',
                        [pounds(s2q1), pounds(20), pounds(400)],
                        [
                            '4% of £5,000 = £5,000 × 0.04.',
                            'That equals £200 of forgone interest over one year.'
                        ],
                        'Keeping large idle balances in zero-interest current accounts quietly costs hundreds each year.',
                        'mint'
                    ),
                    q(
                        'saving-2-q2', 'Worked',
                        'A tiered account pays 5% on the first £2,000 and 2% above that. What is year-one interest on £5,000?',
                        [['Balance', pounds(5000)], ['First £2,000', '5%'], ['Above £2,000', '2%']],
                        'Split the balance into each band and calculate interest separately.',
                        [pounds(s2q2), pounds(250), pounds(100)],
                        [
                            'Band 1: £2,000 × 0.05 = £100.',
                            'Band 2: (£5,000 − £2,000) × 0.02 = £3,000 × 0.02 = £60.',
                            'Total interest: £100 + £60 = £160 (a 3.2% blended rate).'
                        ],
                        'Always check balance caps on headline savings rates so you judge the blended return accurately.',
                        'pip'
                    ),
                    q(
                        'saving-2-q3', 'Applied',
                        'You deposit £100 at the start of year 1 and £100 at the start of year 2 at 10% compound interest. Balance at end of year 2?',
                        [['Yearly deposit', pounds(100)], ['Annual rate', '10% compound'], ['Deposits made', 'Start of Y1 & Y2']],
                        'The first deposit compounds twice; the second deposit only earns interest during year 2.',
                        [pounds(s2q3), pounds(220), pounds(242)],
                        [
                            'Deposit 1 after two years: £100 × 1.10 × 1.10 = £121.',
                            'Deposit 2 after one year: £100 × 1.10 = £110.',
                            'Combined ending balance: £121 + £110 = £231.'
                        ],
                        'Earlier deposits spend longer compounding — each contribution starts its own clock.',
                        'mint'
                    )
                ]
            },
            {
                id: 'debt-1',
                order: 5,
                stage: 'costs',
                topic: 'Debt',
                level: 1,
                levelLabel: LEVEL_LABELS[1],
                minutes: 2,
                title: 'How borrowing costs add up',
                summary: 'See how monthly interest slows repayments and increases total cost.',
                questions: [
                    q(
                        'debt-1-q1', 'Warm-up',
                        'At roughly 2% interest per month, how much interest is added to a £1,200 card balance in month 1?',
                        [['Card balance', pounds(1200)], ['Monthly rate', '2% approx.']],
                        'Apply the monthly rate (2%), not the full annual rate (24%).',
                        [pounds(d1q1), pounds(288), pounds(12)],
                        [
                            '1% of £1,200 is £12.',
                            '2% of £1,200 is £24 added before any repayment.'
                        ],
                        'High annual APRs translate into steady monthly charges that silently erode every payment.',
                        'pip'
                    ),
                    q(
                        'debt-1-q2', 'Worked',
                        'With £24 of interest added this month, a £100 repayment reduces the £1,200 balance by how much?',
                        [['Repayment', pounds(100)], ['Interest charge', pounds(24)]],
                        'Interest is covered first; only the remainder reduces what you owe.',
                        [pounds(d1q2), pounds(100), pounds(124)],
                        [
                            'Principal paid down: £100 − £24 = £76.',
                            'New balance: £1,200 − £76 = £1,124.'
                        ],
                        'Paying only just above the monthly interest keeps debt hanging around for years.',
                        'mint'
                    ),
                    q(
                        'debt-1-q3', 'Applied',
                        'How much extra does buying a £900 sofa on 12 monthly payments of £85 cost overall?',
                        [['Cash price', pounds(900)], ['Instalment plan', '12 × £85']],
                        'Multiply the monthly payment by 12, then compare with the cash price.',
                        [pounds(d1q3), pounds(85), pounds(100)],
                        [
                            'Total paid on instalments: 12 × £85 = £1,020.',
                            'Extra finance cost: £1,020 − £900 = £120.'
                        ],
                        'Always compare total cash repaid rather than looking solely at whether a monthly figure fits.',
                        'pip'
                    )
                ]
            },
            {
                id: 'debt-2',
                order: 6,
                stage: 'costs',
                topic: 'Debt',
                level: 2,
                levelLabel: LEVEL_LABELS[2],
                minutes: 3,
                title: 'Payoff order & debt vs saving',
                summary: 'Use interest-rate comparisons to decide where each extra pound works hardest.',
                questions: [
                    q(
                        'debt-2-q1', 'Warm-up',
                        'Ignoring fees or promo deals, which balance costs the most interest per pound owed?',
                        [['Card A', '£1,000 at 22% APR'], ['Card B', '£2,000 at 9% APR'], ['Savings', '4% AER']],
                        'Focus on the percentage rate per pound, not the size of the total balance.',
                        ['Card A (22% APR)', 'Card B (9% APR)', 'Equal cost per pound'],
                        [
                            'Each £100 on Card A costs roughly £22 a year.',
                            'Each £100 on Card B costs roughly £9 a year.',
                            'Card A is more than twice as expensive per pound.'
                        ],
                        'The debt avalanche method directs spare repayments to the highest-APR balance first to cut total interest.',
                        'mint'
                    ),
                    q(
                        'debt-2-q2', 'Worked',
                        'After keeping an emergency buffer, clearing £1,000 of 20% debt instead of earning 4% savings saves how much net interest in one year?',
                        [['Spare cash', pounds(1000)], ['Debt rate', '20%'], ['Savings rate', '4%']],
                        'Compare the interest avoided on the debt with the interest you give up in savings.',
                        [pounds(d2q2), pounds(200), pounds(240)],
                        [
                            'Debt interest avoided: £1,000 × 0.20 = £200.',
                            'Savings interest forgone: £1,000 × 0.04 = £40.',
                            'Net yearly advantage: £200 − £40 = £160 (ignoring tax and compounding).'
                        ],
                        'Paying down expensive debt acts like a guaranteed, risk-free return equal to the borrowing rate.',
                        'pip'
                    ),
                    q(
                        'debt-2-q3', 'Applied',
                        'Putting an extra £100 towards Card A (2%/month) instead of Card B (1%/month) saves how much interest in the next month?',
                        [['Extra payment', pounds(100)], ['Card A rate', '2% / month'], ['Card B rate', '1% / month']],
                        'Multiply the moved £100 by the difference between the two monthly rates.',
                        [pounds(d2q3), pounds(2), pounds(12)],
                        [
                            'Rate gap per month: 2% − 1% = 1%.',
                            'Next-month interest saved: £100 × 0.01 = £1.'
                        ],
                        'Even small monthly differences compound over many months across larger credit card balances.',
                        'mint'
                    )
                ]
            },
            {
                id: 'inflation-1',
                order: 7,
                stage: 'costs',
                topic: 'Inflation',
                level: 1,
                levelLabel: LEVEL_LABELS[1],
                minutes: 2,
                title: 'Purchasing power & rising prices',
                summary: 'Translate percentage inflation into everyday basket costs and real value.',
                questions: [
                    q(
                        'inflation-1-q1', 'Warm-up',
                        'A grocery basket costs £80 today. After 5% inflation in one year, what does it cost?',
                        [['Today’s cost', pounds(80)], ['Annual inflation', '5%']],
                        'Multiply the starting price by 1.05 to apply a 5% rise.',
                        [pounds(i1q1), pounds(85), pounds(80.50)],
                        [
                            '5% of £80 is £80 × 0.05 = £4.',
                            'New basket price: £80 + £4 = £84.'
                        ],
                        'Inflation applies proportionally, so a 5% rise costs £4 on an £80 shop, not £5.',
                        'pip'
                    ),
                    q(
                        'inflation-1-q2', 'Worked',
                        'If prices jump 10%, what is £1,000 of idle cash worth in today’s purchasing power?',
                        [['Cash held', pounds(1000)], ['Price rise', '10%']],
                        'Divide by 1.10 rather than simply subtracting 10%.',
                        [pounds(i1q2), pounds(900), pounds(1100)],
                        [
                            'Something costing £100 today costs £110 after 10% inflation.',
                            '£1,000 buys £1,000 ÷ 1.10 ≈ £909.09 worth of today’s goods.'
                        ],
                        'Subtracting 10% gives £900, slightly overstating the loss; dividing by (1 + inflation) is exact.',
                        'mint'
                    ),
                    q(
                        'inflation-1-q3', 'Applied',
                        'With 4% inflation in year 1 and 5% in year 2, what is the cumulative two-year price rise?',
                        [['Year 1 inflation', '4%'], ['Year 2 inflation', '5%']],
                        'Inflation compounds on top of higher prices: multiply 1.04 by 1.05.',
                        [pct(i1q3, 1), '9.0%', '20.0%'],
                        [
                            'Combined price index: 1.04 × 1.05 = 1.092.',
                            'Subtract 1 and convert to %: 9.2% cumulative rise.'
                        ],
                        'Year 2’s 5% rise also hits the extra 4% added in year 1, lifting the total above 9%.',
                        'pip'
                    )
                ]
            },
            {
                id: 'inflation-2',
                order: 8,
                stage: 'costs',
                topic: 'Inflation',
                level: 2,
                levelLabel: LEVEL_LABELS[2],
                minutes: 3,
                title: 'Real vs nominal returns',
                summary: 'Adjust headline returns for inflation so you see true purchasing power growth.',
                questions: [
                    q(
                        'inflation-2-q1', 'Warm-up',
                        'An account pays 4% nominal interest while inflation is 3%. What is the approximate real return?',
                        [['Nominal rate', '4%'], ['Inflation', '3%']],
                        'As a quick mental estimate, subtract inflation from the nominal return.',
                        [pct(i2q1), '7%', '−1%'],
                        [
                            'Quick estimate: nominal − inflation.',
                            '4% − 3% = 1% real gain in purchasing power.'
                        ],
                        'A positive headline balance can still lose buying power if inflation climbs higher than the interest rate.',
                        'mint'
                    ),
                    q(
                        'inflation-2-q2', 'Worked',
                        'Using the exact Fisher formula, what is your real return if both growth and inflation are 10%?',
                        [['Nominal growth', '10%'], ['Inflation', '10%']],
                        'Compute (1 + nominal) ÷ (1 + inflation) − 1.',
                        [pct(i2q2), '1%', '−1%'],
                        [
                            'Real multiplier: 1.10 ÷ 1.10 = 1.00.',
                            '1.00 − 1 = 0%: you can buy exactly the same basket as before.'
                        ],
                        'Breaking even after inflation means your purchasing power stayed flat even though the pound number grew.',
                        'pip'
                    ),
                    q(
                        'inflation-2-q3', 'Applied',
                        'Using the exact Fisher formula (1 + 0.08) ÷ (1 + 0.02) − 1, what is the real return to 1 decimal place?',
                        [['Nominal return', '8%'], ['Inflation', '2%']],
                        'Divide 1.08 by 1.02 before subtracting 1 and converting to a percentage.',
                        [pct(i2q3, 1), '6.0%', '10.2%'],
                        [
                            '1.08 ÷ 1.02 = 1.05882…',
                            'Subtract 1 and round to 1 decimal place: 5.9%.'
                        ],
                        'Simple subtraction (6.0%) is close when rates are low, whereas division is exact at all inflation levels.',
                        'mint'
                    )
                ]
            },
            {
                id: 'returns-1',
                order: 9,
                stage: 'wealth',
                topic: 'Returns',
                level: 2,
                levelLabel: LEVEL_LABELS[2],
                minutes: 2,
                title: 'Total return & fund fees',
                summary: 'Count dividends alongside price moves and measure the drag of annual charges.',
                questions: [
                    q(
                        'returns-1-q1', 'Warm-up',
                        'You buy a share at £100. A year later it trades at £106 and paid a £4 dividend. What is the total return?',
                        [['Start price', pounds(100)], ['End price', pounds(106)], ['Dividend', pounds(4)]],
                        'Total return combines both capital gain and cash income divided by the starting price.',
                        [pct(r1q1), '6%', '4%'],
                        [
                            'Price gain: £106 − £100 = £6.',
                            'Add dividend: £6 + £4 = £10 total profit.',
                            'Divide by £100 starting cost: 10% total return.'
                        ],
                        'Judging shares on price charts alone ignores dividends that form a big share of long-run returns.',
                        'pip'
                    ),
                    q(
                        'returns-1-q2', 'Worked',
                        'On £10,000 invested, how much more does a 1.2% annual fee cost than a 0.2% fee in year 1?',
                        [['Investment', pounds(10000)], ['Fund A fee', '0.2%'], ['Fund B fee', '1.2%']],
                        'Find the fee gap first (1.2% − 0.2%), then apply it to £10,000.',
                        [pounds(r1q2), pounds(10), pounds(120)],
                        [
                            'Annual fee difference: 1.2% − 0.2% = 1.0%.',
                            'First-year cost gap on starting value: £10,000 × 0.01 = £100.'
                        ],
                        'Fees come out every year regardless of whether the market rises or falls.',
                        'mint'
                    ),
                    q(
                        'returns-1-q3', 'Applied',
                        'Starting with £1,000, Fund A nets 6% a year and Fund B nets 5%. What is the gap after two years?',
                        [['Starting sum', pounds(1000)], ['Fund A net', '6% / yr'], ['Fund B net', '5% / yr']],
                        'Compound both funds separately for two years, then subtract Fund B from Fund A.',
                        [pounds(r1q3), pounds(20), pounds(10)],
                        [
                            'Fund A: £1,000 × 1.06² = £1,123.60.',
                            'Fund B: £1,000 × 1.05² = £1,102.50.',
                            'Difference: £1,123.60 − £1,102.50 = £21.10.'
                        ],
                        'A 1% fee gap compounds every year, widening steadily from £10 in year 1 to £21.10 by year 2.',
                        'pip'
                    )
                ]
            },
            {
                id: 'returns-2',
                order: 10,
                stage: 'wealth',
                topic: 'Returns',
                level: 3,
                levelLabel: LEVEL_LABELS[3],
                minutes: 3,
                title: 'Volatility & recovery maths',
                summary: 'See why losses bite harder than equal percentage gains recover.',
                questions: [
                    q(
                        'returns-2-q1', 'Warm-up',
                        'A £1,000 investment falls 20% in year 1 and rises 20% in year 2. What is it worth now?',
                        [['Start value', pounds(1000)], ['Year 1', '−20%'], ['Year 2', '+20%']],
                        'Calculate year 2’s +20% gain on the smaller balance left after year 1.',
                        [pounds(r2q1), pounds(1000), pounds(980)],
                        [
                            'After −20%: £1,000 × 0.80 = £800.',
                            'After +20% on £800: £800 × 1.20 = £960.'
                        ],
                        'Because gains apply to a smaller base after a drop, equal ups and downs leave you behind.',
                        'mint'
                    ),
                    q(
                        'returns-2-q2', 'Worked',
                        'After a 50% fall, what percentage rise is needed just to return to the starting value?',
                        [['Drop from peak', '50%'], ['Remaining value', '50p per £1']],
                        'Divide the recovery needed (50p) by the new lower base (50p).',
                        [pct(r2q2), '50%', '75%'],
                        [
                            '£100 falling 50% becomes £50.',
                            'To climb back by £50 from £50 requires £50 ÷ £50 = 100%.'
                        ],
                        'Limiting deep drawdowns matters because the climb back grows much steeper as losses widen.',
                        'pip'
                    ),
                    q(
                        'returns-2-q3', 'Applied',
                        'Asset X returns +40% then −20%. Asset Y returns +8% then +8%. On £100, which ends higher and by how much?',
                        [['Start', pounds(100)], ['Asset X', '+40%, −20%'], ['Asset Y', '+8%, +8%']],
                        'Never add percentages together — multiply each year’s growth factor.',
                        [`Asset Y by ${pounds(r2q3.diff)}`, 'Asset X by £4', 'Asset Y by £4'],
                        [
                            'Asset X: £100 × 1.40 × 0.80 = £112.',
                            'Asset Y: £100 × 1.08 × 1.08 = £116.64.',
                            'Asset Y finishes ahead by £116.64 − £112 = £4.64.'
                        ],
                        'Big swings drag down compounded wealth — steadier returns can beat a higher simple average.',
                        'mint'
                    )
                ]
            },
            {
                id: 'diversify-1',
                order: 11,
                stage: 'wealth',
                topic: 'Diversification',
                level: 2,
                levelLabel: LEVEL_LABELS[2],
                minutes: 2,
                title: 'Single-company risk & blending',
                summary: 'Combine holdings by weight so one setback cannot derail the whole portfolio.',
                questions: [
                    q(
                        'diversify-1-q1', 'Warm-up',
                        'With 50% in Company A (+10%) and 50% in Company B (−6%), what is the portfolio return?',
                        [['Company A (50%)', '+10%'], ['Company B (50%)', '−6%']],
                        'Multiply each return by its portfolio weight, then add the contributions.',
                        [pct(v1q1, 0, true), '+4%', '−2%'],
                        [
                            'Contribution A: 0.50 × (+10%) = +5%.',
                            'Contribution B: 0.50 × (−6%) = −3%.',
                            'Portfolio return: +5% − 3% = +2%.'
                        ],
                        'Portfolio return is always the weighted average of its pieces, never a simple sum.',
                        'pip'
                    ),
                    q(
                        'diversify-1-q2', 'Worked',
                        'If 20% of a portfolio is in one company and 80% is flat cash, how much does the portfolio drop when that company falls 50%?',
                        [['Company weight', '20%'], ['Company move', '−50%'], ['Rest (80%)', '0%']],
                        'Scale the company’s drop by its weight in the total portfolio.',
                        [pct(v1q2), '50%', '20%'],
                        [
                            'Portfolio impact = weight × move.',
                            '0.20 × 50% = 10% total portfolio fall.'
                        ],
                        'Position sizing caps the damage from any single business surprise.',
                        'mint'
                    ),
                    q(
                        'diversify-1-q3', 'Applied',
                        'With five equal 20% holdings, one drops −100% while the other four each rise +10%. Net portfolio return?',
                        [['Weights', '5 × 20%'], ['1 holding', '−100%'], ['4 holdings', '+10% each']],
                        'Compute the loss from the 20% position and the combined gain from the remaining 80%.',
                        [pct(v1q3), '−20%', '−90%'],
                        [
                            'Failed holding: 0.20 × (−100%) = −20%.',
                            'Remaining four (80% total): 0.80 × (+10%) = +8%.',
                            'Net return: −20% + 8% = −12%.'
                        ],
                        'Spreading capital across multiple holdings prevents a single failure from wiping out the portfolio.',
                        'pip'
                    )
                ]
            },
            {
                id: 'diversify-2',
                order: 12,
                stage: 'wealth',
                topic: 'Diversification',
                level: 3,
                levelLabel: LEVEL_LABELS[3],
                minutes: 3,
                title: 'Overlap & rebalancing',
                summary: 'Check what sits inside funds and bring drifted portfolios back to target.',
                questions: [
                    q(
                        'diversify-2-q1', 'Warm-up',
                        'Why does splitting 50/50 between a UK banks fund and a UK financials index give limited diversification?',
                        [['Fund 1', 'UK banks'], ['Fund 2', 'UK financials index']],
                        'Look beneath the fund names at the underlying companies driving returns.',
                        [
                            'Their holdings overlap and tend to fall together',
                            'Holding two funds automatically halves fees',
                            'Different fund labels remove sector risk'
                        ],
                        [
                            'A broad UK financials index is heavily weighted towards the same major banks.',
                            'When banking profits drop, both funds feel the same shock simultaneously.'
                        ],
                        'True diversification comes from owning assets with different drivers, not simply holding more labels.',
                        'mint'
                    ),
                    q(
                        'diversify-2-q2', 'Worked',
                        'A £6,000 shares / £4,000 bonds mix sees shares grow 25% while bonds stay flat. New shares weight (nearest %)?',
                        [['Shares after +25%', pounds(v2q2.newShares)], ['Bonds (flat)', pounds(4000)]],
                        'Divide the new shares value by the new total portfolio value.',
                        [pct(v2q2.weightPct), '60%', '75%'],
                        [
                            'New total: £7,500 + £4,000 = £11,500.',
                            'Shares weight: £7,500 ÷ £11,500 ≈ 65.2%, or 65% to the nearest whole per cent.'
                        ],
                        'Winners naturally grow larger over time, quietly increasing risk beyond your original plan.',
                        'pip'
                    ),
                    q(
                        'diversify-2-q3', 'Applied',
                        'To rebalance that £11,500 portfolio (£7,500 shares, £4,000 bonds) back to 60% / 40%, how much shifts from shares to bonds?',
                        [['Total value', pounds(v2q3.total)], ['Current shares', pounds(v2q3.newShares)], ['Target split', '60% / 40%']],
                        'Find 60% of the new £11,500 total first, then compare with £7,500.',
                        [pounds(v2q3.move), pounds(1500), pounds(900)],
                        [
                            'Target shares value: £11,500 × 0.60 = £6,900.',
                            'Shift to bonds: £7,500 − £6,900 = £600 (bonds become £4,600, or 40%).'
                        ],
                        'Rebalancing trims what grew fastest and tops up what lagged, keeping your chosen risk level steady.',
                        'mint'
                    )
                ]
            }
        ];
    }

    const LESSONS = buildLessons();
    const LESSON_BY_ID = new Map(LESSONS.map(l => [l.id, l]));
    const QUESTION_BY_ID = new Map();
    for (const lesson of LESSONS) {
        for (let i = 0; i < lesson.questions.length; i++) {
            QUESTION_BY_ID.set(lesson.questions[i].id, { lesson, index: i, question: lesson.questions[i] });
        }
    }

    const MAX_MISTAKES = 36;

    function sanitiseFoundations(raw) {
        const clean = { completed: {}, mistakes: [], resume: null };
        if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return clean;

        if (raw.completed && typeof raw.completed === 'object' && !Array.isArray(raw.completed)) {
            for (const [id, entry] of Object.entries(raw.completed)) {
                if (!LESSON_BY_ID.has(id)) continue;
                if (entry === true) {
                    clean.completed[id] = { day: 0, xp: 10, best: 3, attempts: 1 };
                } else if (entry && typeof entry === 'object' && !Array.isArray(entry)) {
                    const dayNum = Number.isInteger(entry.day) ? entry.day : 0;
                    const best = Number.isInteger(entry.best) ? Math.min(3, Math.max(0, entry.best)) : 0;
                    const attempts = Number.isInteger(entry.attempts) && entry.attempts > 0 ? entry.attempts : 1;
                    clean.completed[id] = { day: dayNum, xp: 10, best, attempts };
                }
            }
        }

        if (Array.isArray(raw.mistakes)) {
            const seen = new Set();
            for (const m of raw.mistakes) {
                if (!m || typeof m !== 'object' || Array.isArray(m)) continue;
                if (typeof m.qId !== 'string' || !QUESTION_BY_ID.has(m.qId) || seen.has(m.qId)) continue;
                seen.add(m.qId);
                const info = QUESTION_BY_ID.get(m.qId);
                clean.mistakes.push({
                    qId: m.qId,
                    lessonId: info.lesson.id,
                    topic: info.lesson.topic,
                    lastChosen: typeof m.lastChosen === 'string' ? m.lastChosen.slice(0, 140) : '',
                    wrongCount: Number.isInteger(m.wrongCount) && m.wrongCount > 0 ? m.wrongCount : 1,
                    day: Number.isInteger(m.day) ? m.day : 0
                });
                if (clean.mistakes.length >= MAX_MISTAKES) break;
            }
        }

        if (raw.resume && typeof raw.resume === 'object' && !Array.isArray(raw.resume)) {
            const r = raw.resume;
            const lesson = typeof r.lessonId === 'string' ? LESSON_BY_ID.get(r.lessonId) : null;
            if (lesson && Number.isInteger(r.step) && r.step >= 0 && r.step < lesson.questions.length) {
                const correct = Number.isInteger(r.correct) ? Math.min(r.step, Math.max(0, r.correct)) : 0;
                const wrongIds = Array.isArray(r.wrongIds)
                    ? r.wrongIds.filter(id => typeof id === 'string' && QUESTION_BY_ID.get(id)?.lesson.id === lesson.id)
                    : [];
                const wrongChoices = r.wrongChoices && typeof r.wrongChoices === 'object' && !Array.isArray(r.wrongChoices)
                    ? Object.fromEntries(
                        Object.entries(r.wrongChoices)
                            .filter(([k, v]) => wrongIds.includes(k) && typeof v === 'string')
                            .map(([k, v]) => [k, v.slice(0, 140)])
                    )
                    : {};
                clean.resume = {
                    lessonId: lesson.id,
                    step: r.step,
                    correct,
                    wrongIds: [...new Set(wrongIds)],
                    wrongChoices,
                    updatedDay: Number.isInteger(r.updatedDay) ? r.updatedDay : 0
                };
            }
        }

        return clean;
    }

    return {
        CALC,
        STAGES,
        TOPICS,
        LEVEL_LABELS,
        LESSONS,
        MAX_MISTAKES,
        getLesson: id => LESSON_BY_ID.get(id) || null,
        getQuestion: qId => QUESTION_BY_ID.get(qId) || null,
        sanitiseFoundations
    };
});
