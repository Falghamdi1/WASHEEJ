# Program Stage 2: decision record

Updated 7 Dec 2026. **SYNTHETIC DATA ONLY.** Nothing here is a real-world performance claim. Separate conclusions for E1, E2 and R follow the log.

## 1. Decision log

| Date | Decision or event | Reference |
|---|---|---|
| 5 Dec | P1-P12 approved as recommended | `01_Roadmap.md` |
| 6 Dec | Stage 2 protocol, S2-0 to S2-4, Amendments A1 and A2 approved; sealed test only after a validation pass and the user's approval | `02_Stage2_Protocol.md` |
| 6 Dec | Development run: E2 K1_G (LightGBM added) selected; E1 and R below their bars | `03_...`, commit `4d06e89` |
| 6 Dec | User: validate E2 only; E1 and R are not validated | commit `292ea8f` (frozen) |
| 6 Dec | **E2 V1 validated once (version 1 of 3): FAILED rule 2** (B +0.682, C +0.801 against 0.5) | `04_...`, `76a2d23` |
| 7 Dec | Resource investigation; sequential guarded runs adopted | `06_...`, `0bbc2bb` |
| 7 Dec | E2 V2 development protocol pre-registered | `05_...`, `7124ae1` |
| 7 Dec | V2 development: V2-G selected at `beta` 0.10 (held-out +7.10 points, worst realized +0.46) | `08_...`, `09_...`, `10_...`, `11_...` |
| 7 Dec | V2 candidate frozen, **not validated** | `deliverables/program_stage2/frozen_candidates_v2.json`, `1b9edd4` |
| 7 Dec | V1 failure analysis (Part B written after the V2 freeze, not used for V2) | `07_...` |

## 2. Conclusions, kept separate

**E1, genuine early warning before deterioration starts.** No candidate showed a gain on development (0.0 to +0.25 points, intervals touching 0) and the synthetic data carry almost no pre-onset signal. E1 was not validated. No early-prediction claim is supported by anything in Stage 2.

**E2, detection after deterioration has started.** V1 (LightGBM added, operating point at the allowance) **failed** its frozen validation on rule 2; it detects more decliners (+10.99 points) but exceeded the false-positive allowance in two banks. V1 is not characterised as successful and is not integrated.
The failure was predictable from development data: held-out realized increases at V1's rule averaged +0.59 (SD 0.39, worst +1.52), and V1's validation cells averaged +0.56 (7 of 12 over the allowance). V2 (the same models with a conservative operating point) is **frozen and unvalidated**; its evidence is development-only (held-out +7.10 points, false-positive increase +0.10, worst +0.46).
Today's engine remains the product's detector for E2 until an independent validation passes all three unchanged rules.

**R, prioritisation of open cases for relationship managers.** Development only (Amendment A2): the best orderings gain +2.3 to +2.7 points at top 5 per RM against a 3-point bar (decisive intervals, below the bar). Not validated; no claim. Top 10 is descriptive (16 eligible units).

## 3. What is needed to go further (the user's decisions)

1. **Approve validation V2 (version 2 of 3) of the frozen V2 candidate, or stop here.** The stopping test did not trigger, so stopping is a choice, not a requirement. Validation V2 needs: the user's explicit approval; a protocol amendment (A3) adding seeds **82007-82009** (82004-82006 are consumed) with the three rules unchanged;
   an approval marker `deliverables/program_stage2/V2_VALIDATION_APPROVED.txt` (generation is refused without it and without the frozen file); the sealed test stays ungenerated unless V2 passes and the user approves it.
2. **Disk space first.** Generation without delivery files is about 87 MB per dataset (36 datasets, about 3.1 GB) plus first-release copies, S0 caches and feature tables; **free disk is 4.4 GB** and the pagefile holds 46 GB. Free at least 10 GB beforehand (`06_...` lists what occupies the disk). Run only under `eval.guarded_run`, one worker, with `--min-disk-gb 2.5`, and nothing else alongside.
3. **Time:** about an hour to generate with one worker, 3 hours to re-score the engine on the 36 copies (one worker slower), minutes for the V2 validation run itself.
4. **Optional, development-only:** generate central-only development seeds (about 1 GB, 12 datasets) as a clean calibration set scored by the refit model, to remove the two limitations of the margin estimate before spending a validation version.

## 4. Risks stated plainly

V2 can still fail: the margin rests on twelve values; one bank-seed reached +0.455 at the chosen point; a heavier healthy-score tail in the new seeds (as bank B showed on validation V1) would move the operating point again. A second failure would use version 2 of the three allowed validation versions.

## 5. Unchanged

The engine (`c16d776a4916d3e2`), the demo, `main`, the V1 frozen file and report, and the three acceptance rules. Nothing is pushed.


## Update, 7 Dec 2026: validation V2 result (version 2 of 3)

`E2-V2:V2-G` met all three frozen rules on fresh seeds 82007 to 82009 (pooled +7.41 points [6.17, 8.77]; stress-set increase +0.02, +0.23, +0.34 and +0.16 points in banks A to D; +4.94 points without whole-payer indicators and renewals).
Full report: `13_Stage2_E2_V2_Validation_Results.md`. Caveats: bank C's interval reaches 0.52 points (the rule is a point-estimate rule, met at +0.34); bank B's gain is small (+3.06 points).
The earlier "possible outcomes" in this record are superseded for E2 only; E1 and R conclusions are unchanged. The sealed test stays ungenerated until you separately approve it. Nothing is integrated or pushed.

## Final Stage 2 decision, 8 Dec 2026 (after the sealed test)

SYNTHETIC DATA ONLY. This supersedes section 2's E2 paragraph and section 3; the history above is left as written. Full result: `15_Stage2_E2_V2_Sealed_Test_Results.md`.

| Question | Decision | Evidence |
|---|---|---|
| **E1**, early warning before deterioration starts | **Not demonstrated.** No candidate; no early-prediction claim | Development gains 0.0 to +0.25 points; not validated; no sealed test. On the sealed data V2's early measure is 177 against the engine's 176 |
| **E2**, detection within 60 days after onset | **`E2-V2:V2-G` passed the sealed test** (all three frozen rules): +8.38 points [7.27, 9.58]. Not integrated; today's engine stays in the product | V1 failed validation (rule 2); V2 passed validation V2 and the sealed test. Risk: bank C meets the false-positive rule by 4 customers, upper bound 0.58 to 0.62 against 0.5 |
| **R**, ordering open cases for relationship managers | **Not demonstrated.** Below the 3-point bar; no claim | Development only (+2.3 to +2.7 points at top 5); not validated; no sealed test |

Open for the user, none started: whether to ask for an integration proposal for E2 (A4.8 terms), or to stop Stage 2 here. Any use beyond that needs real-data evidence that does not exist. Nothing is pushed.
