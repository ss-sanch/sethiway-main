# Home and appearance · SW-42 / SW-43

ChatGPT interactive · SUBMITTED for review · 22 December 2026
Base main a3079e0196cfd2ca05afdd69acc8982d3f4608f9. Output chatgpt/sw-42-home-dashboard. No merge or deployment.

SW-42 updates account.html, home.css, home.js, portfolio-preview.js, workspace-preview.js, sethiway-account.js, sethiway-members.js, home-nav.js and home-nav.css. The destination remains account.html. Existing sign-in, owner preview, recovery and saved portfolio and layout storage remain in use. The browser nickname, introduction and four recent shortcuts use separate keys per member. Only known tool paths, ticker symbols and section identifiers can be resumed. The landing page and tool headers link to Home and keep the logo route. The desktop tools retain their own section shortcuts.

SW-43 adds appearance.js and appearance.css to account.html, index.html, sethistock.html, sethimacro.html, sethiportfolio.html, sethiquant.html and sethigames.html. Light, Dark and Match system apply without navigation. Check shared headers alongside SW-38, SW-45 and SW-46 before any integration. The calendar anchor also touches sethimacro.html.

## Offline checks

Run from repository root with Playwright installed and an available Chromium executable.

- python tests/test_home.py /path/to/chromium
- python tests/test_appearance.py /path/to/chromium

Both use tests/home-member.js as a synthetic member and data source. Home checks cover chart keyboard navigation, benchmark switching, card visibility and order, ticker changes, paper portfolio creation, account switch, guest recovery view, first visit, failed data, blocked storage and menus. Appearance checks cover mode changes on seven pages, system changes and header sizing. Additional standalone Home checks at 320, 390, 768, 821, 1050 and 1440 CSS pixels found no horizontal document overflow.

For visual review use the separate illustrative Home HTML, or serve this branch on localhost with intercepted test dependencies. Try Customise, Quick actions, the chart arrow keys and the appearance button. No production credentials or data required. Empty holdings, missing history and missing calendar releases must stay explicit.

## Before release

The checks use synthetic responses. Live sign-in, database persistence, coverage for the four index symbols, calendar availability, external styles and real Plotly traces and tooltips still require staging checks. No changes to valuation calculations, authentication policy or database schema. Merge only after separate review.
