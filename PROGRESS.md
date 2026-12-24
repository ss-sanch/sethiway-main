# PROGRESS · SW-32

## SW-32 • SUBMITTED • 24 December 2026

- **Task ID**: SW-32
- **Status**: **SUBMITTED**
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-32-macro-charts`
- **Pinned base SHA**: `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` (`main`)
- **Queue selection note**: Fetched `overnight/sethiway-pilot` (`7d3a367529fa0d2b12279dd14e0395191c8b5ca4`) and read `AGENTS.md`, `BACKLOG.md`, `REVIEW.md`, and `DESIGN.md`. `SW-27` (`9185087`), `SW-28` (`813281f`), `SW-52` (`3f341ed`), `SW-53` (`8b95862`), `SW-54` (`28c1d57`), `SW-55` (`5d3761b`), `SW-36` (`d8c605d`), `SW-37` (`873145a`, marked `SUBMITTED` in its remote `PROGRESS.md` on 24 December 2026 despite the older board note), and `SW-58` (`d51418d`) are already submitted with no revision requested. `SW-32` had no remote output branch and was the first eligible `Ready for Gemini` item.

### Changed paths

- `sethimacro.html`
- `tests/sw32/fixtures.cjs`
- `tests/sw32/test_sw32_logic.cjs`
- `tests/sw32/test_sw32_browser.py`
- `tests/sw32/results/baseline-browser.json`
- `tests/sw32/results/verify-browser.json`
- `PROGRESS.md`

No changes were made to `main`, management files, `sethiway-header.css`, `sethiway-members.js`, `sethiway-history.js`, `tool-navigation.js`, the Global Macro Calendar (`renderTimelineNode` / timeline markup reserved for `SW-55`), the `Sethi<span>Macro</span>` title accent (`SW-38`), telemetry, accounts, secrets, or live data. All underlying series intersections and indicator calculations (`deriveMacroRegime`, `macroSeriesStats`, `commonUnemploymentStat`, `average`) remain unchanged.

### Summary of changes

1. **Vertically centred subsection headers & clean phone stacking**: Added scoped `.macro-pillar-header` and `.macro-pillar-title` styles across all five pillar subsections (`#job-market`, `#inflation-rates`, `#gdp-output`, `#currencies`, `#pillar-commodities`). On `>=1024 px` screens, headings sit in a consistent aligned column vertically centred beside each AI synthesis panel both collapsed and after `Read more` / `Show less`; on phones (`<1024 px`), headings stack cleanly above the panel. Converted nested sub-card `<h2>` tags inside `#macro-intelligence` and AI panel `<h4>` tags to `<h3>` to keep one `<h2>` per section with no skipped heading levels, bumped micro-text inside `#macro-intelligence`, standardised `USD/JPY` card border to `border-gray-200`, and corrected `Awaiting labor market analysis...` to UK English (`labour`) and `gdp` to `GDP`.
2. **Removed small grey metric boxes & duplicated labels**: Replaced the bordered grey boxes (`bg-gray-50 border-gray-200 rounded-lg px-2.5 py-1.5`) rendered by `upsertMetricStrip()` with plain, borderless `.macro-metric-summary` text rows (`13 px` tabular numerals, readable `#101d31` / `#536478` contrast) placed directly above `.macro-chart-plot-wrap`. Removed repeated labels such as `· aligned` (kept once in `#unemp-freshness` alongside country latest dates and lag caveats), `Wages`, `Openings`, `YoY`, `Index`, `Broad USD`, `GBP/USD`, `EUR/USD`, `USD/JPY`, `WTI`, `Gold`, `HY OAS`, and `10Y–2Y`.
3. **Aligned adjacent plots, legends & cards**: Made every chart card a flex column (`.macro-chart-card`) with `.macro-chart-plot-wrap` pushed to a uniform baseline and matched `.macro-chart-note` slot heights across sibling rows (`Global Unemployment` ↔ `US Wage Growth`, `JOLTS` ↔ `Nonfarm Payrolls`, and the `Inflation, Rates & Yields` rows). Standardised Plotly margins and centred horizontal legends (`layoutBase`: `t:38 r:18 l:48 b:38`, `layoutInflation`: `t:48 r:18 l:54 b:38`, `layoutCommodities`: `t:38 r:18 l:56 b:38`, `layoutMini`: `t:10 r:12 l:44 b:26`, `legend: { orientation: 'h', x: 0.5, xanchor: 'center', y: 1.02, yanchor: 'bottom' }`, `{ displayModeBar: false, responsive: true }`), shortened verbose legend labels (`10Y Breakeven`, `PPI`, `US/UK/EU GDP`), and added a debounced resize handler calling `Plotly.Plots.resize`.
4. **Grouped Labour & Inflation period controls (zero live requests)**: Added accessible `Chart period` button groups (`1Y`, `3Y`, `5Y`, `All`, defaulting to `All`) in `#job-market` and `#inflation-rates` using `role="group"`, `aria-pressed`, `>=36 px` touch height, SethiWay action blue `#2563eb` active state, and visible `focus-visible` outlines. Switching periods filters in-memory data via `sliceSeriesByPeriod()` (UTC calendar years with leap-year clamping) without making network requests, preserves exact 3-way unemployment alignment, keeps headline latest figures unchanged, updates visible date-window notes, and notes clearly that Term Structure is a `Today vs 1 year ago` snapshot.
5. **Keyboard access, missing data & cached warnings**: Added `type="button"`, descriptive `aria-label`s, `.macro-info-btn` sizing/focus rings on pillar chart and AI disclaimer buttons, contextual `aria-label` updates in `toggleMacroInsight()`, and `Escape`-key close plus trigger focus restoration in `toggleModal()`. Guarded all missing/empty series (including empty `Term_Structure`, fixing a crash in the baseline) with calm `.macro-chart-empty` `role="status"` messages and cleared stale metric strips. Preserved `window.__macroSnapshotTimestamp` across background refresh and offline fallback so `#macro-data-status` displays `Cached · 2h ago · live refresh unavailable` rather than dropping the age or claiming `Live data`, unlocked the dashboard when all requests fail, and cleared stuck `.animate-pulse` spinners in section AI boxes when AI fetches fail.

### Tests run & results

All checks used offline synthetic fixtures under `tests/sw32/` with zero live network requests.

1. **Offline Node VM logic suite (`node tests/sw32/test_sw32_logic.cjs`)**:
   - Baseline (`a3079e0`, `--baseline`): `2/10 PASS, 8 FAIL`.
   - Verify (`SW-32`): **`10/10 PASS, 0 FAIL`** (exit `0`).
2. **Offline Playwright Chromium suite (`python3 tests/sw32/test_sw32_browser.py --executable-path /usr/bin/google-chrome`)**:
   - Baseline (`a3079e0`, `--mode baseline`): `12/28 PASS, 16 FAIL` (`tests/sw32/results/baseline-browser.json`).
   - Verify (`SW-32`, `--mode verify`): **`28/28 PASS, 0 FAIL`** (`tests/sw32/results/verify-browser.json`, exit `0`).

### Before / after measurements

| Check | Baseline (`a3079e0`) | After (`SW-32`) |
| --- | --- | --- |
| Small grey boxes in chart metric strips (`320/390/1280/1440 px`) | `34` | `0` |
| Pillar heading vertical centre delta (`1280/1440 px`, collapsed) | `44.3 px` max | `0 px` max |
| Pillar heading vertical centre delta (`1280/1440 px`, after `Read more`) | `78.4 px` max | `0 px` max |
| Phone heading stacking (`320/390 px`) | PASS (all 5 stacked) | PASS (all 5 stacked) |
| `chart-unemp` vs `chart-wages` plot box (`1280/1440 px`) | `topDelta=38.5 px`, `bottomDelta=38.5 px`, `marginMatch=false` | `topDelta=0 px`, `bottomDelta=0 px`, `marginMatch=true` |
| `chart-jolts` vs `chart-nfp` plot box (`1280/1440 px`) | `0 px`, `marginMatch=true` | `0 px`, `marginMatch=true` |
| Inflation sibling pairs (`cb-rates`↔`spreads`↔`inflation`, `real-yields`↔`yield-spread`) | Not uniformly aligned | `0 px` top/bottom/height delta, `marginMatch=true` |
| Clipped Plotly legends (`1280/1440 px`, stub renderer) | `5` charts (`unemp`, `cb-rates`, `spreads`, `inflation`, `real-yields`) | `0` charts |
| Horizontal overflow (`320/390/1280/1440 px`, stub CSS) | `0 px` | `0 px` |
| Keyboard period switching (`Labour 1Y/All`, `Inflation 3Y`) | Controls absent | PASS (`unemp1Y=13`, `unempAll=69`, `cpi3Y=37`, `0` extra requests) |
| Info modal keyboard (`Enter` / `Escape` / focus restore) | Not verified | PASS (`open=true`, `closed=true`, `focusReturned=true`) |
| Missing data (`390×844`) | Crash (`reading 'length'`), stuck behind `opacity-30` | PASS (clean empty states, `0` page errors) |
| Cached warning (`1440×900`, snapshot `2h` old, API `503`) | `Partial data. Some figures are cached.` (age lost) | `Cached · 2h ago · live refresh unavailable` (`0` page errors) |

### Limitations, offline substitutes & untested areas

- **Offline substitutes**: `cdn.tailwindcss.com` was replaced with a minimal local CSS utility stub and `cdn.plot.ly/plotly-2.24.1.min.js` was replaced with a deterministic SVG plot/margin/legend recording stub; all other external hosts were aborted. Overflow (`0 px`), legend clipping, and rendered spacing reflect substitute styling and SVG bounds, **not** genuine Tailwind CDN output or real Plotly `2.24.1` text/tick rendering (`SW-06` / `SW-14` remain pending real local assets).
- **Untested**: Real Render API payloads and cold starts, real Plotly multi-line legend wrapping on narrow phones, Safari/iOS/Firefox, dark mode (`SW-43`), Global Macro Calendar interactions (`SW-55`), and integrated branch builds combining `SW-32`, `SW-38`, `SW-42`/`SW-43`, `SW-53`, and `SW-55`.
- **Out-of-scope follow-up notes**:
  - KPI info buttons (top 5 cards) and modal close buttons (outside keyboard `Escape`) retain original markup without extra `aria-label` refactoring; consider updating alongside `SW-45`.
  - Footer text still reads `Sethiway` and `sethimacro.html` still loads `sethiway-history.js` / telemetry without blocked-storage `try/catch` (left untouched to stay scoped to `SW-32`).
  - Reconcile `sethimacro.html` carefully with `SW-55` (calendar), `SW-53` (consistency copy), `SW-38` (Macro red title accent), and `SW-42`/`SW-43` (header/appearance) before integration.

### Preview steps

1. Check out `gemini/sw-32-macro-charts` (base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`).
2. Run offline Node logic tests:
   - `node tests/sw32/test_sw32_logic.cjs` (expect `10/10 PASS, 0 FAIL`)
   - `node tests/sw32/test_sw32_logic.cjs --baseline` (expect `2/10 PASS, 8 FAIL`)
3. Run offline Playwright verification:
   - `python3 tests/sw32/test_sw32_browser.py --mode verify --executable-path /usr/bin/google-chrome` (expect `28/28 PASS, 0 FAIL`)
   - `python3 tests/sw32/test_sw32_browser.py --mode baseline --executable-path /usr/bin/google-chrome` (expect `12/28 PASS, 16 FAIL`)
   - Remove temporary `tests/sw32/results/_site_*` folders after local preview if created.
4. Inspect `tests/sw32/results/baseline-browser.json` and `tests/sw32/results/verify-browser.json` for full per-viewport measurements.
