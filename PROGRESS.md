# SW-41 Progress

- **ID:** SW-41
- **Status:** SUBMITTED
- **Owner:** Gemini in Antigravity
- **Output branch:** `gemini/sw-41-stock-navigation`
- **Pinned base SHA:** `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`
- **Changed paths:**
  - `sethistock.html` (bumped `stock-workspace.css` and `stock-workspace.js` cache queries to `?v=sw41`; added `<p id="stock-nav-hint" class="stock-nav-hint" role="status" aria-live="polite" aria-atomic="true"></p>` inside `.stock-toolbar` immediately after `</form>`)
  - `stock-workspace.css` (added `scroll-margin-top: 84px` for `#search-form`, `#ticker-input`, and `#stock-nav-hint`; styled `.stock-nav-hint` using the existing SethiWay blue palette from `research.css`, visually collapsing `:empty` while keeping the live region mounted; placed it directly below `#search-form` in normal grid flow across desktop and mobile widths)
  - `stock-workspace.js` (added an isolated IIFE guarding the four section links — `#key-metrics`, `#comparisons`, `#valuation`, `#extra` — in both desktop and mobile menus when `#dashboard` is hidden or targets are not rendered; prevents dead fragment jumps, shows and announces `"Choose a stock first"` once without duplicate DOM nodes or repeated mutations, scrolls search and hint below the sticky header when needed with `prefers-reduced-motion` support, focuses `#ticker-input` with a popover-dismissal focus safety check, clears guidance on input/submit/`New Search`/dashboard reveal, and syncs link state via `MutationObserver` plus `sethistock:*` lifecycle events)
  - `tests/sw41/test_sw41_stock_navigation.py` (offline Playwright and `node --check` suite comparing pinned base `a3079e0` against the working branch using synthetic fixtures only)
  - `PROGRESS.md`

## Summary of change

On the empty SethiStock page (and after a failed search with no fallback dashboard), the desktop and mobile header links for **Financials** (`#key-metrics`), **Comparisons** (`#comparisons`), **Valuation** (`#valuation`), and **More** (`#extra`) previously updated `window.location.hash` to hidden sections inside `#dashboard.hidden`, producing dead fragment jumps with no feedback.

Now:
- Clicking, tapping, or pressing `Enter` on any of those four links while its target section is hidden prevents the fragment jump, displays a single `"Choose a stock first"` status notice directly beneath `#search-form`, announces it once via an always-mounted polite live region (`role="status"`, `aria-live="polite"`, `aria-atomic="true"`), scrolls search and notice clear of the sticky header if off-screen, and moves focus to `#ticker-input`.
- Repeated activations of **Financials**, **Comparisons**, **Valuation**, or **More** keep the single notice in place without adding duplicate elements or rewriting `textContent` (avoiding repeated live-region announcements).
- Links use `data-stock-required="true"` rather than `aria-disabled="true"` so they remain natively clickable and actionable for assistive technology, keyboard users, and Playwright checks (an initial run confirmed `aria-disabled="true"` blocks standard click actionability because the links intentionally perform guidance).
- Typing in `#ticker-input`, submitting a search, clicking **New Search**, or revealing `#dashboard` clears the notice. Once analysis (or cached/partial dashboard fallback) makes the sections visible, normal section navigation is restored automatically, and a later failed search that hides `#dashboard` re-enables the guard.
- Shared navigation files (`tool-navigation.js`, `sethiway-header.css`, `research.css`) and SethiStock's inline `<script>` were left untouched to keep changes isolated and reduce merge risk.

## Checks run (offline fixtures only)

Command:

```bash
python3 tests/sw41/test_sw41_stock_navigation.py --screenshots /tmp/sw41-shots
```

Environment: Google Chrome `158.0.8127.36`, Python `3.12.16` with Playwright, Node.js `v22.23.5` (`node --check stock-workspace.js`). All external traffic (Tailwind CDN, Plotly CDN, Supabase, fonts, telemetry, and live API endpoints) was intercepted or aborted offline; API calls (`/api/runtime/status`, `/autocomplete`, `/api/quote/*`, `/api/stock/*`, `/api/chart/*`, `/api/peers`) returned synthetic JSON fixtures.

- **Syntax check:** `node --check stock-workspace.js` PASS.
- **Result:** PASS — **725 assertions**, `0` unexpected console errors, `0` page errors.
- **Baseline comparison (`a3079e0196cfd2ca05afdd69acc8982d3f4608f9`):**
  - Desktop `1440 × 900`: clicking **Financials** jumped `window.location.hash` to `#key-metrics` with `activeElement=''`.
  - Mobile `390 × 844`: opening `Menu` and clicking **Financials** jumped `window.location.hash` to `#key-metrics` with `activeElement=''`.
- **Verified scenarios on working branch:**
  - **Desktop empty (`1440 × 900`, `1280 × 800`):** `#stock-nav-hint` starts mounted, empty, and visually collapsed (`<= 2 × 2 px`); all 8 section links carry `data-stock-required="true"` (and no `aria-disabled`); clicking **Financials**, activating **Comparisons** with keyboard `Enter`, clicking **Valuation**, and clicking **More** keep `hash=""`, show exact text `"Choose a stock first"` in 1 element with WCAG contrast `>= 4.5:1`, record **1** mutation total across all four activations, focus `#ticker-input`, keep both search and notice inside the viewport below `.site-header`, produce `0 px` horizontal overflow, and do not overlap `#search-form`, `#watchlist-ribbon`, or `.stock-start`.
  - **Typing clear and `New Search`:** Typing `M` clears the notice; clearing and clicking **Valuation** shows it again; **New Search** clears the notice and focuses `#ticker-input` on both empty and loaded states (`#dashboard` stays visible when loaded, and smooth scroll returns to `scrollY <= 2`).
  - **Mobile and tablet menus (`320 × 740`, `390 × 844` with `has_touch=True`, `1020 × 800`):** Opening `Menu` popover and activating **Financials**, **Comparisons**, **Valuation** (keyboard `Enter`), and **More** closes the popover, prevents hash jumps, records 1 mutation total, keeps `#ticker-input` focused after popover dismissal, and keeps `0 px` horizontal overflow and zero overlaps. Mobile `New Search` clears the notice and focuses `#ticker-input`.
  - **Scrolled empty page with `prefers-reduced-motion: reduce` and saved watchlists (`1` and `12` tickers at `320`, `390`, `1280`, `1440 × 500`):** Clicking **Financials** immediately scrolls to `scrollY === 0`, shows the notice cleanly without overlap or overflow, and focuses `#ticker-input`.
  - **Failed searches (`FAILCO` HTTP 500 after `MSFT` load, and `NETERR` network failure on mobile):** Re-hiding `#dashboard` re-guards all 8 links; clicking guarded links keeps the previous hash unchanged (no dead jump), keeps `#error-banner` visible with zero overlap against `#stock-nav-hint`, shows `"Choose a stock first"` once, and focuses `#ticker-input`. Recovering via `Retry FAILCO` restores navigation.
  - **Slow in-flight load (`SLOWCO`) and partial dashboard (`PARTIALCO`):** Guarding prevents dead fragment jumps while `#dashboard` is still hidden during loading and clears automatically on reveal; when live quote hydration succeeds and full analysis subsequently fails with HTTP 500, `#dashboard` remains visible with the warning banner and section navigation stays enabled.
  - **Restored normal navigation (`MSFT`):** All 8 links drop `data-stock-required`; clicking **Financials**, **Comparisons**, **Valuation**, and **More** updates `window.location.hash` to `#key-metrics`, `#comparisons`, `#valuation`, and `#extra` on both desktop and mobile menus with no empty-state notice shown.
- Private screenshots saved outside the repo (`/tmp/sw41-shots`) were inspected visually at `320`, `390`, `1020`, and `1440 px` (empty hint, failed-search hint, and loaded `#valuation` header state).

## Limitations and untested areas

- **Offline CDN styling:** Tailwind CDN (`cdn.tailwindcss.com`) and Plotly CDN (`cdn.plot.ly/plotly-2.27.0.min.js`) were blocked offline, so Tailwind utility layout inside the lower dashboard (`#valuation`, DCF form, footer) and Plotly charts were unstyled/unrendered. The sticky header, toolbar, search field, `#stock-nav-hint`, `.stock-start`, and `#error-banner` are styled entirely by local stylesheets (`research.css`, `sethiway-header.css`, `stock-workspace.css`).
- **Desktop notice placement:** On desktop (`>= 768 px`), `"Choose a stock first"` renders directly beneath `#search-form` in column 2 (`row-gap: 6px`) rather than to the right of `#search-form`, avoiding horizontal squeeze against `#watchlist-ribbon` (including when SW-40's watchlist disclosure is reconciled later). On mobile (`<= 767 px`), it sits directly below `#search-form` across row 3.
- **In-flight loading copy:** While an initial search request is still in flight before `#dashboard` reveals (snapshot/quote not yet arrived), clicking a section link uses the same `"Choose a stock first"` guard rather than introducing separate loading copy.
- **Screen readers, browsers, and hardware:** Live-region attributes (`role="status"`, `aria-live="polite"`, `aria-atomic="true"`) and mutation counts were verified via DOM/Playwright checks in headless Chromium only; VoiceOver, NVDA, TalkBack, Safari/iOS WebKit, Firefox, and physical touch devices remain untested.
- **Outside scope / integration notes:** Pre-existing backlog notes mention watchlist messaging and internal shortcut icons alongside SW-39–41; those remain outside SW-41 and were left untouched. `sethistock.html`, `stock-workspace.css`, and `stock-workspace.js` also overlap pending branches (SW-36, SW-38, SW-39, SW-40) and later `main` commits beyond `a3079e0` (`SW-42/43/46/47/48/57`); reconcile only the `#stock-nav-hint` markup, CSS rules, and section-link guard IIFE when integrating. No live APIs, accounts, Supabase sync, or deployments were touched.

## Preview steps

1. Check out `gemini/sw-41-stock-navigation`.
2. Run the automated offline suite:
   ```bash
   python3 tests/sw41/test_sw41_stock_navigation.py
   ```
   Optionally pass `--screenshots /tmp/sw41-shots` (private folder outside the repo) to inspect captures.
3. For manual inspection, serve the repository locally (for example `python3 -m http.server 8000`) and open `http://localhost:8000/sethistock.html`:
   - At `1440 px`, click or press `Enter` on **Financials**, **Comparisons**, **Valuation**, and **More** before searching: confirm the URL hash stays empty, a single `"Choose a stock first"` notice appears beneath the search box, and focus moves to `#ticker-input`.
   - At `320 px` and `390 px`, repeat through the **Menu** popover and test **New Search**.
   - Search a failing ticker (offline/500) and confirm section links stay guarded without overlapping the error banner; then load a valid stock and confirm all four links navigate normally again.

---

## SW-41 · Revision 1 · SUBMITTED · 29 December 2026

- **Task ID:** `SW-41`
- **Status:** **SUBMITTED**
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-41-stock-navigation`
- **Previous branch head:** `985b0d1ae68825af2385fa6245b4151e9cddc8e2`
- **Compatible target base:** `ec36e8947acbf5186bab68ab3426d8ab33d52ccd` (also applies cleanly onto current `main` `6c7cd54327636335c9a28eed9c9f987344777cd9`)
- **Review request addressed:** Reapplied only the empty-selection section-link guard onto `ec36e8947acbf5186bab68ab3426d8ab33d52ccd`'s `sethistock.html`, `stock-workspace.css`, and `stock-workspace.js` (preserving `SW-71` layout and `SW-75` data/quote/chart-close handling untouched), added dark-theme contrast rules for `.stock-nav-hint`, cleared stale hint text on `sethistock:analysis-start` (for watchlist/retry starts), and updated `tests/sw41/test_sw41_stock_navigation.py` for `ec36e894` and dark theme.

### Changed paths

- `sethistock.html` — synced with `ec36e8947acbf5186bab68ab3426d8ab33d52ccd:sethistock.html` plus only `<p id="stock-nav-hint" class="stock-nav-hint" role="status" aria-live="polite" aria-atomic="true"></p>` inside `.stock-toolbar` after `</form>`.
- `stock-workspace.css` — synced with `ec36e8947acbf5186bab68ab3426d8ab33d52ccd:stock-workspace.css` plus `#search-form,#ticker-input,#stock-nav-hint` scroll margin, `.stock-nav-hint` light and `html[data-theme="dark"]` contrast styles, collapsed `:empty` rules, and desktop/mobile `.stock-toolbar` grid placement.
- `stock-workspace.js` — synced with `ec36e8947acbf5186bab68ab3426d8ab33d52ccd:stock-workspace.js` plus the section-link guard IIFE (`data-stock-required="true"`, single `"Choose a stock first"` live-region update, `#ticker-input` focus with popover re-assert, input/submit/`New Search`/`sethistock:analysis-start`/dashboard-reveal clearing, and `MutationObserver` + `sethistock:*` syncing).
- `tests/sw41/test_sw41_stock_navigation.py` — updated `BASE_SHA` to `ec36e8947acbf5186bab68ab3426d8ab33d52ccd`, added `--work-dir` support and missing-companion-asset stubs for standalone branch runs, used fresh relative synthetic timestamps for `SW-75` 7-day freshness checks, aligned `/api/chart/` failure mocks for `FAILCO`/`NETERR`/`SLOWCO`, and added `CLOSEONLY` (`SW-75` dated chart-close recovery) plus dark-theme checks at `320`, `390`, and `1440 px`.
- `PROGRESS.md` — this revision record.

### Checks run (offline synthetic fixtures only)

1. **Patch compatibility on `ec36e894` and current `main` (`6c7cd543`):**
   - `git diff ec36e8947acbf5186bab68ab3426d8ab33d52ccd -- sethistock.html stock-workspace.css stock-workspace.js | git -C /home/antigravity/ss-sanch/sethiway-main apply --check -` → exited `0` (`PATCH CHECK ON MAIN (6c7cd54): OK`).
2. **JS syntax check:**
   - `node --check stock-workspace.js` → PASS.
3. **Standalone offline Playwright suite on `gemini/sw-41-stock-navigation`:**
   - `python3 tests/sw41/test_sw41_stock_navigation.py --screenshots /tmp/sw41-shots-rev1` → `PASS: All 795 assertions passed offline.` (`0` page errors, `0` unexpected console errors).
   - Baseline `ec36e894` confirmed dead jump to `#key-metrics` with `activeElement=''` at `1440 px` and `390 px`.
4. **Integrated offline Playwright suite against disposable `ec36e894` worktree (with real `visual.css?v=71`, `appearance.css`, `appearance.js`, `home-nav.*`, `footer-year.js`, and `sethiway-members.js?v=71`):**
   - Applied `git diff ec36e8947acbf5186bab68ab3426d8ab33d52ccd -- sethistock.html stock-workspace.css stock-workspace.js` to a disposable detached worktree of `ec36e894` and ran `python3 tests/sw41/test_sw41_stock_navigation.py --work-dir /tmp/sw41-ec36e89-scratch --screenshots /tmp/sw41-shots-integrated` → `PASS: All 795 assertions passed offline.` (`0` page errors, `0` unexpected console errors).
   - Verified desktop (`1280`, `1440`), mobile/tablet (`320`, `390` touch, `1020`), keyboard `Enter` in desktop and mobile popover menus, single live-region mutation (`1`), `#ticker-input` focus, no fragment jump, `New Search`, `FAILCO` / `NETERR` failure & `Retry` recovery, `SLOWCO` in-flight guard, `PARTIALCO` live-quote partial dashboard, `CLOSEONLY` `SW-75` dated `Chart close · ...` recovery, `MSFT` normal navigation, and dark theme at `320`, `390`, `1440 px`. Inspected private integrated captures at `320`, `390`, and `1440 px` (light and dark). Disposable worktree removed afterwards.

### Untested behaviour and limitations

- Tailwind CDN (`cdn.tailwindcss.com`), Plotly CDN (`cdn.plot.ly/plotly-2.27.0.min.js`), Supabase, fonts, and live API endpoints were intercepted or aborted offline; on the standalone `gemini/sw-41-stock-navigation` checkout, unrelated `ec36e894` files (`visual.css`, `appearance.css`, `appearance.js`, `home-nav.*`, `footer-year.js`) are not on the branch and are stubbed by the test server (real integration of those files was verified separately via the disposable `ec36e894` worktree run above).
- Screen readers (VoiceOver, NVDA, TalkBack), Safari/iOS WebKit, Firefox, physical touch hardware, and live member/API requests remain untested.
- No merges, deployments, edits to `main`/`review/site-preview`/`overnight/sethiway-pilot`, or changes to `SW-75` data handling were performed.

### Preview steps (local only)

1. Check out `gemini/sw-41-stock-navigation` and confirm clean patch against `ec36e8947acbf5186bab68ab3426d8ab33d52ccd` (or `main`):
   ```bash
   git diff ec36e8947acbf5186bab68ab3426d8ab33d52ccd -- sethistock.html stock-workspace.css stock-workspace.js | git apply --check -
   ```
2. Run the offline verification suite:
   ```bash
   python3 tests/sw41/test_sw41_stock_navigation.py
   ```

