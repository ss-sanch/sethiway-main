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

## SethiStock 2.1 · 1 January 2027 · SUBMITTED

ChatGPT interactive, feature/sethistock-research-20270101, parent 92eebe31b48df4c73a650c1d6d2ef3f624b33ed1.
The preview restores the Overview grid, adds historical ranges, displays the valuation models inline and compares peers. This revision fixes the split chart and peer bars on phones. The peer history panel shows a shared reporting year or common price window. The export label clarifies that CSV values use raw units.

Changed stock-studio.css, stock-studio.js, sethistock.html, tests/test_stock_studio.py and the preview notes. Run the commands in STOCK-STUDIO.md. Both Node checks and both browser suites passed, including full-width chart and peer checks at 320, 390 and 650 px. The standalone sample passed all six pages at 320, 390, 1024 and 1440 px in Chromium with no external requests or page errors. Compared the price summary against the plotted series. Four backend tests passed with a stubbed provider.

Open the standalone example, switch between Microsoft and Apple, select Financials then Competitors and compare the price history. Visual approval, live provider responses, deployment order, browser compatibility and member flows remain outstanding. No release.

### SethiStock 2.1 palette · 1 January 2027 · SUBMITTED

ChatGPT interactive on feature/sethistock-research-20270101, parent 7a275c4c5b06bf58a31f2dad6fc723c93c6c751a. Updated stock-studio.css, sethistock.html, tests/test_stock_studio.py, tests/check_stock.py and STOCK-STUDIO.md. No shared styles, financial assumptions or live data logic changed.

Use the appearance menu to compare Financials in Light and Dark. The wordmark and selected bar retain green. Page backgrounds, cards, controls and navigation use the shared colours. Run python tests/check_stock.py /path/to/chromium for a short pass summary or a failure log. All four checks passed. Replaying the previous stylesheet failed the new colour check as intended.

In the standalone demo all six tabs passed at 320, 390, 1024 and 1440 px. The mobile price plot filled its 326 × 225 px container on a 390 px screen after switching tickers. The demo uses illustrative figures. Staging, live data, real member journeys and visual approval remain pending.
