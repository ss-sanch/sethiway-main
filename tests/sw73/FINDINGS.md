# SW-73 · Offline Preview Journey Findings

Verified in a real disposable source copy (no symlinks) with explicit isolated output via `tests/sw73/test_sw73_preview_journeys.py`:
- **Baseline (`320a382b2734c2a5c9f1df113f2883ee725d904c`):** 6 findings (`SW73-F1`–`SW73-F6`) reproduced.
- **Integrated with SW-72 (`e5755bbad0e97f42bc34021ae7f35d6d7bbfd550`):** `SW73-F2` and `SW73-F3` resolved; `SW73-F6` partially mitigated by `review-guard.js` on tool pages (`review/home-demo.js` still affected); `SW73-F1`, `SW73-F4`, `SW73-F5` remain open.

## Reproducible Findings and Proposed Fixes

### SW73-F1 · Home demo cross-page history stays empty
- **Status:** Open on baseline (`320a382b`) and SW-72 (`e5755bb`).
- **Area:** Home demo / `Continue researching` (`account.html`, `home-nav.js`)
- **Reproduce:** Open `sethistock.html?ticker=MSFT` in the built preview, allow analysis to complete, then open `account.html`. `localStorage.getItem('sw-recent-1:demo')` is `null` and `#recent-panel` shows no tool visit.
- **Cause:** `review/build.py` swaps `sethiway-members.js` for `home-demo.js` only on `account.html`. Tool pages still load `sethiway-members.js` with `session = null`, so `home-nav.js` `remember()` exits early.
- **Proposed fix (in SW-72 `review/build.py` / `review/home-demo.js`):** Inject a read-only demo session shim (or load `home-demo.js` session metadata without overriding tool APIs) across tool pages in the preview build, or guard demo history recording explicitly for preview mode.

### SW73-F2 · Portfolio header button keeps `"Portfolio Admin"` label
- **Status:** Reproduced on baseline (`320a382b`); **resolved in SW-72 (`e5755bb`)** (`Portfolio Admin` anchor stripped from built `sethiportfolio.html`).
- **Area:** Preview build / `sethiportfolio.html` navigation
- **Reproduce (baseline):** Open `sethiportfolio.html` in the baseline preview and inspect the secondary header button (`.site-header__secondary`).
- **Cause:** Baseline `review/build.py` rewrites `href="sethiportfolio-admin.html"` to `href="account.html"` while leaving the visible label `Portfolio Admin` and `title="Open the protected SethiPortfolio control panel"`.

### SW73-F3 · JavaScript redirects to excluded admin pages remain
- **Status:** Reproduced on baseline (`320a382b`); **resolved in SW-72 (`e5755bb`)** (`#login-modal` removed from `index.html`, `openPortfolioAdminFromStock()` stubbed and `Add to Portfolio` button removed from `sethistock.html`).
- **Area:** Preview build / `index.html` and `sethistock.html`
- **Reproduce (baseline):** Search baseline built `index.html` for `window.location.href = 'admin.html'` and built `sethistock.html` for `sethiportfolio-admin.html`. Neither `admin.html` nor `sethiportfolio-admin.html` is emitted by `review/build.py`.

### SW73-F4 · `Reset demo` retains customised Home name
- **Status:** Open on baseline (`320a382b`) and SW-72 (`e5755bb`).
- **Area:** Home demo (`review/home-demo.js`, `home.js`)
- **Reproduce:** On preview `account.html`, open `Customise`, enter `PersistedName` in `#personal-name`, then open the profile menu and click `Reset demo` (`#sign-out`). After reload, `#hello` still shows `PersistedName` instead of `Alex`.
- **Cause:** `home.js` persists `#personal-name` to `localStorage['sw-first-name:demo']`, whereas `review/home-demo.js` only calls `location.reload()` without clearing demo `localStorage` keys.
- **Proposed fix (in `review/home-demo.js`):** Clear `sw-first-name:demo` and `sw-welcome:demo` (and optional demo keys) in the `#sign-out` click handler before calling `location.reload()`.

### SW73-F5 · Macro and Portfolio crash if CDN Plotly fails offline
- **Status:** Open on baseline (`320a382b`) and SW-72 (`e5755bb`).
- **Area:** `sethimacro.html`, `sethiportfolio.html`
- **Reproduce:** Open `sethimacro.html` or `sethiportfolio.html` with `cdn.plot.ly` blocked/aborted while API fixtures resolve. `renderMacroData` and `showPortfolioData` throw `ReferenceError: Plotly is not defined`.
- **Cause:** Unlike `sethistock.html` (which checks `typeof Plotly !== 'undefined'`), `sethimacro.html` and `sethiportfolio.html` invoke `Plotly.newPlot` / `Plotly.react` unguarded.
- **Proposed fix:** Wrap `Plotly.newPlot` / `Plotly.react` / `Plotly.Plots.resize` calls in `sethimacro.html` and `sethiportfolio.html` with a `typeof Plotly !== 'undefined'` guard and show a plain fallback message when unavailable.

### SW73-F6 · Fetch wrappers assume strings; `home-demo.js` overrides `review-guard.js` on `account.html`
- **Status:** Open on baseline (`320a382b`); **partially mitigated in SW-72 (`e5755bb`)** (`review-guard.js` normalises `Request` inputs and blocks `markowitz_telemetry`, `/telemetry/`, and `web3forms.com` across tool pages, while `review/home-demo.js` on `account.html` still overrides `window.fetch` and calls `url.includes(...)`).
- **Area:** `review/home-demo.js`, `sethiquant.html`
- **Reproduce:** Inspect `review/home-demo.js` (`url.includes(...)` on line 13); on baseline without `review-guard.js`, `sethiquant.html` also writes to Supabase `markowitz_telemetry` without a `/telemetry/` path.
- **Proposed fix:** Normalise `const url = typeof input === 'string' ? input : String(input?.url || '')` in `review/home-demo.js` (and delegate or guard before falling back).
