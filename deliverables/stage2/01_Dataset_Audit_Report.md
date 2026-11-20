# 01: Audit of the team's approved dataset

**Status:** Stage 2, 20 Nov 2026.

**Files audited:** read-only copies of `STC_Bank_Dataset_Template_فارغ.xlsx` (empty template) and `STC_Bank_Dataset_معبأ.xlsx` (populated). The originals in `Downloads` were not changed.

**What this data is:** every record is **SYNTHETIC**. Nothing here is STC Bank data.

**How it was checked:** every number below was computed from the populated workbook by `washeej/team/validate.py` (34 checks) and the audit scripts. Nothing was taken from the workbook's own descriptions without checking.

## What the workbook contains

| Sheet | Rows | Grain | Role in WASHEEJ |
|---|---|---|---|
| العملاء (customers) | 120 | company | Input: static profile |
| المنتجات (products) | 542 | product | Input: open and close dates. Close reason is restricted (see C4) |
| اللقطة الشهرية (monthly snapshot) | 2,880 | company × month, Nov 2024 – Oct 2026 | Input: the core behavioural series |
| الأحداث والتفاعلات (events) | 535 | event | Input: Arabic free text plus metadata. `ai_sentiment` is not trusted (see C5) |
| التسميات (labels) | 2,249 | company × as-of month | **Ground truth: hidden from detection** |
| التنبيهات (alerts) | 71 | alert | UI examples only, not model output (see C6) |
| السيناريوهات (scenarios) | 11 | scenario | Answer-key catalogue |
| قاموس البيانات / القوائم | 87 / 13 | – | Dictionary and allowed values |

The empty template has the same 10 sheets and the same 85 column headers. Every header carries its English technical name in brackets, e.g. `متوسط الرصيد (avg_balance)`. That bracketed name is used as the canonical internal ID.

## 1. What is already good

- **Referential integrity is clean.**
  - 120 unique `client_id`s, and every product, snapshot, event, label and alert row resolves to one of them.
  - No duplicate `product_id`, `event_id`, `alert_id`, or (`client_id`, `snapshot_month`) pairs.
  - Every company has all 24 months, and each company belongs to exactly one scenario.
- **Products agree with the monthly data.**
  - `active_products` matches the product table's open and close dates in **2,880 of 2,880** rows.
  - No company shows payroll or POS activity without holding that product.
- **The scenario signals are real and staged in time, not only a final drop.** Median value against the company's own baseline (k = months from `decline_start_month`):

  | Scenario | Earliest visible signal | k = -3 | k = -1 | k = 0 |
  |---|---|---|---|---|
  | S01 payroll migration | `payroll_employees` | 0.80 | 0.40 | 0.10 |
  | S02 liquidity leakage | `self_transfer_out_amount` | ×1.5 | ×31 | ×45 |
  | S03 collections diversion | `active_pos_terminals` | 1.00 | 0.47 | 0.00 |
  | S04 refinancing | `loan_outstanding` | 1.02 | 0.84 | 0.00 |
  | S07 silent withdrawal | `digital_logins` | 0.71 | 0.40 | 0.27 |
  | S08 management change | event "تغيير إداري" about 100 days before; payroll 0.90 | | | |
  | S05 service dissatisfaction | `failed_txn_count` ×3.6 and complaints; activity is flat until k = 0 | | | |
  | S06 price sensitivity | price-negotiation events 34–55 days before; activity is flat until k = 0 | | | |

- **Look-alikes exist.**
  - **S09 financial distress:** everything falls, `dpd_days` rises to 75–127, utilisation goes up, and there are no transfers to other banks.
  - **S10 seasonal:** the April dip repeats in both years in food and retail.
  - **S11 stable:** 52 companies.
  - Sector seasonality is visible even in S11. Food and retail show the Ramadan peak and post-Eid dip (Apr 2025: 0.83; Apr 2026: 0.86–0.88), and contracting dips in summer 2025 (0.85).
- **The design is honest about class imbalance.** About 17% of companies decline. The README already asks for Recall, Precision@K, PR-AUC and lead time rather than accuracy.
- **The bilingual layout is easy to map.** Arabic labels sit beside stable English IDs, and the Arabic text reads without encoding problems.

## 2. What must be corrected before integration

These are handled by the loader and the mapping. **The original files are not edited.**

| # | Issue (evidence) | Fix applied |
|---|---|---|
| C1 | **Labels and alerts would leak into detection.** `scenario_id`, `decline_*`, `root_cause` and `relationship_state` are answer keys. The alerts sheet's `detected_scenario` matches the true scenario for 57 of 71 alerts, so the alerts were made from the truth. | The loader writes labels and alerts to a separate `hidden/` folder that only `eval/` reads. A test fails if detector, diagnosis or agent code imports it. |
| C2 | **For S09, `decline_start_month` means "distress onset", not decline.** S09 has 30 label rows dated after `decline_start_month`, always with `decline_next_90d = 0` and `decline_type = لا ينطبق`. | It is renamed `change_onset_month` in the hidden truth, with `onset_kind = distress` for S09 and `decline` for S01–S08. |
| C3 | **The label window is anchored to when the move is nearly finished.** For S01 and S03 the activity has already fallen 60–100% by k = 0, so "lead time before `decline_start_month`" overstates how early a warning is. | Evaluation reports two lead times: (a) days before `decline_start_month`, and (b) days after the first visible change: two consecutive months in which the scenario's key metric moved 15% from its earlier level (or doubled, for transfers and failures). (b) is the honest "how early" number; see `07`. |
| C4 | **`close_reason = انتقال لمنافس` (moved to competitor) appears only in decline scenarios** (66 of 66). It is the answer, recorded at closure. | The detector sees only that a product closed and when, and only once `close_date ≤ as_of`. The reason goes to the hidden truth, and the agent may show it as RM-entered text only after closure. |
| C5 | **`ai_sentiment` is not AI output.** There are only 28 distinct texts across 535 events, each with one fixed sentiment. | Sentiment and intent are recomputed by WASHEEJ's own Arabic classifier. The workbook value is kept as `sentiment_workbook` for comparison only. |
| C6 | **The simulated alerts cannot be used as evidence of performance.** All 71 are "closed". 67 have `rm_feedback = تنبيه صحيح` (correct). No outcome is "retained". The S09 alerts fire 57–60 days *after* onset. | Used only to check that the RM screen can show their fields. Excluded from every metric. |
| C7 | **Units do not match the dictionary.** `utilization_pct` is stored as 0–0.99, while the dictionary says 0–100%. | The mapping records the unit as a fraction. |
| C8 | **Payroll coverage can exceed 100%.** In 112 rows across 14 growing companies (13 S11, 1 S10), `payroll_employees > employees_count`, because `employees_count` is a static value. | Coverage is capped at 1.0 and flagged `coverage_over_static_headcount`. It is not treated as an error. |
| C9 | **`resolution_days` is missing on 6 events.** | Kept as missing (unknown), never 0. |

## 3. Known limitations accepted for the first prototype

- **Monthly data only.** There are no transactions, daily balances or terminal-level POS figures. Consequences:
  - weekly or daily early signs cannot be shown;
  - the existing weekly detector runs on months, which gives few points per baseline;
  - "who stopped paying" (regular-payer signal) cannot be computed.
- **Missing data cannot be told apart from zero activity.** There is no coverage or feed-status field:
  - 54% of POS rows and 21% of payroll rows are 0, which here means "no product" or "moved", never "not received";
  - there is no missing-data scenario.
- **Ownership of outside transfers is assumed, not evidenced.** `self_transfer_out_amount` is said to be "identified from beneficiary name or IBAN", but there is no confidence or verification field.
- **Small and balanced by design.** There are 6 companies per decline scenario and 120 in total. A per-scenario metric rests on 6 cases, so all results are illustrative.
- **The event text is templated.** 28 sentences repeat, so Arabic NLP accuracy on this sheet says little. A separate validation set is used (see 07).
- **Some fields are probably derived inside the generator rather than simulated independently.** Examples: `utilization_pct` moves exactly with `loan_outstanding`, and `bank_revenue` and `revenue_at_risk` look like formulas. Under CLAUDE.md, revenue at risk is shown only as a synthetic figure, never as an ROI claim.
- **The generator code is not included.** The workbook says how it was made (README row 19) but ships no script, so it cannot be reproduced exactly. Our generator (see 04) follows the stated recipe and writes the same schema.

## 4. Scenario coverage for the demo

| Needed demo case | In the approved data? | Notes |
|---|---|---|
| Payroll migration, liquidity, collections, refinancing, silent withdrawal, service, price, management change | Yes (S01–S08) | |
| Financial distress versus migration | Yes (S09) | |
| Seasonal change | Yes (S10, plus sector seasonality) | |
| **A: POS → e-commerce channel shift, collections stable** | **No** | S03 drops POS *and* e-commerce together. Added as versioned extension **S12**; the fields already exist. |
| **D: missing or delayed data feed** | **No** | The schema has no coverage field. Extension **S13** adds a separate `data_coverage` table, and no approved column is changed. |
| Warning, then recovery | **No** | Extension **S14**, generator only. |
| Temporary disruption | Partly | One-off dips appear inside the S11 noise. |

Extensions S12–S14 exist only in the generated datasets `team_gen_dev` and `team_gen_holdout` (`washeej/sim/team_generator.py`). They never touch the approved data, and every result reports them separately.

## 5. Improve in a later dataset version

These are in order of value for early detection:

1. A per-month, per-source coverage flag (`received / late / missing`), so that zero activity and unknown can be told apart.
2. Ownership evidence on outside transfers: `beneficiary_match = verified / name_only / unknown`.
3. Weekly or daily aggregates for inflows, POS and payroll. Even weekly data roughly quadruples the baseline points.
4. Top-N payer concentration per month, which would enable the "regular payers still paying" signal.
5. Label anchoring at the *first* change month as well as at completion.
6. More companies per scenario, from at least 30 independent seeds, so that results are not driven by 6 cases.
7. Real Arabic message variety: paraphrases, dialect, and mixed Arabic and English.
