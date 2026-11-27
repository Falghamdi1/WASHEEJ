# Phase 5: improvement results

**All data are SYNTHETIC.** Nothing here measures any bank, STC Bank or any real customer. No attrition is predicted and no
causal claim is made. Branch `data-intelligence`; the product, `main` and the demo are unchanged.

Written by `python -m eval.phase5_report` from saved result files (section 18). Date: 27 Nov 2026.

## Summary

| Question | Answer (central regime unless said) |
|---|---|
| Did richer data give a warning 60 days before onset? | **No.** In central no candidate added a single one. The after-onset candidate added 1 (validation) and 2 (test), favourable only, not tested for significance |
| Is 75% early recall reached? | **No.** Original engine: 1.2% on improved development data, where chance is 2.9% |
| Did anything improve detection? | Yes, **after** onset only. Sealed test: detected within 60 days of onset 85 -> 121 of 320, healthy warned 395 -> 405, precision (distress counted) 23.2% -> 28.7% |
| Is that improvement in the product? | No. It needs event data, a new evidence tool, a change to amendment D1 and your approval |
| Did the investigation agent improve? | No change was made. Its evaluation found weaknesses (section 14) |

## 1. Original data limitations

Source: `01_Current_Data_Gap_Analysis.md` (verified in the repository).

- **No counterparties:** money in was one number per month, so payers leaving one by one could not exist.
- **Monthly only:** no daily balances, payroll files or event timing.
- **Everything derived from one series:** counts were amount divided by a constant, so indicators were strongly correlated.
- **One scenario per customer**, a fixed 8% decline share and one 24-month calendar, so no out-of-time test.
- **Shortcuts:** onset at the **end** of the decline ramp, notes scripted at fixed offsets, healthy look-alikes for only some signals.
- Under a strict 60-day rule the original system warned 6.9% of decliners on the older seen holdout; an oracle
  allowed to use hidden scenario knowledge found a usable signal for at most about 49% (`01` section 1).

## 2. Research findings

Source: `01` sections 6 and 9, which give each reference with a link and **how much of it was read** (mostly abstracts or search
summaries).

| Finding | Evidence type |
|---|---|
| Account activity and credit-line use look abnormal about 12 months before **default** (Norden & Weber 2010) | Published, about default, not attrition |
| Transaction-account information predicts credit downgrades (Mester et al. 2007) | Published, about credit |
| Counterparty-level payment data beats aggregates (Tobback & Martens 2019) | Published, retail default |
| Partial defection matters more than full exit; service problems drive retention issues (BCG 2017) | Industry material, not peer-reviewed |
| Wage Protection System files and an open-banking account-information service exist in Saudi Arabia | Regulation; says nothing about predictive value |
| **No public study measuring the lead time of corporate attrition signals was found** | Absence of evidence |

Moving any default finding to relationship attrition is a hypothesis. It remains untested.

## 3. Data categories added, and why

Source: `02_Improved_Data_Architecture.md`; what was actually built: `04_Data_Quality_Report.md`.

| Category | Why | Added early information? (central fit, section 11) |
|---|---|---|
| Counterparty-level transactions (payers, suppliers, own-account) | Who stops paying, and where money goes | Not before onset; payers carry part of the after-onset gain |
| Daily balances | Buffer drain inside the month | Not before onset |
| Payroll files per cycle and branch | Late, split or missing files | Not before onset; files carry part of the after-onset gain |
| Facility events | Early repayment, renewal | No: each is produced for one role only (artifact), so excluded |
| Timestamped interactions with recording lag | Complaints, requests, inquiries | Not before onset |
| Digital engagement, card sales | Disengagement | Not before onset |

The favourable data hold weak early information that a central-fitted candidate cannot use (section 11.2).

**Designed but not built:** separate account, ticket, company-event and external-credit tables, terminal-level POS, late (not
missing) feeds, per-user sessions, payment networks and calibration to public panels (`04` section 4).

## 4. Improvements to the synthetic data architecture

- Event-level source of truth; the monthly table the engine reads is **derived** from it, so the engine runs unchanged.
- Two timestamps on interactions (occurred and available); replay tests for as-of features.
- Hidden truth kept physically apart; onset defined on the latent relationship share (15% lost), independent of any detector.
- Four lead-time **regimes** (pessimistic, central, optimistic, favourable). They are assumptions, not findings.
- 48 months, separate calendar periods for development, validation and test; frozen generator with a recorded hash (`05`).

## 5. New scenarios and customer behaviours

- Decline pathways P01-P12 (payer migration, top-payer loss, liquidity leakage, payroll, refinancing, card channel, service,
  price, silent disengagement, management change, abrupt exit, distress with leakage); P02 and P11 are abrupt by design.
- Distress (P13), recovery (R14), payroll split, and healthy twins: churn, contraction, treasury policy, renewal, restructuring,
  channel shift, seasonality, service trouble, price talk, management change, one-off shock, feed gap.
- About a quarter of customers carry a second pattern; sizes, sectors, payer structures and product depth vary.
- Test-only variants: two-phase and late-logistic losses, a combined pathway and changed severity.

## 6. Data-quality validation results

*Synthetic data.*

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| Static attributes alone, AUC (limit 0.60) | 0.52 | 0.52 | 0.52 | 0.52 |
| Note text before onset alone, AUC | 0.53 | 0.55 | 0.58 | 0.58 |
| Note kinds found in one role only | 0 | 0 | 0 | 0 |

Run on the 12 v3.1 validation sets. Balance identity, payroll-file reconciliation,
chronology and the loader checks passed with no failures and two known warnings (`04` sections 6 to 8).

**Artifacts found later, while building features** (generator left unchanged): renewal events only for healthy customers;
early repayment only for decliners; late payroll files jump from 3% to 33% at the first payroll loss; month-end own-account
rows only for leaking customers; payers move as whole payers and payroll as whole branches, never partially. **Passing the
shortcut tests did not mean the data had no shortcuts.**

## 7. Original versus improved data

*Synthetic data.*

| Property | Original (G2) | Improved (v3.1) |
|---|---|---|
| Grain | Customer-month and notes | Transactions, daily balances, payroll files, events |
| Months per dataset | 24 | 48 |
| Onset definition | End of the decline ramp | Day the relationship share has fallen 15% |
| Healthy: own-account transfer surge, ever (24-month window) | 11.3% | 10.4% |
| Healthy: balance 25% below own level, two months | 47.9% | 40.9% |
| Healthy: card sales 15% below, two months | 27.5% | 25.2% |

The improved data are richer and harder, not shown to be more realistic: no real corporate data were available to compare with.

## 8. Original engine, original data

*Synthetic data.*

| Data | 60-day early recall | recall within ~90 days | precision | F1 | healthy warned | false alerts per 100 customer-months | median lead, days |
|---|---|---|---|---|---|---|---|
| G2 development | 4.6% | 56.7% | 69.0% | 0.668 | 1.7% | 0.2222 | 0 (n=72) |
| G2 seen holdout | 6.9% | 59.7% | 68.5% | 0.678 | 1.7% | 0.2292 | 0 (n=107) |

## 9. Improved data: original engine, then the candidate

### 9.1 Original engine on improved development data

*Synthetic data.*

| Data | 60-day early recall | recall within ~90 days | precision | F1 | healthy warned | false alerts per 100 customer-months | median lead, days |
|---|---|---|---|---|---|---|---|
| pessimistic | 1.2% | 39.2% | 21.8% | 0.275 | 12.6% | 0.375 | 94 (n=3) |
| central | 1.2% | 37.5% | 20.9% | 0.265 | 12.6% | 0.375 | 64 (n=5) |
| optimistic | 1.7% | 37.5% | 21.0% | 0.265 | 12.6% | 0.3741 | 50 (n=8) |
| favourable | 3.3% | 36.7% | 20.6% | 0.260 | 12.6% | 0.3741 | 62 (n=15) |

- **Do not compare sections 8 and 9.1 as engine performance** (protocol 06 section 3). The onset moved earlier, the scenarios
  and shortcuts changed, and healthy shares cover 24 against 48 months. The fall is not the engine getting worse.
- Median lead is over warnings on or before onset only (n shown; very few on improved data); 0 means at onset.
- Pessimistic near or below chance is the expected result of that regime.
- The v3.0 data had a cash-model flaw: healthy customers warned 21.4% there against 12.6% on v3.1. **That is a
  generator fix, not a detection gain.**

### 9.2 After-onset candidate (NOT early warning)

A frozen logistic score on 21 event and monthly indicators, **added** to the original warnings (`10_AfterOnset_Amendment.md`).
A warning here means the relationship share has already fallen 15% or more. Each set was scored once.

**Validation** (original -> with candidate); all rules passed.

*Synthetic data.*

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| Detected within 30 days of onset | 25 -> 41 | 28 -> 39 | 35 -> 47 | 31 -> 46 |
| Detected within 60 days of onset | 63 -> 90 | 59 -> 85 | 63 -> 89 | 59 -> 87 |
| Detected within 90 days of onset | 87 -> 132 | 84 -> 129 | 84 -> 129 | 86 -> 130 |
| Same within 60 days by chance (candidate) | 3.5% | 3.5% | 3.5% | 3.5% |
| Healthy warned | 317 -> 327 | 317 -> 327 | 317 -> 327 | 318 -> 328 |
| Precision, distress counted | 20.8% -> 26.8% | 20.2% -> 26.4% | 20.1% -> 26.3% | 20.6% -> 26.8% |
| Precision, without distress | 19.0% -> 25.5% | 18.3% -> 25.1% | 18.3% -> 24.9% | 18.8% -> 25.5% |
| 60-day early warnings | 3 -> 3 | 3 -> 3 | 4 -> 4 | 7 -> 8 |

240 decliners per regime; healthy warned in central: 317 of 2610.

**Sealed test** (original -> with candidate); all rules passed. Exact McNemar p in central: 2.9e-11.

*Synthetic data.*

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| Detected within 30 days of onset | 20 -> 45 | 25 -> 52 | 30 -> 57 | 30 -> 52 |
| Detected within 60 days of onset | 79 -> 116 | 85 -> 121 | 84 -> 121 | 77 -> 114 |
| Detected within 90 days of onset | 120 -> 176 | 122 -> 175 | 114 -> 171 | 108 -> 164 |
| Same within 60 days by chance (candidate) | 4.2% | 4.2% | 4.2% | 4.2% |
| Healthy warned | 395 -> 405 | 395 -> 405 | 394 -> 404 | 394 -> 404 |
| Precision, distress counted | 22.8% -> 28.8% | 23.2% -> 28.7% | 22.1% -> 28.3% | 21.3% -> 27.6% |
| Precision, without distress | 19.4% -> 26.1% | 19.8% -> 26.0% | 18.7% -> 25.6% | 17.8% -> 24.8% |
| 60-day early warnings | 2 -> 2 | 2 -> 2 | 2 -> 2 | 5 -> 7 |

320 decliners per regime; healthy warned in central: 395 of 3480.

The four regimes are the same customers after onset, so they are not four replications.

## 10. Model and feature comparisons

### 10.1 For early warning

*Synthetic data.*

| Candidate (central, development, held out by seed) | 60-day early warnings (of 240) | healthy warned | precision | gate |
|---|---|---|---|---|
| S0 renewal suppression only | 3 -> 3 | 330 -> 269 | 23.7% | fail |
| C1 rules, all indicators | 3 -> 3 | 330 -> 330 | 20.9% | fail |
| C1 rules, no early repayment | 3 -> 3 | 330 -> 330 | 20.9% | fail |
| C1 rules, no notes | 3 -> 3 | 330 -> 330 | 20.9% | fail |
| C1 rules + suppression | 3 -> 3 | 330 -> 269 | 23.7% | fail |
| C2 logistic | 3 -> 3 | 330 -> 332 | 20.8% | fail |
| C2 logistic, hybrid (citable) | 3 -> 3 | 330 -> 332 | 20.8% | fail |
| C2 logistic hybrid + suppression | 3 -> 3 | 330 -> 271 | 23.6% | fail |
| C3 boosting | 3 -> 3 | 330 -> 333 | 20.8% | fail |
| C3 boosting, hybrid (citable) | 3 -> 3 | 330 -> 333 | 20.8% | fail |

### 10.2 For detection after onset (NOT early warning)

*Synthetic data.*

| Candidate (central, development, held out by seed) | detected within 60 days of onset (of 240) | healthy warned | precision | gate |
|---|---|---|---|---|
| add-on rules, all | 75 -> 85 | 330 -> 330 | 23.0% | fail |
| add-on rules, monthly | 75 -> 75 | 330 -> 330 | 20.9% | fail |
| add-on lr, all | 75 -> 110 | 330 -> 338 | 28.0% | pass |
| add-on lr, all (no late payroll files) | 75 -> 108 | 330 -> 338 | 28.2% | pass |
| add-on lr, monthly | 75 -> 88 | 330 -> 336 | 23.0% | fail |
| add-on hgb, all | 75 -> 136 | 330 -> 352 | 31.2% | fail |
| add-on hgb, monthly | 75 -> 84 | 330 -> 342 | 23.9% | fail |
| replace rules, all | 75 -> 123 | 330 -> 270 | 34.0% | fail |
| replace rules, monthly | 75 -> 70 | 330 -> 315 | 21.6% | fail |
| replace lr, all | 75 -> 141 | 330 -> 294 | 33.4% | fail |
| replace lr, monthly | 75 -> 81 | 330 -> 312 | 22.3% | fail |
| replace hgb, all | 75 -> 159 | 330 -> 371 | 30.2% | fail |
| replace hgb, monthly | 75 -> 91 | 330 -> 356 | 23.1% | fail |
| add-on lr, all, recorded-outcome labels | 75 -> 105 | 330 -> 336 | 27.4% | pass |
| add-on lr, all, recorded-outcome labels (no late payroll files) | 75 -> 105 | 330 -> 337 | 27.3% | pass |
| add-on lr, monthly, recorded-outcome labels | 75 -> 89 | 330 -> 339 | 23.0% | fail |
| replace lr, all, recorded-outcome labels | 75 -> 140 | 330 -> 270 | 34.4% | fail |
| replace lr, monthly, recorded-outcome labels | 75 -> 84 | 330 -> 323 | 22.3% | fail |

Several candidates were compared on the same development data, so these rows are exploratory. Only the frozen one was scored
on validation and test.

### 10.3 Against rules and detector-only baselines

*Synthetic data.*

| System (sealed test, central; NOT early warning) | detected within 60 days of onset | by chance | healthy warned | healthy customers | precision |
|---|---|---|---|---|---|
| WASHEEJ warning | 85 | 4.2% | 395 | 3480 | 23.2% |
| WASHEEJ any RM case | 166 | 15.6% | 1548 | 3480 | 12.7% |
| RM rule: money in -20% | 207 | 61.7% | 3128 | 3480 | 8.2% |
| RM rule: balance -30% | 93 | 29.8% | 1999 | 3480 | 6.3% |
| RM rule: credit (DPD>=30 or limit>=95%) | 5 | 0.1% | 11 | 3480 | 77.4% |
| RM rule: product closed | 14 | 2.4% | 219 | 3480 | 8.2% |
| RM rules combined (any of the four) | 242 | 71.1% | 3306 | 3480 | 8.9% |
| RM rule: money in -10% (sensitivity) | 291 | 89.3% | 3469 | 3480 | 9.7% |
| RM rule: money in -30% (sensitivity) | 128 | 32.5% | 2163 | 3480 | 7.6% |
| Detector only: lag12 | 191 | 45.6% | 2925 | 3480 | 8.7% |
| Detector only: level6 | 203 | 47.9% | 3140 | 3480 | 8.7% |
| Detector only: level6_sector | 209 | 46.9% | 3128 | 3480 | 8.8% |
| WASHEEJ high priority | 14 | 0.3% | 25 | 3480 | 30.7% |
| WASHEEJ warning + candidate | 121 | 4.2% | 405 | 3480 | 28.7% |

**Simple rules and detector-only baselines detect more declines**, by warning most healthy customers, and much of what they
detect is what chance gives.

### 10.4 What was not tried

- **Random forests, Cox or other survival models, XGBoost, LightGBM and CatBoost were never run.** The approved protocol
  (06 section 4) limited candidates to rules, logistic or discrete-time hazard, HistGradientBoosting and a hybrid, with no
  new libraries. The "hazard score" used is a logistic score on a windowed label, not a full survival model.
- A candidate that keeps the original's financing warnings while replacing the rest was not tried.
- No model was retuned after failing a gate.

## 11. Ablation results

### 11.1 Before onset: customer AUC of a central-fitted score (0.5 = no information)

Computed for central and favourable only.

*Synthetic data.*

| Indicators | central | favourable |
|---|---|---|
| all indicators | 0.53 | 0.539 |
| monthly table only | 0.518 | 0.499 |
| only payers | 0.526 | 0.517 |
| only balances | 0.495 | 0.497 |
| only payroll | 0.514 | 0.523 |
| only own_account | 0.494 | 0.468 |
| only card_sales | 0.509 | 0.508 |
| only facility | 0.5 | 0.5 |
| only engagement | 0.521 | 0.526 |
| only notes | 0.512 | 0.541 |
| without payers | 0.533 | 0.541 |
| without balances | 0.536 | 0.543 |
| without payroll | 0.532 | 0.532 |
| without own_account | 0.526 | 0.537 |
| without card_sales | 0.528 | 0.54 |
| without facility | 0.527 | 0.536 |
| without engagement | 0.524 | 0.53 |
| without notes | 0.538 | 0.536 |
| without other-lender inquiries | 0.531 | 0.538 |

### 11.2 Ceiling: fitted on the same regime (not a permitted candidate)

*Synthetic data.*

| Regime and indicators | AUC |
|---|---|
| central, all indicators | 0.53 |
| central, without late payroll files | 0.533 |
| optimistic, all indicators | 0.572 |
| optimistic, without late payroll files | 0.559 |
| favourable, all indicators | 0.641 |
| favourable, without late payroll files | 0.618 |

The favourable data carry some early information; a central-fitted candidate cannot use it, and no setting reached the gate.

### 11.3 After onset: add-on logistic with indicators removed (development; NOT early warning)

*Synthetic data.*

| Indicators | detected within 60 days | healthy warned | precision | gate |
|---|---|---|---|---|
| all (clean) | 105 | 336 | 27.4% | pass |
| no late payroll files | 105 | 337 | 27.3% | pass |
| no payer indicators | 98 | 339 | 25.4% | fail |
| no payer-stopping indicators | 98 | 337 | 25.3% | pass |
| no payroll-file indicators | 100 | 337 | 26.9% | pass |
| no payer-stopping, no payroll-file | 89 | 338 | 23.5% | fail |
| no balances | 105 | 338 | 27.3% | pass |
| no own-account | 103 | 337 | 27.0% | pass |
| no card sales | 105 | 337 | 27.3% | pass |
| no engagement | 105 | 337 | 27.2% | pass |
| no notes | 103 | 336 | 27.4% | pass |
| no notes, no late payroll files | 102 | 337 | 27.1% | pass |

*Synthetic data.*

| After-onset features (customer AUC, matched windows) | central |
|---|---|
| all indicators | 0.951 |
| without the two artifact indicators | 0.936 |
| also without late payroll files | 0.933 |
| monthly table only | 0.831 |

The original detects 75. **Removing both payer-stopping and payroll-file indicators cuts the development gain about in half** (105 -> 89 detected). Those two rest on the generator moving whole payers and whole branches.

## 12. Strict 30, 60 and 90-day early detection

Original engine, improved development data. **No early-warning candidate (section 10.1) raised the 60-day figure in any regime.** The after-onset candidate left central unchanged (3 -> 3 validation, 2 -> 2 test) and in favourable went from 7 to 8 (validation) and 5 to 7 (test); no significance test was run (section 9.2).

*Synthetic data.*

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| 30-day early recall | 1.2% (chance 3.4%) | 1.2% (chance 3.4%) | 2.1% (chance 3.4%) | 4.6% (chance 3.4%) |
| 60-day early recall | 1.2% (chance 2.9%) | 1.2% (chance 2.9%) | 1.7% (chance 2.9%) | 3.3% (chance 2.9%) |
| 90-day early recall | 0.8% (chance 2.6%) | 0.8% (chance 2.6%) | 0.8% (chance 2.6%) | 1.7% (chance 2.6%) |
| 60-day early recall, legacy onset | 6.7% (chance 3.2%) | 6.2% (chance 3.2%) | 8.3% (chance 3.1%) | 10.0% (chance 3.1%) |

### Why 75% is missed

*Synthetic data.*

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| Decliners not warned 60 days early | 237 | 237 | 236 | 232 |
| ... no precursor at all | 113 | 81 | 51 | 39 |
| ... precursor shorter than 60 days | 124 | 66 | 28 | 0 |
| ... precursor of 60 days or more, not caught | 0 | 90 | 157 | 193 |

- "Not caught" includes precursors that are **not visible** above ordinary variation; the two were not separated per customer.
- When a 60-day warning is due, the median share already lost is 2.5% in central, 5.4% in optimistic and
  7.6% in favourable (pessimistic has no decliner with a 60-day precursor): far inside ordinary monthly variation. With a 15% onset, 60 days earlier almost nothing
  has happened yet.
- Control: 20 warnings planted on missed decliners were all counted, so the measurement can register an early warning.
- These limits come from the generator's assumptions. **They say nothing about how early real customers show signs.**

## 13. Precision, recall, F1 and false positives

### Original engine, improved development data

*Synthetic data.*

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| Recall within ~90 days (without distress) | 39.2% | 37.5% | 37.5% | 36.7% |
| Precision, distress counted | 21.8% | 20.9% | 21.0% | 20.6% |
| Precision, without distress | 19.3% | 18.5% | 18.5% | 18.1% |
| F1 (harness: distress counted in both) | 0.275 | 0.265 | 0.265 | 0.260 |
| Healthy warned over 48 months | 12.6% | 12.6% | 12.6% | 12.6% |
| False alerts per 100 customer-months | 0.375 | 0.375 | 0.3741 | 0.3741 |
| Average precision, concern ladder | 0.148 | 0.143 | 0.145 | 0.146 |

**On PR-AUC:** the average precision above uses the engine's ordinal concern ladder (at most five thresholds) and is not comparable with a continuous model score. PR-AUC was **not computed** for any candidate.

### Original against the after-onset candidate, central (NOT early warning)

*Synthetic data.*

| Measure | original | with candidate |
|---|---|---|
| Recall within ~90 days, validation | 35.8% | 55.0% |
| Precision, validation | 20.2% | 26.4% |
| Recall within ~90 days, sealed test | 38.1% | 55.0% |
| Precision, sealed test | 23.2% | 28.7% |

**Not computed for the candidate:** F1, false alerts per 100 customer-months, median lead in days, sector and size breakdowns, recovery false positives. They were not saved at scoring time and the scored sets were not reopened.

## 14. Scenario-level weaknesses

### 14.1 Decline pathways

*Synthetic data.*

| Pathway (central) | n (development) | 60-day early | within ~90 days | sealed test, within ~90 days, NOT early warning: original -> candidate |
|---|---|---|---|---|
| P01 | 42 | 2.4% | 7.1% | 19 -> 33 of 56 |
| P02 | 11 | 0.0% | 0.0% | 1 -> 3 of 14 |
| P03 | 27 | 0.0% | 44.4% | 10 -> 20 of 36 |
| P04 | 35 | 2.9% | 57.1% | 15 -> 20 of 48 |
| P05 | 23 | 0.0% | 47.8% | 13 -> 13 of 30 |
| P06 | 21 | 0.0% | 23.8% | 5 -> 5 of 26 |
| P07 | 21 | 0.0% | 52.4% | 14 -> 19 of 29 |
| P08 | 18 | 0.0% | 16.7% | 8 -> 12 of 22 |
| P09 | 15 | 6.7% | 26.7% | 8 -> 17 of 23 |
| P10 | 10 | 0.0% | 100.0% | 11 -> 13 of 14 |
| P11 | 10 | 0.0% | 100.0% | 12 -> 12 of 12 |
| P12 | 7 | 0.0% | 14.3% | 6 -> 9 of 10 |

**Development and test pathway figures are not comparable, P01 above all:** only the test has the combined `P01+P07` variant (37 of the 56 P01 customers there also carry service-exit components), and every test decliner has its severity changed.

*Synthetic data.*

| Group | development 60-day early | development within ~90 days | sealed test within ~90 days: original -> candidate |
|---|---|---|---|
| Abrupt (P02, P11) | 0 of 21 | 10 of 21 | 13 -> 15 of 26 |
| All other pathways | 3 of 219 | 80 of 219 | 109 -> 161 of 294 |

### 14.2 Sector and size

*Synthetic data.*

| Sector (central development) | decliners | 60-day early | within ~90 days | healthy | healthy warned |
|---|---|---|---|---|---|
| construction | 29 | 3.5% | 48.3% | 296 | 13.2% |
| food_restaurants | 30 | 0.0% | 23.3% | 300 | 14.7% |
| healthcare | 31 | 3.2% | 45.2% | 344 | 11.9% |
| logistics | 22 | 0.0% | 31.8% | 278 | 11.5% |
| manufacturing | 20 | 0.0% | 35.0% | 273 | 11.7% |
| real_estate | 33 | 0.0% | 36.4% | 267 | 15.0% |
| retail | 36 | 2.8% | 47.2% | 298 | 12.1% |
| technology | 19 | 0.0% | 26.3% | 291 | 11.7% |
| wholesale | 20 | 0.0% | 35.0% | 263 | 12.2% |

*Synthetic data.*

| Size (central development) | decliners | 60-day early | within ~90 days | healthy | healthy warned |
|---|---|---|---|---|---|
| large | 24 | 0.0% | 41.7% | 228 | 9.7% |
| medium | 71 | 2.8% | 38.0% | 645 | 9.9% |
| micro | 47 | 0.0% | 40.4% | 641 | 14.0% |
| small | 98 | 1.0% | 34.7% | 1096 | 14.1% |

Groups are small; differences between them are not established.

### 14.3 Healthy look-alikes (seasonal is `T_season`)

*Synthetic data.*

| Benign pattern | n (development) | healthy warned, development | sealed test: original -> candidate |
|---|---|---|---|
| H00 | 1170 | 6.3% | 76 -> 77 of 1609 |
| T_channel | 80 | 12.5% | 19 -> 19 of 109 |
| T_churn | 187 | 17.6% | 37 -> 39 of 235 |
| T_contraction | 137 | 16.1% | 20 -> 20 of 162 |
| T_feed | 134 | 3.0% | not saved |
| T_mgmt | 93 | 5.4% | 15 -> 15 of 130 |
| T_price | 146 | 17.8% | 32 -> 32 of 182 |
| T_renewal | 139 | 50.4% | 65 -> 65 of 153 |
| T_restructure | 263 | 22.1% | 86 -> 86 of 349 |
| T_season | 249 | 5.6% | 29 -> 30 of 386 |
| T_service | 273 | 14.3% | 51 -> 51 of 336 |
| T_shock | 105 | 9.5% | 17 -> 17 of 152 |
| T_treasury | 258 | 31.0% | 98 -> 106 of 336 |

Recovery false positives, original engine: 4 of 30 recovery customers warned (13.3%).
Distress detected in window: 30.0%.

### 14.4 Unseen variants

*Synthetic data.*

| Test group (detected within 60 days of onset; NOT early warning) | n | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|---|
| standard shape | 208 | 57 -> 83 | 63 -> 88 | 63 -> 88 | 59 -> 84 |
| two_phase | 40 | 9 -> 12 | 8 -> 10 | 9 -> 10 | 4 -> 6 |
| logistic_late | 48 | 3 -> 11 | 3 -> 11 | 3 -> 11 | 5 -> 12 |
| P01+P07 | 37 | 14 -> 16 | 15 -> 17 | 12 -> 17 | 11 -> 16 |
| severity x0.9 | 161 | 39 -> 60 | 44 -> 63 | 45 -> 62 | 42 -> 58 |
| severity x1.1 | 159 | 40 -> 56 | 41 -> 58 | 39 -> 59 | 35 -> 56 |

The groups overlap and are small; they support no conclusion alone.

### 14.5 Investigation agent (separate from detection; no detection gain implies an agent gain)

*Synthetic data.* Central validation cases, agent unchanged (`12_Agent_Evaluation.md`).

- Decliners' first cases: 233, of which 51 deterioration, 175 inconclusive.
  Distress: 54 cases, 1 called contraction. Healthy: 139 of 2585 given deterioration.
- Most decliner cases are raised before the onset month, and most patterned healthy cases before their pattern starts (`12` 6.2, 6.7).
- **Once the benign pattern exists** (post-hoc, exploratory): deterioration for renewal 54 of 136,
  restructuring 57 of 117, treasury policy 28 of 88.
- Local model `qwen3:8b`: final evidence-gate pass 85.7% of 49 cases, below the 90% bar in
  `docs/LOCAL_MODELS.md`. The gate was not loosened.
- Evidence gate pass and playbook action in template mode are true by construction, not achievements.

## 15. Remaining limitations

- **One generator, one team.** Data, look-alikes, notes and the Arabic reader share authors; specificity is optimistic.
- **No real-data calibration** of lead times, base rates or outcomes. The regimes are assumptions.
- **Partial moves do not exist** in the generator (whole payers, whole branches). Validation and test cannot test this.
- Five known artifacts (section 6); there may be others.
- The after-onset candidate needs event data, so it has **no cross-generator or older-data check**. A monthly-only add-on logistic with
  recorded-outcome labels, which failed the development gate, moved recall within ~90 days on the older seen holdout from
  59.7% to 62.5%.
- About 240 to 320 decliners per regime; per-pathway and per-sector figures are wide.
- The agent evaluation uses the first alert only, and design-defined "right" answers, not an RM's judgement.
- **Result files under `data/processed/analysis_results/` are not in git.** The once-only scores also appear as tables in `10`.

## 16. What genuinely improved and what did not

| Improved | How we know | Limit |
|---|---|---|
| Data integrity: out-of-time splits, availability times, onset independent of detectors, healthy twins | Tests and `04` | Artifacts were still found |
| Evaluation honesty: chance level beside early recall, pre-registration, once-only scores | Protocol 06, amendment 10 | Same team wrote and judged |
| Detection **after** onset (candidate, not in product) | Sealed test, central: 85 -> 121 within 60 days; precision 23.2% -> 28.7% | Mostly extra catches, not sooner; synthetic; one generator |

| Did not improve | Detail |
|---|---|
| Early warning | None gained in central; the early-warning candidates gained none anywhere; the 75% aim is not approached |
| Timeliness | Development: of 89 decliners both detect, 10 sooner (median 30 days). Sealed test: 21 of 122; median share lost at first warning 50.8% -> 52.0%, **not earlier** |
| New catches | Sealed test: 53 extra, at a median 56.2% of the business already gone |
| Renewal suppression | Looked helpful only because renewals exist for healthy customers alone; not adopted |
| Investigation agent | Unchanged |

## 17. Recommended next steps

In order. Only step 3 has been tried since, without an adopted fix (`12` sections 6.8 and 6.9); each product change needs your approval.

1. **Ask the pilot bank the questions that decide this** (`01` section 8): how early payers, sweeps, payroll files and balances
   move before a recorded outcome; base rates in healthy customers; the outcome definition; what data the bank can access.
   **Data a pilot would need** (`01` sections 6.2 and 8, `10` 8.5):
   - collections by counterparty, with own-account destinations;
   - Wage Protection System payroll-file events per branch (dates, beneficiaries, rejections);
   - daily balances;
   - dated, recorded outcomes (what moved, and when the bank confirmed it);
   - relationship-manager interactions and complaints with their creation times;
   - credit-bureau (SIMAH) inquiries on corporate customers, if the team may access them (not established).
2. **Do not tune further on this generator for early warning.** The limit is its own assumption about what happens 60 days ahead.
3. **Fix the local model's blocked drafts** (the two inspected rewrote a ratio as a percent) by having the tool also supply the
   percentage, keeping the gate as it is.
4. **If after-onset detection is wanted:** an event-level evidence tool for the agent, then an amendment to D1, then event data.
5. **Investigate the agent's weak spots:** distress recognition; renewal, restructuring and treasury read as deterioration.
6. If more modelling is wanted on new data: random forests and a proper survival model, pre-registered, with new test seeds.
7. A next generator version: partial payer and payroll moves, remove the artifacts, add late feeds.

## 18. Reproducing the numbers

Environment: `PYTHONPATH=. PYTHONIOENCODING=utf-8`, `.venv/Scripts/python`.

| Sections | Command | Saved file |
|---|---|---|
| 6, 7 | `-m eval.dq_v3 <the 12 team_v41_*_val* sets>`, `-m eval.realism_v3 <team_v41_central_dev1-3> --tag v31` | `dq_v3.json`, `realism_v31.json` |
| 8 | `-m eval.early_eval run --datasets <G2 sets> --tag baseline_dev` (or `baseline_seen_holdout`) `--groups v2` | `early_v3/early_baseline_*.json` |
| 9.1, 12, 13, 14.1-14.3 | `-m eval.phase4_baseline` | `phase4_baseline_dev.json` |
| 10.1, 11.1, 11.2 | `-m eval.phase4_candidates` (see `09`) | `phase4_*_dev.json` |
| 10.2, 11.3 | `-m eval.phase4_after_onset controls / candidates / drivers / paired / transfer` | `phase4_after_onset_*.json` |
| 9.2, 10.3, 14.4 | `validate` and `sealed-test` ran **once** and refuse to rerun; `validation-report` and `sealed-test-report` give context | `phase4_after_onset_validation*.json`, `..._sealed_test*.json` |
| 14.5 | `-m eval.agent_eval_v3 cases / score / local`, `-m eval.agent_eval_posthoc` | `agent_*.json` |
| This document | `-m eval.phase5_report` | |
