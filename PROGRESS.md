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

# SW-83 · Daily Markets · SUBMITTED

29 December 2026 · ChatGPT interactive, started early at the owner's request. Owner preview only. Based on main `39d89914c270d27dd921c62cf3d66fd18edb5876`. Branch `chatgpt/sw-83-daily-markets`. The SW-82 record above is historical.

- One London-dated challenge at `sethigames.html#daily`, a compact `index.html` entry and a customisable `account.html` card. Existing layouts migrate in `workspace-preview.js`. `academy.js` counts one 10 XP personal award per finished edition. No authenticated league writes for the quiz. Cross-entry progress is per browser.
- `markets/` contains the dated opening edition, browser and validation code, styling and editorial instructions. The first cut-off was 19:50 GMT on 29 December. The New York close questions are explicitly for 28 December. Daily editions are separate, immutable files. Preview automation is restricted by instruction to new dated files on this branch.
- Verified with Node 24 using `markets/check.js` and `tests/test_daily_edition.js`. All 64 selections, 17 answer calculations, invalid data, BST, year-end and weekend rules passed. Chromium with synthetic members passed `tests/test_daily_markets.py`, including 320/390/768/1440 px, light and dark themes, keyboard, saved mix, dashboard hide/restore, two tabs, review, extra practice, blocked storage and missing/valid next-day files. `tests/test_academy.py`, `tests/test_games_paths.py` and `tests/test_games_content.py` passed with 72 lessons, 360 prompts, five games, Market Replay, existing awards, placement and league fixtures.
- Review by opening `SethiDaily-Preview.html` in a browser. Use its menu to test Homepage and Home. The preview includes a demo account and sample portfolio figures. Only the quiz uses sourced news. The standalone preview was tested from disk, including a mocked next-day HTTP response. No production deployment, real members, future editorial runs, other browser engines or live production feeds tested. A pending edition offers dated practice and no XP.

