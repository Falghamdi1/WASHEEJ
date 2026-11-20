# WASHEEJ simple dataset template (v0.2)

**Status:** PROPOSAL, 20 Nov 2026, for team review. The design is not locked, and Stage 2 is not approved.

**Contents:** the template is empty, with no records. Everything loaded into it must be SYNTHETIC and fictional.

**Files:**

| File | What it is |
|---|---|
| `WASHEEJ_Dataset.xlsx` | 9 empty table sheets, plus guide sheets (Tables, Signals, Scenario_Guide, Dictionary, Screens, Lists) |
| `WASHEEJ_Dataset_Diagram.png` | How the tables connect |
| `build/build.py` | One script that regenerates both files |
| `_archive_v0.1/` | The earlier 24-table version, kept for reference only |

## The story the data must tell

STC Bank's challenge describes a company that keeps its accounts but **slowly moves payments, payroll and money to another bank**.

WASHEEJ has to do four things with that:
1. spot the early signs;
2. tell them apart from things that look the same: seasons, a POS-to-online shift, a shrinking business, a short dip, missing data;
3. explain why;
4. suggest an action that the RM decides on.

Every table below exists for that story, and nothing else.

## 9 tables, 75 fields

![Dataset diagram](WASHEEJ_Dataset_Diagram.png)

| Table | One row per | Why it exists |
|---|---|---|
| `customers` | company | Sector, size and city give the right seasonal pattern and peer group |
| `customer_products` | customer × product | Nobody is flagged for a product they never had |
| `transactions` | money movement | Customer payments, supplier payments, payroll (with employee count), bills, internal moves, card settlements. Includes the other party, its bank, and whether it is the company's **verified** own account |
| `card_sales_daily` | terminal × day (or online × day) | Silent terminals, and POS-to-online shifts |
| `daily_balances` | customer × account × day | Operating-balance signal |
| `data_gaps` | missing / late period | Missing data means "unknown", never "zero" |
| `calendar` | day | Hijri months, Ramadan, Eid, national days, business days |
| `scenarios` (hidden) | company | Answer key, read only by the evaluation script |
| `alerts` (output) | company × date | Label, reason, confidence, evidence for and against, action, RM decision, result |

## 8 signals

Each company is compared with **its own** normal: the same season last year and its recent level. No fixed % threshold is used.

| Code | Signal | Timing | Watch out for |
|---|---|---|---|
| K1 | Collections vs normal | Late | Ramadan / Eid, a shrinking business |
| K2 | Regular payers still paying | **Early** | A client the business lost |
| K3 | POS terminals active | **Early** | Renovation, terminal swap |
| K4 | Payroll here (headcount, payday) | **Early** | Real layoffs |
| K5 | Money moving to own accounts elsewhere (verified only) | **Early** | Group cash pooling |
| K6 | Operating balance | **Early** | A big purchase, payday |
| K7 | Supplier payments | Context | Falls **with** sales = shrinking; falls **alone** = moving |
| K8 | Online vs POS mix | Context | POS down + online up at this bank = channel shift |

**How a label is decided:**
1. **Check the data.** If data is missing, or there is less than 6 months of history, the label is **inconclusive**.
2. **Look for a normal explanation.** A season, a channel shift or a shrinking business gives **normal_change**.
3. **Count the unexplained early signals** (K2–K6).
4. **Label.** One early signal gives **watch**. Two or more from different areas give **early_warning**.

Moving to another bank is never claimed unless K5 shows verified own accounts.

## 10 scenarios

These are proposed and still need checking by our banking lead.

| ID | Scenario | WASHEEJ should say |
|---|---|---|
| S01 | Healthy | healthy |
| S02 | Seasonal dip | normal_change (seasonal) |
| S03 | Temporary dip (one branch closed) | watch |
| S04 | Business shrinking | normal_change (business shrinking) |
| S05 | POS → online shift at this bank | normal_change (channel shift) |
| S06 | One product lost (payroll moved) | early_warning (product loss) |
| **S07** | **Relationship drift (main case):** early signs while totals are still normal, then decline | **early_warning**, with priority rising over time |
| S08 | Data gap | inconclusive (data); no RM alert |
| S09 | Warning, RM acts, recovery | early_warning, then healthy |
| S10 | New customer | inconclusive (short history) |

S02–S05 are the look-alikes. Avoiding false alarms on them is half of what makes the result credible.

## What was cut from v0.1, and why it's fine

| Cut | Why |
|---|---|
| Separate accounts, counterparties, terminals and settlements tables | Their key facts now live as columns: `account_type`, `counterparty_bank`, `is_own_account`, `terminal_id` |
| Payroll file table | Payroll is a transaction with `employee_count` |
| Evidence, recommendations and outcomes tables | All folded into `alerts` |
| Indicator values table | Signals are computed in code from the 9 tables |
| SWIFT, financing, QR, virtual accounts, settlement delays, fees, CRM | Not needed for the core story. They can be added later as a category value or a column |
| 22 indicators → 8 signals; 18 scenarios → 10 | Fewer, sharper, and each one easy to explain to a judge |

## Rules that make it trustworthy

- **Synthetic labelling:** synthetic data is always labelled (`data_origin = SYNTHETIC`).
- **No real identifiers:** no real names, IBANs or employee data.
- **Hidden answer key:** the `scenarios` table is never read by the detector, the AI agent or the screens. Only evaluation compares it with `alerts`.
- **Splits:** tune on `dev`; score `test` once.
- **Measure early, not just correct:** how many days before `outcome_date` the first alert fired, and how many false alarms S01–S05 produce.

## Questions for STC Bank

These don't block the template.

1. Can the bank verify that an outside account belongs to the customer? (This drives K5.)
2. Is the payroll headcount visible? (K4)
3. Are terminal IDs available? (K3)

## Sources

The challenge text comes from [agentx.sa/pages/finance](https://www.agentx.sa/pages/finance), re-read on 20 Nov 2026.

STC Bank publishes the services used here: transfers (Sarie IPS / RTGS, intra-bank), payroll via Mudad, POS, e-commerce and SADAD. They appear on [stcbank.com.sa/en/business](https://stcbank.com.sa/en/business) and in the [Corporate Channels terms](https://merchant.stcbank.com.sa/assets/Corporate_Channels_Final_Draft_Approved_SAMA.pdf).

The dataset research, peer-bank context and full source list are in `_archive_v0.1/WASHEEJ_Dataset_Template_Report.md`.
