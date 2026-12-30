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

## SW-85 · Personal portfolio workspace · SUBMITTED for visual review

30 December 2026 · ChatGPT · chatgpt/sw-85-portfolio-drivers  
Base 6c7cd54327636335c9a28eed9c9f987344777cd9. No public release.

Open sethiportfolio.html on the preview branch. The original single public portfolio and its four top-level links now sit behind the founder tab. Existing analysis hashes forward to portfolio-journal.html, which retains the full public page with a return link. Default view now shows an editable virtual allocation, benchmark, attribution, cash-funded scenarios and grouped weights. Use New portfolio or Explore, customise a template, save and reload, then compare a saved mix and inspect Sectors. Home in account.html can open a read-only copy of a paper book when signed in. No account changes or migrations.

Files include sethiportfolio.html, portfolio-journal.html, account.html, portfolio-series.js, portfolio-studio.js, portfolio-studio.css and tests/sw85. Standalone HTML packaged separately with the shared header, theme, data reader and brand assets, without membership code. Local storage only, scoped by current member or browser profile. Guest copies can be seen by anyone sharing the same browser profile. No syncing or public rankings. No separate agent files touched.

- Passed node tests/sw85/numbers.cjs including allocation totals, fixed cash, currency interaction, drawdown, missing dates, sector compounding and no simulated founder record.
- Passed CHROMIUM=/path/to/chromium python tests/sw85/journey.py on the branch files and against the standalone preview path. Chromium checks covered create, edit, reload, delete, cash-only, invalid weights, escaping, corrupt storage, activation by keyboard, scenario copying, templates, sector sorting, monthly and daily comparisons, missing and stale history, theme switching and journal links. Five views at 320, 390, 768, 1024 and 1440 CSS pixels with no horizontal document or tab overflow. The wide tables scroll internally. Branch checks also included mocked Home import, member isolation and a legacy journal redirect. Inspected phone and desktop renders.
- Synthetic fixtures only. Market history is opt-in using Home closes and SethiStock monthly bars. No live service, account, deployment, dividend adjustment or end-to-end public journal checks. Verify currency, adjustment basis, ETF coverage, cross-origin access, timeline consistency and Home sessions before release. Missing coverage is never silently replaced with fictional prices. Recheck changes to the original journal or account page since the pinned base before integrating.
- Returns illustrate a fixed starting mix, no external flows, interest, taxes or transaction costs. Not transaction tracking. Sanchit's actual series may include trades and different fee or dividend treatment. The founder comparison uses the common daily period up to one year. Other portfolios can compare monthly for 5 or 10 years, subject to available data. Sector proxy results need December pairs. Demo prices are fictional, including during periods before a security existed.
