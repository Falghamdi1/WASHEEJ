# Phase 4, step 4.1: original engine on generator-v3 development data

**SYNTHETIC DATA — fictional customers, not STC Bank data.** Protocol: `06_Phase4_Protocol.md`. Produced by `python -m eval.phase4_baseline`.
Development data only: 3 datasets per regime, 240 decliners and about 2,600 healthy customers per regime. Validation and test data were not read. The engine is unchanged.

## Read this first: these figures are not a fair measure of the engine

A flaw in generator v3 inflates healthy warnings. Its balance model moves surplus cash to the customer's own account in irregular month-end lumps, so many healthy customers look as if liquidity is leaving (`python -m eval.phase4_diagnostics`, central dev1 against the older generator's stable customers):

| Healthy or stable customers who ever show | v3 (48 months) | older data (24 months) |
|---|---:|---:|
| a surge in transfers to own accounts | 63% | 10% |
| the same two months running | 17% | 1% |
| balance 25% or more below own level, two months | 65% | 39% |
| money in 15% or more below own level (share of months) | 27% | 23% |

The longer history explains part of the gap, not most of it. Liquidity evidence appears in 59% of the sampled healthy warnings.

**One finding does not depend on the flaw:** declines that show only in money in (pathways P01 and P02) rarely reach the warning tier, because the engine caps single-family evidence at Monitor. Within about 90 days of onset: P01 7%, P02 0% at warning tier, against 26-27% for any RM case.

**Reading the tables.** `chance60` is the early60 that healthy customers would score at pseudo-onsets: what luck alone gives.

## Warning tier, primary onset

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| **early60** (9-month window) | **3.3%** | **3.3%** | **4.2%** | **5.4%** |
| chance60 | 5.1% | 5.1% | 5.0% | 5.0% |
| early60 minus chance (points) | -1.7 | -1.7 | -0.9 | +0.4 |
| early60, 6-month window / chance | 2.5% / 3.0% | 2.5% / 3.0% | 3.3% / 3.0% | 4.6% / 3.0% |
| early30 / chance | 3.3% / 5.9% | 3.3% / 5.9% | 5.4% / 5.8% | 7.1% / 5.8% |
| early90 / chance | 2.5% / 4.5% | 2.5% / 4.5% | 2.5% / 4.4% | 3.3% / 4.4% |
| recall within ~90 days after onset (not early) | 42.5% | 40.4% | 40.8% | 39.2% |
| precision, distress counted | 15.8% | 15.2% | 15.3% | 14.8% |
| precision, without distress | 14.1% | 13.4% | 13.5% | 13.0% |
| precision, distress counted false | 13.5% | 12.8% | 13.0% | 12.4% |
| F1 (same window) | 0.227 | 0.217 | 0.220 | 0.212 |
| healthy customers warned | 21.4% | 21.4% | 21.3% | 21.3% |
| false alerts per 100 customer-months | 0.6525 | 0.6525 | 0.6515 | 0.6506 |

## Warning tier, legacy onset

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| **early60** (9-month window) | **8.3%** | **8.3%** | **10.8%** | **11.2%** |
| chance60 | 5.4% | 5.4% | 5.4% | 5.4% |
| early60 minus chance (points) | +2.9 | +2.9 | +5.5 | +5.9 |
| early60, 6-month window / chance | 7.5% / 3.2% | 7.5% / 3.2% | 9.6% / 3.2% | 10.0% / 3.2% |
| early30 / chance | 15.4% / 5.9% | 13.3% / 5.9% | 16.7% / 5.9% | 15.4% / 5.9% |
| early90 / chance | 4.6% / 4.6% | 5.0% / 4.6% | 7.9% / 4.5% | 8.8% / 4.5% |
| recall within ~90 days after onset (not early) | 58.3% | 57.5% | 56.2% | 56.2% |
| precision, distress counted | 20.8% | 20.6% | 20.2% | 20.3% |
| precision, without distress | 19.3% | 19.0% | 18.6% | 18.7% |
| precision, distress counted false | 18.5% | 18.2% | 17.9% | 17.9% |
| F1 (same window) | 0.299 | 0.295 | 0.290 | 0.290 |
| healthy customers warned | 21.4% | 21.4% | 21.3% | 21.3% |
| false alerts per 100 customer-months | 0.6525 | 0.6525 | 0.6515 | 0.6506 |

## All systems, primary onset

Cells: early60 (chance60) / recall within ~90 days / precision with distress counted / healthy warned.

| System | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| WASHEEJ warning | 3.3% (5.1%) / 42.5% / 15.8% / 21.4% | 3.3% (5.1%) / 40.4% / 15.2% / 21.4% | 4.2% (5.0%) / 40.8% / 15.3% / 21.3% | 5.4% (5.0%) / 39.2% / 14.8% / 21.3% |
| WASHEEJ any RM case | 15.0% (16.2%) / 65.0% / 10.6% / 57.1% | 15.0% (16.2%) / 65.4% / 10.7% / 57.1% | 17.1% (16.2%) / 63.3% / 10.4% / 57.1% | 20.4% (16.2%) / 65.8% / 10.7% / 57.2% |
| RM rule: money in -20% | 42.1% (47.4%) / 77.1% / 8.8% / 89.7% | 42.1% (47.4%) / 77.5% / 8.9% / 89.7% | 42.5% (47.4%) / 77.9% / 8.9% / 89.7% | 42.9% (47.4%) / 77.9% / 8.9% / 89.7% |
| RM rule: balance -30% | 18.8% (21.5%) / 38.3% / 6.2% / 57.2% | 18.8% (21.5%) / 38.8% / 6.3% / 57.2% | 19.2% (21.5%) / 40.4% / 6.5% / 57.2% | 19.6% (21.5%) / 40.4% / 6.5% / 57.2% |
| RM rule: credit (DPD>=30 or limit>=95%) | 0.0% (0.0%) / 0.8% / 75.7% / 0.3% | 0.0% (0.0%) / 0.8% / 75.7% / 0.3% | 0.0% (0.0%) / 0.8% / 75.7% / 0.3% | 0.0% (0.0%) / 0.8% / 75.7% / 0.3% |
| RM rule: product closed | 0.4% (1.7%) / 9.6% / 9.6% / 7.5% | 0.4% (1.7%) / 9.6% / 9.6% / 7.5% | 0.4% (1.7%) / 9.6% / 9.6% / 7.5% | 0.4% (1.7%) / 9.6% / 9.6% / 7.5% |
| RM rules combined (any of the four) | 48.3% (57.5%) / 84.6% / 9.2% / 94.4% | 48.3% (57.5%) / 85.0% / 9.2% / 94.4% | 48.8% (57.5%) / 85.0% / 9.2% / 94.4% | 49.6% (57.5%) / 85.8% / 9.3% / 94.4% |
| RM rule: money in -10% (sensitivity) | 72.5% (76.7%) / 95.4% / 9.8% / 99.6% | 72.5% (76.7%) / 95.4% / 9.8% / 99.6% | 74.2% (76.7%) / 95.4% / 9.8% / 99.6% | 75.8% (76.7%) / 95.4% / 9.8% / 99.6% |
| RM rule: money in -30% (sensitivity) | 19.2% (23.2%) / 49.2% / 8.1% / 61.5% | 19.6% (23.2%) / 49.2% / 8.1% / 61.5% | 19.6% (23.2%) / 50.0% / 8.2% / 61.5% | 20.4% (23.2%) / 51.7% / 8.4% / 61.5% |
| Detector only: lag12 | 28.3% (31.2%) / 74.2% / 8.5% / 83.7% | 28.3% (31.2%) / 74.2% / 8.5% / 83.7% | 28.7% (31.2%) / 73.8% / 8.4% / 83.7% | 29.2% (31.2%) / 73.3% / 8.4% / 83.7% |
| Detector only: level6 | 32.1% (36.2%) / 81.2% / 9.0% / 91.0% | 32.5% (36.2%) / 81.7% / 9.0% / 91.0% | 32.5% (36.2%) / 81.7% / 9.0% / 91.0% | 32.5% (36.2%) / 80.4% / 8.9% / 91.0% |
| Detector only: level6_sector | 30.4% (35.4%) / 77.1% / 8.6% / 91.6% | 30.4% (35.4%) / 78.8% / 8.8% / 91.6% | 30.4% (35.4%) / 79.2% / 8.8% / 91.6% | 31.2% (35.4%) / 78.3% / 8.7% / 91.6% |
| WASHEEJ high priority | 0.0% (0.3%) / 9.6% / 26.4% / 1.1% | 0.0% (0.3%) / 9.2% / 25.3% / 1.1% | 0.0% (0.3%) / 9.2% / 25.9% / 1.1% | 0.0% (0.3%) / 8.3% / 24.1% / 1.1% |

## Why decliners were not warned 60 days early (warning tier, primary onset)

| Cause | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| missed | 232 | 232 | 230 | 227 |
| no precursor | 112 | 81 | 51 | 39 |
| precursor shorter than 60 days | 120 | 63 | 26 | 0 |
| precursor of 60 days or more but not caught | 0 | 88 | 153 | 188 |

A precursor of 60 days or more is not necessarily visible in the monthly data.

## By decline pathway (warning tier, primary onset)

Cells: early60 / recall within ~90 days (n).

| Pathway | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| P01 | 2.4% / 7.1% (42) | 2.4% / 7.1% (42) | 2.4% / 7.1% (42) | 2.4% / 7.1% (42) |
| P02 | 0.0% / 0.0% (11) | 0.0% / 0.0% (11) | 0.0% / 0.0% (11) | 0.0% / 0.0% (11) |
| P03 | 3.7% / 44.4% (27) | 3.7% / 44.4% (27) | 3.7% / 44.4% (27) | 7.4% / 40.7% (27) |
| P04 | 5.7% / 65.7% (35) | 5.7% / 62.9% (35) | 5.7% / 57.1% (35) | 5.7% / 54.3% (35) |
| P05 | 8.7% / 47.8% (23) | 8.7% / 47.8% (23) | 8.7% / 52.2% (23) | 8.7% / 52.2% (23) |
| P06 | 0.0% / 33.3% (21) | 0.0% / 33.3% (21) | 4.8% / 38.1% (21) | 0.0% / 28.6% (21) |
| P07 | 0.0% / 61.9% (21) | 0.0% / 57.1% (21) | 4.8% / 57.1% (21) | 4.8% / 47.6% (21) |
| P08 | 0.0% / 11.1% (18) | 0.0% / 16.7% (18) | 0.0% / 16.7% (18) | 5.6% / 16.7% (18) |
| P09 | 6.7% / 46.7% (15) | 6.7% / 40.0% (15) | 6.7% / 33.3% (15) | 13.3% / 46.7% (15) |
| P10 | 0.0% / 100.0% (10) | 0.0% / 90.0% (10) | 0.0% / 90.0% (10) | 10.0% / 90.0% (10) |
| P11 | 0.0% / 100.0% (10) | 0.0% / 100.0% (10) | 0.0% / 100.0% (10) | 0.0% / 100.0% (10) |
| P12 | 14.3% / 57.1% (7) | 14.3% / 28.6% (7) | 14.3% / 57.1% (7) | 14.3% / 57.1% (7) |

## Healthy customers warned, by benign pattern (primary or second pattern)

| Pattern | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| H00 | 15.6% (1170) | 15.6% (1170) | 15.5% (1170) | 15.4% (1170) |
| T_channel | 25.0% (80) | 25.0% (80) | 25.0% (80) | 25.0% (80) |
| T_churn | 21.9% (187) | 21.9% (187) | 21.9% (187) | 21.9% (187) |
| T_contraction | 27.0% (137) | 27.0% (137) | 27.0% (137) | 27.0% (137) |
| T_feed | 11.9% (134) | 11.9% (134) | 11.9% (134) | 11.9% (134) |
| T_mgmt | 18.3% (93) | 18.3% (93) | 18.3% (93) | 18.3% (93) |
| T_price | 30.8% (146) | 30.8% (146) | 30.8% (146) | 30.8% (146) |
| T_renewal | 52.5% (139) | 52.5% (139) | 52.5% (139) | 52.5% (139) |
| T_restructure | 39.9% (263) | 39.9% (263) | 39.9% (263) | 39.9% (263) |
| T_season | 15.7% (249) | 15.7% (249) | 15.7% (249) | 15.3% (249) |
| T_service | 21.2% (273) | 21.2% (273) | 21.2% (273) | 21.2% (273) |
| T_shock | 13.3% (105) | 13.3% (105) | 13.3% (105) | 13.3% (105) |
| T_treasury | 29.5% (258) | 29.5% (258) | 29.5% (258) | 29.5% (258) |

## Distress, recovery and payroll split (warning tier, primary onset)

| Measure | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| distress detected within window | 30.0% | 30.0% | 30.0% | 30.0% |
| distress warned 60 days early | 3.3% | 3.3% | 3.3% | 3.3% |
| recovery customers warned (false positives) | 30.0% | 30.0% | 30.0% | 30.0% |
| payroll-split customers warned | 55.0% | 55.0% | 55.0% | 55.0% |

