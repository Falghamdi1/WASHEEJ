# Program Stage 2: E2 V2 threshold sensitivity report

**SYNTHETIC DATA ONLY.** 7 Dec 2026. Development seeds 81001-81003 only; nothing here reads validation data. *E2 detects deterioration after it has begun. It is not evidence of early prediction.*
Method (fixed in `05_Stage2_E2_V2_Development_Protocol.md` before any curve): for each bank and held-out seed, the threshold is matched to `beta` points on the other two seeds' out-of-fold stress customers and applied to the held-out seed.
Twelve realized increases per cell. `beta*` = the largest `beta` with mean + 2 SD <= 0.5. Seeds: model 20261206, bootstrap 20261206 (2,000 resamples).

## 1. V2-G (LightGBM, V1 settings): realized false-positive increase and detection gain against `beta`

| beta (points) | Realized increase, mean | SD | Worst of 12 | mean + 2 SD | Transfer gain (points) [95% interval] | Detected, S0 -> S0 + model | Gain without whole-payer and renewals |
|---|---|---|---|---|---|---|---|
| 0.50 | +0.587 | 0.392 | +1.515 | +1.370 | +9.69 [+8.27, +11.17] | 525 -> 682 | +7.22 |
| 0.40 | +0.435 | 0.349 | +1.364 | +1.134 | +9.14 [+7.78, +10.56] | 525 -> 673 | +6.79 |
| 0.30 | +0.312 | 0.301 | +1.061 | +0.914 | +8.40 [+7.10, +9.75] | 525 -> 661 | +6.30 |
| 0.25 | +0.268 | 0.239 | +0.833 | +0.747 | +8.27 [+6.98, +9.69] | 525 -> 659 | +6.05 |
| 0.20 | +0.229 | 0.201 | +0.682 | +0.632 | +8.02 [+6.73, +9.38] | 525 -> 655 | +5.62 |
| 0.15 | +0.165 | 0.172 | +0.530 | +0.508 | +7.65 [+6.36, +8.95] | 525 -> 649 | +5.37 |
| 0.10 | +0.102 | 0.135 | +0.455 | +0.372 | +7.10 [+5.86, +8.46] | 525 -> 640 | +5.00 |
| 0.05 | +0.077 | 0.122 | +0.379 | +0.320 | +6.23 [+5.12, +7.47] | 525 -> 626 | +4.32 |

- Detection gain falls slowly while the realized increase falls fast: from `beta` 0.50 to 0.10 the held-out gain goes from +9.69 to +7.10 points (**27% of the gain given up**) while the mean realized increase goes from +0.59 to +0.10 and the worst case from +1.52 to +0.46.
- **The user's starting target, +0.25, does not satisfy the pre-registered margin:** mean + 2 SD = 0.747 and the worst of 12 is +0.833 (bank B, seed 1). `beta*` is 0.10.

## 2. The other candidates

**V2-L (logistic regression)**: no `beta` gives a transfer gain of 3 points with the worst case within the allowance (`beta*` 0.15, gain +1.54, worst +0.52).

| beta (points) | Realized increase, mean | SD | Worst of 12 | mean + 2 SD | Transfer gain (points) [95% interval] | Detected, S0 -> S0 + model | Gain without whole-payer and renewals |
|---|---|---|---|---|---|---|---|
| 0.50 | +0.510 | 0.296 | +1.212 | +1.102 | +3.33 [+2.53, +4.20] | 525 -> 579 | +3.27 |
| 0.40 | +0.428 | 0.308 | +1.212 | +1.044 | +2.84 [+2.04, +3.70] | 525 -> 571 | +2.72 |
| 0.30 | +0.307 | 0.201 | +0.620 | +0.710 | +2.47 [+1.73, +3.27] | 525 -> 565 | +2.35 |
| 0.25 | +0.262 | 0.176 | +0.543 | +0.615 | +2.35 [+1.67, +3.15] | 525 -> 563 | +2.22 |
| 0.20 | +0.223 | 0.159 | +0.519 | +0.540 | +2.10 [+1.42, +2.84] | 525 -> 559 | +1.85 |
| 0.15 | +0.159 | 0.137 | +0.519 | +0.432 | +1.54 [+0.99, +2.16] | 525 -> 550 | +1.54 |
| 0.10 | +0.095 | 0.128 | +0.444 | +0.350 | +1.36 [+0.80, +1.91] | 525 -> 547 | +1.36 |
| 0.05 | +0.058 | 0.066 | +0.159 | +0.190 | +1.11 [+0.62, +1.67] | 525 -> 543 | +1.30 |

**V2-GR (more regularised LightGBM)**: the spread is larger (SD 0.72 at 0.50) and **no `beta` in the grid meets the margin rule** (mean + 2 SD is 0.58 at 0.05).

| beta (points) | Realized increase, mean | SD | Worst of 12 | mean + 2 SD | Transfer gain (points) [95% interval] | Detected, S0 -> S0 + model | Gain without whole-payer and renewals |
|---|---|---|---|---|---|---|---|
| 0.50 | +0.656 | 0.720 | +2.197 | +2.096 | +8.89 [+7.53, +10.31] | 525 -> 669 | +7.41 |
| 0.40 | +0.585 | 0.682 | +2.121 | +1.950 | +8.27 [+6.91, +9.63] | 525 -> 659 | +6.85 |
| 0.30 | +0.382 | 0.490 | +1.515 | +1.362 | +7.47 [+6.23, +8.77] | 525 -> 646 | +6.42 |
| 0.25 | +0.357 | 0.462 | +1.439 | +1.281 | +7.16 [+5.93, +8.40] | 525 -> 641 | +6.11 |
| 0.20 | +0.299 | 0.394 | +1.061 | +1.087 | +7.04 [+5.74, +8.33] | 525 -> 639 | +6.05 |
| 0.15 | +0.249 | 0.336 | +0.833 | +0.921 | +5.74 [+4.63, +6.91] | 525 -> 618 | +5.00 |
| 0.10 | +0.192 | 0.282 | +0.775 | +0.756 | +5.00 [+3.95, +6.05] | 525 -> 606 | +4.32 |
| 0.05 | +0.141 | 0.220 | +0.698 | +0.582 | +4.07 [+3.21, +5.06] | 525 -> 591 | +3.64 |

**V2-K2 (corroborated LightGBM)**: `beta*` 0.15, gain +4.94, worst +0.38.

| beta (points) | Realized increase, mean | SD | Worst of 12 | mean + 2 SD | Transfer gain (points) [95% interval] | Detected, S0 -> S0 + model | Gain without whole-payer and renewals |
|---|---|---|---|---|---|---|---|
| 0.50 | +0.562 | 0.373 | +1.364 | +1.307 | +6.42 [+5.25, +7.65] | 525 -> 629 | +4.51 |
| 0.40 | +0.396 | 0.297 | +1.061 | +0.989 | +6.05 [+4.94, +7.22] | 525 -> 623 | +4.38 |
| 0.30 | +0.326 | 0.250 | +0.758 | +0.825 | +5.62 [+4.57, +6.73] | 525 -> 616 | +3.89 |
| 0.25 | +0.288 | 0.238 | +0.758 | +0.764 | +5.43 [+4.38, +6.60] | 525 -> 613 | +3.70 |
| 0.20 | +0.243 | 0.220 | +0.635 | +0.683 | +5.43 [+4.32, +6.54] | 525 -> 613 | +3.58 |
| 0.15 | +0.160 | 0.135 | +0.379 | +0.429 | +4.94 [+3.89, +6.05] | 525 -> 605 | +3.46 |
| 0.10 | +0.115 | 0.115 | +0.379 | +0.346 | +4.69 [+3.64, +5.74] | 525 -> 601 | +3.09 |
| 0.05 | +0.070 | 0.100 | +0.303 | +0.271 | +4.07 [+3.15, +5.06] | 525 -> 591 | +2.84 |

## 3. How reliable is the margin rule itself (12 values)

Resampling the twelve realized values 2,000 times:

| Candidate | beta | mean + 2 SD | 90% range of the bound | Resamples above 0.5 |
|---|---|---|---|---|
| V2-G | 0.20 | 0.632 | [0.391, 0.813] | 77% |
| V2-G | 0.15 | 0.508 | [0.272, 0.658] | 47% |
| V2-G | 0.10 | 0.372 | [0.171, 0.534] | 7% |
| V2-G | 0.05 | 0.320 | [0.127, 0.451] | 1% |
| V2-K2 | 0.20 | 0.683 | [0.458, 0.823] | 90% |
| V2-K2 | 0.15 | 0.429 | [0.289, 0.511] | 9% |
| V2-K2 | 0.10 | 0.346 | [0.153, 0.462] | 1% |
| V2-K2 | 0.05 | 0.271 | [0.110, 0.376] | 0% |

Leave-one-seed-out for V2-G (the largest `beta` meeting the rule using two held-out seeds only):

| Held-out seeds used | beta* |
|---|---|
| without held-out seed 1 | 0.20 |
| without held-out seed 2 | 0.15 |
| without held-out seed 3 | 0.10 |

At `beta` 0.10 about 7% of resamples put the bound above 0.5; at 0.15 about 47%; leave-one-seed-out gives 0.10, 0.15 and 0.20. **`beta` 0.10 is the most defensible point on this evidence, and it is estimated from only twelve values.**

## 4. The operating point by bank and held-out seed (V2-G, `beta` 0.10, points)

| Bank | Seed 1 | Seed 2 | Seed 3 |
|---|---|---|---|
| A | 0.074 | 0.148 | 0.074 |
| B | 0.455 | 0.000 | 0.000 |
| C | 0.000 | 0.233 | 0.000 |
| D | 0.159 | 0.079 | 0.000 |

One bank-seed (B, held-out seed 1) reaches +0.455, close to the allowance; the rest are 0 to +0.23. A change of 0.1 point is four customers in a bank of about 4,000 stress-set customers.
