(function () {
    'use strict';

    const retention = window.SethiAdminRetention;
    const fixtures = window.SethiAdminRetentionFixtures;

    if (!retention || !fixtures) return;

    const state = {
        scenarioId: 'standard',
        filter: 'all',
        excludeTinyFromSummary: false,
        theme: 'light'
    };

    const el = {
        scenarioSelect: document.getElementById('scenario-select'),
        scenarioDesc: document.getElementById('scenario-desc'),
        asOfBadge: document.getElementById('as-of-badge'),
        excludeTinyCheck: document.getElementById('exclude-tiny-check'),
        filterButtons: Array.from(document.querySelectorAll('[data-filter]')),
        themeButtons: Array.from(document.querySelectorAll('[data-theme-choice]')),
        kpiWeek1Value: document.getElementById('kpi-w1-value'),
        kpiWeek1Meta: document.getElementById('kpi-w1-meta'),
        kpiWeek4Value: document.getElementById('kpi-w4-value'),
        kpiWeek4Meta: document.getElementById('kpi-w4-meta'),
        kpiMatureValue: document.getElementById('kpi-mature-value'),
        kpiMatureMeta: document.getElementById('kpi-mature-meta'),
        kpiFlaggedValue: document.getElementById('kpi-flagged-value'),
        kpiFlaggedMeta: document.getElementById('kpi-flagged-meta'),
        warningsList: document.getElementById('warnings-list'),
        liveStatus: document.getElementById('live-status'),
        tbody: document.getElementById('retention-tbody'),
        tableCount: document.getElementById('table-count')
    };

    function createBadge(text, modifier) {
        const span = document.createElement('span');
        span.className = `badge badge--${modifier}`;
        span.textContent = text;
        return span;
    }

    function windowBadgeFor(win) {
        if (win.status === 'valid') return createBadge('Mature', 'valid');
        if (win.status === 'tiny_sample') return createBadge('Tiny sample', 'tiny');
        if (win.status === 'immature') return createBadge('Immature', 'immature');
        if (win.status === 'missing') return createBadge('Missing data', 'missing');
        if (win.status === 'zero_baseline') return createBadge('Zero baseline', 'zero');
        return createBadge('Invalid data', 'invalid');
    }

    function buildMetricCell(win, barModifier) {
        const wrap = document.createElement('div');
        wrap.className = 'metric-cell';

        const top = document.createElement('div');
        top.className = 'metric-top';

        const rateEl = document.createElement('span');
        rateEl.className = 'metric-rate';
        rateEl.textContent = win.formattedRate;
        top.appendChild(rateEl);
        top.appendChild(windowBadgeFor(win));
        wrap.appendChild(top);

        const track = document.createElement('div');
        track.className = 'bar-track';
        track.setAttribute('aria-hidden', 'true');

        const fill = document.createElement('div');
        const fillClass = win.isTinySample ? 'bar-fill--tiny' : barModifier;
        fill.className = `bar-fill ${fillClass}`;
        const widthPct = win.rate !== null ? Math.max(0, Math.min(100, win.rate)) : 0;
        fill.style.width = `${widthPct}%`;
        track.appendChild(fill);
        wrap.appendChild(track);

        const counts = document.createElement('div');
        counts.className = 'metric-counts';
        if (win.status === 'valid' || win.status === 'tiny_sample') {
            counts.textContent = `${win.returned} of ${win.cohortSize} returned`;
        } else {
            counts.textContent = win.reason;
        }
        wrap.appendChild(counts);

        return wrap;
    }

    function matchesFilter(row, filter) {
        if (filter === 'mature') {
            return !row.duplicateCohort && (row.week1.isMature || row.week4.isMature) && !row.flags.includes('invalid');
        }
        if (filter === 'flagged') {
            return row.flags.length > 0;
        }
        return true;
    }

    function renderCohortRow(row) {
        const tr = document.createElement('tr');

        const th = document.createElement('th');
        th.scope = 'row';
        const title = document.createElement('span');
        title.className = 'cohort-title';
        title.textContent = row.label;
        const idSpan = document.createElement('span');
        idSpan.className = 'cohort-id';
        idSpan.textContent = row.cohortId;
        th.appendChild(title);
        th.appendChild(idSpan);
        tr.appendChild(th);

        const sizeTd = document.createElement('td');
        if (row.cohortSizeStatus === 'ok') {
            sizeTd.textContent = String(row.cohortSize);
            if (row.flags.includes('tiny_sample')) {
                const tinyNote = document.createElement('span');
                tinyNote.className = 'cohort-id';
                tinyNote.textContent = 'Under 10 members';
                sizeTd.appendChild(tinyNote);
            }
        } else {
            sizeTd.appendChild(
                row.cohortSizeStatus === 'missing'
                    ? createBadge('Missing size', 'missing')
                    : createBadge('Invalid size', 'invalid')
            );
        }
        tr.appendChild(sizeTd);

        const w1Td = document.createElement('td');
        w1Td.appendChild(buildMetricCell(row.week1, 'bar-fill--w1'));
        tr.appendChild(w1Td);

        const w4Td = document.createElement('td');
        w4Td.appendChild(buildMetricCell(row.week4, 'bar-fill--w4'));
        tr.appendChild(w4Td);

        const statusTd = document.createElement('td');
        const badgeRow = document.createElement('div');
        badgeRow.className = 'badge-row';

        if (row.duplicateCohort) badgeRow.appendChild(createBadge('Duplicate', 'invalid'));
        if (row.flags.includes('invalid')) badgeRow.appendChild(createBadge('Invalid data', 'invalid'));
        if (row.flags.includes('missing')) badgeRow.appendChild(createBadge('Missing data', 'missing'));
        if (row.flags.includes('zero_baseline')) badgeRow.appendChild(createBadge('Zero baseline', 'zero'));
        if (row.flags.includes('tiny_sample')) badgeRow.appendChild(createBadge('Tiny sample', 'tiny'));
        if (row.flags.includes('immature')) badgeRow.appendChild(createBadge('Immature', 'immature'));
        if (badgeRow.children.length === 0) badgeRow.appendChild(createBadge('Complete', 'valid'));

        statusTd.appendChild(badgeRow);

        const notes = [];
        if (row.duplicateCohort) notes.push('Duplicate cohort excluded from totals');
        if (row.week1.status === 'tiny_sample' && !row.flags.includes('immature')) notes.push('Small sample volatility');
        if (notes.length > 0) {
            const noteEl = document.createElement('div');
            noteEl.className = 'note-text';
            noteEl.textContent = notes.join(' · ');
            statusTd.appendChild(noteEl);
        }
        tr.appendChild(statusTd);

        return tr;
    }

    function applyTheme(theme) {
        state.theme = theme === 'dark' ? 'dark' : 'light';
        if (state.theme === 'dark') {
            document.documentElement.dataset.theme = 'dark';
        } else {
            delete document.documentElement.dataset.theme;
        }
        for (const btn of el.themeButtons) {
            btn.setAttribute('aria-pressed', String(btn.dataset.themeChoice === state.theme));
        }
    }

    function render() {
        const scenario = fixtures.getScenario(state.scenarioId);
        const analysis = retention.analyseRetentionCohorts(scenario.cohorts, {
            asOfDate: scenario.asOfDate,
            minSampleSize: scenario.minSampleSize,
            excludeTinyFromSummary: state.excludeTinyFromSummary
        });

        el.scenarioDesc.textContent = scenario.description;
        el.asOfBadge.textContent = `Reference date: ${analysis.asOfLabel} (${analysis.timezone}) · Tiny sample: < ${analysis.minSampleSize}`;

        const s = analysis.summary;
        el.kpiWeek1Value.textContent = s.week1.formattedRate;
        el.kpiWeek1Meta.textContent = s.week1.cohortCount > 0
            ? `${s.week1.totalReturned} / ${s.week1.totalCohortSize} across ${s.week1.cohortCount} mature cohort(s)${s.week1.isTinySample ? ' · Tiny sample' : ''}`
            : 'No mature Week 1 cohorts available';

        el.kpiWeek4Value.textContent = s.week4.formattedRate;
        el.kpiWeek4Meta.textContent = s.week4.cohortCount > 0
            ? `${s.week4.totalReturned} / ${s.week4.totalCohortSize} across ${s.week4.cohortCount} mature cohort(s)${s.week4.isTinySample ? ' · Tiny sample' : ''}`
            : 'No mature Week 4 cohorts available';

        el.kpiMatureValue.textContent = `${s.matureWeek1Count} / ${s.matureWeek4Count}`;
        el.kpiMatureMeta.textContent = `Mature Week 1 / Week 4 cohorts (out of ${s.totalCohorts})`;

        const flaggedTotal = s.immatureWeek1Count + s.missingCohortCount + s.tinySampleCount + s.invalidCohortCount + s.zeroBaselineCount + s.duplicateCount;
        el.kpiFlaggedValue.textContent = String(
            analysis.cohorts.filter((c) => c.flags.length > 0).length
        );
        el.kpiFlaggedMeta.textContent = flaggedTotal > 0
            ? `${s.tinySampleCount} tiny · ${s.missingCohortCount} missing · ${s.invalidCohortCount} invalid`
            : 'All cohorts complete';

        el.warningsList.textContent = '';
        if (analysis.warnings.length > 0) {
            el.warningsList.hidden = false;
            for (const warning of analysis.warnings) {
                const li = document.createElement('li');
                li.textContent = warning;
                el.warningsList.appendChild(li);
            }
        } else {
            el.warningsList.hidden = true;
        }

        const filtered = analysis.cohorts.filter((row) => matchesFilter(row, state.filter));
        el.tbody.textContent = '';

        if (filtered.length === 0) {
            const tr = document.createElement('tr');
            const td = document.createElement('td');
            td.colSpan = 5;
            td.className = 'empty-state';
            td.textContent = analysis.cohorts.length === 0
                ? 'No cohort aggregates are present in this dataset.'
                : 'No cohorts match the selected filter.';
            tr.appendChild(td);
            el.tbody.appendChild(tr);
        } else {
            for (const row of filtered) {
                el.tbody.appendChild(renderCohortRow(row));
            }
        }

        el.tableCount.textContent = `Showing ${filtered.length} of ${analysis.cohorts.length} cohort(s)`;
        el.liveStatus.textContent = `${scenario.name}: Week 1 ${s.week1.formattedRate}, Week 4 ${s.week4.formattedRate}. Showing ${filtered.length} of ${analysis.cohorts.length} cohorts.`;

        for (const btn of el.filterButtons) {
            btn.setAttribute('aria-pressed', String(btn.dataset.filter === state.filter));
        }
    }

    function init() {
        for (const scenario of Object.values(fixtures.SCENARIOS)) {
            const option = document.createElement('option');
            option.value = scenario.id;
            option.textContent = scenario.name;
            el.scenarioSelect.appendChild(option);
        }
        el.scenarioSelect.value = state.scenarioId;

        el.scenarioSelect.addEventListener('change', (event) => {
            state.scenarioId = event.target.value;
            render();
        });

        el.excludeTinyCheck.addEventListener('change', (event) => {
            state.excludeTinyFromSummary = Boolean(event.target.checked);
            render();
        });

        for (const btn of el.filterButtons) {
            btn.addEventListener('click', () => {
                state.filter = btn.dataset.filter;
                render();
            });
        }

        for (const btn of el.themeButtons) {
            btn.addEventListener('click', () => {
                applyTheme(btn.dataset.themeChoice);
            });
        }

        applyTheme('light');
        render();
    }

    init();
})();
