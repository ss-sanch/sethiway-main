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

# SW-94 · Admin Activity 7-Day Window Comparison

- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-94-admin-activity`
- **Base SHA:** `b0190407e803d69a17f5373f38a83bf690a35342`
- **Changed paths:**
  - `admin-activity/admin-activity.js`
  - `admin-activity/admin-activity.css`
  - `admin-activity/fixtures.js`
  - `admin-activity/index.html`
  - `tests/sw94/test_admin_activity_logic.cjs`
  - `tests/sw94/test_admin_activity_browser.py`
  - `PROGRESS.md`

## Implementation summary

- Built a standalone vanilla JS module (`admin-activity/admin-activity.js`) and scoped stylesheet (`admin-activity/admin-activity.css`) exposing `compareActivityWindows`, `renderActivityComparison`, `createAdminActivityPanel`, `getDateKeyInTimeZone`, and `addCalendarDays` via UMD (`SethiWayAdminActivity` global / CommonJS export).
- Compares the two latest complete seven-day windows (`current` and `previous`) up to the last complete calendar day in the selected IANA time zone (`Europe/London` default), excluding in-progress today records and partial-flagged rows from complete-window totals.
- Handles missing dates without fabricating zeroes, marks partial windows and observed-day averages, prevents division-by-zero on zero baselines (`percentChange: null`, `zero_baseline` status), handles `insufficient_data` when an entire window has zero observed days, shifts timestamped records accurately across time zones and UK BST transitions, and rejects malformed dates and negative counts.
- Added an offline demo (`admin-activity/index.html`) and synthetic aggregate fixtures (`admin-activity/fixtures.js`) with a compact accessible comparison table (`<caption>`, `<th scope="col">`, `<th scope="row">`, keyboard-focusable scroll region), collapsible 14-day breakdown table, time-zone selector, scenario switcher, and light/dark theme toggle.

## Reproduction and preview steps

1. Run offline logic tests:
   `node --test tests/sw94/test_admin_activity_logic.cjs`
2. Run offline headless Chromium checks (serves `admin-activity/` locally via Playwright route interception, blocking external requests):
   `python3 tests/sw94/test_admin_activity_browser.py /usr/bin/google-chrome`
3. Inspect the standalone demo locally over HTTP (e.g. `python3 -m http.server 8000` and open `/admin-activity/index.html`).

## Tests run and results

- `node --check admin-activity/admin-activity.js` — passed.
- `node --check admin-activity/fixtures.js` — passed.
- `node --test tests/sw94/test_admin_activity_logic.cjs` — **8/8 passed**: complete windows and today exclusion, negative trends, missing dates and explicit partial days, zero baselines, empty previous window (`insufficient_data`), `Europe/London` / `Asia/Tokyo` / `America/New_York` timestamp bucketing, UK BST spring-forward/autumn-back and year rollover, and malformed/negative input rejection.
- `python3 tests/sw94/test_admin_activity_browser.py /usr/bin/google-chrome` — **passed**: offline route isolation (0 external requests, 0 console/page errors), accessible table markup and labels, all 5 synthetic scenarios, time-zone switching, keyboard Enter activation for theme toggle and daily breakdown, and responsive layout checks at 320, 390, and 1440 px in both light and dark themes with zero horizontal document overflow.

## Untested areas and limitations

- Standalone module and demo only; not wired into `admin.html` or live backend telemetry endpoints (as required by SW-94 scope).
- No live member/owner authentication, Supabase RPC calls, or physical mobile device testing performed; all figures are synthetic local fixtures.
