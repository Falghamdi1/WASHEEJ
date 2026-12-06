# Program Stage 2: validation of the frozen E2 candidate

**SYNTHETIC DATA ONLY.** 6 Dec 2026. Generator-only result: no domain review and no pilot data, so nothing here is a real-world performance claim.
Validation version **1 of 3**, scored once by `python -m eval.s2_validate validate` with the frozen file
`deliverables/program_stage2/frozen_candidates.json` (sha256 `57a862af0a49a343...`, parent commit `7ebdafa`, engine code hash `c16d776a4916d3e2`).
Datasets: 36 new ones, `p6v4_<bank>_<regime>_val4-6` (seeds 82004-82006), first-release copies. Nothing was fitted or tuned on them.

**E2 detects deterioration after it has begun. It is not evidence of early prediction.** Every figure below is detection within 60 days after a decline starts (`det60`); early warning (E1) was not validated.

## 1. Result against the frozen criteria

Central regime, banks A-D pooled. Today's engine (S0) against S0 plus the frozen LightGBM candidate (E2:K1_G).

| Frozen rule | Result | Met? |
|---|---|---|
| 1. Pooled gain at least 3 points, 95% interval above 0 | 501 -> 679 of 1620 decliners: **10.99 points** [9.51, 12.59] | yes |
| 2. Stress-set share warned rises by at most 0.5 points in EACH bank (point estimate) | A +0.296; B +0.682; C +0.801; D +0.450 | **no** (banks B and C) |
| 3. At least half the gain kept without whole-payer indicators and renewals | 7.10 points (65% of the gain) | yes |
| **Reading** | **E2 does not meet the frozen criteria: rule 2 not met** | **fails** |

*E2 detects deterioration after it has begun. It is not evidence of early prediction.*

- Rule 1 is met by a wide margin (+11.0 points, against +9.2 on development), and rule 3 holds. The candidate fails on the false-positive allowance in two of the four banks.
- By the frozen criteria, today's engine is kept for E2, the model is not integrated, and nothing is re-tuned on these data. **The sealed test (seeds 83005-83008) is not generated.**
- Seeds 82004-82006 are consumed: they are recorded as used and must not be used for any later candidate.

## 2. By bank (central): improvement and false positives, with exact counts

| Bank | Decliners detected, S0 | S0 + E2 | Gain (95% interval) | Stress-set warned, S0 | S0 + E2 | Change (95% interval) | Within +0.5? |
|---|---|---|---|---|---|---|---|
| A | 84/270 (31.1%) | 113/270 (41.9%) | 10.7 pts [7.4, 14.8] | 1596/4050 (39.4%) | 1608/4050 (39.7%) | +0.296 pts [+0.148, +0.469] | yes |
| B | 74/360 (20.6%) | 98/360 (27.2%) | 6.7 pts [4.4, 9.4] | 735/3960 (18.6%) | 762/3960 (19.2%) | +0.682 pts [+0.429, +0.934] | **no** |
| C | 176/450 (39.1%) | 225/450 (50.0%) | 10.9 pts [8.0, 13.8] | 2221/3870 (57.4%) | 2252/3870 (58.2%) | +0.801 pts [+0.543, +1.085] | **no** |
| D | 167/540 (30.9%) | 243/540 (45.0%) | 14.1 pts [11.3, 17.0] | 1438/3780 (38.0%) | 1455/3780 (38.5%) | +0.450 pts [+0.265, +0.661] | yes |

The stress set is healthy and recovering customers, warned at any time in the data window. Development (out-of-fold, optimistic) had +0.48 to +0.49 points in every bank; the frozen thresholds were matched to that.
- **Bank B:** +0.682 points, interval [+0.429, +0.934]. The point estimate is over the allowance and the interval straddles it.
- **Bank C:** +0.801 points, interval [+0.543, +1.085]. The whole interval is above the allowance.
- Banks A (+0.296) and D (+0.450) are within it. The criteria were fixed on the point estimate, as Phase 7 decided its rule 2.
- Every added warning is on a customer S0 had not warned, and S0's own warnings were all kept (superset check: True).

## 3. Precision, recall and false alerts (central, per bank)

Recall is the share of decliners detected within 60 days after onset. Precision is the primary-metric precision of `eval/early_eval` (distress counted as a correct warning). False alerts are warned stress-set customer-months per 100 assessed.

| Bank | System | Recall (det60) | Precision (95% interval) | F1 | False alerts per 100 customer-months |
|---|---|---|---|---|---|
| A | S0 | 31.1% | 7.7% [6.6, 9.0] | 0.1237 | 1.559 |
| A | S0 + E2 | 41.9% | 10.0% [8.7, 11.4] | 0.1609 | 1.58 |
| B | S0 | 20.6% | 13.0% [11.1, 15.3] | 0.1596 | 0.762 |
| B | S0 + E2 | 27.2% | 16.1% [14.0, 18.5] | 0.2024 | 0.798 |
| C | S0 | 39.1% | 9.3% [8.3, 10.5] | 0.1504 | 2.463 |
| C | S0 + E2 | 50.0% | 12.0% [10.8, 13.2] | 0.1932 | 2.511 |
| D | S0 | 30.9% | 12.3% [10.9, 13.9] | 0.1765 | 1.478 |
| D | S0 + E2 | 45.0% | 17.6% [16.0, 19.4] | 0.2533 | 1.506 |

## 4. Other regimes (reported, not deciding)
| Regime | Detected within 60 days, S0 -> S0 + E2 | Stress-set warned, pooled | Stress-set change by bank (points) |
|---|---|---|---|
| pessimistic | 506 -> 673 of 1620 (10.3 pts) | 5990 -> 6077 of 15660 (0.56 pts) | A +0.29, B +0.68, C +0.80, D +0.45 |
| central (decides) | 501 -> 679 of 1620 (11.0 pts) | 5990 -> 6077 of 15660 (0.56 pts) | A +0.29, B +0.68, C +0.80, D +0.45 |
| favourable | 504 -> 664 of 1620 (9.9 pts) | 5990 -> 6077 of 15660 (0.56 pts) | A +0.30, B +0.68, C +0.80, D +0.45 |

## 5. By segment (central, decliners detected within 60 days after onset)

*E2 detects deterioration after it has begun. It is not evidence of early prediction.*

**Sector**

| Sector | Decliners | S0 detected | S0 + E2 detected | Gain (points) |
|---|---|---|---|---|
| construction | 179 | 67 | 85 | +10.1 |
| food_restaurants | 217 | 66 | 90 | +11.1 |
| healthcare | 207 | 58 | 83 | +12.1 |
| logistics | 172 | 58 | 69 | +6.4 |
| manufacturing | 138 | 30 | 46 | +11.6 |
| real_estate | 178 | 57 | 88 | +17.4 |
| retail | 197 | 57 | 76 | +9.6 |
| technology | 179 | 61 | 79 | +10.1 |
| wholesale | 153 | 47 | 63 | +10.5 |

**Size band**

| Size band | Decliners | S0 detected | S0 + E2 detected | Gain (points) |
|---|---|---|---|---|
| large | 162 | 45 | 72 | +16.7 |
| medium | 416 | 143 | 203 | +14.4 |
| micro | 402 | 106 | 149 | +10.7 |
| small | 640 | 207 | 255 | +7.5 |

**Pathway (decline pattern)**

| Pathway (decline pattern) | Decliners | S0 detected | S0 + E2 detected | Gain (points) |
|---|---|---|---|---|
| P01 | 281 | 31 | 60 | +10.3 |
| P02 | 75 | 8 | 17 | +12.0 |
| P03 | 182 | 61 | 97 | +19.8 |
| P04 | 231 | 86 | 89 | +1.3 |
| P05 | 149 | 46 | 46 | +0.0 |
| P06 | 128 | 23 | 23 | +0.0 |
| P07 | 151 | 68 | 93 | +16.6 |
| P08 | 113 | 17 | 34 | +15.0 |
| P09 | 112 | 34 | 54 | +17.9 |
| P10 | 79 | 50 | 61 | +13.9 |
| P11 | 74 | 60 | 73 | +17.6 |
| P12 | 45 | 17 | 32 | +33.3 |

## 6. Lead time

Days from the first warning to onset (negative = after onset), decliners detected, 25th / median / 75th percentile. These are after-onset detections: nothing here is early warning.

| Bank | S0 | S0 + E2 |
|---|---|---|
| A | -144 / -64 / -33 | -98 / -59 / -32 |
| B | -151 / -86 / -48 | -126 / -73 / -38 |
| C | -134 / -57 / -14 | -98 / -52 / -14 |
| D | -137 / -65 / -28 | -100 / -54 / -23 |

## 7. Baselines on the same copies (computed after the decision; not part of it)

The simple detectors and RM rules detect more decliners than S0 or S0 + E2, and warn most healthy customers. Baselines win on raw detection here, as on development.

| Bank | System | Detected within 60 days | Stress-set warned |
|---|---|---|---|
| A | S0 | 84/270 | 1596/4050 (39.4%) |
| A | S0 + E2 | 113/270 | 1608/4050 (39.7%) |
| A | Detector only: lag12 | 171/270 | 3543/4050 (87.5%) |
| A | Detector only: level6 | 180/270 | 3861/4050 (95.3%) |
| A | Detector only: level6_sector | 180/270 | 3871/4050 (95.6%) |
| A | RM rule: money in -20% | 228/270 | 3991/4050 (98.5%) |
| A | RM rules combined (any of the four) | 237/270 | 4023/4050 (99.3%) |
| A | B2 Gregorian-only | 77/270 | 3200/4050 (79.0%) |
| B | S0 | 74/360 | 735/3960 (18.6%) |
| B | S0 + E2 | 98/360 | 762/3960 (19.2%) |
| B | Detector only: lag12 | 188/360 | 3293/3960 (83.2%) |
| B | Detector only: level6 | 231/360 | 3754/3960 (94.8%) |
| B | Detector only: level6_sector | 234/360 | 3750/3960 (94.7%) |
| B | RM rule: money in -20% | 272/360 | 3824/3960 (96.6%) |
| B | RM rules combined (any of the four) | 293/360 | 3884/3960 (98.1%) |
| B | B2 Gregorian-only | 103/360 | 3042/3960 (76.8%) |
| C | S0 | 176/450 | 2221/3870 (57.4%) |
| C | S0 + E2 | 225/450 | 2252/3870 (58.2%) |
| C | Detector only: lag12 | 293/450 | 3439/3870 (88.9%) |
| C | Detector only: level6 | 310/450 | 3738/3870 (96.6%) |
| C | Detector only: level6_sector | 314/450 | 3722/3870 (96.2%) |
| C | RM rule: money in -20% | 387/450 | 3828/3870 (98.9%) |
| C | RM rules combined (any of the four) | 403/450 | 3849/3870 (99.5%) |
| C | B2 Gregorian-only | 123/450 | 2997/3870 (77.4%) |
| D | S0 | 167/540 | 1438/3780 (38.0%) |
| D | S0 + E2 | 243/540 | 1455/3780 (38.5%) |
| D | Detector only: lag12 | 338/540 | 3327/3780 (88.0%) |
| D | Detector only: level6 | 370/540 | 3592/3780 (95.0%) |
| D | Detector only: level6_sector | 384/540 | 3595/3780 (95.1%) |
| D | RM rule: money in -20% | 460/540 | 3732/3780 (98.7%) |
| D | RM rules combined (any of the four) | 477/540 | 3758/3780 (99.4%) |
| D | B2 Gregorian-only | 168/540 | 2950/3780 (78.0%) |

## 8. Threshold behaviour: development against validation

The frozen thresholds are the out-of-fold development thresholds (matched to +0.5 points). Columns: out-of-fold development change in the stress-set share warned (points), the final model's in-sample count against the out-of-fold count (a drift diagnostic, threshold not adjusted), and the validation change (points).

| Bank | Development (out-of-fold) | Final model in-sample vs out-of-fold (stress warned) | Validation |
|---|---|---|---|
| A | +0.490 | 1641 vs 1659 | +0.296 |
| B | +0.480 | 719 vs 727 | +0.682 |
| C | +0.490 | 2189 vs 2199 | +0.801 |
| D | +0.480 | 1436 vs 1450 | +0.450 |

The thresholds were matched on development data, and the matching did not transfer to new customers: two banks ended above the allowance and one at +0.296. Other stress-set behaviour also moved between splits (S0's own stress-set rates differ between development and validation), so the allowance depends on the split. This is the rule C4 failed on its sealed test in Phase 7, now seen again for a different model.

## 9. Scores and calibration (development data, before the freeze)

The frozen candidate warns on the **raw** LightGBM score reaching a threshold. **The raw score is not a probability, no probability is shown on the RM screen, and calibration plays no part in the decision.** Brier score on development out-of-fold E2 rows (the population is a sample: all eligible months of healthy and recovering customers plus a decliner's months in the 60 days after onset, so the positive share is a property of that sampling, not of any bank):

| Bank | Positive share | Brier, constant base rate | Brier, raw score | Brier, isotonic (fold-wise) | Brier skill of raw score |
|---|---|---|---|---|---|
| A | 0.00372 | 0.003707 | 0.003291 | 0.003281 | 11.2% |
| B | 0.00497 | 0.004942 | 0.004633 | 0.004662 | 6.2% |
| C | 0.00648 | 0.006438 | 0.005321 | 0.005335 | 17.3% |
| D | 0.0079 | 0.007833 | 0.006502 | 0.006505 | 17.0% |

The raw score is roughly calibrated to the training population (reliability deciles in `deliverables/program_stage2/development_calibration.json`) and underestimates in the lower deciles and overestimates in the top one. Calibration was not repeated on validation: calibrated and uncalibrated scores are kept apart, and neither is a real-world probability.

## 10. Other facts about the run

- **Model fits:** all eight LightGBM fits ran to the 1,000-tree cap (best iteration 995 to 1,000), so early stopping never triggered before the cap. Bank B's ablation model is identical to its full model (bank B has no whole-payer or renewal columns), so rule 3 is met there by construction.
- **Loader warnings:** no failures in the 36 validation datasets. The warnings are the same three as on the 36 development datasets, in the same counts: `payroll_employees <= employees_count` (36 of 36), `workbook sentiment varies with context` (36 of 36) and `event dates inside the data window` (27 of 36). Every dataset has 1,500 customers, and decliner counts per bank match development (270, 360, 450 and 540 over three seeds).
- **Incident, generation:** the first generation attempt (3 workers) ran the disk out of space at 23 of 36 datasets. The 8 incomplete datasets (no `v3_config.json`) were deleted and regenerated with 2 workers; the 23 complete ones were kept. Generation happened after the freeze and before any scoring, and no candidate was scored on a partial dataset.
- **Engine and tests:** engine code hash `c16d776a4916d3e2`, unchanged since Phase 7's re-score; full test suite after the validation run: 734 tests, 0 failed, 0 errors, 4 skipped (the four need data not in this folder); the three Phase 8 switch-off fingerprints match; `washeej/` has no change since the P5 merge; the demo folder and its decision log are untouched.
- **No file frozen or edited after the result:** the criteria, models, thresholds, features and evaluation code are as committed at the freeze.
