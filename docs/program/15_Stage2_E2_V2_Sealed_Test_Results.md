# Program Stage 2: E2 version 2, sealed independent test result

**SYNTHETIC DATA ONLY. Fictional customers, not STC Bank data. Not real banking accuracy.** 8 Dec 2026, branch `post-hackathon` (local, not pushed).

**E2 is detection after deterioration has begun (decliners warned within 60 days after onset). It is not early prediction, and nothing here shows early warning.**

## 1. Classification

**PASS: the frozen candidate `E2-V2:V2-G` meets all three frozen rules on the sealed test.** The rules, models, thresholds, features and procedure are those frozen before any sealed data existed. The seeds 83005 to 83008 are now consumed.

| Rule (central regime, banks A to D) | Requirement | Result | Met |
|---|---|---|---|
| 1 | Pooled detection gain at least 3 points, 95% interval above 0 | 702 to 883 of 2,160 decliners: **+8.38 points [7.27, 9.58]** | yes |
| 2 | Stress-set share warned up by at most 0.5 points in EVERY bank (point estimate) | A +0.06, B +0.27, C +0.41, D +0.14 | yes |
| 3 | At least half of the gain kept without whole-payer indicators and `fac_renewal` | +5.19 points [4.31, 6.11] (814 of 2,160), **62%** of the gain | yes |

Every customer warned by today's engine (S0) is still warned (superset check).

The stored `reading` string says "E2 V2 generalised on this **validation** set: all three rules met". The wording was carried over from the validation V2 procedure; this is the sealed test. The raw JSON is left as written.

## 2. Per bank (central)

| Bank | Decliners warned within 60 days, S0 to V2 (of n) | Gain, points [95%] | Stress set warned, S0 to V2 (of n) | Change, points [bootstrap 95%] | Change, exact 95% (supplementary) | Added customers, of allowed | Gain without whole-payer and renewals |
|---|---|---|---|---|---|---|---|
| A | 118 to 146 (360) | +7.78 [5.28, 10.56] | 2,145 to 2,148 (5,400) | +0.06 [0.00, 0.13] | [0.01, 0.16] | 3 of 27 | +4.44 |
| B | 101 to 123 (480) | +4.58 [2.71, 6.67] | 1,008 to 1,022 (5,280) | +0.27 [0.13, 0.40] | [0.15, 0.44] | 14 of 26 | +4.58 |
| C | 245 to 306 (600) | +10.17 [7.83, 12.67] | 2,974 to 2,995 (5,160) | +0.41 [0.25, 0.58] | [0.25, 0.62] | 21 of 25 | +6.67 |
| D | 238 to 308 (720) | +9.72 [7.50, 12.08] | 1,976 to 1,983 (5,040) | +0.14 [0.04, 0.26] | [0.06, 0.29] | 7 of 25 | +4.72 |

Bank B's ablated and full models are identical (it has no whole-payer or renewal columns), so it adds nothing to rule 3 for or against.

**Bank E (unseen schema; bank A's frozen files and thresholds; reported apart, not part of the decision):** 180 to 213 of 480 decliners (+6.88 points); stress set 2,144 to 2,149 of 5,280 (+0.09 points, exact [0.03, 0.22]).

**Other regimes (reported, not decisive):** the same pattern. Stress-set additions are the same counts as central in every bank; gains are positive in every bank (pessimistic: A 119 to 144, B 102 to 122, C 244 to 308, D 232 to 307, E 175 to 209; favourable: A 108 to 134, B 103 to 125, C 245 to 306, D 220 to 290, E 175 to 201).

## 3. Statistical uncertainty, kept apart from the frozen rules

The frozen rules decide; intervals do not change the classification in either direction.

- **Rule 1:** the customer bootstrap [7.27, 9.58] and the supplementary cell-level bootstrap [6.82, 10.00] are both well above 3 points.
- **Rule 2:** banks A, B and D have upper bounds below 0.5. **Bank C does not**: +0.41 meets the point-estimate rule, but the upper bound is 0.58 (bootstrap) or 0.62 (exact). It had 4 customers of slack (6 at validation, where it was +0.34). This is the main risk for any later use.
- Two of the 16 bank by seed cells exceed 0.5 on their own (B seed 83008 +0.68, C seed 83006 +0.54). The rule is per bank over its four seeds, so this does not breach it.
- **Rule 3:** 62% against a required 50%, a point comparison.
- Cell gains range from +3.33 to +14.44 points across the 16 decision cells.

## 4. Secondary measures (central, banks A to D; not part of the decision)

| Measure | S0 | V2 |
|---|---|---|
| Decliners warned within 30 days after onset | 417 | 506 |
| Within 90 days | 867 | 1,151 |
| **Early (60-day early-warning measure)** | **176** | **177** |
| Precision (harness definition) | 10.5% (1,047 of 9,956) | 13.1% (1,341 of 10,208) |
| False alerts per 100 customer-months | 1.58 | 1.59 |

Median lead among detected decliners stays negative in every bank (S0 -88 to -55 days, V2 -76 to -50): warnings typically come after onset.

**Today's engine already warns 39% of healthy and recovery customers at some point** (8,103 of 20,880; 19% to 58% by bank). V2 adds 45 (8,148). The rules limit the increase, not this level.

## 5. Baselines (computed after the decision; central, banks A to D)

| System | Decliners within 60 days (of 2,160) | Stress set warned (of 20,880) | Precision |
|---|---|---|---|
| S0, today's engine | 702 | 39% | 10.5% |
| V2 | 883 | 39% | 13.1% |
| B2 Gregorian-only calendar | 591 | 76% | 5.1% |
| Lag-12 detector (monthly form of lag-52) | 1,383 | 87% | 9.3% |
| Level-6 detector | 1,504 | 95% | 9.5% |
| RM rule: money in down 20% | 1,769 | 98% | 9.9% |
| Four RM rules combined | 1,860 | 99% | 10.3% |

The lag-12, level-6 and RM rules warn **far more decliners** than V2. They do so by warning 87% to 99% of healthy and recovery customers.

## 6. Limits

- Synthetic data from the same generator; fresh draws, not a different process. No real banking evidence, no ROI claim.
- 16 customer populations decide (4 banks by 4 seeds); the three regimes share customers.
- **Correction to A4.2:** its inferred calendar windows were wrong. The manifests (bank A) show seed 83005 = 2027-06, 83006 = 07, 83007 = 05, 83008 = 06. These are the same three months as Phase 7's consumed test seeds.
- V2's operating point was designed knowing V1 had failed rule 2 (chosen on development data only).

## 7. What was run, and how it was interrupted

Authorization: the user's sealed-test authorization of 7 Dec 2026, recorded in `SEALED_TEST_APPROVED.txt` (commit `1da11e0`). Before the marker, one change was made to the runner to preserve raw scores (`2e7cb4d`; output only; development dry run identical; suite 755 tests, 0 failed, 4 skipped).

| When | Step | Outcome |
|---|---|---|
| 7 Dec 16:04 to 17:36 | generate 60 datasets | done |
| 7 Dec 17:36 to 17:39 | first-release copies, fingerprint | done; **paused at the user's request** (app update): the chain shell was stopped during copies, copies finished, fingerprint run by hand |
| 7 Dec 17:44 to 20:52 | score (resume 1) | **stopped by the disk guard** (1.44 GB free, floor 2.5): 17 of 60 scored and complete; no metric computed |
| 8 Dec 06:50 to 14:50 | score (resume 2) | the remaining 43; done |
| 8 Dec 14:50 to 15:06 | decide, baselines, supplementary | each ran once, exit 0 |

- **Resume after the guard stop** was not automatic. The user freed disk and replied "Resume from 17"; basis A4.6 (a stop is resumed from persisted units). Gate, fingerprint, packages and the completeness of the 17 units were re-checked first. This was a guard stop, not a crash, so the A4.7 clause was not used.
- **Disk loss:** free space fell from 14.56 to 1.44 GB in the first scoring session. Scoring's cache was 14 MB, the pagefile grew about 1 GB and other new files about 1.5 GB; **about 10 GB is UNVERIFIED**. Free space was 27.75 GB at resume (minimum 19.13 GB afterwards).
- Between the two scoring sessions the pagefile went from 27.5 to 16.1 GB and the commit limit from 43.6 to 32.2 GB. Packages, code hash and data fingerprint were unchanged.
- The guard's summary line for `supplementary` shows placeholder values (it ran 5 s, before any resource sample).
- Blindness: during scoring only dataset names were printed; the first metrics appeared in `decide`.

## 8. Reproducibility

- Frozen spec SHA-256 (LF) `df47804bbcf2f26926c9c6d5643c7da5ae4fbc176cd35f7656051dff2b7815ab`; runner `c7bd1a7d60a135d3090e64bca04b6519081ca18932ef9e34db7b3e360b706e7e` (both equal to the marker's); engine code hash `c16d776a4916d3e2`.
- `git diff 1da11e0..HEAD` before this report: only `docs/program/01_Roadmap.md`; working tree clean at each check.
- Environment: Python 3.11.9, lightgbm 4.7.0, pandas 3.1.1, numpy 2.4.6, scikit-learn 1.9.1, scipy 1.17.1, pyarrow 26.0.1, psutil 7.2.2, Windows 10.0.26300, 16 GB RAM.
- After the run, the harness and sealed-gate tests passed with the sealed data present (32 passed, 1 skipped). The full suite was not rerun (last full run: 755, 0 failed, before generation).
- Internal consistency check: re-counting the same run's stored vectors gave the same det60 and stress-set counts as its JSON (all banks, regimes and variants). This is not an independent rescoring.
- Thresholds in the stored raw scores equal the frozen ones (full: A 0.497, B 0.431, C 0.553, D 0.608; without whole-payer and renewals: A 0.492, B 0.431, C 0.591, D 0.691); bank E used bank A's 0.497 and 0.492.
- Raw outputs are in `data/processed/analysis_results/stage2/sealed_v2/` (gitignored, local only), with copies of logs and results in `evidence/` (not the predictions or vectors). SHA-256:

| File | SHA-256 |
|---|---|
| `sealed_v2.json` | `02af442b9d3472f5682c9174e98832bc26dcded61b207892b6165c1e71be218f` |
| `sealed_v2_baselines.json` | `08e5b9d9442e78714b50d0dddfff4f78f4c2eeec361400807a9cda3984e8b987` |
| `sealed_v2_supplementary.json` | `93d9bd08cbf36bd957735638598c2c64ff35f14f271483164c14d9f62080cecc` |
| `sealed_v2_fingerprint.json` (60 datasets) | `2005ff30a03bab3b679101c79b36c6a97d42857e0d0948c7c496a1192fd7233f` |
| `sealed_v2_predictions.parquet` | `d340cbdd7f0c166de3a85be5b71232b5857c119704cc701fddec8e67ba10019b` |
| `sealed_v2_vectors.pkl` | `693ff50de47f9a71fe61c96a747911763b43f5e6d14643fae467831bb7f90ece` |
| `sealed_chain.log` | `520046eab5b1332ba84d24aac00ad45c30abfb9a4efcd9da0be58eb28a69c967` |
| `preflight.json` | `236629ac30dbf63030f19032acc9bd31259b0359e002ea2b1b5ff15194f27f44` |

## 9. What this does and does not allow

- Under A4.8, a pass recommends only an **integration proposal** (off switch, byte-identical when off, evidence gate and human review kept, no probability on screen, never evidence of cause). None has been drafted.
- Nothing is integrated or pushed. The product's detector is unchanged. This is not production readiness.
- E1 and R had no sealed test; their conclusions are unchanged.
- The sealed data cannot be used for further tuning.
