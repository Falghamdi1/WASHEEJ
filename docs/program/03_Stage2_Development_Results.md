# Program Stage 2: development results (before any validation)

**SYNTHETIC DATA ONLY.** 6 Dec 2026, branch `post-hackathon`. Development data only (seeds 81001-81003, banks A-D, three regimes;
the central regime decides). Validation (82004-82006) and sealed-test (83005-83008) data are **not generated**; no frozen
candidate file exists. Protocol: `02_Stage2_Protocol.md` with Amendments A1 and A2. Code: `eval/s2_dev.py` (run),
`eval/s2_select.py` (pooling and selection). Results files (not in git): `data/processed/analysis_results/stage2/`.

## 1. Read this first

- **Development figures are optimistic.** Hyperparameters, thresholds and gains come from the same out-of-fold scores, and
  the K3 calibrators had a small nested leak (see `eval/s2_dev.py`).
- **Rule 2 and acceptance test 7 hold on development by construction**, because thresholds are matched to the
  false-positive budget (S0 + 0.5 points) per bank on central out-of-fold scores. That is **not** evidence. Rule 2 bites on new data,
  and it is where the Phase 7 candidate C4 failed (+0.56 and +0.63 points in banks A and B on the sealed test). The selected E2 candidate
  sits at **+0.48 to +0.49 points** in every bank here, almost the whole allowance.
- The synthetic generator is not real bank data. Signals the models use (own-account transfers out, payer counts, payroll headcount)
  are the ones the generator builds into its deterioration pathways. No real-world performance is implied.
- "Not shown" means the interval includes 0: neither a gain nor a failure.
- Nothing here is a probability. Scores are not calibrated and none is shown on the RM screen.

## 2. What was run

- Systems: S0 (today's engine, code hash `c16d776a4916d3e2`, identical to Phase 7 on these data); baselines lag-12, level-6, level-6-sector, RM rules,
  Gregorian-only; logistic regression (L) and LightGBM (G) per question; combinations K1 (model added to S0), K2 (corroborated), K3 (blend), K4 (vote), K5 (ranking within concern level).
- Training: central development seeds only, leaving the scored seed out, every regime scored. Hyperparameters by out-of-fold PR-AUC:
  logistic C = 0.01 for banks A, B and C and 1.0 for D; LightGBM 7 leaves in every bank. **Both choices are at the edge of their grids** (C = 0.01 is the smallest value, 7 leaves the smallest), so a smaller value might have done better.
- Model warnings use the engine's 3-month repeat suppression. Labels were written to `stage2/labels/` with a manifest before any fit.
- Leakage checks: shuffled customer labels give PR-AUC 0.007 and 0.010 against base rates 0.004 and 0.007 (banks A and C, E2, LightGBM). The top features by gain
  are own-account transfers out, payer count, payroll headcount and logins. The model is not exploiting a label echo, but these are generator-built pathway signals.

## 3. E2: detection within 60 days after onset (primary)

Central regime, banks A-D pooled. Gain = decliners newly detected, paired bootstrap over customers (2,000 resamples).

| System | Detected (of 1,620) | Gain vs S0 | 95% interval | Rule 2 (stress-set, every bank) | Rule 3 (kept without whole-payer and renewals) |
|---|---|---|---|---|---|
| S0 | 525 | | | | |
| K1_L (logistic added) | 575 | +3.09 pts | [+2.28, +3.89] | holds by construction | holds (+3.27) |
| **K1_G (LightGBM added)** | **674** | **+9.20 pts** | **[+7.78, +10.62]** | holds by construction | holds (+7.22) |
| K2_L, K2_G (corroborated) | 569, 629 | +2.72, +6.42 | | holds | hold, but do not beat K1 |
| K3 (blend) | 672 | +9.07 pts | [+7.72, +10.49] | holds | holds (+6.60); does not beat K1_G |
| K4 (2-of-3 vote) | 215 | -19.14 pts | | | fails (a vote drops S0's own warnings) |

**Selected for E2: K1_G** (largest gain among systems meeting rules 2 and 3 and beating their parts; K1_L is 6 points lower, so no tie).
It **meets rule 1 on development** (at least 3 points, interval above 0). Without notes (banks A and C) the gain is 8.6 against 9.4 points.
In the other regimes the gain is similar (pessimistic 655 against 511, favourable 677 against 526).

By bank (S0 against K1_G, and stress-set warned at any time):

| Bank | S0 detected | S0 + LightGBM (K1_G) | S0 + logistic (K1_L) | Stress-set warned, S0 | K1_G | K1_L | False alerts per 100 customer-months, S0 / K1_G |
|---|---|---|---|---|---|---|---|
| A | 101/270 (37.4%) | 124/270 (45.9%) | 107/270 (39.6%) | 1639/4050 (40.5%) | 1659/4050 (41.0%) | 1659/4050 (41.0%) | 1.602 / 1.637 |
| B | 71/360 (19.7%) | 91/360 (25.3%) | 88/360 (24.4%) | 708/3960 (17.9%) | 727/3960 (18.4%) | 727/3960 (18.4%) | 0.712 / 0.733 |
| C | 181/450 (40.2%) | 226/450 (50.2%) | 198/450 (44.0%) | 2180/3870 (56.3%) | 2199/3870 (56.8%) | 2199/3870 (56.8%) | 2.421 / 2.458 |
| D | 172/540 (31.9%) | 233/540 (43.1%) | 182/540 (33.7%) | 1432/3780 (37.9%) | 1450/3780 (38.4%) | 1450/3780 (38.4%) | 1.445 / 1.474 |
| **A-D** | 525/1620 (32.4%) | 674/1620 (41.6%) | 575/1620 (35.5%) | 5959/15660 (38.1%) | 6035/15660 (38.5%) | 6035/15660 (38.5%) | |

The baselines on the same data, for context (central, A-D pooled): detected within 60 days of onset, and stress-set customers warned.

| System | Detected (of 1,620) | Stress-set warned (of 15,660) |
|---|---|---|
| S0 | 525 (32.4%) | 5,959 (38.1%) |
| Lag-12 | 992 (61.2%) | 13,630 (87.0%) |
| Level-6 | 1,092 (67.4%) | 14,885 (95.1%) |
| Level-6 sector | 1,103 (68.1%) | 14,907 (95.2%) |
| RM rules combined | 1,389 (85.7%) | 15,492 (98.9%) |
| Gregorian-only | 437 (27.0%) | 12,044 (76.9%) |

The simple detectors and RM rules detect more decliners than S0 or K1_G, and they warn 87-99% of healthy customers at some point in the window.
K1_G's gain is made at S0's low warning rate. Baselines win on raw detection throughout.

Breakdowns for K1_G against S0 (decliners detected, central, A-D):

| sector | decliners | S0 detected | K1_G detected |
|---|---|---|---|
| construction | 181 | 66 | 93 |
| food_restaurants | 203 | 55 | 63 |
| healthcare | 196 | 57 | 77 |
| logistics | 174 | 59 | 80 |
| manufacturing | 163 | 57 | 71 |
| real_estate | 164 | 43 | 64 |
| retail | 206 | 76 | 89 |
| technology | 176 | 53 | 67 |
| wholesale | 157 | 59 | 70 |

| size band | decliners | S0 detected | K1_G detected |
|---|---|---|---|
| large | 147 | 44 | 65 |
| medium | 411 | 139 | 173 |
| micro | 376 | 118 | 143 |
| small | 686 | 224 | 293 |

| pathway | decliners | S0 detected | K1_G detected |
|---|---|---|---|
| P01 | 280 | 34 | 62 |
| P02 | 77 | 4 | 10 |
| P03 | 181 | 64 | 88 |
| P04 | 229 | 87 | 88 |
| P05 | 147 | 55 | 55 |
| P06 | 129 | 23 | 23 |
| P07 | 147 | 70 | 94 |
| P08 | 116 | 24 | 27 |
| P09 | 115 | 34 | 55 |
| P10 | 77 | 42 | 58 |
| P11 | 78 | 66 | 77 |
| P12 | 44 | 22 | 37 |

Pathways P05 and P06 gain nothing (55 of 147 and 23 of 129 for both); P01 gains most (34 to 62 of 280).

## 4. E1: early warning (secondary, null result expected)

Gains are 0.0 to 0.25 points at 30, 60 and 90 days; every interval has a lower bound of 0.00 or just above it.
Selected under the rule: **K1_L at 30 days, +0.12 points [0.00, 0.31]: not shown**. It is far below the 2-point bar (rule 1 not met).
K1_G at 30 days has +0.25 points [0.06, 0.49] but fails rule 3. This matches the earlier finding that the synthetic data carry
almost no signal before onset. Nothing about early warning is promised.

## 5. R: ranking of open cases (primary)

Unit: RM portfolio-month with more than 5 open cases (A2). The eligible-unit counts reproduce the A2 table exactly (central, pooled 494 at k = 5, 16 at
k = 10; A 90, B 10, C 302, D 92). Today's order is concern level, then priority, then case key. Models only reorder; the open set never changed (checked).
Open cases without a feature row (history under 12 months or month not in the first-release table) were scored with missing features: 963 of 9,041 in bank A, 6.5% in bank B.

Precision at 5, pooled central, 494 units in 77 clusters (RM portfolios); today's order 24.3%:

| System | Gain | 95% interval | Width | A / B / C / D (units: 90 / 10 / 302 / 92) | Without whole-payer and renewals |
|---|---|---|---|---|---|
| R_L (logistic) | +2.31 pts | [+1.37, +3.22] | 1.85 | +2.0 / 0.0 / +3.0 / +0.7 | +2.06 |
| **R_G (LightGBM)** | +2.71 pts | [+1.83, +3.65] | 1.82 | +2.7 / +2.0 / +3.0 / +2.0 | +2.35 |
| K5_L | +2.47 pts | [+1.53, +3.41] | 1.88 | +2.2 / -2.0 / +3.2 / +0.7 | |
| K5_G | +2.71 pts | [+1.83, +3.63] | 1.79 | +2.7 / +4.0 / +2.9 / +2.0 | +2.27 |

**Selected for R: R_L** (rules 2 and 3 hold for all four; R_L is within 0.5 points of the largest gain, +2.71, so the simpler system wins by the written tie rule).
All intervals are narrower than 6 points, so every result is **decisive**. **No ranking candidate reaches the 3-point bar on development**: the largest gain is +2.71 and the upper
limit of R_G's interval is +3.65. Bank B has 10 eligible units and is reported only. Distress counted as a non-hit gives +2.23 for R_L (no material change).
Precision at 10 (descriptive only, 16 units, not decisive): -1.25 points, interval [-3.3, 0.0].

## 6. Selection summary and what is not done

| Question | Selected | Gain on development | Rule 1 on development |
|---|---|---|---|
| E2 | K1_G (LightGBM added to S0) | +9.20 pts [+7.78, +10.62] | **met** |
| E1 | K1_L at 30 days | +0.12 pts [0.00, 0.31], not shown | not met (bar 2 points) |
| R | R_L (logistic ordering) | +2.31 pts [+1.37, +3.22] | **not met** (bar 3 points) |

**Open, for the user:** the written rule (§4.5) selects a candidate without requiring rule 1 on development, so E1 and R would also go to validation.
The recommendation is to send **only E2** (as Phase 7 did not validate C1 and C3 after they failed development). That decision is the user's.
Not produced in this run: Brier score and calibrated reliability curves (the calibrators exist only for the K3 blend; both are internal), and precision/recall tables for the weekly track (not in scope).
Validation needs 36 datasets (about 2.4 GB), first-release copies and an S0 re-score (about 3 hours at 3 workers); 20 GB of disk is free.
