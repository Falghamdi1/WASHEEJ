# Program Stage 2: E2 version 2, independent validation result

**SYNTHETIC DATA ONLY.** 7 Dec 2026, branch `post-hackathon` (local, not pushed). Validation **version 2 of 3** of the frozen candidate `E2-V2:V2-G`
(`deliverables/program_stage2/frozen_candidates_v2.json`, engine code hash `c16d776a4916d3e2`), on 36 new datasets from fresh seeds 82007 to 82009 (**12 distinct customer populations**, one per bank and seed, each in three regime variants that share the same customers; the decision uses the 12 central populations. Details: `14_Stage2_E2_V2_PreSeal_Audit.md`)
(Amendment A3). Models, thresholds and the three acceptance rules are exactly those frozen before any validation V2 data existed; nothing was fitted, tuned or re-run on these data.
`validate` ran once to completion (two earlier launches were stopped by the resource guard before computing anything; no result existed). Source: `stage2/validation_v2/validation_v2.json`.

**E2 is detection after deterioration has begun (decliners warned within 60 days after onset). It is not early prediction, and this result says nothing about early warning.**

## Decision (central regime, the pre-registered unit)

| Rule | Requirement | Result | Met |
|---|---|---|---|
| 1 | Pooled detection gain at least 3 points, 95% interval above 0 | 530 to 650 of 1,620 decliners: **+7.41 points [6.17, 8.77]** | yes |
| 2 | Stress-set share warned up by at most 0.5 points in EVERY bank (point estimate) | A +0.02, B +0.23, C +0.34, D +0.16 points (largest +0.336, bank C) | yes |
| 3 | At least half of the gain kept without whole-payer indicators and renewals | +4.94 points [3.89, 6.05], that is 67% of the gain | yes |

All three frozen rules are met. Superset check: every customer warned by today's engine is still warned.

## Per bank (central; exact counts; paired bootstrap 95% intervals)

| Bank | Decliners warned within 60 days, S0 to V2 (of n) | Gain, points [95%] | Stress set warned, S0 to V2 (of n) | Change, points [95%] | Gain without whole-payer and renewals |
|---|---|---|---|---|---|
| A | 78 to 110 (270) | +11.85 [8.15, 15.93] | 1,648 to 1,649 (4,050) | +0.02 [0.00, 0.07] | +8.52 |
| B | 82 to 93 (360) | +3.06 [1.39, 5.00] | 770 to 779 (3,960) | +0.23 [0.08, 0.38] | +3.06 |
| C | 187 to 222 (450) | +7.78 [5.33, 10.22] | 2,204 to 2,217 (3,870) | +0.34 [0.18, 0.52] | +4.89 |
| D | 183 to 225 (540) | +7.78 [5.56, 10.19] | 1,464 to 1,470 (3,780) | +0.16 [0.05, 0.29] | +4.44 |

- **Bank C's interval reaches 0.52**, above the 0.5-point allowance, although its point estimate (+0.34) meets the frozen rule (which is a point-estimate rule, as in Phase 7 and V1). The result is not "comfortably inside" the allowance for C.
- **Bank B's gain is small** (+3.06 points, lower interval 1.39); B is the weakest bank for detection and supplies 9% of the pooled gain from 22% of the decliners.
- **Bank B note on rule 3:** bank B's feature set has no whole-payer or renewal columns, so its full and ablated models are identical and its "gain without whole-payer indicators and renewals" (+3.06) equals its full gain by construction. Rule 3 is therefore carried by banks A, C and D (+8.52, +4.89 and +4.44 points); bank B adds nothing to it, for or against.
- Regime check (not part of the decision): the same pattern holds in the pessimistic and favourable regimes (stress-set increase at most 13 customers in any bank; gains positive in every bank and regime).

## What changed from V1 (for context, not a comparison of tuned results)

V1 (+10.99 points) failed rule 2 (+0.296, +0.682, +0.801, +0.450 points). V2 uses V1's models at a more conservative threshold chosen on development data only (`beta` 0.10 by the pre-registered margin rule).
V2 gives up part of the gain (+7.41 against +10.99) and, on new customers, the false-positive increase stayed inside the allowance in every bank. This is one validation draw of 12 bank by seed cells (the three calendar windows are the same as V1's), the same limitation recorded before the run (the margin rested on 12 development values).

## Baselines (computed after the decision; not part of it)

Pooled over banks, central: today's engine warns 530 decliners and 6,086 of 15,660 stress-set customers; V2 warns 650 and 6,115. The simple detectors and RM rules reach higher decliner counts only by warning almost everyone:
lag-12 979 decliners with 13,710 stress-set warned (88%); level-6 1,093 with 14,904 (95%); the four RM rules combined 1,418 with 15,510 (99%); Gregorian-only calendar 455 with 12,038 (77%). These are not usable operating points and are shown only for honesty.

## What this does and does not show

- E2 V2 met its frozen criteria on synthetic data it had never seen. It is a candidate for the **sealed test**, which has **not been generated**: it needs a recorded validation pass (now recorded here) **and a separate approval from you**.
- This is synthetic evidence only. It is not real banking accuracy, not an ROI claim, not early prediction, and says nothing about R (ranking) or E1 (early warning), which keep their own conclusions.
- Nothing is integrated: the model is not in the product, the engine and the demo folder are unchanged, nothing is pushed.
- Marker hash note: `V2_VALIDATION_APPROVED.txt` records the raw-bytes SHA-256 of the frozen file (`dc96d647...`); `validate` records the line-ending-normalised one (`df47804b...`), the same content on Windows (CRLF on disk).
