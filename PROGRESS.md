# SW-78 · Revenue Drivers

ChatGPT interactive · chatgpt/sw-78-revenue-drivers from main 1c4208e25c953b20fa197594e3bfaa92e5d46230. SUBMITTED for preview only. SW-79 separate and untouched.

- Scope: sethistock-company-drivers.js, sethistock-drivers.css, sethiway-history.js and sethistock.html (loader version). Offline tests in tests/test_sw78_drivers.py.
- Same Revenue → By segment entry. Compare growth only with a comparable prior year. Match individual sales to consolidated USD dates. Never sum overlapping Amazon or Microsoft categories. Keep missing figures out of totals and mark unavailable periods.
- Offline Chromium checks passed for 320, 390, 768 and 1440 widths in both themes with synthetic fixtures, incompatible totals, retry, source filtering and keyboard operation. SW-21 suite 48/48 passed before the direct link addition. Public filing examples checked for AMZN. No production changes. Full coverage of every company, device and source is unverified.
- Preview: sethistock.html?ticker=AMZN&view=drivers. Check each card, move over the chart, switch to YoY growth and Revenue mix, change frequency, inspect sources and close. Major public UI needs owner approval.
