# WASHEEJ next phases: status and plan (branch `washeej-next-phases`)

**All data are SYNTHETIC.** No figure here measures a bank, STC Bank or a real customer. 27 Nov 2026.

This branch gives the team a reviewable version of the next development direction.

**It does not change the working product:**
- The detection engine, diagnosis, evidence gate, agent, UI and demo are as on `main`.
- Relative to `main`, the only file added under `washeej/` is a simulator, `washeej/sim/team_generator_v3.py`. The product never
  imports it.
- New work lives in separate packages: `canon/` (data mapping prototype) and `simgen/` (generator v4). The product imports
  neither.
- Datasets and result files are **not** in Git (`data/processed/`). They are rebuilt with the commands in each document.

**Labels:**
- **Done:** built and tested.
- **In progress:** started, not finished.
- **Proposed:** a plan, nothing built.

## 1. Reading order

1. `03_Improvement_Results.md`: what Phases 1 to 5 found. Early warning was not achieved on synthetic data; detection
   after deterioration began did improve; data artifacts were found.
2. `13_Architecture_Review.md`: the target architecture, the readiness benchmark, the Program Phase 6 to 8 plan, and the
   decisions taken (§9).
3. `14_P6_Data_Audit.md`: the issue register.
4. `15_Generator_v4_Design.md`: the approved generator v4 design and its assumption register.
5. This document: status, and the plans for Phases 7 to 9.

## 2. Completed

| Item | Where | Evidence |
|---|---|---|
| Phases 1 to 5: data audit, generator v3.1, experiments, after-onset study, agent evaluation, report | `01`-`12`, `03`; `eval/` | Tests in `tests/`; once-only scores recorded in `10` |
| Two fixes for the local model's blocked drafts: tried, **not adopted** (the gate stays unchanged) | `12` §6.8-6.9 | `tests/test_transfer_percent.py` guards against reintroducing the first fix |
| Architecture review and decisions D-1 to D-8 | `13` §9; CLAUDE.md non-negotiable 6 (extension D-3) | Review |
| P6 data audit and artifact scan | `14`; `eval/p6_artifact_scan.py` | The scan re-finds all five known artifacts (`tests/test_p6_artifact_scan.py`) |
| P6 canonical model and cross-bank mapping prototype | `canon/` | `tests/test_p6_canon.py`; limits in `15` §7 |
| P6 generator v4 design (approved V-1 to V-4), code and freeze | `15`, `17`; `simgen/` | `tests/test_generator_v4.py`, `tests/test_generator_v4_freeze.py` |

## 3. Program Phase 6: status (updated later on 27 Nov 2026)

| Item | State |
|---|---|
| v4 development data: 36 datasets | **Done**, accepted (`17` §3) |
| Acceptance checks (`python -m eval.p6_dq_v4 run`) | **Done**. All passed except one flag, P02 whole-payer moves in bank D, recorded as a residual by your decision (`17` §4) |
| Freeze (`17_Generator_v4_Freeze.md`, `tests/test_generator_v4_freeze.py`) | **Done** |
| Validation data (seeds 82001-82003) | **Generating** locally; not in Git |
| Signal availability and discrimination report | **Done:** `18_P6_Signal_Report.md` |
| Banking-domain review pack | **Prepared:** `p6_review_pack/`. **Not used:** no reviewer (D-6) |
| Phase 7 handover | **Done:** `19_Phase7_Handover.md` |

## 4. Proposed: Program Phase 7, detection

**Gate:** starts only after the Phase 6 data, checks and limits have been reviewed.

- **Problem:** risk of a defined outcome within 7, 30, 60 and 90 days, re-assessed as data arrive.
  - 7 days only where the bank delivers event or daily data (`canon.catalogue.horizons_supported`).
  - Pre-onset and post-onset results are always reported **separately**. The strict 60-day metric is kept for history.
- **Candidates, simplest first, pre-registered:**
  - the current engine (reference);
  - a logistic model per horizon;
  - a discrete-time hazard model;
  - HistGradientBoosting.
  - **CatBoost** only if you approve a new dependency.
  - A standard classifier is not treated as a survival model.
- **Controls:**
  - the same customers, observation cut-offs, horizons, ground-truth definitions and data availability for every candidate;
  - customer-level and out-of-time splits;
  - lag-52 and Gregorian-only baselines beside every result;
  - one score on new sealed seeds (83001-83004, plus the unseen bank E).
- **Metrics:**
  - precision, recall, false-positive rate, PR-AUC;
  - Brier score and reliability per horizon;
  - lead-time distribution;
  - results by sector, size, pathway and bank;
  - behaviour with missing or late data, recoveries and benign changes.
- **False positives:**
  - A candidate may not exceed the original's stress-set false-positive rate by more than 0.5 points without your approval.
  - The 2% target stays visible as its own objective.
  - Results are reported with and without distress. The old names "S09" and "S14" correspond to P13 and R14 in v3.1 and v4
    data; this mapping is pre-registered.
- **Outputs:** a probability is **not shown** on the RM screen (D-2: no real outcomes). Evidence strength and data
  sufficiency are shown as categories.
- **Recommendation rule:** keep the current engine unless a candidate is better under the protocol. Integration is a
  separate proposal.

## 5. Proposed: Program Phase 8, investigation agent

- **Test set:** genuine deterioration, distress, seasonality, renewals, refinancing, restructuring, treasury moves,
  recovery, missing data, contradictory evidence, Arabic notes.
- **Measures:**
  - tool choice;
  - grounded conclusions;
  - right explanation;
  - benign cases recognised;
  - false deterioration;
  - abstention;
  - Arabic.
- **Compared against:** today's agent and the deterministic template.
- **Unchanged:** the evidence gate, one agent, a person decides, no customer contact.
- **Open from earlier work:**
  - the local model's blocked drafts (`12` §6.5-6.9);
  - weak spots: distress, and renewal, restructuring and treasury read as deterioration (`12` §6.7).
- **Needs your decision:** the brief asks to test a stronger **API model**.
  - This conflicts with the local-model-only decision of 17 Nov 2026 (CLAUDE.md build defaults).
  - A provider interface already exists (`washeej/llm/backends`).
- **Not available (D-6):** native-speaker and banking review of Arabic. Arabic readiness will not be claimed.

## 6. Proposed: Program Phase 9, integration and demonstration

- **Cross-bank demonstration:** the v4 fictional banks, delivered in different formats, go through `canon/`.
  - It shows mapping, ambiguous fields sent to a person, coverage states (late and missing are never zero), and
    customer timelines.
- **Customer mix:** gradual, late-signal and sudden declines; recovery; seasonality; benign refinancing, restructuring
  and treasury moves; partial payer and payroll moves; insufficient evidence.
  - Not every case is detectable early, and at least one case concludes that deterioration is not established.
- **Continuous assessment view:** what changed and why. Evidence strength and data sufficiency are shown; no probability
  is shown (D-2).
- **RM workflow:** overview, priorities, timeline, evidence and competing explanations, data quality, report, an action
  reviewed by a person, decision log.
- **End-to-end tests:**
  - bank schemas;
  - feeds;
  - frequencies;
  - pathways;
  - agent failure and abstention;
  - gate enforcement;
  - model-provider fallback;
  - offline operation;
  - Arabic and English.
- **Validation package**, four separate columns:
  - implemented;
  - tested on synthetic data;
  - reviewed by independent experts (**none so far**);
  - needs real data.

  It also includes a proposed retrospective evaluation and a shadow-mode pilot design.
- **Integration into the product** (`washeej/`, the demo, `main`) only with your explicit approval.

## 7. Outstanding issues

- **Real data and expert review are unavailable** (D-6, D-7). Lead times, base rates, probabilities and realism stay
  properties of the generator.
- **The local model's blocked drafts are open.** The gate was never weakened.
- **The mapping prototype** confirms every critical field by rule. Its fixtures use header names already in the
  catalogue, and value-based checks are not built.
- **Generator v4 is frozen with one recorded residual:** decliners still lose whole payers more often than healthy customers (`17` §4).
- **Results are not in Git.** Regenerating them needs the commands given in each document, and disk space (about 7 GB for
  v4 development and validation).
