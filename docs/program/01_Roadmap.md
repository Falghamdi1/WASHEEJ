# WASHEEJ post-hackathon program: roadmap and decisions needed

4 Dec 2026. Follows the baseline audit (`00_Baseline_Audit.md`). All data are SYNTHETIC until authorised bank data exists.

**5 Dec 2026: the user approved P1-P12 as recommended.** P6 (Docker) still needs a separate yes for the download itself.
Stage 2 scoring starts only after its written protocol is approved.

## 1. Decisions (approved 5 Dec 2026 as recommended)

Several parts of the new brief meet decisions already on record. Each needs your call.

| # | Question | Why it matters | Recommendation |
|---|---|---|---|
| P1 | Correct the presentation's "LightGBM · Logistic Regression" claim before it reaches STC Bank? | Neither is in the product (audit §0) | Yes: say "statistical baselines and rules; LightGBM and logistic regression planned for evaluation" |
| P2 | Show a risk percentage on the RM screen? | Decisions D-2/D-3: no probability on screen unless calibrated on real outcomes; only synthetic data exist | Keep D-2/D-3. Show a level (normal to high priority), evidence strength and data sufficiency; compute calibration internally only |
| P3 | External model APIs as an option? | The 17 Nov decision and `CLAUDE.md`: local model only, no cloud APIs | Keep local-only. A bank-hosted model is a pilot question for STC Bank |
| P4 | What should LightGBM and logistic regression be asked to do? | Both kinds of model already failed early warning under a pre-registered protocol; the synthetic data carry no pre-onset signal (AUC about 0.5) | Target **detection after onset** and **ranking of open cases**, keep early warning as a reported secondary result, and promise no uplift. Needs a new protocol and fresh seeds |
| P5 | Merge the agent fixes from `p8-agent` (F1-F6 behind an off switch, R1) and `fix-local-report-gate` into this branch? | F1 is a live error on card-sales alerts; R1 changes the scope wording | Merge into `post-hackathon` (not `main`); then decide separately whether to turn F1 on |
| P6 | Install Docker Desktop on this machine? | The Docker files were never built; testing them needs a download | Yes, or test on another machine with Docker |
| P7 | Back up the once-only result files in `WASHEEJ_HANDOVER` (untracked)? | They are the only copies of the validation and sealed-test scores | Copy them to a dated folder outside the repository; do not push them |
| P8 | Add a read-only reviewer role? | Asked for in the brief; five roles exist today | Yes, small change in Stage 3 |
| P9 | Program branch and folder | `WASHEEJ_PLATFORM` is the folder the demo runs from; it is now on `post-hackathon`, so the first program commit there changes the live demo | Program work in a separate worktree (`git worktree add ../WASHEEJ_PROGRAM post-hackathon`), this folder back on `demo-ui`; merge to `main` only with approval |
| P10 | Where analytical data live | The brief puts transactions, summaries and baselines in PostgreSQL; `CLAUDE.md` says Parquet + DuckDB and the engine reads Parquet | Keep analytics (activity, baselines, features) in Parquet/DuckDB; put workflow, investigations, assessments, recommendations, model versions and prediction logs in PostgreSQL. Revisit when bank data arrive |
| P11 | Deep learning (temporal and sequence models in the brief's Phase 6) | `CLAUDE.md`: "No deep learning" | Keep it out unless you change the rule |
| P12 | The test-run line in the demo decision log (audit §5, fault 6) | The demo shows ALM-00033 as approved because of test runs | Remove the test lines after a backup, then fix the test so it cannot write there |

## 2. Stages

Complexity: S (days), M (one to two weeks), L (several weeks). Value is for the STC Bank evaluation.

### Stage 2: Predictive engine (LightGBM and logistic regression)
- **Now:** no learned model in the product; experiments failed early warning; LightGBM never evaluated by WASHEEJ.
- **Weaknesses:** no single feature table with an as-of date; each experiment built its own; the deck overstates.
- **Proposed:**
  1. One leakage-safe feature table, customer x month, built only from data available on the prediction date, with a
     short list of features that each have a banking meaning (money in and out against own history and sector, payroll
     count and amount, card sales, transfers to own accounts elsewhere, balances, product use, persistence, volatility,
     Hijri and salary-cycle position, data coverage).
  2. Separate targets: **current deterioration** (after onset, now) and **deterioration within 30 / 60 / 90 days**.
  3. Logistic regression (scaled, regularised, class weights, coefficients reported as associations) and LightGBM
     (small, monotone where sensible, early stopping on a time split).
  4. Same splits for every method: the existing detector, lag-12, Gregorian-only, simple RM rules, both models, and a
     combination only if it beats both on development.
  5. A written protocol before any scoring; fresh generator-v4 seeds for validation and a sealed test; customers split
     by time and by customer.
  6. Every metric the brief lists, by sector, size and scenario, plus calibration and false alerts per customer.
- **Depends on:** P2, P4; generator v4 (frozen) for fresh seeds; compute (about 5 hours per 60 datasets at 3 workers).
- **Complexity:** L. **Value:** high for credibility (a fair, honest comparison); product uplift uncertain.
- **Accept when:** protocol approved before scoring; one-time sealed test; baselines reported where they win; model
  behind an off switch and the product byte-identical with it off; no percentage shown on the RM screen.

### Stage 3: Product foundation
- **Now:** database for users, cases and actions in platform mode; decisions in a JSONL file; engine state in memory;
  Docker never built; one large API file; no health endpoint or structured logs.
- **Proposed:** tables for investigations, evidence, alternative explanations, recommendations, risk assessments,
  model versions and prediction logs; decisions moved from JSONL into the database (one-way migration, old file kept);
  PostgreSQL as the Compose default; frontend and optional Ollama services; health and readiness endpoints; structured
  logs; API split into routers by domain with pagination and filters; read-only reviewer role; tested backup and restore.
- **Depends on:** P6 (Docker), P8. **Complexity:** L. **Value:** high (a bank will test exactly this).
- **Accept when:** a clean clone starts with documented `docker compose` commands and passes a smoke test; cases,
  decisions and actions survive restarts; migrations go up and down; the suite passes on PostgreSQL; nothing removed.

### Stage 4: Investigation intelligence
- **Now:** deterministic diagnosis with three hypotheses plus INCONCLUSIVE and eight named explanations; known gate and
  scope faults; local reports pass the gate 86% of the time.
- **Proposed:** merge the Phase 8 fixes (P5); gate checks direction over the whole clause and rejects repetition;
  evidence typed as supporting, contradicting, neutral, missing, delayed or unreliable; explanations added where the
  data can show them (product-specific decline, payment-channel change, payer migration, payroll change, refinancing,
  recovery); measure the agent's tool choices against the case; Arabic report quality.
- **Depends on:** P5. **Complexity:** M-L. **Value:** high (this is what distinguishes WASHEEJ).
- **Accept when:** a pre-written agent protocol (as in Phase 8) passes on held-out cases; the gate is never loosened;
  no evidence invented; missing data never read as zero.

### Stage 5: RM workflow and case management
- **Now:** cases, escalations, actions with owner, status and outcome, notifications and history in the database
  (platform mode); recommendations come from the playbook; decisions still in JSONL.
- **Weaknesses:** no approval step beyond escalation; no single customer view of products, baselines, sector and past
  actions together; small interface faults.
- **Proposed:** recommendation records with reason, evidence, owner, priority, status, time and outcome (the actions
  table holds most of this); supervisor approval step; customer view separating product-level from relationship-wide
  change; resolution notes; fix the Overview footer and English refusal messages.
- **Depends on:** Stage 3 tables. **Complexity:** M. **Value:** high for RMs and supervisors.
- **Accept when:** every recommendation has the seven fields; full history survives restarts; no automatic contact.

### Stage 6: Further models
- **Now:** none run except logistic, gradient boosting and a hazard model in earlier experiments.
- **Weaknesses:** the data carry little early signal, so most methods will look alike on it.
- **Candidates, in order:** CUSUM or change-point detection on monthly series (cheap, explainable); discrete-time
  hazard (time to deterioration); Isolation Forest (unusual customers); a survival forest only if the hazard model shows
  value. XGBoost and CatBoost only if LightGBM shows value. Each as an isolated experiment on the Stage 2 protocol.
- **Depends on:** Stage 2 harness; packages not installed (lifelines, scikit-survival, ruptures) need a download.
  **Complexity:** M per model. **Value:** medium; kept only with measured gain.
- **Accept when:** each beats the Stage 2 baselines on development under the same protocol, then passes one sealed test.

### Stage 7: Integration and regression
- **Now:** 623 tests pass; live-lab matrix 12/12; no single regression report across detection, agent and workflow.
- **Proposed:** integrate what passed; full suite, live-lab matrix, Stage 2 comparison and agent protocol rerun;
  written changelog.
- **Depends on:** Stages 2-6. **Complexity:** M. **Value:** high (evidence that nothing regressed).
- **Accept when:** every suite and comparison is rerun on the final commit, and each change has a keep or drop decision.

### Stage 8: STC Bank preparation
- **Now:** hackathon deck and videos; deck overstates the models (P1).
- **Proposed:** demo script, architecture diagram, technical document, discovery questions (data, integration,
  segments, frequency, risk definitions, false-alert tolerance, RM workflow, hosting and security, pilot success), and a
  pilot proposal written as a proposal, not an agreement.
- **Depends on:** Stage 7. **Complexity:** M. **Value:** high for the meeting.
- **Accept when:** every figure in the material traces to a result file on the final commit; nothing claims
  production readiness or compliance.

## 3. Suggested order

P1, P5, P7, P9 and P12 are small and can happen now. Then Stage 2 and Stage 3 can run side by side (models versus database and
Docker touch different files), followed by Stages 4, 5, 6, 7 and 8 as the brief orders them.

## 4. Progress

**5 Dec 2026**
- **P9.** Program work moved to the worktree `WASHEEJ_PROGRAM` (branch `post-hackathon`); `WASHEEJ_PLATFORM` is back on
  `demo-ui` (same commit as before, so the demo did not change). The program folder uses copies of the synthetic
  datasets and the web build; it reads and writes nothing in the demo folder.
- **P7.** 289 untracked result files from `WASHEEJ_HANDOVER` (1.2 GB) copied to
  `C:\Users\falgh\Washeej\backups\once_only_results_20261205\` with a SHA-256 manifest; all 289 verified. Originals left
  in place. Not in git.
- **P12.** Cause: `SIM.load()` built a new decision log on the demo path, undoing each test file's redirect, so
  `tests/test_api.py` appended an ALM-00033 approval by RM-001 on every run. CL-00082's RM is RM-002, so the interface
  never sends RM-001 for that case: all 12 ALM-00033 / RM-001 lines were test lines and were removed (13 lines to 1; the
  ALM-00030 decision from platform mode kept). Backup: `backups\demo_decision_log_20261205\`. `tests/conftest.py` now
  redirects any decision log aimed at the demo folder and fails the run if that folder changes. The fix is on
  `post-hackathon` only: a test run from `WASHEEJ_PLATFORM` (`demo-ui`) can still write there until it is merged.
- **P5.** `p8-agent` (F1-F6 behind `WASHEEJ_AGENT_P8`, off; R1) and `fix-local-report-gate` merged into
  `post-hackathon`. One conflict in `server.py` (`/api/lab`): kept both the role check and the dataset guard. F1 stays
  off until decided separately. The engine code hash changes with this merge. Follow-ups from combining the branches:
  - The new gate rule 8 (no repeated statement) rejected template reports that repeat a finding word for word. With
    the switch off this happened on 49 of 5,652 `team_v41_central_val1` alerts (0 of 200 on `team_v1`, the demo data):
    two or three tools report the same data gap. `report.py` now states such a finding once and cites every source;
    `diagnose.py` lists each missing item once. After the fix: 0 rejections, all 5,652 pass the gate, and exactly those
    49 reports differ from the Phase 8 reference; no concern level or gate result changed.
  - The Phase 8 test that pins `gate.py` now pins the version with rule 8 (stricter; nothing loosened).
  - The Phase 8 switch-off fingerprint for `team_v41_central_val1` no longer matched its 29 Nov reference (because
    of those 49 reports); `team_v1` and `dev` still match. **5 Dec, approved by the user:** a new val1 reference is
    recorded in `tests/fixtures/p8_off_fingerprints_post_p5.json`; the 29 Nov file is kept unchanged, and the test
    uses the newer entry where one exists (`eval/p8_agent.py: reference`).
- **Tests on `post-hackathon`** (with `team_v41_central_val1` copied in): 706 passed, 5 skipped, 1 failed before
  the new val1 reference; after it (6 Dec): 707 passed, 5 skipped, 0 failed (712 tests, exit 0). The skips need data not in this folder. P12 guard checked for real: with the cleaned demo log
  copied into this folder, the seven test files that load the simulator left it byte-identical, and a probe test that
  writes to it made the run fail (exit 1).
- **P1.** Corrected copy `final_submission/WASHEEJ_Final_Submission_v2.pptx` and `.pdf`: slide 4's prediction step
  reads "Statistical baseline · persistence rule"; technologies read Python, pandas, "LightGBM/LR planned",
  FastAPI · React, Ollama · Qwen3 8B (scikit-learn and statsmodels are not on the demo path: the monthly baseline is
  pandas/NumPy robust medians). No other slide or note mentions
  either model. The submitted files are unchanged. The 59.7% / 1.71% figures were not changed; they come from the
  November code (audit §0).
- **P6.** Waiting for a yes to the Docker Desktop download.
- **Environment.** `WASHEEJ_PROGRAM` borrows `WASHEEJ_PLATFORM`'s Python environment. Before installing anything for
  Stages 2-6, give it its own environment so the demo's is not changed.

**6 Dec 2026 (Stage 2)**
- Amendment A1 approved by the user (commit b8def47). `eval/s2_models.py` written (logistic regression, LightGBM, calibrators, collinearity report); 19 harness tests pass.
- Protocol `02_Stage2_Protocol.md` approved as drafted (decisions S2-0 to S2-4 as recommended); `CLAUDE.md` records the
  D1/D-3 extension (S2-0). Amendment A1 (definitions only, before any model) is appended to the protocol.
- Built, not scored: `eval/s2_seeds.py` (fresh-seed guard and generator runner; the sealed test is refused until
  `deliverables/program_stage2/frozen_candidates.json` exists), `eval/s2_features.py` (one feature table), `eval/s2_labels.py`
  (training-only labels), `eval/s2_rank.py` (case ordering, top-k, paired bootstrap), `eval/s2_s0.py` (S0 re-score and
  comparison with Phase 7). 14 harness tests pass (`tests/test_s2_harness.py`).
- Development data (36 v4 datasets and their first-release copies, 2.9 GB) copied to this folder, 1,455 files verified by
  SHA-256 (`data/processed/synthetic/_s2_dev_copy_manifest.sha256`, gitignored).
- Engine code hash unchanged by the harness: `c16d776a4916d3e2`.
- **Protocol §9 acceptance tests, status 6 Dec:**

| # | Test | Status |
|---|---|---|
| 1 | S0 reproduces Phase 7 values | **passed 6 Dec**: all 36 development copies re-scored with code `c16d776a4916d3e2`; cases, flags and first-visible-change identical to Phase 7 (`633f7f1610e9924b`), warning sets identical |
| 2 | Feature table: no later data, missing never zero, no hidden field, shuffled-label leak test | **partial**: new columns cut-tested, missing months, forbidden names and a shuffled-label test (logistic, bank A, passes) done; Phase 7 base indicators not cut-tested |
| 3 | Labels: no E1 row at or after onset, onset only | passed (toy truth) |
| 4 | Today's order equals the product's `/api/cases` order | **partial**: the sort key and `LEVEL_RANK` match `server.py`; not yet compared with real `/api/cases` output |
| 5 | Determinism of both models | passed (toy data; also LightGBM monotone constraints obeyed) |
| 6 | Reordering never adds or removes a case | passed |
| 7 | Thresholds within S0 + 0.5 points on development | holds on development **by construction** (matched thresholds; +0.48 to +0.49 points in every bank for the E2 candidate); not evidence |
| 8 | Seeds: used seeds refused; freeze tests pass | passed |
| 9 | Product unchanged: full suite and Phase 8 fingerprints | **pending** (the code hash is unchanged so far) |

- Next, in order: (1) finish the S0 re-score and run `python -m eval.s2_s0 compare`; (2) count eligible R units per bank
  at k = 5 and 10 from S0 flags and `rm_id`, before any label touches R (Amendment A1 item 10); (3) model code and the
  development run, with the label table and manifest written to disk under `stage2/`.
- R sample size counted from S0 flags and `rm_id` only: 494 eligible units at k = 5 and 16 at k = 10 (central, development); bank B 10. Amendment A2 proposed in the protocol, awaiting the user's decision.
- Amendment A2 approved (00029e3). Development run done (`eval/s2_dev.py`, `eval/s2_select.py`, report `03_Stage2_Development_Results.md`, commit 4d06e89): E2 candidate K1_G (+9.2 points, meets rule 1 on development), E1 candidate K1_L (+0.12, not shown), R candidate R_L (+2.3 points, decisive, below the 3-point bar). No validation seed generated, nothing frozen; sending E1 and R to validation is the user's decision.
- **E2 frozen (6 Dec, commit 292ea8f):** user approved sending only E2 (LightGBM added to S0, candidate `E2:K1_G`) to validation; E1 and R are not validated.
  Frozen file, models and criteria: `deliverables/program_stage2/frozen_candidates.json`. Full suite before the freeze: 731 tests, 0 failed, 4 skipped; Phase 8
  fingerprints match; engine code hash `c16d776a4916d3e2`; `washeej/` unchanged since the P5 merge. **Rule for the sealed test (83005-83008): it is generated only
  after a recorded validation pass AND the user's explicit approval.** `eval/s2_seeds.py` (hashed, so not edited) only checks that the frozen file exists.
- **E2 validation, version 1 of 3, 6 Dec 2026 (report `04_Stage2_Validation_Results.md`):** the frozen E2 candidate **does not meet its frozen criteria**.
  Rule 1 met (pooled 501 -> 679 of 1,620 decliners, +10.99 points, interval [9.51, 12.59]); rule 3 met (+7.10 points without whole-payer and renewals);
  **rule 2 not met**: stress-set share warned rose by +0.296 (A), +0.682 (B), +0.801 (C) and +0.450 (D) points against the 0.5-point allowance. Today's engine is kept for E2;
  the model is not integrated; nothing re-tuned. The sealed test (83005-83008) is **not generated**. Seeds 82004-82006 are consumed. Full suite after the run: 734 tests, 0 failed, 4 skipped.
  E2 is detection after onset, not early prediction. Next steps are the user's decision.
- **7 Dec 2026, resource investigation (report `06_Resource_Optimization_Report.md`, commit 0bbc2bb):** root cause = high baseline system commit (about 48 GB, about 30 GB unattributed) leaving 11-14 GB headroom under a
  62 GB commit limit; the full suite alone peaks at 6.3 GB RAM / 8.1 GB commit; parallel jobs exhausted the limit (recorded commit peak 62,761 MB). Pagefile 45.9 GB is an allocation (use 2-2.5 GB). Added `eval/resource_guard.py`,
  `eval/guarded_run.py`, `eval/s2_v2_data.py`, `eval/s2_v2_run.py`; lean loader output byte-identical, bank scoring 1,084 -> 732 MB. Suite: 740 tests, 0 failed, 4 skipped. V2 out-of-fold scores for banks A-D are cached.
  Not fixed: baseline commit, disk 99-100% full. Next: V2 transfer experiment and diagnostics (protocol `05_Stage2_E2_V2_Development_Protocol.md`), run sequentially under `eval.guarded_run`.
- **7 Dec 2026, E2 V2 (reports `07` to `12`, frozen `deliverables/program_stage2/frozen_candidates_v2.json`, commit `1b9edd4`):** V1 failure analysis; V2 development under a pre-registered protocol; V2-G (V1's models at `beta` 0.10) eligible and frozen, **not validated**: held-out +7.10 points, false-positive increase +0.10 (worst +0.46). No validation V2 data, no sealed test, nothing integrated or pushed. Decision record `12_Stage2_Decision_Record.md`; validation V2 awaits the user's approval, Amendment A3 (seeds 82007-82009) and free disk.

- **7 Dec 2026, validation V2 approved ("Approve validation V2"), Amendment A3 (commit 70ec7ac):** seeds 82007-82009, 36 datasets `p6v4_*_val7-9`, version 2 of 3. Full suite before the run: 744 tests, 0 failed, 0 errors, 4 skipped
  (two earlier attempts were stopped by my own RAM-available floor, 768 then 350 MB, at about 29% with other applications open; passed with a 40 MB floor; commit headroom was never the constraint). Dry run of the V2 validation code on development data (a code check, not a result) ran end to end.
  Chain `generate -> copies -> score -> validate (once)` runs in the background under `eval.guarded_run`, one worker; the result is read only after `validate` has written its decision.
- **7 Dec 2026, validation V2 result (report `13_Stage2_E2_V2_Validation_Results.md`):** `E2-V2:V2-G` **meets all three frozen rules** on seeds 82007-82009: pooled 530 -> 650 of 1,620 (+7.41 points [6.17, 8.77]); stress-set increase +0.02 (A), +0.23 (B), +0.34 (C), +0.16 (D) points vs the 0.5 allowance; +4.94 points without whole-payer and renewals.
  Bank C's interval reaches 0.52. Version 2 of 3 used; sealed test (83005-83008) NOT generated (needs separate approval); nothing integrated or pushed. Seeds 82007-82009 consumed.
- **7 Dec 2026, E2-V2 pre-seal audit (report `14_Stage2_E2_V2_PreSeal_Audit.md`):** read-only; decision **PASS WITH QUALIFICATIONS**. Result reproduced exactly from stored vectors; freeze held (hashes, mtimes); aborted guard stops left no state; test edit additive only.
  Qualifications: 12 distinct customer populations (regime copies identical), validation calendars repeat V1's, V2's design informed by V1's failure, bank C passes by 6 customers (exact upper 0.57), bank B rule 3 vacuous (no whole-payer or renewal features), sealed-test gate in code is not V2-aware.
  Sealed test justified only after Amendment A4 (rules incl. bank E), a V2-aware gate with tests and your authorization. Nothing generated, pushed or integrated.
- **7 Dec 2026, Amendment A4 approved ("Approve A4"); sealed-test runner built, NOT run:** `eval/s2_v2_sealed.py` (gate: V2 frozen file + recorded V2 pass + separate marker quoting the runner's SHA-256; single shot; fingerprint before scoring), 11 gate tests, dev dry run (identical to validation V2's dry run), bank E structure check on a consumed Phase 7 dataset. Full suite: 755 tests, 0 failed, 0 errors, 4 skipped.
  No sealed data generated; no marker written; waiting for your explicit generation go-ahead (A4.5 step 3). Disk free dipped to 7 GB during the suite; at least 15 GB is required before generation.
- **7 Dec 2026, E2-V2 sealed test authorized and running:** marker `SEALED_TEST_APPROVED.txt` (commit 1da11e0); before it, raw-score persistence was added to the runner (2e7cb4d; dev dry run identical). Seeds 83005-83008 generated (60 datasets) and copied; the chain was paused at the user's request (app update) after copies and fingerprint, run by hand, with nothing scored.
  Resumed 17:44 from `score` (`sealed_v2/sealed_resume.sh`; score, decide, baselines, supplementary; once, no retry). Pre-resume: gate and fingerprint passed, packages unchanged, disk 14.7 GB (A4.6's 15 GB floor applies before generation). Expected end about 05:00 on 8 Dec; no result read yet.
- **7 Dec 2026, sealed run STOPPED at 20:52 by the disk guard (exit 3, free disk 1.44 GB < 2.5 GB):** 17 of 60 datasets scored (bank A all 12, bank B 5), each complete (4 files, parquet footers readable); no partial unit; no metric computed, printed or read; `decide` not run; not retried.
  Scoring's own cache is 14 MB, so it did not use the 13 GB lost since 17:44. Found: pagefile +1 GB, other new files about 1.5 GB; about 10 GB UNVERIFIED (shadow storage not readable without admin; second unexplained drop, see the pre-seal audit).
  Resuming needs the user's explicit yes: A4.6 allows resuming from persisted units; the authorization forbids silent retry or reuse of partial state.
- **8 Dec 2026, sealed run resumed ("Resume from 17"):** the user freed disk (27.75 GB free, pagefile 16 GB); gate, fingerprint and packages re-checked, 17 units complete; scoring the remaining 43 from 06:50 (`sealed_resume2.sh`, no retry), expected end about 15:00. No result read.
- **8 Dec 2026, sealed test result (report `15_Stage2_E2_V2_Sealed_Test_Results.md`): `E2-V2:V2-G` PASSED all three frozen rules** (702 -> 883 of 2,160 decliners, +8.38 [7.27, 9.58]; stress +0.06/+0.27/+0.41/+0.14 points A-D; 62% of the gain kept in the ablation; bank E apart +6.88).
  Bank C passes by 4 customers. Detection after onset only, synthetic only. Final Stage 2 decision in `12_...` (E1 and R not demonstrated). Seeds 83005-83008 consumed. Not integrated, not pushed; waiting for your review.
- **13 Dec 2026, Stage 2 closed and Stage 3 started** (plan `16_Stage3_Plan.md`). Stage 2 pinned by the local tag `stage2-final` (62d5d38, engine `c16d776a4916d3e2`); the two freeze tests now check the freeze at that tag (approved). P6: Docker Desktop download approved, installer verified (605,010,864 bytes, Docker Inc signature) and opened for the user.
  Built with tests first: reviewer role (P8, migration 0002; SQLite and PostgreSQL 16) and `/api/health`, `/api/ready`, JSON access log (commit 27f1adc).
  Full suite: 787 tests, 781 passed, 5 skipped, **1 failed**: `test_every_data_command_passes_the_gate_first` expects the sealed runner's gate to refuse with SystemExit; it now refuses earlier, with AssertionError ("the engine code changed since the freeze"). The runner still refuses every command; the test is not changed without your decision.
  You decided (13 Dec) that the test accepts either refusal (commit fa66801); it passes.
  Slice c (tests first): migration 0003 adds investigations, alternative explanations, recommendations, risk assessments, model versions and prediction logs; evidence stays in `evidence_items`. All six, and the existing `evidence_items` (nothing in the code rewrites it), are history tables: the application role can add rows but not change or delete them, on a fresh database (`roles.sql`) and on one provisioned before 0003 (the migration revokes the rights itself). The database refuses unknown verdicts, hypotheses and labels, a score outside 0 to 1, a score kind called probability, and a recommendation without human review. No probability or outcome column. Up, down, up and model-migration agreement checked on SQLite and PostgreSQL 16. Nothing writes the new tables yet; storing the engine's runs there is a later step. Tests: 10 new; all database and platform test files pass (151).
  Full suite after slice c (guarded, 928 s): 798 tests, 793 passed, 5 skipped, 0 failed (log `s3_suite_20261213b.log`).
  Slice d (tests first): migration 0004 adds `decisions` (history) and `python -m washeej.ops.decisions_import <file> <dataset>` imports the JSONL decision log one way. The file is only read (bytes, modification time and size unchanged); one row per line keyed by dataset and line number, so identical lines are all kept; each row's hash matches its line and the row count matches the complete non-blank lines (rebuilding the whole file's sha256 from the rows was shown only for an LF file without blank lines: on Windows `DecisionLog` appends CRLF lines, and the importer accepts both). A rerun adds only appended lines; a changed or shortened file, a blank line filled in later, or an invalid line, is refused with nothing written; an unfinished last line waits. The application role can import but not change or delete. Each run is audited. Dry run on this folder's `team_v1` log into a scratch database: 1 line added, rerun added 0, file sha256 unchanged. The application still writes the JSONL log; switching its writes to the database is a later step. Tests: 21 new; the database and platform test files pass.
  Full suite after slice d (guarded, 948 s): 821 tests, 816 passed, 5 skipped, 0 failed (log `s3_suite_20261213c.log`). Free disk dipped to 6.4 GB during the run and was back at 18.1 GB after it (cause not traced; Docker was not running).
  Slice e (tests first, three commits): (1) a reference of 49 API answers (demo mode; platform mode as an RM and as a reviewer) and of the route table, taken before any change and stable across two captures; (2) opt-in paging on `/api/cases`, `/api/customers` and `/api/ops/queue` (limit 1 to 500, offset from 0, else 422; cut after scope and filters; pages join into the whole list), queue status and concern filters that refuse unknown values, audit offset and event/object filters; without paging every answer is unchanged, so the web app is unchanged; (3) `server.py` (617 lines) split into `core.py` (the one simulation, JSON helpers, row builders) and six routers by domain (system, overview, cases, customers, timeline, evaluation); all 28 functions moved unchanged (checked on the syntax tree), the 49 answers and the route table identical after the split. Lists are still unbounded when no paging is asked for; the largest today are 200 cases (team_v1 full run) and 120 customers. Known, not changed: the case and customer search lowercases the query but not the company name.
  Full suite after slice e (guarded, 959 s): 841 tests, 836 passed, 5 skipped, 0 failed (log `s3_suite_20261213d.log`).
  Slice h: the platform tests take their database from `tests.ops_fixtures.platform_url` (SQLite by default; a fresh PostgreSQL 16 database on a local throwaway pgserver with `WASHEEJ_TEST_DB=postgresql`). On PostgreSQL: the 8 platform test files (141 tests, including the 49-answer API snapshot against the SQLite reference) and the 4 database test files (44 tests) pass, unchanged; a new test checks the switch really selects the database it names. Run both: `pytest <files>` and `WASHEEJ_TEST_DB=postgresql pytest <files>`.
  Full suite after slice h (guarded, 959 s, SQLite default): 843 tests, 838 passed, 5 skipped, 0 failed (log `s3_suite_20261213e.log`). Stage 3 slices a to e and h done; f (Docker) and g (backup and restore) wait for Docker Desktop to be started and the image downloads to be approved.
  Slice f (smoke test written first, `deploy/smoke_test.py`): Docker Desktop 29.10.1 started; with your approval the build fetched `node:22-slim` (76 MB), `python:3.11-slim` (43 MB), `postgres:16` (158 MB) and the npm and pip packages. From a fresh clone of `post-hackathon` (153c188) with a generated `.env`: `docker compose build` (143 s; images 1.5 GB, build cache 2.1 GB) and `docker compose up -d`; the setup service migrated, provisioned `washeej_app` and seeded; the smoke test passed (health, readiness with the database, refusal without sign-in, 12 cases and 7 queued for rm008, paging). After `docker compose down` and `up -d` a marker account and the 7 stored cases were still there. Commands in `docs/platform/03_Setup_and_Operations.md`; the "written, not yet run" labels are replaced. Free disk fell to 5.4 GB with Docker's storage.
  Slice g (check written first, `deploy/backup_restore_check.py`, eec7de4): on the running Compose stack, `pg_dump -Fc` as the owner role (written in the container, copied out with `docker compose cp`, 187 KB, sha256 recorded), restored into a new empty database on the same server with `pg_restore --single-transaction --exit-on-error`: 25 tables, 3,699 rows, row counts and row hashes identical; PASS. Not tested: a restore onto a new server (roles must be recreated with `washeej.ops.setup`). Stage 3 slices a to h all done; nothing pushed.
  Slice g, rerun with the application role's rights compared per table (728b66a): PASS; the 10 history tables insert-only on both sides. Ten tables were empty, so only their structure and rights were checked. Observed, not changed: `washeej_app` can UPDATE and DELETE `alembic_version` (default privileges give it every new table).
  Full suite after slices f and g (guarded, Docker stopped, 959 s): 843 tests, 838 passed, 5 skipped, 0 failed (log `s3_suite_20261213f.log`); min disk free 4.69 GB. Stage 3 slices a to h all done; nothing pushed.
  **Correction, 13 Dec:** Stage 3 is not closed yet. Its acceptance (section 2) says "cases, decisions and actions survive restarts", and decisions do not: the app still writes them to a JSONL file inside the app container, and only the database is on a volume, so `docker compose down` loses them. The smoke test never recorded a decision. Slices a to h are done; this gap is closed next (decisions written to the database in platform mode). "The suite passes on PostgreSQL" means the 12 files that use a database (slice h); the other test files use no database.
  **Gap closed, 14 Dec:** in platform mode RM decisions are kept in the `decisions` table (d873017; JSONL unchanged with platform mode off). 6 new tests; 215 related tests pass on SQLite and on PostgreSQL. In Docker (clone at bb8ffd1, rebuilt from cached images, no download): an RM decision recorded as rm008 on ALM-00026 was still there after `docker compose down` and `up`, with the marker account and the 7 stored cases (smoke test write/persist PASS). Actions live in the same database volume but were not exercised separately. Stage 3 acceptance now met except that the full suite has not been rerun since d873017: free disk is 1.9 GB (Docker disk image 8.0 GB, pagefile 23.5 GB), below the 2.5 GB guard.
  **Stage 3 acceptance met except one item, 14 Dec:** full suite rerun after d873017 (guarded, Docker and WSL stopped, 964 s): 850 tests, 845 passed, 5 skipped, 0 failed (log `s3_suite_20261214a.log`); min disk free 9.58 GB after the Windows restart. Evidence per acceptance item: clean clone with documented `docker compose` commands and a passing smoke test (slice f); cases and decisions survive `down`/`up` (smoke test write/persist); migrations up and down (slice c); the database tests pass on PostgreSQL (slice h, and 215 related tests on PostgreSQL after d873017); nothing removed. Not tested: actions surviving a restart. Actions are rows in the same database (`washeej/ops/service.py`), but no action was recorded and checked across `docker compose down` and `up`, so Stage 3 is not marked closed until that check passes. Nothing pushed.
  **Stage 3 closed, 14 Dec:** the last acceptance item now has evidence. The smoke test records an action before `docker compose down` and checks it after `up` (c8de7f7, 8f541b8; on a fresh seed the junior escalates one case and the RM accepts it, the real path, before the action is added). In Docker (images built from cache in 2 s at c8de7f7, no download, same database volume; 8f541b8 changed only the smoke test, which runs on the host): write PASS (decision and action 1 on ALM-00026), then `down` and `up`, then persist PASS: marker account, 7 stored cases, the RM decision and action 1 all survived. The app code is unchanged since the full suite run above (only the smoke test and docs changed). Docker Desktop stopped and WSL shut down afterwards. Nothing pushed.
- **14 Dec 2026, Stage 4 protocol written** (`17_Stage4_Protocol.md`), awaiting the user's approval; nothing built. Six decisions for the user (D1-D6): new off switch `WASHEEJ_AGENT_S4`; F1 stays out; missing-source rule chosen after the doc 31 run; local-model and Arabic results reported, not pass rules; held-out seeds 72020 upward; explanations added only where the generator and data can show them.
- **14 Dec 2026, Stage 4 protocol approved** by the user ("Approve"), D1-D6 as recommended. Start commit for T1 and T2: this commit (`washeej/` unchanged since d873017).
- **14 Dec 2026, Stage 4 step 1 (partial).** Harness `eval/s4_agent.py`, tests `tests/test_s4_agent.py` (1f78182); T1 fingerprints at 90dfedf (e9967a8). Starting values, switch off: template reports pass the gate on all alerts (`team_v1` 200 of 200, val1 5,652 of 5,652, weekly `dev` 324 of 324); ten-question check passes on all team alerts (200 and 5,652). T3 set with the current gate: all 11 sentences labelled pass pass; of 19 labelled block, 4 are blocked (near direction words in English and Arabic, swapped English pair, exact repeat); not blocked: far direction words (incl. the doc 30 sentence), the swapped Arabic pair, wrong measure, near repeats, verdict-contrary wording. Part X dev cases ("after" unit; recovery from the peak of its slip): product-specific 44, payment channel 78, payer migration 49, payroll 35, refinancing 260, recovery 13; all judgeable; held-out needs 7 seeds, 72020-72026 (recovery expected about 30). Local-model sample not yet run: loading qwen3:8b raised system commit to 32.4 GB (limit 31.5), the pagefile grew and free disk fell to 2.14 GB, so the guard (2.5 GB floor) stopped it after 51 s with no draft written; disk back to 9.67 GB afterwards.
- **14 Dec 2026, Stage 4 step 1 done: local-model starting values** (switch off, start commit 90dfedf; `washeej/` unchanged from 90dfedf to HEAD; qwen3:8b on Ollama, synthetic data). Fixed sample of 100 alerts from `team_v41_central_dev1` (seasonal skipped; 34 contraction, 33 deterioration, 33 inconclusive), each drafted in English and Arabic: 200 drafts, all saved with raw output, parsed report and gate failures (`analysis_results/program_stage4/s4_sample_drafts_start.jsonl`, untracked data); this is the frozen corpus for Part G. Gate passed: English 84 of 100 (82 on the first attempt), Arabic 73 of 100 (63 on the first attempt); both languages 62 cases, English only 22, Arabic only 11, neither 5. By verdict, English and Arabic: contraction 33 and 25 of 34, deterioration 27 and 22 of 33, inconclusive 24 and 26 of 33. Every attempt returned valid JSON; no model errors, no invalid tool calls, no tool-selection fallback; the model chose 9 tools in the median case (5 to 9). Gate failure messages on drafts that still failed: English: "number not found in cited evidence" 16 of 18 messages; Arabic "repeats statement" 14, "% stated in the opposite direction" 11, "number not found" 13, forbidden word «منافس» 6, other bank without destination evidence 2, «مؤكد» 1. Whether the opposite-direction blocks are right is not judged here (Part G, step 2). Time: 5,440 s for 200 drafts, median 25.5 s per English draft and 26.3 s per Arabic draft (90th percentile 34 and 41 s); peak system commit 30.2 GB of 31.5 GB with other apps closed; min disk free 8.29 GB. Step 1 complete; Part G (step 2, first change under `washeej/`) not started.
- **14 Dec 2026, Stage 4 step 2 (Part G) built and checked on dev**, behind `WASHEEJ_AGENT_S4=G` (off by default; synthetic data). Tests and harness first (94567c4), build b2f7e3e: `washeej/gate_s4.py` adds G1 direction over the clause, G2 measure attached to the number, G3 near-repeats, G4 verdict-contrary wording; `gate.py` only appends their failures when the switch has G, so every start-commit rule still runs. Test changed: the Phase 8 pin on the `gate.py` file now pins the file at 90dfedf, and new test T7 loads that gate from git and requires identical failures with the switch off.
  - **Starting value missed in step 1:** the start gate fails every Arabic template report (0 of 22,747 across `team_v1`, weekly `dev`, dev1-3 and val1; English 22,747 of 22,747). The product gates the English template and translates it afterwards, so this affects T4 and Part AR, not what RMs saw; the model's own Arabic drafts are gated in Arabic. Two causes: it reads «نما» inside «بينما» ("while") as a rise, and the Arabic for "a competing offer" contains the forbidden word «منافس». The rules were not changed; with the switch on, the Arabic wording becomes «في حين» and, in the missing-evidence sentence only, «عرض بديل» (protocol section 4: the template wording changes, never the rule; narrowed in a follow-up commit so the recorded interaction «ذكر عرض منافس» keeps its name; T4 on all six datasets to be rerun before the step 5 freeze).
  - **T3:** 30 of 30 sentences as labelled with G on (start gate 15 of 30). **T4:** with G on, every template passes in English and Arabic on all six datasets (22,747 and 22,747); ten-question check passes on every team alert with the switch off and on (200, 5,600, 5,440, 5,531, 5,652). **T2:** no template and no saved model output that the start gate blocked passes with G on. **T1/T7:** switch off unchanged. Full suite (guarded, 1,430 s): 865 passed, 5 skipped, 0 failed.
  - **Step 1 drafts replayed** (255 model outputs including second attempts; the start gate reproduces the recorded failures on 255 of 255): G on blocks 3 more outputs, all Arabic, all correct (payments for a payroll-headcount figure, money in called payments, a −41.9% stated as a rise); none in English. **Revised on dev data before any held-out data:** the first version newly blocked 14 outputs (3 correct, 11 false) and 21 weekly-dev templates (false: it read "decline" past a colon). The revisions: the word after a number counts only right after it; the measure is the nearest one, or the one after the number in "X% in Y"; no judgement on measures with no fixed value (cash flow, transfers, sector); measure words grouped only in a list; «حيث», «مما», "where", "which" start a clause; a few Arabic measure words; negation three words back. Because the rules were revised on these drafts, the 3 of 3 is not evidence; the step 7 held-out drafts are.
  - **Not changed, for the user:** 7 of the 21 Arabic opposite-direction findings of the start gate on the drafts come only from «نما» inside «بينما» (start-gate false blocks in model drafts; templates avoid them with the wording above). Removing them would loosen the gate, which the protocol does not allow without your decision.
  - Part G is not adopted: adoption needs T2-T4 on the held-out data (section 6). Next: step 3, Part E and the doc 31 simulation, then stop for your A/B/C choice.
- **14 Dec 2026, Stage 4 step 3: doc 31 simulation rerun (D3)**, as designed and unrevised (results in `31_Phase8b_Missing_Source_Rule.md` section 4; synthetic dev1, 1,971 verdict-removal pairs): verdicts created by a missing source today 158; A blunt 0 (withholds 292 decline/distress and 756 healthy verdicts); B veto 34 (84 and 200); C worst case 0 (112 and 299). No rule fires on complete data; no gate failure. Recommendation: C. Awaiting the user's choice; Part M is not built before it.
- **14 Dec 2026, Stage 4 step 3: Part E built and checked on dev**, behind `WASHEEJ_AGENT_S4=E` (off; synthetic data). Tests and independent check first (72721db), build after. Types: supporting, contradicting, neutral, missing, unreliable, "unavailable: tool error". **Delayed is not built:** the public coverage table (generator v3.1) only says received or missing, so "not yet received" cannot be shown. **Unreliable:** a monthly-table item of an alert that reads a month not received in full (the generator writes zeros for such months). With E, no statement, assumption citation or ten-question answer quotes an unreliable or tool-error item; a tool error is listed as "could not run (a tool error, not missing data)"; the case report shows each item's type; no score, verdict or concern level changes (tested).
  - Independent type check (eval, from the public tables): dev1 56,576 items, 0 mismatches. 40 dev1 alerts read a month not received (263 unreliable items).
  - **Found, with the switch off:** 302 of 5,600 dev1 alerts and 9 of 200 `team_v1` alerts already have a failed calendar check (KeyError); today the report lists it as "Tool baseline_calendar_check failed." among missing evidence. Not caused by Stage 4; F1 (out under D2) is the Phase 8b fix for card-sales alerts. These alerts are the separately reported group of Part E.
  - With G and E on, every template passes the gate in English and Arabic on all six datasets (22,747 each; this also reruns T4 after the narrower Arabic wording change); nothing loosened; ten-question check passes everywhere. `team_v1` with E is identical to switch off except the 9 tool-error alerts, whose missing-evidence line alone changes. Full suite (guarded): 871 passed, 5 skipped, 0 failed.
  - Step 3 stops here for the user's D3 choice (A, B or C); Part M is not built before it.
  - **Clarifications and open items, 14 Dec (before the freeze, not blocking the D3 choice):** (1) the type check is a second implementation, not fully independent: "missing" and the direction come from the item's own fields, and it reuses the product's 9-month window and key list, so 0 mismatches shows the two agree. (2) The 302 dev1 tool errors are all the calendar check raising KeyError on card-sales alerts (checked). (3) Gap: the calendar check's same-months-last-year figure reads months 12 back, outside the 9 months both sides check; 23 dev1 alerts have a not-received month only there, so their last-year figure is not typed unreliable. (4) Gap: with E on, the gate does not stop a model draft from citing an unreliable or tool-error item (only templates and answers are filtered). Items 3 and 4 are fixed first in the next step, before Part M, with their own tests.
  - Reading the D3 table: a "healthy" withheld verdict is mostly a deterioration or contraction verdict on a healthy customer, so withholding it turns a false alarm inconclusive; the cost is the decline and distress column. Roles apart and recovery are left out of the table (A withholds 69 and 16, B 20 and 2, C 35 and 4).
- **14 Dec 2026, D3 decided by the user: rule C (worst case)** ("C (worst case)"). Part M = F2 to F6 of Phase 8b without F1, plus rule C, behind `WASHEEJ_AGENT_S4=M`. Before it, the two Part E gaps recorded above are fixed.
- **14 Dec 2026, Part E gaps 3 and 4 fixed** (behind E). (3) The coverage check also counts the calendar check's same months last year (`last_year_months_not_received`); with one missing, the same-months-last-year figure is typed unreliable. Type check on dev1 rerun (eval also reads months 12 to 14 back): 0 mismatches on 56,576 items; alerts with an unreliable item 40 to 61. (4) With E, the gate fails a statement that cites an unreliable or tool-error item ("E claim"). Replay of the 255 saved drafts with G+E: 3 newly blocked (ALM-05067 Arabic, ALM-01180 English and Arabic), each citing the failed calendar check (BAS-ERR); none loosened. The G+E template figure above predates this fix; Part M's final checks rerun it. Small open point: when only a last-year month is missing, the coverage item still says all months used were received in full.
- **14 Dec 2026, Part M built** behind `WASHEEJ_AGENT_S4=M` (off): F2 to F6 run under M (`_gaps_on`), F1 stays with the Phase 8 switch only; a feed that did not arrive is marked `missing_source: <check>` in the item's values (only under M; P8=D output unchanged); money in versus out, own transfers and failed transactions now say "not received" for a missing feed under M (doc 31 section 1); rule C in `diagnose` with the simulated table (`washeej/missing_source.py`, tested equal to `eval/p8b_rule_sim.py`), scores unchanged, one reason line. **Fixed before the audit run:** (a) "no tool failure" is read as no tool failure that is not already there with full data and the switch off; the calendar check's KeyError on card-sales alerts (F1 not in M) is reported separately with its count, and F1 is not added to make it pass. (b) Agreement: on non-card-sales cases, the verdict with M must equal the simulated C verdict; any difference means the triggers differ and is reported. (c) On complete data (full dev1), rule C must change no verdict. (d) The F2 peer-flagged group is reported on its own (verdict, concern, RM routing).
- **15 Dec 2026, Part M checked on dev** (switch `WASHEEJ_AGENT_S4=M`; synthetic data). Register fix and checks in 8722880.
  - **Phase 8b audit with M** (752 dev1 cases, 27 source-removal variants; control identical to switch off): 12,546 unavailable items; 8 statements on a removed source, all the named doc 30 exception (interactions removed, closed card item in product usage); 0 silent; gate failures 0. Tool failures: only the calendar check's KeyError on card-sales alerts (968 item-runs; already there with the switch off; F1 not in M). Verdict moves: deterioration to inconclusive 648, contraction to inconclusive 79, inconclusive to deterioration 1; none to seasonal.
  - **Agreement with the simulated rule C** (reading rule b): non-card-sales 19,116 rows, 1 differs; card-sales 1,188 rows, 0 differ. First run differed on 24 rows: 23 were the product register removed, where the calendar, sector and persistence checks said "short history" without the missing-source mark; fixed by marking "the product register did not arrive" (rule and table unchanged). **Left open:** ALM-04530 with the coverage table removed. Without the table, months not received read as zeros, the transfer check becomes unavailable unmarked, and the verdict goes from inconclusive to deterioration (the one created verdict). The simulation catches it only because it compares each run with the full-data run, which the product cannot do. Marking it like the register would need a new trigger ("no coverage table" counts as a missing source), and most datasets (`dev`, the lab and imported ones) have no coverage table at all, so that trigger would withhold verdicts on all of them. That is a rule change, left for the user's decision; not fixed.
  - **Complete data** (full dev1, M on against off, reading rule c): rule C withheld 0 verdicts; gate failures 0 both ways; no decliner newly seasonal. Items changed on 2,024 alerts (sector check 2,024, calendar 3, persistence 1), from F2-F6 wording and marks. **One new false alarm from M on complete data:** in the F2 peer-flagged group below, one healthy customer's verdict moves from inconclusive to deterioration and another healthy customer's concern rises from monitor to early warning. Both come from F2, not rule C. The protocol has no acceptance line for F2-F6 on complete data; whether one is needed before the freeze is for the user.
  - **F2 peer-flagged group** (reading rule d): 2,007 alerts whose peer group alone is flagged. Two moves, both on healthy customers: one deterioration alert's concern from monitor to early warning; one inconclusive to deterioration (concern monitor). RM routing for these two was not checked separately.
  - **Templates with G, E and M**: every template passes the gate in English and Arabic on all six datasets (`team_v1` 200, `dev` 324, dev1 5,600, dev2 5,440, dev3 5,531, val1 5,652); 0 loosened; ten-question check passes on every team alert. This also reruns T4 after the Part E gap fixes.
  - **Full suite** (guarded, switch off, 1,812 s): 884 passed, 5 skipped, 0 failed (log `s4_suite_20261214m.log`); T1 switch-off fingerprints included.
  - Part M is not adopted: adoption needs the held-out checks (section 6). Next: step 4, Part X.
- **15 Dec 2026, Stage 4 step 4: Part X signal check on dev — no candidate has a usable signal; nothing built.** Script and bars committed before any run (`eval/s4_x_signal.py`, f70b69d; synthetic dev1-3, switch off, 4,300 unit cases, 2,099 atoms). Usable signal = meets the bar in-sample **and** a condition chosen on two datasets meets it on the third in all three folds **and** beats all 20 shuffles. Bar: gain at least 15 points of the candidate's "after" cases; each look-alike at most 5 points; by roll-up, healthy and recovery newly reaching an RM at most 0.5 points, or decliners (non-deterioration primary, reaching an RM, top two levels) at most 2 points each, both units. R2's benign set is not extended (refinancing and recovery do not join it).
  | Candidate | In-sample best (gain) | Left-out folds (gain; met?) | Shuffles reaching 15 | Usable |
  |---|---|---|---|---|
  | Product-specific decline | trigger not dormancy AND verdict deterioration (38.6) | 20 no, 21.4 yes, 33.3 no (look-alike T_channel, T_renewal) | 20 of 20 | no |
  | Payment-channel refinement | trigger is POS volume (20.5; no cost) | 24 yes, 24 yes, 14.3 no | 0 of 20 | no (near miss) |
  | Payer migration | money in fell 36% or more AND a long statement request (20.4) | 5.9, 23.5, 0; none met | 0 of 20 | no |
  | Payroll change | deterioration score at least 0.6 (37.1) | 9.1 to 41.7; 1 of 3 met | 20 of 20 | no |
  | Refinancing | renewal note within 120 days (23.5) | 25, 21.2, 24.2; 1 of 3 met (decliners to a non-deterioration primary 2.5 points in dev1; P04 look-alike 8.3 in dev3) | 0 of 20 | no (near miss) |
  | Recovery (13 cases) | clearance letter request (15.4) | 0, 0, 0 | 20 of 20 | no |
  - Payer migration's look-alike T_season has no "after" case in dev, so it was not measured.
  - Overlap between the best conditions is real (for example the product-specific condition matches 60% of payroll-change cases), so even passing candidates would have needed the combined guardrail.
  - **Near misses, not acted on:** payment channel (trigger POS volume) costs nothing on any fold and beats every shuffle, but gains 14.3 points on dev3 (bar 15). Refinancing (renewal note) gains over 15 on every fold but costs decliners. Building either now would change a rule written before the results; that is for the user.
  - Part X result: **no explanation added** (a valid result under section 6). Stage 4 goes to step 5 (freeze) with G, E and M, unless the user decides otherwise.
  - **How to read this (added the same day, after the advisor review):** the approved protocol asks for a check "in the Phase 8 step 2 style", and doc 27 section 1 counts a signal as usable when it meets the bar **in-sample**; the folds there are only reported. Under that definition all six candidates have a signal. The rule used here (folds and shuffles required as well) is stricter; it was committed before any result, but it is not what the user approved, so whether Part X is built is the user's decision. All six beat every shuffle; all six fail only on the folds. For product-specific decline, payroll change and recovery every shuffle also reaches 15 points: the shuffle keeps verdict and scope, so their gain comes from verdict or score and is not specific to the candidate.
  - Checked after the run, report only: payment channel's dev3 fold is 4 of 28 T_channel cases (14.3%); 5 would pass. Refinancing (renewal note within 120 days) matches 1 of 58 distress cases on the "after" unit (verdict contraction) and 0 on the "first" unit; explanations do not change verdicts, so guardrails 7 (distress deterioration) and 8 (gate) are not affected by any candidate.
- **15 Dec 2026, user decision: "Skip X, freeze G+E+M".** No explanation is added. The freeze keeps the open items as they are (F2 false alarm on complete data, ALM-04530, the «بينما» false blocks, the card-sales KeyError). Validation reading rules written before the freeze in `17a_Stage4_Freeze.md`; go / no-go harness and tests (`eval/s4_agent.py` freeze, idcheck, s4cases, judge, eident; `tests/test_s4_judge.py`, 8 tests; `eval/p8b_audit.py --dataset`) are in the freeze commit.
