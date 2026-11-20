# 03 · Target data architecture (v2), proposed and not locked

**Status:** PROPOSAL for team review. Nothing here is a final schema until it is approved (08 §1).

**Conventions:**

| Item | Convention |
|---|---|
| Types | `str`, `int`, `bool`, `date`, `ts` (timestamp, Asia/Riyadh), `dec` (decimal 18,2, SAR), `enum(...)`, `json` |
| Required fields | Bold |
| Hidden fields | ⛔ = hidden ground truth, readable only by `eval/` |

**Data classes:**

| Class | Meaning |
|---|---|
| REF | Reference data |
| RAW | Raw events |
| CTX | Context |
| DER | Derived |
| DEC | Decisions |
| OUT | Outcomes |
| OPS | Operational |
| GT | Ground truth |

---

## 1. Design principles

1. **Event-level source of truth.** Daily, weekly, monthly and yearly figures are derived (`feature_snapshots`), never stored as sources.
2. **Native grain per domain.**
   - Transfers are recorded one row per transfer.
   - Payroll and bulk payments use a file header plus one row per beneficiary.
   - POS uses a terminal-day aggregate (§2).
   - Balances use one row per account per day.
   - Reference data uses validity periods.
3. **Four timestamps on every event.**
   - `occurred_at`: when it happened.
   - `available_at`: when the bank's systems could see it.
   - `recorded_at`: when WASHEEJ ingested this version.
   - `as_of`: on decisions, the moment the decision was made.
   - Reference data uses `valid_from` / `valid_to` plus `known_at`.
4. **Replay rule.** A decision at time T may read a row only if `available_at ≤ T` **and** `recorded_at ≤ T`. For reference rows, only the version valid at T and known by T is visible. This is enforced in one function (`asof_view(table, T)`), not left to each caller.
5. **Coverage is explicit.** Every indicator value carries a `coverage_state`. Missing data is never written as zero.
6. **Ground truth is physically separate.** It lives under `…/hidden/`, is listed in `config.HIDDEN_FILES`, and is blocked by the separation test.
7. **Backward compatible.**
   - v2 writes to `data/processed/synthetic_v2/<dataset>/`.
   - An adapter projects v2 onto the v1 contract (`schemas.TABLES`), so the existing detector, tools, agent and UI run unchanged on v2 data.
   - That also gives a like-for-like v1 baseline on v2 data.

## 2. Grain decision for POS

Individual card transactions for ~250 merchants over 4 years would be about 10⁸ rows. That is far more than needed, and it adds no signal for relationship monitoring beyond terminal-day counts.

**Proposal:** `merchant_events` at the grain **terminal × day × acceptance_channel × payment_method × event_type** (sale / refund / chargeback / reversal), with `n_events` and `amount_sar`. Each row carries a deterministic `event_id` and `original_ref` for refunds that point to sale days.

This satisfies the workbook's "POS transactions **or** terminal-day activity". Branch and terminal deterioration remain detectable. Alternative: store per-transaction rows for 10 showcase merchants only, for the demo drill-down (team decision Q4 in 08).

## 3. Physical layout

| Layer | Path | Files |
|---|---|---|
| Visible reference + events + context | `synthetic_v2/<ds>/visible/` | one Parquet per record (§4 groups A–C) |
| Hidden truth | `synthetic_v2/<ds>/hidden/` | `simulation_scenarios`, `relationship_outcomes_truth`, `scenario_events`, `dq_injections`, `sim_params.json` |
| Published outcomes (time-gated) | `synthetic_v2/<ds>/visible/relationship_outcomes.parquet` | rows only with `available_at = confirmed_at`; read through `asof_view` |
| Derived | `synthetic_v2/<ds>/derived/` | feature / baseline snapshots, risk, evidence, exposure, alerts (keyed by `release_id`) |
| Workflow | `workspace/` (DuckDB file) | recommendations, cases, links, tasks, followups, opportunities, audit_events |
| Ops | `workspace/` | decision_releases, pipeline_runs, evaluation_runs, access_grants (stub) |
| v1 projection | `synthetic_v2/<ds>/v1/` | the 6 v1 tables produced by the adapter |

## 4. Data dictionary

### A. Banking reference

| Record | Class / grain | Key and foreign keys | Fields (required in bold) | Temporal and versioning | Validation rules |
|---|---|---|---|---|---|
| **company_history** | REF; legal entity × validity period | **PK** (`company_id`, `valid_from`); FK `group_id`, `parent_company_id` → company | **company_id** str, **valid_from** date, valid_to date, **known_at** ts, group_id str, parent_company_id str, ownership_pct dec, **legal_name_token** str, brand_name_token str, cr_token str, **sector** enum, **segment** enum(micro, small, medium, mid_corporate, large_corporate), size_band str, **relationship_start** date, n_branches int, region enum, client_type enum(legal_entity, freelancer) | SCD-2; one open row per company; display name may change | No overlapping periods; a parent must exist in the same period; `ownership_pct` in (0, 100]; a subsidiary never shares `company_id` with its parent |
| **branches** (added) | REF; branch | **PK** branch_id; FK company_id | **branch_id**, **company_id**, city enum, **opened_at** date, closed_at date, **known_at** ts | Closure is reflected in a `company_events` row | Branch dates sit inside company relationship dates |
| **accounts** | REF; account × link period | **PK** account_id; FK company_id, branch_id | **account_id** str, **company_id**, branch_id, **account_use** enum(operating, collection, payroll, virtual_parent, deposit), **currency** str (SAR default), **opened_at** date, closed_at date, **known_at** ts | Ownership change = close plus a new link row | Every event's account belongs to the company at `occurred_at` |
| **portfolio_assignments** | REF; company × period | **PK** (`company_id`, `valid_from`) | **company_id**, **portfolio_id**, **rm_id**, team_id, **valid_from**, valid_to | SCD-2 | Exactly one RM per company per day |
| **products** (added) | REF; product | **PK** product_id | **product_id**, **family**, **cycle** enum(daily, weekly, monthly, event), **dormancy_days** int, **public_status** enum(verified_public, proposed, unverified), source_ref str | Versioned through `decision_releases` | `public_status` cites a source from 05 |
| **product_enrollments** | REF; company/branch × product × period | **PK** enrollment_id; FK company_id, product_id, branch_id | **enrollment_id**, **company_id**, **product_id**, branch_id, eligible_at date, **enabled_at** date, ended_at date, billing_cycle enum, terms_ref str, expected_cycle_days int, **known_at** | Period rows; a re-enable is a new row | No usage event outside an enrollment period (except grace days) |
| **counterparty_ownership** | REF; counterparty account token × period | **PK** (`counterparty_token`, `verified_at`); FK owner_company_id | **counterparty_token**, owner_company_id (null = unknown), **bank_code** str, **verification_basis** enum(beneficiary_name_match, registered_own_account, customer_declaration, none), **verified_at** ts, valid_to ts, evidence_ref str | Ownership counts only from `verified_at` onwards (no back-dating) | `verified_at` ≤ the first use of this token as an own-external flow in features |
| **virtual_account_links** | REF; virtual account × period | **PK** virtual_account_id; FK company_id, parent_account_id, branch_id | **virtual_account_id**, **company_id**, **parent_account_id**, payer_token, branch_id, **valid_from**, valid_to | SCD-2; re-linking = a new row | Parent is a `virtual_parent` or `collection` account |
| **terminals** (added) | REF; terminal | **PK** terminal_id; FK branch_id | **terminal_id**, **branch_id**, **company_id**, **installed_at**, removed_at, terminal_type enum(pos, softpos) | Replacement = remove plus install | Merchant events only on installed terminals |
| **sources** (added) | OPS; data source | **PK** source_id | **source_id** (core_ledger, payroll_files, acquiring, ecom_gateway, channels, crm, tickets, incidents, balances), **expected_frequency**, **typical_lag_hours** | — | — |

### B. Banking events

| Record | Class / grain | Key and foreign keys | Fields | Temporal | Validation rules |
|---|---|---|---|---|---|
| **ledger_events** | RAW; one posting per account leg | **PK** event_id; FK account_id, company_id; `payment_ref` groups the legs; `original_ref` → event (reversal / correction); `settlement_id`, `batch_id`, `item_id` optional | **event_id**, **source_id**, **source_record_id**, **account_id**, **company_id**, **payment_ref**, original_ref, **occurred_at**, **value_date**, **available_at**, **recorded_at**, **direction** enum(credit, debit), **purpose** enum(third_party_in, vendor_out, own_stc, intra_bank_third_party, own_external_out, own_external_in, payroll, bulk, settlement_credit, biller, swift_out, swift_in, fee, financing_draw, financing_repay, cash_deposit, other), **rail** enum(INTERNAL, IPS, RTGS, SWIFT, SADAD, MOI, ACQUIRING, ECOM, CASH), counterparty_token, counterparty_bank, branch_id, **currency**, **amount_orig** dec, **fx_rate** dec, **amount_sar** dec, **status** enum(posted, failed, rejected, reversed, corrected), version int, supersedes_event_id | Corrections are new rows with `version + 1` and `supersedes_event_id`; `asof_view` picks the latest version recorded ≤ T | Own-STC transfers: both legs present, amounts equal, same `payment_ref`, company total unchanged. Settlement credits have `settlement_id` and are **excluded** from sales indicators. Idempotency key (`source_id`, `source_record_id`, `version`) is unique. `amount_sar = amount_orig × fx_rate` (±0.01) |
| **daily_balances** | RAW; account × day | **PK** (`account_id`, `balance_date`) | **account_id**, **company_id**, **balance_date**, **closing_balance_sar** dec, **available_at** | One row per day per open account | Δbalance = Σ posted ledger amounts that day (exact reconciliation test) |
| **batch_headers** | RAW; uploaded file | **PK** batch_id; FK company_id, branch_id, product_id, cycle_id | **batch_id**, **logical_batch_key** (re-uploads share it), **company_id**, branch_id, **product_id** (PAYROLL / BULK), **cycle_id**, **submitted_at**, **channel** enum(portal, app, api, h2h), business_ref, **status** enum(submitted, accepted, rejected, partially_executed, executed), **n_items** int, **total_sar** dec, wps_flag bool, **available_at** | Status changes are new versions | Executed total = Σ executed items; a re-upload doesn't create a second logical batch |
| **batch_items** | RAW; beneficiary line | **PK** item_id; FK batch_id | **item_id**, **batch_id**, **recipient_token**, **scheduled_at**, executed_at, **amount_sar**, **status** enum(scheduled, executed, rejected, returned), reject_reason enum, **available_at** | — | `executed_at ≥ scheduled_at`; `paid_employees_n` counts distinct `recipient_token` with status executed |
| **merchant_events** | RAW; terminal × day × channel × method × event_type (§2) | **PK** event_id; FK company_id, branch_id, terminal_id; `original_ref` for refunds and chargebacks | **event_id**, **company_id**, branch_id, terminal_id (null for e-commerce), **acceptance_channel** enum(pos, ecom, qr_static, qr_dynamic), **payment_method** enum(mada, visa, mastercard, amex, apple_pay, qr), **event_type** enum(sale, refund, chargeback, reversal, failed_auth), **n_events** int, **amount_sar** dec, **occurred_date** date, **available_at**, settlement_id | — | Net sales = sale − refund − chargeback − reversal; failed_auth amount excluded from sales; each sale row maps to exactly one settlement |
| **settlements** | RAW; settlement batch | **PK** settlement_id | **settlement_id**, **company_id**, **merchant_ref** (MID), **due_at**, settled_at, **gross_sar**, mdr_sar, **settled_sar**, incident_id, **available_at** | Late = `settled_at > due_at` | Σ linked merchant net = gross ± tolerance; settlement credit in `ledger_events` = `settled_sar` |
| **channel_events** | RAW; company × day × channel × action (aggregated) | **PK** channel_event_id | **channel_event_id**, **company_id**, product_id, **channel** enum(portal, app, api, h2h), **action** enum(login, inquiry, initiate, approve, execute), **status** enum(success, fail), **n_events** int, **occurred_date**, **available_at** | — | `execute` success count ≥ related executed batches on that day (consistency) |
| **fee_events** | RAW; fee posting | **PK** fee_id | **fee_id**, product_id, **company_id**, payment_ref, **tariff_ref** (public schedule row), basis enum, **fee_sar**, **occurred_at**, **available_at** | — | `fee_sar` matches the tariff for its basis (D-tier) |
| **facilities** | RAW; facility × month-end snapshot | **PK** (`facility_id`, `as_of`) | **facility_id**, **company_id**, **product_id** (POSFIN, WCF, CAPEX), **limit_sar**, **drawn_amount**, available_limit, **maturity_at**, **as_of**, **available_at** | Snapshot | drawn ≤ limit |

### C. Service and customer context

| Record | Class / grain | Key | Fields | Temporal | Validation rules |
|---|---|---|---|---|---|
| **service_incidents** | CTX; incident | **PK** incident_id | **incident_id**, **product_id**, **affected_scope** json (company list or "all merchants in X"), **started_at**, restored_at, **available_at** | `available_at` may lag `started_at` | Linked settlements are delayed only inside [started, restored + lag] |
| **service_cases** | CTX; ticket | **PK** ticket_id | **ticket_id**, **company_id**, product_id, **topic** enum, **created_at**, **state_as_of** enum, resolved_at, **available_at**, repeat_of str | State changes = versions | `open_repeat_cases_n` uses the state as of T |
| **crm_interactions** | CTX; contact / request | **PK** interaction_id | **interaction_id**, **company_id**, contact_role, product_id, **topic**, **kind** enum(call, meeting, request, email), **requested_at**, due_at, responded_at, **available_at**, evidence_ref | — | Interactions after an alert are evidence for follow-up only and never feed earlier features |
| **company_events** | CTX; documented change | **PK** company_event_id | **company_event_id**, **company_id**, branch_id, **event_type** enum(branch_closed, branch_opened, project_ended, headcount_change, ownership_change, payroll_date_change, channel_change), **effective_at**, **known_at**, evidence_ref | **`known_at` controls visibility**, not `effective_at` | `known_at ≥ effective_at − 90d` (announcements allowed) |
| **calendar** | CTX; date (+ company cycle rows) | **PK** (`calendar_id`, `calendar_date`) | **calendar_date**, **calendar_id** (global or company × product), **business_day** bool (Fri–Sat weekend, banking holidays), **hijri_period** enum, cycle_id, expected_submission_at, expected_payment_at | Generated | `expected_payment_at` is derived from the enrollment cycle |
| **sector_benchmarks** | CTX; sector × metric × period | **PK** benchmark_id | **benchmark_id**, **sector**, **geography** (KSA national), **metric_code**, **basis**, **period_end**, **value**, **unit**, **published_at** | Visible from `published_at` | `published_at` is the assumed SAMA weekly lag (05); flagged as an assumption |

### D. Data quality and derived

| Record | Class / grain | Key | Fields | Notes |
|---|---|---|---|---|
| **source_coverage** | OPS; company × source × day | (`company_id`, `source_id`, `period_end`) | **expected_coverage** dec, **received_coverage** dec, **quality_state** enum(complete, partial, delayed, missing, failed_ingest, correction_pending), complete_at, last_success_at, **available_at** | Drives the indicator state (04 §0); only dependent indicators are suspended |
| **feature_snapshots** | DER; company × product × metric × period × version | (`company_id`, `product_id`, `metric_code`, `period_end`, `grain`, `feature_version`, `as_of`) | **actual**, **unit**, **grain** enum(day, week, month, cycle), **applicability_state** (04 §0), **coverage_state**, n_source_records int, source_hash str | Replaces the weekly panel for v2; the v1 panel stays |
| **baseline_snapshots** | DER | (+ `baseline_version`) | **expected**, lower_bound, upper_bound, **method**, peer_group, lookback, n_cycles int | Records the method and sample size |
| **risk_assessments** | DEC | assessment_id | **company_id**, product_id, branch_id, **as_of**, onset_at, **change_type** (§6), **scope**, **verdict** (v1 enum kept), **risk_band** enum(low, watch, elevated, high), **confidence** enum + confidence_reason, horizon_days, **release_id** | No probability unless calibrated (none planned) |
| **evidence_items** | DEC | evidence_id | v1 fields + **assessment_id**, **source_id**, **source_record_ref** (event_ids or aggregate key + hash), **role_in_case** enum(supports, contradicts, alternative, missing), observed_at, **available_at** | The gate resolves every reference at `as_of` |
| **exposure_estimates** | DEC | (`assessment_id`, `product_id`, `horizon_days`) | **flow_at_risk_sar**, fee_basis_ref, income_at_risk_sar (null = not available), **estimate_status** | Bank income stays unavailable without a fee basis |

### E. Alerts and intervention

| Record | Key | Fields | Notes |
|---|---|---|---|
| **alerts** | alert_id | **assessment_id**, **company_id**, product_id, **episode_key** (company + product + onset week), **first_seen_at**, **last_seen_at**, **priority** dec, **priority_reason** str, **state** enum(new, acknowledged, snoozed, linked, closed), review_at, previous_alert_version | Re-processing the same data does not create a new alert (idempotent on `episode_key` + `release_id`) |
| notification_events | notification_id | as in the workbook | DEFER (in-app badge only) |
| **recommendations** | recommendation_id | **assessment_id**, **action_type** (playbook id), **evidence_refs**, **rationale**, suggested_owner, proposed_due_at, decision enum, decision_by, decided_at | The RM decides; external contact only with authorisation |
| **cases** | case_id | **company_id**, **primary_product**, **owner_id**, **status**, **opened_at**, next_review_at, closed_at, closure_reason | Closing a case ≠ an outcome |
| **case_alert_links** | (case_id, alert_id) | **linked_at**, **linked_by** | — |
| **case_tasks** | task_id | **case_id**, **assignee_id**, **action_type**, **due_at**, **status**, completed_at, completion_ref | — |
| **followups** | followup_id | **case_id**, **actor_id**, **acted_at**, customer_response, **verification_state** enum(verified, not_verifiable, pending), evidence_ref, next_review_at | "No reply" ≠ retained |
| opportunities | opportunity_id | as in the workbook | D: one type |

### F. Outcomes and evaluation

| Record | Key | Fields | Notes |
|---|---|---|---|
| **relationship_outcomes** | outcome_id | **company_id**, **product_id** (or `relationship`), branch_id, **event_type** enum(product_moved_full, product_moved_partial, payer_lost, relationship_lost, recovered, no_event), **effective_at**, **confirmed_at**, evidence_ref, **observed_through**, **label_state** enum(confirmed_positive, complete_window_negative, unknown), **available_at** (= `confirmed_at`) | Hidden truth copy ⛔ plus a time-gated visible copy |
| **evaluation_runs** | eval_id | **release_id**, **train_cutoff**, **eval_window**, **cohort**, **data_origin** enum(synthetic_v1, synthetic_v2, real), eligible_events, verified_cases, unknown_cases, **metrics_ref** | Unknowns are reported in their own denominator |
| **simulation_scenarios** ⛔ | scenario_instance_id | See 06 §3 | — |

### G. Governance and operations

| Record | Fields | Notes |
|---|---|---|
| access_grants | as in the workbook | Stub: RM sees only their portfolio in the UI (D) |
| **audit_events** | **audit_id**, **actor_id**, **action**, **object_type**, **object_id**, **occurred_at**, previous_ref, new_ref | Append-only; includes evidence views |
| **decision_releases** | **release_id**, **feature_version**, **model_version** (detector + LLM tag), **thresholds_version**, **playbook_version**, **active_from**, approved_by, previous_release, **code_commit** | Stamped on every assessment and alert |
| **pipeline_runs** | **run_id**, **source_id**, **batch_key**, **data_version**, **started_at**, finished_at, **status**, error_ref, **last_good_as_of** | Re-running a batch key is a no-op |

## 5. Integrity mechanics

| Requirement | Mechanism | Test |
|---|---|---|
| Idempotent ingestion | Unique (`source_id`, `source_record_id`, `version`); a re-sent file yields the same keys and is dropped as an exact duplicate | Ingest the same batch twice → identical row counts, balances, alerts and tasks |
| Corrections | A new version with `supersedes_event_id`; `asof_view` shows the version known at T | Replay before and after a correction → the old decision is reproducible and the new one is explained |
| Reversals and refunds | `status = reversed` + `original_ref`; refunds are separate merchant event rows | Net sales and net flows match hand-computed fixtures |
| No double counting of settlements | Sales indicators read `merchant_events`; ledger settlement credits carry `purpose = settlement_credit` and are excluded from `third_party_local_in_sar` | Σ sales ≠ Σ (sales + settlements) fixture |
| Payroll submission ≠ execution | Headers vs items; `paid_employees_n` from executed items only | Rejected-file scenario: submissions are normal, paid count falls |
| Own vs third-party | `purpose` from `accounts` (own STC) and `counterparty_ownership` (verified at T) | An unverified external counterparty is never counted as own-external |
| Currency | `amount_orig`, `currency`, `fx_rate`, `amount_sar`; non-SAR is valid (v1 quarantined it) | FX recompute test |

## 6. Change classification (proposed `change_type`; v1 `verdict` kept)

| change_type | Maps to v1 verdict | Example evidence |
|---|---|---|
| seasonal | seasonal | Calendar explains the deviation; peers move too |
| business_contraction | contraction | Sales, vendor payments and payroll fall together; retention ratio stable |
| growth_or_restructuring | seasonal / inconclusive | Branch opened; channel mix changes |
| channel_shift_within_bank | (new → seasonal-like "no action") | POS down, e-commerce/QR up at this bank; portal → API |
| internal_reallocation | (new) | Own-STC transfers explain a balance drop |
| product_decline | deterioration (`single_product`) | One product falls; others stable |
| multi_product_decline | deterioration (`multi_product`) | — |
| possible_relationship_deterioration | deterioration (`relationship_wide`) | Verified own-external outflows rise; payers lost; payroll branch moved |
| bank_operational_issue | inconclusive (+ operations task) | Incident or late settlements across many companies |
| data_issue | inconclusive (no alert to the RM; routed to the data owner) | Source coverage missing or partial |
| inconclusive | inconclusive | Evidence below threshold or conflicting |

## 7. Entity relationship diagram (logical)

```mermaid
erDiagram
  company_history ||--o{ company_history : "parent_company_id"
  company_history ||--o{ branches : has
  company_history ||--o{ accounts : owns
  company_history ||--o{ portfolio_assignments : "assigned in period"
  company_history ||--o{ product_enrollments : enrolls
  products ||--o{ product_enrollments : "of"
  branches ||--o{ terminals : hosts
  branches ||--o{ accounts : "optional"
  accounts ||--o{ ledger_events : posts
  accounts ||--o{ daily_balances : "closes daily"
  accounts ||--o{ virtual_account_links : parents
  counterparty_ownership ||--o{ ledger_events : "classifies counterparty"
  batch_headers ||--o{ batch_items : contains
  batch_items ||--o| ledger_events : "executes as"
  terminals ||--o{ merchant_events : records
  settlements ||--o{ merchant_events : settles
  settlements ||--|| ledger_events : "credits via"
  service_incidents ||--o{ settlements : delays
  company_history ||--o{ service_cases : raises
  company_history ||--o{ crm_interactions : has
  company_history ||--o{ company_events : documents
  company_history ||--o{ channel_events : uses
  company_history ||--o{ facilities : holds
  sources ||--o{ source_coverage : "expected for"
  company_history ||--o{ source_coverage : "covered for"
  company_history ||--o{ feature_snapshots : measured
  feature_snapshots ||--|| baseline_snapshots : "compared with"
  feature_snapshots }o--|| risk_assessments : feed
  risk_assessments ||--o{ evidence_items : "supported by"
  risk_assessments ||--o{ exposure_estimates : sizes
  risk_assessments ||--o| alerts : raises
  decision_releases ||--o{ risk_assessments : versions
  alerts }o--o{ cases : "case_alert_links"
  cases ||--o{ case_tasks : has
  cases ||--o{ followups : has
  risk_assessments ||--o{ recommendations : proposes
  company_history ||--o{ relationship_outcomes : "outcome of"
  simulation_scenarios ||--o{ relationship_outcomes : "generates (hidden)"
  decision_releases ||--o{ evaluation_runs : evaluated
```

## 8. Lineage

`simulation_scenarios` (hidden) → generator latents → visible RAW/CTX (with `available_at` lag and coverage gaps) → validation (`pipeline_runs`) → `asof_view(T)` → `feature_snapshots` (with `source_hash` and `n_source_records`) → `baseline_snapshots` → detectors → `risk_assessments` + `evidence_items` (`source_record_ref`) → agent report (gate resolves refs) → `alerts` / `recommendations` → `cases` / `followups` → `relationship_outcomes` (published at `confirmed_at`) → `evaluation_runs` (join hidden truth after prediction).
