# SW-96 · Minimal Failing Cases (`admin.html` Refresh & Retry)

Baseline tested: `gemini/sw-96-admin-load` at `b0190407e803d69a17f5373f38a83bf690a35342`.  
Test runner: `python3 tests/sw96/test_sw96_admin_load.py /usr/bin/google-chrome` (pass `--strict` to exit `1` on baseline findings).

All cases run completely offline with mocked `SethiWayMembers` owner responses, synthetic telemetry JSON, intercepted `Service Health` endpoints, and stubbed `Plotly` and Tailwind `.hidden` CSS.

---

## Passing Behaviours Verified

1. **Overlapping `refreshDashboard()` telemetry fetches (`refreshVersion` guard, `admin.html:449,493,499,505,513`)**
   - When an earlier `/api/admin/telemetry` request resolves late with stale metrics (`total_events: 111`, `OLD1`) or fails late with HTTP `503` after a newer refresh (`owner-2` / `owner-3`) has completed, the stale response is discarded and neither overwrites the newer metrics nor raises the error banner.
2. **Overlapping `sethiway_owner_metrics` RPC calls (`admin.html:476`)**
   - A late stale RPC payload or late `42501` error from an earlier refresh does not overwrite newer owner counts/sign-ups or switch `#dashboard-screen` to `#error-screen`.
3. **Overlapping `SethiWayMembers.connect()` calls (`admin.html:472`)**
   - A late rejection from an earlier `connect()` call does not replace a newer completed refresh.
4. **Telemetry `503` / network abort retry via `Refresh Data` (`#refresh-btn`)**
   - When `sethiway_owner_metrics` succeeds and `/api/admin/telemetry` fails (`503` or network abort), `#admin-telemetry-status` displays `"Service diagnostics are temporarily unavailable."`, `#refresh-btn` is re-enabled (`Refresh Data`), and activating it with mouse or keyboard (`Enter`) recovers when the backend returns `200 OK` (verified at `390px` and `1440px`).
5. **Service Health `503` / network abort retry via `Recheck` (`#service-health-recheck`)**
   - When `Service Health` pings fail, clicking or pressing `Enter` on `#service-health-recheck` (`checkServiceHealth(true)`) bypasses the cache and recovers to `Operational` when backends return `200 OK`.

---

## Minimal Failing Cases

### F1 · Overlapping `checkServiceHealth()` overwrites newer `Operational` results with stale `Unavailable`

- **Location**: `admin.html:417-446` (`checkServiceHealth`), `admin.html:503` (`refreshDashboard` calls `checkServiceHealth()` without `await` or request versioning).
- **Minimal reproduction**:
  1. Load `admin.html` as an authenticated owner with empty `sessionStorage`.
  2. Initial `refreshDashboard()` finishes telemetry and starts `checkServiceHealth()` #1 (`macro` and `markets` pings pending). `#refresh-btn` is immediately re-enabled because `checkServiceHealth()` is not awaited.
  3. Click `#refresh-btn` while #1's pings are still in flight. Refresh #2 finishes telemetry and starts `checkServiceHealth()` #2, which resolves first with `200 OK` (`Operational` for both services).
  4. Release #1's earlier pings with `503`.
- **Actual**: Late check #1 overwrites `#service-macro-label` and `#service-markets-label` from `Operational` back to `Unavailable`, replaces `#service-health-updated`, and overwrites `sessionStorage['sethiwayAdminServiceHealth']` with `{ macro: 'down', markets: 'down' }`.
- **Expected**: `checkServiceHealth()` should track a monotonic sequence token (mirroring `refreshVersion`) and discard stale responses/cache writes and button state changes when a newer health check has started.

### F2 · Failed telemetry refresh clears prior loaded diagnostics before the request completes

- **Location**: `admin.html:458-466` (`refreshDashboard`).
- **Minimal reproduction**:
  1. Load `admin.html` successfully (`total_events: 250`, `summary-ticker: MSFT`, `#admin-telemetry` visible).
  2. Click `#refresh-btn` and return `503` from `/api/admin/telemetry`.
- **Actual**: Before awaiting the network response, `refreshDashboard()` resets `#total-events`, `#summary-ticker`, `#summary-load`, and `#summary-samples` to `'—'` and hides `#admin-telemetry`. On failure, `#admin-telemetry-status` shows `"Service diagnostics are temporarily unavailable."` with all previous telemetry cleared.
- **Expected**: Keep or restore known-good diagnostics with a clear stale/failure notice (or separate initial load reset from refresh) and provide an inline retry control beside the error banner.

### F3 · Transient `sethiway_owner_metrics` error shows `#error-screen` with no retry button

- **Location**: `admin.html:20-30` (`#error-screen`), `admin.html:477-480`.
- **Minimal reproduction**:
  1. Load `admin.html` with a valid owner session (`members.connect()` succeeds).
  2. Return a non-`42501` transient error from `client.rpc('sethiway_owner_metrics')` (e.g. `{ data: null, error: { code: '500', message: 'Upstream timeout' } }`).
- **Actual**: `accessDenied('Owner access could not be checked. Please try again.')` hides `#dashboard-screen` (and `#refresh-btn`) and shows `#error-screen` under the `"Access Denied"` heading with only `Owner sign in` and `Return to Hub` links and zero retry buttons (`#error-screen button` count is `0` at `320px` and `1440px`).
- **Expected**: Provide an in-page retry button on `#error-screen` for transient check failures so the owner can invoke `refreshDashboard()` without reloading the page.

### F4 · Rejected `SethiWayMembers.connect()` or `rpc()` throw lacks an in-page retry path

- **Location**: `admin.html:20-30`, `admin.html:504-511`.
- **Minimal reproduction**:
  1. Load `admin.html` with `members.connect()` rejecting (e.g. transient account script/session fetch error).
- **Actual**: `ownerAuthenticated` is `false`, so `catch` calls `accessDenied('Dashboard access could not be verified. Please sign in again.')` and shows `#error-screen` with no retry button (`0` buttons).
- **Expected**: Offer an in-page retry button alongside sign-in/hub links when verification fails transiently.

### F5 · `Refresh Data` reuses cached `Unavailable` Service Health failures for 5 minutes

- **Location**: `admin.html:400-408, 417-441, 503`.
- **Minimal reproduction**:
  1. Load `admin.html` when `macro` returns `503` and `markets` aborts; both render `Unavailable` and `checkServiceHealth()` writes `{ macro: 'down', markets: 'down' }` into `sessionStorage`.
  2. Recover both backends to `200 OK`, then click `#refresh-btn` (`Refresh Data`).
- **Actual**: `refreshDashboard()` calls `checkServiceHealth()` (`force = false`), which reads the cached `'down'` results from `sessionStorage` and makes zero ping requests, keeping `Unavailable` displayed until the owner separately clicks `#service-health-recheck` (`Recheck`) or 5 minutes pass.
- **Expected**: Either avoid caching `'down'` results for 5 minutes or pass `force = true` (or invalidate failed cache entries) on explicit `Refresh Data` clicks.
