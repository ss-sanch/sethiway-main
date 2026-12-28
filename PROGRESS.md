# SW-71 · SethiWay design preview

SUBMITTED for visual review · 27 December 2026 · ChatGPT interactive
Branch `chatgpt/sw-71-visual-preview` from main `a4c0721830bb68387bad06f1fff9ad9aa0cc0df6`.
Preview only. Wait for owner approval before merging or deploying. This covers SW-64, SW-65 and SW-67 with design input from SW-38, SW-39 and SW-32.

## Changes

- `visual.css`, `index.html`, `account.html`, `sethigames.html`, `sethimacro.html`, `sethiportfolio.html`, `sethiquant.html` and `sethistock.html` share header dimensions, selected states, readable tool names and dark surfaces. Stock is green, Macro red, Quant blue, Portfolio gold and Games violet. Home retains the member controls on small screens.
- `company-example.js` switches company every 12 seconds while idle and keeps the selected measure and financial year. Keyboard, hover, manual selection, pause, play and reduced motion are supported. Microsoft uses the existing reports. Apple and Alphabet use fiscal 2016–25 revenue, operating income and net income from SEC Company Facts (CIKs 0000320193 and 0001652044, USD millions). These are historical examples, independent of quotes.
- `stock-workspace.css` and `stock-workspace.js` adapt the SW-39 start panel. Only successful analyses enter the recent list, scoped by member or guest in tab storage. Clearing it leaves the watchlist intact. Overflow controls support long watchlists. Sethi Score, period controls and insights use the shared colours.
- `sethiway-members.js` uses querySelector for optional menu elements. SethiStock's legacy getElementById returns placeholder objects for absent controls, causing the menu code to run on a page without that menu. No authentication logic changed.
- `allocation-view.js` draws an editable allocation summary from the existing Risk Lab positions before analysis. It flags totals away from 100%. No changes to risk calculations, valuations, quote services or database.

## Checks

Run from the repository root with Python Playwright and Chromium.

- `python tests/test_sw71_visual.py /path/to/chromium` passed for the company controls, reduced motion, keyboard, allocation edits, imported positions, recent research, focus recovery and watchlist scrolling.
- `python tests/test_sw21_stock_preview.py --chromium /path/to/chromium --plotly-js /path/to/plotly.js --tailwind-js /path/to/tailwind.js --screenshot-dir /tmp/sw21` passed 48/48 offline checks at 320, 390, 768 and 1440 pixels. Used Plotly 2.35.2 and local Tailwind. Synthetic quotes, failure, retry, ticker switching, financial periods, tab geometry and missing charts were covered.
- `tests/test_appearance.py`, `tests/test_home.py` and `tests/test_academy.py` passed with Chromium. Verified light and dark layouts and responsive navigation. Synthetic account and offline market fixtures only.
- No live sign-in, external model calls, fresh market feeds or live deployment tested. Actual data availability remains separate work.

## Owner review

Use the separate offline HTML preview or serve this branch locally. Switch company and measure on the landing page. Visit Home, Stock search and the Microsoft example. Check Macro, Portfolio and Games in both themes. In Quant change the first allocation from 30 to 25 and confirm the ring shows 95%. Toggle mobile view and review the header.

---

# SW-72 · Static preview build

- **ID:** SW-72
- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity (`gemini/sw-72-preview-build`)
- **Base SHA:** `320a382b2734c2a5c9f1df113f2883ee725d904c` (`review/site-preview`)
- **Changed / Added Paths:**
  - `review/build.py`
  - `tests/test_sw72_build.py`
  - `PROGRESS.md`

## Summary of Changes

1. **Repeatable static preview build (`review/build.py`):**
   - Stages into a temporary directory on the output filesystem, runs full link/asset/exclusion verification (`verify_build`) before atomically replacing `review-dist/` (chmod `0755`), making clean reruns safe and deterministic without leaving stale files behind.
   - Traces required site assets recursively from the nine published HTML pages (`index.html`, `account.html`, `sethistock.html`, `sethimacro.html`, `sethiportfolio.html`, `sethiquant.html`, `sethigames.html`, `privacy.html`, `terms.html`) across HTML attributes, inline scripts/styles, CSS `url()`/`@import`, and JS asset literals (including dynamically loaded `sethiway-history.js` scripts).
   - Excludes admin pages (`admin.html`, `sethiportfolio-admin.html`), legacy/prototype HTML (`market-risk-lab-v2.html`), internal files/directories (`PROGRESS.md`, `CNAME`, `.nojekyll`, `tests/`, `review/`, `supabase/`, `.git/`, `.github/`), and unreferenced legacy root assets (`style.css`, `sethistock-research.js`, `sethistock_logo.png`, `Sethiway logo.jpg`, `Sethiway logo and Title.jpg`).
   - Prevents search-engine indexing via `robots.txt` (`User-agent: *` / `Disallow: /`) and a single `<meta name="robots" content="noindex,nofollow,noarchive">` tag per page.
   - Removes preview-only dead links (`Portfolio Admin` header/mobile links in `sethiportfolio.html`, `openPortfolioAdminFromStock()` button and navigation in `sethistock.html`, `#login-modal` and `#owner-tools` / `admin.html` redirect in `index.html`, and `admin.html` hrefs on hidden `#owner-link` / `#leave-preview` placeholders in `account.html`), while changing `Sign In` to `Try Home` on `index.html` and loading `home-demo.js` on `account.html`.
   - Strips Web3Forms `access_key` inputs, rewrites Web3Forms form actions to `#preview-feedback-disabled`, and emits `review-guard.js` loaded in `<head>` (preserving `sethigames.html`'s `script-src 'self'` CSP with no inline scripts) to block form submissions (`submit` and `HTMLFormElement.prototype.submit`) with a non-blocking `role="status"` notice and intercept `window.fetch`, `navigator.sendBeacon`, and `XMLHttpRequest` calls to `web3forms.com`, `/telemetry/`, `markowitz_telemetry`, and `sethiway_record_member_activity`.
   - Leaves all production source files completely unchanged.

## Render Configuration

- **Render Build Command:** `python3 review/build.py`
- **Render Publish Directory:** `review-dist`

## Tests Run (Offline, Synthetic / Local HTTP Server)

- `python3 tests/test_sw72_build.py /usr/bin/google-chrome` — passed:
  - Verified clean reruns remove stale files (`admin.html`, stale dirs) and produce byte-for-byte identical SHA-256 outputs across repeated runs (49 preview files across 9 HTML pages).
  - Verified excluded admin/internal/unreferenced files are absent and dynamic `sethiway-history.js` scripts are included.
  - Verified negative cases: missing JS asset, broken relative HTML link (`admin.html`), and broken same-page fragment (`#missing-section`) all fail loudly with `BuildError` without overwriting a prior valid build.
  - Exercised the built `review-dist/` over a local Python HTTP server (`127.0.0.1`) with `urllib` and Playwright + `/usr/bin/google-chrome` at `1440×900` and `390×844` across all 9 HTML pages (HTTP 200, `noindex,nofollow,noarchive`, `robots.txt`, 404 for excluded files, zero page errors, zero local 404s, blocked feedback form submissions, `Try Home` -> `account.html` demo navigation, `sethigames.html` CSP compliance, and blocked `fetch`/`sendBeacon`/`XHR` telemetry/feedback endpoints).
- `python3 review/build.py` (executed twice consecutively against default `review-dist/`, then removed `review-dist/` so working tree remains clean) — passed (`Built 49 preview files across 9 pages.`).
- Existing offline Playwright regression suites against `/usr/bin/google-chrome` (`tests/test_appearance.py`, `tests/test_home.py`, `tests/test_academy.py`, `tests/test_sw71_visual.py`) — all passed.

## Untested Areas & Limitations

- External CDN assets (`cdn.tailwindcss.com`, `cdn.plot.ly`, `@supabase/supabase-js`) and live API/Render hosting were not queried; browser tests stubbed external requests offline.
- Render dashboard deployment, DNS/TLS, and `X-Robots-Tag` HTTP headers at the Render edge remain outside worker scope (`SW-74` covers the preview data adapter and `SW-73` covers full built-preview Playwright journeys).

## Preview Steps

1. Run `python3 review/build.py` from the repository root.
2. Serve the generated `review-dist/` directory over HTTP: `python3 -m http.server 8000 --directory review-dist`.
3. Open `http://127.0.0.1:8000/index.html`, verify `Try Home` opens the sample `account.html` workspace, confirm `#idea-form` shows the preview-disabled notice without hitting Web3Forms, check `robots.txt`, and verify `admin.html` / `sethiportfolio-admin.html` return 404.

---

# SW-72 · Revision 1 (28 December 2026)

- **ID:** SW-72
- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity (`gemini/sw-72-preview-build`)
- **Pinned base SHA:** `320a382b2734c2a5c9f1df113f2883ee725d904c` (`review/site-preview`); revised on `9b3983a1141f9f8c63fd2773498a8336cb78614b` per `REVIEW.md`
- **Changed Paths:**
  - `review/build.py`
  - `tests/test_sw72_build.py`
  - `PROGRESS.md`

## Revision Summary (`review/build.py`)

- **Dedicated marked build folder (`BUILD_MARKER_FILENAME = ".sethiway-preview-build"`):** `build_preview()` writes `.sethiway-preview-build` (`sethiway-preview-build-v1\n`) into `staging` and verifies it in `verify_build()`. Any pre-existing output path without a valid, non-symlink `.sethiway-preview-build` marker (whether non-empty, empty, tampered, or a file) is rejected with `BuildError` before touching `staging` or `shutil.rmtree`.
- **Symlink & nested source path rejection (`_validate_build_paths`, `_find_symlink_component`):**
  - Walks the raw output path lexically before resolution and rejects symlinked outputs, dangling symlinks, and symlinked parent components.
  - Rejects `output_dir == source_dir`, `output_dir` containing `source_dir` (`src` nested inside `out`), and any path nested inside `source_dir` other than the dedicated top-level `src / "review-dist"`.
  - Defaults `output_dir` to `src / "review-dist"` when omitted, and rejects excluded internal paths (`tests/`, `review/`, `supabase/`, `.git/`, `.github/`, `.md`, `.py`) in `collect_required_assets()`.
- **Safe atomic replacement & rollback:** Replaced pre-swap `shutil.rmtree(out)` with an atomic swap via a temporary backup slot (`os.replace(abs_out, backup)` then `os.replace(staging, abs_out)`). Any interrupted swap rolls `backup` back to `abs_out`, preserving prior output before cleaning temporary directories; `backup` is deleted only after `os.replace(staging, abs_out)` succeeds.
- **Form action hardening:** Made `api.web3forms.com/submit` action rewriting case-insensitive and protocol-agnostic (`http://` and `https://`) in `transform_html()`.

## Render Configuration (Unchanged)

- **Render Build Command:** `python3 review/build.py`
- **Render Publish Directory:** `review-dist`

## Tests Run (Offline, Synthetic / Local HTTP Server)

- `python3 tests/test_sw72_build.py` (auto-detected Chromium `/opt/ms-playwright/chromium-1255/chrome-linux64/chrome`) — passed:
  - **Sentinel survival & unowned output rejection:** Synthetic nine-page source against unrelated non-empty output (`sentinel.txt` + `nested/keep.txt`), unowned `review-dist` with sentinel, empty unowned dir, wrong marker, and regular file all raised `BuildError` with zero `shutil.rmtree` calls and intact sentinels.
  - **Symlink & nested source path rejection:** Rejected symlinked output to real/marked targets, dangling symlink, symlinked parent, `src == out`, `src` nested inside `out` (parent sentinel preserved), and nested paths inside `src` (`src/review`, `src/nested/review-dist`, `src/custom-out`), while allowing `src/review-dist`.
  - **Interrupted replacement & failure preservation:** Missing JS, excluded HTML link (`admin.html`), broken fragment (`#missing-section`), and simulated `OSError` interrupting `os.replace(staging, out)` all preserved prior v1 output hashes identically with zero leftover `.staging-`/`.backup-` directories.
  - **Two clean reruns & no admin/indexing/telemetry/submissions:** Verified deterministic byte-identical SHA-256 trees across two clean reruns on both `REPO_ROOT` (stale files removed from owned marked folder) and the synthetic nine-page source, local HTTP 200 on `robots.txt` (`Disallow: /`) and public pages, HTTP 404 on `admin.html` / `sethiportfolio-admin.html` / `PROGRESS.md` / `CNAME`, `noindex,nofollow,noarchive`, CSP on `sethigames.html`, and Playwright verification at `1440×900` and `390×844` confirming zero network leaks for telemetry (`fetch`/`sendBeacon`/`XHR`) or form submissions (`submit` event and `HTMLFormElement.prototype.submit()`).
- `python3 review/build.py` (two consecutive clean reruns against fresh `review-dist/`, then removed `review-dist/`) — passed (`Built 49 preview files across 9 pages.` on both runs).
- `python3 tests/test_appearance.py`, `python3 tests/test_home.py`, `python3 tests/test_academy.py`, and `python3 tests/test_sw71_visual.py` against `/opt/ms-playwright/chromium-1255/chrome-linux64/chrome` — all passed.

## Untested Areas & Limitations

- Live Render hosting, CDN assets (`cdn.tailwindcss.com`, `cdn.plot.ly`, `@supabase/supabase-js`), and edge `X-Robots-Tag` headers remain outside offline worker scope; browser tests stubbed external scripts offline.
- `SW-73` integrated Playwright tests against the built preview remain separate work.

## Preview Steps

1. Run `python3 review/build.py` from the repository root (`review-dist/` is created with `.sethiway-preview-build`).
2. Re-run `python3 review/build.py` to confirm clean deterministic reruns; verify an unowned non-empty folder passed to `--output` exits `1` without touching sentinel files.
3. Serve over HTTP (`python3 -m http.server 8000 --directory review-dist`), check `robots.txt`, confirm `admin.html` returns `404`, and test `#idea-form` submission blocking on `index.html`.

