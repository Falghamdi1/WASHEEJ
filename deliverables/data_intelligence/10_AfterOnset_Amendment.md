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


## 10. Validation result (27 Nov 2026, one score; version 1 of 3 used)

**The frozen candidate passes** V1, A2, A3, A4 and "60-day early recall not lower". A5 was skipped (the candidate needs event
data, which the older datasets lack). A6 is deferred to integration (section 6). Synthetic data; **not early warning**.
Data: `team_v41_{regime}_val1-3` (240 decliners and 2,610 healthy per regime), declines starting in a later period than
development. Reproduce the context table with `python -m eval.phase4_after_onset validation-report`; the score itself is
not rerun.

### 10.1 Original -> original plus candidate

| | pessimistic | **central** | optimistic | favourable |
|---|---|---|---|---|
| Detected within 30 days | 25 -> 41 | 28 -> 39 | 35 -> 47 | 31 -> 46 |
| **Detected within 60 days** (of 240) | 63 -> 90 | **59 -> 85** | 63 -> 89 | 59 -> 87 |
| Same by chance (candidate) | 3.5% | 3.5% | 3.5% | 3.5% |
| Detected within 90 days | 87 -> 132 | 84 -> 129 | 84 -> 129 | 86 -> 130 |
| Healthy warned (of 2,610) | 317 -> 327 | 317 -> 327 | 317 -> 327 | 318 -> 328 |
| Precision, distress counted | 20.8% -> 26.8% | 20.2% -> 26.4% | 20.1% -> 26.3% | 20.6% -> 26.8% |
| Precision, without distress | 19.0% -> 25.5% | 18.3% -> 25.1% | 18.3% -> 25.0% | 18.8% -> 25.5% |
| 60-day early warnings | 3 -> 3 | 3 -> 3 | 4 -> 4 | 7 -> 8 |
| Exact McNemar p (60 days) | 1.5e-8 | 3.0e-8 | 3.0e-8 | 7.5e-9 |

- Central gain: 26 decliners, 10.8 points (V1 needs 5). Healthy false alarms: +0.38 points (A2 allows 0.5, so 10 of at most
  13 extra customers).
- As stated in section 4, the four regimes are not independent replications.

### 10.2 The same customers, sooner or later? (central, detected within about 90 days)

| Group | Customers | What changes |
|---|---:|---|
| Detected by both | 84 | 11 sooner, by a median of 30 days; the rest at the same time |
| Only the candidate | 45 | Caught when a median 61% of the business had already left |

Median share lost at the first warning, all detected: 61.0% original, 60.4% with the candidate.

### 10.3 Pathways and benign patterns (central)

Within about 90 days, original -> candidate: P01 1 -> 16 of 42, P02 1 -> 3 of 10, P03 13 -> 18 of 26, P04 14 -> 19 of 36,
P07 13 -> 17 of 23, P08 2 -> 7 of 17, P09 4 -> 12 of 17, P12 4 -> 6 of 7; P05, P06, P10 and P11 unchanged. No pathway loses.
Largest benign increase: treasury policy 82 -> 88 of 265 (2.3 points; the limit is 5 points and 5 customers together).

### 10.4 Baselines on the same customers (central)

| System | Detected within 60 days (chance) | Healthy warned (of 2,610) | Precision |
|---|---|---|---|
| Original engine, warning | 59 (3.4%) | 317 | 20.2% |
| **Original plus candidate** | **85 (3.5%)** | **327** | **26.4%** |
| Original, any RM case | 108 (14.5%) | 1,164 | 12.2% |
| Original, high priority | 11 (0.2%) | 16 | 30.4% |
| RM rule: money in -20% | 166 (60.2%) | 2,328 | 9.0% |
| RM rule: balance -30% | 76 (27.9%) | 1,511 | 6.2% |
| RM rule: credit | 6 (0.0%) | 6 | 82.4% |
| RM rule: product closed | 5 (2.5%) | 185 | 7.9% |
| Detector only: lag12 | 148 (45.1%) | 2,198 | 8.8% |
| Detector only: level6 | 157 (46.6%) | 2,314 | 9.1% |
| Detector only: level6_sector | 156 (49.4%) | 2,367 | 9.1% |

Simple rules and detector-only baselines **detect more declines**, by warning most healthy customers, and much of what they
detect is what chance would give. The credit rule is far more precise and finds almost nothing.

### 10.5 Where this stands

- Accepted as a candidate on synthetic validation data. **Nothing is in the product.**
- Not done: step 4.4 (sealed test, seeds 73011-73014, with unseen variants). It needs your decision.
- The limits of section 8.4 stand: mostly extra catches after much of the business has left, and about half the development
  gain rested on how the generator moves payers and payroll branches. Validation uses the same generator and cannot test that.
- Before any integration: the sealed test, a tool that lets the agent cite event-level facts (A6), a change to D1 in
  `CLAUDE.md`, event-level data from the bank, and your approval.

## 11. Sealed test (approved 27 Nov 2026, before any test data existed)

Written after the validation result and before any test data were generated. The user replied **"Run sealed test"**;
recorded and committed, with the scoring entry point, before generation. Severity is not stored per customer, so the
report re-derives it from the generator's variant stream (evaluation only).

| Item | Rule |
|---|---|
| Data | `team_v41_{regime}_test1-4`, seeds 73011-73014, all four regimes (about 1 GB), from the unchanged frozen generator |
| Candidate | `11_frozen_candidate.json`, unchanged |
| Pass | The same rules as section 6: V1, A2 to A4 and 60-day early recall not lower. A5 skipped and A6 deferred, as before |
| Runs | Scored **once**. No retuning, whatever the result |
| Reported apart | Standard decliners and each unseen variant (`two_phase`, `logistic_late`, `P01+P07`, severity), as protocol 06 section 3 requires. Variants do not change the pass rules |
| Before generating data | The scoring entry point with the variant breakdown is added and committed (today's has none) |

**What it can show:** whether the result holds in a later period and on loss shapes not seen before.
**What it cannot show:** anything about the generator assumption of section 8.4 (whole payers and whole payroll branches
move). It uses the same generator. A pass would not answer that.

### 11.1 Test data as generated (pinned before scoring)

16 datasets, 1,000 customers and 48 months each, 80 decliners and 870 healthy; `split = test`, `cash_model = v31`.
Loader status `warn` on all 16, with the same two warnings as every development and validation set
(`payroll_employees <= employees_count`, `workbook sentiment varies with context`) and no failures. The data are
git-ignored, so the SHA-256 of each `meta/source_manifest.json` is recorded here. Nothing had been scored on them.

| Dataset | SHA-256 |
|---|---|
| `team_v41_pessimistic_test1` | `de190d2c42da90959abe7b6548df1b1afff1623e22cea8852b455af873cf9ce8` |
| `team_v41_pessimistic_test2` | `d92d8a82e1c34cc5d307cbe64ab760593a5abfa3ec0642346e6ca6a7e58f4ec8` |
| `team_v41_pessimistic_test3` | `f287550eb6239bac6682fc2f7a8514a1e4f1a0fc40235b687971ccc600ee67f0` |
| `team_v41_pessimistic_test4` | `79eaa818d3ca7ab6da67660d9dacc96b9fe17bab1cce511f0b04ba9f596f45fb` |
| `team_v41_central_test1` | `ce662facc28da1caca4eb42c072207992fe9a36e0fed3d3e65da6362e0e188af` |
| `team_v41_central_test2` | `0a45a004cf9ca7b0fa3c154b7d8609cad125c4248157d5cce5022a755da22f49` |
| `team_v41_central_test3` | `ab8cf20d2370bb8cff7ea1ed11c2e4b03089a6f87cdcd80c8ca9dde99d0575e4` |
| `team_v41_central_test4` | `a2b9d139de8ffbfe04d2982654fe187425ef543d34c2cb8087ec7e7a29e3d72e` |
| `team_v41_optimistic_test1` | `daa6a2d810abdbbe610fcbe22798fd55a3b96f79afb7d56c137a08d24b915ab0` |
| `team_v41_optimistic_test2` | `b034f777ba13cfa01fb10336ae59419ac4c4312cc9a4c269e79d7bcee605aaab` |
| `team_v41_optimistic_test3` | `8e3bf19d4263f746c42befc24ce82d0e72d80449a24ec8550072ea994bfda0f6` |
| `team_v41_optimistic_test4` | `bfe24ebfe5322e20be25699afdb57e76321bf412507184acf3666db0904a6df9` |
| `team_v41_favourable_test1` | `36f7bb2279ec9f956f568f9ffaaeeb0eee95ccd3ea2f3b16f9df46533353cee1` |
| `team_v41_favourable_test2` | `852d6a24c0efd8cc3c1817c3a821757d63021a2b1ef7ab8cabb6f1c0710faac3` |
| `team_v41_favourable_test3` | `562eb3ec28e461c8f561119c9adc5af751c56fa918567f61cf0d7d8087b58639` |
| `team_v41_favourable_test4` | `0844fb0ac4b37b875c9ec93a741fbe6949772197a05d02f90e17894f29c94e0d` |

## 12. Sealed-test result (27 Nov 2026, scored once)

**The frozen candidate passes** the section 6 rules: V1 met, A2 met, A3 met, A4 met, early60_not_lower met. A5 skipped, A6 deferred. Synthetic data; **not early warning**.
`team_v41_{regime}_test1-4`: 320 decliners and 3,480 healthy per regime.

### 12.1 Original -> original plus candidate

| | pessimistic | **central** | optimistic | favourable |
|---|---|---|---|---|
| Detected within 30 days | 20 -> 45 | 25 -> 52 | 30 -> 57 | 30 -> 52 |
| **Detected within 60 days** | 79 -> 116 | 85 -> 121 | 84 -> 121 | 77 -> 114 |
| Same by chance (candidate) | 4.2% | 4.2% | 4.2% | 4.2% |
| Detected within 90 days | 120 -> 176 | 122 -> 175 | 114 -> 171 | 108 -> 164 |
| Healthy warned | 395 -> 405 | 395 -> 405 | 394 -> 404 | 394 -> 404 |
| Healthy warned, share | 11.4% -> 11.6% | 11.4% -> 11.6% | 11.3% -> 11.6% | 11.3% -> 11.6% |
| Precision, distress counted | 22.8% -> 28.8% | 23.2% -> 28.7% | 22.1% -> 28.3% | 21.3% -> 27.6% |
| Precision, without distress | 19.4% -> 26.1% | 19.8% -> 26.0% | 18.7% -> 25.6% | 17.8% -> 24.8% |
| 60-day early warnings | 2 -> 2 | 2 -> 2 | 2 -> 2 | 5 -> 7 |
| Exact McNemar p (60 days) | 1.5e-11 | 2.9e-11 | 1.5e-11 | 1.5e-11 |

Central gain: 36 decliners, 11.2 points (V1 needs 5). Healthy false alarms: +0.29 points (A2 allows 0.5).

### 12.2 The same customers, sooner or later? (central, detected within about 90 days)

| Group | Customers | What changes |
|---|---:|---|
| Detected by both | 122 | 21 sooner, by a median of 30 days |
| Only the candidate | 53 | Caught when a median 56% of the business had already left |

Median share lost at the first warning, all detected: 50.8% original, 52.0% with the candidate.

### 12.3 Unseen variants (detected within 60 days, original -> candidate)

Every test decliner's severity is multiplied by 0.9 or 1.1, so there are **no unmodified decliners**. The groups are small
and overlap (`P01+P07` can also have a new shape): they support no conclusion on their own. They change no pass rule.

| Group | pessimistic | central | optimistic | favourable |
|---|---|---|---|---|
| Standard shape (severity still x0.9 or x1.1) | 57 -> 83 (of 208) | 63 -> 88 (of 208) | 63 -> 88 (of 208) | 59 -> 84 (of 208) |
| two_phase | 9 -> 12 (of 40) | 8 -> 10 (of 40) | 9 -> 10 (of 40) | 4 -> 6 (of 40) |
| logistic_late | 3 -> 11 (of 48) | 3 -> 11 (of 48) | 3 -> 11 (of 48) | 5 -> 12 (of 48) |
| P01+P07 | 14 -> 16 (of 37) | 15 -> 17 (of 37) | 12 -> 17 (of 37) | 11 -> 16 (of 37) |
| severity x0.9 | 39 -> 60 (of 161) | 44 -> 63 (of 161) | 45 -> 62 (of 161) | 42 -> 58 (of 161) |
| severity x1.1 | 40 -> 56 (of 159) | 41 -> 58 (of 159) | 39 -> 59 (of 159) | 35 -> 56 (of 159) |

Groups by unseen shape: 208 with no variant label, 40 `two_phase`, 48 `logistic_late` and 24 who are `P01+P07` only.

### 12.4 Pathways and benign patterns (central, within about 90 days)

Pathways: P01 19 -> 33 of 56, P02 1 -> 3 of 14, P03 10 -> 20 of 36, P04 15 -> 20 of 48, P05 13 -> 13 of 30, P06 5 -> 5 of 26, P07 14 -> 19 of 29, P08 8 -> 12 of 22, P09 8 -> 17 of 23, P10 11 -> 13 of 14, P11 12 -> 12 of 12, P12 6 -> 9 of 10.
Benign patterns warned: H00 76 -> 77 of 1609, T_channel 19 -> 19 of 109, T_churn 37 -> 39 of 235, T_contraction 20 -> 20 of 162, T_mgmt 15 -> 15 of 130, T_price 32 -> 32 of 182, T_renewal 65 -> 65 of 153, T_restructure 86 -> 86 of 349, T_season 29 -> 30 of 386, T_service 51 -> 51 of 336, T_shock 17 -> 17 of 152, T_treasury 98 -> 106 of 336.

### 12.5 Baselines on the same customers (central)

| System | Detected within 60 days (chance) | Healthy warned | Precision |
|---|---|---|---|
| WASHEEJ warning | 85 (4.2%) | 395 | 23.2% |
| WASHEEJ any RM case | 166 (15.6%) | 1,548 | 12.7% |
| RM rule: money in -20% | 207 (61.7%) | 3,128 | 8.2% |
| RM rule: balance -30% | 93 (29.8%) | 1,999 | 6.3% |
| RM rule: credit (DPD>=30 or limit>=95%) | 5 (0.1%) | 11 | 77.4% |
| RM rule: product closed | 14 (2.4%) | 219 | 8.2% |
| RM rules combined (any of the four) | 242 (71.1%) | 3,306 | 8.9% |
| RM rule: money in -10% (sensitivity) | 291 (89.3%) | 3,469 | 9.7% |
| RM rule: money in -30% (sensitivity) | 128 (32.5%) | 2,163 | 7.6% |
| Detector only: lag12 | 191 (45.6%) | 2,925 | 8.7% |
| Detector only: level6 | 203 (47.9%) | 3,140 | 8.7% |
| Detector only: level6_sector | 209 (46.9%) | 3,128 | 8.8% |
| WASHEEJ high priority | 14 (0.3%) | 25 | 30.7% |
| WASHEEJ warning + candidate | 121 (4.2%) | 405 | 28.7% |

Simple rules and detector-only baselines detect more declines by warning most healthy customers.

### 12.6 What this does and does not establish

- The result holds on a later period and on loss shapes not used in development, **within this one generator**.
- It does **not** test the generator assumption of section 8.4 (whole payers and whole payroll branches move), on which
  about half the development gain rested. Only real data can.
- Four seeds; the four regimes are the same customers after onset and are not four replications.
- These seeds are now used. A different candidate would need new test seeds and a new decision. The score is not rerun.
- **Nothing is in the product.** Before that: a tool that lets the agent cite event-level facts (A6), a change to D1 in
  `CLAUDE.md`, event-level data from the bank, and your approval.
