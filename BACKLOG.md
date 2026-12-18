# Development queue
## Ready for Gemini
Unless explicitly pinned below, each item uses the same independent base gemini/sw-01b-mobile at 6d9b52ea2b6156798438d7affc75abfe089cb558. Never stack unfinished changes. Read REVIEW.md for decisions. Select one eligible item in order, prioritising corrections. Each run can move past submitted work. Check actual remote branches before choosing.
SW-13 | gemini/sw-13-trends
SethiStock financial history. Take inspiration from Joseph Carlson's Qualtrim emphasis on interactive charts. Build an original compact view answering whether revenue growth translates into free cash flow. Reuse existing financial history, period controls and chart infrastructure. Compare aligned revenue and FCF across reporting periods and show FCF margin (100 × FCF / revenue) separately, with units, fiscal dates and accessible values. Extend existing charts without duplicating them. No extra requests or inferred data. Preserve negative cash flow, distinguish missing values from zero and mark margin unavailable for non-positive revenue. Test annual and quarterly switches, sparse histories and mobile/desktop using synthetic fixtures. Verify 200 revenue and -10 FCF shows -5%. Keep existing valuation logic intact. No paid access, copied assets or trading recommendations.

SW-06 | gemini/sw-06-visual
Review the styled homepage and four tools at 390 and 1440 px with synthetic fixtures. Verify CSS and chart scripts loaded before judging layout. Record screenshots privately. Submit SW-06.md with three reproducible findings and concrete fixes or record a blocker. No app edits.

SW-10 | output gemini/sw-10-resume
Check whether local history preserves the last successfully analysed ticker when a visitor changes from MSFT to AAPL within SethiStock. Use the shared base above. Limit edits to sethiway-history.js and dedicated tests plus progress. Preserve the fragment and existing history format. Test a successful switch, failed search, late older result, refresh and unavailable storage. Continue must reopen the last successful ticker. Do not save typed text or add tracking.

SW-11 | output gemini/sw-11-portfolio-audit
Trace a synthetic two-holding portfolio into Market Risk Lab from the shared base above. Submit only tests under tests/sw11/, SW-11.md and progress. Check MSFT 60% and AAPL 40%, reversed order, missing weights and failed import. Assert the original portfolio stays unchanged, compare displayed and submitted weights, and flag silent substitution of starter positions. Intercept every external request. Report reproducible failures with expected and actual values at 390 and 1440 px.

SW-14 | output gemini/sw-14-preview-render | base gemini/sw-12-preview at fabc48d1ad89de1feb22cab1d800215602eea7ea
Verify the accepted preview with real Tailwind styling and Plotly 2.27.0 using locally available assets and intercepted fixture data. Tests and SW-14.md only plus progress. Verify computed responsive styles and a real Plotly trace before judging either width. At 390 and 1440 px test card and keyboard search to MSFT Price Chart, focus below header, no horizontal overflow, then AAPL Save and Test risk. Keep screenshots private. If real assets are unavailable, record the missing dependency once and move on. No substitute renderer or live requests.

SW-15 | output gemini/sw-15-watchlist-return | base gemini/sw-04-visitor at 9d47353933946b7e26c6712001d9fc5c5fb44830
Test returning guest watchlists in isolation using local synthetic quotes. Limit changes to tests/sw15/, SW-15.md and progress. Save MSFT twice through separate visits without creating duplicates, add AAPL, reload, remove only MSFT and check AAPL survives. Test storage denied and cancelled sign-in. Verify visible state against stored symbols and flag any false success. Intercept external calls. No real account or new tracking.

## Handover
Check each output branch's PROGRESS.md for its own ID. Skip SUBMITTED, BLOCKED and accepted work unless REVIEW.md explicitly requests a new revision for the current SHA. Skip active work under six hours old. Resume stale partial work only if safe. Never force push. No available work means stop immediately. For each submission append the ID and SUBMITTED or BLOCKED, tested base SHA, tests, unresolved limitations and preview steps to PROGRESS.md on its own output only. Verify pushed SHA. Do not repeat a blocked attempt without a changed condition.
## History
SW-01B submitted. SW-03 audit received. See Git history for earlier briefs.

SW-02 accepted in isolation on 17 December 2026 at 68ce3b6de445ebcba7203ff1bc5b4be2c51de482.
SW-04 accepted in isolation on 17 December 2026 at 9d47353933946b7e26c6712001d9fc5c5fb44830.
SW-05 accepted in isolation on 17 December 2026 at b472519a7d0d90299c218867c6217a22bf4cb955.
SW-07 accepted in isolation on 17 December 2026 at 02236b664439c2e0d5ab82f75e55171698c57675.

SW-08 accepted for isolated review on 18 December 2026 at 170059dc46a5ebe692ccb2d82f7941906ed95668.
SW-09 accepted for isolated review on 18 December 2026 at cd834f6f083b9003219c2356e5311efe7e198e60.
SW-12 accepted for fixture preview only on 18 December 2026 at fabc48d1ad89de1feb22cab1d800215602eea7ea.
