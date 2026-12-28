# SW-73 · Offline Preview Journey Findings

Verified on base `320a382b2734c2a5c9f1df113f2883ee725d904c` (`review/site-preview`) using a disposable preview build in a fresh temporary directory via `python3 tests/sw73/test_sw73_preview_journeys.py`.

## Reproducible Findings and Proposed Fixes

### SW73-F1 · Home demo cross-page history stays empty
- **Area:** Home demo / `Continue researching` (`account.html`, `home-nav.js`)
- **Reproduce:** Open `sethistock.html?ticker=MSFT` in the built preview, allow analysis to complete, then open `account.html`. `localStorage.getItem('sw-recent-1:demo')` is `null` and `#recent-panel` shows no tool visit.
- **Cause:** `review/build.py` swaps `sethiway-members.js` for `home-demo.js` only on `account.html`. Tool pages still load `sethiway-members.js` with `session = null`, so `home-nav.js` `remember()` exits early.
- **Proposed fix (in SW-72 `review/build.py` / `review/home-demo.js`):** Inject a read-only demo session shim (or load `home-demo.js` session metadata without overriding tool APIs) across tool pages in the preview build, or guard demo history recording explicitly for preview mode.

### SW73-F2 · Portfolio header button keeps `"Portfolio Admin"` label
- **Area:** Preview build / `sethiportfolio.html` navigation
- **Reproduce:** Open `sethiportfolio.html` in the built preview and inspect the secondary header button (`.site-header__secondary`).
- **Cause:** `review/build.py` rewrites `href="sethiportfolio-admin.html"` to `href="account.html"` but leaves the visible label `Portfolio Admin` and `title="Open the protected SethiPortfolio control panel"`.
- **Proposed fix (in SW-72 `review/build.py`):** Remove or hide the `Portfolio Admin` button in preview output rather than relinking it to `account.html` under an admin label.

### SW73-F3 · JavaScript redirects to excluded admin pages remain
- **Area:** Preview build / `index.html` and `sethistock.html`
- **Reproduce:** Search built `index.html` for `window.location.href = 'admin.html'` and built `sethistock.html` for `sethiportfolio-admin.html`. Neither `admin.html` nor `sethiportfolio-admin.html` is emitted by `review/build.py`.
- **Cause:** `review/build.py` rewrites `href="..."` attributes and removes `#owner-tools` auto-open, but leaves programmatic `window.location.href` assignments intact.
- **Proposed fix (in SW-72 `review/build.py`):** Remove or inert `#login-modal` / `#admin-login-form` in preview `index.html`, and strip or guard `sethiportfolio-admin.html` navigation in preview `sethistock.html`.

### SW73-F4 · `Reset demo` retains customised Home name
- **Area:** Home demo (`review/home-demo.js`, `home.js`)
- **Reproduce:** On preview `account.html`, open `Customise`, enter `PersistedName` in `#personal-name`, then open the profile menu and click `Reset demo` (`#sign-out`). After reload, `#hello` still shows `PersistedName` instead of `Alex`.
- **Cause:** `home.js` persists `#personal-name` to `localStorage['sw-first-name:demo']`, whereas `review/home-demo.js` only calls `location.reload()` without clearing demo `localStorage` keys.
- **Proposed fix (in `review/home-demo.js`):** Clear `sw-first-name:demo` and `sw-welcome:demo` (and optional demo keys) in the `#sign-out` click handler before calling `location.reload()`.

### SW73-F5 · Macro and Portfolio crash if CDN Plotly fails offline
- **Area:** `sethimacro.html`, `sethiportfolio.html`
- **Reproduce:** Open `sethimacro.html` or `sethiportfolio.html` with `cdn.plot.ly` blocked/aborted while API fixtures resolve. `renderMacroData` and `showPortfolioData` throw `ReferenceError: Plotly is not defined`.
- **Cause:** Unlike `sethistock.html` (which checks `typeof Plotly !== 'undefined'`), `sethimacro.html` and `sethiportfolio.html` invoke `Plotly.newPlot` / `Plotly.react` unguarded.
- **Proposed fix:** Wrap `Plotly.newPlot` / `Plotly.react` / `Plotly.Plots.resize` calls in `sethimacro.html` and `sethiportfolio.html` with a `typeof Plotly !== 'undefined'` guard and show a plain fallback message when unavailable.

### SW73-F6 · Fetch wrappers assume strings and miss Supabase telemetry
- **Area:** `review/build.py`, `review/home-demo.js`, `sethiquant.html`
- **Reproduce:** Inspect `review/home-demo.js` (`url.includes(...)`) and `sethiquant.html` (`supabaseClient.from('markowitz_telemetry').insert(...)`).
- **Cause:** `home-demo.js` calls `.includes()` directly on the first `fetch` argument (which fails if a `Request` object is passed), and `sethiquant.html` writes telemetry via Supabase REST `markowitz_telemetry` rather than a `/telemetry/` path.
- **Proposed fix:** Normalise `const url = typeof input === 'string' ? input : String(input?.url || '')` in `review/build.py` and `review/home-demo.js`, and suppress `markowitz_telemetry` writes in preview mode.
