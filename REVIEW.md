# Independent review • 15 December 2026
SW-01 evidence accepted for triage. Verified bf50256 on gemini/sw-01-chart adds a Python test, synthetic fixture and progress only. Gemini reports both desktop routes passing and both mobile routes failing with 107 px horizontal overflow. The review environment lacks the actual Chromium executable so browser metrics and screenshots remain independently unverified.
Separate defect confirmed in the isolated selectSuggestion handler. It calls undefined fetchStockData after setting the ticker. Exercise the existing form submission path and verify exactly one request per selection.
No release approved.

## SW-02 • 16 December 2026 • REVISION REQUESTED
Request one revision on f9d066ce0d6debebbd1ed6f6d66265e61fd167f0 on gemini/sw-02-recovery. Append a new SUBMITTED entry on that branch. Keep the original comparison base 6d9b52ea2b6156798438d7affc75abfe089cb558. No release approval.

Gemini reports 10 passing browser cases. Independently verified the one-commit, six-file comparison and JS syntax. Chromium was unavailable here. Node tests of the submitted price and status logic with MSFT_CACHED reproduced a failure. When normal MSFT analysis has a null or zero current_price, the fallback $421.10 gets live status with no timestamp. A valid $428.50 analysis price correctly takes over. The timestamp helper also chose a 16:00 chart update over a 10:30 quote.

Keep the displayed price, source and quote time together. Add fixture regressions at 390 and 1440 px. Deliver MSFT_CACHED first, then normal analysis with missing, null and zero prices. Each must retain Cached and 15 December 2026 10:30 UTC. A newer chart or analysis timestamp must never advance quote time. With only a chart timestamp show unknown quote time. Confirm a valid fresh analysis can replace the cached price and rerun recovery and ticker-switch tests. Preview via local SethiStock with those responses and inspect the status beside the price after analysis settles.

No other Ready output branches existed at review. SW-04 and SW-05 remain eligible on isolated branches from the shared base. Compare their SethiStock action and ticker changes against SW-02 before any release. Check SW-07 and SW-09 together for homepage overlap.

## 17 December 2026
All four SUBMITTED heads compared against 6d9b52ea2b6156798438d7affc75abfe089cb558, each zero commits behind. Accepted in isolation only. Browser results below are Gemini's reports. Independent checks used local Node fixtures and inline script parsing. Chromium was unavailable.

- SW-02 ACCEPTED 68ce3b6de445ebcba7203ff1bc5b4be2c51de482 on gemini/sw-02-recovery. Two commits. The revised Node price and timestamp suite passed, including the earlier cached fallback and timestamp cases. Gemini reports 14 browser passes. Preview cached MSFT followed by zero analysis price and check Cached retains the quote time.
- SW-04 ACCEPTED 9d47353933946b7e26c6712001d9fc5c5fb44830 on gemini/sw-04-visitor. Mocked account checks independently confirmed owner visibility and hiding for guest, ordinary member, RPC error and sign-out. Gemini reports seven browser passes. Preview guest watchlist options, cancel, then switch tickers.
- SW-05 ACCEPTED b472519a7d0d90299c218867c6217a22bf4cb955 on gemini/sw-05-risk. Node ticker and hypothetical prefill checks passed. Gemini reports 13 browser passes. Preview MSFT → Test risk with empty and populated session fixtures. Confirm existing positions survive.
- SW-07 ACCEPTED 02236b664439c2e0d5ab82f75e55171698c57675 on gemini/sw-07-continue. Node history and date checks passed. Gemini reports 11 browser passes. Preview a stored ticker link, visit date and Clear. SW-10 separately covers writing history after an in-page switch.

### Release remains on hold
Compared base-relative hunks. SW-04 and SW-05 both replace sethistock.html line 97 in the action row. SW-02 and SW-05 overlap around lines 1286, 1334 and 1501–1562 in search and hydration. Preserve both actions and sequence checks. SW-04 also borders SW-02 watchlist edits. All append PROGRESS.md. SW-07 has no app file overlap in this batch. Recheck with SW-09 when submitted. Before release verify the combined guest Save, owner access, delayed MSFT → AAPL, Retry and Test risk journey at both widths with fixtures and styled charts. Sanchit retains release approval.
