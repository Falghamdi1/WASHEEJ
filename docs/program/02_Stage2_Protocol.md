# Program Stage 2: predictive engine protocol (pre-registration, APPROVED)

**SYNTHETIC DATA ONLY.** Written 6 Dec 2026 on branch `post-hackathon`, **before any Stage 2 score**. Nothing has been
generated, fitted or scored for Stage 2. Status: **APPROVED by the user on 6 Dec 2026 ("Approve as recommended"),
unchanged from the draft at commit `cfab100`, with decisions S2-0 to S2-4 as recommended (§12).** It is not changed to
improve a result. A change after approval is recorded as an amendment, with its date and reason, before the affected
split is scored.

Inputs:
- the program roadmap `01_Roadmap.md` §2 (Stage 2) and decisions P2 and P4 (approved 5 Dec 2026);
- the baseline audit `00_Baseline_Audit.md` §3-4;
- the Phase 7 protocol and results (`deliverables/data_intelligence/20`, `21`, `23`, `24`);
- the generator v4 freeze (`17`).

Section order follows the Phase 7 protocol so the two can be compared line by line.

## 0. What we already know, and what this stage can and cannot show

- **Early warning (onset still ahead) carries almost no signal in the synthetic data.** Customer AUC before onset is
  about 0.45-0.53 (`18`).
- In Phase 7:
  - logistic regression (C1) and scikit-learn gradient boosting (C3) gained 0.0-0.3 points of early recall on
    development (`21` §2);
  - the after-onset add-on (C4) gained 3.7 points on the sealed test but **failed** the false-positive rule (`24` §1).
- **A null result on early warning is the expected outcome here, and it will be reported as such.**
- LightGBM is close to C3. It is included because the brief and the presentation name it, not because it is expected to
  do better.
- **What a pass can support:** an integration proposal for you to approve (§8). It does not support a claim about real
  banking performance.

## 1. Questions (estimands), always reported apart

| ID | Question | Population at assessment time t | Role |
|---|---|---|---|
| **E2** | **Current deterioration:** is a decliner warned within 60 days after onset? NOT early warning | Decliners and distress customers; every stress-set customer (§3) for false positives | **Primary** |
| **R** | **Ranking of open cases:** among the customers S0 has an open warning on at t, are the deteriorating ones near the top? | Customers with an S0 warning at t, per RM portfolio (`rm_id`) and per bank | **Primary** |
| **E1** | **Early warning:** will onset fall within h days of t? h = 30, 60, 90 | Customers not yet at onset; decliners censored at onset | Secondary, reported with its chance level |

- **Current deterioration is never mixed with future deterioration** (brief §3.3):
  - E2 and E1 have separate targets, models and tables;
  - an E2 result is never called early warning.
- **Time to deterioration (brief §3.3).** Phase 7 already fitted a discrete-time hazard model (C2) on the same generator.
  That result answers the question for this data, so it is cited, not re-run. Separate horizon models are used here.
  The hazard form returns in Stage 6 only if E1 shows any signal.
- The 7-day weekly track from Phase 7 is not repeated. Its Phase 7 result stands.

### 1.1 R in detail (new in Stage 2)

- **Population:**
  - Each assessment month t, the customers on whom S0 has a warning at t (the product's open cases).
  - Evaluated per RM portfolio (`rm_id`, 8 per bank dataset) and pooled per bank.
- **Today's order (the baseline):** as the product sorts the case list (`washeej/api/server.py:352`): concern level
  (`LEVEL_RANK`), then `priority_sar`, then `case_id`.
  - The harness computes concern and `priority_sar` with the product's own code (diagnosis, concern layer) on the
    first-release tables.
- **Positive:** a decliner whose onset is on or before t + 60 days.
  - Distress is handled as in §3.
  - Healthy, look-alike and recovery customers are negatives.
  - A variant with "onset on or before t" is reported beside it.
- **The model only reorders.** It never adds or removes an open case. So the false-positive count is S0's by
  construction, and the false-positive rule is checked as "unchanged" (§9 test 6).
- **Eligible units:** only portfolio-months with **more than k** open cases count for a top-k metric. Reordering cannot
  change precision at k where there are k cases or fewer. The number of eligible units is reported, per bank and
  pooled.
- **Metrics:**
  - precision at k and decliners in the top k, for k = 5 (the Overview's "Top 5") and k = 10, per RM portfolio and month;
  - average precision over each bank-month's open cases;
  - all paired against today's order, with a bootstrap over customers.

## 2. Same data for everyone: first-release data

Unchanged from Phase 7 §2, and built with the same code (`eval.p7_harness.first_release`):
- month m is assessed on day 1 of the next month, or day 6 for bank B;
- only rows available by then are used;
- a month with nothing available is **missing, never zero**;
- an earlier month keeps its first-release value.

Every system, S0 included, reads these copies.

## 3. Units, eligibility, labels

- **Unit:** one row per customer and assessment month, monthly track only.
- **Eligible:** at least 12 months of history, and the month's data received.
  - A month not received is not a row. Its absence is a coverage feature of later rows (§4.1).
- **Labels (Amendment D1 mechanics):**
  - Labels come from the hidden truth table. Only Stage 2 code under `eval/` reads it, and only to build targets and
    scores.
  - Targets are written to a **training-only table**, separate from the feature table. Each row carries the date its
    label became known, and each split has an as-of cutoff. A manifest records the source datasets, cutoffs and the
    code commit.
  - This extends D1/D-3 beyond Phase 7, so it needs your approval first (**decision S2-0**).
  - E2 and E1 targets use `onset_at` only.
  - No E1 row is at or after onset.
- **Never a feature:**
  - every field in `eval.p7_harness.HIDDEN_FIELDS`;
  - `scenario_id`, `variant`, `role`;
  - product close reasons;
  - any date after t.
  - Amendment D1 terms apply in full.
- **Roles:**
  - A warning on a healthy, look-alike or recovery customer is a **false positive**. Together these customers are the
    "stress set".
  - **Distress** is reported two ways: counted as correct (headline, as decided on 24 Nov) and excluded.
  - Payroll-split customers are reported only.

## 4. Systems compared (all fixed now)

| ID | System | Notes |
|---|---|---|
| S0 | Today's engine ("WASHEEJ warning"), reference, at the code on `post-hackathon` when Stage 2 starts (draft written at `35188ef`, engine code hash `c16d776a4916d3e2`; this differs from `demo-ui` by the P5 merges: R1 scope, gate rule 8, merged repeated statements). The commit and hash used are recorded in every result file | Must reproduce `early_eval`'s saved Phase 7 results (§9 test 1) |
| B1 | Lag-12 detector | As Phase 7 B1 |
| B2 | Gregorian-only detector | As Phase 7 B2 |
| B3 | Level-6, level-6-sector, RM rules | As Phase 7 B3 |
| L-E2, L-h | Logistic regression for E2, and per horizon h for E1 | §4.2 |
| G-E2, G-h | LightGBM for E2, and per horizon h for E1 | §4.3 |
| L-R, G-R | Logistic regression and LightGBM fitted on S0-open customer-months, for R | Same settings |
| K1-K5 | Combinations | §4.4 |

The "Hijri-aware" weekly baselines (`washeej/baselines.py`) are on the weekly ledger path, not the monthly path these
data use. Calendar position enters here as features (§4.1). The B2 Gregorian-only detector is the calendar baseline.

### 4.1 Feature table (one, shared by every model)

- **One table:** customer × assessment month.
- **Built only from the first-release copies**, from rows available at the assessment date. Code under `eval/`; the
  table is never written to `washeej/`.
- **Limit: about 30 columns.** Every column has a banking meaning written next to it in the code.
- Most columns are existing Phase 7 indicators (`eval/event_features.py`); new ones are marked **new**.

| Brief item | Columns |
|---|---|
| Transaction activity, money in and out | `inflow_ratio`, `outflow_ratio` (month against own 12-month median) |
| Multiple windows, trend | **new** `inflow_ratio_3m` (last 3 months against the previous 12); **new** `inflow_slope_6m` (slope of log money in over 6 months) |
| Persistence | **new** `months_below_expected` (consecutive months below the customer's own expected range, S0's expectation) |
| Volatility | **new** `inflow_vol_12m` (sd of the monthly log change over 12 months) |
| Sector-relative | **new** `inflow_ratio_vs_sector` (customer ratio minus its sector's median ratio that month, from first-release data of other customers) |
| Payer concentration, counterparties | `payer_count_ratio`, `collections_ratio`, `payer_lost_n`, `payer_lost_share` |
| Local transfers, own accounts elsewhere | `own_out_ratio`, `own_out_excess_share`, `m_own_ratio` |
| Payroll | `pay_benef_ratio`, `pay_files_ratio`, `pay_late_excess`, `headcount_ratio`, `payroll_amt_ratio` |
| POS / card sales | `card_ratio` |
| Balances | `bal_mean_ratio`, `bal_min_ratio`, `buffer_ratio`, `m_balance_ratio` |
| Product use | `fac_early_repay`, `fac_renewal`; **new** `products_held_change_12m` |
| Seasonal and Hijri | **new** `ramadan_share_m`, `ramadan_share_next` (share of the month and of the next month in Ramadan, Umm al-Qura definitions from `code/analysis/hijri_test.py`; the calendar is known in advance, so this is not leakage) |
| Engagement | `logins_ratio`, `users_ratio`, `failed_ratio` **only if the bank delivers them**; the harness reports availability per bank first (as `p6_signals.availability`). No engagement data are invented |
| Data coverage | **new** `months_received_12m`, `last_month_late`, `last_month_missing` |
| Notes (banks A and C only) | the bank-delivered note kinds in `event_features.CATEGORIES["notes"]`, as of t. **Decision S2-2** |

- **Missing values:**
  - Logistic regression: neutral value plus one missing flag per group.
  - LightGBM: native missing handling.
  - A missing month is never read as zero activity.
- **Per bank, only delivered columns** (as Phase 7 `p6_signals.COLS`). Bank B is monthly only.
- **Salary-day position** (27th) is not used. At monthly granularity every month contains it.
- **Fixed ablations, reported for every model:**
  - without whole-payer indicators (`payer_lost_n`, `payer_lost_share`), because of the residual in `17` §4;
  - without `fac_renewal`;
  - without note features.

### 4.2 Logistic regression

- **Settings:**
  - standardised on training rows only;
  - L2 penalty;
  - `class_weight="balanced"`;
  - C chosen from {0.01, 0.1, 1} by leave-one-seed-out on development, on PR-AUC.
- **Reported:**
  - pairs with |r| > 0.8 and features with a VIF above 10. They are reported, not dropped automatically;
  - coefficients, with the label "association in synthetic data, not a cause".

### 4.3 LightGBM (4.7.0, already installed)

- **Settings (fixed now):**
  - binary objective;
  - `learning_rate` 0.05;
  - `num_leaves` from {7, 15}, chosen on development;
  - `min_data_in_leaf` 200;
  - `feature_fraction` 0.8;
  - `lambda_l2` 1.0;
  - up to 1,000 rounds, with early stopping after 50 rounds on the **last 6 months of development time** (a time split,
    never a random one);
  - `deterministic=True`, `num_threads=1`, `seed=20261206`.
- **Monotone constraints, declared now** (risk rises as the value falls):
  - `inflow_ratio`, `inflow_ratio_3m`, `payer_count_ratio`, `bal_mean_ratio`;
  - and rises as the value rises: `months_below_expected`, `own_out_ratio`.
  - Every other column is unconstrained.
- **Reported:** feature importance (gain), with the same "not a cause" label. No SHAP package is installed, and none is
  added.

### 4.4 Combinations (pre-listed; brief §3.4)

| ID | Form | For |
|---|---|---|
| K1 | **Added:** warn if S0 warns or the model's score ≥ its threshold | E2, E1 |
| K2 | **Rule-based corroboration:** a model warning counts only where S0's expected-value check shows at least one month below range | E2 |
| K3 | **Blend:** mean of calibrated L and G scores, added to S0 | E2, E1 |
| K4 | **Vote:** 2 of 3 (S0, L ≥ threshold, G ≥ threshold) | E2 |
| K5 | **Separate responsibilities:** S0 decides which cases open; the model orders cases only *within* each concern level | R |

- **Stacking is not included.** Three development seeds are too few to fit a second-level model without fitting it on
  the same rows it is judged on.
- **A combination is kept only if it beats each of its parts on development** (brief: "only retain combinations that
  demonstrate measurable improvements").
- K1 is the form that decides for E2 and E1, because the product keeps the engine (as Phase 7).

### 4.5 From development to validation: one candidate per question

- **Exactly one candidate per question** (E2, R, E1) goes to validation. That limits how often an interval can pass by
  chance.
- **Selection rule on development:**
  - among the systems that meet rules 2 and 3 of §8, take the one with the largest gain on rule 1;
  - a tie (gains within 0.5 points) goes to the simpler system, in this order: L, G, K2, K1, K3, K4 (K5 for R);
  - if no system meets rules 2 and 3 on development, that question has **no candidate**, and today's engine is kept for
    it.
- **A "version"** is one frozen, committed set of all chosen candidates.
- **The cap of 3** counts validation scoring runs in total, not runs per system.

### 4.6 Calibration and the risk record (brief §3.6), internal only

- **Calibration** is fitted on development out-of-fold scores: Platt for logistic regression, isotonic for LightGBM.
  Brier score and reliability curves are reported. **No probability or percentage is shown on the RM screen** (D-2,
  D-3, P2).
- **Internal record per customer and month**, for Stage 5 to present as levels:
  - current condition (S0 concern level and the E2 score band);
  - future risk band per horizon, only if E1 passes, else "not assessed";
  - evidence strength (from the diagnosis);
  - data sufficiency (the coverage columns);
  - model uncertainty (disagreement between L and G, and the spread across leave-one-seed-out refits).
- **Bands:** three levels cut at development score quantiles fixed before validation. On validation the decliner share
  must rise across the bands, or the bands are not used.

## 5. Thresholds: a matched false-positive budget

Unchanged from Phase 7 §5:
- each alert-producing system's threshold is set per bank on development, as the lowest at which its stress-set
  false-positive rate stays within **S0's rate + 0.5 points**;
- PR-AUC is reported beside it, threshold-free;
- the 2% target is shown as a separate objective;
- no customer is removed to meet it.

R has no threshold (§1.1).

## 6. Splits and use of data

The frozen generator ties a split to its seed block: seeds 82xxx produce validation data, 83xxx sealed-test data, and
any other block development data (`simgen/generator_v4.py:45`, `:921`). Fresh seeds must therefore be **unused numbers
inside those blocks**. Every seed in a dataset manifest in the three worktrees was checked on 6 Dec 2026. The used ones
are 71001-3, 72001-3, 72011-3, 73011-4, 81001-3, 82001-3, 83001-4 and 91001-3; 72014-72019 are also reserved by the
Phase 8 protocol.

| Split | Seeds | Use |
|---|---|---|
| Development | 81001-81003 (existing; banks A-D, three regimes) | Fit, choose settings, set thresholds and select. Customers are split by seed (leave one seed out) **and** by time (early stopping and LightGBM selection on the last 6 months) |
| Validation | **82004-82006** (new) | Frozen candidates only. **At most 3 scored versions**, each counted and recorded |
| Sealed test | **83005-83008** (new; banks A-E) | Generated only after one candidate per question is frozen and committed. **Scored once** |

- **New runner:** `simgen/run_v4.py` is hash-frozen, so the new seeds are generated by a **new** runner,
  `eval/s2_generate.py`. It calls the frozen `generate_v4` unchanged. The freeze tests must still pass.
- **What new seeds do and do not give:**
  - They give new customers.
  - They reuse the three known start dates per split (start date = seed mod 3).
  - They reuse the known decliner variants. The test-only variants were seen in the Phase 7 sealed results.
  - So the sealed test is fresh data, not unseen shapes.
- **The central regime decides.** Pessimistic and favourable are reported.
- **Bank E** (sealed test only): detection is scored as a fifth population with bank A's frozen models, as in Phase 7.
  Mapping is not re-tested.

## 7. Metrics (Wilson 95% intervals; by bank, regime, pathway, sector, size band)

- **E2 and E1, at the matched threshold:**
  - precision, recall, **F1** (never computed before), false-positive rate on the stress set;
  - false alerts per customer per year;
  - recall with its chance level (E1).
- **Threshold-free:**
  - PR-AUC;
  - ROC-AUC on person-periods, reported beside PR-AUC because classes are imbalanced.
- **Calibration (internal):** Brier score and a reliability curve.
- **Lead time:**
  - the distribution of days from onset to first warning (E2);
  - days before onset (E1).
- **R:** §1.1.
- **Baselines B1-B3 and S0 are reported beside every figure, including where they win.**

## 8. Decision rules (central regime, banks A-D pooled; fixed now)

Phase 7's rules are kept as they were, **including rule 2**, the one C4 failed. Loosening a rule that a previous
candidate failed would be changing the protocol to improve a result.

**E2.** A system is recommended only if, on validation and then on the sealed test:
1. recall within 60 days of onset rises by **at least 3 points** over S0, with the 95% interval of the paired difference
   above 0;
2. **no bank's** stress-set false-positive rate exceeds S0's by more than 0.5 points;
3. at least half the gain is kept without whole-payer indicators and without `fac_renewal`.

**R.** A reorder is recommended only if:
1. decliners among the top 5 per RM portfolio-month rise by **at least 3 points** of precision over today's order,
   pooled, with the 95% paired interval above 0;
2. no bank's precision at 5 falls by more than 1 point;
3. at least half the gain is kept without whole-payer indicators.

**E1 (secondary).** As Phase 7: recall at h = 30 or 60 rises by at least 2 points, with the interval above 0, rules 2 and
3 as for E2. **Expected: no system passes.** That outcome is reported plainly; nothing about early warning is promised.

**A pass recommends only an integration proposal.** That proposal:
- needs your approval;
- puts the model behind an off switch, with the product byte-identical when it is off;
- keeps the evidence gate and human review;
- shows no probability on screen;
- never lets the model act as evidence of cause (D1).

**Otherwise:** today's engine is kept for that question, and the report says why.

**If nothing passes:**
- A question whose candidate fails validation gets **no sealed test**.
- If no question passes validation, seeds 83005-83008 are **never generated**, so they stay fresh for a later protocol.
  This also saves about 5.5 GB of disk.

## 9. Harness acceptance tests (written and passing before any score)

1. S0 path on `p7fr_p6v4_*_dev1-3` reproduces Phase 7's saved S0 results exactly. This is checked by **recomputing
   and comparing values**, never by finding a cached score: the engine code hash changed with the P5 merges, so cached
   scores keyed on the old hash would only look missing. Any difference is reported and explained before going on.
2. **Feature table:**
   - no value at t uses a row available after t;
   - a missing month is missing, never zero;
   - no hidden field or forbidden column is present (checked by name and by a shuffled-label leak test: shuffled
     labels must give PR-AUC at chance).
3. **Labels:** no E1 row at or after onset; targets from `onset_at` only.
4. **Today's order:** the harness's order of open cases on `team_v1` equals the product's `/api/cases` order.
5. **Determinism:** LightGBM and logistic regression refits on the same data give identical scores.
6. **R never adds or removes a case:** the set of open cases is identical before and after reordering.
7. **Thresholds:** every added system's stress-set rate is at most S0 + 0.5 points on development.
8. **Seeds:** the new runner refuses any seed in the used list (§6). The generator freeze tests pass.
9. **Product unchanged:** the full test suite passes, and the Phase 8 switch-off fingerprints still match.

## 10. Not done in Stage 2

- No change to `washeej/`, the generator, the demo, `main` or the RM screen.
- No probability or percentage on screen.
- No repeated tuning on validation (at most 3 counted versions).
- No difficult case removed.
- No deep learning (P11).
- No new package installed.
- No real or confidential data.
- No external model provider.

## 11. Cost (measured 6 Dec 2026 on this machine)

- **New data:**
  - validation, 36 datasets: about 2.4 GB;
  - sealed test, 60 datasets: about 5.5 GB;
  - first-release copies: about 0.4 GB;
  - these sizes are taken from the Phase 7 equivalents.
- **Development data:** 36 datasets plus first-release copies, about 2.6 GB. They are in `WASHEEJ_HANDOVER`, not in this
  folder (decision S2-3).
- **Free disk on C:** 23 GB (96% used). The total need is about 11 GB plus feature caches.
- **Time:**
  - generation is not yet timed, and will be measured on the first dataset and reported;
  - Phase 7 scoring took about 5 hours per 60 datasets at 3 workers;
  - the concern layer for R adds the per-alert investigation, about the cost of the Phase 8 fingerprint run.

## 12. Decisions needed before Stage 2 starts

| # | Question | Recommendation |
|---|---|---|
| S2-0 | Extend Amendment D1 / Extension D-3 to the candidates pre-registered in this protocol. As worded, D-3 covers only Phase 7 candidates | Yes, on the same terms: training-only labels, as-of cutoff, manifest, off switch, no probability on screen |
| S2-1 | Fresh seeds: validation 82004-82006, sealed test 83005-83008, through a new runner (the frozen generator ties splits to seed blocks) | Yes |
| S2-2 | Note features: Amendment D1 forbids "text annotations". Phase 7 (approved) used the bank-delivered note *kinds* known at t, not the generator's annotations | Include them as in Phase 7, with the "without notes" ablation reported; or exclude them entirely |
| S2-3 | Development data: copy 2.6 GB from `WASHEEJ_HANDOVER` into this folder (gitignored, with a checksum manifest), or read it in place | Copy, so this folder stays independent of the other worktree |
| S2-4 | The R rule's numbers (at least 3 points at top 5; no bank down more than 1 point) | Approve as written; they cannot change after approval |

## Amendment A1 (6 Dec 2026, recorded before any model was fitted or scored; APPROVED by the user on 6 Dec 2026, "Approve A1")

Found while building the harness. None of these uses a result, and none changes a decision rule in §8. They fill in
definitions the approved text left open or described imprecisely. Where A1 and the text above differ, A1 holds.

1. **Existing ratio columns.** `inflow_ratio` and `outflow_ratio` are the Phase 7 definitions (`eval/event_features.py`):
   the mean of the last 3 months against the median of months t-8 to t-3, **minus the sector median of that month**.
   §4.1 described them as "against own 12-month median"; that was imprecise. They are already sector-relative, so a
   separate `inflow_ratio_vs_sector` is not added. **`inflow_ratio_own` replaces it:** the same ratio **without** the
   sector adjustment, so a model can tell a customer-specific fall from a sector-wide one.
2. **`inflow_ratio_3m`** is the mean of the last 3 months against the median of months t-14 to t-3 (at least 8 received).
3. **Coverage columns.** Month t is received by eligibility, so `last_month_late` and `last_month_missing` would be
   constant. They are replaced by `prev_month_late` and `prev_month_missing` (the month before t). After the
   first-release rebuild only "received" and "missing" states exist, so `prev_month_late` is constant 0 on these data;
   it is kept for a bank feed that has late states, and reported as constant.
4. **`months_below_expected`:** consecutive months, ending at t, in which money in is more than 1 standard deviation below
   the engine's **primary** monthly expectation (`level6_sector`; `level6` is its secondary, `PRIMARY_METHOD` in
   `washeej/team/monthly.py`), `z < -1`, computed by the product's `predict_monthly`, read only, on first-release data.
5. **E2 training label** (§1 did not fix the row label): `y_e2 = 1` for a decliner's assessment months with
   `onset_at <= A <= onset_at + 60 days`; `0` for every eligible month of healthy and recovery customers. Decliner months
   before onset (the E1 population) and after the 60 days are not E2 rows. Distress and payroll-split customers are not
   training rows; distress is scored both ways as in §3. The E2 result itself is still the customer-level "detected
   within 60 days" count of Phase 7 (`det60`).
6. **E1 rows** are healthy, recovery and decliner months strictly before onset, as `p7_dev.e1_rows`.
7. **Bootstrap for R** (§1.1 said "over customers"): the unit of resampling is a whole RM portfolio in a dataset, with all
   its months, because a customer belongs to exactly one portfolio and its months are not independent. The number of
   clusters is reported beside every interval.
8. **Today's order on development data:** the saved cases carry `priority` from `washeej.workflow.priority`, the function
   the product's case list uses (`priority_sar`). They do not carry the alert identifier, so the last tie-break is
   `dataset:customer_id` instead of the case id. It matters only for exact ties.
9. **An open case** exists only in the month its S0 warning fires (a customer warned in consecutive months is one case in
   each). The "more than k open cases" rule counts these per RM portfolio and month.
10. **Sample size for R is checked first, without labels.** Once S0 is re-scored, the number of eligible units (RM
    portfolio-months with more than k open cases) is counted per bank for k = 5 and k = 10, from S0 flags and `rm_id`
    only. If the counts are too thin to decide rule 1, changing the unit (for example bank-month) or k is **your
    decision**, recorded as Amendment A2 before any label is joined to R.

## Amendment A2 (6 Dec 2026; APPROVED by the user on 6 Dec 2026, "Approve Amendment A2"; no label had touched R)

**Why.** A1 item 10 required counting eligible R units from S0 flags and `rm_id` only, before any label. Development data,
S0 re-scored (all 36 copies identical to Phase 7), RM portfolio-months with at least one open case and with more than k:

| Bank (central, 3 seeds) | Units with a case | Open cases per unit, mean / max | > 5 open | > 10 open |
|---|---:|---|---:|---:|
| A | 967 | 3.1 / 12 | 90 | 2 |
| B | 753 | 2.0 / 8 | 10 | 0 |
| C | 1,008 | 4.5 / 12 | 302 | 10 |
| D | 940 | 3.2 / 19 | 92 | 4 |
| Pooled | 3,668 | | **494** | **16** |

Pessimistic and favourable regimes are the same within a few units. Results file (not in git):
`data/processed/analysis_results/stage2/r_eligible_units.json`.

**Reading.**
- The approved "more than k" rule leaves **494 of 3,668 units at k = 5** and **16 at k = 10**. k = 10 cannot decide
  anything, and bank B has 10 units at k = 5, so rule 2 of R ("no bank falls by more than 1 point") would be decided by a
  handful of units there.
- Most RM-months simply have few open cases; reordering cannot help a list of 3.

**Proposed (recommended):**
1. **k = 5 at RM portfolio-month is the only deciding R metric** (the Overview's "Top 5"). k = 10 is **reported only**.
2. **Rule 2 of R applies only to banks with at least 30 eligible units on development** (A, C, D). Bank B is reported, not a
   gate. The number 30 is fixed here, before any label.
3. Rule 1 (at least 3 points of precision at 5, paired 95% interval above 0, pooled) and rule 3 stay as approved.
4. The number of eligible units and clusters is printed beside every R interval; an interval wider than 6 points is
   reported as "not decisive", not as a pass.

**Alternatives:** (a) bank-month as the unit, all RMs pooled (many units, but not what an RM sees); (b) keep the approved
rule unchanged and accept that R can probably not be decided on this data.

**Approved terms (the user's words, 6 Dec 2026), which hold where the proposal above differs:**
- Top 5 per RM is the primary ranking evaluation and determines the ranking result. Top 10 is a secondary descriptive metric
  only and does not influence pass or fail.
- The bank-level stability requirement (rule 2 of R) applies to banks A, C and D, each with at least 30 eligible RM-months.
  Bank B is reported transparently and does not gate the decision.
- The 3-point improvement requirement is retained.
- If the 95% interval of the paired difference is wider than 6 points, the result is **"not decisive"**, not a pass.
- The unit stays the **RM portfolio-month**. Bank-month is not substituted to increase the sample.
- Eligibility and ranking order are never decided from labels; warning sets and engine behaviour are not changed to improve
  ranking. Denominators, eligible sample sizes, bank-level results and intervals are reported, and an inconclusive result is
  never described as evidence of improvement or failure.

**Traceability.** The original approved criteria for R (§8, R rules 1 to 3, and the "more than k open cases" rule of §1.1)
are left unedited above. A2 supplements them: the ranking decision uses k = 5 only, rule 2 is restricted to banks A, C and D,
and the "not decisive" class is added. Everything else in §8 is unchanged.


**Path note (6 Dec 2026, before the freeze).** The frozen-candidate file and the Stage 2 development summaries live in
`deliverables/program_stage2/`; `deliverables/stage2/` belongs to the hackathon deliverables. Earlier mentions of
`deliverables/stage2/frozen_candidates.json` in this document mean `deliverables/program_stage2/frozen_candidates.json`. No criterion changed.


## Amendment A3 (7 Dec 2026): validation V2 seeds and approval

**Approval.** The user's message of 7 Dec 2026, quoted verbatim: "Approve validation V2". It follows the V2 development report and the frozen file
`deliverables/program_stage2/frozen_candidates_v2.json` (candidate `E2-V2:V2-G`, status "FROZEN, NOT VALIDATED").

**Seeds and datasets.** Validation V2 uses the fresh seeds 82007, 82008 and 82009 (never the V1 seeds 82004 to 82006, nor any development seed), generating 36
datasets `p6v4_{bank}_{regime}_val7`, `_val8`, `_val9` for banks a to d and the three regimes, with `delivery=False`, through the frozen generator `generate_v4`
unchanged. This is **version 2 of the three allowed validation versions.** The decision uses the central regime, as in V1.

**Unchanged.** The three acceptance rules (pooled detection gain of at least 3 points with the paired 95% interval above 0; stress-set share warned up by at most
0.5 points in every bank, point estimate; at least half of the gain kept without whole-payer indicators and renewals), the frozen thresholds, the model files, the engine,
and the rule that `validate` runs once. Nothing is tuned on validation data. The sealed test (seeds 83005 to 83008) stays ungenerated whatever the result; it needs a
recorded validation pass and a separate approval. E2 is detection after deterioration has begun, not early prediction. An inconclusive or failed result is reported as such.


## Amendment A4 (7 Dec 2026): sealed test of E2-V2. **APPROVED by the user on 7 Dec 2026 ("Approve A4"), decisions A4-1 to A4-4 as recommended (60 datasets). Approval covers building the runner, tests and dry runs only; generating the sealed data needs a separate explicit go-ahead (A4.5). No sealed-test data exist.**

This amendment records how the sealed test of `E2-V2:V2-G` would run. It adds **no new rule**: the acceptance rules, the central-regime and banks A to D pooling, and the treatment of bank E are those already fixed in sections 6 and 8 of this protocol
(approved 6 Dec 2026) and in Phase 7. The pre-seal audit (`14_Stage2_E2_V2_PreSeal_Audit.md`, section 8) wrote as if these were still open; they are not, and offering to change them now, after bank C's thin margin is known, would be changing a rule to suit a result.
Earlier text of this document is unedited.

### A4.1 Scope
- **E2 only**, candidate `E2-V2:V2-G` exactly as frozen (`deliverables/program_stage2/frozen_candidates_v2.json`, spec SHA-256 `df47804bbcf2f269...` LF-normalised, engine code hash `c16d776a4916d3e2`). No retraining, no threshold change.
- R and E1 get **no sealed test**: neither passed validation (section 8: "a question whose candidate fails validation gets no sealed test"). E1 and R keep their own conclusions.
- E2 is detection within 60 days **after** onset. It is not early prediction. All data are synthetic.

### A4.2 Data
- Seeds **83005, 83006, 83007, 83008** (never used; `seed // 1000 = 83` maps to the test split in the frozen generator), banks A to E, three regimes, `delivery=False`: **60 datasets**, names continuing the Phase 7 numbering, generated by a **new** runner through the frozen `generate_v4` unchanged.
- **Effective sample, stated up front:** the regimes of one bank and seed share customers (validation finding), so there are **20 customer populations**: 16 for banks A to D (4 banks by 4 seeds, the decision cells) and 4 for bank E.
- Calendar windows (inferred from the Phase 7 pattern 83001 to 83004 = 2027-05, 06, 07, 05; to be confirmed from the manifests, not a rule input): about 2027-07, 05, 06, 07, so two seeds share a window. These windows differ from the validation windows (2025) and match Phase 7's test windows. The generator is the same, so this is fresh draws, not a different process, and the test-only decliner variants were already seen in Phase 7.
- Measured size: the 36 validation V2 datasets took 2.45 GB plus 0.16 GB of first-release copies; 60 datasets scale to about 4.3 GB, plus about 1 GB of feature caches.

### A4.3 Rules (unchanged, quoted from section 8)
On the sealed test, central regime, banks A to D pooled:
1. recall within 60 days of onset rises by **at least 3 points** over S0, with the 95% interval of the paired difference above 0;
2. **no bank's** stress-set false-positive rate exceeds S0's by more than 0.5 points (point estimate, as Phase 7, V1 and V2; banks A to D);
3. at least half the gain is kept without whole-payer indicators and without `fac_renewal` (carried by banks A, C and D; bank B has no such features, so its ablation is identical by construction).

- **Bank E** (unseen schema) is scored as a fifth population with **bank A's frozen V2 model files at bank A's thresholds** (0.497 full, 0.492 without whole-payer and renewals), nothing re-matched, and is **reported apart, not part of the decision**, exactly as in Phase 7 (`24_Phase7_Sealed_Test_Results.md`: "Bank E is reported apart and is not part of the decision"). Mapping is not re-tested.
- Pessimistic and favourable regimes are reported, not decisive.
- Bank C passed validation by 6 customers (exact 95% upper bound 0.57 against the 0.5 allowance). That does not change the rule in either direction: a point estimate above 0.5 in any bank A to D fails the sealed test.
- **Supplementary, non-gating, declared now:** per-bank exact (Clopper-Pearson) intervals for the stress-set increase, and a cell-level bootstrap interval for the pooled gain, as in the audit. They cannot rescue or sink the decision.

### A4.4 Code (to be built and committed before any generation; none exists yet)
- A **new** module (proposed `eval/s2_v2_sealed.py`; the hashed files `s2_seeds.py`, `s2_v2_seeds.py` and `s2_v2_validate.py` stay unedited). It imports `check_frozen`, `fires` and `decide` rather than copying them, and applies the V2 frozen files to the new data. Today `s2_seeds.generate("test")` checks only that V1's frozen file exists, so this new runner is the only supported path and a test asserts that no sealed-test data exist without its marker.
- **Gate:** the runner refuses to generate or score unless (1) the V2 frozen file exists and passes `check_frozen(strict)`, (2) `validation_v2.json` records `passes: true` with a `spec_sha256` equal to the frozen file's, and (3) a **separate sealed-test approval marker** exists (`deliverables/program_stage2/SEALED_TEST_APPROVED.txt`), written only after your explicit generation go-ahead, quoting it and holding the SHA-256 of the runner. `validate`-style single shot: it refuses to run twice and never rewrites a result.
- **Tests** (new file): the gate refuses without each of the three conditions; the sealed seeds are refused by the V1 and V2 seed guards; `sealed_test_allowed()` in `tests/test_s2_harness.py` becomes V2-aware only through this gate (weakening nothing); a dry run on development data.
- **Bank E code path** cannot be exercised on new data (the generator refuses bank E outside the test split). Proposed instead (decision A4-2): a **schema and column-compatibility check only** of the new feature and scoring code on one consumed Phase 7 bank E dataset in `WASHEEJ_HANDOVER`, printing no metric and storing nothing, so the first contact with bank E is not the sealed data. If you decline this, the only fallback is the narrow clause in A4.7.

### A4.5 Sequence (approval tied to specific code)
1. You approve A4 (or amend it). 2. I build the runner, tests and dry runs and commit them locally. 3. You review and give the explicit generation go-ahead. 4. The marker is written quoting that go-ahead and the runner's SHA-256, and committed. 5. Generation, scoring and the single decision run, blind: no per-record or per-bank output is opened before `decide`.

### A4.6 Execution
- One worker under `eval.guarded_run`: disk floor 2.5 GB, RAM-available floor 40 MB, commit-free floor 80 MB (the values that worked on 7 Dec; the pagefile is now about 22 GB, so system commit is tight). Free disk of at least 15 GB before starting; re-checked right before generating.
- Time at the measured rates: generation about 90 s per dataset, about 1.5 hours; scoring about 11 minutes per dataset, about 11 hours for 60 (bank E may differ). Keep-awake requested; a stop is resumed from persisted units; incomplete dataset directories (no `v3_config.json`) are logged and removed before resuming.
- **Option A4-3:** score only the central regime (20 datasets, about 3.7 hours) instead of all 60. This reduces reporting of the two non-decisive regimes and would deviate from section 6's 60 datasets, so it needs your choice. Recommended: keep the 60 as approved.

### A4.7 Infrastructure-failure clause (declared now)
If the run **crashes before any metric is printed** (for example a column mismatch on bank E), the failure may be fixed and the run repeated once, **with no change to scoring, thresholds, models, rules or which customers are counted**; the fix, the traceback and the diff are recorded before the rerun. Any change that alters a metric is not allowed.

### A4.8 After the run
- The sealed test is scored **once**; the seeds are consumed whatever the result. It is not one of the three validation versions (V2 used version 2).
- A pass recommends only an **integration proposal** (section 8): behind an off switch, byte-identical when off, evidence gate and human review kept, no probability on screen, never evidence of cause. A failure keeps today's engine for E2 and is reported as a failure.
- Nothing is pushed or integrated by this amendment.

### A4.9 Decisions for the user
| ID | Decision | Recommended |
|---|---|---|
| A4-1 | Approve the scope, rules and bank E treatment as recorded here (no rule change) | Yes |
| A4-2 | Schema and column check on one consumed Phase 7 bank E dataset (no metric, nothing stored) | Yes |
| A4-3 | 60 datasets as approved, or central regime only (20) | 60 |
| A4-4 | The crash-only clause A4.7 | Yes |

**A4 implementation note (7 Dec 2026, after approval; no rule changed).** Built as `eval/s2_v2_sealed.py` with `tests/test_s2_v2_sealed.py` (11 tests) and a V2-aware `sealed_test_allowed()` in `tests/test_s2_harness.py` (V1 pass, or V2 pass plus the sealed marker).
Two corrections to the A4.4 wording: (1) the V1 seed guard does **not** refuse seeds 83005 to 83008 (they are its "fresh" test seeds); what the tests assert is that the validation V2 runner can only generate 82007 to 82009, that the sealed runner refuses every other seed, and that no sealed data exist without the marker.
(2) Following Phase 7 practice, the runner also **fingerprints** the generated datasets (truth, monthly table, coverage) before scoring and refuses to score if they changed; this adds a safeguard and changes no metric. Bank E's code path was checked structurally on the consumed Phase 7 dataset `p6v4_e_central_test1` (53 columns, all model columns present, finite predictions for both variants; no metric printed, nothing stored).
The development dry run reproduced the validation V2 dry-run counts exactly (banks A to D: 101 to 164, 71 to 120, 181 to 264, 172 to 256 decliners detected), so the sealed runner applies the same evaluation as validation V2.
