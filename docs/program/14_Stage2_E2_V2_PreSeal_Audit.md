# Program Stage 2: E2-V2 independent pre-seal audit

**SYNTHETIC DATA ONLY.** 7 Dec 2026, branch `post-hackathon` (local, not pushed). Read-only audit of the validation V2 result (commit `57185fe`, report `13_Stage2_E2_V2_Validation_Results.md`).
No model, feature, threshold, rule or evaluation procedure was changed; no validation was rerun; seeds 83005 to 83008 were not generated; nothing was pushed or integrated. The only things added are this report,
the read-only script `eval/s2_v2_preseal_audit.py` (loads stored vectors only) and an evidence folder with SHA-256 manifest
(`data/processed/analysis_results/stage2/audit_pre_seal/`, gitignored: chain log, resource log copy, result copy, script output).
**E2 is detection after decline onset. It is not early prediction (E1) and not ranking (R).**

## Decision

**PASS WITH QUALIFICATIONS.** The result is reproducible, the freeze held, and the aborted attempts left no state. The qualifications are real and are listed in section 7:
the 36 datasets are 12 distinct customer populations, not 36; the validation calendars repeat V1's; V2's design was informed by V1's failure; bank C's margin is thin; bank B's rule-3 contribution is vacuous;
and the sealed-test gate in code is not yet V2-aware. **A sealed test is justified, but only after the prerequisites in section 8 and your explicit authorization.**

## 1. Validation independence

**Freeze timeline (file mtimes and commits, all +03:00).** Last V2 development output `selected_evaluation.json` 6 Dec 20:32; frozen file written and committed 6 Dec 20:36 (`1b9edd4`); V1 post-mortem written 20:37 (after the freeze, as the protocol required);
Amendment A3 and approval marker 7 Dec 05:33 (`70ec7ac`); generation started about 06:08; validation result written 13:48. Between the freeze and the run only docs, `eval/s2_v1_postmortem.py`, `eval/s2_v2_report.py` and `tests/test_s2_v2.py` (one string case, `9f6fc0c`) changed;
none is on the validation path. `git diff 1b9edd4 70ec7ac` touches no hashed code, model file, `simgen/` or `washeej/`.

**Hashes.** `check_frozen(strict)` passed at run time and passes again now: engine code hash `c16d776a4916d3e2`, 26 hashed code files (including `early_eval`, `p7_harness`, `p7_dev`, `phase4_candidates`, `s2_select`, `s2_dev`, `generator_v4`), 8 model files.
`spec_sha256` in the result (`df47804b...`) equals the git blob of the frozen file at `1b9edd4` and at HEAD (the blob has LF; the Windows working copy has 799 CRs, so a raw hash of the working copy is `dc96d647...`). The earlier "CRLF on disk" explanation is correct.

**Firewall.** No V2 development, diagnostic or freeze script reads validation data (checked by grep and by their docstrings); the only V1 validation facts used were the four per-bank figures in the committed V1 report, as the protocol allowed.
The post-mortem file is dated after the freeze.

**Are seeds 82007 to 82009 independent of V1 and development?** The generator seeds every random stream with `default_rng([seed, customer_index, stream])`, so different seeds give independent streams.
Empirically, position-matched customers' monthly log inflow changes correlate at -0.011 (bank a, val7 vs val8), -0.019 (val7 vs dev1) and +0.038 (val7 vs V1 val4): none detectable. Customer IDs differ by seed (`CA-18001` vs `CA-15001`, `CA-02001`). So the V2 draws are new draws from the **same generator**, not a different process.

**Limits on independence (recorded, not fixable without new data):**
1. **The 36 datasets are 12 customer populations.** The three regime copies of one bank and seed have identical inflow series (correlation 1.000 on 400 customers). The decision uses the central regime only (12 bank by seed cells); pessimistic and favourable are not independent replicates.
2. **Banks within a seed share the stream key** (the key has no bank). A position-matched test found only +0.029 correlation between bank a and bank b at val7 (controls -0.02 to +0.04), so no dependence is detectable, but the design does not rule it out.
3. **Calendar windows repeat V1's exactly:** val7/8/9 start 2025-06, 2025-04, 2025-05, the same as val4/5/6 (start depends on `seed % 3`). Calendar-dependent behaviour is therefore not independently varied between V1 and V2 validation, nor within V2 (three windows only).
4. **V2's design was informed by V1's validation failure** (a more conservative operating point chosen after learning that rule 2 failed and by how much). This is allowed by the protocol and was documented, but V2's validation is not blind to V1's outcome. The sealed test is the remedy.
5. Same generator, same banks A to D, same engine: this is in-distribution evidence.

## 2. Statistical critique

**Reproduction.** Re-running `decide()` on the stored vectors with its fixed RNG (seed 20261206, 2,000 resamples) reproduces every stored figure exactly (`REPRODUCED == STORED: True`). No model was loaded and nothing was rescored.

**Method (read from `eval/s2_select.py`).** Pooled gain = paired per-decliner difference (V2 detected minus S0 detected), mean over the 1,620 decliners (customer-weighted pooling over banks); the interval is a percentile bootstrap that resamples **customers independently**. Rule 2 uses the stress-set **point estimate** (as Phase 7 and V1); per-bank intervals are reported but do not gate.
The bootstrap ignores the cluster structure (bank by seed). Descriptive checks follow; the frozen method and criteria are unchanged.

**Per bank (central):**

| Bank | Decliners n | S0 detected | V2 detected | Rate S0 to V2 | Gain, points | Share of decliners | Contribution (customers, share of +120) | Stress n | S0 warned | V2 warned | Added | Increase, points | Exact 95% (Clopper-Pearson) | Allowance (customers) | Slack |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 270 | 78 | 110 | 28.9% to 40.7% | +11.85 | 16.7% | +32 (26.7%) | 4,050 | 1,648 | 1,649 | 1 | +0.02 | [0.00, 0.14] | 20 | 19 |
| B | 360 | 82 | 93 | 22.8% to 25.8% | +3.06 | 22.2% | +11 (9.2%) | 3,960 | 770 | 779 | 9 | +0.23 | [0.10, 0.43] | 19 | 10 |
| C | 450 | 187 | 222 | 41.6% to 49.3% | +7.78 | 27.8% | +35 (29.2%) | 3,870 | 2,204 | 2,217 | 13 | +0.34 | [0.18, 0.57] | 19 | 6 |
| D | 540 | 183 | 225 | 33.9% to 41.7% | +7.78 | 33.3% | +42 (35.0%) | 3,780 | 1,464 | 1,470 | 6 | +0.16 | [0.06, 0.35] | 18 | 12 |
| Pooled | 1,620 | 530 | 650 | 32.7% to 40.1% | +7.41 | | +120 | 15,660 | 6,086 | 6,115 | 29 | +0.19 | | | |

Stress set = healthy plus recovery customers warned at any time; the eligible population per bank is the roles listed in the audit output (decliners 270/360/450/540; healthy 4,005/3,915/3,825/3,735; recovery 45 each). Every V2 warning set is a superset of S0's, so the increase equals the number of added customers.
The frozen bootstrap intervals (report 13) were reproduced; they differ slightly from the exact intervals above because they are different methods.

**Bank C.** Its point estimate (+0.336 points, 13 added of 3,870) meets the frozen point-estimate rule; the allowance is 19 customers, so **6 customers of slack**. Both the frozen bootstrap upper bound (0.517) and the exact binomial upper bound (0.574) exceed 0.5, and if C's true increase were exactly 0.5 points,
13 or fewer additions would occur with probability about 8.6%. So the data **do not demonstrate with 95% confidence that C is under the allowance**; they show that the realized point estimate is under it, which is what the frozen rule asks. The three C seed cells are 0.31, 0.31 and 0.39 points (the seed-to-seed spread is small, but there are only three cells).
This is a thin pass, not a comfortable one, and it must be reported that way. The criterion is not changed.

**Bank B.** B holds 22.2% of decliners but supplies 9.2% of the pooled gain (+11 of +120); its gain is +3.06 points [1.39, 5.00], close to the 3-point pooled threshold but a bank-level figure that is not gated. The pooled result is driven mostly by D (35%), C (29%) and A (27%).
Pooling is customer-weighted, so larger banks weigh more; the macro-average of the four bank gains is +7.62 points against the pooled +7.41, so the choice of weighting does not change the conclusion. Leaving out one seed at a time gives a pooled gain of +7.78, +7.87 and +6.57 points: always above 3.

**Dependence.** Customers in one dataset share the calendar and generator state; the customer bootstrap treats them as independent. A **cell-level bootstrap** over the 12 bank by seed cells (descriptive, not the frozen method) gives a pooled gain interval of [5.75, 9.14] points, wider than the frozen [6.17, 8.77] but still far above 3. For rule 2 the 12 cells' stress increases have mean 0.187, SD 0.137, maximum 0.388 points,
against the development transfer figures (mean +0.10, SD 0.135, worst +0.455): the validation mean is higher than the development mean by about 0.09 points with a similar spread, and no cell reached the allowance. With three cells per bank, per-bank cluster intervals are too coarse to be informative.

## 3. Resource-guard audit

- The two stopped attempts (13:39:54 and 13:40:16 +03, 5.7 seconds each, stopped by the supervisor on commit headroom 1,448 MB below 2,048 and 813 MB below 1,000) printed no per-bank line, wrote no result, vector or baseline file, and wrote no cache: every `features` and `p7_features` file for val7 to val9 (72 files, about 0.6 GB) has an mtime from 13:40:38 onward, after the third attempt started (13:40:31), so none was reused from an aborted run.
- Attempt 3 (502 s) used the same command and code; only the supervisor flag `--min-commit-free-mb` differed (2048, 1000, then 300). The supervisor (`eval/guarded_run.py`) starts the child with a plain `subprocess.Popen(cmd)`, passes no environment change and can only terminate it. `check_frozen(strict)` ran inside the counted run and passed. The counted run is therefore the frozen procedure.
- The earlier S0 scoring cache (36 datasets) was written by the scoring step, before validate; it is the engine's own cache keyed by dataset and code hash.
- **Unexplained:** free disk fell from about 23 GB to 11 GB during the 502-second run and recovered to 21 GB afterwards. The pipeline's own outputs in that window total under 1 GB (result files 12 MB, caches about 0.6 GB), so the drop is not attributable to them (probably pagefile growth, since the commit limit rose from about 38.1 to about 40 GB). Not observed directly; recorded as open, as in the resource report.

## 4. Test modification audit

- `tests/test_s2_harness.py` (`57185fe`): a purely additive change inside `test_every_seed_in_a_local_manifest_is_in_the_used_list`; it permits seeds 82007 to 82009 in local manifests only when both `frozen_candidates_v2.json` and `V2_VALIDATION_APPROVED.txt` exist. Nothing was removed: the unauthorized-seed test, the used-seed rejection, the validation-after-freeze condition and the sealed-test condition (`sealed_test_allowed()`, which still reads only V1's result and so still forbids test seeds) are unchanged. The test count is unchanged (22 in this file; 744 overall before and after the edit).
  A weakness to note: the marker is a plain file anyone can create, so this guard checks provenance of the data, not authorization.
- `tests/test_s2_v2.py` (`9f6fc0c`, before the run): `"NOT validated"` changed to `"NOT VALIDATED"` to match the frozen file's actual status string; the assertion is as strict as before.
- The 744-test result (0 failures, 0 errors, 4 skipped) is meaningful. The four skips are legacy or data-dependent tests unrelated to Stage 2 guards: `test_early_eval` legacy block, `test_p7_harness` engine path, `test_p8_agent` val figures, `test_phase5_report` saved results.
- Note on the suite runs: three attempts were stopped by my own supervisor (RAM and commit floors) before the passing run; they are logged in `audit_pre_seal/suite_final*.log`.

## 5. Baselines and limitations

Pooled over banks, central, all computed on the same copies and the same stress set after the decision:

| System | Decliners detected (of 1,620) | Stress set warned (of 15,660) | Share |
|---|---|---|---|
| Today's engine (S0) | 530 | 6,086 | 38.9% |
| E2-V2 | 650 | 6,115 | 39.1% |
| Gregorian-only calendar | 455 | 12,038 | 76.9% |
| Detector only, lag-12 months (monthly equivalent of the lag-52 baseline) | 979 | 13,710 | 87.5% |
| Detector only, level-6 | 1,093 | 14,904 | 95.2% |
| Detector only, level-6 by sector | 1,101 | 14,921 | 95.3% |
| RM rule: money in -20% | 1,340 | 15,359 | 98.1% |
| RM rules combined (any of four) | 1,418 | 15,510 | 99.0% |

The simple detectors and RM rules detect more decliners only by warning 77 to 99% of the stress set; they are shown at their own operating points, **not** matched to a false-positive budget, so the table cannot say that V2 beats or loses to them at equal cost, only that they are not usable operating points. S0 and V2 are the only systems near a 39% stress-set warning rate.
E2 (detection after onset) is distinct from E1 (early warning, null expected, not tested here) and R (ranking, a separate verdict). This experiment makes no early-prediction claim, no real-bank accuracy claim and no production-readiness claim; all data are synthetic.

## 6. Discrepancies between the report and the artifacts

- No numeric discrepancy: every figure in report 13 (decision, per-bank counts, ablation gains, regime check "at most 13 customers", baseline totals) matches the stored artifacts.
- **Wording:** report 13 says "36 new datasets"; the decision rests on 12 central bank by seed populations, and the three regimes are copies of the same customers (section 1). Report 13 should say so.
- **Labelling:** `frozen_candidates_v2.json` (`frozen_on: 2026-12-07`) and several V2 documents are dated 7 Dec, but their commits and file times are 6 Dec 19:20 to 20:40. The ordering evidence is unaffected; the dates are labels written from a different day assumption. The frozen file is hashed and was not edited. Its status string still reads "FROZEN, NOT VALIDATED" (by design).
- **Bank B rule 3 is vacuous:** bank B's 21-column feature set has no whole-payer or renewal columns, so its full and ablated models give identical results (+3.06 points). Rule 3 is therefore carried by A, C and D only (their ablated gains are +8.52, +4.89 and +4.44). Report 13 shows the value but does not say that it is mechanical.

## 7. Qualifications (weaknesses that stay)

1. Effective sample for the decision: 12 customer populations; three calendar windows, identical to V1's.
2. V2's design used V1's validation outcome (documented, allowed, not blind).
3. Bank C passes by 6 customers; its 95% upper bounds (0.52 and 0.57) exceed the allowance. Bank B's gain is small.
4. The customer-level bootstrap ignores dataset-level dependence (a cell-level check agrees, but with only 12 cells).
5. Same generator and banks: in-distribution; unseen-schema behaviour (bank E) is untested.
6. Rule 2 is a point-estimate rule on a quantity measured in about 4,000 customers per bank; at the allowance one customer is about 0.026 points.
7. One validation draw; the sealed test is a further draw from the same generator.

## 8. Is the sealed test justified, and what must happen first

**Justified:** yes, as the pre-registered single-shot confirmation, because validation V2 is a recorded pass of the frozen candidate, V1's failure was diagnosed and addressed by a development-only margin, and the result reproduces.
It is **not** justified as proof of real-world performance.

**Prerequisites before any authorization (none done):**
1. **Your explicit authorization**, after reviewing this audit, in a new protocol amendment (A4) that fixes, before generation: the candidate (`E2-V2:V2-G`, unchanged), seeds 83005 to 83008, the dataset list (5 banks including E by 3 regimes by 4 seeds = 60), and the **acceptance rules for the sealed test**, including how bank E (unseen schema) is treated (gating or reported only) and whether the original three rules apply per bank on A to D.
2. **A V2-aware sealed-test gate in code and tests.** Today `eval/s2_seeds.generate("test")` checks only that V1's frozen file exists, and `sealed_test_allowed()` in the tests reads only V1's result (V1 failed), so nothing in code currently ties the sealed test to V2's pass or to your approval marker. Add a runner that requires the V2 frozen file, the V2 pass record and a separate sealed-test approval marker, plus tests for it. This is new code, to be committed before generation.
3. **Disclosure of the qualifications in section 7 in the amendment**, including the thin bank C margin, so the sealed-test criteria are not softened or hardened afterwards. Optionally, pre-declare (as supplementary, non-gating) the cell-level bootstrap and the exact intervals used here.
4. **Resources:** about 7 to 9 GB free disk for the datasets plus the generation peak that exhausted the disk for V1 (free at least 15 GB), commit headroom (the pagefile has shrunk to about 22 GB; use the guarded one-worker run with floors recorded in the amendment), and a time budget: generation about 1.5 hours, scoring about 11 hours for 60 datasets with one worker.
5. **Single shot:** the sealed test is read once, with no tuning after it, whatever the outcome; a failure is reported as a failure. It is not one of the three validation versions; V2 used version 2, so version 3 remains for a different candidate.
6. Optional but recommended: correct the wording and add the bank B note to report 13 (a docs-only change; this audit did not edit report 13).

Nothing in section 8 has been started. The sealed test, any new validation, any push and any integration wait for your review and authorization.
