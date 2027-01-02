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

# SW-101 · Admin cohort retention standalone demo

- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Branch:** `gemini/sw-101-admin-retention`
- **Tested base SHA:** `b0190407e803d69a17f5373f38a83bf690a35342` (revision on `f34a807b228daf9b197a0efa982bebca31272d1b`)
- **Changed paths:**
  - `admin-retention/index.html`
  - `admin-retention/retention.js`
  - `admin-retention/fixtures.js`
  - `admin-retention/retention.css`
  - `admin-retention/app.js`
  - `tests/sw101/test_retention_logic.cjs`
  - `tests/sw101/test_retention_browser.py`
  - `PROGRESS.md`

## What was built

- Standalone, offline cohort retention module (`admin-retention/retention.js`) and synthetic aggregate fixtures (`admin-retention/fixtures.js`) calculating week-one (days 7–13, matures day 14) and week-four (days 28–34, matures day 35) return rates in `Europe/London` calendar time.
- Explicit markings and suppression/exclusion guardrails for:
  - **Immature** cohorts (not yet started or in progress; suppressed from final percentage and summary averages).
  - **Tiny samples** (`0 < cohortSize < 10`; flagged clearly with optional summary exclusion toggle).
  - **Missing data** and **zero baselines** (missing cohort sizes, missing return counts, and `cohortSize === 0` handled without `NaN` or division by zero).
  - **Invalid / duplicate rows & impossible timestamps** (counts exceeding cohort size, negative values, invalid calendar dates such as `2026-02-30` or `2027-02-30T12:00:00Z` validated strictly before `Date` construction, and duplicate cohort rows). Invalid reference dates/timestamps suppress all window and summary rates with an explicit warning rather than normalising to March or throwing.
- Standalone accessible UI (`admin-retention/index.html`, `admin-retention/retention.css`, `admin-retention/app.js`) with light/dark theme toggle, scenario selector, cohort filter (`All cohorts`, `Mature only`, `Flagged`), keyboard controls, `aria-live` status updates, and zero user tracking (no cookies, `localStorage`, `sessionStorage`, or network calls).

## Revision notes (REVIEW.md 1 January 2027)

- Added `parseIsoTimestamp` in `admin-retention/retention.js` and updated `toLondonCivilDate` so impossible calendar dates and invalid time/offset components inside ISO timestamps (e.g. `2027-02-30T12:00:00Z`, `2026-02-29T12:00:00Z`, `2027-04-31T00:00:00Z`, `2027-02-15T25:00:00Z`) as well as non-ISO strings and `null`/empty inputs are rejected (`null`) before `new Date()` conversion.
- Updated `evaluateWindow` and `analyseRetentionCohorts` so invalid `asOfDate` values suppress all cohort and summary rates (`rate: null`, `formattedRate: '—'`, `status: 'invalid'`) and emit an explicit warning instead of overflowing or throwing.

## Tests run

1. `node --test tests/sw101/test_retention_logic.cjs` — **7/7 passed**
   - Europe/London civil date parsing, leap-year validation, and midnight/BST rollover (`2026-12-31T23:30:00-01:00` → `2027-01-01`, `2026-07-01T23:30:00Z` → `2026-07-02`).
   - Exact maturity boundary checks at day 6, day 13, day 14 (Week 1 matures), day 34, and day 35 (Week 4 matures).
   - Tiny sample flagging (`n = 9` vs `n = 10`), summary exclusion toggle (`45.4%` vs `40.9%`), and tiny-only summary marking.
   - Missing baseline/window data, zero baseline, impossible counts (`> cohortSize`), negative counts, invalid dates, duplicate cohorts, and empty datasets.
   - Deterministic evaluation across all four synthetic scenarios in `admin-retention/fixtures.js` with `Object.freeze` non-mutation verification.
   - Impossible reporting timestamp rejection and rate suppression: for 80 starting `2027-02-15` with 20 returns, `2027-02-30T12:00:00Z` returns `null` from `toLondonCivilDate` and suppresses Week 1/Week 4 and summary rates (`null` / `'—'`); `2027-02-28T23:59:59Z` remains immature (`null` / `'—'`); `2027-03-01T12:00:00Z` matures to `25.0%`; valid leap day (`2028-02-29T12:00:00Z`, `2028-02-29T23:30:00-01:00` → `2028-03-01`, and `2028-02-29` cohort maturing on `2028-03-14`) and London offset rollover still pass.
   - Independent `2026-12-21` cohort checks: immature on `2027-01-03`, `25.0%` Week 1 on `2027-01-04`, and `10.0%` Week 4 on `2027-01-25`.
2. `python3 tests/sw101/test_retention_browser.py /usr/bin/google-chrome` — **Passed**
   - Offline Playwright Chromium run blocking all external requests (`0` external requests, `0` console errors, `0` page errors).
   - Confirmed `localStorage.length === 0`, `sessionStorage.length === 0`, and `document.cookie === ''` before and after interaction.
   - Verified `standard` scenario (`41.7%` Week 1, `23.2%` Week 4, 9 cohorts), keyboard toggle of tiny-sample exclusion (`41.6%` / `23.3%`), keyboard filtering (`Flagged`, `Mature only`, `All cohorts`), `edgeCases`, `allImmature`, `empty`, and `<details>` methodology toggle.
   - Verified in-browser `SethiAdminRetention` rejection of `2027-02-30T12:00:00Z`, rate suppression, `2027-02-28` immature vs `2027-03-01` (`25.0%`), valid leap day (`2028-02-29`), and London offset rollover (`2026-12-31T23:30:00-01:00` → `2027-01-01`).
   - Verified light (`rgb(245, 248, 251)`) and dark (`rgb(9, 19, 34)`) themes at `320`, `390`, and `1440` CSS pixels with zero horizontal document overflow and no clipped headings, buttons, KPI cards, or notices.

## Preview and reproduction steps

1. Serve the repository root locally (for example `python3 -m http.server 8000`) and open `http://127.0.0.1:8000/admin-retention/`.
2. Run offline logic tests: `node --test tests/sw101/test_retention_logic.cjs`.
3. Run offline browser tests: `python3 tests/sw101/test_retention_browser.py /usr/bin/google-chrome`.

## Untested behaviour and limitations

- Standalone prototype using synthetic local aggregate fixtures only; not integrated into `admin.html` or live Supabase aggregate RPCs.
- No real member accounts, owner sessions, or screen-reader assistive technology runs were tested.
