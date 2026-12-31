# SW-82 · SethiGames course preview

29 December 2026 · ChatGPT interactive · Owner review pending  
Branch `chatgpt/sw-82-games-paths` from main `ec36e8947acbf5186bab68ab3426d8ab33d52ccd`.

This is a separate owner-requested preview. Keep the public site and existing scheduled builds unchanged. The other foundations proposal on `gemini/sw-58-foundations` shares files with this branch. Review the two proposals together before choosing a release. The daily current markets quiz is a separate backlog item, SW-83.

## What to try

- Take the 12-question placement or skip it. Questions progress from household cash flows to modified duration. Two questions represent each course. The score suggests a course, capped at the first topic with two misses. The first item in the destination pair and a perfect result can move the starting unit forward. Open the results to see the rationale. Placement is a starting suggestion with no XP or credit for lessons.
- Switch courses, start from any node, ask for a hint, leave mid-lesson and return. Each course has three units with a five-question case at the end of each unit. Mistakes stay in review until answered correctly there. Each lesson needs at least three correct answers out of five. Repeat play cannot add a second award for the same activity on the same local day.
- Complete three regular lessons for the 30 XP daily goal. Change the skyline in Rewards and try the personal leaderboard. The reminder prompt is optional and exports a recurring five-minute calendar event. The player must import it and allow calendar alerts. Manage any later changes or cancellations in that calendar.
- Open Quick games for the four original rounds and Market Replay. Old game credits still use `sethiway.learn.v1`. Course state and best results are local to the browser under `sethiway.paths.v1`. The standalone review copy has isolated storage and a fictional member board.

## League and release notes

`games-league.sql` is a proposed, separately reviewable database setup. No persistent database changes were made. Before enabling the hosted member league, review the SQL and install it once in a transaction on the intended SethiWay project, then check two test members on the hosted domain. The preview file uses a local stand-in. On the website the personal board is available if the member service is offline.

The opt-in member league starts counting newly earned activities at enrolment. It uses a generated nickname, never a public account ID or email. The server chooses the UK calendar day, valid activity identifiers, points and ranking. Old weekly credits are discarded at the next qualifying award. Leaving removes participation and credits. A UK week can differ from a device-local week abroad. Local learning progress remains browser-wide. League participation is per member and does not sync the lesson map. Credits rely on client completion events, so this is a casual league, unsuitable for prizes. Missed network submissions do not automatically replay.

## Checks

From the repository root, with Python and Node installed, run the following. Browser tests use Python Playwright, local files and synthetic fixtures.

- `python tests/test_games_content.py` checks every numeric answer against its case inputs, lesson IDs and league coverage.
- `python tests/test_games_paths.py /path/to/chromium` plays all 360 questions across 72 lessons at 320px, checks eight placement outcomes, repeat awards, resume, mistakes, themes, keyboard entry, calendar export and member interactions with a fixture.
- `python tests/test_academy.py /path/to/chromium` checks the original five games, streaks, local midnight, BST, progress links, account shortcuts and unavailable storage.

SQL logic was tested with temporary tables and two synthetic identities in a rolled-back transaction. Checked ranking, duplicate suppression, anonymous execute restrictions and opt-out. No live member or email activity, web push or production deployment was tested.

## Learning material

The fictional cases are original. Concepts were cross-checked against the [Bank of England](https://www.bankofengland.co.uk/explainers/inflation-and-interest-rates), [SEC financial statements guide](https://www.sec.gov/about/reports-publications/beginners-guide-financial-statements), [Investor.gov order guide](https://www.investor.gov/introduction-investing/investing-basics/how-stock-markets-work/types-orders), [FINRA duration guide](https://syndication.finra.org/content/duration-what-interest-rate-hike-could-do-your-bond-portfolio) and [NYU valuation notes](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/lectures/approach.html).

---

# SW-98 · Standalone Admin Data Quality Validator & Demo

- **ID:** SW-98
- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Date:** 31 December 2026
- **Branch:** `gemini/sw-98-admin-quality`
- **Base SHA:** `b0190407e803d69a17f5373f38a83bf690a35342`
- **Changed paths:**
  - `admin-quality/validator.js`
  - `admin-quality/admin-quality.js`
  - `admin-quality/admin-quality.css`
  - `admin-quality/fixtures.js`
  - `admin-quality/index.html`
  - `tests/sw98/test_admin_quality_logic.cjs`
  - `tests/sw98/test_admin_quality_browser.py`
  - `PROGRESS.md`

## Implementation summary

- Built a pure, non-mutating JS validator (`admin-quality/validator.js`) exposed via UMD (`SethiWayAdminQualityValidator` / CommonJS) that inspects admin telemetry payloads without altering source data (`dataMutated: false`).
- Detects all four data-quality defect categories:
  1. **Duplicate daily aggregates:** Normalises calendar dates in `Europe/London` (`toLondonDateKey`) to detect exact and conflicting daily duplicates (including BST/GMT midnight rollover collisions) while keeping separate `metric` series isolated.
  2. **Malformed timestamps:** Rejects impossible calendar dates (such as `2026-02-29` and `2026-04-31`), missing timezone offsets, blank/non-ISO strings and future timestamps beyond clock-skew tolerance while permitting valid leap days (`2024-02-29`).
  3. **Missing counts:** Distinguishes genuine `0` values (preserved and counted under `validZeroCounts`) from `null`, `undefined`, blank strings, `NaN`, non-numeric strings, negative numbers and non-integers.
  4. **Stale snapshots:** Evaluates per-metric capture timestamps against configurable SLA thresholds and flags missing/unverifiable snapshot timestamps separately.
- Generates a structured **per-metric warning** and non-destructive **recovery action** (`recoveryAction` with priority category, button label, operator steps and affected locations) for each metric.
- Built an offline synthetic demo (`admin-quality/index.html`, `admin-quality/admin-quality.js`, `admin-quality/admin-quality.css`, `admin-quality/fixtures.js`) with category filter cards, an accessible table (`<caption>`, `<th scope="col">`, `<th scope="row">`), keyboard-navigable per-metric recovery panels, read-only untouched JSON inspection, a session recovery request log and light/dark themes.

## Reproduction and preview steps

1. Run offline Node syntax and unit checks:
   `node --check admin-quality/validator.js && node --check admin-quality/admin-quality.js && node --check admin-quality/fixtures.js && node --test tests/sw98/test_admin_quality_logic.cjs`
2. Run offline headless Chromium checks:
   `python3 tests/sw98/test_admin_quality_browser.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome`
3. Preview locally over HTTP (e.g. `python3 -m http.server 8000` and open `/admin-quality/index.html`).

## Tests run and results

- `node --check admin-quality/validator.js`, `admin-quality/admin-quality.js`, `admin-quality/fixtures.js` — passed.
- `node --test tests/sw98/test_admin_quality_logic.cjs` — **8/8 passed**: verified deep-frozen payload immutability across all six synthetic fixtures, preservation of genuine zeros (`healthy_with_zeros` and `missing_counts_vs_zero`), mixed-defect reporting across all four categories, BST boundary & conflicting duplicate daily aggregates, impossible calendar dates & missing timezones, per-metric SLA staleness thresholds, and safe handling of non-object payloads.
- `python3 tests/sw98/test_admin_quality_browser.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome` — **passed**: offline Playwright route interception (0 external requests, 0 console/page errors), accessible table markup, keyboard category filtering and `Show all metrics`, keyboard-triggered per-metric recovery panel with untouched raw JSON disclosure and non-destructive recovery request logging, focus restoration on close, byte-for-byte payload non-mutation in browser memory, all six synthetic fixtures, and responsive layout checks at `320`, `390` and `1440` CSS pixels in both light and dark themes with zero horizontal overflow or clipping.

## Untested areas and limitations

- Standalone `admin-quality/` module and synthetic offline demo only; not integrated into `admin.html` or connected to live Supabase/telemetry endpoints (per SW-98 scope).
- No live owner/member authentication, production data or physical mobile device checks were performed.
