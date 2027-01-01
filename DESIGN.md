# SethiWay design and development guide

The public homepage is the reference for typography, rhythm and the blue action colour. Use the [live hub](https://sethiway.com/) and the assigned source revision. SimplyTK inspires quick access to a personal dashboard. Qualtrim inspires readable financial charts and comparisons. Keep SethiWay’s own identity and assets.

## What to reuse

- Read only the relevant rules from `research.css`, `hub.css`, `sethiway-header.css` and the tool’s existing stylesheet. Reuse components and variables. Avoid importing the whole homepage stylesheet into a tool.
- The current light palette uses ink `#101d31`, navy `#0a1830`, action blue `#2563eb`, page background `#f5f8fb` and white cards. Use one clear heading, restrained borders and consistent gutters. Keep header links and focus states predictable.
- **Title accents** apply to the tool name and corresponding hub identity. Macro red, Stock green (existing hub green `#00876c`), Portfolio gold, Quant blue, Games violet (`#7C3AED`). Older CSS still gives Quant purple. The agreed palette takes precedence. SW-38 owns palette changes. Keep gains, losses and warnings semantically distinct, readable without relying on colour.
- UK English. Prefer plain names such as “Cash flow”. Show units and periods once where unambiguous. Keep provenance, dates, stale data, missing data and hypothetical scenarios clear. Avoid strings of tiny badges, redundant descriptions and huge empty introductions. Put extra detail behind accessible controls.

## SethiStock colour balance

Inherit the shared page, cards, borders, text and navigation in light and dark modes. Keep primary buttons and selected controls blue. Reserve green for the Stock wordmark, ticker, a selected bar or company series, and positive figures. Use labels and signs alongside colour. Check actual colours against the shared stylesheet in both themes.

## What to preserve

| Surface | Review criteria |
| --- | --- |
| Hub and Home | Preserve the public landing page. Home is the planned personal dashboard alongside Tools and Games. Keep guest content separate from account data. Light, Dark and Match are planned in SW-43. |
| SethiStock | Small title inline with desktop search. Compact watchlist, no clipped tickers. Stable chart and stats layout across Save, Key stats, Technicals and Risk. Smaller financial charts precede cash flow. Keep detail tables optional. Never label cached quotes as live. |
| SethiMacro | Centre each heading beside its text panel even after expansion. Stack on phones. Centre adjacent plots, preserve axis labels, series, units and dates. Avoid grey metadata boxes. |
| SethiPortfolio | Show useful holdings and performance early. Preserve filters, totals, currency and cash treatment. Never substitute zero for missing data. |
| SethiQuant | Keep controls close to inputs, assumptions legible and example holdings unmistakable. Preserve risk calculations and handoffs. |
| SethiGames | Keep replay choices clear and scenarios fictional. Distinguish points from money. Future rankings require opt-in and privacy review. |

## Evidence before acceptance

Test the affected journey with synthetic data at 320, 390 and 1440 CSS pixels, including keyboard navigation, loading, empty, error and long-value states where relevant. Compare with the same baseline and inputs. Check overflow, clipped labels, focus, chart alignment and layout movement. Give actual measurements or a focused before/after for a visible change. Report unavailable assets, simulated services and skipped checks explicitly. Keep screenshots private and exclude personal data.

These are review criteria. Implement only the assigned change. Existing deficiencies outside it go into the handover. Never change financial assumptions, production data, permissions, billing or live deployment. A passing test suite alone does not approve release.

## Additional checks
Keep SethiWay typography, tool colours and navigation consistent. Lead each journey with a clear action and a worked example. Show data age near the figure it qualifies.
Check at 390 and 1440 CSS pixels. Look for clipped titles, sideways scrolling, covered controls and layout shifts. Test keyboard focus, sticky headers and loading, empty and retry states. Label mock data in review evidence.
