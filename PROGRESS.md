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

---

## SW-20 • SUBMITTED • 19 December 2026
- **Task ID**: SW-20
- **Status**: **SUBMITTED**
- **Branch**: `gemini/sw-20-save-layout`
- **Tested base revision**: `fabc48d1ad89de1feb22cab1d800215602eea7ea` (`gemini/sw-12-preview`)
- **Changed files**:
  - `sethistock.html` (scoped `#stock-header` / `#stock-header-actions` layout and `#watchlist-btn` zero-shift width reservation CSS)
  - `tests/sw20/test_sw20_save_layout.py` (Playwright regression suite covering `Save → Saved → Save` at `1920×1080`, `1440×900`, `390×844`, and `320×700` for guest and owner modes using local synthetic fixtures)
  - `PROGRESS.md`

### Summary of changes (`sethistock.html`)
1. Separated the ticker/market-status and price/Sethi Score top row from a dedicated full-width `#stock-header-actions` row directly underneath inside `#stock-header` (`#watchlist-btn`, `#visitor-watchlist-btn`, `#owner-portfolio-btn`, and `#test-risk-link`), with `#stock-watchlist-status` and `#visitor-watchlist-panel` aligned underneath (`text-center md:text-left` and `mx-auto md:mx-0`).
2. Added scoped CSS rules after the Tailwind script tag so `#stock-header-actions` uses `flex-wrap`, `gap: 0.5rem`, centered alignment below `768 px`, and start alignment at `768 px` and above.
3. Reserved width for both `"☆ Save"` and `"★ Saved"` directly inside `#watchlist-btn` via zero-height hidden `::before` and `::after` pseudo-elements (`content: "☆ Save" / "";` and `content: "★ Saved" / "";` with inherited font, tracking, and casing) so the button never changes width across OS fonts, leaks pseudo-element text into `textContent` / `innerText` / accessible name, or shifts adjacent buttons on toggle.
4. Left JavaScript handlers, `aria-pressed`, `aria-label`, watchlist persistence, Tab order, Sethi Score, price formatting, and unrelated page sections untouched.

### Before vs After (Local Synthetic `MSFT` Measurements)
Baseline reproduction on `fabc48d1ad89de1feb22cab1d800215602eea7ea` (with desktop `.hidden.md:flex` cascade patch so the Sethi Score button is visible):
- **`1920×1080` (guest)**: `#watchlist-btn` widened `82.8 px → 93.9 px` (`+11.1 px`), shifting `#visitor-watchlist-btn` right by `11.2 px` (`x: 478 → 489.2 px`), while `#test-risk-link` wrapped below `MSFT` (`y: 745.2 px` vs ticker `y: 645.4 px`).
- **`1440×900` (guest)**: `#watchlist-btn` widened `82.8 px → 93.9 px`, while `#visitor-watchlist-btn` and `#test-risk-link` wrapped below `MSFT`.
- **`390×844` & `320×700` (guest)**: toggling to `★ Saved` shifted both `MSFT` and `#watchlist-btn` left by `5.6 px` (`390 px`: `209.5 → 203.9 px`; `320 px`: `174.5 → 168.9 px`).

After fix on `gemini/sw-20-save-layout` (`Save → Saved → Save`, `watchW` constant at `93.91 px / 93.91 px / 93.91 px`):
- **`1920×1080`**: guest (`rows=1`, `headerOverflow=0 px`, `pageOverflow=0 px`, `maxShift=0 px` inside `#stock-header`; `Save` `left=233, w=93.91`, `Watchlist & Workspace` `left=334.91, w=231.66`, `Test risk` `left=574.56, w=105.84`, all `centerY=814.22` after cached `MSFT` → `Retry` → live `$428.50`). Owner (`rows=1`, `headerOverflow=0 px`, `maxShift=0 px`).
- **`1440×900`**: guest (`rows=1`, `headerOverflow=0 px`, `pageOverflow=0 px`, `maxShift=0 px`; `Save` `left=73, w=93.91`, `Watchlist & Workspace` `left=174.91, w=231.66`, `Test risk` `left=414.56, w=105.84`, all `centerY=814.22`). Owner (`rows=1`, `headerOverflow=0 px`, `maxShift=0 px`).
- **`390×844`**: guest (`rows=3`, centered wrap, `headerOverflow=0 px`, `pageOverflow=0 px`, `maxShift=0 px`). Owner (`rows=3`, `headerOverflow=0 px`, `maxShift=0 px`).
- **`320×700`**: guest (`rows=3`, centered wrap, `headerOverflow=0 px`, `maxShift=0 px`; out-of-scope `pageOverflow=33 px`, `cardOverflow=50 px`). Owner (`rows=4`, `headerOverflow=0 px`, `maxShift=0 px`).

### Verification Evidence (Local Synthetic Fixtures & Offline Sandbox)
- `python3 tests/sw20/test_sw20_save_layout.py --screenshots-dir <scratch>/sw20_shots` — **8 / 8 PASS**, zero unexpected external requests, zero page errors, zero unexpected console errors (only the simulated `503` log during the `1920 px` cached-fallback outage before `Retry`):
  - Verified `Enter` (`Save → Saved`) and `Space` (`Saved → Save`) keep focus on `#watchlist-btn`, update `aria-pressed` (`false → true → false`), update `aria-label`, update `localStorage['sethiWatchlist']` (`["MSFT"]` → `[]`), keep `textContent` / `innerText` free of pseudo-element text (`☆ Save` / `★ Saved`), keep `Tab` order intact (`#watchlist-btn → #visitor-watchlist-btn → [#owner-portfolio-btn] → #test-risk-link`), and leave `$428.50` and `80/100` unchanged.
  - Private `#stock-header` screenshots (`1920`, `1440`, `390`, `320` in `Save` / `Saved`, plus `1920` owner `Saved`) inspected outside the repository (no PNGs committed).
- Regression checks (post-edit):
  - Inline `<script>` syntax validation on `sethistock.html` — **2 / 2 valid**
  - `node tests/test_sw02_price_status_logic.cjs` — **PASS**
  - `node tests/test_sw05_risk_logic.cjs` — **PASS**
  - `node tests/test_sw07_continue_logic.cjs` — **PASS**
  - `node tests/test-sethistock-company-drivers.cjs` — **PASS**
  - `python3 tests/test_sw12_preview_integration.py` — **6 / 6 PASS**
  - `python3 tests/test_sw04_visitor_action.py` — **7 / 7 PASS**
  - `python3 tests/test_sw05_risk_handoff.py` — **13 / 13 PASS**
  - `python3 tests/test_sw02_quote_recovery.py` — **14 / 14 PASS**

### Limitations & Untested Behaviour
- **Missing real styling & chart assets (unverified)**: `cdn.tailwindcss.com`, `cdn.plot.ly` (Plotly `2.27.0`), and `cdn.jsdelivr.net` (Supabase) are not available locally and were intercepted with local stubs (`test_sw12_preview_integration.py` stub plus a targeted `.hidden.md\:flex` cascade patch so the Sethi Score button displays on desktop). Real Tailwind CSS computed layout, native OS font metrics (e.g. Windows/macOS Chrome), native Plotly charts, live API data, and authenticated member sessions remain **unverified** here.
- **Out-of-scope observations (left untouched to keep SW-20 scoped to stock header layout)**:
  - On desktop (`>=768 px`), adding the first ticker to an empty watchlist grows `#watchlist-ribbon` above `#dashboard` by `+10 px` (italic empty notice → chip button), shifting the entire `#dashboard` down by `10 px` even though `#stock-header` itself has `0.00 px` internal shift.
  - At `320 px`, pre-existing horizontal overflow (`pageOverflowPx=33`, `cardOverflowPx=50`) remains outside `#stock-header` (from `site-header__actions`, the `By Segment` controls, the valuation sensitivity table, and the `320 px` chart stub).
- **No merges, deployments, or management-file edits**: `main`, `AGENTS.md`, `BACKLOG.md`, and `REVIEW.md` are untouched.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Checkout `gemini/sw-20-save-layout` and run:
   - `python3 tests/sw20/test_sw20_save_layout.py` (expect `8 / 8 PASS`, `maxShift=0px`)
   - `python3 tests/test_sw12_preview_integration.py` (expect `6 / 6 PASS`)
2. For manual review with real Tailwind styling in Chrome (around `1920 px`, `1440 px`, `390 px`, and `320 px`), serve locally (e.g. `python3 -m http.server 8000`) and open `http://127.0.0.1:8000/sethistock.html?ticker=MSFT`:
   - Confirm `☆ Save`, `Watchlist & Workspace`, and `Test risk` (plus `＋ Add to Portfolio` if owner) stay aligned on one horizontal row beneath `MSFT` and price/score at `1920 px` and `1440 px`.
   - Toggle `☆ Save → ★ Saved → ☆ Save` with mouse and keyboard (`Enter`/`Space`), verifying zero button-row shift, retained keyboard focus, `aria-pressed` updates, and clean centered wrapping at `390 px` and `320 px`.

---

## SW-22 • SUBMITTED • 20 December 2026
- **Task ID**: SW-22
- **Status**: **SUBMITTED** (diagnostic test and measurements only — no app code changed)
- **Branch**: `gemini/sw-22-narrow`
- **Tested base revision**: `99b7ab4de0c6b944d165cd6e0248b809aa2b5012` (`gemini/sw-20-save-layout`)
- **Changed files**:
  - `tests/sw22/test_sw22_narrow_diagnostic.py` (Playwright diagnostic measuring `320×700`, `390×844`, `1440×900`, and `1920×1080` in both `fixture_css` and `repo_css_only` modes using synthetic `MSFT`)
  - `SW-22.md` (full diagnostic report clearly separating genuine repo CSS from fixture CSS/stubs)
  - `PROGRESS.md`

### Why diagnostic only (no app CSS edits)
Per `BACKLOG.md` SW-22: *"If genuine styles are unavailable, submit a diagnostic test and measurements only, clearly distinguishing fixture CSS. No repeat asset checks."* `sethistock.html` loads external `cdn.tailwindcss.com` and Plotly `2.27.0` (`style.css` is empty), neither of which is available locally. Fixture stubs (`TEST_TAILWIND_CSS`, `TAILWIND_CASCADE_PATCH_CSS`, and `TEST_PLOTLY_JS`) materially affect measured widths (notably omitting `h-7`/`w-7`/`h-3.5`/`w-3.5` on `.financial-expand-btn`, collapsing it from `28×28 px` to `14×4 px` with a `0 px` icon, and hardcoding `#price-chart` `.svg-container` to `320 px` when drawn before layout width is positive). Therefore `sethistock.html`, `sethiway-header.css`, `sethistock-financial-history.js`, and all other app files were left untouched.

### Verification Evidence (Local Synthetic `MSFT` & Offline Sandbox)
- `python3 tests/sw22/test_sw22_narrow_diagnostic.py --json-out <scratch>/sw22_results.json --screenshots-dir <scratch>/sw22_shots` — **12 / 12 runs completed** (`0` unexpected external requests, `0` page errors, `0` console errors; private `320 px` header and `ind-rev` screenshots inspected outside the repo, no PNGs committed):
  - **`320×700` (`fixture_css`, guest)**: `pageOverflow=33 px` (`353 px` total), caused entirely by `TEST_PLOTLY_JS` stub sizing `#price-chart` `.svg-container` to `320 px` (`left=33`, `right=353`). Outside that stub:
    - `.site-header__row` (`sethiway-header.css` genuine rules + `system-ui` from fixture CSS): `280 px` inner width vs `102.97 px` logo + `198.88 px` actions (`Menu` `69.38 px` + `8 px` gap + `Back to Hub` `121.5 px`) = `301.85 px` (`+21.85 px` deficit, `Back to Hub` `right=321.84 px`, `rowOverflow=2 px`).
    - `ind-rev` (`Revenue` / `By Segment`) header (`sethistock-financial-history.js:816`, `flex-wrap: nowrap`): `254 px` inner width vs `294 px` content (`+40 px` header overflow, `+24 px` card overflow; `.financial-expand-btn` `right=326.69 px`, stubbed at `14×4 px`).
    - `#stock-header` / `#stock-header-actions`: `0 px` overflow, `0.0 px` shift on `Save → Saved → Save` (guest and owner).
    - `#timeframe-controls`, `#type-controls`: `0 px` overflow.
    - `#valuation-sensitivity`: `overflow-x: auto` scrolls its `431.45 px` table inside `238 px`.
    - `#company-drivers` (`By Segment` modal, empty driver fixture): `Enter` opens, `Escape` closes, `dialogWidth=296 px`, `0 px` overflow.
  - **`320×700` (`repo_css_only`, guest — no Tailwind stub)**: `"Times New Roman"` fallback with `8 px` body margin gives `264 px` header inner width vs `102.97 + 170.47 = 273.44 px` (`+9.44 px` intrusion into the `20 px` right gutter, `rowOverflow=0 px`). `pageOverflow=18 px` from unstyled sensitivity table (`330 px` at `left=8 px`) and Plotly stub (`320 px` at `left=8 px`).
  - **`390×844` (`fixture_css` & `repo_css_only`)**: `pageOverflow=0 px`, `.site-header` fits (`−25.64 px` / `−38.05 px` slack), `ind-rev` header fits in fixture CSS (`324 / 324 px`, leaving ~`30 px` before `w-7` expands the button by ~`14 px`), `#stock-header` `0 px` overflow / `0.0 px` shift.
  - **`1440×900` & `1920×1080` (`fixture_css` guest/owner & `repo_css_only`)**: `pageOverflow=0 px`, `0 px` header/card/action overflow, `0.0 px` Save toggle shift, `0` unclipped or clipped overflows.
  - **Keyboard reachability**: `Menu`/`New Search` → `Tab` → `Back to Hub` verified in both CSS modes across all four widths; `#financial-segment-button` `Enter` / `Escape` verified in `fixture_css` guest runs.

### Limitations & Untested Behaviour
- Real Tailwind CSS (`cdn.tailwindcss.com`), native OS font metrics, real Plotly `2.27.0` responsive sizing, populated driver cards inside `#company-drivers`, and live API/authenticated sessions remain **unverified** offline.
- Shared `.site-header` impact on non-SethiStock pages was not measured here.
- Existing `SW-20` baseline measurements were not altered; no app code changed.
- No merges, deployments, or edits to `main`, `AGENTS.md`, `BACKLOG.md`, or `REVIEW.md`.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Checkout `gemini/sw-22-narrow` and run:
   - `python3 tests/sw22/test_sw22_narrow_diagnostic.py` (expect `12 / 12 runs completed`, `0` unexpected external requests, `0` page errors).
   - Optional: pass `--json-out /tmp/sw22.json --screenshots-dir /tmp/sw22_shots` outside the repo to inspect raw measurements and private screenshots.
2. Read `SW-22.md` for the full comparison between genuine repo CSS (`sethiway-header.css` + inline `<style>`) and substitute fixture CSS/Plotly stubs.
3. Once real Tailwind CSS and Plotly `2.27.0` are available locally, re-measure `320 px` and `390 px` for `.site-header` (across shared pages), `ind-rev` (`By Segment →` + period badge + `28×28 px` expand button), and `#price-chart` before applying scoped CSS fixes.
