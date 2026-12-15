# Development queue
Read AGENTS.md and PILOT.md first. Check the latest pilot and task branch before each run. Do not duplicate finished work.
## SW-01 • Gemini • Ready for browser verification
Start from overnight/sethiway-pilot. Create gemini/sw-01-chart only if absent. Work only on that feature branch. If the checkout is missing or dirty, stop and explain. Never force push.
Use Python Playwright with local fixtures and no production data requests. At 390 and 1440 px, use both the homepage card and search to reach Price Chart, then select MSFT. Confirm the selected period is visible below the header, Tab moves to the next control, and changing periods does not force another scroll. Record the actual behaviour and capture screenshots as Antigravity artefacts.
Commit only the reproducible checks, synthetic fixtures and PROGRESS.md evidence. Push the feature branch and verify its remote SHA. Report a blocked push accurately. No app edits, PRs, merges or deployments for this trial.
## Waiting for review
SW-02. Reproduce a delayed or failed quote and design retry behaviour. Check cached prices are dated. Do not start until assigned.
