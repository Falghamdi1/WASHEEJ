# Detection methodology and results (Phase 2, 17 Nov 2026)

Code: `washeej/calendar.py`, `washeej/baselines.py`, `washeej/detect.py`, `eval/detection_eval.py`, `code/analysis_v2/sector_baseline_retest.py`. Tests: `tests/test_detection.py`.

## 1. Real-data re-test of the Hijri layer (SAMA weekly POS, real)
Output: `data/processed/analysis_results/sector_baseline_retest_output.txt`. Test years from 2023-07-02 and 2024-07-07 (104 weeks, 16 Hijri-event weeks per series).

**What changed vs the 15 Nov test:** the regression trains from July 2021, not May 2020. All methods are compared at one fixed threshold (actual more than 15% below expected). A Hijri-corrected same-week-last-year (`lag52_hijri`) is added.

**Findings [F]:**
- The original weak sector baseline was caused by the 2020 trend. Training from 2021 cuts Gregorian-model error in non-event weeks from 25.6% to 9.5% (restaurants), 43.1% to 17.9% (hotels) and 45.0% to 5.0% (gas stations).
- With the trend fixed, the Hijri terms help in event weeks in 4 of 5 series (MAPE, Gregorian to Gregorian + Hijri):
  - Total 18.0 to 11.8
  - Restaurants 22.6 to 12.4
  - Clothing 55.8 to 28.9
  - Gas 6.4 to 4.7
  - Hotels is the exception: 33.7 to 37.7
- **The earlier finding "Hijri raises false decline alerts" is weaker after the fix, but not gone.** Two things changed together (training from 2021 and one fixed 15% threshold instead of -2 x in-sample SD), so the change cannot be credited to the trend alone. At the fixed 15% threshold, the Hijri model raises equal or fewer alerts than the Gregorian-only model in all 5 series (Total 11 vs 11, Restaurants 20 vs 21, Hotels 44 vs 46, Clothing 24 vs 30, Gas 1 vs 2). Over all weeks the Hijri model raises equal or fewer alerts than the Gregorian-only model in all 5 series; in non-event weeks it raises slightly more in 2 of 5 (Total 7 vs 8, Restaurants 13 vs 15) and its non-event error is slightly higher (Total 7.5% vs 8.2%, Restaurants 9.5% vs 10.3%).
- **Same-week-last-year is still strong.** It has the lowest error in non-event weeks for Total and Gas, and the fewest 15% alerts in 4 of 5 series. Its weakness is event weeks: Clothing 81.7% event-week MAPE vs 28.9% for the Hijri regression.
- `lag52_hijri` beats `lag52` in event weeks for Total (+0.089 log points, 95% CI +0.024 to +0.164) and Clothing (+0.203, CI +0.061 to +0.387). It is worse for Gas (-0.062, CI -0.124 to -0.009).

**Limits:** aggregate consumer card spending, 2 test years, 4 of 17 sectors. This says nothing about corporate banking flows.

## 2. Customer baselines (one interface, `washeej/baselines.py`)
Each customer × measure series is modelled as log(weekly SAR + c). Models train on up to 3 years before 2024-07-06 and predict the next 52 weeks. Sigma (band width) comes from a rolling-origin forecast: refit without the last training year, then predict that year. That way the band reflects out-of-sample error.

| Method | Idea |
|---|---|
| `lag52` | same week last year + recent growth (simple baseline) |
| `greg` | per-customer OLS, trend + Fourier + salary week (Gregorian-only baseline) |
| `lag52_hijri` | lag52 corrected for calendar movement, coefficients pooled per sector |
| `pooled_greg` | customer level, damped robust trend, amplitude × a sector seasonal profile pooled across the sector's customers (Gregorian features; ablation) |
| `pooled_hijri` | same with Hijri features |

Detection watches the collections measures (`collections_total`, `pos_collections`, `transfer_collections`). Payroll and operating payments are left to diagnosis, because their weekly series are lumpy (monthly runs).

## 3. Detector
- **Persistent breach:** over an 8-week window, at least 6 weeks have z below -1, mean z is at most -1.5, and actual is at least 15% below expected.
- **Product dormancy:** a product used in at least 80% of the prior 12 months has had no usage for longer than its dormancy window. Payroll is 70 days, so one missing monthly run is tolerated. The first version (45 days) raised false alerts when a single payroll posting was quarantined as bad data.
- **Two tiers:**
  - **Alert:** the calendar-aware baseline (`pooled_hijri`) and same-week-last-year (`lag52`) both fire in the same week, or a product went dormant.
  - **Watch:** only one of them fires.
- **Tuning:** the rule thresholds were chosen by grid search on the SYNTHETIC dev set only (window 6/8, breach weeks 4-6, mean-z 1.2-1.8, materiality 15-25%). All methods use the same rule. The holdout set has not been used.

## 4. Results: SYNTHETIC dev set, detection stage only
`data/processed/analysis_results/synthetic_detection_dev.json.txt`. 400 fictional customers: 118 should be flagged, 282 should not. Test year 2024-07-07 to 2025-06-28, which includes Ramadan and both Eids of 2025. **Tuned on this set, so these numbers are optimistic. The holdout result is the one to quote.**

| Method | Precision | Recall | False-alert rate | Median delay (weeks) | False alerts in / outside Hijri windows |
|---|---|---|---|---|---|
| lag52 | 0.877 | 0.907 | 5.3% | 9.6 | 8 / 12 |
| greg (Gregorian-only) | 0.620 | 0.966 | 24.8% | 9.0 | 55 / 20 |
| lag52_hijri | 0.838 | 0.924 | 7.4% | 9.6 | 10 / 16 |
| pooled_greg | 0.663 | 0.966 | 20.6% | 9.1 | 47 / 17 |
| pooled_hijri | 0.822 | 0.941 | 8.5% | 8.9 | 15 / 15 |
| **WASHEEJ tier "alert"** | **0.938** | **0.898** | **2.5%** | 9.9 | 4 / 6 |
| WASHEEJ alert or watch | 0.783 | 0.949 | 11.0% | 8.5 | 21 / 27 |

**Reading this honestly:**
- **Hijri features matter most against Gregorian-only models.** Adding them cuts false alerts inside Hijri windows from 47 to 15 (pooled) and the false-alert rate from 20.6% to 8.5%.
- **Same-week-last-year is the best single method on precision.** The calendar-aware model has higher recall (0.941 vs 0.907) and a shorter delay.
- **Requiring both to agree gives the best precision.** It costs one true positive against lag52 and five against pooled_hijri.
- **Recall is lowest for partial migration (0.73) and contraction (0.84).** These are the smaller, slower changes.
- **Temporary disruptions lasting 4+ weeks are sometimes alerted** (11% at tier "alert"). At detection time they look identical to a lasting drop; diagnosis has to separate them.
- **Precision depends on the share of declining customers.** The dev set is enriched to 29.5% positives; real portfolios have far fewer, so precision on a real portfolio would be lower.

## 5. Open issues
- The models are fitted once at the test start and not refitted during the test year. A production system would refit monthly and exclude alerted periods.
- Sparse-history customers (onboarded 2024) get the sector profile and a flat level, with no lag-52 value. They produce no alerts in dev; that may be a missed-detection risk, not a strength.
- The salary-day feature (27th) does not match every customer's payday in the simulator (25th-28th or 1st). This is intentional, to test the assumption.
