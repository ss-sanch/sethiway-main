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

# SW-90 · SethiPortfolio saved history and sector reliability tests

- **Status**: SUBMITTED
- **ID**: SW-90
- **Owner**: Gemini via Antigravity
- **Branch**: `gemini/sw-90-history-tests`
- **Tested base SHA**: `b0190407e803d69a17f5373f38a83bf690a35342`
- **Changed paths**: `tests/sw90/test_history_reliability.py`, `PROGRESS.md` (no production, UI, or management edits)

## Checks run

All browser checks ran offline against local repository files served at `https://offline.test/sethiportfolio.html` in headless Chromium (`Europe/London` timezone, `reduced_motion='reduce'`, `sethiway-members.js` stubbed empty, all external requests intercepted or aborted) with Playwright's fixed clock.

1. `CHROMIUM=/usr/bin/google-chrome python3 tests/sw90/test_history_reliability.py` — **PASSED** (with 2 reproduced findings reported below) across:
   - Mobile `390×844` (light and dark themes), narrow mobile `320×720` (light), and desktop `1440×940` (light and dark themes), verifying `scrollWidth <= innerWidth` and zero `pageerror`s.
   - **Growth example (`#mine`, clock `2026-12-30T16:00:00Z`)**: with market requests held, `#source` shows `Updating prices…` while `PortfolioHistory` renders `30 Dec 2025 – 24 Dec 2026` (`1Y`, stale warning shown because `VWRP.L` ends `24 Dec 2026`, 3 missed weekdays), `30 Nov 2021 – 30 Nov 2026` (`5Y`), and `31 Jul 2019 – 30 Nov 2026` (`10Y`, limited-history note). When held requests fail (`503`), `#source` transitions to `Saved history` and retains the dated chart and 7 holdings.
   - **All six model portfolios**: tested both `Compare with mine` (`#compare`, `30 Dec 2025 – 24 Dec 2026`) and `Use portfolio` (`#mine`, `30 Dec 2025 – 28 Dec 2026` for `Global core`, `The big seven`, `Dividend mix`, `AI infrastructure`, `Four seasons`, and `30 Dec 2025 – 24 Dec 2026` with stale warning for `Across the Atlantic`). All 6 transition cleanly from `Updating prices…` (held) to `Saved history` (failed).
   - **All 11 sectors without network requests (clocks `2026-12-30T16:00:00Z` and `2026-12-31T23:55:00Z`)**: `#sectors` across `5Y` (`2021–2025`), `10Y` (`2016–2025`), and `20Y` (`2006–2025`), plus year sorting (`rank:0`) and sector dialog (`sector:XLK`), rendered all 11 sectors with **0** API requests and no stale warning.
   - **Year rollover (`2026-12-31T23:55:00Z` → `2027-01-01T00:05:00Z` → `2027-01-05T12:00:00Z`)**:
     - `#sectors` on `2027-01-01` shows `2016–2025` with `Latest shared date may be stale.` and `#source = 'Updating history…'` while issuing 12 requests; transitions to `Saved history` on `503` failure, and updates to `2017–2026` (`Market history`, no warning) when synthetic `2026-12-01` data arrives.
     - Partial/future bar exclusion: on `2026-12-30`, synthetic `2026-12-30`/`2026-12-31` daily bars and `2026-12-01` (`2026-12-31`) monthly bars are excluded; on `2027-01-01`, `2026-12-31` monthly bars become accepted and `sessionStorage` entries keyed with `today = '2026-12-30'` are invalidated so stale-day caches do not pose as fresh.
     - On `2027-01-05`, `Global core` (`28 Dec 2026`) and `Growth 5Y` (`30 Nov 2026`) both show `Latest shared date may be stale.` under `Saved history`.
   - **Stale and older market responses**: on `Global core` (`28 Dec 2026`), an older market response (`18 Dec 2026`) is rejected, keeping `28 Dec 2026` and `Saved history`; an uncached custom portfolio (`ORCL`) receiving `15 Dec 2026` shows `15 Dec 2026` with `Latest shared date may be stale.`.
   - **Delayed responses after switching views**: releasing delayed `503` and `200 OK` (distinct/stale dates) responses after switching `#mine` → `#sectors`, `#mine (1Y)` → `#mine (5Y)`, `#mine (5Y)` → `#explore`, `#compare (QQQ)` → `#sectors`, and `#sectors (2027)` → `#sanchit` never overwrote the active view, `aria-busy`, or `#source` label.
2. `node tests/sw85/history.cjs` — **PASSED** (`Passed all six model portfolios, Growth history and sector windows.`).

## Minimal reproducible failures and observations

1. **Sectors year-rollover older-response overwrite (`portfolio-studio.js`, `render()` for `view === 'sectors'`)**:
   - **Steps**: Set fixed clock to `2027-01-01T00:05:00Z`, open `sethiportfolio.html#sectors` (renders packaged `US sectors · 2016–2025`), and fulfil all 12 monthly sector/FX requests with complete synthetic closes ending `2024-12-01` (older than packaged `2025`).
   - **Observed**: The heading regresses from `US sectors · 2016–2025` to `US sectors · 2015–2024` and `#source` changes to `Market history` (`.warn` remains `Latest shared date may be stale.`). `mine`/`compare` guards against older market series via `days.at(-1) < snapshot.days.at(-1)`, whereas `sectors` only checks `missing.length`.
2. **Holding detail dialog label while on `Saved history` (`portfolio-studio.js`, `detail(t)`)**:
   - **Steps**: Load a portfolio from saved history (e.g. `Global core`), fail or reject the market refresh so `#source` displays `Saved history`, then click a holding row (e.g. `VT`).
   - **Observed**: The dialog subtitle still reads `Market history · 30 Dec 2025 – 28 Dec 2026` even while `#source` reports `Saved history`.
3. **Observation (benchmark carry-over)**: Adding an uncached benchmark such as `QQQ` on `#compare` leaves `QQQ` in `bench` when switching to `#mine`, so `#mine` also waits on `QQQ` instead of displaying packaged `SPY` saved history.

## Untested areas

- Live `https://sethistock-api.onrender.com/api/` API responses and network latency/CORS behaviour.
- Signed-in Supabase member accounts (`sethiway-members.js` stubbed empty), `portfolio-journal.html`, and physical mobile devices outside headless Chromium.

## Preview / reproduction steps

From the repository root on `gemini/sw-90-history-tests`:

```bash
CHROMIUM=/usr/bin/google-chrome python3 tests/sw90/test_history_reliability.py
```

Run with `--strict` to exit non-zero when any known finding is reproduced.

