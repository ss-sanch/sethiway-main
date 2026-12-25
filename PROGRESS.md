# SW-44 Progress

- **ID:** SW-44
- **Status:** SUBMITTED
- **Owner:** Gemini via Antigravity
- **Output branch:** `gemini/sw-44-privacy-terms`
- **Pinned base:** `main` at `a3079e0196cfd2ca05afdd69acc8982d3f4608f9`
- **Date:** 25 December 2026
- **Publication hold:** Live `privacy.html`, `terms.html` and application HTML/JS files were **not** modified. Draft plain UK English updates are held for owner review in `docs/sw-44-privacy-terms-review.md`.

## Queue selection

Fetched `overnight/sethiway-pilot` and read `AGENTS.md`, `BACKLOG.md`, `REVIEW.md` and `DESIGN.md`. Earlier eligible Gemini items in queue order (`SW-27`, `SW-28`, `SW-52`–`SW-55`, `SW-36`, `SW-37`, `SW-32`, `SW-38`, `SW-39`, `SW-40`, `SW-41`, and `SW-58`) already exist on remote branches with `SUBMITTED` status and no revision requested in `REVIEW.md`. `SW-42` and `SW-43` are ChatGPT-interactive only (released), `SW-45`, `SW-49`, `SW-56` and `SW-59`–`SW-61` are on `HOLD`, and `SW-50` belongs to Kiro. **SW-44** was the first eligible unassigned `gemini/` item.

## Changed paths

- `docs/sw-44-privacy-terms-review.md` — Data flow inventory (accounts, watchlists, paper portfolios, `localStorage`/`sessionStorage`, cookies/IndexedDB/SW absence, telemetry, AI endpoints, Web3Forms contact forms, external services/CDNs, deletion/retention/user controls), audit of current legal pages and site links, separate read-only note on post-base `origin/main` (`fdabe2de594db3ba6095fb84b1d073258c5cca7e`) additions, authoritative UK legal guidance checked on 25 December 2026, `[OWNER TO CONFIRM]` checklist, and draft plain UK English Privacy Notice and Terms of Service (with planned optional rankings under `SW-49` separated).
- `tests/sw44/test_sw44_privacy_terms.py` — Offline static inventory, link-audit, secret-redaction and headless Chromium verification suite (`320 × 740`, `390 × 844`, `1440 × 900`).
- `PROGRESS.md` — This submission record.

## Key findings summarised

- **Broken and missing legal links:** `sethiquant.html` lines 928–929 link Privacy Policy and Terms of Service to `#` (also still broken on `origin/main`). `sethigames.html`, `market-risk-lab-v2.html`, `admin.html` and `sethiportfolio-admin.html` have no legal links. `account.html` links to `privacy.html` inside `#auth-panel` only (no Terms link, and no footer links once signed in).
- **`terms.html` defects:** Wrong `<title>Privacy Policy | Sethiway</title>` (line 6), footer active highlight sits on `Privacy Policy` instead of `Terms of Service` (lines 51–52), US spelling `"behavior"` (line 34), and omits SethiPortfolio, SethiQuant, Market Risk Lab V2 and SethiGames.
- **Mobile navigation and CDN-failure layout on legal pages:** Both `privacy.html` and `terms.html` hide `Back to Hub` below `768 px` (`hidden md:flex`), and `logo.png` (`1024 × 179`) has no HTML dimensions or local CSS fallback, causing horizontal overflow (`712 px` at `320 px`, `642 px` at `390 px`) when Tailwind CDN is unavailable.
- **Undisclosed data flows:** Direct browser insert to Supabase `markowitz_telemetry`, Render `/api/telemetry/sethistock-load` timing logs, `sethiway_member_activity` UTC attendance dates, AI synthesis endpoints (`/quant/markowitz-ai` and Macro AI), CDN scripts/fonts, differing Web3Forms field sets, and no self-service account deletion or data export in the repository.
- **UK guidance checked (25 December 2026):** Confirmed via live `ico.org.uk`, `gov.uk` and `fca.org.uk` sources that Data (Use and Access) Act 2025 (DUAA) provisions are now in force (confirmed 19 June 2026), including mandatory data protection complaints handling (30-day acknowledgement), PECR's updated storage/access exceptions (*statistical purposes* and *appearance* require clear information **and** a simple, free means of objecting — `sethiway_visitor_id` currently has no opt-out), and children's higher protection matters (AADC consideration for Games/future rankings). Not formal legal advice.
- **Redaction:** No raw Supabase keys, JWTs or Web3Forms UUIDs appear in `docs/sw-44-privacy-terms-review.md`, `tests/sw44/test_sw44_privacy_terms.py` or `PROGRESS.md`.

## Checks run (offline only)

Command:

```bash
python3 tests/sw44/test_sw44_privacy_terms.py --screenshots /tmp/sw44-shots
```

Environment: `Python 3.12.16`, `playwright 1.65.2`, `chromium 159.0.8154.6`. All external hosts were aborted offline (`cdn.jsdelivr.net`, `cdn.plot.ly`, `cdn.tailwindcss.com`, `sethistock-api.onrender.com`).

- **Result:** PASS — **120 assertions, 0 failures**, `0` page errors.
- **Static checks (62 assertions):** Verified absence of `document.cookie`, `indexedDB`, `serviceWorker` and Cache API; presence of all documented storage keys, telemetry/AI/form endpoints and SethiGames CSP; absence of self-service account deletion UI/RPC; exact reproduction of `terms.html`, `sethiquant.html`, `account.html`, missing-link and missing-`rel="noopener"` findings; required doc sections and authoritative URLs; no raw secrets/UUIDs in SW-44 files; `privacy.html` and `terms.html` left untouched on the pinned base.
- **Browser checks at `320 × 740`, `390 × 844` (`has_touch=True`) and `1440 × 900` (58 assertions):**
  - `privacy.html` and `terms.html`: single `<h1>`, semantic `nav`/`main`/`footer`, zero cookies, `lang="en"`, first `Tab` focuses logo link to `index.html`, and `sethiquant.html` footer shows two dead `#` links at all three widths.
  - Raw CDN-blocked load measured `1032 px` scroll width (`712 px` overflow at `320 px`, `642 px` at `390 px`, `0 px` at `1440 px`) due to unsized `logo.png`.
  - With a minimal local fixture CSS stub solely for `.h-10`, `.h-8`, `.w-auto`, `.hidden` and `md:flex`, overflow dropped to `0 px` and `Back to Hub` reproduced as hidden at `320` and `390 px` and visible at `1440 px`.
  - Private screenshots saved outside the repo (`/tmp/sw44-shots`) were inspected for `privacy-390.png` and `terms-1440.png` (showing unstyled offline rendering and missing mobile `Back to Hub` link).

## Limitations and untested areas

- **No genuine Tailwind/CDN visual styling:** `cdn.tailwindcss.com`, `cdn.plot.ly` and `cdn.jsdelivr.net` were blocked offline. Visual polish, colour contrast and sticky layout of the live styled `privacy.html` and `terms.html` pages remain unverified. Minimal fixture CSS tested only logo sizing and the `hidden md:flex` responsive breakpoint.
- **Not legal advice / backend unknowns:** Backend source code (Render Python services, upstream market-data/FRED/LLM vendor contracts, server HTTP log retention, Supabase region/backups, Web3Forms retention, ICO fee status) is not in this repository and is flagged `[OWNER TO CONFIRM]` in the review document.
- **Post-base changes inspected read-only only:** New files released on `origin/main` at `fdabe2de594db3ba6095fb84b1d073258c5cca7e` (`appearance.js`, `academy.js`, `home.js`, `home-nav.js`, updated `sethigames.html` and `sethiway-account.js`) were read via `git show` for inventory accuracy only; browser tests ran against the pinned base `a3079e0`.
- **Untested environments:** Real mobile devices, Safari/iOS WebKit, Firefox, screen readers (VoiceOver/NVDA/TalkBack), live Supabase Auth/RLS behaviour, Web3Forms delivery and `api.web3forms.com` / Render / Supabase server-side logs were not tested.
- **No app edits / no release:** Publication of updated legal pages and code fixes (broken `sethiquant.html` links, `terms.html` title/highlight, mobile nav, analytics opt-out, self-service deletion) are deferred until owner sign-off.

## Preview steps

1. Check out `gemini/sw-44-privacy-terms`.
2. Open `docs/sw-44-privacy-terms-review.md` to review the inventory, UK guidance notes, `[OWNER TO CONFIRM]` checklist and draft Privacy Notice / Terms of Service text.
3. Run the offline verification suite:
   ```bash
   python3 tests/sw44/test_sw44_privacy_terms.py
   ```
   Optionally add `--screenshots /tmp/sw44-shots` (outside the repository) to capture offline renders.
4. For manual inspection of the current live legal pages, serve locally (e.g. `python3 -m http.server 8000`) and open `http://localhost:8000/privacy.html` and `http://localhost:8000/terms.html` — confirm `terms.html` still displays the old `Privacy Policy | Sethiway` tab title and `privacy.html`/`terms.html` remain dated 24 August 2026 (held pending owner approval).
