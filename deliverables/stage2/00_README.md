# WASHEEJ Stage 2: approved dataset integration

**Date:** 20 Nov 2026

**Data:** SYNTHETIC DATA. Fictional companies, not STC Bank data. No result here is real banking accuracy.

## The deliverables

| # | File | Contents |
|---|---|---|
| 01 | `01_Dataset_Audit_Report.md` | Audit of the team's workbooks. Covers what is good, what was corrected (in the loader, not in the file), the accepted limitations, and what the next version should improve |
| 02 | `02_Data_Mapping.md` | Workbook sheets → internal tables → existing components, and the transformations applied |
| 03 | `03_Bilingual_Field_Mapping.md`, `.csv`, `03_Bilingual_Value_Codes.csv` | 74 fields with their Arabic labels and descriptions; 96 Arabic category values mapped to English codes |
| 04 | `04_Synthetic_Data_Pipeline.md` | How a synthetic company is made, step by step, with seeds, assumptions and extensions |
| 05 | `05_End_to_End_Demo_Run.md` | The real pipeline run on cases A–F, from ingestion through outcome, with the answer key revealed after each case |
| 06 | `06_Demonstration_Scenarios.md` | Expected against observed behaviour for each demo case, and how to open each one in the app |
| 07 | `07_Evaluation_Report.md` | Test design, results on the development and independent synthetic sets, baselines, missing data, Arabic, limitations |
| 08 | `08_Team_Demo_Guide.md` | A 15-minute talk track and commands |
| 09 | `09_Change_Log.md` | Every file added or changed, why, and what stayed unchanged |
| – | `screens/` | The RM workspace on case B, in English and in Arabic (right-to-left) |

## One-line run

```
.venv\Scripts\python -m washeej.team.load && .venv\Scripts\python -m pytest -q && .venv\Scripts\streamlit run app/app.py
```

Then open `http://localhost:8501/?dataset=team_v1`.

## Results on the independent synthetic holdout

1. **Early cases.** 92% of declining companies had an open case by the onset month.
2. **Deterioration verdicts.** 58% had one by onset, and 86% within 3 months of onset.
3. **No false verdicts on look-alikes, with one exception.**
   - Stable, seasonal and feed-gap companies never got a deterioration or contraction verdict.
   - One channel-shift company out of 8 did.
   - Distress was classed as contraction 8 times out of 8.
4. **The weakness.** Event-led and silent cases are confirmed late. With monthly totals, verdicts usually follow the first visible change by about 2 months.

## Not done

- **Nothing is committed.**
- **Two items need a team decision:**
  - an independent re-labelling of the Arabic validation set;
  - whether to adopt the `data_coverage` sheet into the approved schema.
