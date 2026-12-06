# Program Stage 2: E2 model comparison (development only)

**SYNTHETIC DATA ONLY.** 7 Dec 2026. Development seeds 81001-81003, central regime, banks A-D pooled (1,620 decliners, 15,660 stress-set customers). *E2 detects deterioration after it has begun. It is not evidence of early prediction.* LightGBM was not selected by default: logistic regression, a more regularised LightGBM and a corroborated form competed on the same rule.

## 1. Held-out transfer comparison (candidate at its own `beta*`)

| Candidate | beta* | Worst realized increase (12) | Transfer gain (points) [95% interval] | Gain without whole-payer and renewals | Eligible? |
|---|---|---|---|---|---|
| V2-L | 0.15 | +0.519 | +1.54 [+0.99, +2.16] | +1.54 | no |
| V2-G | 0.1 | +0.455 | +7.10 [+5.86, +8.46] | +5.00 | yes |
| V2-GR | none | - | - | - | no |
| V2-K2 | 0.15 | +0.379 | +4.94 [+3.89, +6.05] | +3.46 | yes |

**Selected: V2-G** (largest gain among the eligible, V2-K2 being 2.2 points lower). **Logistic regression does not generalise as well under the same constraint:** at its largest margin-compliant point its gain is +1.5 points, below the 3-point bar, and its worst case still exceeds the allowance.
The more regularised LightGBM has similar discrimination (ROC-AUC) but a much less stable operating point, so it has no admissible `beta`.

## 2. Discrimination, calibration and stability are different things

| Bank | Logistic PR-AUC / ROC-AUC | LightGBM | Regularised LightGBM | LightGBM mean score vs base rate (calibration) |
|---|---|---|---|---|
| A | 0.112 / 0.804 | 0.189 / 0.797 | 0.193 / 0.828 | 0.0035 vs 0.0037 |
| B | 0.064 / 0.731 | 0.114 / 0.719 | 0.102 / 0.731 | 0.0056 vs 0.0050 |
| C | 0.147 / 0.825 | 0.273 / 0.814 | 0.265 / 0.831 | 0.0065 vs 0.0065 |
| D | 0.130 / 0.812 | 0.272 / 0.826 | 0.262 / 0.831 | 0.0084 vs 0.0079 |

Discrimination: regularised LightGBM is as good or better on ROC-AUC and similar on PR-AUC. Calibration: logistic scores are far from a probability (mean 0.31 to 0.40 against base rates under 0.01); LightGBM is roughly calibrated to the training population.
Stability of the operating point (SD of the realized increase at `beta` 0.50): LightGBM 0.39, logistic 0.30, regularised LightGBM 0.72. **Stability, not AUC, decided the comparison.**

## 3. Baselines and V1 for reference (development, central, in sample)

| System | Decliners detected within 60 days | Stress-set customers warned at some point |
|---|---|---|
| S0 | 525 (32.4%) | 5959 (38.1%) |
| Lag-12 | 992 (61.2%) | 13630 (87.0%) |
| Level-6 | 1092 (67.4%) | 14885 (95.1%) |
| Level-6 sector | 1103 (68.1%) | 14907 (95.2%) |
| RM rules combined | 1389 (85.7%) | 15492 (98.9%) |
| Gregorian-only | 437 (27.0%) | 12044 (76.9%) |
| V1 (K1_G at +0.50, in sample) | 674 (41.6%) | 6035 (38.5%) |
| V2-G (held-out transfer at beta 0.10) | 640 (+7.1 points over S0 on the held-out seeds) | S0 + about 16 customers (+0.10 point) |

The simple detectors and RM rules detect far more decliners than any model-added system and warn 77% to 99% of healthy customers: they win on raw detection and lose entirely on false alerts. Gregorian-only detects fewer than S0.

## 4. Feature-group drop (LightGBM, `beta` 0.50 held-out): gain (points) and spread of the realized increase (SD)

| Group dropped | Gain by bank | SD of realized increase by bank |
|---|---|---|
| none | A:+8.5 B:+6.1 C:+10.7 D:+11.8 | A:0.38 B:0.73 C:0.24 D:0.30 |
| whole_payer | A:+6.3 B:- C:+9.6 D:+6.5 | A:0.24 B:- C:0.00 D:0.08 |
| renewals | A:+8.9 B:- C:+10.4 D:+12.2 | A:0.28 B:- C:0.31 D:0.12 |
| payers_other | A:+7.0 B:- C:+9.1 D:+7.6 | A:0.60 B:- C:0.08 D:0.24 |
| own_account | A:+6.3 B:+2.5 C:+5.1 D:+9.4 | A:0.32 B:2.65 C:0.66 D:0.24 |
| payroll | A:+8.5 B:+3.9 C:+8.9 D:+12.0 | A:0.41 B:0.54 C:0.29 D:0.24 |
| balances | A:+11.5 B:+5.3 C:+10.2 D:+12.2 | A:0.31 B:0.61 C:0.20 D:0.39 |
| engagement | A:+8.9 B:+5.3 C:+7.8 D:+11.7 | A:0.30 B:0.53 C:0.16 D:0.23 |
| trend | A:+8.9 B:+7.5 C:+10.4 D:+11.1 | A:0.31 B:0.38 C:0.37 D:0.20 |
| monthly_flow | A:+7.8 B:+6.4 C:+8.9 D:+13.0 | A:0.30 B:0.81 C:0.22 D:0.08 |
| coverage_calendar | A:+8.2 B:+6.1 C:+10.2 D:+11.8 | A:0.27 B:0.42 C:0.22 D:0.26 |
| notes | A:+7.8 B:- C:+9.1 D:- | A:0.43 B:- C:0.43 D:- |

Whole-payer indicators and own-account transfers carry the gain; dropping whole-payer indicators also shrinks the spread (C 0.24 to 0.00). Bank B has no whole-payer, renewals or notes columns (monthly-only data).

## 5. Selected V2-G, held-out (S0 against S0 + V2-G, central, pooled over three held-out seeds per bank)

| Bank | Decliners detected | Stress-set warned | Precision | F1 | False alerts per 100 customer-months | Median lead (days, negative = after onset) |
|---|---|---|---|---|---|---|
| A | 101 -> 120 of 270 | 1639 -> 1643 of 4050 | 8.3% -> 9.9% | 0.1357 -> 0.1621 | 1.602 -> 1.612 | -54 -> -52 |
| B | 71 -> 86 of 360 | 708 -> 714 of 3960 | 12.6% -> 14.4% | 0.154 -> 0.1797 | 0.712 -> 0.721 | -93 -> -82 |
| C | 181 -> 214 of 450 | 2180 -> 2183 of 3870 | 9.7% -> 11.6% | 0.1562 -> 0.187 | 2.421 -> 2.432 | -52 -> -50 |
| D | 172 -> 220 of 540 | 1432 -> 1435 of 3780 | 13.6% -> 17.1% | 0.1908 -> 0.2411 | 1.445 -> 1.452 | -59 -> -57 |

At this operating point V2-G adds almost no false alerts (false alerts per 100 customer-months move by about 0.01) and raises precision in every bank. All figures are after onset: nothing here is early warning.
