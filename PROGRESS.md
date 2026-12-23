# SethiWay Progress — SW-53

## SW-53 • SUBMITTED • 23 December 2026

- **Task ID**: `SW-53` (tests and diagnosis only — no app edits)
- **Status**: **SUBMITTED**
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-53-macro-consistency`
- **Base SHA**: `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` (`main`)
- **Management ref inspected**: `overnight/sethiway-pilot` at `00a1e9abc616750a53fb16c5311d40a3d766a2ac` (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`, `DESIGN.md`)
- **Queue selection note**: `SW-27` (`9185087`), `SW-28` (`813281f`), `SW-52` (`3f341ed`) and `SW-58` (`d51418d`) are already marked `SUBMITTED` pending independent review with no revision requested in `REVIEW.md`; `SW-53` is the next eligible `gemini/` item.
- **Paths added**:
  - `PROGRESS.md`
  - `tests/sw53/SW-53.md`
  - `tests/sw53/fixtures/sw53-macro-fixtures.json`
  - `tests/sw53/test_sw53_macro_logic.cjs`
  - `tests/sw53/test_sw53_macro_browser.py`
  - `tests/sw53/results/sw53-node-results.json`
  - `tests/sw53/results/sw53-browser-evidence.json`
- **App files modified**: None (`sethimacro.html` and all shared/management files left untouched).

### Evidence & tests run

Reference clock frozen at `2026-12-22T12:00:00Z`. All fixtures are synthetic with zero live external requests and zero personal data or credentials.

1. **Offline Node logic suite** (`node tests/sw53/test_sw53_macro_logic.cjs`, Node `v22.23.5`):
   - **Result**: `ALL 14/14 SW-53 NODE DIAGNOSIS CHECKS REPRODUCED AND PASSED` (`tests/sw53/results/sw53-node-results.json`).
   - Verified daily-vs-monthly lookback mismatches (`Broad USD` 1-obs `+0.2%` labelled `1M` vs 30-day `+1.9%`; `10Y–2Y` 3-obs `+9bp` labelled `3M` vs 3-month `+40bp`), legitimate publication-lag differences (aligned `Sept 2026` US unemployment `4.0%` vs latest `Nov 2026` `4.2%`; `CPI`/`PPI` `Nov 2026` vs `Core PCE` `Oct 2026`; monthly `rates.US_10Y` `4.25%` vs daily `Term_Structure["10Y"]` `4.38%`), calendar-gap drift (missing UK `2026-07` → 4 months labelled `3M`), cross-endpoint `sig.Macro_Regime` contradiction, truthy `broad_usd=[]` blocking `dxy` fallback, ascending `CPI` reversing `fedTarget` endpoints, `+24h` future clock skew clamped to `just now`, modal contradiction (`#modal-spread` describing US 10Y vs UK 10Y Gilt), `UTC` vs `America/Los_Angeles` 1-month date shift, `liveSuccesses >= 1` reporting `"live"`, `"null%"` coercion, and `"0.0%"` USD status coloured red.
2. **Offline Playwright browser suite** (`python3 tests/sw53/test_sw53_macro_browser.py /usr/bin/google-chrome`, Python `3.12.16`):
   - **Result**: `ALL 20/20 SW-53 BROWSER DIAGNOSIS CHECKS PASSED` (`tests/sw53/results/sw53-browser-evidence.json`).
   - Zero uncaught page errors and zero leaked external network requests across 8 core scenarios (`fresh_aligned`, `fresh_period_diff_and_gaps`, `mixed_live_partial_sig_stale`, `mixed_live_sig_fresh_pillars_stale`, `failed_refresh_with_cache`, `failed_refresh_cold_no_cache`, `failed_refresh_calendar_only`, `future_timestamp_skew`), timezone comparison (`Europe/London` vs `America/Los_Angeles`), manual `Refresh Data` check, and 4 viewports (`320×640`, `390×844`, `1440×900`, `1920×911`).
   - Key runtime reproductions:
     - **Mixed A** (fresh pillars, stale `quant-signals` + `macro-ai`) and **Mixed B** (`1/7` fresh `quant-signals` only, stale pillars + `macro-ai`) both switch the status chip to green **`Live data`** while KPIs, Macro Regime, strips, and AI prose contradict one another.
     - **Failed refresh with stale cache** drops `3d ago` from the status chip and retains 3-day-old AI prose with no vintage or stale warning.
     - **Cold outage** (0 snapshots, 0 live) keeps `#macro-dashboard-content` locked (`opacity-30 pointer-events-none`), shows `Partial data. Some figures are cached.`, and leaves 5 sector AI panels spinning forever.
     - **Calendar-only response** unlocks empty `--` KPIs claiming cached figures exist.
     - **Manual `Refresh Data`** updates quantitative pillars to fresh values without re-fetching `/api/macro-ai`.
     - **Timezone shift**: `#unemp-freshness` shifts from `Apr 2026–Sept 2026` / `US: Nov 2026` (`Europe/London`) to `Mar 2026–Aug 2026` / `US: Oct 2026` (`America/Los_Angeles`).
     - **Viewports (substitute CSS only)**: `320×640` `scrollWidth=672` (`+352 px`), `390×844` `scrollWidth=707` (`+317 px`), `1440×900` `0 px` overflow, `1920×911` `0 px` overflow; `47` `toggleModal` buttons lack text/`aria-label`.

### Summary of diagnosis & recommendations

- Full inventory, period-difference vs contradiction classification, runtime matrix, and smallest proposed fixes are in [tests/sw53/SW-53.md](tests/sw53/SW-53.md).
- Do not force unlike periods/frequencies to match; prioritise UTC-locked dated labels, honest per-endpoint status/age tracking, AI `generated_at` display with stale-copy suppression and manual-refresh re-fetch, calendar-date lookbacks, `sortedMacroSeries()` consistency, and `#modal-spread` / `#modal-inversion` alignment.
- Coordinate any follow-up edits to `sethimacro.html` with `SW-32` (chart alignment/controls), `SW-55` (calendar), and `SW-38` (title accents).

### Limitations & untested areas

- **Offline substitutes**: `cdn.tailwindcss.com` (minimal local CSS stub), `cdn.plot.ly/plotly-2.24.1.min.js` (trace-recording JS stub), `@supabase/supabase-js` (auth mock), Supabase REST snapshots, and `sethimacro.sethiway.com/api/*` were intercepted locally. Viewport overflow figures at `320 px` and `390 px` reflect substitute CSS and are **not** verified real-Tailwind layout results (`SW-06` / `SW-14`).
- **Backend unverified**: Exact upstream FRED/central-bank series IDs (e.g. `DTWEXBGS` vs `DXY`, `T10Y2Y`), server cache TTLs, `quant-signals` formulas, and `macro-ai` prompt/schema are outside this repository.
- **Untested**: Live Render cold starts, authenticated member sessions, real Plotly tooltips/axes, Safari/iOS `bfcache`, and combined branches (`SW-32`, `SW-38`, `SW-42`/`SW-43`, `SW-55`).

### Preview steps

1. `git checkout gemini/sw-53-macro-consistency`
2. Run `node tests/sw53/test_sw53_macro_logic.cjs` (expect `ALL 14/14 ... PASSED`).
3. Run `python3 tests/sw53/test_sw53_macro_browser.py /usr/bin/google-chrome` (expect `ALL 20/20 ... PASSED`).
4. Review [tests/sw53/SW-53.md](tests/sw53/SW-53.md) and the generated JSON evidence in `tests/sw53/results/`.
