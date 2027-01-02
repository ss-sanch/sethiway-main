# SW-66 Progress Handover

## SW-66 · Standalone Google and Microsoft (Outlook.com) sign-in preview

- **ID:** SW-66
- **Owner:** Gemini via Antigravity
- **Status:** SUBMITTED (standalone synthetic preview only; owner visual approval and provider verification required before any integration)
- **Output branch:** `gemini/sw-66-sign-in`
- **Pinned base SHA:** `fdabe2de594db3ba6095fb84b1d073258c5cca7e`
- **Read-only UI/auth reference SHA:** `a49cb8e5579a5a9108cdddc4b15bb102f12e7bcb` (`account.html`, `sethiway-account.js`, `sethiway-members.js`, `home.css`, `appearance.css`, `visual.css`, `sethiway-header.css`)

### Allowed paths modified

- `tests/sw66/auth-preview.js` — pure offline PKCE OAuth state machine, redirect allowlist validator, client secret guard, provider verification gate and synthetic member/watchlist fixtures.
- `tests/sw66/index.html` — standalone offline mock of the current `account.html` screen with Google and Microsoft (Outlook.com, Hotmail and work accounts) buttons alongside email sign-in and password recovery.
- `tests/sw66/preview.css` — standalone Light and Dark theme styles aligned with SethiWay tokens across 320, 390 and 1440 CSS pixels.
- `tests/sw66/app.js` — offline UI controller for the standalone preview, keyboard/theme controls, mock OAuth consent/cancellation modal and workspace preservation checks.
- `tests/sw66/PROVIDER-SETUP.md` — required Google Cloud OAuth 2.0, Microsoft Entra ID (`common` tenant / Supabase `azure` provider), Supabase PKCE redirect allowlist, duplicate-email policy and secret handling documentation.
- `tests/sw66/test_sw66_unit.mjs` — Node.js unit test suite.
- `tests/sw66/test_sw66_browser.py` — offline Playwright Chromium test suite.
- `PROGRESS.md` — this handover record.

No runtime files, production pages, workflows, secrets or accounts were modified.

### Behaviour verified in the standalone preview

1. **Provider verification gate & zero client secrets:**
   - Google and Microsoft buttons render disabled by default (`disabled`), with a clear verification notice, while email sign-in and `Forgot password?` recovery remain enabled and usable.
   - `validateClientConfig` rejects any client secret property (`clientSecret`, `client_secret`, `service_role_key`, `private_key`).
2. **Redirect allowlist:**
   - `validateRedirectUrl` permits `https://sethiway.com/account.html`, `https://www.sethiway.com/account.html`, and local loopback `account.html` targets (`localhost`, `127.0.0.1`, `[::1]`).
   - Rejects external hosts, non-HTTPS production origins, userinfo URLs (`user@host`), scheme-relative `//` URLs, `javascript:`/`data:` URIs and non-account paths.
3. **Cancellation & replay protection:**
   - Cancelling at the mock provider (`error=access_denied`) clears single-use PKCE state, creates zero member accounts, creates zero sessions, preserves guest watchlist tickers (`MSFT`, `VWRP.L`), displays a UK English message, and leaves email sign-in usable.
   - Replaying a consumed PKCE `state` is rejected safely.
4. **Google & Microsoft (including Outlook.com) member identity preservation:**
   - Returning Google (`sam.patel@gmail.com`) and Microsoft/Outlook.com (`alex.taylor@outlook.com`) synthetic users resolve to their existing `user.id` and preserve saved watchlists and paper portfolios.
   - New Google (`priya.shah@gmail.com`) and Microsoft/Outlook.com (`liam.evans@outlook.com`) users create distinct member identities and can import guest watchlist tickers without duplicates.
5. **Duplicate email protection:**
   - Tested under both policies: `require_existing_signin` (blocks unlinked collision, creates zero duplicate accounts, directs user to existing sign-in method) and `verified_link` (resolves to the same existing `user.id`, preserves existing watchlist and portfolio).
6. **Sign-out & password recovery:**
   - OAuth provider buttons hide cleanly in `recovery` and `invite` modes; `Forgot password?` validates `redirectTo`, updates password cleanly and `Sign out` clears active session state.

### Tests run and results

1. `node --test tests/sw66/test_sw66_unit.mjs`
   - **Result:** 7/7 tests passed (`pass 7`, `fail 0`).
   - **Coverage:** Secret rejection and default disabled gate; unverified OAuth block with working email sign-in; redirect allowlist positive and negative URLs; cancellation (`access_denied`) creating zero accounts and replay rejection; new/existing Google and Microsoft (`@outlook.com`) identity and guest import; duplicate email conflict and verified linking; password reset, recovery and sign-out.
2. `python3 tests/sw66/test_sw66_browser.py`
   - **Result:** Passed (Chromium headless via `/usr/bin/google-chrome`, all external requests intercepted and aborted).
   - **Coverage:**
     - Zero external requests, zero console errors, zero uncaught page errors.
     - Light and Dark themes across `320`, `390` and `1440` CSS pixels (both default unverified and mock-verified states): zero horizontal overflow (`scrollWidth <= innerWidth`), zero clipped or overlapping controls, computed text/button contrast `>= 4.5:1`.
     - Keyboard navigation (`Enter` / `Escape` on appearance menu), default unverified provider gate, `Forgot password?` flow, email sign-in, `Sign out`, mock cancellation (`0` accounts created), disallowed redirect rejection, existing Outlook.com user preservation, new Google user + guest import, duplicate email conflict & verified link, and 320px signed-in workspace overflow check.

### Untested areas and limitations

- Live Supabase Auth OAuth round-trips against real Google Cloud and Microsoft Entra ID tenants are **untested** and intentionally out of scope (offline synthetic fixtures only).
- Real email delivery, real `sethiway_member_watchlist` / `sethiway_member_workspace` RLS policies, and cross-tab storage synchronisation against live Supabase tokens are untested here.
- `account.html`, `sethiway-account.js` and `sethiway-members.js` on `main` (`a49cb8e5579a5a9108cdddc4b15bb102f12e7bcb`) have diverged from this branch's base (`fdabe2de594db3ba6095fb84b1d073258c5cca7e`); fresh compatibility reconciliation and owner visual approval are required before any integration.

### Preview steps

Run a local static server from the repository root (offline, no credentials required):

```bash
python3 -m http.server 8080 --directory tests/sw66
```

Then open:
- Default unverified gate (Light): `http://localhost:8080/index.html`
- Interactive mock OAuth preview (Light): `http://localhost:8080/index.html?mockProviders=verified`
- Interactive mock OAuth preview (Dark): `http://localhost:8080/index.html?mockProviders=verified&theme=dark`

Automated verification commands from the repository root:

```bash
node --test tests/sw66/test_sw66_unit.mjs
python3 tests/sw66/test_sw66_browser.py
```
