# SethiWay release log

Major public UI changes require a preview. Each release records its status, scope, checks and rollback reference. Unreleased submissions are tracked in REVIEW.md.

## 1 January 2027

### SethiStock 2.1 · LIVE · verified 2 January

The owner approved the blue SethiWay layout with green stock accents. The API shipped first, followed by six research sections with annual and quarterly statements, valuation tools, peer comparisons, institutional holdings and guarded touch navigation. The release also refreshes older stock data missing statement or currency fields. No database migration.

| Component | Reviewed source | Production | Rollback base |
| --- | --- | --- | --- |
| Website | fbd3c4ccffe214fa4d4e2c066225b9d064dfe96d | [f90ddf95830b77358f6aebcfff2ace5042cc6f3b](https://github.com/ss-sanch/sethiway-main/commit/f90ddf95830b77358f6aebcfff2ace5042cc6f3b) | 6987f232bc7330ef4cf50b8709f120714aa7746a |
| SethiStock API | e7e367e070ff551c8c71be1f79cb3890d02d9684 | [1a4cf411047c6b13b56ccef689f3d1ccfcef6645](https://github.com/ss-sanch/SethiStock/commit/1a4cf411047c6b13b56ccef689f3d1ccfcef6645) | 502e2c343be2cc972d3f212ee6220e17f86d2e52 |

- All nine deployed web assets matched the release. Public Chromium checks covered all six sections at 320, 390, 1,024 and 1,440 px, MSFT annual and quarterly figures, three peers, ten holders and a cached close dated 31 December. The TSM API returned USD for trading and TWD for reporting. A first MSFT load timed out and one swipe was missed. Both paced and fast reruns passed ten transitions each. Monitor first-load latency.
- Four offline website checks and four API tests passed. Guest, simulated member, watchlist, valuation and portfolio checks used isolated data. No real sign-in, account writes, physical phone, Safari or Firefox verification.
- If rollback is necessary, revert the website release first, preserving later work. The added API fields are backwards compatible. Release status excludes the separate 2.2 layout preview.

## 30 December 2026

- SW-41 · LIVE. Empty SethiStock section links now announce the need to choose a stock and focus search. Source 99b2852d2431c8648b45f91376445c6ff0930286. Production 8a3fbffd945ce7e9d738105865b42671909bac32. Rollback base 22103f62fec1985c9172f2aaa3d3c7b4c3a74e3b. Syntax and four synthetic empty/loaded link checks passed. Public HTML, JS and CSS matched byte for byte and public JS passed the same fixture.

## 29 December 2026

- SW-33 and SW-80 · LIVE. Sort open positions by weight or return, handle unavailable weights, and resume homepage company rotation after interaction. Letter badges retained. Sources 46744974ba598dcdffdc1f5f0c3641da7620f5de and 70af30bd01491059fc71228f8d1ae1592e76d8f8. Production ec36e8947acbf5186bab68ab3426d8ab33d52ccd. Rollback base 1c4208e25c953b20fa197594e3bfaa92e5d46230. Expected-head fast-forward, three runtime files only. Portfolio logic suite and synthetic DOM, timer and fallback checks passed. All three public assets matched Git blobs at normal URLs after cache refresh. No rollback.

## 27 December 2026

- SW-62 · LIVE. Home indices and watchlist retry, dated stale prices and account-switch cancellation. Source 94241082238a58d28c58d2e10b9adb2d81356492. Production a4c0721830bb68387bad06f1fff9ad9aa0cc0df6. Rollback base e83e1bfb7d680092e12115982308d9ba0f3de305. Node 8/8 and synthetic Chromium Home, SW-62, appearance and Games checks passed. All six public files matched. No live account or provider guarantee.

- SW-68 · LIVE. Seven public footers use the UK calendar year and consistent SethiWay spelling. Source caba17e19c3c32c34863ed7859fa3b554ff1f92a. Production e83e1bfb7d680092e12115982308d9ba0f3de305. Rollback base fdabe2de594db3ba6095fb84b1d073258c5cca7e. Expected-head fast-forward, eight matching runtime patches only. 28 synthetic rollover checks across Tokyo and New York passed. HTTPS 200 and matching Git blob hashes for all seven pages and script on sethiway.com. Deployed script passed simulated 2027 DOM checks for each footer. No independent visual browser run. No rollback.

## 23 December 2026

- SW-46/47/48/57 · Published five finance games, local streaks and XP, direct homepage tool links and member menus. Preview caa1019. Production fdabe2de594db3ba6095fb84b1d073258c5cca7e. Public navigation, five game cards and first lesson checked. Member tests used fixtures. Previous main 103ec26bda0262798ddd2c4288df78223335bab5.
- SW-42/43 · Published personal Home and light, dark and system appearance controls. Production 103ec26bda0262798ddd2c4288df78223335bab5. Pages run 359 and guest navigation and theme checks recorded. Previous main a3079e0196cfd2ca05afdd69acc8982d3f4608f9.


## 27 December 2026 · SW-71 · LIVE

Owner approved the seven-page redesign. Source f2d34016d348ae9bef158a0dea264e6845e607d9, production d77ab008e08be9e514ea602c14185dac0d971f31, rollback base a4c0721830bb68387bad06f1fff9ad9aa0cc0df6. Shared headers and themes, tool accents, historical company rotation, Stock recent research, watchlist controls and score, Macro and Portfolio presentation, Quant allocation ring. Retained production accounts. Excluded demo build and handover. Verified all 13 deployed assets byte-for-byte. SW-71 Chromium tests passed again. No live sign-in tested. AMZN stale snapshot tracked separately.

- SW-77 · LIVE. Homepage owner menu now links directly to admin.html when sethiway_is_owner confirms the current session. Verified guest, member, owner and delayed sign-out responses with synthetic accounts and compared the deployed assets. No identity or authorisation policy changes. Production d9dceeae33a3c7b73a51fb74251ddbdd27697926. Rollback base d77ab008e08be9e514ea602c14185dac0d971f31.
- SW-75 · LIVE data handling only. Quote and full analysis begin alongside the public snapshot, with separate 16s and 60s budgets, one transient failure retry within the analysis budget, and a non-blocking wake probe. Reject snapshots without evidence of a recent price, filter dated prices over seven days old and distinguish the chart close from quote time. A close alone cannot trigger a valuation. Suppress ambiguous upcoming earnings dates. Production 1c4208e25c953b20fa197594e3bfaa92e5d46230. Rollback base d9dceeae33a3c7b73a51fb74251ddbdd27697926. Public HTML matched. Synthetic recovery and outage, visual and 48 browser checks passed with the updated price semantics.
- SW-75 · PREVIEW DECLINED. SethiStock 3.0 company research, annual financials, stock comparisons, SethiScore breakdown and earnings. Source 5bd0f111a4a5608a74ba7bb50435981f428d1d57. Hosted preview b3f9e34c69b8f062c304ad84be43adc07f6e6f24. Previous review copy 320a382b2734c2a5c9f1df113f2883ee725d904c. Keep review-only build and sample accounts out of production.
- 27 December 2026 · SW-75 research panel declined. Do not publish the standalone panel. It duplicates existing SethiStock sections. Preserve the released data fixes and SW-77 owner shortcut.

## 29 December 2026 · SW-83 · LIVE

Owner-approved Daily Markets preview 487f9d44a464565d4cd991c2fe462614daf092f7 plus homepage rotation and shared streak rewards. Production 6c7cd54327636335c9a28eed9c9f987344777cd9. Rollback base 39d89914c270d27dd921c62cf3d66fd18edb5876. Includes five sourced questions, topic and difficulty choices, dashboard customisation, personal XP, freezes and multipliers. Four Chromium suites, data and rewards checks passed. Live public quiz, date, flame timeline and carousel link verified. First editorial run scheduled at 22:30 London on 29 December for 30 December, then nightly. No unrelated deployment.



### 30 December 2026 · SW-92 · LIVE

Owner approved Connect visually. Source 64c07ddf239228b52f76c768c5306dd4ff6c55d5, production d29946e29d3712e4c4c667da477a52bf331e794f, rollback base b0190407e803d69a17f5373f38a83bf690a35342. Nine runtime files only. SethiStock to funded virtual portfolio to SethiQuant. Model and synthetic Chromium journeys passed including conflicts and account isolation. Public MSFT example accepted £500 against £800 cash and disabled saving at £900. No live account writes, remote simulation or fresh quote verification. No rollback.

### 31 December 2026 · SW-92 follow-on · LIVE

Owner approved the single-page SethiMacro portfolio scenarios preview ded59d3239bc6645cc51495d47bc0f5ea0b21b5c. Production d6d2feb4d4b78ec72543e1fd40a4ec8ccba5d319. Rollback base f03a05494abe331612011ecb476a0c95c946d6d6. Nine runtime files only. Import saved or model portfolios, test five historical proxies and three editable examples, optionally compare weights using SethiQuant on the same page. The standalone Quant tool is unchanged. Seven model checks, synthetic scenarios and existing SW-92 model and browser suites passed. GitHub Pages run 52876627114 succeeded. Nine public files and 13 dependencies matched byte for byte. Isolated guest replay of downloaded public assets passed model selection, COVID crash, inline analysis, mobile Brexit edits and width check. No real account, live API or physical device checks. No rollback.
