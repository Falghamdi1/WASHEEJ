# Architecture review and synthetic-to-real readiness (before Program Phases 6 to 8)

**All data are SYNTHETIC.** No figure here measures a bank, STC Bank or a real customer. This is a review and a proposal: no
code, dataset, protocol or result was changed or generated for it. Branch `data-intelligence`, 27 Nov 2026.

**Naming.** "Phase 6/7/8" in `docs/WORKSTATION.md` and `docs/VALIDATION.md` are the old product roadmap. The phases planned
here are called **Program Phase 6, 7 and 8** (P6, P7, P8). Decisions asked for here are **D-1 to D-8**. They are distinct
from CLAUDE.md **amendment D1** and from the program's earlier decisions D1 to D6 (`02` §10).

**Labels used throughout.**
- **[M]** measured, with its source.
- **[E]** exists in the code today.
- **[H]** hypothesis, not tested.
- **[P]** proposal, needs approval.

---

## 0. Answer to the central question

WASHEEJ can become a time-aware, bank-agnostic system through three changes. **None of them creates lead time that the data
do not contain.**

1. **Report four things, not one alert:**
   - risk for a stated outcome and horizon;
   - evidence strength;
   - data sufficiency;
   - what is unknown.

   Each is computed and evaluated separately (section 3).
2. **Put one canonical, time-stamped event timeline behind every bank** (section 2):
   - each bank maps its own schema onto it, with confirmation by a person;
   - the coverage of each source is stated explicitly;
   - when a source is absent, the system degrades in a documented way.
3. **Evaluate behaviour under conditions rather than score on one generator** (section 5):
   - positive and negative controls;
   - look-alikes and recoveries;
   - cases where early warning is impossible;
   - schemas and missing sources not seen in development;
   - sealed, pre-registered tests.

**What the measurements say [M]:**

| Measurement (central regime) | Result | Source |
|---|---|---|
| 60-day early recall, original engine | 1.2%, below chance (2.9%) | `03` §12 |
| Customer AUC before onset, best central-fitted score | 0.53 (0.5 = no information) | `03` §11.1 |
| Decliners missed at 60 days (of 237) | 81 had no precursor; 66 had a precursor shorter than 60 days; 90 had a longer one that was not caught | `03` §12 |
| Share of business already lost when a 60-day warning was due | 2.5% (median) | `03` §12 |
| After-onset candidate, sealed test | detected within 60 days of onset: 85 → 121 of 320; healthy customers warned 395 → 405 | `03` §9.2 |

All of these limits are set by the generator's own assumptions, so they say nothing, either way, about real customers. **The
critical path for all three phases is access to real, dated outcomes and data** (`01` §8). Without them every lead-time
and probability figure stays a property of the generator.

---

## 1. Product direction: continuous and time-aware

### 1.1 What changes

| Today [E] | Proposed [P] |
|---|---|
| Monthly batch; alert when a customer's own baseline is breached persistently | Reassessment when new information arrives, plus a scheduled pass |
| One output: verdict plus a concern level (six levels, `washeej/team/concern.py`) | Four separate quantities (section 3), a horizon, and what changed since the last assessment |
| Early-warning target fixed at 60 days in the evaluation protocol | Several horizons, each evaluated against onset with its chance level |

### 1.2 Event-driven reassessment [P]

The assessment re-runs on these triggers:
- a new feed batch arrives (transactions, balances, payroll files);
- a source changes coverage state (for example from late to missing);
- a new interaction or ticket becomes available (`available_at`);
- a confirmed company event, such as a renewal;
- a scheduled pass (monthly for monthly-only banks, daily where daily data exist).

**Feasibility:**
- The as-of read function and the event-level generator already exist (`02` §1, `04`), so replaying a customer's timeline
  day by day is possible synthetically. [E]
- **Risk [H]: continuous mode multiplies alerts.** It needs hysteresis: change the level only on a material change, with a
  minimum dwell time. Alert burden per RM must be a metric (section 5.5).

### 1.3 Horizons [P]

7, 30, 60 and 90 days, each offered only where the bank's data can support it.

| Horizon | Needs | Feasibility |
|---|---|---|
| 7 days | Daily or event data, and an outcome dated to the day | Synthetic: evaluable, since onset is defined on a daily latent series (`02` §4.1). Real: unknown |
| 30 to 90 days | Monthly data at least, and a dated outcome | Synthetic: evaluable. Real: needs `outcome_confirmed_at` from the bank |
| Hours | An intraday feed | **Not feasible** with any source here: end-of-day batches and monthly snapshots cannot resolve hours. Out of scope unless a bank provides intraday data |

**Anchoring rule (binding for P7) [P]:**
- Every horizon is scored against **onset**, with its chance level, as in `06` and `03` §12.
- Detection after onset is reported as such and is **never relabelled as early warning**.
- No study measuring the lead time of corporate attrition signals was found (`03` §2), so any claim of "months ahead" is [H]
  until real outcomes exist.

### 1.4 Time-to-event modelling [H, to be compared in P7]

- **Discrete-time hazard:** a logistic model on customer-period rows with time-varying covariates, censored at outcome or
  data end. It is the simplest form, gives every horizon from one model, and handles customers who never decline.
- **Not yet run:** random forests, Cox or other survival models, XGBoost, LightGBM, CatBoost (`03` §10.4).
- **Complexity is not assumed to help.** Boosting added nothing before onset on these data (`03` §10.1). P7 compares, with
  the same splits and pre-registration:
  - the current rules engine;
  - a per-horizon logistic model;
  - the hazard model;
  - one more complex model, only if the simpler ones leave measurable room.

### 1.5 Dynamic baselines [P]

- **Kept [E]:** the customer's own baseline with calendar terms (needs at least 12 weeks of history, `washeej/baselines.py`)
  and the sector peer comparison.
- **Added:**
  - peer cohorts within one bank (sector × size), with a minimum cohort size;
  - a baseline reset after a confirmed benign event (renewal, restructuring).
- **Risk [H]:** an adaptive baseline can absorb a slow decline. Keep a long-memory reference beside the adaptive one, and
  test slow, gradual pathways explicitly (section 5).

---

## 2. Bank-agnostic data architecture [P unless marked]

```
 bank feeds (CSV, Excel, DB, API, permitted open-banking feeds)
   │ L1 ingestion: raw copy kept unchanged, checksum, received_at
   ▼
 L2 schema mapping: profiling → candidate mapping → confidence → PERSON CONFIRMS ambiguous fields → versioned mapping
   │      every field gets a role: input | restricted | truth | meta          (generalises washeej/team/fieldmap.py [E])
   ▼
 L3 quality and coverage: per source × period: received | genuine zero | late | missing | unavailable
   ▼
 L4 canonical event timeline: occurred_at, available_at, provenance (bank, source field, mapping version)
   │      as-of reads only                                                     (v3 data model, 02 §2 [E in generator])
   ▼
 L5 features and baselines: per available source; customer, long-memory and peer baselines
   ▼
 L6 risk assessment (deterministic, event-driven): risk per horizon | evidence strength | sufficiency | unknowns → log
   ▼
 L7 investigation: ONE agent, evidence tools over L4/L5, evidence gate UNCHANGED, INCONCLUSIVE allowed
   ▼
 L8 RM screen: horizon, four quantities, what changed, missing data, playbook action; a person decides
```

### 2.1 Layers

| Layer | What it does | Exists [E] | Proposed [P] | When a source is missing |
|---|---|---|---|---|
| L1 Ingestion | Accepts files and feeds; keeps the raw copy | Team workbook loader (`washeej/team/load.py`) | Connectors for CSV, Excel, DB and API; per-bank delivery schedule (needed for "late") | Nothing silently dropped; the rejection is logged |
| L2 Mapping | Bank fields → canonical fields | One fixed mapping for one bilingual workbook, with roles and code lists checked by position (`fieldmap.py`) | Mapping per bank, from a canonical field catalogue (section 2.2) | Unmapped fields stay out of L4; unmapped **critical** fields block that source |
| L3 Coverage | States whether absence means no activity or no data | `data_coverage` received/missing per customer-month (`validate.py`); `incomplete_data` explanation and rule R1 (`concern.py`) | Five states, from a per-source delivery schedule; late feeds and later corrections | Feeds the sufficiency score; R1 → INCONCLUSIVE |
| L4 Timeline | Event store | In the v3 generator only (`02` §2); the product reads a derived monthly table (`03` §4) | Product reads the event store; monthly is one derived view | A bank with monthly data only gets the monthly view and the horizons it supports |
| L5 Features and baselines | Customer, peer and calendar baselines | Weekly and monthly baselines, sector comparison | Long-memory reference; within-bank peers; reset after confirmed events | A feature family that is absent is marked absent, not zero |
| L6 Assessment | Risk, evidence, sufficiency, unknowns | Diagnosis, eight named explanations, breadth, six concern levels (`concern.py`) | Event-driven; horizon; assessment log with reasons | Risk is not shown where sufficiency is insufficient |
| L7 Investigation | Competing explanations, evidence gate | One agent, deterministic tools, gate, re-ask then downgrade; tools return `available=False` items | Tools declare the canonical sources they need; event-level tools | The tool reports the source as unavailable; it never infers absence of activity |
| L8 RM screen | Communication | Streamlit RM workspace, playbook, approve/edit/dismiss | Horizon and four quantities; "what changed" | Missing data listed by name |

### 2.2 Schema discovery and mapping [P]

- **Canonical catalogue:** the v3 tables (`02` §2: transactions, balances, payroll files, facilities, interactions, coverage
  and so on). Each canonical field has a type, a unit, allowed values and a **criticality**:
  - critical: amount, date, customer key, direction, own-account flag;
  - useful;
  - optional.
- **Deterministic proposal**, scored for confidence:
  - header and dictionary matching, including bilingual headers like the team workbook's "Arabic label (english_id)";
  - value profiling: types, ranges, code-list overlap, date formats including Hijri;
  - reconciliation checks such as the balance identity and payroll-file reconciliation used in the v3 data-quality checks (`04`, `03` §6).
- **A person confirms** every critical field and every field below a confidence threshold. Mappings are versioned, and every
  canonical row keeps its mapping version.
- **Roles before use.** Each mapped field gets a role, as in `fieldmap.py`. Labels, closure reasons and other answers are
  `truth` or `restricted` and never reach L5 to L7. This is the leakage control at the boundary.
- **LLM-suggested mapping is not proposed by default.** It would be a second LLM use in the product ("one agent", CLAUDE.md
  non-negotiable 3), and it would see bank metadata. It is offered as an option only, local model only, suggestions confirmed
  by a person (decision D-4).
- **Bank-specific calibration:** thresholds, peer cohorts and any probability are fitted per bank. **No probability moves
  between banks without recalibration.**

### 2.3 Coverage states [P]

| State | Meaning | Needs |
|---|---|---|
| received | Delivered, with activity | — |
| genuine zero | Delivered, no activity (for example a dormant account) | The feed must deliver explicit empty periods, or a heartbeat |
| late | Expected, not yet arrived, within tolerance | A per-source delivery schedule |
| missing | Past tolerance | Same |
| unavailable | This bank does not provide the source | Bank capability manifest |

Today the product distinguishes received from missing per customer-month only. Late feeds are not simulated, and
transactions are visible on the day they occur (`04` §4). [M]

---

## 3. Responsible risk output [P]

| Quantity | Definition | How | Exists [E] | Shown |
|---|---|---|---|---|
| **Risk probability** | P(defined outcome O within horizon h \| information available at t) | Separate deterministic model layer, flag-gated as under amendment D1; calibrated per bank and horizon | No. The supervised model was shelved after J1/J1b (`deliverables/radar_integration/`) | **Not shown** until calibrated on real outcomes (decision D-2) |
| **Evidence strength** | How much reliable evidence supports each explanation | Explanation scores, breadth across signal families, counter-evidence | Yes: eight explanations, statuses supported/possible/not supported/insufficient (`concern.py`) | As a category, never as a percentage |
| **Data sufficiency** | Whether the data are adequate and recent enough | Coverage states, recency, history length, sources present against the bank's manifest | Partly: R1, baseline minimum history, `missing_evidence` | As a category: sufficient / limited / insufficient |
| **Uncertainty** | What is unknown | Missing evidence, explanations still possible, interval of any probability | Partly: `missing_evidence`, "unknown" statements, INCONCLUSIVE | As a list |

**Rules:**
- **No single confidence percentage, and no certainty.** INCONCLUSIVE whenever sufficiency is insufficient (as R1 does today).
- **The LLM never states a probability.** The report prompt forbids probabilities and the gate blocks «احتمال»; both stay.
  Any probability comes from the deterministic layer and is shown beside the report. Under D1 the agent, diagnosis and gate
  must not read that model as evidence of cause.
- **Calibration before display:**
  - Brier score, a reliability curve and calibration-in-the-large per horizon, bank and segment, on a dated outcome
    definition the bank accepts (`01` §8 Q3);
  - **calibrating on synthetic data only tests the pipeline: it calibrates to the generator's assumptions.**
- **Product decline versus relationship decline.**
  - Scope is its own field (`dx.scope` [E]).
  - Measured weakness: single-product declines are called single-product in 7 of 14, wider declines are called wider in 36
    of 37 (`12` §6.4). [M]
  - A product-level decline raises relationship risk only with breadth across signal families. The current cap ("breadth 1
    is at most Monitor", `concern.py`) is kept.
- **Multiple horizons need labels beyond `decline_next_90d`**, which is the only label D1 approved. That is an extension of
  D1 (decision D-3).

---

## 4. Remaining synthetic-data limitations

"Fix" says whether the limitation can be removed synthetically or only with real data.

| # | Limitation | Status | Evidence | Fix |
|---|---|---|---|---|
| 1 | Customers behave too uniformly | Partly addressed: a correlated diversity model (`02` §3) | Calibration to Berka, UCI and SAMA was not run; money-in volatility is about 0.29 against 0.56 to 0.78 in public panels that are not corporate (`04` §4) [M] | Partly synthetic (public panels); real data for corporate levels |
| 2 | Unrealistic decline and recovery shapes | Partly: drawn ramp shapes, two-phase and late-logistic test variants, recovery and distress pathways (`03` §5) | Lead-time regimes are assumptions, not findings (`02` §4.3) | Real data only |
| 3 | Whole payers and whole payroll branches move, never partially | **Open** | `03` §15 | Synthetic for the mechanism; real data for the sizes |
| 4 | Late, revised or inconsistent feeds | **Open:** missing months exist (`T_feed`); late feeds are not simulated; transactions are visible on the day | `04` §4 | Synthetic |
| 5 | Artificial correlations and shortcuts | Partly: shortcut tests passed (`03` §6) | **Five artifacts found later:** renewals for healthy customers only; early repayment for decliners only; late payroll files jump from 3% to 33% at the first loss; month-end own-account rows for leakers only; whole moves (`03` §6). Passing the tests did not mean no shortcuts | Synthetic: test every event type in both roles (section 5.3) |
| 6 | Leakage between features and truth | Mostly addressed: two timestamps, as-of reads, replay test, hidden truth stored apart (`02` §1, §6) | Artifacts in row 5 act like leakage | Synthetic |
| 7 | Benign changes that look like decline | Partly: twelve healthy look-alike patterns | Healthy customers warned, development: renewal 50.4%, treasury 31.0%, restructuring 22.1% (`03` §14.3). Once the pattern exists the agent calls renewal, restructuring and treasury deterioration in 54/136, 57/117, 28/88 (`12` §6.7) [M]. Look-alike base rates are assumptions | Synthetic for coverage; real base rates (`01` §8 Q2) |
| 8 | Differences by sector, size and banking relationship | Partly: 9 sectors, 4 sizes, multi-banking share | Groups are small; differences not established (`03` §14.2). Multi-banking share is an assumption (`02` §3) | Real data |
| 9 | Event level against monthly | Partly: event-level generator; **the product engine reads monthly only** | `03` §4; the after-onset gain needs event data not in the product (`03` summary, §15) | Product change (P8 tool, D1 change) |
| 10 | Timing and availability of signals | **Open:** lead times are set by regime; recording lag exists for interactions only | `02` §4.3, `04` §4 | Real data only |
| 11 | Definition of the outcome | Partly: onset at 15% loss of the latent relationship share; outcome confirmed 14 to 120 days later (`02` §4.1) | The outcome a bank would accept is unknown (`01` §8 Q3) | Real data only |
| 12 | Tables designed but not built | Open: accounts, service tickets, company events and external credit exist only as interactions; POS is a daily total | `04` §4 | Synthetic |
| 13 | The same team writes and judges | Open | `03` §15 | An independent reviewer (section 5.7) |
| 14 | Testing whether a new source adds early information is circular on synthetic data | Open, inherent | Whoever writes the generator decides whether a source carries early signal | Real data only (section 5.6) |

**Measured on this generator [M]:**
- Adding six data categories added no information before onset: every source alone and every leave-one-out stays between
  0.49 and 0.54 AUC in central (`03` §11.1).
- Payers and payroll files carry part of the gain **after** onset (`03` §3, §11.3).
- This neither shows nor rules out early information in real data.

---

## 5. Synthetic-to-real readiness benchmark [P]

### 5.1 What it can and cannot show

| It can test | It cannot establish |
|---|---|
| Whether the system uses a signal when one is planted (positive control) | Real lead times |
| Whether it stays quiet on look-alikes, recoveries and absent signals (negative control) | The real value of any data source |
| Whether it degrades in a documented way when sources, history or feeds are missing | Real probabilities or base rates |
| Mapping onto schemas it has not seen | Realism, without an outside reviewer |
| That no future information leaks | — |
| Whether it abstains when it should | — |

### 5.2 Design

**Fictional banks.** One canonical generator, rendered through bank-specific schemas and quirks:

| Bank | Data | Schema quirks |
|---|---|---|
| A | Event level, daily balances, counterparties, payroll files, interactions | English headers |
| B | Monthly aggregates only, 24 months of history | Arabic-only headers, own code lists, Hijri dates in some fields |
| C | Event level, no counterparty-bank field, late and revised feeds | One customer key per product, so keys must be joined |
| D | No payroll files or interactions, short history for many customers | Excel exports with merged headers |
| E (sealed) | Unseen schema | Held out entirely to test mapping |

**Customers:**
- sectors × sizes × multi-banking share × tenure, as in `02` §3;
- the generator should cover rows 1 and 8 of section 4 explicitly, and **calibrate where a public panel allows**.

**Timelines (each drawn, none fixed):**
- gradual, sudden, delayed (driver long before onset), temporary (recovery), two-phase;
- **partial** payer moves (a share of payers, a share of one payer's volume) and **partial** payroll moves (a share of the
  beneficiaries within a branch).

**Early warning impossible by construction:**
- for example abrupt exits, and footprints below ordinary variation;
- these stay in every denominator;
- they are also reported as their own stratum, so a system is neither punished nor rewarded for them invisibly.

**Benign look-alikes:**
- renewals, refinancing within the bank, restructuring, treasury moves, contract ends, seasonality, channel shifts, service
  incidents across the bank;
- each with a stated base rate.

**Feeds:**
- missing, late (arrives after tolerance), revised (restated later), duplicated, partial days, a bank-wide outage.

**Frequencies:** event level, daily, monthly, by bank.

### 5.3 Ground truth and leakage

- **Hidden truth, stored apart (as today):**
  - pathway(s);
  - `driver_at`;
  - `footprint_at` per source, or none;
  - **`first_observable_at` per source**: the first date a footprint's simulated size exceeds a fixed multiple of that
    customer's simulated noise in the source. It comes from generator quantities only, never from a detector, like
    `onset_at` (`02` §4.1). It defines the stratum where early warning is possible, and it is never used to select or tune
    a candidate;
  - `onset_at`, `outcome_at`, `outcome_confirmed_at`, `recovery_at`.
- **Existing tests kept:**
  - replay test;
  - static attributes AUC ≤ 0.60;
  - text-only classifier;
  - the separation test (detection imports nothing from the generator).
- **New artifact test [P]:** every event type and every value of every coded field must occur among both healthy customers and
  decliners at stated rates; any event type found in one role only fails the build. It is aimed at the five artifacts in
  `03` §6.
- **Assumption register:** every generation parameter is listed with its source, or marked as an assumption, before the
  generator is frozen.

### 5.4 Splits and sealing

- Development, validation and sealed test from **new seed blocks** (73011 to 73014 are used up, `10` §12), on calendars that do
  not overlap.
- Bank E held out entirely (unseen schema), plus test-only pathway variants, as in v3.
- **Pre-registration before any test data exist:** candidates, metrics, thresholds and reading rules.
- **One score.** Validation versions counted, as in `10` §10.
- **No recall or precision target set in advance**, and no difficult scenario removed after seeing results.

### 5.5 Metrics (reported by bank, regime, segment and stratum)

- **Detection per horizon** (7, 30, 60, 90 days before onset), with the chance level beside each.
- **Baselines beside every metric, on the same customers:** lag-52 and Gregorian-only, including where they win (CLAUDE.md
  non-negotiable 7; as in `03` §10.3 and `10` §10.4).
- **Labels for recoveries:** customers who recover after a temporary decline, and healthy customers with a one-off dip that
  recovers (such as `T_shock`), are pre-registered as **negatives** for relationship deterioration at every horizon.
  Warnings on them count as false positives, as today (4 of 30 recovery customers warned, `03` §14.3).
- **Timing:**
  - first-warning time relative to onset **and** to `first_observable_at`;
  - share of business already lost at the first warning (as `03` §16).
- **Burden:** healthy customers warned per customer-year; alerts per RM per month; level changes per customer (continuous
  mode).
- **Abstention:** INCONCLUSIVE rate when sufficiency is low against when it is high; decisive answers given on insufficient
  data (should be about 0).
- **Calibration** (only if a probability layer exists): Brier score and a reliability curve per horizon.
- **Degradation curves:** each metric as sources are removed, history shortened, feeds delayed.
- **Mapping on bank E:**
  - share of fields mapped automatically and correctly;
  - share sent to a person;
  - **silent wrong mappings of critical fields (must be 0)**.
- **Scope:** product-level against relationship-level accuracy.
- **Agent:**
  - right explanation, including for look-alikes once the pattern exists;
  - gate pass;
  - INCONCLUSIVE used appropriately.

### 5.6 Testing whether a data source adds earlier information [P]

For each source:
1. **Positive control:** plant a footprint at a known lead in a stratum. The system must register it, as the 20 planted
   warnings did (`03` §12). This tests the **pipeline**, not the world.
2. **Negative control:** the source is present, with no footprint. Healthy warnings must not rise.
3. **Ablation with timing:**
   - remove the source;
   - report the change in first-warning date and in healthy warnings, not only recall;
   - report it as "conditional on generator assumption X".
4. **Real value:** only from pilot data (`01` §8 Q1, Q2). Until then, a source is added because a bank has it and it helps
   explain cases, **not** because synthetic data say it warns earlier.

### 5.7 Independent banking-domain review

**Not done, and it cannot be done by this team or by an AI model; it needs a person outside the team** (decision D-6).

**Protocol [P]:**
- 40 blinded customer timelines (decliners, healthy, look-alikes, recoveries, feed gaps), the scenario catalogue and the
  assumption register.
- The reviewer rates realism item by item, tries to tell decline from benign, and flags impossible or missing patterns.
- The findings are recorded **before the generator is frozen**, and the changes made in response are listed.

---

## 6. Revised plan for Program Phases 6, 7 and 8 [P]

Nothing here starts without approval. The hackathon demo and `main` stay as they are.

### P6 Data Intelligence

| Step | Content | Output | Exit criterion |
|---|---|---|---|
| 6.0 | Decisions D-1 to D-8 | Decision record | Signed off |
| 6.1 | Canonical catalogue, field criticality, roles, bank capability manifest, coverage states | Specification and tests | The existing team workbook maps through it to **identical** product outputs |
| 6.2 | Mapping layer, deterministic, with a confirmation queue; banks A to D as schema fixtures | Code on a new branch, tests | Bank fixtures map with 0 silent wrong critical fields; the default product path is unchanged |
| 6.3 | Benchmark generator (v4) design: sections 5.2 and 5.3, assumption register, artifact test | Design document | Approved |
| 6.4 | ~~Independent domain review~~ **Not available (D-6).** Instead: the assumption register is published with v4, and every result carries the label "synthetic; realism not reviewed by a banking expert" | Assumption register | Every generation parameter listed with its source or marked as an assumption |
| 6.5 | Freeze v4; generate development and validation only | Datasets, data-quality report | All tests pass, including the artifact test |
| 6.6 | ~~Pilot data request~~ **Not available (D-7).** The `01` §8 questions stay listed as open | — | — |

### P7 Detection Intelligence

Depends on 6.5; works best with 6.6.

- Pre-register candidates, simplest first:
  - current engine (reference);
  - per-horizon logistic;
  - discrete-time hazard;
  - one more complex model only if the simpler ones leave measurable room.
- Customer-level, out-of-time splits; every horizon anchored on onset with its chance level; degradation curves; one sealed
  test.
- A probability layer only under D-2 and D-3, and calibrated (section 3).
- Lag-52 and Gregorian-only baselines are reported on the same customers.
- **Acceptance test (written first):**
  - the harness reproduces the current engine's saved development numbers exactly;
  - the replay test passes for every candidate's features;
  - every pre-registered metric, chance level and baseline is produced.

  The result is read only by the pre-registered rules.

### P8 Agent Intelligence

- **8a, can run in parallel with P6:** work on the agent's measured weak spots, on existing v3.1 data:
  - distress recognition;
  - renewal, restructuring and treasury read as deterioration;
  - scope errors.
- **8b, after 6.1:** availability-aware tool selection; tools that declare the sources they need.
- **8c, after P7:** an event-level evidence tool (a prerequisite for any after-onset candidate, `03` §17, with a D1 change);
  explaining the assessment's four quantities.
- **Open:**
  - The local model's blocked drafts (gate pass 42/49, `12` §6.5).
  - Two fixes were tried and not adopted (`12` §6.8, §6.9).
  - The gate stays unchanged.
- **Evaluation:** design-defined expected answers as today, plus RM-judged cases if a reviewer is available.
- **Acceptance tests (written first):**
  - **8a:** pre-registered expected answers on held-out v3.1 cases, with the template path byte-identical when the change is
    switched off.
  - **8b:** with a source removed, the tool returns an "unavailable" item, and no statement treats it as zero activity.
  - **8c:** the event tool's values pass the unchanged gate. No number the tool supplies can make a false direction pass, as
    in `tests/test_transfer_percent.py`.
  - **All three:** gate code unchanged.

### Sequence

```
6.0 ─► 6.1 ─► 6.2 ─────────────────────────────► 8b
         └──► 6.3 ─► 6.4 ─► 6.5 ─► P7 (pre-register → develop → validate → sealed test) ─► 8c
6.6 (pilot request) ── any time; real data would re-baseline 6.3, P7 and section 3
8a ── in parallel from the start
```

---

## 7. Risks

| Risk | Mitigation |
|---|---|
| The time-aware framing hides that early warning was not found | Onset anchoring and chance levels; after-onset results labelled as such (section 1.3) |
| Overfitting to our own v4 generator | Assumption register, outside review, held-out bank and variants, one sealed score, real data as soon as possible |
| More sources and models without evidence | Section 5.6; simplest model first |
| An uncalibrated probability on screen | Not shown until calibrated on real outcomes (D-2) |
| Silent mapping errors | Critical fields confirmed by a person; reconciliation checks; mapping version on every row |
| An adaptive baseline absorbs a slow decline | Long-memory reference; gradual pathways tested |
| Alert churn in continuous mode | Hysteresis; burden metrics |
| Real data arrive and privacy rules apply | Pseudonymous IDs and aggregates only to the local model; no external services (CLAUDE.md) |

---

## 8. Decisions for the user

| # | Decision | Recommendation |
|---|---|---|
| D-1 | Adopt the direction in sections 1 to 3 as the target for P6 to P8 | Yes |
| D-2 | Show a risk probability on the RM screen? | Not until calibrated on real outcomes; evidence strength and sufficiency as categories meanwhile |
| D-3 | Extend amendment D1 to outcome labels per horizon (beyond `decline_next_90d`) | Only together with D-2 and a pre-registered P7 |
| D-4 | Schema mapping: deterministic with confirmation by a person, or also local-LLM suggestions | Deterministic first |
| D-5 | New sealed seed blocks and a fresh pre-registration for the benchmark | Yes |
| D-6 | Nominate an independent banking-domain reviewer | Needed before freezing v4 |
| D-7 | Request pilot data and dated outcomes (`01` §8) | Yes; critical path |
| D-8 | Name these "Program Phases 6 to 8" | Yes, to avoid the old roadmap's Phase 6 and 7 |

---

## 9. Decision record (27 Nov 2026, the user)

| # | Decision | Outcome |
|---|---|---|
| D-1 | Direction (sections 1 to 3) | **Approved** |
| D-2 | No probability on the RM screen until calibrated on real outcomes | **Approved** |
| D-3 | Amendment D1 extended to outcome labels per horizon, for a pre-registered P7 candidate only | **Approved**, recorded in CLAUDE.md non-negotiable 6 |
| D-4 | Deterministic schema mapping, confirmed by a person | **Approved** |
| D-5 | New sealed seed blocks and a fresh pre-registration | **Approved** |
| D-6 | Independent banking-domain reviewer | **Not available**: hackathon setting |
| D-7 | Pilot data and dated real outcomes | **Not available**: hackathon setting |
| D-8 | Name "Program Phases 6 to 8" | **Approved** |

**What D-6 and D-7 mean for the program:**
- **Every result stays a property of the generator.** No lead time, base rate or data-source value can be claimed for real
  customers, and the realism of the scenarios is unreviewed.
- **No probability will be shown in this program.** D-2 needs real outcomes, so a P7 model may be evaluated on synthetic
  outcomes (including calibration, as a pipeline test) but is not shown on the RM screen.
- **Step 6.4** becomes a published assumption register. **Step 6.6** is dropped; the `01` §8 questions stay open, for a
  pilot after the hackathon.
- **Section 5.7** (domain review) is not done. Section 5.1's "cannot establish" column applies in full.
- What the benchmark can still show is unchanged:
  - controls;
  - look-alikes and recoveries;
  - degradation when sources are missing;
  - unseen schemas;
  - leakage;
  - abstention.
