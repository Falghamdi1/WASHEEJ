# WASHEEJ | وشيج — Technical and Product Handover

Prepared: Mon 16 Nov 2026 (Riyadh). Purpose: move all Washeej work from the Claude Project chat into Claude Code without losing anything. This document does not redesign the project.

## Labels used in this document

| Label | Meaning |
|---|---|
| **[F]** | Verified fact: checked against a source, a file or a script run |
| **[D]** | Decision already made by the user or agreed in the project |
| **[P]** | Proposal written for this handover, not yet approved. Change freely |
| **[A]** | Assumption that has not been tested |
| **[U]** | Unknown |

## 0. Read this first

- **[F] No product code exists yet.** What exists: research, a data-feasibility audit, one real dataset (national weekly card-spending series), two analysis scripts with reproducible results, bilingual explainer decks (PPTX/PDF) and two narrated explainer videos. Nothing has been built for the simulator, models, agent, gate, API or UI.
- **[D] Product:** an investigation system for STC Bank's challenge "Early Detection of Corporate Relationship Decline" (AgentX Riyadh, 4th edition, Finance and Business track). For each material drop in a business client's activity it returns one of four answers: seasonal effect, business contraction, relationship deterioration, or INCONCLUSIVE. Then it recommends an action for a person to approve.
- **[F] Key dates:** registration closes 16 Nov; round-1 qualifiers 17 Nov; virtual bootcamp 18–20 Nov; first submission 21 Nov; onsite qualifiers announced 24 Nov; onsite in Riyadh 28–30 Nov; ceremony 1 Dec.
- **[F] Team:** no confirmed teammates as of 15 Nov (see `docs/project/00_Decision_Log.md`).
- **The one rule that must never break:** all client-level data is synthetic and must be labelled that way everywhere. No accuracy, lead-time or revenue figure may be presented as real banking performance.

---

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

---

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
| F3 | Calendar features: Hijri events, salary cycle, Gregorian seasonality, sector index | MUST | [D], definitions in §3.6 | Exists today in the analysis scripts |
| F4 | Per-client, per-flow expected range (baseline) | MUST | [D] | Regression with calendar regressors |
| F5 | Change detection: persistent shift vs one-off blip | MUST | [D] | |
| F6 | Diagnosis: score the hypotheses, or return INCONCLUSIVE | SHOULD → treat as MUST | [D] | It is the differentiator |
| F7 | Investigation agent (one LLM) with fixed evidence tools | MUST | [D] | Not multi-agent |
| F8 | Deterministic evidence gate | MUST | [D] | |
| F9 | Investigation report: facts / assumptions / unknowns, confidence, missing evidence | MUST | [D] | |
| F10 | Recommendation playbook keyed to evidence type | MUST | [D] | Fixed playbook; LLM does not invent actions |
| F11 | RM workspace UI | MUST (Streamlit fallback) | [D] | See §7 |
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
- **[P] LLM provider:** not chosen. The Anthropic API (Claude) is the natural choice given the toolchain. A deterministic template fallback must exist for the demo.
- **[F] Vision only:** SAMA's open-banking framework covers account-information services with customer consent. With consent, a client's activity at other banks could be seen directly. Not MVP.
- **[A] Production:** runs inside the bank's environment, with in-Kingdom hosting of the LLM or a local model. This is an assumption about Saudi data rules that has not been checked.

---

## 3. Dataset and data documentation

### 3.1 Inventory (all in this repo unless stated)

| File | Real / derived / synthetic | Rows | Source | sha256 (first 16) |
|---|---|---|---|---|
| `data/real/pos_total_value_weekly.csv` | **Real**, original, unmodified | 270 | SAMA weekly POS via KAPSARC API | `adf621ea16320762` |
| `data/derived/pos_chart.json` | **Derived** from the CSV (last 79 weeks) | 79 | Computed in session; derivation re-verified 16 Nov | `4c09666be8e510ef` |
| `data/synthetic/illustrative_client_scenarios.json` | **Synthetic**, illustrative only | 26 weeks × 3 clients | Exported 16 Nov from the seeded generator in `presentation/source/build.js` | see MANIFEST |
| `data/synthetic/export_illustrative_series.js` | Script that regenerates the file above | — | Copied logic from build.js lines 86–95 | see MANIFEST |
| `analysis/outputs/*.txt` | Analysis outputs (real data) | — | Re-run 16 Nov; identical to the audit's figures | see MANIFEST |

**[F] There is no synthetic client ledger yet.** The simulator (F2) is the first thing to build.

### 3.2 `data/real/pos_total_value_weekly.csv`

| Column | Type | Meaning |
|---|---|---|
| `d` | date (ISO `YYYY-MM-DD`) | Week start date as published (`starting_date` in KAPSARC). Mostly Sundays |
| `v` | integer | Total point-of-sale transaction **value, in thousand SAR**, all sectors, all cities, Saudi Arabia, for that week. So `12350000` = SAR 12.35 billion |

**Provenance [F]:**
- Dataset: KAPSARC "point-of-sale-transactions-by-sector-and-city", originally published by SAMA as weekly POS reports.
  - Page: https://datasource.kapsarc.org/explore/dataset/point-of-sale-transactions-by-sector-and-city/
  - API: https://datasource.kapsarc.org/api/explore/v2.1/catalog/datasets/point-of-sale-transactions-by-sector-and-city/records
- Read page by page from the API through a browser on 15 Nov 2026 and transcribed. The column sum 2,937,772,769 matched the API's own aggregate.
- **[U]** The exact API filter string was not saved. To reproduce: filter `sectors` = the Total line, `city` = the Total line, and the measure = value (thousand SAR), then sort by `starting_date`. Check the sum against the figure above.

**Properties [F]:**
- 2020-05-10 to 2025-07-06; 270 weeks; no missing weeks.
- One irregular start (2020-06-20, a Saturday) gives one 6-day and one 8-day gap.
- Min 3,253,178 (2020-05-24); max 20,098,053.
- Contains five Ramadans (2021–2025), five Eid al-Fitr and six Eid al-Adha periods.

**Limitations:**
- Stale by about 16 months: KAPSARC stops in July 2025, probably because SAMA changed its category scheme during 2025 [I].
- The 2020 pandemic weeks distort baselines; drop them for training.
- Consumer card spending only. It does not describe payroll, supplier payments, business-to-business flows, balances or any bank's share of a client.
- KAPSARC licence and reuse terms were not checked [U].

### 3.3 `data/derived/pos_chart.json`
- **[F]** A list of 79 objects for weeks 2024-01-07 to 2025-07-06, drives the chart on deck slide 3:
  - `d`: label `"Mon YY"`, e.g. `"Mar 24"`
  - `v`: value in **SAR billion**, = CSV `v` / 1,000,000, rounded to 2 decimals
  - `e`: boolean; true when any day of the week falls in Ramadan, 1–5 Shawwal, or 8–13 Dhu al-Hijjah (Umm al-Qura calendar via `hijridate`)
- **[F] Re-verified 16 Nov:** all 79 values, labels and flags match a recomputation from the CSV.

### 3.4 `data/synthetic/illustrative_client_scenarios.json`
- **[F]** Synthetic, fictional, for slides only. It is **not a modelling dataset**.
- Generated by a seeded linear congruential generator (seed 7) in `build.js`. 26 weeks, index 100 = normal.

| Key | Series | Shape |
|---|---|---|
| `client_A_restaurant_group_seasonal` | `actual`, `expected_for_season` | Expected dips to 80/66/62/64/78 in weeks 10–14; actual = expected ± noise |
| `client_B_building_materials_contraction` | `money_in`, `money_out` | Both decline about 2 points a week from week 8 |
| `client_C_logistics_possible_deterioration` | `money_in`, `money_out` | Money in declines 2.5 points a week from week 9; money out flat around 97–103 |

### 3.5 Data read or referenced but not saved as files
Recovery steps are given for each.

| Item | What we know [F] | How to recover |
|---|---|---|
| Full KAPSARC dataset | 31,262 records; columns `starting_date`, `number_value_change_transactions` (4 measures: value in thousand SAR, number in thousands, weekly % change of each), `sectors` (17 + Total), `city` (11 + Total), `value`. No sector-by-city cross | Use the API above. Export via `/exports/json` or `/exports/csv` (export works in a browser; it was blocked from the old sandbox) |
| Sector series used for the Ramadan 2024 contrast | Clothing and footwear +71%; jewellery +43%; restaurants and cafés −26%; construction materials −23%; education −40%; health +1%; national −2% (four Ramadan weeks vs four weeks before) | Values were read through the API in the browser and **not saved**. Re-pull the 17 national sector series |
| SAMA weekly POS PDFs | Current to at least 31 Oct 2026; tables by activity and city; category scheme changed in 2025 | e.g. https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_31st_Oct_2026.pdf. Python extraction untested; about 70 PDFs to reach the present |
| SAMA Monthly Statistical Bulletin | SARIE transfers, bank credit by activity, cheque clearing; monthly, national | e.g. https://www.sama.gov.sa/en-US/EconomicReports/MonthlyStatistics/Monthly_Bulletin_Jan_2026.pdf |
| UCI Online Retail II | 1,067,371 real transactions, Dec 2009–Dec 2011, CC BY 4.0, 43.5 MB xlsx | https://archive.ics.uci.edu/dataset/502/online+retail+ii (download not tested) |
| PKDD'99 Berka | Real Czech bank, ~5,300 clients, ~1M transactions | https://relational.fel.cvut.cz/dataset/Financial (download not tested) |

### 3.6 Calendar features (exact definitions in `analysis/hijri_test.py`)
For each week (7 days from the start date), using the Umm al-Qura calendar (`hijridate` 2.6.0):

| Feature | Definition |
|---|---|
| `ram` | Share of the week's days in Ramadan (Hijri month 9) |
| `last10` | Share of days in Ramadan with Hijri day ≥ 20 |
| `fitr` | Share of days in Shawwal 1–5 |
| `adha` | Share of days in Dhu al-Hijjah 8–13 |
| `sal` | 1 if any day of the week is the 27th of the Gregorian month. **[A] salary day = 27th** |
| `sal_next` | `sal` lagged one week |
| `t`, `s1..s3`, `c1..c3` | Trend (years) and annual Fourier terms (day-of-year + 3) |

### 3.7 Analysis results on real data (re-run 16 Nov; reproduced exactly)

**Effect sizes** (full sample, log-linear; full-week exposure):

| Feature | Effect |
|---|---|
| Salary week | +18% |
| Week after salary | +14% |
| Ordinary Ramadan week | −7% |
| Last ten days of Ramadan | +29% |
| Eid al-Fitr window | −46% |
| Hajj / Eid al-Adha window | −20% |

**Specification 1** (156 test weeks over three rolling years; MAPE):

| Weeks | Lag-52 | Gregorian | + Hijri |
|---|---|---|---|
| All (156) | 8.8% | 11.6% | 11.1% |
| Event (25) | 24.8% | 18.9% | **11.0%** |
| Other (131) | 5.8% | 10.2% | 11.1% |

In event weeks the bootstrap interval for the gain excludes zero.

**Specification 2** (year-over-year; MAPE):

| Weeks | Lag-52 | + salary | + salary + Hijri |
|---|---|---|---|
| All (156) | 10.4% | 10.4% | 9.0% |
| Hijri-affected (34) | 23.0% | 23.1% | **16.7%** |
| Other (122) | 6.9% | 6.9% | 6.9% |

The interval narrowly includes zero.

**False "decline" flags** (actual >15% below expected): lag-52 18, + salary + Hijri 17. **No material reduction.**

**[F] Also visible in the re-run output, and not stated in the decks:**
- With a 2-standard-deviation flag rule, spec 1 produced *more* false flags with Hijri features (16) than without (8), driven by ordinary weeks (14 vs 4).
- At thresholds of >10% and >20%, spec 2 gives 39 vs 37 and 13 vs 13.

The Hijri layer improves average error in event weeks but **does not yet reduce false alerts**. Do not use it as the headline until the per-sector retest passes.

### 3.8 Planned synthetic ledger
**[P] schema**, from the [D] content in doc 04 §6. Parquet or DuckDB.

| Table | Key columns (type) | Notes |
|---|---|---|
| `clients` | `client_id` (str, pseudonym), `sector` (str, one of 6–8), `size_band` (S/M/L), `rm_id` (str), `annual_revenue_sar` (float, synthetic), `onboard_date` (date) | 300–500 clients |
| `daily_flows` | `client_id`, `date`, `flow_type` (enum: `card_collections`, `transfer_collections`, `supplier_payments`, `payroll`, `government_payments`, `own_account_out`, `own_account_in`), `amount_sar` (float), `count` (int) | ≥4 years daily (3 Ramadans to train, 1 to test) |
| `transfers_out` | `client_id`, `date`, `amount_sar`, `dest_bank_code` (str), `is_own_account` (bool), `counterparty_id` (str) | Supports the sweep signal. [U] whether Saudi IBAN bank codes can be used this way |
| `balances` | `client_id`, `date`, `eod_balance_sar` | Balance-behaviour signal |
| `products` | `client_id`, `date`, `payroll_active`, `pos_active`, `cards_active` (bool) | Product drop-off sequence |
| `counterparties` | `client_id`, `counterparty_id`, `role` (payer/payee), `first_seen`, `last_seen` | Counterparty loss |
| `scenarios` (**hidden ground truth**) | `client_id`, `scenario` (enum below), `start_date`, `ramp_weeks`, `intensity`, `params_json` | Never readable by the detector or agent code |

- **Scenario enum:** `none`, `seasonal_only`, `contraction`, `migration_gradual`, `migration_abrupt`, `migration_partial`, `one_off_shock`, `ambiguous_mixed` (should yield INCONCLUSIVE).
- **Calibration:**
  - Retail-facing sectors take seasonal shape from the KAPSARC sector series (per-sector Hijri and salary effects).
  - Non-retail sectors use explicit assumptions, labelled as such.
  - Noise and client heterogeneity are parameters, used in a sensitivity analysis.

### 3.9 How the data powers the intelligence

| Data | Powers |
|---|---|
| Real national and sector POS | Calendar effect sizes and seasonal shapes (F3), simulator calibration (F2), and the "35% vs 5%" motivating evidence |
| Synthetic ledger | Baselines (F4), detection (F5), diagnosis (F6), agent tools (F7), benchmark (F14), demo |
| Hidden scenario labels | Ground truth for precision/recall, lead time, false alerts in Ramadan, and correct-cause rate |
| (Later) bank data via the adapter | Everything, plus real validation |

### 3.10 Data limitations
- Client-level separability between contraction and migration is **true by construction** in a simulation. Only bank data or bank experts can test that theory.
- POS calibrates retail-facing collections only.
- Weekly resolution blurs Eid, which falls mid-week; no daily public data exists.
- Only five Ramadans are available.

---

## 4. Technical architecture

### 4.1 Tools actually used so far [F]

| Tool | Version | Used for |
|---|---|---|
| Python | 3.13.18 | Analysis, deck post-processing, audio |
| pandas / numpy | 3.0.5 / 2.5.3 | Analysis |
| hijridate | 2.6.0 | Umm al-Qura conversion |
| Node.js | 22.23.4 | Deck generation |
| pptxgenjs | 4.0.1 | PPTX generation |
| LibreOffice (headless) | — | PPTX → PDF |
| poppler `pdftoppm` | — | PDF → PNG scene frames |
| ffmpeg | 6.1.1 | Video assembly |
| sherpa-onnx | 1.13.8 (exactly; 2.x drops espeak) | Kokoro English TTS, Whisper ASR check |
| piper-tts | 1.8.0 | Arabic TTS (ar_JO kareem medium) |
| soundfile / fonttools | 0.14.0 / 4.67.0 | Audio I/O; font conversion |
| IBM Plex Sans Arabic | @fontsource 5.3.0 → TTF via `presentation/fonts/conv.py` | Arabic deck font |

### 4.2 Product stack

| Area | Status | Choice |
|---|---|---|
| Language (models, simulator, agent) | [D] | Python |
| Modelling | [D] | Regression with calendar regressors plus change detection; statsmodels or scikit-learn; `ruptures` optional. **No deep learning** |
| Storage | [D] Parquet / [P] DuckDB | Parquet files; DuckDB for queries from tools |
| Backend API | [P] | FastAPI (`/clients`, `/alerts`, `/investigations/{id}`, `/feedback`, `/scenarios/inject`, `/benchmark`) |
| UI | [D] Streamlit fallback / [P] Streamlit first | Streamlit gets a working demo today. A front-end teammate may later build React/Next.js against the same API |
| LLM / agent | [D] one agent with tools / [P] Anthropic API, tool use | Template fallback when the API is unavailable |
| Gate | [D] | Pure Python, no AI |
| Evaluation | [D] | Benchmark harness vs lag-52 and Gregorian-only baselines |

### 4.3 Component diagram [P]

```
 data/real (SAMA POS) ──calibrate──► simulator (F2) ──► data/synthetic/ledger.parquet
                                              └──► scenarios_hidden.parquet (ground truth; detector cannot read)

 ledger ─► features (F3: Hijri/salary/Fourier, sector index)
        ─► baseline (F4: expected range per client × flow)
        ─► detector (F5: persistent breach) ─► Alert JSON
                                                │
                     calendar pre-check ── inside seasonal range? ──► close as SEASONAL (no LLM call)
                                                │ no
                                                ▼
                        investigation agent (F7, one LLM) ──calls──► evidence tools (pure Python over the ledger)
                                                │ draft Report JSON
                                                ▼
                                     evidence gate (F8, deterministic) ──fail──► block / downgrade to INCONCLUSIVE
                                                │ pass
                                                ▼
                         playbook (F10) ─► report (F9) ─► API ─► RM workspace (F11) ─► Approve/Edit/Dismiss (F13)

 evaluation harness (F14): runs detector + diagnosis on all clients, joins hidden labels AFTER prediction, reports metrics
```

### 4.4 Agent design
**[D] Tools** (deck slide 7). Signatures are [P].

| Tool | Returns |
|---|---|
| `baseline_calendar_check(client_id, window)` | Expected range vs actual per flow; overlap with Hijri/salary windows; same-window history in past years |
| `inflow_outflow_compare(client_id, window)` | Change in money in vs money out by flow type |
| `product_usage_check(client_id, window)` | Payroll / POS settlement / card activity on-off timeline |
| `sector_compare(client_id, window)` | Client change vs sector-cohort change |
| `transfer_destination_check(client_id, window)` | Trend in transfers to own accounts at other banks; destination mix |
| `counterparty_check(client_id, window)` [P] | Recurring payers lost or gained |

**[D] Rules the agent works under:**
- Every number must trace to a tool result.
- Each statement is labelled fact, assumption or unknown.
- The gate blocks unsupported conclusions.
- INCONCLUSIVE is an allowed answer.
- It recommends; a person decides; no client is contacted automatically.

**[P] Data contracts:**
```json
// Alert
{"alert_id":"A-0001","client_id":"C-0412","window":{"start":"2026-03-01","end":"2026-04-12"},
 "flows_affected":["transfer_collections","card_collections"],"drop_pct":-34.2,"weeks_below_band":5,
 "revenue_at_risk_sar":120000,"detector":"persistent_breach_v1"}
// Evidence item (from a tool; value is copied, never typed by the LLM)
{"evidence_id":"E-17","tool":"inflow_outflow_compare","hypothesis":"deterioration","direction":"for",
 "strength":0.7,"value":{"money_in_change_pct":-38.0,"money_out_change_pct":-2.1},"text":"Collections down while payments continue"}
// Report (agent draft; gate validates)
{"alert_id":"A-0001","verdict":"deterioration|contraction|seasonal|inconclusive","confidence":"high|medium|low",
 "hypotheses":[{"name":"deterioration","score":0.78,"label":"Strong evidence"},{"name":"contraction","score":0.21,"label":"Weak evidence"},{"name":"seasonal","score":0.0,"label":"Ruled out"}],
 "statements":[{"text":"Money in fell 38% while money out fell 2%","kind":"fact","evidence_ids":["E-17"]},
               {"text":"The client may be routing collections to another bank","kind":"assumption","evidence_ids":["E-17","E-21"]}],
 "missing_evidence":["Reason for the shift","Client's total banking activity"],
 "recommended_action_id":"PB-DET-01","draft_outreach":null}
```

**[P] Gate checks:**
1. Every number in every statement matches a value in a cited evidence item (tolerance: rounding).
2. Every `fact` cites at least one evidence ID that exists.
3. The verdict is one of the four.
4. The verdict is consistent with the scores and the τ/δ rule; otherwise it is forced to INCONCLUSIVE.
5. `recommended_action_id` exists in the playbook for that verdict.
6. No raw identifiers appear in the text.

On failure: block and re-ask once, then downgrade to INCONCLUSIVE with the reasons shown.

**[F] Prompts: none have been written yet.** [P] The system prompt should state the rules above, the tool list, the output JSON schema, and that the model must quote values only from tool results.

### 4.5 Existing code (all copied unmodified)

| File | Purpose | Run | Caveats |
|---|---|---|---|
| `analysis/hijri_test.py` | Spec 1 out-of-sample test (Gregorian vs + Hijri vs lag-52), bootstrap, effect sizes | `python3 -I analysis/hijri_test.py data/real/pos_total_value_weekly.csv` | Needs pandas, numpy, hijridate |
| `analysis/hijri_test2.py` | Spec 2 year-over-year test; fixed-threshold false flags | same pattern | |
| `presentation/source/build.js` | Generates the 12-slide EN/AR decks (theme, layouts, RTL mirroring, charts) | `node build.js <en\|ar> <out.pptx>` | Reads `strings.js`, `pos_chart.json`, `timings_<lang>.json` **from its own directory**: copy `data/derived/pos_chart.json` next to it first |
| `presentation/source/strings.js` | All EN/AR slide text and speaker notes | — | Arabic text has deliberate bidi fixes (see §6.4) |
| `presentation/source/post_ar.py` | Post-processes the Arabic PPTX (RTL on layouts; Arabic font on charts) | `python3 -I post_ar.py deck.pptx` | Edits the file in place |
| `presentation/source/storyboard.js` | Generated the CRI-era storyboard | — | Superseded |
| `presentation/source/timings_{en,ar}.json` | Scene timecodes written into speaker notes | — | Output of `tts_all.py` |
| `presentation/fonts/conv.py` + `package.json` | Converts @fontsource IBM Plex Sans Arabic woff to merged TTF in `~/.fonts` | `npm i && python3 conv.py` | |
| `video/scripts/tts_all.py` | Per-scene narration (Kokoro EN sid 9 speed 0.95; Piper AR length_scale 0.78), Whisper ASR check, writes timings/meta | `python3 -I tts_all.py [en] [ar]` | **Hard-coded paths under `/home/claude/...`**; needs the models (§9.3) |
| `video/scripts/tts_test.py` | Early voice test | — | |
| `video/scripts/audio_beds.py` | Synthesises the original music bed (D-minor pad, −27 dB) and SFX (whoosh, chimes) | `python3 -I audio_beds.py <total_s> <starts_json> <out_dir>` | |
| `video/scripts/produce.py` | Builds narration track, zoom-pan scene clips, crossfades (0.5 s), sidechain ducking, loudnorm −16 LUFS, soft subtitles | `python3 -I produce.py <en\|ar>` | Hard-coded paths; reads scene PNGs |
| `data/synthetic/export_illustrative_series.js` | Regenerates the illustrative client series | `node export_illustrative_series.js` | |

### 4.6 Technical decisions
- **Made [D]:**
  - One agent, not multi-agent.
  - Deterministic gate.
  - Regression plus change detection; no deep model.
  - Simulator and detector built separately, with hidden parameters.
  - Always report lag-52 and Gregorian-only baselines, including where they win.
  - Streamlit fallback.
  - LLM sees aggregates and pseudonyms only.
  - Synthetic labelling everywhere.
  - INCONCLUSIVE class.
  - Fixed playbook.
- **Rejected:** see §6.5.

---

## 5. Research and evidence
Full detail is in `docs/project/01`–`04`. Summary:

- **Competition [F]:** rules, timeline, prizes (SAR 60,000: 30/20/10 thousand), eligibility, 18 challenges (10 open on 15 Nov), and STC Bank's criteria are all in doc 01, with a 13-source register.
  - Overall judging weights are **not published** [U].
  - Previous editions: the 3rd-edition winners were Sunbulla, Sabbaq and MIRSAD.
  - **[D]** The MIRSAD concept was originated by the user and implemented by a friend's team. The user was not on that team.
- **Opportunity ranking [F]** (doc 02/03): STC Bank first (79/100 in doc 03, "carry test: high"), Urban Compass second (69), GEA third (66). Scores are judgement, not measurement.
- **Industry statistics used in the decks:**
  - McKinsey 2025: 1 in 5 companies switch primary operating bank each year; about 3× revenue from fully cross-sold clients.
  - McKinsey 2026: 12–25% of wallet reallocated (excerpt only).
  - BCG CIB 2026: about US$1.1 trillion revenue pool, shifting to client-led models.
  - BCG Payments 2026: Middle East and Africa payments revenue up about 8% a year.
  - Deloitte 2026 outlook: margins and nonbank competition.

  Links are in doc 00. The **older 2017 BCG (10–15% revenue lost to attrition) and Backbase (1–2% from full exits)** figures are in doc 02 but were **removed from the decks** as dated.
- **Competitors / prior art [F]:** C3 AI corporate-churn case (YELLOW). State Bank of Pakistan research shows conventional seasonal adjustment distorts dual-calendar data, which supports the Hijri layer (not claimed as novel).
- **Banking and RM insights [D/H]:**
  - The migration signal families in §2.6.
  - Partial drift is the main loss rather than full exits (BCG/Backbase, older).
  - Alert fatigue is a real adoption risk, hence the alert budget.
  - Governance: run on the bank's data and keep identifiers away from the LLM.
- **STC Bank [F]:** its business site states 30k+ registered businesses and 100M+ transactions. A corporate-lending push was reported in April 2025.
- **Data audit [F]:** verdict "B — commit with conditions"; conditions are in doc 04 §10.

---

## 6. Existing progress

### 6.1 Done and working [F]
- Competition intelligence, challenge matrix, scoring, red team, finalist deep dive, data audit (docs 00–04).
- The real national POS series, saved and checksum-verified.
- Calendar features and two reproducible tests on real data (re-run 16 Nov, identical results).
- WASHEEJ decks (12 slides) in English and Arabic: PPTX, validated, plus PDF. Speaker notes carry the narration with timecodes.
- Narrated videos: English 3:02, Arabic 4:09. Synthetic voices, original music and SFX, soft subtitle tracks.
- The ElevenLabs narration flow and scripts are prepared (`video/narration/elevenlabs_prompts/`).

### 6.2 Partial
- **The Hijri layer:** it helps average error in event weeks. False flags have not improved, and the per-sector retest has not been done.
- **ElevenLabs narration:**
  - Flow `ZggUTdh9vaXUMKFEoKVb` exists in the user's ElevenLabs workspace.
  - Voices chosen: "Ryan – American Documentary Narrator" `GQQpeRnV5mCWTgxKhGo5` (EN) and "Mamdooh Fg" `Rc0jb4oaYXOM4EVr0Jij` (AR, Saudi).
  - Cost estimate: 2,893 + 2,476 credits on a free plan with 10,000.
  - **Both generation attempts failed with "free generations are busy"; nothing was generated or charged.**
  - Free-plan output is non-commercial and requires attribution.

### 6.3 Not started
All of F1–F17: simulator, baselines, detection, diagnosis, agent, gate, report, playbook code, API, UI, benchmark, injection. Also the per-sector Hijri retest, the Online Retail II method check, and banker review of the signals.

### 6.4 Known issues and limitations
- Analysis and video scripts use **hard-coded absolute paths** (`/home/claude/...`). The originals are kept unmodified; adjust paths when you run them.
- `build.js` expects `pos_chart.json` and `timings_*.json` in its own folder.
- Deck slide-3 chart labels repeat ("Jan 24" ×4) because labels are month-level.
- **Arabic typesetting rules that were learnt the hard way** (keep them):
  - After Arabic letters, "%" renders left of the number, so write "%15" style consistently.
  - Avoid en-dash ranges; write «من X إلى Y».
  - Keep the footer Arabic-only.
  - Avoid a sentence-initial bare number followed by other numbers.
- **Licences:**
  - The Arabic Piper voice's training-data licence is unclear (the model card says "see URL").
  - ElevenLabs free-plan output needs attribution.
  - KAPSARC reuse terms were not checked.
- The McKinsey 12–25% figure was read from a search excerpt, not a full page read.
- The shell sandbox could not reach kapsarc, sama, mixkit, huggingface or elevenlabs hosts. The browser and WebFetch could reach public pages.

### 6.5 Rejected or intentionally excluded [D]
- Multi-agent architecture.
- Deep learning.
- Real bank integrations in the MVP.
- Full Arabic UI in the MVP.
- Churn-score framing.
- Autonomous client contact.
- Claims of global novelty.
- Any ROI or return figure.
- Presenting simulation as real performance.
- The name "Corporate Relationship Intelligence (CRI)".
- The 2017 BCG and Backbase figures in the decks.
- Third-party music: Mixkit and YouTube Audio Library were unreachable, so original audio was synthesised instead.
- The other challenges: Urban Compass (fallback only), GEA, accessible journey and others.

---

## 7. Product design

### 7.1 Brand [F]
- **Wordmark:** "WASHEEJ | وشيج", with the separator bar in accent blue. **There is no logo image.**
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
- The 16 Nov explainer diagram of the four-stage pipeline was drawn inline in chat and **is not saved as a file**. The same pipeline appears on deck slides 4, 7 and 9.

---

## 8. Outstanding work

### 8.1 Must build for a complete working product
1. Simulator with hidden scenarios (F2).
2. Calendar features as a module (F3).
3. Baseline and expected range (F4).
4. Persistent-breach detector (F5).
5. Diagnosis scoring with INCONCLUSIVE (F6).
6. Evidence tools (F7).
7. Agent with template fallback (F7).
8. Gate (F8).
9. Report and playbook (F9, F10).
10. Streamlit RM workspace (F11).
11. Benchmark vs baselines (F14).
12. Scripted demo with clients A, B and C.

### 8.2 Should, if time allows
- Alert budget and ranking (F12).
- Feedback logging (F13).
- Scenario injection (F15).
- Schema adapter (F1).
- Per-sector Hijri retest.
- Online Retail II method check.
- FastAPI layer so a React front end can be added.

### 8.3 Do not build
- A multi-agent system or deep models.
- Real bank connectors or open-banking integration.
- A full Arabic UI.
- A chatbot interface.
- Automatic client messaging.
- An ROI calculator with invented numbers.
- Login and user management.

### 8.4 Shortest path to a working product [P]
One Python repo, Parquet data, Streamlit UI, a single agent module with a template fallback, and the benchmark script. The full demo runs offline when `LLM_MODE=template`.

---

## 9. Complete file inventory

### 9.1 This repo (`washeej/`)
Checksums for every file are in `MANIFEST.sha256`.

| Path | Format | Purpose |
|---|---|---|
| `README.md`, `HANDOVER.md`, `CLAUDE.md` | md | Repo intro, this handover, rules for Claude Code |
| `MANIFEST.sha256` | text | sha256 of every file in the bundle |
| `docs/project/00_Decision_Log.md` … `04_STC_Bank_Data_Feasibility_Audit.md` | md | Verbatim copies of the 5 Claude Project docs |
| `docs/briefs/brief_presentation_and_video_(CRI_era).txt` | txt | User's original presentation/video brief (verbatim; uses the old name) |
| `docs/briefs/brief_stc_bank_data_feasibility_audit.txt` | txt | User's original data-audit brief (verbatim) |
| `data/real/pos_total_value_weekly.csv` | csv | Real SAMA/KAPSARC national weekly POS value |
| `data/derived/pos_chart.json` | json | Slide-3 chart data derived from the CSV |
| `data/synthetic/illustrative_client_scenarios.json` | json | Fictional A/B/C series for slides |
| `data/synthetic/export_illustrative_series.js` | js | Regenerates the file above |
| `analysis/hijri_test.py`, `analysis/hijri_test2.py` | py | Hijri tests on real data |
| `analysis/outputs/hijri_test_output.txt`, `hijri_test2_output.txt` | txt | Outputs re-run 16 Nov |
| `presentation/source/build.js`, `strings.js`, `post_ar.py`, `storyboard.js`, `timings_en.json`, `timings_ar.json` | js/py/json | Deck generator and inputs |
| `presentation/fonts/conv.py`, `package.json`, `package-lock.json` | py/json | Arabic font setup |
| `presentation/output/WASHEEJ_Explainer_{EN,AR}.{pptx,pdf}` | pptx/pdf | Final decks |
| `presentation/output/WASHEEJ_Explainer_{EN,AR}_slide_text.md` | md | Text, charts and notes extracted from each deck |
| `presentation/output/scenes_{EN,AR}/scene-01..12.png` | png | 1920×1080 slide renders used as video frames |
| `video/scripts/tts_all.py`, `tts_test.py`, `audio_beds.py`, `produce.py` | py | Narration, music/SFX, video assembly |
| `video/narration/notes.json` | json | 12 EN + 12 AR narration texts |
| `video/narration/subtitles_{EN,AR}.srt` | srt | Subtitle tracks |
| `video/narration/elevenlabs_prompts/prompt_{en,ar}.txt` | txt | Full scripts prepared for ElevenLabs (scenes separated by `[long pause]`) |

### 9.2 Media bundle (`washeej-media.zip`; keep out of git, about 100 MB)

| Path | Purpose |
|---|---|
| `videos/WASHEEJ_Explainer_Video_EN.mp4`, `..._AR.mp4` | Final narrated videos (3:02, 4:09) |
| `narration_audio/{en,ar}/scene_01..12.wav`, `meta.json` | Per-scene narration audio and timing metadata |
| `archive_CRI_superseded/` | CRI-era decks, PDFs, storyboard, silent animatics, scene-asset zips, previous `build.bak.js` / `strings.bak.js` |

### 9.3 Not included, and how to recover
| Item | Why not | Recovery |
|---|---|---|
| TTS/ASR models (865 MB) | Size; public | `https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-en-v0_19.tar.bz2`, `.../tts-models/vits-piper-ar_JO-kareem-medium.tar.bz2`, `.../asr-models/sherpa-onnx-whisper-base.tar.bz2` (URLs verified 16 Nov) |
| Video intermediates (`work_en/`, `work_ar/`: per-scene clips, voice/music/sfx WAVs) | Regenerable | Run `produce.py` |
| QA images (`chk.jpg`, `chk2.jpg`, `frames.jpg`) | Scratch | — |
| `preview_test.mp3` | A 61-byte error body from a blocked download, not audio | — |
| Sector-level KAPSARC values | Never saved | §3.5 |
| Inline diagrams and charts drawn in chat | Rendered in chat, not files | Deck slides 4/7/9 show the same pipeline |
| Claude Project chat history | Lives in claude.ai | The Project docs (copied here) are the record of decisions |

---

## 10. Prioritized implementation roadmap for Claude Code [P]

Timing assumes you start the evening of 16 Nov. The bootcamp runs 18–20 Nov and the first submission is due 21 Nov. Each phase has an acceptance test; do not start the next phase until it passes.

### Orchestration principle
Use separate subagents for work that must stay independent, and give each one a contract file.

- **Simulator agent:** owns `washeej/sim/`. It writes the ledger and `scenarios_hidden.parquet`.
- **Modelling agent:** owns `washeej/features`, `baseline`, `detect` and `diagnose`. It is **not allowed to read** `scenarios_hidden.parquet` or `sim/params*`. This enforces the "simulator and detector separate" condition.
- **Agent/gate agent:** owns `washeej/agent`, `tools`, `gate` and `playbook`. It works against fixture JSON until the models are ready.
- **UI agent:** owns `app/`. It builds against fixture JSON.
- **Evaluator agent:** owns `eval/`. It is the only code that joins predictions with hidden labels, **after** prediction.
- **Reviewer agent** (fresh context): red-teams claims, labels and the gate before any demo.

### Phase 0 — Repo and contracts (about 1 h)
- Set up the structure (`washeej/`, `app/`, `eval/`, `tests/`, `data/`). `pyproject.toml` with pandas, numpy, pyarrow, duckdb, statsmodels, scikit-learn, hijridate, streamlit, anthropic, pydantic, pytest.
- Write the Pydantic models for Alert, EvidenceItem, Hypothesis, Report and PlaybookAction (§4.4). Write the ledger schema (§3.8). Add fixture JSON for clients A, B and C.
- **Accept when:** `pytest` passes on schema round-trips; fixtures validate.

### Phase 1 — Run in parallel (about 4–6 h)
- **1a Simulator (F2):**
  - 400 clients, 7 sectors, 4 years of daily data, all scenario types including `ambiguous_mixed`.
  - Seasonality calibrated from `data/real` using the `analysis/` feature definitions.
  - Hidden labels in a separate file; seed-controlled; a `sensitivity` knob.
  - Accept when: summary plots show Ramadan dips; per-scenario counts are correct; the modelling code cannot import the params.
- **1b Features, baseline, detection (F3–F5):**
  - Port the feature code from `analysis/hijri_test.py` into a module.
  - Per-client, per-flow regression with a prediction interval; persistent-breach detector.
  - Accept when: unit tests on synthetic toy series pass, and the lag-52 and Gregorian-only baselines are implemented behind the same interface.
- **1c Tools, gate, playbook (F7 tools, F8, F10):**
  - Pure-Python tools over DuckDB/Parquet.
  - Gate with the six checks; playbook table.
  - Accept when: gate tests pass, including a fabricated-number case (blocked), a missing-evidence fact (blocked) and a low-margin case (forced INCONCLUSIVE).
- **1d UI skeleton (F11):**
  - Streamlit pages: Portfolio, Alerts, Investigation, Benchmark.
  - Brand colours from §7.1; permanent synthetic banner.
  - Accept when: it renders all fixture cases.

### Phase 2 — Diagnosis and agent (about 3–4 h)
- Diagnosis scoring (F6) with τ/δ and calendar pre-check.
- Agent loop with tool use; `LLM_MODE=template` fallback that fills the report from the evidence deterministically.
- **Accept when:** the A/B/C fixtures produce Seasonal (no LLM call), Contraction and Deterioration; `ambiguous_mixed` produces INCONCLUSIVE; every report passes the gate in both LLM and template modes.

### Phase 3 — Integration and benchmark (about 2–3 h)
- End-to-end on the full synthetic ledger.
- `eval/run_benchmark.py` reports, per method (Washeej, lag-52, Gregorian-only):
  - detection precision and recall;
  - lead time;
  - false alerts inside and outside Ramadan/Eid;
  - correct-cause rate;
  - a confusion matrix over the 4 outcomes.
- Results are written with the label "synthetic benchmark".
- **Accept when:** numbers are reproducible from a seed, and cases where a baseline wins are reported, not hidden.

### Phase 4 — Demo hardening (about 2 h)
- Scripted demo path (§2.4); scenario injection (F15) if time allows; offline mode; cached LLM outputs for the demo clients.
- Reviewer-agent red team: synthetic labels, gate bypass attempts, wording of claims.
- **Accept when:** two clean end-to-end runs in offline mode, with no network.

### Phase 5 — Should-haves and polish (remaining time)
- Alert budget and ranking (F12), feedback log (F13), schema adapter (F1).
- Per-sector Hijri retest (`analysis/`, real data).
- Optional Online Retail II detection check.
- Update the decks' "what exists" slide (9) and the validation slide (10) with real benchmark outputs. Edit `presentation/source/strings.js` and rebuild.

### Before or at the bootcamp (non-code)
- Ask STC Bank mentors for a schema, a sample, or a review of the six signal families (audit condition 4).
- Recruit or confirm a finance/business teammate for signal review and the playbook.
