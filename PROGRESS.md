# SW-62 Progress · Home closes and watchlist snapshot reliability

## SW-62 · SUBMITTED

- **ID:** SW-62
- **Status:** `SUBMITTED`
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-62-home-closes`
- **Pinned base SHA:** `fdabe2de594db3ba6095fb84b1d073258c5cca7e` (`main`)
- **Management ref read:** `overnight/sethiway-pilot` at `292c6b73fb008c6f8a3f37f8fb82b08c37307c70`
- **Changed paths:**
  - `portfolio-preview.js`
  - `home.js`
  - `home.css`
  - `sethiway-members.js`
  - `sethiway-account.js`
  - `account.html`
  - `tests/sw62/test_sw62_logic.cjs`
  - `tests/sw62/test_sw62_browser.py`
  - `PROGRESS.md`

### Root causes traced on `fdabe2de594db3ba6095fb84b1d073258c5cca7e`

1. **8 s timeout on Home closes (`portfolio-preview.js`):** `window.homeCloses` wrapped `readHistory` in `AbortSignal.timeout(8000)`, while `readHistory` used `35000` ms for Render cold starts. On cold starts exceeding 8 s, all four index cards (`^GSPC`, `^IXIC`, `^FTSE`, `^DJI`) and watchlist sparklines timed out with `Closes unavailable`.
2. **No in-flight deduplication (`portfolio-preview.js`):** Simultaneous calls from `portfolio-preview.js` and `homeSpark` launched duplicate HTTP requests for the same ticker (e.g. `MSFT`).
3. **Permanent failure caching and lane stalling (`home.js`):** `historyFor` stored rejected/null/aborted promises in `trends` with no `trends.delete(...)`, so a transient failure permanently returned `null` without a page reload. Verified on `fdabe2d`: after four failed index calls, `homeSpark('^GSPC')` made `0` new calls (`calls: 4 -> 4`). Round-robin `lanes[nextLane++ % 3]` also stalled queued symbols behind a slow lane even when other lanes were free.
4. **Permanent loading shimmer and no retry controls (`home.css`, `home.js`, `sethiway-account.js`):** `#markets article:not(:has(svg)) strong` left a loading shimmer permanently behind `—` whenever an index card failed. Neither index cards nor watchlist snapshots had an in-place Retry button without reloading.
5. **Snapshot timeout, cancellation and age handling (`sethiway-members.js`, `sethiway-account.js`):** `readMarketSnapshots` used `AbortSignal.timeout(5000)`, accepted no caller `AbortSignal`, and discarded healthy chunks if a later chunk (>30 tickers) failed. `sethiway-account.js` did not flag stale, missing, invalid or future `quote_updated_at` timestamps (invalid dates printed `Invalid Date UTC`; missing time next to a valid price printed `No snapshot available`), and styled `null`/`NaN` changes in red (`text-red-700`), which also coloured sparklines red.
6. **24 Dec data on 26 Dec 2026:** Saturday 26 December 2026 is Boxing Day, following Christmas Day (Friday 25 December). Thursday 24 December 2026 is therefore the latest completed trading session (1 intervening weekday, 2 calendar days old) — valid rather than broken, provided it is explicitly dated (`Close · 24 Dec 2026`) and never labelled live. Stale detection now uses strictly intervening weekdays (`>= 3` missed Mon–Fri days or `> 7` calendar days) so Christmas/Boxing Day and Easter weekends are not falsely flagged while genuinely stale feeds (e.g. 18 Dec on 26 Dec: 5 missed weekdays, 8 calendar days) are clearly marked stale with Retry.

### Summary of changes

- **`portfolio-preview.js`:**
  - Exposed shared `window.SethiWayDateUtils` (`parseIsoDay`, `utcToday`, `missedWeekdays`, `isStaleDay`, `classifySnapshotTimestamp`) rejecting invalid calendar dates such as `2026-02-31`, tolerating up to 5 min future clock skew on snapshot timestamps, and applying the holiday-safe staleness threshold.
  - Raised `window.homeCloses` timeout from `8000` ms to `25000` ms (keeping `35000` ms for portfolio comparison).
  - Added ref-counted in-flight request deduplication (`inFlightHistory`) so concurrent callers share one fetch; aborting one waiter does not cancel another, and aborting the sole waiter cancels the underlying fetch.
  - Added day-scoped cache validation (`today === utcToday()`), a shorter `30 s` TTL for stale closes (`5 min` for fresh closes), and `force: true` retry support without overwriting valid cached closes with `null` on failure.
  - Updated `render({ retry })` to flag lagging/stale series (e.g. `Stale close (MSFT)`), show `#paper-retry` on stale or missing views, preserve a view-scoped dated `lastGoodView` when a retry fails (`Refresh failed (...) · showing dated data as of ...`), and clear `aria-busy` in `stopHomePortfolio()`.
- **`home.js`:**
  - Replaced `historyFor`'s round-robin lanes with a session-scoped bounded worker pool (max concurrency `3`) that removes failed, invalid and aborted entries from `trends`, promotes `force: true` retries to the front of the queue, drains pending jobs on `stopHome()`/`startHome()`, and prevents an unresponsive stub from a prior session from stalling a new session.
  - Added explicit card states (`loading`, `ready`, `stale`, `error`), `aria-busy`, accessible per-card `Retry` buttons (`Retry <index> closes`), dated last-good retention on failed refresh (`Refresh failed · Close <date>`), duplicate-SVG prevention and neutral sparkline colouring when quote change is unavailable.
- **`home.css`:**
  - Scoped loading shimmer strictly to `#markets article[data-state=loading] strong` and `#chart-wrap[aria-busy=true]:not(:has(canvas:not([hidden])))` (clearing shimmer on error and preventing chart height shrink on stale refresh).
  - Added compact light/dark-compatible styles for `.market-retry`, `#watchlist-health`, `#watchlist-status`, `#watchlist-retry`, `#paper-retry`, and stale/error labels (`--warn: #ffca72` in dark mode, `#92400e` fallback in light mode).
- **`sethiway-members.js`:**
  - Added optional `signal` parameter to `readMarketSnapshots(tickers, signal)`, raised per-batch timeout from `5000` ms to `10000` ms, retained valid chunks on partial batch failures (attaching non-enumerable `partialFailure` and `failedTickers` while preserving `instanceof Map` and rethrowing on total failure), and normalised non-finite `pct_change` to `null`. Kept `updatedAt: row.quote_updated_at` strictly separate from `analysis_updated_at`.
- **`sethiway-account.js` & `account.html`:**
  - Added `#watchlist-health` (`#watchlist-status` + `#watchlist-retry`) below `#watchlist-description` and bumped modified asset query strings to `?v=sw62` (leaving header, navigation and `appearance.*` untouched).
  - Added `AbortController` cancellation on account switch / re-fetch, `loadSnapshots()` retry without reload, same-session dated snapshot retention on failed refresh (cleared completely on account switch), timestamp classification (`fresh`, `stale`, `missing`, `invalid`, `future`), neutral `text-slate-600` styling for non-finite changes, and safe `Number.isFinite(quote.pe)` formatting.

### SW-37 overlap check

- Checked `origin/gemini/sw-37-portfolio-speed` (`873145a87c53f3ad50834e76cc2f676753f736df`) against its base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`.
- SW-37 modifies `sethiportfolio.html`, `tests/sw37/*` and `PROGRESS.md` only. There is **zero file overlap** with SW-62 (`account.html`, `home.css`, `home.js`, `portfolio-preview.js`, `sethiway-account.js`, `sethiway-members.js`).
- `origin/gemini/sw-38-tool-colours` (`0f4785f19ee1e3dc06761c0601dc641c157353e1`) also has **zero file overlap** with SW-62.
- Architectural parallel noted: `portfolio-preview.js` calls `portfolio/fundamental/performance` directly without reading SW-37's `sethiPortfolio:core:v1:fundamental` local cache. Both now use explicit Retry controls and avoid wiping valid dated data on partial/retry failure.

### Tests run and actual results

All tests used local synthetic fixtures and intercepted routes only (no live requests, no production data, no secrets). Fixed clock for SW-62 suites: **Saturday 26 December 2026, 14:00 UTC**.

1. **Syntax checks:** `node --check portfolio-preview.js home.js sethiway-members.js sethiway-account.js` — **PASS** (exit 0).
2. **Existing Home regression suite:** `python3 tests/test_home.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome` — **PASS** (`OK account, watchlist, settings, portfolio, keyboard and switch`; `OK onboarding, unavailable data, profile, quick actions and blocked browser storage`).
3. **Existing Appearance regression suite:** `python3 tests/test_appearance.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome` — **PASS** (all 7 pages OK).
4. **SW-62 Node VM logic suite:** `node tests/sw62/test_sw62_logic.cjs` — **8/8 PASS**:
   - Date utils (Christmas/Boxing Day `24 Dec` on `26 Dec`, `23 Dec`, `21 Dec`, `18 Dec`, normal Monday weekend, UK extended holiday `29 Dec`/`30 Dec`, invalid calendar dates, snapshot timestamp states including 3-min skew and future dates).
   - `homeCloses` surviving a simulated 12 s Render cold start (above legacy 8 s timeout) and dropping today, future and invalid dates.
   - In-flight deduplication (1 fetch for 2 simultaneous callers) and ref-counted cancellation (aborting 1 waiter preserves the other; aborting sole waiter aborts fetch).
   - Cache TTL (stale 30 s, fresh 5 min), no failure caching, and failed forced retry leaving valid cache intact.
   - `AZN.L` pence-to-pounds conversion and non-GBP `SethiPortfolio` guard.
   - `home.js` non-cached failure retry, worker-pool fairness (no lane starvation), and account-switch isolation.
   - `sethiway-members.js` partial batch resilience (35 tickers: retains 30 healthy rows, flags 5 failed, throws on total failure), non-finite `pct_change -> null`, and `quote_updated_at` preserved over `analysis_updated_at`.
   - Session 2 market strip completing cleanly even if a session 1 stub ignores `AbortSignal`.
5. **SW-62 offline Playwright Chromium suite:** `python3 tests/sw62/test_sw62_browser.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome --screenshots <private-dir>` — **5/5 PASS** (0 page errors):
   - Holiday/weekend `24 Dec 2026` closes on `26 Dec 2026`, mixed snapshot ages (`fresh`, `stale`, `missing`, `invalid`, `future`), neutral `—` change (not red), and Retry recovery without reload.
   - Partial outage (`^IXIC`/`^DJI` 503, `^GSPC` stale `18 Dec 2026`, partial watchlist snapshot outage), computed `backgroundImage === 'none'` on errored card (no permanent shimmer), keyboard `Enter` Retry recovery without reload, and dated `18 Dec 2026` retention on failed Retry.
   - Paper portfolio lagging stale ticker (`Stale close (MSFT)`), dated value and chart retained on failed `#paper-retry`, recovery clears Retry.
   - Mid-flight cancellation and account switch (verified both `abortedSymbols >= 1` and `snapshotAborts >= 1`, no stuck `aria-busy`, User B state clean).
   - Real **9.2 s** cold start (`9.37 s` wall clock) succeeded for all four indices with **1** deduplicated `MSFT` fetch.
   - Layout/overflow/overlap metrics (with stale card showing both sparkline and `Retry`):
     - `320×700` light & dark: `scrollWidth 320`, `overflow 0`, `overlaps []`
     - `390×844` light & dark: `scrollWidth 390`, `overflow 0`, `overlaps []`
     - `1440×900` light & dark: `scrollWidth 1440`, `overflow 0`, `overlaps []`
   - Inspected private screenshots at `320×700` light, `390×844` dark, `1440×900` light and `1440×900` dark (not committed). Stale amber (`#ffca72`), error coral/red, sparklines and `Retry` buttons are legible with no clipping or overlap.

### Limitations and untested areas

- **Live backend not called:** Live Render cold-start durations beyond 25 s, real HTTP/CORS errors, actual `sethistock-api.onrender.com` payload dates on 26 Dec 2026, and real Supabase `sethistock_public_snapshots` responses/RLS remain untested in this offline environment. If the live backend itself returns 18 Dec or stale data even after retry, a backend/provider fix is required separately.
- **No exchange holiday calendar:** Staleness uses a conservative 2-intervening-weekday allowance (plus `> 7` calendar days). Extraordinary multi-day closures (>2 weekdays) would show a `Stale close` notice with a Retry button rather than hiding data.
- **Currency metadata in watchlist snapshots:** `sethistock_public_snapshots` query does not fetch `quote.currency`; SW-62 did not assume or fabricate a currency field.
- **External font offline:** `account.html` uses local `home.css` and `appearance.css` (no Tailwind CDN dependency); system fallback font rendered in place of Inter offline.
- **Paper portfolio refresh timing:** On desktop grid stretch, a `ready` card in the same row as a `stale`/`error` card showing `Retry` matches its row height while keeping its sparkline anchored at `bottom: 12px` (purely cosmetic, no overlap).
- **No deployment or merge:** Isolated output branch only; review required before any integration.

### Preview steps

1. Run local syntax and logic checks:
   ```bash
   node --check portfolio-preview.js home.js sethiway-members.js sethiway-account.js
   node tests/sw62/test_sw62_logic.cjs
   ```
2. Run existing and SW-62 offline browser suites (pass a local Chromium path if different):
   ```bash
   python3 tests/test_home.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome
   python3 tests/test_appearance.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome
   python3 tests/sw62/test_sw62_browser.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome
   ```
   (Optional: append `--screenshots /tmp/sw62_shots` to inspect private captures at 320, 390 and 1440 px in light and dark themes.)
3. In a connected preview against staging/fixture endpoints, open `account.html` and check:
   - Cold-start load >8 s resolves all four index closes without permanent shimmer.
   - Weekend/holiday `24 Dec 2026` close displays `Close · 24 Dec 2026` without false stale alarms or "live" labels.
   - Partial index/snapshot failures display `Retry` / `Retry snapshots`, recover via keyboard/click without reload, and retain valid dated figures when a retry fails.
   - Switching accounts mid-flight cancels prior requests and clears prior user state.
