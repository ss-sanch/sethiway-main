# SW-50 Test Fixtures

This directory would contain synthetic test data for offline layout verification.

## Required Fixtures (not included - requires Node.js to generate)

### Stock Fixtures
- `watchlist-empty.json` - Empty watchlist state
- `watchlist-short.json` - 1-5 tickers
- `watchlist-long.json` - 12-30 tickers (tests clipping)
- `chart-tabs.json` - Tab state for Save/Key Stats/Technicals/Risk

### Macro Fixtures  
- `macro-collapsed.json` - Initial collapsed state
- `macro-expanded.json` - After "Read more" expansion
- `macro-plots.json` - Plot configuration and alignment

## Usage (when Node.js available)

```bash
node tests/sw50/run-sw50.cjs
```

Expected output shows pass/fail for each static HTML/CSS analysis test.