# Early detection v3: Stage 1 audit and experimental design

**Date:** 24 Nov 2026. **Branch:** `early-detection-v3` (from `main` `521647b`). **Nothing in the product was changed.**
**Status:** Stage 1 approved by the user on 24 Nov 2026 with the decisions in `00_Protocol.md` section 1a. This report was written before those decisions; where it differs, the protocol governs. Precision below follows the decisions (S09 counted as correct is the headline).
**All results are on SYNTHETIC data.** None of them measures STC Bank customers or real banking accuracy.

**Labels used in this report**
- **[V]** verified or measured in this session.
- **[R]** taken from a committed report and not re-run.
- **[A]** my assessment.

**New in this session**
- `eval/early_eval.py`, the metric harness for the user's decisions. 16 tests in `tests/test_early_eval.py`, including the reproduction of the old holdout figures.
- `eval/early_ceiling.py`, an oracle ceiling and a per-indicator scan.
- Results in `data/processed/analysis_results/early_v3/`.
- The protocol: `00_Protocol.md`.

---

## 0. Summary

1. **Under the user's definition, the original system catches 6.9% of decliners early.** A warning counts as early when it reaches the RM at least 60 days before ground-truth onset. On the 4,000-customer seen holdout that is 22 of 320 (95% CI 4.6–10.2%) [V].
   - The old 33.1% figure counted warnings for data months o−3 to o−1. A warning for o−1 arrives on onset day, so most of those were not early in calendar terms.
   - Development data gives 4.6% and the stress confirmation data 6.2% [V].
2. **Headline precision is 68.5%** (S09 distress counted as a correct warning; 268 of 391 warned customers) on the seen holdout [V]. F1 within about 90 days after onset is 0.678 (recall 67.0% over decliners plus S09).
   - **Without S09** precision is 61.2% (CI 55.7–66.5%), recall 59.7% and F1 0.605. With S09 counted false it is 48.9%.
   - **S09's early recall is 0%** (0 of 80): it is detected in 96% of cases, but only after onset or on the day of it. **Distress detection is not early detection.**
   - S14 recovery without deterioration stays a false positive.
   - The old 54.5% is reproduced exactly as the any-time reading.
   - Development data gives 69.0% (61.3% without S09); stress confirmation gives 58.1% (50.4%) [V].
3. **No signal we measured supports 75% early recall at 60 days with 2% or fewer false positives on the current synthetic data.** A noise-free structural upper bound was not computed.
   - **Oracle ceiling.** An oracle that knows which metric each scenario moves, and uses the product's own 15%, two-month materiality, finds a signal at least 60 days early for **48.8%** of decliners (CI 41–56%) on stress development data [V].
   - **That ceiling is optimistic.** It includes chance moves. The same kind of move appears in about half of healthy customers on the money fields [V].
   - **More sensitive rules reach higher, but only at a false-positive rate no RM could use.** "Money in −10%" reaches 49.7% early60 while flagging 93.7% of healthy customers [V].
   - **Structural reasons, from the generator code:**
     - Onset is the end of each decline ramp. Ramp-based scenarios with a 2-month ramp, about 1 in 5 of them, show nothing at o−3.
     - S04 shows nothing before o−2. S06 shows nothing before onset except notes at o−2 and o−1.
     - Every scripted RM note except S05's service complaints and S08's management change falls inside the last two months.
4. **The user's 2% false-positive ceiling.** The original warning tier has 1.7% healthy false positives on the seen holdout, but **3.2% on the stress data**, where healthy customers also get realistic risk notes and shrinking-business look-alikes [V]. The new validation and test data are stress data, so an absolute 2% acceptance rule would reject the original itself. The protocol therefore makes A2 relative, pending the user's choice.
5. **Realistic goal for the onsite:** a measured, honest gain in early60 with no rise in false positives beyond the preregistered margin, plus the corrected evaluation. Section 9 has three candidates with preregistered acceptance rules. My estimate [A]: early60 of about 10–20% if a candidate passes. That is far below 75%, but it would be a real gain.
6. **To reach 75%, different data is needed, not a different model.** Section 6 lists what.

---

## 1. Architecture audit [V]

The handoff's description is accurate.
- **Monthly path:** load and validate (34 checks); log-scale baselines `level6` and `level6_sector` (`lag12` is reported only); two-tier detection; 11 evidence checks; diagnosis; concern layer; playbook; template or local-model report; 7-check evidence gate; human decision.
- **Detection settings** (`washeej/team/monthly.py:41`): `DetectConfig(window=3, min_breaches=2, z_breach=1.0, z_window=1.0, material=0.15, suppress_weeks=3)`. Support measures need a 25% shortfall.
- **Diagnosis** (`washeej/diagnose.py`): minimum score 0.3 and margin 0.2; 0.4 and 0.3 at watch tier.
- **No change since the freeze.** The detection-side files (`detect.py`, `diagnose.py`, `team/monthly.py`, `team/concern.py`, `team/tools.py`) are unchanged since the frozen commit `6575402`. Today's code is the scored code.
- **No trained model is in the product.** The only model in the product path is the optional local LLM, which words reports and never decides a verdict.
- **Environment.** scikit-learn 1.9.1, statsmodels 0.15 and duckdb 2.0 are installed. **LightGBM, XGBoost, CatBoost, lifelines and scikit-survival are not.** The demo must run offline.
- **Tests:** 292 passed on `be90529` before this work.

### Where early detection is lost inside the pipeline
These are measured on the seen holdout [V].

| Stage | Decliners caught at least 60 days early |
|---|---:|
| Detector alone (`level6_sector`, no concern layer) | 38.1%, but 70.7% of healthy customers flagged |
| Any RM case (monitor and above) | 16.9% (12.2% healthy flagged) |
| Warning tier | 6.9% (1.7% healthy flagged) |

The concern layer is what keeps false positives low. It also removes most early signals, because an early signal is usually narrow (breadth 1, capped at Monitor) or still at watch tier (capped at Early warning).

---

## 2. Leading-indicator inventory

**How the scan works** [V, `eval/early_ceiling.py`, stress development data, 160 decliners, 1,726 healthy]:
- A move is a 15% fall, or a doubling, two months running, against the customer's own months onset−12 to onset−6.
- "Early" means the move is usable at least 60 calendar days before onset.
- Healthy customers are scanned over the same 11 months.

| Indicator | In data? | Used now | Decliners, early (≥60 d) | Decliners, by onset+2 | Healthy with the same move | Leading? | Issues |
|---|---|---|---:|---:|---:|---|---|
| Money in (`inflow_amount`) | yes | **alert trigger** | 31.9% | 74.4% | 48.9% | No better than chance at 60 days | Noisy; no payer detail |
| Inflow count | yes | no | 31.9% | 73.8% | 49.4% | Redundant | Generator: count = amount / 7,500 |
| Money out | yes | evidence | 31.2% | 67.5% | 49.8% | Coincident | Same noise |
| Average / end-of-month balance | yes | watch / no | 36.2% / 35.0% | 77.5% / 80.0% | 50.9% / 52.7% | Weak | Noisy |
| Payroll amount | yes | **alert trigger** | 9.4% | 30.0% | 2.5% | **Leading and specific** | Few decliners have payroll scenarios |
| Payroll headcount | yes | evidence only | 10.0% | 30.0% | 3.1% | **Leading and specific** | L05 cost-cuts and L17 payroll split look alike [R: candidate A failed on L17] |
| Transfers to own accounts at other banks | yes | evidence | 18.1% | 37.5% | 16.3% | Weak at 60 days, useful later | Multi-bank customers are noisy |
| Card sales (POS + e-commerce) | yes | alert trigger | 11.2% | 33.8% | 18.8% | Weak | Only card-heavy sectors |
| POS terminals | yes | no | 2.5% | 10.0% | 4.9% | Lagging | |
| Failed transactions | yes | watch (service signal) | 26.9% | 41.2% | 31.3% | Leading for S05 only | Healthy base rate |
| Digital logins / active users | yes | watch / no | 13.1% / 2.5% | 30.6% / 11.9% | 28.2% / 9.5% | Weak | |
| Loan outstanding / utilisation | yes | evidence | 3.8% | 15.6% | 5.9% | Lagging (refinancing shows at o−2) | |
| DPD | yes | evidence | 0% | 5.6% | 0% | Lagging (distress) | |
| Active products / closures | yes | **alert trigger** (dormancy or closure) | 2.5% | 19.4% | 3.4% | Lagging | Closure is the end of the move |
| Sector-relative change | derived | baseline | n/a | n/a | n/a | Reduces false positives | |
| Customer baselines | derived | yes | n/a | n/a | n/a | n/a | 2-month gap |
| Seasonality (Hijri, calendar) | derived | evidence | n/a | n/a | n/a | Reduces false positives | Generator assumptions |
| RM notes (Arabic) | yes | watch (exit or offer notes); evidence | 8.1% (any risk note) | n/a | 11.6% (any risk note, any time) | **Mostly coincident**: scripted at o−2 and o−1, except S05 and S08 | Lexicon and generator written by the same team |
| Bank revenue | yes | no | not scanned | | | Derived (0.4% of inflow) | |
| Local vs international transfers | **no** | n/a | | | | n/a | Not in the schema |
| Counterparties, concentration, payer changes | **no** | n/a | | | | n/a | Not in the schema (E3) |
| Average ticket, transaction frequency | **no** (derived only) | n/a | | | | n/a | Count is a constant multiple of amount |
| Settlement timing, daily balances, late feeds | **no** | n/a | | | | n/a | Monthly only (E5) |

**Reading the table** [A]
- **Only payroll headcount and payroll amount separate decliners from healthy customers at 60 days**, by about 3–4×. But they move early in just 10% of decliners.
- **Money fields are the strongest late signals.** At 60 days they cannot be told from noise on a single-field rule. That is why the detector needs both baselines and persistence.
- **Combinations of weak indicators.** The research report already tested diffuse-decline and engagement-before-money combinations; they flagged 84–88% of healthy customers [R]. Only a **combination that includes a specific indicator**, such as headcount plus transfers, or headcount plus balance, remains untested at a strict 60-day lead.

---

## 3. Scenario assessment

**Scenario names.** The "11 scenarios" in the brief are the team workbook catalogue (S01–S11). Generator v2 produces S01–S16 and look-alikes L01–L17. The benchmark scores 10 declining groups (S01–S08, S15, S16). S09 distress and S14 recovery are scored apart, and L17 too on stress data.

### Warning tier on the seen holdout [V]
Per scenario n = 24–36, so the intervals are wide.

| Scenario | early60 | w90 | Assessment |
|---|---:|---:|---|
| S08 management change | 43.8% | 96.9% | Best early: a management note at o−4 and o−3 |
| S15 distress + leakage | 8.3% | 87.5% | Late; detected in the decline |
| S02 liquidity leakage | 8.3% | 69.4% | Late |
| S01 payroll migration | 5.6% | 91.7% | Detected well but late; headcount moves early in some |
| S16 payroll move + price | 4.2% | 95.8% | Same |
| S03 collections diversion | 0% | 52.8% | Late and partial |
| S04 refinancing | 0% | 41.7% | **No footprint 60 days ahead** (utilisation falls from o−2) |
| S06 price sensitivity | 0% | 34.4% | **No footprint 60 days ahead** (activity steps down at onset; notes at o−2 and o−1) |
| S05 service dissatisfaction | 0% | 25.0% | **Missed although a leading signal exists**: failed transactions rise at o−5 and o−4 |
| S07 silent withdrawal | 0% | 15.6% | Missed; slow, proportional slide |

**False-positive-heavy look-alikes:**
- seen holdout: L12 facility renewal (18.8%) and L05 cost-cut layoffs (17.2%);
- stress data: L17 payroll split (28.4%), L05 (20.5%) and L16 healthy contraction (8.6%).

**Unrealistic or too easy [A]:**
- S08 always carries a management-change note at o−4. Its early rate depends on that script.
- S05, S06 and S07 multiply every flow by the same factor [R].
- S14's recovery and its recovery-meeting note are scripted for every S14 customer, so recovery outcomes say nothing about the effect of an intervention.

**Missing patterns.** Worth adding to development only, before any headline claim:
1. **Abrupt deterioration with no ramp.** It shows what is impossible to catch early.
2. **Gradual quiet exit with a partial footprint** (E4).
3. **Late or partial feeds** (E5).
4. **Lost counterparties / payer churn** (E3). Needs a schema change, so it comes after the event.

Gradual cash-flow decline, payroll contraction, settlement decline, product abandonment, leakage and seasonality are already covered by S01–S03, S07, S10 and L16.

---

## 4. Recovery and distress outcomes [V, seen holdout, warning tier]

**S09 distress** (counted as correct in the headline precision; **not** early detection)
- 96% detected within the window (77 of 80).
- 0% at least 60 days ahead.
- Recovery after distress is **untestable**: no generator scenario has it.

**Erratum, 26 Nov 2026:** the figure of 7 recoveries after a documented intervention below is wrong. The harness matched note texts exactly and missed notes with an opening or closing phrase. The correct count is **37 of the 38** warned S14 customers. No detection or precision figure changes, and the count still shows co-occurrence only.

**S14 (warning signs, then recovery without deterioration)**
- 95% warned (38 of 40). All of these are false positives on the primary benchmark.
- 7 of them have a recovery-meeting note dated after the warning, recorded as "recovery after a documented intervention".
- That is co-occurrence only. The generator scripts both the recovery and the note.

---

## 5. Methods: research findings and comparison [A unless marked]

No new literature search was done in this pass. This section is my assessment from standard practice and from the repository's own experiments.

| Approach | Fit to this data | Evidence so far |
|---|---|---|
| Adaptive customer thresholds, persistence, sector and seasonal adjustment | Already the core. Gains now come from *which* signals may open a case, not from finer thresholds | The loop's iterations improved false positives, not lead [R] |
| Combinations of several signals | Promising only when a specific indicator is in the combination | Diffuse combinations failed [R] |
| Logistic regression / random forest / gradient boosting | About 400 development decliners (fewer than 1,500 positive customer-months), 10 mechanisms. Boosting adds little over a regularised logistic model at this size. LightGBM, XGBoost and CatBoost are not installed; `HistGradientBoostingClassifier` is | J1 and J1b (Radar's LightGBM family) failed. The model learnt calendar overlap and the label sat inside the decline [R] |
| Survival / time-to-event | A discrete-time hazard (logistic on customer-months) is equivalent at monthly granularity and needs no new library. Random survival forests are not installed and add little here | Not tried |
| Hybrid (deterministic monitor + risk score that only raises review priority, with evidence required) | Best fit to the agentic product: the score never invents evidence, and the gate stays | J1's version failed; the cause was the label and the evaluation, not the idea [R] |

**The biggest lever is the data**, not the model:
- More customers from the same generator do not raise the ceiling.
- More scenario diversity and new signal types do.

---

## 6. Data sufficiency: what prevents 75%

1. **The ground truth leaves nothing to find 60 days early for many decliners.** Onset is the end of a 2–6 month ramp. With a 2-month ramp, nothing moves before o−2. S04 and S06 have no footprint at o−3 at all.
2. **Monthly granularity.** A strict 60 days needs data month o−3 or o−4. The calendar costs 4 decliners one month on the holdout [V].
3. **Missing signal types** that real banks use for early warning:
   - payer- and counterparty-level inflows (payer churn, concentration);
   - daily balances and settlement timing;
   - credit-bureau inquiries at other lenders (they exist only as one note at o−1);
   - WPS payroll per employee;
   - tender and contract data;
   - dated RM call reports with a real base rate.
4. **Data volume.**
   - Development has 400 decliners with 16–36 per scenario, so per-scenario intervals are ±15–25 points.
   - A 4,000-customer sealed test has about 320 decliners, which gives early60 to about ±5 points.
   - That is enough for the onsite.
5. **No real outcome labels.** Everything is same-team synthetic data, so every specificity figure is optimistic.

---

## 7. Proposed feature engineering

Development only; features use data up to the as-of month.

**Specific indicators, with materiality floors**
- Payroll headcount: fall against the customer's own median, at least 2 employees and at least 10%, two months.
- Transfers to own accounts at other banks: rise above the customer's own level by a set amount.
- Failed transactions: at least 2.5× the customer's usual level. This exists today as a watch.

**Combinations: two of the specific indicators in the same 3 months**
- headcount with transfers;
- headcount with balance;
- transfers with balance;
- failed transactions with complaints.

**Slope features**
- 3-month log slope of money in and balance against the customer's own volatility, as a z-score of the trend rather than of the level. Expected to help S07 and S02.

**Context features, used only to reduce false positives**
- sector deviation, Hijri events, renewal notes, cost-cut notes.

**For a supervised score (D1)**
- The above plus the research feature panel (`features_team_v2x_*.parquet`, development sets only).
- Label: onset 60–150 days after the month is available.

---

## 8. Proposed detection architecture (three tiers, the agent unchanged)

| Tier (user's names) | Source | RM action |
|---|---|---|
| **Early warning** (new) | One specific leading indicator, or a combination of them, before money falls. Optional D1 score as a tie-breaker | Review; no client contact implied |
| **Elevated risk** | Today's `early_warning` concern level | As today |
| **High priority** | Today's `high_priority` | As today |

**What stays the same**
- Every case still goes through the 11 checks, the 8 competing explanations, INCONCLUSIVE, the playbook, the evidence gate and human review.
- A score may only order cases or open an Early-warning review. It is never cited as evidence of a cause, and never as evidence that a customer moved to a competitor.

---

## 9. Experimental design for the onsite cycle

`00_Protocol.md` fixes:
- the splits: development; seen reference; new validation (seeds 63101–63103) and a sealed test (64101–64104), both `--extended --stress`, generated only after the commits;
- acceptance rules A1–A6: early60 up by at least 5 points with McNemar p < 0.05; healthy false positives no more than 0.5 points above the original (the absolute 2% awaits the user's choice, because the original is at 3.2% on stress data); precision down by no more than 3 points; no scenario collapse; the Phase A regression check; and the gate and agent unchanged.

### Candidates, in order
One change each.

**C1. Specific-combination Early-warning tier.**
- Opens an Early-warning case when two specific indicators from section 7 agree within 3 months, or headcount falls with no cost-cut note.
- Targets S01, S02, S08 and S16. Estimated 0.5 day.
- *Risk:* L05 and L17. Candidate A's single-sign version failed on L17 [R]; C1 requires two families instead.

**C2. Service-signal promotion.**
- Failed transactions at least 2.5× for 2 months, plus at least one complaint, opens an Early-warning case.
- Targets S05. Estimated 0.25 day.
- *Risk:* L10 and the base rate of complaints on stress data.

**C3. Discrete-time hazard score** (D1 flag, off by default).
- Logistic regression or `HistGradientBoosting` on development customer-months, with the label aligned to early60.
- Evaluated leave-one-scenario-out and time-disjoint. It only raises an existing watch or monitor case to Early warning.
- Estimated 1–1.5 days.
- *Risk:* repeating J1's calendar artifact. The time-disjoint check is mandatory.

**Not proposed:** lowering the detector thresholds. The PR points on the concern ladder show that this only trades along the existing curve. Moving from warning to monitor takes precision from 61% to 34% [V].

---

## 10. Evaluation safeguards

- **Truth stays hidden.** Truth is joined only in `eval/`, after prediction.
- **IDs are prefixed per dataset** before pooling. Raw IDs repeat across datasets.
- **Scoring cache** keyed by a code hash and a dataset hash, and git-ignored.
- **Holdout reproduction:** a test reproduces the old holdout figures exactly (106, 191, 61, 213 of 391).
- **Fresh data is generated only after the commits**, with a seed-collision check against every manifest.
- **One validation score per candidate version; one sealed-test score at the end.** Rejected patches are kept.
- **Separate definitions:** w90 is never shown as pre-deterioration recall. F1 uses only same-window recall. The ladder AP is labelled ordinal. No AP is computed for early60.
- **Comparable alert rates:** false alerts per 100 customer-months use a fixed first eligible month (index 8) on every dataset.
- **False-positive baseline differs by data type:** 1.7% on non-stress data and 3.2% on stress data. Every candidate is compared with the original on identical customers.
- **Recovery is never presented as causal.**

---

## 11. Estimated effort

| Work | Effort |
|---|---|
| Commit the protocol and harness; generate validation | 0.25 day |
| C1 | 0.5 day |
| C2 | 0.25 day |
| C3 | 1–1.5 days |
| Sealed test, report, slides | 0.5 day |
| Integration of an accepted candidate (tier label in the UI and report, tests) | 0.5 day |

**Total:** about 3–3.5 days, which fits before 28 Nov only if C3 is dropped when C1 and C2 run late.

---

## 12. Limitations and risks

- **The ceiling is a property of this generator.** Real data could be easier, with richer signals, or harder.
- **Self-authored data.** Every specificity figure is optimistic, because generator, look-alikes, notes and reader were written by one team. The blind review is still not run.
- **Overfitting to scripts.** A candidate that wins mainly on S08 or S05 is winning on a scripted note or signal. Per-scenario results will show this, and leave-one-scenario-out is required for C3.
- **Demo stability.** Nothing reaches `main` or the demo unless the sealed test passes.
- **Metric reset.** The early60 headline (about 7%) is much lower than the old 33%. The onsite story must present this as a stricter definition, not a regression.
