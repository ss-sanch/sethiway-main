# Development queue
## Ready for Gemini
Unless explicitly pinned below, each item uses the same independent base gemini/sw-01b-mobile at 6d9b52ea2b6156798438d7affc75abfe089cb558. Never stack unfinished changes. Read REVIEW.md for decisions. Select one eligible item in order, prioritising corrections. Each run can move past submitted work. Check actual remote branches before choosing.
SW-23 | output gemini/sw-23-confirmed-resume | base gemini/sw-10-resume at bf3c3a7c17017bcc59d4380ed845d63c5ad57152
Fix the premature history write in sethiway-history.js. With AAPL saved, load a failing FAILCO direct URL, change fragment and refresh. Preserve the exact prior destination and visit time until a successful analysis. On first failed visit create no stock shortcut. A subsequent successful MSFT result should store the correct fragment and time. Test late results, blocked storage and other tools. Use SW-19 evidence at 4e78bc39f1e328ffe6e94e748c90c95779e3233e and update only dedicated regression tests plus history code and progress.

SW-24 | output gemini/sw-24-stock-overview | base gemini/sw-21-stock-preview at 06c033b57b97f93a9b896d3843f5d95613d06cee
Make the first SethiStock screen easier to scan. Use scoped styling and layout only in the stock overview. Group ticker, price, change and quote time above the chart, make the selected period obvious and give loading, cached and failed states distinct text and visual hierarchy. Preserve controls, IDs, financial logic and request counts. Use original styling. With synthetic MSFT test keyboard focus, retry, negative change, long ticker and chart navigation at 320, 390, 1440 and 1920 px. Record before and after privately and label substitute styles.

SW-25 | output gemini/sw-25-quote-clock | base gemini/sw-12-preview at fabc48d1ad89de1feb22cab1d800215602eea7ea
Prevent implausible future quote times from displaying as current in SethiStock. Limit to timestamp helpers and status text. Freeze time, test a quote one day ahead, invalid or missing date, older cached quote with newer chart time, and a valid UTC quote. Show unknown quote time when invalid, preserve price and cache status, and rerun SW-02. No new requests.

SW-26 | output gemini/sw-26-risk-roundtrip | base gemini/sw-16-import at 46689f30cbf2aac4eb4b9dfde17435bba70a3548
Verify the SethiPortfolio to Risk Lab journey with synthetic snapshots and intercepted requests. Tests under tests/sw26/ and SW-26.md plus progress only. Compare holdings, invested capital and risk request for 60/40, reversed order and 60/20 plus 20 cash. Check failed re-import preserves the last good book, no portfolio writes, no starter submission, and retry at 390 and 1440 px. Report discrepancies with exact inputs.

SW-14 | output gemini/sw-14-preview-render | base gemini/sw-12-preview at fabc48d1ad89de1feb22cab1d800215602eea7ea
Skip until real local assets are available. Do not repeat the SW-06 dependency check unchanged. Verify the accepted preview with real Tailwind styling and Plotly 2.27.0 using locally available assets and intercepted fixture data. Tests and SW-14.md only plus progress. Verify computed responsive styles and a real Plotly trace before judging either width. At 390 and 1440 px test card and keyboard search to MSFT Price Chart, focus below header, no horizontal overflow, then AAPL Save and Test risk. Keep screenshots private. If real assets are unavailable, record the missing dependency once and move on. No substitute renderer or live requests.

SW-15 | output gemini/sw-15-watchlist-return | base gemini/sw-04-visitor at 9d47353933946b7e26c6712001d9fc5c5fb44830
Test returning guest watchlists in isolation using local synthetic quotes. Limit changes to tests/sw15/, SW-15.md and progress. Save MSFT twice through separate visits without creating duplicates, add AAPL, reload, remove only MSFT and check AAPL survives. Test storage denied and cancelled sign-in. Verify visible state against stored symbols and flag any false success. Intercept external calls. No real account or new tracking.

## Blocked
SW-06 | gemini/sw-06-visual at 5bfca79f25145d70bc9b179f02ebec651f825d1d | base 6d9b52ea2b6156798438d7affc75abfe089cb558. Resume only after real styling and chart assets become available.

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

SW-10 accepted in isolation on 19 December 2026 at bf3c3a7c17017bcc59d4380ed845d63c5ad57152.
SW-11 accepted as audit evidence on 19 December 2026 at ae3dbaeca2179bb487f2e2449aa24899bf54961e.
SW-13 accepted in isolation on 19 December 2026 at 7a12ea6f741c3ee700c7763ed2be8040f4d4bf9f.

SW-17 accepted in isolation on 20 December 2026 at faf0d34cb06c33873d8dad21af3283df2f5c6daa.
SW-20 accepted for fixture preview on 20 December 2026 at 99b7ab4de0c6b944d165cd6e0248b809aa2b5012.
SW-21 accepted for fixture preview on 20 December 2026 at 06c033b57b97f93a9b896d3843f5d95613d06cee.

SW-16 accepted in isolation on 21 December 2026 at 46689f30cbf2aac4eb4b9dfde17435bba70a3548.
SW-18 accepted in isolation on 21 December 2026 at c5522efcaa0ac7c93d23dbc9cd733107c2486d7d.
SW-19 accepted as diagnostic evidence on 21 December 2026 at 4e78bc39f1e328ffe6e94e748c90c95779e3233e.
SW-22 accepted as diagnostic evidence on 21 December 2026 at e7a1512e5d5964a6450c044dc2c2a1d08cc1225c.
