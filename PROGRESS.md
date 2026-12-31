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

# SW-96 · Admin refresh reliability (reproduction & tests)

- **ID**: SW-96
- **Status**: SUBMITTED
- **Owner**: Gemini via Antigravity
- **Branch**: `gemini/sw-96-admin-load`
- **Tested base SHA**: `b0190407e803d69a17f5373f38a83bf690a35342`
- **Changed / added paths**:
  - `tests/sw96/test_sw96_admin_load.py`
  - `tests/sw96/FINDINGS.md`
  - `PROGRESS.md`
  - (`admin.html` and all production files remain unmodified per SW-96 scope)

## Tests run & results

- `python3 tests/sw96/test_sw96_admin_load.py /usr/bin/google-chrome` — exited `0` (all passing invariants asserted; 5 minimal failing cases reproduced deterministically, zero unexpected external requests, zero uncaught page errors).
- `python3 tests/sw96/test_sw96_admin_load.py /usr/bin/google-chrome --strict` — exited `1` on baseline `b0190407e803d69a17f5373f38a83bf690a35342` due to the 5 reproduced findings below.

### Passing invariants verified
- Overlapping `refreshDashboard()` calls during `fetch('/api/admin/telemetry')`, `client.rpc('sethiway_owner_metrics')`, and `SethiWayMembers.connect()` discard late stale `200`, late `42501`, and late `503` / rejected responses via `refreshVersion` without overwriting newer results or `#refresh-btn` state.
- When owner RPC succeeds and `/api/admin/telemetry` fails (`503` or network abort), `#admin-telemetry-status` displays `"Service diagnostics are temporarily unavailable."` and `#refresh-btn` (`Refresh Data`) recovers cleanly via click and keyboard `Enter` at `390px` and `1440px`.
- When `Service Health` pings fail (`503` / abort), keyboard `Enter` on `#service-health-recheck` (`Recheck`) runs `checkServiceHealth(true)` and recovers to `Operational`.

### Minimal failing cases reproduced
- **F1 (Overlapping Service Health overwrite)**: `checkServiceHealth()` (`admin.html:417-446`) has no sequence guard, and `refreshDashboard()` (`admin.html:503`) does not `await` it. Clicking `Refresh Data` while initial health pings are pending lets stale `503` responses overwrite newer `Operational` labels and `sessionStorage['sethiwayAdminServiceHealth']` with `Unavailable`.
- **F2 (Failed refresh clears prior diagnostics)**: On a subsequent `Refresh Data` failure, `refreshDashboard()` (`admin.html:458-466`) resets `#total-events` and summary figures to `'—'` and hides `#admin-telemetry` before the fetch rather than preserving last known-good diagnostics.
- **F3 (Owner RPC error lacks retry button)**: Transient `sethiway_owner_metrics` failure (`admin.html:477-480`) displays `"Owner access could not be checked. Please try again."` on `#error-screen` (`320px` and `1440px`) while hiding `#refresh-btn` and offering zero retry buttons.
- **F4 (`connect()` failure lacks in-page retry)**: Rejected `SethiWayMembers.connect()` (`admin.html:504-511`) shows `#error-screen` with no in-page retry button.
- **F5 (Failed Service Health cached across `Refresh Data`)**: `checkServiceHealth()` caches `'down'` results for 5 minutes; clicking `Refresh Data` reuses the cached `Unavailable` state without re-pinging until `Recheck` is clicked.

## Reproduction & preview steps

1. From a clean checkout of `gemini/sw-96-admin-load`:
   - `python3 tests/sw96/test_sw96_admin_load.py /usr/bin/google-chrome`
   - `python3 tests/sw96/test_sw96_admin_load.py /usr/bin/google-chrome --strict` (expected to exit `1` while baseline findings F1–F5 remain open in `admin.html`)
2. See `tests/sw96/FINDINGS.md` for line-by-line reproduction steps and suggested fixes.

## Untested areas & limitations

- All network responses (`SethiWayMembers`, `/api/admin/telemetry`, `sethimacro.sethiway.com`, `sethistock-api.onrender.com`) were synthetic offline mocks; no live Supabase, production endpoints, real owner credentials, or real user accounts were used.
- CDN dependencies (`cdn.tailwindcss.com` and `cdn.plot.ly`) were replaced with minimal offline stubs (`.hidden { display: none !important; }` and a `window.Plotly` no-op recorder), so real Tailwind visual layout and real Plotly chart rendering on `admin.html` were not tested.
- Physical mobile devices, legacy `sethiway_vault_key` fallback, and cross-tab `sessionStorage` interactions were not executed in this suite.
