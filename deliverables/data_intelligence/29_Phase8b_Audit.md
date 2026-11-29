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
