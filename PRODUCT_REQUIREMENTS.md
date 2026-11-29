# WASHEEJ — Product requirements

What Washeej is, who it serves, every feature discussed, workflows, decision logic, and the brand and screen design.

Labels: **[F]** verified fact · **[D]** decision already made · **[P]** proposal written for the handover, not yet approved · **[A]** untested assumption · **[U]** unknown.
Section numbers (§) match the master handover in `docs/project_record/05_Handover_to_Claude_Code.md`.

## 1. Product overview

### 1.1 Concept and purpose
- **[D] Name:** وشيج | WASHEEJ (replaced "Corporate Relationship Intelligence (CRI)" on 15 Nov). Meaning used in materials: a close, tightly woven bond, the relationship a bank wants with its business clients.
- **[D] Concept:** an AI-powered corporate-banking investigation system. It spots unusual changes in a business client's activity through the bank, investigates competing explanations, separates real relationship deterioration from other causes, and gives the relationship manager (RM) an evidence-backed recommendation.
- **[D] Central differentiation:** it investigates *why* activity is declining, not only *that* it declined. It must not be presented as a churn-prediction dashboard.
- **[D] Value proposition (as used in the decks):** earlier, better-aimed RM conversations. No return or ROI figures are claimed.

### 1.2 Problem statement
- **[F] Challenge owner's wording (condensed quote from the official panel):** a corporate customer "can remain on the bank's books while progressively moving its day-to-day financial activity elsewhere", and the changes "can be difficult to distinguish from normal business seasonality".
- **[F] Official required capabilities:** detect shifts in payment flows, collections, operating balances and product usage; distinguish them from seasonality; explain what changed and why; support timely interventions.
- **[F] Official stated criteria for this challenge:** business impact (retention); feasibility and scalability; innovation; AI effectiveness (accuracy in detecting decline).
- **[F] No data is provided by the challenge owner** (as stated on the challenge panel).
- **[F] Why it matters (evidence used in the decks):**
  - McKinsey (10 Sep 2025): as many as one in five companies switch their primary operational-deposits partner in a given year. Fully cross-sold clients bring about 3× the revenue of deposit-only clients.
  - McKinsey (Sep 2026, UK banking article, CIB Voice of Customer Survey 2026, n = 300): 12–25% of annual banking wallet is reallocated each year. *Caveat: read from a search excerpt only.*
  - Our analysis of real SAMA card-spending data: a same-week-last-year rule showed a fall of more than 15% in about 35% of Ramadan/Eid-affected weeks versus 5% of ordinary weeks. In Ramadan 2024, clothing rose 71% and restaurants fell 26% while the national total moved only 2%.
- **[D] The three causes, and the right response to each:**

| Outcome | What it means | Right response |
|---|---|---|
| Seasonal effect | Ramadan, Eid, Hajj, salary cycle or sector season explains the drop | No alert |
| Business contraction | The client's own business is shrinking: money in and money out fall together | Business-health conversation, inform credit. Not a retention offer |
| Relationship deterioration | The business is active but its activity is moving away from the bank | Evidence-backed warning; RM investigates and acts |
| INCONCLUSIVE | Evidence is too thin to choose | Say so, list what is missing, re-check later |

### 1.3 Target users
- **[D] Primary:** the relationship manager covering business clients.
- **[A] Secondary:** RM team leads and portfolio heads (alert ranking), credit team (contraction cases), the bank's analytics team (tuning and audit). These were implied in the decks but never confirmed with the bank.

### 1.4 Business model
- **[F] Not discussed beyond deployment to a bank.** The decks deliberately claim no return figures.
- **[P] Deployment path:** pilot on the bank's own history (replay the last 1–2 years, check whether known leavers would have been caught and how early) → shadow mode beside RMs → live, with RM feedback used to tune weights.

### 1.5 Differentiation and prior art
- **[F] The category exists commercially.** C3 AI reports a cash-management case with up to 90 days' warning for 50% of balance attrition at one bank. Classification: **YELLOW** (existing competition; differentiation must come from implementation). We do not claim the idea is globally unique.
- **[D] What Washeej adds:**
  1. A four-way diagnosis that includes "no alert" and INCONCLUSIVE, not a single risk score.
  2. A Saudi dual-calendar (Hijri and Gregorian) baseline.
  3. One investigation agent that works with fixed, auditable tools.
  4. A deterministic evidence gate: every number must trace to a tool result.
  5. A human decides on every action.
- **[F] Comparison used on deck slide 11:**

| | Detects change | Explains why | Weighs alternatives | Shows evidence | Admits uncertainty | Recommends action |
|---|---|---|---|---|---|---|
| Churn score | Yes | Partly | — | — | — | — |
| Transaction dashboard | Partly | — | — | — | — | — |
| Anomaly detector | Yes | — | — | — | — | — |
| Generic AI chatbot | — | Partly | Partly | — | — | Partly |
| WASHEEJ (design goal) | Yes | Yes | Yes | Yes | Yes | Yes |

## 2. Complete product requirements

### 2.1 Official requirement → Washeej feature

| Official requirement | Feature(s) |
|---|---|
| Detect shifts in payment flows, collections, balances, product usage | F3, F4, F5 |
| Distinguish from normal seasonality | F3 (Hijri/Gregorian/salary), F4 expected range, F6 calendar hypothesis |
| Understand what is changing and why | F6, F7, F9 |
| Enable timely actions | F10, F11, F12 |
| Criterion: AI effectiveness (accuracy) | F14 benchmark against baselines |
| Criterion: feasibility and scalability | F1 schema adapter; simple models |
| Criterion: innovation | Four-way diagnosis, evidence gate, Hijri layer |
| Criterion: business impact | Revenue-at-risk ranking (F12); honest value framing |

### 2.2 Feature list
Priority follows the MUST/SHOULD/NICE split agreed in doc 03 §2.9, extended. **Status: nothing is built.**

| ID | Feature | Priority | Origin | Notes |
|---|---|---|---|---|
| F1 | Data adapter: map any ledger schema to the internal schema | SHOULD | [D] doc 03 §2.5 | "Give us your schema and it runs" |
| F2 | Synthetic client simulator with labelled scenarios (hackathon only) | MUST | [D] | Calibrated on real SAMA seasonality; hidden parameters |
| F3 | Calendar features: Hijri events, salary cycle, Gregorian seasonality, sector index | MUST | [D], definitions in DATA_DICTIONARY.md §3.6 | Exists today in the analysis scripts |
| F4 | Per-client, per-flow expected range (baseline) | MUST | [D] | Regression with calendar regressors |
| F5 | Change detection: persistent shift vs one-off blip | MUST | [D] | |
| F6 | Diagnosis: score the hypotheses, or return INCONCLUSIVE | SHOULD → treat as MUST | [D] | It is the differentiator |
| F7 | Investigation agent (one LLM) with fixed evidence tools | MUST | [D] | Not multi-agent |
| F8 | Deterministic evidence gate | MUST | [D] | |
| F9 | Investigation report: facts / assumptions / unknowns, confidence, missing evidence | MUST | [D] | |
| F10 | Recommendation playbook keyed to evidence type | MUST | [D] | Fixed playbook; LLM does not invent actions |
| F11 | RM workspace UI | MUST (Streamlit fallback) | [D] | See PRODUCT_REQUIREMENTS.md §7 |
| F12 | Weekly alert budget per RM, ranked by revenue at risk | SHOULD | [D] doc 03 | Prevents alert fatigue |
| F13 | Approve / Edit / Dismiss with logged feedback | SHOULD | [D] | |
| F14 | Evaluation harness vs lag-52 and Gregorian-only baselines | SHOULD → treat as MUST | [D] | Report where baselines win |
| F15 | Live scenario injection: a judge picks a client and a pattern | NICE (memorable demo moment) | [D] | |
| F16 | Arabic report / Arabic UI | NICE | [D] | Full Arabic UI cut from MVP |
| F17 | Draft outreach text for the RM (never sent automatically) | NICE | [D] doc 03 §2.4 | No autonomous client contact |

### 2.3 Core workflow
**[D]** The 10-step workflow from the user's brief:
1. Establish a historical baseline per client.
2. Monitor activity.
3. Detect unusual patterns against the client's own history.
4. Adjust for calendar and sector effects.
5. Generate competing explanations.
6. Gather evidence for and against each.
7. Rate confidence and list what is missing.
8. Answer INCONCLUSIVE when evidence is thin.
9. Write an explainable investigation report.
10. Recommend a next action for human review.

**[D] Pipeline:** Data inputs → Data processing → Client baselines → Anomaly detection → Investigation agent → Evidence validation → Investigation report → Human decision.

### 2.4 User journeys
- **[P] RM daily journey:**
  1. Open the Portfolio view: clients with their status.
  2. Open Alerts, a ranked list within the weekly budget.
  3. Open an investigation and see the trend, competing explanations, evidence for, against and missing, confidence, and the recommended action.
  4. Approve, Edit or Dismiss, with a reason.
  5. The Reports view keeps the history.
- **[D] Demo journey** (doc 03 §2.8, about 3 minutes):
  1. Portfolio view.
  2. Two clients whose balance charts look the same.
  3. Different verdicts (calendar vs migration).
  4. Evidence drill-down.
  5. Agent report and proposed action.
  6. A judge picks a client and a migration pattern; the system catches it.
  7. Benchmark numbers.
- **[D] The three illustrative clients used in all materials:**
  - Client A, restaurant group: seasonal, no alert.
  - Client B, building-materials supplier: business contraction.
  - Client C, logistics and distribution: possible relationship deterioration.

### 2.5 Intended intelligence (who does what)

| Layer | Method | Status |
|---|---|---|
| Expected range | Statistics: regression with Fourier terms, Hijri regressors, salary week, trend. Output is a prediction interval | [D] method; prototype exists on national aggregate only |
| Change detection | Statistics: residuals below the lower band that persist (e.g. CUSUM or k-of-n weeks) | [D] method; [P] exact rule |
| Diagnosis | Weighted evidence over signal families. Weights set by the team for the hackathon; learnable later from bank outcomes | [D] concept; [P] scoring below |
| Investigation | One LLM chooses which tools to call and writes the report. It never produces numbers | [D] |
| Gate | Deterministic rules, no AI | [D] |
| Decision | Human | [D] |

**[D] The LLM must not:**
- state a number that does not come from a tool;
- invent an action outside the playbook;
- contact a client;
- see raw identifiers (aggregates and pseudonymous IDs only).

### 2.6 Decision logic

**[D] Signal families for migration** (hypotheses, to be reviewed by STC Bank mentors):
1. Inflow/outflow asymmetry: collections fall while supplier payments and payroll continue.
2. Own-account sweeps: growing transfers to the client's own accounts at other banks.
3. Product drop-off sequence: payroll file stops, POS settlements stop, card usage fades.
4. Balance behaviour: operating balance held near the minimum.
5. Counterparty loss: recurring payers vanish from inflows.
6. Peer divergence: the sector is stable while the client drops.

**[D] Evidence for the other causes:**
- **Calendar:** the drop matches the same Hijri window in past years, the sector shows the same pattern, and activity recovers after Eid.
- **Contraction:** collections, supplier payments and payroll all fall together, with no rise in transfers to other banks.

**[P] Scoring rule** (to tune on the simulator; parameters are placeholders):
- Each evidence tool returns items: `{hypothesis, direction: for|against, strength: 0–1, value, source_tool, evidence_id}`.
- `score(h) = Σ strength(for) − Σ strength(against)`, normalised to 0–1.
- Verdict is the top hypothesis if `score_top ≥ τ` (start τ = 0.6) **and** `score_top − score_second ≥ δ` (start δ = 0.2). Otherwise INCONCLUSIVE.
- Confidence bands: High if margin ≥ 0.4; Medium if ≥ 0.2; otherwise INCONCLUSIVE.
- Calendar check runs first. If the drop is inside the client's expected seasonal range, the case closes as Seasonal and no agent call is needed (saves cost; matches "no alert").

**[D] Playbook** (from deck slide 6):

| Verdict | Next action (human-reviewed) |
|---|---|
| Seasonal | No alert. Re-check after Eid / after the season |
| Business contraction | Business-health check-in; inform the credit team |
| Relationship deterioration | RM call; review service issues and pricing first |
| INCONCLUSIVE | Monitor; list the missing evidence; re-run next week |

**[D] Missing-evidence examples** (deck slide 6): the client's activity at other banks; recent financial statements; the reason (pricing, service or a competing offer); the client's total banking activity.

### 2.7 Integrations
- **[D] MVP:** none with real banks. An LLM API for the agent. Real bank integrations are cut from the MVP.
- **[D, 17 Nov 2026] LLM provider:** local open-weight model only (qwen3:8b on Ollama, docs/LOCAL_MODELS.md); no proprietary or cloud model API. *Superseded text: the Anthropic API was proposed earlier.* A deterministic template fallback must exist for the demo.
- **[F] Vision only:** SAMA's open-banking framework covers account-information services with customer consent. With consent, a client's activity at other banks could be seen directly. Not MVP.
- **[A] Production:** runs inside the bank's environment, with in-Kingdom hosting of the LLM or a local model. This is an assumption about Saudi data rules that has not been checked.

## 7. Product design (brand, screens, assets)

### 7.1 Brand [F]
- **Wordmark:** "WASHEEJ | وشيج", with the separator bar in accent blue. **Updated 29 Nov 2026:** the user supplied the official logo (`assets/brand/washeej_brand_sheet.jpg`); it replaces the earlier "no logo image" statement.
- **Fonts:** Arial (English), IBM Plex Sans Arabic (Arabic).
- **Theme "WASHEEJ Navy":**

| Role | Hex | Use |
|---|---|---|
| dk1 text | `0F172A` | Body text |
| dk2 navy | `0B1F3A` | Cover and closing backgrounds |
| lt1 / lt2 | `FFFFFF` / `F3F5F8` | Content backgrounds and panels |
| accent1 blue | `2F6FDE` | Primary accent, money-in line, links |
| accent2 teal | `0E9384` | **Seasonal** verdict |
| accent3 amber | `B86E00` | **Business contraction** verdict; money-out line |
| accent4 red | `C0392B` | **Relationship deterioration** verdict |
| accent5 slate | `5B6B80` | **Inconclusive** verdict; footers |
| accent6 ice | `D6E4FB` | Text on navy |
| Chart highlight | `F1C27D` | Ramadan/Eid bars on slide 3 |

- **[D] Design direction** (from the user's brief): premium enterprise fintech; deep navy with restrained blue; white and light neutral backgrounds; realistic software interfaces; subtle motion. Avoid AI stock imagery, robots, heavy gradients, 3D, text-heavy slides and buzzwords. English and Arabic must be equivalent in substance.

### 7.2 Screens

**[D] RM workspace** (deck slide 8 mockup, "Conceptual mockup · synthetic data"):
- Left navigation: Portfolio, Alerts, Investigations, Reports.
- Header: verdict chip, client name and sector, the WASHEEJ wordmark, confidence.
- Chart: money in vs money out, weekly index.
- Competing explanations, each with a strength label: Strong evidence / Weak evidence / Ruled out.
- Evidence in three columns: For / Against / Missing.
- Recommended action, with Approve / Edit / Dismiss buttons.

**[D] Required elements** (user's brief §6): client overview; activity trend with historical baseline; anomaly; investigation timeline; competing hypotheses; evidence for and against; confidence and uncertainty; report; recommended actions. It must look like an enterprise banking product, not a chatbot.

**[P] Screen list:**
1. Portfolio: table of clients with sector, RM, status chip and revenue band; filters; a permanent "SYNTHETIC DATA" banner.
2. Alerts queue: ranked by revenue at risk within the weekly budget.
3. Investigation detail: as in the slide 8 mockup, plus the expected-range band and an evidence timeline.
4. Report view and export.
5. Scenario lab (demo): pick a client, a pattern and an intensity, inject, re-run.
6. Benchmark: Washeej vs lag-52 vs Gregorian-only; metrics by scenario type and inside or outside Ramadan.

### 7.3 Assets [F]
- Decks (PPTX/PDF, EN/AR), 24 slide PNGs (1920×1080), slide-text extracts, and narration texts.
- Subtitles (SRT) and two videos (in the media bundle).
- The CRI-era decks, storyboard and silent animatics (archive, superseded).
- The four-stage pipeline diagram first drawn inline in chat on 16 Nov has been **recreated as a file**: `assets/diagrams/washeej_pipeline.svg` and `.png`. The same pipeline also appears on deck slides 4, 7 and 9.
