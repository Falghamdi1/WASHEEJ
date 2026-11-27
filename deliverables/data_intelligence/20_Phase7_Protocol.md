# Program Phase 7: detection protocol (pre-registration, APPROVED)

**SYNTHETIC DATA ONLY.** This was written **before any detection score on v4 data**. **Approved by the user on 27 Nov 2026
("Approve protocol"), unchanged from the draft at commit `a2171fa`.** Branch `washeej-next-phases`, 27 Nov 2026. The inputs are `19_Phase7_Handover.md`, `18_P6_Signal_Report.md` and
`17_Generator_v4_Freeze.md`.

**Your decisions (27 Nov 2026):**
- HistGradientBoosting only (no CatBoost).
- The **central regime decides**; pessimistic and favourable are reported.
- A weekly 7-day track is **included** for banks A, C and D.

## 1. Questions (estimands), always reported apart

| ID | Question | Population at time t | Anchor |
|---|---|---|---|
| E1 | **Early warning:** will onset fall within h days of t? h = 7 (weekly track), 30, 60, 90 | Customers not yet at onset. Decliners are censored at onset | `onset_at` |
| E2 | **Detection after onset:** is a decliner warned within 60 days after onset? NOT early warning | Decliners and distress customers | `onset_at` |
| E3 | Strict 60-day early recall, kept for history (`early_eval`) | As in `03` §12 | `onset_at` |

Every horizon is shown with its chance level. E2 results are never called early warning.

## 2. Same data for everyone: first-release data

**Measured before writing this rule** (development, central, seed 1): the share of customer-months whose money in as known
at the month's end differs from the final figure:

| Bank | > 1% | > 5% | > 20% |
|---|---:|---:|---:|
| A | 2.6% | 2.0% | 0.8% |
| C | 8.3% | 6.7% | 2.9% |
| D | 2.7% | 2.1% | 0.9% |

**This is not negligible, so every system, today's engine included, reads first-release data.**
- For each month, only rows with `available_at` up to the assessment time are used.
- Today's engine reads the team monthly table. For each dataset, a copy of `public/` is built in which every
  transaction-, payroll-file- and balance-derived column of month m is recomputed from rows available at m's assessment
  time. A month with nothing available is marked missing.
- **Assessment time:**
  - Banks A, C and D: day 1 of the next month, as in `early_eval`.
  - **Bank B: day 6.** Its monthly batch is due on the 5th, so it loses 5 days by construction.
- **Approximation, stated:** an earlier month keeps its first-release value even after a later revision arrives. That is
  slightly pessimistic, and the same for every system.
- The event-based indicators already read rows available by month end (`eval/event_features.py`), the same rule.

## 3. Units, eligibility, labels

- **Monthly track:**
  - one assessment per customer and month;
  - eligible when the customer has at least 12 months of history and the month's data were received;
  - healthy, look-alike and recovery customers are assessed every eligible month.
- **Weekly track (E1, h = 7):**
  - assessed at each Sunday, banks A, C and D only;
  - bank B is marked "not supported" (`canon.catalogue.horizons_supported`);
  - today's engine's 7-day result is whatever its monthly warnings give by timing alone.
- **Labels** come from `hidden/v3_truth_hidden.parquet`, read only by `eval/` and only to build targets and scores.
  - E1 target at t: onset in (t, t + h].
  - `scenario_id`, `has_footprint`, `lead_days_planned` and `v4_observable_hidden` are **never** features.
- **Roles:**
  - A warning on a healthy, look-alike or recovery customer (R14, formerly "S14") is a **false positive**.
  - Distress (P13, formerly "S09") is reported two ways: counted as correct (headline, as decided on 24 Nov) and
    excluded.
  - Payroll-split customers ("apart") are reported only.

## 4. Systems compared (all fixed now)

| ID | System | Track | Inputs |
|---|---|---|---|
| S0 | Today's engine, "WASHEEJ warning" (reference) | Monthly | First-release team table |
| B1 | Lag-12 detector (monthly analogue of lag-52, `Detector only: lag12`) | Monthly | Same |
| B2 | Gregorian-only detector: per customer, log money in regressed on a trend plus 12 calendar-month effects (previous 24 months); warns when 2 consecutive months fall below the 10th percentile of the prediction | Monthly | Same |
| B3 | Level-6, level-6-sector, RM rules (as reported in `10` §10.4) | Monthly | Same |
| C1 | Logistic regression per horizon (30, 60, 90) | Monthly | Phase 4.2 indicators the bank delivers (`eval/p6_signals.COLS`) |
| C2 | Discrete-time hazard: logistic on person-month rows, event = onset in the next month. A horizon probability is 1-(1-p)^(h/30), **assuming covariates constant over the horizon** | Monthly | Same |
| C3 | HistGradientBoosting per horizon (settings of `eval/phase4_candidates.make("hgb")`) | Monthly | Same |
| C4 | After-onset add-on logistic (the Phase 5 form, `11_frozen_candidate.json`), refitted on v4 development data | Monthly | Same |
| W1 | Logistic regression for h = 7 on a weekly indicator set (§4.1) | Weekly | Banks A, C, D |

**Rules for every candidate:**
- Each candidate is evaluated **standalone** and **added to S0** (warn if S0 warns, or the candidate's score is at or
  above its threshold). **The added form is the one that decides**, because the product keeps the engine.
- Logistic settings follow `phase4_candidates.make("lr")`: C = 0.1, balanced classes. Missing values are set to neutral
  as in `phase4_candidates.matrix`.
- **Fixed ablations:**
  - without whole-payer indicators (`payer_lost_n`, `payer_lost_share`), because of the residual in `17` §4;
  - without facility renewals (`fac_renewal`).

### 4.1 Weekly indicators (W1), fixed now

All are computed from rows available by the Sunday. Each compares the last 28 days with the customer's median of the
previous 26 weeks:
- money in;
- the number of distinct paying counterparties;
- own-account transfers out;
- the average end-of-day balance;
- payroll beneficiaries (bank A and C only);
- the count of complaint, service-failure and price notes in the last 28 days (bank A and C only).

## 5. Thresholds: a matched false-positive budget

- Per bank (bank-specific calibration, `13` §2.2), on development data, each added system's threshold is the **lowest**
  at which its **stress-set healthy-warned rate** stays within **S0's rate + 0.5 points**.
  - The stress set is healthy, look-alike and recovery customers, warned at any time over the data window.
- Systems are then compared on detection at that budget. PR-AUC on pre-onset person-periods is reported beside it,
  threshold-free.
- The 2% target is shown as a separate objective. No customer is removed to meet it.

## 6. Splits and use of data

| Split | Use |
|---|---|
| Development (seeds 81001-81003) | Fit, threshold and select. Leave one seed out, **plus** a within-seed check (random customer halves), because a seed-to-seed shift is suspected (`18` §2, bank B) |
| Validation (82001-82003) | Frozen candidates only. **At most 3 scored versions**, each counted and recorded (as `10` §6) |
| Sealed test (83001-83004) | Generated only after one candidate per question is frozen. **Scored once** |

**Bank E (sealed test only), decided now:**
1. Its delivery files in an unseen schema test **mapping**: share auto-mapped correctly, sent to a person, silent wrong
   critical fields.
2. Detection is scored on its `public/` tables as a fifth population. **Detection on bank E does not depend on mapping
   succeeding.**

## 7. Metrics (Wilson 95% intervals; by bank, regime, pathway, sector, size)

- **E1, per horizon:**
  - recall of decliners warned at least h days before onset;
  - chance level;
  - stress-set false-positive rate, and false alerts per 100 customer-months;
  - precision;
  - PR-AUC;
  - Brier score and a reliability curve for C1 to C3 and W1 (**never shown on the RM screen**, D-2).
- **E2:**
  - decliners detected within 60 days of onset;
  - precision with and without distress;
  - recovery false positives;
  - look-alikes warned, by pattern.
- **Both:**
  - the lead-time distribution;
  - the share of business already lost at the first warning, from the generator's latent path (re-simulated, truth only);
  - results by data condition (bank) and by feed state (months late or missing at assessment).
- **Baselines** B1 to B3 are reported beside every figure, including where they win (CLAUDE.md non-negotiable 7).

## 8. Decision rules (central regime, banks A to D pooled; fixed now)

**E1 (early warning).** An added system is recommended **only if, on validation:**
1. recall at h = 30 **or** h = 60 rises by **at least 2 points** over S0, with the 95% interval of the paired difference
   excluding 0;
2. no bank's stress-set false-positive rate exceeds S0's by more than 0.5 points;
3. it keeps at least half of that gain without whole-payer indicators and without facility renewals.

**E2 (after onset).** The same three conditions, with recall within 60 days of onset rising by **at least 3 points**.

**Otherwise:** keep today's engine for that question, and say why. A pass recommends only an integration **proposal**:
- it needs your approval;
- it keeps the evidence gate and human review;
- it shows no probability on screen (D-2).

## 9. Acceptance tests for the harness (written before any v4 score)

1. Run on `team_v41_central_dev1-3`, the harness's engine path reproduces `early_eval`'s saved results exactly.
2. First-release builder:
   - no value of month m uses a row available after m's assessment time;
   - bank B is assessed on day 6;
   - a month with nothing available is missing, never zero.
3. Labels:
   - no E1 row after onset;
   - every target computed from `onset_at` only;
   - no hidden field among the features.
4. Hazard conversion: 1-(1-p)^(h/30) is checked on known values.
5. Thresholds: each added system's stress-set rate is at most S0 + 0.5 points on development.

## 10. Not done in Phase 7

- No change to the generator, `washeej/`, the demo or `main`.
- No probability on the RM screen.
- No repeated tuning on validation.
- No difficult case removed.
