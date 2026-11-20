# Detection loop: final report

**Data:** SYNTHETIC. Every figure is from fictional customers made by a generator the team wrote. **None of it is real banking accuracy**, and the 5% declining share is a hypothetical, not an STC Bank figure.
**Branch:** `detection-loop`. Nothing is pushed. Protocol (written before any result): `00_Protocol.md`.

---

## A. Executive summary

- **WASHEEJ is genuinely better at not crying wolf. It did not become better at catching decliners earlier.** Warnings on healthy customers fell from 4.3% to **1.7%** on a holdout nobody had touched, and precision at the warning tier rose from 44.7% to **54.5%**. Recall changed by 1 to 2 points (within noise) and **lead time got slightly shorter**.
- **Two of three iterations were kept.** Iteration 1 was rejected under the rule written beforehand. The original Phase A numbers are reproduced exactly and are not regressed.
- **No recall target was met, and the false-positive target (≤1%) was not met** (1.7%, interval 1.3–2.2%).
- **The simple rules catch more declining customers than WASHEEJ's warning tier**, but only by flagging 66–73% of healthy customers. WASHEEJ's warning tier is about 5 to 6 times more precise.
- **The honest gap:** the quiet exits (S05, S06, S07) are caught late or not at all by the warning tier, while the simple money-in rule sees them.

## B. Original baseline

**Phase A reproduced exactly.** Original code, from its own commit, on the original data: **0 differences in 1,976 result values** (`baseline_reproduced/`). The ablation finding also holds: without Arabic RM notes, recall by onset falls from 49.1% to 33.9%.

**The customer count reconciles.** 1,480 customers = **640 declining** (S01–S08) + **680 healthy** (S10–S13) + **160** that are neither: **S09 financial distress (80) and S14 warning-then-recovery (80)**. Phase A reported those two separately. Nothing was corrected.

**Reconciling "72% within 90 days".** Phase A's 72.3% used a window running through the end of the month three months after onset, longer than 90 days. The preregistered 90-day window (through two months after onset) gives **70.3%** on the same data and code. Phase A's "49% by onset" is the same figure as the new 30-day window (49.1%), because that window runs through the onset month.

**The generator flaw was real and is fixed in the new benchmark.** Phase A's data never closed a product for a healthy customer. The simple rules reach 99–100% by 60–90 days there, which is partly that artifact. The loop's datasets add healthy product closures, renewals, payer changes, payroll-frequency changes, supplier changes, noise, and temporary disruptions.

## C. Iteration history

| # | Weakness | Root cause | Change | Result | Decision |
|---|---|---|---|---|---|
| 1 | 38 of 48 renewed-facility customers wrongly warned (35% of all false warnings) | A facility closure counted as **two** independent signals (financing and products) | Count a closure and its own activity drop once | Tuning data: healthy warned 4.04% → 3.18%, recall unchanged. **Original Phase A seeds: 90-day recall 70.3% → 68.2% (−2.1, limit −2.0)** | **Rejected.** The loss was refinancing (100% → 83%): with only "closed + repaid", a refinancing exit and a renewal look the same. Patch kept in `rejected/` |
| 2 | Same weakness | Nothing in the data told a renewal from an exit | An RM note recording a renewal removes the facility's closure/repayment evidence and adds evidence against a move. General Arabic, negation-aware, 18 tests | Tuning data: healthy warned 4.04% → **2.88%**, renewals 38 → 7, **recall identical in every window and scenario**. Original seeds **identical** | **Kept** |
| 3 | Ordinary customers still produced 28 of 77 false warnings | Warnings rested on tiny numbers: "3 employees → 2", "users 2 → 1", "transfers +SAR 1,050 (2.1%)" | Materiality floors: transfers floor on the increase not the level; payroll drop of at least 2 employees; at least 3 usual users | Tuning data: healthy warned 2.88% → **1.72%**, precision 47.6% → 52.3%, pre-onset 31.3% → 29.6%, 90-day recall 57.5% → 56.7%. Original seeds: 90-day recall 70.3% → **70.8%**, 0 of 204 flagged | **Kept** |

Candidates considered and not tried, with the reason:
- **Escalating "money in collapsed, cause unknown"** would lift quiet-exit recall, but would also flag late-payment and temporary-disruption customers, raising false warnings by about a point. The preregistered rule rejects any rise over 0.2 points.
- **Splitting service evidence into failed transactions and complaints:** the verdict stays inconclusive before onset, so the level would not change.
- **Credit-inquiry notes from another lender:** the generator has no healthy credit inquiries, so any gain would be circular.

All tests pass after each kept iteration.

## D. Final performance table

**Untouched holdout** (`team_v2x_h5001`–`h5004`; generated before iteration 1, scored once with each code version; 4,000 customers: 320 declining, 3,560 healthy, 120 distress/recovery). Warning tier = early warning or high priority. 95% intervals in brackets.

| Metric | Original baseline (Phase A data, original code) | Final (Phase A data) | Pre-loop code (extended holdout) | **Final (extended holdout)** | Target | Achieved? |
|---|---:|---:|---:|---:|---:|---|
| Pre-onset recall (1–3 months before) | 35.3% | 35.0% | 34.7% | **33.1%** (28.2–38.5) | baseline first | baseline set |
| Recall within 30 days | 49.1% | 48.7% | 51.2% | **49.7%** | ≥60% | **No** |
| Recall within 60 days | 63.1% | 63.9% | 57.2% | **55.6%** | ≥70% | **No** |
| Recall within 90 days | 70.3% | 71.4% | 60.6% | **59.7%** (54.2–64.9) | ≥80% | **No** |
| Precision, measured | 78.5% | 78.6% | 44.7% | **54.5%** (49.5–59.3) | report | reported |
| Estimated precision at 5% prevalence (hypothetical) | 100% | 100% | 42.8% | **64.7%** | ≥80%, with the recall and false-positive targets also met | **No** |
| False-positive rate (healthy warned) | 0 of 680 (0%) | 0 of 680 | 152 of 3,560 (4.27%) | **61 of 3,560 (1.71%)** (1.34–2.19) | ≤1% | **No** |
| Median months, first warning to onset (when before) | 2.0 | 2.0 | 2.0 | **1.0** | no regression | **Regressed** on the holdout; unchanged on Phase A data |
| Median months, first visible change to first warning | 2.0 | 2.0 | 3.0 | 3.0 | no regression | Unchanged |

**What the table says:**
- **The false-positive rate more than halved** (152 → 61 healthy customers). It stays above 1% even with the intervals.
- **Without the renewal look-alike, which this loop added and then taught WASHEEJ to handle,** the false-positive rate went from 2.8% to 1.4% (97 → 49 of 3,496), mostly from the materiality floors.
- **Recall slipped by 1 to 2 points,** within the intervals, and **median lead time fell from 2 to 1 month**. Fewer customers were caught 3 or more months early (29 to 26).
- **Phase A data is unchanged** (the calm benchmark the original claims rest on): no regression.
- **Spread across the four holdout datasets:** healthy warned 1.0% to 2.0%; 90-day recall 56% to 66%.

**Other operating points (final, holdout):**

| | Pre-onset | 30 d | 60 d | 90 d | Healthy flagged | Estimated precision at 5% |
|---|---:|---:|---:|---:|---:|---:|
| High priority only | 5.6% | 7.5% | 10.3% | 13.8% | **0.11%** (4 of 3,560) | **86.8%** |
| Warning (early + high) | 33.1% | 49.7% | 55.6% | 59.7% | 1.71% | 64.7% |
| Any RM case (monitor and above) | 54.4% | 69.7% | 74.7% | **78.4%** | 12.2% | 25.4% |

The high-priority tier meets both the false-positive and the estimated-precision targets, but catches only 14% of decliners. The any-case tier comes close on 90-day recall but flags 12% of healthy customers.

**Scenario results, holdout, final warning tier** (recall by 90 days; pre-onset next to it; 24 to 36 declining customers each, so one customer is about 3 points):

| Scenario | By 90 days | Pre-onset | Scenario | By 90 days | Pre-onset |
|---|---:|---:|---|---:|---:|
| S08 management change | 96.9% | 87.5% | S02 liquidity leakage | 69.4% | 44.4% |
| S16 payroll move + price | 95.8% | 66.7% | S03 collections diversion | 52.8% | 30.6% |
| S01 payroll migration | 91.7% | 55.6% | S04 refinancing | 41.7% | 0% |
| S15 distress + leakage | 87.5% | 54.2% | S06 price sensitivity | 34.4% | 0% |
| S05 service dissatisfaction | 25.0% | 6.2% | S07 silent withdrawal | **15.6%** | 0% |

**Healthy customers warned, by kind (final; out of 64 each unless stated):** renewed facility 12 (was 55), cost-cutting layoffs 11 (16), ordinary customers 17 of 2,360 (43), treasury sweep 3 (4), channel shift 3 of 68 (4), resolved complaints 3 (6), everything else 0 to 2.

## E. Comparison against the simple rules (same data, same windows)

Holdout, 90-day recall / healthy customers flagged / measured precision:

| System | 90-day recall | Healthy flagged | Precision |
|---|---:|---:|---:|
| **WASHEEJ warning** | 59.7% | **1.7%** | **54.5%** |
| WASHEEJ any RM case | 78.4% | 12.2% | 33.2% |
| Money in −20% | 75.3% | 70.1% | 9.4% |
| All four rules combined | 89.4% | 73.1% | 10.1% |
| Detector against the previous six months | 80.3% | 66.5% | 10.1% |

**Where WASHEEJ is better**
- **Precision, by a wide margin.** The warning tier is about 5 to 6 times more precise than every simple alternative. The any-case tier flags about 5 times fewer healthy customers than the money-in rule or the plain detector, for about the same recall.
- **Payroll moves and liquidity leakage:** the money-in rule catches only 31% of payroll migrations (S01) and 47% of leakage (S02) by 90 days, against WASHEEJ's 92% and 69% at the warning tier (any-case: 100% for both).
- **On calm data (Phase A):** WASHEEJ's warning tier beats the money-in rule on recall (71.4% against 62.5%) with 0 against 41 healthy customers flagged.

**Where WASHEEJ is worse**
- **Quiet exits (S05, S06, S07):** the money-in rule catches 91%, 94% and 100% by 90 days; WASHEEJ's warning tier 25%, 34% and 16%. In these scenarios money simply falls, and WASHEEJ returns "inconclusive" because the evidence argues against both "shrinking business" and "moving away". The any-case tier recovers S05 (72%) but still not S07 (19%).
- **Overall recall:** all three simple alternatives out-recall the warning tier. They only do so by flagging two out of three healthy customers.
- **Calm Phase A data:** the four rules combined reach 100%. That is the product-closure artifact, not a skill.

**Inconclusive:** collections diversion (S03): the simple rules score higher (100% against 53%) but at the same false-positive cost.

## F. Remaining weaknesses
1. **Quiet exits are missed** (S05/S06/S07). The biggest recall gap, and the money-in rule sees them.
2. **Refinancing (S04) has 0% pre-onset recall** and 42% by 90 days. Nothing before the closure separates it from a renewal except a note.
3. **False-positive rate is 1.7%, still above the 1% target.** Remaining sources: cost-cutting layoffs (11 of 64), ordinary customers (17), renewals without a renewal note (12).
4. **Lead time is short:** a median of 1 month before onset.
5. **Predictive recall is 33%.** Two thirds of decliners get no warning before onset.
6. **Subtle declines** (35–55% moves) are mostly missed by any approach.
7. **The Arabic reader is rule-based and brittle on new phrasing.** The hybrid model reader finds twice as many move notes but doubles false warnings (Phase E).

## G. Recommendations before the mentor presentation
1. **A "sustained unexplained collapse" rule**, designed to clear the 0.2-point false-positive limit, for example by adding evidence that separates late payments and temporary disruptions from permanent exits. It could close much of the S05/S06/S07 gap.
2. **Blind review by people outside the team.** The data, the look-alikes and the Arabic notes were all written by the same people who built the detector. This is the strongest single thing to do for credibility.
3. **A renewal and credit-inquiry reading that doesn't depend on our own phrasing**, tested on healthy customers who really do apply for credit elsewhere.
4. **Present the tiers as a funnel.** High priority (0.1% false alarms, 14% of decliners), warning, then watch list.
5. **Do not present a single headline recall.**

## H. Final decision

**Targets achieved:** none of the numeric targets at the warning tier. The high-priority tier alone meets the false-positive (0.11%) and estimated-precision (86.8%) targets, but at 14% recall.

**Not achieved:** recall within 30, 60 and 90 days (49.7 / 55.6 / 59.7%); false-positive rate ≤1% (1.71%); estimated precision at 5% ≥80% at the same operating point (64.7%). Median lead time regressed from 2 to 1 month on the holdout.

**Reliable?** The measurements are reproducible (Phase A reproduced exactly; holdout scored once with an unchanged code fingerprint; interval widths given). They are reliable **as measurements on this synthetic benchmark**. They are not evidence about real customers: the generator, the look-alikes and the notes were written by the team, and one of the three improvements (renewals) was tested on a scenario this loop created.

**Suitable for the MVP demonstration?** Yes, as a demonstration of a precise, explainable warning layer that separates legitimate changes from deterioration and runs entirely on the machine. **Not** as a demonstration that it predicts attrition.

**Claims that can legitimately be made to the mentor**
- "On a synthetic benchmark with realistic healthy look-alikes, the warning tier flags about 1.7% of healthy customers, against about 70% for simple rules, and about 54% of its warnings are real at an 8% declining share. The false-positive target of 1% is not yet met."
- "The warning tier catches about 60% of synthetic decliners within 90 days of onset, and about a third before onset. The any-case tier catches about 78% but flags 12% of healthy customers."
- "We reproduced our earlier benchmark exactly, found that it flattered us because the data was too calm, and measured honestly after fixing that."
- "Three improvements were tried; one was rejected by a rule we wrote in advance."

**Claims that must not be made:** that WASHEEJ predicts attrition before it happens; that it is better than simple rules at recall; that it meets 80% recall or ≤1% false alarms; that any figure applies to STC Bank customers.
