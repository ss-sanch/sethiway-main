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

# SW-97 · Admin Search Aggregate Breakdown

- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-97-admin-search`
- **Base SHA:** `b0190407e803d69a17f5373f38a83bf690a35342`
- **Changed paths:**
  - `admin-search/admin-search.js`
  - `admin-search/admin-search.css`
  - `admin-search/fixtures.js`
  - `admin-search/index.html`
  - `tests/sw97/test_admin_search_logic.cjs`
  - `tests/sw97/test_admin_search_browser.py`
  - `PROGRESS.md`

## Implementation summary

- Built a standalone vanilla JS module (`admin-search/admin-search.js`) and scoped light/dark stylesheet (`admin-search/admin-search.css`) exposing `buildSearchBreakdown`, `sortDisplayRows`, `createAdminSearchPanel`, `formatInteger`, and `formatPercent` via UMD (`SethiWayAdminSearch` global / CommonJS export).
- Processes existing aggregate `top_tickers` counts only, explicitly rejecting raw `recent_logs` / `user_history` payloads and stripping any per-user fields so no individual user histories are read or displayed.
- Applies standard competition ranking (`1, 1, 3…`) with deterministic alphabetical tie-breaking, lists all tied #1 leaders instead of only index `0`, and warns when a tie crosses the Top 3 boundary.
- Keeps missing/invalid counts (`null`, `undefined`, `""`, negative, non-integer) separate from valid `0` counts without substituting zero, excludes missing-count entries from rank and share denominators, and marks case-insensitive duplicate merges with missing rows as `partial`.
- Flags small samples below a configurable threshold (default `30` searches), `zero_searches`, `missing_only`, and `empty` states with non-colour-only notices.
- Includes a synthetic fixture suite (`admin-search/fixtures.js`) and an offline demo (`admin-search/index.html`) featuring an accessible sortable table (`<caption>`, `<th scope="col" aria-sort="...">`, `<th scope="row">`, keyboard-focusable scroll region, `role="status"` announcements), ticker filter with Clear action, Top-N selector, missing-count visibility toggle, and light/dark theme switcher.

## Reproduction and preview steps

1. Run offline Node syntax and unit tests:
   `node --check admin-search/admin-search.js && node --check admin-search/fixtures.js && node --test tests/sw97/test_admin_search_logic.cjs`
2. Run offline headless Chromium checks (serves `admin-search/` via Playwright route interception and aborts external requests):
   `python3 tests/sw97/test_admin_search_browser.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome`
3. Preview the standalone demo locally over HTTP (e.g. `python3 -m http.server 8000` and open `/admin-search/index.html`).

## Tests run and results

- `node --check admin-search/admin-search.js` — passed.
- `node --check admin-search/fixtures.js` — passed.
- `node --test tests/sw97/test_admin_search_logic.cjs` — **7/7 passed**: competition ranking and tied leaders, missing/invalid counts kept distinct from zero, partial duplicate merges, small-sample thresholds, missing-only/zero-searches/empty states, rejection/stripping of individual user history fields, and Top-3 boundary tie plus display sorting.
- `python3 tests/sw97/test_admin_search_browser.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome` — **passed**: offline route isolation (0 external requests, 0 page/console errors), accessible table markup and `aria-sort` updates via keyboard `Enter`, ticker filter and `Clear` button at `320 px`, Top-N limit, missing-count toggle, all 6 synthetic fixtures, and responsive layout checks at `320`, `390`, and `1440` CSS pixels in both light and dark themes with zero horizontal document overflow or clipping.

## Untested areas and limitations

- Standalone `admin-search/` module and demo only; not wired into `admin.html` or live backend telemetry endpoints (as required by SW-97 scope).
- No live owner/member authentication, Supabase RPC calls, production telemetry payloads, or physical mobile device testing performed; all figures come from synthetic local fixtures.
