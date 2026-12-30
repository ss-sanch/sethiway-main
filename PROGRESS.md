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

## SW-93 · Service Health reliability (`gemini/sw-93-admin-health`)

- **ID:** SW-93
- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Base:** `b0190407e803d69a17f5373f38a83bf690a35342` (`gemini/sw-93-admin-health`)
- **Changed paths:**
  - `admin.html`
  - `tests/sw93/test_sw93_admin_health.py`
  - `PROGRESS.md`

### Summary of changes
- Distinguished `waiting`, `stale`, `unavailable` and `healthy` states in `#service-health` using `data-health-state`, semantic badge styling, dot indicators, clear labels (`Waiting`, `Stale`, `Unavailable`, `Healthy`) and per-service metadata (`#service-macro-meta`, `#service-markets-meta`).
- Preserved known good results and `lastSuccessAt` timestamps on partial or full refresh failures (transitioning previously healthy services to `Stale` rather than overwriting them with `Unavailable` or erasing `sessionStorage`).
- Updated `#service-health-updated` to display `Last successful refresh` (using `en-GB` formatting) only when a full refresh succeeds, and added `#service-health-status` (`role="status"`, `aria-live="polite"`) to announce checking progress, partial failures and preserved fallback states.
- Added monotonic request versioning (`serviceHealthVersion`), `AbortController` cancellation for superseded checks and `accessDenied`, non-forced coalescing (`activeServiceHealthPromise`), corrupt/legacy `sessionStorage` normalisation, blocked-storage safety, and a UI-only staleness expiry timer (`scheduleServiceHealthStalenessTimer`).
- Preserved the existing two target URLs only (`No new requests`).

### Reproduction steps (before fix)
1. Open `admin.html` with a successful Service Health check (`macro` and `markets` return HTTP 200), then click `Recheck` while `markets` returns HTTP 503. Previously, `checkServiceHealth` reset both rows to `Checking`, then overwrote `markets` to `Unavailable` and replaced `sessionStorage` and `Last checked` with the failed check timestamp.
2. Trigger two overlapping `checkServiceHealth()` calls (e.g. slow initial response followed by a newer faster check). Previously, the late response overwrote the newer result because there was no `AbortController` or request version guard.
3. Reload with a `sessionStorage` entry older than 5 minutes. Previously, `readServiceHealthCache()` returned `null` and discarded cached results instead of showing `Stale`.

### Tests run (offline with synthetic local fixtures)
- `node --check` on the inline `<script>` extracted from `admin.html`: **Passed** (0 syntax errors).
- `python3 tests/sw93/test_sw93_admin_health.py /usr/bin/google-chrome`: **Passed** (all 5 test groups):
  1. Core states (`Waiting` -> `Healthy` -> partial failure `Healthy` + `Stale` -> full failure `Stale` + `Stale`), `Last successful refresh` preservation, `sessionStorage` cache reuse (`< 5 min`, zero new requests) and keyboard recovery (`Enter` on `#service-health-recheck`).
  2. Initial partial/full failure without prior good results (`Unavailable`, `No full refresh yet` / `No successful refresh yet`) and expired `sessionStorage` cache (`>= 5 min`) preserving `Stale` during and after failed refresh.
  3. Rapid clicks (4 rapid clicks on `#service-health-recheck` during pending check #1) verifying `AbortSignal` cancellation of superseded requests and bidirectional late-response protection (late 503 ignored after 200; late 200 ignored after 503).
  4. Blocked `sessionStorage` (`SecurityError` on get/set) preserving in-memory known good results on failure, plus responsive layout checks at `320px`, `390px` and `1440px` (zero horizontal overflow, no clipped labels).
  5. Corrupt and legacy `sessionStorage` payloads, non-forced `checkServiceHealth(false)` coalescing onto an active check, `>= 5 min` staleness transition without network requests, and `accessDenied()` aborting active checks.

### Untested behaviour and limitations
- Live CDN `cdn.tailwindcss.com` and `cdn.plot.ly` assets were replaced with minimal inline CSS/stub JS in the offline Playwright suite; full live Tailwind visual rendering in `admin.html` was not tested.
- Live Supabase owner authentication, live `/api/admin/telemetry`, and live `sethimacro.sethiway.com` / `sethistock-api.onrender.com` responses were not called (synthetic fixtures only).
- Real 30-second `AbortController` timeout wait was not exercised in real time.

### Local preview steps
1. Serve the repository root locally and run `python3 tests/sw93/test_sw93_admin_health.py /path/to/chromium` to exercise all offline Service Health scenarios in headless Chromium.
2. In a local browser preview with mocked owner session and health endpoints, verify `#service-health` transitions across `Waiting`, `Healthy`, `Stale` (expired cache or failed recheck after success) and `Unavailable` (failed check with no prior success), and confirm `Recheck` keyboard focus and `Last successful refresh` preservation.
