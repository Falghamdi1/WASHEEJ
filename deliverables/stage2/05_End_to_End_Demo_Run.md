# 05 · End-to-end demonstration run

**SYNTHETIC DATA — fictional customers, not STC Bank data.** Every figure below is synthetic. Produced by `python -m eval.team_demo --llm` on 2026-11-20. The pipeline runs first; the answer key and the generator trace are revealed after each case.


## A. POS falls, e-commerce rises at this bank: channel shift, not attrition

Dataset `team_gen_dev` · customer `CL-90125` · retail · medium

**Expected behaviour (written before the run):** a watch-level case at most; deterioration ruled down because total card sales held; low priority.

### Step 0. How this company's data was created

1. profile: sector تجزئة, segment متوسطة, seed 11
2. products: CASA POS ECOM; 175 employees; usual money in about SAR 5,969,284 a month
3. normal months: sector seasonality, trend and 6% monthly noise
4. scenario S12 channel shift: POS falls 65% while e-commerce at this bank absorbs it; total card sales unchanged
5. events: 9 interactions (1 scenario-related)
6. labels: 21 label months, 0 positive (hidden from detection)


### Step 1. Ingestion and validation

Validation status **warn**: 34 checks, 0 failures, 2 documented warnings. Recent monthly rows for this customer (SYNTHETIC, SAR):


| Month | inflow_amount | outflow_amount | own_transfer_out_other_banks | payroll_employees | card_sales | pos_volume | ecom_volume | avg_balance | dpd_days | digital_logins |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-05 | 6,699,603 | 6,109,894 | 53,553 | 0 | 4,447,617 | 3,987,075 | 460,542 | 2,132,034 | 0 | 87 |
| 2025-06 | 6,208,137 | 5,699,398 | 52,748 | 0 | 4,173,188 | 3,647,992 | 525,196 | 2,136,526 | 0 | 82 |
| 2025-07 | 6,283,604 | 5,278,061 | 61,544 | 0 | 4,301,756 | 3,772,825 | 528,931 | 2,273,082 | 0 | 86 |
| 2025-08 | 5,984,622 | 5,224,413 | 55,037 | 0 | 4,030,371 | 3,500,465 | 529,906 | 2,143,453 | 0 | 81 |
| 2025-09 | 6,493,611 | 6,002,608 | 45,492 | 0 | 4,571,010 | 3,995,887 | 575,123 | 2,393,213 | 0 | 86 |
| 2025-10 | 6,749,237 | 5,604,491 | 51,634 | 0 | 4,704,583 | 4,107,410 | 597,173 | 2,702,176 | 0 | 77 |
| 2025-11 | 6,145,478 | 5,209,310 | 63,967 | 0 | 4,198,630 | 3,594,929 | 603,701 | 2,397,615 | 0 | 85 |
| 2025-12 | 7,304,999 | 6,607,117 | 47,770 | 0 | 4,755,760 | 3,216,446 | 1,539,314 | 2,477,029 | 0 | 92 |
| 2026-01 | 6,805,306 | 5,911,855 | 87,970 | 0 | 4,413,461 | 2,207,648 | 2,205,813 | 2,346,052 | 0 | 84 |
| 2026-02 | 6,577,212 | 6,126,671 | 100,490 | 0 | 4,518,310 | 1,394,079 | 3,124,231 | 2,181,091 | 0 | 80 |


### Step 2. Detection: baseline and change

Case **ALM-00105** opened 2026-02-28 · tier **watch** · detector `persistent_breach_monthly_v1[level6_sector]` · corroborated by persistent_breach_monthly_v1[level6_sector], persistent_breach_monthly_v1[level6] · Hijri events in window: ramadan.


Measure: **POS sales** (`pos_volume`)

| Month | Actual | Expected: own level | Expected: level + sector peers | z (sector-adjusted) |
|---|---:|---:|---:|---:|
| 2025-09 | 3,995,887 | 3,689,702 | 3,812,920 | 0.90 |
| 2025-10 | 4,107,410 | 3,752,293 | 3,723,811 | 1.39 |
| 2025-11 | 3,594,929 | 3,709,906 | 3,431,516 | 0.72 |
| 2025-12 | 3,216,446 | 3,709,906 | 3,600,701 | -1.59 |
| 2026-01 | 2,207,648 | 3,878,531 | 3,533,522 | -7.18 |
| 2026-02 | 1,394,079 | 3,709,906 | 3,598,337 | -12.05 |


All cases for this customer: ALM-00105 2026-02-28 watch `pos_volume`; ALM-00185 2026-05-31 watch `pos_volume`


### Step 3. Diagnosis and gating

| Hypothesis | Evidence for | Evidence against | Score | Label |
|---|---:|---:|---:|---|
| seasonal | 0.00 | 1.88 | 0.00 | Ruled out |
| contraction | 0.00 | 0.30 | 0.00 | Ruled out |
| deterioration | 0.00 | 0.55 | 0.00 | Ruled out |


Verdict **inconclusive**, confidence n/a, scope n/a, persistence persistent. Rule: verdict if top score >= 0.4 and margin >= 0.3; else inconclusive.


### Step 4. AI investigation (evidence the agent reads)

| ID | Tool | Supports | Direction | Strength | Evidence |
|---|---|---|---|---:|---|
| DAT-1 | data_coverage_check | none | neutral | 0.00 | All 9 months used for this alert were received in full. |
| BAS-1 | baseline_calendar_check | seasonal | against | 0.79 | POS sales is -36.5% against the expectation that already allows for sector peers in the same months (Hijri events in window: ramadan). |
| BAS-2 | baseline_calendar_check | seasonal | against | 0.35 | POS sales is also -38.3% against the same months last year: last year had no such dip. |
| SEC-1 | sector_compare | seasonal | against | 0.74 | The customer is -39.7% against its own level while its sector median is -2.7% (16 peers): a customer-specific change. |
| INF-1 | inflow_outflow_compare | none | neutral | 0.00 | Money in is steady (9.3%): the change is confined to one product. |
| PRO-1 | product_usage_check | deterioration | against | 0.55 | POS sales changed -39.7% while e-commerce sales through this bank changed 308.9%; total card sales changed 5.4%: sales are shifting channel within this bank. |
| PRO-2 | product_usage_check | contraction | against | 0.30 | Total card sales held up (5.4%), which does not fit a shrinking business. |
| INT-1 | interactions_check | none | neutral | 0.00 | 3 routine interaction(s) in the last 120 days; none negative. |
| PER-1 | persistence_check | none | neutral | 0.00 | POS sales was below the expected range in 3 of the last 3 months and remains below it. |


Template report: gate **PASSED**.

- [fact] POS sales is -36.5% against the expectation that already allows for sector peers in the same months (Hijri events in window: ramadan). BAS-1
- [fact] The customer is -39.7% against its own level while its sector median is -2.7% (16 peers): a customer-specific change. SEC-1
- [fact] POS sales changed -39.7% while e-commerce sales through this bank changed 308.9%; total card sales changed 5.4%: sales are shifting channel within this bank. PRO-1
- [fact] POS sales is also -38.3% against the same months last year: last year had no such dip. BAS-2
- [fact] Total card sales held up (5.4%), which does not fit a shrinking business. PRO-2
- [fact] All 9 months used for this alert were received in full. DAT-1
- [fact] Money in is steady (9.3%): the change is confined to one product. INF-1
- [fact] 3 routine interaction(s) in the last 120 days; none negative. INT-1
- [fact] POS sales was below the expected range in 3 of the last 3 months and remains below it. PER-1
- [assumption] The evidence does not clearly favour one explanation. 
- [unknown] The customer's activity at other banks (not visible to this bank) 
- [unknown] The reason behind the change (pricing, service, a competing offer, or business conditions) 


### Step 5. Explanation

- **What changed:** POS sales -36.5% against the sector-adjusted expectation (trigger `pos_volume`).
- **When:** the 3 months Dec 2025 to Feb 2026; case opened at month end 2026-02-28.
- **Why it matters:** WASHEEJ's assessment is **inconclusive** (Inconclusive: more evidence needed).
- **Evidence for:** none
- **Alternative explanations / evidence against:** POS sales is -36.5% against the expectation that already allows for sector peers in the same months (Hijri events in window: ramadan). [BAS-1] / The customer is -39.7% against its own level while its sector median is -2.7% (16 peers): a customer-specific change. [SEC-1] / POS sales is also -38.3% against the same months last year: last year had no such dip. [BAS-2]
- **Missing information:** The customer's activity at other banks (not visible to this bank); The reason behind the change (pricing, service, a competing offer, or business conditions)
- **Confidence:** n/a (rule: verdict if top score >= 0.4 and margin >= 0.3; else inconclusive). Scores are evidence balances, not probabilities.


### Step 6. Recommendation (a person decides)

**PB-INC-01 · Monitor and gather missing evidence**

1. Keep the customer on the watch list
1. Collect the missing evidence listed in the report
1. Re-run the investigation next week

Never: Contact the customer automatically; Offer discounts, fee waivers or financing without an eligibility and suitability check; Tell the customer the bank believes it is moving to a competitor.

Affected products: none recorded. Eligibility is the bank's recorded eligibility only. Any product, pricing or financing discussion needs the bank's suitability and credit checks; nothing is offered automatically.


### Step 7. RM workspace

Open `streamlit run app/app.py`, choose dataset **team_gen_dev**, RM **RM-002**, month **2026-02-28**, case **ALM-00105** (see `deliverables/stage2/screens/`).


### Step 8. Outcome and measurement


Outcome tracker: status **recovered**; Card sales (POS + e-commerce) in the alert window 5.4% vs the pre-alert level; 1.5% over the 3 month(s) after the action. Observed card_sales in the 3 months after the action against the pre-alert level (follow_up_weeks_available counts MONTHS for monthly data). Not evidence that the action caused it.


**Answer key (hidden from the pipeline, revealed only here):** scenario S12 (channel_shift_pos_to_ecom); onset 2026-02 (channel_shift).



## B. Potential relationship deterioration: payroll and money moving, management changed

Dataset `team_v1` · customer `CL-00011` · food_restaurants · small

**Expected behaviour (written before the run):** an alert-tier case before the onset month with a deterioration verdict, citing payroll headcount and transfers to own accounts at other banks, and listing what is unknown (ownership verification, the customer's reasons).

### Step 0. How this company's data was created

Taken from the team's approved populated workbook. The team's generator script was not supplied, so the generation steps cannot be replayed; the workbook README says: customers, scenario per customer, 24 months of normal behaviour with sector seasonality, scenario signals pressed in before the onset, related events, labels by rule, noise.


### Step 1. Ingestion and validation

Validation status **warn**: 34 checks, 0 failures, 6 documented warnings. Recent monthly rows for this customer (SYNTHETIC, SAR):


| Month | inflow_amount | outflow_amount | own_transfer_out_other_banks | payroll_employees | card_sales | pos_volume | ecom_volume | avg_balance | dpd_days | digital_logins |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-02 | 3,070,954 | 2,776,728 | 77,287 | 13 | 1,959,793 | 1,959,793 | 0 | 2,005,598 | 0 | 29 |
| 2025-03 | 2,966,711 | 2,802,285 | 57,015 | 13 | 1,893,268 | 1,893,268 | 0 | 1,929,226 | 0 | 32 |
| 2025-04 | 2,342,832 | 2,279,511 | 22,685 | 13 | 1,495,127 | 1,495,127 | 0 | 1,673,093 | 0 | 35 |
| 2025-05 | 2,443,625 | 2,361,892 | 10,579 | 13 | 1,559,450 | 1,559,450 | 0 | 1,634,009 | 0 | 28 |
| 2025-06 | 2,705,461 | 2,470,687 | 39,601 | 13 | 1,726,546 | 1,726,546 | 0 | 1,784,909 | 0 | 34 |
| 2025-07 | 2,428,628 | 2,337,522 | 8,194 | 13 | 1,549,880 | 1,549,880 | 0 | 1,792,898 | 0 | 28 |
| 2025-08 | 2,687,564 | 2,476,394 | 52,735 | 13 | 1,715,125 | 1,715,125 | 0 | 1,658,372 | 0 | 31 |
| 2025-09 | 2,733,500 | 2,746,365 | 138,736 | 12 | 1,744,440 | 1,744,440 | 0 | 2,100,334 | 0 | 26 |
| 2025-10 | 2,883,512 | 2,904,443 | 244,719 | 11 | 1,840,173 | 1,840,173 | 0 | 1,733,786 | 0 | 35 |
| 2025-11 | 2,463,807 | 2,598,000 | 302,053 | 9 | 1,572,330 | 1,572,330 | 0 | 1,756,766 | 0 | 27 |


### Step 2. Detection: baseline and change

Case **ALM-00024** opened 2025-11-30 · tier **alert** · detector `persistent_breach_monthly_v1[level6_sector]` · corroborated by persistent_breach_monthly_v1[level6_sector], persistent_breach_monthly_v1[level6] · Hijri events in window: none.


Measure: **Payroll through the bank** (`payroll_amount`)

| Month | Actual | Expected: own level | Expected: level + sector peers | z (sector-adjusted) |
|---|---:|---:|---:|---:|
| 2025-06 | 92,606 | 92,655 | 93,752 | -0.23 |
| 2025-07 | 92,415 | 92,022 | 92,358 | 0.01 |
| 2025-08 | 91,331 | 92,022 | 92,186 | -0.18 |
| 2025-09 | 83,884 | 91,998 | 92,821 | -1.93 |
| 2025-10 | 77,459 | 91,903 | 92,634 | -3.40 |
| 2025-11 | 63,270 | 91,903 | 92,138 | -7.09 |


All cases for this customer: ALM-00024 2025-11-30 alert `payroll_amount`; ALM-00061 2026-02-28 alert `inflow_amount`; ALM-00112 2026-05-31 alert `inflow_amount`


### Step 3. Diagnosis and gating

| Hypothesis | Evidence for | Evidence against | Score | Label |
|---|---:|---:|---:|---|
| seasonal | 0.00 | 0.65 | 0.00 | Ruled out |
| contraction | 0.00 | 0.25 | 0.00 | Ruled out |
| deterioration | 1.41 | 0.00 | 1.00 | Strong evidence |


Verdict **deterioration**, confidence high, scope multi_product, persistence persistent. Rule: verdict if top score >= 0.3 and margin >= 0.2; else inconclusive.


### Step 4. AI investigation (evidence the agent reads)

| ID | Tool | Supports | Direction | Strength | Evidence |
|---|---|---|---|---:|---|
| DAT-1 | data_coverage_check | none | missing | 0.00 | Feed completeness is not recorded in this dataset; reported zeros are taken as observed zeros |
| BAS-1 | baseline_calendar_check | seasonal | against | 0.27 | Payroll through the bank is -19.1% against the expectation that already allows for sector peers in the same months (Hijri events in window: none). |
| SEC-1 | sector_compare | seasonal | against | 0.38 | The customer is -18.6% against its own level while its sector median is 0.3% (19 peers): a customer-specific change. |
| INF-1 | inflow_outflow_compare | none | neutral | 0.00 | Money in is steady (3.8%): the change is confined to one product. |
| TRA-1 | transfer_destination_check | deterioration | for | 0.90 | Transfers to the customer's own accounts at other banks average SAR 228,503 a month, 5.69 times the usual SAR 40,141 (8.6% of usual monthly money in). |
| TRA-2 | transfer_destination_check | deterioration | missing | 0.00 | Verification that the receiving accounts belong to the customer (the source data asserts ownership but records no verification) |
| PRO-1 | product_usage_check | deterioration | for | 0.36 | Payroll through this bank now covers 9 employees against a usual 13 (-30.8%), while the company's recorded headcount is 14. |
| PRO-2 | product_usage_check | contraction | against | 0.25 | A shrinking business usually still pays its remaining staff here; payroll leaving faster than the business points elsewhere. |
| INT-1 | interactions_check | deterioration | for | 0.15 | Management or signatory change recorded (EV-000178, EV-000183, EV-000264); new decision-makers may review banking relationships. |
| PER-1 | persistence_check | none | neutral | 0.00 | Payroll through the bank was below the expected range in 3 of the last 3 months and remains below it. |


Template report: gate **PASSED**.

- [fact] Transfers to the customer's own accounts at other banks average SAR 228,503 a month, 5.69 times the usual SAR 40,141 (8.6% of usual monthly money in). TRA-1
- [fact] The customer is -18.6% against its own level while its sector median is 0.3% (19 peers): a customer-specific change. SEC-1
- [fact] Payroll through this bank now covers 9 employees against a usual 13 (-30.8%), while the company's recorded headcount is 14. PRO-1
- [fact] Payroll through the bank is -19.1% against the expectation that already allows for sector peers in the same months (Hijri events in window: none). BAS-1
- [fact] Management or signatory change recorded (EV-000178, EV-000183, EV-000264); new decision-makers may review banking relationships. INT-1
- [fact] Money in is steady (3.8%): the change is confined to one product. INF-1
- [fact] Payroll through the bank was below the expected range in 3 of the last 3 months and remains below it. PER-1
- [assumption] The business appears active while part of its activity no longer runs through this bank; the cause is not known. TRA-1 PRO-1 INT-1
- [unknown] Feed completeness is not recorded in this dataset; reported zeros are taken as observed zeros 
- [unknown] Verification that the receiving accounts belong to the customer (the source data asserts ownership but records no verification) 
- [unknown] The customer's activity at other banks (not visible to this bank) 
- [unknown] The reason behind the change (pricing, service, a competing offer, or business conditions) 


**Local open-weight model (qwen3:8b, en) — mode local:** tools called data_coverage_check, baseline_calendar_check, sector_compare, inflow_outflow_compare, transfer_destination_check, product_usage_check; attempts 1; gate **PASSED**; 16s.

> The customer's business activity through this bank has deteriorated, with signs of declining payroll and increased transfers to other banks.

> - [fact] Payroll through the bank is -19.1% against the expectation that already allows for sector peers in the same months. BAS-1
> - [fact] The customer is -18.6% against its own level while its sector median is 0.3% (19 peers): a customer-specific change. SEC-1
> - [fact] Transfers to the customer's own accounts at other banks average SAR 228,503 a month, 5.69 times the usual SAR 40,141 (8.6% of usual monthly money in). TRA-1
> - [fact] Payroll through this bank now covers 9 employees against a usual 13 (-30.8%), while the company's recorded headcount is 14. PRO-1
> - [assumption] A shrinking business usually still pays its remaining staff here; payroll leaving faster than the business points elsewhere. PRO-2


**Local open-weight model (qwen3:8b, ar) — mode local:** tools called data_coverage_check, baseline_calendar_check, sector_compare, inflow_outflow_compare, transfer_destination_check, product_usage_check; attempts 2; gate **BLOCKED -> downgraded to INCONCLUSIVE**; 26s.

> Inconclusive: the draft report was blocked by the evidence gate

> - [unknown] The draft explanation contained claims that could not be traced to evidence, so it was withheld. The underlying evidence remains available for review. 


First draft gate findings: statement 0: forbidden claim 'منافس'; statement 1: forbidden claim 'منافس'; statement 2: 3.8% is stated in the opposite direction to the cited evidence; statement 2: forbidden claim 'منافس'


### Step 5. Explanation

- **What changed:** Payroll through the bank -19.1% against the sector-adjusted expectation (trigger `payroll_amount`).
- **When:** the 3 months Sep 2025 to Nov 2025; case opened at month end 2025-11-30.
- **Why it matters:** WASHEEJ's assessment is **deterioration** (Possible relationship deterioration (several products)).
- **Evidence for:** Transfers to the customer's own accounts at other banks average SAR 228,503 a month, 5.69 times the usual SAR 40,141 (8.6% of usual monthly money in). [TRA-1] / Payroll through this bank now covers 9 employees against a usual 13 (-30.8%), while the company's recorded headcount is 14. [PRO-1] / Management or signatory change recorded (EV-000178, EV-000183, EV-000264); new decision-makers may review banking relationships. [INT-1]
- **Alternative explanations / evidence against:** none recorded
- **Missing information:** Feed completeness is not recorded in this dataset; reported zeros are taken as observed zeros; Verification that the receiving accounts belong to the customer (the source data asserts ownership but records no verification); The customer's activity at other banks (not visible to this bank); The reason behind the change (pricing, service, a competing offer, or business conditions)
- **Confidence:** high (rule: verdict if top score >= 0.3 and margin >= 0.2; else inconclusive). Scores are evidence balances, not probabilities.


### Step 6. Recommendation (a person decides)

**PB-DET-01 · RM relationship review (relationship-wide)**

1. RM calls the customer to review service quality and changing needs
1. Review recent service incidents, pricing and turnaround times internally before the call
1. Check whether the current banking package still fits the customer's operations
1. Record the customer's stated reasons in the CRM

Never: Contact the customer automatically; Offer discounts, fee waivers or financing without an eligibility and suitability check; Tell the customer the bank believes it is moving to a competitor.

Affected products: PAYROLL, XFER. Eligibility is the bank's recorded eligibility only. Any product, pricing or financing discussion needs the bank's suitability and credit checks; nothing is offered automatically.


### Step 7. RM workspace

Open `streamlit run app/app.py`, choose dataset **team_v1**, RM **RM-008**, month **2025-11-30**, case **ALM-00024** (see `deliverables/stage2/screens/`).


### Step 8. Outcome and measurement


Demo RM decision recorded: **approve** (evidence_convincing), action PB-DET-01, report sha256 7001083a6135… in `data\processed\synthetic\team_demo_workspace\decisions.jsonl`.


Outcome tracker: status **continued_decline**; Payroll through the bank in the alert window -18.5% vs the pre-alert level; -94.7% over the 3 month(s) after the action. Observed payroll_amount in the 3 months after the action against the pre-alert level (follow_up_weeks_available counts MONTHS for monthly data). Not evidence that the action caused it.


**Answer key (hidden from the pipeline, revealed only here):** scenario S08 (management_change); onset 2025-12 (decline).



## C. Normal seasonal change

Dataset `team_v1` · customer `CL-00022` · food_restaurants · medium

**Expected behaviour (written before the run):** a seasonal verdict that closes without an RM task (seasonal cases are not queued).

### Step 0. How this company's data was created

Taken from the team's approved populated workbook. The team's generator script was not supplied, so the generation steps cannot be replayed; the workbook README says: customers, scenario per customer, 24 months of normal behaviour with sector seasonality, scenario signals pressed in before the onset, related events, labels by rule, noise.


### Step 1. Ingestion and validation

Validation status **warn**: 34 checks, 0 failures, 6 documented warnings. Recent monthly rows for this customer (SYNTHETIC, SAR):


| Month | inflow_amount | outflow_amount | own_transfer_out_other_banks | payroll_employees | card_sales | pos_volume | ecom_volume | avg_balance | dpd_days | digital_logins |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-11 | 8,220,016 | 7,737,061 | 229,216 | 180 | 4,925,552 | 4,925,552 | 0 | 2,847,997 | 0 | 153 |
| 2025-12 | 8,355,479 | 7,838,919 | 28,735 | 180 | 5,006,724 | 5,006,724 | 0 | 2,843,141 | 0 | 183 |
| 2026-01 | 6,759,847 | 6,482,991 | 5,781 | 180 | 4,050,598 | 4,050,598 | 0 | 2,810,290 | 0 | 166 |
| 2026-02 | 8,730,745 | 7,978,587 | 6,403 | 180 | 5,231,588 | 5,231,588 | 0 | 2,925,736 | 0 | 176 |
| 2026-03 | 8,794,149 | 8,351,331 | 75,852 | 180 | 5,269,581 | 5,269,581 | 0 | 2,878,798 | 0 | 151 |
| 2026-04 | 4,822,142 | 4,532,777 | 70,704 | 180 | 2,889,497 | 2,889,497 | 0 | 2,938,643 | 0 | 154 |
| 2026-05 | 7,339,592 | 6,897,606 | 103,029 | 180 | 4,397,990 | 4,397,990 | 0 | 2,749,822 | 0 | 167 |
| 2026-06 | 7,909,769 | 7,141,808 | 115,811 | 180 | 4,739,648 | 4,739,648 | 0 | 3,280,866 | 0 | 120 |
| 2026-07 | 5,644,305 | 5,129,432 | 135,436 | 181 | 3,382,149 | 3,382,149 | 0 | 2,809,639 | 0 | 140 |
| 2026-08 | 6,447,959 | 5,818,493 | 77,250 | 181 | 3,863,710 | 3,863,710 | 0 | 2,687,075 | 0 | 139 |


### Step 2. Detection: baseline and change

Case **ALM-00166** opened 2026-08-31 · tier **watch** · detector `persistent_breach_monthly_v1[level6]` · corroborated by persistent_breach_monthly_v1[level6] · Hijri events in window: none.


Measure: **Money in** (`inflow_amount`)

| Month | Actual | Expected: own level | Expected: level + sector peers | z (sector-adjusted) |
|---|---:|---:|---:|---:|
| 2026-03 | 8,794,149 | 7,720,487 | 9,047,190 | -0.24 |
| 2026-04 | 4,822,142 | 7,720,487 | 6,040,729 | -2.11 |
| 2026-05 | 7,339,592 | 8,033,022 | 7,688,182 | -0.38 |
| 2026-06 | 7,909,769 | 8,287,483 | 7,601,965 | 0.34 |
| 2026-07 | 5,644,305 | 8,287,483 | 7,263,258 | -2.18 |
| 2026-08 | 6,447,959 | 7,831,858 | 7,270,075 | -0.99 |


### Step 3. Diagnosis and gating

| Hypothesis | Evidence for | Evidence against | Score | Label |
|---|---:|---:|---:|---|
| seasonal | 1.50 | 0.00 | 1.00 | Strong evidence |
| contraction | 0.13 | 0.00 | 0.13 | Weak evidence |
| deterioration | 0.00 | 0.00 | 0.00 | Weak evidence |


Verdict **seasonal**, confidence high, scope n/a, persistence persistent. Rule: verdict if top score >= 0.4 and margin >= 0.3; else inconclusive.


### Step 4. AI investigation (evidence the agent reads)

| ID | Tool | Supports | Direction | Strength | Evidence |
|---|---|---|---|---:|---|
| DAT-1 | data_coverage_check | none | missing | 0.00 | Feed completeness is not recorded in this dataset; reported zeros are taken as observed zeros |
| BAS-1 | baseline_calendar_check | seasonal | for | 0.55 | Money in is -18.0% against its own recent level but -9.6% after allowing for how sector peers moved in the same months (Hijri events in window: none): the sector moved the same way. |
| BAS-2 | baseline_calendar_check | seasonal | for | 0.45 | Against the same months last year money in is -6.1%: last year showed the same dip. |
| SEC-1 | sector_compare | seasonal | for | 0.50 | The customer (-18.0%) moves with its sector (median -10.5% across 23 peers). |
| INF-1 | inflow_outflow_compare | contraction | for | 0.13 | Money in changed -10.7% and operating payments changed -15.0%: payments follow collections down. This fits a shrinking business, and also the whole relationship moving. |
| PRO-1 | product_usage_check | none | neutral | 0.00 | No product drop-off detected across 3 products held. |
| INT-1 | interactions_check | none | neutral | 0.00 | No recorded interactions in the last 120 days. |
| PER-1 | persistence_check | none | neutral | 0.00 | Money in was below the expected range in 1 of the last 3 months and remains below it. |


Template report: gate **PASSED**.

- [fact] Money in is -18.0% against its own recent level but -9.6% after allowing for how sector peers moved in the same months (Hijri events in window: none): the sector moved the same way. BAS-1
- [fact] The customer (-18.0%) moves with its sector (median -10.5% across 23 peers). SEC-1
- [fact] Against the same months last year money in is -6.1%: last year showed the same dip. BAS-2
- [fact] Money in changed -10.7% and operating payments changed -15.0%: payments follow collections down. This fits a shrinking business, and also the whole relationship moving. INF-1
- [fact] No product drop-off detected across 3 products held. PRO-1
- [fact] No recorded interactions in the last 120 days. INT-1
- [fact] Money in was below the expected range in 1 of the last 3 months and remains below it. PER-1
- [assumption] The movement reflects the customer's normal calendar pattern rather than a change in the relationship. BAS-1 BAS-2 SEC-1
- [unknown] Feed completeness is not recorded in this dataset; reported zeros are taken as observed zeros 
- [unknown] The customer's activity at other banks (not visible to this bank) 
- [unknown] The reason behind the change (pricing, service, a competing offer, or business conditions) 


### Step 5. Explanation

- **What changed:** Card sales (POS + e-commerce) -18.0%; Money in -18.0%; Digital logins -19.8%; POS sales -18.0% against the sector-adjusted expectation (trigger `inflow_amount`).
- **When:** the 3 months Jun 2026 to Aug 2026; case opened at month end 2026-08-31.
- **Why it matters:** WASHEEJ's assessment is **seasonal** (Seasonal movement, no action needed).
- **Evidence for:** Money in is -18.0% against its own recent level but -9.6% after allowing for how sector peers moved in the same months (Hijri events in window: none): the sector moved the same way. [BAS-1] / The customer (-18.0%) moves with its sector (median -10.5% across 23 peers). [SEC-1] / Against the same months last year money in is -6.1%: last year showed the same dip. [BAS-2]
- **Alternative explanations / evidence against:** Money in changed -10.7% and operating payments changed -15.0%: payments follow collections down. This fits a shrinking business, and also the whole relationship moving. [INF-1]
- **Missing information:** Feed completeness is not recorded in this dataset; reported zeros are taken as observed zeros; The customer's activity at other banks (not visible to this bank); The reason behind the change (pricing, service, a competing offer, or business conditions)
- **Confidence:** high (rule: verdict if top score >= 0.4 and margin >= 0.3; else inconclusive). Scores are evidence balances, not probabilities.


### Step 6. Recommendation (a person decides)

**PB-SEA-01 · No action: seasonal pattern**

1. Close the alert as seasonal
1. Re-check automatically after the calendar event ends

Never: Contact the customer automatically; Offer discounts, fee waivers or financing without an eligibility and suitability check; Tell the customer the bank believes it is moving to a competitor.

Affected products: none recorded. Eligibility is the bank's recorded eligibility only. Any product, pricing or financing discussion needs the bank's suitability and credit checks; nothing is offered automatically.


### Step 7. RM workspace

Open `streamlit run app/app.py`, choose dataset **team_v1**, RM **RM-008**, month **2026-08-31**, case **ALM-00166** (see `deliverables/stage2/screens/`).


### Step 8. Outcome and measurement


Outcome tracker: status **recovered**; Money in in the alert window -10.7% vs the pre-alert level; 9.2% over the 2 month(s) after the action. Observed inflow_amount in the 3 months after the action against the pre-alert level (follow_up_weeks_available counts MONTHS for monthly data). Not evidence that the action caused it.


**Answer key (hidden from the pipeline, revealed only here):** scenario S10 (normal_seasonality); no onset.



## D. Incomplete data: a feed gap

Dataset `team_gen_dev` · customer `CL-90133` · construction · small

**Expected behaviour (written before the run):** no deterioration case during the gap; the same data read naively (zeros trusted) would open one.

### Step 0. How this company's data was created

1. profile: sector مقاولات, segment صغيرة, seed 11
2. products: CASA PAYROLL; 34 employees; usual money in about SAR 1,140,397 a month
3. normal months: sector seasonality, trend and 6% monthly noise
4. scenario S13 feed gap: months 13 and 14 not received (reported as zeros by the extract)
5. events: 4 interactions (0 scenario-related)
6. labels: 21 label months, 0 positive (hidden from detection)


### Step 1. Ingestion and validation

Validation status **warn**: 34 checks, 0 failures, 2 documented warnings. Recent monthly rows for this customer (SYNTHETIC, SAR):


| Month | inflow_amount | outflow_amount | own_transfer_out_other_banks | payroll_employees | card_sales | pos_volume | ecom_volume | avg_balance | dpd_days | digital_logins |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-11 | 1,354,196 | 1,238,788 | 28,637 | 33 | 0 | 0 | 0 | 451,242 | 0 | 59 |
| 2025-12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-01 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-02 | 1,371,007 | 1,147,725 | 27,926 | 33 | 0 | 0 | 0 | 455,586 | 0 | 64 |
| 2026-03 | 1,240,342 | 1,101,231 | 52,198 | 33 | 0 | 0 | 0 | 387,932 | 0 | 58 |
| 2026-04 | 1,335,268 | 1,245,424 | 43,288 | 33 | 0 | 0 | 0 | 413,687 | 0 | 60 |
| 2026-05 | 1,177,441 | 1,020,544 | 19,013 | 33 | 0 | 0 | 0 | 445,544 | 0 | 73 |
| 2026-06 | 1,002,233 | 893,074 | 22,004 | 33 | 0 | 0 | 0 | 340,267 | 0 | 62 |
| 2026-07 | 1,071,654 | 1,013,547 | 22,356 | 33 | 0 | 0 | 0 | 364,034 | 0 | 57 |
| 2026-08 | 1,074,198 | 895,704 | 36,848 | 33 | 0 | 0 | 0 | 383,374 | 0 | 57 |

Feed status: months **not received**: 2025-12, 2026-01 (the extract shows them as zeros).


### Steps 2-3. Detection with and without feed-coverage awareness

- **WASHEEJ (coverage-aware):** months not received are unknown, not zero. Cases for this customer: 1 (ALM-00261 2026-08-31 inflow_amount).

- **Same data, trusting the reported zeros:** 1 case(s): ALM-00071 2025-12-31 `product_dormancy:PAYROLL` -> **deterioration**


This is why the coverage table matters: without it, a feed gap looks exactly like a customer leaving. Any later case for this customer is unrelated to the gap and is not walked through here.


**Answer key (hidden from the pipeline, revealed only here):** scenario S13 (data_feed_gap); onset 2025-12 (feed_gap).



## E. Same signal, different meaning: payroll headcount falls in both companies

Company E1 moves payroll away; company E2 is in financial distress. Both lose payroll through the bank. WASHEEJ separates them on arrears, credit-limit use, transfers to other banks and money in.


- `CL-00026` case ALM-00015 (2025-10-31, `payroll_amount`): **deterioration** → RM relationship review (relationship-wide). Key evidence: Payroll through this bank now covers 21 employees against a usual 35 (-40.0%), while the company's recorded headcount is 36. [PRO-1, deterioration for] / A shrinking business usually still pays its remaining staff here; payroll leaving faster than the business points elsewhere. [PRO-2, contraction against]

- `CL-00019` case ALM-00009 (2025-09-30, `inflow_amount`): **contraction** → Business-health check-in. Key evidence: No rise in transfers to own accounts at other banks (SAR 3,801 a month against a usual SAR 10,232). [TRA-1, deterioration against] / Repayments are up to 65 days past due and the credit limit is 89.9% used (usually 74.7%): signs of financial strain. [DIS-1, contraction for] / Arrears point to the customer's own finances rather than a move of activity. [DIS-2, deterioration against]


Answer key: `CL-00026` = S01 (payroll_migration); `CL-00019` = S09 (financial_distress).


## F. Warning, RM action, then recovery (measurement)

Dataset `team_gen_dev` · customer `CL-90141` · logistics · medium

**Expected behaviour (written before the run):** a deterioration case, an RM decision recorded in the append-only log, and a later outcome measured as recovered. The tracker describes what happened; it cannot show the action caused it.

### Step 0. How this company's data was created

1. profile: sector لوجستيات, segment متوسطة, seed 11
2. products: CASA PAYROLL POS WCF; 130 employees; usual money in about SAR 3,680,745 a month
3. normal months: sector seasonality, trend and 6% monthly noise
4. scenario S14 warning then recovery: payroll -35% and transfers out rise, RM meets the customer, both recover
5. events: 11 interactions (2 scenario-related)
6. labels: 21 label months, 0 positive (hidden from detection)


### Step 1. Ingestion and validation

Validation status **warn**: 34 checks, 0 failures, 2 documented warnings. Recent monthly rows for this customer (SYNTHETIC, SAR):


| Month | inflow_amount | outflow_amount | own_transfer_out_other_banks | payroll_employees | card_sales | pos_volume | ecom_volume | avg_balance | dpd_days | digital_logins |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-08 | 3,492,114 | 3,273,042 | 103,545 | 126 | 2,190,057 | 2,190,057 | 0 | 1,549,339 | 0 | 112 |
| 2025-09 | 4,375,467 | 4,093,292 | 55,733 | 126 | 2,709,940 | 2,709,940 | 0 | 2,620,189 | 0 | 102 |
| 2025-10 | 3,859,512 | 3,901,677 | 86,960 | 126 | 2,644,348 | 2,644,348 | 0 | 1,837,532 | 0 | 117 |
| 2025-11 | 4,129,696 | 3,966,685 | 61,121 | 126 | 2,669,605 | 2,669,605 | 0 | 2,304,963 | 0 | 128 |
| 2025-12 | 4,308,957 | 4,011,608 | 122,600 | 126 | 2,744,877 | 2,744,877 | 0 | 2,128,316 | 0 | 119 |
| 2026-01 | 3,887,063 | 3,467,662 | 55,610 | 126 | 2,346,705 | 2,346,705 | 0 | 1,569,858 | 0 | 120 |
| 2026-02 | 4,049,517 | 3,601,223 | 75,852 | 126 | 2,599,397 | 2,599,397 | 0 | 1,967,190 | 0 | 121 |
| 2026-03 | 3,922,326 | 3,688,112 | 63,655 | 126 | 2,521,606 | 2,521,606 | 0 | 1,825,985 | 0 | 125 |
| 2026-04 | 4,219,303 | 4,010,378 | 257,018 | 111 | 2,485,470 | 2,485,470 | 0 | 2,289,698 | 0 | 113 |
| 2026-05 | 4,665,006 | 4,894,296 | 609,260 | 97 | 2,869,186 | 2,869,186 | 0 | 2,402,318 | 0 | 110 |


### Step 2. Detection: baseline and change

Case **ALM-00188** opened 2026-05-31 · tier **watch** · detector `interaction_signal_v1` · corroborated by interaction_signal_v1 · Hijri events in window: eid_al_adha_hajj, eid_al_fitr, ramadan.


Measure: **Money in** (`inflow_amount`)

| Month | Actual | Expected: own level | Expected: level + sector peers | z (sector-adjusted) |
|---|---:|---:|---:|---:|
| 2025-12 | 4,308,957 | 4,047,144 | 4,301,501 | 0.02 |
| 2026-01 | 3,887,063 | 3,933,755 | 4,048,500 | -0.72 |
| 2026-02 | 4,049,517 | 3,992,430 | 3,936,304 | 0.54 |
| 2026-03 | 3,922,326 | 4,154,130 | 4,111,417 | -0.90 |
| 2026-04 | 4,219,303 | 4,006,632 | 3,867,704 | 1.66 |
| 2026-05 | 4,665,006 | 4,089,419 | 4,004,574 | 2.74 |


All cases for this customer: ALM-00188 2026-05-31 watch `interaction_signal:EXIT_OR_OFFER`; ALM-00216 2026-06-30 alert `payroll_amount`; ALM-00276 2026-09-30 alert `payroll_amount`


### Step 3. Diagnosis and gating

| Hypothesis | Evidence for | Evidence against | Score | Label |
|---|---:|---:|---:|---|
| seasonal | 0.00 | 0.00 | 0.00 | Weak evidence |
| contraction | 0.00 | 0.30 | 0.00 | Ruled out |
| deterioration | 1.30 | 0.60 | 0.70 | Strong evidence |


Verdict **deterioration**, confidence high, scope multi_product, persistence temporary. Rule: verdict if top score >= 0.4 and margin >= 0.3; else inconclusive.


### Step 4. AI investigation (evidence the agent reads)

| ID | Tool | Supports | Direction | Strength | Evidence |
|---|---|---|---|---:|---|
| DAT-1 | data_coverage_check | none | neutral | 0.00 | All 9 months used for this alert were received in full. |
| BAS-1 | baseline_calendar_check | none | neutral | 0.00 | Money in is 4.5% against its own level: no material drop. |
| SEC-1 | sector_compare | none | neutral | 0.00 | The customer (4.5%) and its sector (median -0.3%) show no material drop. |
| INF-1 | inflow_outflow_compare | deterioration | against | 0.20 | Money in is steady (4.1%) against its recent level. |
| TRA-1 | transfer_destination_check | deterioration | for | 0.90 | Transfers to the customer's own accounts at other banks average SAR 309,978 a month, 3.9 times the usual SAR 79,389 (7.7% of usual monthly money in). |
| TRA-2 | transfer_destination_check | deterioration | missing | 0.00 | Verification that the receiving accounts belong to the customer (the source data asserts ownership but records no verification) |
| PRO-1 | product_usage_check | none | neutral | 0.00 | No product drop-off detected across 5 products held. |
| ENG-1 | engagement_check | deterioration | against | 0.10 | Digital use is steady (-1.6%). |
| INT-1 | interactions_check | deterioration | for | 0.40 | 1 of 2 interactions in the last 120 days mention an external offer or moving business (EV-000713). |
| PER-1 | persistence_check | contraction | against | 0.30 | Money in was below range for 0 months but the latest month is back within the expected range: possibly a temporary disruption. |
| PER-2 | persistence_check | deterioration | against | 0.30 | The latest month is back within the expected range. |


Template report: gate **PASSED**.

- [fact] Transfers to the customer's own accounts at other banks average SAR 309,978 a month, 3.9 times the usual SAR 79,389 (7.7% of usual monthly money in). TRA-1
- [fact] 1 of 2 interactions in the last 120 days mention an external offer or moving business (EV-000713). INT-1
- [fact] The latest month is back within the expected range. PER-2
- [fact] Money in is steady (4.1%) against its recent level. INF-1
- [fact] Digital use is steady (-1.6%). ENG-1
- [fact] All 9 months used for this alert were received in full. DAT-1
- [fact] Money in is 4.5% against its own level: no material drop. BAS-1
- [fact] The customer (4.5%) and its sector (median -0.3%) show no material drop. SEC-1
- [fact] No product drop-off detected across 5 products held. PRO-1
- [assumption] The business appears active while part of its activity no longer runs through this bank; the cause is not known. TRA-1 INT-1
- [unknown] Verification that the receiving accounts belong to the customer (the source data asserts ownership but records no verification) 
- [unknown] The customer's activity at other banks (not visible to this bank) 
- [unknown] The reason behind the change (pricing, service, a competing offer, or business conditions) 


### Step 5. Explanation

- **What changed:** Payroll through the bank -11.3% against the sector-adjusted expectation (trigger `interaction_signal:EXIT_OR_OFFER`).
- **When:** the 3 months Mar 2026 to May 2026; case opened at month end 2026-05-31.
- **Why it matters:** WASHEEJ's assessment is **deterioration** (Possible relationship deterioration (several products)).
- **Evidence for:** Transfers to the customer's own accounts at other banks average SAR 309,978 a month, 3.9 times the usual SAR 79,389 (7.7% of usual monthly money in). [TRA-1] / 1 of 2 interactions in the last 120 days mention an external offer or moving business (EV-000713). [INT-1]
- **Alternative explanations / evidence against:** The latest month is back within the expected range. [PER-2] / Money in is steady (4.1%) against its recent level. [INF-1] / Digital use is steady (-1.6%). [ENG-1]
- **Missing information:** Verification that the receiving accounts belong to the customer (the source data asserts ownership but records no verification); The customer's activity at other banks (not visible to this bank); The reason behind the change (pricing, service, a competing offer, or business conditions)
- **Confidence:** high (rule: verdict if top score >= 0.4 and margin >= 0.3; else inconclusive). Scores are evidence balances, not probabilities.


### Step 6. Recommendation (a person decides)

**PB-DET-01 · RM relationship review (relationship-wide)**

1. RM calls the customer to review service quality and changing needs
1. Review recent service incidents, pricing and turnaround times internally before the call
1. Check whether the current banking package still fits the customer's operations
1. Record the customer's stated reasons in the CRM

Never: Contact the customer automatically; Offer discounts, fee waivers or financing without an eligibility and suitability check; Tell the customer the bank believes it is moving to a competitor.

Affected products: XFER. Eligibility is the bank's recorded eligibility only. Any product, pricing or financing discussion needs the bank's suitability and credit checks; nothing is offered automatically.


### Step 7. RM workspace

Open `streamlit run app/app.py`, choose dataset **team_gen_dev**, RM **RM-005**, month **2026-05-31**, case **ALM-00188** (see `deliverables/stage2/screens/`).


### Step 8. Outcome and measurement


Demo RM decision recorded: **approve** (matches_rm_knowledge), action PB-DET-01, report sha256 bc9d101388e8… in `data\processed\synthetic\team_demo_workspace\decisions.jsonl`.


Outcome tracker: status **continued_decline**; Payroll through the bank in the alert window -12.2% vs the pre-alert level; -23.2% over the 3 month(s) after the action. Observed payroll_amount in the 3 months after the action against the pre-alert level (follow_up_weeks_available counts MONTHS for monthly data). Not evidence that the action caused it.


**Answer key (hidden from the pipeline, revealed only here):** scenario S14 (warning_then_recovery); onset 2026-07 (recovery_case).

