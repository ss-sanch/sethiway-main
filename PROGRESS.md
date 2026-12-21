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

---

## SW-24 • Scoped SethiStock Overview Scannability • 21 December 2026

- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-24`
- **Output branch**: `gemini/sw-24-stock-overview`
- **Tested base SHA**: `06c033b57b97f93a9b896d3843f5d95613d06cee` (`gemini/sw-21-stock-preview`)
- **Management ref inspected**: `origin/overnight/sethiway-pilot` at `69c0094fa469e2173d9e3fb2f7965bb08427face` (`SW-23` already `SUBMITTED` at `e7a928ce164f6fdcc2163a15007a853af1b1fc5a`, so `SW-24` was the first eligible `Ready for Gemini` item)
- **Synthetic fixture source**: `tests/fixtures/sw02-recovery-fixtures.json` and `tests/fixtures/sw13-trends-fixtures.json` with in-memory negative-change `MSFT` (`$398.40`, `-$14.85`, `-3.59%`, downward `1Y` preview) and 20-character long-ticker `VERYLONGTICKER123456` (`$12456.78`, `-$1234.56`, `-9.02%`) fixtures. Zero live or production calls.
- **Asset notice (substitute styles labelled)**: Real Tailwind Play CDN and Plotly `2.27.0` bundles are unavailable locally in this offline environment. Browser checks and private before/after screenshots used **test-only substitute Tailwind CSS** (extending `tests/test_sw13_trends.py` `TEST_TAILWIND_CSS`) and a **test-only SVG Plotly stub** (`tests/test_sw13_trends.py` `TEST_PLOTLY_JS`), plus a separate raw-CSS pass with `cdn.tailwindcss.com` aborted.

### What changed
1. **Scoped `<style id="sw24-overview-styles">` in `sethistock.html`** (no global or non-overview sections modified; original Tailwind classes, `<script src="https://cdn.tailwindcss.com">`, `<script src="https://cdn.plot.ly/plotly-2.27.0.min.js">` and `sethiway-header.css` preserved):
   - Grouped `#display-ticker`, `#watchlist-btn`, `Add to Portfolio`, `#display-price` (changed from duplicate `<h1>` to `<p>`), `#display-change`, `#display-pct`, `#market-data-label` and `#market-data-status` together above `#price-chart`, with `#stock-watchlist-status:empty` collapsed and `Sethi Score` placed on the trailing right edge on desktop (`>=768 px`).
   - Moved the `Company Overview` card (`#company-summary`) directly below the hero `xl:grid-cols-3` grid inside `#dashboard` so the first screen leads with quote figures, status and price chart.
   - Wrapped long tickers safely (`overflow-wrap: anywhere; word-break: break-word`) and used responsive `clamp(...)` sizing and `tabular-nums`.
   - Made selected timeframe (`#timeframe-controls .tf-btn.active`: `#1d4ed8` fill, border and bottom highlight) and chart type (`#type-controls .type-btn.active`: `#111827` fill) unmistakably distinct, with `aria-pressed` synced and a separate `#price-chart-period-label` (`1Y · Line`, `5Y · Candle`) beside untouched `#period-pct-pill`.
   - Added distinct text and visual hierarchy for loading (`LOADING` badge, `#eff6ff` surface, `4px` `#2563eb` left stripe), cached/partial (`CACHED DATA` / `PARTIAL DATA` badge, `#fffbeb` surface, `4px` `#d97706` left stripe, `data-quote-state="cached"` top card accent) and failed (`LOAD FAILED` badge, `#fef2f2` surface, `4px` `#dc2626` left stripe) states, plus high-contrast `:focus-visible` outlines and `prefers-reduced-motion` handling.
   - Added responsive `scroll-margin-top` on `#stock-overview-card #price-chart` (`10rem` below `1024 px`, `2rem` at `>=1024 px`) after `SW-24` testing exposed that native `#price-chart` fragment scrolling pushed `#timeframe-controls` and the focused `1Y` button under the `64 px` sticky header at `320 px` (`top: -17 px`) and `390 px` (`top: -17 px`).
2. **Minimal overview JS updates in `sethistock.html`** (no changes to financial calculations, `setMarketDataStatus` text/`data-status-mode`/`data-timestamp` contracts, or request counts):
   - Safely toggled `overviewCard.dataset.quoteState` in `setMarketDataStatus()`.
   - Updated `#error-state-badge` in `hideErrorBanner()` / `showRecoveryBanner()`.
   - Synced `aria-pressed` and `#price-chart-period-label` via `syncPriceChartSelectionLabel()` on `.tf-btn` / `.type-btn` clicks.
   - Added `role="group"` + `aria-label` on `#timeframe-controls` / `#type-controls` and `role="region" aria-label="Price chart"` on `#price-chart`.
3. **Added dedicated `SW-24` Playwright suite**: `tests/sw24/test_sw24_stock_overview.py` (supports `--mode capture-before` and `--mode verify`).

### Verification evidence (local synthetic fixtures only)
- **Syntax & Node checks**:
  - Inline `<script>` parse check (`sethistock.html`: 2 scripts) — **2 / 2 PASS**
  - `python3 -m py_compile tests/sw24/test_sw24_stock_overview.py` — **PASS**
  - `node tests/test_sw02_price_status_logic.cjs` — **PASS**
  - `node tests/test_sw13_trends_logic.cjs` — **PASS**
  - `node tests/test-sethistock-company-drivers.cjs` — **PASS**
- **Playwright offline browser suites** (`0` unexpected external requests, `0` uncaught `pageerror` events):
  - `python3 tests/sw24/test_sw24_stock_overview.py --mode verify` — **60 / 60 PASS** across `320×740`, `390×844`, `1440×900` and `1920×1080` (test-only substitute Tailwind + SVG Plotly stub) plus `320×740` and `1440×900` raw repository CSS (`cdn.tailwindcss.com` aborted). Verified:
    - Loading (`#eff6ff` / `#2563eb` left stripe / `LOADING`), cached (`#fffbeb` / `#d97706` left stripe / `CACHED DATA` / `data-quote-state="cached"`) and failed (`#fef2f2` / `#dc2626` left stripe / `LOAD FAILED`) states are visually and textually distinct.
    - Keyboard `Enter` on focused `#retry-analysis-btn` recovers from `503` to live `$428.50`, and cached fallback recovers to live `$428.50`.
    - Negative-change `MSFT` (`-$14.85`, `-3.59%`, `-10.51%`), period switching (`1Y · Line` → `5Y · Candle`) with `aria-pressed="true"`, and unchanged request counts (`stock=1`, `quote=1`, `chart=1`, `5Y chart=1`).
    - Real keyboard `Tab` navigation produces visible `:focus-visible` `3px` outlines on `#watchlist-btn`, `Add to Portfolio`, `1Y` and `Line`.
    - Single `<h1>` landmark on page (`#display-price` is `<p>`).
    - Long ticker (`VERYLONGTICKER123456`) wraps cleanly with `0 px` overview overflow and no overlap across all four widths and raw CSS.
  - `python3 tests/test_sw21_stock_preview.py --screenshot-dir <scratch>/sw21_shots` — **16 / 16 PASS** (`390×844` and `1440×900`). Note: running without `--screenshot-dir` fails in the existing `SW-21` script because `Escape` was gated on `if screenshot_dir:`.
  - `python3 tests/test_sw02_quote_recovery.py` — **14 / 14 PASS** (`390×844` and `1440×900`).
  - `python3 tests/test_sw13_trends.py` — **2 / 2 viewports PASS** (`390×844` and `1440×900`, `32 / 32` sub-checks each).

### Private before/after measurements (substitute styles unless noted; PNGs kept outside repo)
Private screenshots and JSON (`sw24_before.json`, `sw24_after.json`, `sw24_shots/before/`, `sw24_shots/after/`) were captured and inspected outside the repository (zero PNGs committed):
- **Long-ticker document overflow (`VERYLONGTICKER123456`)**: `320 px` substitute `132 px → 6 px` (`overviewOverflowX = 0 px`); `390 px` substitute `62 px → 1 px` (`overviewOverflowX = 0 px`).
- **`#price-chart` first-screen top (`chartTop`)**:
  - `1440 px` substitute negative `MSFT`: `619.3 px → 529.6 px` (cached: `719.3 px → 652.3 px`).
  - `390 px` substitute negative `MSFT`: `854.4 px → 602.1 px` (cached: `1046.4 px → 794.8 px`).
  - `320 px` substitute long ticker: `985.2 px → 691.0 px`.
  - `1440 px` raw CSS (no Tailwind) negative `MSFT`: `2112.5 px → 427.4 px`.
- **Deep-link `#price-chart` focused `1Y` top (`headerBottom = 64 px`)**:
  - `320 px` substitute: `-84 px → 142 px` (after intermediate `-17 px` fix).
  - `390 px` substitute: `20 px → 143 px` (after intermediate `-17 px` fix).
  - `320 px` raw CSS: `56 px → 147 px`.
  - `1440 px` substitute: `75 px → 105 px`; `1920 px` substitute: `82 px → 105 px`.

### Unresolved limitations & untested behaviour
- **Test-only substitute styling and chart stub**: Real Tailwind Play CDN styling, webfonts, native Plotly `2.27.0` chart rendering/hover/zoom, live API responses and authenticated sessions remain **unverified** offline.
- **Pre-existing `320 px` overflow outside the stock overview**: Document-level `scrollWidth` still exceeds `320 px` by `6 px` (substitute) from `#fcf-translation-table` (`325 px`) and by `18 px` (raw CSS) from the valuation sensitivity matrix table (`338 px`). Left untouched to keep `SW-24` scoped strictly to the stock overview.
- **Pre-existing test/page behaviours left unchanged**: `tests/test_sw01_price_chart.py` (which allows live CDNs and asserts native Plotly `.scatterlayer path.js-line` traces) was not run offline. `tests/test_sw21_stock_preview.py` still requires `--screenshot-dir` to dismiss `#command-palette`. The `TEST_PLOTLY_JS` stub draws SVG Y coordinates inverted for descending price arrays (test stub quirk only). One pre-existing extra `</div>` remains inside `#dashboard` (line 751) outside the overview card.
- **Isolation**: Built solely on `gemini/sw-21-stock-preview` (`06c033b5`); does not include `SW-16`, `SW-18`, `SW-20` or `SW-23` changes. Retest combined actions, storage guards and `Continue` history before release.

### Independent review & preview steps (local only — do not merge/deploy)
1. Compare against base: `git diff 06c033b57b97f93a9b896d3843f5d95613d06cee..HEAD --stat` and confirm only `sethistock.html`, `tests/sw24/test_sw24_stock_overview.py` and `PROGRESS.md` changed.
2. Run offline checks:
   - `node tests/test_sw02_price_status_logic.cjs && node tests/test_sw13_trends_logic.cjs && node tests/test-sethistock-company-drivers.cjs`
   - `python3 tests/sw24/test_sw24_stock_overview.py --mode verify` (expect `60/60`)
   - `python3 tests/test_sw21_stock_preview.py --screenshot-dir /tmp/sw21_shots` (expect `16/16`)
   - `python3 tests/test_sw02_quote_recovery.py` (expect `14/14`)
   - `python3 tests/test_sw13_trends.py` (expect `2 / 2 viewports`)
3. Manual preview with real styling: serve locally (`python3 -m http.server 8000`) and open `http://127.0.0.1:8000/sethistock.html?ticker=MSFT#price-chart` at `320`, `390`, `1440` and `1920 px`. Verify grouped ticker/price/change/quote time above the chart, `LOADING` / `CACHED DATA` / `LOAD FAILED` hierarchy, `Retry`, `1Y` focus below the header, `Tab` focus rings, negative change, and long-ticker wrapping.
