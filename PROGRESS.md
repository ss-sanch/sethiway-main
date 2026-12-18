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

## SW-09 • Homepage tool actions & plain-English page titles • 18 December 2026

- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-09`
- **Output branch**: `gemini/sw-09-labels`
- **Tested base SHA**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Synthetic fixture source**: `tests/fixtures/sw09-labels-fixtures.json` (synthetic autocomplete, MSFT/AAPL quote/stock/chart, macro and SethiPortfolio payloads; zero production data touched)

### What changed
- **Homepage tool card actions & Command Palette (`index.html`)**:
  - Replaced jargon CTAs (`Launch Dashboard`, `Launch Application`, `Unlock Vault`, `Launch Terminal`) with consistent plain-English verb-led actions matching each card's role and fitting cleanly on one line down to `320 px`:
    - `SETHIMACRO.` (`sethimacro.html`): `Explore the economy →` (`title="Open SethiMacro"`)
    - `SETHISTOCK.` (`sethistock.html`): `Research a company →` (`title="Open SethiStock"`)
    - `SETHIPORTFOLIO.` (`sethiportfolio.html`): `Track a portfolio →` (`title="Open SethiPortfolio"`)
    - `SETHIQUANT.` (`sethiquant.html`): `Test portfolio risk →` (`title="Open SethiQuant"`)
  - Added explicit `focus-visible` outline classes to all four primary CTAs, preserved all 16 card links (`4` CTAs + `12` sub-links), brand banners and `Live` badges, and adjusted `SETHIPORTFOLIO.` responsive banner sizing (`text-[22px] md:text-2xl xl:text-[22px] min-[1400px]:text-[26px] 2xl:text-3xl`) so `Live` is never clipped at `640 px` or `1280 px` while keeping `1440 px` and banner heights (`72 px` mobile, `88 px` desktop) aligned.
  - Updated the four top-level `platformCommands` descriptions and search keywords in Command Palette (`Economy and macro research`, `Company research and valuation`, `Portfolio tracking and performance`, `Risk analysis and strategy testing`) while preserving all 19 `href`s and legacy search terms, and restored focus to the opener element when closing `#command-palette`.
  - Kept `#hub-continue` and surrounding markup untouched so `SW-09` stays cleanly separated from `SW-07`.
- **Consistent plain-English page `<title>` tags**:
  - `sethimacro.html`: `SethiMacro | Economy & Macro Research` (was `SethiMacro | Global Terminal`)
  - `sethistock.html`: `SethiStock | Company Research & Valuation` (was `SethiStock | Proprietary Analytics`)
  - `sethiportfolio.html`: `SethiPortfolio | Portfolio Tracking & Performance` (was `SethiPortfolio | Investment Journal`)
  - `sethiquant.html`: `SethiQuant | Risk Analysis & Strategy Testing` (was `SethiQuant | Quantitative Engine`)
  - `terms.html`: `Terms of Service | SethiWay` (fixed mislabelled `Privacy Policy | Sethiway`)
  - `privacy.html`: `Privacy Policy | SethiWay` (standardised `SethiWay` casing)
  - `admin.html`: `SethiWay Admin | Owner Dashboard` (was `Sethiway | Telemetry Command Center`)
- **Tests & fixtures**: Added `tests/fixtures/sw09-labels-fixtures.json`, `tests/test_sw09_labels_logic.cjs` and `tests/test_sw09_labels.py`.

### Verification evidence
1. **Syntax & Node checks**:
   - `node tests/test_sw09_labels_logic.cjs` — `SW-09 Node label, page title, link and Command Palette checks passed.` (validates inline `<script>` syntax on `index.html` and all four tool pages, all 11 `<title>` tags, all 4 CTA verbs/titles, all 12 sub-links, all fragment target IDs across `index.html` and `platformCommands`, and Command Palette VM search filtering).
   - `node tests/test-sethistock-company-drivers.cjs` — `Phase 3E Company Drivers regression checks passed.`
2. **Playwright Chromium verification (`python3 tests/test_sw09_labels.py`)** — `SW-09 Playwright verification passed (7 / 7 scenarios).` (`0` console errors, `0` page errors, `0` blocked external requests):
   - `mobile_320` (`320×844`): `0 px` horizontal overflow, single-line CTAs (`44 px` height), zero clipping, Command Palette opens with `0 px` overflow.
   - `mobile_390` (`390×844`): `0 px` overflow, single-line CTAs (`44 px`), full `22`-step keyboard `Tab` sequence across Quick Launch, all 4 tool cards and the 3 examples, Command Palette (`Ctrl+K`, plain-English queries, `Escape` focus restore, `MSFT` navigation), Quick Launch error/autocomplete/`AAPL` submit, and all 4 tool card navigations verifying updated `document.title`.
   - `tablet_640` (`640×900`) & `tablet_768` (`768×900`): `0 px` overflow, 2-column row and CTA top/bottom alignment verified (`SETHIPORTFOLIO.` + `Live` unclipped).
   - `desktop_1280` (`1280×900`) & `desktop_1440` (`1440×900`): `0 px` overflow, all 4 cards and 4 CTAs aligned (`44 px` height, identical top/bottom/banner height), `22`-step `Tab` order, Command Palette + Quick Launch search links, all 4 tool `<title>` checks and all 5 secondary page `<title>` checks (`privacy.html`, `terms.html`, `admin.html`, `account.html`, `sethiportfolio-admin.html`).
   - `missing_cdn_fallback_390`: aborting Tailwind CDN still leaves all four homepage tool CTAs visible and labelled cleanly without page errors.
   - Visual inspection completed on `320×844`, `390×844` and `1440×900` screenshots stored in the conversation scratch directory (not committed).

### Unresolved limitations & untested behaviour
- **Offline CDN & live backend stubs**: `cdn.tailwindcss.com`, `cdn.plot.ly`, `cdn.jsdelivr.net` and Google Fonts are unreachable in this sandbox, so `tests/test_sw09_labels.py` fulfilled them with local Tailwind CSS, Plotly and guest Supabase stubs (plus an SRI attribute strip harness for mocked `cdn.jsdelivr.net` in `sethiway-members.js`) and synthetic JSON fixtures. Live Tailwind JIT output and live backend responses remain untested until previewed with network access; `tests/test_sw01_price_chart.py` calls `route.continue_()` on `cdn.tailwindcss.com` / `cdn.plot.ly` and is therefore unavailable offline.

### Independent review & preview steps
1. Compare against base: `git diff 6d9b52ea2b6156798438d7affc75abfe089cb558..HEAD --stat` and verify only `index.html`, `sethimacro.html`, `sethistock.html`, `sethiportfolio.html`, `sethiquant.html`, `terms.html`, `privacy.html`, `admin.html`, `tests/fixtures/sw09-labels-fixtures.json`, `tests/test_sw09_labels_logic.cjs`, `tests/test_sw09_labels.py` and `PROGRESS.md` changed.
2. Run offline checks: `node tests/test_sw09_labels_logic.cjs && node tests/test-sethistock-company-drivers.cjs && python3 tests/test_sw09_labels.py`.
3. Visual preview with live CDNs: serve the branch locally (`python3 -m http.server 8000`) and open `http://127.0.0.1:8000/index.html` at `320 px`, `390 px`, `1280 px` and `1440 px`. Confirm the four card actions (`Explore the economy →`, `Research a company →`, `Track a portfolio →`, `Test portfolio risk →`) stay single-line and aligned, test `Tab` order and `Ctrl+K` / `Search platform`, and click through each tool plus `Privacy` / `Terms` to verify the browser tab titles.

