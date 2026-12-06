# Program Stage 2: E2 V1 post-validation failure analysis

**SYNTHETIC DATA ONLY.** 7 Dec 2026. *E2 detects deterioration after it has begun. It is not evidence of early prediction.* The V1 validation report (`04_Stage2_Validation_Results.md`, commit `76a2d23`) is unchanged and V1 is **not** characterised as successful: rule 1 passed (+10.99 points
[9.51, 12.59]), rule 3 passed (65% of the gain kept), **rule 2 failed** (stress-set share warned +0.296 A, **+0.682 B, +0.801 C**, +0.450 D points against the frozen +0.5 allowance).

## 1. Method and firewall

- **Part A (sections 2 to 4) uses development data only** (seeds 81001-81003). It was run before V2 was designed, and V2 was selected from it under a protocol written first (`05_Stage2_E2_V2_Development_Protocol.md`).
- **Part B (section 5) reads the V1 validation datasets and was written after V2 was frozen.** It applies V1's frozen models and thresholds only, never scores V2 on those seeds (that would be a repeated evaluation of the same
  validation seeds), and feeds nothing into any candidate. The only validation facts V2 development used were the four per-bank false-positive changes already in the committed V1 report.

## 2. The operating point is unstable on unseen customers (development)

V1 matched each bank's threshold to exactly +0.5 points on out-of-fold scores. The development question was how far a threshold matched on two seeds moves on the third (the held-out transfer experiment of the V2 protocol).
Twelve bank x seed values at V1's rule (`beta` 0.50): realized increase **mean +0.587, SD 0.392, worst +1.515 points; 6 of 12 above 0.5**.

| Bank | Held-out seed 1 | Held-out seed 2 | Held-out seed 3 |
|---|---|---|---|
| A | 0.889 | 0.667 | 0.148 |
| B | 1.515 | 0.379 | 0.152 |
| C | 0.775 | 0.620 | 0.310 |
| D | 0.317 | 0.873 | 0.397 |

Matching to the exact budget therefore leaves about half of the bank-seeds above it **by design**. The threshold itself also moves with the seed it is matched on: bank B 0.348, 0.468, 0.468 and bank D 0.602, 0.641, 0.71 (V2-G at its operating point, one value per held-out seed).

## 3. Where the added false positives are (development)

At V1's rule (one threshold per bank at +0.5 on pooled out-of-fold scores) about 18 to 20 stress-set customers per bank are newly warned. They are concentrated in **look-alike patterns** (healthy customers that resemble deterioration):

| Bank | Newly warned | Plain healthy (H00) | Treasury look-alike (T_treasury) | Churn (T_churn) | Restructure / contraction |
|---|---|---|---|---|---|
| A | 20 | 6 of 1669 (0.36%) | 3 of 173 (1.73%) | 3 of 287 (1.05%) | 1 / 2 |
| B | 19 | 3 of 1680 (0.18%) | 3 of 180 (1.67%) | 2 of 269 (0.74%) | 4 / 2 |
| C | 19 | 7 of 1603 (0.44%) | 3 of 181 (1.66%) | 3 of 266 (1.13%) | 1 / 2 |
| D | 18 | 6 of 1649 (0.36%) | 6 of 176 (3.41%) | 0 of 270 (0.0%) | 2 / 0 |

Plain healthy customers are warned at 0.2 to 0.4%, treasury look-alikes at 1.7 to 3.4%. The model is flagging what looks like the decline patterns it learned. Larger customers show higher rates in banks A and C (1.6% and 1.1%, small counts).

## 4. Discrimination, threshold, calibration, stability and artifacts (development)

| Question | Evidence | Reading |
|---|---|---|
| Discrimination | ROC-AUC 0.72 to 0.83 and PR-AUC 0.11 to 0.27 for LightGBM on E2 rows (logistic regression PR-AUC 0.06 to 0.15) | adequate and not the cause; V1 gains were large (+9.2 points on development, +10.99 on validation) |
| Threshold selection | held-out realized increase mean +0.59, SD 0.39, worst +1.52 at V1's rule; thresholds differ by seed | **the cause**: an exact-budget threshold has no margin |
| Probability calibration | raw LightGBM score roughly calibrated to the training population (mean 0.0035 to 0.0084 against base rates 0.0037 to 0.0079); logistic scores are not (mean 0.31 to 0.40) | not involved: the rule compares a raw score with a threshold; no probability is used or shown |
| Operating-point stability | SD of the realized increase 0.39 at `beta` 0.50, 0.14 at 0.10; the upper tail of healthy scores varies by seed (bank B share of stress customers at or above 0.3: 0.98 / 0.53 / 0.38%) | poor at V1's operating point; improves with a margin |
| Data distribution shift | S0's stress rate varies 1 to 3 points between seeds; the healthy-score tail varies by seed (section 2 table in the bank report). Three seeds cannot separate shift from sampling noise | present, size unknown; not isolated |
| Generator artifacts | dropping whole-payer indicators lowers the gain (A 8.5 to 6.3, D 11.8 to 6.5) and the operating-point spread (C SD 0.24 to 0.00, D 0.30 to 0.08); dropping own-account transfers collapses bank B (SD 2.65, worst +4.77); the known residual of v4 (payers leave whole more often in decliners) is among these | the model leans on the generator's decline-pathway signals; whole-payer indicators add instability. Not proof of artifact reliance, not proof of its absence |

## 5. Part B: V1 on the validation seeds (written after the V2 freeze; not used for V2)

V1's realized increases on the 12 validation bank x seed cells: **mean +0.557, SD 0.262, maximum +0.930; 7 of 12 above 0.5.** The development transfer experiment had predicted mean +0.59, SD 0.39, worst +1.52: **the validation outcome is inside what development predicted**, and the
bank-level failures (B, C over; A, D under) are the expected scatter of an exact-budget threshold.

| Bank | Validation increase by seed (points) | Mean (reported in the V1 report) |
|---|---|---|
| A | 0.519 / 0.222 / 0.148 | +0.296 |
| B | 0.758 / 0.833 / 0.455 | +0.682 |
| C | 0.620 / 0.853 / 0.930 | +0.801 |
| D | 0.476 / 0.635 / 0.238 | +0.450 |

Tail shares and S0 rates, development against validation (three seeds each, percent):

| Bank | Stress share with max score >= 0.3, development | validation | S0 stress rate, development | validation |
|---|---|---|---|---|
| A | 1.63 / 1.26 / 1.26 | 1.11 / 0.89 / 0.96 | 39.3 / 39.6 / 42.5 | 37.2 / 40.5 / 40.5 |
| B | 0.98 / 0.53 / 0.38 | 1.29 / 1.36 / 0.68 | 18.0 / 18.1 / 17.5 | 17.8 / 19.9 / 18.0 |
| C | 2.02 / 2.71 / 1.94 | 2.02 / 2.4 / 2.48 | 57.4 / 56.4 / 55.2 | 59.0 / 56.0 / 57.1 |
| D | 3.02 / 2.38 / 2.46 | 1.9 / 2.54 / 2.46 | 38.2 / 37.1 / 38.4 | 40.0 / 37.1 / 37.1 |

Bank B's healthy-score tail is heavier on validation (1.29 / 1.36 / 0.68% against 0.98 / 0.53 / 0.38%), which fits its larger overshoot; the other banks stay inside the development spread. The newly warned customers on validation are again look-alike patterns
(bank B: treasury 2.1%, management change 1.8%, churn 1.1%, restructure 1.6%; bank C: treasury 2.6%, contraction 1.5%) and plain healthy customers at 0.4% (B) and 0.8% (C).

## 6. Conclusion

V1 failed rule 2 because its threshold was set exactly at the allowance, so unseen customers put roughly half of the banks above it. That was **measurable on development data alone**, and the size of the scatter (SD about 0.4 points) sets the margin any
V2 needs. V1's detection result is not in doubt, and the model's score is not the problem. What remains uncertain: how much of the seed-to-seed scatter is a real shift between splits, and how much the generator's decline signals inflate the gain.
