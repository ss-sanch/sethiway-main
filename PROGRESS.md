# SW-80 Progress

- **ID:** SW-80
- **Status:** SUBMITTED
- **Owner:** Gemini in Antigravity (`gemini/sw-80-home-rotation`)
- **Base SHA:** `1c4208e25c953b20fa197594e3bfaa92e5d46230` (`main`)
- **Prior Reviewed Head:** `5aeb44071e58ccedb15859d26b0e086bed8446da`
- **Changed / Added / Removed Paths:**
  - `company-example.js`
  - `visual.css`
  - `tests/sw80/test_sw80_home_rotation.py`
  - `tests/test_sw71_visual.py` (obsolete SW-71 timer assertion updated only)
  - `PROGRESS.md`
  - Removed `apple-mark.svg` and `googl-mark.svg` (no approved provenance; readable fallbacks retained pending approval)

## Summary of Changes

1. **Company-change animation without figure interpolation (`company-example.js`, `visual.css`):**
   - Added a short crossfade and gentle horizontal slide (outgoing `aria-hidden` `inert` `.sw-example-ghost` snapshot fading out over 200 ms with `-10px` slide; incoming `.company-head`, `.reading`, `.scale`, and `.source-line` fading in over 260 ms from `+10px`).
   - Added a coordinated bar entrance (`scaleY(0.12 -> 1)` and opacity reveal from `transform-origin: bottom center` with subtle stagger) while temporarily suppressing CSS `height` transitions (`is-company-switching`) during company switches so bar heights never interpolate between unrelated companies and financial figures never tween through intermediate values.
   - Preserved stable `.company-example` dimensions (`position: relative; overflow: hidden`, `min-height` and single-line header constraints across viewports) and cancelled/cleaned up in-flight transitions on rapid switching.
   - Respected `prefers-reduced-motion: reduce` in both JS and CSS (no ghost creation, no WAAPI animations, `transition: none !important`, `animation: none !important`).
2. **Automatic rotation and interaction resume (`company-example.js`):**
   - Fixed manual ticker selection (`MSFT`, `AAPL`, `GOOGL` buttons) so it no longer switches off rotation indefinitely (`pausedByUser` is tracked separately from hover/focus pausing).
   - Preserved 12-second reading time and resumed rotation 12 seconds after interaction (`:hover`, `:focus-within`) ends, unless deliberately paused via the `Ⅱ` / `▶` button or blocked by `prefers-reduced-motion: reduce`.
   - Kept keyboard navigation (`ArrowLeft`, `ArrowRight`, `Home`, `End`), tab-visibility pause/resume (`visibilitychange`), and explicit Play (`toggle` click).
3. **Readable fallbacks retained pending approved logo provenance (`company-example.js`, `visual.css`):**
   - Removed the unapproved third-party `apple-mark.svg` and `googl-mark.svg` files from the branch because no approved asset provenance exists in the repository.
   - Retained distinct, high-contrast readable fallback badges (`'A'` for Apple and `'G'` for Alphabet/`GOOGL` via `.ms-mark.is-fallback`) in both light and dark themes with zero broken image requests on load, replacing the old ambiguous `'A'`/`'A'` placeholders.
   - Kept `renderMark` image loading (`company.logo` or optional `data-logo-*` attribute) and `error`/`!naturalWidth` fallback logic ready so approved local assets can be wired in once supplied.
4. **28 December revision updates (`tests/test_sw71_visual.py`, `tests/sw80/test_sw80_home_rotation.py`):**
   - Updated only the obsolete SW-71 timer assertion in `tests/test_sw71_visual.py` (expecting rotation to resume from `GOOGL` to `MSFT` 12 seconds after manual selection and interaction end, then testing `.rotation` pause and replay).
   - Expanded `tests/sw80/test_sw80_home_rotation.py` to test default readable fallbacks (zero failed network requests, measured contrast >= 4.5:1), `company-switch` keyboard focus/Enter pause and 12-second resume, synthetic local SVG loading, and failed-image fallback (both aborted and empty/corrupt SVG responses) across `320`, `390`, and `1440` px in both light and dark themes.

## Checks Run (Offline, Synthetic / Local Assets)

- `node --check company-example.js` -> passed (`Syntax OK`).
- `python3 tests/sw80/test_sw80_home_rotation.py /usr/bin/google-chrome` -> passed (4/4 test groups):
  - Desktop (1440×900) initial 12 s rotation (`MSFT -> AAPL -> GOOGL -> MSFT`), manual selection pause while interacting and 12 s resume after `pointerleave` + `blur`, hover pause/resume, keyboard bar navigation (`ArrowLeft`) and `company-switch` focus/`Enter` pause/resume, `visibilitychange` background tab pause/resume, deliberate pause persistence across manual selection, and explicit Play behaviour.
  - Crossfade `.sw-example-ghost` creation (`aria-hidden="true"`), selector uniqueness, ghost cleanup, exact non-interpolated bar heights and reading figures, rapid switching (`MSFT -> AAPL -> GOOGL`), and `prefers-reduced-motion: reduce` (no animations, no auto-rotation, manual selection stays paused).
  - Viewports `1440×900`, `390×844`, and `320×680` in both Light and Dark themes: zero horizontal overflow, identical card/header/reading dimensions across `MSFT`, `AAPL`, `GOOGL`, and `FY2016` vs `FY2025`, zero failed requests in default mode with `'A'` / `'G'` fallback contrast >= 4.5:1, synthetic local SVG load (`complete && naturalWidth > 0`), and failed-image fallback (`aborted` + `empty/corrupt` SVG) at `1440`, `390`, and `320` px in both Light and Dark themes with contrast >= 4.5:1.
  - Mobile touch context (`390×844`, `has_touch=True`): tap ticker selection and 12 s resume after tapping outside and blurring.
- `python3 tests/test_sw71_visual.py /usr/bin/google-chrome` -> passed (company rotation, pause/replay, reduced motion, keyboard navigation, sources, allocation totals, recent searches, focus recovery, and watchlist overflow).
- `python3 tests/test_appearance.py /usr/bin/google-chrome` -> passed (`account`, `index`, `sethistock`, `sethimacro`, `sethiportfolio`, `sethiquant`, `sethigames` controls OK across 320–1440 px in Light and Dark themes).

## Untested Areas & Limitations

- Official Apple and Alphabet (`GOOGL`) SVG brand marks remain unconfigured pending owner-approved assets; readable `'A'` / `'G'` fallback badges are shown meanwhile.
- Live deployment, CDN caching headers (`?v=71` query string on `index.html`), and real external telemetry/accounts were not tested (offline local assets and synthetic fixtures only).

## Preview Steps

1. Serve the branch locally (for example `python3 -m http.server 8000`) and open `http://localhost:8000/index.html`, or run `python3 tests/sw80/test_sw80_home_rotation.py /usr/bin/google-chrome` and `python3 tests/test_sw71_visual.py /usr/bin/google-chrome`.
2. Confirm Apple (`A`) and Alphabet (`G`) fallback badges and Microsoft mark render cleanly with stable card dimensions in Light and Dark themes at 320, 390, and 1440 px.
3. Click `AAPL` or `GOOGL`, move the pointer outside the card and clear focus, and verify rotation resumes to the next ticker after 12 seconds with a crossfade, gentle slide, and coordinated bar transition.
4. Click Pause (`Ⅱ`), confirm rotation stays stopped even after switching tickers and leaving the card, then click Play (`▶`) to confirm rotation resumes.
5. Enable OS/DevTools `prefers-reduced-motion: reduce` and verify transitions and automatic rotation are suppressed.
