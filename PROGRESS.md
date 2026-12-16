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

## SW-04 • Visitor watchlist & workspace action replacing public admin dead end • 16 December 2026
- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-04`
- **Output branch**: `gemini/sw-04-visitor`
- **Tested base SHA**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Scope & constraints**: Edits confined to the SethiStock action area in `sethistock.html`, synthetic fixtures (`tests/fixtures/sw04-visitor-fixtures.json`), browser tests (`tests/test_sw04_visitor_action.py`), and `PROGRESS.md`. No changes to `main`, management files (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`), `sethiportfolio-admin.html`, `sethiway-members.js`, backend services, valuation/risk calculations, or live accounts.
- **Environment**: Python 3.12.16, Playwright Chromium (`chromium-1255`, headless), Node.js v22.23.5. Public CDNs (`cdn.tailwindcss.com`, `cdn.plot.ly`, `cdn.jsdelivr.net`) do not resolve in this sandbox (`curl` exit `6`).
- **Commands executed (post-edit)**:
  - Inline `<script>` VM parse check on `sethistock.html`: `Inline scripts parsed OK: 2` (exit `0`)
  - `node --check sethiway-members.js && node --check sethistock-financial-history.js && node --check sethistock-ui-stability.js` (exit `0`)
  - `node tests/test-sethistock-company-drivers.cjs`: `Phase 3E Company Drivers regression checks passed.` (exit `0`)
  - `python3 tests/test_sw04_visitor_action.py --screenshot-dir <scratch>/sw04_shots --json-out <scratch>/sw04_results.json` (exit `0`; `7 / 7` browser checks passed across `390×844` and `1440×900`, `0` unexpected Supabase/production requests, `0` page errors)
- **Fixture source (synthetic mock data)**: `tests/fixtures/sw04-visitor-fixtures.json` — synthetic `MSFT` and `AAPL` market responses plus synthetic member (`visitor.fixture@example.test`, `sethiway_is_owner: false`, initial watchlist `["NVDA"]`) and owner (`owner.fixture@example.test`, `sethiway_is_owner: true`) fixtures. All non-local hosts are intercepted locally via Playwright `context.route` (`0` real account writes; `0` production API requests).

### Summary of changes (`SW-04`)
1. **Replaced public `＋ Add to Portfolio` dead end with `Watchlist & Workspace` visitor action (`sethistock.html`)**:
   - Kept `#watchlist-btn` (`☆ Save` / `★ Saved`, `aria-pressed`, dynamic `aria-label`) as the single Save toggle in the action row (no duplicate Save button).
   - Replaced the public `＋ Add to Portfolio` button with `#visitor-watchlist-btn` (`Watchlist & Workspace`, `aria-expanded`, `aria-controls="visitor-watchlist-panel"`), opening an inline `#visitor-watchlist-panel` disclosure in the action area.
   - Inside `#visitor-watchlist-panel`, guests see `Browser watchlist` status, saved ticker chips, `Sign in to My Workspace →` (`account.html`), `View SethiPortfolio` (`sethiportfolio.html#portfolio-watchlist-ribbon`), and `Cancel`; signed-in visitors see `Account watchlist` status and `Open My Workspace →` (`account.html`).
   - Toggle/Save live-updates the open panel; `Cancel` and `Escape` close `#visitor-watchlist-panel` and restore focus to `#visitor-watchlist-btn` with zero writes and zero navigation.
2. **Ticker switch reset & owner-access preservation (`sethistock.html`)**:
   - `sethistock:analysis-start` closes any open `#visitor-watchlist-panel`, clears `#stock-watchlist-status`, and refreshes `#watchlist-btn` / `#visitor-watchlist-btn` labels immediately on ticker switches, while `#visitor-panel-chips` lets visitors switch back to saved tickers directly.
   - Preserved `#owner-portfolio-btn` (`＋ Add to Portfolio` -> `sethiportfolio-admin.html?action=buy&ticker=<TICKER>&source=sethistock`) strictly hidden (`hidden` attribute + `.hidden` class + `isOwnerAccount` guard) unless `window.SethiWayMembers.session` is active and `client.rpc('sethiway_is_owner')` confirms `true`; signing out immediately hides owner access again.

### Actual results (`390×844` mobile and `1440×900` desktop)
| Scenario | Viewport | Highlights verified | Status |
| --- | --- | --- | --- |
| `guest_cancel_switch_mobile_390` | 390×844 | Owner button hidden; 1 Save button; keyboard `Enter` opens panel & focuses title; `Cancel` & `Escape` restore focus with `0` storage writes; `☆ Save` writes `["MSFT"]` to `localStorage`; panel live-updates on unsave/resave; `MSFT` -> `AAPL` closes panel and clears stale `MSFT` state; chip click loads `MSFT`; action-card overflow `0 px` | **PASS** |
| `guest_cancel_switch_desktop_1440` | 1440×900 | Same assertions as above plus `0 px` page horizontal overflow | **PASS** |
| `signed_in_member_mobile_390` | 390×844 | Owner button stays hidden (`sethiway_is_owner: false`); Save writes only to mocked `sethiway_member_watchlist` (`[{"ticker": "MSFT"}]`, `guestStorage=null`); panel shows `Account watchlist`, `Open My Workspace →`, `["NVDA", "MSFT"]`; error displays & clears on `AAPL` switch; action-card overflow `0 px` | **PASS** |
| `signed_in_member_desktop_1440` | 1440×900 | Same assertions as above plus `0 px` page horizontal overflow | **PASS** |
| `owner_access_mobile_390` | 390×844 | Mocked owner (`sethiway_is_owner: true`) sees `#owner-portfolio-btn` within viewport (`0 px` action-card overflow); `SIGNED_OUT` hides it immediately; clicking navigates to `sethiportfolio-admin.html?action=buy&ticker=MSFT&source=sethistock` | **PASS** |
| `owner_access_desktop_1440` | 1440×900 | Same assertions as above plus `0 px` page horizontal overflow | **PASS** |
| `missing_tailwind_native_hidden_mobile_390` | 390×844 | With `cdn.tailwindcss.com` aborted, native `[hidden]` keeps `#owner-portfolio-btn` and `#visitor-watchlist-panel` `display: none` before open and after `Cancel` | **PASS** |

- **Visual inspection**: Inspected captured `390×844` and `1440×900` screenshots for guest, signed-in member, and owner states; action buttons and `#visitor-watchlist-panel` render clearly without clipping or overlap.

### Unresolved limitations & unavailable checks
- **Live external CDNs (unavailable in sandbox)**: `cdn.tailwindcss.com`, `cdn.plot.ly`, `cdn.jsdelivr.net` (`@supabase/supabase-js`), and Google Fonts could not resolve in this sandbox (`curl` exit `6`). Browser verification used test-only Tailwind CSS, Plotly SVG, and SRI-stripped `window.supabase` mocks in `tests/test_sw04_visitor_action.py`. Styled full-page rendering with live Tailwind CSS (including `#comparisons` / `#key-metrics` below the action area at `390 px`, where the minimal test stub showed `+7 px` document overflow outside the `0 px` action card) and live Supabase Auth/RLS remain unverified in this environment.
- **Real accounts & live APIs**: No real Supabase sign-in, real watchlist rows, or live `sethiportfolio-admin.html` unlock were exercised, per pilot rules.
- **Note on base `sethistock.html` missing Plotly**: Aborting `cdn.plot.ly` completely without a stub raises `Plotly is not defined` inside `drawPriceChart()` (already present on the base branch; outside SW-04 scope).

### Preview & independent review steps
1. Compare branch against base (`git diff --stat 6d9b52ea2b6156798438d7affc75abfe089cb558..HEAD`): confirm edits are confined to `sethistock.html` (action area), `tests/fixtures/sw04-visitor-fixtures.json`, `tests/test_sw04_visitor_action.py`, and `PROGRESS.md`.
2. Run offline verification:
   - `python3 tests/test_sw04_visitor_action.py` (expect `7 / 7` PASS, exit `0`)
   - `node tests/test-sethistock-company-drivers.cjs` (expect exit `0`)
3. Local manual preview (`python3 -m http.server 8000` with CDN access):
   - Open `http://127.0.0.1:8000/sethistock.html?ticker=MSFT` at `390 px` and `1440 px` as a guest: confirm `＋ Add to Portfolio` is absent, click `☆ Save`, open `Watchlist & Workspace`, verify `Browser watchlist` + `MSFT` chip + `Sign in to My Workspace →`, test `Cancel` and `Escape`, then switch to `AAPL` to verify reset.
   - Sign in as a non-owner member (or stub `sethiway_is_owner` `false`): confirm `＋ Add to Portfolio` remains hidden and `Account watchlist` shows `Open My Workspace →`.
   - Sign in as the site owner (`sethiway_is_owner` `true`): confirm `＋ Add to Portfolio` appears and opens `sethiportfolio-admin.html?action=buy&ticker=MSFT&source=sethistock`.

