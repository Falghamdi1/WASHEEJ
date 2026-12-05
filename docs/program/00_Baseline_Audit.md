# WASHEEJ post-hackathon program, Stage 1: baseline audit

4 Dec 2026. Branch `post-hackathon`, created from `main` at **175e74e** (`main` = `demo-ui` = `origin/main`).
Engine code hash (`eval.early_eval.code_hash()`): **f3fc7034314c68e5**. **All data are SYNTHETIC.**
Nothing in the code was changed for this audit.

Marks: **[V]** checked in the code or by a run on 4 Dec. **[R]** taken from an earlier report in the repository, not re-run.

## 0. Three things to settle before anything else

1. **The presentation claims models the product does not use.** Slide 4 of `final_submission/WASHEEJ_Final_Submission.pptx`
   lists "LightGBM · Logistic Regression" as the prediction engine. [V] Nothing under `washeej/` (detection, diagnosis,
   agent, simulator, API) mentions scikit-learn, LightGBM, logistic regression or gradient boosting (unanchored search);
   the only fitted models in the product are statsmodels regressions for expected values (`washeej/baselines.py`).
   LightGBM 4.7.0 is installed in this worktree's environment and imported nowhere. Logistic regression and
   gradient boosting exist only in `eval/` experiments, and none of them passed into the product (section 4).
2. **The presentation's numbers were not measured on today's code.** 59.7% recall within 90 days and 1.71% healthy
   customers warned come from the `team_v2x_h5001-4` holdout scored on code `6575402` (Nov 2026) [R]. Today's
   `main` has a different code hash and those numbers were not re-measured. The slide's other figures: 3,000 companies
   is the development set `team_v2x_dev1-3`; 4,000 customers is that holdout (320 + 3,560 + 120); "622 tests" was the
   30 Nov run (623 on 4 Dec, section 6).
3. **Known faults are live in the demo path** (section 5). Fixes exist on unmerged branches.

## 1. Repository and workspace [V]

Two git worktrees of one repository (`github.com/Falghamdi1/WASHEEJ`, public):

| Folder | Branch | Uncommitted |
|---|---|---|
| `WASHEEJ_PLATFORM` | `post-hackathon` (was `demo-ui`) | two demo videos (mp4, kept out of git on purpose) |
| `WASHEEJ_HANDOVER` | `p8-agent` | 23 untracked items: result JSON (including the **only copies of the once-only validation and sealed-test scores**), `handoff/` (private, keep out of the public repo), demo video work |

Branches with work that is not in `main`:

| Branch | Commits not in `main` | Holds |
|---|---:|---|
| `p8-agent` (pushed to 08f70f7; c4c8d03 local) | 22 | Phase 8 agent protocol and audit; fixes F1-F6 behind switch `WASHEEJ_AGENT_P8=D` (off); scope rule R1 (applied, not behind a switch); its security commit is the same patch as `main`'s |
| `fix-local-report-gate` | 1 | local-model report: fixed headline per verdict; gate rejects repeated statements |
| `j1b-model-second-trigger` | 4 | J1b test of Corporate Radar's model (not adopted) |
| `demo-video` | 7 | hackathon video sources (140 files, large media; excluded from pushes by the user) |
| `washeej-next-phases` | 0 real | its one extra commit is the same security fix as `main` |

`p6-data`, `data-intelligence`, `early-detection-v3`, `ui-v3-redesign`, `platform-evolution`, `live-simulation` are fully
contained in `main`.

## 2. What runs today [V]

```
team workbook (synthetic) -> washeej/team/load.py -> public/ (customers, products, monthly, events, coverage)
                                                     hidden/ (answer key; only eval/ reads it)
public/ -> monthly expected values (team/monthly.py: level6, level6_sector) -> persistent-shortfall rule (detect.py)
        -> 11 evidence tools (team/tools.py) -> deterministic diagnosis (diagnose.py: seasonal, contraction,
           deterioration or INCONCLUSIVE) -> concern layer (team/concern.py: 8 named explanations, 6 levels)
        -> report: template by default, or local qwen3:8b (agent.py) -> evidence gate (gate.py) -> RM screen
        -> RM decision and actions (JSONL decision log; database in platform mode)
```

- **Two data paths.** The demo uses the monthly path (customer x month aggregates; no transaction ledger).
  A weekly, transaction-level path with Hijri-aware pooled regression (`baselines.py`: lag52, Gregorian-only, Hijri)
  exists for the original simulated ledger and is not used by the demo.
- **Engine.** `washeej/live/engine.py` replays the dataset in arrival order to a fixed date (2 Jan 2026) and holds
  state in memory. The live lab (`washeej/live/lab.py`) is a separate engine for analysts and supervisors.
- **Agent.** One local model, two bounded roles: choose evidence tools, write the explanation as schema-constrained
  JSON. The verdict comes from deterministic code; the model may keep it or abstain, never change it. One re-ask after
  a gate failure, then the template report. Template mode is the default.
- **Gate.** Every number must appear in cited evidence; cited evidence must exist; verdict and confidence must equal
  the deterministic diagnosis; the action must be in the playbook; no raw identifiers.
- **API.** FastAPI, 49 routes, one 613-line `server.py` plus `auth.py`, `live_lab.py`, `ops/web.py`.
- **Database (platform mode).** SQLAlchemy models, one Alembic migration, 17 tables: users, teams, team_members,
  sectors, customers, contacts, grants, monthly_records, login_sessions, detections, evidence_items, cases,
  case_events, escalations, actions, notifications, audit_log. SQLite by default; tested on PostgreSQL 16.2 through
  `pgserver` [R].
- **Interface.** React 19 / Vite; navigation Overview, Cases, Customers, Settings; English and Arabic; classic
  interface at `?ui=v1`.

## 3. Component status

| Component | Status | Mark |
|---|---|---|
| Monthly expected values (level6, level6_sector) and persistent-shortfall detector | Implemented, active | V |
| Weekly Hijri-aware baselines (lag52, Gregorian-only, Hijri regression) | Implemented, not on the demo path | V |
| Concern levels and 8 named explanations | Implemented, active | V |
| **Logistic regression** | Experiments only (`eval/early_model.py`, `phase4_candidates.py`, `p7_dev.py`); never in the product | V |
| **Gradient boosting (scikit-learn HistGradientBoosting)** | Experiment only (Phase 7 C3); failed development | V/R |
| **LightGBM** | Installed, never imported or evaluated by WASHEEJ. Used only inside Corporate Radar (another team's app), whose model was tested and shelved (J1, J1b) | V/R |
| After-onset add-on logistic (Phase 4) | Passed validation and sealed test; not integrated (needs event data from the bank and approval) | R |
| Phase 7 after-onset candidate C4 | Passed validation, **failed** sealed test (false-positive limit) | R |
| Risk probability on screen | Not implemented; forbidden by decisions D-2/D-3 until calibrated on real outcomes | V |
| Time-to-event model | Discrete hazard used once in Phase 7 for calibration checks; experimental | R |
| Evidence tools (11) | Implemented; one live fault (F1) | V |
| Deterministic diagnosis | Implemented; distress rarely recognised; renewal, restructuring and treasury often read as deterioration | R |
| Local-model reports | Implemented, optional; 86% of drafts passed the gate on 49 cases (bar 90%), median 17 s; not repeatable at temperature 0 | R |
| Evidence gate | Implemented; direction check looks back about 30 characters; no repetition check on `main` | V |
| Arabic note reader | Rules, plus an optional hybrid with the local model | V |
| Roles and scope (admin, rm, supervisor, analyst, junior) | Enforced in the backend in platform mode; no read-only reviewer role | V |
| Cases, escalations, actions, notifications, audit | In the database in platform mode | V |
| Approve / edit / dismiss decisions | **JSONL file**, not the database | V |
| Investigations, risk assessments, recommendations, model versions, prediction logs | **No tables** (evidence items and detections exist) | V |
| Docker | `Dockerfile`, `compose.yaml`, `.dockerignore`, `deploy/env.example` written; **never built or run**; no frontend or Ollama service | V |
| Health endpoint, structured logs | None dedicated (`/api/meta`, `/api/runtime` exist); no logging configuration | V |
| Pagination | Only hard limits (notifications 100, audit 1-1000) | V |
| Digital engagement data | `login_sessions` table, empty; not started | V |
| Live simulation lab | Implemented; 12 of 12 datasets passed its matrix | R |

## 4. Evaluation baseline

**Headline (holdout `team_v2x_h5001-4`, 320 declining, 3,560 healthy, warning tier, code `6575402`) [R]:**
recall within 30 / 60 / 90 days 49.7% / 55.6% / 59.7%; before onset 33.1%; healthy warned 1.71%; measured precision 54.5%;
median lead 1.0 month. Targets set earlier (80% within 90 days, at most 1% false positives) were not met. Simple rules
catch more (75-89% within 90 days) but flag 66-73% of healthy customers. F1 was never computed.

**What the model experiments found [R]:**
- Phase 4.2 (rules, logistic, boosting): no candidate passed development; no earlier warning.
- Phase 7 (logistic C1, gradient boosting C3, hazard C2; generator v4): no early-warning gain (0 to 0.3 points);
  today's engine kept for early warning.
- Signal check on generator v4, central regime: customer AUC **before onset about 0.45-0.53** (chance), after onset
  0.85-0.93. **The synthetic data carry almost no early signal**, so no model can warn early on it. After-onset
  detection is where models showed gains (+3 to 4 points), and the best one still failed its sealed test.

**Data already used for one-time tests** (cannot be reused for a new claim): holdout `team_v2x_h5001-4`;
validation seeds 72011-3 and 82001-3; sealed-test seeds 73011-4 and 83001-4 (plus bank E). Any new predictive claim
needs a new protocol and fresh seeds.

## 5. Faults live on `main` [R unless marked]

| # | Fault | Fix |
|---|---|---|
| 1 | Calendar check raises an error on every card-sales alert (`team_v1`: 9 of 200) | F1 on `p8-agent`, behind an off switch |
| 2 | A missing data source can be read as zero, or turn a case seasonal | F2-F6 on `p8-agent`, off |
| 3 | Gate looks about 30 characters back for a direction word; a longer wrong-direction sentence passes | open |
| 4 | An Arabic local report stated the opposite direction and repeated a sentence, and passed | `fix-local-report-gate` (partial) |
| 5 | Monthly cases are never labelled relationship-wide | R1 on `p8-agent` |
| 6 | The test suite writes to the real demo decision log [V]: the 4 Dec baseline run appended one line (ALM-00033, approve, RM-001, 18:12 UTC); a 30 Nov run did the same. The log's other ALM-00033 / RM-001 lines look like earlier test runs | open; the line is left in place until you decide |
| 7 | Overview footer reads "Top 5 of 4" [V]; refused steps explained in English in the Arabic interface [R] | open |

## 6. Tests on the baseline [V]

Full suite on 175e74e, 4 Dec: **623 passed, 4 skipped, 0 failed** (7 min). The four skips need data or cached scores
that are not in this folder: the h5001-h5004 holdout cache, v4 development data, v3.1 development scores, and saved
Phase 5 result files. The suite tests behaviour; it does not re-measure detection quality.

## 7. Environment on this machine [V]

Python 3.11 venv with pandas, statsmodels 0.15, scikit-learn 1.9.1, LightGBM 4.7.0, SQLAlchemy 2.1, Alembic 1.20,
psycopg 3.3, FastAPI 0.165. Not installed: XGBoost, CatBoost, lifelines, scikit-survival, ruptures. Ollama running with
`qwen3:8b` and `qwen3.5:4b`. **Not installed: Docker, `psql`.** 19 synthetic datasets in this worktree, 385 in
`WASHEEJ_HANDOVER` (not in git).

## 8. Documentation that no longer matches the code [V]

- The presentation's LightGBM / logistic regression claim (section 0).
- `README.md` "Status (17 Nov)": "91 automated tests"; the suite now has over 600.
- `CLAUDE.md` build defaults still say "Streamlit UI"; the interface is the React web app.
- `docs/platform/04_Status.md` and `05`, `06`: "local, not pushed, not merged"; all are now in `main`.
- `WASHEEJ_HANDOFF.md` sections 0-13 describe 24 Nov.
- `docs/platform/02_Design.md` lists "logistic regression and LightGBM on the Phase 7 splits" as planned; not done.
