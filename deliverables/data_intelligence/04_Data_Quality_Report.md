# Generator v3: data-quality report and data dictionary

**Update, 26 Nov 2026:** sections 1-7 describe generator **v3.0**, which had a cash-model flaw. The current generator is **v3.1**; see section 8.

**Date:** 26 Nov 2026. **Branch:** `data-intelligence`. **All data are SYNTHETIC.** No figure measures any bank.
**Generator:** `washeej/sim/team_generator_v3.py`. **Report:** `python -m eval.dq_v3` (the tables below are its output). **Tests:** `tests/test_generator_v3.py`.
**No detection-engine output was looked at on these data** (only that the original engine runs on a small build, in the tests).

## 1. What was generated

- Twelve **development** datasets, `team_v4_{pessimistic,central,optimistic,favourable}_dev{1,2,3}` (seeds 71001-71003), 1,000 customers, 48 months, start date by seed. `favourable` was added on 26 Nov (user decision, before any detector run on v3).
- Same seed, same population across regimes: only decliners differ.
- 80 decliners per dataset (8% assumption), 20 distress, 10 recovery, 20 payroll-split ("apart"), the rest healthy with benign twins.
- The generator is frozen (`05_Generator_Freeze.md`). The sealed test (73001-73004) is NOT generated; validation is covered in section 7.

## 2. Findings that matter (read before any detector work)

1. **The data are consistent.** The balance identity and payroll-file reconciliation hold exactly; no chronology violations; 34 loader checks pass with 2 warnings (headcount above a static count for growing firms, and the workbook's constant-per-text sentiment field, which WASHEEJ does not use).
2. **No shortcut found by these tests.** A classifier on customer attributes and products held gets AUC 0.51 (limit 0.60). No kind of note occurs in one role only. Note text **before onset** gives AUC 0.54 (pessimistic), 0.57 (central), 0.60 (optimistic) and 0.59 (favourable): weak information, rising from pessimistic to optimistic and then flat.
   - A first build had note kinds that only decliners, or only healthy customers, could produce. It was fixed before this report, and a test now covers every kind.
3. **The monthly view carries almost no pre-onset information.** An oracle over eight monthly fields finds a move before onset in 69-84% of decliners and 74-75% of healthy customers at pseudo-onsets. In the three original regimes that is chance; in the favourable regime it is 80-84%, a few points above chance.
4. **The declines are visible after onset.** In onset to onset+3 months the same oracle finds a move in 95-99% of decliners against 67-69% of healthy customers. The mechanisms reach the monthly view; they reach it late.
5. **The event level carries some pre-onset information.** Regular payers that stopped before onset explain at least 5% of earlier collections in 10-30% of decliners against 10-14% of healthy customers; for collection pathways, up to 44% against 11% (optimistic and favourable).
6. **A consequence of the approved onset definition (D1).** Onset is the day the share has fallen 15%, so anything observable before it is a fall of less than 15%, smaller than monthly noise (about 29% for money in). Early detection has to come from discrete events (a payer stopping, a payroll file splitting, an inquiry, a note).
7. **The regime numbers decide whether 75% is possible at all.** Decliners with a precursor of at least 60 days: 0% (pessimistic), 34-46% (central), 63-71% (optimistic), **83-85% (favourable)**; at least 90 days: 0%, 19-24%, 45-54%, 66-78%. These follow from the chosen lead ranges (10-60, 10-120, 30-180, 60-240 days); they are inputs, not findings about real customers.
   - Only the favourable regime allows 75% early recall **in timing**. With monthly snapshots a warning usually needs more than 60 days of precursor, so the practical room is nearer the 90-day row.
   - Timing is not visibility: a precursor is still a share loss below 15%, spread over a longer period. A miss of 75% on favourable data would point at what is observable (or at the detector), not at lead time.
8. **Share with no precursor** (excluding the two always-abrupt pathways) is on target for pessimistic, optimistic and favourable (0.08 against 0.10) and a little below for central (0.23-0.30 against 0.30; about 73 customers per dataset, so about ±0.1). Including abrupt pathways it is 15-18% in the favourable regime.

## 3. Data dictionary and generation logic

| Output | Fields | Generation logic (assumptions) |
|---|---|---|
| `events/transactions` | date, available_at, flow, direction, counterparty_id, count, amount, is_own_account | Counterparty x day grain. Collections: Pareto payer pool (3-120 payers), monthly, biweekly or weekly; about 14% of payers leave a year (80% replaced). POS and e-commerce: daily settlements. Suppliers: Pareto payee pool. Payroll: one row per branch file. Tax: 4% of the last quarter's activity. Own-account transfers: a usual share (4x for multi-banked), plus treasury twins and leakage. Facility draw and repayment. Month-end sweep above a cap, and a top-up if the balance would go negative |
| `events/balances` | date, opening_balance, eod_balance | Cumulative sum of all flows (identity holds exactly) |
| `events/payroll_files` | branch, cycle, due_date, submitted_at, beneficiaries, amount, rejected_items | Headcount random walk x salary; cycles paid inside their own month; 3% late (30% more while moving); branches move one after another |
| `events/facility_events` | event, date, available_at | Early repayment (refinancing) or renewal (benign twin) |
| `events/interactions` | type, Arabic text, channel, occurred_at, available_at, status | Shared base rates for every customer plus precursor and twin notes; 85% recorded; recording lag (geometric, at most 30 days). Texts are the G2 templates |
| `events/coverage`, `public/data_coverage` | month status | `T_feed` pattern: 1-3 missing months |
| `public/monthly` (team schema) | 23 columns | Derived from the events: balances (mean and last day), money in = collections + POS + e-commerce, money out = suppliers + payroll + tax + own-account + fees, counts = counts of items, payroll = beneficiaries and amount, own-account transfers, facility and DPD, logins, users, failed transactions, bank revenue (formula). Missing months are zeroed and marked |
| `public/customers`, `products`, `events` | team schema | `employees_count` is the headcount in the FIRST month (no future data; the older leak K3 is gone) |
| `hidden/v3_truth_hidden` | role, scenario, second pattern, regime, has_footprint, lead_days_planned, severity, driver_at, footprint_start_at, onset_at, legacy_onset_month, outcome_at, outcome_confirmed_at, recovery_at | Latent; evaluation only |
| `hidden/truth_hidden` | team contract | `change_onset_month` is the primary onset month (decline and distress) |

**Pathways.** P01-P12 decline, P13 distress, R14 recovery below 15%, A_split payroll split, 11 healthy twins plus H00 (see the scenario counts below and the code's `DECLINE` and `TWINS` tables).

**Harness.** `eval/early_eval.py --groups v4 --onset primary|legacy` takes roles from what happened to each customer and computes calendar-day leads from `onset_at`.

## 4. Not built (deviations from the approved design)

**Settled before the freeze** (`05_Generator_Freeze.md`): validation and test have their own later calendars, and the test-only variants are built.

**Other deviations:**

- No separate `accounts`, `service_tickets`, `company_events` or `external_credit_events` tables: tickets, company events and credit inquiries appear only as interactions (credit inquiry can be switched off with `--no-external-credit`).
- POS is a daily total, not terminal x day.
- Availability lag applies to interactions only; transactions are visible on the day. Late (not missing) feeds are not simulated.
- Experimental items (per-user sessions, payment networks, MBD-mini calibration) are deferred.
- Calibration against Berka, UCI and SAMA series has not been run; distributions are reported, not matched.
- Money-in monthly volatility (about 0.29) is below the Berka and UCI panels (0.56-0.78 in `deliverables/phase_c`); they are not corporate bank inflows.

## 5. Rules for Phase 4 on these data

- For one seed, the four regime datasets share every healthy customer and every ID. Never train on one regime and validate on another, never pool regimes as extra data, and treat leave-one-dataset-out across regimes as leakage.
- Compare the original engine and any candidate on the same datasets; never compare v3 numbers with G2 numbers.
- Report every result per regime, under the primary and the legacy onset.

## 6. Report tables (generator output)

## Consistency and chronology
| Measure | team_v4_favourable_dev1 | team_v4_favourable_dev2 | team_v4_favourable_dev3 | team_v4_optimistic_dev1 | team_v4_optimistic_dev2 | team_v4_optimistic_dev3 | team_v4_central_dev1 | team_v4_central_dev2 | team_v4_central_dev3 | team_v4_pessimistic_dev1 | team_v4_pessimistic_dev2 | team_v4_pessimistic_dev3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| balance_identity_max_abs_error | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| negative_balances | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| payroll_files_vs_transactions_max_rel_error | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| transactions_outside_the_data_months | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| available_before_occurred | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| onset_before_driver | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| outcome_before_onset | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| validation_failures | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| validation_warnings | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |

## Distributions and diversity
| Measure | team_v4_favourable_dev1 | team_v4_favourable_dev2 | team_v4_favourable_dev3 | team_v4_optimistic_dev1 | team_v4_optimistic_dev2 | team_v4_optimistic_dev3 | team_v4_central_dev1 | team_v4_central_dev2 | team_v4_central_dev3 | team_v4_pessimistic_dev1 | team_v4_pessimistic_dev2 | team_v4_pessimistic_dev3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| monthly_log_inflow_change_sd_median | 0.289 | 0.298 | 0.299 | 0.289 | 0.298 | 0.299 | 0.289 | 0.298 | 0.299 | 0.29 | 0.298 | 0.299 |
| missing_customer_months | 112 | 103 | 103 | 112 | 103 | 103 | 112 | 103 | 103 | 112 | 103 | 103 |
| payers_per_customer_quartiles | [15, 29, 49] | [15, 28, 46] | [13, 26, 48] | [15, 29, 49] | [15, 28, 46] | [13, 26, 48] | [15, 29, 49] | [15, 28, 46] | [13, 26, 48] | [15, 29, 49] | [15, 28, 46] | [13, 26, 48] |
| top_payer_share_quartiles | [0.204, 0.31, 0.481] | [0.202, 0.302, 0.437] | [0.199, 0.298, 0.447] | [0.204, 0.31, 0.481] | [0.202, 0.302, 0.437] | [0.199, 0.298, 0.447] | [0.204, 0.31, 0.481] | [0.202, 0.302, 0.437] | [0.199, 0.298, 0.447] | [0.204, 0.31, 0.481] | [0.202, 0.302, 0.437] | [0.199, 0.298, 0.447] |
| products_per_customer | {"1": 24, "2": 201, "3": 354, "4": 272, "5": 126, "6": 23} | {"1": 24, "2": 176, "3": 365, "4": 306, "5": 101, "6": 28} | {"1": 24, "2": 184, "3": 355, "4": 289, "5": 122, "6": 26} | {"1": 24, "2": 201, "3": 354, "4": 272, "5": 126, "6": 23} | {"1": 24, "2": 176, "3": 365, "4": 306, "5": 101, "6": 28} | {"1": 24, "2": 184, "3": 355, "4": 289, "5": 122, "6": 26} | {"1": 24, "2": 201, "3": 354, "4": 272, "5": 126, "6": 23} | {"1": 24, "2": 176, "3": 365, "4": 306, "5": 101, "6": 28} | {"1": 24, "2": 184, "3": 355, "4": 289, "5": 122, "6": 26} | {"1": 24, "2": 201, "3": 354, "4": 272, "5": 126, "6": 23} | {"1": 24, "2": 176, "3": 365, "4": 306, "5": 101, "6": 28} | {"1": 24, "2": 184, "3": 355, "4": 289, "5": 122, "6": 26} |
| sectors | {"healthcare": 125, "food_restaurants": 121, "technology": 119, "retail": 118, "real_estate": 114, "logistics": 112, "construction": 107, "wholesale": 93, "manufacturing": 91} | {"healthcare": 138, "retail": 116, "food_restaurants": 114, "manufacturing": 112, "construction": 108, "logistics": 107, "technology": 105, "wholesale": 104, "real_estate": 96} | {"healthcare": 132, "construction": 126, "real_estate": 112, "retail": 111, "manufacturing": 110, "food_restaurants": 110, "wholesale": 105, "technology": 103, "logistics": 91} | {"healthcare": 125, "food_restaurants": 121, "technology": 119, "retail": 118, "real_estate": 114, "logistics": 112, "construction": 107, "wholesale": 93, "manufacturing": 91} | {"healthcare": 138, "retail": 116, "food_restaurants": 114, "manufacturing": 112, "construction": 108, "logistics": 107, "technology": 105, "wholesale": 104, "real_estate": 96} | {"healthcare": 132, "construction": 126, "real_estate": 112, "retail": 111, "manufacturing": 110, "food_restaurants": 110, "wholesale": 105, "technology": 103, "logistics": 91} | {"healthcare": 125, "food_restaurants": 121, "technology": 119, "retail": 118, "real_estate": 114, "logistics": 112, "construction": 107, "wholesale": 93, "manufacturing": 91} | {"healthcare": 138, "retail": 116, "food_restaurants": 114, "manufacturing": 112, "construction": 108, "logistics": 107, "technology": 105, "wholesale": 104, "real_estate": 96} | {"healthcare": 132, "construction": 126, "real_estate": 112, "retail": 111, "manufacturing": 110, "food_restaurants": 110, "wholesale": 105, "technology": 103, "logistics": 91} | {"healthcare": 125, "food_restaurants": 121, "technology": 119, "retail": 118, "real_estate": 114, "logistics": 112, "construction": 107, "wholesale": 93, "manufacturing": 91} | {"healthcare": 138, "retail": 116, "food_restaurants": 114, "manufacturing": 112, "construction": 108, "logistics": 107, "technology": 105, "wholesale": 104, "real_estate": 96} | {"healthcare": 132, "construction": 126, "real_estate": 112, "retail": 111, "manufacturing": 110, "food_restaurants": 110, "wholesale": 105, "technology": 103, "logistics": 91} |
| sizes | {"small": 436, "medium": 256, "micro": 217, "large": 91} | {"small": 431, "medium": 246, "micro": 237, "large": 86} | {"small": 398, "micro": 266, "medium": 241, "large": 95} | {"small": 436, "medium": 256, "micro": 217, "large": 91} | {"small": 431, "medium": 246, "micro": 237, "large": 86} | {"small": 398, "micro": 266, "medium": 241, "large": 95} | {"small": 436, "medium": 256, "micro": 217, "large": 91} | {"small": 431, "medium": 246, "micro": 237, "large": 86} | {"small": 398, "micro": 266, "medium": 241, "large": 95} | {"small": 436, "medium": 256, "micro": 217, "large": 91} | {"small": 431, "medium": 246, "micro": 237, "large": 86} | {"small": 398, "micro": 266, "medium": 241, "large": 95} |
| min_sector_by_size_cell | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| within_customer_cv_of_amount_per_item_median | 0.202 | 0.198 | 0.204 | 0.202 | 0.198 | 0.204 | 0.202 | 0.198 | 0.204 | 0.202 | 0.198 | 0.204 |

## Scenario coverage
| Measure | team_v4_favourable_dev1 | team_v4_favourable_dev2 | team_v4_favourable_dev3 | team_v4_optimistic_dev1 | team_v4_optimistic_dev2 | team_v4_optimistic_dev3 | team_v4_central_dev1 | team_v4_central_dev2 | team_v4_central_dev3 | team_v4_pessimistic_dev1 | team_v4_pessimistic_dev2 | team_v4_pessimistic_dev3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| roles | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "distress": 20, "apart": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "distress": 20, "apart": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "distress": 20, "apart": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "distress": 20, "apart": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} |
| with_a_second_pattern | 246 | 257 | 246 | 246 | 257 | 246 | 246 | 257 | 246 | 246 | 257 | 246 |

Scenario counts (first dataset): `{"A_split": 20, "H00": 376, "P01": 14, "P02": 4, "P03": 9, "P04": 11, "P05": 8, "P06": 7, "P07": 7, "P08": 6, "P09": 5, "P10": 4, "P11": 3, "P12": 2, "P13": 20, "R14": 10, "T_channel": 26, "T_churn": 66, "T_contraction": 44, "T_mgmt": 33, "T_price": 42, "T_renewal": 50, "T_restructure": 39, "T_season": 55, "T_service": 54, "T_shock": 32, "T_treasury": 53}`

## Lead-time regimes, measured
| Measure | team_v4_favourable_dev1 | team_v4_favourable_dev2 | team_v4_favourable_dev3 | team_v4_optimistic_dev1 | team_v4_optimistic_dev2 | team_v4_optimistic_dev3 | team_v4_central_dev1 | team_v4_central_dev2 | team_v4_central_dev3 | team_v4_pessimistic_dev1 | team_v4_pessimistic_dev2 | team_v4_pessimistic_dev3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| regime | "favourable" | "favourable" | "favourable" | "optimistic" | "optimistic" | "optimistic" | "central" | "central" | "central" | "pessimistic" | "pessimistic" | "pessimistic" |
| decline_n | 80 | 80 | 80 | 80 | 80 | 80 | 80 | 80 | 80 | 80 | 80 | 80 |
| latent_no_precursor_share | 0.163 | 0.175 | 0.15 | 0.237 | 0.225 | 0.175 | 0.3 | 0.362 | 0.35 | 0.425 | 0.5 | 0.5 |
| latent_no_precursor_share_excluding_abrupt | 0.082 | 0.083 | 0.081 | 0.164 | 0.139 | 0.108 | 0.233 | 0.292 | 0.297 | 0.37 | 0.444 | 0.459 |
| target_excluding_abrupt | 0.1 | 0.1 | 0.1 | 0.15 | 0.15 | 0.15 | 0.3 | 0.3 | 0.3 | 0.45 | 0.45 | 0.45 |
| precursor_lead_days_median | 159.0 | 144.0 | 145.0 | 111.0 | 102.5 | 98.0 | 71.0 | 66.0 | 62.0 | 37.0 | 37.0 | 33.5 |
| decliners_with_precursor_at_least_60_days | 0.838 | 0.825 | 0.85 | 0.65 | 0.625 | 0.713 | 0.463 | 0.338 | 0.338 | 0.0 | 0.0 | 0.0 |
| decliners_with_precursor_at_least_90_days | 0.75 | 0.662 | 0.775 | 0.537 | 0.45 | 0.475 | 0.237 | 0.188 | 0.2 | 0.0 | 0.0 | 0.0 |
| observed_move_before_onset_decline | 0.812 | 0.838 | 0.8 | 0.762 | 0.825 | 0.775 | 0.738 | 0.787 | 0.713 | 0.713 | 0.762 | 0.688 |
| observed_move_before_onset_healthy | 0.752 | 0.746 | 0.743 | 0.752 | 0.746 | 0.743 | 0.752 | 0.746 | 0.743 | 0.752 | 0.746 | 0.743 |
| observed_move_after_onset_decline | 0.988 | 0.988 | 0.95 | 0.988 | 0.988 | 0.95 | 0.988 | 0.988 | 0.963 | 0.988 | 0.988 | 0.963 |
| observed_move_after_onset_healthy | 0.671 | 0.692 | 0.676 | 0.671 | 0.692 | 0.676 | 0.671 | 0.692 | 0.676 | 0.671 | 0.692 | 0.676 |
| event_payer_loss_decline | 0.287 | 0.263 | 0.3 | 0.287 | 0.2 | 0.237 | 0.2 | 0.15 | 0.2 | 0.1 | 0.113 | 0.15 |
| event_payer_loss_decline_collection_pathways | 0.439 | 0.381 | 0.439 | 0.439 | 0.262 | 0.317 | 0.268 | 0.167 | 0.244 | 0.073 | 0.095 | 0.146 |
| event_payer_loss_healthy | 0.11 | 0.102 | 0.137 | 0.11 | 0.102 | 0.137 | 0.11 | 0.102 | 0.137 | 0.11 | 0.102 | 0.137 |

## Shortcut tests (decline against healthy, pooled by regime)
| Measure | central | favourable | optimistic | pessimistic |
|---|---|---|---|---|
| n_decline | 240 | 240 | 240 | 240 |
| n_healthy | 2610 | 2610 | 2610 | 2610 |
| static_attributes_auc | 0.506 | 0.506 | 0.506 | 0.506 |
| static_limit | 0.6 | 0.6 | 0.6 | 0.6 |
| note_text_only_auc_before_onset | 0.569 | 0.593 | 0.596 | 0.543 |
| note_kinds_found_in_one_role_only | [] | [] | [] | [] |
| share_with_a_note_before_onset_by_kind_decline_vs_healthy | {"audit_statement": [0.204, 0.18], "benign_other_bank": [0.192, 0.232], "clearance": [0.05, 0.048], "costcut": [0.117, 0.136], "credit_inquiry": [0.221, 0.198], "deposit_rate": [0.163, 0.09], "disruption": [0.083, 0.11], "distress": [0.129, 0.094], "ecom": [0.083, 0.085], "expansion": [0.196, 0.169], "facility_renewal": [0.113, 0.098], "mdr": [0.117, 0.094], "mgmt": [0.113, 0.11], "minor_complaint": [0.304, 0.299], "negation": [0.146, 0.139], "payroll_offer": [0.1, 0.047], "positive": [0.396, 0.375], "price": [0.258, 0.228], "project_gap": [0.075, 0.12], "recovery_meeting": [0.042, 0.049], "routine": [0.992, 0.989], "seasonal": [0.108, 0.138], "service_fail": [0.346, 0.31], "statement": [0.233, 0.121], "treasury": [0.117, 0.115], "users_removed": [0.125, 0.073]} | {"audit_statement": [0.204, 0.18], "benign_other_bank": [0.192, 0.232], "clearance": [0.05, 0.048], "costcut": [0.117, 0.136], "credit_inquiry": [0.225, 0.198], "deposit_rate": [0.196, 0.09], "disruption": [0.083, 0.11], "distress": [0.129, 0.094], "ecom": [0.083, 0.085], "expansion": [0.192, 0.169], "facility_renewal": [0.113, 0.098], "mdr": [0.121, 0.094], "mgmt": [0.121, 0.11], "minor_complaint": [0.304, 0.299], "negation": [0.15, 0.139], "payroll_offer": [0.1, 0.047], "positive": [0.396, 0.375], "price": [0.263, 0.228], "project_gap": [0.075, 0.12], "recovery_meeting": [0.042, 0.049], "routine": [0.992, 0.989], "seasonal": [0.108, 0.138], "service_fail": [0.367, 0.31], "statement": [0.242, 0.121], "treasury": [0.113, 0.115], "users_removed": [0.138, 0.073]} | {"audit_statement": [0.204, 0.18], "benign_other_bank": [0.192, 0.232], "clearance": [0.05, 0.048], "costcut": [0.117, 0.136], "credit_inquiry": [0.225, 0.198], "deposit_rate": [0.192, 0.09], "disruption": [0.083, 0.11], "distress": [0.129, 0.094], "ecom": [0.083, 0.085], "expansion": [0.192, 0.169], "facility_renewal": [0.113, 0.098], "mdr": [0.125, 0.094], "mgmt": [0.117, 0.11], "minor_complaint": [0.304, 0.299], "negation": [0.15, 0.139], "payroll_offer": [0.104, 0.047], "positive": [0.396, 0.375], "price": [0.258, 0.228], "project_gap": [0.075, 0.12], "recovery_meeting": [0.042, 0.049], "routine": [0.992, 0.989], "seasonal": [0.104, 0.138], "service_fail": [0.362, 0.31], "statement": [0.233, 0.121], "treasury": [0.113, 0.115], "users_removed": [0.138, 0.073]} | {"audit_statement": [0.204, 0.18], "benign_other_bank": [0.192, 0.232], "clearance": [0.05, 0.048], "costcut": [0.113, 0.136], "credit_inquiry": [0.217, 0.198], "deposit_rate": [0.15, 0.09], "disruption": [0.083, 0.11], "distress": [0.129, 0.094], "ecom": [0.079, 0.085], "expansion": [0.196, 0.169], "facility_renewal": [0.117, 0.098], "mdr": [0.108, 0.094], "mgmt": [0.108, 0.11], "minor_complaint": [0.304, 0.299], "negation": [0.142, 0.139], "payroll_offer": [0.079, 0.047], "positive": [0.396, 0.375], "price": [0.25, 0.228], "project_gap": [0.075, 0.12], "recovery_meeting": [0.042, 0.049], "routine": [0.992, 0.989], "seasonal": [0.108, 0.138], "service_fail": [0.338, 0.31], "statement": [0.212, 0.121], "treasury": [0.121, 0.115], "users_removed": [0.121, 0.073]} |
| share_of_notes_after_day_25 | {"False": 0.164, "True": 0.156} | {"False": 0.164, "True": 0.159} | {"False": 0.164, "True": 0.158} | {"False": 0.164, "True": 0.155} |
| median_note_day_of_month | {"False": 16.0, "True": 16.0} | {"False": 16.0, "True": 16.0} | {"False": 16.0, "True": 16.0} | {"False": 16.0, "True": 16.0} |

## 7. Validation data (generated after the freeze, commit `8f24ec3`)

Twelve datasets, `team_v4_{regime}_val{1,2,3}`, seeds 72001-72003. No source hash duplicates any of the other manifests (76 in total). No detection engine has been run on them.

| Check | Result |
|---|---|
| Balance identity, payroll reconciliation, chronology, loader failures | 0 errors in all 12 |
| Static-attribute AUC (limit 0.60) | 0.49 |
| Pre-onset note-text AUC, pessimistic / central / optimistic / favourable | 0.54 / 0.57 / 0.58 / 0.59 |
| Note kinds found in one role only | none |
| No precursor, excluding abrupt (targets 0.45 / 0.30 / 0.15 / 0.10) | 0.48-0.58 / 0.29-0.38 / 0.16-0.18 / 0.08-0.10 |
| Decliners with a precursor of at least 60 days | 0% / 26-40% / 59-65% / 83-84% |
| Monthly move before onset, decliners vs healthy | 73-84% vs 73-76% |
| Payer loss before onset, decliners vs healthy | 8-28% vs 12-13% (up to 44% for collection pathways) |

The pessimistic and central no-precursor shares run a few points above target on these seeds (80 decliners per dataset, about ±0.1).

## 8. Generator v3.1 (current)

**Change:** surplus cash is no longer moved to the customer's own account in month-end lumps (`05_Generator_Freeze.md`, `08_v31_Realism_Targets.md`). Inflows, payroll, notes, truth and the population are identical to v3.0 (tested).

| Realism, healthy customers, 24-month window | v3.0 | v3.1 dev (central) | v3.1 validation (central) | Target |
|---|---:|---:|---:|---|
| Own-account transfer surge, ever | 51.2% | 10.4% | 9.5% | at most 15% |
| The same, two months running | 9.1% | 2.6% | 2.8% | at most 4% |
| Own transfers share of money in, median | 8.1% | 3.0% | 3.1% | at most 4% |
| Balance 25% below own level, two months | 41.3% | 40.9% | not re-printed | 31-58% |

| Check on the 12 development / 12 validation sets | Result |
|---|---|
| Balance identity, payroll reconciliation, chronology, loader failures | 0 errors |
| Static-attribute AUC (limit 0.60) | 0.51 / 0.52 |
| Pre-onset note-text AUC, pessimistic / central / optimistic / favourable | 0.54 / 0.57 / 0.60 / 0.59 (dev); 0.53 / 0.55 / 0.58 / 0.58 (validation) |
| Note kinds found in one role only | none |
| Decliners with a precursor of at least 60 days (validation) | 0-1% / 36-49% / 61-68% / 81-86% |
| Realised loss after the move vs labelled severity (central dev, medians) | collections 0.70 vs 0.69; payroll 0.84 vs 0.84; POS 0.68 vs 0.68 |
| Source-hash duplicates among 100 manifests | none |

Validation seeds are 72011-72013. No detection engine has been run on v3.1 validation data.

