# Protocol amendment: detection just after onset

**All data are SYNTHETIC.** Nothing here measures any bank.
**Date:** 27 Nov 2026. **Decision:** the user, "Study after onset". Written and committed **before** any score under it.
**Amends** `06_Phase4_Protocol.md` for this objective only. Early detection (60 days before onset) stays closed as found
in `09_Experiment_Register.md`. Everything not restated here carries over.

**Status:** the development study is approved. On 27 Nov 2026, after section 8, the user replied **"Approve and score"**:
sections 6 and 9 are approved as written, for one validation score. Recorded and committed before that score.

**This is not early warning.** A warning after onset means the bank's share of the customer's business has already fallen by
15% or more. Results are never presented as early detection or as prediction.

## 1. What motivated it, and why that is weak evidence

Step 4.2 found a customer-level AUC of 0.96 for the months after onset. It used a matched window of a few months, features
that include generator artifacts, and the same development data used here. A healthy customer has about 40 months in which
to be warned, so the real false-alarm cost is unknown until measured. **Development results here are exploratory.** Only a
validation score of a frozen candidate would confirm anything.

## 2. Metrics

| Metric | Definition |
|---|---|
| **Primary: detected within 60 days** | A decliner has a warning for a data month from onset-9 months on, available no later than `onset_at` + 60 calendar days. Cumulative: an earlier warning counts |
| Also | The same at 30 and 90 days; 60-day early recall; the protocol's "within about 90 days" |
| Chance level | Healthy customers at pseudo-onsets from their own dataset, same rules, at every horizon |
| False alarms | Healthy customers warned **at any time**; precision as in protocol 06 (with and without distress) |
| Value of the warning | Median share of business already lost at the first warning; share of first warnings given before the move was complete |

The original engine's figure and the chance level are shown beside every candidate figure.

## 3. Rules for features and training

- **Excluded from every candidate:** `fac_early_repay` (produced only for decliners, at outcome) and `fac_renewal`
  (produced only for healthy customers). **No renewal suppression.**
- `pay_late_excess` is allowed, but a candidate that uses it must also pass the gate without it.
- Indicators, splits by seed and public-tables-only rules are those of `09_Experiment_Register.md`. Central fit, applied to
  every regime (06, Q3).
- **Training positives:** decliner months whose data became available from onset to 90 days after. Other decliner months
  and distress customers are left out. Healthy and recovery months are negatives.
- **A limit on what a bank has:** these labels use the simulator's latent `onset_at`. A bank only has outcomes it recorded.
  One variant is therefore trained on **recorded outcomes** (decliner months in the 4 months up to the month the move was
  complete, `outcome_at`). Any product use of a trained signal needs this form, under amendment D1 in `CLAUDE.md`.
- Thresholds are chosen on out-of-fold scores of the fitting seeds, never on the held-out seed.

## 4. Regimes

After onset the four regimes are the same customers doing the same things. There are **3 independent seeds, not 12
datasets**. Central is the reported regime; the others are checked only for "not lower".

## 5. Candidates (development), simplest first

| Family | How it is used | Healthy budget |
|---|---|---|
| Add-on: rules, logistic, boosting | Added to the original warnings | At most about 5 more healthy customers on the fitting seeds |
| Replacement: rules, logistic, boosting | Used **instead of** the original warnings | No more healthy customers than the original warns on the fitting seeds |

Each on all indicators and on the **monthly table only**. A learned score counts as a warning only if at least one
indicator crosses its healthy 98th percentile (a citable fact, 06 A6). First, three controls: the after-onset AUC again,
(a) with matched windows, (b) without the two artifact indicators, (c) on the monthly table only; then the cost curve on
healthy customers warned at any time.

**Development gate** (central, held out by seed, pooled, against the original on the same customers):

| # | Requirement |
|---|---|
| H1 | At least **15** more decliners (of 240) detected within 60 days |
| H2 | At most **8** more healthy customers warned |
| H3 | Precision, with and without distress, not more than 3 points lower |
| H4 | 60-day early recall not lower; no regime with fewer detected within 60 days; no pathway of 20 or more customers losing more than 10 points of within-90-days recall |
| H5 | No healthy twin gaining more than 5 points **and** 5 customers |
| H6 | A candidate that uses `pay_late_excess` passes H1 to H5 without it too |

**Watch:** `T_churn`. The gain is likely to come from declines that show only in money in (P01, P02), which the engine
deliberately caps at "Monitor" because a lost contract looks the same.

## 6. Validation rules (approved 27 Nov 2026, before scoring)

- One frozen candidate, scored together with the original on `team_v41_*_val1-3`. This shares the **3 validation versions**
  of protocol 06 (none used so far).
- V1: central, at least **5 points** more detected within 60 days than the original, exact McNemar p < 0.05; no regime lower.
- A2 to A6 of protocol 06 unchanged (healthy false alarms at most 0.5 points above the original; precision; pathways and
  twins; older-data regression guard, skipped and stated if the candidate needs event data; tests and evidence).
- 60-day early recall not lower than the original.
- A6 (every warning has evidence the agent can cite) **cannot be met yet** (section 8.5). Proposed: validation decides the
  detection rules; A6 is decided at integration, and nothing is integrated until it is met.

## 7. What will not change here

Engine, `main`, the demo and the app are untouched. All work is in `eval/`. A warning's wording may cite facts such as
"regular payers stopped"; it never says a customer has moved to another bank. Lifting the engine's single-family "Monitor"
cap is a product decision for you, outside this study.

## 8. Results (27 Nov 2026, development data only, exploratory)

Reproduce: `python -m eval.phase4_after_onset controls | candidates | drivers | transfer`. Validation data were not read.

### 8.1 Controls

| Features (logistic; months 0-90 days after onset, matched windows) | Customer AUC |
|---|---:|
| All indicators | 0.951 |
| Without the two artifact indicators | 0.936 |
| Also without late payroll files | 0.933 |
| Monthly table only | 0.831 |

### 8.2 Registered candidates (central, held out by seed; original -> candidate)

The original engine detects 75 of 240 decliners within 60 days (chance 4.6%), warns 330 healthy customers, precision 20.9%.

| Candidate | Detected within 60 d | Healthy warned | Precision | Gate |
|---|---|---|---|---|
| Add-on rules, all | 75 -> 85 | 330 -> 330 | 23.0% | fails H1 |
| Add-on rules, monthly | 75 -> 75 | 330 -> 330 | 20.9% | fails H1 |
| **Add-on logistic, all** | 75 -> 110 | 330 -> 338 | 28.0% | **passes** (also without late payroll files: 108) |
| Add-on logistic, monthly | 75 -> 88 | 330 -> 336 | 23.0% | fails H1 |
| **Add-on logistic, all, recorded-outcome labels** | 75 -> 105 | 330 -> 336 | 27.4% | **passes** (also without late payroll files: 105) |
| Add-on logistic, monthly, recorded-outcome labels | 75 -> 89 | 330 -> 339 | 23.0% | fails H1, H2 |
| Add-on boosting, all | 75 -> 136 | 330 -> 352 | 31.2% | fails H2 (too many false alarms) |
| Add-on boosting, monthly | 75 -> 84 | 330 -> 342 | 23.9% | fails H1, H2 |
| Replace rules, all | 75 -> 123 | 330 -> 270 | 34.0% | fails H4, H5 |
| Replace logistic, all | 75 -> 141 | 330 -> 294 | 33.4% | fails H4 |
| Replace logistic, all, recorded-outcome labels | 75 -> 140 | 330 -> 270 | 34.4% | fails H4 |
| Replace boosting, all | 75 -> 159 | 330 -> 371 | 30.2% | fails H2, H4, H5 |
| Replace, monthly (rules, logistic, boosting, recorded) | 70 to 91 | 312 to 356 | 21.6% to 23.1% | fail |

- **Replacement finds far more but drops financing exits (P05):** within about 90 days, 11 of 23 for the original against 0 to
  2. The original reads the closed facility; candidates may not use early repayment (section 3). A mix that keeps the
  original's financing warnings was **not** tried.
- Boosting was not retuned after exceeding the false-alarm limit.

### 8.3 Recommended candidate for validation

Add-on logistic, **recorded-outcome labels, no notes, no late payroll files** (21 indicators). Its form was chosen **after**
seeing development results: notes were dropped because amendment D1 forbids text annotations in a trained signal, and
late payroll files because of their artifact.

| Central, original -> candidate | |
|---|---|
| Detected within 30 / 60 / 90 days (of 240) | 30 -> 49 / 75 -> 102 / 89 -> 134 |
| Healthy warned | 330 -> 337 |
| Precision, distress counted / without | 20.9% -> 27.1% / 18.5% -> 25.2% |
| Within about 90 days (protocol 06 reading) | 37.5% -> 56.3% |
| 60-day early warning | 3 -> 3 |
| Added by seed (within 60 days) | 9, 6, 12 |
| Other regimes, detected within 60 days | pessimistic 77 -> 101, optimistic 75 -> 103, favourable 70 -> 96 |

### 8.4 What limits the value of this

- **Mostly more declines caught, not the same ones sooner.** An add-on can only add warnings, so the two groups are
  reported apart (central, detected within about 90 days):

| Group | Customers | What changes |
|---|---:|---|
| Detected by both | 89 | 79 at the same time; 10 sooner, by a median of 30 days (share already lost 69% -> 56% for those 10) |
| Only the candidate | 45 | Caught when a median 56% of the business had already left |
| Lost by the candidate | 0 | |

- **About half the gain rests on a generator assumption.** A moving customer's business leaves as **whole payers** and
  **whole payroll branches**. The generator does let healthy customers lose whole payers (ordinary churn, and the `T_churn`
  twin loses its largest), but it never has a payer move **part** of its volume, and a payroll branch stops only in a
  decline or the payroll-split case. Real moves can be partial.

| Recorded-outcome add-on logistic, indicators removed | Detected within 60 d | Gate |
|---|---:|---|
| none (all clean) | 105 | passes |
| all payer indicators | 98 | fails |
| payer-stopping indicators | 98 | passes |
| payroll-file indicators | 100 | passes |
| **both** payer-stopping and payroll-file | 89 | fails |
| balances | 105 | passes |
| own-account | 103 | passes |
| card sales | 105 | passes |
| engagement | 105 | passes |
| notes | 103 | passes |

- Declines seen only in money in barely improve: P01 2 -> 5 of 42, P02 0 -> 1 of 11. Twins are essentially unchanged.
- **No cross-generator evidence.** The passing candidates need event data, which the older datasets do not have, so A5
  would be skipped. The monthly-only add-on, which fails the development gate, did hold up on the older seen holdout
  (within 90 days 59.7% -> 62.8%, no extra healthy customers).
- Development results are exploratory: several candidates were compared on the same data.

### 8.5 Needed before any product use (not part of this study)

1. A new investigation tool for payer, payroll-file and transaction facts: today's tools read monthly data only, so the
   agent cannot yet cite what triggered an added warning (06 A6).
2. Your amendment to D1 in `CLAUDE.md`: it allows a signal trained on `decline_next_90d`; this one is trained on recorded
   completion outcomes.
3. Event-level data from the bank. The team schema is monthly.

## 9. Frozen specification (approved 27 Nov 2026)

All numbers are in `11_frozen_candidate.json`, written by `python -m eval.phase4_after_onset freeze`.

| Item | Value |
|---|---|
| Columns | The 21 listed in the file (no notes, no late payroll files, no facility events) |
| Model | Standardised logistic regression (C = 0.1, balanced classes), fitted on **all 3** central development seeds |
| Labels | Recorded outcomes: decliner months in the 4 months up to the completed move |
| Threshold | The score above which **8** extra healthy customers would be warned, on the three seeds' out-of-fold scores |
| Citable fact | At least one of the columns beyond its healthy 98th percentile, computed over all 3 central development seeds |
| Use | Added to the original warnings; 3-month suppression; from month index 8 |

- The budget of 8 is new: the section 8 runs used 5 on **two** fitting seeds, and 8 scales that to three. Rule A2 allows
  about 13. (The older-data run in `transfer` used 5 on three seeds, so it was stricter than intended.)
- Expected from out-of-fold development scores: detected within 60 days 75 -> 104 of 240, healthy warned 330 -> 338.
- **Scoring:** `python -m eval.phase4_after_onset validate --approved-by-user`, once, on `team_v41_*_val1-3`. It refuses
  without the flag, and uses **1 of the 3** shared validation versions. No retuning afterwards.

