# SW-03 product audit • 15 December 2026

Tested revision `6d9b52ea2b6156798438d7affc75abfe089cb558` (gemini/sw-01b-mobile). Branch `claude/sw-03-audit`. Report only, no code changed.

## Tested coverage
- Homepage, SethiStock (MSFT), SethiMacro, SethiPortfolio and SethiQuant at 390×844 and 1440×900 in headless Chrome. Local server, all backends intercepted with `tests/fixtures/sw01-msft-fixtures.json` (mock data), plus a forced 503 path for SethiStock. No sign-ins, production data or paid services.
- MSFT journey: homepage example → SethiStock → Save → Add to Portfolio → SethiPortfolio → SethiQuant Market Risk Lab → homepage return.
- Calculation spot-check: `dcfValue` in `sethistock-valuation-v2.js`, synthetic inputs (FCF 100, 10 shares, 5% growth, 10% rate, 5 years). Exit multiple 15× gives 162.45 and Gordon at 2% gives 144.62, both matching an independent calculation to 1e-12. Rate ≤ perpetual growth correctly returns null.
- Public SimplyTK pages: https://simplytk.com/ and https://simplytk.com/explore.

**Limitation:** the sandbox cannot resolve `cdn.tailwindcss.com` or `cdn.plot.ly`, so pages rendered unstyled and charts did not draw. Visual polish, spacing, clipping and keyboard focus are **untested**. Screenshots exist as private Antigravity artefacts but do not represent the live design. Findings below are behavioural, from DOM state and code.

## Observations (measured)
1. **Add to Portfolio is a dead end.** It opens `sethiportfolio-admin.html?action=buy&ticker=MSFT`, which shows "Locked … ADMIN SECRET". No visitor can complete the step.
2. **The ticker is lost at the risk stage.** SethiQuant `#section-var` loads with empty positions and no mention of MSFT. The only bridge is "Import SethiPortfolio", which imports the owner's portfolio.
3. **A failed load looks live.** With every SethiStock API call returning 503 for 40 s, `#error-message` stayed hidden, the bubble read "Connecting to market data...", the status chip read "Live", and the dimmed dashboard showed placeholder "AAPL" and "$0.00". No retry control appeared.
4. **Data age is not shown.** On success the chip reads "Live" with no time. The homepage reads "Continue: SethiStock · MSFT →" with no date and no price age.
5. **Navigation language is inconsistent.** The CTAs read "Launch Dashboard", "Launch Application", "Unlock Vault" and "Launch Terminal". Page titles read "Global Terminal", "Proprietary Analytics", "Investment Journal" and "Quantitative Engine". A first-time student cannot tell which tool answers which question.
6. SethiPortfolio with empty fixture data shows "Unable to load live portfolio data" and "Unable to load holdings", with no example or next step.

## Hypotheses (need confirmation)
- `dcfValue` discounts at WACC but divides by shares without subtracting net debt. `stockInputs` computes `netDebt` but only uses it for the debt weight. Ask the owner whether the per-share figure should include an equity bridge. Assumptions are left unchanged, as AGENTS.md requires.
- The "Live" chip during failure may be partly caused by the missing Plotly CDN. Re-run with local assets.

## SimplyTK patterns and original adaptations
- **A dated daily reason to return** (simplytk.com: "Daily Challenge #132, 40 people have played today", "Closing soonest"). Adaptation: one small, optional "Today" line on the hub. It shows a watchlist ticker's move with its data date, plus one two-minute question linked to a tool, such as "If the discount rate rises 1pp, what happens to MSFT's DCF value?". No leaderboard and no new dashboard.
- **A goal-grouped explore index** (simplytk.com/explore: counted categories plus one search box). Adaptation: rename each tool card's CTA to the question it answers ("Understand the economy", "Research a company", "Track a portfolio", "Stress-test risk"). Keep the current colours and brand.

## Five ranked improvements

| # | Improvement | Reproduce | Impact | Effort | Acceptance test |
|---|---|---|---|---|---|
| 1 | Honest failure state | Mock all `sethistock-api` calls as 503 and open `sethistock.html?ticker=MSFT` | High: stops users reading a fake price | S–M (overlaps SW-02) | Within 20 s the page shows a visible error and a focusable Retry button. The chip does not read "Live". There are no "$0.00" or "AAPL" placeholders. Retry sends exactly one new request |
| 2 | Visitor hand-off from stock to risk | Open MSFT, click Add to Portfolio, see the locked admin page | High: completes ROADMAP item 2 | M | Visitors see "Test in Risk Lab", which opens `sethiquant.html#section-var` with MSFT prefilled next to a labelled sample portfolio. Weights total 100%. The owner's portfolio and admin flow are unchanged |
| 3 | Data age beside the figure | Load MSFT and read the chip | High: trust, DESIGN.md rule | S | The chip reads "Price at HH:MM GMT", "Delayed" or "Cached · n h old" from payload timestamps, tested with fixtures at three ages |
| 4 | Dated "Continue" line | Visit MSFT, then return to the hub | Medium: return visits | S | The line reads "MSFT · viewed 14 Dec · price as of …". It is optional, keyboard reachable and hidden on first visit |
| 5 | Plain question-led labels | Read the homepage CTAs and page titles | Medium: cohesion | S | All four CTAs follow one verb pattern. Page titles match the card names. No new sections |

## Recommended first build
**Improvement 2.** SW-02 already covers slow-quote recovery (Improvement 1), and the broken hand-off is the largest gap in the core story: research an idea, then see what it does to a portfolio. Scope it to one button and a URL parameter read by the Market Risk Lab, tested with fixtures at 390 and 1440 px.

## Untested steps
Styled layout, overflow, focus order and chart rendering at both widths, SethiMacro timestamps against live-shaped payloads, signed-in watchlist sync and the admin flow beyond the lock screen.

## Visual review path
1. Check out `6d9b52e`, serve it locally with CDN access and open `index.html` at 390 px.
2. Click "Research Microsoft", then "＋ Add to Portfolio", and confirm the lock screen.
3. Open `sethiquant.html#section-var` and confirm MSFT is missing.
