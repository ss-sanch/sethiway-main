# Development queue
## Ready for Gemini
Unless explicitly pinned below, each item uses the same independent base gemini/sw-01b-mobile at 6d9b52ea2b6156798438d7affc75abfe089cb558. Never stack unfinished changes. Read REVIEW.md for decisions. Select one eligible item in order, prioritising corrections. Each run can move past submitted work. Check actual remote branches before choosing.
SW-16 | output gemini/sw-16-import | base gemini/sw-12-preview at fabc48d1ad89de1feb22cab1d800215602eea7ea
Fix Market Risk Lab portfolio import in sethiquant.html. Validate the complete snapshot before changing positions. Missing, null or invalid weights must never produce a partial book. On first import failure block risk submission until a valid retry or explicit choice of another book. Preserve valid prior positions on failed re-import with a clear warning. Use synthetic SW-11 cases from ae3dbaeca2179bb487f2e2449aa24899bf54961e adapted to this preview. Check 60/40 in both orders, invalid weights, HTTP 500, network loss, retry, no starter submission and unchanged source at 390 and 1440 px. No changes to risk maths.

SW-17 | output gemini/sw-17-largest | base gemini/sw-01b-mobile at 6d9b52ea2b6156798438d7affc75abfe089cb558
Correct the SethiPortfolio largest-position card in sethiportfolio.html without reordering holdings. Test 40% AAPL before 60% MSFT and the reverse. Both must show MSFT 60%. Test ties, missing weights, empty data and all invalid values with no fabricated percentage. Verify input remains unchanged.

SW-20 | output gemini/sw-20-save-layout | base gemini/sw-12-preview at fabc48d1ad89de1feb22cab1d800215602eea7ea
19 Dec founder review on local Chrome (about 1920 px): MSFT retry recovered and saving worked, but changing Save to Saved pushed Test Risk below the ticker. Keep all three desktop actions aligned on one row at this width in both states. Reserve enough space for both labels and adjust gaps as needed. Allow deliberate wrapping on narrow screens without movement on toggle. Preserve keyboard focus, aria-pressed, watchlist behaviour, price and score. Test Save → Saved → Save at 1920, 1440, 390 and 320 with synthetic MSFT. Compare button positions before and after, check overflow, and report any missing real styling as unverified. Limit changes to stock header layout and tests.

SW-21 | output gemini/sw-21-stock-preview | base main at 45a07d99e231a94442aa5ac362cbe7724e2d4e9d
Prepare ONE development-only SethiStock preview combining reviewed mobile/search fixes (6d9b52ea2b6156798438d7affc75abfe089cb558), data recovery (68ce3b6de445ebcba7203ff1bc5b4be2c51de482) and financial trends (7a12ea6f741c3ee700c7763ed2be8040f4d4bf9f). Port only relevant app and test changes, preserving main homepage labels. Reconcile overlapping financial rendering explicitly. No other features. Use synthetic data to test autocomplete, cached → retry, ticker switching, matched and mismatched reporting dates and negative cash flow. Run existing relevant checks. Capture private desktop/mobile evidence with real styling where available, explicitly flag missing assets without repeating blocked dependency checks. Give one short review summary with visible changes, test outcomes, unresolved issues and preview path. No release or deployment.

SW-18 | output gemini/sw-18-storage | base gemini/sw-12-preview at fabc48d1ad89de1feb22cab1d800215602eea7ea
Guard SethiStock visitor ID storage access in sethistock.html. Reproduce denied storage first. Skip unavailable tracking without persisting elsewhere. With synthetic MSFT then AAPL, blocked reads and writes must cause zero uncaught storage exceptions, working search and chart, and no leaked requests. Verify normal storage still works. Leave history and watchlist code untouched.

SW-19 | output gemini/sw-19-resume-date | base gemini/sw-10-resume at bf3c3a7c17017bcc59d4380ed845d63c5ad57152
Test returning visitors with synthetic data only. Add tests/sw19/ and SW-19.md plus progress. Analyse MSFT then AAPL, reload via Continue and compare ticker, fragment, displayed quote time and visit date. Test cached quote older than visit, absent timestamp and failed second search. Record mismatches without editing the app. Intercept all external traffic.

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
