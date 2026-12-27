# SW-68 Progress · Automatic UK footer copyright year and SethiWay spelling

## SW-68 · SUBMITTED

- **ID:** SW-68
- **Status:** `SUBMITTED`
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-68-footer-year`
- **Pinned base SHA:** `fdabe2de594db3ba6095fb84b1d073258c5cca7e` (`main`)
- **Management ref read:** `overnight/sethiway-pilot` at `292c6b73fb008c6f8a3f37f8fb82b08c37307c70`
- **Queue selection:** Skipped `SW-62` (`gemini/sw-62-home-closes` at `94241082238a58d28c58d2e10b9adb2d81356492`) and `SW-63` (`gemini/sw-63-stock-freshness` at `8ce2e9796e8011dd36c090f0f5e145631229f48a`), both marked `SUBMITTED` with no revision requested in `REVIEW.md`. `SW-68` was the first eligible unstarted item at its pinned base.
- **Changed paths:**
  - `footer-year.js` (new)
  - `index.html`
  - `privacy.html`
  - `terms.html`
  - `sethimacro.html`
  - `sethiportfolio.html`
  - `sethiquant.html`
  - `sethistock.html`
  - `tests/sw68/test_sw68_logic.cjs` (new)
  - `tests/sw68/test_sw68_browser.py` (new)
  - `PROGRESS.md` (new)

### Summary of changes

- Added a shared, self-contained `footer-year.js` (no external dependencies, no inline scripts, no `window` globals) that computes the UK calendar year via `Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', year: 'numeric', numberingSystem: 'latn' }).formatToParts(...)` (with a UTC-year fallback only if `Intl` throws, and preserving the static HTML fallback on invalid dates) and updates only `footer [data-footer-year]`.
- Added `<script defer src="footer-year.js"></script>` before `</head>` on all seven public pages containing copyright footers (`index.html`, `privacy.html`, `terms.html`, `sethimacro.html`, `sethiportfolio.html`, `sethiquant.html`, `sethistock.html`).
- Wrapped `2026` in `<span data-footer-year>2026</span>` inside each footer copyright notice so the static fallback remains valid if scripts fail, and automatically updates on load using UK time.
- Standardised `Sethiway` to `SethiWay` inside all six older public footers (both copyright line and footer logo `alt` attribute); `index.html` already used `SethiWay`.
- Left financial years (`FY2025`, `Financial years 2016 to 2025`), legal effective dates (`Last updated 24 August 2026` on `privacy.html` and `terms.html`), historical data, and all unrelated HTML untouched.

### Checks run and actual results

All tests used local files, synthetic clocks and intercepted routes only (no live requests, no credentials, no secrets).

1. `node --check footer-year.js` — **PASS** (exit 0).
2. `node --check tests/sw68/test_sw68_logic.cjs` — **PASS** (exit 0).
3. `python3 -m py_compile tests/sw68/test_sw68_browser.py` — **PASS** (exit 0).
4. `node tests/sw68/test_sw68_logic.cjs` — **PASS** (`12/12` Node checks passed):
   - Exports `UK_TIME_ZONE = 'Europe/London'` and `YEAR_SELECTOR = 'footer [data-footer-year]'`.
   - `2026-12-31T23:59:59Z` → `2026`; `2027-01-01T00:00:00Z` → `2027`; BST `2027-07-01T00:00:00Z` → `2027`; `2028-01-01T00:00:00Z` → `2028`; invalid date → `null`.
   - Verified UK year independence under child processes with `TZ=Asia/Tokyo`, `TZ=America/New_York`, `TZ=UTC` and `TZ=Europe/London`.
   - Verified UTC fallback when `Intl.DateTimeFormat` throws.
   - Verified `updateFooterYears` targets `footer [data-footer-year]` and preserves existing text on invalid dates.
   - Verified static HTML audit across all 7 public footer pages, financial years and legal effective dates unchanged, untouched HTML pages byte-identical to `fdabe2d`, and HTML diffs limited strictly to script include and footer lines (`3` +/- lines on `index.html`, `5` +/- lines on the other six pages).
5. `python3 tests/sw68/test_sw68_browser.py --screenshots <private-dir> --json-out <private-json>` — **PASS** (`28/28` browser checks passed; Chromium `1255` via Playwright):
   - Tested all 7 public footer pages under four timezone/clock combinations:
     - `2026-12-31T23:59:59Z` with browser `TZ=Asia/Tokyo` (local Tokyo date `2027-01-01`) → displayed `© 2026 SethiWay.`
     - `2027-01-01T00:00:00Z` with browser `TZ=America/New_York` (local New York date `2026-12-31`) → displayed `© 2027 SethiWay.`
     - `2026-12-31T23:59:59Z` and `2027-01-01T00:00:00Z` with browser `TZ=Europe/London` → displayed `2026` and `2027` respectively.
   - Verified zero `Sethiway` occurrences in rendered footer text or footer `<img>` `alt` attributes.
   - Verified `FY2025` and `Financial years 2016 to 2025` on `index.html` and `Last updated 24 August 2026` on `privacy.html` and `terms.html` stayed unchanged on `2027-01-01`.
   - Measured `footerScrollOverflow = 0` and `copyrightRightClip = 0` at `320×700`, `390×844` and `1440×900` on all 7 pages for both dates; verified keyboard `focus()` on footer links.
   - Zero `footer-year.js` page errors across all 28 checks (1 unrelated `pageerror` on `sethistock.html` caused by the minimal offline `sethiway-members.js` stub lacking `readWatchlist`).
6. Visually inspected private screenshots outside the repo (not committed): `index_2027_320.png`, `index_2027_1440.png`, `privacy_2027_390.png` and `sethistock_2027_1440.png`. Confirmed `© 2027 SethiWay.` legibility on mobile and desktop with no clipping.
7. `python3 tests/test_appearance.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome` — **PASS** (exit 0; all 7 pages reported `controls OK`).

### Limitations, untested areas and out-of-scope observations

- **Offline asset substitutes:** Browser tests stubbed `cdn.tailwindcss.com` (minimal footer CSS), `cdn.plot.ly`, `cdn.jsdelivr.net` Supabase, `sethiway-members.js` and Google Fonts. In `sethistock_2027_1440.png`, the footer logo appears faint on white because `.invert` is absent without real Tailwind CSS. Real Tailwind rendering, webfonts, live CDN caching and real member sessions remain **untested** offline.
- **Load-time update only:** The footer year updates on page load/reload without keeping a background midnight timer open in an already-loaded tab.
- **Unchanged pages without copyright footers:**
  - `sethigames.html:160` contains a disclaimer-only footer with no copyright notice; left untouched to avoid overlapping `SW-58` and adding unrequested legal copy.
  - `account.html` (`noindex`), `admin.html`, `sethiportfolio-admin.html` and `market-risk-lab-v2.html` have no `<footer>` element.
- **Existing out-of-scope issues observed (left untouched):**
  - `terms.html:6` has `<title>Privacy Policy | Sethiway</title>`.
  - `sethiquant.html:932-933` uses `href="#"` for `Privacy Policy` and `Terms of Service` in the footer.
  - Non-footer `Sethiway` casing remains in `privacy.html` (title, nav logo alt, body), `terms.html` (title, nav logo alt, body) and `admin.html` (`title`). Legal copy belongs under `SW-44`.
- **No merge or deployment:** Isolated output branch `gemini/sw-68-footer-year` only. Note for coordinator: all 7 HTML files only changed `<head>` (1 line) and `<footer>` (1–2 lines), so integration alongside `SW-31`/`32`/`36`/`38`/`39`/`40`/`41`/`55` should be straightforward to reconcile.

### Preview steps (local only)

1. Run syntax and Node checks:
   ```bash
   node --check footer-year.js tests/sw68/test_sw68_logic.cjs
   node tests/sw68/test_sw68_logic.cjs
   ```
2. Run offline Playwright suite (add `--screenshots <private-dir>` to inspect captures outside the repo):
   ```bash
   python3 tests/sw68/test_sw68_browser.py --executable-path /opt/ms-playwright/chromium-1255/chrome-linux64/chrome
   ```
3. Run existing appearance smoke check:
   ```bash
   python3 tests/test_appearance.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome
   ```

The pushed commit SHA is reported separately in the run handover.
