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

# SW-87 · Daily Markets & streak offline regression suite

- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-87-daily-regression`
- **Tested base SHA:** `6c7cd54327636335c9a28eed9c9f987344777cd9`
- **Changed paths:** `tests/sw87/fixtures.js`, `tests/sw87/test_sw87_logic.js`, `tests/sw87/test_sw87_browser.py`, `PROGRESS.md` (no production edits or dated content)

## Tests run and results

All tests ran completely offline with synthetic fixtures and mocked member data:

1. `node tests/sw87/test_sw87_logic.js` — **PASSED** (and recorded 2 edge-case findings below).
   - Verified `markets/edition.js` UK midnight & DST transitions (29 Mar 2026 spring forward, 25 Oct 2026 autumn fall-back, 31 Dec 2026 -> 1 Jan 2027 year-end), `validDay` calendar bounds, BST/GMT cut-off validation, weekend recap enforcement, 15 invalid payload rejections, and all 64 focus/level `build()` combinations.
   - Verified `streaks.js` `calculate()` across multi-day freeze bridging (e.g. 30-day streak earning 4 freezes across milestones 5/20/30, bridging a 2-day gap and pending day), pre-launch (`< 2026-12-29`) gap protection, one XP multiplier per day, earlier and later same-day play aggregation, zero-base-XP multiplier rejection, and tampered/out-of-balance `spent` guards.
2. `python3 tests/sw87/test_sw87_browser.py /usr/bin/google-chrome` — **PASSED** (6/6 groups, zero page errors, zero overflow/clipping, zero contrast failures).
   - **Group 1 (UK midnight, DST & non-UK timezones):** Spring-forward (`2026-03-29T22:59:50Z` -> `2026-03-29T23:00:05Z`, `BST` label), autumn fall-back (`2026-10-25` 25-hour London day -> `2026-10-26`, `GMT` label), year-end (`2026-12-31` -> `2027-01-01`) including mid-round rollover blocking completion of stale rounds, plus `America/New_York` (UTC-5) and `Pacific/Auckland` (UTC+13) local-day streak/XP consistency.
   - **Group 2 (Slow, missing & invalid issues):** `>7.5s` fetch timeout falling back to yesterday's archive practice and recovering on manual retry; slow prior-day response superseded by UK midnight (`generation` guard); missing today + missing yesterday (no practice button) vs valid yesterday (archive practice earns 0 XP and preserves storage); HTTP 503, malformed JSON, HTML 200 error response, oversized (`>110 KB`) response, wrong `day`, future `cutoff` recovering once past cut-off, weekend `mode: "daily"` rejection, `http://` source URL rejection, duplicate prompt rejection, XSS string escaping, and corrupted/tampered/mismatched `localStorage` records.
   - **Group 3 (Duplicate tabs):** Simultaneous Start, Answer, Finish, and `2x` multiplier spend across concurrent tabs via `storage` sync and `navigator.locks`, plus live `.dm-strap` / `.dm-spot` updates on `index.html` and `account.html` without reload.
   - **Group 4 (Return from Home):** Mid-quiz navigation from `sethigames.html#daily` to `account.html` (Home) showing `Resume` and `2 of 5 answered`, Customise card reordering, return via `.dm-strap`, completion -> Home `Recap` -> return via `.dm-strap`, browser Back/Forward (`pageshow`), `#profile-menu` `Learning progress` shortcut (`#scorecard`), `#customise` return, and public Hub `.daily-switch` / `.dm-spot` navigation.
   - **Group 5 (Multiple freezes & one XP multiplier per day):** 30-day streak bridging 2 missed days (`2` freezes remaining, `'A freeze protected your streak yesterday.'` caption, two `❄` days in `#breakdown`), unbridgeable gap resetting streak to `0`, `Play first` disabled state before play, `2x` lock preventing `3x` on the same day (`Active today` / `Tomorrow`), later same-day quick game automatically receiving active `2x` bonus, next-day unlock of `3x` multiplier, and blocked `localStorage` warnings.
   - **Group 6 (Mobile & desktop, both themes):** `320x720`, `390x844`, and `1440x900` in both `light` and `dark` themes across Hub (`.dm-strap`, `.dm-spot`), Home (normal and Customise), Daily Markets (pending, intro, question, interactive theme toggle mid-quiz, report, recap), and `#scorecard` (`Streak` and `XP breakdown` tabs), checking `scrollWidth <= innerWidth + 1`, element bounds, and sampled WCAG contrast ratios.
3. Baseline checks run prior to SW-87 tests on `6c7cd54327636335c9a28eed9c9f987344777cd9`:
   - `node markets/check.js markets/2026-12-29.json` — **PASSED**
   - `node tests/test_daily_edition.js` — **PASSED**
   - `node tests/test_streaks.js` — **PASSED**
   - `python3 tests/test_daily_markets.py /usr/bin/google-chrome` — **PASSED**
   - `python3 tests/test_streak_journey.py /usr/bin/google-chrome` — **PASSED**

## Findings and minimal reproducible cases

1. **SW87-F1 (`markets/edition.js` `validate()`): Impossible calendar date in `cutoff` accepted via `Date.parse` overflow.**
   - *Cause:* `validate()` checks `/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/`, `stamp <= now`, and `[date, offset(date, -1)].includes(day(stamp))`, without checking that `e.cutoff.slice(0, 10)` matches `new Date(stamp).toISOString().slice(0, 10)`.
   - *Minimal reproducible case:* Call `E.validate(edition, '2026-03-02', Date.parse('2026-03-02T15:00:00Z'))` where `edition.day === '2026-03-02'`, `edition.cutoff === '2026-02-30T12:00:00Z'`, and valid source dates `'2026-03-02'`. `Date.parse('2026-02-30T12:00:00Z')` overflows to `2026-03-02T12:00:00.000Z`, so `validate()` returns the edition instead of throwing. (Reproduced in `tests/sw87/test_sw87_logic.js`.)

2. **SW87-F2 (`streaks.js` `calculate()`): Unbridgeable gap consumes freezes and marks days frozen before resetting streak to zero.**
   - *Cause:* `bridge(until)` decrements `freezes` and populates `frozen` in a `while` loop before checking `if (d < until) streak = 0`.
   - *Minimal reproducible case:* Call `calculate(new Map([0..4].map(i => [launch + i, 10])), launch + 7)` (5-day streak earns `1` freeze, followed by `2` missed days `launch+5` and `launch+6`). Result: `streak === 0` (reset), yet `freezes === 0` and `frozen.has(launch + 5) === true`. (Reproduced in `tests/sw87/test_sw87_logic.js`.)

3. **Minor UX note (`markets/daily.js` `draw()`):** When an edition's `cutoff` changes while a player has an *incomplete* attempt (`r.picks.length < 5`), `draw()` still displays `"This edition has changed. Your saved score is safe. A fresh round opens tomorrow."` even though `history()` does not credit incomplete rounds. Completed rounds (`r.picks.length === 5`) do preserve XP and streak safely.

## Untested areas and limitations

- All browser and Home tests used synthetic JSON fixtures and the mocked `tests/home-member.js` member session; live Supabase authentication, `sethiway_is_owner` preview mode, and live weekly league RPCs were not exercised.
- Real network latency/TLS behaviour and physical mobile touch/bfcache behaviour were not tested (browser tests used headless Chromium with Playwright route interception and `page.clock`).

## Preview and verification steps

From a clean checkout of `gemini/sw-87-daily-regression`, run:

```bash
node tests/sw87/test_sw87_logic.js
python3 tests/sw87/test_sw87_browser.py /usr/bin/google-chrome
```
