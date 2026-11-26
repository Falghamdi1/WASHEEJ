# Generator v3: data-quality report and data dictionary

**Date:** 26 Nov 2026. **Branch:** `data-intelligence`. **All data are SYNTHETIC.** No figure measures any bank.
**Generator:** `washeej/sim/team_generator_v3.py`. **Report:** `python -m eval.dq_v3` (the tables below are its output). **Tests:** `tests/test_generator_v3.py`.
**No detection-engine output was looked at on these data** (only that the original engine runs on a small build, in the tests).

## 1. What was generated

- Nine **development** datasets, `team_v4_{pessimistic,central,optimistic}_dev{1,2,3}` (seeds 71001-71003), 1,000 customers, 48 months, start date by seed.
- Same seed, same population across regimes: only decliners differ.
- 80 decliners per dataset (8% assumption), 20 distress, 10 recovery, 20 payroll-split ("apart"), the rest healthy with benign twins.
- **Validation (72001-72003) and sealed test (73001-73004) are NOT generated.** They wait for the generator hash to be frozen.

## 2. Findings that matter (read before any detector work)

1. **The data are consistent.** The balance identity and payroll-file reconciliation hold exactly; no chronology violations; 34 loader checks pass with 2 warnings (headcount above a static count for growing firms, and the workbook's constant-per-text sentiment field, which WASHEEJ does not use).
2. **Static information does not reveal the label.** A classifier on customer attributes and products held gets AUC 0.51 (limit 0.60). Note text alone gets 0.64-0.66: notes carry some information by design.
3. **The monthly view carries essentially no pre-onset information.** An oracle over eight monthly fields finds a move before onset in 71-79% of decliners and in 73-75% of healthy customers at pseudo-onsets: it is chance.
4. **The event level carries some.** Regular payers that stopped before onset explain at least 5% of earlier collections in 10-29% of decliners against 10-14% of healthy customers; for collection pathways in the optimistic regime, up to 44% against 11%.
5. **A consequence of the approved onset definition (D1).** Onset is the day the share has fallen 15%, so anything observable before it is by definition a fall of less than 15%, smaller than monthly noise (about 29% for money in). Early detection therefore has to come from discrete events (a payer stopping, a payroll file splitting, an inquiry, a note), not from monthly totals.
6. **The regimes cap early recall.** Decliners with a precursor of at least 60 days: **0% pessimistic, 34-46% central, 63-71% optimistic.** So a 75% early60 recall is out of reach in all three regimes except by chance hits. This follows from the frozen lead ranges (0-2, 0-4 and 1-6 months); it is an assumption, not a measurement of real customers.
7. **Share with no precursor** (excluding the always-abrupt pathways) is on target for pessimistic and optimistic and a little below for central (0.23-0.30 against 0.30; about 73 customers per dataset, so about ±0.1).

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

- No separate `accounts`, `service_tickets`, `company_events` or `external_credit_events` tables: tickets, company events and credit inquiries appear only as interactions (credit inquiry can be switched off with `--no-external-credit`).
- POS is a daily total, not terminal x day.
- Availability lag applies to interactions only; transactions are visible on the day. Late (not missing) feeds are not simulated.
- Experimental items (per-user sessions, payment networks, MBD-mini calibration) are deferred.
- Calibration against Berka, UCI and SAMA series has not been run; distributions are reported, not matched.
- Money-in monthly volatility (about 0.29) is below the Berka and UCI panels (0.56-0.78 in `deliverables/phase_c`); they are not corporate bank inflows.

## 5. Report tables (generator output)

## Consistency and chronology
| Measure | team_v4_central_dev1 | team_v4_central_dev2 | team_v4_central_dev3 | team_v4_pessimistic_dev1 | team_v4_pessimistic_dev2 | team_v4_pessimistic_dev3 | team_v4_optimistic_dev1 | team_v4_optimistic_dev2 | team_v4_optimistic_dev3 |
|---|---|---|---|---|---|---|---|---|---|
| balance_identity_max_abs_error | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| negative_balances | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| payroll_files_vs_transactions_max_rel_error | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| transactions_outside_the_data_months | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| available_before_occurred | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| onset_before_driver | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| outcome_before_onset | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| validation_failures | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| validation_warnings | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |

## Distributions and diversity
| Measure | team_v4_central_dev1 | team_v4_central_dev2 | team_v4_central_dev3 | team_v4_pessimistic_dev1 | team_v4_pessimistic_dev2 | team_v4_pessimistic_dev3 | team_v4_optimistic_dev1 | team_v4_optimistic_dev2 | team_v4_optimistic_dev3 |
|---|---|---|---|---|---|---|---|---|---|
| monthly_log_inflow_change_sd_median | 0.289 | 0.298 | 0.299 | 0.29 | 0.298 | 0.299 | 0.289 | 0.298 | 0.299 |
| missing_customer_months | 112 | 103 | 103 | 112 | 103 | 103 | 112 | 103 | 103 |
| payers_per_customer_quartiles | [15, 29, 49] | [15, 28, 46] | [13, 26, 48] | [15, 29, 49] | [15, 28, 46] | [13, 26, 48] | [15, 29, 49] | [15, 28, 46] | [13, 26, 48] |
| top_payer_share_quartiles | [0.204, 0.31, 0.481] | [0.202, 0.302, 0.437] | [0.199, 0.298, 0.447] | [0.204, 0.31, 0.481] | [0.202, 0.302, 0.437] | [0.199, 0.298, 0.447] | [0.204, 0.31, 0.481] | [0.202, 0.302, 0.437] | [0.199, 0.298, 0.447] |
| products_per_customer | {"1": 24, "2": 201, "3": 354, "4": 272, "5": 126, "6": 23} | {"1": 24, "2": 176, "3": 365, "4": 306, "5": 101, "6": 28} | {"1": 24, "2": 184, "3": 355, "4": 289, "5": 122, "6": 26} | {"1": 24, "2": 201, "3": 354, "4": 272, "5": 126, "6": 23} | {"1": 24, "2": 176, "3": 365, "4": 306, "5": 101, "6": 28} | {"1": 24, "2": 184, "3": 355, "4": 289, "5": 122, "6": 26} | {"1": 24, "2": 201, "3": 354, "4": 272, "5": 126, "6": 23} | {"1": 24, "2": 176, "3": 365, "4": 306, "5": 101, "6": 28} | {"1": 24, "2": 184, "3": 355, "4": 289, "5": 122, "6": 26} |
| sectors | {"healthcare": 125, "food_restaurants": 121, "technology": 119, "retail": 118, "real_estate": 114, "logistics": 112, "construction": 107, "wholesale": 93, "manufacturing": 91} | {"healthcare": 138, "retail": 116, "food_restaurants": 114, "manufacturing": 112, "construction": 108, "logistics": 107, "technology": 105, "wholesale": 104, "real_estate": 96} | {"healthcare": 132, "construction": 126, "real_estate": 112, "retail": 111, "manufacturing": 110, "food_restaurants": 110, "wholesale": 105, "technology": 103, "logistics": 91} | {"healthcare": 125, "food_restaurants": 121, "technology": 119, "retail": 118, "real_estate": 114, "logistics": 112, "construction": 107, "wholesale": 93, "manufacturing": 91} | {"healthcare": 138, "retail": 116, "food_restaurants": 114, "manufacturing": 112, "construction": 108, "logistics": 107, "technology": 105, "wholesale": 104, "real_estate": 96} | {"healthcare": 132, "construction": 126, "real_estate": 112, "retail": 111, "manufacturing": 110, "food_restaurants": 110, "wholesale": 105, "technology": 103, "logistics": 91} | {"healthcare": 125, "food_restaurants": 121, "technology": 119, "retail": 118, "real_estate": 114, "logistics": 112, "construction": 107, "wholesale": 93, "manufacturing": 91} | {"healthcare": 138, "retail": 116, "food_restaurants": 114, "manufacturing": 112, "construction": 108, "logistics": 107, "technology": 105, "wholesale": 104, "real_estate": 96} | {"healthcare": 132, "construction": 126, "real_estate": 112, "retail": 111, "manufacturing": 110, "food_restaurants": 110, "wholesale": 105, "technology": 103, "logistics": 91} |
| sizes | {"small": 436, "medium": 256, "micro": 217, "large": 91} | {"small": 431, "medium": 246, "micro": 237, "large": 86} | {"small": 398, "micro": 266, "medium": 241, "large": 95} | {"small": 436, "medium": 256, "micro": 217, "large": 91} | {"small": 431, "medium": 246, "micro": 237, "large": 86} | {"small": 398, "micro": 266, "medium": 241, "large": 95} | {"small": 436, "medium": 256, "micro": 217, "large": 91} | {"small": 431, "medium": 246, "micro": 237, "large": 86} | {"small": 398, "micro": 266, "medium": 241, "large": 95} |
| min_sector_by_size_cell | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| within_customer_cv_of_amount_per_item_median | 0.202 | 0.198 | 0.204 | 0.202 | 0.198 | 0.204 | 0.202 | 0.198 | 0.204 |

## Scenario coverage
| Measure | team_v4_central_dev1 | team_v4_central_dev2 | team_v4_central_dev3 | team_v4_pessimistic_dev1 | team_v4_pessimistic_dev2 | team_v4_pessimistic_dev3 | team_v4_optimistic_dev1 | team_v4_optimistic_dev2 | team_v4_optimistic_dev3 |
|---|---|---|---|---|---|---|---|---|---|
| roles | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "distress": 20, "apart": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "distress": 20, "apart": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "distress": 20, "apart": 20, "recovery": 10} | {"healthy": 870, "decline": 80, "apart": 20, "distress": 20, "recovery": 10} |
| with_a_second_pattern | 246 | 257 | 246 | 246 | 257 | 246 | 246 | 257 | 246 |

Scenario counts (first dataset): `{"A_split": 20, "H00": 376, "P01": 14, "P02": 4, "P03": 9, "P04": 11, "P05": 8, "P06": 7, "P07": 7, "P08": 6, "P09": 5, "P10": 4, "P11": 3, "P12": 2, "P13": 20, "R14": 10, "T_channel": 26, "T_churn": 66, "T_contraction": 44, "T_mgmt": 33, "T_price": 42, "T_renewal": 50, "T_restructure": 39, "T_season": 55, "T_service": 54, "T_shock": 32, "T_treasury": 53}`

## Lead-time regimes, measured
| Measure | team_v4_central_dev1 | team_v4_central_dev2 | team_v4_central_dev3 | team_v4_pessimistic_dev1 | team_v4_pessimistic_dev2 | team_v4_pessimistic_dev3 | team_v4_optimistic_dev1 | team_v4_optimistic_dev2 | team_v4_optimistic_dev3 |
|---|---|---|---|---|---|---|---|---|---|
| regime | "central" | "central" | "central" | "pessimistic" | "pessimistic" | "pessimistic" | "optimistic" | "optimistic" | "optimistic" |
| decline_n | 80 | 80 | 80 | 80 | 80 | 80 | 80 | 80 | 80 |
| latent_no_precursor_share | 0.3 | 0.362 | 0.35 | 0.425 | 0.5 | 0.5 | 0.237 | 0.225 | 0.175 |
| latent_no_precursor_share_excluding_abrupt | 0.233 | 0.292 | 0.297 | 0.37 | 0.444 | 0.459 | 0.164 | 0.139 | 0.108 |
| target_excluding_abrupt | 0.3 | 0.3 | 0.3 | 0.45 | 0.45 | 0.45 | 0.15 | 0.15 | 0.15 |
| precursor_lead_days_median | 71.0 | 66.0 | 62.0 | 37.0 | 37.0 | 33.5 | 111.0 | 102.5 | 98.0 |
| decliners_with_precursor_at_least_60_days | 0.463 | 0.338 | 0.338 | 0.0 | 0.0 | 0.0 | 0.65 | 0.625 | 0.713 |
| observed_move_before_onset_decline | 0.738 | 0.775 | 0.725 | 0.713 | 0.738 | 0.713 | 0.762 | 0.787 | 0.787 |
| observed_move_before_onset_healthy | 0.738 | 0.751 | 0.731 | 0.738 | 0.751 | 0.731 | 0.738 | 0.751 | 0.731 |
| event_payer_loss_decline | 0.2 | 0.15 | 0.2 | 0.1 | 0.113 | 0.15 | 0.287 | 0.2 | 0.237 |
| event_payer_loss_decline_collection_pathways | 0.268 | 0.167 | 0.244 | 0.073 | 0.095 | 0.146 | 0.439 | 0.262 | 0.317 |
| event_payer_loss_healthy | 0.11 | 0.102 | 0.137 | 0.11 | 0.102 | 0.137 | 0.11 | 0.102 | 0.137 |

## Shortcut tests (decline against healthy, pooled by regime)
| Measure | central | optimistic | pessimistic |
|---|---|---|---|
| n_decline | 240 | 240 | 240 |
| n_healthy | 2610 | 2610 | 2610 |
| static_attributes_auc | 0.506 | 0.506 | 0.506 |
| static_limit | 0.6 | 0.6 | 0.6 |
| note_text_only_auc | 0.653 | 0.659 | 0.642 |
| share_of_notes_after_day_25 | {"False": 0.163, "True": 0.161} | {"False": 0.163, "True": 0.16} | {"False": 0.163, "True": 0.161} |
| median_note_day_of_month | {"False": 16.0, "True": 16.0} | {"False": 16.0, "True": 16.0} | {"False": 16.0, "True": 16.0} |

