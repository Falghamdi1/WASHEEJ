# Program Stage 2: E2 bank-level distribution analysis

**SYNTHETIC DATA ONLY.** 7 Dec 2026. Section 1 to 3 use development data only; section 4 (validation aggregates for V1) was written after the V2 freeze and is not used for V2. *E2 detects deterioration after it has begun. It is not evidence of early prediction.*

## 1. Healthy-customer score distributions (development, LightGBM out-of-fold, maximum score per stress-set customer)

| Bank | Seed | Calendar start | S0 stress rate % | Median | 90th | 99th | 99.9th | Share >= 0.3 (%) |
|---|---|---|---|---|---|---|---|---|
| A | 1 | 2023-02 | 39.3 | 0.01346 | 0.0706 | 0.37667 | 0.67349 | 1.63 |
| A | 2 | 2023-05 | 39.6 | 0.01355 | 0.06315 | 0.37589 | 0.66372 | 1.26 |
| A | 3 | 2022-11 | 42.5 | 0.01542 | 0.07557 | 0.33195 | 0.69727 | 1.26 |
| B | 1 | 2023-02 | 18.0 | 0.02041 | 0.08549 | 0.29722 | 0.56946 | 0.98 |
| B | 2 | 2023-05 | 18.1 | 0.01526 | 0.05501 | 0.22941 | 0.49176 | 0.53 |
| B | 3 | 2022-11 | 17.5 | 0.01237 | 0.04638 | 0.1749 | 0.44563 | 0.38 |
| C | 1 | 2023-02 | 57.4 | 0.02718 | 0.12066 | 0.4777 | 0.77412 | 2.02 |
| C | 2 | 2023-05 | 56.4 | 0.02577 | 0.12402 | 0.46369 | 0.82543 | 2.71 |
| C | 3 | 2022-11 | 55.2 | 0.02397 | 0.09778 | 0.36201 | 0.73189 | 1.94 |
| D | 1 | 2023-02 | 38.2 | 0.03491 | 0.1474 | 0.51372 | 0.86459 | 3.02 |
| D | 2 | 2023-05 | 37.1 | 0.03189 | 0.11966 | 0.42743 | 0.6991 | 2.38 |
| D | 3 | 2022-11 | 38.4 | 0.03397 | 0.14343 | 0.44966 | 0.74631 | 2.46 |

The median and 90th percentile are stable; the **99th and 99.9th percentiles, which set the operating point, move between seeds** (bank B 99.9th 0.57 / 0.49 / 0.45; bank D 0.86 / 0.70 / 0.75). Bank B and bank D sit at opposite ends of the score scale (B's medians 0.012 to 0.020, D's 0.032 to 0.035).
Seed 1 (calendar start Feb 2023) has the heaviest tail in banks A, B and D; with three seeds this is an observation, not a finding about calendars.

## 2. Realized operating-point error by bank (development, held-out transfer)

| Bank | beta 0.50: mean / worst | beta 0.25: mean / worst | beta 0.10: mean / worst |
|---|---|---|---|
| A | +0.57 / +0.89 | +0.25 / +0.44 | +0.10 / +0.15 |
| B | +0.68 / +1.52 | +0.30 / +0.83 | +0.15 / +0.45 |
| C | +0.57 / +0.78 | +0.26 / +0.39 | +0.08 / +0.23 |
| D | +0.53 / +0.87 | +0.26 / +0.40 | +0.08 / +0.16 |

Bank B has the largest scatter (held-out seed 1 +1.52 at `beta` 0.50). Between-bank differences are small next to the seed-to-seed scatter inside a bank (three values per bank), so **a bank-specific margin cannot be estimated reliably and is not introduced**.

## 3. Segments (development, V2-G at `beta` 0.10, held-out)

Decliners detected within 60 days after onset, S0 against S0 + V2-G (central, A-D pooled):

| Segment | Decliners | S0 | S0 + V2-G | Gain (points) |
|---|---|---|---|---|
| size: large | 147 | 44 | 63 | 12.9 |
| size: medium | 411 | 139 | 166 | 6.6 |
| size: micro | 376 | 118 | 136 | 4.8 |
| size: small | 686 | 224 | 275 | 7.4 |
| sector: construction | 181 | 66 | 87 | 11.6 |
| sector: food_restaurants | 203 | 55 | 61 | 3.0 |
| sector: healthcare | 196 | 57 | 72 | 7.7 |
| sector: logistics | 174 | 59 | 76 | 9.8 |
| sector: manufacturing | 163 | 57 | 69 | 7.4 |
| sector: real_estate | 164 | 43 | 61 | 11.0 |
| sector: retail | 206 | 76 | 83 | 3.4 |
| sector: technology | 176 | 53 | 63 | 5.7 |
| sector: wholesale | 157 | 59 | 68 | 5.7 |
| pathway P01 | 280 | 34 | 53 | 6.8 |
| pathway P02 | 77 | 4 | 9 | 6.5 |
| pathway P03 | 181 | 64 | 83 | 10.5 |
| pathway P04 | 229 | 87 | 87 | 0.0 |
| pathway P05 | 147 | 55 | 55 | 0.0 |
| pathway P06 | 129 | 23 | 23 | 0.0 |
| pathway P07 | 147 | 70 | 86 | 10.9 |
| pathway P08 | 116 | 24 | 26 | 1.7 |
| pathway P09 | 115 | 34 | 51 | 14.8 |
| pathway P10 | 77 | 42 | 55 | 16.9 |
| pathway P11 | 78 | 66 | 76 | 12.8 |
| pathway P12 | 44 | 22 | 36 | 31.8 |

Pathways P04, P05 and P06 gain nothing and P08 almost nothing (+1.7 points); P12 (+31.8), P10 (+16.9), P09 (+14.8) and P11 (+12.8) gain most. Gains by bank: A +7.0, B +4.2, C +7.3, D +8.9 points.

## 4. Validation aggregates for V1 (not used for V2)

Share of stress customers with a V1 score at or above 0.3, development against validation (three seeds each): A 1.26-1.63 against 0.89-1.11; **B 0.38-0.98 against 0.68-1.36**; C 1.94-2.71 against 2.02-2.48; D 2.38-3.02 against 1.90-2.54.
Bank B's tail is heavier on validation; A is lighter; C and D stay inside the development range. This is consistent with a bank-specific shift in B, and with ordinary sampling for the others.
