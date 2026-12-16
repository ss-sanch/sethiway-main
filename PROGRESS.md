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

## SW-02 • Quote loading timeout, 503 recovery & state integrity • 16 December 2026
- **Submission status**: `SUBMITTED`
- **Task ID**: SW-02
- **Output branch**: `gemini/sw-02-recovery`
- **Tested base revision**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Backend & financial assumptions**: Unchanged (`0` backend files edited; all DCF, WACC, ERP, LBO and risk calculations untouched).
- **Environment**: Python 3.12.16, Playwright headless Chromium (`/opt/ms-playwright/chromium-1255/chrome-linux64/chrome`), Node.js v22.23.5. External CDNs (`cdn.plot.ly`, `cdn.tailwindcss.com`) are unreachable in this sandbox (`curl` exit `6`, `Could not resolve host`).
- **Commands executed (latest post-edit run)**:
  - `node --check sethistock-financial-history.js` (exit `0`)
  - `node --check sethistock-ui-stability.js` (exit `0`)
  - Inline `<script>` VM parse check on `sethistock.html` (`HTML inline scripts parsed OK: 2`, exit `0`)
  - `python3 tests/test_sw02_quote_recovery.py` (exit `0`; `10 / 10` scenarios passed across `390×844` and `1440×900`)
  - `node tests/test-sethistock-company-drivers.cjs` (exit `0`; `Phase 3E Company Drivers regression checks passed.`)
  - Baseline CDN & SW-01 check: `curl -sSI --max-time 4 https://cdn.plot.ly/plotly-2.27.0.min.js` (`CURL_PLOTLY=6`), `curl -sSI --max-time 4 https://cdn.tailwindcss.com` (`CURL_TAILWIND=6`), `timeout 45s python3 tests/test_sw01_price_chart.py` (exit `1`, `TimeoutError: Page.wait_for_function: Timeout 15000ms exceeded.` waiting on external Plotly `.js-line`).
- **Fixture source (synthetic mock data)**: `tests/fixtures/sw02-recovery-fixtures.json` — synthetic autocomplete (`MSFT`, `AAPL`), quotes (live & `cached: true`), full stock payloads (`_meta.served_from_cache` live/cached variants), multi-timeframe OHLCV chart series (`1y|1d`, `5y|1wk`), peers, macro pillar rates, Supabase `sethistock_public_snapshots` rows and SEC/research/telemetry stubs routed locally via `context.route` (`0` leaked production requests, `0` uncaught `pageerror`s, `0` unexpected console errors).

### Summary of changes (`SW-02`)
1. **Missing CDN resilience (`sethistock.html`, `sethistock-financial-history.js`, `sethistock-ui-stability.js`)**:
   - Diagnosed that blocked `cdn.plot.ly` previously threw uncaught `ReferenceError: Plotly is not defined` inside `hydrateCachedSnapshot`, `drawPriceChart`, `drawFootballField`, `drawFinancials`, and historical comparison charts (including *after* `#market-data-status` had already been labelled `"Live"`), while blocked `cdn.tailwindcss.com` left `.hidden` unstyled (revealing `#dashboard` with fake `AAPL`, `$0.00`, and `Live Market Data`) and let unstyled `logo.png` overflow `390 px` mobile to `1032 px`.
   - Added offline fallback CSS (`.hidden`, `img`, `.h-8`, `@media (min-width: 768px)`, `#error-banner`, `#retry-analysis-btn`), replaced placeholder dashboard markup with `--` and `Market Data`, guarded all `Plotly` calls cleanly with visible fallback messages (`#price-chart [data-chart-fallback='1']`), and bounded `installDriverPlotGuard` polling to `100` attempts.
2. **Bounded loading timeouts & accessible Retry (`sethistock.html`, `sethistock-ui-stability.js`)**:
   - Bounded wake/quote/full-analysis timeouts (`SERVER_WAKE_TIMEOUT_MS = 8000`, `QUOTE_TIMEOUT_MS = 8000`, `FULL_ANALYSIS_TIMEOUT_MS = 12000`), added `role="status" aria-live="polite"` on `#loading-bubble`, replaced `#error-message` with accessible `#error-banner` (`role="alert" aria-live="assertive"`) + `#retry-analysis-btn` pinned to `data-retry-ticker` (retrying the exact failed symbol even if `#ticker-input` was edited), and added `SethiStockClearResponseCache(targetTicker)`.
3. **Cached vs live data integrity (`sethistock.html`, `sethistock-ui-stability.js`)**:
   - Added `formatMarketTimestamp`, `isCachedOrStalePayload`, and `extractPayloadTimestamp`; updated `setMarketDataStatus` so `cached`, `cached-fallback` and `cached-complete` render `#market-data-label` as `Market Data` and `#market-data-status` as `Cached · <timestamp>` (or `Cached data` when no timestamp is supplied — never `"Live"`).
   - Prevented `sethistock-ui-stability.js` from caching degraded, `no-store`, or pre-cached responses, and ensured subsequent symbol errors (`503`/timeout) reset stale figures rather than pairing a previous ticker's price with a failing symbol.
4. **In-flight ticker switching & late-response guards (`sethistock.html`)**:
   - Guarded quote, analysis, chart, peer, macro bridge, SEC history, and autocomplete handlers with sequence tokens (`analysisSequence`, `chartRequestId`, `peersRequestId`, `suggestionRequestId`) and `AbortController`s.
   - Kept `#search-btn` interactive (`aria-busy="true"` instead of disabling the button) and prevented completed slow Smart Search responses from overwriting a newer ticker typed into `#ticker-input`.

### Actual results — SW-02 Playwright regression suite (`tests/test_sw02_quote_recovery.py`)
| Scenario | Mobile (`390×844`) | Desktop (`1440×900`) | What was verified |
| --- | --- | --- | --- |
| `missing_cdn_503_then_retry` | **PASS** (`0.72s`) | **PASS** (`0.60s`) | `cdn.plot.ly` & `cdn.tailwindcss.com` aborted (`namenotresolved`); `#dashboard` stays hidden during initial load & `503` without `AAPL`/`$0.00`/`Live`; accessible `#error-banner` (`role="alert"`) and `#retry-analysis-btn` fit viewport with `0 px` overflow; Retry loads `MSFT` (`$428.50`) even after editing `#ticker-input`; `#price-chart [data-chart-fallback='1']` renders and `5Y` toggle works (`0 pageerror`s). |
| `bounded_timeouts_then_retry` | **PASS** (`21.01s`) | **PASS** (`21.07s`) | Both cold-wake timeout (`~8 s`) and warm analysis timeout (`~12 s`) display `#loading-bubble` (`role="status"`), transition cleanly to `#error-banner`, keep `#dashboard` hidden, and recover to `200` on `#retry-analysis-btn` click (`0 pageerror`s). |
| `cached_vs_live_status` | **PASS** (`1.71s`) | **PASS** (`1.83s`) | Under test-only CSS/Plotly stubs: (1) Supabase snapshot with `updated_at` + `503` API renders `Market Data` / `Cached · <timestamp>` + Retry; (2) Supabase snapshot without timestamp + `503` renders `Cached data` with empty `data-timestamp`; (3) `/api/stock/` `_meta.served_from_cache: true` + `cached_at` renders `cached-complete` (`Cached · <timestamp>`, never `Live`), followed cleanly by live `AAPL` (`live`); (4) `/api/quote/` `cached: true` + `503` stock never labels `"Live"`. |
| `switching_tickers_late_response` | **PASS** (`4.41s`) | **PASS** (`4.44s`) | Starting slow `MSFT` (`1400–2100 ms`), typing `AAPL` and pressing `Enter` mid-flight switches to `AAPL` (`$231.40`), and delayed `MSFT` quote/stock/chart/peer responses arriving afterwards do not overwrite `AAPL` price, peers, or closes; switching from loaded `MSFT` to failing `NVDA` (`503`) hides stale `MSFT` figures and shows Retry for `NVDA`. |
| `autocomplete_and_chart_nav` | **PASS** (`2.88s`) | **PASS** (`2.96s`) | Autocomplete dropdown clicks trigger a single stock request; late `A` autocomplete response after submitting `AAPL` stays hidden; under test-only Plotly SVG stub, `#price-chart svg.main-svg path.js-line` renders cleanly, `1Y` → `Tab` → `5Y` (`Enter`) loads `5y|1wk`, and `Candle` ↔ `Line` toggles cleanly (`0 pageerror`s). |

### Unresolved limitations & unavailable checks
- **Real Tailwind CDN & Plotly CDN visual/browser verification (unavailable in sandbox)**: Because `cdn.tailwindcss.com` and `cdn.plot.ly` do not resolve inside this sandbox, `tests/test_sw01_price_chart.py` times out (`exit 1`) waiting for external Plotly `.js-line`, and full `#dashboard` visual verification in `test_sw02_quote_recovery.py` used test-only CSS and SVG stubs (`check_doc_overflow=False` on stubbed `#dashboard` assertions after noting an `11 px` `#comparisons` header width artefact solely when real Tailwind utility CSS is absent). Full-page responsive layout with real Tailwind CSS and interactive Plotly v2.27.0 rendering could not be checked here.
- **Live services**: Real backend `503` responses, cold-start wake timings, live Supabase snapshots, and authenticated flows remain mocked via local fixtures by pilot rule.

### Independent review & preview steps
1. Inspect branch diff from base (`git diff --stat 6d9b52ea2b6156798438d7affc75abfe089cb558..HEAD`): confirm only `sethistock.html`, `sethistock-financial-history.js`, `sethistock-ui-stability.js`, `tests/test_sw02_quote_recovery.py`, `tests/fixtures/sw02-recovery-fixtures.json`, and `PROGRESS.md` changed, with no backend, management, or valuation/risk logic edits.
2. Run offline verification locally:
   - `python3 tests/test_sw02_quote_recovery.py` (expect all `10` cases to pass, exit `0`)
   - `node tests/test-sethistock-company-drivers.cjs` (expect exit `0`)
3. In an environment with public CDN access, verify unavailable checks:
   - Run `python3 tests/test_sw01_price_chart.py` and confirm live `cdn.plot.ly` + `cdn.tailwindcss.com` pass at `320`/`390`/`1440 px`.
   - Open `sethistock.html` over local HTTP (`python3 -m http.server 8000`) at `390 px` and `1440 px`, block `/api/quote` or return `503` in DevTools Network to confirm bounded loading -> Retry -> recovery, check a cached response displays `Cached · <timestamp>` (never `Live`), and switch tickers mid-flight while throttling an earlier quote request.

## SW-02 • Revision 1: Price, source & quote timestamp integrity • 16 December 2026
- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-02` (revision requested on `f9d066ce0d6debebbd1ed6f6d66265e61fd167f0`)
- **Output branch**: `gemini/sw-02-recovery`
- **Original comparison base**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Backend & financial assumptions**: Unchanged (`0` backend files edited; DCF, WACC, ERP, LBO and risk calculations untouched; no management files modified).
- **Environment**: Python 3.12.16, Playwright headless Chromium (`/opt/ms-playwright/chromium-1255/chrome-linux64/chrome`), Node.js v22.23.5. External CDNs (`cdn.plot.ly`, `cdn.tailwindcss.com`) remain unreachable in this sandbox (`curl` exit `6`).
- **Commands executed (latest post-edit run)**:
  - `node --check sethistock-financial-history.js` (exit `0`)
  - `node --check sethistock-ui-stability.js` (exit `0`)
  - Inline `<script>` VM parse check on `sethistock.html` (`HTML inline scripts parsed OK: 2`, exit `0`)
  - `node tests/test_sw02_price_status_logic.cjs` (exit `0`; `SW-02 Node price/status/timestamp regression checks passed.`)
  - `node tests/test-sethistock-company-drivers.cjs` (exit `0`; `Phase 3E Company Drivers regression checks passed.`)
  - `python3 tests/test_sw02_quote_recovery.py --screenshot-dir <scratch>/sw02_shots` (exit `0`; `14 / 14` scenarios passed across `390×844` and `1440×900`, `0` console/page errors, `0` leaked production requests)
- **Fixture source (synthetic mock data)**: `tests/fixtures/sw02-recovery-fixtures.json` — added synthetic snapshot rows `MSFT_QUOTE_1030_CHART_1600` (`10:30` UTC quote alongside `16:00` UTC chart/analysis timestamps) and `MSFT_CHART_ONLY_1600` (`16:00` UTC chart timestamp only), plus synthetic `MSFT` normal-analysis variants with missing, `null`, and `0` `current_price` in `tests/test_sw02_quote_recovery.py`.

### Summary of revision changes (`SW-02`)
1. **Coupled displayed price, change, source & quote time (`sethistock.html`, `sethistock-ui-stability.js`)**:
   - Added `parsePositivePrice`, `formatPriceChange`, and `resolveAnalysisMarketState`, and tracked an explicit `displayedQuote` state across snapshot hydration, `/api/quote/` hydration, partial/failure recovery, and full `/api/stock/` settlement.
   - When `MSFT_CACHED` (`$421.10`, `2026-12-15T10:30:00Z`) loads first and normal `/api/stock/` settles with missing, `null`, or `0` `current_price`, `#display-price` stays `$421.10`, `#display-change` stays `-$1.25`, `#market-data-label` stays `Market Data`, and `#market-data-status` retains `cached-fallback` (`Cached · 15 Dec 2026, 10:30 UTC`) with a warning Retry banner — never `Live`.
   - When fresh analysis delivers a valid positive `current_price` (`$428.50`), it cleanly replaces the cached quote and switches to `Live Market Data` (`live`), while late `/api/quote/` responses after `fullAnalysisReady` are ignored and incomplete `/api/stock/` responses lacking a valid positive price are excluded from the repeat-analysis cache in `sethistock-ui-stability.js`.
2. **Quote timestamp precedence & unknown quote time (`sethistock.html`)**:
   - Replaced newest-date sorting in `extractPayloadTimestamp` with priority-ordered quote timestamp extraction (`quote_updated_at` and quote/payload timestamps before any snapshot row fallback, excluding `chart_updated_at` and `analysis_updated_at`), and made `hydrateCachedSnapshot` select the timestamp from the same source (`quote` vs `analysis`) that provided the price.
   - Newer `16:00` chart or analysis timestamps no longer advance a `10:30` quote; when only a chart timestamp is supplied, `extractPayloadTimestamp` returns `null` and `setMarketDataStatus` displays `Cached · quote time unknown` with no `data-timestamp`.
   - Added offline fallback badge styling and responsive wrapping on `#market-data-status`.

### Actual results — Node & Playwright regressions (`390×844` and `1440×900`)
- **Node logic checks (`tests/test_sw02_price_status_logic.cjs`)**: **PASS** — executes the extracted inline helpers from `sethistock.html` across `MSFT_CACHED` + missing/`null`/`0` prices, fresh `$428.50` override, `10:30` quote vs `16:00` chart/analysis precedence, chart-only unknown quote time, and live quote + `null` analysis price retention.
- **Playwright suite (`tests/test_sw02_quote_recovery.py`) — all `14 / 14` PASS**:
  - `missing_cdn_503_then_retry` (`390`: `0.73s`, `1440`: `0.64s`): **PASS**
  - `bounded_timeouts_then_retry` (`390`: `21.05s`, `1440`: `21.03s`): **PASS**
  - `cached_vs_live_status` (`390`: `1.79s`, `1440`: `1.91s`): **PASS**
  - `cached_quote_incomplete_analysis` (`390`: `4.73s`, `1440`: `4.80s`): **PASS** — verified `MSFT_CACHED` followed by normal analysis with missing, `null`, and `0` `current_price` retains `$421.10`, `-$1.25`, `Market Data`, and `Cached · 15 Dec 2026, 10:30 UTC`, Retry/fresh `$428.50` overrides cleanly to `Live Market Data`, and `#market-data-status` + `#display-price` fit without overlap.
  - `snapshot_timestamp_precedence` (`390`: `0.91s`, `1440`: `0.94s`): **PASS** — verified `10:30` quote wins over `16:00` chart/analysis updates even with `null` analysis price, and chart-only `16:00` snapshot renders `Cached · quote time unknown` with empty `data-timestamp`.
  - `switching_tickers_late_response` (`390`: `4.44s`, `1440`: `4.45s`): **PASS**
  - `autocomplete_and_chart_nav` (`390`: `2.91s`, `1440`: `2.93s`): **PASS**
- **Visual preview inspection**: Inspected captured `390×844` and `1440×900` screenshots after analysis settled; confirmed `Market Data` + `CACHED · 15 DEC 2026, 10:30 UTC` and `CACHED · QUOTE TIME UNKNOWN` render clearly beside `$421.10` (and `LIVE` beside `$428.50`) with zero overlap.

### Unresolved limitations & unavailable checks
- **Real Tailwind CDN & Plotly CDN visual/browser verification (unavailable in sandbox)**: `cdn.tailwindcss.com` and `cdn.plot.ly` do not resolve here (`curl` exit `6`); `#dashboard` assertions in `tests/test_sw02_quote_recovery.py` used test-only Tailwind CSS and Plotly SVG stubs (`check_doc_overflow=False` on `#comparisons` header layout). Full-page visual rendering with real Tailwind CSS and interactive Plotly v2.27.0 could not be verified here.
- **Live services**: Real backend `503`s, Supabase rows, and authenticated flows remain mocked via local synthetic fixtures by pilot rule.

### Independent review & preview steps
1. Compare branch against the original base (`git diff --stat 6d9b52ea2b6156798438d7affc75abfe089cb558..HEAD`): confirm changes are confined to `sethistock.html`, `sethistock-financial-history.js`, `sethistock-ui-stability.js`, `tests/fixtures/sw02-recovery-fixtures.json`, `tests/test_sw02_quote_recovery.py`, `tests/test_sw02_price_status_logic.cjs`, and `PROGRESS.md`.
2. Run offline verification locally:
   - `node tests/test_sw02_price_status_logic.cjs`
   - `node tests/test-sethistock-company-drivers.cjs`
   - `python3 tests/test_sw02_quote_recovery.py` (expect `14 / 14` cases to pass, exit `0`)
3. Preview via local SethiStock (`python3 -m http.server 8000`, open `sethistock.html` at `390 px` and `1440 px`): stub `/api/quote/MSFT` with `MSFT_CACHED` (`$421.10`, `updated_at: 2026-12-15T10:30:00Z`) and `/api/stock/MSFT` with missing/`null`/`0` `current_price`, confirm `$421.10` + `Cached · 15 Dec 2026, 10:30 UTC` remain beside the price after analysis settles, then return `$428.50` to confirm fresh `Live` takeover.


