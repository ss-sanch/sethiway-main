# SethiWay development queue

Updated 2 January 2027. [Launch roadmap](ROADMAP.md) · [Loading and layout](#loading-and-layout) · [Home and appearance](#home-and-appearance) · [SethiGames](#sethigames) · [Earlier assignments](#earlier-assignments) · [Handover](#handover)

Keep the existing run frequency. Select one eligible assignment per scheduled run. Earlier risk and allocation corrections retain priority. Submission links become available when agents push their progress files. For the new assignments, the brief follows the branch line.

## Current dispatch

2 January 2027 · Antigravity only. First eligible READY or REVISE in order. A changed head always goes to review, even if this table is stale. Full briefs, safety holds and review requirements below still apply.

| Task | State | Output | Expected head | Next action |
| --- | --- | --- | --- | --- |
| SW-66 | READY | gemini/sw-66-sign-in | fdabe2de594db3ba6095fb84b1d073258c5cca7e | Standalone synthetic preview only. Follow SW-66 scope below |
| SW-93 | REVIEW | gemini/sw-93-admin-health | 9806628493a76721bfd78437a1e579b49fcf2c1a | Late response check passed. Verify owner isolation and retry in browser |
| SW-94 | REVIEW | gemini/sw-94-admin-activity | ea0f05ad92c949e52dd4163cb6257b0ba3dd8b58 | Logic passed. Verify standalone table and keyboard controls in isolated Chromium |
| SW-95 | REVIEW | gemini/sw-95-admin-members | e7d476359bc27b1dfdba4ae63089bdffa7fe0b01 | Check filters and reconcile admin.html with SW-93 |
| SW-96 | REVIEW | gemini/sw-96-admin-load | fd467d74e3aa1ebcf856f60251ad05d75c5a278f | Health race confirmed. Check retry cases and retest with SW-93 |
| SW-97 | REVIEW | gemini/sw-97-admin-search | 2efe06fdb57d572ff2a626e67418835799b3d309 | Check ties, missing counts and small samples |
| SW-98 | REVIEW | gemini/sw-98-admin-quality | e29ba25c2a7f9fe639ff72ca09c1ab5f2a7da801 | Logic passed. Verify keyboard recovery and non-mutation in browser |
| SW-99 | REVIEW | gemini/sw-99-admin-funnel | 427e4aceccd518264445e5a15f209687c39c5e4e | Cohort correction verified. Browser checks pending |
| SW-100 | REVIEW | gemini/sw-100-admin-speed | 0a7ab3a4388e2a4f30510d4fb10d01710ea3ccd1 | Validate synthetic timings and duplication findings |
| SW-101 | REVIEW | gemini/sw-101-admin-retention | b92902b6421b0f55b309d48f900b60e06d2013ed | Timestamp correction verified. Browser presentation pending |
| SW-102 | REVIEW | gemini/sw-102-admin-accessibility | ec8c1fe06cf2e728f6914664aab7b51eed774de2 | Check keyboard access and reconcile admin.html with SW-93 and SW-95 |
| SW-86 | REVIEW | gemini/sw-86-concentration | 4e9ce87ed39efebaee68323f7b3ec19bed59710c | Standalone checks passed. SW-85 disposable integration only |
| SW-73 | REVIEW | gemini/sw-73-preview-journeys | 1f4e44e397a9a8a4776b244d3fef1c1713c43617 | Verify checkout isolation and integrated journey evidence |
| SW-55 | REVIEW | gemini/sw-55-calendar | 41d8bd1d5641cfd339b3eebe32a24ac6593b7e11 | Logic passed. Check full-site layout before owner preview |
| SW-38 | REVIEW | gemini/sw-38-tool-colours | c95f116dd6ecdb20f946239d075c3a8b876bc6ed | Check against current header, hold visual changes |

### SethiStock 2.1 · LIVE · 1 January 2027

Owner approved. Website and API released and [checked on 2 January](CHANGELOG.md#1-january-2027). Follow up on cold starts and real-device and signed-in checks when available.

### SethiStock 2.2 · PREVIEW · 2 January 2027

ChatGPT interactive layout review on [chatgpt/sethistock-layout-20270102](https://github.com/ss-sanch/sethiway-main/commit/9f38c57c0b7dde94ebd3bcbf25bfae38f06ad026) against a49cb8e5579a5a9108cdddc4b15bb102f12e7bcb. Financials, Competitors and Ownership have compact desktop layouts. See [review evidence](REVIEW.md#2-january-2027--sethistock-layout-review). Await owner visual approval. Keep separate from scheduled worker branches and main.

### Private dashboard queue · 30 December 2026

Owner-approved ongoing work for Gemini in Antigravity. Use existing runs, one eligible job per pass. Skip SW-90 and SW-91 from 18:00 London on 30 December. The separate 18:15 QA review covers unsubmitted cases. This expiry does not apply to SW-93 through SW-102. These private changes require coordinator checks, not owner visual review. No changes to public pages, backend, permissions, access checks, sign-in, credentials, individual records or production. No spending. Use synthetic local fixtures exclusively. Keep branches isolated against b0190407e803d69a17f5373f38a83bf690a35342. Scope is the named file or folder plus tests/sw<ID>/ and PROGRESS.md. Record reproduction steps, tests, untested behaviour, submitted SHA separately. Changes to admin.html in separate branches must be independently reconciled before release.

SW-93 · gemini/sw-93-admin-health · Improve the private Service Health section in admin.html. Distinguish waiting, stale, unavailable and healthy. Show last successful refresh and preserve known good results on failure. Test rapid clicks, late responses and partial failures. No new requests.

SW-94 · gemini/sw-94-admin-activity · Build a standalone admin-activity/ module and demo. Compare the last two complete seven-day windows from synthetic daily activity aggregates. Handle missing dates, zero baselines, time zones and partial windows. Include a compact accessible table and test trend calculations.

SW-95 · gemini/sw-95-admin-members · Improve the existing private Members section in admin.html with local filtering by existing non-sensitive status and sorting by already displayed fields. Include an empty state and clear filters. No new fields, identifiers, role actions, exports or requests. Test keyboard use and synthetic empty data.

SW-96 · gemini/sw-96-admin-load · In tests/sw96/ only, reproduce overlapping and failed refreshes with mocked owner responses. Assert that late data cannot replace newer results and errors have a retry path. Document minimal failing cases.

SW-97 · gemini/sw-97-admin-search · Create an admin-search/ standalone breakdown of existing aggregate most-searched ticker counts. Handle ties, missing counts and small samples. Include a synthetic fixture, tests and an accessible table. No individual user histories.

SW-98 · gemini/sw-98-admin-quality · Create admin-quality/ with a pure JS validator and synthetic demo for duplicate daily aggregates, malformed timestamps, missing counts and stale snapshots. Include a per-metric warning and recovery action. Do not alter data.

SW-99 · gemini/sw-99-admin-funnel · Create admin-funnel/ prototype with synthetic aggregate counts for visits, tool opens, first watchlist save and return visits. Distinguish same-cohort conversion from unrelated event counts. Disable impossible ratios. No telemetry collection.

SW-100 · gemini/sw-100-admin-speed · Under tests/sw100/ measure the private dashboard locally with mocked data for large tables and slow responses. Report request duplication, render bottlenecks, reproducible timings and prioritised fixes. No live requests.

SW-101 · gemini/sw-101-admin-retention · Build admin-retention/ standalone demo and tests for week-one and week-four return rates using synthetic aggregate cohorts. Mark immature cohorts, missing data and tiny samples. No user tracking.

SW-102 · gemini/sw-102-admin-accessibility · Review admin.html with synthetic owner fixtures. Improve keyboard focus, form labels and status announcements only. Test 320px, 390px and desktop with both themes. Keep authentication and layout unchanged.

SW-92 is reserved exclusively for the owner's 16:50 ChatGPT Connect preview on chatgpt/sw-92-connect. Do not begin before 16:50 Europe/London on 30 December. No worker may touch that branch. Gemini Chat handles research separately with no repository access.

### Afternoon checks · 30 December 2026

Antigravity only, one assignment per run. Start from b0190407e803d69a17f5373f38a83bf690a35342. Only start before 18:00 London today. No production edits or UI changes. Use synthetic data in isolated tests. Record tests run, results and minimal reproducible failures in PROGRESS.md. No credentials, spending, publication or real accounts.

SW-90 · gemini/sw-90-history-tests · Only tests/sw90/ and PROGRESS.md. Add automated browser checks with market requests held and failed. Verify the Growth example and all six model portfolios show dated saved history, that all 11 sectors render without requests for completed years, and that year rollover, stale data and a delayed response after switching views never mislabel data. Use a fixed clock and cover mobile and desktop.

SW-91 · gemini/sw-91-session-tests · Only tests/sw91/ and PROGRESS.md. Exercise guest import, mocked member A and B, sign-out during pending save and restore, rejected writes and two-tab revision conflicts. Ensure no cross-account content, false saved message or silent overwrites. Use local mocks only.

### Overnight assignments · 30 December 2026

Owner requested all three assistants overnight. Keep each independent. New preview tasks start at main 6c7cd54327636335c9a28eed9c9f987344777cd9. No account data, deployments or spending. Coordinator to review changed heads at 05:00 including SW-55 and SW-41. Preserve new READY rows until submitted. Record exact head and tests. Do not assign volunteers to these tasks.

SW-85 · ChatGPT one-off 01:00 preview, chatgpt/sw-85-portfolio-drivers. Authorised exception to development pause. My Portfolio first. Build, edit, save and reopen virtual portfolios, compare with benchmarks and optional founder portfolio, explore and copy curated portfolios, investigate long-term sector returns. No invented popularity or performance. Retain attribution as secondary detail. SW-86 remains independent, designed for user holdings. Only portfolio, Home and related preview assets and tests. Major UI review required.

SW-86 · Gemini via Antigravity, gemini/sw-86-concentration. Only portfolio-exposure/ and tests/sw86/ plus PROGRESS.md. Build a standalone reusable vanilla JS and CSS portfolio concentration panel and runnable demo for integration into SW-85. Input synthetic holdings with ids, GBP market values, sectors, currency and cash. Show largest holding, top five share, exposure by sector and currency, unknown coverage and effective number of positions. Explain denominators and aggregate duplicate tickers. Allow a user to reduce a position into cash and see before and after. Preserve total value. No edits to existing pages. Test sums, zero, missing, duplicate, invalid and all-cash cases, keyboard and responsive light/dark at 320, 390 and 1440px. Record public API, evidence and SUBMITTED in PROGRESS.md.

SW-87 · Test evidence accepted 30 December. Follow-up for the Daily Markets maintainer when authorised. Reject impossible UTC cutoff dates while retaining valid London rollover. Confirm freeze policy before changing rewards. See REVIEW.md. Original brief · Gemini via Antigravity, gemini/sw-87-daily-regression. Only tests/sw87/ and PROGRESS.md. Independently test Daily Markets and streak paths with local synthetic data. Simulate UK midnight and DST, slow/missing/invalid issues, duplicate tabs, return from Home, multiple freezes and one XP multiplier per day. Test mobile and desktop, both themes. Record failures with minimal reproducible cases, no production edits or dated content.

Gemini Chat · Existing active Wednesday 01:00 SethiWay Dev helper with synthetic tests. Check private SethiWay Dev 2026-12-30 handover if available. No repository access or publication.

### Product direction

- Now · Make full-site previews safe and reproducible. Protect stock freshness checks. Restore homepage rotation with accessible controls.
- Review · SW-78 shipped via PR #84. SW-79 has an isolated Amazon pilot in progress. Both are assigned to ChatGPT interactive. Avoid repeating the rejected research panel. Keep SW-58 in visual review.
- Explore · A personalised Home briefing explaining what changed for saved companies. Require dated sources and a useful empty state. No permission to access holdings or launch this feature.

## Assignment board

[Design guide](DESIGN.md) · [Agent rules](AGENTS.md) · [Review decisions](REVIEW.md)

| Owner | Work | Evidence and limits |
| --- | --- | --- |
| Gemini via Antigravity | Follow Current dispatch. SW-72 cleared for isolated tests only. SW-74 cleared for disposable tests only. SW-73 awaits review. SW-33, SW-41 and SW-80 released. See 28 Dec revisions. SW-36 superseded by SW-75. Preserve holds. | SW-62 released at a4c0721. SW-63 diagnosis accepted. SW-68 released. SW-27/28, SW-31/32, SW-37, SW-39–40, SW-44, SW-52–55 and SW-58 submitted. |
| Muse | SW-51 weekly public audit · Sundays 18:00 Europe/London from 27 December 2026 (reported active) | Private text handover configured for the 5am review from 28 December 2026. 27 Dec report received. Desktop observations only. Muse chat retains the fallback report. Only anonymised findings belong here. Compare with 22 December baseline and previous run. No writes, sign-ins, submissions, production changes or costs. Skip approval steps. Headless 320/390/1440 px checks pending verification. Report only widths actually tested, including on fallback. |
| Kiro | [SW-50 offline layout tests](https://github.com/ss-sanch/sethiway-main/blob/kiro/sw-50-ui-checks/AGENTS.md) | One revision requested on 5c92757. See REVIEW.md for offline layout measurements. |
| GitHub Copilot | Standby | No assigned branch. Confirm activation before allocating a separate task. |
| Claude | Optional second opinion | Review only when supplied public or synthetic evidence. No authoring or direct repository changes. |
| Local models | Off | No installation or data access authorised. |
| ChatGPT interactive | SW-42 and SW-43 · chatgpt/sw-42-home-dashboard | RELEASED on 23 Dec 2026 at 103ec26bda0262798ddd2c4288df78223335bab5. Pages run 359 succeeded. Home link and theme persistence verified signed out. Preserve these in subsequent integrations. Exclude from scheduled builds. |
| ChatGPT | SW-75 research panel declined. Keep off production. Scheduled work remains management only except the owner-authorised SW-85 preview and existing individual content tasks. | Antigravity owns SW-58. SW-59 to SW-61 remain on hold. |
| Gemini Chat | 23 Dec quiz validator received | Static review only. See REVIEW.md. Delivery method unverified. No branch or live data. Pilot brief below. |
| ChatGPT review | Coordination and independent review | Review change sets, design consistency and overlaps. Record decisions by SHA. Minor updates and backend fixes follow the coordinator release policy. |

Each run reads the current AGENTS.md and DESIGN.md from this management branch. Use the branch prefix to determine the sole owner. Skip any item marked HOLD, including its original pinned base, until the coordinator records a reviewed replacement base and removes the hold. A suggestion or a reserved branch does not indicate a running agent. Review results supersede dated snapshots above.

[Release log](CHANGELOG.md)

Owner decision 26 December 2026. Only the ChatGPT release coordinator may publish reviewed backend fixes and minor UI updates without a separate owner preview. Major public UI changes (new experiences, substantial redesigns, changed navigation or onboarding) need visual approval before publication. Workers never deploy. Verify actual diffs, provenance, scope, targeted tests and current main compatibility. Preserve authentication, permissions, user data, freshness labels and financial calculations. Never ship untested changes, secrets, destructive migrations or unrelated work. Escalate technical blockers, not routine approvals. Integrate clean patches only, omit handover files, use expected main SHA, no force. Verify deployment and affected public behaviour, roll back a confirmed regression safely. Record every release and rollback in CHANGELOG.md on this management branch with UK date, IDs, what changed, source and production SHAs, checks, status and rollback base. Log submitted work separately in REVIEW.md.

## Interactive preview · 27 December

SW-71 | output chatgpt/sw-71-visual-preview | base main at a4c0721830bb68387bad06f1fff9ad9aa0cc0df6

Owner approved SW-71. Released to main d77ab008e08be9e514ea602c14185dac0d971f31. SW-64/65/67 covered. Do not reapply stale SW-38/39 or SW-32 changes over this design.

### Owner feedback · 27 December

- SW-75 data recovery released at 1c4208e25c953b20fa197594e3bfaa92e5d46230. 27 December 2026 · SW-75 research panel declined. Do not publish the standalone panel. It duplicates existing SethiStock sections. Preserve the released data fixes and SW-77 owner shortcut. Keep production separate from review/site-preview. Follow up provider timestamps, stale snapshot writes, UK price and reporting units, ambiguous earnings dates and wider business coverage. Do not present unverified figures as live.
- SW-78 · RELEASED 29 December 2026 · approved stacked revenue chart and filing cache at 39d8991.
- SW-79 · IN PROGRESS 29 December. chatgpt/sw-79-peer-groups at 04facd2. Amazon pilot only, tested offline. Verify the full competitor research before expanding. No deployment. Review existing peer selection by business line and scale. Offer peer groups within Comparisons, explain matches, allow replacements and distinguish company financials from segment metrics. Check reporting dates and units. No separate research panel.
- SW-81 · Site-wide motion preview after SW-80. Start with subtle card lift, button press feedback, animated tab highlights and smooth dropdowns. Use consistent 150–250 ms transitions, keyboard and touch equivalents, no layout shift, reduced-motion support and both themes. Preview on Home and one tool before wider rollout.
- Minor SW-76. Macro section headings should align vertically with AI summaries. Simplify metric chips, align plot areas across columns and centre charts in light and dark modes. Review SW-32 first.
- SW-77 resolved. Owner confirmed sign-in. Admin dashboard shortcut in the homepage member menu released at d9dceeae33a3c7b73a51fb74251ddbdd27697926. No credential changes.

## Antigravity queue · gemini/ outputs only

### Preview priority · 27 December afternoon

Owner requests Gemini via Antigravity do most preview work before the 29 December reset. Take the first eligible Current dispatch item ahead of older revisions, one per run. Check actual output SHA before starting. Skip submitted or active work. SW-36 revision 2 reviewed and superseded by SW-75. Do not merge the older page. Resume pending SW-38 revision and SW-66 after these tasks. Work only on the matching gemini/ branch. Never modify review/site-preview, SW-71, main, hosting, DNS, credentials or real accounts. All three tasks are independent. Record tests, files, limitations and SUBMITTED or BLOCKED in PROGRESS.md. Coordinator integrates into review/site-preview only, after review.

SW-72 | output gemini/sw-72-preview-build | base review/site-preview at 320a382b2734c2a5c9f1df113f2883ee725d904c

Implement a repeatable static preview build in review/build.py and tests/test_sw72_build.py. Make clean reruns safe, only publish required site assets, exclude internal files and admin, prevent indexing, verify relative links and missing assets, remove preview-only dead links, block real feedback and telemetry, keep production unchanged. Exercise the built output over a local HTTP server and report the exact Render build command and publish directory. No paid services.

SW-73 | output gemini/sw-73-preview-journeys | base review/site-preview at 320a382b2734c2a5c9f1df113f2883ee725d904c

Implement offline Playwright regression tests in tests/sw73/ for the built preview at 320, 390 and 1440 px, both themes. Cover Home demo, menu and keyboard access, stock search and history, carousel, Quant allocation, Macro, Portfolio and Games navigation. Intercept external services using synthetic fixtures. Report real failures with reproducible steps and propose precise fixes, no shared UI writes.

SW-74 | output gemini/sw-74-preview-data | base review/site-preview at 320a382b2734c2a5c9f1df113f2883ee725d904c

Implement a preview-only data adapter and tests in review/data-preview.js and tests/sw74/ for public tools. Audit expected cross-origin requests from preview.sethiway.com and Render using code and offline fixtures. Handle unavailable or blocked requests with clear status and retry, preserve actual data provenance, no disguised mock or stale data, no proxy, no loosening origin or auth controls. Document script inclusion for coordinator in PROGRESS.md. Do not edit the build script or production files.

### 27 December priorities

After pending corrections, take the first eligible item in this list before older unstarted items. One per run. SW-33 is released. See REVIEW.md for the two requested revisions. Skip SW-62, SW-63 and SW-68. Existing SW-45 stays on hold. Use 320, 390 and 1440 px where relevant. Record checks and blockers in PROGRESS.md. Starter at base means unstarted.

SW-62 | output gemini/sw-62-home-closes | base main at fdabe2de594db3ba6095fb84b1d073258c5cca7e

P0 Home data. Fix missing S&P 500, Nasdaq Composite, FTSE 100 and Dow Jones closes and stale watchlist snapshots. Trace home.js historyFor caching failed promises, the 8s limit in portfolio-preview.js and snapshot age. S&P and MSFT chart responses returned 24 Dec data on 26 Dec. Test cold start, partial outage, retry without reload, weekends, stale dates, cancellation and account switch. No fabricated prices or permanent loading shimmer. Keep dated last good data only where valid. Check SW-37 overlap.

SW-64 | output gemini/sw-64-headers | base main at fdabe2de594db3ba6095fb84b1d073258c5cca7e · HOLD covered by SW-71

P1 Align logo visual size, header width, depth, gutters and selected button contrast across landing, Home and five tools. Scope shared header CSS only. Check mobile menu, keyboard, theme switching, active and hover states in both themes. Preserve SW-38 colour work and recent Home navigation.

SW-65 | output gemini/sw-65-dark-contrast | base main at fdabe2de594db3ba6095fb84b1d073258c5cca7e · HOLD covered by SW-71

P1 Dark theme pass. Use scoped appearance.css and tests. Raise contrast of Sethi prefixes, cards, controls, charts, tables and SethiScore. Prioritise Stock start, Quant and Macro. Keep blue-slate layered surfaces and restrained edges. Compare with SW-38 accents (Macro red, Stock green, Portfolio gold, Quant blue, Games violet). Avoid duplicating SW-38 or header controls. Verify light mode unchanged. Preview major restyling.

SW-66 | output gemini/sw-66-sign-in | base main at fdabe2de594db3ba6095fb84b1d073258c5cca7e

2 January dispatch · Gemini via Antigravity. Only new files in tests/sw66/ plus PROGRESS.md. Use account.html, sethiway-account.js and sethiway-members.js at a49cb8e5579a5a9108cdddc4b15bb102f12e7bcb as read-only references for a standalone offline mock of the current screen. No runtime edits, actual provider requests, registration, permissions or real identities. Exercise the cases below with synthetic fixtures, keyboard and both themes at 320, 390 and 1440 px. Verify email remains usable and cancellation creates no account. Owner visual approval required before any integration.

P1 Google and Microsoft (including Outlook.com) sign-in on the first account screen alongside email. Preview with mocked Supabase provider flows. Preserve existing member identity, saved data, sign-out and recovery. Test cancellation, redirect allowlist, duplicates, new and existing users. Document required provider registrations and secure configuration. No client secrets, live changes or enabled buttons before provider verification. Preview new sign-in UI.

SW-67 | output gemini/sw-67-stock-rotation | base main at fdabe2de594db3ba6095fb84b1d073258c5cca7e · HOLD covered by SW-71

P2 Public homepage. Rotate MSFT, AAPL, NVDA and another well-covered company slowly in the existing example. Use sourced, accurately dated figures and matching chart, logo, ticker and links per slide. Keep live and historical data distinct. Pause on focus, hover or hidden tab, provide pause and manual controls, respect reduced motion and avoid layout shifts. Preview for owner.

SW-69 | Later strategy only · HOLD until reliability and learning improvements have settled. Research target audience (students, early investors and independent researchers), acquisition experiments, retention and optional monetisation. No outreach, paywall, tracking or pricing changes now.

SW-70 | Coordinator · www DNS and HTTPS. Keep apex CNAME file. Verify www CNAME directly to ss-sanch.github.io and certificate coverage plus secure redirect after DNS access.

Gemini Chat before 29 Dec 07:30 UK · advisory queue only. Prioritise independent triage of stale prices and Home, dark theme contrast review, then verification of lesson maths and worked examples. Public or synthetic inputs only. Return findings, reproduction steps and acceptance tests. No repository edits. Assignment is not proof of delivery.



SW-58 on gemini/sw-58-foundations is on HOLD for live course overlap from 30 December. Reconcile against main before preview. Skip pending submissions unless a revision is requested. See SethiGames below for the pinned base and full brief.
Unless explicitly pinned below, each item uses the same independent base gemini/sw-01b-mobile at 6d9b52ea2b6156798438d7affc75abfe089cb558. Never stack unfinished changes. Read REVIEW.md for decisions. Select one eligible item in order, prioritising corrections. Each run can move past submitted work. Check actual remote branches before choosing.
Across all previews, use one clear heading per section. Avoid repeated units, stacked badges and tiny metadata. Keep essential context, source dates and warnings readable. For SW-31 through SW-49 use 320, 390 and 1440 px offline fixtures, report styling limitations and work on the assigned output only. Never deploy or incur costs. Create PROGRESS.md on the output if absent. Keep production data, credentials and management files untouched. For dependent features, use isolated fixtures and document interfaces until dependencies are reviewed. Record blockers once. For performance tests label simulated timings clearly.

SW-27 | output gemini/sw-27-risk-capital | base gemini/sw-16-import at 46689f30cbf2aac4eb4b9dfde17435bba70a3548
Fix SW-26 D2 and D5 in SethiQuant. Restore invested capital together with imported positions in the same session, label it clearly and distinguish excluded cash. With the SW-26 fixtures at 6d5f0c4fe1e4990db29ce3c6e952babab5049938, import £100,000 with 60% MSFT, 20% AAPL and 20% cash. Reopen without query parameters. Verify £80,000 and 75/25 on screen and in the intercepted request. For legacy or corrupt records lacking valid capital require explicit confirmation or re-import before submission. Test 60/40 with no cash, blocked storage and failed re-import. Preserve custom holdings and risk maths.

SW-28 | output gemini/sw-28-portfolio-totals | base gemini/sw-17-largest at faf0d34cb06c33873d8dad21af3283df2f5c6daa
In SethiPortfolio prevent incomplete allocations being presented as ready for Risk Lab. Match SW-16 at 46689f30cbf2aac4eb4b9dfde17435bba70a3548 for total weight including cash. Show a clear explanation and disable both risk handoffs on invalid snapshots. Test 60/20 with zero cash, 60/20 with 20 cash, reversed 60/40, missing weight and both rounding boundaries. Preserve the largest-position fix and original holdings. No backend edits.

## 28 December revision bases

Use existing isolated output branches and the exact heads and tests in REVIEW.md. SW-72 stays preview-only on 320a382b2734c2a5c9f1df113f2883ee725d904c. Use the reviewed SW-72 revision e5755bbad0e97f42bc34021ae7f35d6d7bbfd550 only in a disposable preview checkout for SW-73 integration. No hosting or public link until full-site isolation is verified. SW-74 remains independent. Preserve the 29 December preview priorities.

For SW-38, SW-55 and SW-41 the compatible target now supersedes older bases and is ec36e8947acbf5186bab68ab3426d8ab33d52ccd. Keep the approved SW-71 layout and SW-75 data handling. SW-38 should address remaining incorrect accents only. After the preview priorities and SW-38/66, process SW-55 and SW-41 corrections separately. No changes to production by workers.

## SW-51 audit follow-up

27 December observations are unverified. For SW-52 compare summary, legend and benchmark at one timestamp and test the 1M baseline and pressed state. For SW-53 compare top cards with chart and narrative dates before declaring inconsistencies. SW-55 must cover sparse late-December events and SW-41 must cover empty selection. Preserve guest access limits.

Muse reported desktop observations on 22 December at 1920 × 911 with existing browser state. Later print captures support zero sector and geographic coverage and a generic 404. They cannot establish refresh order, viewport layout or calculation errors. No mobile, signed-in or submitted journeys verified. Never reproduce personal holdings in GitHub. Use synthetic data at 320, 390 and 1440 px plus the reported width. Each task below is independent. Keep tests in a task-specific path and record actual results in PROGRESS.md. No deployment.

SW-52 | output gemini/sw-52-portfolio-snapshot | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Tests and diagnosis only. Trace initial render → Risk → return with fixed prices, then a delayed refresh, stale response and partial quotes. Capture summary, legend, period endpoints, currency, cash, flows, timestamps and return definitions at each step. Check 1M baseline and selected state. Distinguish legitimate refresh or different return definitions from mixed snapshots. Supply reproducible assertions and smallest proposed fix. Compare SW-28 scope without merging it.

SW-53 | output gemini/sw-53-macro-consistency | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Tests and diagnosis only. Compare Broad USD, 10Y–2Y, unemployment and CPI with narrative and chart values under fresh, mixed-cache and failed refresh fixtures. Record units, series, source, observation date, alignment window and narrative vintage. Separate different periods from contradictions. Recommend dated labels or stale-copy suppression where justified. Do not force unlike values to match.

SW-54 | output gemini/sw-54-risk-coverage | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Tests and diagnosis only. Reconcile invested positions, filtered and expanded rows, cash and contributors by ID. Test pending, zero, partial and full classification coverage. Explain denominators, missing metadata and clipped labels. Report loading behaviour to SW-37. Do not infer a missing position from collapsed rows.

SW-55 | output gemini/sw-55-calendar | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Reproduce the Macro calendar with a fixed 22 December 2026 clock, sparse events, both edges, year rollover and local midnight. Verify date positioning independently of event spacing. Fix confirmed defects only in calendar code and tests. Keep the current date reachable with keyboard and touch, indicate overflow and preserve event dates. Coordinate with SW-32 before integration.

### Follow-up only, pending review

- SW-34 and SW-45. Check Quant duplicate actions, pre-run zeros, input names, heading levels and Macro info controls. Preserve chart content.
- SW-39 to SW-41. Check the accessible watchlist message with saved tickers, internal shortcut icons and empty search navigation.
- SW-37 and SW-45. Review Lab default tab, internal identifier, allocation spacing, percentage precision and footer naming. Keep current styling dependencies.
- SW-32, SW-38 and SW-42 already cover plot alignment, tool accents and navigation. Homepage compaction is a suggestion.
- HOLD SW-56. Branded 404 recovery and optional clean paths for all five tools. Existing homepage links worked. Check redirects, query strings and anchors before release.

## Loading and layout

### SethiStock live quotes

SW-36 | output gemini/sw-36-stock-refresh | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Reproduce repeated MSFT timeouts and stale cache on first load and Retry. Measure time to first usable view and fresh quote separately, cold and warm. Trace duplicate requests, deadlines and races. Fix the evidenced client bottleneck. Test slow success, outage, recovery and ticker changes. Preserve timestamps and cached warnings. Never disguise cached data as live or simply extend the timeout. Record any server dependency.

[Submission 36](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-36-stock-refresh/PROGRESS.md)

### SethiPortfolio loading

SW-37 | output gemini/sw-37-portfolio-speed | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Measure when performance and holdings first become usable, with and without cache. Remove avoidable serial work and defer secondary analytics. Test slow, failed and recovered requests. No stale account data, double fetching or fabricated zeroes. Report comparable before and after timings.

[Submission 37](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-37-portfolio-speed/PROGRESS.md)

### SethiMacro alignment and charts

SW-32 | output gemini/sw-32-macro-charts | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Review every subsection, starting with Job Market & Employment. Vertically centre each heading beside its paragraph panel, including after Read more. Stack cleanly on phones. Remove the small grey boxes around figures such as US ALIGNED and WAGES. Keep meaningful values, dates and any alignment caveats in simple text or chart details. Centre plots within cards, align adjacent plot areas and legends, eliminate excess gaps and clipping. Compare Global Unemployment with US Wage Growth, then JOLTS and Nonfarm Payrolls. Preserve series, controls and calculations. Make the SethiMacro labour and inflation chart controls easier to use at phone and laptop widths. Keep titles and periods legible, group related controls and remove duplicated captions. Verify changing a period, keyboard access, missing data and the cached warning without live requests.

[Submission 32](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-32-macro-charts/PROGRESS.md)

### Distinct title colours

SW-38 | output gemini/sw-38-tool-colours | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Restore the original title accents across the hub, tool pages and menus. SethiMacro red, SethiStock green, SethiPortfolio gold, SethiQuant blue. Give SethiGames violet (#7C3AED). Keep blue primary actions, compact titles and clear contrast. Preserve financial gain and loss colours.

[Submission 38](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-38-tool-colours/PROGRESS.md)

### SethiStock before a search

SW-39 | output gemini/sw-39-stock-start | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Replace the oversized “Which company are you researching?” panel with compact recent companies and useful shortcuts to saved tickers, using existing local data. Offer a few examples for first visits. Keep the small title, search and watchlist prominent. No duplicate lists or extra quote requests. Test empty, returning and signed-out states.

[Submission 39](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-39-stock-start/PROGRESS.md)

### Long watchlists

SW-40 | output gemini/sw-40-watchlist-overflow | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Replace the long grey scrollbar and clipped chips with a single tidy row and an accessible Show all control for excess tickers. Keep every ticker reachable by keyboard and touch. Test 0, 1, 12 and 30 items, zoom, saving and removal without page overflow or layout jumps.

[Submission 40](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-40-watchlist-overflow/PROGRESS.md)

### Section links before selection

SW-41 | RELEASED 30 December | output gemini/sw-41-stock-navigation | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

On the empty SethiStock page, Financials, Comparisons, Valuation and More should show “Choose a stock first” beside the search field, announce it and focus search. Avoid repeated messages and dead fragment jumps. Restore normal section navigation once analysis is available. Test desktop and mobile menus, failed search and New Search.

[Submission 41](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-41-stock-navigation/PROGRESS.md)

## Home and appearance

### Personal Home

ChatGPT interactive only, skip both SW-42 and SW-43 in Antigravity and overnight builds.

SW-42 | output chatgpt/sw-42-home-dashboard | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Build on My Workspace. Rename the destination Home, alongside Tools and Games in shared navigation. Use existing saved stocks, recent activity and portfolio shortcuts with sensible guest and empty states. Keep the public landing page reachable through the logo. Preserve account boundaries, sign-in and deep links. Test keyboard access and narrow headers.

[Submission 42](https://github.com/ss-sanch/sethiway-main/blob/chatgpt/sw-42-home-dashboard/PROGRESS.md)

### Light, Dark and Match

SW-43 | output chatgpt/sw-42-home-dashboard | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Add a shared appearance button with Light, Dark and Match. Match follows system changes. Remember the selection before first paint and handle blocked storage. Cover the hub, Home, all tools, menus, tables, chart axes, grids and tooltips. Preserve title accents and readable contrast. Verify switching without reload or lost input.

[Submission 43](https://github.com/ss-sanch/sethiway-main/blob/chatgpt/sw-42-home-dashboard/PROGRESS.md)

### Privacy and terms review

SW-44 | output gemini/sw-44-privacy-terms | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

Inventory actual data flows for accounts, holdings, local storage, analytics, external services and deletion. Check current privacy and terms pages and links. Draft plain UK English updates covering market data limitations, simulations, game scores and optional rankings. Verify applicable guidance using authoritative sources before asserting legal requirements. Flag unknown facts, distinguish planned features, and hold publication for owner review.

[Submission 44](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-44-privacy-terms/PROGRESS.md)

### Modern styling across SethiWay

SW-45 | output gemini/sw-45-visual-consistency | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

HOLD pending SW-38, SW-42 and SW-43 combined styling and coordinator base update. Use the approved homepage typography, spacing, buttons and card styling on existing tool sections. Start with a small shared style change and before/after evidence for all five tools. Retain chart types, series, section order, calculations and controls. Avoid oversized introductions, tiny metadata, repeated badges and unnecessary copy. Respect the title palette and SethiMacro alignment.

[Submission 45](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-45-visual-consistency/PROGRESS.md)

## SethiGames

### Owner requests · 29 December 2026

SW-82 | RELEASED · 29 December 2026 | PR #83 · 65e4d18
Owner approved. Six courses and the weekly league are live. Progress or placement unlocks future lessons. Weekly Saturday 10:00 UK curriculum preview task covers banking, trading and everyday finance. Avoid duplicate course builds. SW-58 overlaps this release and must be reconciled before any merge.

SW-78 | RELEASED 29 December 2026 | PR #84 · 39d8991
Owner approved the selectable revenue stacks and aggregate YoY. Includes persistent filing cache and time-limited Apple and Amazon bundles.

SW-84 | Next SethiStock coverage update · Amazon first
Use Amazon’s [Q3 2026 disclosure](https://www.sec.gov/Archives/edgar/data/1018724/000101872426000040/R54.htm) as a regression fixture. In USD millions, online stores 68,470, physical stores 5,710, third-party seller services 46,492, advertising 19,637, subscriptions 14,006, AWS 45,984 and reported Other 1,645 sum to 201,944. Separate undisclosed amounts from reported Other. Keep geographic and product views independent. Backfill quarterly and annual history, validate totals and filtered YoY, and display percentage explained. Add more stocks in batches prioritising widely researched companies with clear disclosures. Automate refresh of expiring bundles and verify cold loads before expanding.

SW-83 | Daily Markets and streak rewards | LIVE · 29 December 2026
Owner approved the interactive preview and public release with homepage rotation and prizes. Published 6c7cd54327636335c9a28eed9c9f987344777cd9. See REVIEW and CHANGELOG. Daily editions are a separate, scoped editorial task for one dated file on main each evening. Do not assign duplicate quiz builds. Existing unrelated holds remain in effect.

### SethiGames expansion · UK build schedule

SW-58 belongs exclusively to Gemini via Antigravity. The untouched ChatGPT starter is retired. SW-59 to SW-61 remain on hold until reassigned or ChatGPT build resumes. These are earliest preview dates, not release dates. Independent review at 05:00. Do not publish automatically. Preserve the approved violet design, original characters, five existing games including Market Replay, saved XP and local streaks. Keep SW-49 separate and held.

SW-58 | output gemini/sw-58-foundations | base main at fdabe2de594db3ba6095fb84b1d073258c5cca7e
READY from 23 December 2026 at 02:00. The branch starts at the release base. Expand Finance Foundations with at least 12 additional bite-sized lessons in a clear progression covering budgeting, saving, debt, inflation, returns and diversification. Include worked feedback, graduated difficulty, a review of mistakes and a way to resume. Test calculations, completion, keyboard and mobile use, existing progress and no duplicate XP.

SW-59 | output chatgpt/sw-59-courses | HOLD until 30 December 2026 and SW-58 accepted
Add two selectable courses, Investing Basics and Reading Company Accounts, each with at least six short interactive lessons and an end-of-course challenge. Include varied fictional scenarios, explanations and separate course progress. Verify answer maths, navigation, resume and streak continuity.

SW-60 | output chatgpt/sw-60-sound | HOLD until 6 January 2027 and SW-59 accepted
Design original, subtle sound cues for selection, correct answers, retry, XP, streak milestones and completion. Start after interaction only. Provide a visible mute control and volume setting that persist locally. Test silent fallback, mobile, repeat taps, no overlapping playback and equivalent visual feedback.

SW-61 | output chatgpt/sw-61-motion | HOLD until 13 January 2027 and SW-60 accepted
Extend the original fox and bird with expressive coaching, encouragement and victory poses. Animate lesson transitions, XP gains, streak milestones and course completion. Keep feedback responsive and readable. Test reduced motion, dark mode, mobile performance and keyboard focus.

For SW-58 to SW-61 use sethigames.html, academy.js, academy.css, isolated Games modules and assets, tests/test_academy.py, Games-only tests and PROGRESS.md. Use fictional data only. No shared header, account, database or investment engine edits. Each later item needs an exact compatible base pinned by review after acceptance of its predecessor. Prefer the accepted Games commit, including an unreleased preview when it contains the whole sequence. Keep review history and check intervening main changes. A dated item becomes READY only when the date and prerequisites are met. No other agent may implement these IDs.

### Released Games and navigation

23 December 2026 · SW-46/47/48/57 RELEASED by explicit owner approval at [fdabe2d](https://github.com/ss-sanch/sethiway-main/commit/fdabe2de594db3ba6095fb84b1d073258c5cca7e). [Preview evidence](https://github.com/ss-sanch/sethiway-main/blob/caa101925c8f1bc1e24bdd68b956541cfee7070b/PROGRESS.md). Five games, local streaks and XP, tool links and member menus. Verified all five cards, Money Tree launch and homepage links on the public site as a guest. Member checks used fixtures. No rebuild or automatic release.
 
### Opt-in leaderboard

SW-49 | output gemini/sw-49-games-ranking | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9

HOLD pending SW-48 scoring and SW-44 privacy review and coordinator base update. Preview a cross-game leaderboard with rankings, ties, personal position and an opt-out. Use synthetic aliases and totals only. Keep emails, holdings and real identities out. Document server-side score validation, duplicate prevention and deletion. Real player sharing requires privacy review and a separately approved implementation.

[Submission 49](https://github.com/ss-sanch/sethiway-main/blob/gemini/sw-49-games-ranking/PROGRESS.md)

## Earlier assignments

SW-31 | output gemini/sw-31-valuation | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9
Improve the lower SethiStock valuation section. Place assumptions beside the DCF results on wide screens, stack on mobile and put explanations behind one accessible disclosure. Preserve every input, unit, warning, calculation and chart. Test changing and resetting assumptions against the pinned base with identical synthetic inputs and outputs.

SW-34 | output gemini/sw-34-risk-layout | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9
Tighten SethiQuant Market Risk Lab before analysis. Reduce empty space and put the action near the portfolio inputs. Preserve the hypothetical holdings warning and guide. Check invalid weights, baseline and comparison with intercepted synthetic data, with no changes to risk maths or import logic.

SW-35 | output gemini/sw-35-replay-review | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9
Add an optional quarter-by-quarter review of which decision changed the result most against the previous SethiGames replay. Separate each quarter's portfolio return difference from compounded wealth. Test changed weights, ties, switching cases and reset. Preserve the existing game, hypothetical labels and privacy.

SW-29 | output gemini/sw-29-stable-stats | base gemini/sw-24-stock-overview at 1846bfa5e2663963e36db8f7a8740337552dc5be
Skip this older task. The stable panel shipped on main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9. Original brief follows for reference only. Keep the SethiStock stats panel and adjacent price chart stable when switching Key Stats, Technicals and Risk. Use scoped layout and existing blue accents. Preserve data, focus and controls. With sparse and long synthetic values measure panel height and chart position before and after each switch at 390 and 1440 px. No clipped values, inaccessible rows or page overflow. Distinguish fixture styling from genuine rendering.

SW-30 | output gemini/sw-30-return-preview | base gemini/sw-12-preview at fabc48d1ad89de1feb22cab1d800215602eea7ea
Prepare an isolated return-journey preview. Port only reviewed history changes from e7a928ce164f6fdcc2163a15007a853af1b1fc5a and quote-time changes from 529e85f388bff6da3e7be42e557e5b95b67144ab with their relevant tests. No merges or source branch edits. Use the existing dated Continue reader. Verify a successful AAPL visit survives a failing direct URL and refresh, correct fragment, Clear, delayed ticker switch, older cached quote and invalid future quote. Show visit date separately from quote time. Test with intercepted fixtures at 390 and 1440 px.

SW-14 | output gemini/sw-14-preview-render | base gemini/sw-12-preview at fabc48d1ad89de1feb22cab1d800215602eea7ea
Skip until real local assets are available. Do not repeat the SW-06 dependency check unchanged. Verify the accepted preview with real Tailwind styling and Plotly 2.27.0 using locally available assets and intercepted fixture data. Tests and SW-14.md only plus progress. Verify computed responsive styles and a real Plotly trace before judging either width. At 390 and 1440 px test card and keyboard search to MSFT Price Chart, focus below header, no horizontal overflow, then AAPL Save and Test risk. Keep screenshots private. If real assets are unavailable, record the missing dependency once and move on. No substitute renderer or live requests.

SW-15 | output gemini/sw-15-watchlist-return | base gemini/sw-04-visitor at 9d47353933946b7e26c6712001d9fc5c5fb44830
Test returning guest watchlists in isolation using local synthetic quotes. Limit changes to tests/sw15/, SW-15.md and progress. Save MSFT twice through separate visits without creating duplicates, add AAPL, reload, remove only MSFT and check AAPL survives. Test storage denied and cancelled sign-in. Verify visible state against stored symbols and flag any false success. Intercept external calls. No real account or new tracking.

## Assigned to Kiro only

SW-50 | output kiro/sw-50-ui-checks | base kiro/sw-50-ui-checks starter at 2e9aaeb1efec6cb5b58cbe3d9a146d269e74f4b3

Use the [starter instructions](https://github.com/ss-sanch/sethiway-main/blob/kiro/sw-50-ui-checks/AGENTS.md). Work only under tests/sw50/ and in PROGRESS.md. Compare against the immutable starter SHA, which adds instructions to main a3079e0196cfd2ca05afdd69acc8982d3f4608f9. Keep the starter AGENTS.md out of any future integration. Gemini must skip this assignment.

## Blocked
SW-06 | gemini/sw-06-visual at 5bfca79f25145d70bc9b179f02ebec651f825d1d | base 6d9b52ea2b6156798438d7affc75abfe089cb558. Resume only after real styling and chart assets become available.

## Handover

Gemini Chat pilot (manual until verified). Draft five fictional company quiz questions as JSON with question, three options, correct index and explanation. No private inputs. Return via a private document for review. Verify receipt, arithmetic, ambiguity and schema before considering reuse. Do not block SW-46 on this pilot.

Check each output branch's PROGRESS.md for its own ID. Skip SUBMITTED, BLOCKED and accepted work unless REVIEW.md explicitly requests a new revision for the current SHA. Skip active work under six hours old. Resume stale partial work only if safe. Never force push. No available work means stop immediately. For each submission append the ID and SUBMITTED or BLOCKED, tested base SHA, tests, unresolved limitations and preview steps to PROGRESS.md on its own output only. Verify pushed SHA. Do not repeat a blocked attempt without a changed condition.
## History

Released 29 December 2026 · ec36e8947acbf5186bab68ab3426d8ab33d52ccd · Letter badges retained pending approved marks.

SW-80 | output gemini/sw-80-home-rotation | base main at 1c4208e25c953b20fa197594e3bfaa92e5d46230

Animate the homepage company change with a short crossfade, gentle slide and coordinated bar transition. Keep dimensions stable and never interpolate between unrelated financial figures. Respect reduced motion. Fix automatic rotation in the existing public homepage card. Manual ticker selection currently switches off rotation indefinitely. Resume after 12 seconds when interaction ends unless deliberately paused or reduced motion applies. Keep keyboard access, reading time, background tab controls and explicit Play. Replace letter placeholders with accurate locally served Apple and Alphabet (GOOGL) marks using approved assets, with readable fallbacks in both themes. Test desktop, mobile, manual selection, focus, hover and reduced motion. Limit to company-example.js, scoped homepage styles, logo assets and tests/sw80. Submit for review.


Released 29 December 2026 · ec36e8947acbf5186bab68ab3426d8ab33d52ccd

SW-33 | output gemini/sw-33-holdings | base main at a3079e0196cfd2ca05afdd69acc8982d3f4608f9
Make SethiPortfolio open positions sortable by weight and return with accessible headings. Preserve default order, search, expansion, unavailable values and links. Test ties, negatives, clearing search and refresh. No reordering of source holdings or changes to calculations.


27 December 2026 · Released at e83e1bfb7d680092e12115982308d9ba0f3de305

SW-68 | output gemini/sw-68-footer-year | base main at fdabe2de594db3ba6095fb84b1d073258c5cca7e

Quick fix before 1 January. Update copyright years automatically in every public footer using UK year, consistent SethiWay spelling. Test 31 Dec 2026 and 1 Jan 2027. Leave financial years, legal effective dates and historical data unchanged. Keep patch isolated from unrelated HTML changes.


27 December 2026 · Accepted diagnostic evidence only

SW-63 | output gemini/sw-63-stock-freshness | base main at fdabe2de594db3ba6095fb84b1d073258c5cca7e

P0 Quote reliability. Independently test submitted SW-36 against MSFT, AAPL, NVDA and one UK ticker. Distinguish live quotes, historical charts and cached analysis. Add offline regression cases and record gaps with route, timing and provider evidence. No duplicate SW-36 implementation. Scope tests/sw63 and progress only. Flag backend follow-up separately.

SW-01B submitted. SW-03 audit received. See Git history for earlier briefs.

SW-02 accepted in isolation on 17 December 2026 at 68ce3b6de445ebcba7203ff1bc5b4be2c51de482.
SW-04 accepted in isolation on 17 December 2026 at 9d47353933946b7e26c6712001d9fc5c5fb44830.
SW-05 accepted in isolation on 17 December 2026 at b472519a7d0d90299c218867c6217a22bf4cb955.
SW-07 accepted in isolation on 17 December 2026 at 02236b664439c2e0d5ab82f75e55171698c57675.

SW-08 accepted for isolated review on 18 December 2026 at 170059dc46a5ebe692ccb2d82f7941906ed95668.
SW-09 accepted for isolated review on 18 December 2026 at cd834f6f083b9003219c2356e5311efe7e198e60.
SW-12 accepted for fixture preview only on 18 December 2026 at fabc48d1ad89de1feb22cab1d800215602eea7ea.

SW-10 accepted in isolation on 19 December 2026 at bf3c3a7c17017bcc59d4380ed845d63c5ad57152.
SW-11 accepted as audit evidence on 19 December 2026 at ae3dbaeca2179bb487f2e2449aa24899bf54961e.
SW-13 accepted in isolation on 19 December 2026 at 7a12ea6f741c3ee700c7763ed2be8040f4d4bf9f.

SW-17 accepted in isolation on 20 December 2026 at faf0d34cb06c33873d8dad21af3283df2f5c6daa.
SW-20 accepted for fixture preview on 20 December 2026 at 99b7ab4de0c6b944d165cd6e0248b809aa2b5012.
SW-21 accepted for fixture preview on 20 December 2026 at 06c033b57b97f93a9b896d3843f5d95613d06cee.

SW-16 accepted in isolation on 21 December 2026 at 46689f30cbf2aac4eb4b9dfde17435bba70a3548.
SW-18 accepted in isolation on 21 December 2026 at c5522efcaa0ac7c93d23dbc9cd733107c2486d7d.
SW-19 accepted as diagnostic evidence on 21 December 2026 at 4e78bc39f1e328ffe6e94e748c90c95779e3233e.
SW-22 accepted as diagnostic evidence on 21 December 2026 at e7a1512e5d5964a6450c044dc2c2a1d08cc1225c.

SW-23 accepted in isolation on 22 December 2026 at e7a928ce164f6fdcc2163a15007a853af1b1fc5a.
SW-24 accepted for fixture preview on 22 December 2026 at 1846bfa5e2663963e36db8f7a8740337552dc5be.
SW-25 accepted in isolation on 22 December 2026 at 529e85f388bff6da3e7be42e557e5b95b67144ab.
SW-26 accepted as audit evidence on 22 December 2026 at 6d5f0c4fe1e4990db29ce3c6e952babab5049938.
