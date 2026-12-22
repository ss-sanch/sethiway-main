# Progress

## SW-52 • SUBMITTED • 22 December 2026

- **Task ID**: SW-52 (tests and diagnosis only — no app edits)
- **Status**: **SUBMITTED**
- **Owner**: Gemini via Antigravity
- **Branch**: `gemini/sw-52-portfolio-snapshot`
- **Tested base SHA**: `a3079e0196cfd2ca05afdd69acc8982d3f4608f9` (`main`)
- **Paths added** (no application or management files modified):
  - `PROGRESS.md`
  - `tests/sw52/SW-52.md`
  - `tests/sw52/fixtures/sw52-snapshot-fixtures.json`
  - `tests/sw52/test_sw52_snapshot_logic.cjs`
  - `tests/sw52/test_sw52_portfolio_snapshot.py`

### Summary of Diagnosis
1. **Legitimate differences distinguished**: simple capital return (`#total-return`) vs series endpoint ratio (`#period-return-*`) vs transaction-aware attribution (`#attribution-return`) vs holding unrealised return; safe expired-cache fallback on HTTP `500` (`I6`); zero exposure coverage rendering `0.0%` cleanly with fallback note (`BW-ZERO-COV`).
2. **Confirmed defects reproduced on `main` (`a3079e0`)**:
   - `D1`: `#vs-sp500` mixes flow-sensitive `portfolio_value / initial_capital − 1` with rebased `sp500.at(-1) − 100` (`+19.60pp` vs `-2.00pp` benchmark excess under cash inflow).
   - `D2`: Trailing `null` in performance series coerced via `Number(null) === 0` to `-100.00%` in `#period-return-portfolio` / `#period-return-sp500` while `#vs-sp500` renders `—`.
   - `D3`: Leading `"N/A"` shifts `VWRL.L` endpoint silently (`2026-09-02`, `+3.74%`); leading `null` on `QQQ` renders `—`.
   - `D4`: Missing holding quote fields fabricated as `US$0.00` / `£0.00` / `+0.00%` / red `0.00%`; `pricing_timestamp: null` renders `Priced 01/01/1970, 01:00:00` (London BST) / `00:00:00` (UTC).
   - `D5`: Mismatched `/fundamental` (`22 Dec`, `USD`) and `/performance` (`18 Dec`, `GBP`) accepted silently, producing mixed currency and `+7.00pp` cross-date `#vs-sp500`.
   - `D6`: Stale live response (`11 Dec`, `£103,000`) overwrites expired newer cache (`18 Dec`, `£108,000`) and stamps `savedAt` as current.
   - `D7`: Delayed Core refresh mixes `T0` hero (`£108,000`) with `T1` Risk (`3 invested holdings`) mid-flight; Lab globals never invalidate after Core `T1` settles, and `renderAttribution()` lacks the date-alignment guard present in `renderPortfolioBrief()`.
   - `D8`: `#data-status` pins `timeZone: 'Europe/London'` whereas `#holdings-status` uses browser local TZ (`16:00:00` London vs `11:00:00` New York).
   - `D9`: 5-minute cache TTL checks browser `savedAt`, not `pricing_timestamp` quote age.
   - `D10`: Delayed refresh completion calls `initRebalanceEditor()` over dirty What-If edits.
   - `B1`–`B5`: Missing `aria-pressed` on `.range-btn` and `aria-expanded` on `#series-menu-btn`; menu vs swatch label mismatch (`Sethi Portfolio` vs `Sethi Fundamental`); no timestamps on Risk/Exposure cards; no cash/flow disclosure in hero; SethiQuant re-fetches `/fundamental` independently without snapshot version/timestamp.
3. **`SW-28` scope comparison (read-only, not merged)**: `SW-28` (`813281f291e178c5a4c61118114a9fc57baf0fc6`) validates allocation totals (`100% ± 0.5%`) and gates both Risk Lab handoff links; `main` leaves both links enabled on an 80%/0%-cash fixture (`I7`, `BW-SW28-*`). `SW-28` does not cover `D1`–`D10` or `B1`–`B5`. Coordinate later edits touching `hasPortfolioData`, `renderHoldings`, and `loadPortfolio`.

### Verification Evidence (Local Synthetic Fixtures, Offline)
- `node tests/sw52/test_sw52_snapshot_logic.cjs` — **exit 0**: **7 invariants PASS, 10 confirmed defects REPRODUCED** (`--strict` exits `1` as expected until fixed).
- `python3 tests/sw52/test_sw52_portfolio_snapshot.py` — **exit 0** (Chrome `158.0.8127.36`, Python `3.12.16`): **11 invariants PASS, 11 baseline defect checks REPRODUCED** across `320×700`, `390×844`, `1440×900`, and `1920×911`; `0` unexpected external requests, `0` page errors, `0` unexpected console errors.
- Private screenshots saved outside the repo and inspected locally for `390×844` partial quotes and `1440×900` delayed mixed refresh (not committed).
- Full step-by-step analysis and smallest proposed fix recorded in [tests/sw52/SW-52.md](tests/sw52/SW-52.md).

### Limitations & Untested Behaviour
- **Offline substitutes**: `cdn.tailwindcss.com` (injected minimal utility CSS), `cdn.plot.ly` (trace-recording stub), `cdn.jsdelivr.net` (Supabase stub), `gqqftksplktxfrilltsx.supabase.co`, and `api.web3forms.com` were stubbed locally. Genuine Tailwind CSS layout, webfonts, native Plotly `2.35.2` chart rendering/tooltips, and live backend responses remain **unverified** (`SW-06` / `SW-14`).
- `overflowPx = 0px` across all four tested widths reflects substitute CSS only, not a real Tailwind visual pass.
- Untested: authenticated sessions, `sethiportfolio-admin.html`, live Render cold starts, Safari/iOS `bfcache`, combined `SW-17` / `SW-27` / `SW-28` runtime.
- No personal holdings, real account data, or secrets are included anywhere on this branch.

### Preview & Review Steps (Local Only — Do Not Merge/Deploy)
1. Checkout `gemini/sw-52-portfolio-snapshot` (base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`).
2. Run:
   - `node tests/sw52/test_sw52_snapshot_logic.cjs` (expect `7 invariants PASS, 10 confirmed defects REPRODUCED`, exit `0`; `--strict` exits `1`).
   - `python3 tests/sw52/test_sw52_portfolio_snapshot.py` (expect `11 invariants PASS, 11 baseline defect checks REPRODUCED`, exit `0`; optional `--json-out` / `--screenshot-dir` outside the repo, `--executable-path` if Chromium is non-default).
3. Inspect [tests/sw52/SW-52.md](tests/sw52/SW-52.md) for the step-by-step `T0` trace table, `1M` calendar-month vs 21d lag comparison, smallest proposed fix, and `SW-28` scope table.
