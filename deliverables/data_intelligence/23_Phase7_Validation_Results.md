# Program Phase 7: validation result for the frozen E2 candidate (C4 after-onset)

**SYNTHETIC DATA ONLY.** Generator-only result: no domain review and no pilot data (D-6, D-7), so nothing here is a
real-world performance claim. Validation version **1 of 3**, scored once by `python -m eval.p7_validate validate` with the
frozen file `22_Phase7_frozen_C4.json` (sha256 `de7640ddf9e3fe6e...`). Datasets: p7fr_p6v4_<bank>_<regime>_val1-3 (seeds 82001-82003), first-release copies.
Question E2: **detection within 60 days after onset. This is not early warning.** Early warning (E1) had no candidate
pass on development, so today's engine is kept for it (`21` section 10).

## 1. Decision rules (protocol 20 section 8; central, banks A-D pooled)

| Rule | Result |
|---|---|
| Detected within 60 days: S0 -> S0 + C4 | 538/1620 -> 603/1620 |
| Gain (95% interval) | 4.0 pts [3.2, 5.1] |
| 1. Gain at least 3 points, interval above 0 | met |
| 2. Stress-set false positives within S0 + 0.5 points in every bank | met |
| 3. At least half the gain kept without whole-payer indicators | met |
| **Validation reading** | **passes** |

## 2. By bank (central)

| Bank | S0 detected within 60 d | S0 + C4 | S0 + C4 without whole-payer | Development (S0 -> S0 + C4) | stress-set FP S0 | stress-set FP S0 + C4 | FP change |
|---|---|---|---|---|---|---|---|
| A | 88/270 | 103/270 | 100/270 | 101/270 -> 109/270 | 39.5% | 40.0% | +0.50 pts |
| B | 81/360 | 95/360 | 95/360 | 71/360 -> 90/360 | 19.7% | 20.0% | +0.35 pts |
| C | 188/450 | 209/450 | 205/450 | 181/450 -> 198/450 | 56.5% | 56.8% | +0.28 pts |
| D | 181/540 | 196/540 | 196/540 | 172/540 -> 183/540 | 38.3% | 38.7% | +0.42 pts |

### Baselines on the same copies (central; computed after the decision, not part of it)

| Bank | System | detected within 60 d | stress-set FP | early 60 d | chance early 60 |
|---|---|---|---|---|---|
| A | S0 + C4 | 103/270 | 40.0% |  |  |
| A | Detector only: lag12 | 169/270 | 88.4% | 33.0% | 35.8% |
| A | Detector only: level6 | 180/270 | 95.8% | 37.8% | 42.2% |
| A | Detector only: level6_sector | 181/270 | 96.0% | 39.3% | 43.2% |
| A | RM rule: money in -20% | 233/270 | 98.6% | 68.5% | 68.6% |
| A | RM rules combined (any of the four) | 243/270 | 99.2% | 75.6% | 74.3% |
| A | B2 Gregorian-only | 98/270 | 78.6% | 13.7% | 15.4% |
| B | S0 + C4 | 95/360 | 20.0% |  |  |
| B | Detector only: lag12 | 184/360 | 82.8% | 24.7% | 31.1% |
| B | Detector only: level6 | 214/360 | 94.4% | 36.4% | 38.1% |
| B | Detector only: level6_sector | 219/360 | 94.2% | 36.7% | 38.2% |
| B | RM rule: money in -20% | 256/360 | 96.2% | 55.6% | 54.0% |
| B | RM rules combined (any of the four) | 278/360 | 97.8% | 60.6% | 60.2% |
| B | B2 Gregorian-only | 94/360 | 75.8% | 11.4% | 13.4% |
| C | S0 + C4 | 209/450 | 56.8% |  |  |
| C | Detector only: lag12 | 287/450 | 89.5% | 38.0% | 38.3% |
| C | Detector only: level6 | 321/450 | 96.1% | 42.7% | 43.5% |
| C | Detector only: level6_sector | 322/450 | 96.5% | 43.1% | 43.7% |
| C | RM rule: money in -20% | 394/450 | 98.8% | 67.3% | 69.1% |
| C | RM rules combined (any of the four) | 407/450 | 99.2% | 72.7% | 74.9% |
| C | B2 Gregorian-only | 149/450 | 75.1% | 13.6% | 13.3% |
| D | S0 + C4 | 196/540 | 38.7% |  |  |
| D | Detector only: lag12 | 346/540 | 88.0% | 34.8% | 36.4% |
| D | Detector only: level6 | 358/540 | 95.3% | 35.6% | 42.2% |
| D | Detector only: level6_sector | 363/540 | 95.1% | 38.3% | 42.1% |
| D | RM rule: money in -20% | 450/540 | 98.4% | 63.0% | 69.4% |
| D | RM rules combined (any of the four) | 479/540 | 99.1% | 67.8% | 75.2% |
| D | B2 Gregorian-only | 138/540 | 77.4% | 10.7% | 13.4% |

The baselines warn 75% to 99.2% of stress-set customers (healthy and recovering). Lag-12 is the monthly analogue of lag-52.


## 3. Regimes (pooled A-D, detected within 60 days)

| Form | pessimistic | central | favourable |
|---|---|---|---|
| C4 after-onset | 534/1620 -> 603/1620 | 538/1620 -> 603/1620 | 533/1620 -> 577/1620 |
| C4 after-onset without whole-payer and renewals | 534/1620 -> 599/1620 | 538/1620 -> 596/1620 | 533/1620 -> 574/1620 |

## 4. Early warning unchanged and other figures (central)

| Bank | early 60 d S0 -> S0 + C4 | chance early 60 (S0) | precision | false alerts per 100 stress-set customer-months |
|---|---|---|---|---|
| A | 8.9% -> 8.9% | 9.6% | 8.1% -> 9.1% | 1.573 -> 1.614 |
| B | 2.8% -> 3.1% | 3.9% | 14.1% -> 15.4% | 0.806 -> 0.827 |
| C | 13.8% -> 13.8% | 14.7% | 9.8% -> 10.7% | 2.42 -> 2.469 |
| D | 7.0% -> 7.0% | 8.3% | 14.0% -> 14.7% | 1.458 -> 1.483 |

## 5. What this does and does not mean

- **Narrow margin, bank A:** 20 more stress-set customers warned of 4050 (0.494 points, exact counts); 1 more would have broken rule 2.

- A pass recommends only an integration **proposal**, which needs your approval, keeps the evidence gate and human review, and shows no probability (D-2). It needs event-level data from the bank and an event-level evidence tool.
- The result is generator-only. The generator decides how decliners lose payers and how events appear; a real bank's data may differ.
- C4 mostly adds later catches, not earlier ones; it is detection after onset.
- The sealed test (seeds 83001-83004, with bank E) is generated only if you approve it, and is scored once.

