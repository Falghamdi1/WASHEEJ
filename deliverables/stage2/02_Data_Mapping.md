# 02: Data mapping, from the team workbook to WASHEEJ

**Data:** SYNTHETIC.

**Code:**
- `washeej/team/fieldmap.py` holds the field mapping.
- `washeej/team/load.py` is the loader.
- `washeej/team/validate.py` holds the checks.

**Full field list:** `03_Bilingual_Field_Mapping.csv`, with Arabic labels and descriptions.

## 1. How the workbook enters WASHEEJ

```
STC_Bank_Dataset_معبأ.xlsx  (read-only copy: data/team/approved_v1/, sha256 in SHA256SUMS)
        │  python -m washeej.team.load
        ▼
data/processed/synthetic/team_v1/
  public/   customers · products · monthly · events          ← detection, diagnosis, agent and UI read ONLY this
  hidden/   labels_hidden · truth_hidden · alerts_sim_hidden · product_close_reasons_hidden · scenario_catalogue_hidden
            ← only eval/ reads this (a test fails if any other module mentions it)
  meta/     field_map.csv · source_manifest.json · validation_report.json
```

The original files in `Downloads` and in `data/team/approved_v1/` are never written to. A test re-hashes the copies on every run.

## 2. Sheets to internal tables

| Workbook sheet | Internal table | Role | Notes |
|---|---|---|---|
| العملاء | `customers` | input | `client_id` → `customer_id`; `segment` → `size_band`; `company_name` is shown in the UI only and never sent to the LLM |
| المنتجات | `products` | input | Open and close dates are used only as of each month. `close_reason` is moved to the hidden folder |
| اللقطة الشهرية | `monthly` | input | One row per customer per month; 20 measures. `utilization_pct` → `utilization`, stored as a 0–1 fraction |
| الأحداث والتفاعلات | `events` | input | `text` → `text_ar`, kept verbatim. `ai_sentiment` → `sentiment_workbook` (restricted: comparison only). WASHEEJ adds `intent`, `sentiment`, `other_bank_reference` and `cues` |
| التسميات | `labels_hidden`, `truth_hidden` | truth | `decline_start_month` → `change_onset_month`. `onset_kind` is `decline` (S01–S08) or `distress` (S09) |
| التنبيهات | `alerts_sim_hidden` | ui_example | Simulated alerts; used only to check that the screen can show their fields |
| السيناريوهات, قاموس البيانات, القوائم | meta | meta | The lists sheet drives Arabic → English code translation by position, with a length check |
| `data_coverage` (extension) | `data_coverage` | input | Only in generated workbooks: received / missing for each customer-month |

## 3. Transformations

These are also listed in `source_manifest.json`.

1. Headers `Arabic (english_id)` are split. The English ID maps to an internal field, and the Arabic label is kept.
2. Category values become English codes, for example `تجزئة` → `retail`. The Arabic original stays in `<field>_ar`.
3. Dates are parsed. Month keys are set to the first day of the month.
4. Blank numbers stay missing. **Nothing is filled with 0.**
5. Answers are moved out of the inputs: labels, alerts, `close_reason`, and the scenario catalogue.
6. Every public table gets `data_origin = SYNTHETIC`.

## 4. How the monthly data meets the existing (weekly) architecture

The existing pipeline is built on a transaction ledger and weekly panels. The approved workbook has neither. The approach was therefore not to redesign, but to give the monthly data the same interface the existing components already read.

| Existing component | What it reads | Monthly source (`washeej/team/context.py`) |
|---|---|---|
| Detection rule `detect.breach_table` | prediction table (`customer_id, measure, week_start, value_sar, expected_sar, z, …`) | the same columns, from `team/monthly.py`. `week_start` holds the month start. **The rule is unchanged.** |
| Evidence tools `tools.run_all` | `ctx.tools` registry | `team/tools.py`: 10 monthly tools with the same `EvidenceItem` contract |
| Diagnosis `diagnose.diagnose` | evidence items | unchanged; it also accepts `last_month_z` for persistence |
| Evidence gate `gate.apply_gate` | report and evidence | unchanged |
| Investigation agent `agent.investigate` | `ctx` and its tool descriptions | the **same single agent**; it reads the monthly tool list and is told the data is monthly |
| Playbook, queue, decision log | verdicts and the alert | unchanged |
| Outcome tracking | weekly `outcome_after` | `team/outcome.py`: the same statuses, over months |
| RM workspace `app/app.py` | `ctx.customers`, `preds`, `panel`, `holdings`, `facilities` | provided by `TeamContext`; the UI adds a monthly chart, an Arabic interaction panel and an outcome panel |

## 5. Measures

| Internal measure | Built from | Role in detection |
|---|---|---|
| `inflow_amount` | `inflow_amount` | core (money in) |
| `payroll_amount` | `payroll_amount` (PAYROLL holders) | core |
| `card_sales` | `pos_volume + ecom_volume` (POS or ECOM holders) | core: one channel absorbing the other is not money leaving |
| `pos_volume`, `ecom_volume`, `avg_balance`, `digital_logins` | same names | support: can raise a watch, never an alert |
| `operating_out` | `outflow_amount − self_transfer_out_amount` | used in evidence only |

Product-stop and surge triggers:

| Trigger | Fires when |
|---|---|
| `payroll_employees` = 0 | after 6 months of payroll |
| `active_pos_terminals` = 0 | after 6 months of use |
| `loan_outstanding` → 0 | with no arrears |
| own-account transfers surge | 3× the usual level and at least 10% of usual money in, two months running |
| interaction signal (watch only) | an exit or external-offer message, or 3 or more complaints in 90 days |

## 6. What the existing components cannot use from this data, and why

- **`counterparty_check`** (recurring payers who stopped paying) needs payer-level transactions, which the workbook does not have. It is absent from the monthly tool set, and its absence is stated rather than approximated.
- **The weekly pooled Hijri regression** needs weekly series covering several years. Monthly data uses `level6_sector` instead: the customer's own level adjusted by sector peers in the same month. Hijri events are still named for every case window.
- **Payroll runs and day-level dormancy** have no day-level data here, so the monthly product-stop rule replaces them.
