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

# SW-102 · Admin accessibility

- **ID:** SW-102
- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity (`gemini/sw-102-admin-accessibility`)
- **Base SHA:** `b0190407e803d69a17f5373f38a83bf690a35342`
- **Modified paths:** `admin.html`, `tests/sw102/test_sw102_admin_accessibility.py`, `PROGRESS.md`

## Scope and changes

Kept authentication, RPC/API contracts, visual layout, and calculations unchanged:

- **Keyboard focus:**
  - Added offline-safe `:focus-visible` outlines (`2px solid` with contrast halo) for links, buttons, `<summary>`, form controls, and focusable regions in both light and dark (`html[data-theme="dark"]`) modes.
  - Added `.sw-skip-link` (`Skip to dashboard content`) targeting `<main id="main-content" tabindex="-1">`.
  - Added `tabindex="0"`, `role="region"`, and `aria-labelledby` to all four scrollable diagnostics table wrappers so keyboard users can scroll overflowing tables.
  - Preserved/restored keyboard focus on `#error-title` when access is denied, on `#diagnostics-summary` when activating the `#diagnostics` nav link, on target sections when activating visible nav links, and on `#refresh-btn` / `#service-health-recheck` after disabling/hiding during async refreshes.
- **Labels and semantic structure:**
  - Verified `admin.html` at base `b0190407e803d69a17f5373f38a83bf690a35342` contains no `<form>`, `<input>`, `<select>`, or `<textarea>` controls (those sit on separate unmerged branches).
  - Replaced header wrapper with `<header>`, wrapped dashboard sections in `<main id="main-content" tabindex="-1">`, promoted `#error-screen` heading to `<h1 id="error-title" tabindex="-1">`, and added an inline `<h2 id="diagnostics-title">` inside `#diagnostics-summary`.
  - Added explicit `type="button"` on `#refresh-btn` and `#lock-vault-btn`, `aria-label` on `#service-health-recheck` (`Recheck service health`) and `#lock-vault-btn` (`Lock Vault and sign out`), `aria-hidden="true" focusable="false"` on decorative SVGs and status dots, `scope="col"` on all table `<th>` headers, `aria-labelledby` on all four `<table>` elements, and `role="region"` + `aria-labelledby` on `#chart-tickers` and `#chart-projects`.
- **Status announcements:**
  - Added always-rendered `#admin-live-status` (`role="status"`, `aria-live="polite"`, `aria-atomic="true"`) via `announceStatus()` for access denial messages, dashboard refresh start/completion, diagnostics unavailable errors, unavailable nav section clicks, and `checkServiceHealth(true)` start/completion summaries.
  - Added `role="status" aria-live="polite"` on `#loading-status`, `role="alert"` on `#admin-access-message`, `aria-live="polite"` on `#admin-telemetry-status`, and `aria-busy` state updates on `#refresh-btn` and `#service-health-recheck`.

## Tests run

- `python3 tests/sw102/test_sw102_admin_accessibility.py /usr/bin/google-chrome` — **Passed**
  - Offline headless Chromium run intercepting all requests (`0` unintercepted external requests, `0` console errors, `0` page errors) using synthetic owner/non-owner/guest fixtures and offline Tailwind/Plotly stubs.
  - Tested `320x800`, `390x844`, and `1440x900` viewports under `color_scheme='light'`, `color_scheme='dark'`, and simulated `data-theme="dark"` with `appearance.css`.
  - Verified zero unlabelled form inputs, explicit button types and accessible names, `aria-hidden="true"` on decorative SVGs, `aria-labelledby` and `scope="col"` on all four tables, skip-link reveal and activation to `#main-content`, visible `:focus-visible` outlines (`>= 2px`, `#1d4ed8` light / `#93c5fd` dark), `#diagnostics` nav keyboard expansion and summary focus, `ArrowRight` keyboard scrolling on overflowing table wrapper at `320px` and `390px`, and zero horizontal document overflow.
  - Verified status announcements and focus handling across guest/non-owner access denial, keyboard-triggered dashboard refresh, forced service-health recheck (`aria-busy` + combined status announcement), `503` diagnostics unavailability + unavailable nav announcement, and sign-out failure.

## Preview and reproduction steps

1. Run `python3 tests/sw102/test_sw102_admin_accessibility.py /usr/bin/google-chrome` from the repository root.
2. To inspect manually offline, serve the repository root locally and open `admin.html` with mocked `sethiway-members.js` / telemetry endpoints.

## Untested behaviour and limitations

- `admin.html` does not itself load `appearance.css` or `appearance.js`; dark-theme contrast of page surfaces was checked by injecting `appearance.css` with `data-theme="dark"` in the test harness alongside `prefers-color-scheme: dark`.
- Changes to `admin.html` must be reconciled independently with `SW-93` and `SW-95` before release.
- No live Supabase authentication, live Render telemetry API calls, or physical screen-reader (NVDA/VoiceOver/JAWS) sessions were run.

