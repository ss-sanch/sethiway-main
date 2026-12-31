# SW-92 follow-on · Single-page portfolio scenarios

31 December 2026 · ChatGPT · SUBMITTED for visual review
Branch `chatgpt/connect-macro-scenarios` from `f03a05494abe331612011ecb476a0c95c946d6d6`. Supersedes the first scenario preview. No deployment.

## Review

Choose Portfolio scenarios in SethiMacro or Scenarios on a saved SethiPortfolio. Import a read-only copy of a virtual guest or member portfolio, or use any of the six existing SethiPortfolio models at £10,000. Choose a historical period or a hypothetical shock. Edit assumptions is optional. Use SethiQuant analysis expands an inline weight comparison. The ordinary SethiQuant page and connect-risk.js match main again. No scenario data is sent to that page.

Five historical examples use monthly adjusted SPY changes as a single equity price proxy and inverse USDGBP=X moves for dollar listings from portfolio-history.js. They cover Sep–Oct 2008, June 2016, Jan–Mar and Apr–Aug 2020, and Jan–Sep 2022. Values rounded to 0.1 percentage points. Other local prices and exchange rates are flat by default. These are simplified scenarios, not realised returns for each holding. Listing currency only, no fund look-through. GBP cash fixed. The optional analysis uses SethiQuant’s existing matched GBP return, drawdown and volatility calculations on the original and post-shock weights over the same recent history. This is separate from the event window. No new service, account writes or permissions.

## Files and checks

- sethimacro.html, macro-scenarios.html, macro-scenarios.js, macro-scenarios.css, macro-view.js, macro-model.js. Portfolio entries in sethiportfolio.html, portfolio-studio.js, portfolio-studio.css.
- Seven checks passed with `node --test tests/macro-scenarios/model.cjs`. Checked all eight presets, six models, reciprocal FX, event endpoints, GBP cash, excluded assets and input errors.
- `python tests/macro-scenarios/journey.py` passed with isolated Chromium, local Tailwind and mocked services at 320, 390, 768, 1024 and 1440 CSS pixels. Keyboard, chart, dark and light, saved and model imports, expired links, failed history, delayed workspace responses and guest and two member identities exercised. Original Quant link checked. No saved edits.
- Separate offline file passed sample guest and member journeys, scenario and model switches, inline analysis, member isolation, mobile, dark mode, missing history and reset. No external requests or page errors on tested paths.
- No real accounts, live data refresh, physical devices, other browser engines, deployment or remote simulation tested. Exclude PROGRESS.md and tests from any later approved deployment.

---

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
