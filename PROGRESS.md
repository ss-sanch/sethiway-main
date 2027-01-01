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

## SW-99 · Admin Funnel Prototype (Activation Analysis)

- **ID**: SW-99
- **Status**: SUBMITTED
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-99-admin-funnel`
- **Base SHA**: `b0190407e803d69a17f5373f38a83bf690a35342`
- **Paths changed**:
  - `admin-funnel/index.html`
  - `admin-funnel/funnel.css`
  - `admin-funnel/funnel-model.js`
  - `admin-funnel/funnel.js`
  - `tests/sw99/test_sw99_funnel.js`
  - `tests/sw99/test_sw99_browser.py`
  - `PROGRESS.md`

### Summary of implementation

- Built a standalone, zero-dependency `admin-funnel/` prototype modelling the four activation funnel stages (`Visits`, `Tool opens`, `First watchlist save`, `Return visits`) using local synthetic aggregate fixtures only.
- Explicitly distinguishes **Same-cohort conversion** (`same_cohort`) from **Unrelated event counts** (`unrelated_events`) and requires an explicit `countingBasis: 'same_cohort'` value before computing conversion percentages or rendering cohort bars. Missing, `null`, empty or unknown `countingBasis` values and `unrelated_events` all suppress conversion percentages and cohort bars while preserving raw aggregate counts.
- Automatically disables **impossible ratios** (`> 100%` where a stage exceeds the previous stage or baseline, zero denominators, and missing/negative/decimal/non-finite aggregate counts), displaying plain UK English explanations instead of `NaN%`, `Infinity%` or fabricated zeroes.
- Includes light, dark and system-match appearance switching, accessible table markup, keyboard-reachable controls and zero telemetry collection (no `fetch`, `XMLHttpRequest`, `sendBeacon`, storage writes or external asset requests).

### Revision applied (1 January 2027)

- Replaced the fallback-to-`same_cohort` basis check in [`resolveCountingBasis`](admin-funnel/funnel-model.js) so only explicit `countingBasis === 'same_cohort'` enables conversion ratios and cohort bars.
- Suppressed `barWidthPct` (`0`), `showCohortBar` (`false`) and DOM `.bar-track` cohort bars whenever `!isSameCohort` (covering `missing`, `null`, unknown strings and `unrelated_events`) or when a stage's cumulative ratio is disabled, while preserving raw counts in KPI cards, stage progression rows and the breakdown table.
- Added `.status-banner--unverified` styling in `admin-funnel/funnel.css` and explicit `unverified` basis banner/summary notes in `admin-funnel/funnel.js`.

### Tests run and results

- `node tests/sw99/test_sw99_funnel.js` — **Passed (11 test groups)**: verified same-cohort conversion maths, explicit `same_cohort` requirement with `80 / 40 / 20 / 10` (missing, `undefined`, `null`, empty string, unknown string, wrong case and `unrelated_events` all suppress all 8 conversion ratios and all cohort bars while preserving raw counts `80 / 40 / 20 / 10`; explicit `same_cohort` retains `12.5%` cumulative and `50.0%` per transition), impossible-ratio disabling (`> 100%`), partial late-stage breaches, zero-denominator handling (`85 -> 0 -> 0 -> 0` and `0 -> 5`), missing/negative/decimal/non-numeric rejection, small-sample caution (`n < 30`) and input non-mutation.
- `python3 tests/sw99/test_sw99_browser.py /usr/bin/google-chrome` — **Passed**: verified offline page load with strict route interception (0 external network requests, 0 console/page errors), preset switching, interactive custom inputs, impossible-ratio disabling, `80 / 40 / 20 / 10` DOM verification across missing, `null`, unknown and `unrelated_events` (0 `.bar-track` cohort bars, no `%` percentages, raw counts preserved) versus explicit `same_cohort` (`50.0%` per transition, `12.5%` cumulative, `100% / 50% / 25% / 12.5%` bars), keyboard activation (`Space` on basis toggle, `Enter` on methodology `<details>`), `Reset to fixture`, light/dark/match theme switching and zero horizontal overflow or header clipping across `320 px`, `390 px` and `1440 px`.

### Untested areas and limitations

- Uses synthetic local aggregate fixtures only; not integrated into `admin.html` and not connected to live Supabase RPCs or `/api/admin/telemetry`.
- Screen-reader speech output and physical mobile devices were not tested directly; verified via DOM semantics (`aria-pressed`, `role="status"`, `aria-live="polite"`, table captions/scopes) and Chromium mobile viewports (`320 px`, `390 px`).

### Preview steps

1. Check out `gemini/sw-99-admin-funnel` in an isolated workspace.
2. Run `node tests/sw99/test_sw99_funnel.js` and `python3 tests/sw99/test_sw99_browser.py /usr/bin/google-chrome` from the repository root.
3. Open `admin-funnel/index.html` locally (or serve the repository root over HTTP) and switch between **Matched cohort**, **Unrelated event counts**, **Corrupted cohort · Impossible ratios** and **Zero & missing counts**, plus custom edits and Light/Dark/Match themes.

