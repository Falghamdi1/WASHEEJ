# Program Stage 2: E2 version 2, development experiment report

**SYNTHETIC DATA ONLY.** 7 Dec 2026, branch `post-hackathon`. *E2 detects deterioration after it has begun. It is not evidence of early prediction.* Development seeds 81001-81003 only. No validation V2 data exist, none was requested, and V1's report, frozen file and results are unchanged.

## 1. Result in one paragraph

A V2 candidate was found that meets the pre-registered margin rule on development data: **V1's own LightGBM models with a conservative operating point** (`beta` 0.10 points instead of 0.50). Held-out on development it detects **+7.10 points** more decliners than today's engine
(525 to 640 of 1,620; interval [+5.86, +8.46]) while the stress-set share warned rises by only **+0.10 points** on average (worst of 12 bank-seed cells +0.46) against the frozen 0.5-point allowance. It gives up 27% of V1's held-out gain (+9.69 at the same procedure) to get that margin.
It is **frozen and not validated**; its operating point rests on twelve values, and it must pass independent validation on fresh seeds before anything is claimed.

## 2. What was done, in order

| Step | Commit | Seeds and settings |
|---|---|---|
| V2 development protocol written and committed before any V2 curve | `7124ae1` | model seed 20261206; bootstrap seed 20261206, 2,000 resamples |
| Out-of-fold scores of four scorers (logistic, LightGBM, regularised LightGBM) and variants, cached per bank, sequential, under the resource guard | `0bbc2bb` | V1 hyperparameters per bank; regularised LightGBM fixed in the protocol |
| Reproduction check: the new code reproduces V1's development counts (detected, warned, S0) exactly in all four banks | | |
| Held-out transfer experiment, margin rule, selection | `eval/s2_v2_dev.py transfer` | grid `beta` 0.50 to 0.05; 12 values per cell |
| Diagnostics D1 to D5 (score distributions, false-positive composition, feature-group drop, discrimination and calibration) | `eval/s2_v2_diag.py` | development only |
| Selected-candidate evaluation (segments, precision, F1, false alerts, lead) | `eval/s2_v2_extra.py` | held-out thresholds |
| V2 frozen specification | `1b9edd4` | thresholds per bank; V1 model files reused |
| V1 failure analysis, Part B (validation aggregates), written after the freeze | this commit | V1 models only; V2 never scored on validation seeds |

All V2 runs executed one process at a time under `eval.guarded_run` (peak working set 0.5 to 0.8 GB).

## 3. Selection and the stopping test

Candidates: V2-L (logistic), V2-G (LightGBM), V2-GR (regularised), V2-K2 (corroborated). Full tables in `09_Stage2_E2_V2_Threshold_Sensitivity.md` and `11_Stage2_E2_Model_Comparison.md`.

| Candidate | `beta*` | Worst of 12 | Transfer gain (points) | Eligible |
|---|---|---|---|---|
| V2-L | 0.15 | +0.52 | +1.54 [0.99, 2.16] | no (worst case over the allowance, gain under 3) |
| **V2-G** | **0.10** | **+0.455** | **+7.10 [5.86, 8.46]** | **yes** |
| V2-GR | none | | | no (no `beta` meets the margin rule) |
| V2-K2 | 0.15 | +0.38 | +4.94 [3.89, 6.05] | yes |

The stopping test (no eligible candidate: stop and keep the engine) did **not** trigger. V2-G has the largest gain among the eligible by 2.2 points. Rule 3: without whole-payer indicators and renewals the V2-G gain is +5.00 points (70% of +7.10).

## 4. The trade-off

| `beta` | Mean realized increase | Worst of 12 | Held-out gain (points) |
|---|---|---|---|
| 0.50 (V1's rule) | +0.59 | +1.52 | +9.69 |
| 0.25 (the suggested starting target) | +0.27 | +0.83 | +8.27 |
| **0.10 (V2)** | **+0.10** | **+0.46** | **+7.10** |
| 0.05 | +0.08 | +0.38 | +6.23 |

**+0.25 does not satisfy the pre-registered margin** (mean + 2 SD = 0.75; one bank-seed reaches +0.83). The gain stays meaningful: detection after onset goes from 32.4% to 39.5% of decliners with about 16 extra warned healthy customers across all four banks
(+4, +6, +3, +3 in banks A to D, of about 4,000 stress customers each). Precision rises in every bank (A 8.3 to 9.9%, B 12.6 to 14.4%, C 9.7 to 11.6%, D 13.6 to 17.1%) and false alerts per 100 customer-months move by about 0.01.
Recall was not simply lowered until a criterion passed: the margin came from the held-out spread of the operating point, and the cost (2.6 points of gain) is quantified above.

## 5. Questions the protocol asked

- **Global against bank-specific calibration.** Per-bank thresholds follow section 5 of the protocol and are kept. The spread inside a bank (three held-out seeds) is larger than the difference between banks, so a bank-specific margin cannot be estimated and is not introduced. A single pooled threshold would need Amendment A3 and was not run.
- **Features and artifacts.** Whole-payer indicators and own-account transfers carry the gain; whole-payer indicators also widen the operating-point spread. Look-alike patterns (treasury, churn, restructure) drive the added false positives. The model uses the generator's decline-pathway signals; this analysis cannot show whether they are artifacts (`07_...`, `11_...`).
- **Model choice.** Logistic regression and the regularised LightGBM were not better: logistic cannot reach the 3-point bar under the margin, the regularised model has no admissible operating point.
- **Calibration.** The raw LightGBM score is roughly calibrated to the training population; nothing is a probability and nothing is shown on screen.

## 6. The frozen V2 candidate

`deliverables/program_stage2/frozen_candidates_v2.json` (candidate `E2-V2:V2-G`): V1's eight model files unchanged (SHA-256 equal to V1's), new per-bank thresholds matched at `beta` 0.10 on the pooled out-of-fold scores of all three development seeds
(full model: A 0.497, B 0.431, C 0.553, D 0.608 against V1's 0.321, 0.273, 0.354, 0.424), calibration method none, the three acceptance rules **unchanged**, code hashes of 26 files, proposed validation seeds 82007-82009, status "FROZEN, NOT VALIDATED".
Seven code files and the V2 protocol are hashed; `tests/test_s2_v2.py` checks the file, the reuse of V1's models and that the rules are unchanged.

## 7. Limitations

- **Twelve held-out values** set the margin; resampling puts the bound above 0.5 in about 7% of resamples at `beta` 0.10 (47% at 0.15). Bank B at `beta` 0.10 reached +0.455 on one seed.
- The scores that set each threshold came from models that had seen the held-out seed, and the frozen scorer is a refit on all three seeds: a different model from the one whose scores set the threshold. Extra development seeds scored by the refit model would remove both limits (not generated).
- Development gains are optimistic, and the validation result of V1 (+10.99) was larger than development's, so the gain size is not the open question: the false-positive allowance is.
- The generator's decline signals may be inflating the gain; this is not isolated.
- No claim of early prediction, banking performance or production readiness.

## 8. Not done

No validation V2 data were generated, no sealed-test data, nothing integrated, nothing pushed, the engine and the demo are unchanged.
