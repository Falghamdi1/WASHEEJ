# 02 · Blueprint mapping (STC_Bank_Program_Blueprint.xlsx → WASHEEJ repository)

**Status:** PROPOSAL, Stage 1.
**Workbook read:** all 5 sheets — 24 categories, 8 screens, 11 workflow rows, 42 records, 21 indicators.
**Repository state:** commit `83287c2`.

## Status codes

| Code | Meaning |
|---|---|
| **IMPL** | Implemented |
| **PART** | Partially implemented |
| **MISS** | Missing |
| **DUP** | Duplicated elsewhere |
| **MOD** | Exists but must be modified |
| **DEFER** | Not needed for the hackathon |
| **BANK** | Needs real-bank integration later |

An item can carry two codes, e.g. "PART → MOD".

**Hackathon tier** (what the proposed Stage 2 builds):

| Tier | Meaning |
|---|---|
| **A** | Data foundation; build now |
| **B** | Derived and decision records; wire into the existing pipeline |
| **C** | Workflow persistence; light build |
| **D** | Demo stub or defer |

---

## 1. The 24 functional categories

| # | Category | Status | Where it exists today | Gap against the workbook's hackathon column and acceptance test | Tier |
|---|---|---|---|---|---|
| 1 | Companies, accounts and portfolios | PART → MOD | `customers` (sector, size, RM, region), `accounts` (1–2 per customer) | No legal-entity history, groups, branches, `valid_from/to`, or portfolio periods. Acceptance test ("an own-account transfer keeps the company total consistent; subsidiaries stay separate") fails: own-account legs are one-sided | A |
| 2 | Products, contracts and eligibility | PART | `product_holdings` with eligible / offered / adopted / closed dates | No product cycle, dependency, billing cycle or terms reference. "Not enabled" vs "inactive" is not shown per product | A |
| 3 | Transactions and balances | PART → MOD | `transactions` (16 flows, aggregated rows), `balances` (operating account only) | No transfer-level events, original references, settlement linkage, batch items, or terminal / branch. Acceptance test "a sale counts once after its settlement" can't be tested: POS exists only as a settlement | A |
| 4 | Service, complaints and communications | MISS | — | No incidents, tickets or CRM interactions | A (synthetic) / BANK |
| 5 | Company, market and calendar context | PART | `calendar.py` (Hijri events), SAMA sector seasonality | No company events (branch closure, project end) and no benchmark `published_at` | A |
| 6 | Data quality and freshness | PART → MOD | `validate.py`, quarantine, `validation_report.json` | No source coverage; **missing data becomes zero** in the panel. Acceptance test ("a withheld gateway file does not become zero sales") fails today | A |
| 7 | 21 detection indicators | PART | 5 decline measures + dormancy (≈ indicators 2, 5, 6, 8, 9 in level form only) | 16 indicators missing; none has an applicability state; payroll is a monthly total, not paid employees | B |
| 8 | Expected vs actual | IMPL (weekly) / MOD | `baselines.py` (5 methods, calendar-aware, bands) | Per-indicator cycles are missing (payroll monthly, payer cycles). No "not yet due" logic. Zero-expected handling exists implicitly (`exp_w > 0`) | B |
| 9 | Change type and relationship-deterioration risk | PART | `diagnose.py` verdicts: seasonal / contraction / deterioration / inconclusive | No channel-shift-within-bank or internal-reallocation types, and no `onset_at`. Risk and confidence are separate in spirit but there is no risk band | B |
| 10 | AI investigation and explanation | IMPL / MOD | `agent.py`, `gate.py`, `tools.py`, template fallback | Numbers trace to evidence values but **not to dated source records**. "Moved to another bank" is already blocked unless evidence exists ✔ | B |
| 11 | Commercial exposure and priority | PART | `revenue_at_risk_sar`, `workflow.priority` | Flow at risk and bank income are not separated; no "income unavailable" state; no priority reason | B |
| 12 | Portfolio dashboard and watch list | PART | "Portfolio" tab and queue | No pinning, search by name, or overdue tasks | C |
| 13 | Company profile and history | PART | Case dossier (chart, evidence, report) | No branch view, product timeline, tickets or opportunities | C |
| 14 | Alert inbox and notifications | PART | Weekly budgeted queue | No episode grouping, snooze-until, read state or notification dedup | C (inbox) / D (notifications) |
| 15 | Recommended interventions | IMPL / MOD | `playbook.py` (5 actions), RM approve / edit / dismiss | No suggested owner, due date, or operations-team actions (e.g. "check the settlement reference") | C |
| 16 | Cases, tasks and escalation | MISS (PART: decisions) | `DecisionLog` jsonl | No case, task, owner, SLA or link of several alerts to one case | C |
| 17 | Growth and recovery opportunities | MISS | — | — | D (one demo opportunity type) |
| 18 | Follow-up outcome and verification | PART | `outcome_after` (observed trajectory; explicitly "not causal") ✔ | No `followups`; no `relationship_outcomes` with `effective_at` vs `confirmed_at`; "unable to verify" can't be recorded | B / C |
| 19 | Management reporting and commercial impact | PART | Validation tab (benchmarks) | No time-based report on cases or response times. Observed recovery is kept apart from attributed effect ✔ (in principle) | D |
| 20 | Detector evaluation and monitoring | IMPL / MOD | `eval/` with lag52 and Gregorian baselines and a frozen holdout | No lead time before the outcome, unknown-outcome denominator, or per-product / per-sector / per-size breakdown | B |
| 21 | Simulation and historical replay | PART | Seeded generator, hidden labels | No `as_of` replay over `available_at`; no published-outcome timing | A / B |
| 22 | Roles, privacy and audit | PART | RM selector in the UI, pseudonymous IDs, loopback LLM | No access grants (an RM can open any company) and no audit of evidence views | D (stub) / BANK |
| 23 | Alert policies and model versions | PART | `DetectConfig` frozen, git commit, freeze sha256 | No `decision_releases` stored with each decision | C |
| 24 | Integrations and continuity | PART | Idempotent rebuild from seed; validation dedup | No `pipeline_runs`, last-success time, or re-ingest without duplicates for files | C / BANK |

## 2. The 21 detection indicators

Full specifications are in `04_INDICATOR_SPECS.md`.

| # | Indicator | Today | Status | Data needed (v2) | Tier |
|---|---|---|---|---|---|
| 1 | `avg_operating_balance_sar` | Balances exist (operating account only), not monitored | PART | `daily_balances` for **all** accounts | A/B |
| 2 | `third_party_local_in_sar` | `transfer_collections` measure (includes payers at this bank; no own-account exclusion needed in v1) | PART → MOD | `ledger_events` with rail, `counterparty_ownership` | B |
| 3 | `expected_payer_return_rate` | `counterparty_check` evidence tool only (not a detector input) | PART | Payer-level cycles from `ledger_events` + `calendar` | B (key leading signal) |
| 4 | `active_virtual_accounts_n` | — | MISS | `virtual_account_links` | B (light) |
| 5 | `local_vendor_out_sar` | `operating_out` measure (suppliers + government) | PART → MOD | Separate vendor flows from government | B |
| 6 | `paid_employees_n` | Payroll value monthly; dormancy rule | PART → MOD | `batch_headers` / `batch_items` by branch | A/B |
| 7 | `paid_bulk_beneficiaries_n` | — | MISS | `batch_*` with product `BULK` | B |
| 8 | `pos_net_sales_sar` | `pos_collections` = settlements (not sales; refunds separate) | MOD | `merchant_events` (terminal-day), `settlements` | A/B |
| 9 | `ecom_net_sales_sar` | Inside `collections_total` | PART | `merchant_events` with `acceptance_channel = ecom` | B |
| 10 | `qr_collection_sar` | — | MISS | `merchant_events` with `payment_method = qr` | B |
| 11 | `own_stc_transfer_sar` | `own_account` flows are one-sided | MOD | Two-leg `ledger_events` | A/B |
| 12 | `verified_own_external_out_sar` | `is_own_account` flag set for free by the simulator | MOD | `counterparty_ownership` with `verified_at` / `evidence_ref` | B |
| 13 | `swift_out_payments_n` | — | MISS | `ledger_events` with `rail = SWIFT` | B (low volume) |
| 14 | `recurring_billers_paid_n` | GOSI / VAT payments exist (`government_payment`) | PART | Biller token per payment (SADAD / MOI) | B |
| 15 | `active_core_products_n` | `product_usage_check` tool; dormancy | PART | `product_enrollments` + `feature_snapshots` | B |
| 16 | `productive_channel_days_n` | — | MISS | `channel_events` | B |
| 17 | `facility_renewals_due_n` | `facilities` (limit, start, end) | PART | Facility snapshots with maturity | B (light) |
| 18 | `late_settlement_rate` | — | MISS | `settlements.due_at` / `settled_at`, `service_incidents` | B |
| 19 | `fee_rate_by_service` | `account_fee` only | MISS | `fee_events` (synthetic, from the public STC fee schedule) | D (context only) |
| 20 | `open_repeat_cases_n` | — | MISS | `service_cases` | B |
| 21 | `overdue_client_requests_n` | — | MISS | `crm_interactions` | B |

## 3. The eight screens

| Screen | Today | Status | Proposal |
|---|---|---|---|
| Portfolio dashboard | "Portfolio" tab | PART | Extend: unique companies by priority, new alerts, overdue tasks, last update. Search and pin are Dana's call |
| Company profile | Case dossier (per alert) | PART | New company-level view: products and their states, expected vs actual per indicator, branch breakdown, timeline of cases and alerts |
| Alert inbox | Workstation queue | PART | Group by `episode_key`; add snooze-until, owner, read state |
| Alert detail and evidence | Dossier: chart, hypotheses, gate, evidence for and against, report | **IMPL (strongest screen)** | Add source-record drill-down, alternatives, onset date, coverage panel |
| Cases and tasks | — (decisions only) | MISS | New: case with owner, tasks, follow-ups, re-measure date |
| Growth opportunities | — | MISS | D: one opportunity type (API integration for heavy manual uploaders), shown as a tab |
| Management reports | "Validation" tab | PART | D: add case and response-time counts with denominators; keep the simulation label |
| Data, models and access admin | — | MISS | C: read-only page showing source coverage, pipeline runs, active release. No real access management |

## 4. The case workflow (sheet "مسار الحالة", 11 rows)

| Step | Workbook behaviour | Today | Status | v2 need |
|---|---|---|---|---|
| Monitoring | A payroll file arrives before payday; 3 of 4 branches uploaded | Monthly payroll total only | MISS | `batch_headers` by branch, `calendar.expected_submission_at`, cut-off |
| Verification | The agent checks for an alternative channel, a payroll date change, a source outage or branch context | The agent checks 7 fixed tools | PART | Tools for channel events, coverage and company events |
| Alt: alternative-channel feed missing | Suspend only the dependent judgement | — | MISS | `source_coverage` → indicator state `missing_source` |
| Alt: file arrived via API | Record a channel-shift explanation; close the alert | — | MISS | `channel_events`, `change_type = channel_shift_within_bank` |
| Alert | Repeated late uploads + earlier ticket + payday approaching | Persistent-breach alert | PART | Leading indicators + `service_cases` as evidence |
| Case | One owner; operations task | Approve / edit / dismiss | PART | `cases`, `case_alert_links`, `case_tasks` |
| Intervention | Task result ≠ banking outcome or training label | Decision log; outcome observed separately ✔ | PART | `case_tasks.completion_ref`; `label_state` untouched |
| Follow-up | No reply → outcome stays unknown, never a negative | — | MISS | `followups.verification_state`; `relationship_outcomes.label_state = unknown` |
| Likely outcome | Independent evidence confirms a partial payroll move; lead time counted from the first warning before the effect date | — | MISS | `relationship_outcomes.effective_at`, `confirmed_at`; lead-time metric (07) |
| Alternative outcome | Operational issue resolved; recovery ≠ intervention effect | `outcome_after` note ✔ | PART | Stored as `followups` + outcome |
| Growth | Manual uploader → API opportunity, risk unchanged | — | MISS | `opportunities` (D) |
| Operations | Re-sent file ignored; a correction gives an explained update | Exact-duplicate removal ✔ | PART | Idempotency key + correction versioning (03 §5) |

## 5. The 42 logical records

"Physical home" is the proposed implementation (03 §3).

| # | Record | Status | Existing equivalent | Physical home (proposed) | Tier |
|---|---|---|---|---|---|
| 1 | company_history | PART → MOD | `customers` | Table (SCD-2); adds `parent_company_id`, `legal_name_token`, `brand_name_token`, `cr_token`, `segment` | A |
| 2 | accounts | PART → MOD | `accounts` | Table; adds `branch_id`, `account_use`, `currency` | A |
| 3 | portfolio_assignments | PART | `customers.rm_id` | Table (SCD-2) | A |
| 4 | product_enrollments | PART → MOD | `product_holdings` | Table; adds `branch_id`, `billing_cycle`, `terms_ref`, `cycle_days` | A |
| 5 | counterparty_ownership | MISS (flag only) | `is_own_account` | Table | A |
| 6 | ledger_events | PART → MOD | `transactions` | Table (main event table; transfer-level) | A |
| 7 | daily_balances | PART | `balances` | Table (all accounts) | A |
| 8 | batch_headers | MISS | monthly payroll row | Table | A |
| 9 | batch_items | MISS | — | Table (beneficiary tokens) | A |
| 10 | merchant_events | MISS (settlement only) | `pos_settlement` | Table at **terminal × day × method × event_type** grain (documented compromise, 03 §2) | A |
| 11 | virtual_account_links | MISS | — | Table (small) | A |
| 12 | settlements | PART | `pos_settlement` / `ecom_settlement` flows | Table; the settlement credit also appears in `ledger_events` with `settlement_id` | A |
| 13 | channel_events | MISS | — | Table (aggregated to company × day × channel × action for volume) | A |
| 14 | fee_events | PART (`account_fee`) | — | Table (synthetic from the public fee schedule) | D |
| 15 | facilities | PART | `facilities` | Table (monthly snapshots) | A |
| 16 | service_incidents | MISS | — | Table | A |
| 17 | service_cases | MISS | — | Table | A |
| 18 | crm_interactions | MISS | — | Table | A |
| 19 | company_events | MISS | — | Table (`known_at` ≠ `effective_at`) | A |
| 20 | calendar | PART | `washeej/calendar.py` | Generated table: global dates + company cycles | A |
| 21 | sector_benchmarks | PART | `data/original` SAMA series | Derived table with `published_at` (assumed lag; see 05) | A |
| 22 | source_coverage | MISS | — | Table: company × source × day | A |
| 23 | feature_snapshots | PART | `weekly_panel` | Table (supersedes the panel for v2; the panel stays for v1) | B |
| 24 | baseline_snapshots | PART | `predict()` output (in memory) | Table | B |
| 25 | risk_assessments | PART | `Diagnosis` (in memory) | Table | B |
| 26 | evidence_items | PART | `EvidenceItem` (in memory) | Table; adds `source_record_ref` | B |
| 27 | exposure_estimates | PART | `revenue_at_risk_sar` | Table | B |
| 28 | alerts | PART | `Alert` (in memory) | Table; adds `episode_key`, `state`, `review_at` | B |
| 29 | notification_events | MISS | — | **DEFER** (one in-app badge; no delivery tracking) | D |
| 30 | recommendations | PART | playbook + `RecommendationContext` | Table | C |
| 31 | cases | MISS | — | Table | C |
| 32 | case_alert_links | MISS | — | Table | C |
| 33 | case_tasks | MISS | — | Table | C |
| 34 | followups | PART | `DecisionLog` jsonl, `Outcome` | Table (the DecisionLog stays as the audit source) | C |
| 35 | opportunities | MISS | — | Table (one type) | D |
| 36 | relationship_outcomes | MISS | Hidden scenario label only | **Two physical copies:** hidden truth (eval only) and a "published" view whose `available_at = confirmed_at` (03 §7) | A |
| 37 | evaluation_runs | PART | `analysis_results/*.json` | Table + JSON | B |
| 38 | simulation_scenarios | PART → MOD | `scenarios_hidden.parquet` | Hidden table with stage dates (06) | A |
| 39 | access_grants | MISS | RM selector | **Stub:** role + portfolio scope enforced in the UI; real SSO is BANK | D / BANK |
| 40 | audit_events | PART | DecisionLog | Table (append-only) | C |
| 41 | decision_releases | PART | `DetectConfig` + git hash | Table; `release_id` stamped on every assessment | C |
| 42 | pipeline_runs | PART | `validation_report.json` | Table | C |

**Additions not among the 42, each justified:**
- **`branches`** (company_id, branch_id, city, opened_at, closed_at). `branch_id` is a foreign key in records 2, 4, 8, 10, 11 and 19 but has no home record.
- **`terminals`** (terminal_id, branch_id, installed_at, removed_at). Terminal silence needs to know which terminals *should* be active.
- **`products`** (product_id, family, cycle, dormancy_days, public_status). Today this lives in `taxonomy.py` as config; it becomes a reference table so `public_status` (verified / proposed) is queryable.
- **`sources`** (source_id, feeds, expected_frequency, lag). This is the denominator for `source_coverage`.

## 6. Nothing is silently dropped

- **Deferred:**
  - notification delivery tracking (29);
  - full access management (39);
  - fee-based income (14 / 19 used only as context);
  - opportunity pipeline stages beyond one type (35);
  - management reports beyond case counts (cat. 19).
- **Merged:** none. Each logical record keeps its name, even where two share a file (e.g. `feature_snapshots` and `baseline_snapshots` can share one Parquet partitioned by `kind`; that is a physical decision for Stage 2).
