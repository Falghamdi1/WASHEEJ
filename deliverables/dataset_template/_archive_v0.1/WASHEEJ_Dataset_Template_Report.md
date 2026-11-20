# WASHEEJ | وشيج: corporate early-detection dataset template

**Status:** PROPOSAL v0.1, 20 Nov 2026, for team review. The schema is **not locked**, and Stage 2 (generating data, changing detection) is **not approved**.

**What this is:** an empty dataset template. It holds no customer or transaction records. Every number quoted from WASHEEJ itself is measured on **SYNTHETIC** data.

**Files in this folder:**

| File | What it is |
|---|---|
| `WASHEEJ_Dataset_Template.xlsx` | Deliverable 3: the empty workbook. It has 24 table sheets, 14 design sheets, drop-down validation and a header comment on every field |
| `WASHEEJ_Dataset_ER_Diagram.png` | The ER diagram, also embedded in the workbook |
| `WASHEEJ_Dataset_Template_Report.md` | This report: Deliverables 1, 2, 4, 5 and 6 |
| `build/` | The scripts that regenerate the workbook and the diagram from one spec (`template_spec.py`, `template_content.py`) |

**Labels used in this report:**

| Label | Meaning |
|---|---|
| **[VERIFIED]** | Read at an official STC Bank or AgentX source |
| **[PEER BANK]** | Another Saudi bank's service. Context only, not assumed for STC Bank |
| **[RESEARCH]** | From dataset or research documentation |
| **[ASSUMPTION]** | Needs confirmation |
| **[PROPOSAL]** | Our design choice |

---

## 0. Clarification gate

**Research was sufficient to proceed. No question would change the architecture.**

Five decisions were taken by default. Each can be reversed cheaply.

| # | Decision | Why |
|---|---|---|
| 1 | **Consolidate, don't extend.** This template is a slimmer version of the Stage 1 v2 design (`docs/data_foundation_v2/03`), with about 45 records reduced to 24 tables. The mapping is in §2.5 | The brief asks for the smallest credible structure |
| 2 | **POS at terminal × day**, not individual card transactions | It keeps terminal silence, channel mix and refunds visible at a fraction of the size |
| 3 | **Payroll at run level** (headcount and totals), with no employee rows | Privacy, and the signal does not need them |
| 4 | **No separate alerts table.** Alerts are `assessments` rows with an `alert_state` | One less table, and the alert life-cycle stays attached to its evidence |
| 5 | **English snake_case names**, with the Arabic wordmark only on the cover | The workbook is built to be loaded by code |

Four questions remain for STC Bank. They change **parameters**, not tables. Each is a field marked [ASSUMPTION] on the Sources_Assumptions sheet.

1. Can the bank tell when an external beneficiary account belongs to the customer itself? (ASM-04)
2. Is the payroll headcount, or the Mudad / WPS status, visible to the bank? (ASM-05, ASM-12)
3. Are terminal and branch IDs available in acquiring data? (ASM-06)
4. Did "internal transfers" mean own-account moves, transfers to other STC Bank customers, or both? The terms cover both, so the template supports both.

---

## Deliverable 1: Challenge and banking research

### 1.1 What the challenge actually asks [VERIFIED, SRC-01]

The live page was re-read on 20 Nov 2026. It matches the 16 Nov screenshot. The full text is quoted on the Sources_Assumptions sheet.

| Element | Official text (condensed) |
|---|---|
| Problem | A corporate customer "can remain on the bank's books while progressively moving its day-to-day financial activity elsewhere" |
| What can signal it | Shifts in payment flows, collections, operating balances and product usage. They "can be difficult to distinguish from normal business seasonality" |
| Required abilities | **Identify activity shifts** · **Distinguish normal fluctuations** from decline · **Understand the changes** (what is changing and why) · **Enable timely actions** to retain and grow the relationship |
| Criteria | Business impact (retention) · Feasibility and scalability · Innovation and creativity · AI effectiveness (accuracy in detecting relationship decline) |
| Data | None provided. Every team builds its own |

**Business problem behind it (our reading):** the costly loss is quiet. The customer keeps its accounts open but routes collections, payroll and payments elsewhere. Revenue and cross-sell opportunities are gone before anything closes.

**What an effective early-detection system must therefore do [PROPOSAL]:**

- **What to detect:**
  - a *loss of share of the customer's activity*, not just a drop in volume;
  - kept apart from seasonality, channel shifts, business contraction, bank-side problems and missing data.
- **How early:**
  - in the **early-warning stage**, when leading signals move but totals are still inside their normal band;
  - measured as lead time before a confirmed outcome (30, 60 and 90 days), not as delay after the change starts.
  - Today's v1 flags only 1% / 31% / 59% of declining customers within 30 / 60 / 90 days of onset. That is on the SYNTHETIC holdout (SRC-24), and is the gap this template is designed to close.
- **What actions:** a reasoned, evidence-backed suggestion from a fixed playbook. The relationship manager (RM) decides, and outcomes are tracked.

### 1.2 Corporate banking services: what deserves a place

The full assessment (17 categories) is on the **Banking_Categories** sheet. It covers, for each service: what it is, why it matters, which changes may signal deterioration, other explanations, the v1 decision, and the STC Bank evidence. Summary:

| Decision | Services | STC Bank evidence |
|---|---|---|
| **Essential** | Local incoming transfers (collections) · local outgoing (supplier and beneficiary) payments · payroll (Mudad / WPS) · internal transfers (two-leg) · POS · e-commerce gateway · balances · SADAD · settlement timing | All [VERIFIED] on STC Bank pages or the Corporate Channels terms (SRC-02 to SRC-07), except balances, which are industry standard |
| **Optional** | SWIFT · MOI · QR · virtual accounts · bulk payouts · B2B API channel · financing (POS / working capital) · cash | [VERIFIED] in the terms or on public pages (SRC-05, SRC-07, SRC-08) |
| **Future** | Direct debits · trade finance (LG / LC) · complaint tickets · separate channel-login log · capex financing in the data | Not found publicly for STC Bank. Absence does not mean the service is not offered |

**Peer-bank context [PEER BANK, SRC-12/13]:**
- Al Rajhi and SAB both offer automatic WPS file upload to Mudad, bulk and government payments, collection management, and liquidity sweeping across accounts.
- These confirm that the categories are standard Saudi corporate-banking flows.
- They are **not** assumed to exist at STC Bank.

**Regulatory infrastructure [VERIFIED]:**
- SARIE RTGS has run since 1997. The instant system "Sarie" (24/7, low value) launched in Feb 2021 (SRC-09). The `rail` enum therefore separates SARIE_IPS from SARIE_RTGS.
- Wage protection files are uploaded through Mudad (SRC-11).

### 1.3 Similar datasets: what we can and cannot use

| Source | Banking relevance | Corporate | Structure / time | Products and relationships | Early-warning suitability | Saudi relevance | Licence | Use |
|---|---|---|---|---|---|---|---|---|
| **LabX** (SRC-14) | High (full-stack synthetic bank) | Described (SME 20k, corporate 1k) but **not downloadable** | Transactions, 24 months | Customers, accounts, transactions, groups linked | Low: no decline labels | Low (Estonia, EUR) | Not stated | **Reference only.** Borrow: group keys, payroll-run pairing, original plus converted amounts, anomaly catalogue |
| **Berka** (SRC-15) | High (real bank) | Mostly retail | Transactions, 1993–98 | Accounts, loans, orders linked | Base rates only | None | Not stated | **Statistics only** (already used: 8.1% base rate of large inflow drops) |
| **UCI Online Retail II** (SRC-16) | Low (purchases, not payments) | B2B buyers | Invoices, 2 years | Buyer-to-invoice | Payer recurrence and churn | None | CC BY 4.0 | **Calibrate the payer cycle** (indicator I03). Never presented as payments |
| **MBD-mini** (SRC-17) | High (real, anonymised corporate events) | Yes | Event sequences, 12 months | Client-level; event codes unnamed | Regularity and timing only; targets are product purchases, **not churn** | None | CC BY 4.0 | **Optional calibration** of noise and regularity (3.4 GB; needs team approval) |
| **IBM AMLworld** (SRC-18) | Medium (synthetic payments, AML) | Not verified here | Account-to-account transactions | Accounts linked by transfers | No (AML labels) | None | Not verified | **Method reference:** hidden labels kept apart from features |
| **PaySim** (SRC-19) | Low to medium (mobile money) | No | 5 transaction types, 30 days | Weak | No | None | Not verified | **Method reference:** calibrating a simulator from aggregates |
| **J.P. Morgan synthetic** (SRC-20) | Medium | Mostly retail journeys | Event logs | — | No | None | On request | **Method reference** only |
| **SAMA weekly POS** via KAPSARC (SRC-10) | Real Saudi aggregates | National and sector totals | Weekly, 270 weeks | None (aggregate) | **Seasonality and sector context** | **High** | **Unverified**: do not redistribute | `sector_benchmarks` only. **Never** treated as customer records |
| **ONS industry-to-industry payments** (SRC-22) | Real UK aggregates | Businesses | Sector × sector flows | Sector mix | Payer / payee sector shape | None | Not checked | Optional, low priority |

**Conclusion:**
- No public dataset contains corporate relationship-decline labels.
- Real data is used only to **calibrate shapes** (seasonality, payer cycles, regularity). The relationship stories come from our own staged scenarios, kept in hidden tables.
- No European or international data is ever presented as Saudi or STC Bank data.

### 1.4 The early-detection problem, defined [PROPOSAL]

The system classifies the **reason** for a change, not just its size. Six situations look alike in totals:

| Situation | What distinguishes it in the data |
|---|---|
| Seasonality | Same Hijri window last year; sector peers move too (`calendar`, `sector_benchmarks`, I19) |
| Channel shift within the bank | POS down, e-commerce or QR up **at this bank**; total collections stable (I06) |
| Temporary disruption | Limited to one branch or terminal set; a context event; recovery |
| Business contraction | Sales, supplier payments and payroll fall **together**; retention unchanged (I11, I09 vs I12) |
| Product decline | One product dormant; other families normal (scope `single_product`) |
| Relationship deterioration | Leading signals across **independent families**: payers missing their cycle, payroll headcount moving, verified outflows to own accounts elsewhere, buffers shrinking. Totals may still look normal |
| Missing data | `source_coverage` not complete ⇒ indicator **null, not zero** ⇒ no alert |

**Indicator roles:** 22 indicators. Full detail is on the **Indicator_Specs** sheet: what is measured, the baseline, context needed, false-positive causes, guards, and missing-data rules.

| Role | Indicators |
|---|---|
| **Leading** (hypothesis) | I03 payer return rate · I05 active terminal ratio · I07 settlement delays · I08 refund rate · I09 payroll headcount · I10 payroll timing · I12 verified external outflow ratio · I13 operating balance · I16 bill regularity · I17 rejected payments |
| **Lagging** | I01 total collections · I02 transfer collections · I04 POS sales · I11 supplier payments · I15 international activity · I18 active products |
| **Contextual / counter-evidence** | I06 channel compensation · I14 internal transfers · I19 sector peer deviation · I20 data coverage · I22 facility utilisation |
| **Composite** | I21 breadth: independent families weakening together |

**Movement to another bank is never assumed:**
- Only `counterparties` rows with a verified `ownership_basis` (known from `ownership_verified_at`) count as the customer's own account elsewhere.
- Unverified external outflows are reported separately.

---

## Deliverable 2: Recommended dataset architecture

### 2.1 Design principles

1. **Natural grain per activity.** No universal transaction table for everything. The grains are:
   - a transfer posting leg;
   - a payroll file;
   - a terminal-day;
   - a settlement batch;
   - an account-day.
2. **Aggregates are derived.** Daily, weekly, monthly and yearly views come from `calendar` joins and are never stored as separate sources. `indicator_values` stores computed results with their grain.
3. **As-of replay.**
   - Every event carries `available_at`, and context carries `known_at`.
   - A decision at time T reads only rows visible by T. This prevents look-ahead.
4. **Missing ≠ zero.** `source_coverage` sets each indicator's `applicability_state`. Products the customer never had are `not_enabled` and are never penalised.
5. **Ground truth is physically separate.** It sits in two hidden tables that only evaluation code may read.
6. **Synthetic is labelled.** Every row carries `customers.data_origin = SYNTHETIC`. There are no real names, IBANs, CR numbers or employee data.

### 2.2 Tables (24): 21 essential, 3 optional

| Layer | Tables | Purpose |
|---|---|---|
| **1 Reference** | `customers`, `accounts`, `products` (pre-filled), `product_enrollments`, `counterparties`, `terminals` | Who the customer is, what they hold, who they pay and are paid by, where they accept cards |
| **2 Activity** | `transactions`, `payroll_runs`, `merchant_activity_daily`, `settlements`, `daily_balances`, `facilities` (optional) | What actually happened, each at its own grain |
| **3 Context and quality** | `calendar`, `source_coverage`, `context_events`, `sector_benchmarks` (optional, REAL aggregates) | What explains a change; whether the data arrived |
| **4 System outputs** | `indicators` (pre-filled), `indicator_values`, `assessments`, `evidence_items`, `recommendations`, `outcomes` | DETECT → INVESTIGATE → EXPLAIN → RECOMMEND → MEASURE |
| **5 Hidden evaluation** | `gt_scenarios`, `gt_scenario_events` (optional) | Simulated truth for evaluation only |

There are 274 fields. Each one has a type, required status, definition, format, example, validation rule and origin, plus the components and UI screens that use it (**Data_Dictionary** sheet).

### 2.3 ER diagram

![ER diagram](WASHEEJ_Dataset_ER_Diagram.png)

The full foreign-key list is on the **ER_Diagram** sheet. Every table with `customer_id` also references `customers`.

### 2.4 Minimum viable subset

If time is short, these **12 tables** still support every challenge ability and the six UI screens:
- **Reference and activity:** `customers`, `accounts`, `product_enrollments`, `counterparties`, `transactions`, `payroll_runs`, `merchant_activity_daily`, `daily_balances`;
- **Context and quality:** `calendar`, `source_coverage`;
- **Outputs:** `assessments`, `evidence_items`.

The settlement-delay scenario (S08) and terminal silence (S04, I05) need `settlements` and `terminals` as well.

### 2.5 Relation to the Stage 1 v2 design

| Stage 1 v2 records (03) | In this template |
|---|---|
| company_history, branches, portfolio_assignments | `customers` (current state + `record_known_at`); branch = `branch_label` on terminals and payroll runs; RM and branch changes go to `context_events` |
| ledger_events | `transactions` |
| batch_headers + batch_items | `payroll_runs` (run level). Bulk payouts appear as `transactions` with type `bulk_payout_debit` |
| merchant_events, terminals, settlements | `merchant_activity_daily`, `terminals`, `settlements` |
| counterparty_ownership, virtual_account_links | `counterparties` (ownership fields); virtual accounts = `accounts.account_use = virtual_parent` |
| service_incidents, company_events, service_cases, crm_interactions | `context_events` (cases and CRM deferred to future) |
| feature / baseline snapshots, risk_assessments, alerts | `indicator_values`, `assessments` |
| recommendations, cases, tasks, followups | `recommendations`, `outcomes` |
| channel_events, fee_events, exposure_estimates, governance tables | Deferred. `transactions.channel` covers channel shift; `assessments.flow_at_risk_sar` covers exposure |

---

## Deliverable 3: The workbook

How to use it is on the **README** sheet. In brief:

- Each **table sheet** has its column names in row 1. Data loads from row 2.
- Header colour shows status: navy = required, mid blue = conditional, grey = optional.
- Every header has a comment with its definition, type, format, an example (format only) and its rule.
- Enum columns have **drop-downs** fed by **Lookups**, through named ranges `lk_<name>`.
- **Design sheets:**
  - Tables_Overview, ER_Diagram, Data_Dictionary, Lookups, Validation_Rules (22 rules);
  - Classification, Indicator_Specs, Scenario_Catalogue, Scenario_Indicator_Map;
  - UI_Field_Mapping (44 elements), Banking_Categories, Evaluation_Plan, Sources_Assumptions.
- **Regenerate** with `python build/build_er.py`, then `python build/build_workbook.py`.

---

## Deliverable 4: Scenario catalogue (18, proposed, not approved)

The full catalogue has all 14 requested columns (profile, initial state, changes, data, expected detection, alternative explanation, classification, confidence, evidence, UI, action, ground truth) and is on the **Scenario_Catalogue** sheet. Ahmed (banking operations) should validate every row before Stage 2.

| ID | Scenario | Expected classification | Main signals | Main alternative explanation |
|---|---|---|---|---|
| S01 | Healthy and stable | healthy | None | — |
| S02 | Growing | healthy | Upward deviation | — |
| S03 | Seasonal decline | contextual_change | I01 / I04 explained by the Hijri baseline; peers down | Real decline starting in Ramadan |
| S04 | Temporary disruption, then recovery | monitor | One branch's terminals silent (I05) | Partial move of POS |
| S05 | One product declines, others healthy | early_warning (single_product) | I06 / I18; breadth = 1 | Business moved online sales to a marketplace |
| S06 | Channel migration within the bank | contextual_change | POS ↓, e-commerce / QR ↑, total stable | POS business lost |
| S07 | Collections down across channels | early_warning (multi_product) | I02, I03, I04, breadth | Business contraction (check I11, I09) |
| S08 | Rising settlement delays | monitor, or contextual_change if a bank incident | I07, I08 | Bank-wide incident |
| S09 | Payroll declining or irregular | early_warning | I09, I10 while I01 is stable | Real layoffs / project end |
| S10 | Supplier and beneficiary change | monitor → early_warning | I11 ↓ with I01 stable | Supplier change |
| S11 | Local / international transfer change | monitor | I15 corridor silent | Import season |
| S12 | Verified funds moving to own account elsewhere | early_warning → high_priority | I12 ↑, I13 ↓, not explained by I14 | Group cash pooling |
| S13 | Missing or delayed feed | inconclusive (data task, no RM alert) | I20 | Real stop (visible only after the feed returns) |
| S14 | Gradual multi-signal deterioration | early_warning → high_priority | EW: I03, I05, I09, I12; then I01, I04 | Contraction |
| S15 | Warning, intervention, recovery | early_warning → healthy | EW signals, then back in band | Natural recovery |
| S16 | Business contraction | monitor (business_contraction) | Everything falls together; I12 flat | Deterioration |
| S17 | Sector-wide shock | contextual_change | I19 ≈ 0 | Customer decline hidden by the sector |
| S18 | Insufficient history | inconclusive | — | — |

**Warning vs confirmed:**
- An `early_warning` or `high_priority` assessment means "investigate", not "lost".
- Deterioration is confirmed only by an `outcomes` row (RM review), or, in evaluation, by the hidden `outcome_effective_date`.
- Each deteriorating scenario has staged hidden dates: healthy → early warning → progressive → outcome. **In the early-warning stage, totals stay inside their normal band by design.**

---

## Deliverable 5: Detection-to-data mapping

| Mapping | Sheet | Shows |
|---|---|---|
| Indicator → fields | Indicator_Specs, "Source fields" | The exact table.columns behind each indicator |
| Scenario → indicators | Scenario_Indicator_Map | S = should move, C = counter-evidence, X = context |
| Field → component and UI screen | Data_Dictionary | Every field's consumers |
| UI element → fields | UI_Field_Mapping | Every RM screen element is backed by template fields |

**Compressed view:**

| Signal family | Tables |
|---|---|
| Collections (I01–I03) | `transactions` + `counterparties` + `merchant_activity_daily` |
| Merchant (I04–I08) | `merchant_activity_daily` + `terminals` + `settlements` |
| Payroll (I09–I10) | `payroll_runs` + `calendar` |
| Payments (I11, I15, I16) | `transactions` + `counterparties` |
| Liquidity and retention (I12–I14, I17) | `transactions` + `counterparties` (ownership) + `daily_balances` + `accounts` |
| Product breadth (I18) | `product_enrollments` + `products` |
| Context (I19–I20) | `sector_benchmarks`, peer `indicator_values`, `source_coverage` |
| Every family | `context_events` for alternative explanations |

---

## Deliverable 6: Implementation recommendations

These recommendations are for when Stage 2 is approved. They change nothing now.

1. **Generate in dependency order:**
   1. calendar;
   2. customers and accounts;
   3. products and enrolments;
   4. counterparties and terminals;
   5. hidden scenarios (latent levers);
   6. daily activity (transactions, payroll, merchant days, settlements);
   7. balances, derived from transactions so that reconciliation (VR-08) holds exactly;
   8. coverage and outage injection;
   9. context events.
2. **Keep v1 running.** Add an adapter that projects the template onto the six v1 tables, so the existing detector, gate, agent and UI work unchanged. That also gives a like-for-like v1 baseline.
3. **Use customer-specific baselines, not universal thresholds:**
   - B1 same Hijri period last year;
   - B2 pooled sector × size with Hijri features;
   - B3 the customer's rolling median ± robust spread;
   - B4 cycle models for payers and payroll.

   Thresholds are tuned on dev only and frozen before validation.
4. **Control false positives in this order:**
   1. applicability and coverage state;
   2. compensation (I06, I14, context events);
   3. sector comparison (I19);
   4. breadth across independent families (I21);
   5. persistence.

   A single lagging indicator never raises an alert alone.
5. **Prevent leakage and over-fitting to the generator:**
   - Use four splits: dev 301, validation 302, test 303, prevalence 304.
   - The test split includes unseen variants and two sectors absent from dev.
   - Run chronological evaluation inside each split.
   - Score test once.
   - Ablate each generator lever.
   - Hidden tables are blocked by an automated separation test (VR-17).
6. **Measure lead time, not delay.**
   - Report the share of positives flagged ≥ 30 / 60 / 90 days before `outcome_effective_date`, plus the median lead time.
   - Report alongside it the false-alert rate per 100 non-deteriorating customers (including seasonal, channel-shift and contraction scenarios), at both enriched and ~8% prevalence.
   - Always include the lag-52 and Gregorian-only baselines.
7. **Keep the LLM out of the numbers.**
   - Evidence statements are built from `indicator_values` and `source_refs`, and the evidence gate checks every number.
   - INCONCLUSIVE is always available.
8. **Size:** about 500 customers × 4 years gives roughly 8–12M rows in total, mostly transactions and merchant days. Parquet plus DuckDB handles this on a laptop.

**What can and cannot be validated without bank data:**

| Can validate (on synthetic data) | Cannot validate |
|---|---|
| Structural and referential integrity | Real lead times |
| Temporal correctness (no look-ahead) | Real false-positive rates |
| That each scenario produces the intended signals | Whether STC Bank customers behave like our scenarios |
| That the detector separates scenarios **as we designed them** | Whether ownership verification or payroll headcount data exist |
| That missing data never triggers alerts | Revenue or retention impact |

Synthetic performance must never be presented as real-world accuracy.

---

## Sources

Links, what each supports, and verification status are on the **Sources_Assumptions** sheet: 24 sources and 12 assumptions. Key links:

- **Challenge:** [AgentX finance track](https://www.agentx.sa/pages/finance)
- **STC Bank:** [business](https://stcbank.com.sa/en/business) · [POS](https://stcbank.com.sa/en/pos) · [eCommerce](https://stcbank.com.sa/en/ecommerce) · [support](https://stcbank.com.sa/en/support) · [fees](https://stcbank.com.sa/en/product-and-service-fees) · [Corporate Channels terms](https://merchant.stcbank.com.sa/assets/Corporate_Channels_Final_Draft_Approved_SAMA.pdf)
- **Regulators and government:** [SAMA SARIE](https://sama.gov.sa/en-US/payment/Pages/SARIEE.aspx) · [HRSD wage protection](https://hrsd.gov.sa/en/ministry-services/services/wage-protection-file-upload-service)
- **Peer banks:** [Al Rajhi cash management](https://www.alrajhibank.com.sa/en/Business/Cash-Management) · [SAB payment management](https://www.sab.com/en/business/Home/Corporate-Institutional-Banking/global-liquidity-and-cash-management/payment-management-services)
- **Datasets:** [LabX](https://synthetic.labx.ee/) · [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) · [MBD paper](https://arxiv.org/abs/2409.17587) · [IBM AMLworld paper](https://arxiv.org/abs/2306.16424) · [PaySim](https://www.kaggle.com/datasets/ealaxi/paysim1) · [J.P. Morgan synthetic data](https://www.jpmorgan.com/synthetic-data)
- **Method:** [Assefa et al. 2020](https://arxiv.org/abs/2011.01826)
