# 07 · Data quality and evaluation plan (proposed)

## 1. Data quality score (internal method, not a banking standard)

Each dimension is scored 0–10 from **automated checks**:

`score = 10 × (passed checks weighted by severity / total)`

The score is capped by any blocking failure (§1.2). Weights are an internal choice for the team to agree. The current v1 qualitative estimate of about 5.6 / 10 comes from `WASHEEJ_DATA_FOUNDATION_REVIEW.md`. **No v2 score is claimed until the checks have run.**

| # | Dimension | Weight | Measurable checks (examples; full list in Stage 2 tests) |
|---|---|---|---|
| 1 | Relational integrity | 12 | All foreign keys resolve. Events fall inside account and enrollment periods. Subsidiaries are never merged into their parent. One RM per company per day. Terminals belong to branches of the same company |
| 2 | Financial consistency | 12 | Balance Δ = Σ posted ledger amounts (0.00 tolerance). Own-STC legs balance. Settlement = Σ linked net sales − MDR (±0.01). Executed batch total = Σ executed items. FX recompute. Refunds ≤ prior sales per terminal-window |
| 3 | Temporal consistency | 12 | `occurred ≤ available ≤ recorded`. `known_at` used for visibility. **`asof_view` leak test:** for random T, no row with `available_at > T` and no outcome with `confirmed_at > T` is readable. Reference periods don't overlap |
| 4 | Corporate and product diversity | 8 | Segment, sector, branch-count and product-mix distributions match the composition table (06 §1) within ±5 percentage points. Every one of the 21 indicators is `observed` for ≥ 30 companies |
| 5 | Saudi context and seasonality | 8 | Fri–Sat weekend and banking holidays in `calendar`. Sector seasonal correlation with the SAMA series ≥ 0.8 for sourced sectors. Payroll cycles inside configured paydays |
| 6 | Scenario realism | 12 | Each of the 25 types has ≥ 10 instances (dev). EW stage: the main financial totals stay inside the baseline band in ≥ 80% of weeks (proves EW is not just an obvious decline). Stage dates are ordered. Plus an **expert review sign-off** (Ahmed) on 10 sampled company timelines |
| 7 | Source provenance | 8 | 100% of rows carry `source_id`, `source_record_id` and the `data_version` / seed. Each parameter is tagged observed / documented / inferred / assumption / test parameter in `sim_params.json` |
| 8 | Data completeness | 8 | Required fields are non-null. Coverage gaps exist **only** where injected (S24) and are flagged, never zero-filled |
| 9 | Reproducibility | 10 | Same seed → byte-identical Parquet hashes. Pipeline re-run is idempotent (same counts, alerts and tasks) |
| 10 | Ground-truth independence | 10 | The import-separation test passes, the hidden-file test passes, and the generator / detector share no constants. A **leakage probe** (a simple model trained on visible features to predict hidden scenario type *in the EW stage only*) must not be near-perfect; a very high EW accuracy is investigated as possible leakage |

### 1.2 Blocking failures (dimension capped at 3)

- Any foreign-key failure.
- Any balance reconciliation failure.
- Any `asof_view` leak.
- Hidden-file access from detection or agent code.
- Non-reproducible seeds.

### 1.3 Report

`DATA_QUALITY_REPORT_v2.md` + JSON, with per-check numbers. It always separates two things:
- **(a) synthetic dataset quality**, which these checks measure;
- **(b) fidelity to STC Bank customer behaviour**, which is **unmeasured** and can only be assessed with real data.

## 2. Evaluation framework

### 2.1 Tasks

| Task | Positive | Negative | Excluded |
|---|---|---|---|
| T1 Relationship-risk early warning (**primary**) | 06 §5 risk positive | complete-window negative | unknown |
| T2 Material change detection | 06 §5 change positive | the rest (minus unknown) | unknown |
| T3 Diagnosis | — | — | Scored on alerted cases: route, product, scope, alternatives |
| T4 Abstention | — | — | S25 and data-issue cases: INCONCLUSIVE / data-route rate; wrong-confident rate |
| T5 Operational | — | — | Alert volume per RM-week, duplicates, queue budget |

### 2.2 Metrics (all reported with counts and denominators)

- **Detection:**
  - precision, recall, false-positive rate (per company and per 100 company-months), false-negative rate;
  - coverage (share of positives with any valid alert);
  - share of positives alerted ≥ 30 / 60 / 90 days before `outcome_effective_at`;
  - lead-time distribution (median, IQR, histogram);
  - **delay after `ew_start`**, for continuity with the v1 metric.
- **Breakdowns:** product, sector, segment, scenario type, and `observed` vs `partial_coverage`.
- **Diagnosis:**
  - correct `change_type`;
  - correct product / branch;
  - an alternative explanation present when the hidden truth is one of the alternatives;
  - evidence support rate (gate-resolved references / claims);
  - counter-evidence shown (≥ 1 contradicting item when one exists in the data).
- **Abstention:** INCONCLUSIVE rate on S25; confident-wrong rate on all; data-issue routing rate on S24.
- **Data handling:** share of indicators correctly suspended in S24 (and only those).
- **Operational:**
  - alerts per RM-week (median / max vs budget 5);
  - duplicate alert rate (same `episode_key`);
  - re-ingest idempotency;
  - time-to-review and follow-up completion (demo only, simulated users, labelled as such).

**Not reported as evidence of detection:** accuracy alone, forecast MAPE.

**Causal claims:** none. Observed recovery after an action is reported separately from any intervention effect, and no control group exists.

### 2.3 Baselines (always reported, including where they win)

| Baseline | Method |
|---|---|
| B-v1 | Frozen v1 tiered detector, run on v2 data through the v2→v1 adapter |
| B-lag52 | lag-52 persistent breach alone |
| B-greg | Gregorian-only |
| B-balance | Balance-drop rule on indicator 1 alone. This is the "conventional" baseline; **the first time we can measure "earlier than balance-based alerting"** |

### 2.4 Candidate methods (benchmarked, not all kept)

| Method | Use |
|---|---|
| EWMA / one-sided CUSUM | On log(actual / expected) per indicator |
| Event / cycle rules | Payer overdue, branch file missing, terminal silence |
| Breadth combiner (04 §2) | Combine signals across families |
| Optional challenger | Gradient-boosted classifier on as-of features predicting a 60-day outcome, trained on v2-dev, selected on v2-val, **only if** it beats the rules on val with a stable margin. Kept deterministic and explainable via the features it uses. Isolation Forest and sequence models are **not planned**: insufficient justification at this data volume |

**Selection rule:** choose on v2-val by (1) recall at ≥ 60 days at FPR ≤ v1 alert tier, then (2) median lead time. Freeze. Run v2-test (seed 303) once. Report v2-prevalence (seed 304) for realistic precision.

### 2.5 Hypotheses Stage 2 will test (not claims)

- **H1:** Indicators 3, 6 (branch), 8 (terminal silence), 12 and 18 rise or fall before collections totals in positive scenarios. **Measure:** median days between the first indicator watch and the first total-level breach.
- **H2:** Breadth ≥ 2 families gives fewer false alerts than any single family at equal recall.
- **H3:** Compensation rules cut false alerts on S07, S16, S17 and S20 without reducing recall on S06 / S21.
- **H4:** Coverage-aware features remove all S24 false alerts.

## 3. Evaluation records

Every run writes an `evaluation_runs` row containing:
- `release_id`, `data_origin`, seed, `train_cutoff`, `eval_window`, cohort;
- `eligible_events`, `verified_cases`, `unknown_cases`, `metrics_ref`.

v1 results stay frozen at `a78439c` / `83287c2`.

## 4. Holdout policy

- **Final holdout:** seed **303**, never used for tuning. Its checksums are frozen before scoring.
- **Earlier holdout:** seed 202 (v1) remains the historical baseline record.
- **Re-runs:** if the test is re-run after any change, it is reported as a **new** run with the reason, never by replacing the old one.
