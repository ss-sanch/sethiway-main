# Development queue
## Ready for Gemini
Each item uses the same independent base gemini/sw-01b-mobile at 6d9b52ea2b6156798438d7affc75abfe089cb558. Never stack unfinished changes. Read REVIEW.md for decisions. Select one eligible item in order, prioritising corrections. Each run can move past submitted work. Check actual remote branches before choosing.
SW-02 | base gemini/sw-01b-mobile | output gemini/sw-02-recovery
Improve SethiStock quote recovery. Reproduce a slow response and 503 using local fixtures. Check whether missing chart scripts affect the failure. Show a bounded loading state, then an accessible error and Retry for the same symbol. Never label placeholder or stale prices live. Distinguish cached data and show its timestamp when supplied. Prevent late responses overwriting newer searches. Preserve autocomplete and chart navigation. Test timeout, 503 then success, cached and normal quotes, and switching tickers at 390 and 1440 px. Document unavailable checks. No backend changes.

SW-04 | gemini/sw-04-visitor
Replace the public SethiStock Add to Portfolio admin dead end with a clearly labelled visitor action using the existing Save or watchlist path. Avoid a duplicate Save button. Test guest, signed-in fixture, cancel and ticker switch. Preserve owner access and never write to real accounts. Limit changes to the action area.

SW-05 | gemini/sw-05-risk
Add a separate Test risk link beside the stock analysis results. Pass only the validated ticker to SethiQuant Market Risk Lab. Prefill a clearly labelled hypothetical example only on explicit request with no existing positions. Never overwrite holdings. Test MSFT, invalid input, empty input, existing portfolio and weights summing to 100%.

SW-07 | gemini/sw-07-continue
Improve the homepage Continue shortcut with the last visit date using existing local history. Distinguish visit time from price time. Hide on first visit. Test missing or invalid dates, keyboard focus, clear history and correct ticker link. No new tracking.

SW-08 | gemini/sw-08-macro
Show SethiMacro data freshness near affected indicators using payload timestamps. Avoid claiming freshness when unknown. Test fresh, stale, mixed and unavailable fixtures and preserve existing units.

SW-09 | gemini/sw-09-labels
Clarify the four homepage tool actions and page titles with consistent plain-English verbs and names. Preserve links, brand and card alignment. Check 320, 390 and 1440 px, tab order and search links.

SW-06 | gemini/sw-06-visual
Review the styled homepage and four tools at 390 and 1440 px with synthetic fixtures. Verify CSS and chart scripts loaded before judging layout. Record screenshots privately. Submit SW-06.md with three reproducible findings and concrete fixes or record a blocker. No app edits.

## Handover
Check each output branch's PROGRESS.md for its own ID. Skip SUBMITTED, BLOCKED and accepted work unless REVIEW.md explicitly requests a new revision for the current SHA. Skip active work under six hours old. Resume stale partial work only if safe. Never force push. No available work means stop immediately. For each submission append the ID and SUBMITTED or BLOCKED, tested base SHA, tests, unresolved limitations and preview steps to PROGRESS.md on its own output only. Verify pushed SHA. Do not repeat a blocked attempt without a changed condition.
## History
SW-01B submitted. SW-03 audit received. See Git history for earlier briefs.
