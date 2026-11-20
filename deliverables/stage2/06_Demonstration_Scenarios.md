# 06: Demonstration scenarios

**Data:** SYNTHETIC. All figures are illustrative.

**Full run:** `05_End_to_End_Demo_Run.md`. Regenerate it with `python -m eval.team_demo --llm`.

The expected behaviour below was written down **before** each run. The observed behaviour is copied from the run.

| | Scenario | Source | Expected | Observed |
|---|---|---|---|---|
| **A** | POS falls, e-commerce rises **at this bank**; collections stable | extension S12, `team_gen_dev`, CL-90125 | a watch-level case at most, no deterioration | Watch case. Every hypothesis **ruled out**, including deterioration (against 0.55: "total card sales changed +5.4%; sales are shifting channel within this bank"). Verdict inconclusive, action PB-INC-01 (monitor), queue priority 0 |
| **B** | Relationship deterioration: payroll and money moving, management changed | approved workbook S08, `team_v1`, CL-00011 | an alert before onset with a deterioration verdict and the unknowns stated | Alert 2025-11-30, onset 2025-12. **Deterioration, high confidence**, from 5.7× transfers to own accounts elsewhere, payroll headcount 13 → 9, and a management change. Unknowns listed: ownership verification and the customer's reasons. Local model in English: gate passed on the first attempt. Local model in Arabic: **gate blocked** the draft (it used «منافس» and a wrong direction), so it was downgraded to inconclusive |
| **C** | Normal seasonal change | approved workbook S10, `team_v1`, CL-00022 | a seasonal verdict and no RM task | Watch case. **Seasonal, high confidence**: the customer moved with its sector (−18.0% against sector −10.5%), and last year showed the same dip. Closed with no call |
| **D** | Missing or delayed data feed | extension S13, `team_gen_dev`, CL-90133 | no deterioration during the gap; trusting zeros would open one | **Coverage-aware: no case during the gap.** Trusting the zeros: a **deterioration** case (payroll "stopped") |
| **E** | The same product signal with two different meanings | approved workbook S01 vs S09 | migration → deterioration; distress → contraction | CL-00026: payroll −40% with no arrears, so **deterioration**. CL-00019: arrears of 65 days and the credit limit 90% used, so **contraction**, a business-health check-in (credit team) |
| **F** | Warning, RM action, recovery | extension S14, `team_gen_dev`, CL-90141 | a deterioration case, a logged RM decision, and an outcome measured as recovered | Watch case opened by an interaction signal. **Deterioration** (transfers 3.9× and an external-offer message). RM approval logged with the report hash. Payroll afterwards: **recovered**, labelled "not evidence the action caused it" |

## What each case shows the team

- **A: one product falling is not attrition.**
  - Card sales are judged as POS plus e-commerce together.
  - POS alone can only raise a watch.
  - The product tool says the drop is a channel shift inside the bank.
- **B: early, qualified and honest.**
  - The case opens a month before the onset, while money in is still steady (+3.8%).
  - It lists what WASHEEJ does not know.
  - The gate stops an LLM draft that names a competitor or misstates a direction.
- **C: the calendar is handled by peers and by last year.**
  - In its first year, a company with no last year to compare against gets "inconclusive" (see `07`). From its second year it gets "seasonal".
- **D: missing is not zero.**
  - The approved schema cannot show this case, because it has no coverage field.
  - The extension adds a separate `data_coverage` sheet without touching any approved column.
- **E: the explanation, not the symptom, decides the action.**
  - Retention review for one company; business-health review (credit team) for the other.
- **F: measurement is descriptive.**
  - The decision log is append-only and stores the report's hash.
  - The outcome tracker never claims cause.

## Opening each case in the RM workspace

Run `streamlit run app/app.py`. You can open a dataset directly with `?dataset=team_v1`, or switch it in the "Dataset (synthetic)" selector. Then choose the RM and month listed in `05` and pick the customer in the queue. Screenshots of case B in English and Arabic RTL are in `screens/`.

Seasonal cases (C) are closed without entering the RM queue, by design. They appear in the "closed as seasonal" count under the queue.
