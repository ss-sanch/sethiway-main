# SW-100 · Private Admin Dashboard Performance & Request Analysis

- **Branch**: `gemini/sw-100-admin-speed`
- **Base SHA**: `b0190407e803d69a17f5373f38a83bf690a35342`
- **Target under test**: `admin.html` and `sethiway-members.js` (unmodified)
- **Date**: 1 January 2027 (UK)
- **Mode**: Offline synthetic fixtures only (`No live requests`)

## 1. Reproduction Commands

From the repository root:

```bash
python3 tests/sw100/test_sw100_admin_speed.py /opt/ms-playwright/chromium-1255/chrome-linux64/chrome
node tests/sw100/bench_date_and_dom.cjs
```

Both scripts run completely offline. All HTTP/CDN URLs (`cdn.tailwindcss.com`, `cdn.plot.ly`, `cdn.jsdelivr.net`, `sethistock-api.onrender.com`, `sethimacro.sethiway.com`) are intercepted in-process and any unmocked request is aborted immediately.

## 2. Request Duplication & Waterfall Findings

Measured in headless Chromium (`1440x900`) with simulated slow owner responses (`getSession`: 80 ms, `sethiway_owner_metrics` RPC: 400 ms, `/api/admin/telemetry`: 600 ms, `pillar-jobs`: 300 ms, `openapi.json`: 350 ms):

1. **Double `refreshDashboard()` invocation on initial load (`refreshDashboardCalls = 2`)**
   - `DOMContentLoaded` (`admin.html` line 358) calls `refreshDashboard()` while `activeUserId` is `undefined`.
   - Inside `refreshDashboard()` (line 471), `await members.connect()` loads Supabase, calls `auth.getSession()`, and invokes `acceptSession(session, 'INITIAL_SESSION')` (`sethiway-members.js` line 102) **before** `connect()` resolves and before `activeUserId` is set (`admin.html` line 473).
   - `acceptSession` calls `notify()`, dispatching `sethiway:member-change`. The listener in `admin.html` (lines 353–357) observes `nextUserId !== activeUserId` (`'owner-synthetic-1' !== undefined`) and invokes `refreshDashboard()` a second time, clearing the DOM twice and cancelling the first invocation at line 472.
2. **Unnecessary `sethiway_record_member_activity` RPC on the owner dashboard (`1` call)**
   - `sethiway-members.js` line 71 executes `client.rpc('sethiway_record_member_activity')` on `INITIAL_SESSION` even when `ownerView === true` (`admin.html`), despite owner activity being excluded from member counts.
3. **Strict serial request waterfall (`serialWaitOverheadMs = 1007.5 ms`)**
   - Measured timeline from navigation:
     - `sethiway_owner_metrics` RPC: `158.6 ms` → `558.8 ms`
     - `/api/admin/telemetry` fetch: `569.5 ms` → `1176.8 ms` (waits until `sethiway_owner_metrics` finishes, even though `members.session.access_token` is already available from `members.connect()` and `/api/admin/telemetry` independently authorises the Bearer token)
     - `checkServiceHealth()` (`pillar-jobs` + `openapi.json`): `1195.5 ms` → `1550.7 ms` (waits until `/api/admin/telemetry` finishes, even though health checks require neither owner metrics nor telemetry)
   - While `checkServiceHealth()` does run its two pings concurrently (`healthChecksConcurrentWithEachOther: true`), the three dashboard stages are strictly serialised.
4. **Telemetry failure strands Service Health at `"Waiting"`**
   - Because `checkServiceHealth()` sits on `admin.html` line 503 inside the `try` block after `await fetch('/api/admin/telemetry')`, an HTTP 503 telemetry failure jumps to `catch` (line 504) with `0` health pings issued. `#service-macro-label` and `#service-markets-label` stay at `Waiting` and `#service-health-updated` stays `Not checked yet`.
5. **Superseded telemetry fetches are not aborted**
   - Triggering a second `refreshDashboard()` while a slow `/api/admin/telemetry` request (`500 ms`) is in flight increments `refreshVersion` so stale data will not paint, but `abortedTelemetryRequests = 0` (`admin.html` line 492 only passes `AbortSignal.timeout(30000)` and does not abort superseded requests via a per-refresh `AbortController`).
6. **Manual refresh hides the entire dashboard (`hidesEntireDashboardWhileRefreshing: true`)**
   - Clicking `#refresh-btn` (`admin.html` lines 458–466) hides `#dashboard-screen`, displays `#loading-screen`, and resets all summary KPIs to `—` until both RPC and telemetry finish. On the positive side, `checkServiceHealth()` reuses its 5-minute `sessionStorage` cache on soft refresh (`healthMacroPings = 1`, `healthMarketsPings = 1` across initial load + manual refresh).

## 3. Render Bottlenecks & Reproducible Timings

### 3A. Chromium Render & CDP Performance Metrics

Measured as medians across 3 fresh page contexts per configuration (with offline Tailwind/Plotly stubs):

| Rows / table | Sign-ups | Viewport | Diagnostics | `renderMembership` (ms) | `renderDashboard` (ms) | Render + Paint (ms) | CDP Task (ms) | CDP Layout (ms) | CDP RecalcStyle (ms) | DOM nodes | JS Heap (MB) | Open `<details>` paint (ms) |
| ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 25 | 25 | 1440x900 | Closed | 0.5 | 13.3 | 16.9 | 24.05 | 4.19 | 1.62 | 1,284 | 2.08 | 20.6 |
| 250 | 250 | 1440x900 | Closed | 1.8 | 106.7 | 119.1 | 166.87 | 34.99 | 14.02 | 10,796 | 2.98 | 31.9 |
| 1,000 | 500 | 1440x900 | Closed | 2.7 | 419.6 | 472.2 | 608.68 | 135.64 | 44.29 | 40,421 | 10.19 | 119.1 |
| 3,000 | 500 | 1440x900 | Closed | 2.9 | 1,309.7 | 1,416.5 | 1,750.02 | 418.54 | 136.46 | 117,421 | 26.09 | 339.7 |
| 25 | 25 | 1440x900 | Open | 0.5 | 12.6 | 22.4 | 28.04 | 5.13 | 2.41 | 1,284 | 2.07 | — |
| 1,000 | 500 | 1440x900 | Open | 2.6 | 425.1 | 584.7 | 688.91 | 202.38 | 71.29 | 40,421 | 10.30 | — |
| 1,000 | 500 | 390x844 | Open | 2.6 | 526.0 | 722.7 | 880.67 | 314.27 | 74.86 | 40,421 | 10.30 | — |
| 1,000 | 500 | 320x568 | Open | 2.6 | 530.6 | 727.0 | 864.26 | 315.68 | 75.48 | 40,421 | 10.30 | — |

### 3B. Node.js Microbenchmark (`Intl.DateTimeFormat` & Unbounded Strings)

Measured with `node tests/sw100/bench_date_and_dom.cjs` (Node `v22.23.5`, median of 5 runs):

| Rows / table | Current uncached `toLocaleString`/`toLocaleTimeString` (ms) | Hoisted `Intl.DateTimeFormat` (ms) | Speed-up (hoisted) | Capped 50/25/50 + hoisted `Intl` (ms) | Speed-up (capped) | HTML string size (unbound → capped) |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 25 | 4.044 | 0.238 | 16.99× | 0.221 | 18.30× | 8,282 → 8,132 chars |
| 250 | 40.782 | 2.308 | 17.67× | 0.301 | 135.49× | 82,832 → 14,507 chars |
| 1,000 | 158.185 | 7.846 | 20.16× | 0.294 | 538.04× | 331,332 → 14,507 chars |
| 3,000 | 598.847 | 27.507 | 21.77× | 0.293 | 2,043.85× | 994,000 → 14,507 chars |

### 3C. Identified Render Root Causes

1. **Unbounded table rendering (`admin.html` lines 575–694)**
   - Despite UI subtitles stating `"Latest 50 browser sessions"` (line 186) and `"Last 25 Events"` (line 243), `renderDashboard()` renders every element of `recent_stock_loads`, `ticker_loads`, `recent_logs`, and `markowitz_logs` synchronously via `.map().join('')` and `innerHTML`. At 3,000 rows per table this generates **117,421 DOM nodes** and **26.09 MB JS heap**, freezing the main thread for **1.31 s** (`1.75 s` CDP task duration).
2. **Eager rendering inside closed `<details id="diagnostics">` (`admin.html` lines 111, 574–695)**
   - `<details id="diagnostics">` is closed by default, yet `renderDashboard()` eagerly constructs all 4 tables and calls `Plotly.newPlot` twice (`eagerPlotlyPlotsWhileDiagnosticsClosed = 2`). Opening `<details>` afterwards then triggers `Plotly.Plots.resize()` and a full table layout pass (`339.7 ms` at 3,000 rows).
3. **Uncached per-row `Intl.DateTimeFormat` creation (`admin.html` lines 579, 647, 670)**
   - Calling `new Date(...).toLocaleString('en-GB', options)` and `.toLocaleTimeString([], options)` inside `.map()` allocates a fresh `Intl.DateTimeFormat` on every row (`3 × N` allocations per render), costing **598.8 ms** at 3,000 rows in V8 alone (~20× slower than hoisted `Intl.DateTimeFormat` instances).
4. **Interleaved DOM writes and layout reads (`Plotly.newPlot` between `innerHTML` assignments)**
   - `renderDashboard()` populates `#stock-loads-body` and `#ticker-loads-body`, immediately invokes `Plotly.newPlot('chart-tickers', ...)` and `Plotly.newPlot('chart-projects', ...)` (which read container geometry, forcing style/layout flush), and then mutates `#recent-logs-body` and `#mkw-telemetry-body`.
5. **Render-blocking `<head>` scripts (`admin.html` lines 7–8)**
   - `cdn.tailwindcss.com` and `plotly-2.24.1.min.js` are loaded synchronously in `<head>` before auth is verified and before `#diagnostics` is ever opened. On live pages, Tailwind Play CDN also attaches a `MutationObserver` that scans newly inserted `innerHTML` classes on large table updates.

## 4. Prioritised Fixes

| Priority | Change | Target | Expected impact | Risk / notes |
| --- | --- | --- | --- | --- |
| **P0** | Cap/window table rows (`recent_stock_loads` → 50, `recent_logs` → 25, `ticker_loads` & `markowitz_logs` → 50 with a "Show more" control) and hoist shared `Intl.DateTimeFormat` instances | `admin.html` lines 574–695 | Cuts `renderDashboard` at 3,000 rows from `~1,310 ms` / `117k` nodes to `<20 ms` / `~2k` nodes; eliminates ~20× date formatting penalty | Low risk; matches existing UI subtitles (`Last 25 Events`, `Latest 50 browser sessions`) |
| **P0** | Run `sethiway_owner_metrics`, `/api/admin/telemetry`, and `checkServiceHealth()` in parallel after `members.connect()`, and move `checkServiceHealth()` out of telemetry's `try` block | `admin.html` lines 470–504 | Saves ~`1,008 ms` serial wait in slow-response case; prevents telemetry outages from stranding Service Health at `Waiting` | Low risk; preserves Bearer-token auth on `/api/admin/telemetry` and `sethiway_owner_metrics` RPC gating for member panel |
| **P0** | Set `activeUserId` / guard in-flight `refreshDashboard()` before `members.connect()` resolves so `INITIAL_SESSION` does not re-trigger `refreshDashboard()`, and abort superseded `/api/admin/telemetry` fetches via an `AbortController` tied to `refreshVersion` | `admin.html` lines 353–358, 448–493 | Eliminates duplicate initial `refreshDashboard()` call and cancels stale background telemetry transfers | Low risk; preserves `sethiway:member-change` account switching |
| **P1** | Defer building diagnostics tables and `Plotly.newPlot` until `<details id="diagnostics">` is opened, and use `Plotly.react` on refreshes while keeping `#dashboard-screen` visible with an inline refreshing indicator | `admin.html` lines 343–352, 458–466, 554–696 | Eliminates hidden diagnostics work on initial load and avoids blanking the whole dashboard during manual refresh | Medium risk; reconcile with SW-93 and SW-95 before merging `admin.html` |
| **P2** | Skip `sethiway_record_member_activity` RPC when `ownerView === true`, and load Plotly lazily (or `defer` + on-demand) alongside pre-built CSS instead of `cdn.tailwindcss.com` | `sethiway-members.js` line 71; `admin.html` lines 7–8 | Removes 1 redundant RPC per admin session and avoids ~3.5 MB eager Plotly parse + runtime Tailwind JIT scans | Coordinate `sethiway-members.js` and build CSS across shared pages |

## 5. Untested Behaviour & Limitations

- **Tailwind Play CDN runtime CSS scanning**: `https://cdn.tailwindcss.com` was stubbed offline; live JIT `MutationObserver` overhead when inserting thousands of `<tr>` nodes with Tailwind utility classes is not included in the Chromium timings above, so live large-table freezes will be **worse** than the stubbed `1.31 s` measurement.
- **Full Plotly 2.24.1 bundle**: `plotly-2.24.1.min.js` was replaced with a lightweight SVG stub; live Plotly script parse time and full SVG/Canvas layout cost are not included.
- **Live Supabase / Render network & mobile CSS overflow**: No live credentials, production telemetry, or real network latency/jitter were tested, and viewport overflow under real Tailwind styling was not assessed because Tailwind was stubbed.
