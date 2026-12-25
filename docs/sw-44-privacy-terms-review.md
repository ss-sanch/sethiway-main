# SW-44: Privacy Policy and Terms of Service Review

> **Status: DRAFT — HELD FOR OWNER REVIEW.**
> Do not publish the drafts below or overwrite `privacy.html` / `terms.html` until the owner confirms every item marked `[OWNER TO CONFIRM]` and resolves any legal or operational decisions. This document is an engineering and policy review, **not** formal legal advice.

- **Task:** SW-44 (`gemini/sw-44-privacy-terms`)
- **Pinned base:** `main` at `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`
- **Review date:** 25 December 2026
- **Live pages modified:** None (publication held for owner review)
- **Additional read-only comparison:** Post-base changes already released on `origin/main` at `fdabe2de594db3ba6095fb84b1d073258c5cca7e` are listed separately below so reviewers can distinguish pinned-base flows from newer live features and planned work.

---

## 1. Executive Summary

The current `privacy.html` and `terms.html` pages (both dated **24 August 2026**) do not reflect how SethiWay actually handles data on `a3079e0` or on current `main` (`fdabe2d`). Key gaps and defects found:

1. **Broken and missing legal links:** `sethiquant.html` lines 928–929 link Privacy Policy and Terms of Service to `#` (still broken on `origin/main`). `sethigames.html`, `market-risk-lab-v2.html`, `admin.html` and `sethiportfolio-admin.html` have no links to either legal page. `account.html` links to `privacy.html` only.
2. **Defects in `terms.html`:** The `<title>` tag reads `Privacy Policy | Sethiway` (line 6), the footer active highlight sits on `Privacy Policy` instead of `Terms of Service` (lines 51–52), the spelling `"behavior"` is US English (line 34), and SethiPortfolio, SethiQuant, Market Risk Lab V2 and SethiGames are omitted.
3. **Mobile navigation gap on legal pages:** Both `privacy.html` and `terms.html` apply `hidden md:flex` (line 16) to the `Back to Hub` link, hiding the text link below `768 px` (only the unlabelled logo link remains).
4. **Undisclosed data flows:** Browser `localStorage`/`sessionStorage` keys, `markowitz_telemetry` direct inserts to Supabase, `/api/telemetry/sethistock-load` performance telemetry, `sethiway_member_activity` daily UTC attendance records, AI synthesis endpoints (`/quant/markowitz-ai` and Macro AI), CDN scripts/fonts, and the fact that **no self-service account deletion or data export** exists in the repository.
5. **UK legal updates in force as of December 2026:** The **Data (Use and Access) Act 2025 (DUAA)** data protection provisions are now fully in force (confirmed by the ICO update of 19 June 2026). Two provisions directly affect SethiWay:
   - **PECR storage and access exceptions** (ICO guidance updated 29 April 2026): relying on the *statistical purposes* or *appearance* exceptions without consent requires clear information **and** a simple, free way to object. Currently `sethiway_visitor_id` is written automatically with no opt-out control.
   - **Data protection complaints** (in force 19 June 2026): controllers must provide a clear way to submit a data protection complaint (such as an electronic form), acknowledge it within **30 days**, investigate without undue delay, and report the outcome.
6. **Planned features clearly separated:** Optional cross-game leaderboards/rankings (SW-49, currently on hold) and additional courses (SW-58–61) are **not live** on `a3079e0` or `fdabe2d`. Draft wording for rankings is separated inside a clearly marked planned-features section and must not be published as active until built and reviewed.

---

## 2. Actual Data Flow Inventory

All publishable keys, anon keys and form access UUIDs present in frontend source files are intentionally redacted here.

### 2.1 Member Accounts and Authentication (`a3079e0`)

| Data item | Source / Table | Purpose | Access control / Notes |
| --- | --- | --- | --- |
| Email address, password hash, confirmation timestamp, Auth user ID, session ID | Supabase Auth (`auth.users`, `auth.sessions`) via `sethiway-members.js` / `account.html` | Invite-only email/password sign-in, password reset, invite acceptance (PKCE flow) | Public registration is documented as disabled (`supabase/README.md`). Passwords are sent directly to Supabase Auth and cleared client-side in `sethiway-account.js`. Invite tokens in URL hash are stripped via `history.replaceState`. |
| Saved watchlist tickers | `public.sethiway_member_watchlist` (`user_id`, `ticker`, `created_at`) | Cross-device member watchlist | RLS restricts `select`, `insert (ticker)`, `delete` to authenticated non-anonymous owner (`auth.uid()`). |
| Workspace layout preferences | `public.sethiway_member_workspace` (`kind = 'layout'`, `payload` JSONB ≤ 64 KB, `revision`) | Module order, hidden cards, macro topics, pinned tools | RLS restricts access to authenticated non-anonymous owner. Optimistic locking via `revision`. |
| Paper portfolios | `public.sethiway_member_workspace` (`kind = 'paper_portfolios'`, `payload` JSONB ≤ 64 KB, `revision`) | User-entered portfolio names, GBP cash and share quantities | Saved in Supabase only; `portfolio-preview.js` fetches **GET** price history and benchmark curves from Render without uploading share quantities. Note: `supabase/README.md` describes illustrative prices, while `account.html` line 164 describes historical daily closes — owner should confirm live copy. |
| Daily signed-in activity date | `public.sethiway_member_activity` (`user_id`, `activity_day` UTC date) via RPC `sethiway_record_member_activity` | Counting active verified members over the last 30 UTC days | Insert-only for authenticated non-anonymous users; no client delete/select policy. |
| Owner role mapping & aggregate counts | `sethiway_members_private.owner_account`, RPCs `sethiway_is_owner` and `sethiway_owner_metrics` | Restricting `admin.html` and returning counts (`verified_members`, `active_members`, `recorded_browsers`) | Private schema; `owner_metrics()` checks live session and owner table. |
| Owner display metadata (`origin/main` only) | `user.user_metadata.full_name` read in `origin/main:sethiway-account.js` | Greeting label on Home | Post-base change on `fdabe2d`; not present on `a3079e0`. |

### 2.2 Holdings, Portfolios and Quantitative Inputs (`a3079e0`)

| Feature / Page | Data sent / cached | Destination | Notes |
| --- | --- | --- | --- |
| SethiPortfolio (`sethiportfolio.html`) | Reads public founder/reference portfolio via `GET /api/portfolio...`; caches payload in `localStorage` (`sethiPortfolio:core:v1:<slug>`) | `sethistock-api.onrender.com` and browser `localStorage` | Public portfolio data, not visitor personal holdings. What-If rebalance computes hypothetical weights. |
| SethiPortfolio Admin (`sethiportfolio-admin.html`) | Owner ledger, transactions, allocations, journal entries and admin secret header | `sethistock-api.onrender.com` | Owner-only tool; audit-preserving reversals retain original rows privately. Not linked from public nav. |
| SethiQuant Markowitz (`sethiquant.html`) | Tickers, risk-free rate, Max Sharpe ratio, expected return, volatility, optimal weights | `POST` to Render `/api/quant/markowitz` **and** direct browser insert to Supabase `public.markowitz_telemetry` (lines 1397–1416) | **Gap:** Current `privacy.html` does not disclose that Markowitz inputs/outputs are logged to Supabase (`markowitz_telemetry`). Migration `20261122165637` enables RLS with anonymous inserts allowed and public reads revoked. |
| SethiQuant AI Strategy Synthesis (`sethiquant.html`) | `allocation`, `expected_return`, `volatility` | `POST` to Render `/api/quant/markowitz-ai` (lines 1435–1451) | **Gap:** UI says *"Piping covariance matrix to AI..."*. Backend LLM provider and retention are not visible in this repository (`[OWNER TO CONFIRM]`). |
| SethiQuant Market Risk Lab & V2 (`sethiquant.html`, `market-risk-lab-v2.html`) | User-entered or imported tickers, weights, portfolio capital and options inputs | `POST` to Render `/api/quant/risk/portfolio` | Check backend logging/retention (`[OWNER TO CONFIRM]`). |
| SethiStock (`sethistock.html`) | Ticker search, autocomplete query, chart/research/drivers/valuation calls | `sethistock-api.onrender.com`, `sethimacro.onrender.com`, Supabase public snapshot REST view | Public company data; requests may still carry IP address and HTTP metadata to host providers. |
| SethiMacro (`sethimacro.html`) | Public snapshot reads (`sethimacro_public_snapshots`) and macro endpoints; AI disclaimer modal notes LLM synthesis | `sethimacro.sethiway.com`, `sethistock-api.onrender.com`, Supabase REST | Regenerated macro AI copy (`macro-ai`). Confirm backend LLM vendor and whether any visitor data ever reaches it (`[OWNER TO CONFIRM]`). |
| SethiGames (`sethigames.html`, `sethigames.js` on `a3079e0`) | Fictional Market Replay decisions only — in-memory | None (CSP sets `default-src 'none'; form-action 'none'`) | No outbound requests, no browser storage, no account needed on `a3079e0`. |

### 2.3 Browser Storage and Cookies

Repository scan across all `.html`, `.js` and `.css` files on `a3079e0` found **zero** uses of `document.cookie`, `indexedDB`, Cache API (`caches.`), or service workers (`serviceWorker`). Note: Supabase Auth or third-party CDNs/hosts could still set cookies or store data independently (`[OWNER TO CONFIRM]`).

**Keys on pinned base `a3079e0`:**

| Storage | Key | File(s) | Purpose | PECR category assessment* |
| --- | --- | --- | --- | --- |
| `localStorage` | `sethiway_visitor_id` | `sethimacro.html`, `sethiquant.html`, `sethistock.html` | Random UUID generated 1 s after load (or immediately on load-timing log) for page-view and performance telemetry | **Statistical purposes** (requires clear info **and** simple free opt-out under amended PECR; currently has **no opt-out**). |
| `localStorage` | `sethiway-member-session` | `sethiway-members.js` | Supabase Auth PKCE session tokens | **Strictly necessary** when user signs in. |
| `localStorage` | `sethiWatchlist` | `index.html`, `sethiway-members.js` | Guest saved stock tickers | **Strictly necessary** (user explicitly clicks Save). |
| `localStorage` | `sethiway-member-watchlist-change` | `sethiway-members.js` | Timestamp for cross-tab watchlist sync | **Strictly necessary** for requested signed-in watchlist sync. |
| `localStorage` | `sethiwayLastDestination` | `sethiway-history.js`, `index.html` | Last visited tool/ticker/section URL, label and timestamp for "Continue" link | **Appearance / functionality preference** (written automatically without a Clear button on `a3079e0`; review opt-out/clear control). |
| `localStorage` | `sethistockValuationView` | `sethistock-valuation-v2-polish.js` | Standard vs Advanced valuation view toggle | **Appearance / functionality preference** (requires clear info and easy way to object/reset). |
| `localStorage` | `sethiPortfolio:core:v1:<slug>` | `sethiportfolio.html` | 5-minute client cache of public portfolio data and timestamp | Performance cache (non-personal public data; still uses terminal storage). |
| `localStorage` | `sethiway_vault_key` | `index.html`, `admin.html` | Legacy owner admin secret (removed on sign-out or 401/403) | Owner-only legacy flow; review deprecation once owner Auth fully replaces it. |
| `sessionStorage` | `sethiwayAdminServiceHealth` | `admin.html` | Cached owner service-health check results | Owner-only session cache. |
| `sessionStorage` | `sethiway-visual-portfolios-<userId>` | `portfolio-preview.js` | Demo/preview paper portfolios when no Supabase storage handle is passed | Owner demo/preview mode only. |
| `sessionStorage` | `sethiway-visual-workspace-v2-<userId>` | `workspace-preview.js` | Demo/preview workspace layout | Owner demo/preview mode only. |

\*Engineering classification only; confirm legally before publishing.

**Additional keys already released post-base on `origin/main` (`fdabe2d`, not on `a3079e0`):**

| Storage | Key | File (`origin/main`) | Purpose |
| --- | --- | --- | --- |
| `localStorage` | `sw-appearance` | `appearance.js` | Light / Dark / Match appearance preference |
| `localStorage` | `sethiway.learn.v1` | `academy.js` | SethiGames local streaks, XP and lesson/game progress (stays in browser; CSP blocks outbound network) |
| `localStorage` | `sw-welcome:<user.id>` | `home.js` | Tracks whether signed-in welcome banner was dismissed |
| `localStorage` | `sw-first-name:<user.id>` | `home.js` | Optional first name/nickname entered on Home, stored locally only |
| `localStorage` | `sw-recent-1:<user.id>` | `home-nav.js` | Up to 4 recent tool/ticker/section items per signed-in user |

### 2.4 Analytics, Telemetry and Contact Forms (`a3079e0`)

1. **Page-view telemetry (`traffic_logs`):** `sethimacro.html` (line 2094), `sethiquant.html` (line 2153) and `sethistock.html` (line 3364) send `{ project, action: 'page_view', visitor_id }` to `sethistock-api.onrender.com/api/telemetry/log` 1 second after load. `supabase/migrations/20261122165637` restricts reads on `traffic_logs` and `markowitz_telemetry` to the service role. Note: `sethiportfolio.html` and `sethigames.html` do not fire this beacon on `a3079e0`.
2. **Stock load-timing telemetry:** `sethistock.html` (lines 1744–1754, 2013–2026) sends `{ ticker, quote_ms, full_ms, backend_ms, cache_hit, snapshot_hit, snapshot_ms, server_wake_ms, server_uptime_s, server_state, status, visitor_id }` to `/api/telemetry/sethistock-load` with `keepalive: true`.
3. **Markowitz optimisation telemetry:** `sethiquant.html` (lines 1397–1416) inserts `searched_assets`, `risk_free_rate`, `max_sharpe_ratio`, `expected_return`, `volatility` and `optimal_weights` directly into Supabase `markowitz_telemetry` (no `visitor_id` attached client-side).
4. **Member active-day tracking:** `sethiway-members.js` (line 71) calls RPC `sethiway_record_member_activity`, storing `(user_id, UTC date)` in `sethiway_member_activity`.
5. **Contact / "Got an Idea" feedback forms:** Submitted to `https://api.web3forms.com/submit` (key redacted) from five pages:
   - `index.html` and `sethistock.html`: `name`, `email`, `message` (plus hidden `subject` / `botcheck`).
   - `sethimacro.html`, `sethiportfolio.html`, `sethiquant.html`: `email`, `message` (no name field).
   - **Note:** `privacy.html` line 33 assumes every form collects name and email, and line 29 points privacy enquiries to this same third-party-routed form with no direct privacy/complaints email.

### 2.5 External Services and CDNs

| Host / Service | Used by | Purpose | Data exposure |
| --- | --- | --- | --- |
| GitHub Pages (implied by `CNAME` `sethiway.com` & `.nojekyll`) | Static site hosting | Serves HTML/CSS/JS | Standard HTTP logs (IP, user agent, URL) — confirm retention/region (`[OWNER TO CONFIRM]`). |
| `sethistock-api.onrender.com` (Render) | Hub, Macro, Stock, Portfolio, Quant, Risk Lab V2, Admin, Portfolio Preview | Python backend engines, telemetry ingestion, portfolio ledger | Queries, tickers, portfolio risk inputs, telemetry, IP metadata. |
| `sethimacro.sethiway.com` / `sethimacro.onrender.com` | Macro, Stock, Admin (and `origin/main:home.js` `/api/calendar-timeline`) | Macro backend / calendar API | Macro requests, IP metadata. |
| `gqqftksplktxfrilltsx.supabase.co` (Supabase) | Accounts, Macro, Stock, Quant | Auth, member tables, `markowitz_telemetry`, public snapshot REST reads | Email, user ID, watchlist, workspace/paper portfolios, activity dates, quant telemetry, IP metadata. |
| `api.web3forms.com` (Web3Forms) | Hub, Macro, Stock, Portfolio, Quant | Routes feedback form submissions | Name (where asked), email, message, hidden subject, request metadata. |
| `cdn.tailwindcss.com` | All HTML pages except `index.html` and `sethigames.html` | Runtime Tailwind CSS | Browser IP, referrer, user agent. |
| `cdn.plot.ly` | Macro, Stock, Portfolio, Quant, Risk Lab V2, Admin | Plotly charting JS (`2.24.1`, `2.27.0`, `2.32.0`) | Browser IP, referrer, user agent. |
| `cdn.jsdelivr.net` | Quant, `sethiway-members.js` | `@supabase/supabase-js` | Browser IP, referrer, user agent. |
| `fonts.googleapis.com` / `fonts.gstatic.com` | `sethiportfolio-admin.html` | Inter web font (owner admin page) | Browser IP, user agent. |
| `linkedin.com` | Hub, Legal, Macro, Stock, Portfolio, Quant | Outbound profile link | Navigation referrer unless `rel="noopener noreferrer"` (missing on several pages). |
| `www.microsoft.com` | `index.html`, `company-example.js` | Outbound investor report link | Standard outbound link. |
| Upstream market-data / macro / LLM APIs | Backend only (inferred from UI copy) | Prices, financials, FRED data, AI synthesis | Exact vendors, contracts, regions and retention not visible here (`[OWNER TO CONFIRM]`). |

### 2.6 Deletion, Retention and User Controls (`a3079e0`)

- **Member account deletion:** **No self-service account deletion or data export button** exists in `account.html` or `sethiway-account.js`. SQL tables use `ON DELETE CASCADE` referencing `auth.users(id)`, so deleting an Auth user through the Supabase admin interface cascades to `owner_account`, `sethiway_member_watchlist`, `sethiway_member_workspace` and `sethiway_member_activity`.
- **Watchlist removal:** Signed-in members and guests can remove individual tickers (`setTicker(ticker, false)`).
- **Local storage clearing:** `admin.html` clears `sethiway_vault_key` on sign-out or 401/403. There is **no** in-page button on `a3079e0` to reset `sethiway_visitor_id`, `sethiwayLastDestination` or `sethistockValuationView` (users must clear site data in their browser).
- **Telemetry retention / erasure:** No automated TTL, retention job, or deletion endpoint exists in this repository for `traffic_logs`, `markowitz_telemetry`, `sethiway_member_activity`, Render logs or Web3Forms inbox copies (`[OWNER TO CONFIRM]`).
- **Sign-out:** `account.html` uses `client.auth.signOut({ scope: 'local' })`, ending the session in the current browser only (other signed-in devices stay signed in unless revoked server-side).

---

## 3. Audit of Current Privacy/Terms Pages and Site Links

| Page | `privacy.html` link | `terms.html` link | Findings / Defects |
| --- | --- | --- | --- |
| `index.html` | Yes (`L292`, "Privacy") | Yes (`L293`, "Terms") | Uses `rel="noopener noreferrer"` on LinkedIn; OK. |
| `privacy.html` | Self (`L60`, active) | Yes (`L61`) | Outdated date (24 Aug 2026); `lang="en"`; `Back to Hub` has `hidden md:flex` (`L16`, hidden < 768 px); `logo.png` (`1024 × 179`) lacks HTML dimensions/local CSS, overflowing by `712 px` at `320 px` and `642 px` at `390 px` when Tailwind CDN is blocked; LinkedIn `target="_blank"` missing `rel="noopener noreferrer"` (`L54`); points privacy contact to hub form without direct anchor (`index.html#feedback`); missing controller identity, lawful bases, retention, rights, complaints, transfers, AI/telemetry/Games details. |
| `terms.html` | Yes (`L51`, wrongly styled active `text-white`) | Self (`L52`, unhighlighted) | **Wrong `<title>Privacy Policy | Sethiway</title>` (`L6`)**; outdated date (24 Aug 2026); `lang="en"`; `Back to Hub` hidden < 768 px (`L16`); same `logo.png` CDN-blocked overflow (`712 px` at `320 px`, `642 px` at `390 px`); LinkedIn missing `rel="noopener noreferrer"` (`L45`); US spelling `"behavior"` (`L34`); only names Sethiway, SethiStock and SethiMacro (omits SethiPortfolio, SethiQuant, Market Risk Lab V2, SethiGames, AI, simulations, cached data, member accounts, governing law). |
| `sethimacro.html` | Yes (`L966`) | Yes (`L967`) | LinkedIn missing `rel="noopener noreferrer"`; OK otherwise. |
| `sethistock.html` | Yes (`L658`) | Yes (`L659`) | LinkedIn missing `rel="noopener noreferrer"`; OK otherwise. |
| `sethiportfolio.html` | Yes (`L689`) | Yes (`L689`) | LinkedIn missing `rel="noopener noreferrer"`; OK otherwise. |
| `sethiquant.html` | **Broken `href="#"` (`L928`)** | **Broken `href="#"` (`L929`)** | **Defect confirmed on both `a3079e0` and `origin/main` (`L932–933`).** |
| `account.html` | Yes (`L70`, inside `#auth-panel` only) | **Missing** | Hidden once signed in; signed-in workspace has no footer links to either page. |
| `sethigames.html` | **Missing** | **Missing** | Footer explains fictional data only (`L78`; still missing legal links on `origin/main:L160`). |
| `market-risk-lab-v2.html` | **Missing** | **Missing** | Prototype Risk Lab has no footer links. |
| `admin.html` | **Missing** | **Missing** | Owner telemetry page (no public link needed, though notice recommended). |
| `sethiportfolio-admin.html` | **Missing** | **Missing** | Owner admin page; also loads Google Fonts. |

---

## 4. Authoritative UK Guidance Checked (25 December 2026)

| Topic | Source | Verified requirement / relevance to SethiWay |
| --- | --- | --- |
| **UK GDPR Articles 13 & 14 (Right to be informed)** | [ICO: Right to be informed](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-be-informed/) | Privacy information must be concise, transparent, intelligible, easily accessible and in clear, plain language, supplied at collection time. Must cover controller identity and contact details, purposes, lawful bases (and legitimate interests if used), recipients, international transfers, retention periods/criteria, individual rights, right to withdraw consent, right to complain to the ICO, and any statutory/contractual requirement. |
| **Data (Use and Access) Act 2025 (DUAA)** | [ICO: DUAA — what does it mean for organisations?](https://ico.org.uk/about-the-ico/what-we-do/legislation-we-cover/data-use-and-access-act-2025/the-data-use-and-access-act-2025-what-does-it-mean-for-organisations/) (updated 19 June 2026) | All DUAA data protection provisions are **now in force**. Amends (does not replace) UK GDPR, DPA 2018 and PECR. Introduces mandatory data protection complaints handling, updated storage/access exceptions, and explicit *"children's higher protection matters"* duty. |
| **PECR storage and access technologies (incl. `localStorage`)** | [ICO: What are the exceptions?](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/what-are-the-exceptions/) (updated 29 April 2026) | Five consent exceptions exist: communication, strictly necessary, statistical purposes (analytics), appearance (adapting UI to preference), and emergency assistance. **Crucial:** Both *statistical purposes* and *appearance* require **clear and comprehensive information AND a simple, free means of objecting** (browser settings alone are not sufficient). Applies to non-cookie browser storage too. SethiWay's automatic `sethiway_visitor_id` currently lacks an opt-out. |
| **Data protection complaints** | [ICO: DUAA complaints commencement](https://ico.org.uk/about-the-ico/media-centre/news-and-blogs/2026/05/one-month-to-go-what-businesses-need-to-know-to-meet-new-data-law/) (19 May 2026; in force **19 June 2026**) | Must give people a clear way to raise a data protection complaint (e.g. an electronic form), **acknowledge within 30 days**, investigate without undue delay, keep them informed, and notify the outcome. |
| **Children & Age Appropriate Design Code (AADC)** | [ICO: Data protection by design and by default](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/guide-to-accountability-and-governance/data-protection-by-design-and-by-default/) (updated 5 February 2026) | If an online service is *likely to be accessed by children*, the DUAA explicitly requires taking children's needs into account (consistent with the AADC). Owner must assess whether SethiGames (and any future optional rankings/SW-49) makes SethiWay likely to be accessed by under-18s. |
| **Right to erasure (Article 17)** | [ICO: Right to erasure](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-erasure/) | Individuals may request erasure verbally or in writing; controllers must respond without undue delay and within **one calendar month**. Note that erasure is not absolute (exemptions exist where legally required). |
| **International transfers** | [GOV.UK: UK-US data bridge explainer](https://www.gov.uk/government/publications/uk-us-data-bridge-supporting-documents/uk-us-data-bridge-explainer) & [Data flows you can trust](https://www.gov.uk/government/calls-for-evidence/data-flows-you-can-trust/data-flows-you-can-trust) (July 2026) | Restricted transfers outside the UK require UK adequacy regulations (e.g., certified US recipients under the UK Extension to the EU-US Data Privacy Framework / UK-US Data Bridge) or appropriate safeguards such as the UK IDTA / UK Addendum to EU SCCs (with transfer risk assessments where needed). Verify each processor's exact region and certification before naming a mechanism. |
| **ICO data protection fee** | [ICO: Data protection fee exemptions](https://ico.org.uk/for-organisations/data-protection-fee/data-protection-fee/exemptions/) (note: ICO head office relocated from Wilmslow to Manchester in September 2026) | Controllers must pay a data protection fee unless an exemption applies (e.g. purely personal/household affairs or other listed exemptions). Use the ICO self-assessment tool; even if exempt from the fee, UK GDPR obligations still apply. |
| **Financial advice vs educational information** | [FCA Finalised Guidance FG15/1](https://www.fca.org.uk/publication/finalised-guidance/fg-15-01.pdf) & [FCA APM 2026 responses](https://www.fca.org.uk/publication/corporate/apm-2026-responses-unanswered-questions.pdf) (6 Nov 2026) | Generic educational information and unpersonalised tools generally differ from regulated *personal recommendations* (which present a specific investment as suitable for an individual). Tools—including AI-assisted outputs—configured to give personal financial advice are likely to fall within the FCA's remit. Keep wording factual, unpersonalised and clearly educational, and obtain legal advice before adding personalised recommendations or commercial features. |

---

## 5. Unknown Facts & Owner Confirmation Checklist

Do not publish the drafts until each item is confirmed:

- [ ] **Controller identity & status:** `[OWNER TO CONFIRM]` Full legal name (individual vs limited company), UK trading/correspondence address, and whether SethiWay is non-commercial/personal or a commercial service.
- [ ] **Dedicated privacy & complaints contact:** `[OWNER TO CONFIRM]` Email address or dedicated electronic complaints route that does not force users through Web3Forms (required for practical UK GDPR requests and DUAA complaints handling with 30-day acknowledgement).
- [ ] **ICO registration / fee status:** `[OWNER TO CONFIRM]` Complete the ICO fee self-assessment and confirm whether registration or an exemption applies.
- [ ] **Hosting regions & transfer safeguards:** `[OWNER TO CONFIRM]` Confirm actual regions, DPAs and transfer mechanisms (e.g. UK-US Data Bridge DPF certification vs UK IDTA/Addendum) for GitHub Pages, Render, Supabase (`gqqftksplktxfrilltsx`), Web3Forms, jsDelivr, Tailwind Play CDN, Plotly CDN and Google Fonts.
- [ ] **Server logs & IP logging:** `[OWNER TO CONFIRM]` Confirm what Render, GitHub Pages, Supabase and backend Python apps log (IP addresses, query strings, request bodies such as Risk Lab portfolios) and how long those logs are kept.
- [ ] **Upstream market-data & AI/LLM providers:** `[OWNER TO CONFIRM]` Name exact market-data, macro (e.g. FRED, Yahoo/yfinance, SEC EDGAR) and LLM vendors used by SethiMacro and `/quant/markowitz-ai`, confirm contractual rights to display/cache quotes publicly, and confirm whether user-entered allocations sent to `/quant/markowitz-ai` are retained or used for model training by the AI vendor.
- [ ] **Retention schedule:** `[OWNER TO CONFIRM]` Exact retention periods (and backup expiry windows) for: member accounts, watchlists, paper portfolios, `sethiway_member_activity`, `traffic_logs`, `sethistock-load`, `markowitz_telemetry`, and Web3Forms submissions.
- [ ] **Account access & deletion workflow:** `[OWNER TO CONFIRM]` Confirm whether accounts remain invite-only, how manual deletion/SAR requests are verified and completed within one calendar month, and whether self-service deletion/export will be added.
- [ ] **Analytics opt-out (`sethiway_visitor_id`):** `[OWNER TO CONFIRM]` Decide whether to add a simple free objection/opt-out control (required to rely on PECR's statistical-purposes exception without prior consent) or remove persistent `visitor_id` storage.
- [ ] **Children / AADC assessment:** `[OWNER TO CONFIRM]` Assess whether SethiGames (and future courses/rankings) makes SethiWay *likely to be accessed by children* under 18, and if so apply AADC / DUAA children's higher protection matters defaults.
- [ ] **Governing law & jurisdiction:** `[OWNER TO CONFIRM]` Confirm England and Wales (or Scotland / Northern Ireland) for Terms of Service.
- [ ] **Liability wording & commercial terms:** `[OWNER TO CONFIRM]` Have a qualified UK solicitor review any limitation of liability / consumer-rights exclusions (especially if SethiWay ever accepts payments or serves UK consumers under the Consumer Rights Act 2015).

---

## 6. Draft Plain UK English Updates (Held for Owner Review)

### 6.1 Draft Privacy Notice (`privacy.html` replacement text)

> **Draft only — do not publish until every `[OWNER TO CONFIRM]` placeholder is completed.**

**Title:** `Privacy Notice | SethiWay`
**Last updated:** `[OWNER TO CONFIRM: publication date]`

#### About this notice
SethiWay is an educational finance, macroeconomics, portfolio and quantitative modelling platform `[OWNER TO CONFIRM: project/business status]`. This notice explains what personal information we collect, why we use it, who helps us run the site, and how to exercise your UK data protection rights.

#### Who is responsible for your data
The data controller is **`[OWNER TO CONFIRM: legal name]`**, `[OWNER TO CONFIRM: UK correspondence address or contact location]`.
- **Privacy requests and data protection complaints:** `[OWNER TO CONFIRM: dedicated privacy email and/or electronic complaints form link]`. We acknowledge data protection complaints within **30 days**, investigate without undue delay, and tell you the outcome.
- If you are unhappy with how we handle your data, you can also complain to the Information Commissioner's Office (ICO): [ico.org.uk/make-a-complaint](https://ico.org.uk/make-a-complaint/).

#### What data we collect and why

| Purpose | Data we process | Lawful basis (UK GDPR)* | Retention |
| --- | --- | --- | --- |
| **Member accounts & workspace** (invite-only beta) | Email address, authentication tokens, saved watchlist tickers, workspace layout, optional local first name (`[if released]`), paper portfolios (names, GBP cash, share quantities), and UTC dates you open SethiWay while signed in (`sethiway_member_activity`) | Performance of a contract / taking steps at your request (Art. 6(1)(b)) and legitimate interests in running and counting active accounts (Art. 6(1)(f)) `[OWNER TO CONFIRM]` | `[OWNER TO CONFIRM: e.g. while account is active; deleted within X days of closure / backup expiry]` |
| **Feedback & contact forms** ("Got an idea?") | Email address, message, page subject line, and your name on forms that request it | Consent / legitimate interests in responding to your message (Art. 6(1)(a) / 6(1)(f)) `[OWNER TO CONFIRM]` | `[OWNER TO CONFIRM: e.g. X months after query resolved]` |
| **Site usage & performance telemetry** | Random browser identifier (`sethiway_visitor_id`), pages viewed, stock load timings (ticker, timing metrics, cache/server state) | Legitimate interests in keeping the site reliable and understanding feature usage (Art. 6(1)(f)) `[OWNER TO CONFIRM; PECR opt-out required if relying on statistical exception]` | `[OWNER TO CONFIRM: e.g. raw logs deleted after X days/months]` |
| **Quantitative tool telemetry** | In SethiQuant Markowitz optimiser: tickers searched, risk-free rate, expected return, volatility, Max Sharpe ratio and optimal weights (sent without your email or `visitor_id` client-side) | Legitimate interests in monitoring model performance and improving the tools (Art. 6(1)(f)) `[OWNER TO CONFIRM]` | `[OWNER TO CONFIRM]` |
| **Running your market & AI queries** | Stock tickers, macro requests, options/risk inputs and (when you click Generate Synthesis) allocation weights, expected return and volatility sent to our backend and `[OWNER TO CONFIRM: AI provider if applicable]` | Necessary to provide the tool you requested (Art. 6(1)(b)/(f)) `[OWNER TO CONFIRM]` | `[OWNER TO CONFIRM: server log retention]` |
| **Security & technical delivery** | IP address, browser type and standard HTTP request logs created automatically when loading pages or APIs | Legitimate interests in site security and abuse prevention (Art. 6(1)(f)) | `[OWNER TO CONFIRM]` |

\*Lawful bases above are proposed starting points only; `[OWNER TO CONFIRM]`.

We do **not** run third-party advertising networks or sell your personal data. We do not intentionally ask for special-category (sensitive) data — please do not include sensitive personal information in feedback messages or portfolio names.

#### SethiGames (current behaviour)
On the current site, Market Replay and SethiGames learning features use fictional companies only and do **not** require an account. Your decisions stay in memory (or, on the updated Games release, your streaks, XP and lesson progress are saved solely in your browser under `sethiway.learn.v1` and never sent to our servers). Clearing your browser's site data removes saved Games progress.

#### Planned features (not yet live — do not publish as active)
> **Internal reviewer note:** Remove or label *"coming soon"* until built, approved under SW-44/SW-49, and verified against children's/AADC requirements.
- **Optional cross-game leaderboard (SW-49, on hold):** If introduced later, joining rankings would be **strictly opt-in** using a chosen fictional alias and game score total only — never your email address, real name, holdings or account ID publicly. Server-side validation, duplicate prevention, withdrawal/opt-out and score deletion would be documented and tested before launch.

#### Cookies and browser storage
SethiWay uses browser storage (`localStorage` and `sessionStorage`) rather than advertising cookies. No first-party cookies are set by our frontend code (`[OWNER TO CONFIRM: verify third-party hosts/CDNs]`).
- **Strictly necessary:** sign-in session (`sethiway-member-session`), guest watchlist (`sethiWatchlist`), cross-tab watchlist sync (`sethiway-member-watchlist-change`).
- **Preferences & convenience:** last visited tool/section (`sethiwayLastDestination`), valuation view (`sethistockValuationView`), appearance theme (`sw-appearance`, on updated release), Games streaks/XP (`sethiway.learn.v1`, on updated release), Home welcome dismissal, optional local display name and recent items (on updated release).
- **Caching:** temporary public portfolio cache (`sethiPortfolio:core:v1:<slug>`).
- **Usage & performance analytics:** random browser ID (`sethiway_visitor_id`). `[OWNER TO CONFIRM: describe how visitors can opt out directly on the site before relying on PECR's statistical-purposes exception.]`

You can also view or clear stored items at any time in your browser settings.

#### Who processes data for us (and international transfers)
We share data only with service providers needed to run SethiWay:
- **GitHub Pages** (website hosting) — `[OWNER TO CONFIRM: region & transfer safeguards]`
- **Render** (Python backend engines and telemetry API) — `[OWNER TO CONFIRM: region & transfer safeguards]`
- **Supabase** (authentication, member workspace database and telemetry tables) — `[OWNER TO CONFIRM: region & transfer safeguards]`
- **Web3Forms** (routing "Got an idea?" feedback messages) — `[OWNER TO CONFIRM: region & transfer safeguards]`
- **Content delivery networks:** Tailwind Play CDN (`cdn.tailwindcss.com`), Plotly CDN (`cdn.plot.ly`), jsDelivr (`cdn.jsdelivr.net`), and Google Fonts (owner admin page only) receive basic request metadata such as your IP address when your browser downloads assets.
- **Market-data and AI providers:** `[OWNER TO CONFIRM: name providers, regions and whether user inputs are retained or used for training]`.

Where personal data is transferred outside the UK, we rely on UK adequacy regulations (including the UK-US Data Bridge for certified US organisations) or approved contractual safeguards such as the UK International Data Transfer Agreement or Addendum `[OWNER TO CONFIRM per supplier]`.

#### Your choices, deletion and UK rights
- **Watchlist & workspace:** Signed-in members can remove saved tickers and edit workspace settings inside My Workspace. Signing out ends your session on the current browser only.
- **Deleting your account or personal data:** There is currently no self-service delete or export button inside My Workspace. To request deletion or a copy of your account data, contact `[OWNER TO CONFIRM: privacy contact]`. Deleting an account removes your Auth record and cascades deletion to your watchlist, workspace settings, paper portfolios and signed-in activity dates (`[OWNER TO CONFIRM: backup expiry and telemetry handling]`).
- **Your UK GDPR rights:** Depending on the lawful basis, you have the right to ask to access, correct, erase, restrict or object to the use of your personal data, ask for portability of certain data, withdraw consent where used, and complain to us or to the ICO. We aim to respond to rights requests within **one calendar month**.

#### Children
SethiWay is designed primarily for adults and general financial education `[OWNER TO CONFIRM: age policy & AADC assessment before launching rankings or courses aimed at under-18s]`. If you believe a child has submitted personal data without appropriate permission, contact `[OWNER TO CONFIRM: privacy contact]`.

#### Changes to this notice
If we change how we handle personal data or launch optional features such as rankings, we will update this page and give clear notice before any new processing begins.

---

### 6.2 Draft Terms of Service (`terms.html` replacement text)

> **Draft only — do not publish until `[OWNER TO CONFIRM]` items and legal wording are reviewed.**

**Title:** `Terms of Service | SethiWay`
**Last updated:** `[OWNER TO CONFIRM: publication date]`

#### 1. About SethiWay
These terms apply to your use of SethiWay and its tools: the SethiWay hub, **SethiMacro**, **SethiStock**, **SethiPortfolio**, **SethiQuant** (including Market Risk Lab V2), **SethiGames**, and **My Workspace** (together, "SethiWay"), operated by **`[OWNER TO CONFIRM: legal name]`**.

#### 2. Educational and demonstration purposes only — no financial advice
SethiWay is built for educational, informational and portfolio-demonstration purposes. **Nothing on SethiWay is financial, investment, tax, accounting or legal advice, nor a personal recommendation to buy, hold or sell any investment.** Outputs are generated without taking account of your personal circumstances, objectives or risk tolerance. Do your own research and consult a suitably qualified, authorised professional before making real financial decisions.

#### 3. Market data limitations
Market prices, company filings, macroeconomic series and snapshots come from third-party data providers and caches. Data may be **delayed, cached, incomplete, rounded, restated, unavailable or inaccurate**, and timestamps reflect the source or snapshot time rather than guaranteed live exchange feeds. Cached or fallback values are labelled where known, but we cannot guarantee uninterrupted availability or accuracy. `[OWNER TO CONFIRM: attribution terms required by upstream data feeds.]`

#### 4. Models, simulations, paper portfolios and AI outputs
- **Quantitative models & simulations:** DCF valuations, Sethi Scores, Markowitz optimisations, option Greeks, backtests, Value at Risk (VaR), Expected Shortfall, Monte Carlo runs and What-If rebalances rely on historical data, user assumptions and simplified mathematical models. **Past or simulated performance is not a reliable indicator of future results**, and model losses are not guaranteed maximum losses.
- **Paper portfolios:** Portfolios saved in My Workspace track user-entered share quantities and GBP cash for illustration only; they are **not** real brokerage accounts, custody services or live trade records.
- **AI-generated commentary:** Macroeconomic summaries (SethiMacro) and on-demand strategy notes (SethiQuant) use large language models or automated parsers. AI text can contain errors, omissions, lag or fabricated context ("hallucinations"). Verify important figures against primary sources.

#### 5. SethiGames, fictional scenarios and scores
- Companies, events, returns and quizzes in SethiGames (including Market Replay and learning modules) are **fictional** and use virtual money (`£100,000` replay cash is not real currency).
- Game **XP, streaks and local progress** are educational learning indicators with **no monetary or redeemable value**. They may be reset or lost if you clear browser data or change devices.
- **Optional rankings (planned — not yet live):** `[Reviewer note: hold until SW-49 launches.]` If opt-in leaderboards are introduced later, participating will require choosing a non-identifying alias, abiding by fair-play rules (no automated score tampering), and accepting that we may remove abusive aliases or invalid scores.

#### 6. Member accounts
Accounts are currently available by invitation only `[OWNER TO CONFIRM]`. Keep your login credentials confidential and tell us promptly if you suspect unauthorised access. We may suspend or close accounts that breach these terms or risk service security. You may ask us to delete your account at any time (see our Privacy Notice).

#### 7. Acceptable use
You must not:
- scrape, bulk-download or run automated requests that overload SethiWay or breach upstream data-provider limits;
- probe, bypass authentication or row-level security, reverse-engineer private APIs, or introduce malware;
- submit unlawful, abusive or misleading content through feedback forms or workspace fields.

We may rate-limit or block abusive traffic to protect the service.

#### 8. Intellectual property
SethiWay's original code, design, brand assets and educational content remain owned by SethiWay or its licensors, except for third-party trademarks, company names and market data which belong to their respective owners. You may use SethiWay for personal, non-commercial learning and evaluation `[OWNER TO CONFIRM: open-source / reuse licence if any]`.

#### 9. Availability and liability
SethiWay is provided "as is" and "as available". We may modify, pause or retire any tool, dataset or simulation at any time. To the extent permitted by law, we do not accept liability for losses arising from reliance on market data, models, AI commentary, simulations or service interruptions. Nothing in these terms limits or excludes any liability that cannot lawfully be excluded or limited under applicable UK law (including for fraud or death/personal injury caused by negligence). `[OWNER TO CONFIRM: legal review of liability clause.]`

#### 10. Changes and governing law
We may update these terms from time to time and publish the revised date above. These terms are governed by the laws of **`[OWNER TO CONFIRM: England and Wales / Scotland / Northern Ireland]`**, and the courts of that jurisdiction have non-exclusive jurisdiction `[OWNER TO CONFIRM]`.

#### 11. Contact
For questions about these terms, see `[OWNER TO CONFIRM: contact email / link to index.html#feedback]`.

---

## 7. Recommended Follow-up Implementation Tasks (Out of Scope for SW-44 Hold)

Once the owner signs off on Section 5 and Section 6:
1. Fix broken `href="#"` legal links in `sethiquant.html` (lines 928–929; check current `main` lines 932–933).
2. Fix `terms.html` `<title>` (`Privacy Policy | Sethiway` → `Terms of Service | SethiWay`), active footer highlight, US spelling `"behavior"`, and missing `Back to Hub` visibility below `768 px` (same on `privacy.html`).
3. Add `privacy.html` and `terms.html` footer links to `sethigames.html`, `market-risk-lab-v2.html`, and signed-in `account.html` (plus `terms.html` in `#auth-panel`).
4. Add `rel="noopener noreferrer"` to external `target="_blank"` LinkedIn links across `privacy.html`, `terms.html`, `sethimacro.html`, `sethistock.html`, `sethiportfolio.html` and `sethiquant.html`.
5. Add a simple, free analytics opt-out / objection control (and document how to reset `sethiwayLastDestination` / `sethistockValuationView`) to satisfy amended PECR before relying on the statistical-purposes or appearance exceptions.
6. Provide a clear data protection complaints route (not forced through Web3Forms if avoided) with a 30-day acknowledgement process, and plan a self-service account deletion/export path for My Workspace.
7. Publish the approved `privacy.html` and `terms.html` updates (coordinating with `main` changes in `SW-42/43/46/47/48/57`).
