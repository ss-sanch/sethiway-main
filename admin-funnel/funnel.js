(function () {
  'use strict';

  const model = window.AdminFunnel;
  if (!model) return;

  const { COUNTING_BASES, FUNNEL_STAGES, SYNTHETIC_DATASETS, evaluateFunnel } = model;

  const state = {
    presetId: SYNTHETIC_DATASETS[0].id,
    countingBasis: SYNTHETIC_DATASETS[0].countingBasis,
    counts: { ...SYNTHETIC_DATASETS[0].counts },
    periodLabel: SYNTHETIC_DATASETS[0].periodLabel,
    windowNote: SYNTHETIC_DATASETS[0].windowNote,
    name: SYNTHETIC_DATASETS[0].name,
    themeMode: 'match'
  };

  const $ = (id) => document.getElementById(id);

  function applyTheme(mode) {
    state.themeMode = mode;
    let resolved = mode;
    if (mode === 'match') {
      resolved = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches
        ? 'dark'
        : 'light';
    }
    document.documentElement.dataset.theme = resolved;
    document.querySelectorAll('[data-theme-option]').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.themeOption === mode));
    });
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function createRatioBadge(ratio, basis) {
    let modifier = 'valid';
    if (ratio.status === 'baseline') modifier = 'baseline';
    else if (ratio.status === 'disabled') {
      modifier = basis === COUNTING_BASES.UNRELATED_EVENTS ? 'unrelated' : 'disabled';
    }
    const badge = el('span', `ratio-badge ratio-badge--${modifier}`, ratio.formatted);
    if (ratio.reason) {
      badge.setAttribute('title', ratio.reason);
    }
    return badge;
  }

  function loadPreset(presetId) {
    const found = SYNTHETIC_DATASETS.find((d) => d.id === presetId);
    if (!found) return;
    state.presetId = found.id;
    state.name = found.name;
    state.periodLabel = found.periodLabel;
    state.windowNote = found.windowNote;
    state.countingBasis = found.countingBasis;
    state.counts = { ...found.counts };
    syncInputsFromState();
    render();
  }

  function syncInputsFromState() {
    for (const stage of FUNNEL_STAGES) {
      const input = $(`input-${stage.key}`);
      if (!input) continue;
      const val = state.counts[stage.key];
      input.value = val === null || val === undefined ? '' : String(val);
    }
  }

  function renderPresets() {
    const container = $('preset-list');
    container.replaceChildren(...SYNTHETIC_DATASETS.map((dataset) => {
      const btn = el('button', 'preset-btn');
      btn.type = 'button';
      btn.dataset.presetId = dataset.id;
      btn.setAttribute('aria-pressed', String(state.presetId === dataset.id));
      const title = el('span', 'preset-title', dataset.name);
      const period = el('span', 'preset-period', dataset.periodLabel);
      btn.append(title, period);
      btn.addEventListener('click', () => loadPreset(dataset.id));
      return btn;
    }));
  }

  function updateControls() {
    document.querySelectorAll('[data-preset-id]').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.presetId === state.presetId));
    });
    document.querySelectorAll('[data-basis-option]').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.basisOption === state.countingBasis));
    });
    $('active-period-label').textContent = state.periodLabel;
  }

  function renderStatusBanner(result) {
    const banner = $('integrity-banner');
    banner.className = `status-banner status-banner--${result.integrityStatus}`;
    const kickerText = result.isSameCohort
      ? 'Mode: Same-cohort conversion'
      : result.countingBasis === COUNTING_BASES.UNRELATED_EVENTS
        ? 'Mode: Unrelated event counts'
        : 'Mode: Unverified counting basis';
    $('integrity-kicker').textContent = kickerText;
    $('integrity-title').textContent = result.integrityTitle;
    $('integrity-message').textContent = result.integrityMessage;
  }

  function renderSummary(result) {
    const cards = [
      {
        label: result.isSameCohort ? 'Starting cohort visits' : 'Recorded visit events',
        value: result.summary.visits,
        disabled: result.stages[0].count === null,
        note: result.smallSample
          ? `Small sample (below ${model.SMALL_COHORT_THRESHOLD} visits)`
          : result.isSameCohort
            ? 'Cohort baseline'
            : result.countingBasis === COUNTING_BASES.UNRELATED_EVENTS
              ? 'Standalone event total'
              : 'Raw count (cohort basis unverified)'
      },
      {
        label: 'Visits to tool opens',
        value: result.summary.toolOpenRate.formatted,
        disabled: result.summary.toolOpenRate.status === 'disabled',
        note: result.summary.toolOpenRate.reason || 'Step conversion from Visits'
      },
      {
        label: 'Visits to first watchlist save',
        value: result.summary.watchlistActivationRate.formatted,
        disabled: result.summary.watchlistActivationRate.status === 'disabled',
        note: result.summary.watchlistActivationRate.reason || 'Cumulative activation from Visits'
      },
      {
        label: 'Visits to return visits',
        value: result.summary.overallRetention.formatted,
        disabled: result.summary.overallRetention.status === 'disabled',
        note: result.summary.overallRetention.reason || 'Cumulative return rate from Visits'
      }
    ];

    $('kpi-grid').replaceChildren(...cards.map((card) => {
      const box = el('div', 'kpi-card');
      const dt = el('dt', null, card.label);
      const dd = el('dd', card.disabled ? 'is-disabled' : null, card.value);
      const note = el('p', 'kpi-note', card.note);
      box.append(dt, dd, note);
      return box;
    }));
  }

  function renderBars(result) {
    const subtitle = $('bars-meta');
    if (result.isSameCohort) {
      subtitle.textContent = 'Bar widths reflect percentage of starting cohort visits.';
    } else if (result.countingBasis === COUNTING_BASES.UNRELATED_EVENTS) {
      subtitle.textContent = 'Cohort bars and conversion percentages suppressed for unrelated event counts. Raw counts preserved.';
    } else {
      subtitle.textContent = 'Cohort bars and conversion percentages suppressed until explicit same-cohort basis is verified. Raw counts preserved.';
    }

    $('funnel-bars').replaceChildren(...result.stages.map((stage) => {
      const row = el('div', 'funnel-bar-row');

      const top = el('div', 'funnel-bar-top');
      const label = el('span', 'funnel-bar-label', stage.label);

      const metrics = el('div', 'funnel-bar-metrics');
      metrics.append(
        el('strong', null, stage.formattedCount),
        createRatioBadge(stage.cumulativeRatio, result.countingBasis)
      );

      top.append(label, metrics);

      row.append(top);

      if (result.isSameCohort && stage.showCohortBar) {
        const track = el('div', 'bar-track');
        track.setAttribute('aria-hidden', 'true');
        const fill = el('div', 'bar-fill');
        fill.style.width = `${stage.barWidthPct}%`;
        track.append(fill);
        row.append(track);
      }

      const note = el('p', 'funnel-bar-note', stage.stageNote);
      row.append(note);
      return row;
    }));
  }

  function renderTable(result) {
    const tbody = $('funnel-table-body');
    tbody.replaceChildren(...result.stages.map((stage) => {
      const tr = el('tr');

      const th = el('th');
      th.scope = 'row';
      th.append(el('span', null, stage.label));
      th.append(el('span', 'reason-text', stage.description));

      const countTd = el('td', 'num-cell', stage.formattedCount);

      const stepTd = el('td');
      stepTd.append(createRatioBadge(stage.stepRatio, result.countingBasis));
      if (stage.stepRatio.reason) {
        stepTd.append(el('span', 'reason-text', stage.stepRatio.reason));
      }

      const cumTd = el('td');
      cumTd.append(createRatioBadge(stage.cumulativeRatio, result.countingBasis));
      if (stage.cumulativeRatio.reason) {
        cumTd.append(el('span', 'reason-text', stage.cumulativeRatio.reason));
      }

      const noteTd = el('td', null, stage.stageNote);

      tr.append(th, countTd, stepTd, cumTd, noteTd);
      return tr;
    }));
  }

  function render() {
    const result = evaluateFunnel({
      id: state.presetId,
      name: state.name,
      periodLabel: state.periodLabel,
      windowNote: state.windowNote,
      countingBasis: state.countingBasis,
      counts: state.counts
    });

    updateControls();
    renderStatusBanner(result);
    renderSummary(result);
    renderBars(result);
    renderTable(result);
  }

  function setScenario(scenario) {
    const next = scenario && typeof scenario === 'object' ? scenario : {};
    state.presetId = next.id || 'custom';
    state.name = next.name || 'Custom aggregate check';
    state.periodLabel = next.periodLabel || 'Custom synthetic scenario';
    state.windowNote = next.windowNote || '';
    state.countingBasis = next.countingBasis;
    state.counts = next.counts && typeof next.counts === 'object' ? { ...next.counts } : {};
    syncInputsFromState();
    render();
  }

  function bindEvents() {
    document.querySelectorAll('[data-theme-option]').forEach((btn) => {
      btn.addEventListener('click', () => applyTheme(btn.dataset.themeOption));
    });

    if (window.matchMedia) {
      const mq = window.matchMedia('(prefers-color-scheme: dark)');
      const onChange = () => {
        if (state.themeMode === 'match') applyTheme('match');
      };
      if (mq.addEventListener) mq.addEventListener('change', onChange);
    }

    document.querySelectorAll('[data-basis-option]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.countingBasis = btn.dataset.basisOption;
        state.presetId = 'custom';
        state.periodLabel = 'Custom synthetic scenario';
        render();
      });
    });

    for (const stage of FUNNEL_STAGES) {
      const input = $(`input-${stage.key}`);
      if (!input) continue;
      input.addEventListener('input', () => {
        if (input.validity && input.validity.badInput) {
          state.counts[stage.key] = 'invalid';
        } else {
          const raw = input.value.trim();
          state.counts[stage.key] = raw === '' ? null : raw;
        }
        state.presetId = 'custom';
        state.periodLabel = 'Custom synthetic scenario';
        render();
      });
    }

    $('reset-fixture-btn').addEventListener('click', () => {
      loadPreset(SYNTHETIC_DATASETS[0].id);
    });
  }

  window.AdminFunnelView = {
    setScenario
  };

  document.addEventListener('DOMContentLoaded', () => {
    renderPresets();
    syncInputsFromState();
    bindEvents();
    applyTheme('match');
    render();
  });
}());
