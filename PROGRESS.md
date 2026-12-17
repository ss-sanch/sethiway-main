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

## SW-07 • Homepage Continue shortcut with last visit date • 17 December 2026
- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-07`
- **Output branch**: `gemini/sw-07-continue`
- **Tested base SHA**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Scope & constraints**: App changes confined strictly to `#hub-continue` and its inline logic in `index.html`, alongside synthetic fixtures (`tests/fixtures/sw07-continue-fixtures.json`), Node tests (`tests/test_sw07_continue_logic.cjs`), Playwright browser tests (`tests/test_sw07_continue.py`), and `PROGRESS.md`. No changes to `main`, management files (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`), `sethiway-history.js`, tool card CTAs/titles (`SW-09`), valuation/risk calculations, backend services, or live accounts. Zero new tracking added (`index.html` reads only existing `localStorage['sethiwayLastDestination']`).
- **Environment**: Python 3.12.16, Playwright headless Chromium (`chromium-1255`), Node.js v22.23.5. Public CDNs (`cdn.tailwindcss.com`, `cdn.plot.ly`, `cdn.jsdelivr.net`) cannot resolve in this sandbox (`curl` exit `6`).
- **Commands executed (latest post-edit run)**:
  - `node tests/test_sw07_continue_logic.cjs` (exit `0`; `SW-07 Node Continue shortcut logic checks passed (1 inline script parsed, all edge cases verified).`)
  - `node tests/test-sethistock-company-drivers.cjs` (exit `0`; `Phase 3E Company Drivers regression checks passed.`)
  - `python3 tests/test_sw07_continue.py --screenshot-dir <scratch>/sw07_shots --json-out <scratch>/sw07_results.json` (exit `0`; `SW-07 Playwright verification passed (11 / 11 scenarios).`)
- **Fixture source (synthetic mock data)**: `tests/fixtures/sw07-continue-fixtures.json` — synthetic `sethiwayLastDestination` entries (valid `MSFT`, ISO `AAPL`, `VWRP.L#price-chart`, `%5EGSPC`, `SethiMacro`, missing/null/empty/invalid/impossible/zero/negative/overflow/future/expired dates, unsafe `javascript:`/`admin` hrefs, missing label) and synthetic `MSFT`/`AAPL` market responses. All non-local hosts are intercepted locally via Playwright `context.route` (`0` production requests, `0` telemetry calls from `index.html`, `0` unexpected external requests).

### Summary of changes (`SW-07`)
1. **Last visit date & visit-time vs price-time distinction (`index.html`)**:
   - Updated `#hub-continue` to display `Last visited <time id="hub-continue-visit-time" datetime="...">DD Mon YYYY, HH:MM UTC</time> · Visit time only (not price time)` using UK English `en-GB` UTC formatting (`formatLastVisitDate`) and `aria-describedby="hub-continue-visit"` on `#hub-continue-link`.
   - Added `flex-wrap`, `max-w-full min-w-0`, and visible `focus-visible` outlines on `#hub-continue-link` and `#hub-continue-clear`, plus `[hidden] { display: none !important; }` and `.sr-only` CSS fallbacks so hidden states work even without external Tailwind CSS.
2. **First-visit hiding, strict date/href validation & Clear history (`index.html`)**:
   - Added native `hidden` attribute on `#hub-continue` and reset `href`, label, and `<time>` attributes whenever `sethiwayLastDestination` is absent (first visit), malformed, expired (`>= 30 days`), future-skewed (`> 5 min`), invalid (`null`, `""`, `"not-a-date"`, `"2026-02-30"`, `0`, `-1`, `1e20`, `NaN`, `Infinity`), or uses a non-tool/unsafe `href`.
   - Added `#hub-continue-clear` (`Clear history`) button that removes only `sethiwayLastDestination` (leaving `sethiWatchlist` intact), hides `#hub-continue`, announces `"Continue history cleared."` via `#hub-continue-status` (`aria-live="polite"`), and moves keyboard focus cleanly to `#launcher-ticker`.
   - Synced `#hub-continue` on `pageshow` (browser Back navigation / bfcache) and `storage` events (including `event.key === null` for `localStorage.clear()`).

### Actual results (`320×844`, `390×844` mobile & `1440×900` desktop)
| Scenario | Viewports | Highlights verified | Status |
| --- | --- | --- | --- |
| `first_visit_hidden` | `320`, `390`, `1440` | `#hub-continue` hidden (`hidden=true`, `display: none`, `href="#"`), `0` backend/telemetry calls, `0 px` page overflow (`390`/`1440`) & card inside `320 px` | **PASS** |
| `missing_tailwind_native_hidden` | `390` | With `cdn.tailwindcss.com` aborted, native `[hidden]` keeps `#hub-continue` `display: none` on first visit and after `Clear history`; `0` JS page errors | **PASS** |
| `end_to_end_ticker_link` | `390`, `1440` | Clicking `Research Microsoft` writes `sethiwayLastDestination`; `page.go_back()` (`pageshow`) immediately shows `SethiStock · MSFT`, `href="sethistock.html?ticker=MSFT"`, `Last visited ... UTC · Visit time only (not price time)`; launching `AAPL` updates to `sethistock.html?ticker=AAPL&source=hub`; `Tab` + `Enter` opens `AAPL` on SethiStock; `0 px` overflow | **PASS** |
| `keyboard_clear_history` | `320`, `390`, `1440` | Both `Watchlist` and `Continue` wrap cleanly without clipping or overlap (`0 px` overflow); `Tab` to `#hub-continue-clear` + `Enter` removes only `sethiwayLastDestination`, preserves `sethiWatchlist`, announces clearance, focuses `#launcher-ticker`, persists across reload | **PASS** |
| `missing_invalid_dates_and_hrefs` | `390`, `1440` | `14` cases (missing/null/empty/invalid/impossible/zero/negative/overflow/future/expired dates, `javascript:` & admin hrefs, missing label, malformed JSON) stay hidden with `0` `"Invalid Date"`/`"1970"` text, `0` dialogs, `0` errors | **PASS** |

- **Visual inspection**: Inspected captured `first_visit_390.png`, `continue_msft_390.png`, `continue_msft_1440.png`, `continue_watchlist_320.png`, `continue_watchlist_1440.png`, and `cleared_390.png`; `#hub-continue` wraps neatly with zero clipping, overlap, or horizontal overflow.

### Unresolved limitations & untested behaviour
- **Live external CDNs (unavailable in sandbox)**: `cdn.tailwindcss.com`, `cdn.plot.ly`, and `cdn.jsdelivr.net` do not resolve here (`curl` exit `6`). Browser checks used local Tailwind CSS, Plotly SVG, and Supabase client stubs; full styled rendering against the live Tailwind Play CDN remains untested in this environment.
- **In-page ticker switching inside SethiStock**: Because `sethiway-history.js` was intentionally left untouched (`No new tracking` / `using existing local history`), navigating to `sethistock.html?ticker=MSFT` updates `sethiwayLastDestination`, whereas switching tickers purely in-page inside `sethistock.html` without changing the URL query/hash keeps the URL's original ticker in existing local history.
- **Live backend & member sessions**: Real Render APIs and authenticated Supabase watchlists were not exercised (`0` live writes, synthetic fixtures only).

### Independent review & preview steps
1. Compare branch against base (`git diff --stat 6d9b52ea2b6156798438d7affc75abfe089cb558..HEAD`): confirm changes are confined to `index.html`, `tests/fixtures/sw07-continue-fixtures.json`, `tests/test_sw07_continue_logic.cjs`, `tests/test_sw07_continue.py`, and `PROGRESS.md`.
2. Run offline verification locally:
   - `node tests/test_sw07_continue_logic.cjs` (expect exit `0`)
   - `node tests/test-sethistock-company-drivers.cjs` (expect exit `0`)
   - `python3 tests/test_sw07_continue.py` (expect `11 / 11` PASS, exit `0`)
3. Local manual preview (`python3 -m http.server 8000` with CDN access, at `320 px`, `390 px`, and `1440 px`):
   - Clear site storage and open `http://127.0.0.1:8000/index.html`: confirm the Continue row is hidden on first visit.
   - Click `Research Microsoft` (`sethistock.html?ticker=MSFT`), then press browser Back (or revisit `index.html`): confirm `Continue: SethiStock · MSFT →`, `Last visited ... UTC · Visit time only (not price time)`, and `Clear history` appear cleanly.
   - Press `Tab` to focus `SethiStock · MSFT →` and press `Enter` to confirm `MSFT` opens; return and `Tab` to `Clear history` + `Enter` to confirm history clears and focus moves to Quick Launch.

