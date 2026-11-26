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

## 7. Results (26 Nov 2026, development data only)

**Outcome: no candidate passes the gate. Step 4.2 stops here. No validation version was used; validation data stay unscored.**

Reproduce: `python -m eval.phase4_candidates visibility | candidates | diagnostics | controls | ceiling`.

### 7.1 Visibility check (decliners with a precursor of 60 days or more; healthy threshold at the 99th percentile)

| Regime | Decliners | Best indicators: decliners crossing / healthy crossing |
|---|---:|---|
| central | 91 | payer count 5.5% / 2.5%; collections 7.7% / 3.8%; statement-request notes 15.4% / 8.6% |
| favourable | 201 | late payroll files 10.4% / 0.7%; payer count 11.4% / 2.5%; payers lost 6.5% / 1.7%; own-account transfers 11.4% / 3.7% |

The favourable late-payroll figure is inflated by an artifact found after section 5 was written: the generator raises the
chance of a late file from 3% to 33% **as soon as any payroll share is lost**. Real filing delays need not start at the
first percent.

### 7.2 Candidates, held out by seed (central; original -> candidate)

| Candidate | Decliners warned 60 days early (of 240) | Healthy warned (of about 2,600) | Precision | Within ~90 days | Gate |
|---|---|---|---|---|---|
| S0 renewal suppression only | 3 -> 3 | 330 -> 269 | 20.9% -> 23.7% | 37.5% -> 37.5% | fails G1 |
| C1 rules (all / no early repayment / no notes) | 3 -> 3 | 330 -> 330 | unchanged | unchanged | fails G1 |
| C1 rules + suppression | 3 -> 3 | 330 -> 269 | 23.7% | unchanged | fails G1 |
| C2 logistic (plain / citable) | 3 -> 3 | 330 -> 332 | 20.8% | unchanged | fails G1 |
| C2 citable + suppression | 3 -> 3 | 330 -> 271 | 23.6% | unchanged | fails G1 |
| C3 boosting (plain / citable) | 3 -> 3 | 330 -> 333 | 20.8% | unchanged | fails G1 |

- No regime gained a single early warning with any candidate.
- C1 chose **no rule**: no single indicator fits the budget of 5 new healthy customers on the fitting seeds.
- C3 was run although C2 showed no signal, which departs from section 6 point 4. It did not change the result.

### 7.3 Ablation: customer-level AUC before onset, matched windows (0.5 = no information)

Logistic score; best score in the 60-day-early window, decliners against healthy customers at pseudo-onsets.

| Indicators | central | favourable |
|---|---|---|
| all indicators | 0.530 | 0.539 |
| monthly table only | 0.518 | 0.499 |
| only payers | 0.526 | 0.517 |
| only balances | 0.495 | 0.497 |
| only payroll | 0.514 | 0.523 |
| only own_account | 0.494 | 0.468 |
| only card_sales | 0.509 | 0.508 |
| only facility | 0.500 | 0.500 |
| only engagement | 0.521 | 0.526 |
| only notes | 0.512 | 0.541 |
| without payers | 0.533 | 0.541 |
| without balances | 0.536 | 0.543 |
| without payroll | 0.532 | 0.532 |
| without own_account | 0.526 | 0.537 |
| without card_sales | 0.528 | 0.540 |
| without facility | 0.527 | 0.536 |
| without engagement | 0.524 | 0.530 |
| without notes | 0.538 | 0.536 |
| without other-lender inquiries | 0.531 | 0.538 |

With a **central-fitted** model, no data category adds usable early information: all values lie between 0.47 and 0.55.
These models cannot tell whether the favourable data contain information, because they learn from central, where most
positive months carry none. Section 7.3a answers that.

### 7.3a Ceiling: fitted on the same regime (not a candidate)

Fitted on the other two seeds of the **same** regime. Protocol 06 Q3 forbids this for a candidate, so none of it can go to
validation. Cost columns are optimistic bounds (threshold read off the held-out data): extra decliners warned 60 days early
for 8 / 26 / 130 / 260 extra healthy customers.

| Regime | Indicators | AUC | Extra decliners |
|---|---|---:|---|
| central | all | 0.530 | 0 / 0 / 4 / 6 |
| central | without late payroll files | 0.533 | 0 / 0 / 4 / 7 |
| optimistic | all | 0.572 | 1 / 1 / 5 / 10 |
| optimistic | without late payroll files | 0.559 | 1 / 1 / 5 / 9 |
| favourable | all | 0.641 | 2 / 9 / 20 / 26 |
| favourable | without late payroll files | 0.618 | 0 / 3 / 12 / 27 |

The favourable data **do** carry some early information (0.64; 0.62 without the artifact), which a candidate fitted on
central cannot use. Even so, no setting reaches the gate of 15 extra decliners for 8 extra healthy customers.

### 7.4 What more false alarms would buy

An optimistic bound (threshold read off the held-out data; logistic score).

| Extra healthy customers warned | central: extra decliners 60 days early | favourable |
|---:|---:|---:|
| 8 | 0 | 0 |
| 13 | 0 | 0 |
| 26 | 0 | 1 |
| 65 | 2 | 3 |
| 130 | 4 | 6 |
| 260 | 6 | 9 |

Even about 10 points more false alarms buys 6 (central) or 9 (favourable) of 240 decliners. Boosting does no better.

### 7.5 Controls and the reason

| Check | Result |
|---|---|
| 20 flags planted on missed decliners | 20 counted as early warnings |
| Same indicators and model, asked about 0 to 120 days **after** onset | AUC 0.96 (central and favourable) |
| Share of business already lost when a 60-day warning is due, central (n = 91) | median 2.5%, 90th percentile 5.3%; nothing lost yet for 22% |
| Same, optimistic (n = 159) and favourable (n = 201) | median 5.4% and 7.6% |

The onset is a 15% share loss. Sixty days before it, the generator has moved only a few percent, which is far inside the
ordinary month-to-month variation. This is a property of the generator's precursor assumption (a straight slide to 14.9%).
**It says nothing about how early real customers show signs.** The generator is not changed in response.

### 7.6 Renewal suppression: a gain that is flattered

Dropping an original warning that follows a facility renewal removes 61 healthy warnings in each regime and loses no
decliner. **In this generator only healthy customers ever have a renewal**, so it cannot lose one. This is a fifth artifact,
not listed in section 5 when the candidate was written. Real declining customers also renew. Treat the gain as an upper
bound and untested. It also cannot be accepted under protocol 06, which requires an early-recall gain (A1).

### 7.7 Corrections made during the runs

- The first customer-level AUC read 0.19: healthy customers had 40 months to score high and decliners about 7. Fixed with
  matched windows. No candidate flag or gate result depended on it.

### 7.8 What follows

- Early recall of 75% is not reachable on this data by any method tried. The registered candidates stay at the original
  engine's level at 60 days.
- Protocol question 4: central is limited by how little has happened 60 days ahead. Favourable holds weak information that
  one regime-agnostic candidate cannot use, and too little to pass the gate even if it could.
- The after-onset AUC of 0.96 suggests that **detection at or just after onset** could be far better than the original
  engine (37.5% within about 90 days). This is a lead, **not a result**: it is not a scored candidate, the window is not
  the protocol's, and the artifacts in section 5 may inflate it. It is a different objective and needs your decision.
- Not done: protocol 06 steps 4.3 and 4.4 (nothing to validate); step 4.5 (agent evaluation) does not depend on a candidate.
