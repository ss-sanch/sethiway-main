# PROGRESS · SW-37

## SW-37 • SUBMITTED • 24 December 2026

- **Task ID**: SW-37
- **Status**: **SUBMITTED**
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-37-portfolio-speed`
- **Pinned base SHA**: `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` (`main`)
- **Queue selection note**: Checked `overnight/sethiway-pilot` (`7d3a367529fa0d2b12279dd14e0395191c8b5ca4`) `AGENTS.md`, `BACKLOG.md`, `REVIEW.md`, and `DESIGN.md`. `SW-27` (`9185087`), `SW-28` (`813281f`), `SW-52` (`3f341ed`), `SW-53` (`8b95862`), `SW-54` (`28c1d57`), `SW-55` (`5d3761b`), `SW-36` (`d8c605d`), and `SW-58` (`d51418d`) are already marked `SUBMITTED` with no revision requested. `SW-37` had no remote output branch and was the first eligible `Ready for Gemini` item.

### Changed paths

- `sethiportfolio.html`
- `tests/sw37/fixtures.cjs`
- `tests/sw37/test_sw37_logic.cjs`
- `tests/sw37/test_sw37_browser.py`
- `tests/sw37/results/baseline-browser.json`
- `tests/sw37/results/verify-browser.json`
- `tests/sw37/SW-37.md`
- `PROGRESS.md`

No changes were made to `main`, management files, `sethiway-members.js`, `sethiway-history.js`, `portfolio-preview.js`, `account.html`, `sethiportfolio-admin.html`, accounts, secrets, or live data. All valuation, attribution, FX, risk, and rebalance calculations remain unchanged.

### Summary of changes

1. Decoupled `/fundamental` (holdings & summary) and `/fundamental/performance` so each fetches, parses, validates, caches, renders, and clears its own `.loading-card` / `aria-busy` state independently (neither waits on or blanks the other).
2. Updated `sethiPortfolio:core:v1:fundamental` to store independent `payloadSavedAt` and `performanceSavedAt` timestamps while keeping legacy `savedAt` at the oldest present half for backwards compatibility, rejecting mismatched `portfolio.slug` and future timestamps, and skipping network requests for fresh halves.
3. Deferred initial deep-link secondary analytics (`#risk`, `#exposure`, `#fx`, `#attribution`, `#decisions`) until `initialLoadPromise` settles, removed `ensurePortfolioLabData()` re-entry from `loadPortfolio()` (eliminating silent double-fetching/auto-retries), replaced the eager `1600 ms` Decisions fallback timer with a passive scroll listener alongside `IntersectionObserver` (`rootMargin: '250px 0px'`), and loaded Decisions on `#decisions` / `#journal` / `#changes` hash changes.
4. Added `15 s` `AbortController` timeouts (`fetchWithTimeout()`), in-flight deduplication, `.loading-card` feedback, stale-error clearing on retry, and explicit keyboard-accessible Retry buttons (`#portfolio-retry-btn`, `#exposure-retry-btn`, `#risk-retry-btn`, `#fx-retry-btn`, `#attribution-retry-btn`, `#decisions-retry-btn`). Core Retry fetches only failed/missing halves; Decisions uses `Promise.allSettled`.
5. Guarded formatters (`fmtGBP`, `fmtMoney`, `fmtPct`, `fmtPp`, `exposurePercent`, `riskPercent`, `fxMoney`, `fxSignedPct`, `rebalanceSigned`) against `null`, `undefined`, `''`, and `NaN` so missing figures render `—` rather than fabricated zeroes; explicit `0` still renders as zero. Guarded invalid `inception_date` / `pricing_timestamp` against `Invalid Date`, replaced perpetual `Loading attribution…` with an on-demand prompt button, escaped dynamic HTML strings, and wrapped Plotly rendering via `renderPlotlyChart()` after DOM table/KPI updates.
6. Prevented guest `sethiWatchlist` tickers from flashing while a stored member session (`sethiway-member-session`) is unresolved, and listened for `storage` changes on `sethiway-member-session`.
7. Wrapped the Investment Journal header status/retry row (`flex-wrap`, `min-w-0`, removed `shrink-0`) to eliminate a `68 px` horizontal overflow at `320×700` caught during verification.

### Tests run & results

All timings below are **simulated local HTTP fixture timings** against an in-process threaded mock server, not live Render or `sethiway.com` measurements.

1. **Inline JS syntax check**: `node -e "... new Function(script)"` → `inline script syntax ok` (exit `0`).
2. **Offline Node VM logic suite**:
   - Baseline (`a3079e0`): `node tests/sw37/test_sw37_logic.cjs --baseline` → `1/12 PASS, 11 FAIL`.
   - After (`SW-37`): `node tests/sw37/test_sw37_logic.cjs` → **`12/12 PASS, 0 FAIL`** (exit `0`).
3. **Offline Playwright Chromium suite (`320×700`, `390×844`, `1440×900` CSS pixels)**:
   - Baseline (`a3079e0`): `python3 tests/sw37/test_sw37_browser.py --mode baseline` → `3/12 PASS, 9 FAIL`.
   - After (`SW-37`): `python3 tests/sw37/test_sw37_browser.py --mode verify` → **`12/12 PASS, 0 FAIL`** (exit `0`, zero page errors).

### Comparable simulated before/after timings

| Scenario | Baseline (`a3079e0`) | After (`SW-37`) |
| --- | --- | --- |
| Cold: core `80 ms`, perf `650 ms` (`1440×900`) | Holdings `754.4 ms`, Perf `754.4 ms` | Holdings `233.6 ms`, Perf `740.2 ms` |
| Cold: core `650 ms`, perf `80 ms` (`390×844`) | Holdings `751.7 ms`, Perf `751.7 ms` | Holdings `725.7 ms`, Perf `203.0 ms` |
| Warm cache (`< 5 min`, `1440×900`) | `122.3 ms`, `0` requests | `124.0 ms`, `0` requests |
| Stale cache (`core=200`, `perf=503`) | Fresh core discarded (`£112,500`) | Fresh core shown (`£114,000`), separate timestamps preserved |
| Deep-link `#risk` (`exposures` 503 first) | `exposures: 2` (before core + auto-retry), no Retry | `exposures: 1` after core; explicit Retry recovered (`2` total) |
| Deep-link `#decisions` (cold) | Started before core | Deferred until core & perf settled |
| Partial outage (`core=200`, `perf=503`, `320×700`) | Stuck `Loading…`, no Retry | Holdings usable (`£112,500`), `vs-sp500: —`, Retry fetches only `/performance`, `0 px` overflow |
| Full outage (`503`/`503`, `390×844`) | Stuck `Loading…`, no Retry | Cleared to `—`, keyboard Enter on Retry recovers, `0 px` overflow |
| Null metrics & invalid dates | `£0.00`, `+0.00%`, `Invalid Date` | `—`, `Pricing date unavailable` |
| Blocked `localStorage` (`390×844`) | Loaded (`£112,500`) | Loaded (`£112,500`) |
| Pending member session + guest watchlist | Flashed `GUESTCO` | Hidden until session resolves |
| Responsive & keyboard journeys (`320/390/1440 px`) | `0 px` overflow (stub CSS), PASS | `0 px` overflow (stub CSS), PASS |

### Limitations, offline substitutes & untested areas

- **Offline substitutes**: `cdn.tailwindcss.com` (minimal CSS utility stub), `cdn.plot.ly/plotly-2.35.2.min.js` (SVG recording stub), Supabase CDN, and Web3Forms were intercepted locally; all other external hosts were aborted. Overflow measurements (`0 px`) reflect stub CSS only — real Tailwind styling and native Plotly `2.35.2` layout remain unverified (`SW-06` / `SW-14`).
- **Untested**: Live Render cold starts and API payloads, browser storage quota exhaustion, live member account switching, Safari/iOS/Firefox, dark mode (`SW-43`), and integrated branch builds.
- **Reconciliation & follow-up notes**: Coordinate `sethiportfolio.html` with `SW-28`, `SW-33`, `SW-38`, `SW-42`/`SW-43` (later on `main`), `SW-45`, `SW-52`, and `SW-54`. Out-of-scope observations recorded in `tests/sw37/SW-37.md`: Portfolio Lab starts collapsed, footer reads `Sethiway`, allocation pie domain/spacing, percentage precision, and `largest = holdings[0]` left untouched for `SW-17`/`SW-28`.

### Preview steps

1. Check out `gemini/sw-37-portfolio-speed` (base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`).
2. Run offline logic tests:
   - `node tests/sw37/test_sw37_logic.cjs` (expect `12/12 PASS, 0 FAIL`)
   - `node tests/sw37/test_sw37_logic.cjs --baseline` (expect `1/12 PASS, 11 FAIL`)
3. Run offline Playwright benchmark:
   - `python3 tests/sw37/test_sw37_browser.py --mode verify --executable-path /usr/bin/google-chrome` (expect `12/12 PASS, 0 FAIL`)
   - `python3 tests/sw37/test_sw37_browser.py --mode baseline --executable-path /usr/bin/google-chrome` (expect `3/12 PASS, 9 FAIL`)
4. Review [tests/sw37/SW-37.md](tests/sw37/SW-37.md) and raw JSON outputs under `tests/sw37/results/`.
