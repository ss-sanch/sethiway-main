# SW-66 Provider Registration and Secure Configuration Guide

This document sets out the provider registrations, Supabase Auth configuration and security controls required before enabling Google and Microsoft (including Outlook.com) sign-in in production.

**Status:** Standalone offline preview only. No live provider registrations, credentials, client secrets or runtime edits are included in `tests/sw66/`.

## 1. Non-negotiable security rules

- **Zero client secrets in the repository:** Only the Supabase project URL and publishable key belong in `sethiway-members.js`. OAuth client secrets must be stored exclusively in the Supabase Auth provider settings (server-side).
- **Keep buttons disabled until verified:** Do not enable or render active Google or Microsoft buttons in `account.html` until both providers are registered, redirect allowlists are verified, duplicate-email behaviour is tested on staging, and the owner approves the UI preview.
- **Keep PKCE enabled:** Preserve `flowType: 'pkce'` in `sethiway-members.js` so authorisation codes are exchanged rather than exposing tokens in URL fragments.
- **Preserve existing email sign-in:** Email and password sign-in, password reset (`resetPasswordForEmail`), invite acceptance (`verifyOtp` with `type: 'invite'`) and recovery password updates (`updateUser`) must remain fully functional alongside OAuth providers.

## 2. Supabase Auth URL and redirect allowlist

In the Supabase Dashboard under **Authentication → URL Configuration**:

- **Site URL:** `https://sethiway.com`
- **Additional Redirect URLs (exact allowlist — no open wildcards):**
  - `https://sethiway.com/account.html`
  - `https://www.sethiway.com/account.html`
  - `http://localhost:8000/account.html` (local development only, or scoped local loopback ports)
  - `http://127.0.0.1:8000/account.html` (local development only)
- **Client guard:** Any `redirectTo` passed to `signInWithOAuth` or `resetPasswordForEmail` must be validated against the allowlist (`sethiway.com`, `www.sethiway.com`, `localhost`, `127.0.0.1`, `[::1]`) and target `account.html` over `https:` (except loopback). Reject protocol-relative (`//`), `javascript:`, `data:`, userinfo URLs (`user@host`), and external origins.

## 3. Google OAuth 2.0 registration

1. Open **Google Cloud Console → APIs & Services → Credentials → Create Credentials → OAuth client ID** (Application type: **Web application**).
2. Configure **OAuth consent screen** (External, app name `SethiWay`, support email, privacy policy `https://sethiway.com/privacy.html`, terms `https://sethiway.com/terms.html`).
3. **Authorised JavaScript origins:**
   - `https://sethiway.com`
   - `https://www.sethiway.com`
4. **Authorised redirect URIs:**
   - `https://<supabase-project-ref>.supabase.co/auth/v1/callback`
5. **Scopes:** `openid`, `email`, `profile` (no Drive, Gmail or non-essential scopes).
6. In **Supabase Dashboard → Authentication → Providers → Google**:
   - Enable Google provider.
   - Enter the Google **Client ID** and **Client Secret** (server-side only).
   - Keep **Skip nonce checks** disabled unless explicitly required (keep strict verification enabled).

## 4. Microsoft / Entra ID registration (including Outlook.com)

Supabase uses the **`azure`** provider key for Microsoft Entra ID and personal Microsoft accounts (`@outlook.com`, `@hotmail.com`, `@live.com`, `@msn.com`).

1. Open **Microsoft Entra admin centre → App registrations → New registration**.
2. **Supported account types:** Select **Accounts in any organizational directory (Any Microsoft Entra ID tenant - Multitenant) and personal Microsoft accounts (e.g. Skype, Xbox)** so Outlook.com and Microsoft 365 users can both sign in.
3. **Redirect URI (Web):**
   - `https://<supabase-project-ref>.supabase.co/auth/v1/callback`
4. **Certificates & secrets:**
   - Create a client secret, record its expiry date in operations tracking for rotation before expiry, and store the **Secret Value** only in Supabase Dashboard (never in GitHub or client JS).
5. **API permissions (Microsoft Graph delegated):**
   - `openid`
   - `profile`
   - `email`
   - `User.Read`
6. In **Supabase Dashboard → Authentication → Providers → Azure (Microsoft)**:
   - Enable Azure provider.
   - Enter the **Application (client) ID** and **Client Secret**.
   - **Azure Tenant URL:** `https://login.microsoftonline.com/common` (required for personal Outlook.com accounts alongside organisational accounts).
   - Pass `scopes: 'email'` in `signInWithOAuth({ provider: 'azure', options: { redirectTo, scopes: 'email' } })` so Supabase receives the member email claim reliably.

## 5. Duplicate email, cancellation and recovery rules

- **Cancellation (`error=access_denied`):** When a user cancels at Google or Microsoft, Supabase redirects back to `account.html?error=access_denied&...`. The client must clear URL error params cleanly, create **no** user row or session, preserve any guest `localStorage` watchlist (`sethiWatchlist`), show a clear UK English message, and keep email sign-in immediately usable.
- **Duplicate email / existing member protection:**
  - Verify whether Supabase **Automatic Identity Linking** is enabled or manual linking is required.
  - Never allow an unverified third-party email claim to attach to an existing member account (`usr-*`), which could expose saved watchlists or paper portfolios.
  - When a duplicate email collision occurs without safe verified auto-linking, abort session creation, keep existing saved data untouched, and instruct the member to sign in with their original method (or reset their password).
- **Existing member preservation:** Returning Google and Microsoft/Outlook.com members must resolve to the same `user.id` so `sethiway_member_watchlist` and `sethiway_member_workspace` records load intact across sessions and sign-outs.
- **Password recovery & invite modes:** Hide OAuth provider buttons when `mode === 'recovery'` or `mode === 'invite'` so password update flows remain unambiguous.
