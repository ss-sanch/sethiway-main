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

# SW-73 · Offline Preview Regression Journeys

SUBMITTED · 28 December 2026 · Gemini via Antigravity
Output branch `gemini/sw-73-preview-journeys` from base `320a382b2734c2a5c9f1df113f2883ee725d904c` (`review/site-preview`).

## Scope and changed paths

- `tests/sw73/fixtures.py` — synthetic JSON fixtures, offline Playwright route interceptor blocking all live external services, loopback HTTP server, and disposable preview builder (`temporary_preview_build`) using a fresh `TemporaryDirectory` so existing repository or output files are never modified.
- `tests/sw73/test_sw73_preview_journeys.py` — offline Playwright regression suite covering 320, 390 and 1440 px viewports in light and dark themes across preview sanitisation, Home demo, menus and keyboard access, landing carousel, stock search and history, Quant allocation, Macro, Portfolio and Games navigation, plus diagnostic defect probes.
- `tests/sw73/FINDINGS.md` — reproducible steps and proposed fixes for six verified preview defects (`SW73-F1`–`SW73-F6`), with no shared UI or build script writes.
- `PROGRESS.md` — handover record for SW-73.

## Tests run and results

- `python3 tests/sw73/test_sw73_preview_journeys.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome` — **PASSED** (all 9 regression groups + 6 verified diagnostic findings; zero page exceptions; zero unexpected external host requests):
  - `preview_sanitisation` — verified `robots.txt`, `noindex,nofollow,noarchive`, `Preview · ` titles, `Try Home` CTA, `home-demo.js` on `account.html`, removed `access_key`, stripped `web3forms` form actions, and excluded `admin.html` / `sethiportfolio-admin.html` output.
  - `viewport_and_theme_matrix` — verified `#sw-appearance` light/dark switching and header row geometry across 320, 390 and 1440 px on all 7 pages, plus zero horizontal overflow on native-CSS pages (`index`, `account`, `sethigames`).
  - `home_demo_journey` — verified `account.html` (`home-demo.js`) markets strip, paper portfolio chart, keyboard scrubbing, benchmark switch, holdings disclosure, create portfolio, watchlist add/remove, workspace customisation, quick actions, `Reset demo`, and 320 px dark mode.
  - `menu_keyboard_and_carousel_journey` — verified `company-example.js` 12 s auto-rotation (`MSFT` → `AAPL` → `GOOGL`), hover pause, measure picker, bar keyboard navigation, pause/play toggle, `prefers-reduced-motion: reduce`, `Ctrl+K` command palette (`ArrowDown`, `Tab` trap, `Escape` focus restore), 320 px mobile menu popover, and preview feedback alert guard.
  - `stock_search_and_history_journey` — verified `index.html` launcher validation/autocomplete, `sethistock.html` `MSFT` & `AAPL` synthetic analyses, stats tabs keyboard navigation, guest watchlist save & overflow scroll, `SethiStockStart` recent research (`sethiStockRecent:guest`), `#start-clear-recent` focus recovery, `#hub-continue`, and `FAILCO` recovery banner.
  - `quant_allocation_journey` — verified `allocation-view.js` ring totals (`100%` Allocated → `93%` Target 100%), invalid-weight validation, synthetic `POST /api/quant/risk/portfolio` baseline run, detail tab switching (`Stress`, `Corr`), Optimiser handoff, Options payoff disclosure, and `[data-quant-result]` panel switching.
  - `macro_journey` — verified `sethimacro.html` synthetic core/snapshot/calendar/AI payloads unlock the dashboard, populate KPIs, Macro Regime, and past/future calendar nodes, support `#currencies` navigation and `Refresh Data`.
  - `portfolio_journey` — verified `sethiportfolio.html` core valuation, holdings search filter (`:not([hidden])`), and Portfolio Lab tabs (`performance`, `risk`, `fx`, `whatif`) + diagnostic subtabs.
  - `games_navigation_journey` — verified navigation between `index.html`, `account.html` (`#progress`), `sethigames.html`, lesson start/back, Market Replay `#replay`/`#leave-replay`, `#scorecard` modal + `Escape`, `Tools` popover links, and `Home` return link.

## Unresolved limitations and untested areas

- CDN Tailwind (`cdn.tailwindcss.com`), CDN Plotly (`cdn.plot.ly`) and CDN Supabase (`cdn.jsdelivr.net`) are stubbed locally in `tests/sw73/fixtures.py` for offline execution; therefore CSS overflow and visual chart rendering on the four CDN-dependent tool pages (`sethistock`, `sethiquant`, `sethimacro`, `sethiportfolio`) are not verified against real Tailwind/Plotly bundles.
- Integrated testing against the updated SW-72 builder remains pending until SW-72 is cleared by review (`--preview-dir /path/to/dist` is supported once cleared).
- Reproducible preview defects `SW73-F1`–`SW73-F6` are documented in `tests/sw73/FINDINGS.md` and left unmodified per SW-73 scope ("no shared UI writes").

## Preview steps

1. Run offline against a fresh disposable build:
   `python3 tests/sw73/test_sw73_preview_journeys.py /path/to/chromium`
2. Once SW-72's safe builder is cleared, run against the built output directory:
   `python3 tests/sw73/test_sw73_preview_journeys.py --chromium /path/to/chromium --preview-dir /path/to/built-preview`
