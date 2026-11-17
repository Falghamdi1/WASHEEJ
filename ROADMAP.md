# WASHEEJ — Prioritized implementation roadmap

Outstanding work and the phased plan for building Washeej in Claude Code with subagent orchestration.

Labels: **[F]** verified fact · **[D]** decision already made · **[P]** proposal written for the handover, not yet approved · **[A]** untested assumption · **[U]** unknown.
Section numbers (§) match the master handover in `docs/project_record/05_Handover_to_Claude_Code.md`.

## 8. Outstanding work

### 8.1 Must build for a complete working product
1. Simulator with hidden scenarios (F2).
2. Calendar features as a module (F3).
3. Baseline and expected range (F4).
4. Persistent-breach detector (F5).
5. Diagnosis scoring with INCONCLUSIVE (F6).
6. Evidence tools (F7).
7. Agent with template fallback (F7).
8. Gate (F8).
9. Report and playbook (F9, F10).
10. Streamlit RM workspace (F11).
11. Benchmark vs baselines (F14).
12. Scripted demo with clients A, B and C.

### 8.2 Should, if time allows
- Alert budget and ranking (F12).
- Feedback logging (F13).
- Scenario injection (F15).
- Schema adapter (F1).
- Per-sector Hijri retest: 4 of 17 sectors done 17 Nov; baseline needs fixing.
- Online Retail II method check: basic check done 17 Nov; detector-level check not done.
- FastAPI layer so a React front end can be added.

### 8.3 Do not build
- A multi-agent system or deep models.
- Real bank connectors or open-banking integration.
- A full Arabic UI.
- A chatbot interface.
- Automatic client messaging.
- An ROI calculator with invented numbers.
- Login and user management.

### 8.4 Shortest path to a working product [P]
One Python repo, Parquet data, Streamlit UI, a single agent module with a template fallback, and the benchmark script. The full demo runs offline when `LLM_MODE=template`.

## 10. Prioritized implementation roadmap for Claude Code [P]

Timing assumes you start the evening of 16 Nov. The bootcamp runs 18–20 Nov and the first submission is due 21 Nov. Each phase has an acceptance test; do not start the next phase until it passes.

### Orchestration principle
Use separate subagents for work that must stay independent, and give each one a contract file.

- **Simulator agent:** owns `washeej/sim/`. It writes the ledger and `scenarios_hidden.parquet`.
- **Modelling agent:** owns `washeej/features`, `baseline`, `detect` and `diagnose`. It is **not allowed to read** `scenarios_hidden.parquet` or `sim/params*`. This enforces the "simulator and detector separate" condition.
- **Agent/gate agent:** owns `washeej/agent`, `tools`, `gate` and `playbook`. It works against fixture JSON until the models are ready.
- **UI agent:** owns `app/`. It builds against fixture JSON.
- **Evaluator agent:** owns `eval/`. It is the only code that joins predictions with hidden labels, **after** prediction.
- **Reviewer agent** (fresh context): red-teams claims, labels and the gate before any demo.

### Phase 0 — Repo and contracts (about 1 h)
- Set up the structure (`washeej/`, `app/`, `eval/`, `tests/`, `data/`). `pyproject.toml` with pandas, numpy, pyarrow, duckdb, statsmodels, scikit-learn, hijridate, streamlit, anthropic, pydantic, pytest.
- Write the Pydantic models for Alert, EvidenceItem, Hypothesis, Report and PlaybookAction (TECHNICAL_ARCHITECTURE.md §4.4). Write the ledger schema (DATA_DICTIONARY.md §3.8). Add fixture JSON for clients A, B and C.
- **Accept when:** `pytest` passes on schema round-trips; fixtures validate.

### Phase 1 — Run in parallel (about 4–6 h)
- **1a Simulator (F2):**
  - 400 clients, 7 sectors, 4 years of daily data, all scenario types including `ambiguous_mixed`.
  - Seasonality calibrated from `data/original` using the `code/analysis/` feature definitions. **Give each client its sector's own calendar profile** (`pos_selected_sectors_weekly.csv`: Ramadan about −36% restaurants vs +50% clothing). Take the ledger's table structure from Berka (`data/external/berka_pkdd99/`, see `DATA_DICTIONARY.md`) and the share of declining clients from its measured base rate (about 8% of accounts with a ≥30% YoY inflow drop; synthetic, calibration only). Add monthly month-end and salary-week effects, and some noise-only clients: real customers are very noisy (UCI median monthly CV 1.72 for stable customers).
  - Hidden labels in a separate file; seed-controlled; a `sensitivity` knob.
  - Accept when: summary plots show Ramadan dips; per-scenario counts are correct; the modelling code cannot import the params.
- **1b Features, baseline, detection (F3–F5):**
  - Port the feature code from `code/analysis/hijri_test.py` into a module.
  - Per-client, per-flow regression with a prediction interval; persistent-breach detector.
  - Accept when: unit tests on synthetic toy series pass, and the lag-52 and Gregorian-only baselines are implemented behind the same interface.
- **1c Tools, gate, playbook (F7 tools, F8, F10):**
  - Pure-Python tools over DuckDB/Parquet.
  - Gate with the six checks; playbook table.
  - Accept when: gate tests pass, including a fabricated-number case (blocked), a missing-evidence fact (blocked) and a low-margin case (forced INCONCLUSIVE).
- **1d UI skeleton (F11):**
  - Streamlit pages: Portfolio, Alerts, Investigation, Benchmark.
  - Brand colours from PRODUCT_REQUIREMENTS.md §7.1; permanent synthetic banner.
  - Accept when: it renders all fixture cases.

### Phase 2 — Diagnosis and agent (about 3–4 h)
- Diagnosis scoring (F6) with τ/δ and calendar pre-check.
- Agent loop with tool use; `LLM_MODE=template` fallback that fills the report from the evidence deterministically.
- **Accept when:** the A/B/C fixtures produce Seasonal (no LLM call), Contraction and Deterioration; `ambiguous_mixed` produces INCONCLUSIVE; every report passes the gate in both LLM and template modes.

### Phase 3 — Integration and benchmark (about 2–3 h)
- End-to-end on the full synthetic ledger.
- `eval/run_benchmark.py` reports, per method (Washeej, lag-52, Gregorian-only):
  - detection precision and recall;
  - lead time;
  - false alerts inside and outside Ramadan/Eid;
  - correct-cause rate;
  - a confusion matrix over the 4 outcomes.
- Results are written with the label "synthetic benchmark".
- **Accept when:** numbers are reproducible from a seed, and cases where a baseline wins are reported, not hidden.

### Phase 4 — Demo hardening (about 2 h)
- Scripted demo path (PRODUCT_REQUIREMENTS.md §2.4); scenario injection (F15) if time allows; offline mode; cached LLM outputs for the demo clients.
- Reviewer-agent red team: synthetic labels, gate bypass attempts, wording of claims.
- **Accept when:** two clean end-to-end runs in offline mode, with no network.

### Phase 5 — Should-haves and polish (remaining time)
- Alert budget and ranking (F12), feedback log (F13), schema adapter (F1).
- Per-sector Hijri retest: **done for 4 sectors on 17 Nov** (`sector_hijri_test_output.txt`). Remaining: fix the weak regression baseline on sector series (try fitting from 2021 or a robust trend, compare with same-week-last-year), pull the other 13 sectors.
- Online Retail II detection check: **done on 17 Nov** (`retail_checks_output.txt`: customers with a >50% YoY fall in Jan–May 2011 stopped buying in Jun–Nov 2011 26% of the time vs 17% for flat customers, p = 0.006). Optional extension: run the persistent-breach detector from `code/` on that panel and report precision and lead time honestly.
- Update the decks' "what exists" slide (9) and the validation slide (10) with real benchmark outputs. Edit `code/presentation/strings.js` and rebuild.

### Before or at the bootcamp (non-code)
- Ask STC Bank mentors for a schema, a sample, or a review of the six signal families (audit condition 4).
- Recruit or confirm a finance/business teammate for signal review and the playbook.
