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

## SW-25 • Reject Implausible Future & Invalid Quote Timestamps • 21 December 2026

- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-25`
- **Output branch**: `gemini/sw-25-quote-clock`
- **Tested base branch / SHA**: `gemini/sw-12-preview` at `fabc48d1ad89de1feb22cab1d800215602eea7ea`
- **Management ref inspected**: `origin/overnight/sethiway-pilot` at `69c0094fa469e2173d9e3fb2f7965bb08427face` (`SW-23` already `SUBMITTED` at `e7a928ce164f6fdcc2163a15007a853af1b1fc5a`; `SW-24` already `SUBMITTED` at `1846bfa5e2663963e36db8f7a8740337552dc5be`; `SW-25` was the first eligible `Ready for Gemini` item)
- **Financial calculations / API requests**: Unchanged (no valuation, DCF, LBO, risk logic or new network requests added).

### What changed
1. **Timestamp helpers and status text in `sethistock.html`** (placed inside the existing helper range so `SW-02` and `SW-05` VM extraction markers stay intact, plus one matching line in `quoteHydrationPromise`):
   - Added `QUOTE_TIMESTAMP_MAX_FUTURE_SKEW_MS` (`5 * 60 * 1000` ms) to allow minor client/server clock drift without displaying implausible future timestamps as current, while `formatSnapshotAge()` continues returning `''` for any negative `diffMs` (never `'just now'`).
   - Hardened `isValidTimestampValue()` with `ISO_TIMESTAMP_RE` calendar/time/offset validation and bare-number rejection so rollover dates (such as `2026-02-30T10:00:00Z` or non-leap `2026-02-29T10:00:00Z`) and numeric strings (`2026`, `12345`) are rejected whilst keeping valid leap-year dates and syntactic checks for `chart_updated_at`/`analysis_updated_at`.
   - Added `hasProvidedTimestamp()`, `parsePlausibleQuoteTimestampMs()`, `isPlausibleQuoteTimestamp()`, `pickQuoteTimestampFromCandidates()` and `hasQuoteTimestampField()`.
   - Updated `formatSnapshotAge()`, `formatMarketTimestamp()`, `extractPayloadTimestamp()`, `resolveAnalysisMarketState()`, `setMarketDataStatus()` and `quoteUnknownTime` so:
     - Implausible future or invalid explicit/payload quote timestamps return `null` without silently falling through to fallback timestamps (`fetched_at`, `cached_at`, `row.updated_at`).
     - `setMarketDataStatus()` clears `data-timestamp` and `title` and displays `quote time unknown` whenever a timestamp is rejected, while preserving displayed price, `Market Data` / `Live Market Data` labels and cache mode (`cached`, `cached-fallback`, `cached-complete`, `price-live`, `price-live-partial`, `live`).
     - Untimestamped live payloads with no timestamp fields keep displaying `Live` (preserving `SW-02`).
2. **Added dedicated `SW-25` regression tests** (reusing `SW-02` synthetic fixtures and stubbed offline routes with frozen clock `2026-12-21T12:00:00Z`):
   - `tests/sw25/test_sw25_quote_clock_logic.cjs`
   - `tests/sw25/test_sw25_quote_clock.py`

### Verification evidence (local synthetic fixtures only)
- **Syntax & Node checks**:
  - Inline `<script>` parse check (`sethistock.html`: 2 scripts) — **2 / 2 PASS**
  - `python3 -m py_compile tests/sw25/test_sw25_quote_clock.py` — **PASS**
  - `node tests/sw25/test_sw25_quote_clock_logic.cjs` — **PASS** (`5` suites: 1 day ahead across helpers/modes/states; `+5m` skew allowed without `'just now'` vs `+5m1s`/`+1h`/`+1d` rejected; invalid/rollover/missing dates including `2026-02-30`, `2026-02-29`, `2026-13-01`, `2026`, `12345`, numeric input, valid leap year `2024-02-29`; older cached quote with future chart time; valid UTC past/now/offset quotes).
  - `node tests/test_sw02_price_status_logic.cjs` — **PASS**
  - `node tests/test_sw05_risk_logic.cjs` — **PASS**
  - `node tests/test-sethistock-company-drivers.cjs` — **PASS**
- **Playwright Chromium offline suites** (`390×844` and `1440×900`, `0` leaked external requests, `0` page/console errors):
  - `python3 tests/sw25/test_sw25_quote_clock.py --screenshot-dir <scratch>/sw25_shots` — **10 / 10 PASS**:
    - `future_cached_snapshot_and_retry` (mobile & desktop): mid-load `Cached · quote time unknown · updating` when observed; fallback `$421.10`, `Market Data`, `cached-fallback`, `Cached · quote time unknown`, cleared `data-timestamp` and `title`; keyboard `Enter` on `#retry-analysis-btn` recovers to `$428.50` / `Live · 21 Dec 2026, 11:55 UTC`. Exact core counts: `stock=1, quote=1, chart_1y=0, supabase=1` before retry (`2, 2, 0, 2` after retry).
    - `invalid_and_missing_dates` (mobile & desktop): calendar-rollover `2026-02-30T10:00:00Z` and missing timestamp both retain `$421.10`, `Market Data`, `cached-fallback`, `Cached · quote time unknown`, no `data-timestamp`. Exact core counts: `stock=1, quote=1, chart_1y=0, supabase=1`.
    - `live_quote_and_analysis_future` (mobile & desktop): future live quote + 503 analysis displays `$428.50`, `Live price · quote time unknown · analytics unavailable`; future live analysis displays `$428.50`, `Live · quote time unknown`. Exact core counts: `stock=1, quote=1, chart_1y=1, supabase=1`.
    - `older_quote_with_future_chart` (mobile & desktop): `10:30 UTC` quote paired with future `22 Dec 16:00 UTC` chart/analysis displays `$421.10`, `Cached · 15 Dec 2026, 10:30 UTC (6d ago)`, `data-timestamp="2026-12-15T10:30:00Z"`, no `22 Dec` or `16:00`. Exact core counts: `stock=1, quote=1, chart_1y=0, supabase=1`.
    - `valid_utc_quote_cached_and_live` (mobile & desktop): `2026-12-21T11:55:00Z` displays `Cached · 21 Dec 2026, 11:55 UTC (5m ago)` (`$421.10`) and `Live · 21 Dec 2026, 11:55 UTC` (`$428.50`). Exact core counts: `stock=1, quote=1, chart_1y=1, supabase=1`.
  - `python3 tests/test_sw02_quote_recovery.py` — **14 / 14 PASS** (`missing_cdn_503_then_retry`, `bounded_timeouts_then_retry`, `cached_vs_live_status`, `cached_quote_incomplete_analysis`, `snapshot_timestamp_precedence`, `switching_tickers_late_response`, `autocomplete_and_chart_nav` at `390×844` and `1440×900`).
- **Private screenshot inspection**: Inspected `sw25_future_cached_mobile_390.png`, `sw25_future_cached_desktop_1440.png`, `sw25_older_quote_mobile_390.png` and `sw25_valid_live_desktop_1440.png` outside the repository (no PNGs committed). Confirm chip text, price preservation and zero overlap with `#display-price` using substitute Tailwind/Plotly test stubs.

### Unresolved limitations & untested behaviour
- **Offline CDN stubs**: Playwright runs use `SW-02`'s substitute Tailwind CSS utility stub and SVG Plotly stub; real Tailwind Play CDN styling, webfonts, native Plotly `2.27.0` rendering, live backend timestamp payloads and authenticated sessions remain **unverified** here.
- **Unchanged related items**:
  - `index.html` `Continue` future `updatedAt` lower bound (`SW-19` `M-L4d`) and premature `sethiway-history.js` writes (`SW-23`) are separate items and untouched on this base.
  - Pre-existing `sethistock.html` `sethiway_visitor_id` storage guards (`SW-18`), stock overview layout (`SW-24`) and `SW-20` action-row layout live on separate branches and should be retested together before release.
- **Clock skew assumption**: Uses a `5`-minute future tolerance (`QUOTE_TIMESTAMP_MAX_FUTURE_SKEW_MS = 300000`); timestamps within `+5m` show the formatted UTC time with no age label (never `'just now'`), while timestamps beyond `+5m` show `quote time unknown`.
- **Untested**: Non-ISO locale strings beyond standard `Date.parse`, extreme past timestamps (e.g. year `1970`) and combined `SW-25` + `SW-20`/`SW-21`/`SW-24` preview styling.

### Independent review & preview steps (local only — do not merge/deploy)
1. Compare against base: `git diff fabc48d1ad89de1feb22cab1d800215602eea7ea..HEAD --stat` and confirm only `sethistock.html`, `tests/sw25/test_sw25_quote_clock_logic.cjs`, `tests/sw25/test_sw25_quote_clock.py` and `PROGRESS.md` changed.
2. Run offline checks:
   - `node tests/sw25/test_sw25_quote_clock_logic.cjs && node tests/test_sw02_price_status_logic.cjs && node tests/test_sw05_risk_logic.cjs && node tests/test-sethistock-company-drivers.cjs`
   - `python3 tests/sw25/test_sw25_quote_clock.py` (expect `10 / 10 PASS`)
   - `python3 tests/test_sw02_quote_recovery.py` (expect `14 / 14 PASS`)
3. Manual preview: serve locally (`python3 -m http.server 8000`) and inspect `http://127.0.0.1:8000/sethistock.html` at `390 px` and `1440 px` with mocked or intercepted future/invalid/older/valid UTC quote timestamps (with browser clock fixed to `2026-12-21T12:00:00Z`).
