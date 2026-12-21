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

## SW-10 • Preserve Last Analysed Ticker in Local History • 18 December 2026

- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-10`
- **Output branch**: `gemini/sw-10-resume`
- **Tested base SHA**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Synthetic fixture source**: `tests/fixtures/sw01-msft-fixtures.json` with in-memory cloned `AAPL`, `GOOGL` and `NVDA` fixtures in `tests/test_sw10_resume.py` (all external requests intercepted locally; zero live production traffic)

### Queue selection & baseline check
- Checked `origin/overnight/sethiway-pilot` (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`) and remote `gemini/*` branches before starting:
  - `SW-13` (`gemini/sw-13-trends` at `7a12ea6f741c3ee700c7763ed2be8040f4d4bf9f`) already contains `SW-13 (Revision 1)` marked `SUBMITTED` revising `43842267e9138d6451769d734262f3f617fc3f72` — skipped.
  - `SW-06` (`gemini/sw-06-visual` at `5bfca79f25145d70bc9b179f02ebec651f825d1d`) is marked `BLOCKED` — skipped.
  - `SW-10` (`gemini/sw-10-resume`) had no remote branch and was selected as the first eligible `Ready for Gemini` item.
- Baseline reproduction against unmodified `sethiway-history.js` confirmed that after `sethistock:analysis-start` and `sethistock:analysis-ready` for `AAPL` on `sethistock.html?ticker=MSFT#valuation`, `sethiwayLastDestination` remained `{"href":"sethistock.html?ticker=MSFT#valuation","label":"SethiStock · MSFT · Valuations"}` and `history.replaceState` was never called.

### What changed
- Updated `sethiway-history.js` only (leaving `sethistock.html`, `index.html`, valuation/risk logic and management files untouched):
  - Listens for `sethistock:analysis-start` and `sethistock:analysis-ready` on `sethistock.html` without reading typed input from `#ticker-input` or adding any tracking keys or requests.
  - Validates the resolved ticker against `/^[A-Z0-9.^-]{1,20}$/` and enforces monotonically increasing sequence checks (`event.detail.sequence` and `window.__sethiStockAnalysisSequence`) so failed searches, cached-snapshot/quote-only events, duplicate sequences and late older results cannot overwrite the last successfully analysed ticker.
  - Preserves the existing `sethiwayLastDestination` format (`{ href, label, updatedAt }`), extra query parameters (for example `source=card`) and URL fragment (`#valuation`, `#key-metrics`, `#comparisons`, etc.), keeps `hashchange` and `popstate` aligned with `lastSuccessfulTicker`, and updates the current URL via `history.replaceState(window.history.state ?? null, '', nextUrl)` inside a `try/catch` so refresh reloads the last analysed ticker.
  - Guards `localStorage` and `window.history` access (including throwing getters) so unavailable storage fails silently inside `sethiway-history.js`.
  - Leaves non-SethiStock tools (`sethimacro.html`, `sethiportfolio.html`, `sethiquant.html`) and the Revenue Drivers / Valuation v2 loaders unchanged.
- Added dedicated tests: `tests/test_sw10_resume_logic.cjs` (Node VM) and `tests/test_sw10_resume.py` (Playwright Chromium).

### Verification evidence
1. **Syntax & Node checks**:
   - `node --check sethiway-history.js` — passed.
   - `node tests/test_sw10_resume_logic.cjs` — `SW-10 Node resume history logic checks passed (9 suites).` Covers `MSFT` → `AAPL` switch preserving fragment/query params, exact `index.html` `getLastSethiwayDestination()` format compatibility, `hashchange`/`popstate`, smart-search resolution vs rejected typed strings, special tickers (`BRK.B`, `^GSPC`), failed search after snapshot/quote/partial events, late older and invalid/duplicate sequence rejection, unavailable `history.replaceState`, unavailable `localStorage`, simulated reload, zero extra storage keys or fetches, and untouched non-SethiStock pages.
   - `node tests/test-sethistock-company-drivers.cjs` — `Phase 3E Company Drivers regression checks passed.`
2. **Playwright Chromium verification (`python3 tests/test_sw10_resume.py`)** — `SW-10 Playwright verification passed (2 / 2 viewports).` (`390×844` mobile and `1440×900` desktop, `0` unexpected external requests, `0` console/page errors on standard flows):
   - Loaded `sethistock.html?ticker=MSFT&source=card#valuation`, switched via keyboard `Enter` to `AAPL`, confirmed URL synced to `?ticker=AAPL&source=card#valuation` and `sethiwayLastDestination` saved `{ href: "sethistock.html?ticker=AAPL&source=card#valuation", label: "SethiStock · AAPL · Valuations", updatedAt }`.
   - Verified unsubmitted typed text (`"unsaved typed text"`) is ignored across `#key-metrics` hash change, smart-search `"Apple Inc"` persists only resolved `AAPL`, and `localStorage` contains no new tracking keys (`{sethiwayLastDestination, sethiway_visitor_id}`).
   - Verified HTTP 500 failure (`FAILCO`) and snapshot-only HTTP 500 failure (`FAILSNAP`) leave `AAPL` intact.
   - Verified a delayed uncached `NVDA` request submitted before `GOOGL` (`form.requestSubmit()` while `#search-btn` is disabled), followed by releasing `NVDA` and dispatching a synthetic stale `sethistock:analysis-ready` event, does not overwrite `GOOGL`.
   - Verified switching back to `AAPL`, refreshing (`page.reload()`), navigating to `index.html`, verifying `#hub-continue-label` (`SethiStock · AAPL · Valuations`) and activating `#hub-continue-link` with keyboard `Enter` reopens `sethistock.html?ticker=AAPL&source=card#valuation` and analyses `AAPL`.
   - Verified starting at `sethistock.html#comparisons` (no query param), analysing `AAPL` and refreshing preserves `sethistock.html?ticker=AAPL#comparisons`.
   - Verified blocked `localStorage` (`SecurityError` on get/set/remove/clear/key) keeps switching and URL sync working at both widths, leaves `#hub-continue` hidden on `index.html`, and raises `0` errors originating in `sethiway-history.js`.

### Unresolved limitations & untested behaviour
- **Offline CDN stubs in Playwright**: `tests/test_sw10_resume.py` substitutes minimal local CSS and Plotly stubs for `cdn.tailwindcss.com`, `cdn.plot.ly` and `cdn.jsdelivr.net` and mocks backend API hosts, so styled visual layout, real Plotly rendering and live backend responses remain untested in this run.
- **Pre-existing unguarded storage reads in `sethistock.html`**: With `localStorage` blocked, `sethistock.html` still emits `3` `SecurityError` `pageerror` events from existing unguarded `localStorage.getItem('sethiway_visitor_id')` calls (lines `1100` and `2529`). `sethistock.html` was not modified to respect the `SW-10` file limit.
- **Environment restrictions on `history.replaceState`**: If `history.replaceState` is blocked by the host browser/origin, `localStorage` and in-page `hashchange`/`popstate` still retain the last successful ticker, but a hard page reload will naturally reload the browser's original URL query parameter (for example `?ticker=MSFT`).
- **Cache-busting query untouched**: `sethistock.html` line `2770` still references `sethiway-history.js?v=stock4h4`; updating that query string was left out of scope because `SW-10` restricts edits to `sethiway-history.js`, dedicated tests and `PROGRESS.md`.
- **Untested**: cross-tab `storage` event synchronisation and combined behaviour alongside `SW-07` (`Clear` control on `index.html`).

### Independent review & preview steps
1. Compare against base: `git diff 6d9b52ea2b6156798438d7affc75abfe089cb558..HEAD --stat` and confirm only `sethiway-history.js`, `tests/test_sw10_resume_logic.cjs`, `tests/test_sw10_resume.py` and `PROGRESS.md` changed.
2. Run offline checks: `node --check sethiway-history.js && node tests/test_sw10_resume_logic.cjs && node tests/test-sethistock-company-drivers.cjs && python3 tests/test_sw10_resume.py`.
3. Manual preview: serve locally (`python3 -m http.server 8000`), open `http://127.0.0.1:8000/sethistock.html?ticker=MSFT#valuation` at `390 px` and `1440 px`, analyse `AAPL`, confirm the address bar preserves `#valuation` with `?ticker=AAPL`, refresh, then open `index.html` and click Continue to confirm `AAPL` reopens.

---

## SW-23 • Confirmed-Only SethiStock History Writes • 21 December 2026

- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-23`
- **Output branch**: `gemini/sw-23-confirmed-resume`
- **Tested base SHA**: `bf3c3a7c17017bcc59d4380ed845d63c5ad57152` (`gemini/sw-10-resume`)
- **Reference evidence**: `SW-19` (`gemini/sw-19-resume-date` at `4e78bc39f1e328ffe6e94e748c90c95779e3233e`, findings `M-L2` and `M-L5`)
- **Synthetic fixture source**: `tests/fixtures/sw01-msft-fixtures.json` with in-memory `AAPL` and `NVDA` fixtures, deterministic UTC timestamps (`2026-12-15T18:01:00.000Z` seed, `2026-12-20T18:00:00.000Z` return, `2026-12-20T18:05:00.000Z` `MSFT` success), mocked Supabase REST `/rest/v1/sethistock_public_snapshots` and full interception of external hosts.

### Queue selection & baseline check
- Fetched `origin/overnight/sethiway-pilot` (`69c0094fa469e2173d9e3fb2f7965bb08427face`) and read `AGENTS.md`, `BACKLOG.md` and `REVIEW.md`.
- Checked remote `gemini/*` branches: `SW-23` (`gemini/sw-23-confirmed-resume`) had no remote branch and was the first eligible `Ready for Gemini` item in order.
- Baseline reproduction against unmodified `sethiway-history.js` confirmed three premature writes on script load:
  - With `AAPL` (`#valuation`, `updatedAt: 1797357660000`) saved, loading `?ticker=FAILCO#comparisons` immediately overwrote storage to `sethistock.html?ticker=FAILCO#comparisons` at `1797789600000`.
  - On first visit (empty storage), loading `?ticker=FAILCO#valuation` immediately created `sethistock.html?ticker=FAILCO#valuation` at `1797789600000`.
  - With `AAPL` saved at `1797357660000`, loading `?ticker=AAPL&source=card#valuation` immediately overwrote `updatedAt` to `1797789600000`.

### What changed
- Updated `sethiway-history.js` (4 lines changed; no other app files modified):
  - Guarded `saveDestination()` on `sethistock.html` with `if (page === 'sethistock.html' && !sanitiseTicker(overrideTicker)) return;` so load, `hashchange` and `popstate` never write or refresh `sethiwayLastDestination` without a confirmed analysed ticker.
  - Skipped the eager initial `saveDestination()` call when `page === 'sethistock.html'`, leaving immediate save behaviour on `sethimacro.html`, `sethiportfolio.html` and `sethiquant.html` untouched.
- Updated `tests/test_sw10_resume_logic.cjs` only on the four assertions that previously expected eager writes on `sethistock.html` before `sethistock:analysis-ready` (tests 1, 2, 3 and 5).
- Added dedicated `SW-23` regression tests:
  - `tests/sw23/test_sw23_confirmed_resume_logic.cjs` (7 Node VM suites).
  - `tests/sw23/test_sw23_confirmed_resume.py` (Playwright Chromium across `390×844` mobile and `1440×900` desktop).

### Verification evidence (local synthetic fixtures only)
1. **Syntax & Node checks**:
   - `node --check sethiway-history.js` — passed.
   - `python3 -m py_compile tests/sw23/test_sw23_confirmed_resume.py` — passed.
   - `node tests/sw23/test_sw23_confirmed_resume_logic.cjs` — `SW-23 Node confirmed resume checks passed (7 suites).` Verified:
     1. With `AAPL` saved, loading `?ticker=FAILCO#comparisons`, failing snapshot/quote/partial events, `hashchange` (`#key-metrics`), `popstate` (`#extra`) and refresh make zero `localStorage.setItem` calls and preserve the exact raw JSON string (destination + `updatedAt`). `index.html` Continue still returns `AAPL`.
     2. Return load to saved `AAPL` URL with failed live analysis preserves original `updatedAt` (`M-L2`); `updatedAt` advances only once `sethistock:analysis-ready` fires.
     3. First failed visit (`?ticker=FAILCO#valuation`) and bare `sethistock.html#comparisons` create no stock shortcut across `hashchange`, `popstate` and refresh (`M-L5`).
     4. Subsequent successful `MSFT` after failed `FAILCO` stores exact `href` (`sethistock.html?ticker=MSFT&source=card#key-metrics`), label (`SethiStock · MSFT · Key Metrics`) and `updatedAt`, and later fragment changes preserve `MSFT`.
     5. Late older results (`MSFT` seq 1 while `FAILCO` seq 2 is latest, `NVDA` seq 3 after `GOOGL` seq 4, unsequenced/duplicate/malformed events and stale sequence behind `window.__sethiStockAnalysisSequence`) are ignored.
     6. Blocked `localStorage` (`throw`, `getter-throw`, `missing`) and blocked `history.replaceState` (`throw`, `getter-throw`, `missing`) fail safely with URL sync / storage preserved as expected.
     7. `sethimacro.html`, `sethiportfolio.html` and `sethiquant.html` retain immediate load and `hashchange` saving; `index.html` writes nothing.
   - `node tests/test_sw10_resume_logic.cjs` — `SW-10 Node resume history logic checks passed (9 suites).`
   - `node tests/test-sethistock-company-drivers.cjs` — `Phase 3E Company Drivers regression checks passed.`
2. **Playwright Chromium verification**:
   - `python3 tests/sw23/test_sw23_confirmed_resume.py` — `SW-23 Playwright verification passed (2 / 2 viewports).` (`390×844` and `1440×900`, `0` unexpected external requests, `0` console/page errors on standard flows):
     - `AAPL` seed preserved byte-for-byte across failing `FAILCO`, `hashchange` (`#key-metrics`), refresh and keyboard `Enter` Continue from `index.html`.
     - `AAPL` seed preserved byte-for-byte across failing `FAILSNAP` with a mocked Supabase REST snapshot (`/rest/v1/sethistock_public_snapshots`) and across return visit to `AAPL` when only the cached snapshot responds (`M-L2`).
     - Late `NVDA` results ignored both before confirmation (`AAPL` preserved) and after `MSFT` succeeds (`MSFT`, `#valuation` and `T_MSFT_READY` preserved).
     - First failed `FAILCO` visit creates no `sethiwayLastDestination` entry and keeps `#hub-continue` hidden on `index.html`; subsequent successful `MSFT` search via keyboard `Enter` saves `sethistock.html?ticker=MSFT#comparisons` with exact `T_MSFT_READY` timestamp.
     - Blocked `localStorage` keeps switching and URL sync working with `0` errors originating in `sethiway-history.js` (and `3` pre-existing `SecurityError`s from unguarded `sethistock.html` `sethiway_visitor_id` reads, unchanged on this base).
     - `sethimacro.html#inflation-rates` (plus `hashchange` to `#currencies`), `sethiportfolio.html#exposure` and `sethiquant.html#section-var` continue saving immediately with `0` `sethiway-history.js` errors and `0` unexpected external requests.
   - `python3 tests/test_sw10_resume.py` — `SW-10 Playwright verification passed (2 / 2 viewports).` (`390×844` and `1440×900`).

### Unresolved limitations & untested behaviour
- **Offline CDN stubs in Playwright**: `cdn.tailwindcss.com`, `cdn.plot.ly` and `cdn.jsdelivr.net` are stubbed locally inside `tests/sw23/test_sw23_confirmed_resume.py` and `tests/test_sw10_resume.py`; real Tailwind layout, native Plotly `2.27.0` rendering, live backend responses and authenticated sessions remain unverified here.
- **Pre-existing unguarded storage reads in `sethistock.html` on this base**: Under blocked `localStorage`, `sethistock.html` still emits `3` `SecurityError` `pageerror` events from unguarded `sethiway_visitor_id` reads (separate branch `SW-18` addresses those on a newer base). `sethistock.html` was not modified to respect `SW-23` scope.
- **Cache-busting query untouched**: `sethistock.html` line `2770` still loads `sethiway-history.js?v=stock4h4`; left untouched because `SW-23` limits changes to history code, dedicated regression tests and `PROGRESS.md`.
- **Related `SW-19` items intentionally out of scope**: `index.html` Continue visit date display (`M-L1`), cached quote timestamp masking and labels (`M-L3a`–`d`, `M-L4a`–`b`), future timestamp clamping (`M-L4c`–`d`, tracked under `SW-25`) and failed second-search cached ticker divergence (`B6`) were not modified.
- **Untested**: cross-tab `storage` events and combined behaviour alongside `SW-07` (`Clear` control), `SW-18` (guarded visitor ID storage) and `SW-20`/`SW-21` stock previews. Running the *unmodified* `SW-10` `tests/test_sw10_resume_logic.cjs` from `bf3c3a7c` against this fix fails on the four assertions that previously expected eager writes on `sethistock.html` load.

### Independent review & preview steps (local only — do not merge/deploy)
1. Compare against base: `git diff bf3c3a7c17017bcc59d4380ed845d63c5ad57152..HEAD --stat` and confirm only `sethiway-history.js`, `tests/test_sw10_resume_logic.cjs`, `tests/sw23/test_sw23_confirmed_resume_logic.cjs`, `tests/sw23/test_sw23_confirmed_resume.py` and `PROGRESS.md` changed.
2. Run offline checks: `node --check sethiway-history.js && node tests/sw23/test_sw23_confirmed_resume_logic.cjs && node tests/test_sw10_resume_logic.cjs && node tests/test-sethistock-company-drivers.cjs && python3 tests/sw23/test_sw23_confirmed_resume.py && python3 tests/test_sw10_resume.py`.
3. Manual preview: serve locally (`python3 -m http.server 8000`), seed `AAPL` in `sethiwayLastDestination`, open `http://127.0.0.1:8000/sethistock.html?ticker=FAILCO#comparisons` at `390 px` and `1440 px` (blocking or failing the ticker API), change fragment to `#key-metrics`, refresh and confirm `localStorage` retains the exact `AAPL` entry and timestamp; then search `MSFT` with a working response and confirm `sethistock.html?ticker=MSFT#key-metrics` and the new timestamp save.

