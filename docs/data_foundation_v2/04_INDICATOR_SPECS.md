# 04 · Specifications for the 21 detection indicators (proposed)

**Status:** PROPOSAL.
- **Names:** indicator names and codes follow the workbook sheet «ربط إشارات الكشف».
- **Formulas:** computed deterministically in SQL / pandas, never by the LLM.
- **Inputs:** every computation reads through `asof_view(T)` (03 §1).
- **Lead or lag:** the "Lead?" column is a **hypothesis** to be tested in Stage 2 (07 §3), not a finding.

## 0. Applicability and coverage state (every company × indicator × period)

States are evaluated in this order. The first match wins.

| State | Rule | Effect |
|---|---|---|
| `not_applicable` | The product is not eligible for this company (segment or sector rule in `products` / `product_enrollments.eligible_at` null), e.g. QR for a logistics company | Hidden from scoring; never penalised |
| `not_enabled` | Eligible but no enrollment covers the period | Shown as «غير مفعّل»; never penalised |
| `inactive` | Enrolled, but there was no usage in the last `dormancy_days` **before** the baseline window (never established) | No decline score; may feed `active_core_products_n` |
| `insufficient_history` | Enrolled for less than the minimum cycles (weekly: 8 weeks; monthly: 3 cycles; annual items: 1 year) | Value shown; baseline from peers, flagged low confidence; no alert from this indicator alone |
| `missing_source` | `source_coverage.quality_state ∈ {missing, failed_ingest}` for a source the indicator depends on | **Value null (not zero).** Only this indicator is suspended; a data task goes to the data owner |
| `partial_coverage` | `received / expected` coverage is below 0.95 or the state is `delayed` / `correction_pending` | Value computed and flagged; the detector requires corroboration |
| `observed` | Otherwise | Normal scoring (a true zero is possible) |

**Common baseline options**, chosen per indicator and benchmarked in 07:

| Code | Method |
|---|---|
| B1 | Same period last year (lag-52 / same Hijri period) |
| B2 | Pooled sector × size regression with Hijri features (the v1 `pooled_hijri`) |
| B3 | Customer rolling median ± robust MAD over the last N cycles |
| B4 | Cycle model, e.g. inter-payment interval for payers or payday per enrollment |

**Common detection options:**

| Code | Method |
|---|---|
| D1 | v1 persistent breach (6 of 8 weeks, ≥ 15%) |
| D2 | One-sided EWMA / CUSUM on log(actual / expected) |
| D3 | Count / event rule, e.g. ≥ k expected payers missing past their due date |
| D4 | Breadth: number of independent indicators in `watch` at the same time |

## 1. Specifications

**Column key for both tables:**

| Column | Meaning |
|---|---|
| Grain | Native grain → monitoring grain |
| Inputs | Required records |
| Lead? | Lead or lag hypothesis |
| Missing → | Missing-data behaviour beyond §0 |
| Evidence ref | Record ids cited in evidence |

**Liquidity and collections (1–4)**

| # | Code | Business definition | Formula (numerator / denominator) | Unit | Grain | Inputs | Applicable when | Lead? |
|---|---|---|---|---|---|---|---|---|
| 1 | `avg_operating_balance_sar` | Liquidity the company keeps across its operating accounts here | mean over days *d* in the period of Σ over operating + collection accounts of `closing_balance_sar` | SAR | account-day → week / month | daily_balances, accounts | Always (CASA) | Lead (buffer erodes before flows fall); confounded by payroll / large purchases |
| 2 | `third_party_local_in_sar` | Commercial money received from non-owned counterparties by local rails | Σ `amount_sar` where direction = credit, purpose ∈ {third_party_in, intra_bank_third_party}, rail ∈ {IPS, RTGS, INTERNAL}, status = posted; minus reversals; **excludes** settlement credits and own transfers. Also report `n_distinct_payers` | SAR (+ count) | transfer → week | ledger_events, counterparty_ownership | Company receives transfers (≥ 1 in 3 of last 6 months) | Lag (level) |
| 3 | `expected_payer_return_rate` | Share of habitual payers who paid within their usual cycle | numerator: expected payers who paid by `due + tolerance`; denominator: payers with ≥ 3 past payments whose expected next date ≤ T (**not-yet-due payers excluded**) | ratio 0–1 | payer cycle → week | ledger_events, calendar | ≥ 3 habitual payers | **Lead (main candidate)** |
| 4 | `active_virtual_accounts_n` | Virtual accounts that received collections in the period | count distinct `virtual_account_id` with ≥ 1 credit in the period / linked VAs | count (+ ratio) | VA-credit → month | virtual_account_links, ledger_events | VA product enrolled | Lead (payer subset moves) |

**Payments, payroll and bulk (5–7)**

| # | Code | Business definition | Formula (numerator / denominator) | Unit | Grain | Inputs | Applicable when | Lead? |
|---|---|---|---|---|---|---|---|---|
| 5 | `local_vendor_out_sar` | Supplier and third-party payments the company settles here | Σ debit purpose = vendor_out, rail ∈ {IPS, RTGS, INTERNAL}, posted, net of reversals; also `n_recurring_payees_paid` | SAR (+ count) | transfer → week / month | ledger_events, counterparty_ownership | Has recurring payees | Lag; tells contraction from migration |
| 6 | `paid_employees_n` | Employees actually paid through this bank this cycle, by branch | count distinct `recipient_token` in batch_items with status = executed, product PAYROLL, cycle *c*; by branch and total. Separate fields: `files_submitted_n`, `files_expected_n`, `submission_delay_days` | count | beneficiary item → payroll cycle | batch_headers, batch_items, calendar | PAYROLL enrolled | **Lead (branch-level file missing / late)** |
| 7 | `paid_bulk_beneficiaries_n` | Beneficiaries paid through bulk payments | Same as 6 for product BULK; plus executed value | count, SAR | item → month | batch_*, channel_events | BULK enrolled | Lag / lead mixed |

**Merchant collections (8–10)**

| # | Code | Business definition | Formula (numerator / denominator) | Unit | Grain | Inputs | Applicable when | Lead? |
|---|---|---|---|---|---|---|---|---|
| 8 | `pos_net_sales_sar` | Net card sales at the company's terminals | Σ sale − refund − chargeback − reversal (`acceptance_channel = pos`), by branch / terminal; plus `active_terminals_n` / `installed_terminals_n` | SAR (+ ratio) | terminal-day → week | merchant_events, terminals, settlements (check only) | POS enrolled | **Terminal silence = lead**; total = lag |
| 9 | `ecom_net_sales_sar` | Net sales through the bank's gateway | As 8 for channel = ecom; `checkout_success_rate` = sale / (sale + failed_auth) | SAR, ratio | gateway-day → week | merchant_events | ECOM enrolled | Lag; compensation check for 8 |
| 10 | `qr_collection_sar` | QR-accepted collections | As 8 for `payment_method = qr` (any channel). Deduplicated by event_id, not double-counted in 8 | SAR | terminal-day → week | merchant_events | QR enrolled | Lag |

**Own-account movements, international and biller payments (11–14)**

| # | Code | Business definition | Formula (numerator / denominator) | Unit | Grain | Inputs | Applicable when | Lead? |
|---|---|---|---|---|---|---|---|---|
| 11 | `own_stc_transfer_sar` | Money moved between the company's own accounts at STC Bank | Σ debit legs purpose = own_stc (matched pair) | SAR | transfer pair → week | ledger_events, accounts | ≥ 2 accounts | **Explanatory (not a decline signal):** neutralises balance drops |
| 12 | `verified_own_external_out_sar` | Outflows to the company's **verified** own accounts at other banks | Σ debit purpose = own_external_out where `counterparty_ownership.verified_at ≤ T`. **Ratio:** ÷ (indicator 2 + 8 + 9 + 10 net collections) = *retention leakage ratio* | SAR, ratio | transfer → week / month | ledger_events, counterparty_ownership | Always computable; zero when no verified tokens | **Lead (main candidate)** |
| 13 | `swift_out_payments_n` | International payments sent | count of SWIFT debits, by corridor (currency) | count | transfer → month | ledger_events, calendar | ≥ 4 SWIFT payments in the last 12 months | Lag |
| 14 | `recurring_billers_paid_n` | Recurring SADAD / MOI billers paid on time | count of billers with expected payment due ≤ T that were paid / billers due | count, ratio | biller payment → month | ledger_events (rail SADAD / MOI), calendar | Has recurring billers | Lead (weak) |

**Products, channels and financing (15–17)**

| # | Code | Business definition | Formula (numerator / denominator) | Unit | Grain | Inputs | Applicable when | Lead? |
|---|---|---|---|---|---|---|---|---|
| 15 | `active_core_products_n` | Enrolled products used within their own cycle | count of enrollments with usage in the last `cycle × k` (k = 2) / enrolled products; flag the product most used by value | count, ratio | enrollment → month | product_enrollments, feature_snapshots | Always | Lag |
| 16 | `productive_channel_days_n` | Days with a successful execution in any digital channel | count of days with ≥ 1 execute = success (all channels), plus mix by channel | days | channel-day → month | channel_events, batch_headers | Uses digital channels | Mixed; tells channel shift from decline |
| 17 | `facility_renewals_due_n` | Eligible facilities maturing within the horizon | count of facilities with `maturity_at` in [T, T + 90d]; plus utilisation = drawn / limit | count, ratio | snapshot → month | facilities, product_enrollments | Facility held | Context / priority (not a decline signal) |

**Service, pricing and relationship context (18–21)**

| # | Code | Business definition | Formula (numerator / denominator) | Unit | Grain | Inputs | Applicable when | Lead? |
|---|---|---|---|---|---|---|---|---|
| 18 | `late_settlement_rate` | Share of settlements credited after the agreed time | late settlements / settlements due in the period; flag whether an incident covers them | ratio | settlement → week | settlements, service_incidents, service_cases | POS / ECOM enrolled | **Lead (service problem precedes decline)** |
| 19 | `fee_rate_by_service` | Effective fee per comparable transaction | Σ fee_sar / Σ basis (mix-adjusted) by product | % or SAR / txn | fee → month | fee_events, product_enrollments | Fees posted | Context only (D-tier) |
| 20 | `open_repeat_cases_n` | Open service cases repeating a topic | count of tickets open at T with a prior ticket on the same topic within 90 days | count | ticket state → week | service_cases, crm_interactions | Always | **Lead** |
| 21 | `overdue_client_requests_n` | Client requests past their due date with no bank response | count of requests where `due_at < T` and responded_at null (or > due) | count | request → week | crm_interactions, portfolio_assignments | Always | Lead |

**Detection design (part 1: indicators 1–11)**

| # | Missing → | Baseline | Detection | Windows | Known limitations | Validation tests | Evidence ref |
|---|---|---|---|---|---|---|---|
| 1 | Days with balances missing are excluded; < 80% of days → `partial_coverage` | B3 + B1; adjust for known payroll day | D2 on log ratio; a watch only if it persists ≥ 3 weeks and is not explained by #11 | 4w / 13w | Large one-off purchases; cash pooling | Δ balance reconciles with the ledger; an own-STC transfer leaves the company total unchanged | account_id + dates |
| 2 | — | B2 (v1) and B1 | D1 (v1) and D2 | 8w | Settlement mislabelled as transfer (guarded by purpose) | Fixture: a settlement credit is not counted | payment_ref list |
| 3 | Payers with a gap in the source period are excluded | B4 per payer (median interval, MAD) | D3: expected-payer return rate below its baseline band; or ≥ 2 top-10 payers overdue | 4w / 8w | Irregular B2B payers; long contracts | Not-yet-due payers never count as missing (workbook acceptance test) | payer tokens + last payment refs |
| 4 | — | B3 | D3 (a VA silent past its cycle) | 8w | VA re-linking | A re-linked VA is not counted as lost | VA ids |
| 5 | — | B2, B1 | D1 / D2 + compared with 2 and 8 | 8w | Project ends (see company_events) | Vendor vs government separated | payment_refs |
| 6 | Payroll source missing → suspend 6 only | B4 (payday per enrollment) + B3 on count by branch | D3: a branch file not received by `expected_submission_at` + cut-off; executed count below band. **No alert before the payday is due** | per cycle | Headcount change legitimately; Mudad not visible | Submitted vs executed are counted separately; "late" never flagged before due | batch_id, item ids |
| 7 | — | B3 | D2 | monthly | Batching changes (files merged) | A merged file keeps beneficiary counts equal | batch_ids |
| 8 | Acquiring source missing → suspend 8 / 9 / 10 only | B2 (sector Hijri) by branch + B1 | D3 terminal silence (k expected-active days); D2 on branch totals | daily / 4w | Terminal swaps | A swap (remove + install same day) is not silence; a sale counted once after settlement | terminal-day event_ids |
| 9 | — | B2 | D2; **compensation test against 8** | 4w | Gateway outages | POS ↓ and ECOM ↑ ⇒ `channel_shift_within_bank` | event_ids |
| 10 | — | B3 | D2 | 4w | Static vs dynamic QR coding | QR is not double-counted in POS totals | event_ids |
| 11 | — | — | Used as counter-evidence only | — | — | Both legs present | payment_ref |

**Detection design (part 2: indicators 12–21)**

| # | Missing → | Baseline | Detection | Windows | Known limitations | Validation tests | Evidence ref |
|---|---|---|---|---|---|---|---|
| 12 | Unverified external flows are reported separately as `unknown_external_out_sar` (never as "own") | B3 on the ratio | D2 on the leakage ratio | 4w / 13w | **Ownership evidence is an STC assumption** (beneficiary-name match); a routine pooling sweep is normal | An unverified token is never counted; a token verified later doesn't change earlier features | payment_refs + `ownership.evidence_ref` |
| 13 | — | B1 (import seasons) | D3 (a corridor silent beyond its cycle) | quarter | Low volume → low power | — | payment_refs |
| 14 | — | B4 | D3 | monthly | Annual fees | Not-due billers excluded | payment_refs |
| 15 | Per-product states inherited | — | Change in count; product-specific flags | monthly | Seasonal products | A non-enabled product never lowers the score | enrollment_ids |
| 16 | Channel source missing → suspend 16 | B3 | Mix shift vs total (total stable + mix change ⇒ channel shift) | 4w | Logins ≠ activity | portal → API migration ≠ decline | channel_event_ids |
| 17 | — | — | Rule: maturity within 90d | — | — | — | facility_id |
| 18 | — | B3 + cross-company incident check | D3; with ≥ N companies affected ⇒ `bank_operational_issue` | 2w / 4w | — | A settlement delay inside an incident window is attributed to the incident | settlement_ids, incident_id |
| 19 | — | B3 mix-adjusted | Context flag on a rise > tariff change | quarter | Contract pricing unknown | Mix adjustment fixture | fee_ids |
| 20 | — | B3 | D3 (≥ 2 open repeats) | 4w | Ticket topics noisy | A ticket created after the alert is not visible at alert time | ticket_ids |
| 21 | — | — | D3 | 2w | CRM discipline varies | — | interaction_ids |

## 2. Composite signals (proposed)

- **Breadth (D4):** the number of *independent* indicator families in `watch` at T.

| Family | Indicators |
|---|---|
| Collections | 2, 3, 4, 8, 9, 10 |
| Payments | 5, 13, 14 |
| Payroll / bulk | 6, 7 |
| Liquidity / retention | 1, 12 |
| Service | 18, 20, 21 |
| Product / channel | 15, 16 |

- **Compensation rules** (lower the risk): use indicators 9 / 10 against 8, 11 against 1, 16 against 6 / 7, and `company_events` against all.
- **Risk band** (ordinal, no probability):
  - `watch` = one family in watch, uncompensated.
  - `elevated` = ≥ 2 families, or a lead indicator (3 / 6 / 12) persistent.
  - `high` = ≥ 3 families, or 12 rising together with 3 or 6.
  - The exact rule is to be tuned on dev only and frozen before validation.
