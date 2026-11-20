# Phase D results so far (development data only)

**Data:** SYNTHETIC. Every number is on the two development datasets (`team_v2_dev`, `team_v2_dev_high`, 2,000 customers, 8% declining) unless it says "v1 regression". **The holdout datasets were not used.**

**Status:** one fix adopted. Four candidates from the plan are not done, and the fresh four-dataset check is still to come (see the end).

## 1. Where the false warnings come from (`eval/phase_d_analysis.py`)

All 117 false warnings (100 customers) came from one rule: **two independent signal families moving together** (R4: 110; R3: 7). The pairs differ a lot in how often they are right:

| Family pair in a warning | Warnings | Real declines | Healthy | Precision |
|---|---:|---:|---:|---:|
| payroll + interactions | 43 | 31 | 12 | 72% |
| liquidity alone | 35 | 22 | 0 | 100% |
| payroll + products | 10 | 9 | 1 | 90% |
| interactions + liquidity | 21 | 2 | 9 | **18%** |
| engagement + liquidity | 15 | 3 | 10 | **23%** |
| cards + engagement | 11 | 3 | 8 | **27%** |
| cards + money in | 8 | 1 | 7 | **12%** |
| money in + payroll | 4 | 0 | 4 | **0%** |

Other readings:
- **Alert-tier cases are 72% real, watch-tier 42%.**
- **Medium-confidence R4 cases are 41% real.**
- **Evidence behind a typical false warning:** one real-looking signal plus a weak second family (strength 0.12 to 0.25), such as a login dip or an ordinary own transfer.

## 2. Reweighting signal families does not pass (`eval/phase_d_experiments.py`)

Rule 2 of the plan: a change is kept only if it helps on both noise levels without hurting other measures, and loses at most 2 points of recall on the older calm v1 data.

| Variant (warning tier) | Dev: caught by onset | Dev: healthy flagged | Dev: precision | v1 regression: caught by onset |
|---|---:|---:|---:|---:|
| current rules | 45.0% | 5.6% | 38.7% | 49.5% |
| money-in family does not count | 43.8% | 5.0% | 39.7% | 49.5% |
| family needs strength ≥ 0.2 | 44.4% | 5.4% | 38.6% | 49.5% |
| family needs strength ≥ 0.3 | 39.4% | 3.4% | 43.2% | **43.8%** (−5.7) |
| engagement and service count half | 41.9% | 4.3% | 40.4% | **46.9%** (−2.6) |
| money-in off + engagement/service half | 41.9% | 4.0% | 41.3% | 46.9% (−2.6) |

**None qualifies.** They all trade recall for fewer false warnings along the same curve, and the two that do help break the regression limit. The money-in change is too small to matter. Better evidence, not reweighting, is what helps.

## 3. Adopted: two general gaps in the Arabic note reader

1. **A denial after the phrase was not recognised.** "Asked whether they would move payroll to another bank; he denied it" was read as an exit signal. Fixed for denial and no-intention phrases anywhere in the sentence.
2. **Cutting costs was read as fee negotiation.** "Reduces staff to cut costs" matched the fee cue. "Reduce / cut" now counts only next to a fee or price word.

New tests: `tests/test_arabic_phase_d.py`. The 48-phrase validation score is unchanged at 0.958.

**Effect, warning tier, dev, before and after:**

| Dataset | Healthy flagged | Precision | Caught by onset | Caught by +3 months |
|---|---:|---:|---:|---:|
| Moderate noise | 4.4% → **3.0%** | 42.7% → **46.6%** | 42.5% → 41.2% | 57.5% → 55.0% |
| High noise | 6.9% → **4.6%** | 35.3% → **41.2%** | 47.5% → 43.8% | 60.0% → 57.5% |
| Both | 5.6% → **3.8%** | 38.7% → **43.7%** | 45.0% → 42.5% | 58.8% → 56.2% |

- **Any-RM-case tier:** healthy flagged 21.2% → 15.6%, caught by onset 72.5% → 68.8%.
- **v1 regression (calm data, 3 seeds):** unchanged: 49.5% by onset, 71.4% by +3 months, 0 healthy flagged.
- **Cost-cutting look-alikes warned:** 23 → 16. Ordinary customers warned: 38 → 21.

**The recall cost:**
- Silent withdrawal fell from 44% to 25% by onset, and payroll migration from 67% to 61%.
- **Reason:** the generator's "removed a user" notes were only caught because "خفّض الصلاحيات" ("reduced the permissions") was misread as a fee negotiation. That was an accidental signal. A proper "user removed" reading is separate work.

## 4. Not done yet

| Candidate | Status |
|---|---|
| D1 payroll falls while revenue is steady | Not started. After the fix, cost-cutting look-alikes are still warned 16 of 42 times on dev |
| D4 peer seasonality for first-year customers | Not started |
| D5 lower the level after a recovery | Not started |
| D6 ranked review score | Not started |
| **Fresh check:** four new datasets (seeds 4001–4004), generated before the final code is scored, scored once | **Done:** see `03_Fresh_Check_Results.md`. Healthy flagged 4.3% to 2.6%, precision 44% to 49%, caught by onset unchanged |

The fresh check has since confirmed the direction on unseen data (`03_Fresh_Check_Results.md`).
