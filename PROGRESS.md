# SW-40 Progress

- **ID:** SW-40
- **Status:** SUBMITTED
- **Owner:** Gemini in Antigravity
- **Output branch:** `gemini/sw-40-watchlist-overflow`
- **Pinned base SHA:** `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`
- **Changed paths:**
  - `sethistock.html` (bumped `stock-workspace.css` cache query to `?v=compact2`; extended `#watchlist-ribbon` with `#watchlist-label`, `#watchlist-toggle-btn`, `#watchlist-drawer`, `#watchlist-drawer-title`, `#watchlist-drawer-count`, `#watchlist-drawer-close`, and `#watchlist-drawer-list`; replaced raw `innerHTML` chip rendering with safe DOM construction, CSS-pixel capacity measurement, CSS-zoom scale normalisation, `.is-compact` fallback, and keyboard/pointer/resize disclosure handling; moved layout state variables beside `let watchlist = []` to avoid TDZ errors on initial parse)
  - `stock-workspace.css` (added `position: relative` on `.stock-toolbar`; replaced `overflow-x: auto` and `scrollbar-width: thin` on `#watchlist-container` with `overflow: hidden` single-row fitting; styled `.watchlist-toggle`, `.watchlist-drawer`, `.watchlist-drawer__chip`, `.watchlist-sr-only`, `.is-empty`, and `.is-compact`; set unclipped focus rings and 44 px minimum chip height inside the mobile drawer; preserved existing blue palette and left title accent rules untouched)
  - `tests/sw40/test_sw40_watchlist.py` (offline Playwright and `node --check` verification suite comparing the pinned base snapshot against the working branch with synthetic data only)
  - `PROGRESS.md`

## Summary of change

Replaced the fixed-height horizontally scrolling watchlist strip and clipped chips in SethiStock with a single tidy row that measures available CSS width and shows only complete, unclipped tickers in saved order. When additional saved tickers do not fit, a `Show all (N)` disclosure button opens a floating `Saved watchlist (N)` panel (`#watchlist-drawer`) listing every ticker with wrapping chips, keyboard support (`Enter`/`Space`, `Tab`, `Escape` returning focus to `#watchlist-toggle-btn`, outside-click and `focusin` auto-close), and 44 px touch targets on mobile widths (`<=767px`).

Because the drawer is absolutely positioned and the toggle button locks its `min-width` to the collapsed `Show all (N)` width, opening/closing the drawer and saving/removing tickers cause zero layout jumps. All existing IDs (`#watchlist-ribbon`, `#watchlist-container`, `#watchlist-btn`, `#stock-watchlist-status`), `loadTicker()`, `toggleWatchlist()`, `updateWatchlistBtn()`, and `SethiWayMembers` integration are preserved.

## Checks run (offline fixtures only)

Command:

```bash
python3 tests/sw40/test_sw40_watchlist.py
```

Environment: Google Chrome `158.0.8127.36`, Python Playwright, Node.js (`node --check`). All external requests (Tailwind CDN, Plotly CDN, Supabase, Render API) were intercepted offline; API calls returned synthetic fixtures.

- **Result:** PASS — **359 assertions**, inline `<script>` syntax check PASS, `0` unexpected console errors (expected intercepted CDN `net::ERR_FAILED` messages filtered), `0` page errors.
- **Note on earlier runs caught during development:** The initial run caught a Temporal Dead Zone error (`watchlistResizeObserver` / `lastWatchlistRibbonWidth` declared after the initial `renderWatchlist()` call), fixed by moving them beside `let watchlist = []`. The second run caught `getBoundingClientRect()` scaling doubling `toggleBtn.style.minWidth` under CSS `zoom: 2`, fixed by normalising widths to CSS layout pixels using `clientWidth` and adding `.is-compact` when the label and `Show all (N)` cannot sit together.

### Baseline vs updated measurements

Synthetic 30-ticker fixture (`MSFT` .. `VOD.L`, `LONGEXAMPLETICKER123`).

| Viewport | Count | Baseline `scrollWidth / clientWidth` (clipped) | Updated visible / overflow | Updated `scrollWidth / clientWidth` (clipped) | Toolbar height (baseline -> updated) | Page overflow |
| --- | ---: | --- | --- | --- | --- | ---: |
| 320 × 740 | 0 | `0 / 0` (0) | 0 / 0 | `150 / 150` (0) | 91.2 -> 94.2 px | 0 px |
| 320 × 740 | 1 | `63 / 63` (0) | 1 / 0 | `61 / 61` (0) | 91.2 -> 94.2 px | 0 px |
| 320 × 740 | 12 | `708 / 167` (10) | 1 / 11 (`Show all (12)`) | `61 / 61` (0) | 91.2 -> 94.2 px | 0 px |
| 320 × 740 | 30 | `1816 / 167` (28) | 1 / 29 (`Show all (30)`) | `61 / 61` (0) | 91.2 -> 94.2 px | 0 px |
| 390 × 844 | 0 | `0 / 0` (0) | 0 / 0 | `150 / 150` (0) | 91.2 -> 94.2 px | 0 px |
| 390 × 844 | 1 | `63 / 63` (0) | 1 / 0 | `61 / 61` (0) | 91.2 -> 94.2 px | 0 px |
| 390 × 844 | 12 | `708 / 237` (9) | 2 / 10 (`Show all (12)`) | `119 / 119` (0) | 91.2 -> 94.2 px | 0 px |
| 390 × 844 | 30 | `1816 / 237` (27) | 2 / 28 (`Show all (30)`) | `119 / 119` (0) | 91.2 -> 94.2 px | 0 px |
| 768 × 900 | 0 / 1 / 12 / 30 | not sampled | 0/0, 1/0, 0/12, 0/30 | no overflow (0) | 48.2 px (constant) | 0 px |
| 1020 × 800 | 12 | `708 / 273` (8) | 2 / 10 (`Show all (12)`) | `125 / 125` (0) | 48.2 -> 48.2 px | 0 px |
| 1020 × 800 | 30 | `1816 / 273` (26) | 2 / 28 (`Show all (30)`) | `125 / 125` (0) | 48.2 -> 48.2 px | 0 px |
| 1440 × 900 | 0 | `162 / 162` (0) | 0 / 0 | `164 / 164` (0) | 48.2 -> 48.2 px | 0 px |
| 1440 × 900 | 1 | `63 / 63` (0) | 1 / 0 | `65 / 65` (0) | 48.2 -> 48.2 px | 0 px |
| 1440 × 900 | 12 | `708 / 559` (3) | 7 / 5 (`Show all (12)`) | `443 / 443` (0) | 48.2 -> 48.2 px | 0 px |
| 1440 × 900 | 30 | `1816 / 559` (21) | 7 / 23 (`Show all (30)`) | `443 / 443` (0) | 48.2 -> 48.2 px | 0 px |

### Additional verified cases

- **Zoom checks (0 px page overflow, 0 clipped chips, toggle visible):**
  - `1440 × 900` at simulated 200% zoom (`720 × 450` CSS px, `device_scale_factor=2`), 12 and 30 items: 7 inline + `Show all (12)/(30)`.
  - `1920 × 1080` at simulated 200% zoom (`960 × 540` CSS px, `device_scale_factor=2`), 30 items: 2 inline + `Show all (30)`.
  - `780 × 800` at simulated 200% zoom (`390 × 400` CSS px, `device_scale_factor=2`), 30 items: 2 inline + `Show all (30)`.
  - `1440 × 900` with `document.documentElement.style.zoom = '2'`, 30 items: 0 inline + `Show all (30)` (`.is-compact` hides label safely, no clipping).
- **Long 20-character ticker first (`LONGEXAMPLETICKER123`):**
  - 320 px (`n=1`, `n=12`): 0 inline + `Show all (1)/(12)`, 0 drawer horizontal overflow.
  - 390 px (`n=1`): 1 inline, no toggle; (`n=12`): 0 inline + `Show all (12)`, 0 drawer horizontal overflow.
- **Interactive journeys:**
  - Focus ring on inline chip fits inside `#watchlist-container` with zero clipping.
  - Keyboard `Enter` on `Show all (12)` opens drawer (`aria-expanded="true"`, label `Hide`), `Tab` reaches `Close` then `MSFT`, `Escape` closes drawer and returns focus to `#watchlist-toggle-btn`.
  - Clicking `Close`, clicking outside (`.stock-start`), and focusing `#ticker-input` each close the drawer.
  - Selecting hidden ticker `V` from the drawer closes the drawer, sets `#ticker-input`, and fires `/api/stock/V`.
  - Saving and removing via `#watchlist-btn`: `0 -> 1 -> 0` and `11 -> 12 -> 11` update visible chips and `Show all` cleanly with 0 px toolbar height shift.
  - External `sethiway:member-change` shrinking 12 items to 2 while the drawer is open closes the drawer and hides `Show all`.
  - Blocked `localStorage.setItem` (`SecurityError`) shows error text in `#stock-watchlist-status` without mutating the watchlist.
  - Mobile touch (`390 × 844`, `has_touch=True`): duplicate `MSFT` deduplicated to 12 items, `tap()` on `Show all (12)` opens drawer, drawer chips are `>= 44 px` tall, `tap()` on `JPM` closes drawer and fires `/api/stock/JPM`.
- Private screenshots were inspected visually outside the repository (not committed).

## Limitations and untested areas

- **Offline CDN styling:** Tailwind CDN (`cdn.tailwindcss.com`) and Plotly CDN (`cdn.plot.ly/plotly-2.27.0.min.js`) were blocked offline, so dashboard/footer Tailwind utilities and real Plotly charts were not rendered. The header, toolbar, search bar, watchlist ribbon, chips, and `Show all` drawer are styled entirely by local repository stylesheets (`research.css`, `sethiway-header.css`, `stock-workspace.css`).
- **Signed-in Supabase watchlists:** Only guest `localStorage` and synthetic `sethiway:member-change` events were exercised; real member sync across tabs/accounts was not tested.
- **Browser zoom:** 200% zoom was simulated using halved CSS viewports at `device_scale_factor=2` and CSS `zoom: 2`. Native desktop browser chrome zoom and OS font-scaling/text-only zoom were not tested.
- **Screen readers / assistive tech:** ARIA attributes, roles, focus order, and `Escape` behaviour were verified via DOM/Playwright checks, not with VoiceOver, NVDA, or TalkBack.
- **Other devices/browsers:** Tested in headless Chromium only; Safari/iOS WebKit, Firefox, and physical touch hardware remain untested.
- **Outside scope:** `#stock-watchlist-status` remains error-only (no visual success banner added); removal continues to use the existing `★ Saved` button on the quote panel (no per-chip remove button added inside the drawer). Coordination note: `sethistock.html` and `stock-workspace.css` are also touched on pending branches SW-36, SW-38, and SW-39, and `main` has moved past `a3079e0` (`SW-42/43/46/47/48/57`); reconcile only the watchlist ribbon hunks during integration.

## Preview steps

1. Check out `gemini/sw-40-watchlist-overflow`.
2. Run the automated offline suite:
   ```bash
   python3 tests/sw40/test_sw40_watchlist.py
   ```
   Optionally add `--screenshots /tmp/sw40-shots` (private local directory outside the repo) to inspect captures.
3. For manual inspection, serve the repo locally (e.g. `python3 -m http.server 8000`), open `http://localhost:8000/sethistock.html`, seed `localStorage.setItem('sethiWatchlist', JSON.stringify([...12 or 30 tickers...]))`, and inspect at 320, 390, and 1440 px plus 200% zoom: confirm a single unclipped row with no scrollbar, open `Show all (N)` via click/tap/`Enter`, select a hidden ticker, close with `Escape`/`Close`/outside click, and save/remove tickers via `☆ Save` / `★ Saved`.
