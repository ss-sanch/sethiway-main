'use strict';

const E = require('../../markets/edition.js');

function makeSyntheticEdition(overrides = {}) {
    const day = overrides.day || '2026-12-29';
    const mode = overrides.mode || 'daily';
    const cutoff = overrides.cutoff || `${day}T06:00:00Z`;
    const sourceDate = overrides.sourceDate || day;
    const prefix = overrides.promptPrefix || '';
    const xss = overrides.xss || '';

    const sources = {
        eq: { name: `Alpha Exchange ${xss}`.trim(), date: sourceDate, url: 'https://equities.example.com/report' },
        rt: { name: 'Beta Central Bank', date: sourceDate, url: 'https://rates.example.org/release' },
        fx: { name: 'Gamma FX Desk', date: sourceDate, url: 'https://fx.example.net/bulletin' },
        cm: { name: 'Delta Commodities', date: sourceDate, url: 'https://commodities.example.co.uk/daily' },
        mc: { name: 'Epsilon Statistics', date: sourceDate, url: 'https://macro.example.edu/survey' }
    };

    const topicKeys = [
        ['Equities', 'eq'],
        ['Rates', 'rt'],
        ['FX', 'fx'],
        ['Commodities', 'cm'],
        ['Macro', 'mc']
    ];

    const topics = {};
    for (const [topic, srcId] of topicKeys) {
        topics[topic] = [0, 1, 2].map(idx => ({
            name: `${topic} Desk ${idx + 1} ${xss}`.trim().slice(0, 55),
            asof: `Synthetic ${day} · Session ${idx + 1}`,
            sources: [srcId],
            headline: `${topic} synthetic headline ${idx + 1} for ${day} ${xss}`.trim().slice(0, 125),
            figures: {
                [`${topic} metric`]: `${10 + idx * 2}%`,
                'Session move': `+${idx + 1}.5%`
            },
            standard: {
                prompt: `${prefix}${day} ${topic} standard Q${idx + 1}: what is ${10 + idx} + ${idx + 1}?`,
                options: [
                    `${10 + idx + idx + 1}`,
                    `${10 + idx + idx + 2}`,
                    `${10 + idx + idx + 3}`,
                    `${10 + idx + idx + 4}`
                ],
                why: `Synthetic standard explanation for ${topic} story ${idx + 1} (${day}). ${xss}`.trim()
            },
            advanced: {
                prompt: `${prefix}${day} ${topic} advanced Q${idx + 1}: what is ${(10 + idx) * 2} bps + ${idx + 1} bps?`,
                options: [
                    `${(10 + idx) * 2 + idx + 1} bps`,
                    `${(10 + idx) * 2 + idx + 2} bps`,
                    `${(10 + idx) * 2 + idx + 3} bps`,
                    `${(10 + idx) * 2 + idx + 4} bps`
                ],
                why: `Synthetic advanced explanation for ${topic} story ${idx + 1} (${day}). ${xss}`.trim()
            }
        }));
    }

    return {
        day,
        cutoff,
        mode,
        sources: overrides.sources || sources,
        topics: overrides.topics || topics
    };
}

module.exports = { makeSyntheticEdition, E };
