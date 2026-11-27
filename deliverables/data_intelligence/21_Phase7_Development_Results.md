# Program Phase 7: development results

**SYNTHETIC DATA ONLY.** Development data only (seeds 81001-81003); validation and test were not read. Written by
`python -m eval.p7_report` from `p7_dev.json` and `p7_weekly.json`. Protocol: `20_Phase7_Protocol.md`
(approved). Every system reads first-release data. Each candidate is ADDED to today's engine (S0); its threshold keeps the
stress-set false-positive rate within S0 + 0.5 points per bank. The central regime decides.

## 1. Today's engine and baselines (central)

| Bank | System | early 30 d | early 60 d | early 90 d | detected within 60 d after onset | stress-set FP | precision | chance early 60 |
|---|---|---|---|---|---|---|---|---|
| A | S0 | 12.6% | 11.5% | 8.9% | 37.4% | 40.5% | 8.3% | 9.1% |
| A | B2 Gregorian-only | 17.4% | 14.1% | 10.4% | 32.2% | 78.0% | 4.0% | 15.5% |
| A | Detector only: lag12 | 37.4% | 32.6% | 28.5% | 59.6% | 88.5% | 6.3% | 36.5% |
| A | Detector only: level6 | 37.0% | 32.6% | 27.8% | 66.3% | 95.4% | 6.7% | 41.5% |
| A | Detector only: level6_sector | 39.3% | 35.2% | 28.5% | 68.5% | 95.5% | 6.8% | 41.2% |
| A | RM rule: money in -20% | 70.0% | 67.4% | 60.4% | 84.4% | 98.6% | 7.6% | 68.5% |
| B | S0 | 3.3% | 3.1% | 2.2% | 19.7% | 17.9% | 12.6% | 3.8% |
| B | B2 Gregorian-only | 15.6% | 13.3% | 9.7% | 28.3% | 76.2% | 5.0% | 13.7% |
| B | Detector only: lag12 | 35.3% | 30.0% | 26.7% | 55.3% | 82.2% | 8.1% | 31.0% |
| B | Detector only: level6 | 42.5% | 36.7% | 33.9% | 62.5% | 93.6% | 8.2% | 37.0% |
| B | Detector only: level6_sector | 41.7% | 36.7% | 32.8% | 63.1% | 93.9% | 8.3% | 37.5% |
| B | RM rule: money in -20% | 57.5% | 53.6% | 47.8% | 69.4% | 96.0% | 8.1% | 53.7% |
| C | S0 | 14.9% | 12.9% | 10.9% | 40.2% | 56.3% | 9.7% | 14.3% |
| C | B2 Gregorian-only | 14.0% | 12.4% | 9.6% | 25.1% | 75.6% | 5.2% | 12.5% |
| C | Detector only: lag12 | 42.0% | 37.6% | 31.8% | 63.3% | 90.2% | 9.3% | 39.0% |
| C | Detector only: level6 | 45.8% | 41.6% | 38.9% | 70.0% | 96.2% | 10.0% | 44.4% |
| C | Detector only: level6_sector | 47.6% | 42.7% | 39.6% | 70.4% | 96.3% | 10.0% | 44.2% |
| C | RM rule: money in -20% | 70.0% | 65.8% | 62.2% | 84.7% | 98.8% | 11.0% | 69.0% |
| D | S0 | 7.8% | 6.3% | 5.6% | 31.9% | 37.9% | 13.6% | 8.5% |
| D | B2 Gregorian-only | 15.2% | 13.0% | 10.7% | 25.0% | 77.8% | 6.3% | 11.7% |
| D | Detector only: lag12 | 37.8% | 32.2% | 28.7% | 64.3% | 87.3% | 12.0% | 36.6% |
| D | Detector only: level6 | 43.7% | 40.0% | 36.9% | 69.1% | 95.0% | 11.7% | 40.7% |
| D | Detector only: level6_sector | 43.1% | 39.6% | 36.9% | 69.3% | 95.1% | 11.8% | 41.2% |
| D | RM rule: money in -20% | 71.7% | 67.6% | 61.9% | 83.5% | 98.7% | 12.9% | 68.1% |

## 2. Candidates added to S0 (central, banks A-D pooled) and the decision rules

| Candidate | Question | Metric | S0 | S0 + candidate | Gain (95% CI) | Gain rule | FP rule (every bank) | Ablation keeps half | Development reading |
|---|---|---|---|---|---|---|---|---|---|
| C1 logistic h30 | E1 | early30 | 155/1620 | 157/1620 | 0.1 pts [0.0, 0.4] | no | yes | yes | fails |
| C3 boosting h30 | E1 | early30 | 155/1620 | 159/1620 | 0.2 pts [0.1, 0.6] | no | yes | yes | fails |
| C1 logistic h60 | E1 | early60 | 134/1620 | 135/1620 | 0.1 pts [0.0, 0.4] | no | yes | yes | fails |
| C3 boosting h60 | E1 | early60 | 134/1620 | 139/1620 | 0.3 pts [0.1, 0.7] | no | yes | yes | fails |
| C1 logistic h90 | E1 | early90 | 111/1620 | 111/1620 | 0.0 pts [0.0, 0.2] | no | yes | no | fails |
| C3 boosting h90 | E1 | early90 | 111/1620 | 115/1620 | 0.2 pts [0.1, 0.6] | no | yes | yes | fails |
| C4 after-onset | E2 | det60 | 525/1620 | 580/1620 | 3.4 pts [2.6, 4.4] | yes | yes | yes | **passes** |

Gain rule: at least 2 points (E1) or 3 points (E2) with the interval above 0. Added systems contain S0's warnings, so no decliner is lost; the interval is that of the newly detected share.


## 3. Stress-set false positives by bank (central)

| Candidate | A | B | C | D |
|---|---|---|---|---|
| C1 logistic h30 | 40.5% -> 41.0% | 17.9% -> 18.4% | 56.3% -> 56.8% | 37.9% -> 38.4% |
| C3 boosting h30 | 40.5% -> 40.9% | 17.9% -> 18.4% | 56.3% -> 56.7% | 37.9% -> 38.4% |
| C1 logistic h60 | 40.5% -> 41.0% | 17.9% -> 18.4% | 56.3% -> 56.8% | 37.9% -> 38.4% |
| C3 boosting h60 | 40.5% -> 41.0% | 17.9% -> 18.4% | 56.3% -> 56.8% | 37.9% -> 38.4% |
| C1 logistic h90 | 40.5% -> 41.0% | 17.9% -> 18.4% | 56.3% -> 56.8% | 37.9% -> 38.4% |
| C3 boosting h90 | 40.5% -> 41.0% | 17.9% -> 18.4% | 56.3% -> 56.8% | 37.9% -> 38.4% |
| C4 after-onset | 40.5% -> 41.0% | 17.9% -> 18.4% | 56.3% -> 56.8% | 37.9% -> 38.4% |

## 4. Regimes (pooled A-D, added)

| Candidate | Metric | pessimistic | central | favourable |
|---|---|---|---|---|
| C1 logistic h30 | early30 | 152/1620 -> 153/1620 | 155/1620 -> 157/1620 | 187/1620 -> 191/1620 |
| C3 boosting h30 | early30 | 152/1620 -> 154/1620 | 155/1620 -> 159/1620 | 187/1620 -> 195/1620 |
| C1 logistic h60 | early60 | 132/1620 -> 133/1620 | 134/1620 -> 135/1620 | 155/1620 -> 159/1620 |
| C3 boosting h60 | early60 | 132/1620 -> 137/1620 | 134/1620 -> 139/1620 | 155/1620 -> 164/1620 |
| C1 logistic h90 | early90 | 110/1620 -> 110/1620 | 111/1620 -> 111/1620 | 121/1620 -> 122/1620 |
| C3 boosting h90 | early90 | 110/1620 -> 113/1620 | 111/1620 -> 115/1620 | 121/1620 -> 124/1620 |
| C4 after-onset | det60 | 511/1620 -> 569/1620 | 525/1620 -> 580/1620 | 526/1620 -> 559/1620 |

## 5. Calibration and ranking of the early-warning models (central, pre-onset rows, per bank)

| Bank | Model | Base rate | Brier | PR-AUC |
|---|---|---|---|---|
| A | C1 logistic h30 | 0.00176 | 0.22482 | 0.0028 |
| A | C2 hazard h60 | 0.00352 | 0.48727 | 0.0048 |
| A | C2 hazard h90 | 0.00527 | 0.66709 | 0.0063 |
| A | C3 boosting h30 | 0.00176 | 0.22409 | 0.0036 |
| A | C1 logistic h60 | 0.00352 | 0.23283 | 0.0046 |
| A | C3 boosting h60 | 0.00352 | 0.21549 | 0.0044 |
| A | C1 logistic h90 | 0.00527 | 0.23904 | 0.0059 |
| A | C3 boosting h90 | 0.00527 | 0.22481 | 0.0058 |
| B | C1 logistic h30 | 0.0024 | 0.2383 | 0.0041 |
| B | C2 hazard h60 | 0.00476 | 0.53093 | 0.0063 |
| B | C2 hazard h90 | 0.00719 | 0.72579 | 0.0085 |
| B | C3 boosting h30 | 0.0024 | 0.22561 | 0.004 |
| B | C1 logistic h60 | 0.00476 | 0.24377 | 0.0061 |
| B | C3 boosting h60 | 0.00476 | 0.23261 | 0.0064 |
| B | C1 logistic h90 | 0.00719 | 0.24682 | 0.0081 |
| B | C3 boosting h90 | 0.00719 | 0.23239 | 0.0085 |
| C | C1 logistic h30 | 0.003 | 0.22712 | 0.006 |
| C | C2 hazard h60 | 0.00602 | 0.49814 | 0.0097 |
| C | C2 hazard h90 | 0.00902 | 0.6834 | 0.0126 |
| C | C3 boosting h30 | 0.003 | 0.22506 | 0.0064 |
| C | C1 logistic h60 | 0.00602 | 0.23493 | 0.0095 |
| C | C3 boosting h60 | 0.00602 | 0.22478 | 0.0093 |
| C | C1 logistic h90 | 0.00902 | 0.24047 | 0.0124 |
| C | C3 boosting h90 | 0.00902 | 0.22649 | 0.0122 |
| D | C1 logistic h30 | 0.00368 | 0.23655 | 0.0065 |
| D | C2 hazard h60 | 0.00735 | 0.52257 | 0.0105 |
| D | C2 hazard h90 | 0.01106 | 0.71304 | 0.0141 |
| D | C3 boosting h30 | 0.00368 | 0.2251 | 0.0068 |
| D | C1 logistic h60 | 0.00735 | 0.24159 | 0.0103 |
| D | C3 boosting h60 | 0.00735 | 0.23516 | 0.0104 |
| D | C1 logistic h90 | 0.01106 | 0.2448 | 0.0136 |
| D | C3 boosting h90 | 0.01106 | 0.23698 | 0.0125 |

Models are fitted with balanced class weights, so their probabilities are not calibrated; a PR-AUC near the base rate means no ranking ability. No probability is shown to an RM (D-2).


## 6. Weekly 7-day track (W1, banks A, C, D; bank B not supported)

| Bank | Regime | S0 warned >= 7 d before onset | S0 + W1 | stress FP S0 | stress FP S0 + W1 |
|---|---|---|---|---|---|
| A | pessimistic | 34/270 | 36/270 | 40.5% | 41.0% |
| A | central | 35/270 | 37/270 | 40.5% | 41.0% |
| A | favourable | 44/270 | 46/270 | 40.4% | 40.9% |
| C | pessimistic | 75/450 | 79/450 | 56.3% | 56.8% |
| C | central | 78/450 | 81/450 | 56.3% | 56.8% |
| C | favourable | 94/450 | 98/450 | 56.3% | 56.8% |
| D | pessimistic | 47/540 | 51/540 | 37.9% | 38.4% |
| D | central | 50/540 | 54/540 | 37.9% | 38.4% |
| D | favourable | 61/540 | 65/540 | 37.9% | 38.3% |

## 7. By pathway (bank A, central): S0 against the E2 candidate

| Pathway | n | S0 early 60 | S0 detected within 60 d | S0 + C4 detected within 60 d |
|---|---|---|---|---|
| P01 | 47 | 8 | 10 | 11 |
| P02 | 12 | 1 | 2 | 2 |
| P03 | 28 | 2 | 9 | 14 |
| P04 | 38 | 3 | 15 | 15 |
| P05 | 26 | 6 | 11 | 11 |
| P06 | 21 | 1 | 1 | 1 |
| P07 | 26 | 4 | 15 | 16 |
| P08 | 20 | 3 | 7 | 7 |
| P09 | 19 | 3 | 6 | 6 |
| P10 | 13 | 0 | 10 | 10 |
| P11 | 13 | 0 | 11 | 12 |
| P12 | 7 | 0 | 4 | 4 |

## 8. E2 candidate: within-seed check, ablation and false alerts (central)

| Form | Columns (bank A) | S0 | S0 + C4, leave one seed out | S0 + C4, random customer halves | stress-set FP (halves) |
|---|---|---|---|---|---|
| C4 after-onset | 21 | 525/1620 | 580/1620 | 584/1620 | A 41.0% / B 18.4% / C 56.8% / D 38.4% |
| C4 after-onset without whole-payer and renewals | 19 | 525/1620 | 577/1620 | 579/1620 | A 41.0% / B 18.4% / C 56.8% / D 38.4% |

The ablation removes `payer_lost_n` and `payer_lost_share` in banks A, C and D. Bank B delivers neither; `fac_renewal` is not in the Phase 5 form. The halves check has no pre-set bar; it is reported only.


False alerts per 100 stress-set customer-months:

| Bank | S0 | S0 + C4 |
|---|---|---|
| A | 1.602 (2330 in 145408) | 1.638 (2382 in 145408) |
| B | 0.712 (981 in 137843) | 0.738 (1017 in 137843) |
| C | 2.421 (3363 in 138916) | 2.478 (3442 in 138916) |
| D | 1.445 (1961 in 135706) | 1.472 (1997 in 135706) |

## 9. Not produced in this development run

- Share of business already lost at the first warning (needs the generator's latent path).
- Results by feed state (months late or missing at assessment).
- Lead-time quantiles, precision without distress and look-alikes by pattern are in `p7_dev.json`, not tabulated here.


## 10. Development reading

- Candidates meeting every rule on development, to be frozen for validation: C4 after-onset.

- **E1 (early warning): no candidate meets the rules.** Gains are 0 to 0.3 points at every horizon. Under the protocol, today's engine is kept for early warning.
- C4 answers E2: **detection after onset, not early warning.**
- W1 (weekly, h = 7) has no pre-registered decision rule (rule 1 names h = 30 and 60). It is reported only and not frozen; it adds 2 to 4 decliners per bank at +0.5 points of stress-set false positives.
- Today's engine's 60-day early recall is below its chance level in bank(s) B, C, D.
- Baselines (lag-12, level-6, RM rule, Gregorian-only) reach higher recall only by warning 76% to 99% of stress-set customers. Their recall stays near their own chance level.
- **Risk for validation:** every threshold sits at S0 + 0.5 points by construction. So each bank's false-positive rule is close to a coin flip on new seeds, and all four must hold. The C4 gain is 3.4 points against a 3-point bar, with a lower interval bound of 2.6 points.

