# Program Phase 8b: audit of missing data sources

**All data are SYNTHETIC.** 29 Nov 2026, branch `p8-agent`. Protocol: `25_Phase8_Protocol.md` section 8. This audit
changes nothing under `washeej/` and reads no hidden label: it compares the product's own output with and without a
source.

## 1. Method (written and committed before the audit was run)

- Dataset `team_v41_central_dev1`. Alerts raised on the **full** data are kept, so runs pair case by case: a fixed-seed
  sample (20261129) from six alert months spread over the data, up to 135 per month.
- A source is removed from a copy in memory. No file is changed.
- **Sources:** payroll (`payroll_employees`, `payroll_amount`); POS (`pos_volume`, `active_pos_terminals`); e-commerce
  (`ecom_volume`); loan balances (`loan_outstanding`); credit use (`utilization`); arrears (`dpd_days`); digital
  (`digital_logins`, `active_users`); failed transactions; own-account transfers; outflows; average balance;
  interactions (`events`); product register (`products`); recorded headcount (`customers.employees_count`); coverage
  table. Money in is left out: most alerts are raised on it, so removing it tests detection more than the tools.
- **Two modes.** *Never delivered:* the whole history is missing (NaN, or an empty table). *Feed stopped:* the last four
  months up to the alert are missing, while the coverage table still says "received". The second does not apply to the
  product register, recorded headcount or the coverage table. Baselines are recomputed from the reduced data.

## 2. Acceptance (written before the run)

A tool **uses** a source on a case when, with the source present or removed, it has an item that depends on it (the
value keys listed in `eval/p8b_audit.py`; for the three tools that read the alert's own measure, that measure). With the
source removed, for each such case:

| Class | Meaning | Acceptance |
|---|---|---|
| unavailable | No available item depends on the source, and the tool has an item marked unavailable (or the tool failed) | passes |
| silent | No available item depends on it, and nothing is marked unavailable | fails |
| states | An available item still depends on the source | fails: missing is treated as known (often as zero or "none") |

Also required of any fix: no verdict treats a missing source as zero activity, and with all sources present the output
is unchanged. Verdict, scope, concern and gate changes against the full-data run are reported for every removal.

Not covered: a gap in the middle of the history, one customer's feed rather than all, and the weekly ledger.

## 3. What was run

`python -m eval.p8b_audit` (27 removals, 752 cases from `2023-07`, `2024-03`, `2024-11`, `2025-06`, `2026-02`,
`2026-10`; full-data verdicts: 679 inconclusive, 64 deterioration, 8 contraction, 1 seasonal) and
`python -m eval.p8b_checks`. Control: a copy with nothing removed gave identical items, verdicts, scope and concern on
all 752 cases. Outputs: `p8b_audit.json`, `p8b_checks.json` in `data/processed/analysis_results/data_intelligence/`.

## 4. Findings

### 4.1 Two defects with every source present

1. **`baseline_calendar_check` fails on every card-sales alert.** It looks for a `card_sales` column that the monthly
   table does not have (`KeyError`); the failure is swallowed and shown as "Tool baseline_calendar_check failed." as
   missing evidence. `team_v1` (the app's team dataset): 9 of 9 card-sales alerts out of 200. `dev1`: 302 of 302 of 5,600.
2. **A month the coverage table marks "not received" is still counted as zero** in the stated percentage (the expected
   sum includes it, the actual sum does not). `dev1`: all 3 alerts with a flagged month. Example: stated -42.5%; over the
   received months only, -15.9%. Another: stated -17.0%, received months +33.0%. All 3 were inconclusive. `team_v1` has no
   alert with a flagged month. The same sum is used by `sector_compare` (read from the code).

### 4.2 Missing sources (acceptance of section 2)

"Never" = never delivered; "stopped" = last four months missing, coverage still "received". Numbers are cases.

| Source removed | What fails | Verdicts changed |
|---|---|---|
| Arrears | `distress_check` says nothing (292); `product_usage_check` still claims deterioration, "with no arrears" (29) | 44 in both modes, **38 inconclusive to contraction** |
| Interactions | `interactions_check` "No recorded interactions" (752); `service_quality_check` "0 service complaint(s)" (501); `product_usage_check` states (11) or is silent (15) | 9 |
| Product register | `product_usage_check` "No product drop-off detected across 0 products held" (707); silent (5) | 15 |
| E-commerce | `product_usage_check` "no e-commerce channel" (53); stopped: baseline tools state a fall (persistence 44, sector 35) | 7 never; 33 stopped, **26 inconclusive to seasonal** |
| POS | `product_usage_check` silent (53); stopped: baseline tools state a fall (persistence 47, sector 47, calendar 13) | 12 never; 38 stopped, **27 inconclusive to seasonal** |
| Payroll | `product_usage_check` silent (25); stopped: "-100.0%" from three baseline tools (44 each) | 20 |
| Digital | `engagement_check` says nothing (373); stopped: three baseline tools state a fall (63 each) | 6 |
| Average balance | stopped: three baseline tools state a fall (173 each) | 2 never; 4 stopped |
| Loan balances | `product_usage_check` silent (4) | 3 |
| Credit use | `distress_check` states "0.0% used" (4) | 0 |
| Own transfers, outflows, failed transactions, coverage table | passes: marked unavailable | 43, 20, 8, 1 |
| Recorded headcount | passes by the letter, but **`product_usage_check` crashes** (`ValueError`, 650 calls) and loses all product evidence | 33, 30 of them deterioration to inconclusive |

- **Missing read as a sector-wide season.** When a whole feed stops, the customer and its peers all read -100%, so
  `sector_compare` says they moved together and cases become **seasonal**, which closes them with no action.
- **The evidence gate passed every case** in every removal: the sentences match the tool values, and the values are
  wrong. The gate checks that a figure comes from a tool, not that the tool had data.
- **Marked is not enough on its own.** With own transfers or failed transactions removed, the tools say unavailable, yet
  some cases move from inconclusive to deterioration (11 and 4) because counter-evidence disappeared.

### 4.3 Detection (frozen, outside 8b; recorded only)

The product-stop rule reads a missing value as "not used". In stopped mode it raised product-stop signals that the full
data does not: payroll 821, POS 353, loan balances 388, arrears 0 (customer and product pairs, `dev1`, 1,000 customers).

### 4.4 Limits

Whole feeds only (all customers at once): one customer's feed was not tested. The coverage table is per customer and
month, not per source, so a stopped feed cannot be recorded in it today. Weekly ledger not covered. Real feeds may fail
differently.

## 5. Proposed fixes (nothing changed; each needs your approval)

| # | Fix | Changes output with all data present? |
|---|---|---|
| F1 | Calendar check builds card sales from POS plus e-commerce instead of failing | Yes, on card-sales alerts: measure before adopting |
| F2 | Baseline and sector sums use only months with a value; a window with a missing month is marked unavailable | Yes, only where a month is missing |
| F3 | Missing arrears, credit use or digital: an unavailable item; no "no arrears", no "0% used"; no deterioration claim that needs arrears | Intended no |
| F4 | Missing payroll, POS, e-commerce, loan balances, product register or headcount: an unavailable item, no crash, no "no drop-off" or "no channel" | Intended no |
| F5 | An empty interactions table: unavailable, not "0 interactions" or "0 complaints" | Intended no |

Proposed rule, as in 8a: behind a switch that is off by default, acceptance of section 2 plus identical output with all
sources present (T2 fingerprints), and F1 and F2 measured on development data because they change real verdicts.
With the switch off, **none of these reach the demo**, including F1. Not proposed here: the detector (4.3) and a
per-source coverage record, both separate decisions.
