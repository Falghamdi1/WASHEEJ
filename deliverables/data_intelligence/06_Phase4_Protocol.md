# Phase 4 protocol: detection on generator-v3 data

**Date:** 26 Nov 2026. **Status:** APPROVED and binding (section 10).
**All data are SYNTHETIC.** Nothing here measures any bank.
**State at writing:** no detection engine has been scored on any v3 data. The generator is frozen (`05_Generator_Freeze.md`).
**Base:** `deliverables/early_detection_v3/00_Protocol.md`. What is not restated here carries over from it.

---

## 1. Questions Phase 4 answers

1. How does the **original engine** do on richer, harder data?
2. Which **data category** adds early information (payers, balances, payroll files, facility events, notes)?
3. Can a candidate raise early recall without raising false alarms?
4. Under which **lead-time regime**, if any, is 75% early recall approached? When it is not, what limits it?

## 2. Definitions

| Term | Definition |
|---|---|
| **Primary metric** | Early recall at **60 calendar days** before `onset_at` (the day the share has fallen 15%). A warning for data month *m* is available on the 1st of month *m+1* |
| Reported with it | 30 and 90 days; the same under the **legacy onset**, in separate columns; recall within about 90 days after onset (never presented as early) |
| **Valid window** | A warning counts for a decliner from data month onset−**9** to onset+2. Wider than the old 6 months, because favourable leads reach 8 months. The 6-month reading is also reported |
| **Chance level** | The same early60 (and 30, 90) computed on healthy customers: each gets one pseudo-onset day drawn, with a fixed seed, from the decliner onsets of its **own dataset** (calendars differ by seed), with the same window and lead rules, for each system and separately for the primary and the legacy onset. **Every early60 figure is shown next to it** |
| **Twin membership** | A healthy customer counts under a benign pattern if it is either its primary or its second pattern (A4) |
| Precision (headline) | Distress (P13) warnings count as correct; also reported without distress and with distress counted false. Recovery (R14) warnings are false positives. Payroll split ("apart") is reported apart |
| False alarms | Healthy customers warned at any time; and false alerts per 100 customer-months |
| Also reported | F1 (same window as precision), median and mean lead, PR points, results by pathway, healthy twin, sector, size and dataset, Wilson 95% intervals |

## 3. Data and splits

| Use | Datasets | Rule |
|---|---|---|
| Development | `team_v4_{regime}_dev1-3` (12) | Tuning, feature work, model fitting, error analysis |
| Validation | `team_v4_{regime}_val1-3` (12) | Each candidate version scored **once**. Nobody looks at validation results of any system before the first candidate is frozen |
| Sealed test | `team_v4_{regime}_test1-4` (16), seeds 73001-73004 | Generated only after the final candidate is committed; scored **once**; includes the unseen variants, reported apart |
| Old data | G2 development and seen holdout, `team_bench_*` | Regression guard only (A5). v3 numbers are never compared with G2 numbers |

Each regime has 240 decliners and about 2,600 healthy customers in development, and the same in validation.

### Leakage rules
- For one seed, the four regime datasets share customers. **Never** use two regimes of the same seed on opposite sides of a train/evaluate split, and never pool regimes as extra training data.
- **One candidate, one set of parameters.** It is fitted on the **central** development data and applied unchanged to all four regimes, because a bank would not know which regime it is in. (This narrows the rule in `04` §5: development and validation use different seeds, so no customer is shared.)
- Features may use only rows with `available_at` before the warning date. A replay test is required for every candidate: deleting later rows must not change earlier outputs.
- Product code never reads `hidden/`. Truth is joined only in `eval/`.

## 4. Systems compared

- **Original engine** (unchanged): warning tier, any RM case, high priority. It reads only the monthly team schema.
- **Simple RM rules** and detector-only baselines (`eval/benchmark.py`), including where they win.
- **Candidates**, in this order of preference (simplest first):
  1. rules on event-level indicators (regular payer stopped, payroll file split or late, own-account sweeps rising, balance buffer falling, facility repaid);
  2. logistic regression or a discrete-time hazard score on those features;
  3. gradient boosting (`HistGradientBoosting`; no new libraries);
  4. a hybrid: the score raises review priority, and the evidence checks still decide.

Learned models follow amendment D1: flag-gated, off by default, label-free path byte-identical.

**Ablation:** each data category is added to and removed from the best candidate on development: monthly only, payers, daily balances, payroll files, facility events, notes, and notes without other-lender inquiries (D4).

## 5. Steps

| Step | Work | Output |
|---|---|---|
| 4.0 | Harness: 9-month window, chance level, per-regime report, tests. **Before any score** | `eval/early_eval.py` |
| 4.1 | Original engine and baselines on v3 **development** only; both onsets | Baseline tables |
| 4.2 | Error analysis, candidates and ablation on development | Experiment register |
| 4.3 | Freeze a candidate (commit), then score original and candidate on validation together | Accept or reject |
| 4.4 | Accepted candidate: freeze, generate the sealed test, score once | Test results |
| 4.5 | Investigation agent, evaluated separately (section 7) | Agent table |
| 5 | `03_Improvement_Results.md` | Final report |

## 6. Acceptance rules (validation)

The **headline regime is central**, declared now. All rules must hold.

| # | Rule |
|---|---|
| A1 | Central: early60 at least **5 points** above the original on the same customers, exact McNemar p < 0.05. No regime has lower early60 than the original |
| A2 | Healthy false-alarm rate at most **0.5 points** above the original on the same datasets, in every regime. 2% stays a separate objective, not a gate |
| A3 | Headline precision, and precision without distress, at most **3 points** below the original, in every regime |
| A4 | Central: no pathway with at least 20 customers loses more than 10 points of within-90-days recall. No healthy twin gains more than 5 points of false-alarm rate **and** at least 5 customers |
| A5 | On the G2 seen holdout and `team_bench_*`: healthy false alarms at most 0.5 points and within-90-days recall at most 2 points worse than the original. A candidate that needs event-level data is skipped here and this is stated |
| A6 | All tests pass; evidence gate, INCONCLUSIVE path and playbook unchanged; every warning has evidence the agent can cite |

- A4 now has a minimum count, set before any result, because the earlier rule rejected a candidate on 3 customers.
- No retuning after a validation score. At most **three** candidate versions are scored on validation.
- Integration into `main` or the demo needs a pass on the sealed test and your approval.

## 7. Investigation agent (separate from detection)

On a fixed sample of validation cases, template mode, stratified by pathway and twin:
- relevant tools selected;
- competing explanations weighed;
- missing evidence named;
- product-level decline separated from relationship decline;
- supporting and contradicting evidence shown;
- abstention when evidence is weak;
- evidence gate pass rate, and action from the playbook.

Scored against hidden truth by script where possible. No claim of agent improvement follows from a detection gain.

## 8. What will and will not be claimed

- Results are per regime. The favourable regime is never quoted without the other three.
- A pessimistic-regime early60 near chance is the expected result, not a failure of a candidate.
- 75% is an aspiration, never a reason to change a rule. If it is missed, the report separates three causes using the hidden truth: no precursor, a precursor too short, or a precursor present but not visible or not detected.
- No prediction-of-attrition claim, no STC figure, no causal claim about interventions or recovery.

## 9. Limits stated in advance

- The regimes are assumptions. Only a pilot can say which resembles real customers.
- Generator, look-alikes, notes and Arabic reader are by one team; specificity is optimistic.
- Not in the generator: late feeds, masking confounders, calibration to public panels (`05`).
- About 240 decliners per regime gives early60 roughly ±5 points; per-pathway figures are much wider.

## 10. Decisions needed from you

| # | Decision | Recommendation |
|---|---|---|
| Q1 | Valid window of 9 months before onset (6-month reading also shown) | Approve |
| Q2 | Central as the headline regime | Approve |
| Q3 | One candidate fitted on central development, scored on all regimes | Approve |
| Q4 | A4 with minimum counts | Approve |
| Q5 | Timing: start step 4.0 now, or after the 28-30 Nov onsite | After the onsite |

**Decided by the user, 26 Nov 2026:** the user first chose "Change first", then "q5 start now not after". Q5 is therefore changed to **start now**; Q1 to Q4 stand as drafted. `main` and the demo stay untouched. The chance-level and twin-membership wording in section 2 was made precise at the same time, before any detector had been scored on v3 data.
