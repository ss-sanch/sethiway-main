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

# SW-86 · Portfolio concentration & exposure module

- **ID:** SW-86
- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Branch:** `gemini/sw-86-concentration`
- **Base SHA:** `6c7cd54327636335c9a28eed9c9f987344777cd9`
- **Date (UK):** 30 December 2026

## Paths changed

- `portfolio-exposure/exposure-panel.js`
- `portfolio-exposure/exposure-panel.css`
- `portfolio-exposure/fixtures.js`
- `portfolio-exposure/index.html`
- `tests/sw86/test_exposure_logic.cjs`
- `tests/sw86/test_exposure_browser.py`
- `PROGRESS.md`

No existing pages, stylesheets, shared scripts or management files were modified.

## Public API (for SW-85 integration)

Include `portfolio-exposure/exposure-panel.css` and `portfolio-exposure/exposure-panel.js` (zero external dependencies; exposes `window.SethiPortfolioExposure` in browsers and CommonJS exports in Node):

- `analysePortfolio(input)`
  - Input: `{ holdings: Array<{ id?, ticker|symbol, name?, marketValueGbp|market_value_gbp|valueGbp|value, sector?, currency? }>, cashGbp|cash_gbp|cash?, cashCurrency? }`
  - Aggregates duplicate tickers (case-insensitive, trimmed), preserves constituent `ids` and `lotCount`, and excludes invalid/negative/non-numeric/missing-ticker rows into `invalidHoldings` and `warnings` without corrupting sums.
  - Conflicting sectors or currencies across lots of the same ticker are flagged in `warnings` and classified as `Unknown` (`null`).
  - Returns `{ version, totals, status, largestHolding, top5Share, concentration: { hhi, effectivePositions, denominator }, sectorExposure, currencyExposure, unknownCoverage, positions, duplicateTickers, invalidHoldings, warnings, denominators }`.
  - Denominator rules:
    - **Invested book (`totals.investedValueGbp`)**: excludes cash; used for `largestHolding`, `top5Share`, `effectivePositions` (inverse-HHI $1 / \sum w_i^2$), and `sectorExposure`.
    - **Total portfolio incl. cash (`totals.totalValueGbp`)**: `investedValueGbp + cashGbp`; used for `cashPctOfTotal`, `currencyExposure` (cash added to `cashCurrency`, default `GBP`), `unknownCoverage.currency`, and `weightOfTotalPct`.
- `simulateReduceToCash(input, { ticker, reduceGbp?, reducePct? })`
  - Returns `{ before, after, reduction }` where the target aggregated position is reduced (proportionally across lots if duplicated) and `cashGbp` increases by the exact `appliedGbp`, preserving `totalValueGbp`.
- `mountConcentrationPanel(container, options)` / `createConcentrationPanel(options)`
  - Options: `{ container?, portfolio?, title?, onSimulationChange?(simResult) }`.
  - Returns controller `{ element, setPortfolio(nextPortfolio, opts?), resetSimulation(), getState(), destroy() }`.
  - All dynamic strings are rendered via `.textContent` (no `innerHTML` interpolation).
- `formatGbp(value)` and `formatPct(value, digits?)`

## Tests run & evidence

1. **Offline Node logic suite:** `node tests/sw86/test_exposure_logic.cjs`
   - Result: **13/13 passed**.
   - Verified: sums (`invested + cash = total`, sector sum = 100% of invested, currency sum = 100% of total), duplicate ticker aggregation and ID tracking, conflicting metadata warnings, equal-weight $N_{\text{eff}} = N$, single holding $N_{\text{eff}} = 1$, tie-breaking, zero-value and empty portfolios (no `NaN` or division by zero), missing sector/currency unknown coverage per denominator, invalid rows/cash exclusion, all-cash state, partial and 100% reduce-to-cash simulation with total value preservation.
2. **Offline Playwright Chromium suite:** `python3 tests/sw86/test_exposure_browser.py /usr/bin/google-chrome`
   - Result: **Passed** (zero external network requests, zero console errors, zero page errors).
   - Verified: responsive layout with zero horizontal overflow and no clipped elements at `320`, `390` and `1440` CSS px in both `light` and `dark` (`data-theme`) modes, WCAG AA contrast (`>= 4.5:1`) on panel surface, `prefers-color-scheme: dark` fallback when `data-theme` is unset, `prefers-reduced-motion: reduce` (`0s` bar transition), keyboard navigation (`Tab`, `Enter`, `ArrowRight`), denominator `<details>` disclosure, all five synthetic presets, interactive reduce-to-cash controls (select, GBP numeric input, range slider, 50% preset, Reset), and XSS payload escaping via `setPortfolio`.

## Untested areas & limitations

- Live integration inside `sethiportfolio.html` / SW-85 (`chatgpt/sw-85-portfolio-drivers`) is not tested because SW-85 is a separate concurrent task and existing pages are out of scope.
- Assumes GBP market values are supplied by the host portfolio layer; live FX conversion and quote fetching are out of scope.
- No live member accounts, network APIs or production deployments were tested.

## Preview steps

1. From the repository root on `gemini/sw-86-concentration`:
   - Run `node tests/sw86/test_exposure_logic.cjs`
   - Run `python3 tests/sw86/test_exposure_browser.py /usr/bin/google-chrome`
2. To inspect the runnable demo locally over HTTP:
   - Run `python3 -m http.server 8000`
   - Open `http://localhost:8000/portfolio-exposure/` and switch between the five synthetic presets, Light/Dark themes, and the **Reduce a position into cash** controls.

