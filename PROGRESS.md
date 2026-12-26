# SW-63 Progress · Independent Quote Reliability & Freshness Audit of SW-36

## SW-63 · SUBMITTED

- **ID:** SW-63
- **Status:** `SUBMITTED`
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-63-stock-freshness`
- **Pinned base SHA:** `fdabe2de594db3ba6095fb84b1d073258c5cca7e` (`main`)
- **Submitted SW-36 SHA audited:** `d8c605dfcfa6859db9e18ec3a4e01db0f81af0bd` (`gemini/sw-36-stock-refresh`, base `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`)
- **Management ref read:** `overnight/sethiway-pilot` at `292c6b73fb008c6f8a3f37f8fb82b08c37307c70`
- **Scope:** `tests/sw63/` and `PROGRESS.md` only. Zero application file edits and no duplicate SW-36 implementation. Test harnesses read git blobs directly from `d8c605d`, `a3079e0` and `fdabe2d` via `git show`.
- **Changed paths:**
  - `tests/sw63/fixtures/stock_freshness_fixtures.json`
  - `tests/sw63/test_sw63_logic.cjs`
  - `tests/sw63/test_sw63_stock_freshness.py`
  - `tests/sw63/results/node-audit.json`
  - `tests/sw63/results/browser-audit.json`
  - `PROGRESS.md`

### Independent re-verification of SW-36's own suite

Extracted `d8c605dfcfa6859db9e18ec3a4e01db0f81af0bd` cleanly into a private scratch directory (outside this repo) and re-ran SW-36's submitted checks with Chromium (`/opt/ms-playwright/chromium-1255/chrome-linux64/chrome`):

- `node tests/sw36/test_sw36_refresh_logic.cjs` — **12/12 PASS, 0 failed**.
- `python3 tests/sw36/test_sw36_stock_refresh.py --mode verify --executable-path /opt/ms-playwright/chromium-1255/chrome-linux64/chrome` — **10/10 PASS, 0 failed** (including cold waterfall `first_usable=672 ms`, `fresh_quote=687 ms`, `full=1044 ms`, `q_disp=293 ms`, `chart_calls=1`; hanging wake probe `fresh_quote=532 ms`; outage → Retry recovery `retry_fresh_quote=348 ms`, `retry_counts={'runtime_status': 0, 'quote': 1, 'stock': 1, 'chart': 1, 'pillar_rates': 1}`).

All timings in SW-36's suite and SW-63's audit are **simulated offline fixture timings** against local intercepted routes on a fixed clock (**Saturday 26 December 2026, 14:00 UTC**, Boxing Day — latest completed US/UK trading day is Thursday **24 December 2026**).

### Live quote vs historical chart vs cached analysis audit (`MSFT`, `AAPL`, `NVDA`, `AZN.L`)

| Ticker / Path | Live Quote (`/api/quote/{t}`) | Historical Chart (`/api/chart/{t}`) | Cached Analysis (`/api/stock/{t}` & Supabase snapshot) | Observed SW-36 behaviour (`d8c605d`) |
| --- | --- | --- | --- | --- |
| `MSFT` (1440 px, cold parallel) | `26 Dec 13:59 UTC` `$432.10` (`245 ms`, dispatched `62 ms`) | `2026-12-24` close `430.5` (`381 ms`, `+12.70%`) | Snapshot `20 Dec` `$408.50` (`1,200 ms`); `/api/stock` cached `20 Dec` `$408.50` (`711 ms`) | **PASS** parallel dispatch while `/api/runtime/status` hangs `9.5 s`. Live quote preserved (`price-live-partial`). **Gaps:** chart & period pill carry no `24 Dec 2026` close-date caption; chip says `analytics unavailable` while banner says `detailed analytics are cached`; `Insights & stats` mixes cached `Market cap $3.04T` and `TTM P/E 31.20` with live-computed `Forward P/E 30.01` (`$432.10 / $14.40`). |
| `MSFT` (1440 px, inverse race) | `26 Dec 13:59 UTC` `$432.10` (`550 ms`) | `2026-12-24` close `430.5` (`250 ms`) | `/api/stock` cached `20 Dec` `$408.50` (`150 ms`, `is_cached: true`) | **GAP (P1):** `quoteHydrationPromise` line 2278 returns early once `fullAnalysisReady` is true, discarding arriving live `$432.10` and leaving `$408.50` (`cached-complete`, no warning banner, no Retry button). |
| `AAPL` (390 px, repeat visit) | `26 Dec 13:58 UTC` `$248.60` (v1), server advances to `$251.10` (v2) | `2026-12-24` close `248.1` | Repeat `/api/stock/AAPL` served from `sethistock-ui-stability.js` 120 s memory cache | **GAP (P1):** `aapl_stock_network_hits=1` across `AAPL → NVDA → AAPL`; replayed response has no `is_cached`/`X-SethiStock-Client-Cache` marker so UI labels stale replay **`Live · 26 Dec 2026, 13:58 UTC`** without Retry. (`cache: 'no-store'` on Retry fetches v2 `$251.10`.) |
| `NVDA` (390 px, older cache, clock, `source=stale`) | `503` (A); future `2099-01-01T00:00:00Z` (B); `source: "stale"` (C) | `_meta.served_from_cache: true`, `2026-12-18` close `138.0` | Snapshot `24 Dec` `$142.30` vs older cached `/api/stock` `18 Dec` `$136.40` (A); `2026-02-31` (B); `source: "stale"`, `change: "N/A"` (C) | **GAPS (P1):** (A) older cached `/api/stock` (`$136.40`, `18 Dec`) overwrites newer snapshot (`$142.30`, `24 Dec`) with no warning banner; (B) future `2099` renders `Live price · 01 Jan 2099, 00:00 UTC`, and impossible `2026-02-31` rolls over to `Live · 03 Mar 2026, 10:00 UTC`; (C) `source: "stale"` renders green **`Live · 18 Dec 2026, 16:30 UTC`** (8 days old!) and coerces `"N/A"` change to green **`$0.00 / 0.00%`**. Cached chart is stored as `{ isLive: true }` with no stale badge. |
| `AZN.L` (320 / 390 / 1440 px, UK LSE) | `24 Dec 16:35 UTC` `11420.0`, `currency: "GBp"`, `_meta.source: "delayed"` | `2026-12-24` close `11420.0` (pence) | `AZN.L` analysis + peer `HSBA.L` (`745.2` GBp) | **GAP (P0):** Routing succeeds cleanly (`/api/quote/AZN.L`, `/api/stock/AZN.L`, `/api/chart/AZN.L`, `/api/peers?tickers=HSBA.L`), zero duplicate requests. **However**, `sethistock.html` hardcodes `$` across snapshot, quote, analysis, `stat-eps-pair` and peer table: renders **`$11420.00`**, **`+$180.00`**, **`$4.60 | $5.10`**, and peer **`$745.20`** (wrong currency symbol and 100× GBp/GBP unit mismatch). `_meta.source: "delayed"` renders green **`LIVE · 24 DEC 2026, 16:35 UTC`**. Document overflow `29 px` at `320×700` (`6 px` at `390` and `1440`, stub CSS). |
| `GOOG → GOOGL` & `NVDA` Retry (320 px) | Canonical `GOOGL` returned for `GOOG` request | `/api/chart/GOOG` completes after quote updates `state.ticker` | Outage (`503`) → keyboard `Enter` on `Retry NVDA` | **GAP (P2):** `fetchChart` line 2968 checks `ticker !== state.ticker`, silently dropping the `GOOG` chart after `GOOGL` canonicalisation. Unconditional `/api/runtime/status` fires on page load (`idle_probe=1`). Keyboard `Enter` Retry recovers `NVDA` (`unavailable` → `$142.30`), though bare `Live` omits quote time when `analysis_payload` lacks `quote_updated_at`. |
| `main` (`fdabe2d`) comparison (1440 px) | Blocked (`0` calls) | Blocked (`0` calls) | Snapshot `$408.50` (`20 Dec`) | **CONFIRMED:** Current `main` does not yet contain SW-36. A hanging `9.0 s` `/api/runtime/status` probe blocks `/api/quote`, `/api/stock` and `/api/chart` completely (`api_calls={'quote': 0, 'stock': 0, 'chart': 0}`). |

### Confirmed client & contract gaps (from Node + Chromium evidence)

- **P0 · `uk_ticker_currency_hardcoded_usd_ignores_gbp_pence`** (`sethistock.html` lines 1442, 1478, 1543, 1548, 2317, 2321, 2409, 2414, 2687): Hardcoded `$` formatting ignores `currency` (`GBp` / `GBP` / `EUR`) and `exchange` (`LSE`). Fix requires agreeing the API currency/unit contract and formatting pence (`p`) vs pounds (`£`) consistently across headline, change, EPS, Net Cash and peers (plus chart axis unit).
- **P1 · `msft_inverse_race_fast_cached_analysis_drops_live_quote`** (`sethistock.html` line 2278): Returning early on `fullAnalysisReady` drops live `/api/quote` responses when cached `/api/stock` finishes first. Allow a later live quote to upgrade a `cached-complete` result (re-running DCF/status/banner cleanly) without reverting `live`.
- **P1 · `repeat_cache_replay_lacks_cached_marker`** (`sethistock-ui-stability.js` lines 279–286): Replaying in-memory `/api/stock` hits (120 s TTL) returns HTTP 200 with no cached marker header or flag, causing `sethistock.html` to display `Live`. Add a marker (e.g. `X-SethiStock-Client-Cache: hit` or `served_from_cache: true`) and inspect it before rendering `Live`.
- **P1 · `isCachedOrStalePayload_misses_stale_fallback_delayed_and_old_ts`** (`sethistock.html` lines 985–1004; `sethistock-ui-stability.js` lines 299–315): Misses `source: "stale"`, `source: "fallback"`, `source: "delayed"`, `delayed: true`, and unflagged old timestamps (e.g. 8-day-old `2026-12-18` on `2026-12-26`).
- **P1 · `clock_guards_missing_future_and_invalid_calendar_dates`** (`sethistock.html` lines 924–966): SW-36 lacks SW-25 (`529e85f`) clock guards; `2099-01-01T00:00:00Z` displays `Live`, and `2026-02-31T10:00:00Z` rolls over to `03 Mar 2026`.
- **P1 · `older_cached_analysis_overwrites_newer_cached_snapshot`** (`sethistock.html` line 1081): Compare valid timestamps even when both snapshot and `/api/stock` are cached (`!priorQuoteState?.isCached` skips protection for newer cached snapshots).
- **P1 · `fetchChart_marks_cached_and_historical_charts_as_live_and_drops_alias`** (`sethistock.html` lines 2968, 2978): Always marks `/api/chart` payloads `{ isLive: true }` without checking `_meta`/cache/date flags, displays no last-bar close date beside live price, and drops the chart when `state.ticker` canonicalises (`GOOG → GOOGL`).
- **P1 · Mixed snapshot ratios & contradictory partial copy** (observed visually in `msft_cold_parallel_1440.png`): Status chip displays `analytics unavailable` while banner says `detailed analytics are cached`; `Insights & stats` pairs cached `Market cap $3.04T` and `TTM P/E 31.20` with live-recomputed `Forward P/E 30.01`.
- **P2 · `non_finite_change_coerced_to_zero_and_styled_positive`** (`sethistock.html` lines 1090, 1106, 2415–2420): `"N/A"` / `NaN` / `null` coerce to `0`, rendering green `$0.00 / 0.00%`.
- **P2 · `wrapper_stacking_timeout_copy_wake_probe_and_research_cache`** (`sethistock.html` lines 1695, 1750, 3435; `sethiway-history.js` lines 71–112): `fetchJsonWithDeadline` prints `"Detailed analytics exceeded the Ns budget."` even for `/api/quote` and `/api/chart`; `sethiway-history.js` retains a 50 s outer wrapper only on `/api/stock/`; `/api/runtime/status` fires unconditionally on page open; `sharedResearchPromises` is not cleared on Retry; bare `Live` omits quote timestamp when `analysis_payload` lacks `quote_updated_at`.

### Provider & route evidence (static client + intercepted traces)

Three external provider hosts are called by `sethistock.html` and companion modules (recorded in `tests/sw63/results/browser-audit.json`):

1. **`sethistock-api.onrender.com`** (Render Python backend): `/api/runtime/status`, `/api/quote/{ticker}`, `/api/stock/{ticker}`, `/api/chart/{ticker}?period=...&interval=...`, `/api/peers?tickers=...`, `/api/research/{ticker}`, `/api/sec/{ticker}/fundamentals/series`, `/api/telemetry/log`, `/api/telemetry/sethistock-load`.
2. **`gqqftksplktxfrilltsx.supabase.co`** (Supabase REST): `/rest/v1/sethistock_public_snapshots` (queried with `select=ticker,analysis_payload,quote_payload,chart_payload,analysis_updated_at,quote_updated_at,chart_updated_at,updated_at&limit=1`).
3. **`sethimacro.onrender.com`** (second Render service): `/api/pillar-rates` (DCF calibration).

`privacy.html` and `terms.html` identify external market data "API providers" generically; the actual upstream vendor behind `sethistock-api.onrender.com` is **not declared in this repository**.

### Backend follow-up (separate from client SW-36)

These cannot be verified or fixed from static frontend code alone and require separate backend inspection/tickets on `sethistock-api.onrender.com` / Supabase:

1. **Upstream vendor, latency & cold starts:** Measure real cold-start times, worker concurrency, rate limits and upstream failures for `/api/quote`, `/api/stock`, `/api/chart` and `/api/peers` across `MSFT`, `AAPL`, `NVDA` and UK LSE tickers (`AZN.L`, `HSBA.L`, `SHEL.L`).
2. **Explicit freshness & provenance contract:** Confirm every `/api/quote`, `/api/stock`, `/api/chart` and Supabase snapshot row emits explicit `currency` (`USD`/`GBP`/`GBp`), `exchange`, `source` (`live`/`delayed`/`cache`/`snapshot`/`stale`/`fallback`), `served_from_cache`, `is_stale`, `quote_updated_at`, `chart_last_bar_date`, and HTTP `Cache-Control` headers.
3. **UK LSE unit normalisation:** Decide server-side whether `.L` tickers return `GBp` (pence) or `GBP` (pounds), ensure `current_price`, `change`, `eps`, `chart.closes` and peer rows use matching units, and do not mix currencies inside `Market cap` vs `EPS` / DCF inputs.
4. **Canonical ticker alias & snapshot freshness:** Ensure `/api/chart/{alias}` echoes/normalises canonical tickers (e.g. `GOOG` / `GOOGL`), and check why `sethistock_public_snapshots` rows or `/api/stock` caches can lag behind completed trading sessions.
5. **Unnecessary secondary wake:** Confirm whether `/api/runtime/status` is still needed on initial guest page open and whether `sethimacro.onrender.com/api/pillar-rates` should be cached or proxied to avoid waking a second Render service.

### Integration & overlap check with `main` (`fdabe2d`)

- Read-only `git merge-file -p` check of `sethistock.html` across `a3079e0` (SW-36 base), `d8c605d` (SW-36 head) and `fdabe2d` (`main`) exited **`0`** (no text conflicts). `sethistock-ui-stability.js` and `sethistock-financial-history.js` are unchanged on `main` since `a3079e0`.
- `main` (`fdabe2d`) adds `appearance.js`/`appearance.css` and `home-nav.js`/`home-nav.css`, which SW-36 does not contain. Under the stubbed DOM check on `main`, `main` logged `page_errors=["Cannot set properties of null (setting 'hidden')"]` (outside SW-36; recheck with full DOM on integration).
- Pending branches `SW-24`, `SW-25`, `SW-31`, `SW-38`, `SW-39`, `SW-40` and `SW-41` also edit `sethistock.html`. Reconcile **SW-25 clock guards** and **SW-63 P0/P1 fixes** together before any release.

### Checks run and actual results

All tests used local synthetic fixtures and intercepted routes only (no live requests, no credentials, no secrets).

1. `node --check tests/sw63/test_sw63_logic.cjs` — **PASS** (exit 0).
2. `python3 -m py_compile tests/sw63/test_sw63_stock_freshness.py` — **PASS** (exit 0).
3. `node tests/sw63/test_sw63_logic.cjs --json-out tests/sw63/results/node-audit.json` — **PASS** (exit 0; **6 verified passes, 9 confirmed gaps**).
4. `python3 tests/sw63/test_sw63_stock_freshness.py --executable-path /opt/ms-playwright/chromium-1255/chrome-linux64/chrome --json-out tests/sw63/results/browser-audit.json --screenshots <private-dir>` — **PASS** (exit 0; **2 verified passes, 5 confirmed gaps, 0 unexpected**; zero `page_errors` on all SW-36 scenarios; one harmless Playwright `Task was destroyed but it is pending!` shutdown message from the cancelled route task).
5. Visually inspected private screenshots (outside repo, not committed): `msft_cold_parallel_1440.png`, `azn_l_uk_ticker_320.png` and `nvda_stale_source_390.png`. Confirmed `$11420.00` / `+$180.00` under green `LIVE · 24 DEC 2026, 16:35 UTC` on `AZN.L`, green `LIVE · 18 DEC 2026, 16:30 UTC` with `$0.00 / 0.00%` on `NVDA`, and contradictory `analytics unavailable` vs `detailed analytics are cached` plus mixed `P/E 31.20 | 30.01` on `MSFT`.
6. Independent re-run of SW-36's own suite from `d8c605d` archive: **12/12 Node PASS**, **10/10 Chromium PASS**.
7. Read-only `git merge-file -p` on `sethistock.html` (`fdabe2d`, `a3079e0`, `d8c605d`): **`MERGE_EXIT=0`**.

### Limitations and untested areas

- **No live backend or provider testing:** Real Render cold-start latency, upstream quote providers, actual HTTP headers, CORS, UK ticker live payloads and real Supabase rows/RLS remain **untested** offline.
- **Offline asset substitutes:** `cdn.tailwindcss.com` (minimal CSS stub injected via JS to match `<script src=...>`), `cdn.plot.ly/plotly-2.27.0.min.js` (trace-recording JS stub), Google Fonts and `cdn.jsdelivr.net` were stubbed locally. Real Tailwind layout, webfonts and native Plotly `2.27.0` rendering remain **unverified** (`SW-06` / `SW-14`). Stub CSS `docOverflowPx` measured `6 px` at `390`/`1440 px` and `29 px` at `320 px` for `AZN.L`.
- **Untested environments:** Real Safari/iOS, Firefox, authenticated member sessions and blocked `localStorage` (`SW-18`).
- **No deployment, merge or app edits:** Isolated audit branch `gemini/sw-63-stock-freshness` only (`tests/sw63/` and `PROGRESS.md`).

### Preview and reproduction steps (local only)

```bash
node --check tests/sw63/test_sw63_logic.cjs
python3 -m py_compile tests/sw63/test_sw63_stock_freshness.py
node tests/sw63/test_sw63_logic.cjs --json-out /tmp/sw63-node.json
python3 tests/sw63/test_sw63_stock_freshness.py --executable-path /opt/ms-playwright/chromium-1255/chrome-linux64/chrome --json-out /tmp/sw63-browser.json
```

(Pass `--strict-gaps` to `test_sw63_logic.cjs` to exit `1` while confirmed SW-36 gaps remain open, or `--screenshots <private-dir>` to the Python script to capture private PNGs outside the repository.)
