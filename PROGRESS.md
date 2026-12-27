# SethiWay Progress

## SW-36 · SUBMITTED · 24 December 2026

- **Task ID**: `SW-36`
- **Owner**: Gemini via Antigravity
- **Status**: **SUBMITTED**
- **Output branch**: `gemini/sw-36-stock-refresh`
- **Tested base SHA**: `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` (`main` at pinned base)
- **Queue selection note**: Checked `overnight/sethiway-pilot` (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`, `DESIGN.md`) and remote heads. `SW-27` (`9185087`), `SW-28` (`813281f`), `SW-52` (`3f341ed`), `SW-53` (`8b95862`), `SW-54` (`28c1d57`), `SW-55` (`5d3761b`) and `SW-58` (`d51418d`) are already marked `SUBMITTED` with no revision requested in `REVIEW.md`. `SW-36` was the first eligible unassigned `gemini/` item.

### Changed Paths

- `sethistock.html` — parallel request dispatch, non-blocking wake probe, chart cache `isLive` metadata and ticker clear, live-quote preservation over cached analysis, fallback wait on fast `/api/stock` errors, removal of duplicate chart retry and un-abortable snapshot macro bridge call, accurate dynamic timeout budget message (`timeoutMs`-derived instead of hardcoded `30-second`), `retries = 0` on page-open wake prewarm, and `cache: 'no-store'` on `forceFresh`/Retry.
- `sethistock-ui-stability.js` — full cached/stale flag parity (`is_cached`, `is_stale`, `_meta.cached`, `_meta.is_cached`, `_meta.stale`, `_meta.is_stale`, `source`/`_meta.source` in `cache|cached|snapshot`) in `installRepeatAnalysisCache`, and exact ticker path-boundary regex in `clearResponseCache`.
- `sethistock-financial-history.js` — `activeRequestKey` and per-analysis-sequence `window.__sethiStockLastAutoAnnualKey` guards to prevent aborting and double-fetching `/api/sec/<ticker>/fundamentals/series?period=annual` when snapshot hydration and live analysis both call `drawFinancials`.
- `tests/sw36/fixtures/msft_fixtures.json` — synthetic offline fixtures for `MSFT`, `AAPL` and `FAILCO`.
- `tests/sw36/test_sw36_refresh_logic.cjs` — offline Node logic and static checks (`--baseline` supported).
- `tests/sw36/test_sw36_stock_refresh.py` — offline async Playwright headless Chromium benchmark and verification suite (`--mode baseline|verify`).
- `tests/sw36/results/baseline-browser.json` — recorded baseline run against unmodified `a3079e0`.
- `tests/sw36/results/verify-browser.json` — recorded verification run after `SW-36` changes.
- `PROGRESS.md` — this submission log.

### Root Causes Found on Base `a3079e0`

1. **Serial snapshot and wake-probe waterfall (`sethistock.html`)**: Submitting a ticker awaited `fetchPublicSnapshot` (up to `1,800 ms`) and then blocked on `/api/runtime/status` (up to `8,000 ms`, `retries = 1`) whenever `existingPrewarm` was active or `lastServerReadyAt` was absent/older than `12 min` — covering both first load and every **Retry** after a failed first load. If `/api/runtime/status` failed or timed out, `SERVER_WAKE_TIMEOUT` / `SERVER_UNAVAILABLE` aborted the flow without ever calling `/api/quote`, `/api/stock`, or `/api/chart`.
2. **Stale snapshot/preview chart frozen in `chartMemoryCache`**: `hydrateCachedSnapshot` wrote `snapshot.chart_payload` (and `analysis.chart_preview`) into `chartMemoryCache` stamped with `Date.now()` (`5 min` TTL). `fetchChart` then treated it as fresh and skipped `/api/chart` entirely (`chart_calls = 0`), leaving `408.50` visible even after live quote `$431.20` loaded. **Retry** did not clear `chartMemoryCache`.
3. **Duplicate requests**:
   - Failed initial `/api/chart` triggered a second blind `/api/chart` via `chartPromise.then` (`msft_chart_calls_on_500 = 2`).
   - `hydrateCachedSnapshot` fired an un-abortable `calibrateMacroBridge` request to `sethimacro.onrender.com/api/pillar-rates` and full analysis fired it a second time (`pillar_calls = 2`).
   - `drawFinancials` fired `/api/sec/MSFT/fundamentals/series?period=annual` twice across snapshot and live renders (`sec_calls = 2`).
   - Page-open `probeRenderState` retried `/api/runtime/status` (`runtime_status = 2` on outage), and Retry spawned another wake probe.
4. **Races and premature abort**:
   - Fast `/api/stock` HTTP `500` called `analysisController.abort()` immediately, killing a healthy in-flight `/api/quote`.
   - Cached `/api/stock` (`is_cached: true`, `$408.50`) overwrote an already-hydrated live `/api/quote` (`$431.20`).
   - `sethistock-ui-stability.js` omitted `is_cached`, `is_stale`, `_meta.cached`/`is_cached`/`stale`/`is_stale`, and `source: 'snapshot'|'cache'|'cached'`, so it cached and replayed stale `/api/stock` payloads as live for `2 min`.
   - `clearResponseCache('MS')` used substring matching and evicted `/api/stock/MSFT`.
5. **Misleading timeout copy**: `fetchJsonWithDeadline` threw `'Detailed analytics exceeded the 30-second first-load budget.'` even though `FULL_ANALYSIS_TIMEOUT_MS = 12000`. All timeout budgets remain unchanged (`12,000 ms` analysis/chart, `8,000 ms` quote/wake, `1,800 ms` snapshot).

### Evidence & Simulated Timings (Before vs After)

> All timings below are **simulated fixture timings** recorded in headless Linux Chrome (`/usr/bin/google-chrome`, `reduced_motion='reduce'`) against local route delays — they are **not** live production timings.

| Scenario | Baseline (`a3079e0`) | After (`SW-36`) |
| --- | --- | --- |
| Cold waterfall (slow snapshot `1,500 ms` + slow wake `3,500 ms` + quote `250 ms` / stock `700 ms` / chart `400 ms`) | **FAIL** · quote dispatch `3,592 ms`, fresh quote `3,881 ms`, full `4,335 ms`, `chart_calls = 0` (`408.5`), `pillar_calls = 2`, `sec_calls = 2` | **PASS** · quote dispatch `147 ms`, fresh quote `454 ms`, full `874 ms`, `chart_calls = 1` (`431.2`), `pillar_calls = 1`, `sec_calls = 1` |
| Wake probe hangs (`9,500 ms`) with healthy quote/stock/chart | **FAIL** · `quote = 0`, `stock = 0`, `chart = 0`, stuck on `Cached · 20 Dec 2026, 10:30 UTC (3d ago)` | **PASS** · first usable `338 ms`, fresh quote `477 ms`, full `991 ms`, `quote = 1`, `stock = 1`, `chart = 1`, `Live` (`431.2`) |
| Total outage (`503`) → Retry (slow snapshot `1,400 ms`, hanging wake `9,500 ms`, healthy backend) | **FAIL** · outage `runtime_status = 2`, `quote = 0`, `stock = 0`, `chart = 0`; Retry `quote = 0`, `stock = 0`, `chart = 0`, stuck on cached `$408.50` | **PASS** · outage `runtime_status = 1`, `quote = 1`, `stock = 1`, `chart = 1` (`cached-fallback`, `20 Dec 2026, 10:30 UTC`); Retry `runtime_status = 0`, `quote = 1`, `stock = 1`, `chart = 1`, fresh quote `310 ms`, full `717 ms` (`Live`, `$431.20`, chart `431.2`) |
| Warm load with stale snapshot chart (`408.50`) | **FAIL** · fresh quote `467 ms`, full `718 ms`, `chart_calls = 0` (`408.5`), `pillar_calls = 2`, `sec_calls = 2` | **PASS** · first usable `254 ms`, fresh quote `295 ms`, full `542 ms`, `chart_calls = 1` (`431.2`), `pillar_calls = 1`, `sec_calls = 1` |
| `/api/stock` fast `500` (`180 ms`) + healthy `/api/quote` (`600 ms`) | **FAIL** · aborted quote, showed `--` / `unavailable` | **PASS** · preserved `$431.20` (`price-live-partial`, `24 Dec 2026, 01:55 UTC`) |
| Late snapshot (`700 ms`) + cached `/api/stock` (`is_cached: true`, `400 ms`) after live quote (`100 ms`) | **FAIL** · overwritten with `$408.50` `cached-complete` (`20 Dec 2026`) | **PASS** · kept `$431.20` (`price-live-partial`, `24 Dec 2026`) + warning banner + chart `431.2` |
| `/api/chart` `500` duplicate check + `FAILCO` outage Retry focus (`320 px`) | **FAIL** · `msft_chart_calls_on_500 = 2` (`FAILCO` focus passed) | **PASS** · `msft_chart_calls_on_500 = 1`, `Retry FAILCO` visible and focused |
| Ticker switch race (`MSFT` slow → `AAPL` fast, `1,440 px`) | **PASS** | **PASS** · stayed `AAPL` `$248.60` `live`, chart `248.6` |
| Repeat analysis cache rejects `is_cached: true` (`sethistock-ui-stability.js`) | **FAIL** · `stock_hits = 1`, replayed cached `$408.50` | **PASS** · `stock_hits = 2`, second load updated to `$431.20` `live` |
| Analysis timeout keeps `12 s` budget and cached warning | **PASS** · `12,262 ms` (stale `30-second` message in helper) | **PASS** · `12,113 ms` (dynamic `12-second` message in helper) |

### Checks Run & Results

1. Inline `<script>` syntax checks on `sethistock.html` (`node --check` on 2 extracted blocks), `node --check sethistock-ui-stability.js`, `node --check sethistock-financial-history.js`: **PASS** (exit `0`).
2. `node tests/sw36/test_sw36_refresh_logic.cjs`: **12/12 PASS, 0 failed** (exit `0`). Baseline `--baseline` run on `a3079e0` reproduced `4/12 PASS, 8 failed`.
3. `python3 tests/sw36/test_sw36_stock_refresh.py --mode verify --json-out tests/sw36/results/verify-browser.json`: **10/10 PASS, 0 failed** across `320×700`, `390×844` and `1440×900` CSS pixels (zero page errors, zero console errors, `bannerOverflowPx = 0`). Baseline `--mode baseline` reproduced `2/10 PASS, 8 failed`.
4. `node tests/test-sethistock-company-drivers.cjs`: **PASS** (`Phase 3E Company Drivers regression checks passed.`).
5. Private screenshots saved outside the repository and visually inspected at `390 px` (cached outage and recovered live MSFT), `320 px` (`FAILCO` error banner and Retry focus), and `1,440 px` (live `AAPL`). The `390 px` recovery screenshot showed the loading bubble still fading during its existing `500 ms` dismissal delay after `LIVE` landed.

### Server Dependencies, Limitations & Untested Behaviour

- **Server dependencies (outside this repo)**:
  - Render cold-start latency, single-worker concurrency, upstream quote provider rate limits/timeouts, `/api/stock` compute time vs `12 s` client deadline, and `/api/runtime/status` responsiveness live on `sethistock-api.onrender.com` and cannot be fixed from static client code. Removing the blocking wake gate ensures the client never causes false timeouts when `/api/runtime/status` is slow or down, but genuine upstream outages beyond `12 s` will still appropriately fall back to cached snapshots with warnings.
  - Cross-origin `sethimacro.onrender.com/api/pillar-rates` wakes a second Render service solely to calibrate DCF discount rate.
  - `sethiway-history.js` still wraps `/api/stock/` fetches with an outer `50 s` timeout (superseded by `sethistock.html`'s `12 s` deadline) and was left untouched to avoid overlap with `SW-10`/`SW-23`.
- **Offline substitutes**: `cdn.tailwindcss.com` (minimal CSS utility stub), `cdn.plot.ly/plotly-2.27.0.min.js` (trace-recording JS stub), Google Fonts, `cdn.jsdelivr.net`, Supabase REST, `sethistock-api.onrender.com`, and `sethimacro.onrender.com` were intercepted locally. Real Tailwind CSS layout, webfonts, native Plotly `2.27.0` rendering, and live backend responses remain **unverified** (`SW-06` / `SW-14`).
- **Observed out-of-scope layout measurements (stub CSS)**: `docOverflowPx` measured `6 px` on `320`/`390`/`1440 px` (and `32 px` on `320 px` live MSFT when chart failed); `SW-22` and `SW-45` track narrow layout styling separately. In the `320 px` stub screenshot, dark-background footer text appeared white-on-white solely because the Tailwind CDN stylesheet was stubbed.
- **Uncombined branches & coordination**: This branch starts from pinned `a3079e0` and does not include `SW-18` (guarded `localStorage` visitor ID), `SW-20`/`SW-21`/`SW-24` (stock header/overview edits), `SW-25` (quote clock guards), or `SW-42`/`SW-43` (Home & Light/Dark appearance released later on `main`). Reconcile `sethistock.html` carefully before release, preserving all quote status modes, timestamps, cache hygiene, and parallel dispatch.
- **Untested**: Real Safari/iOS, Firefox, authenticated member sessions, blocked `localStorage` (`SW-18`), real Render cold starts, and `sethistock-api.onrender.com` live cache headers/payload schemas.
- **Preview only**: Not merged into `main` or deployed. No secrets, personal holdings, or live data included.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)

1. Check out `gemini/sw-36-stock-refresh` (base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`).
2. Run:
   - `node --check sethistock-ui-stability.js && node --check sethistock-financial-history.js`
   - `node tests/sw36/test_sw36_refresh_logic.cjs` (expect `12/12 passed, 0 failed`)
   - `node tests/test-sethistock-company-drivers.cjs` (expect `Phase 3E Company Drivers regression checks passed.`)
   - `python3 tests/sw36/test_sw36_stock_refresh.py --mode verify --executable-path /usr/bin/google-chrome` (expect `10/10 passed, 0 failed`)
3. Optional baseline reproduction: check out `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` in a separate worktree and run `node tests/sw36/test_sw36_refresh_logic.cjs --baseline` (`4/12 passed, 8 failed`) and `python3 tests/sw36/test_sw36_stock_refresh.py --mode baseline --executable-path /usr/bin/google-chrome` (`2/10 passed, 8 failed`).

## SW-36 · Revision 1 · SUBMITTED · 27 December 2026

- **Task ID**: `SW-36` (revision requested in `REVIEW.md`, 27 December 2026)
- **Owner**: Gemini via Antigravity
- **Status**: **SUBMITTED**
- **Output branch**: `gemini/sw-36-stock-refresh`
- **Revision base SHA**: `d8c605dfcfa6859db9e18ec3a4e01db0f81af0bd` (original comparison base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`)
- **Queue selection note**: Checked `origin/overnight/sethiway-pilot` (`dc301b9b75b582ce3ff3c96b220394715c904699`: `AGENTS.md`, `BACKLOG.md`, `REVIEW.md`, `DESIGN.md`). `SW-36` is the first requested revision ahead of `SW-38` and unstarted items. `SW-62`, `SW-63`, `SW-68`, `SW-45`, `SW-49`, and `SW-59`–`SW-61` were skipped per queue rules. No duplicate branch work performed.

### Changed Paths (Relative to `d8c605dfcfa6859db9e18ec3a4e01db0f81af0bd`)

- `sethistock.html` — ported SW-25 clock/calendar validation guards (`QUOTE_TIMESTAMP_MAX_FUTURE_SKEW_MS`, `ISO_TIMESTAMP_RE`, `hasProvidedTimestamp`, `parsePlausibleQuoteTimestampMs`, `isPlausibleQuoteTimestamp`, `pickQuoteTimestampFromCandidates`, `hasQuoteTimestampField`, strict `isValidTimestampValue` and `extractPayloadTimestamp`), added `QUOTE_MAX_UNFLAGGED_AGE_MS` (5 days) and `getPayloadFreshnessKind` covering `stale`, `fallback`, `delayed`, `delayed: true`, `client_cache`, invalid/future/impossible and >5-day unflagged timestamps, tightened `setMarketDataStatus` so unverified/future/impossible/stale timestamps never render `Live` and aligned `analytics cached` partial copy, fixed inverse race in `quoteHydrationPromise` so a late fresh quote upgrades a fast cached `/api/stock`, preserved newer cached snapshots over older cached analysis in `resolveAnalysisMarketState`, guarded non-finite `change`/`pct_change` against green `$0.00 / 0.00%`, propagated `x-sethistock-client-cache: hit` in `fetchJsonWithRetry` and endpoint-specific timeout copy in `fetchJsonWithDeadline`, cleared `SethiStockResearchPromises` on Retry/`forceFresh`, stopped unconditional chart `isLive: true` caching, added dated `#chart-as-of` caption (`Historical bars · last close ...` / `cached`), accepted canonical alias chart responses (`GOOG → GOOGL`) within the active analysis sequence, added `resolveCurrencyInfo`/`formatCurrencyAmount` with `GBp` (pence), `GBP` (£), `EUR` (€), `USD` ($) and unconfirmed LSE handling across headline price, change, EPS, Net Cash, peers, insiders, DCF targets, sensitivity matrix and chart y-axis (`hasExplicitCurrency` prevents stale chart unit bleed), and added amber styling for `delayed` and `stale` chips.
- `sethistock-ui-stability.js` — matched full non-live freshness and SW-25 timestamp/age validation parity, and stamped memory-cache replays with `x-sethistock-client-cache: hit`, `x-sethistock-cached-at`, `is_cached: true`, and `_meta: { served_from_cache: true, client_cache: true, source: 'cache', cached_at }`.
- `tests/sw36/fixtures/sw63_stock_freshness_fixtures.json` — exact copy of SW-63 synthetic offline fixtures (`MSFT`, `AAPL`, `NVDA`, `AZN.L`, `GOOG → GOOGL`, fixed clock `2026-12-26T14:00:00Z`).
- `tests/sw36/test_sw36_freshness_logic.cjs` — offline Node VM regression checks for the SW-63 freshness, replay, clock, race, alias, timeout-copy, and UK currency requirements.
- `tests/sw36/test_sw36_freshness_browser.py` — offline async Playwright Chromium checks against SW-63 fixtures at `320×700`, `390×844` and `1440×900` CSS pixels (fixed clock `2026-12-26T14:00:00Z`).
- `tests/sw36/results/revision-browser.json` — recorded SW-36 revision browser verification results (`9/9 passed`).
- `tests/sw36/results/verify-browser.json` — refreshed SW-36 browser verification results (`10/10 passed`).
- `PROGRESS.md` — this revision handover entry.

### Checks Run & Actual Results

All tests ran offline with local synthetic fixtures and intercepted routes only (zero live API calls, zero real accounts, zero secrets):

1. Syntax checks (`node --check sethistock-ui-stability.js`, `node --check sethistock-financial-history.js`, `node --check` on both extracted inline `<script>` blocks of `sethistock.html`, `python3 -m py_compile tests/sw36/test_sw36_freshness_browser.py`): **PASS** (exit `0`).
2. `node tests/sw36/test_sw36_refresh_logic.cjs`: **12/12 PASS, 0 failed** (exit `0`).
3. `node tests/sw36/test_sw36_freshness_logic.cjs`: **8/8 PASS, 0 failed** (exit `0`), covering:
   - `freshness_classifier_detects_stale_fallback_delayed_and_old_ts` (`source`/`_meta.source` in `stale`, `fallback`, `delayed`, `historical`, `delayed: true`, `is_fallback`/`fallback: true`, `client_cache: true`, 8-day-old unflagged `2026-12-18`, future `2099-01-01`, impossible `2026-02-31`; 45-hour holiday-weekend close marked `live` remains `live`).
   - `sw25_clock_guards_reject_future_skew_rollover_and_numeric_dates` (`+5m` skew allowed without `'just now'`; `+5m1s`, `+1h`, `2099`, `2026-02-29/30/31`, `2026-13-01`, `'2026'`, `'12345'`, `12345` rejected; `2024-02-29` accepted; no silent fallthrough to `fetched_at`/`cached_at`; snapshot rows never substitute chart/analysis timestamps for quote time).
   - `status_chip_never_renders_live_for_old_future_or_impossible_timestamps`.
   - `repeat_cache_replay_marks_header_and_body_and_no_store_refetches` (plus header-only replay upgrade in `fetchJsonWithRetry`).
   - `stability_cache_rejects_stale_fallback_delayed_and_old_ts_and_prefix_clear`.
   - `resolveAnalysisMarketState_order_newer_snapshot_stale_and_non_finite_change`.
   - `uk_currency_formatting_gbp_pence_pounds_and_unconfirmed_lse` (`GBp`, `GBP`, unconfirmed `.L`, `USD`, `EUR`).
   - `fetchChart_and_quoteHydration_and_timeout_copy_fixes`.
4. `node tests/test-sethistock-company-drivers.cjs`: **PASS** (`Phase 3E Company Drivers regression checks passed.`).
5. `python3 tests/sw36/test_sw36_stock_refresh.py --mode verify --executable-path /usr/bin/google-chrome --json-out tests/sw36/results/verify-browser.json`: **10/10 PASS, 0 failed** (exit `0`). Simulated timings: cold waterfall `first_usable = 498 ms`, `fresh_quote = 517 ms`, `full = 905 ms`, `q_disp = 171 ms`, `chart_calls = 1`, `pillar_calls = 1`, `sec_calls = 1`; Retry recovery `retry_fresh_quote = 306 ms`, `retry_full = 711 ms`.
6. `python3 tests/sw36/test_sw36_freshness_browser.py --executable-path /usr/bin/google-chrome --json-out tests/sw36/results/revision-browser.json --screenshots <private-dir>`: **9/9 PASS, 0 failed** (exit `0`, zero `page_errors`):
   - `msft_cold_parallel_dated_chart_and_aligned_copy` (`1440×900`, `docOverflowPx = 6`)
   - `msft_inverse_race_late_live_quote_wins` (`1440×900`, `docOverflowPx = 6`)
   - `aapl_repeat_cache_replay_not_live_and_retry_fresh` (`390×844`, `aapl_hits = 2`, `docOverflowPx = 6`)
   - `nvda_older_cache_future_impossible_and_stale_source` (`390×844`)
   - `uk_azn_l_gbp_pence_320` (`320×700`, `docOverflowPx = 29`), `uk_azn_l_gbp_pence_390` (`390×844`, `docOverflowPx = 6`), `uk_azn_l_gbp_pence_1440` (`1440×900`, `docOverflowPx = 6`)
   - `uk_gbp_pounds_and_unconfirmed_currency` (`390×844`) — caught and fixed stale cached chart unit bleed via `hasExplicitCurrency`
   - `canonical_alias_goog_googl_and_ticker_switch_isolation` (`320×700`, `docOverflowPx = 32`)
7. Visually inspected private screenshots saved outside the repository (`msft_cold_parallel_1440.png`, `msft_inverse_race_1440.png`, `aapl_replay_cached_390.png`, `nvda_stale_source_390.png`, `azn_l_gbp_pence_320.png`, `azn_l_gbp_pence_1440.png`, `goog_googl_alias_320.png`): confirmed chip/banner alignment, `Historical bars` caption, `Change N/A` neutral grey styling, zero `$` on `AZN.L`, `24.80 | N/A` P/E guard, and `4.60 | 5.10 (unit unconfirmed)` EPS label.

### Missing Provider Fields & Separate Backend Follow-Up

These gaps reside outside static client code and require backend verification/tickets on `sethistock-api.onrender.com` and Supabase (`gqqftksplktxfrilltsx.supabase.co`):

1. **Undeclared upstream vendor**: `privacy.html` / `terms.html` mention external API providers generically; the upstream quote vendor behind `sethistock-api.onrender.com` is not declared in this repository.
2. **Missing freshness & cache contract fields**: Not all responses guarantee `source` (`live`/`delayed`/`cache`/`snapshot`/`stale`/`fallback`), `served_from_cache`, `is_stale`, `delayed`, `quote_updated_at`, `chart_last_bar_date`, or explicit HTTP `Cache-Control` headers. Untimestamped payloads without any timestamp field still lack server provenance.
3. **Missing currency & unit fields**: `AZN.L` / `HSBA.L` fixtures lack `eps_currency`, `fcf_currency`, and `financials_currency` (causing potential 100× `GBp` vs `GBP` ambiguity in EPS, DCF and Net Debt calculations); `.L` tickers omitting `currency`/`exchange` require explicit server-side declaration. DCF calculations were intentionally kept unchanged pending declared statement units.
4. **Canonical ticker alias & chart echoes**: `/api/chart/{alias}` should echo canonical `ticker` (e.g. `GOOGL` for `GOOG`) and declare `currency`.
5. **Infrastructure latency**: Render cold-start times, worker concurrency, rate limits, `sethimacro.onrender.com/api/pillar-rates` secondary wake, and `/api/runtime/status` necessity remain server-side dependencies.
6. **Out-of-scope client wrapper**: `sethiway-history.js` still wraps `/api/stock/` fetches with an outer `50 s` timeout (left untouched to avoid overlapping `SW-10`/`SW-23`).

### Limitations & Untested Behaviour

- **Deliberate SW-25 tightening**: All SW-25 clock/calendar/skew validation guards are preserved intact; in addition, per the 27 December 2026 `SW-36` review directive, invalid, implausibly future (`> +5 min`), and unflagged stale (`> 5 days`) timestamps now downgrade from `Live` to amber `Cached · quote time unknown` or `Stale` rather than displaying `Live · quote time unknown`.
- **Offline asset substitutes**: `cdn.tailwindcss.com`, `cdn.plot.ly/plotly-2.27.0.min.js`, Google Fonts, `cdn.jsdelivr.net`, Supabase REST, `sethistock-api.onrender.com`, and `sethimacro.onrender.com` were stubbed locally. Real Tailwind CSS layout, webfonts, native Plotly `2.27.0` rendering, and live provider payloads remain **unverified** (`SW-06`/`SW-14`).
- **Stub-CSS overflow & minor pre-existing observations**: `docOverflowPx` under Tailwind stub CSS measured `6 px` at `390`/`1440 px` and `29 px`–`32 px` at `320 px` (`AZN.L`/`GOOG`); tracked outside SW-36 (`SW-22`/`SW-45`). The loading bubble still waits for its existing `500 ms` dismissal timer after analysis settles. In the forward `MSFT` order (`live_quote` before `cached_analysis`), `Market cap` stayed at cached `$3.04T` while `Forward P/E` used live `$432.10` (`30.01`); in the inverse order it updated to `$3.21T`.
- **Uncombined `main` changes**: Current `main` (`e83e1bfb7d680092e12115982308d9ba0f3de305`) includes `SW-42`/`SW-43`/`SW-46–48`/`SW-57`/`SW-68` (`appearance.*`, `home-nav.*`, UK footer year). Reconcile `sethistock.html` carefully before release alongside `SW-24`/`SW-25`/`SW-31`/`SW-38–41`.
- **Untested**: Real Safari/iOS, Firefox, authenticated member sessions, blocked `localStorage` (`SW-18`), real Render cold starts, and live `GBp`/`GBP` production responses.
- **Preview only**: No merge to `main`, no deployment, no paid spend.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)

1. Check out `gemini/sw-36-stock-refresh` and inspect `git diff d8c605dfcfa6859db9e18ec3a4e01db0f81af0bd..HEAD --stat`.
2. Run:
   - `node --check sethistock-ui-stability.js && node --check sethistock-financial-history.js`
   - `node tests/sw36/test_sw36_refresh_logic.cjs` (expect `12/12 passed, 0 failed`)
   - `node tests/sw36/test_sw36_freshness_logic.cjs` (expect `8/8 passed, 0 failed`)
   - `node tests/test-sethistock-company-drivers.cjs` (expect `Phase 3E Company Drivers regression checks passed.`)
   - `python3 tests/sw36/test_sw36_stock_refresh.py --mode verify --executable-path /usr/bin/google-chrome` (expect `10/10 passed, 0 failed`)
   - `python3 tests/sw36/test_sw36_freshness_browser.py --executable-path /usr/bin/google-chrome` (expect `9/9 passed, 0 failed`)
3. Notes: `tests/sw36/test_sw36_freshness_browser.py` requires waiting for `window.__sethiStockRepeatCacheInstalled === true` before the initial `AAPL` submit because `sethistock-ui-stability.js` is injected dynamically by `sethiway-history.js`.

## SW-36 · Revision 2 · SUBMITTED · 27 December 2026

- **Task ID**: `SW-36` (midday release check revision requested in `REVIEW.md`, 27 December 2026)
- **Owner**: Gemini via Antigravity
- **Status**: **SUBMITTED**
- **Output branch**: `gemini/sw-36-stock-refresh`
- **Revision base SHA**: `faa8ee159b604cab5ef8e5815723b79a4b8a031b` (Revision 1 `d8c605dfcfa6859db9e18ec3a4e01db0f81af0bd`; original comparison base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`)
- **Queue selection note**: Fetched `origin/overnight/sethiway-pilot` (`af4423096b1e9a8e3edad4b8a5d90c3264ff431a`: `AGENTS.md`, `BACKLOG.md`, `REVIEW.md`, `DESIGN.md`). `SW-36` on `faa8ee159b604cab5ef8e5815723b79a4b8a031b` is the first requested revision ahead of `SW-38` and unstarted work. Skipped `SW-38` (one item per run), `SW-62`/`SW-63`/`SW-68`, `SW-64`/`SW-65`/`SW-67`, `SW-45`/`SW-49`, and `SW-59`–`SW-61` per queue rules. No duplicate branch work performed.

### Changed Paths (Relative to `faa8ee159b604cab5ef8e5815723b79a4b8a031b`)

- `sethistock.html`:
  - **Fail-closed `getPayloadFreshnessKind`**: Non-objects (`null`, `undefined`, arrays, primitives), missing/blank/whitespace/null timestamps, `fetched_at`-only payloads, unknown `source` values, and recent timestamps lacking positive freshness evidence (`source`/`_meta.source` in `live`/`realtime`/`real-time`/`real_time`, or explicit `served_from_cache: false`) now return `'unverified'`, never `'live'`. Payloads with `cached_at` return `'cached'`. `isTruthyFlag` handles boolean `true`, `1`, and string `'true'` for `stale`/`fallback`/`delayed`/`cached` flags so `delayed` always overrides `live`.
  - **15-minute live window & dated last close**: Added `QUOTE_MAX_LIVE_AGE_MS` (`15 min`) separate from `QUOTE_MAX_LAST_CLOSE_AGE_MS` (`5 days`, covers long holiday weekends). Quotes older than 15 min (e.g. `24 Dec 2026, 16:00 UTC` viewed `27 Dec 2026, 12:00 UTC`), or with `market_open: false` / closed/holiday/weekend/after-hours/pre-market `market_status`, return `'last_close'` rather than `'live'`, preserving the dated timestamp (`Last close · 24 Dec 2026, 16:00 UTC`). Quotes older than 5 days return `'stale'`.
  - **Strict `setMarketDataStatus` & dual-order parity**: `live`, `price-live`, and `price-live-partial` now downgrade to `'unverified'` (`Unverified Data` / `Quote time unknown`) if timestamp is missing/blank/invalid/future, `'stale'` if > 5 days, or `'last-close'` if > 15 min; bare `'Live'` and `'Live · quote time unknown'` can no longer render. Added CSS styling for `last-close` and `unverified` chips alongside `cached`/`delayed`/`stale`. Added `analyticsNoteForFreshnessKind` (`'analytics cached'` vs `'analytics time unknown'`) and `lateQuoteUpgradedCachedAnalysis` so forward and inverse response orders produce matching rendered price, status chip, analytics note, and warning banner (including `last_close` and `delayed` quotes arriving after cached/unverified analysis, and `settleFailureOrPartialUI` outages).
  - **Historical charts never marked `isLive: true`**: Separated server historical chart freshness (`isFreshResponse`) from live quote freshness (`isLive: false`) in `rememberChart`, `hydrateCachedSnapshot`, `chart_preview`, and `fetchChart`. Unflagged historical bars (`dates`/`opens`/`highs`/`lows`/`closes`) remain dated (`Historical bars · last close 24 Dec 2026`) rather than falsely labelled `cached` or `live`.
  - **Preserved SW-25 guards & no unrelated file changes**: Did not alter navigation, themes, or automatic footer year (those live on `main` at `a4c0721830bb68387bad06f1fff9ad9aa0cc0df6` and must be preserved during coordinator integration).
- `sethistock-ui-stability.js` — mirrored fail-closed `isCachedOrStalePayload` (`15 min` live window, `isTruthyFlag`, `market_open: false`/shut statuses, `cached_at`, non-objects, missing/blank/invalid/future timestamps, `fetched_at` excluded, and positive freshness evidence required before caching in memory).
- `tests/sw36/fixtures/sw36_midday_freshness_fixtures.json` — new synthetic offline fixtures anchored to `2026-12-27T12:00:00Z` covering `null`, missing/blank/whitespace/null time, missing positive evidence, `fetched_at`/`cached_at`-only, unknown source, `delayed` bool/string flags, holiday/weekend last close (`24 Dec 16:00 UTC`), `market_open: false`, `market_status: 'holiday'`, 15m01s / 15m00s boundaries, `+3m` / `+5m01s` skew, old stale, fresh live, and dual-order `MSFT` payloads. Kept `tests/sw36/fixtures/sw63_stock_freshness_fixtures.json` intact.
- `tests/sw36/fixtures/msft_fixtures.json` — added explicit `_meta: { served_from_cache: false, source: 'live' }` on `msft_quote_live` and `aapl_quote_live` to satisfy positive freshness evidence checks.
- `tests/sw36/test_sw36_refresh_logic.cjs` & `tests/sw36/test_sw36_stock_refresh.py` — anchored deterministic mock clock to `2026-12-24T01:56:00Z` matching `msft_fixtures.json` live timestamp (`2026-12-24T01:55:00Z`) so fixture freshness never rots across calendar days.
- `tests/sw36/test_sw36_freshness_logic.cjs` — updated obsolete 45h-old-must-be-live and `Market Data` label assertions; added `midday_positive_freshness_evidence_and_fail_closed_classifier` and `midday_dual_order_resolution_and_historical_chart_never_live` tests (`10/10` total).
- `tests/sw36/test_sw36_freshness_browser.py` — parameterised mock clock helper and added three dual-order midday browser scenarios (`midday_holiday_close_both_orders_1440_390`, `midday_missing_blank_time_and_live_vs_blank_both_orders`, `midday_delayed_both_orders_stale_and_fresh_live`) across `320×700`, `390×844`, and `1440×900` CSS pixels while keeping all 9 SW-63 scenarios (`12/12` total).
- `tests/sw36/results/verify-browser.json` & `tests/sw36/results/revision-browser.json` — recorded latest verification outputs.
- `PROGRESS.md` — this Revision 2 handover entry.

### Checks Run & Actual Results

All tests ran offline with local synthetic fixtures and intercepted routes only (zero live requests, zero real accounts, zero secrets):

1. Syntax checks (`node --check sethistock-ui-stability.js`, `node --check sethistock-financial-history.js`, `node` VM parse of both inline `<script>` blocks in `sethistock.html`, `python3 -m py_compile tests/sw36/test_sw36_freshness_browser.py tests/sw36/test_sw36_stock_refresh.py`): **PASS** (exit `0`).
2. `node tests/sw36/test_sw36_refresh_logic.cjs`: **12/12 PASS, 0 failed** (exit `0`).
3. `node tests/sw36/test_sw36_freshness_logic.cjs`: **10/10 PASS, 0 failed** (exit `0`).
4. `node tests/test-sethistock-company-drivers.cjs`: **PASS** (`Phase 3E Company Drivers regression checks passed.`).
5. `python3 tests/sw36/test_sw36_stock_refresh.py --mode verify --executable-path /usr/bin/google-chrome --json-out tests/sw36/results/verify-browser.json`: **10/10 PASS, 0 failed** (exit `0`). Simulated timings: cold waterfall `first_usable = 515 ms`, `fresh_quote = 522 ms`, `full = 963 ms`, `q_disp = 188 ms`, `chart_calls = 1`, `pillar_calls = 1`, `sec_calls = 1`; warm `first_usable = 242 ms`, `fresh_quote = 290 ms`, `full = 539 ms`; Retry `retry_fresh_quote = 323 ms`, `retry_full = 732 ms`.
6. `python3 tests/sw36/test_sw36_freshness_browser.py --executable-path /usr/bin/google-chrome --json-out tests/sw36/results/revision-browser.json --screenshots <private-dir>`: **12/12 PASS, 0 failed** (exit `0`, zero `page_errors`), covering all 9 SW-63 scenarios (`2026-12-26T14:00:00Z`) plus 3 midday dual-order suites (`2026-12-27T12:00:00Z`):
   - `midday_holiday_close_both_orders_1440_390` (`docOverflowPx = 6` at `1440` and `390`)
   - `midday_missing_blank_time_and_live_vs_blank_both_orders` (`docOverflowPx = 32` at `320`, `6` at `390`/`1440`)
   - `midday_delayed_both_orders_stale_and_fresh_live` (`docOverflowPx = 6` at `390`/`1440`)
7. Visually inspected private screenshots saved outside the repository (`midday_holiday_close_fwd_1440.png`, `midday_holiday_close_inv_390.png`, `midday_blank_time_320.png`, `midday_fresh_live_1440.png`): confirmed dated amber `LAST CLOSE · 24 DEC 2026, 16:00 UTC (2D AGO) · ANALYTICS CACHED` with matching warning banner in both orders, `QUOTE TIME UNKNOWN` with no `Live` text at `320 px`, green `LIVE · 27 DEC 2026, 11:59 UTC` for fresh positive evidence with separate `Historical bars · last close 24 Dec 2026` caption.

### Limitations & Untested Behaviour

- **Offline asset substitutes**: `cdn.tailwindcss.com`, `cdn.plot.ly/plotly-2.27.0.min.js`, Google Fonts, `cdn.jsdelivr.net`, Supabase REST, `sethistock-api.onrender.com`, and `sethimacro.onrender.com` were intercepted locally. Real Tailwind CSS layout, webfonts, native Plotly `2.27.0`, and live backend payloads remain **unverified** (`SW-06`/`SW-14`).
- **Stub-CSS overflow & pre-existing observations**: `docOverflowPx` under Tailwind stub CSS remained `6 px` at `390`/`1440 px` and `29 px`–`32 px` at `320 px` (`AZN.L`, `GOOG`, blank-time `MSFT`), outside SW-36 scope (`SW-22`/`SW-45`). The `#loading-bubble` element still waits for its existing `500 ms` dismissal timer after analysis settles (visible in screenshots taken `+350 ms` post-settle). In the forward `MSFT` order (`live_quote` before `cached_analysis`), `Market cap` stayed at cached `$3.04T` while `Forward P/E` used `$432.10` (`30.01`).
- **Integration with `main`**: This isolated revision stays on `gemini/sw-36-stock-refresh` from `faa8ee159b604cab5ef8e5815723b79a4b8a031b` (origin base `a3079e0`). Current `main` (`a4c0721830bb68387bad06f1fff9ad9aa0cc0df6`) includes `SW-42`/`SW-43`/`SW-46–48`/`SW-57`/`SW-62`/`SW-68` (`appearance.*`, `home-nav.*`, `footer-year.js` UK automatic year). Reconcile `sethistock.html` cleanly on integration without replacing `main` navigation, themes, or automatic footer year.
- **Live provider contract dependency**: Real `sethistock-api.onrender.com` must supply `quote_updated_at` and positive freshness metadata (`_meta.source: 'live'` or `_meta.served_from_cache: false`) for genuinely live quotes; otherwise this fail-closed client intentionally shows `Quote time unknown` or dated `Last close` rather than risking a false `Live` badge.
- **Untested**: Real Safari/iOS, Firefox, authenticated member sessions, blocked `localStorage` (`SW-18`), real Render cold starts, and live `GBp`/`GBP` production responses.
- **Preview only**: No merge to `main`, no deployment, no paid spend.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)

1. Check out `gemini/sw-36-stock-refresh` and inspect `git diff faa8ee159b604cab5ef8e5815723b79a4b8a031b..HEAD --stat`.
2. Run:
   - `node --check sethistock-ui-stability.js && node --check sethistock-financial-history.js`
   - `node tests/sw36/test_sw36_refresh_logic.cjs` (expect `12/12 passed, 0 failed`)
   - `node tests/sw36/test_sw36_freshness_logic.cjs` (expect `10/10 passed, 0 failed`)
   - `node tests/test-sethistock-company-drivers.cjs` (expect `Phase 3E Company Drivers regression checks passed.`)
   - `python3 tests/sw36/test_sw36_stock_refresh.py --mode verify --executable-path /usr/bin/google-chrome` (expect `10/10 passed, 0 failed`)
   - `python3 tests/sw36/test_sw36_freshness_browser.py --executable-path /usr/bin/google-chrome` (expect `12/12 passed, 0 failed`)
