# SethiWay pilot • 15 December 2026
## First pass
The homepage offers examples and four tool cards. Two entry points (card and search) referenced a retired Research Labs panel. Replaced both with Price Chart, retaining Key Metrics for financial history. Static check found matching IDs for all 29 cross-tool fragment references including repeated destinations. This does not establish visibility after asynchronous loading.
## Price Chart follow-up • 15 December 2026
The target starts inside a hidden dashboard. Commit 6764153 waits for Plotly to render, then scrolls to the timeframe controls and focuses the selected period once for #price-chart.
Node checks passed for both homepage references, inline script syntax and the chart function with a delayed MSFT fixture, mocked DOM and Plotly. Empty data, overlapping renders, redraws, ordinary visits, another fragment and navigation away behaved as expected.
## Next run
Finish visual and keyboard verification first. Local Chromium lacked its executable, so actual layout and focus remain unverified. Use fixture data at 390 and 1440 px. Check the selected period clears the header, Tab continues through controls and changing period does not pull the page back.
Open the branch through Live Server. Try the stock card and search for Price Chart. Check the initial state, then select MSFT. Verify chart visibility after loading at mobile and desktop widths. If the fragment is lost, fix that behaviour before expanding navigation. No live account needed.
## Priorities
1. Reproduce slow or failed stock requests with fixtures. Show an actionable retry and distinguish cached data from a fresh quote. Check Macro timestamps as well.
2. Follow the Microsoft example into a watchlist and portfolio risk analysis. Check that the selected ticker and weights survive each hand-off. Preserve the existing portfolio.
3. Test a returning visitor shortcut to the last analysis. Show the data date and a clear next action. Keep it optional and avoid adding another dashboard.
## Design direction
[SimplyTK](https://simplytk.com/) groups tools by user goal and surfaces personalised practice. Adapt the principle by leading with a concrete action and a worked example. Keep SethiWay's existing visual identity, visible focus states and plain-language labels. Test at 390 and 1440 px. Defer competitions until the core journey works.

## Research homepage and SethiStock design preview • 21 December 2026

[Review the design branch](https://github.com/ss-sanch/sethiway-main/tree/codex/research-workspace) at [9f4af8f8](https://github.com/ss-sanch/sethiway-main/commit/9f4af8f8d661aa8a37e9cfdceb56f49ea13243b0). It starts at the accepted SW-21 preview, 06c033b5. The homepage has an interactive Microsoft annual report example, search and illustrated shortcuts. SethiStock brings the chart beside tabbed statistics, reserves room for Saved and resizes the chart after a hidden load.

The SW-21 Chromium suite passed 20/20 with stubs and 20/20 with a local Plotly 2.30.0 bundle. The cash translation Node checks passed. A separate synthetic MSFT journey through search, save, chart switching and the return to the hub passed at 320, 390, 768, 1024, 1280, 1440 and 1920 px. No page overflow appeared in those checks.

This is a visual preview, with no release approval. The stock checks used synthetic responses and substitute Tailwind utilities. Before release, check the production styling and Plotly 2.27.0, live data, sign-in and the separate SW-20 controls, including Test risk. Keep these branches separate pending integration review. This note does not change the assignment queue.

## Founder feedback and blue design revision • 21 December 2026

[e71aa267](https://github.com/ss-sanch/sethiway-main/commit/e71aa2670d9c7b0f3264702313e49683121c40d2) on codex/research-workspace is the latest design preview. The founder prefers blue for primary controls, headings and the price line, with green retained in the homepage company example. Keep the tools visually related. SethiStock now uses the same white navigation, Tools menu and centred two-tone heading as the other tools. Market cap, P/E and EPS stay in view. Five measures change per tab and the catalyst dates stay in place. Retain these preferences when comparing the independent SW-24 preview.

Offline verification passed 48/48 using stubs and 48/48 using local Plotly 2.30.0, as well as the Node cash translation checks. Tab changes moved neither the card bottom nor the catalyst dates across nine widths from 320 to 1920 px, including a separate check with long values. The previous release limitations still apply. No public deployment.

### Product ideas for discussion

- **SethiReplay** is the first concept to try. Give users a company report, the economic backdrop and a virtual portfolio. They choose a weight, record their reasoning and see the next quarter only after committing. Compare their result with the index and fixed weights. The standalone concept uses a fictional business, three rounds and four choices per round. For a historical edition, restrict each decision to information available on its date, including the original release dates of filings. A useful first test is whether a new visitor completes the three rounds and replays a decision.
- **Earnings review** could turn the watchlist into a short report on how revenue, margins and cash flow have changed since the previous filing, with links to the underlying figures and an optional note about the original thesis.
- **Portfolio event calendar** could combine upcoming macro announcements and company results in one timeline weighted by portfolio exposure, with a link to run a hypothetical stress test.

These are discussion items only. The assignment queue and release approvals are unchanged.
