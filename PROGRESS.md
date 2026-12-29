# SethiWay Progress — gemini/sw-55-calendar

## SW-55 · SUBMITTED · 23 December 2026

- **Task ID**: `SW-55`
- **Status**: **SUBMITTED**
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-55-calendar`
- **Base branch / SHA**: `main` at `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`
- **Queue selection note**: Checked `origin/overnight/sethiway-pilot` (`AGENTS.md`, `BACKLOG.md`, `REVIEW.md`, `DESIGN.md`) and remote heads. `SW-27` (`9185087`), `SW-28` (`813281f`), `SW-58` (`d51418d`), `SW-52` (`3f341ed`), `SW-53` (`8b95862`), and `SW-54` (`28c1d57`) are already marked `SUBMITTED` with no revision requested in `REVIEW.md`. `SW-55` was the first eligible unassigned `gemini/` item.

### Scope & Paths Changed

Only calendar code, calendar tests/results, and this handover file were modified:

- `sethimacro.html` — scoped `.macro-calendar*` CSS (self-contained, independent of Tailwind CDN), accessible scrollable calendar markup (`#macro-calendar-section`, `#macro-calendar-viewport`, `#timeline-past`, `#timeline-today-events`, `#timeline-today-node`, `#timeline-future`, `#macro-calendar-ruler`, controls, fades, notes, outliers), calendar JS module (`SW55_CALENDAR_START`..`SW55_CALENDAR_END`), `hasCalPayload` guard in `renderMacroData`, and `renderMacroCalendarUnavailable()` fallback on calendar endpoint error. No other Macro sections, charts, calculations, headers, accounts, or files were modified.
- `tests/sw55/fixtures.json` — synthetic calendar fixtures (fixed clock `2026-12-22`, sparse events, both-edges 20-event overflow set, year rollover & stale/duplicate/invalid/XSS payload, dense adjacent cluster + same-day events, outliers, empty and malformed partial payloads).
- `tests/sw55/test_sw55_calendar_logic.cjs` — offline Node logic suite extracting the live `SW55_CALENDAR_START`..`SW55_CALENDAR_END` block from `sethimacro.html`.
- `tests/sw55/test_sw55_calendar_browser.py` — offline Playwright headless Chromium suite supporting `--mode baseline` and `--mode verify`.
- `tests/sw55/results/baseline-browser.json` — baseline defect reproduction on unmodified `a3079e0`.
- `tests/sw55/results/verify-browser.json` — post-fix verification report.
- `PROGRESS.md` — this record.

### Baseline Defects Reproduced on `a3079e0` (Fixed Clock: `22 December 2026`)

| Defect | Baseline (`a3079e0`) | After (`SW-55`) |
| --- | --- | --- |
| Sparse event positioning (`-14d` vs `-2d`, `+21d` vs `+2d`) | Fixed `150px` slots + `8px` gap: past ratio `2.14` (expected `7.0`), future ratio `2.14` (expected `10.5`) | Linear day scale `40px/day`: `maxErrPx=0.00`, past ratio `7.0`, future ratio `10.5` |
| Edge clipping & overflow (`bothEdges`, 20 events) | `overflow-x: hidden`, no scroll/Today/indicator. Fully visible: `0/20` (`320px`), `0/20` (`390px`), `8/20` (`1440px`), `10/20` (`1920px`) | Scrollable track (`overflow-x: auto`, touch enabled), `calSectionOverflowPx=0`, `todayOffsetFromCenter=0`, `overlaps=0`, left/right fades, `Earlier`/`Today`/`Later` buttons, off-screen counts, `Home`/`End`/`T`/`Arrow` keys |
| Year rollover (`2026` → `2027`) | Year omitted (`shows_year_2027: false`) | Year shown when calendar spans multiple years (e.g. `8 Dec 2026`, `12 Jan 2027`), dashed `1 Jan 2027` rollover line and label |
| Stale/duplicate bucketing | `2026-12-21` stayed in `future`, `2026-12-29` stayed in `past`, `2026-12-22` appeared twice | Reclassified from `dayOffset` relative to local `today` (`past` / `today` / `future`), sorted chronologically, deduplicated, same-day grouped cleanly on one tick |
| Local midnight timezone shift (`2026-12-22` at `00:05`/`23:55`) | `America/Los_Angeles` and `America/New_York` shifted `2026-12-21`→`20 Dec`, `2026-12-22`→`21 Dec`, `2026-12-23`→`22 Dec` | Direct `YYYY-MM-DD` calendar parsing + `timeZone: 'UTC'` formatting: all `10/10` checks across `America/Los_Angeles`, `America/New_York`, `Europe/London`, `Asia/Tokyo`, and `Pacific/Auckland` keep `TODAY 22 Dec` and exact event dates |
| Invalid dates & XSS escaping | `2026-02-30` and `""` rendered `Invalid Date`; raw `<img src=x onerror=...>` injected into DOM (triggering 404) | Strict Gregorian validation skips invalid dates with inline count note; all ticker/event labels HTML-escaped (`injectedImgs=0`, `xssExecuted=false`) |
| Malformed payload / endpoint error | `{ past: null }` threw `TypeError` inside `renderMacroData` (swallowed into `console.warn` by `refreshMacroData`, aborting downstream chart renders); `503` left blank axis | Non-array payloads handled safely (`No scheduled events in this window.`); absent `cal` waits during progressive load; `503` without snapshot shows `Calendar data is temporarily unavailable.` |
| Outliers (`2024-01-10`, `2028-06-15`) | Unbounded or misrepresented | Events outside `±120` days listed cleanly below the axis with full UK date and year preserved |

### Verification Evidence (Local Offline Fixtures Only)

1. `node tests/sw55/test_sw55_calendar_logic.cjs`
   - Result: `ALL 13/13 SW-55 calendar logic checks PASSED.`
   - Covers `YYYY-MM-DD` & ISO datetime parsing, leap-year/impossible-date rejection, local midnight `today`, UK/US DST integer day deltas (`2026-03-28→30`, `2026-10-24→26`), year rollover display, stale bucket reclassification, deduplication, empty/malformed safety, `±120`-day outliers, linear `tickX` ratios (`7.0` and `10.5`), dense lane collision separation, XSS escaping, and `EARNINGS` fallback.
2. Inline script syntax check on `sethimacro.html` (`node --check` on extracted `<script>` block):
   - Result: `Checking 1 inline script block(s)` / `All inline scripts syntax OK`.
3. `python3 tests/sw55/test_sw55_calendar_browser.py --mode verify --json-out tests/sw55/results/verify-browser.json` (Headless Linux Chrome `/usr/bin/google-chrome`, `reduced_motion='reduce'`, all external URLs intercepted locally):
   - Result: `SUMMARY: 32/32 checks PASSED (0 failed)`.
   - Viewports tested: `320×568`, `390×844`, `1440×900`, `1920×911` (all `calSectionOverflowPx: 0`, `pageOverflowPx: 1`, `ctrlOverflow: 0`, `overlaps: 0`, `headingOverlap: false`, `todayOffsetFromCenter: 0`, `Home`/`End`/`t`/`Today` button reachability verified, zero console/page errors).
   - Private screenshots inspected locally outside the repo (not committed): `320×568`, `390×844` dense cluster, `1440×900` sparse, `1440×900` both-edges (before and after ruler tick/button polish), and `1920×911`. Confirmed `8px` top-edge daily ticks, dashed `1 Jan 2027` rollover line, symmetric `← Earlier (2)` / `Today` / `Later (4) →` buttons, grouped `22 DEC` card (`US CPI` + `SYNE Earnings`), and clean edge fades.

### Coordination Notes

- **SW-32** (SethiMacro chart alignment & controls): Coordinate before integration — `SW-55` edits only the Global Macro Calendar `<style>`, `<section>`, and calendar JS helpers in `sethimacro.html` (`#timeline-past` and `#timeline-future` IDs are preserved).
- **SW-38** / **SW-42** / **SW-43** / **SW-53**: Preserve scoped `.macro-calendar*` styling alongside title accents, Dark mode theming, navigation, and macro consistency changes when reconciling. Note that `renderMacroCalendar` currently uses light-mode colours matching `DESIGN.md`; dark-mode tokens can be wired during `SW-43` reconciliation.

### Limitations & Untested Behaviour

- **Offline substitutes for unrelated page chrome**: `cdn.tailwindcss.com` (minimal local CSS stub, including `.h-8`/`.w-auto` for the footer logo), `cdn.plot.ly/plotly-2.24.1.min.js`, `@supabase/supabase-js`, Supabase REST snapshots, and `sethimacro.sethiway.com/api/*` were intercepted locally. While the calendar's own `.macro-calendar*` layout uses real self-contained CSS inside `sethimacro.html`, full-page Tailwind layout (including exact header/footer interaction and webfonts) and real Plotly charts remain **unverified** (`SW-06` / `SW-14`).
- **Untested**: Real Safari/iOS touch momentum, Firefox, `prefers-reduced-motion: no-preference` smooth scroll animation feel, Dark mode contrast (`SW-43` not on this pinned base), authenticated member sessions, live `calendar-timeline` backend schema/payload anomalies, and combined branch integration with `SW-32` / `SW-38` / `SW-42` / `SW-43`.
- **Policy note**: Uses local browser calendar date for `TODAY` and preserves each event's stated calendar date (`YYYY-MM-DD`). Confirm at review if a market-exchange timezone (e.g. `Europe/London` or `America/New_York`) is ever preferred over the viewer's local date for `TODAY`.
- **Preview only**: Not merged into `main` or deployed. No secrets, personal holdings, or live data included.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)

1. Check out `gemini/sw-55-calendar` (base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`).
2. Run:
   - `node tests/sw55/test_sw55_calendar_logic.cjs` (expect `ALL 13/13 SW-55 calendar logic checks PASSED.`)
   - `python3 tests/sw55/test_sw55_calendar_browser.py --mode verify --executable-path /usr/bin/google-chrome` (expect `SUMMARY: 32/32 checks PASSED (0 failed)`)
3. Optional baseline comparison: checkout `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` in a temporary worktree and run `test_sw55_calendar_browser.py --mode baseline` to reproduce the original ratios, edge clipping, timezone shift, `Invalid Date`, and `<img onerror>` injection.

---

## SW-55 · Revision 1 · SUBMITTED · 29 December 2026

- **Task ID**: `SW-55`
- **Status**: **SUBMITTED**
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-55-calendar`
- **Previous branch head**: `5d3761bdfdf259be455f392393411d67220e1569`
- **Compatible target base**: `ec36e8947acbf5186bab68ab3426d8ab33d52ccd` (matches `main` at `39d89914c270d27dd921c62cf3d66fd18edb5876` on `sethimacro.html`)
- **Review request addressed**: Reapplied the Global Macro Calendar changes alone onto `ec36e8947acbf5186bab68ab3426d8ab33d52ccd`'s `sethimacro.html` so `git diff ec36e8947acbf5186bab68ab3426d8ab33d52ccd -- sethimacro.html` patches cleanly onto current `main`. Added dark-theme calendar contrast tokens, card `scroll-margin-inline` and arrow-key scrolling on focused cards, 44 px mobile/coarse touch buttons, `touch-action: pan-x pan-y`, and live midnight rollover handling (`checkCalendarMidnightRollover()` + `visibilitychange`).

### Scope & Paths Changed

- `sethimacro.html` — replaced the old `a3079e0`-derived `sethimacro.html` with `ec36e8947acbf5186bab68ab3426d8ab33d52ccd:sethimacro.html` (preserving `<html data-tool="macro">`, `appearance.js`, `appearance.css`, `home-nav.css`, `home-nav.js`, `footer-year.js`, `visual.css?v=71`, `site-header`, and `id="macro-calendar"`), with only the SW-55 calendar `<style>` (light + dark theme), `<section id="macro-calendar">` markup, `SW55_CALENDAR_START`..`SW55_CALENDAR_END` helpers, `hasCalPayload` guard, and `renderMacroCalendarUnavailable()` fallback applied.
- `tests/sw55/fixtures.json` — added `fixedClockDec27Local` (`2026-12-27T00:05:00`), `sparseDec27`, and `yearEndRolloverSample`.
- `tests/sw55/test_sw55_calendar_logic.cjs` — added checks for `27 Dec` between sparse dates, stale `24 Dec` reclassification on `27 Dec`, `31 Dec 2026` → `1 Jan 2027` midnight rollover, and dark-theme colour tokens.
- `tests/sw55/test_sw55_calendar_browser.py` — updated selector `#macro-calendar`, added isolated fallback stubs for `ec36e894` local scripts/styles when absent on `gemini/sw-55-calendar`, and added browser checks for `27 Dec` between sparse dates, both-edge card tab focus + `ArrowRight`/`ArrowLeft`, mobile touch controls (`has_touch=True`, `>= 44 px` targets, tap + horizontal swipe without clipping), dark theme (`320×568` and `1440×900`), year-end midnight rollover across timezones, and live in-page midnight rollover.
- `tests/sw55/results/verify-browser.json` — updated `45/45` verification report.
- `PROGRESS.md` — this revision record.

### Verification Evidence (Offline Synthetic Fixtures Only)

1. **Patch compatibility on `main` (`ec36e894` / `39d8991`)**:
   - `git diff ec36e8947acbf5186bab68ab3426d8ab33d52ccd -- sethimacro.html | git -C /home/antigravity/ss-sanch/sethiway-main apply --check -` → exited `0` (`PATCH CHECK ON MAIN: OK`).
2. **Offline Node logic checks**:
   - `node tests/sw55/test_sw55_calendar_logic.cjs` → `ALL 15/15 SW-55 calendar logic checks PASSED.`
3. **Inline script syntax check**:
   - Extracted `<script>` block from `sethimacro.html` checked with `node --check` → `All inline scripts syntax OK`.
4. **Offline Playwright Chromium checks on isolated `gemini/sw-55-calendar` checkout**:
   - `python3 tests/sw55/test_sw55_calendar_browser.py --mode verify --executable-path /usr/bin/google-chrome --json-out tests/sw55/results/verify-browser.json` → `SUMMARY: 45/45 checks PASSED (0 failed)`.
   - Verified `27 Dec` between sparse dates (`today='TODAY 27 Dec'`, `maxErrPx=0.00`, `pastRatio=7.0`, `futRatio=10.5`, `1 Jan 2027` rollover label, and `2026-12-24` moved to `#timeline-past` at `-3d`), both edges at `320×568`, `390×844`, `1440×900`, `1920×911` (`calSectionOverflowPx=0`, `ctrlOverflow=0`, `overlaps=0`, `headingOverlap=false`, `todayOffsetFromCenter=0`), keyboard (`Home`, `End`, `t`, card focus + `ArrowRight`, `Today` button), touch (`has_touch=True`, `>= 44×44` buttons, `tap` + horizontal swipe with `calOverflow=0`), dark theme (`320×568`, `1440×900`), year-end midnight rollover (`31 Dec 23:55` and `1 Jan 00:05` across `America/Los_Angeles`, `Europe/London`, `Pacific/Auckland`), and live in-page midnight transition (`2026-12-31` → `2027-01-01`).
5. **Integrated scratch verification against `ec36e894` (with real `visual.css?v=71`, `appearance.css`, `appearance.js`, `home-nav.*`, `footer-year.js`)**:
   - Applied `git diff ec36e894 -- sethimacro.html` cleanly to a disposable detached worktree of `ec36e894` and ran `test_sw55_calendar_logic.cjs` (`15/15 PASSED`) and `test_sw55_calendar_browser.py --mode verify` (`45/45 PASSED`, `calBg='rgb(19, 31, 52)'`, `cardBg='rgb(10, 20, 38)'`, `itemColor='rgb(167, 139, 250)'`, `calOverflow=0`). Disposable worktree removed afterwards.

### Untested Behaviour & Limitations

- External CDN scripts/styles (`cdn.tailwindcss.com`, `cdn.plot.ly/plotly-2.24.1.min.js`, `@supabase/supabase-js`) and Supabase/API endpoints were intercepted locally with synthetic fixtures.
- On the isolated `gemini/sw-55-calendar` checkout, unrelated `ec36e894` root assets (`visual.css`, `appearance.css`, etc.) are not present and are stubbed by the harness; real integration of `visual.css?v=71` and `appearance.css` was verified in the disposable `ec36e894` scratch worktree above.
- Real mobile Safari/iOS, Firefox, authenticated member sessions, and live `calendar-timeline` backend payloads remain untested.
- Combined integration with `SW-32` / `SW-38` / `SW-53` should preserve `#macro-calendar` and `.macro-calendar*` rules.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)

1. Check out `gemini/sw-55-calendar` and verify patch cleanliness against `ec36e8947acbf5186bab68ab3426d8ab33d52ccd`:
   - `git diff ec36e8947acbf5186bab68ab3426d8ab33d52ccd -- sethimacro.html | git apply --check`
2. Run:
   - `node tests/sw55/test_sw55_calendar_logic.cjs` (expect `15/15 PASSED`)
   - `python3 tests/sw55/test_sw55_calendar_browser.py --mode verify --executable-path /usr/bin/google-chrome` (expect `45/45 PASSED`)

