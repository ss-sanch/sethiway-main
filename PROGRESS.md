# SW-92 follow-on · Connect SethiMacro scenarios

31 December 2026 · ChatGPT · SUBMITTED for visual review
Branch `chatgpt/connect-macro-scenarios` from `f03a05494abe331612011ecb476a0c95c946d6d6` on main including the released SW-92 journey. No deployment. Older unrelated handover below is retained.

## Review

Open Portfolio scenarios on SethiMacro, or choose Scenarios on a saved SethiPortfolio. Choose a virtual mix, select Stronger pound, Higher rates or Equity sell-off, and edit FX and category moves. Expand sector or holding rows to inspect GBP changes. Open in SethiQuant, check the assumptions and select Edit in SethiMacro to return. The offline review file uses isolated example portfolios. On the branch use an isolated local copy with synthetic storage only.

The starting amount and weights are saved inputs, with no live valuation date. Apply local price changes first and translate by dividing by the change factor in foreign currency per pound. FX attribution includes the interaction. Cash stays fixed in GBP. No fund look-through, rebalancing, carry or causal rate model. The rates template uses editable example prices. Historical risk is separate and dated where available. The existing simulation setup excludes cash and retains original invested weights. The scenario does not write to either portfolio store.

The existing ten-minute tab reference binds account, portfolio index and allocation version. Assumptions stay in the tab and are revalidated against the authorised portfolio. URLs carry the opaque reference and mode only. No new service, permission or owner route.

## Paths

- SethiMacro entry in sethimacro.html. New macro-scenarios.html, macro-scenarios.css and macro-scenarios.js.
- Shared calculations in macro-model.js and display in macro-view.js.
- SethiPortfolio entry in sethiportfolio.html, portfolio-studio.js and portfolio-studio.css. SethiQuant integration in sethiquant.html and connect-risk.js.
- New tests in tests/macro-scenarios. Omit tests and PROGRESS.md from any separately approved production patch.

## Evidence

- `node --test tests/macro-scenarios/model.cjs` passed six checks including every supported holding and model, USD and EUR, UK pence, offsetting shocks, limits, cash and invalid data.
- `python tests/macro-scenarios/journey.py` passed in isolated Chromium with local Tailwind, synthetic storage and intercepted services. Tested keyboard editing, mobile summary, all three presets, input errors, cash, denied storage, missing and dated history, expired and changed links, late account response, guest and two member identities. A £20,000 test mix returned £17,660.29 with GBP/USD +10%, GBP/EUR −5% and technology −12.5%. Quant and the return journey matched. Saved allocation unchanged.
- Checked viewport and scenario panel overflow at 320, 390, 768, 1024 and 1440 CSS pixels. Light and dark exercised. The phone controls show the result while scrolling. SethiPortfolio groups its four actions into two rows on narrow screens.
- Existing SW-92 model and browser checks from `64c07ddf239228b52f76c768c5306dd4ff6c55d5` passed against the changed pages in a local fixture harness.
- Separate standalone file passed offline Chromium navigation, edited assumptions, Quant return, guest and member examples, mobile mode, theme and reset. Zero external network requests or page errors in the tested flows. The example with EUR illustrates unavailable history.
- No physical devices, other browser engines, production accounts, remote simulation, external data refresh or deployment tested.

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
