# Program Phase 8a, step 2: why each weak spot happens

**All data are SYNTHETIC.** 29 Nov 2026, branch `p8-agent`. Protocol: `25_Phase8_Protocol.md` section 7, step 2.
Development data only. No file under `washeej/` changes.

## 1. What counts as a usable signal (written and committed before any breakdown was looked at)

A signal is a condition on **public data up to the alert's month** (one measure and a threshold, or two together).
It is tested by assuming the verdict changes on exactly the cases it matches, on development data, "after" unit unless
said otherwise. A part has a usable signal only if one condition meets **all** of its lines:

| Part | Must reach | Without |
|---|---|---|
| A (deterioration to not deterioration) | pooled renewal, restructuring, treasury falls by at least 10 points | any of P03, P04, P05 losing more than 5 points of deterioration; pooled decliners losing more than 2; P12 losing more than 5 |
| B (to contraction) | distress contraction rises by at least 15 points | more than 0.5 points added on healthy customers without a contraction pattern or on healthy and recovery cases reaching an RM; any distress case moved to deterioration; P12 losing more than 5 |
| C (to deterioration and single-product) | P04-P06 share rises by at least 15 points | wider declines losing more than 5 points of correct scope; other healthy and recovery deterioration rising more than 2; healthy and recovery reaching an RM rising more than 0.5 |

The guardrails are read on both units, as in the protocol. Thresholds are searched on development data, so a condition
found here is in-sample: each dataset is also reported on its own, and a condition chosen on two datasets is measured
on the third. This section only decides whether step 3 is worth doing for a part; the pass rules are unchanged.

## 2. Method

Reproduce: `python -m eval.p8_step2`, then `p8_step2_signal`, then `p8_step2_null`. Evidence items and public measures
for 4,287 development unit cases; hidden labels select and score cases and are not measures. Conditions are one or two
thresholds (at quantiles of each measure) on the measures in `eval/p8_step2.py`, evidence-item strengths, the alert's
trigger and its tier. "Not found" means not found by this search.

The shuffled-data comparison (`p8_step2_null`, 20 shuffles) **was added after the first search**, because a two-threshold
search over a few thousand atoms can meet a bar by chance.

## 3. Part A: renewal, restructuring, treasury read as deterioration (147/347)

**Why:**
| Pattern | Called deterioration | Evidence behind it | Against its twin |
|---|---:|---|---|
| Renewal | 61/129 | Facility closed (WCF) plus early repayment | None of the 61 had a recognised renewal note by the alert date (cases with a note within 120 days: 0 deterioration of 60). 13 get a note only after the alert's month (median 7 days after), 44 never |
| Restructuring | 48/131 | Payroll headcount fall, on a payroll trigger | P04 shows the same items; payroll, headcount, money in and balance overlap |
| Treasury | 38/87 | Transfers to own accounts at other banks | P03 has the same item with a larger rise (median 7.5 times against 4.5), overlapping |

**Signal (bar: 10 points):**
- By the definition of section 1 the pooled bar **is met in-sample**: `last month's payroll at least -2.1% of usual AND
  outflow at most 1.08 times inflow`, 11.2 points. Shuffled data reached at most 9.8 (0 of 20 reached 10).
- It does not hold up. Chosen on two datasets and measured on the third, **all three break a limit** (P05 each time; the
  group has 23 cases, so one case is 4.3 points of a 5-point limit). It also has no plain reading as a reason.
- Against its own twin only: restructuring has no condition that holds out of dataset; treasury has weak, unstable ones.
- The one plain signal found: a **replacement facility opened in the last 6 months**. It matches 10 of the 61 renewal
  deterioration cases and no other deterioration case of any group: 2.9 of the 10 points needed.

## 4. Part B: distress recognition (contraction 25/58)

**Why:** 31 are inconclusive, with a mean contraction score of 0.05. They carry almost no strain sign:

| Sign | All distress | Inconclusive distress | Healthy (first case) |
|---|---:|---:|---:|
| Days past due above 0, last 3 months | 36% | 0% | 0.2% |
| Credit use up by 0.15 or more | 28% | 0% | 0% |
| Credit use up by 0.05 or more | 43% | 13% | 4.3% |
| Distress message, 120 days | 29% | 10% | 0.8% |
| Money in down 20% or more | 62% | 65% | 36% |

**Signal (bar: 15 points with almost no healthy case):** none. Best within limits 6.9 points in-sample, 0 on every
held-out dataset. **Part B stops** (`25` section 7).

## 5. Part C: single-product declines (23/79)

**Why: two separate failures.**

| Pathway | Cases | No deterioration verdict (all inconclusive) | Deterioration, wrong scope |
|---|---:|---:|---:|
| P04 payroll | 35 | 14 | 21 |
| P05 facility | 23 | 8 | 4 |
| P06 POS | 21 | 9 | 0 |

`diagnose._scope` returns single-product only for a product-dormancy trigger or POS evidence. There is no payroll branch,
and a facility case raised on balance misses it too.

**Signal (bar: 15 points):**
- **Scope only: found and stable.** `digital logins last month not down more than 27% AND transfers to own accounts at
  most 1.86 times usual` (no relationship-wide sign): 31.6 points in-sample; 35, 27 and 33 on the held-out dataset, all
  within the wider-decline limit. Shuffled data reached at most 19 (it often reaches 15 by chance, so the size and the
  stability matter, not the in-sample pass).
- Changing scope alone leaves every verdict and concern level unchanged (`concern.assess` does not read scope), so
  guardrails 1 to 7 cannot move. It **does** change the report wording and the recommended action (PB-DET-01 to
  PB-DET-02), so a wider decline wrongly marked single-product gets the narrower action.
- Wrong-scope cases are 25, so a perfect scope rule gives at most 48/79 (61%) against the 44% needed.
- Changing the inconclusive verdicts as well met the bar in-sample but not on all three held-out datasets. Not needed.
- `_scope` is shared with the weekly path; the rule has to be switch-gated and checked there.

## 6. Outcome

| Part | Usable signal | Step 3 |
|---|---|---|
| A | Met in-sample only; fragile | Your decision |
| B | None | Stops |
| C (scope) | Yes | Proceeds |

Recommendation for A: in step 3 try plain rules on development data only (replacement facility; any other rule that can
be stated as a reason). If together they do not reach 10 points within the limits, drop A before the freeze. The
data-mined condition of section 3 should not become a rule.
