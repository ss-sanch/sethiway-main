# Development queue
## Ready for Gemini
SW-02 | base gemini/sw-01b-mobile | output gemini/sw-02-recovery
Improve SethiStock quote recovery. Reproduce a slow response and 503 using local fixtures. Check whether missing chart scripts affect the failure. Show a bounded loading state, then an accessible error and Retry for the same symbol. Never label placeholder or stale prices live. Distinguish cached data and show its timestamp when supplied. Prevent late responses overwriting newer searches. Preserve autocomplete and chart navigation. Test timeout, 503 then success, cached and normal quotes, and switching tickers at 390 and 1440 px. Document unavailable checks. No backend changes.
## Handover
Read this queue from overnight/sethiway-pilot each run. Only one ready assignment. Resume the named output branch if it exists. Stop on a matching submitted marker in PROGRESS.md unless REVIEW.md requests a revision. Append "SW-02 SUBMITTED" (substitute current ID), base SHA, tests, limitations and preview steps on the output branch only. Never merge, deploy or force push.
## Later, awaiting independent review
SW-04 Replace the visitor link to locked portfolio admin with a usable public journey. Preserve admin controls.
SW-05 Pass the researched ticker to a clearly labelled risk example.
SW-06 Check styled mobile and desktop layouts with assets available.
## History
# Development queue
SW-01 completed as a diagnostic. See REVIEW.md. Gemini owns the following isolated follow-up. ChatGPT reviews it. Never push to main or the pilot branch, deploy, use production data or spend money.
## SW-01B • Submitted for review, do not repeat
Start from bf50256b1e18c833ec1d236519e26844d16be3ad on gemini/sw-01-chart. Create gemini/sw-01b-mobile or resume that branch after checking its history. Preserve the tests. Use synthetic data only.
Fix SethiStock mobile timeframe layout. Keep every period and percentage visible without clipping or page overflow. Preserve keyboard order, focus and one-time scroll. Do not hide overflow to mask the issue. Run both card and search routes at 390 and 1440 px, also check 320 px. Assert all controls fit, capture screenshots and report actual metrics.
In a separate commit fix suggestion selection using the existing search form. Test a real dropdown click with a mocked MSFT result, exactly one analysis submission, no page errors and working manual submission. Keep financial calculations unchanged.
Append results to PROGRESS.md. Push only gemini/sw-01b-mobile, confirm remote SHA, report blockers then stop.


## SW-03 • Report received • Product audit only
Read this brief on overnight/sethiway-pilot. Inspect the latest gemini/sw-01b-mobile version locally. Record its SHA. Create claude/sw-03-audit from that version. If the report already exists, stop.
Use one session. Inspect the homepage and four tools at 390 and 1440 px using local fixtures. Trace the Microsoft example from discovery through research to portfolio and risk. Record where someone gets stuck, how stale or unavailable data is explained and what is worth returning for tomorrow. Spot-check one calculation with synthetic inputs. No production data calls, sign-ins or paid services.
Inspect public simplytk.com pages for two useful design patterns. Cite URLs and suggest original adaptations. Separate observations, hypotheses and untested steps. Keep screenshots as private Antigravity artefacts.
Write SW-03-AUDIT.md in UK English, under 900 words. Include tested coverage, five ranked improvements with reproduction steps, impact, effort and acceptance tests, and one recommended first build. Commit only this report and push only claude/sw-03-audit. Verify remote SHA. No code changes, merges, deployments or edits to shared instructions.
