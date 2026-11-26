# Phase 4, step 4.1: original engine on generator-v3.1 development data

**SYNTHETIC DATA — fictional customers, not STC Bank data.** Protocol: `06_Phase4_Protocol.md`. Produced by `python -m eval.phase4_baseline`.
Development data only: 3 datasets per regime, 240 decliners and about 2,600 healthy customers per regime. Validation and test data were not read. The engine is unchanged.

## Reading

- **Early warning is not better than luck** in the pessimistic, central and optimistic regimes, and barely above it in the favourable one.
- **Healthy customers warned is a share over 48 months.** Per 100 customer-months it is 0.37, close to the same engine on the older stress data (0.35 on `team_v2s_c1`-`c3`, 24 months). Do not compare the two percentages directly.
- **The v3.0 flaw explained part of the healthy warnings, not all.** Liquidity evidence fell from 59% to 23% of sampled healthy warnings.
- **Benign patterns the engine still confuses most:** facility renewal (50% warned), treasury policy (31%), restructuring (22%). The generator is not changed in response to these (`08_v31_Realism_Targets.md`).

**Reading the tables.** `chance60` is the early60 that healthy customers would score at pseudo-onsets: what luck alone gives.

## Warning tier, primary onset

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| **early60** (9-month window) | **1.2%** | **1.2%** | **1.7%** | **3.3%** |
| chance60 | 2.9% | 2.9% | 2.9% | 2.9% |
| early60 minus chance (points) | -1.7 | -1.7 | -1.2 | +0.4 |
| early60, 6-month window / chance | 1.2% / 1.9% | 1.2% / 1.9% | 1.7% / 1.9% | 3.3% / 1.9% |
| early30 / chance | 1.2% / 3.4% | 1.2% / 3.4% | 2.1% / 3.4% | 4.6% / 3.4% |
| early90 / chance | 0.8% / 2.6% | 0.8% / 2.6% | 0.8% / 2.6% | 1.7% / 2.6% |
| recall within ~90 days after onset (not early) | 39.2% | 37.5% | 37.5% | 36.7% |
| precision, distress counted | 21.8% | 20.9% | 21.0% | 20.6% |
| precision, without distress | 19.3% | 18.5% | 18.5% | 18.1% |
| precision, distress counted false | 18.2% | 17.4% | 17.5% | 17.1% |
| F1 (same window) | 0.275 | 0.265 | 0.265 | 0.260 |
| healthy customers warned | 12.6% | 12.6% | 12.6% | 12.6% |
| false alerts per 100 customer-months | 0.375 | 0.375 | 0.3741 | 0.3741 |

## Warning tier, legacy onset

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| **early60** (9-month window) | **6.7%** | **6.2%** | **8.3%** | **10.0%** |
| chance60 | 3.2% | 3.2% | 3.1% | 3.1% |
| early60 minus chance (points) | +3.5 | +3.1 | +5.2 | +6.9 |
| early60, 6-month window / chance | 5.8% / 1.8% | 5.4% / 1.8% | 7.1% / 1.8% | 8.8% / 1.8% |
| early30 / chance | 13.8% / 3.5% | 11.7% / 3.5% | 13.8% / 3.5% | 14.6% / 3.5% |
| early90 / chance | 3.3% / 2.8% | 3.8% / 2.8% | 5.8% / 2.8% | 7.5% / 2.8% |
| recall within ~90 days after onset (not early) | 55.4% | 55.0% | 54.2% | 55.0% |
| precision, distress counted | 29.3% | 29.1% | 28.7% | 29.2% |
| precision, without distress | 27.4% | 27.1% | 26.8% | 27.2% |
| precision, distress counted false | 25.8% | 25.6% | 25.2% | 25.7% |
| F1 (same window) | 0.370 | 0.368 | 0.363 | 0.368 |
| healthy customers warned | 12.6% | 12.6% | 12.6% | 12.6% |
| false alerts per 100 customer-months | 0.375 | 0.375 | 0.3741 | 0.3741 |

## v3.0 (flawed cash model) beside v3.1, warning tier, primary onset

Same population of customers (same seeds). Only the cash movements differ; see `08_v31_Realism_Targets.md`.

| Measure | pessimistic: v3.0 → v3.1 | central: v3.0 → v3.1 | optimistic: v3.0 → v3.1 | favourable: v3.0 → v3.1 |
|---|---|---|---|---|
| early60 / chance60 | 3.3% / 5.1% → 1.2% / 2.9% | 3.3% / 5.1% → 1.2% / 2.9% | 4.2% / 5.0% → 1.7% / 2.9% | 5.4% / 5.0% → 3.3% / 2.9% |
| recall within ~90 days after onset | 42.5% → 39.2% | 40.4% → 37.5% | 40.8% → 37.5% | 39.2% → 36.7% |
| precision, distress counted | 15.8% → 21.8% | 15.2% → 20.9% | 15.3% → 21.0% | 14.8% → 20.6% |
| healthy customers warned | 21.4% → 12.6% | 21.4% → 12.6% | 21.3% → 12.6% | 21.3% → 12.6% |

**Findings that hold in both:** declines that show only in money in (pathways P01 and P02) rarely reach the warning tier, because the engine caps single-family evidence at Monitor.

## All systems, primary onset

Cells: early60 (chance60) / recall within ~90 days / precision with distress counted / healthy warned.

| System | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| WASHEEJ warning | 1.2% (2.9%) / 39.2% / 21.8% / 12.6% | 1.2% (2.9%) / 37.5% / 20.9% / 12.6% | 1.7% (2.9%) / 37.5% / 21.0% / 12.6% | 3.3% (2.9%) / 36.7% / 20.6% / 12.6% |
| WASHEEJ any RM case | 8.3% (11.0%) / 62.1% / 12.2% / 44.9% | 8.3% (11.0%) / 62.9% / 12.4% / 44.9% | 11.2% (11.0%) / 60.8% / 12.0% / 44.9% | 15.8% (11.0%) / 63.7% / 12.5% / 44.9% |
| RM rule: money in -20% | 42.1% (47.4%) / 77.1% / 8.8% / 89.7% | 42.1% (47.4%) / 77.5% / 8.9% / 89.7% | 42.5% (47.4%) / 77.9% / 8.9% / 89.7% | 42.9% (47.4%) / 77.9% / 8.9% / 89.7% |
| RM rule: balance -30% | 20.8% (21.2%) / 37.9% / 6.3% / 56.1% | 20.4% (21.2%) / 38.3% / 6.4% / 56.1% | 20.8% (21.2%) / 39.6% / 6.5% / 56.1% | 21.2% (21.2%) / 40.4% / 6.7% / 56.1% |
| RM rule: credit (DPD>=30 or limit>=95%) | 0.0% (0.0%) / 0.8% / 75.7% / 0.3% | 0.0% (0.0%) / 0.8% / 75.7% / 0.3% | 0.0% (0.0%) / 0.8% / 75.7% / 0.3% | 0.0% (0.0%) / 0.8% / 75.7% / 0.3% |
| RM rule: product closed | 0.4% (1.7%) / 9.6% / 9.6% / 7.5% | 0.4% (1.7%) / 9.6% / 9.6% / 7.5% | 0.4% (1.7%) / 9.6% / 9.6% / 7.5% | 0.4% (1.7%) / 9.6% / 9.6% / 7.5% |
| RM rules combined (any of the four) | 50.0% (57.3%) / 84.6% / 9.2% / 94.2% | 49.6% (57.3%) / 85.0% / 9.3% / 94.2% | 50.4% (57.3%) / 85.4% / 9.3% / 94.2% | 50.8% (57.3%) / 85.8% / 9.3% / 94.2% |
| RM rule: money in -10% (sensitivity) | 72.5% (76.7%) / 95.4% / 9.8% / 99.6% | 72.5% (76.7%) / 95.4% / 9.8% / 99.6% | 74.2% (76.7%) / 95.4% / 9.8% / 99.6% | 75.8% (76.7%) / 95.4% / 9.8% / 99.6% |
| RM rule: money in -30% (sensitivity) | 19.2% (23.2%) / 49.2% / 8.1% / 61.5% | 19.6% (23.2%) / 49.2% / 8.1% / 61.5% | 19.6% (23.2%) / 50.0% / 8.2% / 61.5% | 20.4% (23.2%) / 51.7% / 8.4% / 61.5% |
| Detector only: lag12 | 28.3% (31.2%) / 74.2% / 8.5% / 83.7% | 28.3% (31.2%) / 74.2% / 8.5% / 83.7% | 28.7% (31.2%) / 73.8% / 8.4% / 83.7% | 29.2% (31.2%) / 73.3% / 8.4% / 83.7% |
| Detector only: level6 | 32.1% (36.2%) / 81.2% / 9.0% / 91.0% | 32.5% (36.2%) / 81.7% / 9.0% / 91.0% | 32.5% (36.2%) / 81.7% / 9.0% / 91.0% | 32.5% (36.2%) / 80.4% / 8.9% / 91.0% |
| Detector only: level6_sector | 30.4% (35.4%) / 77.1% / 8.6% / 91.6% | 30.4% (35.4%) / 78.8% / 8.8% / 91.6% | 30.4% (35.4%) / 79.2% / 8.8% / 91.6% | 31.2% (35.4%) / 78.3% / 8.7% / 91.6% |
| WASHEEJ high priority | 0.0% (0.3%) / 7.5% / 26.9% / 0.7% | 0.0% (0.3%) / 7.1% / 25.8% / 0.7% | 0.0% (0.3%) / 7.9% / 28.4% / 0.7% | 0.0% (0.3%) / 7.9% / 28.8% / 0.7% |

## Why decliners were not warned 60 days early (warning tier, primary onset)

| Cause | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| missed | 237 | 237 | 236 | 232 |
| no precursor | 113 | 81 | 51 | 39 |
| precursor shorter than 60 days | 124 | 66 | 28 | 0 |
| precursor of 60 days or more but not caught | 0 | 90 | 157 | 193 |

A precursor of 60 days or more is not necessarily visible in the monthly data.

## By decline pathway (warning tier, primary onset)

Cells: early60 / recall within ~90 days (n).

| Pathway | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| P01 | 2.4% / 7.1% (42) | 2.4% / 7.1% (42) | 2.4% / 7.1% (42) | 2.4% / 7.1% (42) |
| P02 | 0.0% / 0.0% (11) | 0.0% / 0.0% (11) | 0.0% / 0.0% (11) | 0.0% / 0.0% (11) |
| P03 | 0.0% / 44.4% (27) | 0.0% / 44.4% (27) | 0.0% / 44.4% (27) | 7.4% / 55.6% (27) |
| P04 | 2.9% / 57.1% (35) | 2.9% / 57.1% (35) | 2.9% / 54.3% (35) | 2.9% / 51.4% (35) |
| P05 | 0.0% / 47.8% (23) | 0.0% / 47.8% (23) | 0.0% / 47.8% (23) | 0.0% / 47.8% (23) |
| P06 | 0.0% / 23.8% (21) | 0.0% / 23.8% (21) | 0.0% / 23.8% (21) | 0.0% / 19.1% (21) |
| P07 | 0.0% / 57.1% (21) | 0.0% / 52.4% (21) | 4.8% / 52.4% (21) | 4.8% / 38.1% (21) |
| P08 | 0.0% / 11.1% (18) | 0.0% / 16.7% (18) | 0.0% / 16.7% (18) | 0.0% / 16.7% (18) |
| P09 | 6.7% / 40.0% (15) | 6.7% / 26.7% (15) | 6.7% / 20.0% (15) | 6.7% / 26.7% (15) |
| P10 | 0.0% / 100.0% (10) | 0.0% / 100.0% (10) | 0.0% / 100.0% (10) | 20.0% / 90.0% (10) |
| P11 | 0.0% / 100.0% (10) | 0.0% / 100.0% (10) | 0.0% / 100.0% (10) | 0.0% / 100.0% (10) |
| P12 | 0.0% / 42.9% (7) | 0.0% / 14.3% (7) | 0.0% / 42.9% (7) | 0.0% / 42.9% (7) |

## Healthy customers warned, by benign pattern (primary or second pattern)

| Pattern | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| H00 | 6.3% (1170) | 6.3% (1170) | 6.2% (1170) | 6.2% (1170) |
| T_channel | 12.5% (80) | 12.5% (80) | 12.5% (80) | 12.5% (80) |
| T_churn | 17.6% (187) | 17.6% (187) | 17.6% (187) | 17.6% (187) |
| T_contraction | 16.1% (137) | 16.1% (137) | 16.1% (137) | 16.1% (137) |
| T_feed | 3.0% (134) | 3.0% (134) | 3.0% (134) | 3.0% (134) |
| T_mgmt | 5.4% (93) | 5.4% (93) | 5.4% (93) | 5.4% (93) |
| T_price | 17.8% (146) | 17.8% (146) | 17.8% (146) | 17.8% (146) |
| T_renewal | 50.4% (139) | 50.4% (139) | 50.4% (139) | 50.4% (139) |
| T_restructure | 22.1% (263) | 22.1% (263) | 22.1% (263) | 22.1% (263) |
| T_season | 5.6% (249) | 5.6% (249) | 5.6% (249) | 5.6% (249) |
| T_service | 14.3% (273) | 14.3% (273) | 14.3% (273) | 14.3% (273) |
| T_shock | 9.5% (105) | 9.5% (105) | 9.5% (105) | 9.5% (105) |
| T_treasury | 31.0% (258) | 31.0% (258) | 31.0% (258) | 31.0% (258) |

## Distress, recovery and payroll split (warning tier, primary onset)

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| distress detected within window | 30.0% | 30.0% | 30.0% | 30.0% |
| distress warned 60 days early | 1.7% | 1.7% | 1.7% | 1.7% |
| recovery customers warned (false positives) | 13.3% | 13.3% | 13.3% | 13.3% |
| payroll-split customers warned | 41.7% | 41.7% | 41.7% | 41.7% |

