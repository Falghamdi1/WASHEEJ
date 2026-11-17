# AgentX Riyadh 4th Edition — Finalist Deep Dive and Risk-to-Requirement Plan

Date: 15 Nov 2026. Builds on `01_Competition_Intelligence` and `02_Opportunity_Scoring`. Labels: [F] fact, [I] inference, [H] hypothesis / design proposal to validate, [U] unknown. Scores are judgement, not measurement; gaps under about 5 points are noise.

## 1. How to read the ranking

Three separate questions, because a high-scoring idea you cannot deliver is worth nothing:

- **Win potential (0–100):** the weighted model from doc 02 (challenge fit, problem, AI credibility, innovation, data, feasibility, demo, business value, fit, risk).
- **Carry test:** if the teammates you find by tomorrow turn out weak, can you still ship a working product mostly alone with Python, a backend and a simple UI?
- **Biggest single failure mode:** the one thing most likely to sink it.

| Rank | Challenge | Win | Change vs doc 02 | Carry test | Biggest failure mode |
|---|---|---|---|---|---|
| 1 | STC Bank — relationship decline | 79 | +1 (sharper three-way framing) | High | Judges dismiss a self-made benchmark |
| 2 | Riyadh Municipality — Urban Compass | 69 | +2 (structured-rule version) | Medium-low | No map/3D person, no planner to validate |
| 3 | GEA — personal guide | 66 | +1 (two-sided version) | Medium-high | Looks like every other trip planner; incumbents exist |
| 4 | RCRC — accessible journey | 64 | 0 | Medium | Station accessibility facts would have to be invented |
| 5 | Savvy — playtesting platform | 63 | 0 | Low | Front-end session capture is the whole product |
| 6 | CDF — talent matching | 61 | 0 | High | Modest demo; directory is fictional |
| 7 | NCE — event insights | 57 | 0 | High | Reads as a report generator |
| 8 | DGDA — mud walls | 56 | 0 | Low | No labelled images; accuracy unprovable |
| 9 | Alinma — banking agent | 54 | 0 | Medium | Too broad; compliance questions |
| 10 | Heritage Commission | 50 | 0 | Low | Scope and data |

Reading: STC Bank is the only idea that is first on win potential **and** passes the carry test. Urban Compass is a strong idea whose outcome depends on people you do not have yet. GEA is carryable but the hardest to differentiate.

## 2. Finalist A — STC Bank: Early Detection of Corporate Relationship Decline

### 2.1 The problem in the owner's words
A corporate customer "can remain on the bank's books while progressively moving its day-to-day financial activity elsewhere", and the changes "can be difficult to distinguish from normal business seasonality". Required: identify activity shifts; distinguish normal fluctuations; understand what is changing and why; enable timely actions. Criteria: business impact, feasibility and scalability, innovation, AI effectiveness (accuracy).

### 2.2 Sharper concept: a three-way diagnosis, not a churn score [H]
For every material drop in a client's activity, the system decides which of three things is happening, because each needs a different response:

1. **Calendar effect** — Ramadan, Eid, Hajj, salary cycle, sector season. Response: no alert.
2. **Business contraction** — the client's own business is shrinking; money in and money out fall together. Response: a different conversation (support, credit view), not a retention play.
3. **Relationship migration** — the business is alive but routing around the bank. Response: retention alert with evidence and a proposed intervention.

Most teams will build "risk score goes up". Separating 2 from 3 answers "what is changing and why", and separating 1 from 3 answers "distinguish normal fluctuations".

### 2.3 Signals for migration [H — validate with STC Bank mentors]
- Inflow/outflow asymmetry: collections fall while supplier payments and payroll continue, funded by top-ups.
- Own-account sweeps: growing transfers to the client's own accounts at other banks.
- Product drop-off sequence: payroll file stops, POS settlements stop, card usage fades.
- Balance behaviour: operating balance held near the minimum, funds leave faster.
- Counterparty loss: recurring payers vanish from inflows.
- Peer divergence: the client's sector cohort is stable while the client drops.

### 2.4 Model stack (simplest thing that is defensible) [H]
1. **Expected-activity baseline** per client and flow type: regression with Gregorian seasonality, Hijri-calendar regressors (Ramadan, Eid windows, Hajj), salary-cycle effect and a sector index.
2. **Change detection** on what the baseline cannot explain: persistent shift vs. one-off blip.
3. **Diagnosis** across the signal families: calendar / contraction / migration, each with its evidence.
4. **Investigation agent** (LLM with tools): assembles what changed, since when, evidence, revenue at risk, a recommended intervention from a playbook, and a draft outreach. A human approves. The LLM never produces a number itself; every figure must trace to a tool output or the brief is blocked (the commit-gate idea from VETO).
5. **Two baselines to beat:** a year-on-year drop rule, and the same model without the Hijri layer. The gap is the measured value of the Saudi-specific design.

### 2.5 Data plan
- [F] SAMA publishes weekly point-of-sale transactions by activity and by city. Example: https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_19_Sep_2026.pdf
- [F] KAPSARC's data portal hosts the same series as an explorable dataset by sector and city. https://datasource.kapsarc.org/explore/dataset/point-of-sale-transactions-by-sector-and-city/
- [F] In the SAMA report for the week 25–31 Oct 2026, total POS value rose 30.8% week on week. https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_31st_Oct_2026.pdf — [I] consistent with a month-end salary effect; not proven by the report.
- [H] Build a synthetic corporate ledger (a few hundred clients, several sectors, about three years of daily flows) whose seasonality is calibrated on the public SAMA series and real Hijri/Gregorian calendars, then inject labelled scenarios: gradual, abrupt and partial migration; contraction; seasonal dips; one-off shocks.
- Limit to state openly: SAMA POS is consumer spending. It calibrates retail-facing merchants well; business-to-business seasonality stays an assumption.
- [U] Whether STC Bank will share a schema or sample at the bootcamp. Design a schema adapter so real fields can be mapped in a day.

### 2.6 What you own, delegate, cut
- **You own:** simulator, baseline and change-detection models, evaluation, agent logic, pitch.
- **Delegate:** UI (a front-end teammate), intervention playbook and banking realism (finance/business teammate).
- **Existing APIs:** an LLM for the brief.
- **Fallback you can build alone:** a Streamlit interface.
- **Cut from MVP:** real bank integrations, deep learning, full Arabic UI.

### 2.7 KPIs (targets to measure, not results)
Detection lead time vs. the year-on-year rule; precision and recall on migration cases; false-alert rate inside Ramadan/Eid windows with and without the Hijri layer; share of alerts whose top stated cause is correct. All reported as synthetic-benchmark results.

### 2.8 Demo spine (about three minutes)
Portfolio view → two clients whose balance charts look the same → verdicts differ (calendar vs. migration) → evidence drill-down → agent brief and proposed action → a judge picks a client and a migration pattern, the system catches it → benchmark numbers.

### 2.9 Risk → design requirement → how it becomes a strength

| Risk | Design requirement | Resulting strength |
|---|---|---|
| "You generated the patterns, then detected them" | Simulator and detector kept separate; held-out scenarios with hidden parameters; live judge-injected scenario; simulator published | The live injection becomes the memorable moment |
| "It's a churn dashboard" | Three-way diagnosis; the no-alert case is shown on purpose; every alert ends in an action | The correct non-alert is what judges remember |
| Synthetic data lacks realism | Calibrate on public SAMA series and real calendars; label every chart synthetic; schema adapter for real data | "Give us your schema and it runs" readiness |
| Category exists (C3 AI and others) | Never claim a new category; measure the uplift of the Hijri-aware layer against a Gregorian-only model | A number competitors will not have |
| Not agentic enough for AgentX | Investigation agent with tool calls, evidence ledger, approval gate | Trust story suited to a regulated bank |
| Alert fatigue for relationship managers | Weekly alert budget per manager, ranked by revenue at risk; feedback button | Shows adoption thinking |
| Privacy and regulation | Runs on the bank's own data; LLM receives aggregates, not raw identifiers; in-Kingdom deployment option | Answers the governance question before it is asked |
| Less emotional than accessibility or heritage | Tell it through one manager and one client; anchor with the BCG attrition figure | Clear 15-second story |
| Weak teammates | Streamlit fallback | Delivery does not depend on recruiting |
| Four build days | MUST: simulator, baseline, change detection, two scenarios, brief. SHOULD: diagnosis, benchmark. NICE: injection UI, Arabic brief | Working core first |

### 2.10 Production vision
- [F] SAMA's open banking framework covers account information services with customer consent. https://www.arabnews.pk/node/2652003/business-economy
- [H] With client consent, account-information data could later measure share of wallet directly. Vision only, not MVP.

### 2.11 Open questions
Number of teams on this challenge; whether the owner shares a schema; which client segment STC Bank cares about; whether Saudi IBAN bank identifiers can be used as assumed for sweep detection (verify).

## 3. Finalist B — Urban Compass (Riyadh Municipality)

### 3.1 Sharper concept: a rule graph, not a chat [H]
Extract every requirement into a structured record (subject, parameter, operator, value, unit, zone or land-use scope, source document, page, version date). Applicability becomes a filter; conflicts are found by deterministic comparison of same-parameter rules from different documents; the LLM only extracts and explains. A citation gate checks that the cited clause really appears on the cited page, otherwise the rule is dropped. 3D is limited to a buildable envelope (setbacks and height) drawn on the parcel.

### 3.2 Evidence
- [F] Municipality guides are public PDFs (Wadi Hanifah urban code transects, land fencing, car shades).
- [F] Ministry activity requirement documents contain a section for spatial requirements specific to each Amanah and reference the urban code, so layered documents do overlap. Example: https://momah.gov.sa/sites/default/files/2025-05/ashtratat%20mhlat%20by%60%20altbgh.pdf
- [F] Government tools already show requirements for a selected site behind login (MOMAH Urban Maps), so the open gap is cross-document conflict analysis.
- [U] Open zone/parcel boundaries.

### 3.3 Risk → requirement → strength

| Risk | Design requirement | Resulting strength |
|---|---|---|
| Spatial data not open | One demo area digitised by hand from published maps, labelled illustrative; pluggable GIS layer | Honest scope, clear integration path |
| A wrong regulatory answer | Output is a pre-check for a specialist; third class "needs interpretation by the authority", which the challenge text itself names | Mirrors the owner's own wording |
| RAG is commodity | Structured extraction + deterministic conflict engine + hand-verified test set of rules | Measurable accuracy others lack |
| 3D criterion | Envelope only | Meets the criterion without a BIM project |
| Noisy Arabic PDFs | Normalisation pipeline with measured before/after extraction accuracy | A technical result to show |
| Guides get updated | Versioned ingestion; add a new guide live in the demo (the challenge asks for this) | Demo moment |
| No map developer or planner | Gating factor: without them the map/3D and validation weaken sharply | — |

### 3.4 Ownership
You own extraction, rule schema, conflict engine, evaluation. A specialist is needed for map and 3D; a planner or architect for validation. Carry test: medium-low.

## 4. Finalist C — GEA smart personal guide

### 4.1 Sharper concept: a two-sided guide [H]
A visitor agent builds and re-plans an itinerary from a short dialogue, while a venue-side balancer shifts recommendations toward quieter zones. A simulation of many visitors shows the queue and crowd effect with and without the system, which addresses the "operational impact" criterion directly. Plans come from a constrained solver over a fixed activity catalogue; the LLM handles dialogue only.

### 4.2 Evidence
- [F] GEA's official Riyadh Season app already describes itself as a personal guide across the zones. https://apps.apple.com/hk/app/riyadh-season/id6467569767
- [F] Webook, the season's ticketing platform, is reported to use personalised recommendations and AI demand forecasting. https://www.arabnews.pk/node/2627465/behind-scenes-riyadh-season%E2%80%99s-ticketing-revolution
- [I] Differentiation is limited to live re-planning and crowd balancing. Classification: YELLOW leaning RED.

### 4.3 Risk → requirement → strength

| Risk | Design requirement | Resulting strength |
|---|---|---|
| Generic trip planner | Operator heat-map view plus simulation metric | Measured operational impact |
| No venue data | Synthetic venue built from public zone lists, labelled | Honest and reproducible |
| LLM invents activities | Plans only from the catalogue via solver | Reliability |
| Steering visitors feels manipulative | Always tell the visitor why; never violate stated constraints | Matches "without spoiling the experience" |
| Incumbents | Position as a layer for existing apps | Adoption path |

Carry test: medium-high, but demo polish on mobile matters and the field is likely crowded.

## 5. Why the other seven are not finalists, and what would revive them

| Challenge | Reason | Revive if |
|---|---|---|
| Accessible journey | No public route or station-accessibility data found; facts would be invented | RCRC shares data at the bootcamp |
| Savvy playtesting | Mostly front-end engineering | A strong full-stack developer joins |
| CDF matching | Fictional directory; modest demo | CDF provides a real directory |
| NCE event insights | Hard to rise above summarisation | Owner provides real visitor data |
| DGDA mud walls | No labelled images; accuracy claim unprovable | DGDA provides expert-labelled photos |
| Alinma banking agent | Too broad; compliance | A narrow, verifiable sub-problem emerges |
| Heritage Commission | Scope and data | Owner narrows to one data source |

## 6. Process point: the 17 Nov gate
- [F] Round-1 qualifiers are announced on 17 Nov, one day after registration closes.
- [I] The first cut is therefore probably made on the registration form itself: challenge choice, the short solution description, technologies and the team. That description deserves care.

## 7. Recommendation and decision needed
Register under STC Bank (Finance and Business track). Keep Urban Compass as the alternative only if a map developer and a planner or architect are confirmed today. Confidence: moderate; main unknowns are crowding and what the owner provides. Awaiting user approval; not a final idea selection.

## 8. Sources added in this document
| Source | Publisher | URL | Retrieved | Reliability |
|---|---|---|---|---|
| Weekly POS report, 19 Sep 2026 | SAMA | https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_19_Sep_2026.pdf | 15 Nov 2026 | High |
| Weekly POS report, 31 Oct 2026 | SAMA | https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_31st_Oct_2026.pdf | 15 Nov 2026 | High |
| POS transactions by sector and city | KAPSARC | https://datasource.kapsarc.org/explore/dataset/point-of-sale-transactions-by-sector-and-city/ | 15 Nov 2026 | High |
| SAMA licenses Malaa (open banking) | Arab News | https://www.arabnews.pk/node/2652003/business-economy | 15 Nov 2026 | Medium |
| Riyadh Season app listing | Apple App Store / GEA | https://apps.apple.com/hk/app/riyadh-season/id6467569767 | 15 Nov 2026 | High |
| Behind the scenes of Riyadh Season's ticketing | Arab News | https://www.arabnews.pk/node/2627465/behind-scenes-riyadh-season%E2%80%99s-ticketing-revolution | 15 Nov 2026 | Medium |
| Tobacco shop requirements (example of layered rules) | MOMAH | https://momah.gov.sa/sites/default/files/2025-05/ashtratat%20mhlat%20by%60%20altbgh.pdf | 15 Nov 2026 | High |

Search limits: STC Bank's business page blocked automated reading, so its product list is unverified; no interviews with challenge owners; crowding per challenge unknown.
