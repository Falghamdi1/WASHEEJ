# Team meeting deck: content outline and sources

Every slide is listed with the actual artifact behind it.

**Labels used in the deck:**

| Label | Meaning |
|---|---|
| **REAL** | Public aggregate data |
| **SYNTHETIC** | WASHEEJ v1 simulated ledger |
| **ILLUSTRATIVE** | Hypothetical example |

| # | Slide | Min | Source artifacts |
|---|---|---|---|
| 1 | Title + session plan | 1 | — |
| 2 | Stage 1: what's done | 3 | `docs/data_foundation_v2/` (9 docs); `WASHEEJ_DATA_FOUNDATION_REVIEW.md`; workbook `STC_Bank_Program_Blueprint.xlsx`; STC Bank public pages + Corporate Channels terms |
| 3 | WASHEEJ today, and what we learned | 3 | `IMPLEMENTATION_STATUS.md` (phases 0–7); `deliverables/presentation/media/ui_ws_en.png` (real UI capture); timing re-check in `01_REPO_AUDIT.md` §4 (1% / 31% / 59%, median 10.1 weeks, SYNTHETIC holdout) |
| 4 | From 5 categories to a blueprint | 3 | Challenge brief (5 categories); `ahm.xlsx` (16-category guide — **assumed to be Ahmed's work from its file name; please confirm**); `STC_Bank_19_Categories.xlsx` (19 categories + two-company example); Program Blueprint (24 / 6 / 21 / 8 / 42) |
| 5 | How the blueprint is organised | 3 | Blueprint sheets «فئات البرنامج» (6 domains) and «سجلات النظام» (the sheet's 14 record-type labels consolidated into 7 groups, totalling 42) |
| 6 | One customer, many signals | 2 | Blueprint «ربط إشارات الكشف» (21 indicators grouped into 6 families, `04_INDICATOR_SPECS.md` §2) |
| 7 | Company A vs Company B | 3 | `STC_Bank_19_Categories.xlsx` sheet «مثال الشركتين» (hypothetical companies Riwaq and Sufra: **ILLUSTRATIVE**) |
| 8 | Data sources we assessed | 2 | `05_DATASET_RESEARCH.md`; LabX, MBD-mini and UCI pages; repo data folders |
| 9 | Real Saudi POS: seasonality | 2 | `data/original/pos_total_value_weekly.csv`, `pos_selected_sectors_weekly.csv` (SAMA via KAPSARC: **REAL** national aggregates) |
| 10 | Synthetic customers: four behaviours | 2 | `data/processed/synthetic/dev` (C-0163, C-0062, C-0078, C-0002: **SYNTHETIC**) |
| 11 | Product decline vs relationship decline | 2 | Same ledger, C-0109 vs C-0002 (**SYNTHETIC**) |
| 12 | Why data quality matters | 2 | Review + `07_DQ_AND_EVALUATION_PLAN.md`; Sufra coverage example (27 of 31 days) from the 19-category workbook (**ILLUSTRATIVE**) |
| 13 | Scenarios: proposed first set | 5 | `06_SCENARIOS_AND_GROUND_TRUTH.md` (25 candidates → 12 discussed) |
| 14 | What counts as a real early warning | 5 | Same + Blueprint workflow sheet «مسار الحالة» |
| 15 | Stage 2 at a glance + owners | 3 | `08_DECISIONS_AND_IMPLEMENTATION_PLAN.md` (high level only) |
| 16 | Decisions to close today | 2 | — |

**Total:** about 43 minutes of slots. The facilitator guide trims this to 36–38 minutes by keeping slides 5 and 6 short.

## Not found or not available

- **"Ahmed's earlier category work":** ahm.xlsx contains no author name. It is attributed to Ahmed on the user's word only.
- **No Stage 2 data exists.** All synthetic visuals use the existing v1 ledger.
- **No v2 data quality score exists.** None is shown.
