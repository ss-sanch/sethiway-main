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

# SW-74 · Preview Data Adapter

- **Task ID**: `SW-74`
- **Status**: **SUBMITTED**
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-74-preview-data`
- **Pinned base SHA**: `320a382b2734c2a5c9f1df113f2883ee725d904c` (`review/site-preview`)
- **Queue selection note**: Fetched `origin/overnight/sethiway-pilot` (`3a16e93e28f2ad0712ef8b7b383a0aaccb4d7ada`) and checked `AGENTS.md`, `BACKLOG.md`, `REVIEW.md`, `DESIGN.md` and remote `gemini/` heads. `SW-80` (`5aeb440`) and `SW-72` (`9b3983a`) have prior submissions with coordinator revision requests; `SW-73` is parked awaiting a safe `SW-72` build for integrated tests; `SW-74` was at the starter SHA `320a382` and marked independent.

## Changed Paths

- `review/data-preview.js` — Preview-only data adapter, cross-origin audit manifest (`window.SethiWayPreviewData`), telemetry/Web3Forms suppression, honest provenance preservation, and tool-specific unavailable/blocked status + accessible retry controls.
- `tests/sw74/fixtures.json` — Synthetic offline fixtures for Macro, Portfolio, Stock and Quant.
- `tests/sw74/test_sw74_audit.cjs` — Offline Node code-audit and unit suite (7 checks).
- `tests/sw74/test_sw74_browser.py` — Offline Playwright Chromium suite simulating `https://preview.sethiway.com` and `https://sethiway-preview.onrender.com` across `320`, `390` and `1440 px` in Light and Dark themes (8 test groups).
- `PROGRESS.md` — This handover record.

No edits were made to `review/build.py` or any production HTML, CSS, or JS files.

## Cross-Origin Request Audit (`preview.sethiway.com` & `*.onrender.com`)

1. **`https://sethistock-api.onrender.com`** (Stock, Portfolio, Quant, Home launcher autocomplete)
   - Endpoints: `/api/runtime/status`, `/api/quote/{ticker}`, `/api/stock/{ticker}`, `/api/chart/{ticker}`, `/api/peers`, `/api/research/{ticker}`, `/api/sec/{ticker}/fundamentals/series`, `/autocomplete`, `/api/portfolio/{slug}/*` (`GET`/`POST`), `/api/quant/*` (`GET`/`POST`).
   - Preview risk: CORS rejections when served from `preview.sethiway.com` or `*.onrender.com` surface identically to network errors (`TypeError: Failed to fetch`), alongside Render cold-start timeouts and 5xx errors. Without an adapter, `sethiportfolio.html` left KPI cards stuck on `Loading…` with no retry button, and `sethiquant.html` surfaced raw `Failed to fetch` or blamed `Check tickers`.
2. **`https://sethimacro.sethiway.com`** (SethiMacro, Home calendar)
   - Endpoints: 7 core pillars (`/api/pillar-jobs`, `pillar-rates`, `pillar-gdp`, `pillar-fx`, `quant-signals`, `pillar-yield-curve`, `pillar-commodities`), `/api/calendar-timeline`, `/api/macro-ai`.
   - Preview risk: When all core endpoints and Supabase snapshots failed or were blocked, `sethimacro.html` remained locked behind `#global-loader` (`opacity-30 pointer-events-none`) and set `#macro-data-status` to a misleading `"Partial data. Some figures are cached."` with no retry control.
3. **`https://sethimacro.onrender.com`** (SethiStock DCF macro bridge)
   - Endpoint: `/api/pillar-rates` (non-blocking optional calibration; defaults safely to manual discount rate).
4. **`https://gqqftksplktxfrilltsx.supabase.co`** (Public snapshots & Member auth)
   - Read-only snapshots (`/rest/v1/sethistock_public_snapshots`, `/rest/v1/sethimacro_public_snapshots`): preserved intact and labelled `Cached` with their real `generated_at`/`quote_updated_at`/`updated_at` timestamps (or `snapshot time unknown` when absent).
   - Member auth & watchlist (`/auth/v1/*`, `/rest/v1/sethiway_member_watchlist`): `sethiway-members.js` enforces its strict hostname allowlist (`sethiway.com`, `www.sethiway.com`, `localhost`, `127.0.0.1`, `[::1]`) and remains rejected on `preview.sethiway.com` and `*.onrender.com`.
5. **Telemetry & Form Endpoints** (`/api/telemetry/log`, `/api/telemetry/sethistock-load`, `markowitz_telemetry`, `https://api.web3forms.com/submit`)
   - Cleanly suppressed with empty `{}` responses in preview so test runs and preview visitors do not pollute production telemetry or trigger emails.
6. **Third-party CDNs** (`cdn.tailwindcss.com`, `cdn.plot.ly`, `cdn.jsdelivr.net`, Google Fonts)
   - Remain external CDN dependencies; adapter injects self-contained CSS (`#sw-preview-data-styles`) using `appearance.css`/`visual.css` variables so injected status banners and retry controls render cleanly in Light and Dark themes even when CDNs are offline.

No CORS proxy is used, and no origin or authentication controls are loosened.

## Script Inclusion Instructions for Coordinator

When integrating into `review/build.py` (within the safe preview build):

1. Copy `review/data-preview.js` into the preview output directory as `data-preview.js`:
   ```python
   shutil.copyfile('review/data-preview.js', out / 'data-preview.js')
   ```
2. Inject `<script src="data-preview.js"></script>` inside `<head>` on public pages **before** body scripts execute (immediately after the existing inline preview `<script>` block injected by `review/build.py`), for example:
   ```html
   <script src="data-preview.js"></script>
   ```
3. On `account.html` (`data-tool="home"`), `review/data-preview.js` intentionally leaves `window.fetch` untouched so `review/home-demo.js` continues to serve the synthetic Home workspace demo.
4. No changes are required to `sethistock.html`, `sethimacro.html`, `sethiportfolio.html`, `sethiquant.html`, `sethigames.html`, `index.html`, or `sethiway-members.js`.

## Checks Run (Offline, Synthetic Fixtures)

- `node --check review/data-preview.js` -> passed.
- `node tests/sw74/test_sw74_audit.cjs` -> passed (**7/7**):
  - Verified `CROSS_ORIGIN_AUDIT` covers every non-CDN external origin referenced across 13 public HTML/JS files.
  - Verified `preview.sethiway.com` and `sethiway-preview.onrender.com` audit metadata (`usesProxy: false`, `loosensAuthOrOriginControls: false`).
  - Verified `sethiway-members.js` strict hostname allowlist excludes preview hosts.
  - Verified endpoint classification (`neq.macro-ai` vs `eq.macro-ai`, telemetry vs read-only snapshot vs auth), failure classification, and timestamp provenance formatting (fresh, stale, future, missing, blank, invalid).
- `python3 tests/sw74/test_sw74_browser.py --executable-path /usr/bin/google-chrome` -> passed (**8/8**):
  - Verified `SethiWayMembers.connect()` rejects on `https://preview.sethiway.com` and `https://sethiway-preview.onrender.com` with zero telemetry leaks.
  - Verified `sethimacro.html` total block clears `#global-loader`, avoids false `"Partial data"`, displays `#preview-macro-banner`, and recovers cleanly via keyboard `Enter` on `#preview-macro-retry`.
  - Verified `sethimacro.html` cached snapshot preserves `24 Dec 2026` UTC timestamp (and reports `snapshot time unknown` when timestamps are missing) without claiming `"Live data"`, and partial live (`3/7`) reports `Partial live data (3/7)`.
  - Verified `sethiportfolio.html` clears stuck `Loading…` KPIs, adds `#preview-portfolio-retry`, recovers on click, and preserves `Showing saved data from ...` provenance when refresh fails.
  - Verified `sethistock.html` preserves `CACHED` dated provenance on snapshot fallback and recovers to live on `Retry MSFT`.
  - Verified `sethiquant.html` surfaces `5.00%` risk-free rate fallback provenance, clarifies blocked Markowitz/Risk Lab errors without blaming tickers, preserves positions, and recovers portfolio import on `#preview-quant-import-retry`.
  - Verified Light and Dark themes at `320 × 680`, `390 × 844`, and `1440 × 900 px` with zero internal or parent-container overflow on injected elements.
- `python3 tests/test_sw71_visual.py /usr/bin/google-chrome` -> passed (existing base regression checks).
- `python3 tests/test_appearance.py /usr/bin/google-chrome` -> passed (`account`, `index`, `sethistock`, `sethimacro`, `sethiportfolio`, `sethiquant`, `sethigames`).

## Limitations & Untested Areas

- Live server CORS headers on `sethistock-api.onrender.com` and `sethimacro.sethiway.com` from live `https://preview.sethiway.com` and `https://*.onrender.com` were not tested (offline simulated routes only).
- Tailwind CSS CDN (`cdn.tailwindcss.com`) and Plotly CDN (`cdn.plot.ly`) were blocked/stubbed offline; pre-existing CDN-dependent layout elements (such as unstyled `logo.png` footer dimensions and Quant card padding at `320 px` offline) were observed outside `SW-74` scope.
- Screen-reader speech output and physical touch hardware were not tested.

## Preview & Verification Steps

1. Check out `gemini/sw-74-preview-data`.
2. Run offline verification from the repository root:
   ```bash
   node --check review/data-preview.js
   node tests/sw74/test_sw74_audit.cjs
   python3 tests/sw74/test_sw74_browser.py --executable-path /usr/bin/google-chrome
   ```
3. To test with the coordinator preview build, integrate the two script-inclusion lines above into a safe preview build and inspect `sethimacro.html`, `sethiportfolio.html`, `sethistock.html` and `sethiquant.html` with network blocking enabled/disabled.
