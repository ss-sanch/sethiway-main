# SW-33 Progress · SethiPortfolio sortable open positions

## SW-33 · SUBMITTED

- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-33-holdings`
- **Pinned base SHA:** `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` (`main` at assignment base)
- **Management ref read:** `overnight/sethiway-pilot` at `5d103cade09719dcb6f6f9ec98a41401c2dd2c7c`
- **Changed paths:**
  - `sethiportfolio.html`
  - `tests/sw33/test_sw33_logic.cjs`
  - `tests/sw33/test_sw33_holdings_sort.py`
  - `PROGRESS.md`

### Summary of changes

- Made the Open positions `Weight` and `Return` column headings sortable using native `<button type="button">` controls inside `<th scope="col" aria-sort="...">`, with `scope="col"` added across all six column headings.
- Implemented a three-state sort cycle (`default → descending → ascending → default`) plus a compact inline `Sorted by … · Reset order` bar that appears only while a non-default sort is active and returns focus to the previously active sort button when reset.
- Added a polite live region (`#holdings-sort-status`) announcing sort changes and noting when unavailable values appear last.
- Sorted a shallow index-paired copy (`entries`) so `snapshot.holdings` / `portfolioSnapshot.holdings` is never mutated or reordered, and left `weights-chart`, `#largest-position` (`holdings[0]`), `#holdings-count`, `#portfolio-value`, `#total-return` and all financial calculations unchanged.
- Stopped zero-substitution for missing/blank/non-finite numeric values inside the Open positions table (`finiteHoldingNumber`), rendering `—` with visually hidden `Unavailable` text in neutral grey instead of `+0.00%` or `£0.00`, and placing unavailable values strictly last in both ascending and descending sorts.
- Preserved numeric tie-breaking by source index, exact numeric sorting (including fractional weights and negative returns), genuine zero (`0`) sorted between negative and positive values, SethiStock links, HTML escaping of holding names/symbols, search filtering, clearing search, row expansion/collapse, and active sort persistence across in-page data refreshes (`showPortfolioData`).
- Contained visually hidden fallback labels inside `.holdings-unavailable` (`position: relative; display: inline-block;`) and `.holdings-table-scroll` (`position: relative;`) after 320 px Playwright testing caught `position: absolute` inside `<td>` expanding `document.documentElement.scrollWidth` to 640 px.
- Disabled both sort buttons and hid `#holdings-sort-meta` when holdings are empty or initial core loading fails without saved data.

### Tests run and results (offline synthetic fixtures only)

1. **`node tests/sw33/test_sw33_logic.cjs`** — **PASS**
   - Validated inline `<script>` syntax with `vm.Script`.
   - Verified `finiteHoldingNumber` accepts `0`, negatives and numeric strings, and returns `null` for `null`, `undefined`, `''`, `'   '`, `NaN`, `±Infinity`, booleans, objects, arrays and `'N/A'`.
   - Verified HTML escaping (`&`, `<`, `>`, `"`, `'`).
   - Verified default order, Weight/Return ascending and descending order, fractional precision (`12.504` vs `12.501`), stable ties (`TIE1` before `TIE2`), negatives, genuine `0` vs unavailable values strictly last, and frozen source immutability.

2. **`python3 tests/sw33/test_sw33_holdings_sort.py`** (headless Chromium, `127.0.0.1` server, external requests intercepted, zero live network calls) — **PASS**
   - Tested baseline (`a3079e0196cfd2ca05afdd69acc8982d3f4608f9:sethiportfolio.html`) and updated `sethiportfolio.html` with identical synthetic 8-holding fixture at **320, 390 and 1440 CSS px**:
     - Baseline confirmed identical default row order (`TIE1`, `MISS1`, `NEGBIG`, `ZERO`, `TIE2`, `BRK.B`, `NEGSM`, `BLANK`), `#largest-position` (`TIE1 · 12.50%`), `#holdings-count` (`8 positions`), `#portfolio-value` (`£112,500`), `#total-return` (`+12.50%`) and pie values.
     - Baseline rendered `MISS1` and `BLANK` returns as `+0.00%`; SW-33 renders `—` with `holdings-sr-only` `"Unavailable"` and neutral `text-gray-500`.
     - Zero console/page errors across all widths; zero unexpected external requests.
     - Page horizontal overflow (`scrollWidth - innerWidth`): **0 px** at 320, 390 and 1440 px in both default and sorted states (table scrolls inside `.overflow-x-auto`: 361–421 px internal scroll at 320 px, 291–351 px at 390 px, 0 px at 1440 px).
     - Sort button dimensions: **44 px** height at 320 and 390 px; **36 px** height at 1440 px.
     - Contrast ratio against `#f9fafb` table header background: **7.25:1** default (`rgb(71, 85, 105)`), **6.41:1** active (`rgb(29, 78, 216)`).
     - `thead` height: 64.5 px at 320/390 px (matches baseline 64.5 px); 48.5 px default / 64.5 px when `BRK.B` long name widens column 1 and wraps `Unrealised P&L` at 1440 px (baseline 44.5 px default).
     - Verified keyboard activation (`Enter` → descending, `Space` → ascending, `Enter` → default), `Reset order` focus restoration to the previous sort button, polite status announcements, expansion/collapse while sorted, search filtering and clearing search while sorted, non-matching search, HTML escaping with `sethistock.html?ticker=...&source=portfolio` links, unchanged `portfolioSnapshot.holdings` order, zero `weights-chart` Plotly redraws on sort, in-page refresh re-applying active sort (and resetting to the refreshed source order), direct `renderHoldings` with unavailable `weight_pct`, full reload reset, empty holdings, core load error fallback and blocked `localStorage`.
   - Private screenshots inspected locally at 320, 390 and 1440 px (kept outside Git).

### Limitations and untested areas

- **Offline CDN substitutes:** Tailwind CSS (`cdn.tailwindcss.com`) and Plotly (`cdn.plot.ly`) are unavailable offline, so `tests/sw33/test_sw33_holdings_sort.py` injects minimal transparent stand-ins covering Open positions layout utilities and a recording Plotly stub. Exact visual rendering (spacing, underline resets, borders, sticky header layering and real pie chart output) with live Tailwind and Plotly has **not** been verified here.
- **Live API and account journeys:** No live portfolio API requests, real member sign-ins or production data were used. In-page refresh was exercised by calling `showPortfolioData` with synthetic refreshed data after initial mocked fetch.
- **Screen-reader audio & touch hardware:** `scope="col"`, `aria-sort`, `aria-live="polite"` and sr-only fallback labels were verified in the DOM, not tested with assistive technology (VoiceOver/NVDA) or physical touch devices.
- **Known out-of-scope baseline items observed:**
  - `sethiportfolio.html` still picks `#largest-position` from `holdings[0]` (separate SW-17 branch not present on `main` at `a3079e0`).
  - `Unrealised P&L` header wraps to two lines at 1440 px when a very long holding name widens the first column.
  - Non-sortable header labels remain `text-gray-400` on `bg-gray-50` as in the base page.
  - Reconcile with `main` (which has moved past `a3079e0`) and any overlapping `sethiportfolio.html` submissions (e.g. SW-28, SW-37, SW-38) before integration.

### Preview steps

1. Check out `gemini/sw-33-holdings`.
2. Run offline logic and browser verification:
   ```bash
   node tests/sw33/test_sw33_logic.cjs
   python3 tests/sw33/test_sw33_holdings_sort.py
   ```
   (Optionally pass `--screenshots /tmp/sw33_shots` to inspect private captures.)
3. In a connected preview with Tailwind/Plotly and fixture or staging data, open `sethiportfolio.html#holdings`:
   - Confirm default order, `Show all` toggle and `Largest Position` match the source payload.
   - Use mouse and keyboard (`Tab`, `Enter`, `Space`) on `Weight` and `Return` to cycle high-to-low, low-to-high and default; confirm `Reset order` restores default order and returns focus.
   - Search for a subset matching ties or unavailable values, change sort, clear search, expand/collapse, and refresh data.
   - Verify SethiStock links and confirm no page overflow at 320, 390 and 1440 px.

## SW-33 Revision 1 · SUBMITTED

- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-33-holdings`
- **Previous branch head:** `389619699bf790a2be4334406f7b061e24f00902`
- **Pinned branch base SHA:** `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`
- **Compatible integration target verified:** `1c4208e25c953b20fa197594e3bfaa92e5d46230` (`main`)
- **Management ref read:** `overnight/sethiway-pilot` at `955d0358419debe123376ceae1a9cb1e4dea7a42`
- **Changed paths:**
  - `sethiportfolio.html`
  - `tests/sw33/test_sw33_logic.cjs`
  - `tests/sw33/test_sw33_holdings_sort.py`
  - `PROGRESS.md`

### Revision changes

- Added `formatLargestPositionText(largest)` using `finiteHoldingNumber(largest.weight_pct)` and guarded `Array.isArray(snapshot?.holdings)` in `renderHoldings(snapshot)`, so a first holding (`holdings[0]`) with `null`, blank, or non-finite `weight_pct` renders `${symbol} · —` instead of throwing `TypeError` at `largest.weight_pct.toFixed` before `renderHoldingsRows(false)` executes. Finite weights (including `0`) and empty holdings (`Cash`) keep the exact baseline text and calculations.
- Added scoped `html[data-theme="dark"]` colour overrides for `.holdings-sort-button`, `.holdings-sort-meta`, and `.holdings-sort-reset` so light mode is unchanged and dark mode on `1c4208e25c953b20fa197594e3bfaa92e5d46230` maintains accessible contrast.
- Expanded `tests/sw33/test_sw33_logic.cjs` and `tests/sw33/test_sw33_holdings_sort.py` to test null-first holding weights (`holdings[0].weight_pct === null`) and all-missing holdings alongside zero, ties, negative returns, keyboard sorting, search, expansion, reset/focus return, and refresh without altering source order or calculations.

### Tests run and results (offline synthetic fixtures only)

1. **`node tests/sw33/test_sw33_logic.cjs`** — **PASS**
   - Verified `formatLargestPositionText` (`undefined`/`null` → `Cash`, `null`/`undefined`/`NaN`/`'   '` → `SYMBOL · —`, `0` → `ZERO · 0.00%`, `12.5` → `TIE1 · 12.50%`), null-first weight sorting, all-missing holdings preserving source order in both directions, ties, negatives, zero vs unavailable, escaping, and frozen source immutability.
2. **`python3 tests/sw33/test_sw33_holdings_sort.py`** — **PASS**
   - Verified at **320, 390 and 1440 CSS px** with zero console/page errors, zero horizontal page overflow (`overflowPx: 0`), 44 px mobile / 36 px desktop sort targets, ≥ 4.5:1 button contrast (`7.25:1` default, `6.41:1` active), null-first `renderHoldings` (`WNULL1 · —`, enabled sort buttons, keyboard Weight/Return sorting, search, expansion, reset, unchanged `holdings` order), all-missing `renderHoldings` (`M1 · —`, `—` across all rows, source order preserved under Weight/Return asc/desc), plus baseline comparison, in-page refresh, reload, empty, error, and blocked `localStorage`.
3. **Scratch patch application & Light/Dark Playwright check on `1c4208e25c953b20fa197594e3bfaa92e5d46230`** — **PASS**
   - `git diff a3079e0196cfd2ca05afdd69acc8982d3f4608f9 -- sethiportfolio.html` applied cleanly (`5/5` hunks) to `1c4208e25c953b20fa197594e3bfaa92e5d46230`.
   - `node tests/sw33/test_sw33_logic.cjs` passed against the patched `1c4208e25c953b20fa197594e3bfaa92e5d46230` HTML.
   - Offline Chromium Playwright checks at **320, 390 and 1440 CSS px** in both **Light** (`7.25:1` default, `6.41:1` active) and **Dark** (`8.93:1` at 320/390 and `6.20:1` at 1440 default, `8.28:1` active) themes passed with `0 px` page overflow, zero errors, keyboard sorting, and null-first `renderHoldings`.

### Untested areas

- Same offline Tailwind/Plotly CDN stand-ins, synthetic-only portfolio data, and unverified screen-reader audio / physical touch hardware as noted above.

### Preview steps

1. Check out `gemini/sw-33-holdings` (or apply the `a3079e0196cfd2ca05afdd69acc8982d3f4608f9..HEAD` `sethiportfolio.html` diff onto `1c4208e25c953b20fa197594e3bfaa92e5d46230`).
2. Run `node tests/sw33/test_sw33_logic.cjs` and `python3 tests/sw33/test_sw33_holdings_sort.py`.
