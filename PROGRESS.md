# Progress

## SW-21 • SUBMITTED • 20 December 2026
- **Task ID**: SW-21
- **Status**: **SUBMITTED** (development-only preview — no release, merge or deployment)
- **Output Branch**: `gemini/sw-21-stock-preview`
- **Base SHA**: `main` at `45a07d99e231a94442aa5ac362cbe7724e2d4e9d`
- **Combined Source Revisions**:
  - SW-01B mobile/search fixes: `6d9b52ea2b6156798438d7affc75abfe089cb558`
  - SW-02 data recovery & status/timestamp integrity: `68ce3b6de445ebcba7203ff1bc5b4be2c51de482`
  - SW-13 financial trends & Cash Translation: `7a12ea6f741c3ee700c7763ed2be8040f4d4bf9f`

### Short Review Summary
- **Visible changes**:
  - **Homepage (`index.html`)**: Preserved all four `main` (SW-09) button labels (`Explore the economy →`, `Research a company →`, `Track a portfolio →`, `Test portfolio risk →`) with focus-visible outlines and titles; replaced only the retired `Research Labs` pill and command-palette entry with `Price Chart` (`sethistock.html#price-chart`) from SW-01B.
  - **SethiStock (`sethistock.html`, `sethistock-ui-stability.js`, `sethistock-financial-history.js`)**: Combined SW-01B mobile layout, `#price-chart` deep-link focus and autocomplete submission fixes; SW-02 bounded timeouts, `Retry` banner, stale ticker-switch race guards and coupled cached price/status/timestamp integrity; and SW-13 Cash Translation (`Revenue vs Free Cash Flow`, `FCF Margin`, period-end alignment and interactive table). No other backlog features (SW-04, SW-05, SW-07, SW-08, SW-10, SW-12, SW-16, SW-17, SW-20) were included.
- **Test outcomes**: All offline Node, syntax and Playwright checks passed across desktop (`1440×900`) and mobile (`390×844`) — details below.
- **Unresolved issues**: Real Tailwind CSS CDN and Plotly `2.27.0` assets are unavailable locally, so visual layout, typography and native Plotly rendering remain unverified with live styling.
- **Preview path**: Checkout `gemini/sw-21-stock-preview` and open `http://127.0.0.1:8000/index.html` → `Price Chart` or `http://127.0.0.1:8000/sethistock.html#price-chart` locally with mocked/synthetic responses (no deployment).

### Explicit Overlap Reconciliation & Integration Fix
1. **`sethistock.html` financial series conflict (`fetchStockData`)**: Kept `let cleanFin = cachedFinancialSeries(data.financials);` from SW-13 rather than SW-02's duplicated inline loop, because `cachedFinancialSeries()` already includes SW-02's `!financials || !Array.isArray(financials.years)` guard while preserving explicit `dates`, negative values and zero-revenue periods with other non-zero disclosures.
2. **`sethistock-financial-history.js` missing-Plotly guards**: Added `else { emptyChart(..., 'Chart unavailable'); }` branches to SW-13's `Revenue vs Free Cash Flow` and `FCF Margin` renderers so SW-02's graceful missing-library fallback covers every financial chart consistently while keeping the HTML data table populated.
3. **`sethistock.html` `#price-chart` deep-link focus race**: Combined testing exposed that when chart data finished before `#dashboard` was unhidden, `completePendingPriceChartNavigation()` cleared `pendingPriceChart` while `#dashboard` still had `.hidden`, causing keyboard focus to remain on `document.body` instead of `1Y`. Guarded `completePendingPriceChartNavigation()` to wait until `#dashboard` is visible and re-triggered it via `requestAnimationFrame` once `#dashboard` is revealed with existing chart data.
4. **Management files excluded**: `AGENTS.md`, `BACKLOG.md`, `DESIGN.md`, `PILOT.md`, `REVIEW.md` and `ROADMAP.md` were not ported from `gemini/sw-01b-mobile`.

### Verification Evidence (Local Synthetic Fixtures & Offline Sandbox)
- **Syntax checks**:
  - `node --check sethistock-financial-history.js` — **PASS**
  - `node --check sethistock-ui-stability.js` — **PASS**
  - Inline `<script>` parse checks (`index.html`: 1 script; `sethistock.html`: 2 scripts) — **3 / 3 PASS**
- **Node logic suites**:
  - `node tests/test-sethistock-company-drivers.cjs` — **PASS**
  - `node tests/test_sw02_price_status_logic.cjs` — **PASS**
  - `node tests/test_sw13_trends_logic.cjs` — **PASS**
- **Playwright offline browser suites** (all external requests intercepted; zero unexpected external requests; zero uncaught page errors):
  - `python3 tests/test_sw21_stock_preview.py --screenshot-dir <scratch>/sw21_shots --json-out <scratch>/sw21_results.json` — **16 / 16 PASS** (`desktop_1440` and `mobile_390`):
    - `homepage_labels_and_price_chart_link` (`Explore the economy →`, `Research a company →`, `Track a portfolio →`, `Test portfolio risk →`, `Price Chart` pill and command palette, no `Research Labs` link)
    - `autocomplete_and_price_chart_deep_link` (typing `MSF` → clicking `MSFT` suggestion → dropdown closed, `#price-chart` preserved, focus moved to `1Y`)
    - `cached_then_retry_recovery` (simulated `503` + `MSFT_CACHED` quote & `sethistock_public_snapshots` fixture → `CACHED · 15 DEC 2026, 10:30 UTC`, `$421.10`, `data-status-mode="cached-fallback"`, `data-timestamp="2026-12-15T10:30:00Z"` → `Retry` → live `$428.50`, banner hidden, 2 attempts)
    - `ticker_switch_blocks_stale_response` (delayed `MSFT` resolved after `AAPL` does not overwrite `AAPL`)
    - `negf_matched_dates_and_negative_fcf` (`FY2025` `2025-12-31`: Revenue `$200`, FCF `-$10`, margin `-5%`, negative bar rendered)
    - `negf_mismatched_dates_separated_no_false_margin` (in-memory mutation of `FY2025` FCF end to `2025-06-30`: separated `2025-06-30` and `2025-12-31` rows, both `Unavailable`, summary `Unavailable`, never `-5%`)
    - `missing_plotly_fallback_on_fcf_translation` (`cdn.plot.ly` aborted → both Cash Translation charts show `Chart unavailable` while HTML table and `-5%` summary remain populated)
    - `zero_pageerrors_and_zero_external_leaks`
  - `python3 tests/test_sw02_quote_recovery.py` — **14 / 14 PASS** (`mobile_390` and `desktop_1440`, including `missing_cdn_503_then_retry`, `bounded_timeouts_then_retry`, `cached_vs_live_status`, `cached_quote_incomplete_analysis`, `snapshot_timestamp_precedence`, `switching_tickers_late_response`, `autocomplete_and_chart_nav`)
  - `python3 tests/test_sw13_trends.py` — **2 / 2 viewports PASS** (`mobile_390` and `desktop_1440`, 32 sub-checks each including `NEGF`, `SPRS`, `ZERO`, `MISM`, `MISR`, `QMIS` and `320 px` fit)
- **Private screenshots inspected** (kept outside repository in scratch storage; zero PNGs committed):
  - `sw21_desktop_1440_home.png`, `sw21_mobile_390_home.png` (homepage button labels and `Price Chart` pill)
  - `sw21_desktop_1440_msft_cached.png` (`SHOWING CACHED DATA FOR MSFT`, `RETRY MSFT`, `CACHED · 15 DEC 2026, 10:30 UTC (4D AGO)`, `$421.10`)
  - `sw21_mobile_390_negf_mismatched.png` (separated `2025-06-30` red `-$10` bar and `2025-12-31` blue `$200` bar, `Unavailable` margin)

### Limitations & Missing Assets
- **Missing local real assets (flagged without repeating blocked SW-06 dependency checks)**: Local repository and VM do not include Tailwind CSS or Plotly `2.27.0` bundles. Browser suites (`test_sw21_stock_preview.py`, `test_sw02_quote_recovery.py`, `test_sw13_trends.py`) used test-only JS/CSS and SVG stubs to guarantee zero external traffic. Consequently, `tests/test_sw01_price_chart.py` (which allows live `cdn.tailwindcss.com` and `cdn.plot.ly` and asserts native Plotly `.scatterlayer path.js-line` traces) was **not executed** offline, and real responsive styling, fonts, spacing, native Plotly hover/zoom interactions, live backend responses and authenticated sessions remain **unverified**.
- **Scope exclusions**: Does not include SW-04/SW-05/SW-07/SW-08/SW-10/SW-12/SW-16/SW-17/SW-18/SW-20, releases, merges or changes to `main`, accounts, secrets or live data.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Checkout `gemini/sw-21-stock-preview` (branched from `main` `45a07d99e231a94442aa5ac362cbe7724e2d4e9d`).
2. Run offline verification:
   - `node tests/test-sethistock-company-drivers.cjs`
   - `node tests/test_sw02_price_status_logic.cjs`
   - `node tests/test_sw13_trends_logic.cjs`
   - `python3 tests/test_sw21_stock_preview.py` (expect `16 / 16 PASS`)
   - `python3 tests/test_sw02_quote_recovery.py` (expect `14 / 14 PASS`)
   - `python3 tests/test_sw13_trends.py` (expect `2 / 2 viewports PASS`)
3. For manual visual review with real Tailwind and Plotly styling, serve locally (`python3 -m http.server 8000`) and open:
   - `http://127.0.0.1:8000/index.html` — confirm all four `main` CTA labels remain intact and `Price Chart` (pill + `Ctrl+K` palette) opens `sethistock.html#price-chart`.
   - `http://127.0.0.1:8000/sethistock.html#price-chart` — test autocomplete selection (`MSFT`), keyboard focus on `1Y`, cached fallback → `Retry`, delayed `MSFT → AAPL` switch, matched/mismatched reporting dates and negative FCF at `390 px` and `1440 px`.
