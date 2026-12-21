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

## SW-19 • SUBMITTED • 21 December 2026
- **Task ID**: `SW-19`
- **Status**: **SUBMITTED**
- **Output branch**: `gemini/sw-19-resume-date`
- **Tested base SHA**: `bf3c3a7c17017bcc59d4380ed845d63c5ad57152` (`gemini/sw-10-resume`)
- **Changed files** (no app edits):
  - `tests/sw19/test_sw19_resume_date_logic.cjs` (5 Node VM suites extracting exact functions from `index.html`, `sethistock.html` and `sethiway-history.js`)
  - `tests/sw19/test_sw19_resume_date.py` (12 Playwright Chromium scenarios across `390×844` mobile and `1440×900` desktop with deterministic clock, mocked Supabase REST `/rest/v1/sethistock_public_snapshots`, and 100% external traffic interception)
  - `SW-19.md` (returning-visitor comparison matrix and 12 recorded mismatch findings)
  - `PROGRESS.md`

### Queue selection
- Checked `origin/overnight/sethiway-pilot` (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`) and remote `gemini/*` branches:
  - `SW-16` (`gemini/sw-16-import` at `46689f30cbf2aac4eb4b9dfde17435bba70a3548`) is `SUBMITTED (Revision 1)` awaiting review — skipped.
  - `SW-22` (`gemini/sw-22-narrow` at `e7a1512e5d5964a6450c044dc2c2a1d08cc1225c`) is `SUBMITTED` awaiting review — skipped.
  - `SW-18` (`gemini/sw-18-storage` at `c5522efcaa0ac7c93d23dbc9cd733107c2486d7d`) is `SUBMITTED` (under 6 hours old) awaiting review — skipped.
  - `SW-19` (`gemini/sw-19-resume-date`) had no remote branch and was selected as the first eligible `Ready for Gemini` item.

### Verification evidence (synthetic fixtures only, offline)
- **Fixture source**: `tests/fixtures/sw01-msft-fixtures.json` with in-memory `AAPL` and `GOOGL` clones and deterministic UTC clock (`2026-12-10` old quote, `2026-12-15` initial visit, `2026-12-19` newer analysis, `2026-12-20` return visit).
- `node tests/sw19/test_sw19_resume_date_logic.cjs` — **5 / 5 suites PASS**, recording **11 mismatches** (`M-L1`–`M-L5`).
- `python3 tests/sw19/test_sw19_resume_date.py` — **12 / 12 scenarios PASS** (`390×844` and `1440×900`), `0` unexpected external requests, `0` page errors, `0` console errors (excluding expected HTTP `500` resource failures).
- Key mismatches recorded in `SW-19.md` without editing app files:
  - `index.html` `Continue` discards and hides `updatedAt` (no visit date shown).
  - `sethiway-history.js:134` overwrites `updatedAt` on return load before analysis succeeds (and writes failed direct URL loads immediately).
  - `hydrateCachedSnapshot()` chooses the newest timestamp across quote/chart/analysis, masking a 10-day-old `quote_updated_at` behind a 1-day-old `analysis_updated_at` (`"Cached · 1d ago · updating"`).
  - `#market-data-label` remains `"Live Market Data"` during cached hydration and after failed uncached second searches.
  - `setMarketDataStatus('cached-fallback')` drops cached quote age completely (`"Cached data"`), and `live` shows no quote timestamp.
  - Absent/malformed timestamps are silently omitted (`"Cached · updating"` / `"Cached data"`); future timestamps clamp to `"just now"` (and future `updatedAt` passes `Continue`).
  - Failed second search with cached `AAPL` snapshot (`5d ago`) displays `AAPL` `$225.10` (`"Cached data"`, age dropped) while URL stays `?ticker=MSFT` and `Continue` reloads `MSFT`.
- Private screenshots captured outside the repo (`sw19_mobile_390_b1_continue.png`, `sw19_mobile_390_b3_cached_masked.png`, `sw19_desktop_1440_b6_failed_second_snapshot.png`) were reviewed locally (no PNGs committed).
- Regression checks (base untouched):
  - `node tests/test_sw10_resume_logic.cjs` — **9 / 9 suites PASS**
  - `python3 tests/test_sw10_resume.py` — **2 / 2 viewports PASS**

### Unresolved limitations & untested behaviour
- Real Tailwind CSS (`cdn.tailwindcss.com`), native Plotly `2.27.0` (`cdn.plot.ly`), Supabase JS (`cdn.jsdelivr.net`), live backend timestamps and authenticated member sessions are stubbed/intercepted offline and remain unverified here.
- Other SethiWay tools, cross-tab `storage` events, and combined `SW-07` (`Clear`) / `SW-18` (guarded visitor ID storage) branches were not tested on this isolated `SW-10` base.
- Harmless `BrokenPipeError` traceback from Python `SimpleHTTPRequestHandler` was observed when Chromium aborted a local asset read during fast navigation; it did not affect test results.
- No app code, `main`, or management files (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`) were modified; no merges or deployments performed.

### Preview & review steps (local only — do not merge/deploy)
1. Checkout `gemini/sw-19-resume-date` and check `git diff bf3c3a7c17017bcc59d4380ed845d63c5ad57152..HEAD --stat` shows only `tests/sw19/test_sw19_resume_date_logic.cjs`, `tests/sw19/test_sw19_resume_date.py`, `SW-19.md` and `PROGRESS.md`.
2. Run `node tests/sw19/test_sw19_resume_date_logic.cjs` and `python3 tests/sw19/test_sw19_resume_date.py`.
3. Read `SW-19.md` for the full comparison matrix and line-referenced mismatches.
