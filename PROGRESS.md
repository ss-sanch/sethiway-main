# PROGRESS · SW-39

## SW-39 • SUBMITTED • 25 December 2026

- **Task ID**: `SW-39`
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-39-stock-start`
- **Pinned base**: `main` at `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`
- **Management ref read**: `overnight/sethiway-pilot` at `7d3a367529fa0d2b12279dd14e0395191c8b5ca4` (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`, `DESIGN.md`)
- **Status**: **SUBMITTED**
- **Queue selection note**: `SW-27` (`9185087`), `SW-28` (`813281f`), `SW-52` (`3f341ed`), `SW-53` (`8b95862`), `SW-54` (`28c1d57`), `SW-55` (`5d3761b`), `SW-36` (`d8c605d`), `SW-37` (`873145a`), `SW-32` (`2c2c20a`), `SW-38` (`0f4785f`) and `SW-58` (`d51418d`) are already marked `SUBMITTED` on their remote branches with no revision requested in `REVIEW.md`. `SW-39` had no remote output branch and was the first eligible `Ready for Gemini` item.

### Changed paths

- `sethistock.html`
- `stock-workspace.css`
- `stock-workspace.js`
- `tests/sw39/test_sw39_logic.cjs`
- `tests/sw39/test_sw39_browser.py`
- `tests/sw39/results/baseline-browser.json`
- `tests/sw39/results/verify-browser.json`
- `PROGRESS.md`

No changes were made to `main`, management files, `sethiway-history.js`, `sethiway-members.js`, `sethiway-header.css`, `research.css`, accounts, telemetry, secrets, valuation maths, other tools or live data.

### Summary of changes

1. **Compact light-surface start panel (`sethistock.html`, `stock-workspace.css`)**:
   - Replaced the oversized dark navy hero (`"Which company are you researching?"`, `50 px` desktop heading, `422 px` tall on `1440 px`) with a compact white SethiWay card matching `.quote-panel` / `.stock-insights` tokens (`--ink`, `--line`, `--quiet`, `--wash`, `--blue-deep`).
   - Kept the compact `SethiStock` title, search input, `Analyse` button and top watchlist ribbon prominent. Preserved the existing blue `Sethi<span>Stock</span>` accent (green accent remains reserved for `SW-38`).
   - Changed internal example link arrows from `↗` to `→` (matching SethiWay internal link conventions and `BACKLOG.md` follow-up notes).
   - Bumped asset query strings to `stock-workspace.css?v=sw39` and `stock-workspace.js?v=sw39`.
2. **Recent companies, saved shortcuts and deduplication (`stock-workspace.js`, `sethistock.html`)**:
   - Added a self-contained `SethiStockStart` module using `createElement` / `textContent` (no `innerHTML`), `try/catch`-guarded `localStorage` access and zero network requests.
   - Reads existing `sethiwayLastDestination` (snapshotted into `window.__sethiStockPriorDestination` right before `sethiway-history.js` runs on bare `sethistock.html` loads, because `sethiway-history.js` otherwise overwrites it synchronously on page load). Valid prior SethiStock ticker visits are promoted once into the local-only `sethiStockRecent` list (max 5 stored, max 4 displayed, 30-day window, rejecting future timestamps beyond 5 minutes clock skew and invalid URLs/tickers) so subsequent reloads retain them.
   - Appends to `sethiStockRecent` only on confirmed `sethistock:analysis-ready` events (never on failed submits).
   - Preserves `#price-chart` hashes (the only hash auto-scrolled by `sethistock.html` on `a3079e0`) and strips unsupported section hashes so links never promise inactive anchors.
   - Shows saved watchlist state via a compact summary bar (`Go to watchlist` keyboard/touch focus shortcut + `Sign in to sync →` / `My Workspace →` link to `account.html`) instead of duplicating the watchlist chip list already rendered in `#watchlist-ribbon`. Overlapping recent entries display quiet `Saved` text alongside the UK visit date (`Visited 23 Dec`).
   - Filters `Examples` (`MSFT`, `AAPL`, `NVDA`, `AMZN`) to exclude every ticker already in `Recent` or `Watchlist`, hiding the row if none remain.
   - Added `Clear recent` (visible only when recent entries exist), which clears `sethiStockRecent`, clears `window.__sethiStockPriorDestination`, removes `sethiwayLastDestination` only when it contains a SethiStock ticker query, leaves non-stock destinations (such as `sethimacro.html`) untouched and returns focus to `#ticker-input`.
3. **Watchlist accessibility (`sethistock.html`)**:
   - Added `role="region" aria-label="Saved watchlist"` to `#watchlist-ribbon` and `role="group" aria-label="Saved tickers"` to `#watchlist-container` so mobile layouts (where the visible `Watchlist` span is hidden) remain clearly labelled for assistive technology.
   - Replaced `innerHTML` in `renderWatchlist()` with DOM buttons carrying `type="button"` and `aria-label="Analyse <TICKER>"`, and darkened empty-state text class from `text-gray-400 italic` to `text-gray-500`.

### Tests run & results

All checks ran offline using local fixtures with external network hosts aborted.

1. **Offline Node logic & markup suite (`node tests/sw39/test_sw39_logic.cjs`)**: **`13/13 PASS, 0 FAIL`** (exit `0`). Loads the real `stock-workspace.js` inside Node `vm` and verifies inline syntax in `sethistock.html`, empty/returning/guest/signed-in/pending-session/error states, `priorDestination` fallback, `#price-chart` preservation, hash stripping, deduplication, 4-item cap, invalid URL/ticker rejection, stale/future timestamp rejection, prior-year UK date formatting, `recordRecent` / `clearRecent` safety and blocked storage fallback.
2. **Existing regression check (`node tests/test-sethistock-company-drivers.cjs`)**: **PASS** (`Phase 3E Company Drivers regression checks passed.`).
3. **Offline Chromium Playwright suite (`python3 tests/sw39/test_sw39_browser.py --mode verify --executable-path /usr/bin/google-chrome`)**: **`71/71 PASS, 0 FAIL`** (exit `0`), recorded in `tests/sw39/results/verify-browser.json`. Covers `320`, `390` and `1440 px` across empty, returning guest, watchlist-only, keyboard `Clear recent` focus return, `priorDestination` reload survival, long ticker (`VERYLONGTICKER.LON`), corrupt JSON, future timestamp, blocked `localStorage` on initial load, failed vs confirmed analysis events, and simulated signed-in empty/error states. Private screenshots were inspected visually outside Git.

### Before / after measurements (from `tests/sw39/results/`)

| Viewport | Metric | Baseline (`a3079e0`) | After (`SW-39`, empty) | After (`SW-39`, returning) |
| --- | --- | --- | --- | --- |
| `320 px` | `.stock-start` height / bottom | `373 px` / `570 px` | `258 px` (`−115 px`) / `442 px` | `369 px` / `554 px` |
| `320 px` | Heading size / height | `28 px` / `64 px` | `16 px` / `21 px` | `16 px` / `21 px` (`Recent research`) |
| `320 px` | Horizontal overflow / quote reqs | `0 px` / n/a | `0 px` / `0` | `0 px` / `0` |
| `390 px` | `.stock-start` height / bottom | `369 px` / `566 px` | `243 px` (`−126 px`) / `427 px` | `358 px` / `542 px` |
| `390 px` | Heading size / height | `28 px` / `64 px` | `16 px` / `21 px` | `16 px` / `21 px` (`Recent research`) |
| `390 px` | Horizontal overflow / quote reqs | `0 px` / n/a | `0 px` / `0` | `0 px` / `0` |
| `1440 px` | `.stock-start` height / bottom | `422 px` / `577 px` | `151 px` (`−271 px`) / `295 px` | `214 px` / `358 px` |
| `1440 px` | Heading size / height | `50 px` / `115 px` | `16 px` / `21 px` | `16 px` / `21 px` (`Recent research`) |
| `1440 px` | Toolbar height | `48 px` | `48 px` | `48 px` |
| `1440 px` | Horizontal overflow / quote reqs | `0 px` / n/a | `0 px` / `0` | `0 px` / `0` |

External requests on bare page load remained identical (`3` before and after: stubbed Tailwind, stubbed Plotly, aborted Render wake probe), with `0` quote or snapshot requests.

### Limitations, offline substitutes & untested areas

- **Offline substitutes**: Core launch CSS (`sethiway-header.css`, `research.css`, `stock-workspace.css`) rendered with **100% real repository CSS**. `cdn.tailwindcss.com` and `cdn.plot.ly` were replaced with minimal offline stubs, so the page footer below the start panel renders unstyled identically in both baseline and verify captures. All Render/Supabase calls were aborted or simulated locally.
- **Simulated states**: Signed-in empty and watchlist-error states used a local `window.SethiWayMembers` stub rather than real Supabase authentication. The `sethistock:analysis-ready` / `analysis-start` recording test dispatched custom events directly in the browser harness; end-to-end live quote/analysis rendering against the real Render API remains untested.
- **Out-of-scope observations / reconciliation**:
  - New optional local-only browser storage key `sethiStockRecent` should be noted when reviewing `SW-44` privacy documentation (no account ID, no server sync, max 5 `{ ticker, hash, updatedAt }` entries, cleared by `Clear recent`).
  - Pre-existing blocked-storage throws inside `sethistock.html` telemetry timers (`1 s` delay) remain outside `SW-39` (`SW-18` covers them separately).
  - Long watchlist chip overflow (`SW-40`), empty-state section link handling (`SW-41`), green `SethiStock` title accent (`SW-38`), loading/refresh behaviour (`SW-36`), and later `main` changes (`SW-42`/`SW-43` Home navigation and Dark mode contrast) remain separate and must be reconciled before integration.
  - Real iOS/Safari/Firefox, live authenticated watchlist sync and real Tailwind/Plotly dashboard rendering remain untested.

### Preview steps

1. Check out `gemini/sw-39-stock-start` (base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`).
2. Run offline Node checks:
   - `node tests/sw39/test_sw39_logic.cjs` (expect `13/13 PASS, 0 FAIL`)
   - `node tests/test-sethistock-company-drivers.cjs` (expect pass)
3. Run offline Chromium Playwright checks:
   - `python3 tests/sw39/test_sw39_browser.py --mode verify --executable-path /usr/bin/google-chrome` (expect `71/71 PASS, 0 FAIL`)
   - Optionally pass `--screenshot-dir /tmp/sw39-preview` to inspect private screenshots without committing them.
4. For manual preview, serve the repository locally (`python3 -m http.server 8000`) and open `sethistock.html` at `320`, `390` and `1440 px` with empty storage, seeded `sethiWatchlist` / `sethiwayLastDestination` / `sethiStockRecent`, and keyboard navigation through `Clear recent` and `Go to watchlist`.
