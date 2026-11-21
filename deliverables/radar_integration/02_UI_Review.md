# WASHEEJ × Corporate Radar: UI review (no UI was changed)

**Data:** SYNTHETIC. Observed by running both apps in the built-in browser at 1280×800: Radar on its 2,000-client run (alerts, alert detail, model page, overview), WASHEEJ on its default demo state (overview, a case, a customer; English and Arabic).

## What each interface does well
**Corporate Radar** (5 pages: Overview, Alerts, Clients, Live processing, Model performance; Arabic only, RTL)
- **One-sentence overview.** The first thing on the page is a plain headline ("as of 2024-12: 41 companies need attention; 30 are critical; revenue at risk 15.0 M SAR"), then four tiles, then a single chart. Little else competes with it.
- **Alert detail header.** One card carries everything an RM scans first: company, closest pattern chip, segment, sector, customer id, RM, priority chip, a large risk score, confidence (high/medium/low) with the reason, the expected window ("within 30 days"), revenue at risk, and the assessment form (status, valid / false alarm / needs more checking, note, PDF).
- **Tabs for depth.** Under the header, four tabs (Summary and action, Evidence and path, What if, Assessment log). Depth is one click away, not on the page.
- **Driver bars.** "What contributed to the score" as short horizontal bars with percentages.
- **Time travel.** A month bar ("view as of 2024-12", next month, play) shows how the picture changed; WASHEEJ has a comparable simulated-date track.
- **Model page that argues against itself:** baseline comparison, matched budget, per-scenario small-n markers, calibration, "inconclusive" flags.
- **Operational touches:** collapsible sidebar, dark mode, embedded Arabic font, guided tour, PDF per alert.

**WASHEEJ** (two sidebar groups, 8 destinations; Arabic and English, mirrored RTL/LTR)
- **Case page structure is already strong:** headline verdict, one-sentence reading, three columns (What changed / Why we think so / What else could explain it), a signals-by-families indicator, a sticky decision bar with the fixed playbook step (Approve step / Different step / Not an issue), provenance chip ("Fixed template, no AI model").
- **Customer page:** small multiples with the customer's own expected range, which makes "against its own normal" visible at a glance. Radar has no equivalent.
- **Localization is complete** (Arabic page checked: sidebar, headline, columns, decision bar, tags all Arabic and mirrored).
- **Honest uncertainty in the UI** (INCONCLUSIVE, "Not known" lines, reported-zeros caveat).

## Problems observed
**Radar**
1. The guided tour opens on load and covers the page (the first two pages I opened were half hidden by the popup).
2. Arabic only; an English demo would need a rebuild of every string.
3. A free-text "current user" field in the sidebar stands in for access control.
4. The score "100" with no scale or ring reads as a verdict; the evidence tab is where the doubt lives.
5. One 108 KB JavaScript file with string-built HTML: hard to test or extend.
6. The overview's four tiles plus chart repeat facts the alert list already shows.

**WASHEEJ**
1. **Eight sidebar destinations** for an RM (Overview, Cases, Customers, Live monitoring, Timeline, Scenario lab, Evaluation, Where this runs), plus the simulation controls in the top bar. The last five serve the demo and the evaluators, not the RM's daily work.
2. **The overview mixes three jobs:** the headline, the urgent list, the portfolio breakdown and the "why accounts are changing" chart all compete in the first screen.
3. **The case page's decision bar is sticky and covers the lower content** at 800 px height.
4. **No single "how sure" element.** Confidence exists, but there is no equivalent of Radar's one confidence chip with a reason in the case header.
5. **Customer page** has no summary line above five small charts (what is the one thing to know).

## Patterns to adopt (concrete, none implemented)
| # | Pattern | From | Where in WASHEEJ | Why |
|---|---|---|---|---|
| U1 | **Three primary destinations** for the RM (Overview, Cases, Customers); the rest grouped under one collapsed "Evidence and system" entry (Timeline, Scenario lab, Evaluation, Where this runs, Live monitoring) | Radar's 5 pages | `App.tsx` nav | halves visible navigation without removing anything |
| U2 | **Headline-first overview:** the headline sentence, the urgent list (top 5, "see all"), and one portfolio strip; move "why accounts are changing" to the Cases page filter | Radar overview | `Overview.tsx` | one job per screen |
| U3 | **Case header card with one confidence chip and a window:** "Review this week" is already there; add a single confidence label with its reason and the "how long until it matters" line | Radar alert header | `CaseView.tsx` | RM sees urgency and certainty at once |
| U4 | **Tabs inside the case:** Summary (current page), Evidence, Model signal, Decision log, instead of one long page | Radar tabs | `CaseView.tsx` | depth on demand; fixes the covered-content problem |
| U5 | **A separate, labelled "Model signal" card** (only if the model is adopted): score, calibrated confidence, top drivers as bars, and the line "read from the same monthly data as the evidence below, so it does not independently confirm it" | Radar driver bars | new `ModelSignal.tsx` | keeps the investigation and the prediction visibly separate |
| U6 | **Assessment loop:** "valid / false alarm / needs more checking" as optional feedback next to the existing decision buttons, stored in the decision log | Radar feedback | `CaseView.tsx`, decision API | gives the model real outcomes later; no new storage backend |
| U7 | **Evaluation page as an argument:** baseline first, small-n markers, "inconclusive" flags | Radar model page | `Evaluation.tsx` | matches WASHEEJ's honesty rule |
| U8 | **Optional dark mode and opt-in tour** (never auto-open) | Radar | `ui.tsx`, `styles.css` | polish, low risk |
| U9 | **Customer summary line** above the small multiples ("Payroll −19% and transfers to other banks 5.7×; money in steady") | new | `CustomerView.tsx` | one sentence first |

## Not adopted
- Radar's single-file JS, Arabic-only text, free-text user field, auto-opening tour, and raw score number without context.
- Its overview tiles (duplicate the list).
- Its "pattern" chip as a conclusion: in the joint product the closest-pattern label would be a model hint, never the verdict.

## Constraints on any UI change
- All new text goes through the existing catalog (`washeej/i18n.py`, `tr.ts`, `plain.ts`) and the localization tests (`tests/test_i18n.py`): no English string in Arabic mode, no Arabic in English mode.
- The synthetic-data label stays visible on every page and report.
- Feature flag `WASHEEJ_UI_V2`: the current UI stays the default until the new one passes the same checks (key interactions, both languages, mobile width).
