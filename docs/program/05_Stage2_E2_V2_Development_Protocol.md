# Program Stage 2: E2 version 2, development protocol (pre-registration)

**SYNTHETIC DATA ONLY.** 7 Dec 2026, branch `post-hackathon`. Written and committed **before any V2 development curve, threshold or candidate score is
computed**. Follows the failed validation of E2 V1 (`04_Stage2_Validation_Results.md`, commit `76a2d23`). Nothing here changes the V1 frozen file,
its results, the original protocol or the three acceptance rules. **E2 is detection after deterioration has begun. It is not early prediction.**

## 1. What V2 may and may not use (firewall)

- **Development data only:** seeds 81001-81003 (banks A-D, central regime for threshold work; all regimes for reporting), their first-release copies and the S0 caches already
  scored on them. No validation record (seeds 82004-82006) is read, scored or used to select anything for V2 until a V2 frozen file exists and the user has approved validation V2.
- **The only validation facts V2 may use** are those already in the committed V1 report: rule 2 failed, and the four per-bank false-positive changes (+0.296, +0.682, +0.801, +0.450 points).
  Nothing record-level (score distributions of validation customers, which customers were added) is examined before V2 is frozen.
- The **V1 post-mortem on validation aggregates is written last**, after the V2 specification, and is labelled "not used for V2".
- Every V1-hashed file (`s2_seeds.py`, `s2_freeze.py`, `s2_validate.py`, `s2_select.py`, ...) stays unedited. V2 code lives in new files `eval/s2_v2_*.py`.
- Seeds, all fixed now: model `20261206` (as V1), bootstrap `20261206`, 2,000 resamples; no other randomness. Experiments are logged in `stage2/v2/experiment_log.json`.

## 2. The question

V1's thresholds were matched to an exact +0.5-point budget on development out-of-fold scores, and the realized increase on new customers varied around that figure
(two banks over, two under). The development-only question: **how large is the transfer error of a threshold matched on some seeds and applied to another, and what operating point
leaves enough margin that rule 2 holds on unseen customers, while the detection gain stays meaningful?**

## 3. Transfer measurement (development only)

For each bank `b` and held-out development seed `i`:
1. Scores for the held-out seed come from the model fitted on the OTHER two seeds (out of fold), as in V1.
2. The threshold `t(b, i, beta)` is the lowest threshold at which the stress-set share warned (S0 or score at or above it, any time) rises by at most `beta` points over S0, matched on the
   **pooled out-of-fold scores of the other two seeds** (`eval.p7_harness.matched_threshold`).
3. **Realized increase** `r(b, i, beta)` = the increase that threshold actually produces on the held-out seed; **transfer gain** = the detection gain (decliners detected within 60 days after
   onset, `det60`) on the held-out seed with that threshold. Twelve bank x seed values per candidate and `beta`.
- **Known limitation, stated now:** the scores of the two other seeds were produced by models that had seen the held-out seed (the V1 nested leak), and the V1 frozen scorer was a refit on all
  three seeds, a different model from the two-seed models whose scores set the threshold. Neither can be removed with three development seeds. A clean calibration set (extra development seeds
  scored by the refit model) would remove both; it is recorded as an option for the user (section 9), not done here.

## 4. Margin rule (fixed before any curve)

- `beta` grid (points): 0.50, 0.40, 0.30, 0.25, 0.20, 0.15, 0.10, 0.05.
- For a candidate, **`beta*` = the largest `beta` in the grid for which `mean(r) + 2 * SD(r) <= 0.5` over its twelve realized increases** (sample SD, pooled over banks and seeds).
  If no `beta` qualifies the candidate has no operating point and is out.
- The user's +0.25 is a starting target and one grid point; the transfer errors, not the target, decide `beta*`. A margin is not chosen because it clears one bank.

## 5. Candidates (fixed set) and the selection rule

| ID | Model | Form |
|---|---|---|
| V2-L | logistic regression, V1 settings (C per bank by out-of-fold PR-AUC among 0.01, 0.1, 1) | added to S0 |
| V2-G | LightGBM, V1 settings (leaves 7 or 15 per bank by out-of-fold PR-AUC) | added to S0 |
| V2-GR | more regularised LightGBM: 7 leaves, `min_child_samples` 500, `reg_lambda` 10, 300 trees, other settings as V1 | added to S0 |
| V2-K2 | V2-G corroborated by S0's expected-value check (at least one month below range) | added to S0 |

- V1's candidate (K1_G at `beta` 0.50) is reported for history, not as a candidate. Simple detectors and RM rules are reported for context.
- **Eligible** = (a) a `beta*` exists; (b) the worst of its twelve realized increases at `beta*` is at most 0.5; (c) the pooled transfer gain is at least 3 points with a paired bootstrap 95% interval above 0;
  (d) the same procedure without whole-payer indicators and facility renewals keeps at least half of that gain.
- **Selected** = the eligible candidate with the largest transfer gain; a difference of 0.5 points or less goes to the simpler one (order V2-L, V2-G, V2-GR, V2-K2). **One V2 candidate or none.**
- **Stopping test, fixed now:** if no candidate is eligible (the margin needed for rule 2 to hold on held-out development seeds leaves a pooled transfer gain below 3 points, or an interval touching 0),
  **recommend stopping and keeping the current engine; no validation data are requested.**
- Frozen thresholds of a selected candidate: per bank, matched at `beta*` on the pooled out-of-fold scores of all three seeds; the frozen scorer is the V1 form (refit on all three seeds).

## 5a. Questions reported but not selectable here

- **Global versus per-bank thresholds.** V1 and protocol section 5 use per-bank thresholds. A single pooled threshold would contradict section 5 and needs an amendment (A3) approved before use. Reported on development only.
- **Bank-specific margins** (a different `beta*` per bank) are not introduced automatically; reported with the evidence for and against.
- **Fold-ensemble scorer** (the average of the three fold models): its operating point cannot be measured out of fold on three seeds, so it is not a candidate; recorded as testable only with extra development seeds.

## 6. Development diagnostics (before any candidate is chosen)

D1 operating-point variability per bank and seed at V1's `beta` 0.50; D2 score distributions of stress-set customers per bank and seed (maximum score per customer) and S0's own stress-set rate per seed;
D3 where added false positives sit (role healthy, recovery, look-alike patterns, sector, size) and which features distinguish them; D4 feature-group drop (transfer gain and realized increase without each group), including whole-payer and renewals;
D5 discrimination (PR-AUC, ROC-AUC) against operating-point stability against calibration (Brier, reliability), kept apart.

## 7. Acceptance rules for any V2 validation (unchanged from the protocol and V1)

1. Pooled detection improvement of at least 3 points, with the 95% interval above 0. 2. Stress-set share warned rises by at most 0.5 points in EVERY bank. 3. At least half of the gain kept without whole-payer indicators and renewals.
These are not changed to make V2 pass.

## 8. Process

V2 development, then (only if a candidate is eligible) a frozen V2 specification committed **before** any validation V2 data exist. Validation V2 uses **fresh seeds** (never 82004-82006), needs the user's explicit approval and
a protocol amendment (the approved seed list covers V1 only), and counts as version 2 of the three allowed. The sealed test stays ungenerated.

## 9. Recorded for the user

- **Extra development seeds (optional, about 1 GB, central regime, 12 datasets):** a held-out calibration set scored by the refit model would remove the two limitations in section 3. Not generated without approval.
- **Disk:** 6.8 GB free (7 Dec). Validation V2 needs about 4.2 GB plus the generation peak that exhausted the disk for V1; the user must free space or approve removing V1's rebuildable `delivery/` folders first.
