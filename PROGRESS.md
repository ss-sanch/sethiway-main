# SW-79 · Peer comparison pilot

In progress on chatgpt/sw-79-peer-groups, based on main at 1c4208e25c953b20fa197594e3bfaa92e5d46230. Separate from the Revenue Drivers review. No deployment.

The existing Amazon peer comparison now lets a reviewer choose e-commerce, cloud computing, digital advertising or large-cap technology. The four groups come from the earlier Amazon proposal. The numbers describe whole companies. The selector supports adding and removing tickers, keeps requested order and marks missing results as unavailable. Other companies retain the existing suggestions.

The offline Chromium check in tests/test_sw79_peer_groups.py passed with synthetic results. It covers four groups, replacement, unavailable results, duplicates, request counts and changing stocks.

Before expanding, locate and independently check the 105-company competitor research. Verify listings, company identity, scale, reporting dates and currencies before wider use. The pilot uses the existing peer API and price formatting and does not validate arbitrary custom symbols as comparable companies. Test the integrated table against live data and review the mobile layout before release.
