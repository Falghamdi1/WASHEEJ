# Program Stage 6: development results (CUSUM and Isolation Forest)

**SYNTHETIC DATA ONLY.** These are fictional customers from the synthetic generator, not STC Bank data. No figure here is real banking
accuracy, lead time or revenue.

Written 17 Dec 2026 on branch `post-hackathon` (local, not pushed). The protocol is `21_Stage6_Protocol.md`, approved with
Amendments B1 and B2. Engine code hash `52f6f885b5a603bb` before and after. Scoring ran at commit `6f028c8`.

**Status: Stage 6 CLOSED by the user on 18 Dec 2026 ("Close Stage 6") on this development result.** Nothing is validated, and today's
engine stays.

## 1. Result

**Nothing is eligible on development for either question, so nothing goes to validation.** Today's engine stays (§7 of the protocol).

- **E2 (detection within 60 days of onset):** the best candidate, CUSUM added to S0, gains **+0.62 points** [0.25, 0.99]. The bar is
  +3 points. All four candidates fail rule (c), and one also fails (b) and (d).
- **R (ordering open cases):** CUSUM within concern level gives **+0.24 points** at top 5 [−0.73, +1.22]. Isolation Forest gives
  **−0.24** [−1.06, +0.60]. The bar is +3. Neither is frozen.
- **E1 (early warning, reported only):** in-sample, the candidates add at most 1 to 2 early warnings per bank, and those cells sit
  near the chance level. No claim is made.

As §0 of the protocol expected, this is a null result. The datasets for validation (seeds 82010–82012) and the sealed test (83009–83012)
were **not generated**. Those seeds stay unused and available. No marker file and no `deliverables/program_stage6/` folder exist.

## 2. What was run

- **Data:** development seeds 81001–81003, central regime, banks A–D (`p7fr_p6v4_*_dev1-3`), the Stage 2 first-release feature
  table and labels. Unchanged.
- **S0 reproduction (harness test 1):** S0 was re-scored with today's engine on all 36 development datasets (3 h 20 min,
  2 workers). It was compared value by value with the Stage 2 reference (`c16d776a4916d3e2`).
  - Cases, flags and the forward-view column are **identical in all 36**. The warning sets are identical everywhere.
  - So no difference needed explaining (`stage6/s0_reproduction.json`).
  - It also means the Stage 2 baseline figures on these data still hold. They are **reused, not recomputed**.
- **Candidates:**
  - S6-C is CUSUM on the declared monthly series, with the centres from Amendment B1 and `k` ∈ {0.25, 0.5, 1.0}.
  - S6-I is Isolation Forest per bank, with training medians plus missing-value indicators, and `max_features` ∈ {0.5, 1.0}.
- **Forms:** K1 (added to S0) and K2 (corroborated) for E2, and K5 (within concern level) for R. Settings follow Amendment B2.1:
  the largest transfer gain among the settings that have a `beta*`.
- **Operating point:** the V2 beta method, unchanged. It uses leave-one-seed-out transfer over twelve held-out bank-seed cells.
- **Rows with no data (Amendment B2.5):** these rows get no score. Unscored open cases:
  - bank A: 963 of 9,041;
  - bank B: 315 (CUSUM) and 297 (Isolation Forest) of 4,555;
  - bank C: 1,835 of 13,655;
  - bank D: 926 of 8,885.

  The extra 18 in bank B for CUSUM are customers with fewer than 6 earlier months. They are unscored by protocol §2.1, not by
  Amendment B2.
- **Logs:** `data/processed/analysis_results/s6_s0_score.log`, `s6_dev_scores.log`, `s6_dev_transfer.log` and `s6_dev_rank.log`.
- **Results:** `stage6/dev/e2_results.json` and `stage6/dev/r_results.json`.

## 3. E2: detection within 60 days of onset (primary)

The table covers the central regime, banks A–D pooled, 1,620 decliners, all held out (leave-one-seed-out).

- Gain is measured against S0 (525 detected, 32.4%), with a paired bootstrap interval.
- "Worst" is the largest held-out rise, among the twelve bank-seed cells, in the share of stress-set customers warned. The allowance
  is 0.5 points.
- The eligibility rules are protocol §3: (a) a `beta*` exists, (b) worst ≤ 0.5, (c) gain ≥ 3 points with an interval above 0,
  (d) at least half the gain is kept without whole-payer indicators and `fac_renewal`.

| Candidate | Setting | `beta*` | Worst of 12 | Detected | Gain (points) | 95% interval | Without whole-payer and renewals | Fails |
|---|---|---|---|---|---|---|---|---|
| S6-C-K1 (CUSUM added) | `k` 1.0 | 0.15 | +0.48 | 535 (33.0%) | **+0.62** | [0.25, 0.99] | +0.62 (trivially equal, Amendment B2.3) | (c) |
| S6-C-K2 (CUSUM corroborated) | `k` 1.0 | 0.20 | +0.40 | 531 (32.8%) | +0.37 | [0.12, 0.68] | +0.37 (trivially equal) | (c) |
| S6-I-K1 (Isolation Forest added) | `max_features` 1.0 | 0.10 | +0.52 | 526 (32.5%) | +0.06 | [0.00, 0.19] | 0.00 | (b), (c), (d) |
| S6-I-K2 (Isolation Forest corroborated) | `max_features` 0.5 | 0.10 | +0.32 | 533 (32.9%) | +0.49 | [0.19, 0.86] | +0.31 (63%) | (c) |

These are the transfer gains for every setting that has a `beta*`. The largest gain was chosen (Amendment B2.1):

| Model and form | Setting: `beta*`, gain |
|---|---|
| CUSUM K1 | `k` 0.25: 0.15, +0.49; `k` 0.5: 0.15, +0.56; **`k` 1.0: 0.15, +0.62** |
| CUSUM K2 | `k` 0.25: 0.20, +0.25; `k` 0.5: 0.20, +0.31; **`k` 1.0: 0.20, +0.37** |
| Isolation Forest K1 | `max_features` 0.5: 0.05, 0.00; **1.0: 0.10, +0.06** |
| Isolation Forest K2 | **0.5: 0.10, +0.49**; 1.0: 0.20, +0.31 |

CUSUM's gain rises with `k` to the edge of its grid. Even so, its largest value is about a fifth of the bar. Nothing suggests a value
outside the grid would reach +3 points, and the grid is not extended after seeing results.

**Permuted control (harness test 2, Amendment B2.4).** Each model's chosen K1 score was permuted within seed and put through the same
transfer. The bar for the control was < 3 points at every beta, and it **passed**.

- **CUSUM control:** +0.12 to +0.19 points. At `beta` 0.15, the candidate's operating point, it is +0.12, against the candidate's +0.62.
- **Isolation Forest control:** +0.06 to +0.25 points. At `beta` 0.10 it is **+0.06, exactly the S6-I-K1 gain**. Isolation Forest
  added to S0 does no better than a random score with the same warning budget.
- S6-C-K2 (+0.37) and S6-I-K2 (+0.49) are only slightly above the control range. CUSUM-K1 is the only gain clearly above it, and it
  is still far below the bar.

**Thresholds.** `e2_results.json` stores per-bank thresholds at `beta*` for each candidate, under the key `frozen_thresholds`. They
are **not frozen**: nothing was eligible, and no `frozen_candidates.json` was written.

### Beside: V2-G and the Stage 2 baselines (same data; not recomputed)

| System | Detected (of 1,620) | Stress-set warned (of 15,660) | Source |
|---|---|---|---|
| S0 (today's engine) | 525 (32.4%) | 5,959 (38.1%) | `03_...` §3; reproduced exactly here |
| **V2-G (LightGBM added; Stage 2 winner, not integrated)** | 640 (39.5%), **+7.10** [5.86, 8.46] held out | worst cell +0.455 | `08_...` §3 |
| Best Stage 6: S6-C-K1 | 535 (33.0%), +0.62 [0.25, 0.99] held out | worst cell +0.48 | this report |
| B1: Lag-12 | 992 (61.2%) | 13,630 (87.0%) | `03_...` §3 |
| B2: Gregorian-only | 437 (27.0%) | 12,044 (76.9%) | `03_...` §3 |
| B3: Level-6 | 1,092 (67.4%) | 14,885 (95.1%) | `03_...` §3 |
| B3: Level-6 sector | 1,103 (68.1%) | 14,907 (95.2%) | `03_...` §3 |
| B3: RM rules combined | 1,389 (85.7%) | 15,492 (98.9%) | `03_...` §3 |

- **The simple baselines detect far more decliners than any Stage 6 candidate, or than S0 or V2-G.** They do it by warning 77–99% of
  healthy stress-set customers at some point in the window.
- At S0's low warning rate, V2-G detects about 11 times as many extra decliners as the best Stage 6 candidate.
- Isolation Forest and CUSUM have no labels. On these data, their most unusual customers are mostly customers S0 already warns.

## 4. R: ordering open cases within concern level (primary)

R used each model's K1 setting from E2 (Amendment B2.2): CUSUM `k` 1.0 and Isolation Forest `max_features` 1.0. Both had a `beta*`, so
the grid-middle fallback was not used.

- **Unit:** RM portfolio-month with more than 5 open cases. The eligible units reproduce the A2 table: 494 pooled at k = 5 and 16 at
  k = 10, in 77 clusters; banks A, B, C, D have 90, 10, 302, 92.
- **Today's order** gives a precision at 5 of 24.3%.
- **R never adds or removes a case:** the same open set was asserted in every bank.

| System | Gain at top 5 | 95% interval | A / B / C / D | Rule 1 (≥ 3, interval > 0) | Rule 2 (no bank −1) | Rule 3 (half kept without whole-payer) |
|---|---|---|---|---|---|---|
| K5_C (CUSUM) | +0.24 | [−0.73, +1.22] | +0.9 / +2.0 / +0.1 / 0.0 | no | yes | yes, trivially (Amendment B2.3) |
| K5_I (Isolation Forest) | −0.24 | [−1.06, +0.60] | −0.9 / 0.0 / 0.0 / −0.4 | no | yes | no (−0.32; no gain to keep) |
| *Stage 2, beside:* R_L (logistic) | +2.31 | [+1.37, +3.22] | +2.0 / 0.0 / +3.0 / +0.7 | no | yes | yes |
| *Stage 2:* R_G (LightGBM) | +2.71 | [+1.83, +3.65] | +2.7 / +2.0 / +3.0 / +2.0 | no | yes | yes |
| *Stage 2:* K5_L | +2.47 | [+1.53, +3.41] | +2.2 / −2.0 / +3.2 / +0.7 | no | | |
| *Stage 2:* K5_G | +2.71 | [+1.83, +3.63] | +2.7 / +4.0 / +2.9 / +2.0 | no | | yes |

- Both intervals are under 2 points wide, so the results are decisive: neither model reorders cases usefully.
- Bank B has only 10 eligible units, so it is reported but not relied on.
- **Sensitivities, not rules:**
  - With distress counted as a non-hit, K5_C gives +1.34 [0.50, 2.22] and K5_I gives +0.77 [−0.07, 1.66].
  - Precision at 10, on 16 units and descriptive only: K5_C −1.25 [−3.5, +1.25], K5_I −0.63 [−2.0, 0.0].
- The supervised Stage 2 rankers did better (+2.3 to +2.7) and still missed the bar.

## 5. E1: early warning (secondary, reported only)

These figures are **in-sample** at the thresholds above, so they are optimistic. They count decliners warned 30 and 60 days before onset,
per bank. The chance level is the Stage 2 one, as computed by `eval.s2_dev.evaluate2`.

| Candidate | A (of 270) | B (of 360) | C (of 450) | D (of 540) |
|---|---|---|---|---|
| S0, 30 / 60 days | 34 / 31 | 12 / 11 | 67 / 58 | 42 / 34 |
| S6-C-K1 | same as S0 | same | same | same |
| S6-C-K2 | same | 14 / 13 | 68 / 59 | 43 / 35 |
| S6-I-K1, S6-I-K2 | same | same | same | same |
| Chance level, 30 days | 10.1% | 4.3% | 16.4% | 9.9% |

- S0's early-warning rates at 30 days are 12.6%, 3.3%, 14.9% and 7.8%. They are below chance in banks B, C and D. In bank A they are
  above chance, but the interval [9.2%, 17.1%] includes it.
- The candidates add one or two warnings in three banks for S6-C-K2, and none elsewhere.
- This is the same picture as Stage 2 and Phase 7: no early-warning signal in the synthetic data.

## 6. Harness and product checks

| Test | Result |
|---|---|
| 1. S0 reproduction | Identical on all 36 datasets (cases, flags, forward view, warning sets) |
| 2. No leakage | Unit tests pass. Permuted control below 3 points at every beta (maximum +0.25) |
| 3. Missing is never zero | Unit tests pass (gap carries CUSUM; Isolation Forest uses median plus indicator) |
| 4. Determinism | Unit test passes |
| 5. R keeps the case set | Asserted per bank in the run; unit test passes |
| 6. Seed guard | Unit tests pass. No Stage 6 dataset exists |
| 7. Product unchanged | `git diff a1d1f77 -- washeej/` is empty. Engine hash `52f6f885b5a603bb` at start and after scoring |

`tests/test_s6_harness.py`: 19 passed after the runs (17 Dec 2026).

## 7. What this supports, and what is open

- **Supported:** on the synthetic development data, neither unsupervised method adds useful detection or ordering on top of today's
  engine. That was the expected outcome (roadmap and protocol §0). Rule (c), the size of the gain, binds before rule 2 is even tested.
- **Not supported:** any statement about real banks, and any claim that CUSUM or Isolation Forest "do not work" in general. The
  generator's deterioration pathways are what S0 and V2-G already read.
- **Unchanged:** V2-G remains the only model that has passed a sealed test (+8.38 points). It is still not integrated.
- **Not done, by design:** validation and the sealed test, which the protocol rules out when nothing is eligible. Also XGBoost and
  CatBoost (deferred under S6-D3), and the hazard model and survival forest (excluded under S6-D2).
- **Closed:** the user closed Stage 6 on this result on 18 Dec 2026. The roadmap's Stage 7 is integration, which would mean V2-G under
  its approved terms, not a Stage 6 model.
