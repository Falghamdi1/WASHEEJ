# Program Stage 7: changelog and regression results (STAGE 7 CLOSED 19 Dec 2026)

**SYNTHETIC DATA ONLY.** Written 19 Dec 2026 on branch `post-hackathon` (local, not pushed). Plan: `23_Stage7_Plan.md`
(approved 18 Dec 2026, S7-D1 to S7-D6; S7-D7 during the build). Nothing here is a production-readiness claim, and no figure here
is real banking accuracy, lead time or revenue.

## 1. Result

- **Part A (V2-G behind an off switch) is built.** As decided in S7-D7 it is label-only. The code default and the deploy
  configuration are both off.
- **Part B passed on the final code (commit 4e6007e, engine code hash `1ede64bccd12ff2e`).**
  - Every check with a pass rule passed: B1, B2, B3, B4, B5 and B7.
  - B6 is reported only, as planned.
  - Commits after 4e6007e add result files and logs only. They change no file under `washeej/`, `web/`, `tests/` or `eval/`.
- **Part B was run twice.** The first B1 run failed two guard tests on the new V2-G code (§4.1). The code was fixed, and B4 and
  every later check were rerun on the fixed code. The first run's logs are kept.
- **Each change since the hackathon has a keep or drop decision** (§3). These are the §4 list of the plan, approved with S7-D6.
- Pushing or merging to `main` is not part of Stage 7. It is a separate ask.
- **Approved and closed, 19 Dec 2026.** The user answered "Approve and close" to "Approve dropping the generator check and
  close Stage 7?". This approves the domain-rule change in §4.4 (the generator-v4 check is dropped) and the other departures
  in §4, and closes Stage 7. Nothing is pushed or merged.

## 2. Part B on the final code

| # | Check | Result | Evidence |
|---|---|---|---|
| B1 | Full suite, SQLite | **1060 passed, 5 skipped, 0 failed** (41 min, Docker stopped). Baseline: 993 passed, 5 skipped. The extra tests include the 40 Stage 7 tests and the 19 Stage 6 harness tests (added 17 Dec at 19:26, after that run) | `stage7/s7_b1_suite.log`, 61cfe5b |
| B2 | Platform tests on PostgreSQL | **269 passed**, the same 19 files and count as the Stage 5 baseline | `stage7/s7_b2_pg.log`, c8180e1 |
| B3 | Live-lab matrix | **12 of 12 passed.** Records, alerts, missing values and window start equal `docs/platform/live/matrix_results.json` on every dataset (1 h 50 min) | `stage7/live/matrix_results.json`, `stage7/s7_b3_matrix.log`, 2e6d610 |
| B4 | Stage 2 comparison | **S0 at `1ede64bccd12ff2e` is identical to Stage 2 on all 36 development datasets**: cases, flags and the false-versus-correct split, and the warning sets with nothing added and nothing missing. Re-score took 3 h 18 min at 2 workers | `stage7/s0_reproduction.json`, `stage7/s7_s0_score.log`, 6d5abe8 |
| B4 (A5) | V2-G reproduction | **All 148 tests in `test_s7_v2g.py` passed with `WASHEEJ_S7_FULL=1`** on the final code (25 min). That is the 120 parity tests (A3 features on 36 development datasets; A4 scores and A5 V2-G warning sets exactly equal on 36 validation-V2 and 48 sealed bank A to D datasets) plus the 28 other tests A1 to A9. Before the fix: 120 parity tests passed at b06c52b | `stage7/s7_parity_full.log` |
| B5 | Agent protocol | Inside B1, all passed. **Recomputed on the final code:** the Stage 4 switch-off fingerprints (T1 in `test_s4_agent`, against the reference pinned at the Stage 4 start commit), the Part E and Part M rule tests, the deploy-configuration checks, and the Phase 8 switch-off fingerprints and guards (`test_p8_agent`). **Re-read only, not recomputed:** the Stage 4 held-out judgements (T2 to T4, steps 6 and 7) in `test_s4_step7`, which check the saved 15 and 16 Dec result files. One Phase 8 test skipped (§5) | `stage7/s7_b1_suite.log` |
| B6 | Local-model sample | Reported only (table below) | `stage7/b6_summary.json`, `stage7/b6_drafts.jsonl`, f86684a |
| B7 | Docker | **All PASS.** Fresh clone at f86684a with a newly generated `.env`, built in 123 s. Smoke check, then write (marker account, RM decision, junior escalation, RM acceptance, action 1 on ALM-00026), then `docker compose down` with the volume kept, then `up -d`, then persist: the marker, 7 stored cases, the decision and action 1 all survived. Inside the container `WASHEEJ_MODEL_E2` is unset, `WASHEEJ_AGENT_S4` is `GE`, and lightgbm is not installed (S7-D4) | `stage7/s7_b7_docker.log`, `stage7/s7_b7_docker_build.log`, e346ab7 |

**B6, the 200-draft local-model sample** (qwen3:8b on Ollama, both switches unset for drafting). It uses the same 100 held-out alerts
as the 16 Dec step 7 sample, in English and Arabic. Out of 100 drafts per language:

| | Stage 7, 19 Dec | Step 7, 16 Dec |
|---|---|---|
| Gate passed, English | 79 | 81 |
| Gate passed, Arabic | 75 | 77 |
| Passed on the first attempt, English | 77 | 79 |
| Passed on the first attempt, Arabic | 64 | 65 |
| Final drafts blocked, switch off (English / Arabic) | 21 / 25 | 19 / 23 |
| Final drafts blocked, G (English / Arabic) | 22 / 30 | 20 / 28 |
| Final drafts blocked, GE (English / Arabic) | 22 / 32 | 21 / 30 |

- Stage 7 is about 2 lower on every line.
- **The gate itself is unchanged.** Replayed with today's code, it blocks 19 English and 23 Arabic of the 16 Dec drafts, which
  matches their recorded 81 and 77 passes. The gap is in the new drafts.
- More than V2-G changed between the two runs. The drafting path does not import V2-G (test A8), but these `washeej/` commits
  landed after the 16 Dec drafts (bea3a76): Stage 5 slices a to e (f3a4a77 to 5b0b4ba, refusals, recommendations, approval,
  outcomes, customer view) and the PB-DET-01 title (ef03d13), which appears in reports.
- Whether the gap comes from the local model's run-to-run variation, from those changed inputs, or both, was not separated.
- B6 has no pass rule, and the gate was not changed.

## 3. Changes since the hackathon: keep or drop

| Change | Where it stands | Decision |
|---|---|---|
| P1 deck correction, P7 backup, P9 worktree, P12 log cleanup | Done 5 Dec | Keep |
| P5 Phase 8 fixes F1 to F6 and R1 | Merged; switch `WASHEEJ_AGENT_P8` off; F1 off (D2, 17 Dec) | Keep in code, switch off |
| Stage 2 harness and V2-G | Passed the sealed test (+8.38 points, E2, synthetic) | **Integrated (Part A)**: `washeej/model_e2`, switch `WASHEEJ_MODEL_E2=V2G`, code default off, deploy configuration off, validated domain only, label only (S7-D7) |
| Stage 3: database tables, decisions store, routers, paging, reviewer role, Docker, backup | Closed 14 Dec; Docker rechecked in B7 | Keep |
| Stage 4 Part G (gate checks) and Part E (evidence types) | Passed held-out; on through the deploy configuration (D1) | Keep, as configured |
| Stage 4 Part M (missing-source rule) | No-go on validation | Not in the configuration; code stays behind its switch, off |
| Stage 4 Part X (new explanations) | Not built (no usable signal) | Nothing to keep |
| Stage 5 slices a to g: refusals, recommendations, approval, customer view, outcomes, no-contact tests | Closed 17 Dec | Keep |
| PB-DET-01 title "RM relationship review"; `httpx2` test-client change | Approved 17 Dec | Keep |
| Stage 6 CUSUM and Isolation Forest | Null; closed 18 Dec | Nothing to integrate; `eval/` code kept |
| `tests/test_s6_harness.py` re-scoped to Stage 6's own span (`a1d1f77`..`b41b4e1`, hash `52f6f885b5a603bb`) | Plan §1 fact 6 | Keep |

## 4. What Part A changed, and departures from the plan

**Files.**
- New package `washeej/model_e2/`:
  - `features.py` is the feature builder ported from `eval/` verbatim.
  - `__init__.py` holds the switch, the model loading with SHA-256 checks, the domain check, scoring, 3-month suppression, the
    lab view and the records.
  - `__main__.py` is the `record` command.
- Small edits to `washeej/api/live_lab.py` and `web/src/v3/LiveLab.tsx`.
- An optional extra in `pyproject.toml`: `model = ["lightgbm==4.7.0"]`.
- New tests `tests/test_s7_v2g.py` (A1 to A9, 40 tests; all 120 datasets with `WASHEEJ_S7_FULL=1`).
- Reference files pinned before any `washeej/` edit (7252589, 1bf4be5).

**Departures**, each recorded in the plan §6 or here:

1. **Label only (S7-D7, the user: "Keep label-only").**
   - V2-G adds no warning and opens no case. With the switch on, the live lab shows the label beside each customer the model
     flagged, with the data months.
   - Cases, events, investigations and actions stay byte-identical to the switch-off answers (A9).
   - Consequence: the product does not deliver the union warning set that earned the sealed-test gain.
2. **Records are written by a command**, `python -m washeej.model_e2 record <dataset>`, not by the live lab.
   - It writes one `model_versions` row and one `prediction_logs` row per warning whose customer is in the database.
   - A rerun adds nothing.
3. **A5 scope.** A5 compares V2-G's own warnings exactly on the 84 validation and sealed datasets. S0's warnings are checked on
   the 36 development datasets (B4), not again on those 84.
4. **Domain check reads no simulator file (fixed after the first B1 run, 4e6007e). This changes the domain rule approved in plan §2.1; approved by the user on 19 Dec 2026 ("Approve and close").**
   - As first built, the domain check opened `meta/v3_config.json` and `meta/bank_profile.json`. It used only the generator name
     and the bank letter, but those files hold simulator parameters (seed, decline and distress shares). That breaks CLAUDE.md
     rule 6, and the guard `test_generator_v4` caught it.
   - The check now reads only `meta/first_release.json`, which the Stage 2 first-release copy step writes. Its bank must be A to D,
     its source dataset must be present, and so must the event tables (except bank B).
   - The separate generator-name check is dropped. All 168 first-release copies on this machine name a `p6v4_*` (generator v4)
     source.
   - A first-release copy of some other generator would now be accepted. None exists, and the copy step makes none.
   - `source_manifest.json` has no generator field, so no non-parameter file can replace the check. Restoring it any other way
     means another `washeej/` change and another Part B cycle (4.5 h or more).
5. **Exception renamed; reasons in Arabic too (same commit).**
   - The exception `Refused` was taken by the guard `test_s5_refusals` for an API refusal without a known code. It is now
     `NotApplicable`.
   - Every "not applicable" reason now has Arabic text. The live lab shows the reason in the reader's language; before, it showed
     English on the Arabic screen.
6. **Downloads in B7.** The approved rebuild fetched the pip packages (about 226 MB, against the 250 MB estimate). It also re-ran
   `npm ci` (183 packages), which was not in the estimate. Base images were reused.

## 5. Limits and open items

- **The RM label cannot be seen in the main app.**
  - `team_v1` and the live-lab `lab_*` datasets are outside V2-G's domain.
  - The label shows only in the live lab, on a first-release copy of a generator-v4 bank A to D dataset, with the switch on.
- **`record` was tested on SQLite only.** The prediction-log write was not run on PostgreSQL.
- **Phase 8 test T1 skipped in B1** (`test_p8_agent.py:177`). It needs `p8_cases_val_off.parquet`, which is not in this worktree.
  - The skip count (5) matches the 17 Dec run. That log did not name its skips, so they cannot be compared one by one.
  - The other skips are:
    - `test_early_eval` (h5001 to h5004 datasets not here);
    - `test_p7_harness` (v3.1 scores not cached at this hash);
    - `test_phase5_report` (result files not in git);
    - `test_s2_v2_sealed` (sealed-data marker present).
- **Memory.** Free RAM fell to 44 MB during B6, against the guard's 40 MB limit. The run finished.
- **B2 first attempt.** It used 16 files and got 231 passed. It was rerun with the baseline's 19 files and got 269. The short
  log is kept but not committed.
- **Push and merge** are not done and need a separate approval. Branch `p8-agent` (c4c8d03) is also unpushed.

## 6. Sources

All result files are under `data/processed/analysis_results/stage7/`.
- Plan: `23_Stage7_Plan.md`.
- First Part B run, kept:
  - `s7_b1_suite_run1_2failed.log` (1058 passed, 2 failed);
  - `s0_reproduction_da526c96.json` and `s7_s0_score_da526c96.log` (B4 at `da526c96fb646af2`, identical);
  - `s7_parity_full_b06c52b.log` (120 passed before the fix).
- Stage 2 sealed result: `15_Stage2_E2_V2_Sealed_Test_Results.md`.
- Earlier Docker evidence: `01_Roadmap.md`, Stage 3 slice f and 14 Dec, and Stage 5 slice g.
