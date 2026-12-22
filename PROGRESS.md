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



## SW-17 • SUBMITTED • 19 December 2026
- **Task ID**: SW-17
- **Status**: **SUBMITTED**
- **Branch**: `gemini/sw-17-largest`
- **Tested base revision**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Changed files**:
  - `sethiportfolio.html` (`isFinitePercent`, `getLargestPositionSummary`, guarded `renderHoldings` without reordering `snapshot.holdings`, and `Unavailable` fallback for `#largest-position` when initial core load fails without saved cache)
  - `tests/sw17/fixtures/sw17-largest-fixtures.json`
  - `tests/sw17/test_sw17_largest_logic.cjs`
  - `tests/sw17/test_sw17_largest.py`
  - `PROGRESS.md`

### Summary of fixes (`sethiportfolio.html`)
1. Added `isFinitePercent(value, allowZero = true)` requiring `typeof value === 'number' && Number.isFinite(value)` within `[0, 100]` (or `(0, 100]` when `allowZero` is `false`), rejecting `null`, `undefined`, strings, booleans, objects, arrays, `NaN`, `Infinity`, `-Infinity`, negatives, and values above `100`.
2. Added `getLargestPositionSummary(snapshot)` to scan `snapshot.holdings` without mutating or reordering the input array:
   - Selects the maximum finite positive `weight_pct` regardless of input ordering (`[AAPL 40%, MSFT 60%]` and `[MSFT 60%, AAPL 40%]` both yield `MSFT · 60.00%`).
   - Reports exact ties in original input order without fabricating a single winner (e.g. `AAPL, MSFT · 50.00%` and `AAPL, MSFT, NVDA · 30.00%`).
   - Returns `Unavailable` (with no fabricated percentage) if any holding has a missing/blank symbol or missing/invalid `weight_pct` (avoiding a false largest-position claim when another holding's weight is unknown), or if all holdings are `0%` without a valid positive `cash_weight_pct`.
   - Returns `Cash` (no fabricated percentage) when `holdings` is empty (or all `0%`) and `cash_weight_pct` is a valid positive number `<= 100`; returns `—` when `holdings` is missing, non-array, or empty without positive cash.
3. Updated `renderHoldings(snapshot)` to use `getLargestPositionSummary(snapshot)` for `#largest-position`, guard chart slices to positive finite weights (showing `Allocation data unavailable.` when none exist), and guard row `weight_pct`, `quantity`, and `symbol` formatting against crashes or `NaN%` when invoked directly with malformed fixtures. Valid holdings rows and pie slices retain their exact original order.
4. Set `#largest-position` to `Unavailable` in `loadPortfolio()`'s `catch` branch when no saved cache exists, preventing it from remaining stuck on `Loading…` after a rejected payload or HTTP `500` error. `hasPortfolioData()` remains unchanged.

### Verification Evidence (Local Synthetic Fixtures & Offline Sandbox)
- `node tests/sw17/test_sw17_largest_logic.cjs` — **35 / 35 PASS** (plus inline script syntax check: 1 script block valid; extracts real `isFinitePercent`, `getLargestPositionSummary`, `renderHoldings`, and `hasPortfolioData` from `sethiportfolio.html`):
  - `aapl40_msft60` and `msft60_aapl40` both show `MSFT · 60.00%` with original table and chart order preserved and deep-frozen input JSON unchanged.
  - Ties: `tie_aapl50_msft50` (`AAPL, MSFT · 50.00%`), `tie_msft50_aapl50` (`MSFT, AAPL · 50.00%`), `three_way_tie` (`AAPL, MSFT, NVDA · 30.00%`), `tie_below_leader` (`MSFT · 50.00%`), `tie_above_smaller` (`AAPL, MSFT · 40.00%`).
  - Precision & zero weight: `decimal_precision` (`MSFT · 33.34%`), `zero_alongside_positive` (`MSFT · 60.00%`, `AAPL` kept first in table and omitted from pie slices).
  - Missing, empty & invalid cases (zero fabricated `%`, zero `NaN`/`Infinity`): `missing_one_weight_omitted`, `missing_one_weight_null`, `all_missing_weights`, `empty_with_cash` (`Cash`), `empty_no_cash` (`—`), `all_zero_with_cash` (`Cash`), `all_zero_no_cash` (`Unavailable`), `negative_weight_only`, `negative_weight_mixed`, `over_100_weight`, `string_numeric_weight`, `string_invalid_weight`, `boolean_weight`, `missing_symbol`, plus direct JS-only cases for `NaN`, `Infinity`, `-Infinity`, `undefined`, `{}`, `[]`, `null` holding, `null`/`undefined` snapshot, missing `holdings`, and `holdings: null`.
- `python3 tests/sw17/test_sw17_largest.py` — **26 / 26 PASS** across `390×844` (mobile) and `1440×900` (desktop), `0` unexpected external requests, `0` page errors, `0` unexpected console errors, `0` document/card horizontal overflow (under offline CSS stub):
  - Verified `loadPortfolio()` end-to-end for `aapl40_msft60`, `msft60_aapl40`, `tie_aapl50_msft50`, `three_way_tie`, `empty_with_cash`, `empty_no_cash`, `missing_one_weight_omitted`, `missing_one_weight_null`, `negative_weight_mixed`, `over_100_weight`, `all_zero_no_cash`, and `http_500_error`, plus `direct_render_frozen_inputs` (9 frozen snapshots passed directly to `window.renderHoldings`).
  - Confirmed keyboard focus reaches the first holding link (`sethistock.html?ticker=<first>&source=portfolio`) in input order at both widths.
  - Private `#holdings` screenshots inspected outside the repository (no PNGs committed).

### Limitations & Untested Behaviour
- **Offline stubs**: `cdn.tailwindcss.com`, `cdn.plot.ly`, and `cdn.jsdelivr.net` (Supabase) were replaced with local stubs to guarantee zero external traffic. Real Tailwind CSS responsive layout, native Plotly `2.35.2` pie chart rendering, live backend data, and authenticated sessions remain **untested** here.
- **Out-of-scope observations**: On initial core load failure without saved cache, `#holdings-count` still remains on `Loading…` (left untouched to keep SW-17 scoped to `#largest-position`). `getLargestPositionSummary` validates individual holding weights within `[0, 100]` rather than cross-holding total sums above `100.5%`.
- **No maths or queue-management changes**: Portfolio risk/valuation calculations, `hasPortfolioData()`, `main`, and management files (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`) are untouched.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Checkout `gemini/sw-17-largest` and run:
   - `node tests/sw17/test_sw17_largest_logic.cjs` (expect `35 / 35 PASS`)
   - `python3 tests/sw17/test_sw17_largest.py` (expect `26 / 26 PASS`)
2. For manual visual preview with live styling, serve locally (e.g. `python3 -m http.server 8000`) and open `http://127.0.0.1:8000/sethiportfolio.html#holdings` at `390 px` and `1440 px` with mocked API responses:
   - `AAPL 40%` before `MSFT 60%` and the reverse both show **`MSFT · 60.00%`** in `#largest-position` while preserving table and chart order.
   - Tied leaders show all tied symbols with their shared percentage (e.g. **`AAPL, MSFT · 50.00%`**).
   - Empty holdings show **`Cash`** (with positive cash) or **`—`** (without cash); missing/invalid weights and HTTP `500` show **`Unavailable`** with no fabricated percentage.



## SW-28 • SUBMITTED • 22 December 2026
- **Task ID**: SW-28
- **Status**: **SUBMITTED**
- **Branch**: `gemini/sw-28-portfolio-totals`
- **Tested base revision**: `faf0d34cb06c33873d8dad21af3283df2f5c6daa` (`gemini/sw-17-largest`)
- **SW-16 parity reference**: `46689f30cbf2aac4eb4b9dfde17435bba70a3548` (`gemini/sw-16-import`, `validatePortfolioImportSnapshot` in `sethiquant.html`)
- **Changed files**:
  - `sethiportfolio.html`
  - `tests/sw28/fixtures/sw28-portfolio-totals-fixtures.json`
  - `tests/sw28/test_sw28_portfolio_totals_logic.cjs`
  - `tests/sw28/test_sw28_portfolio_totals.py`
  - `PROGRESS.md`

### Summary of Changes (`sethiportfolio.html` only; no backend or management edits)
1. **SW-16-aligned allocation validation (`validateRiskLabSnapshot`)**: Checks snapshot shape, non-empty holdings, cash weight (`0 <= cash < 100`), optional `portfolio_value > 0`, `RISK_LAB_TICKER_RE` ticker syntax, case-insensitive duplicate symbols, positive finite numeric holding weights (`0 < weight_pct <= 100`), and total weight including cash (`Math.abs(totalWeight - 100) <= 0.5`). Boundary misses (`99.49%` / `100.51%`) report exact decimal labels rather than rounding to `99.5%` / `100.5%`, and non-zero cash adds `including cash`. Numeric strings and booleans are rejected strictly to stay aligned with `SW-17`'s `isFinitePercent` and `hasPortfolioData`.
2. **Both Risk Lab handoffs gated (`updateRiskLabHandoffState`, `guardDisabledRiskHandoff`)**: Both `#risk-lab-handoff` (`Open full Market Risk Lab →`) and `#analytics-risk-lab-handoff` (`Open SethiQuant →`) start in a safe pending disabled state (`data-href` only, no `href`, `role="link"`, `aria-disabled="true"`, `tabindex="-1"`, `aria-describedby`, `.risk-handoff-disabled` muted styling with `#4b5563` text at `opacity: .85`, and click guard). Valid snapshots restore native `<a href="...">` navigation, keyboard focusability, and original `title`. Invalid snapshots and failed loads disable both handoffs and show `role="alert"` banners (`#risk-handoff-note`, `#analytics-risk-handoff-note`, and `#allocation-validation-note` inside `#holdings`).
3. **Preserved `SW-17` and existing contracts**: `hasPortfolioData()` is unchanged so `60/20` zero-cash and boundary-invalid snapshots still display their holdings table, original row order, and `#largest-position` while explaining why Risk Lab handoffs are disabled. Missing/non-finite weights (rejected by `hasPortfolioData()`) attach `allocationCheck` in `loadPortfolio()` so the `catch` branch still displays the exact `SW-16` reason at both handoffs and in `#holdings`. Guarded invocation inside `renderHoldings()` keeps `SW-17`'s standalone VM extraction green.

### Verification Evidence (Local Synthetic Fixtures & Offline Sandbox)
- Inline `<script>` syntax check on `sethiportfolio.html` — **PASS** (`1` inline script block).
- `node tests/sw28/test_sw28_portfolio_totals_logic.cjs` — **44 / 44 PASS, 0 FAIL** (re-run after final `.risk-handoff-disabled` contrast edit):
  - All `30` JSON fixture cases matched `validatePortfolioImportSnapshot` from `46689f30cbf2aac4eb4b9dfde17435bba70a3548:sethiquant.html` on both `valid` and exact `reason`, including `60/20` zero cash (`80.0%` rejected), `60/20 + 20%` cash (accepted), reversed `AAPL 40 / MSFT 60` (accepted, `MSFT · 60.00%`, order `['AAPL', 'MSFT']`), missing weight `null`/omitted (rejected), `99.5%` / `100.5%` boundaries (accepted) vs `99.49%` / `100.51%` (rejected with exact labels, with and without cash), omitted/`null` cash, over-`100%`, three-holding boundaries, `zero_alongside_positive_with_cash` (Risk Lab rejected while `#largest-position` stays `MSFT · 60.00%` and order stays `['AAPL', 'MSFT']`), `empty_with_cash` (`Cash`, Risk Lab rejected), duplicate/invalid symbols, invalid cash, and invalid `portfolio_value`.
  - `12` JS-only edge cases (`null`/array snapshot, missing holdings, `NaN`/`Infinity`/string/boolean weights, `null` row, `NaN` cash, negative/string `portfolio_value`, valid omitted `portfolio_value`), plus pending-state and invalid-to-valid recovery checks.
  - Deep-frozen input snapshots remained unmutated.
- `python3 tests/sw28/test_sw28_portfolio_totals.py --screenshot-dir /tmp/sw28_shots` — **32 / 32 PASS, 0 FAIL** across `390×844` (mobile) and `1440×900` (desktop), `0` unexpected external requests, `0` non-`GET` portfolio requests, `0` page errors, `0` unexpected console errors, `<= 1 px` horizontal overflow under stub CSS (re-run after final contrast edit):
  - Verified `msft60_aapl20_zero_cash`, `msft60_aapl20_cash20`, `reversed_aapl40_msft60`, `missing_weight_null`, `missing_weight_omitted`, `boundary_99_5_zero_cash`, `boundary_99_49_zero_cash`, `boundary_100_5_zero_cash`, `boundary_100_51_zero_cash`, `boundary_99_49_with_cash`, `boundary_100_51_with_cash`, `zero_alongside_positive_with_cash`, `empty_with_cash`, `http_500_no_cache`, `stale_valid_cache_overridden_by_invalid_live`, and `invalid_cache_survives_http_500`.
  - Verified Playwright `is_disabled()` / `click(force=True)` non-navigation on disabled handoffs, `is_enabled()` + focus on valid handoffs, and keyboard focus order on the first holding link (`a[title^="Analyse "]`).
  - Visually inspected private screenshots in `/tmp/sw28_shots` (not committed) for mobile and desktop invalid/valid `#holdings`, `#risk`, and `#analytics` views (smooth-scroll in desktop analytics shot captured the disabled button mid-scroll while mobile/desktop risk and mobile holdings showed the amber banners cleanly).
- Regressions (re-run after final contrast edit):
  - `node tests/sw17/test_sw17_largest_logic.cjs` — **35 / 35 PASS**
  - `python3 tests/sw17/test_sw17_largest.py` — **26 / 26 PASS**

### Limitations & Untested Behaviour
- **Offline substitutes**: `cdn.tailwindcss.com`, `cdn.plot.ly`, and `cdn.jsdelivr.net` (Supabase) were stubbed locally. Real Tailwind CDN styling, webfonts, native Plotly `2.35.2` rendering, live API responses, and authenticated sessions remain **unverified** (`SW-14` / `SW-06`).
- **Saved-cache fallback on failed live refresh**: When a valid cached snapshot exists in `localStorage` and a background refresh returns a malformed payload rejected by `hasPortfolioData()` (such as `null` weight), `loadPortfolio()` retains the displayed saved valid snapshot as designed, leaving handoffs matching the displayed saved book. (`SW-16` on SethiQuant re-fetches and validates live data independently on arrival.) An invalid cached `60/20` snapshot disables handoffs immediately, and a live `60/20` snapshot overrides a stale valid cache immediately.
- **Uncombined branches**: `SW-27` (invested-capital persistence on SethiQuant) and other separate review branches are not merged onto this base (`faf0d34cb06c33873d8dad21af3283df2f5c6daa`).
- **Unchanged out-of-scope items**: What-If rebalance simulator target validation, backend API, and `sethiportfolio.html` D5 NAV/invested-capital labels were not modified.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Checkout `gemini/sw-28-portfolio-totals` and run:
   - `node tests/sw28/test_sw28_portfolio_totals_logic.cjs` (expect `44 / 44 PASS`)
   - `python3 tests/sw28/test_sw28_portfolio_totals.py` (expect `32 / 32 PASS`)
   - `node tests/sw17/test_sw17_largest_logic.cjs` (expect `35 / 35 PASS`)
   - `python3 tests/sw17/test_sw17_largest.py` (expect `26 / 26 PASS`)
2. Manual preview at `390 px` and `1440 px` with local fixtures on `sethiportfolio.html`:
   - Serve `MSFT 60%`, `AAPL 20%`, `cash_weight_pct: 0` → confirm `#holdings`, `#risk`, and `#analytics` show `80.0%` warning banner and both Risk Lab handoffs are disabled and non-navigable.
   - Serve `MSFT 60%`, `AAPL 20%`, `cash_weight_pct: 20` or reversed `AAPL 40%`, `MSFT 60%` → confirm banners hide, `#largest-position` displays `MSFT · 60.00%` with original row order intact, and both Risk Lab links are enabled and focusable.
