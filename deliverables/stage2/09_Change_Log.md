# 09: Stage 2 change log (20 Nov 2026)

**Status:** nothing is committed. Every change is in the working tree for team review.

## Originals left unchanged

- `Downloads/STC_Bank_Dataset_Template_فارغ.xlsx` and `Downloads/STC_Bank_Dataset_معبأ.xlsx`. They were never written to. Byte-identical copies are in `data/team/approved_v1/`, marked read-only, with `SHA256SUMS`. `tests/test_team_dataset.py` re-checks the hashes.
- `data/original/`, `data/external/` and every legacy script in `code/`.
- The weekly ledger pipeline:
  - simulator: `washeej/sim/generator.py`;
  - `baselines.py`, `pipeline.py`, `ingest/validate.py`, `metrics/panel.py`, `calendar.py`, `taxonomy.py`, `context.py`, `investigate.py`, `llm/backends.py`;
  - evidence and decision logic: the gate (`gate.py`), the playbook, the template report (`report.py`), `workflow.py` and `schemas.py`.
- The weekly `dev` dataset still loads in the app unchanged. A headless app test was run on `dev`, `team_v1` and `team_gen_dev`.

## Existing files modified (minimal, backward compatible)

| File | Change | Why |
|---|---|---|
| `washeej/tools.py` | `run_all` uses `ctx.tools` when the context brings its own tool registry (+3 lines) | lets the monthly tools plug into the same investigation without a second agent |
| `washeej/agent.py` | the tool list sent to the model comes from the context; monthly data is labelled `data_grain: month` in the brief | the same single agent investigates monthly cases; it is not told "weeks" for months |
| `washeej/diagnose.py` | persistence also reads `last_month_z` | monthly persistence evidence |
| `washeej/detect.py` | `breach_table` rolling sums ignore NaN outside the window instead of poisoning the series | a month not received is unknown, not zero. Weekly results are identical (that data has no NaN), and all 98 prior tests pass |
| `washeej/config.py` | the team hidden-file names are added to `HIDDEN_FILES` | the separation guard covers the new hidden folder |
| `tests/test_simulator_and_separation.py` | `load.py` and `validate.py` are declared as the only truth writers; the guard now also rejects `hidden/` path strings | the loader must split public from hidden; nothing else may touch hidden data |
| `app/app.py`, `app/i18n.py` | dataset selector (`?dataset=`), monthly chart (capped at the case month), Arabic interactions panel (RTL), outcome panel, monthly validation tab, sector names, "Month ending" | show the approved data in the existing RM workspace |

## New files

| Path | Purpose |
|---|---|
| `washeej/team/fieldmap.py` | bilingual field map, roles, category code lists, scenario catalogue |
| `washeej/team/load.py` | workbook → public / hidden / meta parquet; transformation manifest |
| `washeej/team/validate.py` | 34 checks covering integrity, coverage, units, products, label timing and leakage |
| `washeej/team/monthly.py` | monthly baselines (`level6`, `level6_sector`, `lag12`), product-stop, transfer-surge and interaction triggers, two-tier monthly detection that reuses `breach_table` |
| `washeej/team/tools.py` | 10 monthly evidence tools with the same `EvidenceItem` contract |
| `washeej/team/context.py` | `TeamContext`: the interface the agent and UI already read, plus point-in-time accessors |
| `washeej/team/arabic.py` | Arabic normalisation (original kept) and the intent / sentiment / other-bank classifier; local-LLM classifier |
| `washeej/team/outcome.py` | monthly outcome tracking (descriptive, never causal) |
| `washeej/sim/team_generator.py` | reproducible generator in the approved workbook format, with extensions S12–S14 and the `data_coverage` sheet |
| `eval/team_eval.py` | customer-level and month-level evaluation, baselines, the missing-data counterfactual |
| `eval/team_demo.py` | the end-to-end demo writer (A–F) |
| `eval/arabic_eval.py`, `eval/arabic/arabic_validation_v1.csv` | Arabic validation set (48 phrases), rules vs qwen3:8b |
| `tests/test_team_dataset.py` | 13 tests: originals unchanged, mapping complete, Arabic cases, reproducibility, no future leakage, missing ≠ zero, gate and distinctions end to end, outcome never reports unobserved months |
| `data/team/approved_v1/` | read-only copies and checksums of the approved workbooks |
| `deliverables/stage2/` | documents 01–09, the bilingual CSVs and screenshots |

Generated data (gitignored, rebuilt from the workbook or a seed) goes to `data/processed/synthetic/{team_v1, team_gen_dev, team_gen_holdout, _workbooks, team_demo_workspace}`. Results go to `data/processed/analysis_results/team/`.

## Decisions taken, and the reason for each

1. **No schema redesign.** The approved columns are used as they are. The only addition is a separate, versioned `data_coverage` sheet, in generated workbooks only.
2. **Monthly adapter rather than rewriting detection.** The existing persistent-breach rule, diagnosis, gate, agent, playbook and UI are reused unchanged in behaviour.
3. **No ML model trained on `decline_next_90d`.** The labels are rule-generated and there are few decline companies; a model would learn the generator (`07`).
4. **Design iterated on development data only.** `team_v1` and `team_gen_dev` were used while designing. `team_gen_holdout` was generated after the design was frozen and scored once.

## Not done, needs a decision

- **Commit.** Nothing is committed.
- **Proposals for the team, not applied:**
  - an independent re-labelling of the Arabic validation set by team members;
  - a team decision on whether `data_coverage` becomes part of the approved schema.
