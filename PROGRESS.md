# PROGRESS · SW-38

## SW-38 • SUBMITTED • 24 December 2026

- **Task ID**: `SW-38`
- **Status**: **SUBMITTED**
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-38-tool-colours`
- **Pinned base SHA**: `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` (`main`)
- **Queue selection note**: Fetched `overnight/sethiway-pilot` (`7d3a367529fa0d2b12279dd14e0395191c8b5ca4`) and read `AGENTS.md`, `BACKLOG.md`, `REVIEW.md` and `DESIGN.md`. `SW-27` (`9185087`), `SW-28` (`813281f`), `SW-52` (`3f341ed`), `SW-53` (`8b95862`), `SW-54` (`28c1d57`), `SW-55` (`5d3761b`), `SW-36` (`d8c605d`), `SW-37` (`873145a`), `SW-32` (`2c2c20a`) and `SW-58` (`d51418d`) are already marked `SUBMITTED` on their remote branches with no revision requested in `REVIEW.md`. `SW-38` had no remote output branch and was the first eligible `Ready for Gemini` item.

### Changed paths

- `sethiway-header.css`
- `hub.css`
- `stock-workspace.css`
- `index.html`
- `sethimacro.html`
- `sethistock.html`
- `sethiportfolio.html`
- `sethiquant.html`
- `sethigames.html`
- `tests/sw38/test_sw38_palette.cjs`
- `tests/sw38/test_sw38_browser.py`
- `tests/sw38/results/baseline-browser.json`
- `tests/sw38/results/verify-browser.json`
- `PROGRESS.md`

No changes were made to `main`, management files, `account.html`, `sethiway-members.js`, `sethiway-account.js`, `sethiway-history.js`, `tool-navigation.js`, `privacy.html`, `terms.html`, `market-risk-lab-v2.html`, calculations, financial gain/loss colours, accounts, secrets or live data.

### Palette tokens and contrast

Defined shared CSS custom properties on `:root` in `sethiway-header.css` (and bumped stylesheet query keys to `sethiway-header.css?v=4`, `hub.css?v=sw38` and `stock-workspace.css?v=compact2`):

| Tool | Graphic accent | Text accent (light) | Dark-surface accent | Contrast notes |
| --- | --- | --- | --- | --- |
| SethiMacro | `#c81e1e` | `#c81e1e` | — | `5.21:1`–`5.74:1` across `#f3f4f6`, `#eff6ff`, `#f5f8fb`, `#f9fafb`, `#ffffff` |
| SethiStock | `#00876c` (existing hub green) | `#007a61` | — | `4.82:1`–`5.31:1` across light surfaces (including menu hover `#f3f4f6` and palette active `#eff6ff`) |
| SethiPortfolio | `#9a5b00` | `#9a5b00` | — | `4.93:1`–`5.43:1` across light surfaces (darkened slightly from `#ac6500` / `#a16207` so `#f3f4f6` hover clears AA) |
| SethiQuant | `#2563eb` (replaces legacy `#7451cf` purple) | `#2563eb` | — | `4.70:1`–`5.17:1` across light surfaces; aligns with action blue |
| SethiGames | `#7c3aed` | `#7c3aed` | `#c4b5fd` text / `#a78bfa` dot | `5.18:1`–`5.70:1` on light; `9.59:1` on `#0a1830` navy, `6.26:1` on `#432287` banner glow, `6.51:1` dot on `#0a1830` |

### Summary of changes

1. **Tool pages (`sethimacro.html`, `sethistock.html`, `sethiportfolio.html`, `sethiquant.html`, `sethigames.html`)**: Applied `.tool-title--macro` (red), `.stock-toolbar h1 span` (green), `.tool-title--portfolio` / `.portfolio-name-accent` (gold), `.tool-title--quant` (blue) and `.tool-title--games` (violet `#7C3AED`). Preserved compact title sizes, `#macro-data-status` styling, primary blue CTAs (`#search-btn`, Market Replay `.primary` when enabled) and all gain/loss colours (`#007651`, `#b02d42`, `#007553`, `#b33342`).
2. **Shared Tools / Menu popover (`sethiway-header.css` + all five tool pages)**: Rendered two-tone `Sethi<span>Tool</span>` links inside `#site-header-menu` with `Sethi` in `#101d31` ink, the suffix in each tool's AA-compliant accent colour, and a `3px` inset left accent stripe plus accent text on `:hover` / keyboard `:focus-visible`. Existing accessible link names remain contiguous (`SethiMacro`, `SethiStock`, `SethiPortfolio`, `SethiQuant`, `SethiGames`).
3. **Hub (`index.html`, `hub.css`)**:
   - Restored `.tool-macro` red (previously inherited blue `#306bce`), kept `.tool-stock` graphic green `#00876c`, tuned `.tool-portfolio` to gold `#9a5b00` (`#fef3c7` tint) and replaced legacy `.tool-quant` purple `#7451cf` with blue `#2563eb` (`#e9f2ff` tint).
   - Added two-tone `Sethi<span>Tool</span>` card headings matching tool pages while preserving exact heading height (`27.5 px`).
   - Updated `.game-feature` banner glow and controller emblem to violet, wrapped `SethiGames` inside `.game-wordmark` so flex `gap` never splits the wordmark (`0 px` gap), preserved the `Market Replay` badge and white action button, and coloured the header `Games` indicator dot violet (`#a78bfa` on dark desktop header, `#7c3aed` in white mobile popover).
   - Restored `#recently-added` ("Try an example") label and hover/focus border accents for Stock (green), Portfolio (gold) and Quant (blue).
   - Tagged command palette badges with `data-tool` and `min-width: 64px` so all five tools display distinct AA-compliant accents without clipping or wrapping (`Portfolio` single-line `18.6 px`, `scrollWidth=64 == clientWidth=64`), keeping blue row highlight and Escape focus restoration.
4. **CSP preserved**: `sethigames.html` keeps its strict `Content-Security-Policy` with zero inline scripts and zero external hosts.

### Tests run & results

All checks ran offline with local fixtures and zero external network requests.

1. **Offline Node palette, contrast and markup suite (`node tests/sw38/test_sw38_palette.cjs`)**: **`9/9 PASS, 0 FAIL`** (exit `0`). Minimum contrast across 25 light-surface/hover pairs is `4.70:1`; dark-surface Games pairs are `9.59:1` (`#0a1830`), `6.26:1` (`#432287`) and `6.51:1` (header dot).
2. **Existing regression test (`node tests/test-sethistock-company-drivers.cjs`)**: **PASS** (`Phase 3E Company Drivers regression checks passed.`).
3. **Offline Playwright Chromium suite (`python3 tests/sw38/test_sw38_browser.py --executable-path /usr/bin/google-chrome`)**:
   - Baseline capture (`a3079e0`, `--mode baseline`): recorded to `tests/sw38/results/baseline-browser.json`.
   - Verification (`SW-38`, `--mode verify`): **`71/71 PASS, 0 FAIL`** (exit `0`), recorded to `tests/sw38/results/verify-browser.json`.
   - Private screenshots inspected visually (kept outside Git) for hub desktop/mobile, Games banner desktop/mobile, command palette desktop, SethiGames desktop/mobile with keyboard focus stripe, SethiStock desktop/mobile and SethiMacro desktop with keyboard focus stripe.

### Before / after measurements (from `tests/sw38/results/`)

| Surface | Baseline (`a3079e0`) | After (`SW-38`) |
| --- | --- | --- |
| Hub Macro card (`h3` / art) | `rgb(16, 29, 49)` / `rgb(48, 107, 206)` (blue) | `rgb(200, 30, 30)` / `rgb(200, 30, 30)` (red) |
| Hub Stock card (`h3` / art) | `rgb(16, 29, 49)` / `rgb(0, 135, 108)` | `rgb(0, 122, 97)` / `rgb(0, 135, 108)` (green) |
| Hub Portfolio card (`h3` / art) | `rgb(16, 29, 49)` / `rgb(191, 103, 27)` | `rgb(154, 91, 0)` / `rgb(154, 91, 0)` (gold) |
| Hub Quant card (`h3` / art) | `rgb(16, 29, 49)` / `rgb(116, 81, 207)` (purple) | `rgb(37, 99, 235)` / `rgb(37, 99, 235)` (blue) |
| Hub card `h3` height (`1440 px`) | `27.5 px` | `27.5 px` |
| Hub Games dot (desktop / mobile `390 px`) | `rgb(100, 156, 255)` / `rgb(100, 156, 255)` | `rgb(167, 139, 250)` / `rgb(124, 58, 237)` |
| Hub Games banner wordmark / emblem | plain white / `#518cff` | `rgb(196, 181, 253)` (`0 px` gap) / `#a78bfa` |
| Hub Try an example (Stock / Portfolio / Quant) | all `rgb(29, 78, 216)` | `rgb(0, 122, 97)` / `rgb(154, 91, 0)` / `rgb(37, 99, 235)` |
| Tool `<h1>` suffix (Macro / Stock / Portfolio / Quant / Games) | blue / blue / `rgb(172, 101, 0)` / blue / blue | `rgb(200, 30, 30)` / `rgb(0, 122, 97)` / `rgb(154, 91, 0)` / `rgb(37, 99, 235)` / `rgb(124, 58, 237)` (`0 px` gap on all five) |
| Header heights (`320 / 390 / 1440 px`) | Hub `62 / 62 / 72`, Tools `64 / 64 / 64` | Identical (`62 / 62 / 72`, `64 / 64 / 64`) |
| Overflow X — real CSS (`index.html`, `sethigames.html`) | `0 px` at `320 / 390 / 1440` | `0 px` at `320 / 390 / 1440`, `0` page/console/CSP errors |
| Overflow X — `sethistock.html` (`stock-workspace.css` + stub Tailwind) | `0 px` at `320 / 390 / 1440` | `0 px` at `320 / 390 / 1440` |
| Overflow X — stub Tailwind (`sethimacro`, `sethiportfolio`, `sethiquant`) | `712 / 642 / 0`, `712 / 642 / 0`, `712 / 642 / 48` | Identical (`712 / 642 / 0`, `712 / 642 / 0`, `712 / 642 / 48`) |

### Limitations, offline substitutes & untested areas

- **Offline substitutes**: `index.html` and `sethigames.html` rendered with **100% real repository CSS**. For `sethimacro.html`, `sethistock.html`, `sethiportfolio.html` and `sethiquant.html`, `cdn.tailwindcss.com` was replaced with a minimal utility stub and `cdn.plot.ly` / `@supabase/supabase-js` with no-op stubs; all other external hosts were aborted. On those four pages, stub console/page errors and unstyled responsive overflow (e.g. unstyled spinner SVG in `sethimacro.html` and `712`/`642` px mobile width from missing Tailwind classes) reflect the offline stub rather than `SW-38` changes (`baseline` matched identically). Real CDN Tailwind and Plotly rendering remain pending real local assets (`SW-06` / `SW-14`).
- **Dark mode and newer `main` commits**: `SW-42`/`SW-43` (Home navigation and Light/Dark/Match theme switcher, released later on `main` at `103ec26`) and Games release `fdabe2d` are **not** present on the pinned base `a3079e0`. Before integrating `SW-38`, reconcile `sethiway-header.css`, `hub.css`, `index.html`, `sethigames.html` and tool headers with `103ec26`/`fdabe2d` and verify **Dark mode** contrast for `#c81e1e`, `#007a61`, `#9a5b00`, `#2563eb` and `#7c3aed` (likely swapping light-tinted variants on dark surfaces, similar to `--tool-games-on-dark: #c4b5fd`).
- **Out-of-scope follow-up**: Reconcile `sethimacro.html` with `SW-32` / `SW-53` / `SW-55`, `sethistock.html` with `SW-36`, `sethiportfolio.html` with `SW-37` / `SW-28`, and `sethigames.html` with `SW-58` before release. Safari/iOS/Firefox and full authenticated member header checks remain untested.

### Preview steps

1. Check out `gemini/sw-38-tool-colours` (base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`).
2. Run offline Node checks:
   - `node tests/sw38/test_sw38_palette.cjs` (expect `9/9 PASS, 0 FAIL`)
   - `node tests/test-sethistock-company-drivers.cjs` (expect pass)
3. Run offline Playwright Chromium checks:
   - `python3 tests/sw38/test_sw38_browser.py --mode baseline --executable-path /usr/bin/google-chrome`
   - `python3 tests/sw38/test_sw38_browser.py --mode verify --executable-path /usr/bin/google-chrome` (expect `71/71 PASS, 0 FAIL`)
   - Optionally pass `--screenshot-dir /tmp/sw38-preview` to inspect private screenshots without committing them.
4. For manual visual inspection, serve the repo root locally (`python3 -m http.server 8000`) and open `index.html`, `sethigames.html` (real CSS offline) and the four remaining tool pages, toggling `Tools`/`Menu` and the `Ctrl+K` search palette across `320`, `390` and `1440 px`.
