# Protocol amendment: detection just after onset

**All data are SYNTHETIC.** Nothing here measures any bank.
**Date:** 27 Nov 2026. **Decision:** the user, "Study after onset". Written and committed **before** any score under it.
**Amends** `06_Phase4_Protocol.md` for this objective only. Early detection (60 days before onset) stays closed as found
in `09_Experiment_Register.md`. Everything not restated here carries over.

**Status:** the development study is approved. The validation rules in section 6 are **proposed** and need your approval
before any validation set is read.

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

## 6. Validation rules (PROPOSED, need your approval)

- One frozen candidate, scored together with the original on `team_v41_*_val1-3`. This shares the **3 validation versions**
  of protocol 06 (none used so far).
- V1: central, at least **5 points** more detected within 60 days than the original, exact McNemar p < 0.05; no regime lower.
- A2 to A6 of protocol 06 unchanged (healthy false alarms at most 0.5 points above the original; precision; pathways and
  twins; older-data regression guard, skipped and stated if the candidate needs event data; tests and evidence).
- 60-day early recall not lower than the original.

## 7. What will not change here

Engine, `main`, the demo and the app are untouched. All work is in `eval/`. A warning's wording may cite facts such as
"regular payers stopped"; it never says a customer has moved to another bank. Lifting the engine's single-family "Monitor"
cap is a product decision for you, outside this study.
