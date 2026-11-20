# WASHEEJ data foundation v2: Stage 1 (audit and design)

**Status:** PROPOSAL, awaiting team approval.
- **Built:** documentation only.
- **Unchanged:** no dataset, schema, detector or agent behaviour was changed.
- **Inputs:** repository commit `83287c2`, `STC_Bank_Program_Blueprint.xlsx` (all 5 sheets), public STC Bank material, external dataset pages.

| # | Deliverable (brief §17 / Stage 1 list) | File |
|---|---|---|
| 1 | Repository audit | [01_REPO_AUDIT.md](01_REPO_AUDIT.md) |
| 2 | Blueprint mapping (24 categories, 21 indicators, 8 screens, workflow, 42 records) | [02_BLUEPRINT_MAPPING.md](02_BLUEPRINT_MAPPING.md) |
| 3 | Proposed data architecture, data dictionary, ERD, temporal design, lineage | [03_TARGET_DATA_ARCHITECTURE.md](03_TARGET_DATA_ARCHITECTURE.md) |
| — | Indicator specifications and applicability states | [04_INDICATOR_SPECS.md](04_INDICATOR_SPECS.md) |
| — | Dataset research report | [05_DATASET_RESEARCH.md](05_DATASET_RESEARCH.md) |
| 4–6 | Dataset composition, scenario catalogue, ground truth | [06_SCENARIOS_AND_GROUND_TRUTH.md](06_SCENARIOS_AND_GROUND_TRUTH.md) |
| 7 | Data quality and evaluation plan | [07_DQ_AND_EVALUATION_PLAN.md](07_DQ_AND_EVALUATION_PLAN.md) |
| 8–9 | Decisions, dependencies, implementation plan | [08_DECISIONS_AND_IMPLEMENTATION_PLAN.md](08_DECISIONS_AND_IMPLEMENTATION_PLAN.md) |

## Key findings

1. **The v1 pipeline works end to end.** It should stay as the frozen baseline. v2 is added next to it, with a v2→v1 adapter so nothing breaks.
2. **v1 detects late.** On the synthetic holdout, 1% / 31% / 59% of positives are flagged within 30 / 60 / 90 days of the change starting, a median of 10.1 weeks after. These figures were re-verified on the current commit. v1 has no early-warning stage and no outcome date, so lead time cannot be measured.
3. **Blueprint coverage:**

| Blueprint area | Implemented or partial | Missing |
|---|---|---|
| 21 indicators | 12 partial (5 of them as v1 level measures) (02 §2) | 9 |
| 42 records | 24 (exist in some form) | 18 |
| 8 screens | 1 implemented (alert detail) + 4 partial | 3 |
| 24 categories | Strongest: 8, 10, 20 | Weakest: 4, 16, 17 |

4. **The agent should be improved, not rebuilt.** It already grounds numbers in deterministic evidence. The missing piece is record-level traceability and read-only record tools.
5. **External data:**

| Source | Role |
|---|---|
| MBD | Corporate, CC BY 4.0; the best statistical reference |
| LabX | Corporate data not downloadable, no licence; structural reference only |
| UCI | CC BY 4.0; payer-cycle calibration |
| Berka | Licence not stated; statistics only |
| SAMA / KAPSARC | Licence unverified; keep private |

## Next step

The team answers Q1–Q12 in [08 §1](08_DECISIONS_AND_IMPLEMENTATION_PLAN.md). Stage 2 starts only after explicit approval, per component.
