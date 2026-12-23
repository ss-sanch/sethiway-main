# SethiWay Progress — gemini/sw-58-foundations

## SW-58 • SUBMITTED • 23 December 2026

- **Task ID**: SW-58
- **Status**: **SUBMITTED**
- **Owner**: Gemini via Antigravity
- **Output branch**: `gemini/sw-58-foundations`
- **Base SHA**: `fdabe2de594db3ba6095fb84b1d073258c5cca7e` (`main` release base)
- **Changed / added paths**:
  - `academy-foundations.js` (new isolated curriculum module)
  - `academy.js`
  - `academy.css`
  - `sethigames.html`
  - `tests/sw58/test_sw58_foundations.cjs` (new Node unit suite)
  - `tests/sw58/test_sw58_foundations.py` (new offline Playwright suite)
  - `PROGRESS.md` (new)
- **Untouched by design**: `sethigames.js`, `sethigames.css`, shared header/navigation (`home-nav.*`, `sethiway-header.css`, `sethiway-members.js`), `appearance.*`, `index.html`, `account.html`, `tests/test_academy.py`, and all management files on `overnight/sethiway-pilot`.

### Summary of Changes
1. **12 additional bite-sized guided lessons (`academy-foundations.js`)**:
   - **Stage 1 · Money basics (Level 1–2)**: Budgeting (`01 Needs, wants & monthly plans`, `02 Cash flow & budget gaps`), Saving (`03 Emergency fund runway`, `04 Interest rates & regular deposits`).
   - **Stage 2 · Debt & prices (Level 1–2)**: Debt (`05 How borrowing costs add up`, `06 Payoff order & debt vs saving`), Inflation (`07 Purchasing power & rising prices`, `08 Real vs nominal returns`).
   - **Stage 3 · Growing & protecting (Level 2–3)**: Returns (`09 Total return & fund fees`, `10 Volatility & recovery maths`), Diversification (`11 Single-company risk & blending`, `12 Overlap & rebalancing`).
   - 36 graduated fictional questions (`Warm-up` → `Worked` → `Applied`), built directly from verified pure calculation helpers (`CALC`) with UK English copy and `£` formatting.
2. **Worked feedback & keyboard access (`academy.js`, `academy.css`, `sethigames.html`)**:
   - Preserves the approved violet design, `Pip` and `Mint` SVG guides, all five existing daily games (including Market Replay), `#scorecard` `.xp-row` breakdown (5 rows preserved plus separate `.foundations-score-row`), and `#save-warning`.
   - Every guided answer displays `✓` / `✗` status (not colour alone), step-by-step worked calculations (`<ol class="worked-steps">`), and a concise takeaway.
   - Supports `1`/`2`/`3` answer shortcuts, `Enter` submission, heading focus on entry/advance, `Escape` dialog dismissal, and accessible `aria-pressed` / `aria-live` / `role="progressbar"` states.
3. **Mistakes review & mid-lesson resume**:
   - Wrong answers are recorded in `sethiway.learn.v1` under `foundations.mistakes` (deduped, capped at 36, HTML-escaped on render). End-of-lesson summary lists missed items with `Retry missed questions (0 XP)`; lobby `Review mistakes` button opens `#mistakes` where correct answers clear items (0 XP) and a two-step `Clear mistakes list` control empties the queue.
   - Checking an answer mid-lesson saves `foundations.resume` immediately (preserved across reload and leaving to lobby). `Resume →` restores the exact question, score and session mistakes; `Start over` clears resume and normalises `#lesson/<id>/restart` via `history.replaceState`.
   - Topic filter pills (`All`, `Budgeting`, `Saving`, `Debt`, `Inflation`, `Returns`, `Diversification`) filter cleanly without resetting scroll.
4. **Existing progress & zero duplicate XP**:
   - Keeps `sethiway.learn.v1` fully backwards-compatible with pre-SW-58 numeric-day game logs. Corrupt `foundations` payloads are sanitised independently without losing core daily game XP or streaks.
   - Each daily game continues to award `10 XP` once per local day. Each guided lesson awards `10 XP` **once ever** (replays same day or next day update `best`/`attempts` with `0` duplicate XP). Mistake retries and `#mistakes` reviews always award `0 XP`.
5. **Narrow viewport polish (`academy.css`)**:
   - Switched `.f-card` to a 2-column CSS grid at `max-width: 520px` so titles and summaries use full readable width on `320 px` and `390 px` screens with the reward pill placed cleanly underneath.

### Verification Evidence (Offline Local Fixtures, Genuine Chrome Rendering)
All checks executed locally against `https://offline.test/` with `sethigames.html`'s strict CSP (`default-src 'none'; script-src 'self'`), zero external requests, zero page errors, and zero console errors:
- `node --check academy-foundations.js && node --check academy.js` — **PASS** (exit 0).
- `node tests/sw58/test_sw58_foundations.cjs` — **15 / 15 checks PASS** (exit 0): curriculum structure (12 lessons, 6 topics × 2, 3 stages), 36/36 graduated questions with unique choices and UK English check, independent maths verification across every `CALC` helper, currency/percentage formatting, and `sanitiseFoundations()` corruption/bounds/cap guards.
- `python3 tests/test_academy.py /usr/bin/google-chrome` — **PASS** (exit 0, unmodified baseline suite): five daily games, keyboard, practice, duplicate events, XP, local midnight, BST, missed days, guest/member menu, Home shortcuts, and blocked storage.
- `python3 tests/sw58/test_sw58_foundations.py /usr/bin/google-chrome` — **PASS** (exit 0):
  - Lobby renders 5 daily games + 12 guided lessons across 3 stages with topic filtering (`Budgeting`, `Diversification`, `All`).
  - Zero horizontal overflow (`<= 1 px`) and header integrity verified across `1440`, `820`, `390`, and `320` CSS pixels in both **Light** and **Dark** themes; mobile touch targets `>= 40 px`.
  - Pre-SW-58 legacy progress (`30 XP`, `2 days`) preserved with `0 / 12` guided lessons.
  - Worked feedback, keyboard focus/shortcuts, mid-lesson resume across reload, victory mistake review, and `+10 XP` one-time award.
  - Zero duplicate XP on same-day and next-day replay; completing a second new lesson adds `+10 XP`.
  - `Start over` clears resume and strips `/restart` hash so subsequent reload resumes the new attempt.
  - Persistent `#mistakes` queue keeps wrong retries, clears right retries with `0 XP`, handles two-step clear confirm, and shows empty state.
  - `#scorecard` retains exactly 5 `.xp-row` items plus `.foundations-score-row`.
  - Corrupt `foundations` payload safely ignored without wiping core progress; blocked `localStorage` warns and falls back in-memory cleanly; unknown lesson hash returns safely to lobby.
- Private screenshots saved outside the repository and visually inspected at `1440 px` (Light & Dark), `390 px` (Light & victory mistakes), `320 px` (Dark, re-inspected after `.f-card` narrow grid fix), and active worked feedback (`1440 px`).

### Limitations & Untested Behaviour
- **Not tested in real Safari/iOS/Firefox or on live `sethiway.com`**: all browser checks ran headless in Linux Chrome (`/usr/bin/google-chrome`) with `reduced_motion='reduce'`. Confetti animation motion timing was not visually evaluated.
- **No account sync**: progress remains local to this browser inside `sethiway.learn.v1`, consistent with existing SethiGames behaviour.
- **Streak policy on lesson replay**: finishing a previously completed guided lesson on a new local day counts as daily practice for the streak (`log[date]._f = true`) while strictly awarding `0` duplicate XP. Confirm this matches product preference at review if you prefer only daily games or first-time lessons to extend streaks.
- **No live backend or SW-59–SW-61 features**: sound cues, expanded character poses, additional courses, and SW-49 leaderboard remain out of scope.
- **Preview only**: not merged into `main` or deployed.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Check out `gemini/sw-58-foundations`.
2. Run:
   - `node --check academy-foundations.js && node --check academy.js`
   - `node tests/sw58/test_sw58_foundations.cjs` (expect `15 / 15 checks PASSED`)
   - `python3 tests/test_academy.py /usr/bin/google-chrome` (expect all 3 sections passed)
   - `python3 tests/sw58/test_sw58_foundations.py /usr/bin/google-chrome` (expect `ALL SW-58 PLAYWRIGHT CHECKS PASSED`)
3. Optional manual inspection: serve the repo root locally over HTTP and open `sethigames.html` at `320`, `390` and `1440 px` in Light and Dark mode. Check `#foundations`, filter topics, answer Q1 of Lesson 01 then reload to test `Resume →`, intentionally miss Q2 to inspect worked steps and `#mistakes`, complete the lesson, replay it to confirm `0` duplicate XP, and open `#xp` to verify the 5 `.xp-row` items plus `Guided lessons`.
