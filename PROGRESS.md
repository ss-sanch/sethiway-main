# SethiWay Progress Log

## SW-54 · SUBMITTED · 23 December 2026

- **ID**: `SW-54`
- **Owner**: Gemini via Antigravity (`gemini/sw-54-risk-coverage`)
- **Status**: **SUBMITTED**
- **Tested base SHA**: `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` (`main` at pinned base)
- **Scope**: Tests and diagnosis only — no application source files modified, no merges, no deployments, no management-file edits, no personal holdings or secrets.
- **Paths added**:
  - [PROGRESS.md](PROGRESS.md)
  - [tests/sw54/SW-54.md](tests/sw54/SW-54.md)
  - [tests/sw54/fixtures/sw54-risk-coverage-fixtures.json](tests/sw54/fixtures/sw54-risk-coverage-fixtures.json)
  - [tests/sw54/test_sw54_risk_coverage_logic.cjs](tests/sw54/test_sw54_risk_coverage_logic.cjs)
  - [tests/sw54/test_sw54_risk_coverage_browser.py](tests/sw54/test_sw54_risk_coverage_browser.py)
  - [tests/sw54/results/sw54-node-results.json](tests/sw54/results/sw54-node-results.json)
  - [tests/sw54/results/sw54-browser-evidence.json](tests/sw54/results/sw54-browser-evidence.json)
- **Queue selection note**: Under `origin/overnight/sethiway-pilot` `BACKLOG.md` and `REVIEW.md`, `SW-27` (`9185087`), `SW-28` (`813281f`), `SW-52` (`3f341ed`), `SW-53` (`8b95862`) and `SW-58` (`d51418d`) are already marked `SUBMITTED` with no revision requested; `SW-54` was the first eligible unassigned `gemini/` item.

### Checks Actually Run & Results

1. **Offline Node audit** — `node tests/sw54/test_sw54_risk_coverage_logic.cjs`
   - Result: **`8/8` invariants PASS, `11/11` baseline defects REPRODUCED** (exit `0`).
   - Executes extracted functions from `sethiportfolio.html` (`vm.Script` syntax-checked) against 20 synthetic holdings (`88.00%` NAV) + `12.00%` GBP cash (`£100,000` NAV).
2. **Offline Playwright/Chromium audit** — `python3 tests/sw54/test_sw54_risk_coverage_browser.py --executable-path /usr/bin/google-chrome --screenshot-dir <outside-repo>`
   - Result: **`14/14` scenarios completed cleanly (`0 FAIL`)**, exit `0`, **`0` unexpected external requests leaked** (`B13`).
   - Tested viewports: **`320×640`**, **`390×844`**, **`1440×900`**, and **`1920×911`**.
   - Key verified findings (full tables in [tests/sw54/SW-54.md](tests/sw54/SW-54.md)):
     - **Collapsed rows are NOT missing positions** (`INV-02`, `B01`): all `20` `<tr>` rows remain in `#holdings-table` (`5` visible, `15` `hidden`), `Show all 20 holdings` toggles via keyboard `Enter` (`aria-expanded="true"`), search `'synt'` matches `2` rows (`SYNA` + `SYNT`) and `'upsilon'` finds collapsed row 20 (`SYNT`) while leaving `#weights-chart` (`21` slices incl. Cash) and `#holdings-count` unchanged.
     - **Coverage states (`B06`–`B10`)**: Pending shows `—` KPIs and empty chart containers (no spinner); `zero_genuine` shows `Unclassified` as Largest Sector (`DEF-03`); `zero_empty` shows unavailable copy while retaining currency; `partial` (`92.0%` / `83.0%`) lists `SYNF.L, SYNS`, shortens the ETF geo label, and **silently truncates `16 → 12` sector bars** with height clamped at `390px` (`DEF-04`); `full` (`100.0%` / `100.0%`) truncates `17 → 12`.
     - **Null/missing coercion & ID mismatches (`DEF-01`, `DEF-02`, `DEF-05`, `DEF-06`, `DEF-08`, `B09`, `B10`)**: `exposurePercent(null)` / `riskPercent(null)` return `0.0%` (`Number(null) === 0`); omitted `security_type` fabricates `0.0%` for ETF / Fund Share; `effective_holdings: null` → `0.0`; `weighted_average_correlation: null` → `0.00`; `holding_count: 0` with `18` components silently shows `18 invested holdings` with no mismatch warning vs `20` snapshot rows; `top_risk_contributor: null` picks unsorted `components[0]` (`SYNB`); Risk Contribution (top `15` by `|VaR|`, includes `SYNT`) and Correlation Matrix (top `18` by weight, excludes `SYNT`) display different subsets; Exposure Map carries no per-holding IDs; Risk uses `ticker` vs snapshot `symbol`.
     - **Denominators & boundaries (`DEF-07`, `B09`, `B11`)**: adjacent KPI cards mix Total NAV (incl. cash) and Invested Capital (excl. cash: Top 5 `48.9%` vs `43.0%` NAV sum); Cash-only renders `Cash` (`0 positions`); `0.01%` cash boundary omitted from pie; `0.004%` sector row dropped.
     - **Clipped labels & tab a11y (`DEF-09`, `DEF-10`, `B12`)**: fixed `margin.l = 115` leaves `73 px` (`320 px`) / `143 px` (`390 px`) bar area against ~`234 px` estimated label width (substitute SVG ignores Plotly `automargin: true`); `uniformtext` forces `10 px` on 21 pie slices; Portfolio Lab tabs omit `role="tab"`, `aria-controls`, and `role="tabpanel"`; `#exposure-method` uses `.innerHTML` (`DEF-10`).
     - **Loading behaviour for SW-37 (`B02`–`B05`, `DEF-11`, simulated local delays)**: deep-link `#risk` starts all 4 endpoints in parallel (`76.0–76.7 ms`) with no `.loading-card` overlay on Risk/Exposure; `loadPortfolio().finally()` silently auto-retries failed `/exposures` (`B03`); partial-failure retry leaves stale error copy while retrying `/risk-analytics` (`B04`); stale `localStorage` cache renders `£100,000` while `/exposures` completes fresh at `137.8 ms` before `/core` at `170.9 ms` (`B05`); no `AbortController`, timeout, retry button or cache exists for `/exposures` or `/risk-analytics`.
   - Private screenshots were saved outside the repository (`320×640` and `1440×900` visually checked) and are not committed.

### Limitations & Untested Behaviour

- **Offline substitutes**: `cdn.tailwindcss.com` (minimal local CSS stub), `cdn.plot.ly/plotly-2.35.2.min.js` (capture/SVG stub), `@supabase/supabase-js` (auth stub), Supabase REST, Web3Forms and Render API endpoints were intercepted locally. `docOverflowPx = 0` and SVG label widths reflect substitute styling/SVG only — **not** verified real Tailwind or Plotly `2.35.2` rendering (`SW-06` / `SW-14`).
- **Simulated timings**: delays in `B02`–`B05` are local fixture delays, not live Render backend cold-start measurements.
- **Backend unverified**: server-side classification, ETF look-through data sources, Euler VaR calculations, and server cache TTLs are outside this repository.
- **Untested**: authenticated sessions, `sethiportfolio-admin.html`, Safari/iOS/Firefox, live `sethiway.com`, and combined branch integrations (`SW-28`, `SW-33`, `SW-37`, `SW-38`, `SW-42`/`SW-43`, `SW-52`).

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)

1. Check out `gemini/sw-54-risk-coverage` (base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`).
2. Run:
   - `node tests/sw54/test_sw54_risk_coverage_logic.cjs` (expect `8/8 invariants PASS, 11/11 baseline defects REPRODUCED`, exit `0`; `--strict` exits `1`).
   - `python3 tests/sw54/test_sw54_risk_coverage_browser.py --executable-path /usr/bin/google-chrome` (expect `14/14 completed cleanly (0 FAIL)`, exit `0`; optional `--screenshot-dir` outside the repo).
3. Review [tests/sw54/SW-54.md](tests/sw54/SW-54.md) and the generated JSON files in `tests/sw54/results/`.
