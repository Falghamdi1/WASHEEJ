# WASHEEJ Data Foundation Review

**Prepared:** 18 Nov 2026, for the team meeting.
**Type:** audit and recommendations only. No code, schema, dataset or configuration was changed.

**Evidence base:**
- **Repository:** commit `83287c2`, with the code read directly.
- **Timing measurement:** a read-only measurement on the synthetic `dev` and `holdout` ledgers.
- **Public sources:** STC Bank's official pages, listed in §7.

**How to read the labels:** each recommendation is tagged with one of these.

| Tag | Meaning |
|---|---|
| **[VERIFIED]** | Stated on an official STC Bank page |
| **[INDUSTRY]** | General banking practice |
| **[PROPOSAL]** | Our technical recommendation |
| **[ASSUMPTION]** | Needs STC Bank confirmation |
| **[SIM]** | A synthetic feature we propose to simulate |

All performance numbers below are measured on **SYNTHETIC data**. None of them describe real banking accuracy.

---

## 1. Executive summary

**Current state:**
- WASHEEJ has a sound analytical skeleton: a separate validation layer, hidden labels, a frozen holdout, Hijri-aware baselines, an evidence gate and an RM workflow.
- The data foundation behind it is **good enough to demo anomaly detection**. It is **not good enough to claim early warning**.

**Biggest finding: WASHEEJ currently detects a decline after it has largely happened, not before.** This was measured on holdout at the alert tier, n = 118 customers who should be flagged:

| Measure | Result |
|---|---|
| Detected within 30 days of the simulated change starting | **1%** of positives |
| Detected within 60 days | **31%** |
| Detected within 90 days | **59%** |
| Median time to alert | 10.1 weeks after the change starts |
| Detected before the simulated change had fully played out | **26%** (41% if watch-tier alerts are included) |
| Median shortfall already visible when the alert fires | −31% (contraction) to −54% (abrupt migration) |
| Share of alerts triggered by total collections falling | 78% (141 of 180) |

**Why this happens:**
1. **The generator has no early-warning stage.** In every migration scenario, all mechanisms start on the same day and ramp together: POS share falling, payers switching banks, sweeps to an own account at another bank. There is no period in which subtle leading signals exist but volume has not yet dropped. So there is nothing early to detect.
2. **The detector watches levels, not leading signals.** It monitors five volume measures for a persistent shortfall: 6 of 8 weeks below band and at least 15% down. It does not monitor:
   - retention: how much of the money received stays at the bank;
   - slope;
   - breadth: how many signals weaken at once;
   - ratios between categories;
   - terminal-level POS activity;
   - counterparty drift.
3. **The evaluation measures delay after the start, not lead time before an outcome.** There is no "confirmed deterioration date" in the labels, so "early" cannot be measured.

**Other major weaknesses:**
- **Missing basics:**
  - no account name field;
  - no micro businesses (the smallest simulated customer earns 50k SAR a week);
  - no corporate groups;
  - no POS merchant, terminal or branch structure (POS is one daily batch row per customer);
  - internal transfers are recorded on one side only, with no receiving leg;
  - only the operating account has balances;
  - region is random and unused.
- **Unverified products:** two products (letters of guarantee and letters of credit) are not visible in STC Bank's public business offering. Several products that are visible are missing: QR payments, business payments, payouts, Musaned and Mudad payroll, capex financing, virtual accounts, and SADAD / MOI payments.
- **STC Bank's own Corporate Channels terms** (§7.1a) confirm three of our design choices:
  - freelancers are clients;
  - intra-bank payments cover both own accounts and other STC Bank accounts;
  - a collection account exists.

  The synthetic data has no freelancers or micro businesses and never moves money from the collection account.

**What to prioritise (detail in §6):**
1. Add an explicit **staged timeline** to each deterioration scenario (healthy → early warning → progressive → confirmed), with leading signals planted in the early-warning stage, plus scenarios where a warning appears and then recovers.
2. Add **leading-signal measures** to detection: retention or sweep ratio, balance buffer, breadth of weakening, POS terminal activity, payroll drift.
3. Evaluate **lead time before the confirmed outcome** at 30, 60 and 90 days, and report the false-alert cost of each horizon.
4. Restructure the five STC categories properly:
   - account name moves into customer and account tables;
   - internal transfers get two legs;
   - POS gets merchant, terminal and day records;
   - payroll gets run-level fields.
5. Add a **data coverage layer**, so "no data received" is never read as "zero activity".

Do **not** rebuild the detector, the gate, the agent or the UI. They work. The changes are in the generator, the measures, the labels and the evaluation.

---

## 2. Current data audit

### 2.1 What exists

| Asset | Location | Content |
|---|---|---|
| Synthetic ledger generator | `washeej/sim/generator.py` (607 lines), `sim/seasonality.py` | Daily simulation from hidden latent variables (business activity, bank share, payer/payee pools, scenario overlays) |
| Synthetic datasets | `data/processed/synthetic/{dev,holdout}/` (git-ignored, rebuilt from seeds 101 and 202) | `customers`, `accounts`, `product_holdings`, `facilities`, `balances`, `transactions_raw`; hidden files: `scenarios_hidden`, `dq_injections_hidden`, `sim_params_hidden.json` |
| Clean outputs | `…/clean/` | `transactions.parquet` (dev: 2,317,859 rows), `quarantine.parquet`, `weekly_panel.parquet` (462,430 rows), `validation_report.json` |
| Schema contract | `washeej/schemas.py` `TABLES` | 6 tables, required non-null columns, statuses `posted` and `reversal` |
| Taxonomy | `washeej/taxonomy.py` | 10 products, 16 flow types, 10 signal roles, 6 measures (5 are decline measures) |
| Validation | `washeej/ingest/validate.py`, `tests/test_simulator_and_separation.py` | Dedup, reversal netting, quarantine rules; tests confirm every injected defect is removed and nothing else |
| Feature panel | `washeej/metrics/panel.py` | **Weekly** customer × measure sums in SAR (DuckDB); weeks start Sunday; explicit zeros |
| Detection | `washeej/baselines.py`, `washeej/detect.py` | 5 baselines; persistent-breach rule; product dormancy; two tiers |
| Evidence tools | `washeej/tools.py` | 7 tools: calendar, inflow vs outflow, transfer destination, counterparty, product usage, sector comparison, persistence |
| Evaluation | `eval/detection_eval.py`, `diagnosis_eval.py`, `workflow_eval.py` | Customer-level precision, recall, false-alert rate; "delay" = weeks from scenario start |
| Real reference data | `data/original/` (SAMA weekly POS by sector), `data/external/` (Berka, UCI) | Seasonality calibration and base-rate checks |
| Docs | `DATA_DICTIONARY.md`, `docs/SYNTHETIC_LEDGER.md`, `docs/DETECTION.md`, `docs/VALIDATION.md` | — |

**Measured content of the dev set:**
- **Customers:** 400 — S 208, M 135, L 57.
- **Sectors:** 7 — restaurants and cafés, hotels, clothing retail, fuel stations, building materials, logistics, healthcare clinics.
- **Accounts:** 544 — 400 operating and 144 collections. 256 customers have one account and 144 have two.
- **Period:** daily data from 2021-07-04 to 2025-06-28.
- **Product holdings:** CASA 400, XFER 400, GOVPAY 400, POS 341, PAYROLL 332, ECOM 107, WCF 76, LG 55, LC 42, POSFIN 40.
- **Clean transactions by flow type:**

| Flow type | Rows |
|---|---|
| Transfer collections | 931k |
| Supplier payments | 603k |
| POS settlements | 484k |
| E-commerce settlements | 150k |
| POS refunds | 69k |
| Government payments | 24.5k |
| Account fees | 18.3k |
| Own-account out | 15.9k |
| Payroll runs | 15.4k |
| Own-account in | 125 |

- **Rows are aggregates, not individual transactions:**
  - one row per customer per day for POS, with a median of 82 items per row;
  - one row per payer per day for transfers;
  - one row per month for payroll, with a median of 21 employees per row.
- **Field values:**
  - all transactions are in SAR;
  - all are `posted` after cleaning;
  - all share one source system, `synthetic_core_v1`.

### 2.2 Dimension scores

| # | Dimension | Score /10 | Justification and specific examples |
|---|---|---|---|
| 1 | Relational consistency | **6** | **Strengths:** IDs are consistent (`C-0001` → `A-0001-01/02`); a customer–account mismatch is injected and caught. **Weakness:** an own-account transfer is a single debit with `counterparty_id = OWN-xxxx` and no receiving leg, even when `counterparty_bank = WSJ` (dev has 5,526 own-account rows at this bank with no matching credit). **Weakness:** POS and e-commerce settle into the collections account (`A-xxxx-02`), but `balances` exist only for the operating account (400 accounts, not 544), and money never moves from collections to operating. **Weakness:** RMs are assigned `i % 8`, unrelated to size or region. |
| 2 | Financial and transactional realism | **5** | **Good:** GOSI = 11.75% of payroll; quarterly VAT; supplier payments lag sales by one week; payroll headcount follows the 90-day business level; balance top-ups and excess-cash moves. **Weak:** POS settles gross, with no merchant discount (MDR) deduction. **Weak:** refunds are a fixed 0.5–2% booked weekly on Saturdays. **Weak:** ticket size is fixed per sector (restaurants 85 SAR). **Weak:** no cash deposits. **Weak:** balances never go negative and never get strained, because the floor top-up is automatic, so liquidity stress cannot appear. **Weak:** no failed or rejected payments. |
| 3 | Customer diversity | **4** | 7 sectors × 3 sizes. **No micro businesses:** the smallest customer earns 50k SAR/week (~2.6M SAR/yr). STC Bank's POS page targets "Micro businesses, SMEs, Corporate" [VERIFIED], and news coverage reports a merchant base of 200k+ (secondary source). **No corporate groups or subsidiaries.** No business age or legal form. **Region is drawn uniformly at random** (Riyadh is only 66 of 400) and nothing uses it. One business line per customer. |
| 4 | Account and product diversity | **5** | **Good:** 10 products with a lifecycle (eligible, offered, adopted, closed). **Weak:** at most 2 accounts per customer; no branch or sub-accounts. **Weak:** LG/LC are simulated but do not appear in STC Bank's public business offering. **Missing:** publicly listed products are absent — QR payments, business payments, payouts, Musaned and Mudad payroll, capex financing [VERIFIED]. |
| 5 | Coverage of the five STC categories | **5** | **Account name:** absent; there is no name field anywhere. **Local transfers:** present (`transfer_collection`, `supplier_payment`) but with no channel (IPS instant vs RTGS) and no IBAN or phone-number method. **Payroll:** one aggregated row per month, with no WPS/Mudad status, no per-run validation, and no partial moves (payroll is either fully here or fully gone). **Internal transfers:** effectively missing, since own-account flows are one-sided and there is no transfer between two accounts at this bank. **POS:** one daily batch per customer, with no merchant, terminal or branch ID and no payment method. |
| 6 | Temporal depth and continuity | **8** | 4 years of continuous daily data, enough for same-week-last-year and Hijri baselines. **Weak:** the panel is **weekly only**; there are no daily, monthly or yearly views for detection. **Weak:** no time of day. **Weak:** the data ends June 2025. |
| 7 | Seasonality and business cycle | **7** | **Strong:** empirical SAMA sector shapes for 4 sectors, and Hijri events (Ramadan and Eid) drift through the Gregorian year. **Weak:** the 3 non-POS sectors use a damped national shape (an assumption). **Weak:** no sector-wide shocks, such as an industry downturn hitting many customers at once, which is exactly what `sector_compare` should separate from customer-specific decline. **Weak:** no payday effect on POS. |
| 8 | Scenario diversity | **6** | 12 scenarios cover 8 of the 10 requested types. **Missing: warning that then recovers.** `operational_disruption` and `one_off_shock` are dips in business activity, not relationship warnings; no scenario has migration starting and then reversing. **Missing: pattern change without deterioration** (payday shift, POS moving to e-commerce at the same bank, account consolidation, a new payroll provider still paid via this bank). **Weak:** one scenario per customer per lifetime. **Weak:** growth drift in "none" customers is random and can be negative (e.g. −8%/yr). |
| 9 | Early-warning signal quality | **3** | **The core weakness.** All migration levers start together on one day (`generator.py`: `shares["pos"]`, `payer_switch_span`, `sweep_rate` all use the same `start` and `ramp`), so there is no leading stage. Holdout: 1% detected within 30 days, 59% within 90 days, and only 26% before the change was complete. Leading signals that the data *could* carry exist only weakly: sweeps happen in 60% of migrations, and the balance buffer is held constant by automatic top-ups. |
| 10 | Ground-truth and label reliability | **6** | **Strong:** labels come from the generator, not from detector rules; they are kept in separate hidden files; tests guard the separation. **Weak:** one label per customer, with only `start_date`, `ramp_days` and `intensity`. **Missing:** stage dates (early warning, progressive, confirmed) and an outcome event, so lead time cannot be measured. **Bias:** migration evidence is partly built in, because the simulator plants exactly the "sweep to own account elsewhere" that a tool detects (already disclosed in VALIDATION.md). |
| 11 | Missing values, duplicates, reversals, invalid records | **6** | **Injected and caught:** duplicates (0.3%), reversal pairs (0.2%), missing account IDs, customer mismatches, invalid dates, non-SAR currency, negative amounts. **Missing defects:** late or back-dated postings, missing feed days (a source down for a day), a changed customer ID or account migration, partial-day files, failed or rejected payments. **Risk:** the panel turns any missing day into an explicit zero, so a feed outage would look like a collapse in activity. **Integration risk:** "non-SAR = invalid" is a synthetic rule; real international and e-commerce transactions can be in other currencies. |
| 12 | Suitability for future real-data integration | **5** | **Good:** a schema contract (`TABLES`), a validation layer separate from detection, a taxonomy-driven panel, and hidden-file separation. **Weak:** flow types are WASHEEJ's synthetic codes with no source-to-canonical mapping layer. **Weak:** no data-availability table. **Weak:** the weekly-only panel. **Unverified assumption:** "own account at another bank" is identifiable. **Unverified assumption:** the bank code field `counterparty_bank` exists. See §8. |

**Overall:** about **5.6/10**. The data is well engineered for a level-shift benchmark. For an early-warning claim it is under-powered.

---

## 3. The five STC Bank categories

| Category (as given) | Correct layer | Should contain | Candidate early-warning signals | To clarify with STC Bank |
|---|---|---|---|---|
| **1. Account name** | **Customer / account entity (not a transaction category).** Add `customer_legal_name` (pseudonymised) to `customers`, and `account_name` / `account_nickname` to `accounts`. In transactions it appears only as a *counterparty* name. | Customer ID, pseudonymised legal name, commercial registration hash, account ID, account name, account type, open date, status | None directly. Indirectly: **beneficiary name matching** is the only realistic way to flag "transfer to the customer's own account at another bank". | The Corporate Channels application form collects "Client Name" and "Client Brand Name" [VERIFIED], so it is most likely one of these. Confirm which, and whether the name appears on outgoing transfers. |
| **2. Local transfers** | Transaction layer (credits and debits) | Direction, amount, value date, channel (IPS instant / RTGS / internal [VERIFIED: fee page lists IPS and RTGS]), method (IBAN / account / phone number [VERIFIED: support FAQ]), counterparty ID, counterparty bank, beneficiary name | Falling incoming transfers from the customer's top payers; **payers dropping out** (counterparty churn); a rising share of outgoing transfers to the customer's own accounts elsewhere; a shrinking gap between money in and money out | Do we receive the remitter bank and name on incoming transfers? Is the beneficiary IBAN visible on outgoing ones? Are bulk transfers itemised? |
| **3. Payroll transfers** | Transaction layer + a **payroll-run** record | Run ID, run date, total amount, headcount, WPS/Mudad flag [VERIFIED: Mudad linking], Musaned for domestic workers [VERIFIED], status (submitted / paid / rejected) | **Highest-value leading signal:** payroll shrinking or partially moving (headcount here falls while the business stays healthy); payday drifting later; a missed run; rejected runs | Is payroll per employee or a batch total? Is headcount available? Is the Mudad/WPS status visible to the bank? |
| **4. Internal transfers between accounts** | Transaction layer, **two-leg** (debit leg + credit leg with a shared `transfer_id`) | From-account, to-account, same customer or not, purpose | A change in internal money movement (e.g. collections no longer swept to the operating account → the operating account is being bypassed); rising **retention leakage** (internal moves followed by external sweeps) | STC Bank's own terms define intra-bank payment as covering **both** own accounts and other STC Bank accounts, and mention transfers out of a "collection Account" [VERIFIED]. Model both, flagged with `is_own_account`. Confirm which the challenge owner meant. |
| **5. POS transactions** | **Its own merchant layer:** merchant → terminal → terminal-day aggregate → settlement | Merchant ID, terminal ID, branch ID, date, transaction count, value, method mix (mada / Visa / MC / Apple Pay [VERIFIED]), refunds, reversals, MDR, settlement amount and time (multiple settlements a day [VERIFIED]) | **A terminal going silent while others run** (earliest visible POS signal); falling count with stable ticket size (traffic loss) vs falling ticket size; refund share rising; fewer settlements per day | Do we get transaction-level or terminal-day data? Are terminal IDs and branch IDs available? Is the settlement account always STC Bank? |

---

## 4. Proposed expanded dataset

**Principle [PROPOSAL]:**
- The **source of truth stays at event level**: transactions plus payroll runs plus terminal-day POS.
- Daily, weekly, monthly and yearly views are **derived aggregates**, never separate sources.
- Each measure gets a **monitoring frequency suited to how often it occurs**:
  - POS: daily or weekly;
  - transfers: weekly;
  - payroll: monthly (one run a month — weekly z-scores on payroll are noise);
  - balances: weekly average of daily balances;
  - yearly: for the relationship review only.

### 4.1 Layers

| Layer | Table(s) | Key fields | Status |
|---|---|---|---|
| A. Customer | `customers` (extend) | `customer_id`, `legal_name_pseudo`, `cr_hash`, `segment` (**micro** / small / medium / large / corporate), `sector`, `business_age_y`, `relationship_start`, `n_branches`, `group_id`, `region` (weighted, not uniform), `rm_id` (assigned by segment) | Mandatory: segment incl. micro, legal name. Optional: group_id. [SIM] |
| B. Relationship and account | `accounts` (extend), `product_holdings` (keep), `balances` (all accounts) | `account_name`, `account_type`, `status`, `open/close_date`, `is_primary`; daily balances for **every** account | Mandatory [SIM] |
| C. Transactions | `transactions` (extend) | add `channel` (IPS / RTGS / INTERNAL / POS / ECOM / QR / PAYOUT / GOV), `method` (IBAN / account / phone), `transfer_id` (links two legs), `status` adds `rejected` / `failed`, `beneficiary_name_pseudo`, `posting_ts` vs `value_date` | Mandatory: channel, transfer_id, rejected status. [SIM] |
| C2. Payroll runs | `payroll_runs` (new) | `run_id`, `customer_id`, `run_date`, `headcount`, `total_sar`, `wps_flag`, `status` | Mandatory [SIM] |
| D. Merchant / POS | `merchants`, `terminals`, `pos_terminal_daily` (new) | `merchant_id`, `terminal_id`, `branch_id`, `install/remove_date`; per terminal-day: `n_txn`, `value`, `n_refund`, `refund_value`, method mix, `mdr_sar`, `n_settlements` | Mandatory (terminal-day level, **not** transaction level: enough signal at a fraction of the size) [SIM] |
| E. Temporal and context | `calendar` (exists in code), `data_coverage` (new) | Hijri events, paydays, national days; **per source × day: received yes/no** | Mandatory: data_coverage [PROPOSAL] |
| F. Scenario / ground truth (hidden) | `scenarios_hidden` (extend), `scenario_events_hidden` (new) | `stage_healthy_end`, `ew_start`, `progressive_start`, `outcome_date`, `outcome_type`, `recovered` flag; per-event list of which levers moved when | Mandatory [SIM] |

### 4.2 Categories: mandatory, optional, future

| Category | Recommendation | Public STC support | Needs confirmation |
|---|---|---|---|
| Customer + account name | **Mandatory** (entity layer) | Business account; the application form has "Client Name" and "Client Brand Name"; clients include certified freelancers [VERIFIED] | Name field semantics |
| Local transfers (IPS / RTGS, IBAN / phone) | **Mandatory** | IPS and RTGS fees; IBAN, phone and account transfers [VERIFIED] | Remitter bank and name on credits |
| Payroll / WPS / Mudad | **Mandatory** | Mudad linking; 5k+ businesses on Mudad (business page); Musaned [VERIFIED] | Headcount availability |
| Internal transfers (two-leg) | **Mandatory** | "Intra Bank Payment (own accounts or other STC Bank accounts)"; transfers from the collection account (Corporate Channels terms) [VERIFIED] | Which of the two the challenge owner meant |
| POS (terminal-day) | **Mandatory** | POS, mada / Visa / MC / Apple Pay, multiple settlements a day [VERIFIED] | Terminal and branch IDs |
| Daily balances (all accounts) | **Mandatory** (signal, not a category) | Not public (standard for any account) [INDUSTRY] | Availability to the RM tool |
| E-commerce gateway settlements | Optional (keep, already simulated) | eCommerce: mada, Visa, MC, Amex, refunds, reversals, real-time or multiple settlements [VERIFIED] | — |
| QR payments | Optional (new) | "QR Payments" listed in payment options (support FAQ) [VERIFIED] | Data form |
| Business payments / online payments | Optional (new) | Fee page: "Online payments 1%", "Business payment 1.2%" [VERIFIED] | What they are operationally |
| Payouts / bulk to individuals | Optional (new) | "Payouts"; bulk upload by phone via portal or B2B APIs (FAQ) [VERIFIED] | — |
| Government and utility payments (SADAD, MOI) | Optional (keep; relabel GOVPAY as SADAD / MOI) | "Utility Payment using SADAD" and "Ministry of Interior Payment", both free (Corporate Channels terms §4.1, Appendix 1) [VERIFIED] | Whether GOSI / ZATCA payments flow through SADAD for STC Bank clients |
| Virtual accounts + collection reports | Optional (new): a virtual account per payer gives **payer-level collections** | "Virtual account service" (0.5 SAR per account) and "collection reports" (Corporate Channels terms) [VERIFIED] | Whether clients use them for payer reconciliation |
| POS / working capital / capex financing | Optional (keep POSFIN, WCF; add capex) | All three listed [VERIFIED] | — |
| Rejected / failed payments, refunds, reversals | **Mandatory as statuses**, not categories | E-commerce lists refund and reversal [VERIFIED] | — |
| International transfers | Future | "International Remittance Payment using Swift", 50 SAR (Corporate Channels terms) [VERIFIED] | Volumes; not needed for the hackathon |
| LG / LC (trade finance) | **Demote.** Keep in the taxonomy as configurable, drop from the demo narrative | Not found publicly (this does **not** mean STC Bank lacks them) | Whether offered |

---

## 5. Early-warning scenarios (staged timelines)

**Structure [SIM]:** every deterioration scenario gets four hidden dates.

`healthy → EW (early warning) → progressive → confirmed outcome`

- **Target:** the detector should fire in the EW stage, or early in the progressive stage.
- **Volume in the EW stage:** total volume is designed to stay **within normal bands**. That is the point: only leading signals move.

| # | Scenario | Healthy | Early-warning stage (what should be detectable) | Progressive | Confirmed outcome (label) | Expected verdict |
|---|---|---|---|---|---|---|
| 1 | Healthy stable | Stable | — | — | none | no alert |
| 2 | Growing | Rising | — | — | none | no alert |
| 3 | Seasonal (strong sector shape) | Hijri / sector pattern | — | — | none | no alert (the calendar explains it) |
| 4 | Temporary operational disruption | Stable | All categories dip together, ratios stable | Recovers in 2–6 weeks | none | watch at most; SEASONAL / INCONCLUSIVE, then auto-close |
| 5 | **Warning then recovery** (new) | Stable | Sweep ratio rises, 1 terminal goes quiet, a top payer pauses | **Reverses** (RM call or customer choice) | none (`recovered = true`) | early watch, then the recovery monitor confirms |
| 6 | Business decline (contraction) | Stable | Ticket count falls on **all** terminals; headcount trims; supplier payments fall with sales; retention ratio **unchanged** | Volume −20–50% | business contracted | CONTRACTION (not deterioration) |
| 7 | Single-product decline | Stable | One product slides: e.g. payroll headcount here falls while collections hold, or 1 of N terminals is removed | Product dormant | product lost | DETERIORATION (scope = single product) |
| 8 | **Gradual relationship deterioration** (rebuilt) | Stable | (a) sweep / retention ratio rises; (b) balance buffer shrinks; (c) new payers appear at other banks while old payers here thin out; (d) payday drifts or partial payroll appears elsewhere — **total collections still within band** | Collections share falls; terminals deactivated | payroll moved and/or primary account dormant | DETERIORATION (relationship-wide) |
| 9 | Pattern change, no deterioration (new) | Stable | Payday moves 27th → 1st; POS mix shifts to e-commerce / QR **at this bank**; accounts consolidated | New stable pattern | none | no alert (a breadth test: total relationship unchanged) |
| 10 | Sparse / incomplete history | <6 months of data | — | — | none | INCONCLUSIVE ("insufficient history"), never a confident verdict |
| 11 | Ambiguous mixed (keep) | Stable | Mild contraction + mild leakage | Mixed | mixed | INCONCLUSIVE |
| 12 | Data outage (new) | Stable | A feed is missing for N days | — | none | "data gap" flag, **no** alert |

**Timing [ASSUMPTION, configurable]:**

| Stage | Duration |
|---|---|
| Early warning | 4–12 weeks |
| Progressive | 4–16 weeks |
| Confirmed outcome | the date payroll moves or the primary account goes dormant |

**Evaluation horizons [PROPOSAL]:** count an alert as "early" if it fires **≥30, ≥60 or ≥90 days before `outcome_date`**. Report each horizon together with its false-alert rate.

---

## 6. Data quality improvement plan (ranked)

| Rank | Improvement | Why it matters | Impact | Effort |
|---|---|---|---|---|
| 1 | **Staged scenario timelines + hidden stage dates + outcome date** | Without them early warning cannot exist in the data or be measured | Critical | M (generator: split `start` into EW / progressive with separate levers; extend hidden labels) |
| 2 | **Leading levers in the generator:** sweep / retention ratio, a balance buffer that can shrink (remove the automatic top-up for migrating customers), payer churn ahead of volume, payroll headcount split | Gives the detector something real to find early | Critical | M |
| 3 | **Lead-time evaluation** (30/60/90 days before outcome) + recovery scenarios + per-segment metrics | Turns "early" from a claim into a measured result | Critical | S (eval only) |
| 4 | **POS merchant / terminal-day layer** | The earliest visible POS signal (a silent terminal), plus branch structure | High | M |
| 5 | **Two-leg internal transfers + balances on all accounts** | Fixes relational consistency; makes category 4 real | High | S |
| 6 | **`data_coverage` table + outage scenario** | Separates "no data" from "no activity"; essential for real integration | High | S |
| 7 | **Payroll-run table** (headcount, WPS flag, status, payday) | Payroll is the strongest relationship anchor | High | S |
| 8 | **Customer layer:** micro segment, legal / account name, weighted region, RM by segment, optional groups | Matches STC Bank's actual merchant base; required by the brief | Medium | S |
| 9 | **New categories:** QR, payouts, business payments; channel field on transfers | Aligns with STC Bank's public products | Medium | S–M |
| 10 | **Realism fixes:** MDR netted from POS settlement, variable ticket size, rejected payments, back-dated postings | Credibility under expert questioning | Medium | S |
| 11 | **Sector-wide shock scenario** | Tests `sector_compare` (a sector downturn is not a customer leaving) | Medium | S |
| 12 | Demote LG / LC from the narrative | Avoids claiming products we cannot show STC Bank offers | Low | XS (docs) |

**Do not:**
- inflate to more customers;
- move to raw POS-transaction rows (terminal-day is enough);
- add international transfers or trade finance now;
- add deep learning.

---

## 7. STC Bank public business research

### 7.1 Verified from official STC Bank pages (accessed 18 Nov 2026)

| Source | Verified content |
|---|---|
| [Business](https://stcbank.com.sa/en/business) | **Products listed:** business account ("small, medium and large companies"); Business Portal login; POS; eCommerce; SME financing (POS financing, Capex financing, Working capital financing). **Merchant-app features:** record business transactions; secure digital payments, incl. paying employee salaries via QR code; manage transactions across store branches. **Stated figures:** 30k+ registered businesses, 5k+ using Mudad, 100M+ transactions. |
| [POS](https://stcbank.com.sa/en/pos) | Accepts mada, Visa, MasterCard, Apple Pay; ECR integration; "multiple settlements per day"; real-time daily transaction details in the portal; "no setup or monthly fees"; "Ideal for Micro businesses, SMEs, Corporate"; PCI DSS; 24/7 merchant support |
| [eCommerce](https://stcbank.com.sa/en/ecommerce) | Certified gateway; mada / Visa / MC / Amex / Apple Pay; purchase / recurring, pre-auth / refund, reversal; real-time or multiple settlements a day; API integration; merchant dashboard; statements by email or portal |
| [Support / FAQ](https://stcbank.com.sa/en/support) | **Business portal:** "view and execute transactions". **Payment options:** "Business Payments, QR Payments, Online Payments, Payroll, and Payouts". **Bulk transfers to individuals by phone:** "through the merchant portal or our B2B channel using APIs". **Mudad:** link the account to transfer salaries and meet WPS requirements. **Musaned:** domestic-worker salaries. **Transfers:** by phone, account number or IBAN; instant IBAN transfer to any local bank. |
| [Fees](https://stcbank.com.sa/en/product-and-service-fees) | **Local transfers:** IPS 0.50 SAR (≤2,500) / 1.00 SAR (≤20,000); RTGS 7 SAR (same day) / 5 SAR (next day). **Business table:** "Online payments 1%", "Business payment 1.2%". **International:** a Western Union table (personal). |
| [POS financing](https://stcbank.com.sa/en/pos-financing), [Working capital](https://stcbank.com.sa/en/working-capital-financing) | POS financing is "based on Point-of-Sale (POS) sales performance"; working capital is short to medium term for SME liquidity, incl. seasonal needs (from search snippets; pages not read in full) |
| [Special Terms for Corporate Channels (PDF)](https://merchant.stcbank.com.sa/assets/Corporate_Channels_Final_Draft_Approved_SAMA.pdf) | 66-page bilingual terms document (file name says "Final Draft Approved SAMA"; pages marked "Confidential" but publicly hosted). Read in full on 18 Nov; see §7.1a. |

### 7.1a What the Corporate Channels terms establish [VERIFIED, page numbers from the PDF]

| Topic | What the document says | Why it matters for WASHEEJ |
|---|---|---|
| **Who is a client** (p6) | "the legal person or certified freelancer" | **Freelancers and micro businesses are in scope.** This confirms the missing micro segment is a real gap. |
| **Channels** (p6, p9) | Business Portal (web), Business App (iOS / Android), and a **B2B Channel** that integrates directly with the client's ERP for account information, payment orders and other services | Data arrives through several channels, so a channel field on transactions is justified |
| **Service list, §4.1** (p16–18) | (a) Account information; **Intra Bank Payment (own accounts or other STC Bank accounts)**; B2B channels; **Local Payment using Sarie (IPS / RTGS)**; **International Remittance Payment using Swift**; **Payroll Payment**; **Utility Payment using SADAD**; **Ministry of Interior Payment** — "offered singly or bulk". (b) Collections: receive payments from end-customers through direct online payments. (c) Account statements, transactions, **collection reports**, certificates, digital onboarding. (d) **Virtual account service**. (e) Beneficiary management (add, remove, amend). (f) KYC updates and **authorising transactions and users**. (g) **Account Verification Services**. Some services "may not be applicable until the Bank makes them available" (p64). | Settles the open category questions (below). SADAD, MOI and international transfers *are* in the business service list, despite not appearing on the business web pages. |
| **"Internal transfers"** (p17) | Intra-bank payment covers **both own accounts and other STC Bank accounts** | Category 4 must carry an `is_own_account` flag: own-account moves (liquidity management) behave differently from payments to other STC Bank customers |
| **Collection account** (p40, §11.7) | Clients can transfer "from their collection Account to any of its account" | **Validates our operating + collections account structure.** Collections→operating transfers are real internal flows, which the synthetic data lacks (no money ever moves between the two accounts) |
| **Merchant ID** (p9, p15) | A MID is issued per subscribed service | `merchant_id` in the proposed POS layer matches a real identifier |
| **Account Verification Service** (p33–36) | Verifies through the B2B channel that an end-customer's account number is linked to their identity number; requires end-customer consent; quarterly reports to the bank | Real identity-to-account linkage exists. This is relevant to the "own account elsewhere" assumption, but it covers the client's *end-customers* and does not by itself reveal the client's accounts at other banks |
| **Reversals and refunds** (p26–27, p43) | Collection transactions can be reversed by the end-customer's bank or payment provider and deducted from the client's accounts; refunds must be initiated within 5 business days of the request | Reversals and refunds are real statuses, so keep them in the ledger |
| **Rejected payments** (p30–31, p42) | Payment instructions are rejected if the total exceeds the available balance; orders can also be rejected for refund claims, factual error, fraud, legal violation or terms breach | A `rejected` status is realistic, and repeated rejections for insufficient balance are a liquidity-stress signal |
| **Business day and cut-off** (p5, p25) | A business day is not Friday, Saturday or a banking holiday; funds received after cut-off count as received the next business day | Value date ≠ posting date; the calendar must use the Fri–Sat weekend and banking holidays |
| **Limits** (p20–21) | The bank may set individual or aggregate transaction limits by value or count | Limit hits explain sudden drops that are not deterioration |
| **Statements** (p38) | A monthly statement of service-transaction fees on the first business day | — |
| **Fees, Appendix 1** (p61–62) | Portal setup and monthly fees waived. SARIE same-day 7 SAR, future-date 5 SAR. SWIFT 50 SAR. **Business payment 1.2%**. SADAD free. MOI free. Account verification 1.2% per transaction. IPS 0.5 SAR (≤500 SAR) and 1 SAR (500–20,000 SAR). Virtual account 0.5 SAR per account. | The IPS fee bands differ from the public fee page (≤2,500 SAR there), so treat the PDF as a possibly older or draft version |
| **Application form, Appendix 2** (p63–65) | **Client Name**, Owner Name, Nationality, **Client Brand Name**, CR number / Unified Number / Freelancer Certificate, CR issue and expiry dates, address, city, phone. A service checklist covering the services above. | **"Account name" most likely means Client Name (legal) and/or Client Brand Name (trade name).** Add both, pseudonymised, to `customers`; keep the CR number hashed as the group / dedup key |

### 7.2 Secondary sources (news; not official STC Bank statements)

- **Launch timeline:**
  - SAMA approved STC Pay's conversion to STC Bank in 2024 and a beta launch followed;
  - full operations were approved in early 2025 ([Arab News](https://www.arabnews.pk/node/2588148), [Argaam](https://www.argaam.com/en/article/articledetail/id/1785723), [STC notice](https://stcbank.com.sa/en/notice-of-transformation-to-stc-bank)).
- **Merchant figures** (reported, not verified on an official page): 200k+ registered merchants, more than a tenth of them using QR, and about 8k taking online payments ([Economy Middle East](https://economymiddleeast.com/news/stc-bank-launch-full-banking-operations-saudi-arabia-sama)).

### 7.3 Not found publicly (absence ≠ not offered)

- letters of guarantee and letters of credit (trade finance);
- named cash-management products beyond virtual accounts;
- a public API developer portal (the B2B channel exists, per the Corporate Channels terms).

SADAD, Ministry of Interior payments and international SWIFT transfers **were** found, in the Corporate Channels terms (§7.1a).

### 7.4 Opportunities for WASHEEJ [PROPOSAL]

- **Mudad / payroll is a public anchor** (5k+ businesses). A payroll shrinking or moving is the most defensible relationship signal.
- **The base is merchant-heavy** (POS, e-commerce, QR, multiple settlements a day). Merchant terminal-day signals fit STC Bank better than corporate trade finance.
- **POS financing is sized on POS sales.** A POS decline is therefore also a **credit-risk early signal** for the financing book. This is a second audience for the same alert.
- **Micro and SME scale** means many small customers per RM. The prioritisation and budgeted queue (already built) is the right design. Add a **portfolio view** for micro customers who have no dedicated RM.

---

## 8. Integration readiness (real STC Bank data)

| Question | Current state | Assessment |
|---|---|---|
| Ingestion separate from detection? | Yes: `ingest/validate.py` → clean ledger → `metrics/panel.py` → detection | Good |
| New categories mappable without a rewrite? | Partly: the panel and measures are driven by `taxonomy.py`, but flow codes are synthetic and there is **no source-to-canonical mapping file** | Add `mappings/<source>.yaml` (source code → `flow_type`) |
| Consistent identifiers? | In synthetic data, yes. Real data needs customer ↔ account ↔ merchant ↔ terminal keys, and the CR number as a group key | Not tested |
| Can the schema hold different products? | Yes, for flows in the taxonomy; no table for payroll runs or terminals | Extend (§4) |
| Missing fields handled safely? | Nullable columns allowed; tools mark `available = False` → missing evidence | Good pattern; extend to the coverage table |
| Calculations traceable to source records? | Evidence values come from deterministic SQL/pandas over transactions; the gate traces numbers to evidence; **no row-level lineage** (`txn_id` lists) on evidence | Add source-row references for the audit trail |
| Unavailable vs zero? | **No.** The panel writes zeros for any week with no rows | **Biggest integration gap** → `data_coverage` |
| AI grounded in structured evidence? | Yes: the LLM sees only tool outputs; the gate blocks untraced numbers; template fallback | Strong |
| Synthetic assumptions separated? | Mostly: `SECTOR_PROFILE`, `VARIANTS`, `config.py`. Some synthetic rules live in validation (non-SAR = invalid) | Move synthetic-only rules into a profile |
| Own-account detection | Uses the `is_own_account` flag, which the simulator sets for free | **Unverified for STC Bank.** Needs beneficiary name / IBAN matching |

**Realistic rating:** a **prototype with an integration-friendly shape**, not integration-ready.

**Estimated effort to first real-data run:**
- with a sample extract and field documentation: about 1–2 weeks of mapping and validation work;
- re-tuning thresholds on real history after that.

---

## 9. Innovative features

**Assessment of each feature:**

| # | Feature | What it does / problem solved | Data needed | How it works | Business value | Complexity | Hackathon? |
|---|---|---|---|---|---|---|---|
| 1 | **Retention ratio ("money that stays")** | Shows the share of money received that is swept to the customer's own accounts elsewhere. It rises **before** collections fall, which a level-only detector misses | Collections, own-account outflows (beneficiary match), balances | Weekly `own_out / collections` and the 4-week balance buffer vs the customer's own baseline; persistent-rise rule | Earliest money-based signal of wallet-share loss | S | **Yes** |
| 2 | **Relationship health timeline with stage** | Gives the RM one view: Healthy → Watch → Early warning → Deteriorating → Recovering. Solves "an alert is a point, but a relationship is a trajectory" | Existing measures + new leading signals | **Breadth score** = number of independent signals weakening (each from its own baseline), plus persistence; stage rules are deterministic; no probability | RM sees the **direction and breadth**, not one number | S–M | **Yes** |
| 3 | **POS terminal heartbeat** | Flags a terminal that goes quiet while the merchant's other terminals keep trading: a branch closed, or a terminal moved to a competitor | Terminal-day POS | Per-terminal expected-activity check (day of week + Hijri); "silent for k expected days" | Earliest POS signal; branch-level insight | S (once the terminal layer exists) | **Yes** |
| 4 | **Data coverage and confidence indicator** | Prevents false alarms from feed gaps; shows the RM why a verdict is uncertain | `data_coverage` | Each evidence item checks source coverage; the verdict is capped at INCONCLUSIVE when key sources are missing | Trust, and readiness for real integration | S | **Yes** |
| 5 | **Recovery monitoring after RM action** | Closes the loop: did the relationship recover after the call? | Decision log (exists), measures | Extend `workflow.outcome_after` to track the leading signals and stage over 8–12 weeks | Shows the system learns what works (without ROI claims) | S (partly built) | **Yes** |
| 6 | Cross-service behavioural fingerprint | Spots unusual ratios (payroll ÷ collections, POS ÷ transfers) | Existing | Ratio z-scores vs own history | Separates contraction (ratios stable) from migration (ratios break) | S | Optional (feeds #2) |
| 7 | Product concentration / next-product gaps | Finds customers using only one product (fragile relationships) | Holdings | Count and concentration index | Cross-sell plus fragility flag | XS | Optional |
| 8 | What-if simulator for RMs | "If payroll moves, what happens to the relationship?" | Generator | Replays a scenario | Demo appeal, little decision value | M | **No** (distraction) |
| 9 | Peer / sector early warning | Tells a sector-wide dip from a customer-specific one | Panel | Exists as `sector_compare`; add a sector shock scenario to test it | Fewer false alerts | S | Optional |

**Top five, ranked:**
1. Retention ratio.
2. Health timeline with breadth.
3. POS terminal heartbeat.
4. Data coverage and confidence.
5. Recovery monitoring.

---

## 10. Questions for the team (decide today)

1. **Claim:** do we commit to **"early warning measured as lead time before a simulated outcome"** (requires §6 items 1–3), or reposition the pitch as "earlier and more accurate than balance and seasonal alerts" with today's data? We should not do both half-way.
2. **Scope by 21 Nov:** approve the **minimum set**:
   - staged scenarios;
   - leading levers;
   - lead-time evaluation;
   - two-leg internal transfers;
   - payroll runs;
   - data coverage.
   Should the POS terminal layer be included, or treated as a stretch goal?
3. **Customer mix:** add a micro segment, which shifts realism toward STC Bank's merchant base. Should we keep L-size customers for "corporate"?
4. **Products:** drop LG / LC from the narrative? Add QR and payouts?
5. **Holdout policy:** regenerating data means a **new** holdout (seed 303), frozen before tuning. The current holdout results stay in the record as "v1". Agree?
6. **Monitoring frequency:** payroll monthly, POS daily or weekly, transfers weekly. Agree?
7. **Owners:**
   - generator — Randa + Faisal;
   - evaluation — Randa;
   - narrative and STC questions — Ahmed;
   - timeline UI — Dana.

## 11. Questions for STC Bank (challenge owner)

1. **"Account name":** is it the "Client Name" (legal) or the "Client Brand Name" from the Corporate Channels application form, or the account title?
2. **"Internal transfers":** your Corporate Channels terms cover both own-account and other-STC-Bank-account payments. Which did you mean, or both? Do collection accounts routinely sweep to operating accounts?
3. **Incoming local transfers:** is the remitter's name and bank visible? On outgoing transfers, is the beneficiary IBAN or name visible, so we can recognise "own account at another bank"?
4. **Payroll:** is it a batch total, or per employee? Is headcount available? Is Mudad/WPS status visible?
5. **POS:** is the data transaction-level or terminal-day? Do terminal IDs and branch IDs exist? Is the settlement always to an STC Bank account?
6. **Balances:** are daily end-of-day balances available for all business accounts?
7. **Outcome:** what does STC Bank consider "relationship deterioration"? For example: payroll moved, account dormant for N days, POS terminals returned, or a share-of-wallet drop. This defines our ground truth.
8. **RM coverage:** do micro merchants have RMs, or are they portfolio-managed? What weekly case load is realistic?
9. **Lead time:** what lead time is useful for an RM to act: 30, 60 or 90 days?
10. **Products:** the Corporate Channels terms list SADAD, MOI, SWIFT, payroll, virtual accounts and account verification. Which are live today, and are QR payments, payouts and trade finance offered to business customers?
11. **Virtual accounts:** do merchants use virtual accounts or collection reports to identify payers? Payer-level collections would be a strong early signal.

---

## 12. Recommended next steps

**Immediate (today, 18 Nov):**
- **Decide:** question 1 in §10, plus the minimum set.
- **Send:** the §11 questions to the challenge owner.
- **Done:** the Corporate Channels terms PDF was read in full (§7.1a).

**Short term (by 21 Nov), in order:**
1. **Generator v2:**
   - staged timelines and outcome date;
   - leading levers;
   - recovery, pattern-change and data-outage scenarios;
   - two-leg internal transfers;
   - balances on all accounts;
   - payroll-run table;
   - micro segment;
   - account names.
   Keep v1 reproducible.
2. **Measures:**
   - retention ratio;
   - balance buffer;
   - payroll headcount;
   - breadth score;
   - a "watch" stage driven by leading signals.
   Keep the existing persistent-breach rule as the confirmation tier.
3. **Coverage:** the `data_coverage` table, and evidence capped at INCONCLUSIVE when key sources are missing.
4. **Evaluation:** lead time before the outcome (30/60/90 days), false alerts per horizon, recovery-scenario false alerts, per-segment results. Generate the **new holdout**, freeze, run once.
5. **Docs and decks:** update the numbers. Report v1 (late detection) honestly next to v2.

**Future (after the hackathon):**
- the POS terminal layer at full depth;
- corporate groups;
- a source-mapping layer for STC Bank extracts;
- row-level lineage;
- calibrated risk (only with real outcomes);
- QR, payouts and international flows.

---

## 13. Final recommendation

1. **Good enough?**
   - For anomaly detection, yes.
   - For **early warning, no.** The data has no early-warning stage. On holdout the system fires a median 10 weeks after the change starts, with only 26% of cases caught before the decline had fully played out. **Improve it significantly, but by targeted extension, not a rebuild.**
2. **Five most important improvements:**
   - (1) staged scenario timelines with an outcome date;
   - (2) leading levers (retention, balance buffer, payer churn, payroll split);
   - (3) lead-time evaluation at 30/60/90 days with recovery scenarios;
   - (4) data coverage, so "no data" never reads as "zero activity";
   - (5) restructuring the STC categories: two-leg internal transfers, payroll runs, POS terminal-day.
3. **Initial foundation from STC's five categories:**
   - **Local transfers, payroll, POS and internal transfers** form the transaction core.
   - **Account name** belongs in the customer and account tables.
   - Payroll and POS are the strongest anchors given STC Bank's public focus (Mudad, merchants).
4. **Additional categories:**
   - daily balances for all accounts (a signal, not a category);
   - channel on transfers (IPS / RTGS / internal);
   - rejected and failed statuses;
   - e-commerce (keep);
   - QR payments and payouts (optional, publicly listed).
5. **Essential dimensions for early detection:**
   - each customer's own baseline, adjusted for Hijri and sector;
   - **retention / sweep ratio**;
   - **balance buffer**;
   - payroll headcount and payday regularity;
   - counterparty churn (payers leaving);
   - terminal-level POS activity;
   - **breadth** (how many independent signals weaken);
   - persistence and slope;
   - data coverage.
6. **Avoid:**
   - more customers or rows for their own sake;
   - raw POS transaction rows;
   - trade finance and international flows for now;
   - deep-learning models;
   - "probability of churn" percentages;
   - a what-if simulator;
   - any claim of real-world lead time.
7. **Strongest synthetic architecture:**
   - an event-level ledger as the single source of truth: transactions + payroll runs + POS terminal-days + daily balances for all accounts + a coverage table;
   - a customer → account → merchant → terminal hierarchy;
   - derived daily, weekly, monthly and yearly aggregates, with **each measure on its own monitoring frequency**;
   - hidden staged ground truth (early-warning, progressive and outcome dates), physically separated, as today.
8. **Approve today:**
   - the claim decision (§10 Q1);
   - the minimum v2 data set (§6 ranks 1–3, 5–7);
   - a new frozen holdout;
   - the questions to send to STC Bank;
   - owners.
9. **Three most valuable innovations:**
   - (1) the **retention ratio**, as a leading wallet-share signal;
   - (2) the **relationship health timeline with a breadth score** (Healthy → Early warning → Deteriorating → Recovering);
   - (3) the **POS terminal heartbeat**.
10. **Credibility for real integration:**
    - add a source-to-canonical mapping file and the `data_coverage` table;
    - trace every evidence number to source rows;
    - make the "own account elsewhere" rule depend on beneficiary-name / IBAN matching rather than a free flag;
    - move synthetic-only rules out of validation;
    - publish a one-page **data requirements sheet** listing exactly which STC fields each signal needs and what happens if a field is missing;
    - say plainly that thresholds must be re-tuned on real history.

---

## Appendix: how the timing figures were measured

- **Method:** a read-only script in the session scratchpad re-ran the frozen tiered detector (`pooled_hijri` + `lag52`, `DetectConfig()` defaults) on `holdout`, then joined the hidden labels after prediction.
- **"Before ramp complete":** the alert's week ends before `start_date + ramp_days`.
- **Within 30/60/90 days:** measured from `start_date`, over all 118 positives.
- **What was not changed:** nothing in the repository was modified, and holdout scores were not re-reported as new results.

**Holdout timing by scenario, alert tier:**

| Scenario | Detected | Median weeks to alert | Median ramp length (weeks) | Detected before ramp complete | Median shortfall at alert |
|---|---|---|---|---|---|
| Contraction | 25 | 10.6 | 11 | 40% | −31.5% |
| Migration, gradual | 21 | 12.0 | 13 | 43% | −43.1% |
| Migration, abrupt | 15 | 6.4 | 2 | 0% | −54.2% |
| Migration, partial | 7 | 15.0 | 14 | 43% | −45.6% |
| Product decline | 19 | 7.9 | 5 | 0% | −37.0% |
| Ambiguous mixed | 11 | 17.7 | 14 | 27% | −37.7% |

SYNTHETIC DATA. Fictional customers, not STC Bank data.
