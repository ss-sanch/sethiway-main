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

# SW-100 · Private admin dashboard performance and request audit

1 January 2027 · Gemini via Antigravity · **SUBMITTED**  
Output branch `gemini/sw-100-admin-speed` from base `b0190407e803d69a17f5373f38a83bf690a35342`.

## Scope and changed paths

- `tests/sw100/fixtures.py` — deterministic synthetic owner metrics and telemetry payload generators (`N = 25, 250, 1000, 3000`).
- `tests/sw100/test_sw100_admin_speed.py` — offline Chromium Playwright + CDP benchmark and request-duplication suite against unmodified `admin.html` and `sethiway-members.js` (no live requests; any unmocked URL is aborted).
- `tests/sw100/bench_date_and_dom.cjs` — isolated Node.js microbenchmark measuring per-row `toLocaleString`/`toLocaleTimeString` overhead vs hoisted `Intl.DateTimeFormat` and row capping.
- `tests/sw100/REPORT.md` — full diagnostic breakdown, measured tables and prioritised fixes.
- `PROGRESS.md` — submission record.

No edits were made to `admin.html`, `sethiway-members.js`, public pages, auth, permissions, or production.

## Reproduction steps and tests run

1. `python3 tests/sw100/test_sw100_admin_speed.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome` — **passed** (exit code `0`).
   - Verified `INITIAL_SESSION` triggers `refreshDashboard()` twice on load (`refreshDashboardCalls = 2`) because `sethiway:member-change` fires before `activeUserId` is assigned (`admin.html` lines 353–358, 471–473), and `sethiway_record_member_activity` RPC fires on the admin page (`1` call).
   - Verified strict serial waterfall (`serialWaitOverheadMs = 1007.5 ms` with simulated `400 ms` `sethiway_owner_metrics` RPC + `600 ms` `/api/admin/telemetry` + `300/350 ms` concurrent health checks).
   - Verified HTTP 503 on `/api/admin/telemetry` strands Service Health at `Waiting` / `Not checked yet` (`0` health pings).
   - Verified guest / unauthenticated access makes `0` telemetry or health requests.
   - Verified overlapping `refreshDashboard()` calls do not abort superseded `/api/admin/telemetry` fetches (`abortedTelemetryRequests = 0`), while manual `#refresh-btn` hides the entire `#dashboard-screen` during reload (and reuses `sessionStorage` Service Health cache).
   - Measured render scaling (median of 3 runs at `1440x900` with `<details id="diagnostics">` closed, plus `1440x900` open and `390x844` / `320x568` open at `N = 1000`):
     - `N = 25`: `renderDashboard` `13.3 ms` (`16.9 ms` to paint), `1,284` DOM nodes, `2.08 MB` heap, open `<details>` `20.6 ms`.
     - `N = 250`: `renderDashboard` `106.7 ms` (`119.1 ms` to paint), `10,796` DOM nodes, `2.98 MB` heap, open `<details>` `31.9 ms`.
     - `N = 1,000`: `renderDashboard` `419.6 ms` (`472.2 ms` to paint), `40,421` DOM nodes (`608.68 ms` CDP task, `135.64 ms` layout, `44.29 ms` style recalc), `10.19 MB` heap, open `<details>` `119.1 ms`. At `390x844` open (`N = 1000`): `526.0 ms` (`722.7 ms` to paint). At `320x568` open (`N = 1000`): `530.6 ms` (`727.0 ms` to paint).
     - `N = 3,000`: `renderDashboard` `1,309.7 ms` (`1,416.5 ms` to paint), `117,421` DOM nodes (`1,750.02 ms` CDP task, `418.54 ms` layout, `136.46 ms` style recalc), `26.09 MB` heap, open `<details>` `339.7 ms`.
2. `node tests/sw100/bench_date_and_dom.cjs` — **passed** (exit code `0`, Node `v22.23.5`).
   - Current uncached per-row `toLocaleString` / `toLocaleTimeString` (`N = 25 / 250 / 1000 / 3000`): `4.044 / 40.782 / 158.185 / 598.847 ms`.
   - Hoisted `Intl.DateTimeFormat`: `0.238 / 2.308 / 7.846 / 27.507 ms` (`17.0×–21.8×` faster).
   - Capping rows (`50 / 25 / 50`) + hoisted `Intl`: `0.221 / 0.301 / 0.294 / 0.293 ms` (`up to 2,044×` faster; HTML payload `994,000 → 14,507` chars).

## Prioritised fixes (summary)

1. **P0**: Cap rendered table rows (`recent_stock_loads` 50, `recent_logs` 25, `ticker_loads` & `markowitz_logs` 50 + optional "Show more") and hoist `Intl.DateTimeFormat` instances (`admin.html` lines 574–695).
2. **P0**: Run `sethiway_owner_metrics`, `/api/admin/telemetry` and `checkServiceHealth()` concurrently after `members.connect()`, decoupled from telemetry's `try` block (`admin.html` lines 470–504).
3. **P0**: Assign/guard `activeUserId` before `members.connect()` triggers `INITIAL_SESSION`, and abort superseded telemetry fetches with a per-refresh `AbortController` (`admin.html` lines 353–358, 448–493).
4. **P1**: Lazy-render `#diagnostics` tables and Plotly charts only when `<details id="diagnostics">` opens, use `Plotly.react`, and avoid hiding `#dashboard-screen` during manual refresh (reconcile with SW-93 and SW-95).
5. **P2**: Skip `sethiway_record_member_activity` when `ownerView === true` (`sethiway-members.js` line 71) and replace render-blocking Tailwind Play CDN / eager Plotly with deferred or pre-built assets.

## Untested areas and limitations

- Live Tailwind Play CDN (`cdn.tailwindcss.com`) JIT `MutationObserver` CSS compilation overhead and the full `plotly-2.24.1.min.js` bundle parse/render cost were stubbed offline; live main-thread stalls on large tables will exceed the stubbed Chromium timings.
- Live Supabase/Render network jitter, real owner credentials, production data and Tailwind-styled mobile viewport overflow were not tested.
