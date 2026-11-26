# WASHEEJ data intelligence, Phase 1: current data gap analysis

**Date:** 26 Nov 2026. **Branch:** `data-intelligence` (from `early-detection-v3`, `ab977b2`).
**Scope:** audit and research only. No data was generated and no detection code was changed.
**All WASHEEJ data is SYNTHETIC.** No figure here measures STC Bank customers.

**Evidence labels**
- **[V]** verified in this repository: code read or measured.
- **[P]** published evidence. The reference table (section 9) says how much of each source was read.
- **[I]** industry reasoning or consultancy material, not peer-reviewed.
- **[H]** hypothesis: plausible, untested for corporate relationship attrition.

---

## 1. Executive summary

1. **The richer data already existed and was aggregated away.**
   - The repository's first generator (`washeej/sim/generator.py`, weekly path) produces:
     - individual transactions with counterparty IDs and counterparty banks;
     - daily end-of-day balances;
     - payer pools with switch dates;
     - sweeps to the customer's own accounts at other banks [V].
   - A later design (`docs/data_foundation_v2`, 18–19 Nov) specified event-level tables with four timestamps, an as-of read rule and a 25-scenario stage model. It was not built.
   - The product moved to the team's approved **monthly** workbook schema on 20 Nov (`efbcaf8`). That schema has no transactions, counterparties, daily balances or payroll files.
   - Most of what this program asks for is therefore a revival and extension of existing work, not a new invention.
2. **The present data cannot answer the 75% question, and richer synthetic data alone cannot either.**
   - Whether 75% of deteriorating relationships leave a discriminative trace 60 days ahead is a property of **real customers**. No source in the repository, and none we found in the literature, measures it for corporate attrition.
   - A generator can only encode an assumption about it.
   - Phase 2 therefore makes that assumption explicit: lead-time **regimes**, frozen in advance, with every result reported per regime.
   - What a real pilot must measure is listed in section 8.
3. **The current monthly generator decides much of the early-detection result by construction:**
   - Onset is the **end** of a 2–6 month decline ramp. The weekly generator uses the **start** of its ramp, so the two generations disagree.
   - Every declining customer has exactly one scenario.
   - RM notes are scripted at fixed offsets before onset.
   - Healthy look-alikes exist for only some signal families.
   - All datasets share one 24-month calendar, so no out-of-time test is possible.
4. **What we measured** (early-detection v3, [V]):
   - Under the strict 60-day rule, the original system warns **6.9%** of decliners on the seen 4,000-customer holdout.
   - An oracle that knows each scenario's key metric finds a usable signal for at most **about 49%**.
   - Money fields move early in about a third of decliners, but the same move appears in about half of healthy customers.
   - Only payroll headcount separates the groups at 60 days, by about 3–4 times, and it moves early in just 10% of decliners.
5. **Highest-priority improvements** (section 7):
   1. explicit, regime-based lead-time ground truth with zero-lead and no-footprint cases;
   2. event-level counterparty data (payers, payees, own-account flows) with realistic churn in healthy customers;
   3. daily balances;
   4. payroll files per cycle;
   5. a longer history with variable start dates;
   6. a healthy twin for every signal family.

   **None of these is claimed to improve performance until it is tested** (Phase 4).

---

## 2. Current dataset architecture [V]

| Generation | Generator | Grain | What it contains | Used by |
|---|---|---|---|---|
| G0, weekly ledger (17 Nov) | `washeej/sim/generator.py` | Transaction, daily | 16 flow types, 10 products, counterparty ID and bank, `is_own_account`, daily end-of-day balances, facilities, product holdings with dates, injected data defects. About 2.3 million transactions for 400 customers over 4 years | Weekly path, old Streamlit app, tests. **Not** the current product |
| G1, team workbook v1 | `washeej/sim/team_generator.py` (frozen, hash-tested) | Customer-month, events | The approved workbook: `customers`, `products`, `monthly` (23 columns), `events` (RM and service interactions), hidden labels | Phase 3, `team_bench_*` |
| G2, team workbook v2 | `washeej/sim/team_generator_v2.py` | Customer-month, events | Same schema. 16 scenarios, 17 look-alikes, `--extended` and `--stress` flags, two noise regimes | Product, detection loop, early-detection v3 |
| Design only | `docs/data_foundation_v2/` | Event level, four timestamps | Logical model, 21 indicator specifications, 25 scenarios with stage model, DQ plan. **Not implemented** | n/a |

### Monthly schema used by the product (G2)
- **customers:** sector, size band, revenue band, `employees_count`, service model, RM, `other_banks_count`.
- **monthly** (one row per customer and month): average and end-of-month balance; inflow count and amount; outflow count and amount; `own_transfer_out_other_banks`; payroll employees and amount; POS and e-commerce volume; active POS terminals; loan outstanding, utilisation, DPD; active products; digital logins; active users; failed transactions; bank revenue.
- **products:** open date, status, close date.
- **events:** date, channel, type, Arabic text, sentiment, status, resolution days.
- **data_coverage:** received or missing, per customer and month.
- **hidden:** labels (`decline_next_90d`, `change_onset_month`, scenario), truth, scenario catalogue, product close reasons, simulator alerts.

**How the engine consumes it** (`washeej/team/monthly.py`):
- **Core measures** (money in, payroll amount, card sales) can raise alerts.
- **Support measures** (balance, logins, POS, e-commerce) can raise only watches.
- Product stops and service and interaction signals also open cases.
- Eleven evidence checks read the same monthly rows and the events table.

---

## 3. Current data-generation methodology (G2) [V]

**Customer model**
- Each customer is one latent money-in series.
- That series is shaped by:
  - sector seasonality (generator assumptions);
  - a trend;
  - AR(1) noise (σ 0.17 moderate or 0.30 high, scaled by sector and segment);
  - occasional shocks.
- Every other field is derived from money in:
  - POS = share × money in; e-commerce the same;
  - **count = amount / 7,500**;
  - payroll = headcount × salary;
  - balance = ratio × noise;
  - transfers to own accounts at other banks = share × money in.

**Population**
- 8% declining (a Berka-based assumption).
- Look-alikes L01–L15, plus L16–L17 with `--stress`.
- Stable customers S11 make up about 60%.

**Scenarios**
- Each declining scenario multiplies one or more fields by a ramp. The ramp lasts L = 2–6 months, and strength is subtle, medium or strong.
- Scripted events are placed at fixed offsets from onset. Examples: a payroll offer at o−2, management notes at o−4 and o−3, service failures at o−4 to o−1.

**Timing of events**
- Interaction dates are uniform over days 0–26 of the month.
- Without `--stress`, risk, price and payroll notes exist **only** for declining customers.

**Ground truth**
- `change_onset_month` = onset index o. For the ramp scenarios this is the month the ramp reaches full effect.
- `decline_next_90d` is positive for months o−3 to o−1, which lie inside the ramp.

**Calendar**
- Every dataset covers Nov 2024 to Oct 2026, 24 months.
- Onsets fall at month index 12–20.

**Validation**
- 34 schema and consistency checks per dataset (`washeej/team/validate.py`).
- A realism report (`eval/realism.py`).

---

## 4. Indicators and scenarios today

### Measured indicator behaviour
The table is condensed from `deliverables/early_detection_v3/01_Stage1_Report.md` §2 [V]. Stress development data: 160 decliners, 1,726 healthy. A move is a 15% fall or a doubling, two months running, against the customer's own months o−12 to o−6.

| Indicator | Decliners moving ≥60 days early | Healthy with the same move |
|---|---:|---:|
| Average balance | 36% | 51% |
| Money in | 32% | 49% |
| Failed transactions | 27% | 31% |
| Transfers to own accounts at other banks | 18% | 16% |
| Payroll headcount | 10% | 3% |
| Payroll amount | 9% | 3% |

### Scenarios
- **Declining:** S01–S08, S15, S16.
- **Distress:** S09.
- **Recovery:** S14.
- **Healthy:** S10–S13 and look-alikes L01–L17.

Strict early60 by scenario (original system, seen holdout):
- S08 (management change): 44%.
- S01, S02, S15, S16: 4–8%.
- S03–S07: 0%.

---

## 5. Identified limitations

### 5.1 Oversimplified [V]

| # | Limitation | Effect on early detection |
|---|---|---|
| L1 | No counterparty dimension in the monthly schema. Money in is one number, not payers | The most plausible leading signal of a collections move, payers leaving one by one, cannot exist. A partial move looks like noise |
| L2 | Monthly grain only, with no daily balances | Liquidity build-up or drain, sweeps and settlement delays inside the month are invisible. The earliest possible strict 60-day warning is data month o−3 or o−4 |
| L3 | Every flow is derived from one money-in series (count = amount / constant) | Indicators are strongly correlated, so combining them adds little independent information. Frequency and ticket size carry no signal |
| L4 | Payroll = headcount × salary; one monthly total | There is no file-level timing (late or missing files, split files, beneficiary changes), which is the natural early sign of a payroll move |
| L5 | One scenario per customer (`n_scenarios` = 1) | No decline on top of seasonality, cost-cutting, or a feed gap. Real ambiguity is missing, so specificity is overstated |
| L6 | Fixed 8% decline share; same calendar for all datasets | Precision cannot be studied at other base rates. Out-of-time validation is impossible; the J1b calendar-overlap artifact follows from this |
| L7 | Interaction dates uniform within the month; no availability timestamp | A note "written" on day 26 is visible from day 1 of that month in month-level joins, an upward bias for notes |

### 5.2 Shortcuts and leakage risks [V]

| # | Issue | Risk |
|---|---|---|
| K1 | Onset is the **end** of the ramp in G2, but the **start** of the ramp in G0 | "Early" means different things in the two generations; results cannot be compared. G2's definition puts most of the observable decline before onset |
| K2 | Scripted notes at fixed offsets (S08 at o−4, S01 at o−2), and without `--stress` only decliners get risk notes | A notes-based signal measures the script, not behaviour. C3b's gain was concentrated in S01, S08 and S16 |
| K3 | `employees_count` is the maximum over all months, including future ones | Minor future leakage (used only in evidence text today) |
| K4 | S14 recovery and its recovery-meeting note are scripted for every S14 customer | Recovery outcomes cannot show anything about interventions |
| K5 | Healthy twins exist only for some families: headcount has L05, L16, L17; transfers have L06 | Families without a twin, such as payer loss, would look perfectly specific in synthetic data |
| K6 | Generator, look-alikes, notes and Arabic reader were all written by one team | Every specificity estimate is optimistic |

### 5.3 Missing data categories

| Category | Why it matters for early detection | Present? |
|---|---|---|
| **Payer-level inflows** (who pays, how regularly, concentration) | A move of collections starts with specific payers being redirected | G0 only |
| **Counterparty-level outflows** (suppliers, payroll beneficiaries) | Separates "business shrinking" (suppliers fall too) from "business moving" (suppliers keep being paid from here) | G0 only |
| **Daily balances** | Cash buffers drain or sweep before monthly averages move | G0 only |
| **Own-account flows to other banks, by destination** | The most direct observable sign of liquidity moving away | G0 (flag), G2 (monthly total) |
| **Payroll file events** (date, beneficiary count, rejected items) | Late, split or missing files precede a payroll move | No |
| **Credit events and external credit information** (new facilities elsewhere, bureau inquiries, early repayment) | Refinancing (S04) has no footprint today until utilisation falls at o−2 | No (one note at o−1) |
| **Product usage depth** (channels, transaction types, limits, logins by user) | Disengagement is gradual and product-specific | Partial (monthly logins, users) |
| **Timestamped interactions with availability lag** | Complaints and RM calls are real-time signals, but often recorded late | Partial (no availability time) |
| **Company and operating events** (contract won or ended, headcount change, management change) | Main source of healthy look-alikes; context for the agent | Only as notes |
| **Data-feed timing** (late or partial files) | Missing data must not look like decline | Monthly received or missing only |

---

## 6. External research: how relationships deteriorate, and what is observable

**Reading the evidence**
- Published work on account and transaction data is mostly about **credit default**, not relationship attrition.
- Moving it to corporate attrition is a hypothesis [H] throughout.
- No public study was found that measures the lead time of corporate banking attrition signals. That absence is itself a finding.

### 6.1 Evidence base

| Source | What it supports | Type |
|---|---|---|
| Norden & Weber (2010) | Checking-account activity and credit-line use show abnormal patterns roughly 12 months before **default**. Account activity improves default prediction, especially for small businesses | [P] |
| Mester, Nakamura & Renault (2007) | Changes in a borrower's accounts receivable are visible in its transaction account. Transaction-account information predicts credit downgrades and write-downs | [P] |
| Tobback & Martens (2019) | Fine-grained payment data, at the counterparty level and not aggregated, about doubles the defaulters found in the riskiest 1% (retail) | [P] |
| Payment-network studies (Italian data; Letizia & Lillo 2019; PLOS ONE 2021) | Firm-to-firm payment networks carry information about firm risk; network features improve early-warning recall for **default** | [P] |
| Ioannidou & Ongena (2010) | Firms that switch banks get markedly better initial loan terms from the new bank. Switching is a price-driven, observable event in credit registries | [P] |
| FinRegLab (2019, 2025); Hair & Howell (NBER) | Cash-flow (bank-account) variables improve small-business default prediction beyond credit scores (fintech lenders) | [P] / [I] |
| BCG (2017), corporate attrition | Partial defections (volume cuts) matter more than full exits. Discontent builds over months before behaviour changes. Service issues drive most retention problems | [I] |
| EBA GL/2020/06 (section 8) | Supervisors expect banks to run early-warning indicators and watch lists in credit monitoring | Regulation (EU) |
| ECB NPL guidance (2017), Annex 4 "Samples of early warning indicators" | Regulator's sample list of early-warning indicators. **Cited by title only; the annex text was not read** | Regulation (EU) |
| SAMA Open Banking Framework (AIS 2022, PIS 2024) | Account-information access is a defined service in Saudi Arabia. Data on a customer's accounts at other banks could become accessible **with the customer's consent** | Regulation (KSA) |
| HRSD Wage Protection System / Mudad | Payroll is paid through WPS files that the bank processes for each pay cycle. File-level events exist at the bank | Regulation (KSA) |
| SIMAH | Commercial credit reports and monitoring alerts exist. **No validated study of Saudi commercial inquiry data predicting outcomes was found** | Product claims |
| AMLworld (Altman et al., NeurIPS 2023) | Agent-based, multi-bank synthetic transaction worlds can be calibrated to published aggregates. Complete synthetic labels help benchmarking but do not prove realism | [P] |
| FCA Synthetic Data Expert Group (2024, 2025) | Synthetic data needs fidelity, utility and governance checks; it is not a substitute for real-world validation | Regulator |

### 6.2 Signal-by-signal assessment

**Column key**
- **How early:** a hypothesis unless marked.
- **Access:** whether the bank can see it.
- **Freq:** frequency available.
- **Lead or lag:** leading, coincident or lagging.
- **In data:** present in the current product data.

| Signal | What it measures | How early | Access | Freq | Lead or lag | False-alert sources | Synthetic representation | In data |
|---|---|---|---|---|---|---|---|---|
| **Payer migration** (regular payers stop paying into this bank) | Collections being redirected | Weeks to months before total money in falls [H] (G0 design; Mester et al. on receivables [P]) | Yes (beneficiary-side transfers) | Transaction | Leading for collection moves | Normal payer turnover, contracts ending, seasonal payers | Payer pool with per-payer hazard; healthy churn rate; a contract-end twin | No (G0 yes) |
| **Payer concentration change** | Dependence on a few payers; loss of a top payer | Immediate on loss | Yes | Transaction / monthly | Coincident (loss), leading (gradual dilution) | Contract cycles, project businesses | Pareto payer weights; top-payer events with two causes | No |
| **Own-account sweeps to other banks** | Liquidity moving to own accounts elsewhere | Can lead [H]; Norden & Weber show account activity leading default [P] | Yes, when ownership is known (name match, registered accounts) | Transaction / daily | Leading for liquidity moves | Treasury policy, investments, tax payments | Sweep policy latent plus treasury twin; ownership known only with some probability | Monthly total only |
| **Daily balance drift / buffer** | Liquidity kept at this bank | Days to weeks | Yes | Daily | Leading or coincident | Cash cycles, large payments, seasonality | Daily balance from flows; customer-specific cash-conversion cycle | No (G0 yes) |
| **Payroll file events** (late, split, fewer beneficiaries) | Payroll moving away or headcount change | 1–3 pay cycles before a full move [H] | Yes (the bank processes WPS files) | Per cycle | Leading for payroll moves | Restructuring, seasonal labour, split across banks for policy | File-level events per cycle; twins for cost-cut and policy split | Monthly total only |
| **Supplier payments continue while collections fall** | Distinguishes moving away from shrinking | Coincident | Yes | Transaction | Discriminative, not leading | Supplier changes (L15) | Payee pool independent of payer pool | No |
| **Facility behaviour** (utilisation, early repayment, limit request elsewhere) | Refinancing or distress | Weeks before repayment [H]; Norden & Weber: utilisation leads default [P] | Own facilities yes; other lenders via bureau | Daily / monthly | Leading for distress, coincident for refinancing | Renewals, seasonal working capital | Facility events plus bureau inquiry stream with lag | Monthly utilisation only |
| **Credit bureau inquiries by other lenders** | Customer shopping for finance | Weeks to months before refinancing [H] | Depends on SIMAH products and consent | Event (with reporting lag) | Leading for S04-type moves | Routine shopping, renewals | Inquiry events with base rate in healthy firms; availability lag | No (one note) |
| **Product disengagement** (logins, users, transaction types, channels) | Using the bank less | Gradual, months [H] | Yes | Daily / monthly | Weakly leading; noisy | Staff turnover, channel shift (API), holidays | Per-user activity; channel-shift twin | Monthly only |
| **Service problems** (failed transactions, complaints, unresolved tickets) | Dissatisfaction | 1–6 months before behaviour [I] (BCG) | Yes | Event | Leading for service-driven exits | Base-rate complaints, bank-wide incidents | Ticket stream with base rate and incidents affecting many firms | Monthly count and notes |
| **RM interaction pattern** (fewer meetings, declined invitations, price negotiation) | Engagement and competitive pressure | Months [I] | Yes, if recorded | Event (often late-recorded) | Leading, but sparsely recorded | RM workload, record-keeping habits | Interaction stream with recording probability and lag | Notes only |
| **Seasonality and sector cycles** | Expected variation | n/a | Yes | Daily / monthly | Main false-alert source | n/a | Sector shapes calibrated on SAMA POS (already in G0) | Partly |
| **Abrupt events** (management change, contract loss, acquisition) | Sudden decisions | 0 to a few weeks | Partly (notes, public news) | Event | Often no lead | Same events without consequences | Event with probability of consequence | Notes only |
| **Temporary distress then recovery** | Distress that is not attrition | n/a | Yes | Mixed | Must not be labelled as attrition | n/a | Distress pathway with recovery probability | S09 (no recovery) |

---

## 7. Prioritised improvements

**How to read the ratings**
- Scale is 1 (low) to 3 (high).
- **Predictive value and early detection are hypotheses** until Phase 4 tests them. Where we have a measurement it is noted.
- **Risk:** risk of leakage or false correlation. High is bad.

| # | Improvement | Pred. value | Early gain | Realism | Impl. | Data-gen | Risk | Tier |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 1 | **Explicit lead-time ground truth**: onset on the hidden relationship-share trajectory; regimes with zero-lead and no-footprint cases; legacy onset kept for comparison | n/a (integrity) | n/a | 3 | 2 | 2 | lowers risk | **Essential** |
| 2 | **Healthy twin for every signal family**, each with a stated base rate | n/a (integrity) | n/a | 3 | 2 | 2 | lowers risk | **Essential** |
| 3 | **Longer history (36–48 months), variable start dates, multiple scenarios per customer, configurable base rate** | n/a | n/a | 3 | 2 | 2 | lowers risk | **Essential** |
| 4 | **Event-level counterparty data** (payer pool with churn; payees; own-account destinations), revived from G0 | 3 [H] | 3 [H] | 3 | 3 | 3 | medium | **Essential** |
| 5 | **Daily balances** derived from flows (G0 method) | 2 [H] | 2 [H] | 3 | 2 | 2 | low | **High value** |
| 6 | **Payroll file events per cycle** (date, beneficiaries, split files, rejections) | 2 [H]; headcount already 3–4× more frequent in decliners [V] | 2 [H] | 3 | 2 | 2 | medium (twins needed) | **High value** |
| 7 | **Availability timestamps** on every event (occurred vs visible), plus late and partial feeds | n/a (integrity) | lowers inflated results | 3 | 2 | 2 | lowers risk | **High value** |
| 8 | **Facility and external credit events** (early repayment, other-lender inquiries, with lag) | 2 [H] | 2 for S04 [H] | 2 (access unclear) | 2 | 2 | medium | **High value** |
| 9 | **Customer diversity model**: archetypes by size, sector, payer structure, cash cycle, product depth, tenure, multi-banking | 2 [H] | 1 | 3 | 2 | 2 | lowers risk | **High value** |
| 10 | **Interaction stream with recording probability and lag**; notes drawn from a shared pool for healthy and declining customers | 1 [H] | 1 [H] | 3 | 2 | 2 | high if done badly (K2) | **High value** |
| 11 | Per-user digital activity and channel mix | 1 [H] | 1 [H] | 2 | 2 | 2 | medium | Experimental |
| 12 | Payment-network links between customers (common payers or suppliers) | 2 [P, for default] | 1 [H] | 2 | 3 | 3 | high | Experimental |
| 13 | Company and public events (contracts, management, news) as separate records | 1 | 1 | 2 | 2 | 1 | medium | Experimental |
| 14 | Calibration against MBD-mini (corporate, CC BY 4.0) | n/a (realism) | n/a | 3 | 2 | n/a | low | Experimental (download needs approval, ~3.4 GB) |

### Expected effect on metrics
Every item here is a hypothesis to test, not a claim.
- **Items 1–3 will probably *lower* measured early recall and precision.** They remove shortcuts and add ambiguity. That is intended: the baseline becomes honest.
- **Items 4–6 and 8** are the only ones that could add information that exists before money in falls.
  - If they work, they should raise early60 for collection, payroll and refinancing moves (S01–S04, S15, S16).
  - Their false-positive cost is set by the healthy twins of item 2.
- **No item helps decisions with no footprint** (abrupt or silent exits). Those set the ceiling under each regime.

---

## 8. What only real data can answer (pilot questions)

1. **Lead time.** For real relationships that deteriorated, how long before the bank's recorded outcome did payers, sweeps, payroll files and balances first move? This is the single number behind the 75% question.
2. **Base rates in healthy customers** of payer churn, sweeps, payroll splits, complaints and credit inquiries.
3. **Outcome definition.** What confirmed outcome would the bank accept: payroll moved, terminals returned, account dormant for N days, a client statement? (Carried over from `data_foundation_v2` 08 §2.)
4. **Access.**
   - Is ownership of the customer's external accounts knowable at the time?
   - Are WPS file events and beneficiary counts available?
   - Is SIMAH inquiry data on corporate customers available to the relationship team?
   - Are RM interactions recorded with creation timestamps?
5. **Recording lag** of RM notes and complaints.

**Real data in the repository that can calibrate synthetic data** (and its limits):
- **Berka:** decline base rate and noise.
- **UCI Online Retail II:** payer cycles and concentration.
- **SAMA POS series:** sector seasonality.
- **MBD-mini:** corporate data, not downloaded.

**None of them can calibrate attrition lead times or outcomes.**

---

## 9. References

**What "Read" means:** how much of each source was actually read in this session.
- **abstract:** the abstract or index record only.
- **summary:** a search summary of the publisher page.
- **title:** the title or table of contents only.

| Source | Link | Read |
|---|---|---|
| Norden, L. & Weber, M. (2010). Credit line usage, checking account activity, and default risk of bank borrowers. *Review of Financial Studies* 23(10), 3665–3699 | https://ideas.repec.org/a/oup/rfinst/v23y2010i10p3665-3699.html | abstract |
| Mester, L., Nakamura, L. & Renault, M. (2007). Transactions accounts and loan monitoring. *Review of Financial Studies* 20(3), 529–556 (working paper 05-14) | https://ideas.repec.org/p/fip/fedpwp/05-14.html | abstract |
| Tobback, E. & Martens, D. (2019). Retail credit scoring using fine-grained payment data. *JRSS A* 182(4), 1227–1246 | https://ideas.repec.org/a/bla/jorssa/v182y2019i4p1227-1246.html | abstract |
| Ioannidou, V. & Ongena, S. (2010). "Time for a change": loan conditions and bank behavior when firms switch banks. *Journal of Finance* 65(5), 1847–1877 | https://ideas.repec.org/a/bla/jfinan/v65y2010i5p1847-1877.html | abstract |
| Letizia, E. & Lillo, F. (2019). Corporate payments networks and credit risk rating. *EPJ Data Science* | https://link.springer.com/10.1140/epjds/s13688-019-0197-5 | summary |
| Predicting corporate credit risk: network contagion via trade credit. *PLOS ONE* (2021) | https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8084139/ | summary |
| FinRegLab. The use of cash-flow data in underwriting credit | https://finreglab.org/research/credit-scoring/the-use-of-cash-flow-data-in-underwriting-credit/ | summary |
| FinRegLab (2025). Sharpening the focus (small-business cash-flow underwriting) | https://finreglab.org/wp-content/uploads/2025/06/FinRegLab_06-03-2025_Sharpening-the-Focus-Accessible-Text.pdf | summary |
| BCG (2017). How banks can close the back door on attrition | https://www.bcg.com/publications/2017/financial-institutions-marketing-sales-how-banks-close-back-door-attrition | summary |
| EBA (2020). Guidelines on loan origination and monitoring, EBA/GL/2020/06 | https://www.eba.europa.eu/regulation-and-policy/credit-risk/guidelines-on-loan-origination-and-monitoring | summary |
| ECB Banking Supervision (2017). Guidance to banks on non-performing loans (Annex 4: Samples of early warning indicators) | https://www.bankingsupervision.europa.eu/ecb/pub/pdf/guidance_on_npl.en.pdf | title (PDF text not extracted) |
| SAMA. Open Banking Framework | https://openbanking.sama.gov.sa/index-en.html | summary |
| HRSD. Wage Protection System, WPS wages file technical specification | https://www.hrsd.gov.sa/sites/default/files/2017-06/WPS%20Wages%20File%20Technical%20Specification.pdf | summary |
| SIMAH. Products and services (commercial credit reports, alerts) | https://simah.com/english/Pages/products-and-services.aspx | summary |
| Altman, E. et al. (2023). Realistic synthetic financial transactions for anti-money laundering models. NeurIPS Datasets & Benchmarks | https://arxiv.org/abs/2306.16424 | abstract |
| FCA (2025). Generating and using synthetic data for models in financial services: governance considerations | https://www.fca.org.uk/publications/corporate-documents/synthetic-data-models-financial-services-governance-considerations | summary |

**Internal sources:**
- `docs/data_foundation_v2/*` (earlier design);
- `docs/SYNTHETIC_LEDGER.md` (G0);
- `deliverables/early_detection_v3/*` (measurements quoted here).
