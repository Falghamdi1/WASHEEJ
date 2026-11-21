# WASHEEJ × Corporate Radar: Phase 1 audit (read-only)

**Data:** SYNTHETIC. Every figure below comes from fictional customers produced by generators the teams wrote. Nothing measures performance on STC Bank customers.
**Method:** Corporate Radar was unzipped into an isolated scratch folder and run in its own virtual environment on its own port with its own data directory. The WASHEEJ repository was not modified (the new branch `integration/corporate-radar` holds only these reports and comparison scripts). Claims were checked against code and by running both systems, not from READMEs.
**Status labels used in this report:** **[V]** implemented and verified (code read and run) · **[I]** implemented, insufficiently validated · **[P]** partially implemented · **[D]** documented but not verified in code · **[M]** missing.

## 1. What each system is

| | Corporate Radar (Ahmad) | WASHEEJ (ours) |
|---|---|---|
| Core question | **Who will start declining in the next 90 days?** (prediction) | **Why did this customer's activity change, and is it a real relationship decline?** (investigation) |
| Method | Supervised ML on 184 behavioural and text features, trained on the `decline_next_90d` labels in the file | Customer-specific baselines (sector- and calendar-aware), deterministic evidence tools, eight competing explanations, evidence gate |
| Labels | Used for training (time-split, 3-month gap). `scenario_id` trains a "pattern" classifier | Never read by the detector, diagnosis or agent. Joined only in `eval/` after prediction |
| Stack | FastAPI + SQLite, single-file vanilla JS SPA (Arabic only, RTL), LightGBM + scikit-learn | FastAPI + SSE, React 19/TypeScript/Vite SPA (Arabic and English), pandas/statsmodels, optional local Qwen3 8B |
| Size | about 250 KB Python, 108 KB JS, 1 test script | about 280 pytest tests, 14 phase deliverables, evaluation harnesses |
| Tests | `tests/test_leakage.py`: feature-leakage check only (ran it: passes at 2 cut-off months) | 280 tests, all passing on `main` |

## 2. Architecture and real data flow

### Corporate Radar (verified by reading each stage and running it)
```
 .xlsx upload ─► 1 read      sheets and roles detected from column codes (clients, snapshot, products, events, labels, alerts)
              ─► 2 validate  duplicates, orphans, negatives, gaps, contradictions: counted, then CLEANED (documented)
              ─► 3 features  184 features per (client, month), backward-looking matrices:
                             3/6-month change, vs peak, vs last year (yoy + "deseason"), vs sector median, slopes, streaks,
                             payroll coverage, self-transfer ratio, DPD, utilisation, pricing_index, text/event windows, 3 hand-built interactions
              ─► 4 NLP       TF-IDF (char 2-5 + word 1-2) + logistic regression: intent (16), topic, competitor mention, sentiment.
                             Trained on the file's own text labels if present, else on a bundled 15.5K-text corpus + 341 hand notes
              ─► 5 model     candidates (logit, GBM behaviour-only, blend, GBM full, GBM minus "grace") compared on validation PR-AUC;
                             alert threshold = max F0.5 on validation; critical = first ≥95% precision;
                             walk-forward: retrain each quarter on labels ≤ month-3; aux models: distress, scenario ("pattern"), 180-day early
              ─► 6 results   episodes (open at score ≥ threshold, close after 3 calm months; credit-distress track separate),
                             SHAP-based explanation + per-scenario narrative templates, calibration-based confidence, revenue at risk, c0..c3 horizon
 API: 19 routes (runs, SSE log, overview, alerts, clients, what-if, model, retrain/promote)   DB: SQLite (runs, stages, logs, models, alerts, feedback, audit, settings)
 UI : 5 pages (overview, alerts, clients, live processing, model performance), month time-travel bar, PDF per alert, RM feedback and controlled retrain, tour
```

### WASHEEJ (verified earlier in this project and re-checked in code for this audit)
```
 team workbook ─► load + field map (strict: unknown columns refused) ─► 34 validation checks (fail/warn, nothing silently cleaned)
   ─► monthly baselines (level6 + same-month sector deviation; lag-12 reported as a baseline only; not-received months are unknown, never zero)
   ─► detection rule (3-month window, ≥2 breaches, ≥15% material; core measures can ALERT, support measures can only WATCH; 3-month suppression)
   ─► product-stop, service and interaction events (Arabic note reader: lexicon + negation, cue words shown)
   ─► investigation: 11 deterministic evidence tools ─► 8 competing explanations ─► verdict + confidence (INCONCLUSIVE allowed; calendar pre-check closes seasonal cases)
   ─► concern assessment (rules R1-R7 → 6 levels) ─► template report ─► evidence gate (7 checks + a ten-question check) ─► RM decision (fixed playbook of 5 actions)
 optional: local Qwen3 8B (Ollama, loopback only) chooses which tools to read and rewords the report under a JSON schema; the gate re-checks; any failure → template
 API: 18 routes + SSE live engine   UI: React, two areas (Workstation, Where this runs), AR/EN, RTL/LTR, RM PDF in both languages
```

## 3. Findings that change the plan (verified)

1. **The two systems answer different questions and share the same input schema.** Radar's 120-company sample is the team workbook WASHEEJ already uses (120 clients, 2,880 monthly rows, 542 products, 535 events, same 11 scenarios). Radar's 2,000-company file is the same schema from Ahmad's own generator, plus three extras: a `pricing_index` column, three text-annotation columns on events, and two extra label columns.
2. **Radar's model is supervised on the file's labels; WASHEEJ's detector is label-free by design.** That is a real difference in method, not only in accuracy. On synthetic data labels are generator output, so a supervised model can learn generator artefacts (for example scenario eligibility from product holdings). On a bank's real history the labels would be real outcomes, which is where supervised learning is legitimate and valuable. **It does conflict with CLAUDE.md non-negotiable 6** (only `eval/` joins hidden labels) as Radar is written: it trains on `decline_next_90d`, trains a pattern classifier on `scenario_id`, and uses the file's decline-start dates at prediction time to stop alerting after onset (`confirmed`). Any adoption therefore needs an explicit rule change and a safe design (proposal, decision D1).
3. **Radar has no per-customer investigation.** Its "pattern" is a multiclass classifier of generator scenario codes trained on positives (accuracy 74% on 2,000 clients, 54% on the 120 sample, 28 positives), and its explanation is a template chosen by that class. There is no competing-hypothesis test, no counter-evidence, no INCONCLUSIVE verdict, no evidence gate. Its alert text does hedge ("closest pattern", the runner-up pattern, "not decided", a note that the change may be business weakness rather than a move), but the hedge comes from the classifier's probabilities and templates, not from testing alternatives against evidence.
4. **Radar's uncertainty handling is real but different:** an evaluation-level `inconclusive` flag (set on the 120 sample), a per-customer "insufficient evidence" state (under 9 months of history), calibration-based confidence per alert, and honest small-n markers per scenario. It does not abstain from a conclusion about why.
5. **Radar uses information WASHEEJ withholds on purpose:** product close reasons (`moved to competitor`) feed a feature; its `confirmed` flag uses the file's decline-start dates to stop alerting after onset. WASHEEJ treats close reasons as hidden answers (100% of "moved to competitor" closures are in decline scenarios). For a fair test Radar must be run without close reasons. This was done on the WASHEEJ-generator files (report 03, Result 2); on Radar's own file (Result 1) Radar kept close reasons, text labels and `pricing_index`, so that result favours Radar.
6. **Radar cleans dirty data; WASHEEJ refuses it.** Radar's 2,000-company file has planted defects. WASHEEJ's loader rejects unknown columns, and its validator marks the defective file `fail` (15 duplicate event ids, 12 duplicate customer-months, 5 orphan events, 9 unlabelled customers). Radar's documented cleaning stage is a good adapter in front of WASHEEJ's strict loader.
7. **Radar's feature-leakage claim holds** (its test passes). Its threshold-selection and time-split design is sound. What it does not control is generator overfitting, which is a data problem, not a code problem.
8. **WASHEEJ already has a provider abstraction** (`washeej/llm/backends.py`: Ollama and an OpenAI-compatible local endpoint), a loopback-only guard, refusal of cloud tags, and no API keys read. An external provider would reverse the decision recorded on 17 Nov 2026 ("no cloud model APIs").

## 4. Capability comparison

| Capability | Corporate Radar | WASHEEJ | Recommended decision |
|---|---|---|---|
| Early detection | **[V]** score per customer-month; alert at 90 days; early 180-day tier ([I]: adds little on its own data, as its README admits) | **[V]** concern levels from baseline breaches; weaker lead (median about 1 month) | Adopt Radar's score as an **additional trigger**, behind a flag. Keep WASHEEJ's rule |
| Predictive modelling | **[V]** blend of LightGBM + logistic regression, temporal split, walk-forward, SHAP | **[M]** none by design (rule/statistical) | Adopt (selective), after the fair test in report 03 |
| Behavioural features | **[V]** 184 features | **[V]** about 7 core/support measures + 11 evidence tools | Reuse Radar's matrix feature code as a read-only adapter; keep WASHEEJ tools for evidence |
| Customer baselines | **[P]** peak, 3/6-month, yoy and sector-median ratios; no per-customer noise scale | **[V]** per-customer robust sigma, sector-deviation baseline, lag-12 baseline | Keep WASHEEJ |
| Sector and seasonal context | **[P]** yoy "deseason" and sector-relative features; no Hijri calendar | **[V]** calendar pre-check, Hijri events, sector deviation | Keep WASHEEJ; feed the sector-relative idea only as a feature |
| Arabic and English NLP | **[I]** TF-IDF classifier, 16 intents; strong on template text, 75% intent accuracy on its own 128 hand notes (one author) | **[I]** lexicon + negation reader, cue words shown; precise, narrow | Hybrid as evidence only (see report 03: they fail in opposite ways) |
| Investigation agent | **[M]** none | **[V]** two bounded steps, optional local LLM, template default | Keep WASHEEJ |
| Evidence tools | **[P]** SHAP driver lists, what-if sensitivity | **[V]** 11 deterministic tools with ids and values | Keep WASHEEJ |
| Competing explanations | **[M]** (scenario classifier only) | **[V]** 8 explanations scored and compared | Keep WASHEEJ |
| Evidence validation | **[M]** | **[V]** gate: numbers, ids, dates, banned claims, counter-evidence | Keep WASHEEJ |
| Confidence and uncertainty | **[V]** calibration-bin confidence per alert; small-n flags | **[V]** INCONCLUSIVE, confidence, gate downgrade | Keep both: show the model score's calibrated confidence next to the investigation's confidence, never merged |
| RM recommendations | **[P]** scenario-mapped action text | **[V]** fixed playbook of 5 actions, human decides, decision log | Keep WASHEEJ |
| Evaluation and benchmarking | **[V]** row-level PR-AUC, matched-budget baseline, per-scenario small-n, walk-forward | **[V]** customer-level windows, healthy flag rate, honest baselines, preregistered protocols | Keep WASHEEJ's definitions as the common yardstick |
| UI and dashboards | **[V]** compact, 5 pages, strong overview; Arabic only; one 108 KB JS file | **[V]** richer, AR/EN, more pages and more elements | Adopt Radar's layout patterns (report 02), not its code |
| Data quality controls | **[V]** cleans and documents | **[V]** 34 strict checks, no silent cleaning | Use Radar's cleaning as an optional pre-step; keep WASHEEJ's gate |
| Auditability | **[V]** audit table, run history, model versions | **[V]** decision log, gate results, prompt version, code hash | Keep WASHEEJ's; reuse Radar's run/model version table idea |

## 5. Data-schema comparison
- **Same** (monthly snapshot, 21 numeric fields, clients, products, events, labels, scenarios): confirmed on the 120-company sample.
- **Radar-only fields:** `pricing_index` (outside the approved team schema; WASHEEJ's loader refuses it), text-annotation columns `label_intent`, `label_topic`, `label_competitor_mention` on events (answer keys), `scenario_variant` and `secondary_scenario` on labels.
- **WASHEEJ-only:** a data-coverage table (a month not received is unknown, never zero). Radar treats an absent row as a gap and cannot tell a zero from a missing feed.
- **Naming:** WASHEEJ renames to `customer_id`, `month`, `own_transfer_out_other_banks`, `utilization`; Radar keeps `client_id`, `snapshot_month`, `self_transfer_out_amount`, `utilization_pct`. A single mapping module handles this (done in the comparison scripts).
- **Product close reasons:** an input in Radar, hidden in WASHEEJ.

## 6. Model and evaluation definitions are not the same
| | Radar | WASHEEJ (`eval/loop_eval.py`) |
|---|---|---|
| Unit | (client, month) row; target = decline starts within 90 days | customer; windows relative to onset |
| Headline | PR-AUC, precision and recall at an F0.5 threshold, client-level caught/false | pre-onset coverage (pre90), within 30/90 days, healthy-customer flag rate |
| Time | train, validate, test inside one file; walk-forward | no training; every month is out of sample |
| Lead time | whole months between alert issue date and onset (an as-of month M alert is issued on the first day of M+1) | months between alert as-of month and onset |
These differ by one month in lead-time convention and in unit. **No Radar figure is compared with a WASHEEJ figure unless both were computed by the same code on the same customers** (report 03).

## 7. Integration risks found
1. **Generator coupling.** Radar's scenario narratives and pattern classifier are keyed to S01-S09. On real data these codes do not exist. Only the score and the SHAP drivers transfer.
2. **Label dependence.** Radar needs labelled history. Without labels it falls back to a rule mode with no metrics.
3. **Information mismatch** (close reasons, text labels, `confirmed`), handled by running Radar without them in fair tests.
4. **Schema strictness conflict** (above).
5. **Different bilingual stance.** Radar's UI and text are Arabic only; WASHEEJ's catalog-based localization would have to cover any new component.
6. **Dependencies.** LightGBM, fpdf2, uharfbuzz, xlsxwriter are not in WASHEEJ's environment. They can live in an isolated optional extra.
7. **Ownership and licence.** Ahmad's code should be vendored only with his agreement and with attribution.
8. **Persistence.** Radar writes `radar.db` and run pickles. They must stay in a separate data directory so WASHEEJ's decision log and caches are never touched.
