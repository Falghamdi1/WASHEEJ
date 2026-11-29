# Live simulation: audit, fix and test results

29 Nov 2026, branch `live-simulation` (off `platform-evolution`). Local commits only; not pushed, not merged.
**All data are SYNTHETIC.** The lab replays files; it is not connected to any bank, and nothing it shows is banking accuracy.

## 1. How WASHEEJ read and processed data before this change

### A. What a row is
| Table | One row is | Kind |
|---|---|---|
| `public/monthly.parquet` | one customer's figures for one month (balances, money in/out, payroll, POS, logins, loans…) | customer-month summary |
| `public/events.parquet` | one dated interaction: a message, complaint, meeting note, in Arabic | event |
| `public/products.parquet` | one product holding with open and close dates | customer-level record |
| `public/data_coverage.parquet` | whether one customer-month feed arrived | customer-month status |
| `public/customers.parquet` | one customer (sector, size, manager) | customer snapshot |
| `events/transactions.parquet` (v3 generator only) | one day's flow to or from one counterparty, with its arrival time | transaction-level |
| `events/balances.parquet` (v3 only) | one end-of-day balance | daily event |
| `events/payroll_files.parquet`, `facility_events.parquet` (v3 only) | one payroll file / one facility event, with arrival time | event |
| `transactions_raw.parquet` (`dev`, `holdout` only) | one raw transaction | transaction-level (weekly pipeline) |

- **Before:** the live engine ([washeej/live/engine.py](../../washeej/live/engine.py)) loaded all public tables at start and stepped day by day. Each interaction was delivered on its own date, one by one. Monthly rows were delivered as one block per month, on day 1 of the next month.
- **At each month delivery** it rebuilt the analysis from the rows delivered so far and reran the full monthly detector.
- **Alerts were computed during the replay, not replayed from a file.** A test shows a full replay equals the batch detector.
- **Not done:**
  - no transaction, balance, payroll or facility rows were read;
  - no per-customer state was kept between steps;
  - existing cases were never updated;
  - no event said when a case's figures were back within range.

### B. Detection
- **What it is:** chronological replay plus a month-end run of the batch detector, on delivered data only. It is not intraday and not a bank feed.
- **What it is not:** it is not incremental in the sense of updating a model per event. The detector is monthly, and a message or transaction can only affect a risk assessment at the next month-end run.
- **Missing feeds** were reported and treated as unknown, not zero, but only where the dataset records feed coverage (`team_v1` does not).

### C. Datasets
- The selector was hard-coded to four names ([context.py:30](../../washeej/team/context.py:30)). Only `team_v1` exists in this folder.
- About 300 monthly-layout datasets exist in the demo folder (`WASHEEJ_HANDOVER`). None could be chosen.
- The engine never opened `hidden/`. Scenario labels were not used by detection.
- The transaction-level layout (`dev`, `holdout`) cannot be read by the live engine at all.

## 2. Why Live Monitoring did not work
1. **Controls were admin-only, and admin sees no customer data** (platform mode). Reproduced on the running server: the relationship manager, supervisor and analyst got 403 on every control; admin could step but saw only 30 events, none about a customer.
2. **The server starts 14 of 24 months in** (`WASHEEJ_PRERUN`), so most of the replay had already happened.
3. **Only one dataset could be chosen**, because of the hard-coded list.
4. **The page shared the product's own engine.** Changing dataset would have switched the whole application's case list and broken the manager workflow, which is seeded from `team_v1`.
5. **The page froze at every month-end run.** The state request waited on the engine lock while the month-end run held it: measured at up to 22.5 s per month on 1,000 customers (`team_v2x_dev1`).

## 3. What was built (decided with the user: a separate lab engine, for analysts and supervisors)
| Piece | Where | What it does |
|---|---|---|
| Dataset registry and check | `washeej/live/sources.py` | finds every dataset folder; checks required tables and columns, types, dates, duplicates, orphans, missing values; maps common column names; reports coverage; never fills with zero; never opens `hidden/` |
| Lab engine | `washeej/live/lab.py` | one arrival queue for every record (messages, product closures, transactions, balances, payroll files, facility events, monthly rows), sorted by arrival day, then kind, then customer, so file order does not matter; folds each record into the customer's state; runs the **existing** detector, investigation, gate and level assessment when a month is complete |
| Case updates | `washeej/live/lab.py` | a new alert for a customer who already has a case is reported as an update with the old and new level; a month with no detection after a case is "no current detection" (the case is unchanged; the manager decides) |
| Controls and API | `washeej/api/live_lab.py` | load, start, pause, resume, reset, one record / one day / to the next detection, run to the end, pace in records or days per second; event stream; customer evolution; CSV import (checked before writing, new folder only, 25 MB limit); evaluation |
| Evaluation | `eval/live_eval.py` | only after the replay has finished: joins `hidden/truth_hidden.parquet` and scores; saved to `data/processed/analysis_results/live_lab/` |
| Page | `web/src/v3/LiveLab.tsx` | dataset selector with the check result, controls, progress, counters, event stream with effects, detection activity, customer evolution (actual vs expected, assessment per month, evidence for and against), evaluation, import |
| Access | `washeej/ops/policy.py` | new `live_lab` capability: analyst and supervisor. Evaluation also needs `evaluation` (analyst). Other roles keep the product engine's feed, read only (no buttons that would be refused) |
| Lock fix | `washeej/live/engine.py` | the product engine's state read no longer waits for a month-end run |

Detection logic, thresholds, the gate and the agent are **unchanged**. The equivalence check below is the proof: the
lab's alerts equal the batch detector's on every dataset tested.

## 4. Test matrix
Filled from `docs/platform/live/matrix_results.json` (run by `python -m eval.live_matrix`); see section 5.

## 5. Results
(see below)

## 6. Known limits
- **Monthly detector.** A transaction, balance, payroll file or message updates the customer's state immediately but cannot change a risk level before the next month-end run. No intraday detection is claimed.
- **Raw feeds are shown, not detected on.** For v3-generated datasets the raw feeds are replayed for observation (money in this month, top payer's share, balance, payroll file). Detection still uses the dataset's own monthly summaries. The lab does not rebuild those summaries from the raw rows.
- **High alert rate on newer generators.** On v2/v3-generated populations the existing detector raises month-level alerts for most healthy customers. The level assessment then turns most into "no case". This is reported, not tuned away. See the results.
- **Large datasets are slow.** A month-end run on 1,000 to 1,500 customers takes about 20 to 60 s, so the matrix replays the last months of the largest ones. The page stays responsive during a run.
- **Memory.** At most three labs are kept in memory, one per person; the oldest idle one is dropped.
- **Not supported:** the transaction-level layout (`dev`, `holdout`); a monthly summary would have to be built first. Imported CSVs need at least customers and monthly figures with `customer_id`, `month` and the core money columns.
- **The lab's cases are not the product's cases.** They do not enter the manager workflow or the database, by design.
