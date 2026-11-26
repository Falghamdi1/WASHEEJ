# Phase 4, step 4.2: experiment register

**All data are SYNTHETIC.** Nothing here measures any bank. Protocol: `06_Phase4_Protocol.md`.
**Sections 1 to 6 were written and committed before any candidate or indicator was scored.** Development data only;
validation and test data are not read by any 4.2 script.

## 1. Dataset names

Protocol 06 section 3 names `team_v4_*` (v3.0). After the v3.1 refreeze the sets are `team_v41_{regime}_dev1-3`
(seeds 71001-71003), `..._val1-3` (72011-72013) and test seeds 73011-73014 (`05_Generator_Freeze.md`).

## 2. Development gate (fixed before any score)

Validation rule A2 allows about 13 more healthy customers per regime (0.5 points of about 2,600). A1 needs about 12 more
decliners caught 60 days early (5 points of 240). So the added warnings need roughly 50% customer-level precision; the
original engine's is about 21%.

A candidate goes to validation only if, on **held-out** central development predictions pooled over the three seeds,
against the original engine on the same customers:

| # | Requirement |
|---|---|
| G1 | At least **15** more decliners warned 60 days early |
| G2 | At most **8** more healthy customers warned (net) |
| G3 | Headline precision, with and without distress, not more than 3 points lower |
| G4 | No regime with lower early60; no pathway of 20 or more customers losing more than 10 points of within-90-days recall |
| G5 | No healthy twin gaining more than 5 points **and** 5 customers |

If nothing passes, step 4.2 stops there and no validation version is used.

## 3. Splits

- **Held out by seed.** The four regimes of one seed share their customers. For target seed *s*, anything fitted or chosen
  (model, thresholds, which rules) uses **central** data of the other two seeds only, and is then applied to seed *s* in
  every regime.

## 4. Indicators (from protocol 06 section 4; fixed before looking)

For data month *m*: only rows with `available_at` up to the last day of *m*. "Usual" = the customer's own median of months
*m*-8 to *m*-3. Public tables only. Counterparty IDs are opaque labels. Months whose feed was not received are missing,
never zero.

| Category | Indicator | Definition |
|---|---|---|
| payers | `payer_lost_n`, `payer_lost_share` | Regular payers (paid in 4 or more of months *m*-8..*m*-3) with nothing in *m*-1..*m*: count, and share of the usual collection value |
| payers | `payer_count_ratio` | Distinct payers, mean of last 2 months / usual |
| payers | `collections_ratio` | Collections, mean of last 3 months / usual, minus the same for sector peers that month |
| balances | `bal_mean_ratio` | Mean daily balance, last 2 months / usual |
| balances | `bal_min_ratio` | Lowest daily balance, last 2 months / usual monthly low |
| balances | `buffer_ratio` | (mean balance / outgoing payments), last 2 months / usual |
| payroll | `pay_benef_ratio` | Beneficiaries per cycle, last 2 / usual |
| payroll | `pay_files_ratio` | Files per cycle, last 2 / usual |
| payroll | `pay_late_excess` | Share of files submitted after the due date, last 3 cycles, minus the usual share |
| own account | `own_out_ratio`, `own_out_excess_share` | **Monthly sum** of own-account transfers, last 2 / usual; excess as a share of usual collections |
| card sales | `card_ratio` | POS plus e-commerce, last 3 / usual, minus sector peers |
| facility | `fac_early_repay` | Early repayment in the last 6 months |
| facility | `fac_renewal` | Renewal in the last 6 months (a benign explanation) |
| engagement | `logins_ratio`, `users_ratio`, `failed_ratio` | Monthly table, last 2 / usual |
| notes | `note_<intent>`, `note_other_bank` | Count in the last 4 months, read by the **product's** Arabic reader (`washeej/team/arabic.py`) |
| notes | `note_type_lender`, `note_type_user_removed`, `note_type_clearance` | Public CRM event type |

## 5. Generator artifacts found while preparing features (generator unchanged; disclosed)

| Artifact | Why it would flatter a model | Handling |
|---|---|---|
| Own-account transfers on the **last day** of a month are produced only for a leaking customer | Day of month would identify leakers exactly | Monthly sums only; no day-level features on own-account transfers |
| `early_repayment` facility events are produced only for decliners | A rule using it can never raise a false alarm | Every result using it is also reported without it |
| A replacement payer's ID carries a suffix | IDs would reveal churn replacement | IDs opaque; test: relabelling counterparties changes nothing |
| Notes and the Arabic reader are by one team | Note features are optimistic | Ablation with and without notes |

## 6. Candidates and order

1. **Visibility check** (error analysis): for decliners with a precursor of 60 days or more, how often each indicator
   crosses a healthy-quantile threshold at a month 60 days or more before onset, compared with healthy customers at the same
   threshold. Uses hidden truth for grouping only.
2. **C1 rules:** single indicators with persistence of 1 or 2 months, thresholds at healthy quantiles of the fitting seeds;
   greedy union of at most 3 rules under the G2 budget.
3. **C2 logistic hazard score** on all indicators. Label: a decliner month whose lead to `onset_at` is 60 days or more and
   inside the 9-month window. Healthy and recovery months are negatives; other decliner months are dropped. No simulator
   parameter is a label or filter.
4. **C3 boosting** (`HistGradientBoosting`), only if C2 shows signal.
5. **Hybrid / suppression:** a score only counts as a warning when at least one indicator crosses its rule threshold (a
   citable fact, A6). Separately: drop an original warning that follows a facility renewal within 6 months.

All early flags are **added to** the original warnings (3-month suppression, from month index 8). Suppression is the only
thing that removes one.

**Known dependency for 4.3:** the engine's 11 tools read only monthly data. A passing candidate needs a new event-level
tool before the agent can cite its evidence.

## 7. Results

(Filled in as runs are made; every development run is logged, including failures.)
