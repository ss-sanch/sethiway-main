# Development queue
## Ready for Gemini
Unless explicitly pinned below, each item uses the same independent base gemini/sw-01b-mobile at 6d9b52ea2b6156798438d7affc75abfe089cb558. Never stack unfinished changes. Read REVIEW.md for decisions. Select one eligible item in order, prioritising corrections. Each run can move past submitted work. Check actual remote branches before choosing.
Across all previews, use one clear heading per section. Avoid repeated units, stacked badges and tiny metadata. Keep essential context, source dates and warnings readable. For SW-31 to SW-35 use 320, 390 and 1440 px offline fixtures, report styling limitations and work on the assigned output only. Never deploy or incur costs. Create PROGRESS.md on the output if absent.

SW-27 | output gemini/sw-27-risk-capital | base gemini/sw-16-import at 46689f30cbf2aac4eb4b9dfde17435bba70a3548
Fix SW-26 D2 and D5 in SethiQuant. Restore invested capital together with imported positions in the same session, label it clearly and distinguish excluded cash. With the SW-26 fixtures at 6d5f0c4fe1e4990db29ce3c6e952babab5049938, import £100,000 with 60% MSFT, 20% AAPL and 20% cash. Reopen without query parameters. Verify £80,000 and 75/25 on screen and in the intercepted request. For legacy or corrupt records lacking valid capital require explicit confirmation or re-import before submission. Test 60/40 with no cash, blocked storage and failed re-import. Preserve custom holdings and risk maths.

SW-28 | output gemini/sw-28-portfolio-totals | base gemini/sw-17-largest at faf0d34cb06c33873d8dad21af3283df2f5c6daa
In SethiPortfolio prevent incomplete allocations being presented as ready for Risk Lab. Match SW-16 at 46689f30cbf2aac4eb4b9dfde17435bba70a3548 for total weight including cash. Show a clear explanation and disable both risk handoffs on invalid snapshots. Test 60/20 with zero cash, 60/20 with 20 cash, reversed 60/40, missing weight and both rounding boundaries. Preserve the largest-position fix and original holdings. No backend edits.

SW-31 | output gemini/sw-31-valuation | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9
Improve the lower SethiStock valuation section. Place assumptions beside the DCF results on wide screens, stack on mobile and put explanations behind one accessible disclosure. Preserve every input, unit, warning, calculation and chart. Test changing and resetting assumptions against the pinned base with identical synthetic inputs and outputs.

SW-32 | output gemini/sw-32-macro-charts | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9
Make the SethiMacro labour and inflation chart controls easier to use at phone and laptop widths. Keep titles and periods legible, group related controls and remove duplicated captions. Verify changing a period, keyboard access, missing data and the cached warning without live requests.

SW-33 | output gemini/sw-33-holdings | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9
Make SethiPortfolio open positions sortable by weight and return with accessible headings. Preserve default order, search, expansion, unavailable values and links. Test ties, negatives, clearing search and refresh. No reordering of source holdings or changes to calculations.

SW-34 | output gemini/sw-34-risk-layout | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9
Tighten SethiQuant Market Risk Lab before analysis. Reduce empty space and put the action near the portfolio inputs. Preserve the hypothetical holdings warning and guide. Check invalid weights, baseline and comparison with intercepted synthetic data, with no changes to risk maths or import logic.

SW-35 | output gemini/sw-35-replay-review | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9
Add an optional quarter-by-quarter review of which decision changed the result most against the previous SethiGames replay. Separate each quarter's portfolio return difference from compounded wealth. Test changed weights, ties, switching cases and reset. Preserve the existing game, hypothetical labels and privacy.

SW-29 | output gemini/sw-29-stable-stats | base gemini/sw-24-stock-overview at 1846bfa5e2663963e36db8f7a8740337552dc5be
Skip this older task. The stable panel shipped on main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9. Original brief follows for reference only. Keep the SethiStock stats panel and adjacent price chart stable when switching Key Stats, Technicals and Risk. Use scoped layout and existing blue accents. Preserve data, focus and controls. With sparse and long synthetic values measure panel height and chart position before and after each switch at 390 and 1440 px. No clipped values, inaccessible rows or page overflow. Distinguish fixture styling from genuine rendering.

SW-30 | output gemini/sw-30-return-preview | base gemini/sw-12-preview at fabc48d1ad89de1feb22cab1d800215602eea7ea
Prepare an isolated return-journey preview. Port only reviewed history changes from e7a928ce164f6fdcc2163a15007a853af1b1fc5a and quote-time changes from 529e85f388bff6da3e7be42e557e5b95b67144ab with their relevant tests. No merges or source branch edits. Use the existing dated Continue reader. Verify a successful AAPL visit survives a failing direct URL and refresh, correct fragment, Clear, delayed ticker switch, older cached quote and invalid future quote. Show visit date separately from quote time. Test with intercepted fixtures at 390 and 1440 px.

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

SW-23 accepted in isolation on 22 December 2026 at e7a928ce164f6fdcc2163a15007a853af1b1fc5a.
SW-24 accepted for fixture preview on 22 December 2026 at 1846bfa5e2663963e36db8f7a8740337552dc5be.
SW-25 accepted in isolation on 22 December 2026 at 529e85f388bff6da3e7be42e557e5b95b67144ab.
SW-26 accepted as audit evidence on 22 December 2026 at 6d5f0c4fe1e4990db29ce3c6e952babab5049938.
