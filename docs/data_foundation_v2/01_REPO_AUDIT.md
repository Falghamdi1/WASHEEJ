# 01 · Repository and existing-system audit

**Status:** PROPOSAL, Stage 1. Nothing in the implementation has been changed.
**Inspected:** commit `83287c2` (19 Nov 2026). The working tree is clean apart from the untracked `WASHEEJ_DATA_FOUNDATION_REVIEW.md`.
**Source of truth:** the code, not the docs. Where a document disagrees with the code, §6 lists it.

## 1. Architecture as built (Phases 0–7)

```
data/original (SAMA POS, real) ──► sim/seasonality.py ──► sim/generator.py (seed) ──► data/processed/synthetic/<ds>/
                                                                  │  visible: customers, accounts, product_holdings,
                                                                  │           facilities, balances, transactions_raw
                                                                  │  hidden:  scenarios_hidden, dq_injections_hidden, sim_params_hidden.json
                                                                  ▼
ingest/validate.py (dedup, reversal netting, quarantine) ──► clean/transactions.parquet + validation_report.json
                                                                  ▼
metrics/panel.py (DuckDB, weekly customer × measure) ──► clean/weekly_panel.parquet
                                                                  ▼
baselines.py (5 methods) ──► detect.py (persistent breach + dormancy, two tiers) ──► Alert (pydantic, in memory)
                                                                  ▼
tools.py (7 deterministic evidence tools) ──► diagnose.py (hypothesis scores, verdict rule) ──► Diagnosis
                                                                  ▼
agent.py (template | local qwen3:8b: tool selection → schema-constrained report) ──► gate.py ──► Report
                                                                  ▼
workflow.py (priority, weekly budgeted queue, recommendation context, DecisionLog jsonl, outcome_after) + playbook.py
                                                                  ▼
app/app.py (Streamlit, EN/AR): tabs "Workstation" (queue + case dossier), "Portfolio", "Validation"
eval/*.py — the only code that reads hidden labels, and only after prediction
```

## 2. Component status

| Component | Files | Status | Keep unchanged? |
|---|---|---|---|
| Synthetic ledger v1 | `washeej/sim/generator.py`, `sim/seasonality.py` | **Functional.** 400 customers, 4 years daily, 12 scenarios, injected defects | **Yes, frozen as v1.** v2 is built next to it |
| Canonical schema v1 | `washeej/schemas.py` `TABLES` | Functional, 6 tables | Yes. v2 adds tables; a v2→v1 adapter keeps this contract working |
| Taxonomy | `washeej/taxonomy.py` | Functional: 10 products, 16 flows, 6 measures | Extend through config; don't rewrite |
| Validation | `washeej/ingest/validate.py` + tests | Functional; tests prove every injected defect is removed | Keep; extend the rules for v2 |
| Weekly panel | `washeej/metrics/panel.py` | Functional; weekly grain only; **missing data becomes zero** | Keep for v1; v2 adds feature snapshots with coverage state |
| Baselines and detection | `baselines.py`, `detect.py`, `context.py` | Functional; frozen config (17 Nov) | **Yes. This is the v1 baseline the upgrade must beat** |
| Evidence tools | `washeej/tools.py` (7 tools) | Functional; they read precomputed context, not raw records | Keep; add record-level read tools (§5) |
| Diagnosis | `washeej/diagnose.py` | Functional; 4 verdicts; abstains as INCONCLUSIVE | Keep; add a finer `change_type` beside the verdict |
| Gate | `washeej/gate.py` | Functional; red-team hardened | Keep; extend to source-record references |
| Investigation agent | `washeej/agent.py`, `llm/backends.py` | Functional: 2 bounded LLM steps, gate re-ask, template fallback, loopback-only | **Keep. Improve, don't rebuild** (§5) |
| Workflow | `washeej/workflow.py`, `playbook.py` | Functional: priority, budgeted queue, decisions (jsonl), observed outcome after the action | Keep; persist as case/task/followup records |
| RM workstation | `app/app.py`, `app/i18n.py` | Functional: 3 tabs, bilingual | Keep; the 8 blueprint screens map onto it (02 §3) |
| Evaluation | `eval/detection_eval.py`, `diagnosis_eval.py`, `workflow_eval.py`, `llm_eval.py`, `offline_e2e.py` | Functional; v1 holdout run once at `a78439c` | Keep the v1 results frozen and reproducible |
| Illustrative series | `data/processed/synthetic_illustrative/` (A/B/C, 26 weeks) | Slides only; **not a modelling dataset** | Keep, labelled illustrative |
| Real reference data | `data/original/` (SAMA POS weekly, 270 rows, 2020-05-10 to 2025-07-06); `data/external/` (Berka, UCI) | Read-only | Unchanged |

## 3. How data flows today, and the dependencies that constrain v2

1. **Detection reads only `weekly_panel`** (5 decline measures in weekly SAR) plus product dormancy from transactions. Any v2 indicator must either feed this panel or add a new detector input next to it.
2. **Evidence tools read `DataContext`** (`context.py`): clean transactions, panel, predictions and holdings. They work on the v1 flow codes (`taxonomy.FLOWS`), so v2 data must map onto those codes for v1 tools to keep working. That mapping is the v2→v1 adapter.
3. **The agent never sees raw records.** It chooses among the 7 tools' **precomputed** evidence items, then writes a report. The gate checks every number against those evidence values.
4. **The UI reads `DataContext`, the investigation output and `DecisionLog`.** It needs v1 tables to exist.
5. **Hidden-label separation is enforced** by `config.HIDDEN_FILES` and `tests/test_separation.py`. v2 hidden files must be added to that list.

## 4. Verified results (re-checked against code and data, commit 83287c2)

| Figure (SYNTHETIC holdout, alert tier, n = 118 positives) | Value | How verified |
|---|---|---|
| Detected within 30 / 60 / 90 days of simulated change start | 1% / 31% / 59% | Re-ran the frozen `detect_tiered` (pooled_hijri + lag52) read-only, joining hidden labels after prediction |
| Median weeks from change start to first valid alert | 10.1 | Matches `synthetic_detection_holdout.json.txt` |
| Alerts triggered by collections_total | 78% (141 of 180) | Count of `trigger_measure` among alert-tier alerts |
| Detected before the simulated change was complete | 26% (41% with watch tier) | Alert week ends before `start_date + ramp_days` |

The repo has not changed since these were measured, so they still hold. They measure **delay after the change starts**. They do **not** measure lead time before an outcome, because v1 has no outcome date.

## 5. Investigation agent: what exists and what to improve

**What exists:**
- An agent with deterministic evidence tools and a constrained report.
- A gate that blocks numbers it cannot trace, phrases implying another bank, and verdict changes.
- Evidence for and against each verdict, with INCONCLUSIVE as an allowed answer.

**What is missing, compared with the blueprint (category 10, "every number matches a dated record"):**

| Gap | Proposed improvement (Stage 2, after approval) |
|---|---|
| The agent cannot fetch records; it only picks precomputed evidence | Add **read-only, parameterised tools over approved views**: `get_indicator_series(company, metric, as_of, weeks)`, `get_source_records(evidence_id, limit)`, `get_counterparty_changes(company, as_of)`, `get_coverage(company, as_of)`, `get_context_events(company, as_of)` (cases, incidents, company events). There is no free SQL and no code execution, and every call is bounded by `as_of` |
| Evidence has values but no row references | `evidence_items.source_record_ref` lists the contributing `event_id`s (or an aggregate key plus hash). The gate also checks that each cited evidence id resolves to records available at `as_of` |
| A single verdict field | Keep `verdict` (v1) and add `change_type` and `scope` (product / branch) from the v2 classification (03 §6) |
| Alternative explanations are implicit in the hypothesis scores | The report schema gains `alternative_explanations[]`, each with its evidence ids, plus `onset_at` and `affected_product` / `affected_branch` |

**What must not change:**
- The LLM never computes or changes a number.
- The 2-step bound and the template fallback stay.
- Inference stays loopback-only.

## 6. Discrepancies between docs and code

| Doc says | Repository shows | Action |
|---|---|---|
| `DATA_SOURCES.md` §3.1: "There is no synthetic client ledger yet" | A full v1 ledger generator exists (Phase 1, 17 Nov) | Update the doc in Stage 2 (doc-only) |
| `CLAUDE.md` / the Hijri test: payday = 27th assumption | The generator draws paydays from 25–28 and 1 | Keep; document it in the v2 assumptions register |
| The brief mentions an earlier "19-category" document | Not in the repo; the workbook supersedes it | Treat the workbook as the reference |
| The brief: "three illustrative series A/B/C" | Still present, plus the full v1 ledger | Both are labelled; only the ledger is a modelling dataset |
| Taxonomy: `GOVPAY` "Government and utility payments" | STC terms call these "Utility Payment using SADAD" and "Ministry of Interior Payment" | Rename the labels in v2 (codes kept) |
| LG / LC products are simulated | Not found in STC Bank's public business material | Keep in v1; exclude from the v2 default product catalogue (configurable) |
| Seed 303 "previously proposed" | **Not implemented anywhere** (`config.DATASETS` = dev 101, holdout 202) | Reserve 303 as the v2 final holdout (07 §4) |
| KAPSARC / SAMA licence | Still unchecked; the KAPSARC terms page returns 404 | Keep the repo private; don't redistribute the CSV (05) |

## 7. What should stay unchanged

- The v1 generator, datasets, frozen detector config, holdout outputs and the `a78439c` freeze record.
- The gate rules, the agent's two-step bound, template fallback and loopback-only inference.
- Hidden-label separation and its test.
- The existing UI tabs. New screens are additions.
