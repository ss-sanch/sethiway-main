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



## SW-92 · Connect SethiWay

Owner authorised private preview from b0190407e803d69a17f5373f38a83bf690a35342. No public deployment. READY FOR OWNER VISUAL REVIEW · 30 December 2026. Work complete on chatgpt/sw-92-connect. Do not restart, merge or deploy. Implementation checkpoint 96943c3c793c6e984e7d5a77c246123239469408.

- Open the private standalone SethiWay-Connect-Preview.html shared in chat. Start on the allocation page or select Microsoft or Apple → Add to Portfolio. Try guest and demo member modes, change funding, save, then choose Analyse in SethiQuant. Reset clears the demo. It uses synthetic stock examples and accounts, dated closing prices and temporary storage. Live simulation and external requests are disabled in the file.
- On this branch, open SethiStock with a supported ticker. The user selects or creates a virtual portfolio, checks the mix, sector weight and effective holdings, then saves explicitly. GBP history uses shared dates and currency conversions. Missing or older data is labelled. The existing account workspace and guest shelf remain separate. Owner controls and backend permissions are unchanged.
- Quant re-reads the saved version in the same account and tab using a ten-minute reference. No holdings appear in the URL. Historical risk and price shocks include cash. The existing Market Risk Lab is pre-filled with invested capital only, subject to its 2–50 holding limit. No simulation runs automatically.
- Passed node tests/sw92/model.cjs, Python Playwright tests/sw92/journey.py with intercepted requests and synthetic users, and the previous SW-85 journey. Checked saved, missing and non-matching prices, failed writes, changed links and accounts, cancellation, short-lived references and keyboard interaction. Verified the offline file end to end for Apple and Microsoft, guest and demo member, light and dark, and widths 320–1440px. £830 from £1,500 cash left £670 and £9,330 exposed in a £10,000 test book.
- No production credentials, accounts, cross-device writes, live quotes or remote risk calculations were tested. The existing SethiPortfolio supported asset list applies. SethiMacro scenarios are a follow-on phase. Await owner feedback.
