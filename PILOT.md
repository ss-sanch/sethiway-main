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
