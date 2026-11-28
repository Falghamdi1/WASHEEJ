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

