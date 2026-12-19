# Program Stage 7: integration and regression, plan and integration proposal (APPROVED 18 Dec 2026; CLOSED 19 Dec 2026)

**SYNTHETIC DATA ONLY.** Written 18 Dec 2026 on branch `post-hackathon` (local, not pushed), after the user said "Start Stage 7".
**Approved 18 Dec 2026:** the user answered "Approve as recommended", which approves S7-D1 to S7-D6 as recommended in §5. This lifts the standing "do not integrate" instruction for V2-G only, behind an off switch whose code default and deploy configuration stay off.

## 0. What Stage 7 is

The roadmap (`01_Roadmap.md` §2, Stage 7) says: "integrate what passed; full suite, live-lab matrix, Stage 2 comparison and agent
protocol rerun; written changelog". It is accepted "when every suite and comparison is rerun on the final commit, and each change
has a keep or drop decision".

The plan has two parts:

- **Part A, integration proposal for V2-G.** This is the only model that passed a sealed test. Under Stage 2 §8 and A4.8, a pass
  supports only a *proposal*, and the standing instruction is "do not integrate the model into the main engine". **Part A therefore
  needs an explicit yes (S7-D1).** Without one, V2-G stays an evaluated result outside the product.
- **Part B, regression on the final commit.** Part B runs after Part A is built or declined. Nothing changes after Part B; a change
  made after it means running Part B again.

Already in the product and not re-decided here: Stage 4 Parts G and E (on through the deploy configuration, D1 of 16 Dec; code
default off) and the Stage 5 workflow. Stage 6 produced nothing to integrate.

## 1. Facts found before drafting (18 Dec)

1. **V2-G covers only synthetic banks A to D from generator v4.**
   - Its frozen files are four LightGBM models (`deliverables/program_stage2/frozen/e2_k1g_bank_{a..d}_full.txt`), each with a
     threshold.
   - The feature lists match `eval.s2_features.columns(bank)` exactly: 48, 21, 48 and 32 features.
   - Bank E was scored in the sealed test with bank A's files and threshold, reported apart and not part of the decision. It is
     outside the validated domain.
2. **The datasets the app shows today are outside that domain.**
   - The demo dataset `team_v1` is imported from the STC workbook. It has no `events/` folder (no transactions, balances, payroll
     files or facility events), no data-coverage table and no bank profile, so the features cannot be computed.
   - The live-lab datasets (`lab_*`) come from generator v3 through the workbook import, also with no bank profile.
   - Setting a threshold for any of these would be selection on data the model was never validated on. **This plan does not do
     that.**
3. **The features are built in `eval/`, and `washeej/` does not import `eval/`.** Integration means porting the feature builder
   (`eval/s2_features.table` with `eval/event_features`) and the 3-month repeat suppression into `washeej/`. The port reads public and
   event tables only, never `hidden/`.
4. **LightGBM 4.7.0 is installed in the platform venv** (`WASHEEJ_PLATFORM\.venv`). It is not in `pyproject.toml` or the Docker
   image. The frozen model text format needs that version, so it would be pinned.
5. **The live lab can replay a generator-v4 dataset**, because the monthly layout with `events/` is supported (`washeej/live/sources.py`).
   So the integrated model can be seen working in the app on a v4 bank A–D dataset. It cannot be seen on `team_v1`.
6. **Any `washeej/` edit changes the engine code hash** (`52f6f885b5a603bb` today). The S0 caches go stale, and re-scoring the
   36 development datasets takes about 3 h 20 min at 2 workers (measured 17 Dec). The Stage 6 test that pins "no `washeej/` change
   since `a1d1f77`" would be re-scoped to Stage 6's own span (`a1d1f77`..`b41b4e1`), and its hash pin likewise.

## 2. Part A: V2-G integration (only if S7-D1 is yes)

### 2.1 What it does

- A switch, `WASHEEJ_MODEL_E2`, whose only "on" value is `V2G`. **The code default is off.** Off means every output is
  byte-identical to the commit before Part A.
- With it on, for a dataset **in the validated domain**, the monthly engine adds a warning wherever the frozen V2-G score is at or
  above its bank's frozen threshold. This uses the K1 form: S0's warning or the model's warning, with repeat warnings suppressed for
  3 months, exactly as frozen.
  - The validated domain is a generator-v4 dataset with first-release data, its bank set in its metadata as A, B, C or D, and all of
    that bank's model columns delivered.
- **Outside the domain, the model adds nothing.** It reports "not applicable" and the reason, for example "no bank profile" or
  "column `bal_mean_ratio` not delivered". This covers `team_v1`, the live-lab `lab_*` datasets and bank E.
- **What the RM sees (S7-D3):** a label on the case, "Also flagged by the after-onset model (V2-G). Not evidence of cause.", with the
  Arabic equivalent.
  - **No score, number or probability** appears anywhere on screen or in the API (D-2, D-3).
  - The case runs through the normal investigation. Diagnosis, evidence and the gate never read the model's score or flag (D1), and
    INCONCLUSIVE stays a valid verdict. Actions still come only from the playbook, after a human decision.
- **Records:** in platform mode, one `model_versions` row is written. It holds the model files' SHA-256, the frozen thresholds and
  the protocol references. Each model-added warning writes a `prediction_logs` row. Both tables exist since Stage 3 and are add-only.

### 2.2 Tests first (written and failing before the build, passing after)

| # | Test | Passes when |
|---|---|---|
| A1 | Off is byte-identical | With the switch unset, the fingerprints of the pipeline outputs, the API snapshot, the Phase 8 and Stage 4 fingerprints and the live-lab outputs equal those pinned before any edit |
| A2 | Model files unchanged | The SHA-256 of each loaded model file equals `frozen_candidates_v2.json` |
| A3 | Feature parity | The `washeej/` port equals `eval.s2_features.table` value for value, missing for missing, on all 36 development datasets |
| A4 | Score parity | Scores from the integrated path equal the frozen out-of-fold or sealed scores for the same rows, within floating-point identity |
| A5 | Warning-set reproduction | The integrated path reproduces V2-G's warning sets **exactly** on the validation-V2 datasets (seeds 82007–82009, 36) and the bank A–D sealed-test datasets (83005–83008, 48; bank E is outside the domain, A6). This is reproduction only: no new metric, nothing re-selected |
| A6 | Domain refusal | `team_v1`, a `lab_*` dataset and a bank E dataset get "not applicable" with a reason, and no warning is added |
| A7 | No number on screen | API answers and UI strings carry the label only; a scan finds no score or probability field |
| A8 | Not evidence of cause | An import and AST scan shows diagnosis, evidence, gate, agent and report code never read the model module or its fields |
| A9 | Human decides | A model-added warning creates no action and no contact; the Stage 5 no-contact tripwires still pass |

### 2.3 Cost

- The build is about one working day.
- Re-scoring S0 on the 36 development datasets takes about 3 h 20 min (part of Part B anyway).
- Features and scores for 84 validation and sealed datasets take minutes per dataset; the measured time will be reported.
- Disk: about 17.5 GB is free and caches are small.
- No download: LightGBM is already installed locally.

## 3. Part B: regression on the final commit

Everything runs sequentially under `eval.guarded_run`, with Docker stopped except for the Docker step, on one final commit.

| # | Check | Passes when |
|---|---|---|
| B1 | Full suite, SQLite | 0 failures (17 Dec: 993 passed, 5 skipped) |
| B2 | Platform tests on PostgreSQL | 0 failures (17 Dec: 269 passed) |
| B3 | Live-lab matrix (`eval/live_matrix.py`) | Every dataset passes, as in the baseline audit (12 of 12) |
| B4 | Stage 2 comparison | S0 at the final hash reproduces the Stage 2 warning sets on the 36 development datasets. With Part A, A5 also holds on the final commit |
| B5 | Agent protocol | The Stage 4 held-out deterministic checks (G, E and GE fingerprints, T-tests) and the Phase 8 switch-off fingerprints hold |
| B6 | Local-model sample (S7-D5) | The 200-draft Stage 4 sample is redrafted with the local model: gate pass rates are reported beside the 16 Dec figures, with no gate change |
| B7 | Docker | Clean clone, `docker compose up`, `deploy/smoke_test.py` check, write and persist, plus an action across `down` and `up`, as in Stage 3. The image is rebuilt from cache; if any download is needed, it is asked first, with its size |
| B8 | Changelog | `24_Stage7_Changelog.md`: every change since the hackathon, with its evidence and a keep or drop decision (proposed in §4, confirmed by the user) |

Timing will be measured as each check runs; the largest are B4 (about 3 h 20 min) and B6 (about 90 min, with Ollama running locally).

## 4. Proposed keep and drop list (for B8; the user confirms)

| Change | Where it stands | Proposed |
|---|---|---|
| P1 deck correction, P7 backup, P9 worktree, P12 log cleanup | Done 5 Dec | Keep |
| P5 Phase 8 fixes F1–F6 and R1 | Merged; switch `WASHEEJ_AGENT_P8` off; F1 off (D2, 17 Dec) | Keep in code, switch off |
| Stage 2 harness and V2-G | Passed the sealed test (+8.38 points) | Part A if S7-D1 is yes, otherwise keep as an evaluated result only |
| Stage 3: database tables, decisions store, routers, paging, reviewer role, Docker, backup | Closed 14 Dec | Keep |
| Stage 4 Part G (gate checks) and Part E (evidence types) | Passed held-out; on through the deploy configuration | Keep, as configured |
| Stage 4 Part M (missing-source rule) | No-go on validation | Drop from configuration; code stays behind its switch, off |
| Stage 4 Part X (new explanations) | Not built (no usable signal) | Nothing to keep |
| Stage 5 slices a–g: refusals, recommendations, approval, customer view, outcomes, no-contact tests | Closed 17 Dec | Keep |
| PB-DET-01 title "RM relationship review"; `httpx2` test-client change | Approved 17 Dec | Keep |
| Stage 6 CUSUM and Isolation Forest | Null; closed 18 Dec | Nothing to integrate; `eval/` code kept |

## 5. Decisions for the user

| # | Question | Recommendation |
|---|---|---|
| **S7-D1** | Integrate V2-G (Part A)? This lifts the standing "do not integrate" instruction for V2-G only, behind an off switch | **Yes, as §2:** code default off, validated domain only. It changes nothing on `team_v1` or the live lab. Its value is a validated model wired in with an off switch, version records and a reproduced sealed result, shown on a v4 dataset |
| S7-D2 | Switch and deployment | `WASHEEJ_MODEL_E2=V2G`. The code default is off, and the **deploy configuration stays off**, because the data the app shows are outside the model's domain |
| S7-D3 | RM label | The English and Arabic label in §2.1, no number; the case runs the normal investigation |
| S7-D4 | LightGBM dependency | An optional extra `model = ["lightgbm==4.7.0"]` in `pyproject.toml`. It is **not added to the Docker image**, so no image download. With the extra absent, switching the model on gives a clear refusal |
| S7-D5 | Regression scope | All of B1–B8, including the 200-draft local-model sample (B6) and the Docker check (B7) |
| S7-D6 | Keep and drop list | As §4 |

Pushing or merging to `main` is not part of Stage 7. It stays a separate ask after the changelog.

## 6. Decision during the build (18 Dec 2026)

**S7-D7, label only (the user: "Keep label-only").** As built, V2-G does not add warnings or open cases. With the switch on, the
live lab shows the label in §2.1 beside each customer the model flagged (with the data months), plus "not applicable" and the
reason outside the domain. Cases, events, investigations and actions are byte-identical to the switch-off answers (test A9). This
departs from §2.1, which described the model's warnings joining the engine's (the K1 form) and running the normal investigation.
Consequence: the product points the RM at V2-G's warnings but does not deliver the warning set that earned the sealed-test gain.
Two further departures, recorded in the changelog: version and prediction records are written by `python -m washeej.model_e2
record <dataset>` (the live lab writes nothing to the database), and A5 compares V2-G's own warnings exactly; S0's warnings are
checked on the development datasets (B4).

## 7. Amendment and closure (19 Dec 2026)

**Domain rule amended; Stage 7 closed (the user: "Approve and close").** The generator-v4 check in §2.1 is dropped: the
generator name is held only in simulator files that hold simulator parameters, which product code may not read (CLAUDE.md
rule 6). The domain check now reads only `meta/first_release.json` (bank A to D, source present, event tables present except
bank B). Details and Part B results: `24_Stage7_Changelog.md`. Push or merge stays a separate ask.
