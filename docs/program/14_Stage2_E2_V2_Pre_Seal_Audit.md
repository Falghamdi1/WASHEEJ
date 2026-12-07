# Program Stage 2: E2-V2 pre-seal audit (evidence-tagged)

**SYNTHETIC DATA ONLY.** 7 Dec 2026. Independent, read-only audit of validation V2 of `E2-V2:V2-G`. **This report supersedes** `14_Stage2_E2_V2_PreSeal_Audit.md` (first version, same verdict), which is left unedited because
Amendment A4 and the roadmap cite it. Two corrections to that first version: (1) it wrote as if the sealed-test rules and bank E treatment were still open; protocol sections 6 and 8 and Phase 7 already fix them (A4 records this);
(2) its test audit predates commit `22e3e2e`, which is covered here (F11).
Nothing was regenerated, rerun or rescored; no model was loaded; no new prediction was made; no existing model, evaluation, test or configuration file was edited; nothing was pushed. This file is **not committed** (see the end).
**E2 is detection after decline onset. It is not early prediction (E1) and not ranking (R).**

Tags: **VERIFIED** = checked directly in source, logs or artifacts by the method stated; **DOC-ONLY** = found only in documentation or in chat, not independently checkable here; **UNVERIFIED** = evidence unavailable, no pass is inferred.

## 0. Repository state

| Item | Value | Method | Tag |
|---|---|---|---|
| HEAD | `22e3e2eaf54e6c597a36be2b20b9a1231d4e2bf9`, branch `post-hackathon`, worktree `C:/Users/falgh/Washeej/WASHEEJ_PROGRAM` | `git rev-parse`, `git worktree list` | VERIFIED |
| Working tree | clean (0 lines from `git status --short`) before this report was written | `git status --short` | VERIFIED |
| Audited commit | `57185fe83acdcc4443735f2fe685cdb34cf84c28`, 7 Dec 13:51:19 +0300 (validation V2 result) | `git log` | VERIFIED |
| Later commits (5) | `4193a3e` first audit; `0d85ae3` report 13 wording; `820f898` A4 draft; `48becf1` A4 approved; `22e3e2e` sealed runner | `git log 57185fe..HEAD` | VERIFIED |
| Files changed since `57185fe` | roadmap, protocol, report 13, first audit report, `eval/s2_v2_preseal_audit.py`, `eval/s2_v2_sealed.py`, `tests/test_s2_harness.py`, `tests/test_s2_v2_sealed.py`. **None on the validation path** (no model, spec, `s2_v2_*` validation file, `simgen/` or `washeej/`) | `git diff --name-only 57185fe HEAD` | VERIFIED |
| History integrity | reflog is linear commits only (no reset, amend, rebase) from 6 Dec 14:46 to HEAD; between the approval commit `70ec7ac` (05:33) and the result commit `57185fe` (13:51) the only commit is `c6f809d` (06:10, roadmap) | `git reflog` | VERIFIED |
| Push state | no remote-tracking ref for `post-hackathon` locally (`git branch -r` count 0); remote state not queried | `git branch -r` | VERIFIED locally; remote **UNVERIFIED** (would need `git ls-remote`) |
| Sealed artifacts | no `p6v4_*_test[5-8]` directories, no `SEALED_TEST_APPROVED.txt`, `stage2/sealed_v2/` holds only `dry_run/` | direct `ls`/glob | VERIFIED |

**Artifacts available** (`data/processed/analysis_results/stage2/` unless stated; gitignored, local only): `validation_v2/validation_v2.json` (76,368 B, sha256 `95f15c1d...`), `validation_v2_vectors.pkl` (11,584,709 B, `89f06b1a...`), `validation_v2_baselines.json` (46,509 B, `65102857...`);
`deliverables/program_stage2/frozen_candidates_v2.json` (git blob sha256 `df47804bbcf2f269...`, working copy with CRLF `dc96d647...`) and 8 model files; 36 datasets `p6v4_*_val7-9` and 36 first-release copies; 36 S0 caches (code hash `c16d776a4916d3e2`); junit files for 744-test runs at 05:51 and 14:00 and the 755-test run at 15:10 (scratchpad, not in the repo);
the chain log, resource log copy, result copy and audit outputs in `audit_pre_seal/` (13 files with a SHA-256 manifest). **Not available:** per-customer V2 prediction scores (only per-customer decisions are stored); the original console output of the two aborted attempts.

## 1. Findings

### F1. The candidate was frozen before any validation V2 data existed: VERIFIED, high confidence
- **Evidence:** frozen file committed `1b9edd4` 6 Dec 20:36 and never changed (`git log` on it shows one commit). Last V2 development output `selected_evaluation.json` 20:32; frozen file mtime 20:36:15; V1 post-mortem file mtime 20:37:16 (after the freeze, as protocol 05 required). Amendment A3 and marker `70ec7ac` 7 Dec 05:33; generation began about 06:08; first S0 cache 07:15; result written 13:48:49. All 36 `val7-9` datasets exist only after 05:33 (earliest artifacts 06:08).
- **Method:** `git log`, `stat` mtimes, reflog, directory listings. **Missing:** none for ordering; commit and file times are the machine's clock.

### F2. Models and thresholds are exactly what was frozen: VERIFIED, high
- **Evidence:** the 8 model files are byte-for-byte those of V1 (spec `model_sha256` equal in V1 and V2 specs; current LF-normalised hashes equal the spec; files committed once, `292ea8f`). V2 thresholds exceed V1's in all 8 cases (A 0.320 to 0.497 and 0.285 to 0.492; B 0.273 to 0.431 twice; C 0.354 to 0.553 and 0.288 to 0.591; D 0.424 to 0.608 and 0.465 to 0.691). Feature columns equal V1's.
- **Bank B:** `e2_k1g_bank_b_full.txt` and `e2_k1g_bank_b_noWR.txt` have the **same SHA-256** (`ab6cedf7...`), so they are one model; B's two variants cannot differ (confirms report 13's "identical").
- **Method:** spec comparison and `sha256sum`. **Missing:** none.

### F3. Acceptance criteria are unchanged and match the code: VERIFIED, high
- **Evidence:** `pass_fail.rule_1/2/3` texts are equal in the V1 and V2 specs. Code `eval/s2_v2_validate.py` lines 113-116: `FP_ALLOWANCE = 0.005` (line 36), `within_allowance = d.mean() <= FP_ALLOWANCE + 1e-9` (point estimate, per bank); `rule_1 = gain >= 0.03 and ci95[0] > 0`; `rule_3 = gain > 0 and ablation gain >= 0.5 * gain`. The `1e-9` is a floating-point tolerance with no practical effect (one customer is 0.026 points).
- **Method:** reading both files. **Missing:** none.

### F4. The counted run used the frozen procedure; unhashed files on the path did not change: VERIFIED for committed state, UNVERIFIED for uncommitted edits
- **Evidence:** the CLI calls `validate("val")` with `strict=True` (line 180, signature line 124); `check_frozen(spec, strict)` runs at line 129, before any write, and the result is written at line 148 only afterwards, so the existence of `validation_v2.json` implies the strict check passed at run time (engine hash, 26 hashed code files, 8 model files). It passes again now.
- **Import closure:** importing the validation module loads 34 project modules. 13 are `washeej/**` files, covered by the engine hash (`code_hash` hashes every `washeej/*.py` plus `benchmark.py` and `team_eval.py`). Four are in neither set: `eval/__init__.py`, `eval/loop_eval.py`, `eval/p6_signals.py`, `simgen/__init__.py`; for each, no commit touches it between `1b9edd4` and `57185fe`, the blob is identical at both commits, and the working copy equals HEAD.
- **Missing:** whether any non-hashed file carried an **uncommitted** edit during 05:33 to 13:51. Nothing can prove this retroactively. **UNVERIFIED** for that narrow gap (mitigated: the hashed set and the engine hash were checked at run time).

### F5. No validation data informed V2's design (firewall): VERIFIED for code, DOC-ONLY for what was looked at
- **Evidence:** grep of `s2_v2_dev.py`, `s2_v2_diag.py`, `s2_v2_extra.py`, `s2_v2_freeze.py`, `s2_v2_data.py`, `s2_v2_run.py` finds no read of V1 or V2 validation outputs (their docstrings say so); `s2_v2_report.py` and `s2_v1_postmortem.py` are post-freeze and not on the selection path.
- **Limit:** V2 was designed knowing V1's validation outcome (the four per-bank figures, allowed by protocol 05 section 1). A reader of the V1 report could not have avoided that; the sealed test is the remedy. What the agent actually looked at in chat cannot be audited from files: **DOC-ONLY**.

### F6. Seeds 82007 to 82009 are new draws from the same generator, not a different process: VERIFIED (limited), medium confidence
- **Evidence:** all 36 `v3_config.json` carry seed 82000 + dataset number, split `val`, the right bank and regime, 12 datasets per seed; no other dataset directory uses these seeds (24 per seed = 12 datasets plus 12 copies); no `delivery` folders. The generator seeds each stream with `default_rng([seed, customer_index, stream])` (`simgen/generator_v4.py` lines 124-125), so different seeds give independent streams. Position-matched customer log-inflow-change correlations: val7 vs val8 -0.011; val7 vs dev1 -0.019; val7 vs V1 val4 +0.038; same seed bank a vs b +0.029 (all n = 500, none detectable). Customer IDs differ by seed (`CA-18001`, `CA-15001`, `CA-02001`).
- **Limits (not fixable without new data):** (i) the 36 datasets are **12 customer populations**: the three regime copies of a bank and seed have identical inflow series (correlation 1.000, n = 400); (ii) the stream key omits the bank, so the design permits shared draws across banks within a seed (none detected, but not proven absent); (iii) calendar starts 2025-06, 04, 05 repeat V1's validation windows exactly (`seed % 3`); (iv) same generator and banks, so in-distribution.
- **Method:** manifest scan, source reading, empirical correlations. **Missing:** a formal independence test across banks. **UNVERIFIED** for cross-bank independence.

### F7. Reported metrics reproduce from saved artifacts: VERIFIED for S0 and for the decision; V2 predictions UNVERIFIED by independent recomputation
- **S0, from cached engine flags and hidden labels (not from the pickle):** role counts straight from `hidden/v3_truth_hidden.parquet` (decliners 270/360/450/540; stress 4,050/3,960/3,870/3,780); S0 stress-set warned straight from the flag table and labels (1,648 / 770 / 2,204 / 1,464); S0 det60 through the existing evaluation on the cached flags (78 / 82 / 187 / 183). All equal the pickle and the stored result in every bank (`ALL S0 REPRODUCTIONS MATCH: True`; script and output in `audit_pre_seal/audit_s0_independent*`).
- **Decision:** `decide()` re-run on the stored vectors with its fixed RNG reproduces every stored figure (`REPRODUCED == STORED: True`, first audit script `eval/s2_v2_preseal_audit.py`, output in the evidence folder).
- **V2 side:** from the stored vectors only: V2 flags are a superset of S0's in every bank (per customer); V2 gains 32/11/35/42 decliners and loses 0. This is internal consistency. **An independent recomputation of V2's predictions would require loading the models and scoring, which is a new prediction and was not done: UNVERIFIED.** The 36 S0 caches carry code hash `c16d776a4916d3e2` and mtimes 7 Dec 07:15 to 13:39 (the scoring window); linking each cache to its dataset beyond the name would need rescoring: UNVERIFIED.

### F8. Per-bank figures (central), recomputed
| Bank | Decliners n | S0 detected | V2 detected | Rate S0 to V2 | Gain, points [frozen 95%] | Contribution (share of +120) | Stress n | S0 warned | V2 warned | Added | Increase, points [frozen 95%] | Exact 95% (CP) | Allowance / slack |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 270 | 78 | 110 | 28.9 to 40.7% | +11.85 [8.15, 15.93] | +32 (26.7%) | 4,050 | 1,648 | 1,649 | 1 | +0.02 [0.00, 0.07] | [0.00, 0.14] | 20 / 19 |
| B | 360 | 82 | 93 | 22.8 to 25.8% | +3.06 [1.39, 5.00] | +11 (9.2%) | 3,960 | 770 | 779 | 9 | +0.23 [0.08, 0.38] | [0.10, 0.43] | 19 / 10 |
| C | 450 | 187 | 222 | 41.6 to 49.3% | +7.78 [5.33, 10.22] | +35 (29.2%) | 3,870 | 2,204 | 2,217 | 13 | +0.34 [0.18, 0.52] | [0.18, 0.57] | 19 / 6 |
| D | 540 | 183 | 225 | 33.9 to 41.7% | +7.78 [5.56, 10.19] | +42 (35.0%) | 3,780 | 1,464 | 1,470 | 6 | +0.16 [0.05, 0.29] | [0.06, 0.35] | 18 / 12 |
| Pooled | 1,620 | 530 | 650 | 32.7 to 40.1% | +7.41 [6.17, 8.77] | +120 | 15,660 | 6,086 | 6,115 | 29 | +0.19 | | |

Without whole-payer indicators and renewals: pooled +4.94 [3.89, 6.05] points = 67% of the gain; by bank A +8.52, B +3.06, C +4.89, D +4.44. **Method:** counts from the stored vectors (VERIFIED against the artifacts, F7); exact intervals computed here (Clopper-Pearson); the frozen intervals are the stored paired percentile bootstrap (2,000 resamples over customers, seed 20261206). **Confidence:** high for counts.

- **Bank C (+0.34 against 0.5):** the frozen rule is a point-estimate rule and is met (13 added of 3,870; slack 6 customers; one customer = 0.026 points). The frozen upper bound (0.517) and the exact upper bound (0.574) exceed 0.5, and if C's true rate were exactly 0.5 the observed count or fewer would occur about 8.6% of the time. The data therefore show that the realized point estimate is under the allowance but **do not show with 95% confidence that C is under it**. The criterion is not changed. Its three seed cells are 0.31, 0.31 and 0.39 points.
- **Bank B (+3.06 [1.39, 5.00]):** B holds 22.2% of decliners and supplies 9.2% of the pooled gain. The pooled result is driven by D (35%), C (29%) and A (27%). Pooling is by decliner count; the macro-average of bank gains is +7.62, so weighting does not change the conclusion; leaving one seed out gives +7.78, +7.87 and +6.57 (always above 3). **B's rule-3 contribution is vacuous:** B's feature set has no whole-payer or renewal columns and its two model files are the same file (F2), so rule 3 rests on A, C and D.

### F9. Statistical method and dependence: VERIFIED as described, weakness recorded
- The paired bootstrap resamples **customers independently** (`eval/s2_select.py` `boot_ci`, `gain`); it ignores dataset-level dependence (calendar, generator state, bank by seed cells). A cell-level bootstrap over the 12 central cells (descriptive, not the frozen method) gives a pooled gain of [5.75, 9.14] points, still far above 3. Rule 2 is evaluated on a point estimate per bank. Twelve bank by seed stress increases have mean 0.187, SD 0.137, maximum 0.388, against the development transfer figures (mean 0.10, SD 0.135, worst 0.455).
- The method and criteria were **not** changed. **Confidence:** medium (only 12 cells; per-bank cluster intervals are too coarse).

### F10. The two aborted attempts and the lower floors: VERIFIED (logs, mtimes), console output UNVERIFIED
- **Evidence (resource log):** attempt 1 started 13:39:54, stopped by the supervisor after 5.7 s ("commit free 1448 MB < 2048"); attempt 2 at 13:40:16, 5.7 s ("813 MB < 1000"); attempt 3 at 13:40:30 completed in 502 s with the floor at 300 MB. All 72 feature-cache files for val7-9 (`features/`, `p7_features/`) have mtimes from 13:40:38 onward, after attempt 3 began; so nothing written by an aborted attempt was reused. The `validation_v2` folder holds only the three files written at 13:48 and 13:50.
- **Same procedure:** the supervisor starts the child with `subprocess.Popen(cmd)`, passes no environment and can only terminate it (`eval/guarded_run.py` line 72); only `--min-commit-free-mb` differed (2048, 1000, 300); the command and code were the same, and the strict check ran inside the run (F4).
- **Unverified:** what the aborted attempts printed (the evidence is the chain log, which shows only the STOPPING line for attempt 1, and the session transcript for attempt 2); the cause of free disk falling from about 23 GB to 11 GB during the counted run (the pipeline's own outputs were under 1 GB; probably pagefile growth, not observed).

### F11. Tests: VERIFIED; the 744 and 755 results are meaningful
- **Counts (junit XML):** 744 tests, 0 failures, 0 errors, 4 skipped at 7 Dec 05:51 (before the run) and 14:00 (after the result commit); 755 tests, 0 failures, 0 errors, 4 skipped at 15:10 (HEAD, includes 11 new gate tests). Earlier attempts stopped by my RAM and commit floors (not test failures) are logged in the evidence folder.
- **The four skips** are legacy or data-dependent and unrelated to Stage 2 guards: `test_early_eval` legacy block, `test_p7_harness` engine path, `test_p8_agent` val figures, `test_phase5_report` saved results.
- **Diffs inspected:** (a) `57185fe`, `tests/test_s2_harness.py`: additive; V2 seeds allowed in manifests only when both the V2 frozen file and the approval marker exist; nothing removed. (b) `9f6fc0c`, `tests/test_s2_v2.py`: string case to match the frozen file's status; as strict as before. (c) `22e3e2e`, `sealed_test_allowed()`: adds a branch returning true when `validation_v2.json` records `passes` and `SEALED_TEST_APPROVED.txt` exists; additive, the V1 branch is unchanged; the manifest test still forbids test seeds without it.
- **Weakness:** the markers are plain files that anyone could create; these guards check provenance, not authorization. The marker for validation V2 gained one appended note line after the run (`57185fe`, explaining the raw and LF-normalised hashes); no other change.
- **Missing:** the 744-test run at 14:00 started after commit `57185fe`; that the tree equalled the commit at that moment is VERIFIED only by the clean status afterwards and the change list (docs and tests), not by a snapshot.

### F12. Baselines are reported fairly but are not budget-matched: VERIFIED
- Pooled, central, same copies and stress set, computed after the decision: S0 530 detected and 6,086 of 15,660 stress customers warned (38.9%); V2 650 and 6,115 (39.1%); Gregorian-only 455 and 12,038 (76.9%); lag-12 (the monthly equivalent of the lag-52 baseline) 979 and 13,710 (87.5%); level-6 1,093 and 14,904 (95.2%); level-6 by sector 1,101 and 14,921 (95.3%); RM money in -20% 1,340 and 15,359 (98.1%); RM rules combined 1,418 and 15,510 (99.0%). The simple detectors detect more only by warning 77 to 99% of the stress set. They are not matched to a false-positive budget, so the data cannot say V2 beats or loses to them at equal cost.

### F13. Scope of the claim: VERIFIED in the documents
- E2 only; E1 (early warning) and R (ranking) keep separate conclusions; no early-prediction claim; no real-bank accuracy, ROI or production-readiness claim; all data synthetic; nothing integrated or pushed.

### F14. Sealed test not started; gate exists: VERIFIED
- Section 0 shows no sealed data or marker. `eval/s2_v2_sealed.py` refuses to generate, read or score without (1) the V2 frozen file passing the strict check, (2) a recorded V2 pass whose `spec_sha256` matches, (3) a marker quoting the runner's and the frozen file's SHA-256; it refuses to score twice and checks a dataset fingerprint. 11 tests cover the gate; the development dry run reproduced the validation V2 dry-run counts exactly; a structure-only check on one consumed Phase 7 bank E dataset passed. **Note:** the V1 seed guard does not refuse the sealed seeds (they are its fresh test seeds); the protection is the new gate (A4 implementation note).

## 2. Discrepancies between documents and artifacts
1. Report 13 (before `0d85ae3`) said "36 new datasets" without saying they are 12 populations, and did not say B's rule 3 is mechanical. Corrected in `0d85ae3`; no number was wrong.
2. `frozen_on: 2026-12-07` in the frozen file and the "7 Dec" dating of the V2 protocol and freeze documents, whereas their commits and file times are 6 Dec 19:20 to 20:40. A labelling inconsistency; ordering evidence is unaffected. The hashed frozen file was not edited.
3. The frozen file's status string still reads "FROZEN, NOT VALIDATED" (by design: the file is frozen).
4. First audit and A4 text: see the two corrections at the top.
5. No numeric discrepancy found between reports 13 and 14 and the stored artifacts.

## 3. Reproducibility problems and weaknesses
- No saved per-customer V2 prediction scores: V2 predictions cannot be re-derived without new predictions (F7).
- Artifacts live in a gitignored results folder and `/tmp` logs; copies and hashes are in `audit_pre_seal/`, but nothing is archived off the machine.
- Effective sample for the decision: 12 customer populations; three repeated calendar windows; V2's design informed by V1's outcome; bank C margin of 6 customers; customer-level bootstrap ignores dependence (F6, F8, F9).
- The machine is commit-tight (pagefile about 22 GB), which has stopped long runs; floors had to be lowered to complete (F10).

## 4. Recommendation: **PASS WITH QUALIFICATIONS**
The frozen candidate met the three frozen rules on data that were generated after the freeze; the freeze, the models, the criteria, the evaluation path and the saved S0 side are verified; the decision reproduces. The qualifications are real but do not undermine a pre-registered sealed test as a single-shot confirmation.
A sealed test is **justified** under Amendment A4, but only as in-distribution synthetic confirmation, never as evidence of real-world performance or early prediction.

## 5. Exact unresolved issues
1. **UNVERIFIED:** an independent recomputation of V2's predictions (needs new predictions; none stored).
2. **UNVERIFIED:** uncommitted edits to non-hashed files during 5:33 to 13:51 (cannot be excluded retroactively; hashed files and engine hash verified at run time).
3. **UNVERIFIED:** the console output of the two aborted attempts; the cause of the 23 to 11 GB disk drop; remote push state (not queried); cache-to-dataset linkage beyond names; independence across banks within a seed.
4. **DOC-ONLY:** the user's approvals (A1 to A4, validation V2) exist as quotes in documents and markers written by the agent; the originals are in the chat.
5. Qualifications: 12 populations; repeated calendars; V2 not blind to V1; bank C slack of 6 customers (upper bounds 0.52 and 0.57); bank B small gain and vacuous rule-3 contribution; dependence-blind bootstrap.
6. For the sealed test (A4): your **explicit generation go-ahead** and the approval marker (quoting it and the runner's SHA-256); at least 15 GB free disk (it fell to 7 GB during a suite run and is about 20 GB now); guarded one-worker run with the recorded floors; about 1.5 hours to generate and about 11 hours to score; blind until `decide`.

## 6. Status of this file
This report is **not committed** (written and left in the working tree, as asked not to modify the repository further). The evidence folder `data/processed/analysis_results/stage2/audit_pre_seal/` (gitignored) holds the logs, the S0 reproduction script and its output, and a SHA-256 manifest. I can commit this report locally on your word. The sealed seeds 83005 to 83008 are not generated, the sealed test is not run, and I am waiting for your authorization.
