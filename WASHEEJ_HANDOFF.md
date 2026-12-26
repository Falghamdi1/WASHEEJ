# WASHEEJ | وشيج: technical handoff for a new Claude Code session

**Written:** 24 Nov 2026, at the end of a long build session. Nothing in the detection engine or the application was changed to write it.
**Repository:** `C:\Users\falgh\Washeej\WASHEEJ_HANDOVER` (remote `origin` = `https://github.com/Falghamdi1/WASHEEJ.git`).
**Everything below is about SYNTHETIC data.** No figure in this repository measures STC Bank customers or real banking accuracy.

**Labels used in this file**
- **[V]** verified in this session: I read the file or ran the command on 24 Nov 2026.
- **[R]** reported by a committed report in the repository; I read the report but did not re-run the experiment.
- **[A]** assumption or my interpretation.
- **[U]** unknown or not checked.

**Read first, in this order:** `CLAUDE.md` (non-negotiables, binding), this file, `deliverables/detection_loop/01_Final_Report.md` (the current headline metrics), `deliverables/early_detection_research/01_Research_Report.md`, `deliverables/early_detection_impl/01_Results.md`, `deliverables/radar_integration/04_Integration_Proposal.md` and `06_J1_Results.md`.
**Update 28 Nov 2026:** sections 0 to 13 describe the state on 24 Nov. **Section 14** adds the Program Phase 7 results and the current git state. Work done between them (the data-intelligence program, generator v4 and Program Phase 6) is recorded in `deliverables/data_intelligence/01` to `19`, not in this file. Phase 7 changed nothing in the detection engine, the application or the demo.
**Update 26 Dec 2026:** **section 15** gives the git state and the open items as of 26 Dec; the list in §11 and the steps in §12 are from 24 Nov. Work after 28 Nov (the post-hackathon program, Stages 2 to 8, closed 19 Dec, and the missing-source v2 attempt, NO-GO on 25 Dec) is recorded in `docs/program/01_Roadmap.md`, not in this file.
**Stale document:** `IMPLEMENTATION_STATUS.md` was last updated 17 Nov 2026 [V] and describes the older weekly path. Trust this file and the dated reports over it.

---

## 0. Situation in one paragraph

WASHEEJ is a label-free monitoring and investigation tool for corporate relationship managers (AgentX hackathon, STC Bank challenge). It detects material, persistent shortfalls against each customer's own and sector baselines. It then runs 11 deterministic evidence checks, weighs 8 competing explanations and assigns one of six concern levels. A fixed playbook proposes an action, an evidence gate blocks any unsupported report, and a human decides. INCONCLUSIVE is a valid answer.

On the current synthetic benchmark the product is precise but not early. On the untouched 4,000-customer holdout [R]:
- about 1.7% of healthy customers get a warning;
- precision is 54.5%;
- recall is about 60% within 90 days of onset;
- recall before onset is only about 33%.

Every attempt since then to make it earlier failed a rule written in advance (sections 5 and 8). The hackathon round-2 onsite presentation is **28–30 Nov 2026** in Riyadh (`HACKATHON_CRITERIA.md`) [V]. Today is 24 Nov, when round-2 qualifiers are announced.

---

## 1. Architecture and detection methodology

### 1.1 Two code paths [V]

| Path | Data shape | Status | Main modules |
|---|---|---|---|
| **Monthly team path (the product)** | Customer × month snapshots in the team's approved workbook schema, plus dated interaction events and product events | Used by the API, the live engine and the React UI | `washeej/team/*`, `washeej/live/engine.py`, `washeej/api/server.py`, `web/` |
| Weekly ledger path (earlier phases 0–7) | Transaction ledger → weekly panel | Still in the repo and tested. Not what the UI serves | `washeej/sim/generator.py`, `washeej/metrics/panel.py`, `washeej/baselines.py`, `washeej/detect.py`, `washeej/tools.py`, `app/app.py` (old Streamlit workstation) |

The monthly path reuses the weekly path's detection rule (`washeej.detect.breach_table`) and its gate, diagnosis contracts and agent. It builds its own monthly baselines.

### 1.2 Monthly pipeline (what runs) [V]

1. **Load and validate:**
   - `washeej/team/load.py`, `washeej/team/fieldmap.py` and `washeej/team/validate.py` (34 checks per dataset).
   - Months not received are NaN, never zero.
   - Answers (labels, close reasons, simulator alerts) go to `hidden/` and are never read by detection.
2. **Monthly baselines:** `washeej/team/monthly.py`, on the log scale. All baselines use data strictly before the predicted month.
   - `level6`: median of months t-8 to t-3 (6 months, 2-month gap).
   - `level6_sector`: `level6` plus the same-month median deviation of sector peers (at least 4 peers, customer excluded).
   - `lag12`: same month last year × trailing growth. Reported only; it does not trigger alerts.
   - Sigma is the robust SD of the customer's own past residuals, floor 0.05.
3. **Two-tier detection:** `detect_monthly` with `MONTHLY_DETECT = DetectConfig(window=3, min_breaches=2, z_breach=1.0, z_window=1.0, material=0.15, suppress_weeks=3)`. On the monthly path the suppression unit is months.
   - **Core measures** (`inflow_amount`, `payroll_amount`, `card_sales` = POS + e-commerce) can raise an **alert**.
   - **Support measures** (`avg_balance`, `digital_logins`, `pos_volume`, `ecom_volume`) need a 25% shortfall (`SUPPORT_MATERIAL`) and can only raise a **watch**.
   - **Alert** = both baselines fire in the same month, or a regularly used product stopped.
   - **Watch** = only one fires, or an interaction or service signal (`WATCH_KINDS`).
   - **Suppression:** one case per customer and tier per 3 months.
4. **Evidence:** 11 deterministic checks in `washeej/team/tools.py` (`TEAM_TOOLS`):
   - `data_coverage_check`, `baseline_calendar_check`, `sector_compare`, `inflow_outflow_compare`;
   - `transfer_destination_check`, `product_usage_check`, `distress_check`, `engagement_check`;
   - `interactions_check`, `persistence_check`, `service_quality_check`.
5. **Diagnosis:** `washeej/diagnose.py`. Verdicts are seasonal, contraction, deterioration or inconclusive.
   - A verdict needs a score of at least 0.3 and a margin of 0.2.
   - At watch tier it needs 0.4 and 0.3 [R: research report §1, matches code per that report].
6. **Concern layer:** `washeej/team/concern.py`.
   - 8 named explanations, each with evidence for and against: seasonal, business contraction, financial distress, channel migration, temporary disruption, operational problem, migration to another provider, incomplete data.
   - **Breadth** = the number of distinct signal families with evidence of a move away: money in, payroll, cards, liquidity, financing, products, engagement, service, interactions.
   - Rules R1 to R7 give one of six levels: normal, contextual_change, monitor, early_warning, high_priority, inconclusive.
   - Breadth 1 is capped at Monitor. A watch-tier case is capped at Early warning.
7. **Playbook and report:**
   - `washeej/playbook.py` is a fixed action list.
   - `washeej/report.py` produces the template report; `washeej/team/case_report` and `washeej/api/case_report.py` render the case report.
8. **Optional local model:** `washeej/agent.py`. Qwen3 8B through Ollama, `LLM_MODE=local`.
   - It chooses which tools to read and rewrites the report as schema-constrained JSON.
   - It may keep the verdict or abstain. It never escalates.
   - Default and fallback is `template`.
9. **Evidence gate:** `washeej/gate.py`, 7 deterministic checks: numbers traceable, facts cite evidence, verdict equals diagnosis, action in playbook, no raw IDs, no forbidden claims, right customer. A failed report becomes INCONCLUSIVE.
10. **Human decision and outcome:**
    - The decision log is append-only (`data/processed/synthetic/live_runs/<dataset>_decisions.jsonl`).
    - Monthly outcome tracking (`washeej/team/outcome.py`) describes what happened after an action. It does not claim causation.

### 1.3 Application [V]

- **API:** `washeej/api/server.py`, FastAPI.
  - Run: `.venv\Scripts\uvicorn washeej.api.server:app --port 8600`.
  - It serves the built React app from `web/dist`. Rebuild with `cd web && npm install && npm run build`.
- **Presentation launcher:** `python -m washeej.demo` on port 8601. It sets `WASHEEJ_AUTH=on`, `WASHEEJ_DEMO=1`, `WASHEEJ_PRERUN=2026-01-02`, `WASHEEJ_OFFLINE=1` and `LLM_MODE=template`. It was started successfully on 22 to 24 Nov.
- **Live engine:** `washeej/live/engine.py`. It replays records in arrival order (a monthly snapshot for month M is delivered on day `snapshot_day` of M+1) and emits an append-only event log. Per its docstring a full run reproduces the batch alerts exactly; that is tested.
- **Default dataset in the server:** `team_v1`.
- **UI v3 is the default interface** (commit `521647b`).
  - Five destinations, purple theme, scrypt login with signed sessions and demo access, guided walkthrough.
  - The classic UI is available with `?ui=v1` or from Settings. Frontend code: `web/src/v3/`.
- **Environment variables read by `washeej/`:**
  - `LLM_MODE` (template), `WASHEEJ_LLM_BACKEND` (ollama), `WASHEEJ_LLM_MODEL` (qwen3:8b), `WASHEEJ_LLM_URL` (`http://127.0.0.1:11434`; `:8080/v1` for the OpenAI-compatible backend), `WASHEEJ_LLM_NUM_CTX` (8192), `WASHEEJ_LLM_THINK` (0), `WASHEEJ_LLM_ALLOWED_HOSTS`, `WASHEEJ_PROMPT_VERSION` (2).
  - `WASHEEJ_ARABIC_READER` (rules), `WASHEEJ_OFFLINE`, `WASHEEJ_AUTH`, `WASHEEJ_AUTH_SECRET`, `WASHEEJ_DEMO`, `WASHEEJ_USERS`, `WASHEEJ_PRERUN`, `WASHEEJ_PDF_BROWSER`, `PORT`.
  - Defaults are in brackets.

---

## 2. Git state [V]

| Item | Value |
|---|---|
| Current branch | `demo-video` at `be90529` ("Demo videos: build finals without the music bed") |
| `main` | `521647b` ("UI v3 is now the default interface"), **3 commits ahead of `origin/main` (`9cadfc9`), not pushed** |
| `ui-v3-redesign` | `521647b`, same as `main` (merged; can be deleted) |
| `j1b-model-second-trigger` | `7bb0d5d`: J1b protocol, amendments and results. **Not merged, not pushed.** Holds `deliverables/radar_integration/08_J1b_Protocol.md`, `09_J1b_Results.md` and `tools/radar_compare/j1b/`. **Update 21 Dec 2026:** merged into `main` (`de054bd`) and pushed |
| `demo-video` | 7 commits on top of `main` (`3f2a1e6` … `be90529`): the demo-video work only (`deliverables/demo_video/`). Not merged, not pushed |
| Stashes | none |
| Uncommitted tracked changes | **none** |
| Untracked | 19 files of research output: 18 under `data/processed/analysis_results/early_research/` (`cases_team_v2x_*.parquet`, `features_team_v2x_*.parquet`, from `eval.research_early`) and the folder `data/processed/analysis_results/early_impl/`. Plus this file, `WASHEEJ_HANDOFF.md` |

Earlier branches named in reports (`detection-loop`, `early-detection-research`, `early-detection-impl`, `localization`, `phase3`, `integration/corporate-radar`) no longer exist locally. Their commits are in `main`'s history: `ed0ad40` through `e91d247`.

Commit identity used throughout: `Falghamdi1`. The commit trailer is set by the session (currently `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`).

---

## 3. Data

### 3.1 Where data lives [V]
- `data/original/` (real national POS series) and `data/external/*/original/` (Berka, UCI Online Retail II) are **read-only** (`CLAUDE.md`).
- `data/team/approved_v1/`: the team's approved workbook template and its populated version, `STC_Bank_Dataset_populated.xlsx`. As `team_v1` it has 120 customers, 24 months, 542 products, 535 events and 71 simulator alerts, and its manifest is labelled **SYNTHETIC**.
  - Report 03 calls it "the real hackathon dataset". It is real only in the sense that it is the dataset the team submitted. It is not STC Bank data.
- **`data/processed/synthetic/` is git-ignored** (`.gitignore`: "generated synthetic data (reproducible from seed)"). **A fresh clone has no datasets.** They must be regenerated (section 3.4). Size on this machine: `data/` is 611 MB.
- 54 entries exist locally under `data/processed/synthetic/`: datasets, plus `_workbooks`, `live_runs`, and the weekly-path `dev` and `holdout`. Each team-schema dataset has:
  - `public/`: `customers`, `products`, `monthly`, `events`, `data_coverage` (parquet);
  - `hidden/`: `labels_hidden`, `truth_hidden`, `scenario_catalogue_hidden`, `product_close_reasons_hidden`, `alerts_sim_hidden`, `v2_extra_hidden`;
  - `meta/`: `field_map.csv`, `source_manifest.json` with the source workbook's SHA-256, `validation_report.json`.

### 3.2 Generators [V]
- `washeej/sim/team_generator.py` (v1, kept unchanged and hashed by a test) and `washeej/sim/team_generator_v2.py` (v2, 733 lines). The weekly-path generator is `washeej/sim/generator.py`.
- **v2 CLI:** `python -m washeej.sim.team_generator_v2 NAME --seed N [--n 1000] [--decline-share 0.08] [--noise moderate|high] [--extended] [--stress]`.
  - It writes a workbook under `data/processed/synthetic/_workbooks/v2/` and builds the dataset.
- **Scenarios** (v2 docstring and `MECHANISM`):
  - **Declining:** S01 payroll migration, S02 liquidity leakage, S03 collections diversion, S04 refinancing, S05 service dissatisfaction, S06 price sensitivity, S07 silent withdrawal, S08 management change, S15 distress plus leakage, S16 payroll move plus price pressure.
  - Each declining scenario has a strength (subtle, medium or strong) and a 2 to 6 month ramp.
  - **Healthy:** S10 amplified seasonality, S11 stable, S12 channel shift, S13 feed gap, and look-alikes L01 to L11.
  - **`--extended`** adds L12 facility renewal, L13 payer change, L14 payroll-frequency change and L15 supplier change.
  - **`--stress`** adds base-rate notes for healthy customers (E1) and L16 healthy shrinking business and L17 payroll split across banks (E2).
  - **Reported apart:** S09 financial distress, S14 warning then recovery.
- **Mix:** 8% declining by default. This is an assumption based on the Berka base rate, not an STC figure.
- **Noise:** "moderate" (median monthly log-change spread about 0.20) or "high" (about 0.35).
- **Calendar:** Ramadan and Eid, Hajj, back-to-school, quarter-end, summer lull, year-end, VAT, Zakat, bonus months. These are generator assumptions.
- **Known generator limits** (research report §4) [R]:
  - S05, S06 and S07 multiply every flow by the same falling factor, so they look like proportional shrinkage.
  - Risk and price notes are written only for declining customers unless `--stress` is used.
  - Transaction count equals amount divided by a constant.
  - Payroll amount equals headcount × salary.
  - There are no payer-level, daily or late-feed data, and volatility never changes before a decline.
  - The static headcount field is the maximum over all months, including future ones: minor leakage, used only in evidence text.

### 3.3 Dataset inventory and roles [V for names and the h5001 counts; R for roles]

| Datasets | Seeds and options | Size | Role and status |
|---|---|---|---|
| `team_v1` | the approved workbook | 120 customers | Development and demo; looked at many times |
| `team_gen_dev`, `team_gen_holdout`, `team_gen_holdout2` | generator v1 | n/a | Phase 3 development and holdouts; seen |
| `team_bench_s1001`–`s1010` | generator v1 | 1,480 customers (640 declining, 680 healthy, 160 S09/S14) | Phase A benchmark; used as the regression check in every later protocol |
| `team_v2_dev`, `team_v2_dev_high`, `team_v2_h3001`–`h3004`, `team_v2_h4001`–`h4004` | v2, not extended | 1,000 each | Seen in Phases C and D; not clean |
| `team_v2x_dev1`–`dev3` | 2101–2103, `--extended` (dev3 high noise) | 3,000 | **Tuning set** of the detection loop; research discovery set; J1 model training data |
| **`team_v2x_h5001`–`h5004`** | **5001–5004, `--extended`** (h5004 high noise) | **4,000** | **The detection-loop holdout** (section 6) |
| `team_v2x_r7001`, `r7002` | v2 extended | 2,000 | Research confirmation; scored in the research study |
| `team_v2s_dev1`, `dev2`, `team_v2s_c1`–`c3` | `--extended --stress` (c1–c3 seeds 8501–8503, c3 high noise) | 1,000 each | Early-detection implementation: development and confirmation; c1–c3 scored once for candidate A |
| `team_v2x_n1`, `n2` | v2 extended | 1,000 each | Not scored in `early_detection_impl`; **scored afterwards** in Radar comparison report 03 (Result 2), and `n1` used for a J1 dry run |
| `team_v2x_j1`–`j3` | 9101–9103 | 3,000 | J1 holdouts, scored once |
| `team_v2x_j4`–`j9` | 9104–9109 | 6,000 | J1b holdouts, scored once (results in `deliverables/radar_integration/09_J1b_Results.md`, on `main` since 21 Dec 2026) |
| `team_demo_workspace`, `live_runs`, `dev`, `holdout` | n/a | n/a | Demo workspace, decision logs, weekly-path dev and holdout |

`team_v2x_h5001` [V]: 1,000 customers, 3,362 products, 24,000 customer-months, 5,691 events, 20,607 label rows. Validation status "warn": 34 checks, 0 failures, 2 warnings.

### 3.4 Regenerating data on a fresh clone [A: commands come from the reports and the CLI; I did not regenerate in this session]
```
python -m washeej.sim.team_generator_v2 team_v2x_h5001 --seed 5001 --extended    # h5002 5002, h5003 5003
python -m washeej.sim.team_generator_v2 team_v2x_h5004 --seed 5004 --extended --noise high
python -m washeej.sim.team_generator_v2 team_v2x_dev1 --seed 2101 --extended     # dev2 2102, dev3 2103 --noise high
```
After regenerating, compare `meta/source_manifest.json` → `source_sha256` with the values on this machine to confirm byte-identical output. For h5001 the value is `0cad7c4b213479fed735035ca882d911150e04e0e3c42c702a0c332425ce8717` [V]. Generator v1 datasets and `team_bench_*` have their own commands in `deliverables/phase_a/` and `docs/`; these were not checked [U].

---

## 4. Leading indicators

### 4.1 Implemented as triggers [V]
- **Alert** (core measures, shortfall of at least 15% on both baselines, 2 of 3 months below range): money in, payroll amount, card sales (POS + e-commerce).
- **Alert:** a regularly used product stopped (product dormancy or closure events).
- **Watch only:**
  - average balance and digital logins at a shortfall of at least 25%;
  - single-channel POS and e-commerce;
  - interaction signals (only an "exit or offer" note can open a watch [R]);
  - a service signal (failed transactions at least 2.5× the usual level in two consecutive months, `monthly.py` around line 300).

### 4.2 Implemented as evidence only (they shape diagnosis and concern, but never open a case on their own) [V]
- payroll headcount (`payroll_employees_now`);
- transfers to the customer's own accounts at other banks;
- inflow versus outflow;
- distress (dpd, utilisation);
- engagement;
- service complaints and failed transactions;
- financing outstanding and products closed in 6 months;
- card-sales channel shift;
- sector comparison, Hijri and calendar events, persistence, data coverage;
- Arabic RM notes and messages through a rule-based reader (`washeej/team/arabic.py`: intents, negation, denial, fee context, renewal cues).

Two features added in the detection loop [R]:
- **Renewal notes** (iteration 2): a renewal note removes a facility's closure and repayment evidence and counts against a move.
- **Materiality floors** (iteration 3): a payroll drop of at least 2 employees, at least 3 usual users, and the transfers floor applied to the increase rather than the level.

### 4.3 Partly implemented [V/R]
- **Hybrid Arabic reader** (`washeej/team/arabic_hybrid.py`, `WASHEEJ_ARABIC_READER=hybrid`): the rules plus the local model for risky or uncued notes.
  - Built and measured, **not the default**.
  - Phase E: it finds about twice as many move notes and doubles false warnings [R].
- **Opt-in `--stress` generator flag:** an evaluation asset only.

### 4.4 Tested and rejected [R] (research report §3, implementation results)
- Volume-based signals:
  - H1 diffuse decline flags 84 to 88% of healthy customers;
  - H1b (diffuse, mostly non-money), H3 sustained slide, H8 balance before money and H10 transfers to own accounts ×2 were also rejected.
- H2 volatility and H4 engagement before money.
- H5 service, as specified.
- Combinations C1 and C2.
- "Unexplained decline" REVIEW: no severity setting gives useful recall at an acceptable volume.
- **Candidate A**, a REVIEW tier from one high-specificity sign (X1 payroll headcount, X2 complaints, X3 risk or price note, X4 any of them, X5 no notes):
  - failed on the stress confirmation sets;
  - X4 review volume 27.4% against the 3% limit;
  - E1 broke the notes signal and E2 broke the payroll signal.
- **Candidate B**, reassessment inside the suppression window:
  - failed rule 4 (healthy +0.4 points, limit +0.2);
  - patch kept in `deliverables/early_detection_impl/rejected/B_reassess_on_specific.patch`.
- **Supervised model as a trigger** (Radar's model family under D1):
  - J1 joint tier failed 3 of 5 conditions;
  - J1b ungated second trigger failed 3 of 5 and flags 83% of seasonal customers when time-disjoint.

### 4.5 Untestable on the current generator [R]
Counterparty diversity, payment timing and regularity, transaction frequency and average ticket, volatility changes, late feeds.

---

## 5. Benchmark methodology and metrics

### 5.1 Methodology (preregistered in `deliverables/detection_loop/00_Protocol.md`; implemented in `eval/loop_eval.py`) [V]
- Monthly data. A warning for data month m is available at the end of month m.
- **Valid window:** onset-6 to onset+2. Earlier warnings count as `too_early`.
- **pre90:** a warning in onset-3 to onset-1 (the predictive metric). **pre6:** onset-6 to onset-1.
- **w30:** through the onset month. **w60:** through onset+1. **w90:** through onset+2. All cumulative.
- **False-positive rate:** the share of healthy customers with a warning at any time in 24 months.
- **Measured precision:** on the dataset's own 8% declining share.
- **Estimated precision at 5% prevalence:** `R·p / (R·p + F·(1−p))`. Hypothetical.
- **Lead time:** months from the first valid warning to onset.
- **Groups (v2):** declining S01–S08, S15, S16; healthy S10–S13, L01–L15; S09 and S14 reported apart.
- **Operating points:** warning (early_warning or high_priority), the primary point; any RM case (monitor and above); high priority only.
- **Baselines on identical data:** money in −20%; all four simple RM rules; the detector against the previous six months (`eval/benchmark.py`).
- **Command:** `python -m eval.loop_eval run --datasets team_v2x_h5001 team_v2x_h5002 team_v2x_h5003 team_v2x_h5004 --tag <tag> --groups v2`. Output goes to `data/processed/analysis_results/detection_loop/`.

### 5.2 Headline numbers: untouched holdout `team_v2x_h5001`–`h5004`, final code `6575402` [R: `01_Final_Report.md` §D; the research report re-derived the main ones exactly]

320 declining, 3,560 healthy, 120 distress or recovery; 95% intervals in brackets.

| Metric (warning tier) | Value | Target |
|---|---:|---:|
| Pre-onset recall (pre90) | **33.1%** (28.2–38.5); 106 of 320 | none set |
| Recall w30 / w60 / w90 | **49.7% / 55.6% / 59.7%** (w90 54.2–64.9); w90 = 191 of 320 | 60 / 70 / 80%; **not met** |
| False-positive rate | **1.71%** (1.34–2.19); 61 of 3,560 | ≤1%; **not met** |
| Measured precision | **54.5%** (49.5–59.3) | reported |
| Estimated precision at 5% prevalence | 64.7% | ≥80%; not met |
| Median lead (first warning to onset, when before) | **1.0 month** (pre-loop code: 2.0) | no regression; **regressed** |
| Median first visible change to first warning | 3.0 months | unchanged |
| **F1** | **not computed anywhere in the repository** [V by search of the reports]. The harmonic mean of 54.5% and 59.7% is 57.0%, but the two use different definitions (precision counts any warning over 24 months; recall uses the window), so treat 57.0% as indicative only [A] | n/a |

Other operating points on the holdout [R]:
- **High priority only:** w90 13.8%, false positives 0.11% (4 of 3,560).
- **Any RM case:** w90 78.4%, false positives 12.2%, measured precision 33.2%.

Simple rules, same data [R]:

| System | w90 recall | Healthy flagged | Precision |
|---|---:|---:|---:|
| Money in −20% | 75.3% | 70.1% | 9.4% |
| All four rules | 89.4% | 73.1% | 10.1% |
| Detector against the previous six months | 80.3% | 66.5% | 10.1% |

By scenario, warning tier, w90 / pre-onset [R]:

| Scenario | w90 | Pre-onset |
|---|---:|---:|
| S08 management change | 96.9% | 87.5% |
| S16 payroll move + price | 95.8% | 66.7% |
| S01 payroll migration | 91.7% | 55.6% |
| S15 distress + leakage | 87.5% | 54.2% |
| S02 liquidity leakage | 69.4% | 44.4% |
| S03 collections diversion | 52.8% | 30.6% |
| S04 refinancing | 41.7% | 0% |
| S06 price sensitivity | 34.4% | 0% |
| S05 service dissatisfaction | 25.0% | 6.2% |
| S07 silent withdrawal | 15.6% | 0% |

### 5.3 The same warning tier measured later on other fresh data [R] (each from a different dataset mix; do not pool)
| Data | Pre-onset | Healthy flagged |
|---|---:|---:|
| Stress confirmation `team_v2s_c1`–`c3` (realistic notes and healthy contraction) | 29.6% | 3.2% |
| J1 holdouts `j1`–`j3` | 22.9% | 1.4% (precision 0.77, median lead 1.0 month) |
| J1b holdouts `j4`–`j9` (only 51 declining qualify) | 27.5% | 1.1% |

### 5.4 Older figures (do not mix with the above) [R]
- **Phase A benchmark** (generator v1, 1,480 customers): warning w90 70.3% (reconciled; Phase A had reported 72.3% using a longer window), 0 of 680 healthy flagged. This data was too calm: no healthy product closures.
- **Weekly ledger path holdout** (phase 7, commit `a78439c`): alert tier precision 0.907, recall 0.831, false-alert rate 3.5%; diagnosis 56.5% correct on corroborated alerts. A different data model, kept for the record only.

---

## 6. The 4,000-customer holdout: creation and use

- **Created [R, consistent with V]:**
  - `team_v2x_h5001`, `h5002`, `h5003` (moderate noise) and `h5004` (high noise), seeds 5001–5004, generator v2 with `--extended`, 1,000 customers each.
  - Generated **before iteration 1** of the detection loop (protocol `ed0ad40`). 4,000 customers: 320 declining, 3,560 healthy, 120 S09 or S14.
- **Scored [R]:**
  - Once with the final loop code (`6575402`; detection-side hash `82beb9b0…1306` recorded in the protocol's freeze note).
  - Once with the pre-loop code (`ed0ad40`, separate worktree) for a paired comparison.
  - The freeze note was committed before scoring (`5bfd59d`), the results after (`b327586`).
- **Used for tuning? Not for threshold or rule tuning** [R]. The loop tuned only on `team_v2x_dev1`–`dev3`.
- **But it is no longer pristine** [R and A]:
  - The early-detection research (`3b291bd`) re-scored it to re-verify the baseline and studied the **missed cases** in detail: per-customer reasons, high-specificity signs, examples `CL-21010`, `CL-21384`, `CL-21633`.
  - No hypothesis was selected on it, but its failure analysis shaped the research narrative and the candidates that were later tested elsewhere.
  - **Treat it as "seen" for any new design work.** Use new seeds for any future headline claim.
- J1, J1b and the stress experiments did not use it [R].

---

## 7. Models, rules, thresholds and evaluation scripts

- **No trained model is in the product** [V]. All detection, diagnosis and concern logic is rule-based. The only model in the product path is the optional local LLM (`qwen3:8b`), which words the report. In local mode it also chooses which tools to read; the verdict stays deterministic.
- **Supervised scoring was tested twice and not adopted** [R] (J1, J1b; Radar's LightGBM and logistic family under amendment D1). Scripts: `tools/radar_compare/` (`j1/` on `main`, `j1b/` on `main` since 21 Dec 2026).
- **Thresholds** [V]: see 1.2. Diagnosis tau and delta are in `washeej/diagnose.py`. The concern rules are the `RULES` list in `washeej/team/concern.py`. The weekly path has its own `DetectConfig` (8-week window, 6 breaches, mean z ≤ −1.5, 15%; `docs/DETECTION.md`).
- **Evaluation scripts (`eval/`) [V for existence]:**

| Script | Purpose |
|---|---|
| `loop_eval.py` | The preregistered loop metrics (current headline) |
| `benchmark.py`, `benchmark_v2.py` | Simple rules and detector-only baselines; Phase A |
| `team_eval.py` | Monthly pipeline on team datasets |
| `research_early.py` | Research study: `build`, `missed`, `hypotheses` |
| `early_signs.py`, `impl_early.py` | Candidates A and B |
| `detection_eval.py`, `diagnosis_eval.py`, `workflow_eval.py`, `phase3_eval.py` | Weekly and phase-3 evaluation |
| `llm_eval.py`, `build_llm_cases.py`, `build_team_llm_cases.py` | Local-model evaluation |
| `arabic_eval.py`, `arabic_hybrid_eval.py` | Arabic reader |
| `offline_demo.py`, `offline_e2e.py` | Network-off runs |
| `realism.py`, `phase_d_*.py`, `team_demo.py`, `blind_pack.py`, `lab.py` | Realism checks, Phase D, demo, blind-review pack, `/api/lab` |

- **Tests:** 31 `test_*.py` files in `tests/`. The result of the full run is in section 13.

---

## 8. Known weaknesses, failed experiments, bugs and limits

**Product weaknesses (measured) [R]**
1. **Early detection is weak.** Pre-onset recall is about 33%, the median lead is 1 month, and 213 of 320 holdout decliners got no warning before onset.
2. **Quiet exits are missed:** S05, S06 and S07 at the warning tier reach 25%, 34% and 16% by 90 days. They usually end "inconclusive": 115 of 213 pre-onset misses were inconclusive cases.
3. **Refinancing** (S04): 0% before onset.
4. **False-positive rate 1.7%** (target ≤1%). Remaining sources: cost-cutting layoffs, renewals without a note, ordinary customers.
5. **The 3-month suppression** blocks reassessment when a stronger sign appears later. The fix, candidate B, failed its rule.
6. **Abrupt deterioration** is invisible before onset (report 03).
7. **The Arabic reader is rule-based and brittle.** The hybrid reader doubles false warnings.

**Methodology limits [R]**
- The generator, the look-alikes, the Arabic notes and the reader's lexicon were all written by the same team, so every specificity estimate is optimistic.
- No independent or blind review has been run. Two packs are ready, both replaced on 25 Dec 2026 (section 15.2, item 6).
- No real corporate banking data and no bank-provided outcome label exist.

**Failed experiments, all reverted or not built:**
- Loop iteration 1: `deliverables/detection_loop/rejected/`.
- Candidates A and B: `deliverables/early_detection_impl/`.
- Unexplained-decline REVIEW: research report §3d.
- J1 and J1b.
- The hybrid Arabic reader as default (Phase E).
- Phase D items: `deliverables/phase_d/`.

**Bugs and discrepancies on record [R unless marked]**
- J1b raw output header says "j4-j6, from 2026-01"; the code actually ran j4–j9 from 2026-04 (noted in `09_J1b_Results.md`).
- The X1 sign reconstruction is 4 points below the research figure on the discovery set (`early_detection_impl/01_Results.md`).
- Weekly path: models are fitted once, not refitted; sparse-history customers raise no alerts; the salary-day feature (27th) is an assumption (`docs/DETECTION.md` §5).
- Legacy scripts in `code/analysis/`, `code/presentation/` and `code/video/` use hard-coded `/home/claude/...` paths and must not be edited in place.
- [V] Local auto-memory still says UI v3 is opt-in and unmerged; that is out of date (it is now the default on `main`).
- [U] No open bug list beyond these was found. I did not audit the code for new bugs in this session.

---

## 9. Investigation agent, evidence gate and integration [V for code; R for measurements]

- **One investigation agent** (`washeej/agent.py`). Template mode is the default.
  - Local mode needs Ollama on `127.0.0.1:11434` with `qwen3:8b` (Apache-2.0, Q4_K_M, non-thinking).
  - Seasonal verdicts close without a model call.
  - After a gate failure: one re-ask, then a downgrade to INCONCLUSIVE.
  - A backend failure falls back to the template report.
- **Where it runs:**
  - The live engine calls `investigate(..., mode="template")` for every case (`engine.py:231`).
  - The API endpoint `POST /api/cases/{case_id}/local_report` runs the local model on demand (`server.py:388`).
- **Local-model evaluation [R]** on 18 synthetic cases (`docs/LOCAL_MODELS.md`): 100% schema-valid, 100% gate pass after one re-ask (94% first try), 0 ungrounded numbers, median 16.6 s.
  - Phase E network-off demo: the model rewording a case passed the gate in 27 s.
  - Prompt v2 removes the customer ID from what the model sees.
- **Evidence gate:** `washeej/gate.py`, 7 checks (section 1.2). It is never bypassed, including for the demo.
- **Egress guard:** `washeej/runtime.py`, enabled by `WASHEEJ_OFFLINE=1`. It guards this Python process only. Shown on the "Where this runs" page.
- **Auth:** `washeej/api/auth.py`.
  - scrypt hashes, a signed HttpOnly SameSite=Lax cookie, a rate limit of 5 attempts per 5 minutes;
  - demo session only with `WASHEEJ_DEMO=1`;
  - off unless `WASHEEJ_AUTH=on`;
  - add a user with `python -m washeej.api.auth add <email>`.
- **Corporate Radar** (a teammate's supervised app): audited, compared on the same data, and **not integrated**. No code was copied (decision D4 skipped). Reports in `deliverables/radar_integration/`.

---

## 10. Decisions and constraints (binding unless the user changes them)

From `CLAUDE.md` [V]:
- Synthetic data is always labelled as synthetic.
- The LLM never produces a number; the gate enforces this.
- **One** investigation agent; no multi-agent product.
- INCONCLUSIVE is valid.
- A human decides; actions come only from the fixed playbook; no automatic client contact.
- Simulator and detector stay separate: product code never reads `hidden/`.
- Always report the lag-52 and Gregorian-only baselines.
- No ROI claims and no claim of global novelty.
- Local open-weight model only: no cloud model APIs (17 Nov). No deep learning. The demo must run offline.
- Arabic style: no en-dash ranges ("من X إلى Y"); write "%15".

**Amendment D1** (approved 21 Nov) [V]: an optional, flag-gated supervised signal may be trained offline on historical outcomes only. The label-free path must stay byte-identical with the flag off. It is currently unused because the model was shelved after J1 and J1b.

**Session decisions** [V from this session's record]:
- Strategy C (selective integration) chosen.
- D2 (external LLM), D3 (distress handling) and D4 (reuse of Radar code) were **skipped by the user**.
- UI v3 made the default and merged into `main`.
- For the demo videos: Microsoft neural voices (Hamed and Andrew via edge-tts), the app's purple palette, McKinsey 2026 plus GASTAT 2024 figures, music removed at the user's request.

**Process rules used throughout** [V]:
- A preregistered protocol is committed before any new data is generated or scored.
- One attempt per idea; no retuning after seeing results; rejected patches are kept in `rejected/`.
- Nothing is pushed unless the user asks.

---

## 11. Done versus remaining

**Done [V/R]:**
- The monthly product: detection, 11 checks, 8 explanations, concern levels, playbook, gate, local model, live engine, API, UI v3 with auth and walkthrough.
- Bilingual Arabic and English for the UI and the RM report (`washeej/i18n.py`).
- Offline demo and egress guard.
- Detection loop with an untouched-holdout result.
- Early-detection research, then implementation tests (both negative).
- Radar audit and comparison; J1 and J1b (negative).
- Demo videos: final Arabic and English MP4s in `deliverables/demo_video/`. MP4s are not tracked in Git; rebuild with `deliverables/demo_video/tools/build_mix.py` and Remotion (`03_Production_Notes.md`).

**Remaining or open (24 Nov; the current list is in section 15):**
1. **Push decision:** `main` is 3 commits ahead of `origin/main`; `demo-video` and `j1b-model-second-trigger` are unmerged. Nothing pushes without the user's instruction.
2. **Untracked research outputs** (19 files): commit them, ignore them, or delete them. The user decides.
3. **Blind review by people outside the team** (E6). Never run; recommended by every report.
4. **Independent Arabic labels and notes** (Phase E, E3). Not done.
5. Generator extensions the research asked for: E3 payer-level data, E4 quiet exits with a partial footprint, E5 late feeds. Not built.
6. Native-speaker review of the Arabic UI wording. Pending since 21 Nov.
7. The weekly-path open issues (`docs/DETECTION.md` §5) and the per-sector Hijri retest on the remaining 13 sectors. Old, low priority.
8. Update `IMPLEMENTATION_STATUS.md` and the auto-memory, which are out of date.

---

## 12. Recommended next steps for the new session

**Before the round-2 onsite (28–30 Nov), in this order:**
1. **Do not change the detection engine.** Every improvement attempt so far failed a preregistered rule. A late change cannot be validated in four days.
2. **Get the user's decision on git:** push `main`; merge or keep `demo-video`; keep `j1b-model-second-trigger` unmerged as a record or merge it as documentation. Run `git status` and `git log --oneline -5` first.
3. **Smoke-test the demo:**
   - Start with `python -m washeej.demo` (port 8601).
   - Run the template path and, if Ollama with `qwen3:8b` is running, one `local_report`.
   - Run `python -m eval.offline_demo`, which is the network-off check.
   - Run the full test suite (section 13).
4. **Prepare the honest claims** from `01_Final_Report.md` §H. Present the tiers as a funnel:
   - high priority: 0.11% false alarms, 14% of decliners;
   - warning: 1.7% false alarms, about 60% within 90 days, 33% before onset;
   - any RM case: 12% false alarms, 78% within 90 days.

   Do **not** claim prediction of attrition, recall superior to simple rules, or any STC figure.
5. If there is time, **run the blind review** with the pack in `deliverables/phase_c/blind_review/`. It is the single most credible improvement and needs no code change.

**After the hackathon (only with a new preregistered protocol and fresh seeds):**
- Extend the generator for E3, E4 and E5 before testing any new early signal. More rules on the current generator are not supported by the evidence.
- Revisit the supervised signal only with labelled same-population history. The untested idea is a seasonal-check-only gate (J1b report, "Not tested").
- Re-baseline on brand-new holdout seeds. The h5001–h5004 holdout has been looked at in detail.

---

## 13. Verification run for this handoff

- `git` state, file paths, module docstrings, thresholds, environment variables, dataset folders, the h5001 manifest and `.gitignore`: read on 24 Nov 2026 [V].
- Experiment numbers: copied from the committed reports named in each section [R]. None was re-run except where noted.
- Full test suite: `.venv/Scripts/python -m pytest -q -x -p no:cacheprovider`, run on branch `demo-video` at `be90529` on 24 Nov 2026 [V]. **292 tests passed, 0 failed, exit code 0.** The quiet output printed no timing summary line.

---

## 14. Program Phase 7 (detection), added 28 Nov 2026

**Result in one line:** no candidate earned a place in the product. Today's engine is kept for early warning and for detection after onset. All figures are synthetic and generator-only: no domain reviewer and no pilot data were available (decisions D-6 and D-7 in `13_Architecture_Review.md` §9).

### 14.1 Where it is [V]

| Item | Value |
|---|---|
| Branch | `washeej-next-phases`, pushed to `origin` up to `dd58838` (28 Nov 2026, on the user's instruction). `main` and the default branch are unchanged |
| Protocol (approved, pre-registered) | `deliverables/data_intelligence/20_Phase7_Protocol.md` |
| Development results | `21_Phase7_Development_Results.md` (`python -m eval.p7_report`) |
| Frozen candidate | `22_Phase7_frozen_C4.json` (frozen before any validation data were read) |
| Validation (version 1 of 3) | `23_Phase7_Validation_Results.md` (`eval/p7_validate.py`) |
| Sealed test | `24_Phase7_Sealed_Test_Results.md` and `24_Phase7_sealed_fingerprint.json` (`eval/p7_sealed.py`) |
| Data | Generator v4 (frozen, `17_Generator_v4_Freeze.md`). Datasets `p6v4_{bank}_{regime}_{split}{i}` in `data/processed/synthetic/`; first-release copies `p7fr_*`. Seeds: development 81001–3, validation 82001–3, test 83001–4. Banks A–D, plus bank E (unseen layout) in the test split only |
| Result JSON (not in git; the once-only files stay local by the user's decision, 25 Dec 2026) | `data/processed/analysis_results/data_intelligence/p7_dev.json`, `p7_weekly.json`, `p7_validation.json`, `p7_sealed.json`, plus the two `*_baselines.json` files |

### 14.2 Setup [R: protocol 20]

- **Two questions.**
  - E1: early warning, 7, 30, 60 and 90 days before onset.
  - E2: detection within 60 days after onset.
- **Every candidate is added to today's engine (S0).** Its threshold keeps the stress-set false-positive rate (healthy and recovering customers) within S0 + 0.5 points in each bank.
- **The central regime decides, with banks A–D pooled.** Pass rules:
  - a gain of at least 2 points (E1) or 3 points (E2), with the 95% interval above 0;
  - the false-positive rule holds in every bank;
  - at least half the gain is kept without the whole-payer indicators.
- **Data rule.** Every system reads first-release data. Bank B is assessed on day 6, all other banks on day 1.

### 14.3 Findings [V: produced in this session from the documents above]

**E1, early warning:** no candidate met the rules on development.
- Candidates tested: C1 logistic, C3 boosting and C2 hazard (calibration only).
- Gains were 0 to 0.3 points at every horizon.
- Today's engine's 60-day early recall is below its chance level in banks B, C and D.
- The weekly track (W1, h = 7) added 2 to 4 decliners per bank. It had no pre-registered rule, so it was reported only.

**E2, detection after onset:** C4 (an add-on logistic model on event data) passed development and validation, then **failed the sealed test**.

| Stage | Detected within 60 days, S0 → S0 + C4 (central, A–D) | False-positive rule |
|---|---|---|
| Development | 525 → 580 of 1,620 (+3.4 pts [2.6, 4.4]) | met |
| Validation | 538 → 603 of 1,620 (+4.0 pts [3.2, 5.1]) | met. Bank A was +0.494 pts, one customer under the limit |
| Sealed test | 712 → 791 of 2,160 (+3.7 pts [2.9, 4.5]) | **not met**. Bank A +0.556 pts (3 customers over the limit), bank B +0.625 pts (7 over) |

- **Sealed test, other rules.** The gain rule and the ablation rule were met. The form without whole-payer indicators also fails in bank B.
- **Bank E.** Scored with bank A's frozen C4 and reported apart: +0.587 pts, also over the limit.
- **Why it failed.** Each threshold sat exactly at the limit on development data, so each bank's false-positive rule was close to a coin flip on new seeds, and all four banks had to hold. Docs 21 and 23 flagged this in advance.

**Baselines (lag-12, the monthly analogue of lag-52; level-6; RM rules; Gregorian-only):** reported in docs 21, 23 and 24.
- They detect more decliners after onset than S0 + C4. They do it by warning 76% to 99.6% of stress-set customers, against 19% to 59% for S0 + C4.
- None beats its own chance level at early warning.

**Bank E mapping (unseen layout):**
- The automatic mapper recognised 0 of 8 fields: it sent 2 to a person and left 6 unmapped.
- After a person's answers, money in matched the monthly table in every customer-month.

**Data checks:**
- The loader reported "warn" for all 60 test datasets and failed none.
- The warnings match validation, plus one new to the test split: event dates inside the data window.

### 14.4 Rules for the next session

- **Never rerun the once-only scores.** That means `p7_validate validate` and `p7_sealed score`. Both refuse to run again.
- **The test seeds 83001–83004 are used up.**
- **No after-the-fact fixes.** A loosened threshold, keeping only the form without whole-payer indicators, or dropping bank B would each be chosen after seeing the sealed result. None of them counts as a fix.
- **Any new attempt** needs a new protocol, fresh seeds and the user's approval. Program Phase 8 was not started.
- **Integration, even after a future pass,** would need all of these:
  - event-level data from the bank;
  - an event-level evidence tool;
  - the evidence gate and human review kept;
  - no probability on the RM screen (D-2);
  - the user's approval.
- **Running the engine.** Scoring the engine on new datasets needs at most 3 workers on this machine: 6 ran out of memory. The 60 test datasets took about 5 hours.

---

## 15. Current state and open items, 26 Dec 2026

### 15.1 Git state [V]

Every local branch is on GitHub (`origin`); none has unpushed commits.

| Branch | Head | What it holds |
|---|---|---|
| `main` | `b301f02` plus this update | Default branch: the post-hackathon program (merged 20 Dec), J1b (merged 21 Dec) and the missing-source v2 record (docs `26`, `27`, `27a`, roadmap, fixtures; no v2 code), the Stage 4 to 8 result files and both review packs (25 Dec), and the digital engagement experiment (26 Dec, not passed) |
| `post-hackathon` | `f560c0a` | The program branch; merged into `main` |
| `demo-ui` | `5211836` | The branch the demo runs from |
| `missing-source-v2` | `ff02533` | Rule C2 behind `WASHEEJ_MISSING_V2` (off), its tests, the validation scripts, record and result summaries. Not merged: validation NO-GO |
| `demo-video` | `55770cd` | Remotion project, scripts, narration clips, font licence. Not merged; based on `521647b`. MP4s are not tracked |
| `washeej-next-phases`, `p8-agent`, `live-simulation`, `platform-evolution` | `c850193`, `e2f8b67`, `f5a6da4`, `5b6db31` | Older work branches |

Switches [V]: `deploy/run_local.py` sets `WASHEEJ_AGENT_S4=GE` (Stage 4 parts G and E; the user's decision of 16 Dec). `WASHEEJ_MODEL_E2` (on only when `V2G`) and `WASHEEJ_AGENT_P8` (on only when `D`) are off unless set. `WASHEEJ_MISSING_V2` exists only on `missing-source-v2`.

Full test suite [V]: run on 25 Dec on `demo-ui` (`a8f1506`): 1045 passed, 34 skipped, 1 failed. The failure was a Stage 4 test whose dataset is not in that folder; it now skips there (`d96edb7`) and passes in `WASHEEJ_PROGRAM`. Rerun the same day on `post-hackathon` (`9e447a7`) in `WASHEEJ_PROGRAM`, after the file review: 1086 passed, 5 skipped, 0 failed (43 minutes). Rerun on 26 Dec on `post-hackathon` (`f560c0a`), with the engagement experiment: 1107 passed, 5 skipped, 0 failed (43 minutes). The full suite has not been rerun on `demo-ui` since its first run.

### 15.2 Open items

1. **Failing test, fixed 25 Dec [V]:** `tests/test_s2_harness.py::test_frozen_model_scores_equal_a_refit_free_reload` aborted the whole Python process on Windows checkouts. With `core.autocrlf=true`, git wrote the 8 frozen LightGBM models (`deliverables/program_stage2/frozen/*.txt`) with CRLF line endings, which breaks the byte offsets in their `tree_sizes=` header; the model hash checks normalise line endings, so they did not notice. Fixed by `.gitattributes` (those 8 files always LF) and the guard test `tests/test_frozen_model_line_endings.py`, which stops a pytest run with a message instead (`87c0585`; on `main`, `post-hackathon` and `demo-ui`). A working copy checked out before the fix keeps its CRLF files until they are written again: done in `WASHEEJ_PLATFORM`; the `WASHEEJ_MSV2` copies were left as they are (v2 dropped). No change under `washeej/` or `eval/`.
2. **Arabic local-model report [R]:** avoid the "In Arabic" local-model button in a live demo. In a recheck on 20 Dec (Stage 4 parts G and E on), the 28 Nov symptoms no longer reached the screen: repeated statements and wrong-direction percentages were blocked. Drafts that pass can still state counter-evidence one-sidedly. A gate rule for it (G4) was tried on 20 Dec and reverted on 21 Dec by the user's decision; it stays a known limitation.
3. **Native-speaker review of the Arabic UI wording.** Pending since 21 Nov.
4. **Demo video [V]:** the narration clips on `demo-video` are Microsoft neural voices made with edge-tts. `deliverables/demo_video/03_Production_Notes.md` says to check Microsoft's terms before public release or to switch to the offline Piper voices. The branch was pushed on 25 Dec on the user's instruction with that check still open. The notes also still list a human listening pass.
5. **Untracked research outputs, settled 25 Dec [V]:** the user decided on all 806 untracked files.
   - In Git: 55 Stage 4 to 8 result files (`f7201b7`, on `main`) and 36 missing-source v2 summaries (`2be8d7b`, on `missing-source-v2`).
   - Local only, ignored by Git: case tables, logs, videos, the `handoff/` folder and the eight once-only Phase 4 and Phase 7 score files (decision P7, `docs/program/01_Roadmap.md`).
   - Deleted: 232 files (Phase 7 caches, duplicate videos, old renders, temporary audio).
   - The `backups/` folder beside the worktrees holds the only copies of the Phase 7 caches and second copies of the once-only results. It is on the same disk: do not delete it, and copy it to another drive.
   - `.gitignore` hides new files in `analysis_results/data_intelligence/` and new `.log` files in `analysis_results/`. To publish one, add a `!` line.
6. **Independent review [R]:** a banking-domain reviewer and pilot data are not available (D-6 and D-7, `deliverables/data_intelligence/13_Architecture_Review.md`). The blind review (E6) has not been run, so every result stays labelled synthetic and not reviewed by a banking expert.
   - Both review packs were replaced on 25 Dec: `deliverables/phase_c/blind_review/` (24 customers) and `deliverables/data_intelligence/p6_review_pack/` (40 customers). The first Phase C key was public on GitHub, and fixed seeds in public code could rebuild both keys. Nobody had reviewed either pack.
   - The new keys and seeds are only on the team's computer (`data/processed/analysis_results/blind_review/` in `WASHEEJ_PROGRAM`, and `backups/`). They cannot be rebuilt if lost. Never commit them.
   - Send a reviewer the page and the response sheet directly, not a link to the repository: the generator is public, so the charts could be matched to the labels.
7. **Independent Arabic labels and notes** (Phase E, E3). Not done.
8. **Generator [R]:** v4 (frozen 27 Nov, `deliverables/data_intelligence/15` to `17`) added payer-level migration and late or backfilled feeds. Quiet exits with a partial footprint (E4) were not added: v4 kept the v3.1 footprint regimes unchanged on purpose.
9. **Platform brief of 29 Nov [V]:**
   - **Digital engagement experiment: run on 26 Dec on synthetic development data, not passed.** Adding session records to the banking figures detected 537 of 1,260 decliners, against 534 without them (+0.24 points; 3 were needed). It ended there: no validation data, seeds 82013 to 82015 unused, nothing added to the product. The assumptions were not reviewed by a banker. Plan and report: `docs/platform/07_Engagement_Experiment_Protocol.md` and `08_Engagement_Experiment_Development_Result.md`.
   - **Model evaluation (Qwen3, HUMAIN-M3, LightGBM, Jev): not started** (`docs/platform/04_Status.md`).
10. **Missing-source handling [V]:** v2 failed validation item V4 and is dropped under its protocol (`docs/program/27_Missing_Source_V2_Protocol.md`). A new attempt needs a new protocol, fresh seeds and the user's approval. Seeds 72030–72036 are registered in `eval/msv2_seeds.py` and unused.
11. **Old, low priority:** the weekly-path open issues (`docs/DETECTION.md` §5) and the per-sector Hijri retest on the remaining 13 sectors.
12. **Stale document:** `IMPLEMENTATION_STATUS.md` describes the 17 Nov state. Since 25 Dec a note at its top says so.

Nothing is pushed or merged without the user's instruction.
