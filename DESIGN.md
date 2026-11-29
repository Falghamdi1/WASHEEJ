# DESIGN.md: WASHEEJ Navy world (web app, `web/`)

These are the durable visual decisions for the WASHEEJ web app. Product truth lives in PRODUCT.md, and the surface strategy lives in `.impeccable/surfaces/web-app.md`. Tokens are defined in `web/src/styles.css` (`:root`) and mirrored in `.impeccable/design.json`.

## Newer interface (default): official brand, 29 Nov 2026

The tables below describe the classic interface (`?ui=v1`). The default interface (`web/src/v3/v3.css`, scoped to
`html.v3`) takes its identity from the official logo: navy `#0A3A63` for actions and text on light surfaces, copper
`#AE7549` for decoration only (3.9:1 on white), light navigation with a 1px rule. Logo: `web/src/Brand.tsx`, the brand
sheet's own lockup (mark above wordmark) or the mark alone; light surfaces only; never redrawn or rearranged. Concern
and verdict colours are unchanged.

## Character

A case-handling instrument for a relationship desk:
- **quiet and dense** in Operate mode;
- **readable when projected**;
- **time is always visible**: the simulated date and engine status sit in the top bar on every page;
- **"synthetic data simulation"** is always labelled.

It refuses the KPI-tile-and-donut dashboard and the neon ops console.

## Colour (strategy: restrained)

| Role | Token | Value | Use |
|---|---|---|---|
| Rail | `--navy` | #0B1F3A | left navigation, toasts, chart tooltips |
| Rail hover / active | `--navy-2` / `--navy-3` | #12294A / #1C3760 | nav states; active item gets a 2px blue inset |
| Workspace | `--panel` | #F3F5F8 | page ground |
| Sheet | `--sheet` | #FFFFFF | every content section; 1px `--rule` #D9E0EA, radius 6px, no shadow |
| Ink | `--ink` / `--ink-2` / `--slate` / `--muted` | #0F172A / #334155 / #5B6B80 / #6B7A8F | text hierarchy |
| Action | `--blue` | #2F6FDE | primary buttons, selection, focus ring, links (`--blue-ink` #1D4FB0) |
| Simulation label | `--banner` / `--banner-ink` | #FFF4E0 / #5C3A00 | the synthetic-data pill only |

**Meaning colours:**
- **Concern ramp**, one red hue for escalation:
  - High-priority: solid #A3241A;
  - Early warning: #F6D4D0 fill;
  - Monitor: white with a red outline.
- **Non-escalation:**
  - Contextual change: teal #0E9384 on #E2F4F1;
  - Inconclusive: slate #5B6B80 on #ECEFF3.
- **Charts** use the same ramp: #A3241A, #D9574A, #F0B4AC, #A7B3C2, #5FBCB0.
- **Verdict colours** (PRODUCT.md) appear only as 8px dots:
  - seasonal #0E9384;
  - contraction #B86E00;
  - deterioration #C0392B;
  - inconclusive #5B6B80.

## Type

- **Faces.** IBM Plex Sans with IBM Plex Sans Arabic, self-hosted through @fontsource for offline use. They are one family with matched Latin and Arabic metrics, chosen because RTL parity matters more than novelty.
- **Scale.** h1 24px (briefing and case title 28 to 30px) / h2 14 / h3 13, body 14, labels 12, micro 11. Weights 400 / 500 / 600.
- **Numerals.** `font-variant-numeric: tabular-nums` everywhere.
- **Arabic data** (company names, interaction text) is always set in the Arabic face, `dir="rtl"`, with line-height 1.7.
- **Monospace** is used only for identifiers (case, event and evidence IDs).

## Components

- **Ledger strip.** One horizontal row of labelled figures divided by hairlines. It replaces KPI tiles.
- **Time track (signature).** In the top bar on every page: the simulated date, then a 6px track from the dataset's first to last month with year ticks, a pale-blue fill up to today and a 12px blue "now" dot that pulses while the engine runs. It mirrors in RTL.
- **Briefing heading.** Overview opens with one plain sentence as the h1 ("15 customers need your review", the count in the high-priority red), a supporting sentence with the other levels, and the two next actions. It replaces the figure strip on Overview.
- **Queue row.** Level pill and Arabic company name, then the plain trigger, explanation and month; the weighted shortfall sits right-aligned. The whole row is the link.
- **Level rows.** One clickable row per level (swatch, name, proportional bar, count), each opening the matching Cases view.
- **Pinned decision bar.** On the case page the suggested step and Approve / Different step / Not an issue stay pinned to the bottom of the viewport while the RM reads the evidence (static on phones).
- **Underline tabs.** `.seg.tabs` are text tabs with a 2px blue underline on the active tab; they scroll sideways on phones.
- **Rail badge.** Cases shows how many review-level cases are waiting for a decision.
- **Concern pill.** The six levels; one size in tables, a larger size in case headers.
- **Score bar.** Name / track / value: 8px track, filled by status (supported red, possible pale red, not supported grey).
- **Evidence item.** Text, then a provenance row: ID tag, tool name, strength.
- **Event row.** Processing date, icon by type, message, then dataset date and type. For interactions, the Arabic text sits right-aligned under the message, and customer and case ID tags are links.
- **Pipeline strip.** Seven stages with engine counters. The stage of the latest event gets a 2px blue underline while running.
- **Calendar.** Month rows by 31 day cells. Each cell is coloured by what happened that day: snapshot, interactions or case. Future days are dashed outlines.
- **Gate stamp.** Green pass or red block, with a shield icon.
- **Buttons.** 32px, radius 4px. Primary is blue; others are white with a hairline border.
- **Segmented controls.** Speed, language, feed filter and tabs.

## Layout

- **Desktop.** Navy rail 232px (collapsible to 64px) and a 60px top bar. Pages use a max width of 1680px with a 28px gutter.
- **Grids.** `g-2-1` (trend and attention), `g-3`, and `g-case`: three columns of what changed / competing explanations / assessment and decision.
- **Under 1280px**, the case's third column drops below.
- **Under 860px**, the rail becomes a top icon bar, ledgers become 2-column, and the pipeline becomes 2-column. There is no horizontal page scroll (verified at 390px).
- **RTL.** Logical properties throughout. The rail moves to the right, and the active inset and chevrons mirror.

## Motion

- **Duration.** 150–250 ms with the ease-out `cubic-bezier(.16,1,.3,1)`.
- **Uses:** page enter (fade + 3px rise), new feed rows (a brief blue wash), score fill (scaleX), the running dot pulse, and skeleton shimmer.
- **Not used:** layout-property animation and decorative motion.
- **Reduced motion.** All of it is disabled under `prefers-reduced-motion`.

## Browser surfaces

- Selection #CFDEFA.
- Focus ring 2px blue with a 2px offset.
- Thin custom scrollbars in #C4CDD9.
- Link underline offset 3px, shown on hover.

## Information architecture (Phase F)
- **Two areas in the rail.** *Relationship manager* (Overview, Cases, Customers) is the daily work. *How we know* (Live monitoring, Timeline, Scenario lab, Evaluation, Where this runs) is the proof: the engine, the benchmark, and the runtime facts.
- **One category system for the RM.** The RM sees the concern level and the leading explanation. The four-outcome verdict stays under Technical details and in the evaluation, never in an RM list.
- **Provenance chip.** Every case shows who wrote its text: "Fixed template, no AI model" or "Local model <name>". It links to *Where this runs*. The wording makes no compliance claim.
- **Where this runs.** Model, weights fingerprint, endpoint, what is and is not sent to the model, and the outside-connection count when the guard is on.
- **Report.** The case report opens as a standalone A4 page (no rail, no live stream) with an English/Arabic switch and a PDF download.
