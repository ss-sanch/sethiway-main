# SethiGames and homepage navigation

SUBMITTED for independent review · 23 December 2026 · ChatGPT interactive
SW-46, SW-47, SW-48 and SW-57 on chatgpt/sw-46-games-library
Base main 103ec26bda0262798ddd2c4288df78223335bab5. Preview only.

## Scope

- SW-57 changes index.html, sethiway-members.js, home-nav.css, home.js and account.html. The homepage links directly to the four tools. Members can open shortcuts and sign out from their avatar. Guests keep Sign In. The existing Home menu also links to cards and learning progress.
- SW-46 changes sethigames.html and sethigames.js and adds academy.js and academy.css. Four new three-question lessons use fictional examples. Market Replay still uses the original three scenarios, returns and virtual balances. The round ends after the third answer explanation or the Market Replay comparison.
- SW-47 and SW-48 share complete(i) in academy.js. It returns game, local calendar day number, xp and completed. The log at sethiway.learn.v1 stores only completed game IDs by day in this browser. The first completion of each game per local day earns 10 XP regardless of investment return or accuracy. A repeat earns zero. A day with any completion counts once. A gap of one full calendar day ends the streak. Calendar dates use local midnight even across daylight saving changes. If storage is blocked the tab keeps a temporary log and shows a warning.
- Players sharing a browser profile share learning progress. There is no account sync or leaderboard. No database changes.

## Verification

Run from repository root with Playwright installed.

- python tests/test_academy.py /path/to/chromium passed. Covers five games, question feedback, keyboard selection, allocation calculations, abandoned and duplicate rounds, XP across games, reload, London midnight and BST, a missed day, blocked storage, reduced motion, guest and mock member navigation, profile shortcuts and responsive headers.
- python tests/test_home.py /path/to/chromium passed with synthetic account, portfolio and watchlist fixtures.
- python tests/test_appearance.py /path/to/chromium passed across Home, landing page, all four tools and Games.
- Checked mobile answers, dark charts, animated characters and the desktop and mobile member dropdown visually. Checked chart selection and the combined offline preview in Chromium.

Production authentication, real sign-out, cross-device behaviour and physical phones were not tested. No live services or customer records were used for these tests.

## Preview

Serve the branch locally. Open index.html for the four links, account.html for Home and sethigames.html to play. Open the flame or XP button for the seven-day view and per-game totals. Use sethigames.html#replay to open Market Replay directly. Use the synthetic member fixture to check the signed-in dropdown. Review shared navigation and appearance alongside pending header changes before release.
