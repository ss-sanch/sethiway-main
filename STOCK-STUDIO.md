# SethiStock research update

## 1 January 2027 · SethiStock 2.1 preview

The current ticker follows the user through Overview, Financials, Valuation, Competitors, Ownership and Research. The mobile menu exposes the same six destinations.

- Overview keeps the compact financial charts below the company summary. The shared SethiWay palette sets the page, cards and controls in both themes. Green highlights the Stock wordmark, ticker, selected financial bar, company series and gains.
- Financials lets a reader select a line item, chart its history, switch between annual and quarterly periods, compare year-on-year changes, change units and export all available rows of the selected statement as raw figures in CSV. A separate SEC history view appears when both sources have coverage. Select 5Y, 10Y or Max when enough data is available. The summary follows the selected range. The four annual comparisons always use annual observations, falling back to the stock snapshot as a pair if there is no matching SEC history.
- Valuation projects operating cash flow less capital expenditure per current share. The share count stays fixed. Choose an exit multiple or perpetual growth, read the growth implied by the current price and compare scenarios and sensitivities. The model requires a positive price and starting cash flow, plus USD for both reporting and quote currency. Assumptions are saved locally by member (or guest) and ticker. They do not sync across devices. Advanced valuation and Mini-LBO are inline for eligible companies. The buyout model shows annual debt balances, exit debt, equity multiple and IRR. It ignores surplus cash and funding shortfalls.
- Competitors accepts up to four peers. It compares multiples and yields and shows what the median peer P/E implies for the selected company when earnings are available. History compares growth, margins and one year of closing prices rebased to 100 on shared trading days. The summary uses the latest year with figures for the selected company and at least one peer, or the change between the first and last common price dates. The relative profile uses the available companies per metric.
- Ownership pairs dated institutional disclosures with the available insider transactions. Disclosure dates can differ.
- Research brings together earnings, capital allocation and valuation history. The three-year product and geographical breakdowns cover Apple and Microsoft. Refresh those series and filing links when the next annual reports appear.

## Release order

1. Deploy the matching SethiStock backend branch first. It reuses the statement frames in the full stock response and adds GET /api/details/{ticker}/{kind} for annual, quarterly and holders. The additional data uses a bounded per-process cache. No database migration is required.
2. Refresh stale stock payloads if they lack annual_rows, quote_currency or reporting_currency. Verify the endpoint, CORS and the full stock response on a staging host. Check a USD ticker and a ticker with different reporting and price currencies. If currencies cannot be confirmed the model remains unavailable.
3. After visual review, deploy the web files together. Check the existing deep links and signed-in watchlist and portfolio flows. To roll back the interface, restore its preceding revision first. The new backend fields are additive.

## Reproducible offline checks

Run from the website repository with Node, Python, Playwright and Chromium installed. This command prints a single summary on success. A failed check returns a non-zero exit code, shows the error and retains its full output in a local temporary log.

```sh
python tests/check_stock.py /path/to/chromium
```

To investigate one check, run its command directly.

```sh
node tests/stock-studio.cjs
node tests/test-sethistock-company-drivers.cjs
python tests/test_stock_studio.py /path/to/chromium
python tests/test_stock_v3.py /path/to/chromium
```

Run the backend checks in the SethiStock repository with its dependencies installed.

```sh
python -m unittest discover -s tests -p test_stock_details.py
```

The browser tests simulate network responses. They cover missing data, partial failures, stale replies after a ticker change and currency mismatches. The standalone visual preview uses sample data and resets its saved assumptions on reload. Live provider responses and signed-in behaviour still need staging checks.
