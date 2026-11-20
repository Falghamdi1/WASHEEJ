# 08: Team demonstration guide (about 15 minutes)

**Data:** SYNTHETIC. Say this out loud at the start: every company is fictional and nothing here is STC Bank data or real accuracy.

## Before the meeting

These run offline. The local model is optional.

```
.venv\Scripts\python -m washeej.team.load                          # approved workbook -> team_v1 (about 10 s)
.venv\Scripts\python -m washeej.sim.team_generator team_gen_dev     # generated dev set (about 30 s)
.venv\Scripts\python -m pytest -q                                   # 111 tests should pass
.venv\Scripts\python -m eval.team_demo --llm                        # writes 05_End_to_End_Demo_Run.md (needs Ollama + qwen3:8b; drop --llm offline)
.venv\Scripts\streamlit run app/app.py                              # open http://localhost:8501/?dataset=team_v1
```

## 1. Where the data comes from (3 minutes)

Use `04_Synthetic_Data_Pipeline.md` and run `python -m washeej.sim.team_generator team_gen_dev --explain CL-90009`.

- Walk through the six steps for one company: profile, products, normal months with Ramadan and Eid, scenario, Arabic events, hidden labels.
- Point out that the labels are written to a separate `hidden/` folder, and that a test fails if detection code ever mentions that folder.
- Show `03_Bilingual_Field_Mapping.csv`: every Arabic header beside its English ID. The Arabic text is kept verbatim.

## 2. What we found in the team's workbook (2 minutes)

From `01_Dataset_Audit_Report.md`:
- integrity is clean;
- signals really are staged before onset;
- three things had to be corrected:
  - the simulated alerts were made from the answers;
  - `close_reason = moved_to_competitor` reveals the scenario;
  - the "AI sentiment" is a constant per sentence.

All three were handled in the loader. The workbook itself was not changed.

## 3. The pipeline on one case: B (5 minutes)

In the app, open dataset **Team approved workbook v1**, RM **RM-008**, month **30 Nov 2025**, customer **CL-00011**.

1. **Detection.** Payroll through the bank fell 19% against what its own level and its sector predicted. Both baselines agree, so this is an alert, not a watch.
2. **Competing explanations.**
   - Seasonal is ruled out: the sector did not move.
   - Contraction is ruled out: payroll is leaving faster than the business is shrinking.
   - Deterioration is supported, by transfers to the company's own accounts at other banks (5.7×) and a new CFO.
3. **Evidence ledger.** Show the "Missing or unknown" column. Ownership of the receiving accounts is asserted by the data but not verified, and WASHEEJ says so.
4. **Report and gate.** Every number traces to an evidence item. Switch the engine to **local open-weight model** and the language to **العربية** to show:
   - the gate catching a draft that names a «منافس» and downgrading it;
   - the right-to-left layout and the original Arabic interactions panel.
5. **Recommendation.** A playbook action for a person to decide. Show the "Never" list.
6. **Decision.** Record "Approve". The audit trail keeps the report's hash.

## 4. The distinctions (3 minutes)

Use `06_Demonstration_Scenarios.md`.

| Case | Show | Point |
|---|---|---|
| A | dataset Team schema (dev), the channel-shift customer | POS −40%, e-commerce up, total steady → **not attrition** |
| C | seasonal | moves with its sector and last year → closed, no call |
| D | feed gap | the coverage-aware pipeline does nothing; trusting zeros would wrongly flag the customer |
| E | payroll falls in two companies | one is a move, the other is distress → different teams |

## 5. How good is it, honestly? (2 minutes)

Use `07_Evaluation_Report.md`. Say three things:

1. **On the independent synthetic holdout:**
   - A case was open by onset for 92% of declining companies.
   - It was confirmed as deterioration by onset for 58%, and within 3 months of onset for 86%.
   - No stable or seasonal company got a deterioration verdict. One channel-shift company did.
2. **The weakness.** Event-led and silent cases (S05–S07) are confirmed late. Monthly totals show the move only when it is already under way: the median deterioration verdict comes about 2 months *after* the first visible change.
3. **The limit.** This is synthetic data written partly by the same build as the detector. Real accuracy cannot be known without real bank data.

## Likely questions

| Question | Answer |
|---|---|
| Why not a machine-learning model on `decline_next_90d`? | There are 48–64 decline companies per dataset and the labels are rule-generated. A model would learn the generator. Transparent rules plus an evidence gate are auditable, and an RM can see why. |
| Does the AI decide? | No. Code computes the numbers and the verdict. The single agent chooses which evidence to read and writes the explanation. The gate blocks untraceable claims, and a person decides. |
| What would make it better? | A data-coverage flag per feed, ownership verification on outside transfers, and weekly or transaction-level data. These are listed in `01` §5. |
