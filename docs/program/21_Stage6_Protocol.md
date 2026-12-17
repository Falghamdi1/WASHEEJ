# Program Stage 6: further models, protocol (pre-registration, APPROVED)

**SYNTHETIC DATA ONLY.** Written 17 Dec 2026 on branch `post-hackathon` (local, not pushed), **before any Stage 6 score**.
Nothing had been generated, downloaded, fitted or scored for Stage 6 when it was written. Status: **APPROVED by the user on 17 Dec 2026 ("Approve as recommended"), unchanged from the draft at commit `89c0332`, with decisions S6-D1 to S6-D6 as recommended (§8).**
After approval it is not changed to improve a result. A later change is recorded as a dated amendment, with its reason,
before the split it affects is scored.

Inputs:
- roadmap `01_Roadmap.md` §2, Stage 6;
- the Stage 2 protocol `02_Stage2_Protocol.md` with Amendments A1 to A4, the V2 development protocol `05_...`, and the
  decision record `12_...`;
- results `11_...` (model comparison), `13_...` (validation V2) and `15_...` (sealed test);
- Phase 7 results `deliverables/data_intelligence/21_...` (hazard model C2).

Unless this document says otherwise, everything in the Stage 2 protocol applies unchanged. That covers first-release
data, units, labels, the stress set, splits, metrics, rules, harness tests and integration terms.

## 0. What we already know

- **E2, detection after onset.** `E2-V2:V2-G` (LightGBM added to today's engine, operating point by the beta method)
  passed its sealed test: +8.38 points [7.27, 9.58]. It is not integrated. Rule 2, the false-positive rule, was the
  binding constraint: V1 failed it, Phase 7's C4 failed it, and bank C passed it by 4 customers.
- **E1, early warning.** There is no signal in the synthetic data. The Stage 2 gains were 0.0 to +0.25 points, and the
  Phase 7 hazard model had ROC-AUC 0.49 to 0.53 at 60 days.
- **R, ordering open cases.** Development only: +2.3 to +2.7 points at top 5, below the 3-point bar.
- **What to expect:** the roadmap warns that most methods will look alike on this data. A null result is the likely
  outcome, and it will be reported plainly. **Rule 2 is expected to be the rule that bites.**

## 1. Which candidates run, and why

| Roadmap candidate | Status in this protocol | Reason |
|---|---|---|
| CUSUM (change detection on monthly series) | **Runs: S6-C** | Cheap and explainable. Written in numpy, so nothing to download |
| Isolation Forest (unusual customers) | **Runs: S6-I** | Already in scikit-learn 1.9.1, so nothing to download |
| Discrete-time hazard (time to deterioration) | **Excluded by a pre-registered rule** | Stage 2 §1: "The hazard form returns in Stage 6 only if E1 shows any signal." E1 showed none. Restoring it would change the protocol, so that is the user's decision |
| Survival forest | **Excluded** | The roadmap runs it "only if the hazard model shows value", and the hazard model does not run. It would also need scikit-survival, a download |
| XGBoost, CatBoost | **Deferred (recommended)** | Technically eligible, because LightGBM showed value on E2 (`11_...` §1). But both need downloads, and the roadmap expects them to look like LightGBM. The user decides (S6-D3) |
| ruptures, lifelines, scikit-survival | **Not downloaded** | Not needed by S6-C or S6-I. Any later download would need its own ask, naming the package and its size |

Each candidate is an **isolated experiment**: it is compared with today's engine (S0), never stacked on V2-G or on the
other candidate.

## 2. Candidates and the question each answers

Both candidates read only the Stage 2 first-release feature table (`eval.s2_features.table`). That means only delivered
columns per bank, values available by the assessment date, and no hidden field. No new feature is added.

### 2.1 S6-C: CUSUM on the customer's own monthly series

- **Series (fixed now):** the feature-table columns that already compare a customer with their own expected level and
  that Stage 2 declared monotone:
  - `inflow_ratio` and `payer_count_ratio`, where risk rises as the value falls;
  - `bal_mean_ratio` where delivered, where risk rises as the value falls;
  - `own_out_ratio`, where risk rises as the value rises.
  - Banks A, C and D deliver all four. Bank B delivers only `inflow_ratio`, so its CUSUM uses that one series (checked against `eval.p6_signals.COLS`).
- **Statistic:** each series is turned into a deviation `z = (x - 1) / s`, signed so that the deviation is negative when
  risk rises. Here `s` is the median absolute deviation of the customer's own earlier months, scaled by 1.4826, with a
  floor of 0.05. The lower one-sided CUSUM is `S_t = max(0, S_{t-1} - z_t - k)`. The customer score at t is the largest
  `S_t` over the declared series.
  - **A missing month leaves `S` unchanged.** It is never read as zero activity.
  - Fewer than 6 earlier months gives no score, so the customer is not warned by S6-C.
- **Setting chosen on development:** the reference `k` from {0.25, 0.5, 1.0}, chosen by leave-one-seed-out on E2 transfer
  gain at the operating point (§3). The decision level `h` is that operating point. Nothing else is tuned.

### 2.2 S6-I: Isolation Forest on customer-months

- **Fit:** scikit-learn `IsolationForest` with no labels, per bank, on development customer-months.
  - `n_estimators` 200, `max_samples` 256, `contamination="auto"`, `random_state` 20261217, `n_jobs` 1.
  - Score = `-score_samples` (higher means more unusual).
- **Missing values:** the forest cannot take NaN. Each column is filled with its **training median**, and a missing
  indicator is added per column. This never reads a missing month as zero, and the indicator keeps the gap visible.
  The medians are frozen with the model.
- **Columns:** the Stage 2 E2 columns of that bank, with no extra ones. The fixed Stage 2 ablations are reported: without
  whole-payer indicators, without `fac_renewal` and without note features.
- **Setting chosen on development:** `max_features` from {0.5, 1.0}, by leave-one-seed-out as for S6-C.

### 2.3 Forms (from the pre-listed Stage 2 forms; nothing new)

| Question | Form | Candidates |
|---|---|---|
| **E2** (primary) | **K1 added:** warn if S0 warns or the score is at or above the threshold | S6-C, S6-I |
| **E2** (variant) | **K2 corroborated:** a candidate warning counts only where S0's expected-value check shows at least one month below range | S6-C, S6-I |
| **R** (primary) | **K5:** S0 decides which cases are open; the score orders cases only within each concern level | S6-C, S6-I |
| **E1** (secondary, reported only) | K1 at 30 and 60 days, with the chance level | S6-C, S6-I |

That gives at most four E2 candidates (2 models x 2 forms) and two R candidates. At most **one per question** is frozen
for validation.

## 3. Operating point and selection (the method that made rule 2 hold)

- **E2:** the V2 beta method, unchanged (`05_...` items 2 to 3 and the eligibility rule):
  - the beta grid is 0.50 to 0.05;
  - `beta*` is the largest beta with `mean(r) + 2·SD(r) <= 0.5` over the twelve held-out bank-seed realized increases;
  - a candidate is **eligible** when (a) `beta*` exists, (b) the worst realized increase is at most 0.5, and (c) the
    pooled transfer gain is at least 3 points with a paired bootstrap interval above 0;
  - **selected** = the eligible candidate with the largest transfer gain;
  - frozen thresholds are per bank, matched at `beta*` on the pooled out-of-fold scores.
- **R:** Stage 2 §1.1 metrics and §8 R rules, on development with leave-one-seed-out. A candidate is frozen only if it
  meets all three R rules on development.
- **If no candidate is eligible for a question, nothing is validated for it.** That is reported as the result.

## 4. Decision rules (unchanged from Stage 2 §8; central regime, banks A-D pooled)

- **E2**, on validation and then the sealed test:
  1. recall within 60 days of onset rises by at least 3 points over S0, with the 95% paired interval above 0;
  2. no bank's stress-set false-positive rate rises by more than 0.5 points over S0;
  3. at least half the gain is kept without whole-payer indicators and `fac_renewal`.
- **R:**
  1. precision at top 5 per RM portfolio-month rises by at least 3 points over today's order, with the interval above 0;
  2. no bank falls by more than 1 point;
  3. at least half the gain is kept without whole-payer indicators.
- **E1:** reported with its chance level only. No claim is made.
- **Comparator (S6-D1, recommended):** S0 decides, as the roadmap says ("the Stage 2 baselines"). V2-G, B1-B3, lag-12
  and Gregorian-only are **reported beside every figure**, including where they win. A candidate that passes against S0
  but detects fewer decliners than V2-G is reported as such. Passing gives it no claim to replace V2-G.

## 5. Splits, seeds and disk

| Split | Seeds | Use |
|---|---|---|
| Development | 81001-81003 (existing) | Fit, choose settings, set thresholds, select |
| Validation | **82010, 82011, 82012** (new; banks A-D, three regimes, 36 datasets) | Frozen candidates only. At most 3 scored versions per question |
| Sealed test | **83009, 83010, 83011, 83012** (new; banks A-E, 60 datasets) | Generated only after a validation pass **and** the user's separate approval. Scored once |

- **Seed sweep, 17 Dec 2026:** every `meta/*.json` in the three worktrees was checked. The seeds in use are:
  - 71001-3, 72001-3, 72011-3, **72020-72026** (not on the Stage 2 list; development block);
  - 73011-4, 81001-3, 82001-82009, 83001-83008 and 91001-3;
  - 72014-72019 are reserved by Phase 8.
  - **82010-82012 and 83009-83012 are unused.** A new runner, `eval/s6_seeds.py`, calls the frozen `generate_v4`
    unchanged and refuses every seed in this list.
- **Disk.** The C: drive has about 14 GB free, and the guarded-run floor is 2.5 GB.
  - Validation needs about 3.1 GB of datasets plus first-release copies and S0 caches, about 3.5 GB in all.
  - The sealed test needs about 5.5 GB.
  - Both together fit, with roughly 4 to 5 GB to spare. The sealed set is never generated before a validation pass.
  - Deleting older validation copies would free space, but it needs the user's yes, because datasets are not deleted.
    This protocol does not plan around it.
- **Time** (Stage 2 figures, one worker): about 1 hour to generate the validation sets, about 3 hours to re-score S0 on
  them, and minutes for scoring. Everything runs sequentially under `eval.guarded_run`, with Docker stopped.

## 6. Harness acceptance tests (written and passing before any score)

1. **S0 reproduction:** S0 on `p7fr_p6v4_*_dev1-3` is **recomputed with today's engine and compared value by value**
   with the Stage 2 reference. A cache lookup does not count. The engine hash has changed since Stage 2 (P5, Stages 4
   and 5, the PB-DET-01 title). Any difference is reported and explained before going on.
2. **No leakage:** a CUSUM value at t uses no row available after t. The Isolation Forest medians and fit use
   development rows only. A shuffled-label check of the selection step gives a gain of about 0.
3. **Missing is never zero:** a missing month leaves the CUSUM unchanged and sets the Isolation Forest indicator. A test
   feeds a series with a gap.
4. **Determinism:** refitting S6-C and S6-I on the same data gives identical scores.
5. **R never adds or removes a case** (Stage 2 test 6).
6. **Seed guard:** `eval/s6_seeds.py` refuses every used or reserved seed and can only generate 82010-82012, or
   83009-83012 with the approval marker.
7. **The product is unchanged:** no file under `washeej/` changes in Stage 6. The engine code hash before and after is
   recorded.

## 7. What a pass supports

Only an **integration proposal**, for the user's approval, on the Stage 2 terms:
- an off switch, with the product byte-identical when off;
- the evidence gate and human review kept;
- no probability on screen (D-2 and D-3);
- the model never used as evidence of cause (D1).

Without a pass, today's engine stays, and the report says why. Integration itself is Stage 7.

## 8. Decisions for the user (none blocks drafting; each blocks scoring)

| # | Question | Recommendation |
|---|---|---|
| S6-D1 | Comparator | S0 under the unchanged Stage 2 rules. V2-G is reported beside every figure but does not decide |
| S6-D2 | Hazard model and survival forest | Keep them excluded, under Stage 2 §1's pre-registered rule |
| S6-D3 | XGBoost and CatBoost | Defer. They are downloads and not expected to differ from LightGBM. If wanted later, each gets its own ask with its size |
| S6-D4 | Seeds | Validation 82010-82012 and sealed test 83009-83012, all new |
| S6-D5 | Disk | Generate validation and sealed sets in sequence within the current 14 GB, with no deletions |
| S6-D6 | Candidates and forms | S6-C and S6-I, as in §2, with the settings fixed above |

## Amendment B1 (17 Dec 2026, before any Stage 6 score): CUSUM centre per series

**Reason: a factual error in §2.1, found while writing the harness, before anything was fitted or scored.** §2.1 centres
every series at 1: `z = (x - 1) / s`. That holds for `payer_count_ratio`, `bal_mean_ratio` and `own_out_ratio`, which are
ratios to the customer's own usual level (development medians 1.00, 1.01 and 1.06). It is wrong for `inflow_ratio`, which
is that ratio **minus the same-month median of the customer's sector peers** (`eval/event_features.py`, `sector_adj`):
its neutral value is 0 (development median 0.00 in every bank). Stage 2 makes the same exception
(`eval/s2_models.RATIO_NEUTRAL`).

**Change:** each series is centred at its neutral value, `z = (x - c) / s`, with `c` = 0 for `inflow_ratio` and `c` = 1
for the other three. Nothing else changes: the scale `s`, the sign convention, `k`, the 6-month minimum, missing months,
forms, operating point and rules are as approved. The centres come from the feature definitions, not from any result.

## Amendment B2 (17 Dec 2026, before any Stage 6 score): details the approved text left open

**Reason:** writing the harness showed five points that §2-§6 do not settle. Each is fixed here, before anything is fitted
or scored, so that none is decided after seeing a result. **Status: B1 and B2 APPROVED by the user on 17 Dec 2026 ("Approve B1 and B2"), unchanged from commit `2dcacbe`.**

1. **Choosing a setting.** For each model and form, among the settings that have a `beta*` (CUSUM `k`, Isolation Forest
   `max_features`), take the one with the largest pooled transfer gain. Then apply the eligibility rules (a) to (d) to
   that setting. There is no tie rule: the largest gain wins.
2. **R's setting.** R uses each model's setting chosen for E2 form K1. If that model has no setting with a `beta*`, R
   uses the middle of its grid: `k` 0.5, and `max_features` 1.0 (scikit-learn's default). §3's R rule is unchanged: a
   candidate is frozen only if it meets all three R rules on development. When both pass, the larger gain is taken.
3. **CUSUM ablation.** CUSUM reads no whole-payer indicator and no `fac_renewal`, so its "without" variant equals its
   full variant. Rule 3 is then met trivially. This is reported as such, as for bank B in Stage 2.
4. **The leakage control (harness test 2).** "A shuffled-label check of the selection step gives a gain of about 0"
   cannot be met literally. Adding warnings can only add detections, so a random added score detects some decliners by
   chance, and its interval sits at or above 0. The check is therefore made concrete:
   - each model's chosen K1 score is permuted within seed (seed 20261217) and run through the same transfer;
   - its pooled gain must stay **below 3 points (the rule-1 bar) at every beta in the grid**;
   - if it does not, nothing is frozen and the result is reported as a harness failure.

   The unsupervised scorers themselves read no label, role or onset; a unit test checks that.
5. **Rows with no data.** Stage 2 recorded open cases with no feature row on development: 963, 297, 1,835 and 926 in
   banks A to D, about 10% of open cases. Without a rule, the two models would treat them in opposite ways. Isolation
   Forest would fill every value with a median and set every missing flag, so the case would look highly unusual and go
   to the top. CUSUM would give no score, so the case would go to the bottom. The same rule now applies to both models:
   - a row whose model inputs are **all** missing gets **no score**;
   - in E2 it cannot add a warning;
   - in R it follows the scored cases of its concern level, in today's order.

   Harness tests check both models and the order.
