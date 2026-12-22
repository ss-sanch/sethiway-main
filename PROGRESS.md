# Progress
15 December 2026. The pilot replaces retired Research Labs links with Price Chart. Commit 6764153 handles the first chart render. PILOT.md records simulated checks. Browser evidence and a remote Antigravity push remain outstanding.
For each run record the task ID, tested revision, commands, fixture source, actual results, limitations and review steps on the task branch.

## SW-01 • Browser verification • 15 December 2026
- **Task ID**: SW-01
- **Branch**: `gemini/sw-01-chart`
- **Tested base revision**: `0b954555d9a7537dec617a574fc9d7a68a4d45d0` (`overnight/sethiway-pilot`, containing commits `1dd67f9` and `6764153`; no app files edited)
- **Environment**: Python 3.12.16, Playwright Chromium `159.0.8154.6` (headless)
- **Commands**:
  - `python3 tests/test_sw01_price_chart.py`
  - With artefact capture: `python3 tests/test_sw01_price_chart.py --screenshot-dir <artefact-dir> --json-out <json-path>`
- **Fixture source (synthetic mock data)**: `tests/fixtures/sw01-msft-fixtures.json` — synthetic MSFT quote, stock analysis, multi-period OHLCV chart series (`1y|1d`, `5y|1wk`, etc.), peers, macro pillar rates, research/SEC stubs and telemetry stubs. All requests to `sethistock-api.onrender.com`, `sethimacro.onrender.com`, `gqqftksplktxfrilltsx.supabase.co` and `api.web3forms.com` are fulfilled locally via Playwright `context.route` (13 mocked backend requests per scenario; 0 leaked production data requests; 0 blocked external requests; 0 console/page errors).

### Actual results
All four scenarios were run against a local HTTP server serving the repository root:

| Scenario | Viewport | Entry point | Fragment & MSFT chart | Header clearance (`1Y.top - header.bottom`) | Focus → `Tab` | Period change (`1Y` → `5Y`) scroll delta | Horizontal overflow (`scrollWidth - innerWidth`) | Script status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `desktop_1440_card` | 1440×900 | Stock card `Price Chart` | Pass (`#price-chart`, Plotly SVG rendered) | `+102 px` (`166 - 64`, not covered) | `1Y` → `5Y` | `0.0 px` (`343 → 343`) | `0 px` (`1440/1440`) | **PASS** |
| `desktop_1440_search` | 1440×900 | Command Palette `Price Chart` | Pass (`#price-chart`, Plotly SVG rendered) | `+102 px` (`166 - 64`, not covered) | `1Y` → `5Y` | `0.0 px` (`343 → 343`) | `0 px` (`1440/1440`) | **PASS** |
| `mobile_390_card` | 390×844 | Stock card `Price Chart` | Pass (`#price-chart`, Plotly SVG rendered) | `+202 px` (`266 - 64`, not covered) | `1Y` → `5Y` | `0.0 px` (`351 → 351`) | **`+107 px`** (`497/390`) | **FAIL (mobile layout overflow)** |
| `mobile_390_search` | 390×844 | Command Palette `Price Chart` | Pass (`#price-chart`, Plotly SVG rendered) | `+202 px` (`266 - 64`, not covered) | `1Y` → `5Y` | `0.0 px` (`351 → 351`) | **`+107 px`** (`497/390`) | **FAIL (mobile layout overflow)** |

### Key findings (recorded without app edits, per SW-01 scope)
1. **SW-01 scroll, focus and period-change behaviours pass at 1440 px and 390 px**:
   - Both homepage entry points preserve `#price-chart` through landing (`#dashboard` hidden initially) and after selecting `MSFT`.
   - After the first Plotly render, `scrollIntoView({ block: 'start' })` respects `html { scroll-padding-top: 8rem; }`: the active `1Y` button sits below the `64 px` sticky header (`+102 px` clearance on desktop, `+202 px` on mobile) and hit-testing its centre resolves to `BUTTON 1Y`.
   - Initial focus lands on `1Y`; pressing `Tab` moves focus to `5Y` with a visible focus outline; activating `5Y` after scrolling up `140 px` updates the chart (`+12.41%` → `+29.26%`) without forcing another scroll (`0.0 px` delta).
2. **Reproduced mobile layout defect at 390 px (causes script exit code `1`)**:
   - `#timeframe-controls` renders `494.59 px` wide inside the `390 px` viewport (`left: -107.31 px`, `right: 387.28 px`), clipping `1D` and `1W` off the left edge, pushing `#period-pct-pill` off the right edge, and causing `+107 px` horizontal page overflow (`scrollWidth = 497 px`).
3. **Additional visual/behavioural notes for future scoped fixes**:
   - At 390 px, the `500 px` chart box extends slightly below the initial `844 px` viewport (`bottom: 869 px`), placing x-axis labels just below the fold.
   - Programmatic `.focus({ preventScroll: true })` on `1Y` does not display a visible `:focus-visible` ring in Chromium until keyboard navigation (`Tab` to `5Y` does show the focus ring).
   - At 1440 px, `Insights & Stats` values in the `P/E` and `EPS` row sit tightly against the right card edge.
   - Selecting MSFT via form submission (`#ticker-input` + `#search-btn`) works; clicking an autocomplete suggestion in `sethistock.html` references an undefined `fetchStockData()` function (not exercised by this script, noted during inspection).

### Limitations
- UI styling and charting scripts (`https://cdn.tailwindcss.com` and `https://cdn.plot.ly/plotly-2.27.0.min.js`) are loaded from their public CDNs during the run; an offline environment without those CDNs would require local copies.
- All market figures, charts and peers are synthetic fixtures (`tests/fixtures/sw01-msft-fixtures.json`); live production APIs, Supabase snapshots, slow/failed quote retries (SW-02) and authenticated member sessions were intentionally not exercised.
- Screenshots were captured as Antigravity artefacts rather than committed as binary files.

### Independent review steps
1. Compare `gemini/sw-01-chart` against `0b954555d9a7537dec617a574fc9d7a68a4d45d0` (`git diff 0b95455..HEAD --stat`) and confirm only `tests/test_sw01_price_chart.py`, `tests/fixtures/sw01-msft-fixtures.json` and `PROGRESS.md` changed.
2. Run `python3 tests/test_sw01_price_chart.py` (optionally with `--screenshot-dir /tmp/sw01-shots --json-out /tmp/sw01.json`).
3. Confirm exit code `1` caused strictly by the two mobile `390 px` horizontal overflow assertions (`no_horizontal_overflow` and `timeframe_controls_within_viewport_width`), while all desktop checks and all SW-01 scroll/focus/header-clearance/period-change/zero-production-request checks pass.

## SW-01B • Mobile timeframe layout & suggestion selection fixes • 15 December 2026
- **Task ID**: SW-01B
- **Branch**: `gemini/sw-01b-mobile` (branched from `bf50256b1e18c833ec1d236519e26844d16be3ad` on `gemini/sw-01-chart`)
- **Implementation commits**:
  - `5dfc8aaa64def64e84ac0ce6e9383995d2086393` — Fix SethiStock mobile timeframe layout and extend `320`/`390`/`1440 px` regression checks
  - `db1476bbd1d0e11d928423c67fd5ecbdaaf87902` — Fix `selectSuggestion` to submit via `#search-form`, clear pending autocomplete debounce on form submit, and add dropdown + manual submission regression tests
- **Financial calculations**: Unchanged (no valuation, DCF, LBO, risk or metric logic edited).
- **Environment**: Python 3.12.16, Playwright Chromium `159.0.8154.6` (headless), Node.js 22
- **Commands**:
  - `python3 tests/test_sw01_price_chart.py` (exit code `0`)
  - With artefact capture: `python3 tests/test_sw01_price_chart.py --screenshot-dir <artefact-dir>/sw01b_after --json-out <json-path>` (exit code `0`)
  - `node tests/test-sethistock-company-drivers.cjs` (exit code `0`)
- **Fixture source (synthetic mock data)**: `tests/fixtures/sw01-msft-fixtures.json` — synthetic MSFT payloads intercepted locally via Playwright `context.route` (0 leaked production requests; 0 blocked external requests; 0 console errors; 0 page errors across all 8 scenarios).

### Actual results — Price Chart journeys (all 6 PASS)
| Scenario | Viewport | Entry | `#timeframe-controls` bounds | `#period-pct-pill` bounds | All 8 periods & pill fit / unmasked | Header clearance (`1Y.top - header.bottom`) | Focus → `Tab` | `1Y` → `5Y` scroll delta | Page overflow (`scrollWidth - innerWidth`) | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `desktop_1440_card` | 1440×900 | Stock card | `73..567.59 px` (`w=494.59`) | `579.59..673.64 px` | Yes / `masking=[]` | `+102 px` | `1Y` → `5Y` | `0.0 px` | `0 px` (`1440/1440`) | **PASS** |
| `desktop_1440_search` | 1440×900 | Command Palette | `73..567.59 px` (`w=494.59`) | `579.59..673.64 px` | Yes / `masking=[]` | `+102 px` | `1Y` → `5Y` | `0.0 px` | `0 px` (`1440/1440`) | **PASS** |
| `mobile_390_card` | 390×844 | Stock card | `33..357 px` (`w=324`) | `147.97..242.02 px` | Yes / `masking=[]` | `+234 px` | `1Y` → `5Y` | `0.0 px` | `0 px` (`390/390`, was `+107 px`) | **PASS** |
| `mobile_390_search` | 390×844 | Command Palette | `33..357 px` (`w=324`) | `147.97..242.02 px` | Yes / `masking=[]` | `+234 px` | `1Y` → `5Y` | `0.0 px` | `0 px` (`390/390`, was `+107 px`) | **PASS** |
| `mobile_320_card` | 320×844 | Stock card | `33..287 px` (`w=254`) | `112.97..207.02 px` | Yes / `masking=[]` | `+240.75 px` | `1Y` → `5Y` | `0.0 px` | `+21 px` (`341/320`, was `+142 px`; see limitations) | **PASS** |
| `mobile_320_search` | 320×844 | Command Palette | `33..287 px` (`w=254`) | `112.97..207.02 px` | Yes / `masking=[]` | `+240.75 px` | `1Y` → `5Y` | `0.0 px` | `+21 px` (`341/320`, was `+142 px`; see limitations) | **PASS** |

- Keyboard DOM order confirmed as `["1D", "1W", "1M", "3M", "YTD", "1Y", "5Y", "MAX"]` in all 6 scenarios; `#type-controls` (`Line` / `Candle`) also fits within viewport bounds at `320`, `390` and `1440 px`.

### Actual results — Autocomplete suggestion selection & manual submission (both PASS)
| Scenario | Viewport | Mode | Input / Display ticker | `#search-form` submits | `analysisSequence` | Mocked requests (`stock`/`quote`/`chart`) | Dropdown hidden after submit | Console / Page errors | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `suggestion_dropdown_click` | 390×844 | Real `<li>` click on mocked `MSFT` | `MSFT` / `MSFT` | `1` | `1` | `1 / 1 / 1` | `True` | `0 / 0` | **PASS** |
| `suggestion_manual_submit` | 390×844 | Fill `MSFT` + click `Analyse` | `MSFT` / `MSFT` | `1` | `1` | `1 / 1 / 1` | `True` | `0 / 0` | **PASS** |

### Limitations & out-of-scope observations
- At `320 px`, all Price Chart card controls (`1D..MAX`, `#period-pct-pill`, `#type-controls`, ticker actions and `Insights & Stats`) fit inside `0..320 px` with zero clipping, reducing page horizontal overflow from `+142 px` to `+21 px`. The remaining `+21 px` (`scrollWidth = 341 px`) comes from two elements outside SW-01B scope: `.site-header__actions` (`+2 px` in shared `sethiway-header.css`) and the Key Financial Metrics `By Segment → Annual` header row (`+21 px` in `sethistock-financial-history.js`). Neither file was modified to keep SW-01B strictly scoped.
- Tailwind CSS (`cdn.tailwindcss.com`) and Plotly (`cdn.plot.ly`) are loaded from their public CDNs; all API/data endpoints remain synthetic local fixtures.
- Before-and-after screenshots were captured as Antigravity artefacts rather than committed as binaries.

### Independent review steps
1. Inspect the isolated commits from `bf50256` on `gemini/sw-01b-mobile`:
   - `git log --stat bf50256..HEAD`
   - Confirm Fix 1 (`5dfc8aa`) edits only responsive layout markup in `sethistock.html` and layout assertions in `tests/test_sw01_price_chart.py`, and Fix 2 (`db1476b`) edits only `selectSuggestion` / autocomplete submit handling in `sethistock.html` and suggestion tests in `tests/test_sw01_price_chart.py`.
2. Run `python3 tests/test_sw01_price_chart.py` and confirm all 8 scenarios exit `0` with `0` console/page errors and `0` production data requests.
3. Run `node tests/test-sethistock-company-drivers.cjs` and confirm it passes.

---

## SW-12 • Combined Local Preview Branch (`gemini/sw-12-preview`)

Submission status: SUBMITTED

- **Base branch / SHA:** `gemini/sw-01b-mobile` at `6d9b52ea2b6156798438d7affc75abfe089cb558`
- **Integrated accepted app and test diffs (applied without merges; only SW-01/SW-01B history plus this SW-12 entry retained in `PROGRESS.md`):**
  - `SW-02` (`gemini/sw-02-recovery` at `68ce3b6de445ebcba7203ff1bc5b4be2c51de482`): `sethistock.html`, `sethistock-financial-history.js`, `sethistock-ui-stability.js`, `tests/fixtures/sw02-recovery-fixtures.json`, `tests/test_sw02_price_status_logic.cjs`, `tests/test_sw02_quote_recovery.py`
  - `SW-04` (`gemini/sw-04-visitor` at `9d47353933946b7e26c6712001d9fc5c5fb44830`): `sethistock.html`, `tests/fixtures/sw04-visitor-fixtures.json`, `tests/test_sw04_visitor_action.py`
  - `SW-05` (`gemini/sw-05-risk` at `b472519a7d0d90299c218867c6217a22bf4cb555`): `sethistock.html`, `sethiquant.html`, `tests/fixtures/sw05-risk-fixtures.json`, `tests/test_sw05_risk_logic.cjs`, `tests/test_sw05_risk_handoff.py`
  - `SW-07` (`gemini/sw-07-continue` at `02236b664439c2e0d5ab82f75e55171698c57675`): `index.html`, `tests/fixtures/sw07-continue-fixtures.json`, `tests/test_sw07_continue_logic.cjs`, `tests/test_sw07_continue.py`
  - `SW-12` integration addition: `tests/test_sw12_preview_integration.py`

### Deliberate Overlap Resolutions (`sethistock.html` & Regression Expectation)

1. **Action row & CSS/placeholder composition (`SW-02` + `SW-04` + `SW-05`):**
   - Kept `SW-02` offline fallback `<style>` rules and `--` initial placeholders alongside `SW-05` `[hidden] { display: none !important; }` so native `hidden` buttons/panels stay hidden even if CDN CSS is delayed or unavailable.
   - Composed the ticker action bar (`flex-wrap`, without `xl:flex-nowrap`) containing `#watchlist-btn` (`☆ Save` / `★ Saved`), `#visitor-watchlist-btn` (`Watchlist & Workspace`), `#owner-portfolio-btn` (`＋ Add to Portfolio`, hidden unless signed-in owner), and `#test-risk-link` (`Test risk`, hidden until a validated ticker is active), plus `#stock-watchlist-status` and `#visitor-watchlist-panel`.
2. **Script helper ordering & lifecycle hooks (`SW-02` + `SW-04` + `SW-05`):**
   - Placed `SW-04` owner/watchlist helpers and `SW-05` `SETHISTOCK_VALID_TICKER_RE` / `setValidatedRiskTicker` immediately before `function formatSnapshotAge` so both `tests/test_sw02_price_status_logic.cjs` and `tests/test_sw05_risk_logic.cjs` Node VM slice extractions remain intact.
   - Updated `resetDisplayedDashboard` to clear `setValidatedRiskTicker('')` and `hydrateCachedSnapshot` to validate the ticker via `isValidStockTicker` before activating `Test risk`, while `renderVisitorWatchlistPanel` ignores the `--` placeholder.
3. **Search submit validation, race protection & retry recovery (`SW-02` + `SW-05`):**
   - Empty or malformed submit queries now invoke `showRecoveryBanner(...)` so `#error-banner` and `#error-message` both become visible without exposing `#retry-analysis-btn` or `#test-risk-link`.
   - `fullDataPromise` combines `SW-05` `data.error` / `resolvedStockTicker` checks and `setValidatedRiskTicker(...)` with `SW-02` `resolveAnalysisMarketState` cached fallback and input-edit supersession guards.
4. **`SW-05` / `SW-04` test alignment (`tests/test_sw05_risk_handoff.py`):**
   - Updated guest action-row assertions where `Add to Portfolio` (`#owner-portfolio-btn`) is now intentionally hidden for non-owners (`SW-04`), checking separation and keyboard `Tab` flow from `#owner-portfolio-btn` when visible and `#visitor-watchlist-btn` for guests.

### Verification Evidence (Local Synthetic Fixtures & Offline Sandbox)

- **Inline `<script>` syntax validation (`index.html`, `sethistock.html`, `sethiquant.html`):** parsed cleanly (`1`, `2`, `1` inline script blocks OK).
- **Existing & integrated Node checks:**
  - `node tests/test-sethistock-company-drivers.cjs` — PASS
  - `node tests/test_sw02_price_status_logic.cjs` — PASS
  - `node tests/test_sw05_risk_logic.cjs` — PASS
  - `node tests/test_sw07_continue_logic.cjs` — PASS
- **Feature Playwright suites (synthetic fixtures, local stubbed CDNs/APIs):**
  - `python3 tests/test_sw02_quote_recovery.py` — PASS (`14` cases)
  - `python3 tests/test_sw04_visitor_action.py` — PASS (`7` scenarios across `390×844` and `1440×900`, including owner toggle & native `[hidden]` CSS fallback)
  - `python3 tests/test_sw05_risk_handoff.py` — PASS (`13` scenarios across `390×844` and `1440×900`, including existing position preservation & invalid queries)
  - `python3 tests/test_sw07_continue.py` — PASS (`11` scenarios across `390×844` and `1440×900`)
- **Combined `SW-12` Playwright suite (`tests/test_sw12_preview_integration.py`):**
  - Covered at both `390×844` (mobile) and `1440×900` (desktop) with local stylesheets (`sethiway-header.css`, `sethiquant-layout.css`), local Tailwind CSS utility styles, local SVG Plotly renderer stub, and synthetic JSON fixtures (`6 / 6` PASS):
    - `combined_guest_journey_mobile_390` & `combined_guest_journey_desktop_1440`: first-visit hidden `Continue` with zero API calls, `MSFT` load + guest `☆ Save` -> `★ Saved` + `Watchlist & Workspace` drawer + `Escape` focus return, delayed `MSFT` -> `AAPL` rapid switch without stale chart/price overwrite, `503` error -> `Retry` recovery on `NVDA`, cached `MSFT` (`$421.10`, `15 Dec 2026, 10:30 UTC` quote timestamp rather than `16:00 UTC` chart timestamp) with zero live analysis price -> `Retry MSFT` live override (`$428.50`), keyboard `Tab` to `Test risk` -> Market Risk Lab run + portfolio import preserving `["NVDA", "AMZN", "VWRP.L"]` (`Existing portfolio kept`), and dated `Continue` (`SethiQuant · Market Risk Lab`, `Visit time only (not price time)`) + keyboard `Clear history` keeping `["MSFT"]` in watchlist.
    - `owner_with_test_risk_mobile_390` & `owner_with_test_risk_desktop_1440`: owner session shows all four action buttons without horizontal overflow, supports `Tab` from `Add to Portfolio` to `Test risk`, and hides `Add to Portfolio` cleanly on sign-out.
    - `invalid_query_banner_mobile_390` & `invalid_query_banner_desktop_1440`: whitespace / malformed queries unhide `#error-banner` and `#error-message` while keeping `#retry-analysis-btn` and `#test-risk-link` hidden and issuing zero network calls.
  - Visual review confirmed across 10 private screenshots (`5` mobile `390×844`, `5` desktop `1440×900`) kept outside the repository in the conversation scratch directory (no binary PNGs committed).

### Limitations & Unavailable Checks

- **External CDN & live network checks unavailable in sandbox:** `cdn.tailwindcss.com`, `cdn.plot.ly`, and `cdn.jsdelivr.net` do not resolve offline (`curl` exit `6`). Consequently `tests/test_sw01_price_chart.py` is **unavailable** here (failed on base with `TimeoutError` waiting for `.scatterlayer path.js-line` because it calls `route.continue_()` on blocked CDN hosts).
- **Synthetic test stubs:** Playwright verification in `SW-02`, `SW-04`, `SW-05`, `SW-07`, and `SW-12` fulfilled external CDN/Supabase/API endpoints locally using synthetic fixtures and a local Tailwind/Plotly stub rather than live third-party production CDNs, accounts, or market feeds; only a manual Live Server session with real network access exercises live CDNs.

### Live Server Visual Walkthrough (Local Review Only — Do Not Merge/Release)

1. Serve the repository locally on `gemini/sw-12-preview` (e.g. VS Code Live Server on `index.html`, or `python3 -m http.server 8000` opening `http://127.0.0.1:8000/index.html`) in a fresh private window at both desktop (`1440 px`) and mobile (`390 px`).
2. Confirm `Continue` is hidden on first load, then click **Research Microsoft** (`sethistock.html?ticker=MSFT`). Verify `--` clears once live data loads, guest actions show `☆ Save`, `Watchlist & Workspace`, and `Test risk` without `+ Add to Portfolio`, and click `Watchlist & Workspace` then press `Escape` to confirm focus returns cleanly.
3. Click `☆ Save` -> `★ Saved`, type `MSFT` and switch rapidly to `AAPL` to confirm `AAPL` price and chart stay authoritative, and test an empty or invalid search (`INVALID!!!`) to confirm the error banner displays cleanly with `Test risk` hidden.
4. On a loaded ticker, use `Tab` to reach `Test risk` and press `Enter` (`sethiquant.html?ticker=<TICKER>#section-var`); confirm `Hypothetical example` prefill sums to `100%`, run Risk Analysis, then import or add custom positions and revisit `Test risk` to verify `Existing portfolio kept`.
5. Navigate back to `index.html` and verify dated `Continue` (`Visit time only (not price time)`) and **Clear history** (confirming `sethiWatchlist` stays intact). If signed in as an owner account, verify `+ Add to Portfolio` appears alongside `Test risk` without clipping on `390 px` or `1440 px`.




## SW-16 • SUBMITTED • 19 December 2026
- **Task ID**: SW-16
- **Status**: **SUBMITTED**
- **Branch**: `gemini/sw-16-import`
- **Tested base revision**: `fabc48d1ad89de1feb22cab1d800215602eea7ea` (`gemini/sw-12-preview`)
- **Reference fixtures adapted from**: `ae3dbaeca2179bb487f2e2449aa24899bf54961e` (`gemini/sw-11-portfolio-audit`, read-only inspection only; nothing merged)
- **Changed files**:
  - `sethiquant.html` (full snapshot validation before mutating positions, blocked state with Retry import and Use starter portfolio actions on first import failure, preserved valid prior positions with warning on failed re-import, disabled position inputs and submit/Optimiser guards while blocked, singular/plural holding grammar, trailing punctuation normalisation; no changes to risk maths)
  - `tests/sw16/fixtures/sw16-portfolio-fixtures.json` (synthetic fixtures adapted from SW-11 plus 3-holding partial-null, single-holding, and cash-bearing cases)
  - `tests/sw16/test_sw16_import_logic.cjs`
  - `tests/sw16/test_sw16_import.py`
  - `PROGRESS.md`

### Summary of fixes (`sethiquant.html`)
1. Added `parseFiniteImportNumber` and `validatePortfolioImportSnapshot` to validate the full response (`payload.snapshot`, non-empty `holdings` array, finite non-negative `cash_weight_pct < 100`, finite positive `portfolio_value` when present, valid distinct ticker symbols via `parseValidatedRiskTicker`, strict finite `0 < weight_pct <= 100` for every holding, and `investedWeight + cashWeight <= 100.5`) before mutating `activePositions`, `sessionStorage`, `#portfolio-value`, `latestRiskData`, `#risk-diagnostics`, or comparison state.
2. On first import failure (`!hasPriorValidRiskBook()`, i.e. no prior `imported`, `custom`, `optimised`, `hypothetical`, or explicitly chosen starter book), set `importSubmissionBlocked = true`, mark `#portfolio-import-banner` as `role="alert"` with red text, display `#portfolio-import-actions` (**Retry import** and **Use starter portfolio**), disable `#positions` inputs (`aria-disabled="true"`), show `Analysis blocked · import failed (starter preview inactive)`, disable `#run-btn`, `#run-baseline-btn`, `#run-comparison-btn`, `#remove-risk-comparison`, `#open-portfolio-optimiser`, and `#workflow-open-optimiser`, and guard `#risk-form` submit and `preparePortfolioOptimiser()` so zero POST requests can be sent even if submit is triggered programmatically.
3. On failed re-import when a valid prior book is active, preserve prior positions, `#portfolio-value`, diagnostics, and enabled controls, and display a red `role="alert"` warning stating `Previous <source> positions kept unchanged.`
4. Retry (`retryRiskPortfolioImport()` and `#risk-import-portfolio` using `failedImportSlug`) retries the failed slug; **Use starter portfolio** (`useStarterPortfolioAfterImportFailure()`) explicitly switches to starter positions and clears the block.
5. Fixed `"1 holdings imported"` to singular `"1 holding imported"` and normalised missing trailing punctuation before appending the recovery sentence. Risk calculation maths and allocation logic remain untouched.

### Verification Evidence (Local Synthetic Fixtures & Offline Sandbox)
- `node tests/sw16/test_sw16_import_logic.cjs` — **26 / 26 PASS** (extracts real validation, import, recovery, starter-selection, and submit-guard code from `sethiquant.html`):
  - Valid `MSFT 60% / AAPL 40%` and reversed `AAPL 40% / MSFT 60%` preserve order, weights, value (`£100,000`), and source fixture.
  - All 19 invalid payload cases on first import reject the full snapshot with `0` risk POSTs, blocked controls, disabled inputs, `role="alert"`, and unchanged `sessionStorage` (`missing_one_weight_omitted`, `missing_one_weight_null`, `missing_both_weights`, `three_holdings_one_null_weight`, `zero_weight`, `negative_weight`, `string_invalid_weight`, `empty_string_weight`, `boolean_weight`, `over_100_single_weight`, `weights_plus_cash_exceed_100`, `duplicate_symbol_case_insensitive`, `invalid_symbol`, `invalid_cash_weight`, `invalid_portfolio_value_zero`, `invalid_portfolio_value_null`, `empty_holdings`, `missing_snapshot`, `null_payload`), plus direct `NaN`/`Infinity` checks.
  - Single holding grammar (`1 holding imported`) and cash exclusion maths (`48% / 32%` with `20%` cash -> `60% / 40%`, `£80,000`).
  - HTTP `500` on first import blocks submission, retries the original slug (`custom-slug`), and submits exact `60/40`.
  - Network loss (`Failed to fetch`) blocks submission until explicit **Use starter portfolio** unlocks intentional starter submission.
  - Failed re-import (HTTP `500`, `AAPL: null`, network loss) preserves `MSFT 60% / AAPL 40%`, `£100,000`, and `#risk-diagnostics`.
- `python3 tests/sw16/test_sw16_import.py` — **20 / 20 PASS** across `390×844` (mobile) and `1440×900` (desktop), `0` unexpected external requests, `0` page errors, `0` portfolio mutations, `0` horizontal overflow (`scrollWidth <= clientWidth` with stub sizing rules):
  - `baseline_msft60_aapl40`, `reversed_aapl40_msft60`, `blocked_missing_one_weight_omitted`, `blocked_missing_one_weight_null`, `blocked_missing_both_weights`, `blocked_three_holdings_one_null_weight`, `http_500_block_then_keyboard_retry` (keyboard `Enter` on **Retry import**), `network_loss_block_then_explicit_starter` (keyboard `Enter` on **Use starter portfolio**), `failed_reimport_preserves_prior_positions` (HTTP `500` then `AAPL: null`), and `source_cache_unchanged_on_invalid_import`.
  - Private `#section-var` screenshots reviewed outside the repository in the conversation scratch directory (no PNGs committed).
- Regression checks (post-final edit):
  - `node tests/test_sw05_risk_logic.cjs` — **PASS**
  - `python3 tests/test_sw05_risk_handoff.py` — **13 / 13 PASS**
  - `python3 tests/test_sw12_preview_integration.py` — **6 / 6 PASS**

### Limitations & Untested Behaviour
- **Offline stubs**: `cdn.tailwindcss.com`, `cdn.plot.ly`, and `cdn.jsdelivr.net` (Supabase) were replaced with local stubs to enforce 100% external traffic interception. Real Tailwind CSS responsive layout (including the unstubbed footer logo sizing at `390 px`), native Plotly `2.27.0` chart rendering, live backend responses, and authenticated member sessions remain **untested** here (tracked separately under `SW-14` / `SW-06`).
- **Not directly exercised in browser**: `weight_pct: Infinity` / `NaN` (not valid JSON over HTTP; covered in Node validator checks), `3+` holdings with `cash_weight_pct` rounding drift, and the `source=sethiportfolio-analytics` entry link.
- **No risk maths changes**: Monte Carlo, historical VaR/ES, attribution, stress testing, derivatives, and optimiser maths are untouched.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Checkout `gemini/sw-16-import` and run:
   - `node tests/sw16/test_sw16_import_logic.cjs` (expect `26 / 26 PASS`)
   - `python3 tests/sw16/test_sw16_import.py` (expect `20 / 20 PASS`)
   - `python3 tests/test_sw05_risk_handoff.py` (expect `13 / 13 PASS`)
   - `python3 tests/test_sw12_preview_integration.py` (expect `6 / 6 PASS`)
2. For manual visual preview with live styling, serve locally (e.g. `python3 -m http.server 8000`) and open `http://127.0.0.1:8000/sethiquant.html?portfolio=fundamental#section-var` at `390 px` and `1440 px` with mocked or throttled responses:
   - Valid `MSFT 60% / AAPL 40%` and reversed `AAPL 40% / MSFT 60%` import and submit exact weights.
   - Missing/null weight, HTTP `500`, or offline network blocks submission, greys out `#positions` inputs, and exposes keyboard-accessible **Retry import** and **Use starter portfolio** actions.
   - Failed manual re-import after a valid import preserves prior `MSFT 60% / AAPL 40%` positions and diagnostics beside a red warning banner.

## SW-16 • SUBMITTED (Revision 1) • 20 December 2026
- **Task ID**: SW-16
- **Status**: **SUBMITTED**
- **Branch**: `gemini/sw-16-import`
- **Tested base revision**: `fabc48d1ad89de1feb22cab1d800215602eea7ea` (`gemini/sw-12-preview`)
- **Prior reviewed SHA**: `6e3aa01c40232dfa1b45782831c18c9a2f4bc919` (`REVIEW.md`, 20 December 2026 revision request)
- **Changed files**:
  - `sethiquant.html` (symmetric total-weight check against `100%` within `±0.5` percentage points before normalising; clear directional error copy for over- and under-100% totals with non-rounding boundary formatting; no changes to risk maths or the existing 2-to-50 asset submit rule)
  - `tests/sw16/fixtures/sw16-portfolio-fixtures.json` (added `valid_msft60_cash40`, `under_100_msft60_zero_cash`, `under_100_msft60_aapl20_zero_cash`, `boundary_99_5_zero_cash`, `boundary_99_49_zero_cash`, `boundary_100_5_zero_cash`, and `boundary_100_51_zero_cash`)
  - `tests/sw16/test_sw16_import_logic.cjs` (expanded from 26 to 39 cases)
  - `tests/sw16/test_sw16_import.py` (expanded from 20 to 36 viewport cases)
  - `PROGRESS.md`

### Summary of Revision (`sethiquant.html`)
1. In `validatePortfolioImportSnapshot`, replaced the upper-bound-only check (`investedWeight + cashWeight > 100.5`) with a symmetric check on `totalWeight = investedWeight + cashWeight`: `!Number.isFinite(totalWeight) || Math.abs(totalWeight - 100) > 0.5`. Checking in percentage points matches the existing `0.005` rounding tolerance used in `updatePositionsWeightSummary` and the `#risk-form` submit handler without binary float division turning `99.5 / 100 - 1` into a false rejection.
2. With zero cash (explicit `0` or omitted), `MSFT 60%` alone (`60.0%`) and `MSFT 60% + AAPL 20%` (`80.0%`) are now rejected before normalising instead of becoming `100%` or `75% / 25%`.
3. Directional error messages report `exceed 100%` or `are below 100%`, append `including cash` only when `cashWeight > 0`, and expand precision up to 6 trimmed decimal places whenever 1-dp rounding would display `99.5` or `100.5` for an out-of-tolerance value (so `99.49%` and `100.51%` are labelled accurately).
4. Valid `MSFT 60%` plus `40%` cash (`totalWeight === 100`) still imports cleanly as `MSFT 100%` with `£60,000` invested value and `1 holding imported · 40.0% cash excluded`. No risk maths or 2-to-50 asset submit constraints were modified.

### Verification Evidence (Local Synthetic Fixtures & Offline Sandbox)
- `node tests/sw16/test_sw16_import_logic.cjs` — **39 / 39 PASS, 0 FAIL**:
  - Valid `MSFT 60 / AAPL 40` and reversed `AAPL 40 / MSFT 60` preserve exact order, weights, `£100,000` value, and source fixture.
  - Zero-cash and omitted-cash `MSFT 60` alone (`60.0%`) and `MSFT 60 + AAPL 20` (`80.0%`), plus `MSFT 60 + cash 30` (`90.0% including cash`), `MSFT 60 + AAPL 41` (`101.0%`), `99.49%` (with and without cash), and `100.51%` (with and without cash) all reject the full snapshot with `0` risk POSTs, blocked controls, disabled inputs, `role="alert"`, and unchanged `sessionStorage`.
  - Valid `MSFT 60 + 40 cash` imports as `MSFT 100%`, `£60,000`, `1 holding imported · 40.0% cash excluded`; submitting it triggers the existing `Market Risk Lab supports between 2 and 50 assets. Current portfolio: 1.` message with `0` risk POSTs.
  - Inclusive rounding boundaries pass and normalise to `100%`: `59.5 / 40` (`99.5%`), `60.5 / 40` (`100.5%`), `60 + 39.5 cash` (`99.5%`), `60 + 40.5 cash` (`100.5%`), `33.3 + 33.3 + 32.9` (`99.5%`), and `33.4 + 33.4 + 33.7` (`100.5%`).
  - Failure then retry succeeds for both HTTP `500` and under-100% zero-cash (`MSFT 60`) initial failures; network loss blocks until explicit **Use starter portfolio** unlocks starter submission.
  - Failed re-imports (HTTP `500`, `AAPL: null`, `MSFT 60` zero cash, `MSFT 60 + AAPL 20` zero cash, network loss) preserve prior `MSFT 60 / AAPL 40`, `£100,000`, `#risk-diagnostics`, and `1` prior risk POST.
  - All 19 prior invalid-payload cases and `NaN`/`Infinity` checks continue to pass.
- `python3 tests/sw16/test_sw16_import.py` — **36 / 36 PASS, 0 FAIL** across `390×844` (mobile) and `1440×900` (desktop), `0` unexpected external requests, `0` page errors, `0` portfolio mutations, `0` horizontal overflow (stub CSS):
  - `baseline_msft60_aapl40`, `reversed_aapl40_msft60`, all 4 missing/null weight blocks, `blocked_under_100_msft60_zero_cash`, `blocked_under_100_msft60_aapl20_zero_cash`, `blocked_boundary_99_49_zero_cash`, `blocked_boundary_100_51_zero_cash`, `valid_msft60_cash40` (import succeeds; 1-asset submit guard verified), `valid_boundary_99_5_zero_cash`, `valid_boundary_100_5_zero_cash`, `http_500_block_then_keyboard_retry`, `under_100_block_then_keyboard_retry`, `network_loss_block_then_explicit_starter`, `failed_reimport_preserves_prior_positions` (HTTP `500`, `AAPL: null`, `MSFT 60` zero cash, `MSFT 60 + AAPL 20` zero cash), and `source_cache_unchanged_on_invalid_import`.
  - Reviewed private `sw16_mobile_390_02b_blocked_under_100.png` and `sw16_desktop_1440_02b_blocked_under_100.png` screenshots outside the repository (no PNGs committed).
- Regression suites:
  - `node tests/test_sw05_risk_logic.cjs` — **PASS**
  - `python3 tests/test_sw05_risk_handoff.py` — **13 / 13 PASS**
  - `python3 tests/test_sw12_preview_integration.py` — **6 / 6 PASS**

### Limitations & Untested Behaviour
- **Offline stubs**: `cdn.tailwindcss.com`, `cdn.plot.ly`, and `cdn.jsdelivr.net` (Supabase) remain stubbed locally to block all external traffic. Real Tailwind CSS layout, native Plotly `2.27.0` rendering, live API payloads, and authenticated sessions are **unverified** here (tracked under `SW-14` / `SW-06`).
- **Single-holding Risk Lab submission**: `MSFT 60% + 40% cash` imports cleanly as a single holding, but Market Risk Lab itself requires 2–50 assets to run risk calculations (unchanged by design).
- **Cash-bearing boundary variants in browser**: `60 + 39.49`, `60 + 39.5`, `60 + 40.5`, `60 + 40.51`, and 3-holding `99.5` / `100.5` sums were exercised in Node logic tests rather than Playwright.
- **No risk maths changes**: Monte Carlo, historical VaR/ES, attribution, stress testing, derivatives, and optimiser maths are untouched.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Checkout `gemini/sw-16-import` and run:
   - `node tests/sw16/test_sw16_import_logic.cjs` (expect `39 / 39 PASS`)
   - `python3 tests/sw16/test_sw16_import.py` (expect `36 / 36 PASS`)
   - `node tests/test_sw05_risk_logic.cjs` (expect `PASS`)
   - `python3 tests/test_sw05_risk_handoff.py` (expect `13 / 13 PASS`)
   - `python3 tests/test_sw12_preview_integration.py` (expect `6 / 6 PASS`)
2. For manual preview at `390 px` and `1440 px` with mocked responses on `sethiquant.html?portfolio=fundamental#section-var`:
   - Confirm `MSFT 60` (0 cash) and `MSFT 60 + AAPL 20` (0 cash) are blocked on first import and do not overwrite prior `MSFT 60 / AAPL 40` positions on re-import.
   - Confirm `60/40`, reversed `40/60`, `MSFT 60 + 40 cash`, `99.5%`, and `100.5%` import cleanly while `99.49%` and `100.51%` are rejected with exact percentages.
   - Confirm keyboard `Enter` on **Retry import** recovers to `60/40` and **Use starter portfolio** explicitly unlocks starter positions.


## SW-27 • SUBMITTED • 22 December 2026
- **Task ID**: SW-27
- **Status**: **SUBMITTED**
- **Branch**: `gemini/sw-27-risk-capital`
- **Tested base revision**: `46689f30cbf2aac4eb4b9dfde17435bba70a3548` (`gemini/sw-16-import`)
- **SW-26 fixture source**: `6d5f0c4fe1e4990db29ce3c6e952babab5049938` (`tests/sw26/fixtures/sw26-roundtrip-fixtures.json`, copied verbatim to `tests/sw27/fixtures/sw26-roundtrip-fixtures.json`)
- **Changed files**:
  - `sethiquant.html`
  - `tests/sw27/fixtures/sw26-roundtrip-fixtures.json`
  - `tests/sw27/test_sw27_capital_logic.cjs`
  - `tests/sw27/test_sw27_capital.py`
  - `PROGRESS.md`

### Summary of Changes (`sethiquant.html` only; `sethiportfolio.html` untouched)
1. **D2 — Invested capital persistence (`sethiway_risk_lab_positions_v1`)**: `saveRiskPositions` and `readSavedRiskRecord` / `readSavedRiskPositions` now persist and restore `portfolioValue` (rounded GBP invested capital on import, exact positive value on manual edit/confirmation) alongside optional `totalPortfolioValue`, `cashWeightPct`, and `cashExcludedValue` metadata. Reopening `sethiquant.html#section-var` without `?portfolio=` restores `£80,000` and `MSFT 75% / AAPL 25%` on screen and in `POST /api/quant/risk/portfolio`.
2. **D5 — Clear labelling & excluded-cash distinction**: Linked the form labels via `for`, renamed `Value (£)` to `Invested capital (£)` with `placeholder="£ amount"` and `items-end` grid alignment, and added `#portfolio-capital-note` (`aria-describedby`) showing total value, excluded cash GBP and percentage, and invested capital separately (clearing stale cash metadata after zero-cash re-import, custom weight edits, manual value edits, or Markowitz replacement while preserving invested capital). Preserved exact `#portfolio-import-banner` copy expected by SW-16.
3. **Legacy / corrupt record guard**: Records missing `portfolioValue`, holding invalid `portfolioValue` (`null`, `0`, negative, empty, non-numeric, boolean, array, object), or unreadable/corrupt JSON blank `#portfolio-value` (never defaulting to `£100,000`), set `role="alert"` in `#portfolio-capital-banner`, block form submission (`0` risk POSTs) and Optimiser launch, and require explicit **Confirm invested capital** (valid positions only) or **Re-import SethiPortfolio** (plus **Use starter portfolio** for unreadable records). Duplicate recovery button rows are suppressed when `#portfolio-import-actions` is already visible. Imports omitting `portfolio_value` follow the same confirmation gate.
4. **Blocked storage & failed re-import**: Storage exceptions set `sessionStorageUnavailable = true` and append a tab-only warning to `#portfolio-capital-note` while keeping in-tab import and submission functional. Failed re-imports preserve prior valid `£80,000` books, cash notes, and `sessionStorage`; failed re-imports over legacy records stay blocked.
5. **Unchanged**: Risk maths, API payload fields (`confidence`, `horizon_days`, `lookback`, `simulations: 10000`, `seed: 42`), 2–50 asset submit rule, and `sethiportfolio.html` remain unchanged.

### Verification Evidence (Local Synthetic Fixtures & Offline Sandbox)
- Inline `<script>` syntax check on `sethiquant.html` — **PASS** (`1` inline script checked before final HTML-only `placeholder` tweak).
- `node tests/sw27/test_sw27_capital_logic.cjs` — **27 / 27 PASS, 0 FAIL** (re-run after final `placeholder` edit):
  - `60/20 + 20% cash` import and reopen without query params restores `£80,000` and `75/25` on screen and in intercepted request payload; `60/40` zero cash restores `£100,000`; reversed `40/60` preserves order and `£100,000`; `100.5%` boundary restores `£100,500` vs `£100,000` total.
  - Legacy missing capital and `10` corrupt `portfolioValue` variants blank `#portfolio-value`, block submit and Optimiser, resist `?ticker=NVDA` overwrite, reject invalid/unconfirmed submits, and unlock cleanly after explicit confirmation or valid re-import.
  - `4` corrupt JSON/structure records hide Confirm, recover cleanly via re-import, avoid duplicate recovery button rows after failed re-import, and unlock via explicit starter choice.
  - Failed re-imports (`500`, `under-100`, `null`, network abort) keep valid `£80,000` book unchanged and keep legacy records blocked.
  - Snapshot omitting `portfolio_value` requires confirmation.
  - Blocked `sessionStorage` (`SecurityError`) runs cleanly in-tab with warning and falls back safely to starter on reopen.
  - Custom weight edits, manual capital edits, Markowitz replacement, and zero-cash re-import preserve capital and drop stale cash breakdowns.
- `python3 tests/sw27/test_sw27_capital.py --screenshot-dir /tmp/sw27_shots` — **16 / 16 PASS, 0 FAIL** across `390×844` (mobile) and `1440×900` (desktop), `0` unexpected external requests (including mocked `/api/quant/risk-free-rate`), `0` portfolio mutations, `0` page errors, `0` horizontal overflow under stub CSS (re-run after final `placeholder` and stub specificity edits). Keyboard `Enter` verified on **Confirm invested capital**, **Re-import SethiPortfolio**, and **Use starter portfolio**. Visually inspected private card screenshots in `/tmp/sw27_shots` (not committed).
- Regressions:
  - `node tests/sw16/test_sw16_import_logic.cjs` — **39 / 39 PASS, 0 FAIL** (re-run after final `placeholder` edit)
  - `node tests/test_sw05_risk_logic.cjs` — **PASS** (re-run after final `placeholder` edit)
  - `python3 tests/sw16/test_sw16_import.py` — **exit code 0** (piped to `tail -n 15`, full header count not printed; executed prior to HTML-only `placeholder="£ amount"` edit)
  - `python3 tests/test_sw05_risk_handoff.py` — **exit code 0** (piped to `tail -n 10`, full header count not printed; executed prior to HTML-only `placeholder="£ amount"` edit)
  - `python3 tests/test_sw12_preview_integration.py` — **6 / 6 PASS** (executed prior to HTML-only `placeholder="£ amount"` edit)

### Limitations & Untested Behaviour
- **Offline substitutes**: `cdn.tailwindcss.com`, `cdn.plot.ly`, `cdn.jsdelivr.net` (Supabase), Google Fonts, and backend endpoints were stubbed locally with synthetic fixtures. Genuine Tailwind CDN styling, webfonts, native Plotly rendering, live API responses, and authenticated sessions remain **unverified** (`SW-14` / `SW-06`).
- **SethiPortfolio side**: `D5` notes on `sethiportfolio.html` hero/holdings cards are outside `SW-27`'s SethiQuant-only scope and untouched.
- **Separate-branch fixes not on this base (`46689f30`)**: `SW-17`, `SW-18`, `SW-20`/`SW-21`/`SW-24`, `SW-23`, and `SW-25` are on separate branches and not combined here.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Checkout `gemini/sw-27-risk-capital` and run:
   - `node tests/sw27/test_sw27_capital_logic.cjs` (expect `27 / 27 PASS`)
   - `python3 tests/sw27/test_sw27_capital.py` (expect `16 / 16 PASS`)
   - `node tests/sw16/test_sw16_import_logic.cjs` (expect `39 / 39 PASS`)
   - `node tests/test_sw05_risk_logic.cjs` (expect `PASS`)
2. Manual check at `390 px` and `1440 px` with local fixtures on `sethiquant.html?portfolio=fundamental#section-var`:
   - Import `£100,000` (`MSFT 60%`, `AAPL 20%`, `20%` cash), reopen `sethiquant.html#section-var` without query params, and confirm `Invested capital (£)` shows `80000`, cash exclusion note distinguishes `£20,000` / `20.0%` of `£100,000`, and submitting sends `80000` with `75/25`.
   - Seed `sessionStorage['sethiway_risk_lab_positions_v1']` without `portfolioValue`, reload, verify `#portfolio-value` is blank and blocked, then confirm via keyboard `Enter` on **Confirm invested capital** or **Re-import SethiPortfolio**.
