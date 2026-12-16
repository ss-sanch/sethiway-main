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

## SW-05 • SethiStock to Market Risk Lab handoff • 16 December 2026
- **Submission status**: `SUBMITTED`
- **Task ID**: `SW-05`
- **Output branch**: `gemini/sw-05-risk`
- **Tested base SHA**: `6d9b52ea2b6156798438d7affc75abfe089cb558` (`gemini/sw-01b-mobile`)
- **Scope & constraints**: Edits confined to `sethistock.html` (validated ticker handoff & separate `Test risk` link), `sethiquant.html` (explicit-request hypothetical example prefill, non-overwrite portfolio protection, live 100% weight check & submit validation), synthetic fixtures (`tests/fixtures/sw05-risk-fixtures.json`), unit & browser tests (`tests/test_sw05_risk_logic.cjs`, `tests/test_sw05_risk_handoff.py`), and `PROGRESS.md`. No changes to `main`, management files (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`), valuation/risk calculation formulas, backend services, accounts, credentials, or live data.
- **Environment**: Python 3.12.16, Playwright headless Chromium (`chromium-1255`), Node.js v22.23.5. Public CDNs (`cdn.tailwindcss.com`, `cdn.plot.ly`, `cdn.jsdelivr.net`) cannot resolve in this sandbox (`curl` unreachable).
- **Commands executed (latest post-edit run)**:
  - Inline `<script>` VM parse check on `sethistock.html` & `sethiquant.html`: `sethistock.html: 2 inline script(s) parsed OK`, `sethiquant.html: 1 inline script(s) parsed OK` (exit `0`)
  - `node tests/test_sw05_risk_logic.cjs`: `SW-05 Node ticker validation & Risk Lab prefill checks passed.` (exit `0`)
  - `node tests/test-sethistock-company-drivers.cjs`: `Phase 3E Company Drivers regression checks passed.` (exit `0`)
  - `python3 tests/test_sw05_risk_handoff.py --screenshot-dir <scratch>/sw05_shots --json-out <scratch>/sw05_results.json`: `SW-05 Playwright verification passed (13 / 13 scenarios).` (exit `0`, `0` unexpected external requests, `0` page errors)
- **Fixture source (synthetic mock data)**: `tests/fixtures/sw05-risk-fixtures.json` — synthetic `MSFT` and `AAPL` quotes/analysis/charts, synthetic `fundamental` portfolio holdings (`NVDA 42.75%`, `AMZN 28.5%`, `VWRP.L 23.75%`, `5%` cash), synthetic risk-free rate, and synthetic `/api/quant/risk/portfolio` output. All non-local hosts are intercepted locally via Playwright `context.route`.

### Summary of changes (`SW-05`)
1. **Separate `Test risk` link & validated ticker handoff (`sethistock.html`)**:
   - Added `#test-risk-link` (`<a id="test-risk-link" href="sethiquant.html#section-var" hidden>Test risk</a>`) beside the SethiStock analysis header actions (`☆ Save`, `＋ Add to Portfolio`), removing `xl:flex-nowrap` so action pills wrap cleanly without horizontal overflow.
   - Added `isValidStockTicker`, `isAcceptableStockQuery`, `buildMarketRiskLabHref`, and `setValidatedRiskTicker` guards:
     - Empty/whitespace and unacceptable queries are stopped before API requests and hide `#test-risk-link`.
     - `#test-risk-link` resets on `analysis-start` and is only revealed with `sethiquant.html?ticker=<VALID_TICKER>#section-var` (passing only the validated ticker) after a snapshot, quote, or stock analysis settles with a valid ticker and positive price/stats for the active `analysisSequence`.
     - Searching `"Apple"` resolves via the response to `AAPL` (never passing `"Apple"`), and failed `404` searches leave `#test-risk-link` hidden.
2. **Explicit-request hypothetical prefill & existing-portfolio protection (`sethiquant.html`)**:
   - Strictly validates any `?ticker=` query parameter against `/^(?=.*[A-Z0-9])[A-Z0-9.\-^=]{1,20}$/`. Empty or invalid URL tickers are safely ignored with a non-destructive notice and leave positions untouched.
   - Prefills a clearly labelled hypothetical example (`Hypothetical example · Not real holdings` badge in `#risk-prefill-banner`, e.g. `MSFT 25%, AAPL 25%, JPM 25%, GLD 25%` totalling `100%`, with a `Restore starter` button) **only** when explicitly requested via a valid `?ticker=` query and when no existing portfolio/positions are present. Hypothetical examples are never saved as user holdings and plain `sethiquant.html` never auto-prefills from browsing history.
   - Protects existing holdings from ever being overwritten across `?portfolio=<slug>&ticker=...` (including failed portfolio loads), clicked `Import SethiPortfolio`, imported Markowitz weights, and manual `#positions` edits persisted in per-tab `sessionStorage`.
   - Added live `#positions-weight-total` feedback (`Total: 100%` vs `must equal 100%`) and strict submit validation blocking invalid ticker syntax, duplicate tickers, missing/negative weights, `< 2` positions, or weights not summing to `100%`.

### Actual results (`390×844` mobile and `1440×900` desktop)
| Scenario | Viewport | Highlights verified | Status |
| --- | --- | --- | --- |
| `msft_handoff` | `390×844` & `1440×900` | `#test-risk-link` hidden initially; visible after `MSFT` analysis with `href="sethiquant.html?ticker=MSFT#section-var"`; `Tab` + `Enter` opens Market Risk Lab; clearly labelled hypothetical banner + `MSFT 25% / AAPL 25% / JPM 25% / GLD 25%` (`Total: 100%`); `0 px` overflow; `Run baseline analysis` posts `MSFT` with sum `1.0`; `Restore starter` resets cleanly | **PASS** |
| `company_switch` | `390×844` & `1440×900` | Searching `"Apple"` passes only resolved `AAPL`; switching to `NOTAREAL` (`404`) clears and hides `#test-risk-link` | **PASS** |
| `invalid_input` | `390×844` & `1440×900` | `INVALID!!!` and `<script>alert(1)</script>` blocked pre-API on `sethistock.html`; `?ticker=INVALID!!!` / `%3Cscript%3E` ignored safely on `sethiquant.html`; invalid position ticker blocked on submit with `0` API calls | **PASS** |
| `empty_input` | `390×844` & `1440×900` | `?ticker=` and whitespace `"   "` blocked (`0` stock API calls, clears prior `MSFT` link); normal `sethiquant.html` ignores `sethiwayLastDestination`; empty `?ticker=` and cleared rows blocked cleanly | **PASS** |
| `existing_portfolio` | `390×844` & `1440×900` | `?portfolio=fundamental&ticker=MSFT`, failed `?portfolio=broken&ticker=MSFT` (`503`), clicked `Import SethiPortfolio` -> `Test risk`, and manual `#ticker-0` edit (`TSLA`) -> `Test risk` all preserve holdings intact without overwriting | **PASS** |
| `weights_100` | `390×844` & `1440×900` | `115%` and `85%` totals update `#positions-weight-total` and block submit (`0` API calls); `40% / 20% / 20% / 20%` (`100%`) submits normalized weights summing to `1.0` | **PASS** |
| `missing_tailwind_hidden_390` | `390×844` | With `cdn.tailwindcss.com` aborted, native `[hidden]` keeps `#test-risk-link` and `#risk-prefill-banner` `display: none` | **PASS** |

- **Visual inspection**: Inspected captured `390×844` and `1440×900` screenshots for SethiStock `MSFT`, SethiQuant hypothetical `MSFT` prefill, and existing `SethiPortfolio` preservation; pills, banners, and position rows render cleanly without overlap or horizontal overflow.

### Unresolved limitations & untested behaviour
- **Live external CDNs (unavailable in sandbox)**: `cdn.tailwindcss.com`, `cdn.plot.ly`, and `cdn.jsdelivr.net` do not resolve in this sandbox, so Playwright checks used local CSS, Plotly SVG, and Supabase client stubs. Full styled page rendering with live Tailwind CSS and Plotly v2.32.0 remains untested here.
- **Live backend calculations & accounts**: Real Render API responses (`/api/stock/`, `/api/portfolio/fundamental`, `/api/quant/risk/portfolio`) and live Supabase snapshots were mocked with synthetic fixtures per pilot rules.
- **Cross-tab / real-account portfolio sync**: Existing-position protection uses URL `?portfolio=` and per-tab `sessionStorage` (`sethiway_risk_lab_positions_v1`); saved `account.html` paper portfolios are separate and were not auto-imported into Market Risk Lab.

### Preview & independent review steps
1. Compare branch against base (`git diff --stat 6d9b52ea2b6156798438d7affc75abfe089cb558..HEAD`): confirm changes are confined to `sethistock.html`, `sethiquant.html`, `tests/fixtures/sw05-risk-fixtures.json`, `tests/test_sw05_risk_logic.cjs`, `tests/test_sw05_risk_handoff.py`, and `PROGRESS.md`.
2. Run offline verification locally:
   - `node tests/test_sw05_risk_logic.cjs` (expect exit `0`)
   - `node tests/test-sethistock-company-drivers.cjs` (expect exit `0`)
   - `python3 tests/test_sw05_risk_handoff.py` (expect `13 / 13` PASS, exit `0`)
3. Local manual preview (`python3 -m http.server 8000` with CDN access):
   - Open `http://127.0.0.1:8000/sethistock.html`, search `MSFT`, confirm the `Test risk` link appears beside `Save` / `Add to Portfolio` and points to `sethiquant.html?ticker=MSFT#section-var`.
   - Click `Test risk` (or press `Tab` then `Enter`): confirm Market Risk Lab shows the `Hypothetical example · Not real holdings` banner with `MSFT` and weights totalling `100%`, test editing weights away from and back to `100%`, and click `Restore starter`.
   - Visit `http://127.0.0.1:8000/sethiquant.html?portfolio=fundamental&ticker=MSFT#section-var` (and `?ticker=INVALID!!!` / `?ticker=`) to confirm existing holdings are preserved and invalid/empty ticker inputs are ignored.
