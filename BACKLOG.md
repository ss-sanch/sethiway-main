# Development queue
SW-01 completed as a diagnostic. See REVIEW.md. Gemini owns the following isolated follow-up. ChatGPT reviews it. Never push to main or the pilot branch, deploy, use production data or spend money.
## SW-01B • Ready for Gemini
Start from bf50256b1e18c833ec1d236519e26844d16be3ad on gemini/sw-01-chart. Create gemini/sw-01b-mobile or resume that branch after checking its history. Preserve the tests. Use synthetic data only.
Fix SethiStock mobile timeframe layout. Keep every period and percentage visible without clipping or page overflow. Preserve keyboard order, focus and one-time scroll. Do not hide overflow to mask the issue. Run both card and search routes at 390 and 1440 px, also check 320 px. Assert all controls fit, capture screenshots and report actual metrics.
In a separate commit fix suggestion selection using the existing search form. Test a real dropdown click with a mocked MSFT result, exactly one analysis submission, no page errors and working manual submission. Keep financial calculations unchanged.
Append results to PROGRESS.md. Push only gemini/sw-01b-mobile, confirm remote SHA, report blockers then stop.
## Waiting
SW-02 slow quote recovery and cached data labels.
