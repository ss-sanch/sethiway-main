# Development queue
## Ready for Gemini
Each item uses the same independent base gemini/sw-01b-mobile at 6d9b52ea2b6156798438d7affc75abfe089cb558. Never stack unfinished changes. Read REVIEW.md for decisions. Select one eligible item in order, prioritising corrections. Each run can move past submitted work. Check actual remote branches before choosing.
SW-08 | gemini/sw-08-macro
Show SethiMacro data freshness near affected indicators using payload timestamps. Avoid claiming freshness when unknown. Test fresh, stale, mixed and unavailable fixtures and preserve existing units.

SW-12 | gemini/sw-12-preview
Prepare an isolated preview of the four accepted revisions SW-02, SW-04, SW-05 and SW-07 pinned in History. From the shared base apply only their app and test diffs locally, resolving overlaps deliberately. No merges or changes to source branches, main or hosting. Keep only this task's progress entry in addition to base history. Preserve guest watchlist and owner access alongside Test risk. With fixtures test a delayed MSFT to AAPL switch, retry, correct cached price time, visitor save, existing risk positions and dated Continue. Run existing checks and test 390 and 1440 px with CSS and charts actually loaded. Record unavailable checks honestly. Supply one Live Server walkthrough and private screenshots. No release.

SW-13 | gemini/sw-13-trends
SethiStock financial history. Take inspiration from Joseph Carlson's Qualtrim emphasis on interactive charts. Build an original compact view answering whether revenue growth translates into free cash flow. Reuse existing financial history, period controls and chart infrastructure. Compare aligned revenue and FCF across reporting periods and show FCF margin (100 × FCF / revenue) separately, with units, fiscal dates and accessible values. Extend existing charts without duplicating them. No extra requests or inferred data. Preserve negative cash flow, distinguish missing values from zero and mark margin unavailable for non-positive revenue. Test annual and quarterly switches, sparse histories and mobile/desktop using synthetic fixtures. Verify 200 revenue and -10 FCF shows -5%. Keep existing valuation logic intact. No paid access, copied assets or trading recommendations.

SW-09 | gemini/sw-09-labels
Clarify the four homepage tool actions and page titles with consistent plain-English verbs and names. Preserve links, brand and card alignment. Check 320, 390 and 1440 px, tab order and search links.

SW-06 | gemini/sw-06-visual
Review the styled homepage and four tools at 390 and 1440 px with synthetic fixtures. Verify CSS and chart scripts loaded before judging layout. Record screenshots privately. Submit SW-06.md with three reproducible findings and concrete fixes or record a blocker. No app edits.

SW-10 | output gemini/sw-10-resume
Check whether local history preserves the last successfully analysed ticker when a visitor changes from MSFT to AAPL within SethiStock. Use the shared base above. Limit edits to sethiway-history.js and dedicated tests plus progress. Preserve the fragment and existing history format. Test a successful switch, failed search, late older result, refresh and unavailable storage. Continue must reopen the last successful ticker. Do not save typed text or add tracking.

SW-11 | output gemini/sw-11-portfolio-audit
Trace a synthetic two-holding portfolio into Market Risk Lab from the shared base above. Submit only tests under tests/sw11/, SW-11.md and progress. Check MSFT 60% and AAPL 40%, reversed order, missing weights and failed import. Assert the original portfolio stays unchanged, compare displayed and submitted weights, and flag silent substitution of starter positions. Intercept every external request. Report reproducible failures with expected and actual values at 390 and 1440 px.

## Handover
Check each output branch's PROGRESS.md for its own ID. Skip SUBMITTED, BLOCKED and accepted work unless REVIEW.md explicitly requests a new revision for the current SHA. Skip active work under six hours old. Resume stale partial work only if safe. Never force push. No available work means stop immediately. For each submission append the ID and SUBMITTED or BLOCKED, tested base SHA, tests, unresolved limitations and preview steps to PROGRESS.md on its own output only. Verify pushed SHA. Do not repeat a blocked attempt without a changed condition.
## History
SW-01B submitted. SW-03 audit received. See Git history for earlier briefs.

SW-02 accepted in isolation on 17 December 2026 at 68ce3b6de445ebcba7203ff1bc5b4be2c51de482.
SW-04 accepted in isolation on 17 December 2026 at 9d47353933946b7e26c6712001d9fc5c5fb44830.
SW-05 accepted in isolation on 17 December 2026 at b472519a7d0d90299c218867c6217a22bf4cb955.
SW-07 accepted in isolation on 17 December 2026 at 02236b664439c2e0d5ab82f75e55171698c57675.
