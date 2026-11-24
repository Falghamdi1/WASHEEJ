# Early detection v3: protocol (preregistered before any v3 data exists)

**Status:** approved by the user on 24 Nov 2026 (decisions in section 1a). It becomes binding when it is committed, before any validation or sealed-test data is generated.
**Everything here is about SYNTHETIC data.** No number from this protocol measures STC Bank customers.
**Script:** `eval/early_eval.py` (tests: `tests/test_early_eval.py`).
**Branch:** `early-detection-v3`, created from `main` at `521647b`. `main` and the demo stay as they are until a candidate passes this protocol.

---

## 1. The user's decisions (24 Nov 2026)

1. **Early detection.** A warning counts as early only if the RM receives it **at least 60 calendar days before the ground-truth deterioration onset**.
   - This is the **primary metric** for the hackathon evaluation.
   - 30-day and 90-day early recall are reported separately.
   - Onset is the simulator's independent ground-truth timestamp. It is **not** the first observable change.
2. **Outcome roles.**

   | Customer after a warning | Primary deterioration benchmark | Also recorded |
   |---|---|---|
   | Genuine deterioration | true positive | |
   | Genuine distress (S09) | outside the primary benchmark | true positive of a separate distress benchmark |
   | Distress, then recovery | as above | the recovery outcome. **Untestable:** no generator scenario has distress followed by recovery |
   | Recovery without entering the deterioration state (S14) | **false positive** | the recovery outcome |
   | Recovery after a documented intervention | as its role above | recorded apart as a *potentially* successful intervention. Never claimed as causal |

3. **Deadline.** One focused, reproducible cycle before the 28–30 Nov onsite:
   - verify the baseline;
   - audit the unused indicators and the missed scenarios;
   - run threshold and feature experiments.

   Application and demo stability come first. Larger architectural changes wait until after the event.

### 1a. Approval decisions (24 Nov 2026)

1. **False-positive constraint.** A candidate may be at most **0.5 percentage points above the original system's healthy false-positive rate on the same stress-validation set**. The 2% target stays a separate objective, reported but **not** an acceptance gate. Stress features and evaluation conditions are never removed or changed to make 2% achievable. (On stress data the original is at 3.2% [V].)
2. **S09 distress.**
   - The **headline precision counts S09 warnings as correct** (distress is a predefined ground-truth state). Seen holdout: 68.5%.
   - Precision is always reported **with and without S09**, plus the reading with S09 counted false.
   - **S09 early60 is shown beside the headline, and is 0% (0 of 80 on the seen holdout).** Distress detection is not early detection and is never presented as such.
   - **Caveat on the user's proviso.** The proviso was "provided S09 represents genuine relationship distress under the predefined ground-truth definition". S09 is a predefined state (`onset_kind = distress`), but the ground truth itself labels it `expected_verdict = contraction`, and the workbook catalogue describes it as "not a decline in the relationship, included to tell the two apart". It is genuine financial distress of the customer's business, not relationship deterioration. The headline follows the user's instruction; the without-S09 reading is shown next to it every time, so the user can switch the headline in one line (`primary_metrics`).
   - **S14 recovery without deterioration stays a false positive.**
3. **75% early recall is an aspiration, not a reason to weaken the protocol.** Honest measurement and defensible improvements come first.
4. **Scope of the first commit.** Protocol, evaluation script, ceiling analysis and tests only. No change to the detection engine, no new data, nothing from `deliverables/demo_video/`.

---

## 2. Definitions (implemented in `eval/early_eval.py`)

| Term | Definition |
|---|---|
| Onset | `change_onset_month` from `hidden/truth_hidden.parquet`, taken as the **first day** of that month. Month granularity gives the shortest, most conservative lead. |
| Available | A warning for data month *m* reaches the RM on day `snapshot_day` of month *m+1*. Default 1, as in the live engine. |
| `lead_days` | Onset minus available, in calendar days. Negative means after onset. |
| `early30` / `early60` / `early90` | A valid warning with `lead_days` of at least 30, 60 or 90. **No rounding.** A March onset needs data month o−4 for 60 days, because o−3 gives 59. The number of decliners who lose a month this way is reported. |
| Valid window | Data months onset−6 to onset+2, as in the detection-loop protocol. A flag before onset−6 is noise (`too_early`). |
| w90 | A valid warning by data month onset+2, "within about 90 days after onset". **Never presented as pre-deterioration recall.** |
| TP / FN / mistimed | A decliner warned in the valid window is TP. A decliner warned only outside the window is mistimed. A decliner never warned is FN. S09 follows the same window rule (detected / mistimed / missed). |
| FP / TN | Healthy and S14 customers: FP if warned at any time in 24 months, otherwise TN. |
| Precision (headline) | S09 counted as a correct warning: (TP + S09 detected) / (TP + S09 flagged + FP + mistimed), at customer level. Also reported: without S09 (TP / (TP + FP + mistimed)), S09 counted false, and the any-time reading. |
| F1 | 2PR/(P+R) with R = recall w90 over decliners plus S09, so precision and recall share the same positives and the same window. Also reported without S09 (decliners only). **No F1 is computed from early recall**, because no precision is defined on the same basis. |
| Other precision readings | S09 counted false; S09 counted true; any-time precision, which is the detection-loop definition (213/391 on the seen holdout). Reported for transparency and reconciliation, never as the headline. |
| Healthy FP rate | Healthy customers warned at any time / healthy customers. Also reported including S14. |
| False alerts per 100 customer-months | Warning cases on healthy and S14 customers, per 100 of their customer-months. Reported over all months and over the months in which detection is possible: from month index 8, the first month with a full `level6` baseline (`ELIGIBLE_FROM`). |
| Lead | Median and mean `lead_days` of the first valid warning, for warnings on or before onset and for warnings that were early60. |
| PR curve | Customer-level points on the WASHEEJ concern ladder: at most five ordinal thresholds, step-wise average precision over w90 recall. **Not comparable with a continuous model score.** The points are published next to the AP. Points pairing window precision with early60 recall are shown as "mixed", with no AP. |
| Breakdowns | By scenario, sector, size band and dataset. Wilson 95% intervals throughout. |
| Pooling | Customer IDs restart in every dataset, so every table is prefixed `dataset:customer_id` before pooling. Raw IDs are never joined across datasets. |

---

## 3. Datasets and splits

Every dataset is generated by `washeej/sim/team_generator_v2.py`. The new ones are generated with `--extended --stress`, for two reasons:
- Without `--stress`, risk, price and payroll notes exist only for declining customers. A gain from notes would then be a generator artifact.
- With `--stress`, look-alikes L16 (a healthy business that shrinks) and L17 (payroll split across banks) are included.

| Role | Datasets | Customers | Use |
|---|---|---|---|
| **Development** (tuning; may be inspected freely) | `team_v2x_dev1`–`dev3` (dev3 high noise); `team_v2s_dev1`, `dev2` (stress) | 5,000 | Thresholds, features, model fitting, error analysis |
| **Seen reference** (reconciliation only; never used to select) | `team_v2x_h5001`–`h5004`, `team_v2s_c1`–`c3`, `team_v2x_j1`–`j9`, `n1`, `n2`, `r7001`, `r7002` | n/a | Re-score the original system under v3 definitions; report only |
| **Validation** (new; selects among candidates; each candidate scored once per version) | `team_v3_val1`–`val3`: seeds 63101–63103, `--extended --stress`, val3 `--noise high` | 3,000 | Accept or reject each candidate (section 5) |
| **Sealed test** (new; scored once) | `team_v3_test1`–`test4`: seeds 64101–64104, `--extended --stress`, test4 `--noise high` | 4,000 | Original versus final candidate and the simple rules, on identical data |

**Safeguards on the data**
1. **Generation order.** Validation data is generated only after this protocol and `eval/early_eval.py` are committed. The sealed test is generated only after the final candidate is frozen: a commit with its detection-code hash, before any test data exists.
2. **Seed collisions.** The seeds of `n1`, `n2`, `v2s_dev1` and `v2s_dev2` are not recorded in the repository. After generation, each new dataset's `source_sha256` is compared with every existing manifest, and any match is replaced by the next seed.
3. **Generator freeze.** The generator source hash is recorded at the freeze commit. Changing the generator voids the sealed test. New scenarios (section 6) are added only to development, never to an already-generated test.
4. **Separation.** Customers are separated by seed: each dataset holds different customers. Product code never reads `hidden/`; only `eval/` joins truth, after prediction.
5. **Supervised candidates** (amendment D1; flag-gated, default off, label-free path byte-identical):
   - The training label for customer-month *m* is "onset falls 60 to 150 days after *m* is available". `decline_next_90d` is not used, because its positives sit inside the observable decline.
   - A decliner's months after that window are dropped from training.
   - Features use data up to month *m* only.
   - The model is trained on development only.
   - It is reported with leave-one-scenario-out results on development, to show how it generalises to unseen decline patterns.

---

## 4. Systems compared

- **Original:** the frozen detection code on `main` (`521647b`; detection-side files unchanged since `6575402`). Warning tier, any RM case and high priority.
- **Simple RM rules and detector-only baselines** from `eval/benchmark.py`, on identical data.
- **Candidates:** one change each (section 5). Each is a branch commit with its own tag in the results table `deliverables/early_detection_v3/02_Experiments.md`.

---

## 5. Improvement loop and acceptance rule

**Per experiment:**
1. Name one weakness, taken from the development error analysis.
2. Make one change.
3. Tune on development only.
4. Score once on validation.
5. Record the result whatever it is. Rejected patches go to `deliverables/early_detection_v3/rejected/`.

**A candidate is accepted on validation only if all of these hold** (fixed now, never retuned after a result):

| # | Condition |
|---|---|
| A1 | early60 recall rises by **at least 5 points** over the original on the same validation customers, and an exact McNemar test on the paired decliners gives p < 0.05 |
| A2 | Healthy FP rate is no more than 0.5 percentage points above the original on the same stress-validation customers (**decided 24 Nov**). The original is at 3.2% there, so an absolute 2% limit would reject every candidate; the 2% target is reported as a separate objective |
| A3 | Headline precision (S09 counted true) is no more than 3 points below the original; the without-S09 reading must not fall more than 3 points either |
| A4 | No declining scenario loses more than 10 points of w90 recall, and no look-alike gains more than 5 points of FP rate |
| A5 | The Phase A regression check (`team_bench_s1001`–`s1010`, generator v1) loses no more than 2 points of w90 recall. Scored with `python -m eval.loop_eval run --groups v1`, because `early_eval` has no v1 groups |
| A6 | All tests pass. The evidence gate, INCONCLUSIVE path and playbook are unchanged. The investigation agent still runs on every case |

- Accepted candidates are stacked one at a time, and each stack is re-checked against A1–A6.
- The **sealed test** is scored once, at the end, for the original, the final stack and the simple rules. Whatever it shows is reported.
- A candidate reaches `main` and the demo only if it passes the sealed test on A2, A3 and A6 and does not lose early60. Otherwise the demo keeps the original engine and the work stays on the branch.

**Stopping:** the onsite deadline, or three consecutive rejected candidates on validation.

---

## 6. Scenario additions (development only, if time allows)

Only where they add meaningful coverage:
- **Abrupt deterioration** with no ramp.
- **Gradual quiet exit** with a partial footprint (E4 in the research report).
- **Late feeds** (E5).

Payer-level data (E3) needs a schema change and waits until after the event.

---

## 7. Known limits, stated in advance

- **Month granularity.** A strict 60-day lead needs data month o−3 or o−4, depending on the calendar.
- **Onset is the end of the ramp** in most generator scenarios. Early detection is therefore achievable only where a signal exists 2–4 months before that, and the ceiling is set by the generator, not the product.
- **Same-team authorship.** The generator, the look-alikes, the Arabic notes and the reader were written by the same team, so every specificity estimate is optimistic.
- **S14 recovery and its recovery-meeting note are scripted** for every S14 customer. Recovery outcomes show co-occurrence, never effect.
- **S09 never recovers** in the generator.
