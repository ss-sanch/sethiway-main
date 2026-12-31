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

## SW-95 · Private Members filter, sort and empty states

- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-95-admin-members`
- **Base SHA:** `b0190407e803d69a17f5373f38a83bf690a35342`
- **Changed paths:**
  - `admin.html`
  - `tests/sw95/test_sw95_admin_members.py`
  - `PROGRESS.md`

### Summary of changes

- Added local status filtering (`#members-status-filter`) populated dynamically from the existing non-sensitive `status` values in `metrics.recent_signups` (case-insensitive deduplication, alphabetical option order, zero extra network requests).
- Added deterministic local sorting (`#members-sort`) across already displayed fields only (`Default order`, `Email (A–Z)`, `Email (Z–A)`, `Status (A–Z)`, `Status (Z–A)`), breaking ties cleanly and keeping blank/missing fields last.
- Added `#members-clear-filters` (disabled when no filter is active; restores all rows while preserving chosen sort order) and `#members-summary` (`role="status"` `aria-live="polite"`).
- Added `#members-empty-state` distinguishing empty sign-up datasets (`"No member sign-ups to display."`) from filtered zero-match states (`"No members match the selected status filter."` with a keyboard-focusable `#members-empty-clear` button that returns focus to `#members-status-filter`).
- Preserved existing fields (`email` and `status` only), added `min-w-0` / `break-all` wrapping for narrow viewports, reset member filter state on `accessDenied()` or owner identity change, and added no new identifiers, role actions, exports or requests.

### Reproduction and preview steps

1. Check out `gemini/sw-95-admin-members` from `b0190407e803d69a17f5373f38a83bf690a35342`.
2. Run the offline browser suite with synthetic owner fixtures:
   `python3 tests/sw95/test_sw95_admin_members.py /usr/bin/google-chrome`
3. In a local preview with mocked `SethiWayMembers.connect()`, open `#membership-panel` in `admin.html`, filter by status, sort by email and status, verify `Clear filters`, test `recent_signups: []`, and verify Tab/Enter/Space keyboard access at 320 px, 390 px and 1440 px.

### Tests run and results

- `python3 tests/sw95/test_sw95_admin_members.py /usr/bin/google-chrome` — **Passed** (offline headless Chrome with all external network requests intercepted; zero unexpected external requests or page errors):
  - Verified initial render displays only `email` and `status` in default order with `5 sign-ups` summary and disabled `Clear filters`.
  - Verified dynamic deduplication of status options (`Active`, `Pending`, `Verified`).
  - Verified local filtering by status and sorting across `email-asc`, `email-desc`, `status-asc`, `status-desc` and `default`, asserting zero RPC or telemetry requests during filter/sort/clear operations.
  - Verified keyboard Tab navigation, `Space` on `#members-clear-filters`, and `Enter` on `#members-empty-clear` with focus moving back to `#members-status-filter`.
  - Verified synthetic empty data (`recent_signups: []` and omitted `recent_signups`), filtered zero-match empty state after refresh, XSS text escaping (`textContent`), `accessDenied()` cleanup, and zero horizontal overflow or control clipping at 320 px, 390 px and 1440 px.
- Inline `<script>` syntax check via `node --check` — **Passed** (exit code 0).

### Untested areas and limitations

- Offline Playwright runs use a minimal local CSS stub for Tailwind utility classes (`https://cdn.tailwindcss.com`) and a stubbed `Plotly` global, rather than fetching external CDN stylesheets/scripts over the internet.
- `sethiway_owner_metrics` RPC responses and `/api/admin/telemetry` were mocked with synthetic local fixtures; live Supabase owner sessions, real member emails and production deployments were not tested.
- Note for coordinator: `admin.html` edits on this branch should be reconciled independently with `SW-93` (`gemini/sw-93-admin-health`) and any other `admin.html` tasks before integration.

