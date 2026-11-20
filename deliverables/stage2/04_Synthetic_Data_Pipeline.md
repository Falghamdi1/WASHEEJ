# 04: Synthetic data pipeline: how the data is made and how it enters WASHEEJ

**Data:** SYNTHETIC. Every company is fictional, and no record is STC Bank data.

**Generator:** `washeej/sim/team_generator.py`, which writes the team's approved schema. The detector never imports it, and a test enforces that.

## Why a generator, when the team already has a workbook

The approved workbook contains 6 companies per decline scenario. Its generator script was not supplied, so it cannot be re-run with a new seed.

WASHEEJ therefore needs a reproducible generator in the **same format** for three things:
1. to show the team how the data is made, step by step;
2. to build an **independent holdout set** (a new seed, new companies) for honest scoring;
3. to add the three demo cases the approved catalogue lacks. These are **versioned extensions** and never change the approved data.

## Commands

```
python -m washeej.sim.team_generator team_gen_dev         # seed 11, then loads + validates it
python -m washeej.sim.team_generator team_gen_holdout     # seed 29, scored once after the design was frozen
python -m washeej.sim.team_generator team_gen_dev --explain CL-90009   # one company's generation steps
python -m washeej.team.load                               # the approved workbook
```

Each run writes an `.xlsx` in the exact template format; the empty template is the base file. It then loads that file through the same loader and the same 34 validation checks as the approved workbook.

## The steps for each company

These follow the team workbook's README, row 19.

| Step | What happens | Assumption, written before evaluation |
|---|---|---|
| 1. Profile | sector (9), segment (micro/small/medium/large), headcount, revenue band, RM, service model | segment shares 25/40/25/10% |
| 2. Products | current account always; payroll 85%; POS mostly retail, food and health; e-commerce for some POS holders and tech; working-capital line 45%; card 40% | generator choices |
| 3. Normal months | 24 months, Nov 2024 to Oct 2026. Money in = base × **sector seasonality** × trend × noise | Retail and food: +18% × share of Ramadan days, −16% × share of post-Eid Shawwal days (Umm al-Qura calendar). Construction: −12% in Jun–Aug. Noise is 6% per month |
| 4. Scenario | pressed in around an onset month (month 12 to 20, so there is at least a year of history) | see the table below |
| 5. Events | routine interactions (22% of months) plus scenario-related ones. **The Arabic texts were written separately** from the validation set and from the workbook's 28 templates | each text has a fixed event type |
| 6. Labels | the team README rule: `decline_next_90d` = 1 for the 3 months before onset (S01–S08); rows stop at onset. S09 continues with 0 | identical rule to the approved workbook |
| 7. Validation | the same loader and checks as the approved data | must report 0 failures |
| 8. Into the pipeline | `TeamContext.load(name)`: detection, evidence, diagnosis, agent, gate, UI | the pipeline never reads labels or the trace |

## Scenarios

| ID | What changes, and when | Team catalogue? |
|---|---|---|
| S01 | payroll headcount falls to zero over months −3..0; payroll product closed | yes |
| S02 | transfers to own accounts at other banks rise to 25–45% of money in; balance −70% | yes |
| S03 | POS, e-commerce and terminals fall to zero over 3 months | yes |
| S04 | financing repaid early and in full; credit inquiry from another lender | yes |
| S05 | complaints and failures for 4 months, then activity halves and the company exits | yes |
| S06 | pricing requests and an external offer, then a cliff | yes |
| S07 | everything slides about 15% a month from month −4; logins fall faster; no complaints | yes |
| S08 | new CFO, then payroll and money move | yes |
| S09 | sales halve, arrears of 30–120 days, credit limit fully used, no transfers out | yes |
| S10 | the sector's seasonal swing is 2.2× stronger, in both years | yes |
| S11 | stable | yes |
| **S12** | POS −65% while e-commerce **at this bank** absorbs it; total card sales unchanged | **extension** |
| **S13** | two months not received; the extract shows zeros, and the `data_coverage` sheet says missing | **extension** |
| **S14** | payroll −35% and transfers out rise, then an RM meeting, then recovery | **extension** |

## Why two companies with the same product signal get different answers

Payroll headcount falls in both S01 (migration) and S09 (distress). WASHEEJ separates them on evidence the two do **not** share:

| | S01 payroll migration | S09 financial distress |
|---|---|---|
| Payroll headcount | falls | falls |
| Money in | steady | falls |
| Arrears | none | 30–120 days |
| Credit-limit use | steady | rising toward 100% |
| Transfers to own accounts elsewhere | not raised | not raised |
| WASHEEJ verdict | **deterioration**, RM relationship review | **contraction**, business-health check-in and the credit team |

Case E in `05_End_to_End_Demo_Run.md` runs exactly this on two companies from the approved workbook.

## What the generator does NOT claim

- **Its parameters are assumptions.** They are not calibrated to STC Bank or to Saudi corporate data.
- **It shares its author with the detector.** The generator and the detector were written by the same build, so the generated data shows the patterns the detector looks for. Results on it show the logic works as designed, **not** how well it would work on real behaviour.
- **The holdout is easier than reality.** It differs from the development set in seed and companies, not in how scenarios are built.
