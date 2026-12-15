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