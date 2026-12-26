# SW-31 Progress

- **ID:** SW-31
- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-31-valuation`
- **Pinned base SHA:** `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`
- **Date:** 26 December 2026 (UK)

## Queue selection

Fetched `overnight/sethiway-pilot` and read `AGENTS.md`, `BACKLOG.md`, `REVIEW.md` and `DESIGN.md`. All earlier eligible `gemini/` items (`SW-27`, `SW-28`, `SW-52`–`SW-55`, `SW-36`, `SW-37`, `SW-32`, `SW-38`, `SW-39`, `SW-40`, `SW-41`, `SW-44` and `SW-58`) already exist on remote branches with `SUBMITTED` status and no revision requested in `REVIEW.md`. `SW-42` and `SW-43` are ChatGPT-interactive (released), `SW-45`, `SW-49`, `SW-56` and `SW-59`–`SW-61` are on `HOLD`, and `SW-50` belongs to Kiro. **SW-31** was the first eligible unassigned `gemini/` item.

## Runtime architecture note

`sethiway-history.js` dynamically loads `sethistock-valuation-v2.js`, `sethistock-valuation-v2-polish.js`, `sethistock-valuation-v2-visual-polish.js`, `sethistock-valuation-v2-info-fix.js` and `sethistock-valuation-v2-lbo-polish.js`, which replace the static fallback `#valuation` HTML in `sethistock.html` with the Valuation 2.0 workbench at runtime. All changes therefore target the live Valuation 2.0 modules and scoped `stock-workspace.css` rules (leaving legacy `#valuation` markup and all financial calculations untouched).

## Changed paths

- `sethistock-valuation-v2.js` — Restructured the Valuation 2.0 workbench so assumptions sit beside DCF results (`Market-implied expectation`, `Exit Multiple DCF`, `Gordon Growth DCF` and `Scenario Valuation`) on wide screens and stack cleanly on mobile. Replaced the popup info button (`#valuation-info-btn`) and modal helper with one accessible `<details id="valuation-guide">` disclosure containing all six model explanations (including `#val-rate-note`). Added `Reset assumptions` (`#val-reset-btn`) with polite live-region announcement (`#val-reset-status`) restoring the ticker's seeded inputs plus `Exit Multiple`, `CoE` and `Rate × Exit`. Added `aria-pressed` state on toggle buttons, semantic CDN-independent classes on scenario/matrix elements, a graceful unavailable fallback message inside `#football-field` when Plotly is not loaded, and a `ResizeObserver` for `#football-field`. Preserved all inputs, units, warnings, IDs and calculation functions (`rateEngine`, `dcfValue`, `solveImpliedGrowth`, `scenarioSet`, `matrixValues`, `renderLBO`) unchanged.
- `sethistock-valuation-v2-polish.js` — Removed the inline `gridTemplateColumns = '1fr'` override so CSS controls the side-by-side/stacked layout. Wired `Standard`/`Advanced` controls (`aria-pressed`, `role="group"`), calmed the header data note (`Loaded data · no extra requests`), and adapted selectors to the SW-31 layout while retaining Standard-view defaults and `val-standard-rate` sync.
- `sethistock-valuation-v2-visual-polish.js` — Skipped inline right-stack/padding overrides when `data-sw31="1"` is present while keeping real-yield formatting and typography lift helpers.
- `sethistock-valuation-v2-info-fix.js` — Removed duplicate `#valuation-v2-info-modal` popup creation and kept a compatibility wrapper routing `open()`/`close()` to `#valuation-guide`.
- `sethistock-valuation-v2-lbo-polish.js` — Mounted the LBO Lab launcher into `.sw31-lbo-slot` below Sensitivity / Fair Value Range so `Scenario Valuation` stays inside the DCF results column. Replaced hardcoded inline `repeat(3, ...)` grid styles inside `#valuation-lbo-modal` with responsive classes to prevent narrow-screen overflow.
- `stock-workspace.css` — Added scoped `.stock-page #valuation[data-sw31="1"]` and `#valuation-lbo-modal` layout, disclosure, button, input, matrix, fallback and focus-visible rules independent of the Tailwind CDN. Uses existing `research.css` palette tokens (`--ink`, `--blue`, `--blue-deep`, `--line`, `--quiet`, `--wash`, `--type`).
- `sethistock.html` — Bumped `stock-workspace.css?v=compact1` to `?v=sw31` only.
- `sethiway-history.js` — Bumped `?v=` cache query strings on the five dynamically loaded valuation-v2 scripts to `?v=sw31` only.
- `tests/sw31/test_sw31_valuation.py` — Offline Playwright and `node --check` suite comparing the working branch against pinned base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` using synthetic fixtures only.
- `PROGRESS.md` — This submission record.

## Checks run (offline fixtures only)

Command:

```bash
python3 tests/sw31/test_sw31_valuation.py --screenshots /tmp/sw31-shots --json-out /tmp/sw31-report.json
```

Environment: `Google Chrome 158.0.8127.36`, `Node.js v22.23.5`, `Python 3.12.16`, `playwright 1.65.2`. All external hosts were intercepted or aborted offline (zero live market, macro or Supabase requests).

- **Syntax and static parity:** `node --check` passed on all six modified JS files (`sethistock-valuation-v2*.js` and `sethiway-history.js`). All six core calculation functions match the pinned base verbatim.
- **Browser suite result:** **PASS — 102 assertions, 0 failures**, `0` page errors, `0` unexpected console errors.
- **Exact parity vs pinned base (`a3079e0`) with synthetic Plotly capture stub:**
  - Standard default (`TESTCO`, `current_price=180`, `fcf=12B`, `shares=1B`, `ev_ebitda=9.4`): matched all inputs, outputs (`$131.92` Exit, `$173.31` Gordon, `10.8%` implied CAGR, `9.8% CoE`), all 3 scenarios, all 25 sensitivity cells and `Plotly.react` football-field trace/layout arguments verbatim.
  - Standard modified (`years=7`, `growth=12%`, `rate=11.0%`, `exit=16x`, `perp=3.0%`): matched verbatim (`$291.53` Exit, `$251.61` Gordon, `3.3%` implied CAGR).
  - Reset assumptions in Standard view (click and keyboard `Enter`): restored all seeded inputs and outputs to initial pinned base values, announced `"Valuation assumptions reset to starting values."` via `#val-reset-status`, and cleared the message on subsequent input.
  - Advanced view (`Reverse DCF`, `Gordon Growth`, `WACC`, `Rate × Growth`, changed rate-engine inputs): matched verbatim (`$145.30` Exit, `$180.00` Gordon, `10.4% WACC`). Reset in Advanced view restored seeded inputs plus `Exit Multiple`, `CoE` and `Rate × Exit`.
  - LBO Lab modal (`entry=12x`, `exit=15x`, `debt=60%`, `interest=6.5%`, `growth=9%`, `conv=60%`, `years=5`): matched verbatim (`29.7%` IRR, `3.67x` MoM, `$104.47B` exit debt, `$33.40B` debt paid); `Escape` closed the modal.
  - Zero-FCF warning (`FAILDCF`): `#dcf-warning` visible (`role="alert"`) and `N/A` outputs matched pinned base.
  - SethiMacro bridge (`Real_Yield: 2.2`): matched pinned base inputs and outputs.
  - Single disclosure (`#valuation-guide`): `0` `#valuation-info-btn`, `0` `#valuation-v2-info-modal`, `1` top-level `<details>`, visible `:focus-visible` outline, opens via `Enter`, shows all 6 topics including `#val-rate-note`, closes via `Space`, and `SethiStockValuationV2InfoFix.open()/close()` toggles it cleanly.

### Offline layout measurements (Tailwind and Plotly CDNs aborted)

| Width (CSS px) | Base `#valuation` overflow | SW-31 `#valuation` overflow | Base doc overflow | SW-31 doc overflow | Sensitivity inner scroll | LBO modal overflow | Layout (assumptions vs results) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `1440 × 900` | `0 px` | `0 px` | `0 px` | `0 px` | `0 px` | `0 px` | Side by side (`x=53..719` vs `x=735..1387`, `y=3151`) |
| `390 × 844` | `3 px` | `0 px` | `0 px` | `0 px` | `94 px` | `0 px` | Stacked (`y=7231..7660` above `y=7676..8332`) |
| `320 × 740` | `73 px` | `0 px` | `57 px` | `0 px` | `164 px` | `0 px` | Stacked (`y=7400..7851` above `y=7867..8597`) |

- Disclosure summary tap height: `44 px` across `320`, `390` and `1440 px`.
- `BIGVAL` high-price fixture (`$12,450`, `$980B` FCF): `0 px` `#valuation` overflow across `320`, `390` and `1440 px`.
- Offline chart fallback: `#football-field` displays `"Fair value range chart unavailable (charting library not loaded)."` at all three widths (pinned base left it empty).
- Private screenshots captured to `/tmp/sw31-shots/` and visually inspected at `1440`, `390` and `320 px` (Standard closed, disclosure open, Advanced `1440 px`, and LBO modal `390 px`); not committed.

## Limitations and untested areas

- **Real Tailwind CDN styling:** Aborted offline. Layout and typography above were verified using repository CSS alone (`research.css`, `stock-workspace.css`). Re-check spacing alongside live Tailwind CSS before release.
- **Real Plotly 2.27.0 rendering:** Aborted offline. Parity checks used a labelled synthetic capture stub (`PLOTLY_CAPTURE_STUB`) verifying identical `Plotly.react` arguments only; actual Plotly bar labels, red/blue marker lines, tooltips, responsive SVG ticks and `Plots.resize` visuals were not rendered.
- **Live APIs and macro bridge:** No live backend (`sethistock-api.onrender.com`), SethiMacro (`sethimacro.onrender.com`) or Supabase snapshot traffic was sent.
- **Non-valuation page elements:** Pre-existing page issues outside `#valuation` (such as legacy unmatched `</div>` at the end of DuPont ROE and unstyled non-valuation cards when Tailwind CDN is blocked) were left out of scope.
- **File overlaps for integration review:** `sethistock.html` (1-line CSS query bump) and `sethiway-history.js` (5-line JS query bump) overlap with other pending branches (`SW-23`, `SW-24`, `SW-25`, `SW-36`, `SW-38`, `SW-39`, `SW-40`, `SW-41`) and intervening `main` updates since `a3079e0`. `stock-workspace.css` overlaps with `SW-38`–`SW-41`. Reconcile query strings and scoped CSS rules before integration. No release approved.

## Preview steps

1. Check out `gemini/sw-31-valuation` and run the offline suite:
   ```bash
   python3 tests/sw31/test_sw31_valuation.py --screenshots /tmp/sw31-shots --json-out /tmp/sw31-report.json
   ```
2. Inspect `/tmp/sw31-shots/sw31-std-closed-1440.png`, `sw31-std-open-1440.png`, `sw31-adv-1440.png`, `sw31-std-closed-390.png`, `sw31-std-closed-320.png` and `sw31-lbo-390.png` (keep screenshots private).
3. In a local static server with synthetic data (no live writes), open `sethistock.html`, search a ticker, verify:
   - Assumptions sit beside DCF results at `1440 px` and stack above them at `390 px` / `320 px`.
   - `How these valuation models work` opens/closes via keyboard (`Enter` / `Space`) with zero popup info modals.
   - Change inputs in Standard and Advanced views, click `Reset assumptions`, and confirm values return to seeded starting points.
   - Open `LBO Lab`, inspect inputs/outputs at mobile width, and close with `Escape`.
