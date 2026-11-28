# Program Phase 7: sealed test of the frozen E2 candidate (C4 after-onset)

**SYNTHETIC DATA ONLY.** Generator-only result: no domain review and no pilot data (D-6, D-7). Nothing here is a real-world
performance claim. Scored **once** by `python -m eval.p7_sealed score`. Datasets: p7fr_p6v4_<bank>_<regime>_test1-4 (seeds 83001-83004), first-release copies,
fingerprinted before scoring (`24_Phase7_sealed_fingerprint.json`). Frozen file sha256 `de7640ddf9e3fe6e...`.
The test split has its own calendar and test-only decliner variants (unseen shapes, severity, combined pathways).
Question E2: **detection within 60 days after onset. This is not early warning.**

## 1. Decision rules (central, banks A-D pooled)

| Rule | Result |
|---|---|
| Detected within 60 days: S0 -> S0 + C4 | 712/2160 -> 791/2160 |
| Gain (95% interval) | 3.7 pts [2.9, 4.5] |
| 1. Gain at least 3 points, interval above 0 | met |
| 2. Stress-set false positives within S0 + 0.5 points in every bank | **not met** |
| 3. At least half the gain kept without whole-payer indicators | met |
| **Sealed-test reading** | **fails** |

## 2. By bank (central; bank E reported apart, scored with bank A's frozen C4)

| Bank | S0 detected within 60 d | S0 + C4 | S0 + C4 without whole-payer | stress-set FP S0 | S0 + C4 | FP change (exact) | early 60 d |
|---|---|---|---|---|---|---|---|
| A | 135/360 | 150/360 | 149/360 | 40.4% | 40.9% | +30 of 5400 (+0.556 pts) | 7.8% -> 7.8% |
| B | 110/480 | 126/480 | 126/480 | 18.6% | 19.2% | +33 of 5280 (+0.625 pts) | 3.8% -> 3.8% |
| C | 240/600 | 271/600 | 266/600 | 58.8% | 59.1% | +12 of 5160 (+0.233 pts) | 15.0% -> 15.2% |
| D | 227/720 | 244/720 | 245/720 | 37.7% | 38.0% | +11 of 5040 (+0.218 pts) | 7.6% -> 7.9% |
| E | 167/480 | 199/480 | 195/480 | 40.7% | 41.3% | +31 of 5280 (+0.587 pts) | 6.2% -> 6.7% |

### Baselines on the same test copies (central; computed after the sealed decision, not part of it)

| Bank | Baseline | detected within 60 d | stress-set FP | early 60 d | chance early 60 |
|---|---|---|---|---|---|
| A | Detector only: lag12 | 255/360 | 87.9% | 40.3% | 37.9% |
| A | Detector only: level6 | 264/360 | 95.2% | 41.1% | 42.1% |
| A | Detector only: level6_sector | 269/360 | 95.6% | 43.6% | 42.4% |
| A | RM rule: money in -20% | 325/360 | 98.7% | 68.6% | 69.1% |
| A | RM rules combined (any of the four) | 335/360 | 99.4% | 74.4% | 75.5% |
| A | B2 Gregorian-only | 94/360 | 77.1% | 10.6% | 13.1% |
| B | Detector only: lag12 | 273/480 | 83.7% | 32.9% | 32.4% |
| B | Detector only: level6 | 304/480 | 93.7% | 36.5% | 38.2% |
| B | Detector only: level6_sector | 301/480 | 94.2% | 36.9% | 38.5% |
| B | RM rule: money in -20% | 354/480 | 96.5% | 53.1% | 54.4% |
| B | RM rules combined (any of the four) | 377/480 | 98.0% | 58.1% | 59.8% |
| B | B2 Gregorian-only | 123/480 | 75.6% | 12.1% | 12.8% |
| C | Detector only: lag12 | 382/600 | 90.2% | 36.5% | 38.0% |
| C | Detector only: level6 | 426/600 | 96.5% | 41.8% | 43.2% |
| C | Detector only: level6_sector | 417/600 | 96.2% | 42.0% | 42.9% |
| C | RM rule: money in -20% | 513/600 | 99.1% | 69.2% | 68.5% |
| C | RM rules combined (any of the four) | 540/600 | 99.6% | 73.8% | 74.4% |
| C | B2 Gregorian-only | 167/600 | 76.0% | 13.0% | 13.0% |
| D | Detector only: lag12 | 475/720 | 88.1% | 37.4% | 37.9% |
| D | Detector only: level6 | 496/720 | 95.5% | 40.7% | 42.4% |
| D | Detector only: level6_sector | 495/720 | 95.5% | 38.8% | 41.5% |
| D | RM rule: money in -20% | 622/720 | 98.3% | 66.5% | 69.5% |
| D | RM rules combined (any of the four) | 648/720 | 99.2% | 72.8% | 74.8% |
| D | B2 Gregorian-only | 230/720 | 78.0% | 13.1% | 14.3% |
| E | Detector only: lag12 | 303/480 | 89.2% | 30.6% | 35.6% |
| E | Detector only: level6 | 318/480 | 95.5% | 32.7% | 42.1% |
| E | Detector only: level6_sector | 307/480 | 95.6% | 32.9% | 41.9% |
| E | RM rule: money in -20% | 397/480 | 98.5% | 63.7% | 68.2% |
| E | RM rules combined (any of the four) | 417/480 | 99.3% | 69.4% | 74.3% |
| E | B2 Gregorian-only | 142/480 | 77.0% | 11.5% | 13.9% |

The baselines detect more decliners than S0 + C4, but only by warning 76% to 99.6% of stress-set customers (healthy and recovering), against 19% to 59% for S0 + C4. Lag-12 is the monthly analogue of lag-52.


## 3. Regimes (pooled A-D, detected within 60 days)

| Form | pessimistic | central | favourable |
|---|---|---|---|
| C4 after-onset | 705/2160 -> 786/2160 | 712/2160 -> 791/2160 | 695/2160 -> 749/2160 |
| C4 after-onset without whole-payer and renewals | 705/2160 -> 782/2160 | 712/2160 -> 786/2160 | 695/2160 -> 748/2160 |

## 4. Test-only decliner variants (central, banks A-D pooled, detected within 60 days)

| Variant group | S0 | S0 + C4 |
|---|---|---|
| standard | 492/1418 | 554/1418 |
| unseen shape | 176/608 | 191/608 |
| combined pathways | 60/188 | 62/188 |

Groups can overlap (a combined pathway may also have an unseen shape).


## 5. Bank E mapping (unseen schema, central delivery files)

| Dataset | Source fields | Auto-mapped | Auto and correct | Sent to a person | Unmapped | Silent wrong (auto, wrong) | Critical auto-mapped | Money-in months off > 1 SAR after a person's answers |
|---|---|---|---|---|---|---|---|---|
| p6v4_e_central_test1 | 8 | 0 | 0 | 2 | 6 | 0 | 0 | 0 of 71843 |
| p6v4_e_central_test2 | 8 | 0 | 0 | 2 | 6 | 0 | 0 | 0 of 71852 |
| p6v4_e_central_test3 | 8 | 0 | 0 | 2 | 6 | 0 | 0 | 0 of 71855 |
| p6v4_e_central_test4 | 8 | 0 | 0 | 2 | 6 | 0 | 0 | 0 of 71861 |

## 6. What this does and does not mean

- **The frozen C4 fails the sealed test under the pre-registered rules.** It is not recommended for integration. The rules are not changed after the fact, and the threshold is not retuned on test data.

- False-positive limit exceeded (exact counts, central): bank A 30 more stress-set customers warned, limit 27 (3 over); bank B 33 more stress-set customers warned, limit 26 (7 over); bank E 31 more stress-set customers warned, limit 26 (5 over). Bank E is reported apart and is not part of the decision.

- The detection gain itself held: rules 1 and 3 are met. The failure is the false-positive cost. Every threshold was set at S0 + 0.5 points on development data, so each bank's false-positive rule was close to a coin flip on new seeds (flagged as a risk in documents 21 and 23).
- Data quality: the loader reported 'warn' for all 60 test datasets. The warnings match validation (payroll employees at most the employee count; workbook sentiment), plus one new to the test split: event dates inside the data window. No dataset failed.
- Bank E mapping: **the automatic mapper recognised 0 of 8 fields on the unseen schema.** It proposed 2 for a person to confirm and left 6 unmapped, so a person had to supply every field. The reconciliation (money in matched the monthly table in every customer-month, within 1 SAR) only shows the data were right after those answers.
- Generator-only: the same generator made development, validation and test data, so its assumptions (how decliners lose payers, how events appear) are not tested by this pass.
- Early warning (E1): no candidate passed development; today's engine is kept.
- The sealed seeds are now used up. Never rerun `p7_sealed score`.

