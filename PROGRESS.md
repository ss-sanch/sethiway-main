# SW-80 Progress

- **ID:** SW-80
- **Status:** SUBMITTED
- **Owner:** Gemini in Antigravity (`gemini/sw-80-home-rotation`)
- **Base SHA:** `1c4208e25c953b20fa197594e3bfaa92e5d46230` (`main`)
- **Changed / Added Paths:**
  - `company-example.js`
  - `visual.css`
  - `apple-mark.svg`
  - `googl-mark.svg`
  - `tests/sw80/test_sw80_home_rotation.py`
  - `PROGRESS.md`

## Summary of Changes

1. **Company-change animation without figure interpolation (`company-example.js`, `visual.css`):**
   - Added a short crossfade and gentle horizontal slide (outgoing `aria-hidden` `inert` `.sw-example-ghost` snapshot fading out 200 ms with `-10px` slide; incoming `.company-head`, `.reading`, `.scale`, and `.source-line` fading in 260 ms from `+10px`).
   - Added a coordinated bar entrance (`scaleY(0.12 -> 1)` and opacity reveal from `transform-origin: bottom center` with subtle stagger) while temporarily suppressing CSS `height` transitions (`is-company-switching`) during company switches so bar heights never interpolate between unrelated companies and financial figures never tween through intermediate values.
   - Preserved stable `.company-example` dimensions (`position: relative; overflow: hidden`, `min-height` and single-line header constraints across viewports) and cancelled/cleaned up in-flight transitions on rapid switching.
   - Respected `prefers-reduced-motion: reduce` in both JS and CSS (no ghost creation, no WAAPI animations, `transition: none !important`, `animation: none !important`).
2. **Automatic rotation and interaction resume (`company-example.js`):**
   - Fixed manual ticker selection (`MSFT`, `AAPL`, `GOOGL` buttons) so it no longer switches off rotation indefinitely (`pausedByUser` is tracked separately from hover/focus pausing).
   - Preserved 12-second reading time and resumed rotation 12 seconds after interaction (`:hover`, `:focus-within`) ends, unless deliberately paused via the `Ⅱ` / `▶` button or blocked by `prefers-reduced-motion: reduce`.
   - Kept keyboard navigation (`ArrowLeft`, `ArrowRight`, `Home`, `End`), tab-visibility pause/resume (`visibilitychange`), and explicit Play (`toggle` click).
3. **Locally served Apple and Alphabet (GOOGL) marks with fallbacks (`apple-mark.svg`, `googl-mark.svg`, `company-example.js`, `visual.css`):**
   - Added root-level local SVG marks (`apple-mark.svg`, `googl-mark.svg`) so existing build and preview scripts include them automatically without external requests.
   - Replaced the `'A'`/`'A'` letter placeholders with `<img>` elements loading `apple-mark.svg` and `googl-mark.svg` inside a high-contrast light badge, with distinct `'A'` and `'G'` fallbacks (`.is-fallback`) styled for readable contrast in both light and dark themes if images fail to load.

## Checks Run (Offline, Synthetic / Local Assets)

- `node --check company-example.js` -> passed (`Syntax OK`).
- `python3 tests/sw80/test_sw80_home_rotation.py /usr/bin/google-chrome` -> passed (4/4 test groups):
  - Desktop (1440×900) initial 12 s rotation (`MSFT -> AAPL -> GOOGL -> MSFT`), manual selection pause while interacting and 12 s resume after `pointerleave` + `blur`, hover pause/resume, keyboard bar navigation pause/resume, `visibilitychange` background tab pause/resume, deliberate pause persistence across manual selection, and explicit Play behaviour.
  - Crossfade `.sw-example-ghost` creation (`aria-hidden="true"`), selector uniqueness, ghost cleanup, exact non-interpolated bar heights and reading figures, rapid switching (`MSFT -> AAPL -> GOOGL`), and `prefers-reduced-motion: reduce` (no animations, no auto-rotation, manual selection stays paused).
  - Viewports `1440×900`, `390×844`, and `320×680` in both Light and Dark themes: zero horizontal overflow, identical card/header/reading dimensions across `MSFT`, `AAPL`, `GOOGL`, and `FY2016` vs `FY2025`, local SVG load verification (`complete && naturalWidth > 0`), and blocked-SVG fallback verification (`'A'` / `'G'` with measured contrast >= 4.5:1 in both themes).
  - Mobile touch context (`390×844`, `has_touch=True`): tap ticker selection and 12 s resume after tapping outside / blurring.
- `python3 tests/test_appearance.py /usr/bin/google-chrome` -> passed (`account`, `index`, `sethistock`, `sethimacro`, `sethiportfolio`, `sethiquant`, `sethigames` controls OK across 320–1440 px in Light and Dark themes).

## Untested Areas & Limitations

- Existing `tests/test_sw71_visual.py` was left unmodified (out of SW-80 scope); note line 51 of that file previously asserted the old buggy behaviour (`GOOGL` remaining static 14 s after manual selection and interaction end) and should be updated by the coordinator upon integration.
- Live deployment, CDN caching headers (`?v=71` query string on `index.html`), and real external telemetry/accounts were not tested (offline local assets only).

## Preview Steps

1. Serve the branch locally (for example `python3 -m http.server 8000`) and open `http://localhost:8000/index.html`, or run `python3 tests/sw80/test_sw80_home_rotation.py /usr/bin/google-chrome`.
2. Confirm Apple and Alphabet (GOOGL) marks render cleanly in Light and Dark themes at 320, 390, and 1440 px.
3. Click `AAPL` or `GOOGL`, move the pointer outside the card and clear focus, and verify rotation resumes to the next ticker after 12 seconds with a crossfade, gentle slide, and coordinated bar transition.
4. Click Pause (`Ⅱ`), confirm rotation stays stopped even after switching tickers and leaving the card, then click Play (`▶`) to confirm rotation resumes.
5. Enable OS/DevTools `prefers-reduced-motion: reduce` and verify transitions and automatic rotation are suppressed.
