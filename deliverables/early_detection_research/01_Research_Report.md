# Early detection: research report

**Data:** SYNTHETIC. Every figure is from fictional customers made by the team's own generator. Nothing here measures performance on STC Bank customers.
**Scope:** research and diagnosis only. **No production detection logic was changed.** Branch: `early-detection-research` (from `detection-loop`, which is untouched). Nothing is pushed.
**Labels used below:** **[M]** measured, **[H]** hypothesis, **[R]** recommendation.

**Reproduce:**
- `python -m eval.research_early build <datasets>`
- `python -m eval.research_early missed <holdout>`
- `python -m eval.research_early hypotheses --discover <dev> --confirm <new>`

Results are in `data/processed/analysis_results/early_research/`.

**Data used:**
| Role | Datasets | Customers | Declining | Used for |
|---|---|---:|---:|---|
| Discovery | `team_v2x_dev1`–`dev3` | 3,000 | 240 | developing hypotheses |
| Confirmation | `team_v2x_r7001`, `r7002` | 2,000 | 160 | new for this study; never seen before; checks every hypothesis result |
| Holdout | `team_v2x_h5001`–`h5004` | 4,000 | 320 | **re-verifying the baseline and diagnosing missed cases only**; no hypothesis was selected on it |

---

## 1. Current baseline (verified)

**[M] The reported holdout figures re-verify exactly** from case tables rebuilt independently by the research script: 106/320 warned 1–3 months before onset (33.1%), 191/320 within 90 days (59.7%), 61/3,560 healthy customers warned (1.71%), median lead 1 month.

**[M] What the code actually does** (checked against the reports):

| Mechanism | What the code does | Consequence for early detection |
|---|---|---|
| Alert | A core measure (money in, payroll amount, card sales) must be below range in 2 of 3 months, down 15% or more, on **both** baselines. Balance and logins need −25% and can only raise a watch | Needs an established fall in money; leading measures can't confirm on their own |
| Baselines | The customer's own level over the previous 6 months with a 2-month gap, plus sector-adjusted and same-month-last-year versions | A slow slide lowers its own expectation |
| **Suppression** | After a case opens, no new case at the same tier for 3 months | A sign that appears after a weak first case may never be reassessed |
| Diagnosis | A verdict needs a score of 0.3+ and a margin of 0.2 (watch tier: 0.4 and 0.3) | Contradictory evidence leads to "inconclusive" |
| Concern | A warning needs a deterioration verdict and 2 independent signal families (or high confidence on an alert) | A single strong family stays at Monitor; inconclusive cases are listed, not queued |

The report descriptions match the code. **Payroll headcount, notes and complaints are evidence, but not alert triggers**: only an "exit or offer" note can open a watch case. That matters below.

## 2. Missed cases (holdout, diagnosis only)

**[M] 213 of 320 declining customers were not warned before onset; 129 of them got no warning at all within the window** (6 months before to 2 months after onset).

| Why there was no warning before onset | Customers | Share of misses |
|---|---:|---:|
| A case opened, but the **cause was not established (inconclusive)** | 115 | 54% |
| No case in the 3 months before onset, although something was observable | 44 | 21% |
| A case opened and read deterioration, but **only one signal family** (Monitor) | 38 | 18% |
| No case, and nothing observable | 16 | 8% |

**By mechanism:**
- **Quiet exits** (S05, S06, S07): mostly *inconclusive*, and S06 often has no case at all.
- **Refinancing** (S04): mostly *nothing observable* or no case.
- **Payroll moves** (S01): mostly *one family only*.
- **Strength:** subtle declines are warned before onset only 26% of the time, against 36–37% for medium and strong.

**Examples (holdout):**
- **S07 silent withdrawal, strong** (`CL-21010`).
  - *Visible before onset:* balance −20%, logins −30%, money in −15%.
  - *What WASHEEJ did:* one case at −1 month on the login drop, verdict inconclusive. The evidence argued against both "shrinking business" (no strain) and "moving away" (no extra transfers).
  - *Result:* never warned.
- **S05 service dissatisfaction, strong** (`CL-21384`).
  - *Visible before onset:* 2+ complaints.
  - *What WASHEEJ did:* a case at −2 read deterioration from failed transactions, but service was the only family.
  - *Result:* Monitor, never warned.
- **S06 price sensitivity, medium** (`CL-21633`).
  - *What WASHEEJ did:* a case at −3 on a balance drop, inconclusive.
  - *What came next:* a **price note arrived afterwards**, but the 3-month suppression meant **no case reassessed it**.

**Could an experienced RM have seen it?**
- My first, uncalibrated count said most could. **That was misleading.** Signs such as "money in −15%" and "failed transactions ×2" appear about as often in healthy customers (§3).
- **[M] With calibrated signs:** 75 of the 214 missed holdout customers had at least one **high-specificity** sign (payroll headcount drop, 2+ complaints, a risk or price note) in the 3 months before onset. For those 75:
  - 45 had a case that came after the sign, and it still wasn't escalated;
  - 17 had a case shortly *before* the sign, which **suppression stopped from being reassessed**;
  - 13 never got a case, because the sign itself doesn't open one.
- **The discovery data shows the same pattern:** of 60, the split is 40 / 11 / 9.
- **[H] So an RM reading the notes and payroll file would plausibly have caught many of these 75.** The other ~140 misses had nothing that distinguishes them from a healthy customer's noise before onset.

## 3. Leading indicators: evidence for and against

**How to read the tables:**
- **Ratio:** the sign's rate in declining customers' last 3 months before onset, against its rate in healthy customers over a fixed 3-month window.
- **Customer-level figures:** each signal evaluated as if it were a warning, using the loop's preregistered windows.
- Discovery first, then confirmation.

### 3a. How specific each observable sign is [M]

| Sign | Declining, pre-onset | Healthy, 3 months | Ratio (discovery / confirmation) |
|---|---:|---:|---:|
| **Payroll headcount −15%** | 27% | 1.0–1.3% | **21× / 27×** |
| **2+ complaints in 90 days** | 5% | 0.1–0.3% | **17× / 45×** |
| Risk or price note | 24–26% | **0%** | infinite, **but a generator artifact** (§4) |
| Card sales −20% | 17–23% | 8–10% | 2.9× / 1.8× |
| Transfers out to own accounts ×2 | 33–34% | 16–18% | 2.1× / 1.9× |
| Logins −30% | 5–7% | 3% | 1.7× / 2.1× |
| Balance −20% | 36–38% | 23–28% | 1.6× / 1.3× |
| Money in −15% | 39% | 30–34% | 1.3× / 1.2× |
| Failed transactions ×2 | 33–35% | 27–28% | 1.3× / 1.2× |
| Two or more signs in a month | 68% | 26–29% | 2.6× / 2.3× |

**[M] The early information sits almost entirely in payroll headcount, complaints and notes.** Volume measures carry little more information before onset than healthy noise does.

### 3b. Hypotheses tested as signals (customer level; discovery / confirmation)

| Hypothesis | Rate before onset | Healthy flagged (24 months) | Verdict |
|---|---:|---:|---|
| Reference: WASHEEJ warning (current) | 30% / 28% | 1.7% / 2.3% | – |
| Reference: money in −20% | 31% / 31% | 69% / 74% | – |
| **H1 diffuse decline** (3+ measures down 10%+) | 45% / 45% | **84% / 88%** | **Rejected:** fires on almost every healthy customer |
| H1b diffuse, mostly non-money | 38% / 31% | 57% / 62% | **Rejected** |
| **H2 volatility rising before volume falls** | 13% / 11% | 46% / 45% | **Rejected.** The generator doesn't change volatility before decline, so this was not testable as a real effect |
| **H3 sustained slide** (3 falls in a row, money −8%) | 24% / 19% | 64% / 65% | **Rejected** |
| **H4 engagement falls before money** | 3% / 3% | 10% / 10% | **Rejected:** rare in decliners |
| H5 service (failed transactions ×2 or 2+ complaints) | 21% / 15% | 43% / 44% | **Rejected as specified** (failed transactions are noise); complaints alone are kept (X2 below) |
| **H6 risk note** (exit or offer) | 16% / 14% | **0% / 0%** | Specific in this benchmark only; **artifact** |
| H6b price note | 15% / 14% | 0% / 0% | Same artifact |
| H8 balance falls before money | 5% / 9% | 18% / 22% | **Rejected** |
| **H9 transaction frequency / average ticket** | 0% / 0% | 0.4% / 0.3% | **Untestable:** count is exactly proportional to amount in the generator |
| H10 transfers out to own accounts ×2 (2%+ of money in) | 30% / 29% | 32% / 38% | **Rejected as a stand-alone signal** |
| C1 diffuse decline plus one leading sign | 17% / 15% | 16% / 17% | **Rejected** |
| C2 sustained slide plus diffuse decline | 18% / 14% | 43% / 44% | **Rejected** |
| Counterparty diversity, payment timing, regularity | – | – | **Untestable:** no payer-level or daily data |

### 3c. The candidate that holds up: one high-specificity sign triggers a REVIEW [M]

| Signal | Rate before onset | Within 90 days | Healthy flagged | Added to the warning tier before onset (customers / new total) | Extra healthy customers |
|---|---:|---:|---:|---:|---:|
| X1 payroll headcount −15% (2+ people) | 25% / 27% | 30% / 34% | 1.6% / 1.7% | +18 / +12 → 37% / 36% | 35 / 30 (all cost-cutting layoffs) |
| X2 2+ complaints in 90 days | 5% / 5% | 5% / 5% | 0.6% / 0.4% | +11 / +7 → 34% / 33% | 17 / 7 |
| X3 risk or price note | 26% / 24% | 34% / 31% | 0% / 0% | +40 / +22 → 46% / 42% | 0 / 0 **(artifact)** |
| **X4 any of X1, X2, X3** | **45% / 44%** | 55% / 54% | **2.2% / 2.1%** | **+60 / +37 → 55% / 51%** | 52 / 37 |
| **X5 X1 or X2 (no notes)** | 30% / 32% | 34% / 38% | 2.2% / 2.1% | **+29 / +19 → 42% / 40%** | 52 / 37 |

- **Lead time:** median 2 months for X1–X4.
- **Mechanisms covered** (X4, before onset):

  | Scenario | Coverage |
  |---|---|
  | Payroll migration (S01) | 96–100% |
  | Payroll move with price pressure (S16) | 100% |
  | Management change (S08) | 88–94% |
  | Price sensitivity (S06) | 94–96% (notes) |
  | Service dissatisfaction (S05) | 42–50% |
  | Collections diversion (S03) | 11–33% |
  | Silent withdrawal (S07) | **0%** |
  | Liquidity leakage (S02) | **0%** |
  | Refinancing (S04) | **0%** |
  | Distress plus leakage (S15) | **0%** |

### 3d. "Unexplained decline" REVIEW: rejected [M]

The loop report's first recommendation was to escalate material declines whose cause can't be established. **The data does not support it.**

**Tested as a REVIEW for confirmed alerts with an inconclusive verdict** (not seasonal, customer-specific, persistent):

| Rule | Healthy reviewed | Declining caught within 90 days |
|---|---:|---:|
| Decline 30%+, 2+ months | 27% / 31% | 22% / 23% |
| Decline 40%+, 3+ months | 6.2% / 7.5% | 8% / 4% |

**Severity alone** (money in versus the customer's own baseline, 2 months in a row):

| Money in at or below | Healthy flagged | Quiet exits caught within 90 days | Declining caught before onset |
|---|---:|---:|---:|
| 50% | 7–10% | 17–29% | 1% |
| 30% | 0.9–1.6% | 0–1.4% | 0% |

**Why:**
- In this benchmark's noise model, a healthy customer regularly has a sustained 30–50% stretch below its own level.
- Quiet exits (S05, S06, S07) shrink every product in proportion, so before onset they look like that noise.
- Within 90 days they often haven't collapsed far enough to be told apart.

**No severity setting gives useful recall at an acceptable review volume.**

## 4. The synthetic benchmark, challenged

| Question | What the generator does | Effect on research |
|---|---|---|
| Healthy customers changing products | Card closures, dormant facilities, facility renewals, channel shift, e-commerce openings | Represented |
| Seasonal changes | Ramadan/Eid, Hajj, school, quarter-end, VAT, Zakat; amplified seasonality | Represented. **No leakage** with the detector, which uses peers and last year, not the generator's formula |
| **Business contraction for legitimate reasons** | **Missing as a healthy case.** Contraction appears only as S09 distress or inside quiet exits | **Leakage by omission:** a REVIEW for sustained decline is never tested against healthy shrinking firms |
| Temporary disruption and recovery | Late government payment, temporary disruption, payer change, supplier change, S14 | Represented |
| Moving one product while staying | Card, terminal and facility events | Partly. No healthy payroll split across two banks |
| **Quiet deterioration** | S05/S06/S07 multiply **every** flow by the same falling factor | **By design this is indistinguishable from proportional shrinkage.** Real quiet exits usually redirect something visible (payers, card settlement, sweeps) |
| **Notes** | Risk and price notes are written **only** for declining customers. Benign mentions are rare and read as neutral | **The notes signal is artificially perfect** (0% healthy) |
| Transaction count | Count = amount / constant | Frequency and regularity hypotheses **untestable** |
| Payroll amount | Headcount × salary | Amount carries no information beyond headcount |
| Counterparties, timing, daily data | Absent | Payer diversity and payment timing **untestable** |
| Volatility | Unchanged by any decline mechanism | Volatility-before-volume **untestable as a real effect** |
| Feeds | Missing months yes; **late** feeds no | Delayed-feed handling untested |
| **Static headcount field** | Maximum payroll headcount **over the whole period, including future months** | Minor leakage. The detector uses it only in evidence text |
| Authorship | Generator, look-alikes, Arabic notes and reader lexicon all written by the same team | Every specificity estimate is optimistic |

**[M] The frozen benchmark and earlier results were not modified.** The two new confirmation datasets come from the unchanged generator with new seeds.

## 5. Data gaps that prevent reliable investigation
1. **No payer-level transactions:** no counterparty diversity, no lost or new payers, no payment-timing regularity.
2. **No daily or weekly data:** lead time is capped by monthly snapshots.
3. **Activity counts are copies of amounts.**
4. **No realistic base rate of risk or price notes among healthy customers.**
5. **No healthy sustained contraction, and no healthy partial move of a product.**
6. **Quiet exits have no observable footprint** beyond proportional shrinkage.
7. **No feed delays.**
8. **No independent, human-written notes or labels.**

## 6. Proposed independent experiments (each with hidden truth, frozen before scoring) [R]

| # | Experiment | Tests | What success looks like |
|---|---|---|---|
| E1 | **Realistic notes:** healthy customers also negotiate prices, mention offers and complain, at stated base rates (for example 5–15% a year). A note pool written by people outside the team | The true specificity of the notes (X3) and the real review volume of X4 | X4 keeps extra pre-onset coverage of at least 10 points at review volume ≤3% |
| E2 | **Healthy contraction and partial product moves** (a shrinking firm without distress; payroll split across banks) | Whether payroll and decline signals separate exits from legitimate shrinkage | Payroll-sign false reviews stay ≤2% |
| E3 | **Payer-level generator** (payers, invoices, payment dates) for a subset | Counterparty-diversity and regularity hypotheses (H9, timing) | A ratio above 3 before onset, against healthy, on unseen seeds |
| E4 | **Quiet exits with a partial footprint** (some payers redirected, card settlement moved, sweeps) next to proportional shrinkage | Whether quiet exits are detectable at all | Pre-onset coverage of quiet exits above 20% at ≤1% extra healthy flags |
| E5 | **Late and duplicated feeds** | That a late feed never looks like a decline | No change in healthy flags |
| E6 | **Blind review by people outside the team** (pack ready in `deliverables/phase_c/blind_review/`) | Whether RMs see what the specific signs see | Agreement between RMs and the specific signs |

## 7. Expected benefits and risks [H]

| Candidate | Expected benefit (this benchmark) | Risks |
|---|---|---|
| **A. REVIEW tier from one high-specificity sign** (payroll headcount drop of 2+ people, 2+ complaints, risk or price note), reported separately from warnings | Before-onset coverage rises from about 29% (warnings) to **51–55%** with notes, **40–42%** without; median lead 2 months; extra review volume about **2% of healthy customers**, mostly cost-cutting layoffs | Note specificity is an artifact (E1). Cost-cutting layoffs look like payroll moves. A REVIEW must never be counted as a warning |
| **B. Reassess when a specific sign appears** (lift suppression for new high-specificity evidence) | Recovers some of the 11–17 misses per set where an earlier case blocked reassessment | More cases per customer. **Not yet measured** |
| **C. Weight evidence by measured specificity** instead of counting families equally (payroll headcount ≈20×, money in ≈1.3×) | Addresses why weak families pair into false warnings and why strong single families stay at Monitor | Ratios come from synthetic data. Needs E1, E2 and real calibration before it can be trusted |
| Rejected: volume, volatility, slide, diffuse-decline and engagement signals; "unexplained decline" REVIEW | – | Would flood RMs (16–88% of healthy customers) |

## 8. Recommended priorities [R]
1. **Run E1 and E2 before any implementation.** They decide whether candidate A survives realistic notes and legitimate shrinkage. This is cheap (a generator extension and new seeds).
2. **If E1 and E2 pass:** implement candidate A as a **separate REVIEW tier**, behind a flag, reported with its own volume. It must not touch warning recall or false-positive figures.
3. **Measure candidate B on dev data.** It is a small change with a clear mechanism.
4. **Plan candidate C** only after E1/E2 and, ideally, real labelled data.
5. **Quiet exits:** don't build more rules on this generator. Build E4 first. On current data they're indistinguishable from noise before onset.
6. **Run the blind review (E6).** It's the only check on all of this that doesn't depend on the team's own assumptions.

## 9. Decision

**Is any candidate sufficiently supported to implement now?**

- **Candidate A (REVIEW from a single high-specificity sign): supported on this benchmark, but not yet enough to implement as a product change.**
  - **For it:** it held on a discovery set and on two datasets generated for this study and never seen before. Before-onset coverage went from 28–30% to 51–55%, at about 2% extra review volume and a 2-month median lead. The payroll and complaint components (without notes) still add 11–12 points.
  - **Against it:** its largest component, notes, owes its 0% healthy rate to the generator, and its false reviews concentrate in one healthy pattern (layoffs).
  - **Decision: implement only after E1 and E2 confirm it**, as a separately reported REVIEW tier.
- **Candidate B (reassess on new specific evidence): plausible but unmeasured.** Measure it on dev data first. It is the cheapest next step.
- **No candidate improves the warning tier itself, and nothing here supports lowering thresholds.**
- **Rejected:** every volume-based leading indicator tested, and the "unexplained decline" REVIEW.

**What must not be claimed:**
- that any of these signals predicts deterioration in real customers;
- that a REVIEW is a warning;
- that the notes signal is as precise as it appears here.

Measured results apply only to this synthetic benchmark.

**Stopping here for approval.** Nothing has been implemented in production code.
