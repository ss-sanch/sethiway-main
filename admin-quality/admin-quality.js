(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory(require('./validator.js'));
    } else {
        root.SethiWayAdminQuality = factory(root.SethiWayAdminQualityValidator);
    }
}(typeof globalThis !== 'undefined' ? globalThis : this, function (Validator) {
    'use strict';

    const CATEGORY_META = Object.freeze([
        { key: 'duplicate_daily', countProp: 'duplicateDaily', label: 'Duplicate daily aggregates', hint: 'Same UK date repeated' },
        { key: 'malformed_timestamp', countProp: 'malformedTimestamps', label: 'Malformed timestamps', hint: 'Invalid dates or missing offsets' },
        { key: 'missing_count', countProp: 'missingCounts', label: 'Missing counts', hint: 'Null, blank or invalid values' },
        { key: 'stale_snapshot', countProp: 'staleSnapshots', label: 'Stale snapshots', hint: 'Older than metric SLA limit' }
    ]);

    function statusText(status) {
        if (status === 'healthy') return 'Healthy';
        if (status === 'warning') return 'Warning';
        return 'Error';
    }

    function statusIcon(status) {
        if (status === 'healthy') return '✓';
        if (status === 'warning') return '!';
        return '✕';
    }

    function categoryCountForMetric(metric, categoryKey) {
        if (!metric || !metric.issueCounts) return 0;
        switch (categoryKey) {
            case 'duplicate_daily': return metric.issueCounts.duplicateDaily;
            case 'malformed_timestamp': return metric.issueCounts.malformedTimestamps;
            case 'missing_count': return metric.issueCounts.missingCounts;
            case 'stale_snapshot': return metric.issueCounts.staleSnapshots;
            default: return 0;
        }
    }

    function el(tag, attrs, children) {
        const node = document.createElement(tag);
        if (attrs) {
            Object.keys(attrs).forEach(function (key) {
                if (key === 'className') {
                    node.className = attrs[key];
                } else if (key === 'textContent') {
                    node.textContent = attrs[key];
                } else if (key === 'dataset' && attrs[key]) {
                    Object.keys(attrs[key]).forEach(function (dataKey) {
                        node.dataset[dataKey] = attrs[key][dataKey];
                    });
                } else if (attrs[key] !== undefined && attrs[key] !== null) {
                    node.setAttribute(key, String(attrs[key]));
                }
            });
        }
        if (Array.isArray(children)) {
            children.forEach(function (child) {
                if (child === null || child === undefined) return;
                node.appendChild(typeof child === 'string' ? document.createTextNode(child) : child);
            });
        }
        return node;
    }

    function safeJsonPretty(value) {
        try {
            return JSON.stringify(value, function (_key, v) {
                if (typeof v === 'number' && !Number.isFinite(v)) return String(v);
                return v;
            }, 2);
        } catch (_err) {
            return String(value);
        }
    }

    function extractMetricSource(payload, metricKey) {
        if (!payload || typeof payload !== 'object') return null;
        if (payload.metrics && typeof payload.metrics === 'object' && !Array.isArray(payload.metrics)) {
            if (metricKey in payload.metrics) return payload.metrics[metricKey];
        }
        if (Array.isArray(payload.metrics)) {
            const found = payload.metrics.find(function (m) { return m && m.key === metricKey; });
            if (found) return found;
        }
        if (metricKey === 'daily_activity' && Array.isArray(payload.daily_aggregates)) {
            return { daily_aggregates: payload.daily_aggregates };
        }
        if (metricKey === 'top_tickers' && Array.isArray(payload.top_tickers)) {
            return { top_tickers: payload.top_tickers };
        }
        return null;
    }

    function createAdminQualityPanel(container, initialPayload, initialOptions) {
        if (!container) {
            throw new Error('createAdminQualityPanel requires a mount element.');
        }

        const state = {
            payload: initialPayload,
            options: initialOptions || {},
            report: null,
            activeCategory: null,
            selectedMetricKey: null,
            recoveryLog: [],
            announcement: ''
        };

        function runValidation() {
            state.report = Validator.validateAdminQuality(state.payload, state.options);
            if (state.selectedMetricKey) {
                const stillExists = state.report.metrics.some(function (m) {
                    return m.key === state.selectedMetricKey;
                });
                if (!stillExists) {
                    state.selectedMetricKey = null;
                }
            }
        }

        function announce(message) {
            state.announcement = message;
            const liveRegion = container.querySelector('#swq-live-status');
            if (liveRegion) {
                liveRegion.textContent = message;
            }
        }

        function render() {
            const report = state.report;
            const totals = report.totals;
            const visibleMetrics = state.activeCategory
                ? report.metrics.filter(function (m) { return categoryCountForMetric(m, state.activeCategory) > 0; })
                : report.metrics;

            const selectedMetric = state.selectedMetricKey
                ? report.metrics.find(function (m) { return m.key === state.selectedMetricKey; }) || null
                : null;

            const rootFrag = document.createDocumentFragment();

            // Live status announcement region (accessible + visible summary)
            const summaryText = report.topLevelError
                ? report.topLevelError
                : totals.totalIssues === 0
                    ? 'All ' + totals.metricsChecked + ' metrics passed validation. Source data unaltered.'
                    : totals.metricsWithWarnings + ' of ' + totals.metricsChecked + ' metrics have warnings (' + totals.totalIssues + ' total issues). Source data unaltered.';

            const banner = el('div', {
                className: 'swq-status-banner',
                dataset: { status: report.overallStatus }
            }, [
                el('div', null, [
                    el('strong', { textContent: statusText(report.overallStatus) + ': ' }),
                    el('span', { textContent: summaryText })
                ]),
                el('span', {
                    className: 'swq-status-meta',
                    textContent: 'Checked ' + report.checkedAtFormatted
                })
            ]);
            rootFrag.appendChild(banner);

            const liveRegion = el('p', {
                id: 'swq-live-status',
                className: 'swq-sr-only',
                role: 'status',
                'aria-live': 'polite',
                textContent: state.announcement || summaryText
            });
            rootFrag.appendChild(liveRegion);

            // 4 category filter cards
            const summaryGrid = el('div', {
                className: 'swq-summary-grid',
                role: 'group',
                'aria-label': 'Filter metrics by data-quality defect category'
            });

            CATEGORY_META.forEach(function (cat) {
                const count = totals[cat.countProp];
                const isPressed = state.activeCategory === cat.key;
                const cardBtn = el('button', {
                    type: 'button',
                    className: 'swq-filter-card',
                    'aria-pressed': isPressed ? 'true' : 'false',
                    dataset: { category: cat.key }
                }, [
                    el('span', { className: 'swq-filter-label', textContent: cat.label }),
                    el('span', { className: 'swq-filter-value', textContent: String(count) }),
                    el('span', { className: 'swq-filter-hint', textContent: cat.hint })
                ]);
                cardBtn.addEventListener('click', function () {
                    state.activeCategory = state.activeCategory === cat.key ? null : cat.key;
                    const activeLabel = state.activeCategory ? cat.label : 'all categories';
                    state.announcement = 'Showing ' + activeLabel + '.';
                    render();
                });
                summaryGrid.appendChild(cardBtn);
            });
            rootFrag.appendChild(summaryGrid);

            // Per-metric quality section
            const metricsPanel = el('section', {
                className: 'swq-panel',
                'aria-labelledby': 'swq-metrics-heading'
            });

            const filterBar = el('div', { className: 'swq-filter-bar' }, [
                el('span', {
                    className: 'swq-zero-note',
                    textContent: totals.validZeroCounts + ' valid zero count' + (totals.validZeroCounts === 1 ? '' : 's') + ' preserved'
                })
            ]);

            if (state.activeCategory) {
                const clearBtn = el('button', {
                    type: 'button',
                    className: 'swq-btn swq-btn-sm',
                    id: 'swq-clear-filter',
                    textContent: 'Show all metrics'
                });
                clearBtn.addEventListener('click', function () {
                    state.activeCategory = null;
                    state.announcement = 'Cleared category filter. Showing all metrics.';
                    render();
                });
                filterBar.appendChild(clearBtn);
            }

            metricsPanel.appendChild(el('div', { className: 'swq-section-head' }, [
                el('div', null, [
                    el('h2', { id: 'swq-metrics-heading', className: 'swq-section-title', textContent: 'Per-metric quality warnings & recovery actions' }),
                    el('p', { className: 'swq-section-sub', textContent: 'Read-only inspection. Recovery actions never alter source data.' })
                ]),
                filterBar
            ]));

            const tableScroll = el('div', {
                className: 'swq-table-scroll',
                tabindex: '0',
                role: 'region',
                'aria-label': 'Per-metric data-quality table'
            });

            if (visibleMetrics.length === 0) {
                tableScroll.appendChild(el('p', {
                    className: 'swq-empty',
                    textContent: state.activeCategory
                        ? 'No metrics matched the selected defect category.'
                        : 'No metrics were present in this payload.'
                }));
            } else {
                const table = el('table', { className: 'swq-table' }, [
                    el('caption', { textContent: 'Per-metric data-quality status, snapshot freshness, warning and recovery action' }),
                    el('thead', null, [
                        el('tr', null, [
                            el('th', { scope: 'col', textContent: 'Metric' }),
                            el('th', { scope: 'col', textContent: 'Status' }),
                            el('th', { scope: 'col', textContent: 'Snapshot freshness' }),
                            el('th', { scope: 'col', textContent: 'Per-metric warning' }),
                            el('th', { scope: 'col', textContent: 'Recovery action' })
                        ])
                    ])
                ]);

                const tbody = el('tbody');
                visibleMetrics.forEach(function (metric) {
                    const isSelected = state.selectedMetricKey === metric.key;
                    const actionBtn = el('button', {
                        type: 'button',
                        className: metric.status === 'healthy' ? 'swq-btn swq-btn-sm' : 'swq-btn swq-btn-primary swq-btn-sm',
                        'aria-expanded': isSelected ? 'true' : 'false',
                        dataset: { metricAction: metric.key },
                        textContent: metric.recoveryAction.label
                    });
                    actionBtn.addEventListener('click', function () {
                        if (state.selectedMetricKey === metric.key) {
                            state.selectedMetricKey = null;
                            state.announcement = 'Closed recovery details for ' + metric.label + '.';
                        } else {
                            state.selectedMetricKey = metric.key;
                            state.announcement = 'Opened recovery action for ' + metric.label + '. Source data remains unaltered.';
                        }
                        render();
                        if (state.selectedMetricKey === metric.key) {
                            const panelHeading = container.querySelector('#swq-recovery-heading');
                            if (panelHeading) panelHeading.focus();
                        }
                    });

                    const row = el('tr', { dataset: { metricRow: metric.key } }, [
                        el('th', { scope: 'row' }, [
                            el('span', { textContent: metric.label }),
                            el('span', { className: 'swq-metric-key', textContent: metric.key })
                        ]),
                        el('td', null, [
                            el('span', {
                                className: 'swq-badge',
                                dataset: { status: metric.status }
                            }, [
                                el('span', { 'aria-hidden': 'true', textContent: statusIcon(metric.status) }),
                                el('span', { textContent: statusText(metric.status) })
                            ])
                        ]),
                        el('td', null, [
                            el('span', { className: 'swq-freshness-main', textContent: metric.snapshot.freshnessLabel }),
                            el('span', {
                                className: 'swq-freshness-sub',
                                textContent: 'Captured: ' + metric.snapshot.capturedAtFormatted + ' (SLA ' + metric.snapshot.maxAgeMinutes + 'm)'
                            })
                        ]),
                        el('td', null, [
                            el('p', { className: 'swq-warning-text', textContent: metric.warning })
                        ]),
                        el('td', null, [actionBtn])
                    ]);
                    tbody.appendChild(row);
                });

                table.appendChild(tbody);
                tableScroll.appendChild(table);
            }

            metricsPanel.appendChild(tableScroll);
            rootFrag.appendChild(metricsPanel);

            // Interactive Recovery & Inspection Panel for selected metric
            if (selectedMetric) {
                const recoveryPanel = el('section', {
                    id: 'swq-recovery-panel',
                    className: 'swq-panel swq-recovery-panel',
                    'aria-labelledby': 'swq-recovery-heading'
                });

                const closeBtn = el('button', {
                    type: 'button',
                    className: 'swq-btn swq-btn-sm',
                    id: 'swq-close-recovery',
                    textContent: 'Close'
                });
                closeBtn.addEventListener('click', function () {
                    const prevKey = selectedMetric.key;
                    state.selectedMetricKey = null;
                    state.announcement = 'Closed recovery details for ' + selectedMetric.label + '.';
                    render();
                    const trigger = container.querySelector('[data-metric-action="' + prevKey + '"]');
                    if (trigger) trigger.focus();
                });

                recoveryPanel.appendChild(el('div', { className: 'swq-section-head' }, [
                    el('div', null, [
                        el('h2', {
                            id: 'swq-recovery-heading',
                            className: 'swq-section-title',
                            tabindex: '-1',
                            textContent: 'Recovery action · ' + selectedMetric.label
                        }),
                        el('p', {
                            className: 'swq-section-sub',
                            textContent: selectedMetric.recoveryAction.summary + ' ' + selectedMetric.recoveryAction.nonDestructiveNote
                        })
                    ]),
                    closeBtn
                ]));

                const stepsCard = el('div', { className: 'swq-subcard' }, [
                    el('h3', { textContent: 'Recommended non-destructive steps' })
                ]);
                const stepsList = el('ol', { className: 'swq-steps' });
                selectedMetric.recoveryAction.steps.forEach(function (stepText) {
                    stepsList.appendChild(el('li', { textContent: stepText }));
                });
                stepsCard.appendChild(stepsList);

                const issuesCard = el('div', { className: 'swq-subcard' }, [
                    el('h3', { textContent: 'Flagged issues (' + selectedMetric.issues.length + ')' })
                ]);
                if (selectedMetric.issues.length === 0) {
                    issuesCard.appendChild(el('p', {
                        className: 'swq-section-sub',
                        textContent: 'No defects detected. Valid zero count: ' + selectedMetric.validZeroCount + '.'
                    }));
                } else {
                    const issueList = el('ul', { className: 'swq-issue-list' });
                    selectedMetric.issues.forEach(function (issue) {
                        issueList.appendChild(el('li', { className: 'swq-issue-item' }, [
                            el('div', { className: 'swq-issue-meta' }, [
                                el('span', {
                                    className: 'swq-badge',
                                    dataset: { status: issue.severity === 'error' ? 'error' : 'warning' },
                                    textContent: issue.category.replace('_', ' ')
                                }),
                                el('code', { className: 'swq-code', textContent: issue.location })
                            ]),
                            el('div', { textContent: issue.message }),
                            el('div', { className: 'swq-freshness-sub' }, [
                                el('span', { textContent: 'Untouched raw value: ' }),
                                el('code', { className: 'swq-code', textContent: issue.rawValue })
                            ])
                        ]));
                    });
                    issuesCard.appendChild(issueList);
                }

                recoveryPanel.appendChild(el('div', { className: 'swq-recovery-grid' }, [stepsCard, issuesCard]));

                const rawSource = extractMetricSource(state.payload, selectedMetric.key);
                const rawDetails = el('details', { className: 'swq-raw-details' }, [
                    el('summary', { textContent: 'Inspect untouched raw metric JSON (read-only)' }),
                    el('pre', { className: 'swq-raw-pre', textContent: safeJsonPretty(rawSource) })
                ]);
                recoveryPanel.appendChild(rawDetails);

                const logBtn = el('button', {
                    type: 'button',
                    className: 'swq-btn swq-btn-primary swq-btn-sm',
                    id: 'swq-log-recovery',
                    textContent: 'Log non-destructive recovery request'
                });
                logBtn.addEventListener('click', function () {
                    const entry = {
                        metricKey: selectedMetric.key,
                        metricLabel: selectedMetric.label,
                        actionId: selectedMetric.recoveryAction.id,
                        actionLabel: selectedMetric.recoveryAction.label,
                        issueCount: selectedMetric.issues.length,
                        loggedAt: report.checkedAtFormatted
                    };
                    state.recoveryLog.unshift(entry);
                    announce('Logged recovery request for ' + selectedMetric.label + '. Source data remains unaltered.');
                    render();
                });

                recoveryPanel.appendChild(el('div', { className: 'swq-recovery-actions' }, [
                    logBtn,
                    el('span', {
                        className: 'swq-section-sub',
                        textContent: 'Records an operator request in this session only; source telemetry is never modified.'
                    })
                ]));

                rootFrag.appendChild(recoveryPanel);
            }

            // Session Recovery Request Log
            const logPanel = el('section', {
                className: 'swq-panel',
                'aria-labelledby': 'swq-log-heading'
            });

            const logHeaderChildren = [
                el('div', null, [
                    el('h2', { id: 'swq-log-heading', className: 'swq-section-title', textContent: 'Recovery request log' }),
                    el('p', { className: 'swq-section-sub', textContent: 'Non-destructive operator requests queued during this inspection.' })
                ])
            ];
            if (state.recoveryLog.length > 0) {
                const clearLogBtn = el('button', {
                    type: 'button',
                    className: 'swq-btn swq-btn-sm',
                    id: 'swq-clear-log',
                    textContent: 'Clear log'
                });
                clearLogBtn.addEventListener('click', function () {
                    state.recoveryLog = [];
                    state.announcement = 'Cleared recovery request log.';
                    render();
                });
                logHeaderChildren.push(clearLogBtn);
            }

            logPanel.appendChild(el('div', { className: 'swq-section-head' }, logHeaderChildren));

            if (state.recoveryLog.length === 0) {
                logPanel.appendChild(el('p', {
                    className: 'swq-section-sub',
                    textContent: 'No recovery requests logged yet. Select a metric recovery action above to review and queue a request.'
                }));
            } else {
                const logList = el('ul', { className: 'swq-log-list', id: 'swq-recovery-log-list' });
                state.recoveryLog.forEach(function (entry) {
                    logList.appendChild(el('li', { className: 'swq-log-item' }, [
                        el('strong', { textContent: entry.metricLabel + ' — ' + entry.actionLabel }),
                        el('span', {
                            className: 'swq-freshness-sub',
                            textContent: 'Action ID: ' + entry.actionId + ' · Issues flagged: ' + entry.issueCount + ' · Reference clock: ' + entry.loggedAt + ' · Source data unaltered'
                        })
                    ]));
                });
                logPanel.appendChild(logList);
            }

            rootFrag.appendChild(logPanel);

            container.replaceChildren(rootFrag);
        }

        runValidation();
        render();

        return {
            update: function (nextPayload, nextOptions) {
                state.payload = nextPayload;
                if (nextOptions !== undefined) {
                    state.options = nextOptions || {};
                }
                state.activeCategory = null;
                state.selectedMetricKey = null;
                runValidation();
                state.announcement = 'Updated quality check for ' + state.report.totals.metricsChecked + ' metrics. Source data unaltered.';
                render();
                return state.report;
            },
            getReport: function () {
                return state.report;
            },
            getRecoveryLog: function () {
                return state.recoveryLog.slice();
            }
        };
    }

    return {
        createAdminQualityPanel,
        validateAdminQuality: Validator.validateAdminQuality
    };
}));
