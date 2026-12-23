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
