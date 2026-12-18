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

## SW-13 • SethiStock Cash Translation (Revenue vs FCF & FCF Margin) • 17 December 2026

- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-13`
- **Output branch**: `gemini/sw-13-trends`
- **Tested base SHA**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Synthetic fixture source**: `tests/fixtures/sw13-trends-fixtures.json` (synthetic `MSFT` Annual/Quarterly/TTM, `NEGF` negative cash flow with `200` revenue / `-10` FCF -> `-5%`, `SPRS` sparse/missing/non-positive revenue & single-period quarterly, and `ZERO` all-zero revenue histories; no live production data touched)

### What changed
- Extended `Key Financial Metrics` in `sethistock.html` and `sethistock-financial-history.js` with a compact **Cash Translation** panel (`#financial-fcf-translation`) answering whether revenue growth translates into free cash flow without duplicating existing metric cards or triggering extra API requests:
  - Reuses the existing SEC/legacy financial history views (`displayedView`), period controls (`Annual`, `Quarterly`, `TTM`), window controls (`1Y`, `3Y`, `5Y`, `10Y`, `MAX`), Plotly rendering helpers, and expand modal (`toggleExpandedChart`).
  - Plots **Revenue vs Free Cash Flow** (`#fcf-trans-rev-fcf`, USD / currency units) and **FCF Margin** (`#fcf-trans-margin`, `100 × FCF / revenue` in `%`) separately across aligned reporting periods, with a keyboard-accessible period readout and values table (`#fcf-translation-table`) showing period labels, exact fiscal dates (`YYYY-MM-DD` when supplied), units, and margin status.
  - Fixed `finiteNumber` in `sethistock-financial-history.js` and `cachedFinancialSeries` in `sethistock.html` so missing/blank values (`null`, `undefined`, `''`, `'N/A'`, booleans) remain `null` (`Missing`) instead of coercing to `0`, negative FCF is preserved (`-$10`), and FCF margin is marked `Unavailable` for missing or non-positive revenue (`<= 0`), missing FCF, or mismatched currency units.
  - Kept all existing valuation logic (`calculateDCF`, `calculateLBO`, `sethistock-valuation-v2.js`) untouched and included zero paid features, copied assets, or trading recommendations.
- Added synthetic fixtures (`tests/fixtures/sw13-trends-fixtures.json`), Node VM logic checks (`tests/test_sw13_trends_logic.cjs`), and Playwright browser checks (`tests/test_sw13_trends.py`).

### Verification evidence
1. **Syntax & Node checks**:
   - `node --check sethistock-financial-history.js` and VM parse of all `2` inline `<script>` blocks in `sethistock.html` — passed.
   - `node tests/test_sw13_trends_logic.cjs` — `SW-13 Node Cash Translation logic checks passed.` (verifies `200` revenue / `-10` FCF -> `-5%`, `200` revenue / `0` FCF -> `0%`, non-positive revenue & missing value distinction, Annual vs Quarterly alignment, window slicing, sparse histories, non-fabricated legacy dates, and intact valuation functions).
   - `node tests/test-sethistock-company-drivers.cjs` — `Phase 3E Company Drivers regression checks passed.`
2. **Playwright Chromium verification (`python3 tests/test_sw13_trends.py`)** — `SW-13 Playwright verification passed (2 / 2 viewports).` (`26 / 26` checks passed at `390×844` mobile and `26 / 26` passed at `1440×900` desktop, plus `320×844` section fit check, `0` console/page errors, `0` blocked external requests, `0 px` horizontal overflow):
   - `MSFT`: `Annual · MAX` (`6` periods, `$272.4bn` rev, `$78.5bn` FCF, `28.8%` margin, fiscal date `2025-06-30`), `Quarterly · MAX` (`6` quarters, 1 SEC request), `1Y` window filter (`5` quarters, 0 SEC requests), `TTM`, cached `Annual` reuse (0 extra requests), keyboard row selection readout, expand modal + `Escape` focus return, and live Valuation v2 / LBO outputs intact.
   - `NEGF`: `200` revenue and `-10` FCF displays `$200`, `-$10`, and **`-5%`** across both `Annual` and `Quarterly`, while `0` FCF displays `$0` and `0%`.
   - `SPRS`: preserves sparse gaps, negative revenue (`-$25`), zero revenue (`$0` -> margin `Unavailable (non-positive revenue)`), `Missing` revenue/FCF vs `$0` FCF (`0%` in `FY2025`), accurate delta verdict (`Revenue +$200; FCF improved to $0`), and `1`-period `Quarterly` (`-5%`).
   - `ZERO`: renders Revenue vs FCF (`$0` vs `-$10`/`-$20`) and marks FCF Margin chart unavailable with no fabricated `0%` margin.
   - Private screenshots inspected at both `390×844` and `1440×900` (held outside the repository in the conversation scratch directory).

### Unresolved limitations & untested behaviour
- **Public CDNs & live backend unavailable in offline sandbox**: `cdn.tailwindcss.com` and `cdn.plot.ly` are unreachable here, so `tests/test_sw13_trends.py` fulfilled them with local Tailwind CSS and SVG Plotly stubs (`TEST_TAILWIND_JS`, `TEST_PLOTLY_JS`) and `tests/test_sw01_price_chart.py` could not run offline because it calls `route.continue_()` on blocked CDN hosts. Live `sethistock-api.onrender.com` and real `Plotly.js` hover tooltips remain unverified until previewed in a networked browser.

### Independent review & preview steps
1. Compare against base: `git diff 6d9b52ea2b6156798438d7affc75abfe089cb558..HEAD --stat` and confirm only `sethistock.html`, `sethistock-financial-history.js`, `tests/fixtures/sw13-trends-fixtures.json`, `tests/test_sw13_trends_logic.cjs`, `tests/test_sw13_trends.py`, and `PROGRESS.md` changed.
2. Run offline checks: `node --check sethistock-financial-history.js && node tests/test_sw13_trends_logic.cjs && node tests/test-sethistock-company-drivers.cjs && python3 tests/test_sw13_trends.py`.
3. Visual preview with live CDNs: serve the branch locally (`python3 -m http.server 8000`) and open `http://127.0.0.1:8000/sethistock.html?ticker=MSFT` at `390 px` and `1440 px` to inspect `#financial-fcf-translation` across `Annual`, `Quarterly`, `TTM`, `1Y`/`5Y`/`MAX`, the expand modal, and keyboard navigation through `#fcf-translation-table`.

---

## SW-13 (Revision 1) • Period-End Alignment & Summary Agreement • 18 December 2026

- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-13`
- **Output branch**: `gemini/sw-13-trends`
- **Tested base SHA**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Revised from SHA**: `43842267e9138d6451769d734262f3f617fc3f72`
- **Synthetic fixture source**: `tests/fixtures/sw13-trends-fixtures.json` plus in-memory cloned mismatch/reversed-order/sparse-quarterly fixtures in `tests/test_sw13_trends_logic.cjs` and `tests/test_sw13_trends.py` (no live production data touched)

### What changed
- Updated `sethistock-financial-history.js` so `collapseTranslationSlots` and `buildFcfTranslationModel` require compatible period ends before pairing revenue and free cash flow:
  - Exact `YYYY-MM-DD` disclosures now key by exact `date:${end}` rather than fiscal year label alone, so a `2025-12-31` revenue disclosure and a `2025-06-30` FCF disclosure under `FY2025` are never paired into `-5%`.
  - Unmatched disclosures are preserved chronologically as separate rows with exact fiscal dates (`2025-06-30`, `2025-12-31`), distinct chart categories, `Missing` on the unreported side, and `Unavailable` FCF margin (`Unavailable (missing revenue)` / `Unavailable (missing FCF)`).
  - Updated `buildFcfTranslationSummary`, `drawFcfTranslationCharts`, and `renderFcfTranslationView` so the summary verdict, KPI cards, window margin count (`2 of 4 periods`), and FCF margin chart empty state agree with the period table when period ends do not match (highlighting unmatched period ends rather than reporting an earlier matched comparison as if it were the latest period).
  - Trimmed `point.end` and `point.label` in `transformSecPayload` and kept undated legacy fallback slots isolated (`undated:...`) from exact-dated disclosures.
- Expanded `tests/test_sw13_trends_logic.cjs` and `tests/test_sw13_trends.py` to test the exact in-memory `NEGF` `2025-06-30` / `2025-12-31` mutation, reversed conflicting dates, both input orders (forward chronological `revenue`-first and reverse chronological `free_cash_flow`-first), multiple conflicting dates under one `FY` label, matching dates (`200` and `-10` -> `-5%`), sparse quarterly periods, and zero FCF (`0%`), verifying table, chart, and summary agreement at both `390×844` and `1440×900`.

### Verification evidence
1. **Syntax & Node checks**:
   - `node --check sethistock-financial-history.js` and VM parse of both inline `<script>` blocks in `sethistock.html` — passed.
   - `node tests/test_sw13_trends_logic.cjs` — `SW-13 Node Cash Translation logic checks passed.` (covers `MISM`, reversed `MISR`, reversed key/series orders, multiple disclosures under one `FY2025`, matching `NEGF` `-5%` / `0%`, sparse quarterly `QMIS`/`QEND`, `MSFT`, `SPRS`, `ZERO`, undated legacy isolation, and intact DCF/LBO functions).
   - `node tests/test-sethistock-company-drivers.cjs` — `Phase 3E Company Drivers regression checks passed.`
2. **Playwright Chromium verification (`python3 tests/test_sw13_trends.py`)** — `SW-13 Playwright verification passed (2 / 2 viewports).` (`32 / 32` checks passed at `390×844` mobile and `32 / 32` passed at `1440×900` desktop, plus `320×844` section fit check, `0` console/page errors, `0` blocked external requests, `0 px` horizontal overflow):
   - `MISM` (`NEGF` with `FY2025` FCF `end` mutated to `2025-06-30` and Revenue at `2025-12-31`): preserves `2025-06-30` (`Missing` rev, `-$10` FCF, `Unavailable (missing revenue)`) and `2025-12-31` (`$200` rev, `Missing` FCF, `Unavailable (missing FCF)`), plots `[100, 150, null, 200]` / `[10, 0, -10, null]` and margin `[10, 0, null, null]` (never `-5%`), agrees across table, chart, KPI cards, `5%` (`2 of 4 periods`), and warning verdict, and supports keyboard selection of `2025-06-30`.
   - `MISR` (reversed dates & reversed input order: Revenue `2025-06-30` = `$200`, FCF `2025-12-31` = `-$10`): table, chart, and summary agree symmetrically at both widths.
   - `QMIS` (sparse quarterly with unmatched `Q1`/`Q2`, zero FCF `0%` in `Q3`, matching `-5%` in `Q4`): table, chart, `Window Margin Avg` (`-2.5%`, `2 of 4`), and verdict agree at both widths.
   - `MSFT`, `NEGF` (matching dates `200` / `-10` -> `-5%`, `0` FCF -> `0%`), `SPRS`, `ZERO`, and Valuation v2 / LBO checks all continue to pass.
   - Private screenshots inspected visually at `390×844` and `1440×900` (stored outside the repository in the conversation scratch directory).

### Unresolved limitations & untested behaviour
- `tests/test_sw13_trends.py` substitutes `TEST_TAILWIND_JS` and `TEST_PLOTLY_JS` for `cdn.tailwindcss.com` and `cdn.plot.ly` and intercepts backend API routes with local synthetic fixtures; live `sethistock-api.onrender.com`, full Tailwind utility compilation, and native Plotly hover tooltips remain unverified until previewed in a networked browser.

### Independent review & preview steps
1. Compare against base: `git diff 6d9b52ea2b6156798438d7affc75abfe089cb558..HEAD --stat` and confirm only `sethistock.html`, `sethistock-financial-history.js`, `tests/fixtures/sw13-trends-fixtures.json`, `tests/test_sw13_trends_logic.cjs`, `tests/test_sw13_trends.py`, and `PROGRESS.md` differ from `6d9b52ea2b6156798438d7affc75abfe089cb558`.
2. Run offline suite: `node --check sethistock-financial-history.js && node tests/test_sw13_trends_logic.cjs && node tests/test-sethistock-company-drivers.cjs && python3 tests/test_sw13_trends.py`.
3. Preview visually with live CDNs by serving locally (`python3 -m http.server 8000`) and opening `http://127.0.0.1:8000/sethistock.html?ticker=MSFT` at `390 px` and `1440 px` (or intercepting `/api/sec/` with mismatched `2025-06-30` vs `2025-12-31` dates).
