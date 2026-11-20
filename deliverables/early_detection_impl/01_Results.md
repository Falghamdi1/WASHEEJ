# Early detection, candidates A and B: results

**Data:** SYNTHETIC. Every figure is from fictional customers made by a generator the team wrote, including the new stress data. Nothing here measures performance on STC Bank customers. Protocol (committed before any new dataset existed): `00_Protocol.md`. Branch `early-detection-impl`; nothing is pushed.

## Decision

| Candidate | Result | What was done |
|---|---|---|
| **A. REVIEW tier from one high-specificity sign** | **Failed the preregistered test. Not built.** | No variant passes E1 and E2 on the stress confirmation sets |
| **B. Reassess inside the suppression window on a new specific sign** | **Rejected by the preregistered rule** (one of five conditions failed) | Reverted. The patch is kept in `rejected/B_reassess_on_specific.patch` |
| Production code | **Unchanged.** The only change under `washeej/` is the opt-in `--stress` flag in the simulator (`washeej/sim/team_generator_v2.py`); the detector, diagnosis, gate, agent, model and UI files are identical to `localization` | Nothing in the product changed |

Both outcomes are negative. The product stays as it was, which is the honest result of the test the research report asked for.

## What was built (evaluation assets only)
- **Generator flag `--stress`** (default off; the default output is byte-identical, tested). **E1:** customers that are not declining write price, offer, payroll-transfer and complaint notes at stated base rates (12%, 5%, 2.4%, 14%, and clusters of two complaints 6% a year), using the same texts as the declining customers. **E2:** two new healthy look-alikes, **L16** a shrinking business without distress and **L17** payroll split across banks.
- **Seven new datasets, 1,000 customers each:** stress development `team_v2s_dev1`, `dev2`; stress confirmation `team_v2s_c1`-`c3`; standard `team_v2x_n1`, `n2` (generated for B's confirmation; **never scored**, because B was rejected first).
- `eval/early_signs.py` (the three signs, walk-forward), `eval/impl_early.py` (scoring harness), `tests/test_generator_stress.py`, `tests/test_review.py`.

## Reproduction check (before the new data)
The research scripts did not save the exact sign definitions, so they were reconstructed (`00_Protocol.md`) and checked on the research datasets (discovery 240 declining / 2,670 healthy; confirmation 160 / 1,780):

| Sign | Research (discovery / confirmation) | Reconstructed |
|---|---|---|
| X4 pre-onset coverage, alone | 45% / 44% | 42.1% / 41.9% |
| X4 healthy customers flagged | 2.2% / 2.1% | 2.1% / 2.1% |
| X1 payroll headcount | 25% / 27% | **20.8%** / 25.0% |
| X2 complaints | 5% / 5% | 4.6% / 5.0% |
| X3 risk or price note | 26% / 24% | 26.3% / 23.8% |

X4 and X2 and X3 agree within 3 points. **X1 on discovery is 4 points lower than the research reported** (slightly outside the 3-point tolerance), so the research's X1 may have been defined a little more loosely. The reconstructed definitions are the ones used.

## A. E1 and E2 on the stress confirmation sets (scored once; 240 declining, 2,589 healthy, L17 81 and distress/recovery 90 reported apart)

Warning tier on this data: pre-onset coverage **29.6%** (71 of 240), healthy customers flagged **3.2%** (84 of 2,589). (This is higher than the 1.7% on the earlier holdout; the healthy mix also differs, so treat it as indicative: realistic base-rate notes and healthy contraction appear to make the existing warning tier less clean too.)

| Variant | Extra pre-onset coverage (needs ≥ 10 pts) | Review volume (needs ≤ 3%; per set) | Payroll-sign false reviews (needs ≤ 2%) | Passes |
|---|---:|---:|---:|---|
| **X4** any of X1, X2, X3 (the research candidate) | **+20.0** | **27.4%** (28.4 / 27.2 / 26.5) | 3.0% | **No** (volume, E2) |
| **X5** X1 or X2, no notes | +7.9 | 6.4% | 3.0% | **No** (coverage, volume, E2) |
| **X1** payroll headcount alone | +5.0 | 2.4% | 3.0% | **No** (coverage, E2) |
| X2 complaints alone (reference) | +2.9 | 4.0% | n/a | not selectable |
| X3 notes alone (reference) | +14.2 | 22.6% | n/a | not selectable |

**Why each fails**
- **E1 (realistic notes) breaks the notes sign.** With base rates of 5 to 15% a year, X3 flags 22.6% of healthy customers, and X4 flags **452 of the 1,770 stable customers** (about 26%). On the old generator X3 had a 0% healthy rate only because notes were written for declining customers alone. The research report's warning was right.
- **E2 (healthy contraction) breaks the payroll sign.** Every one of the 63 healthy customers that X1 flags (and the warning tier does not) is a **shrinking business without distress (L16, 36)** or a **cost-cutting layoff (L05, 27)**. A headcount drop does not tell an exit from a legitimate shrink.
- **X1's extra coverage is small once the warning tier is counted:** most payroll moves (S01 74%, S08 100%, S16 72%) are already warned, so X1 adds 5 points, not the 7 to 12 the research saw.
- **Sensitivity (L17, payroll split, counted as healthy):** X1 would flag 85% of L17 by construction and the payroll false-review rate would be 4.2%.
- **Development sets agree:** on `team_v2s_dev1/2` X4 volume was 26.4%, X5 7.0%, X1 2.5% with +11.2 points; the confirmation set's +5.0 shows the spread between sets.

**By scenario (pre-onset coverage of the sign alone):** X1 and X5 cover payroll migration (74%), management change (100%) and payroll-plus-price (72%) and nothing else; X5 adds service dissatisfaction (38%). **Silent withdrawal, liquidity leakage, refinancing, distress-plus-leakage and collections diversion: 0%** for X1/X5. These signs do not help the quiet exits, which was the main gap.

## B. Reassessment inside the suppression window (development, then the preregistered rule)
The change allows a candidate month inside the 3-month window when a sign appears that was not present at the last alert. The extra alert does not restart the clock, so B only adds alerts (tested). Warning tier, B off to B on:

| Set | pre-onset | within 90 days | healthy customers flagged | Rule |
|---|---:|---:|---:|---|
| **Tuning** `v2x_dev1`-`dev3` (240 declining, 2,670 healthy) | 29.6% → **32.1%** (+2.5) | 56.7% → 57.5% (+0.8) | 46 → 46 (**1.72%, unchanged**) | 1 and 2: pass |
| **Phase A regression** `bench_s1001`-`s1003` | 35.4% → 35.4% | 70.8% → **81.3%** (+10.4) | 0 → 0 | 3: pass |
| **Stress development** `v2s_dev1`, `dev2` (160 declining, 1,726 healthy) | 22.5% → 24.4% (+1.9) | 53.1% → 55.6% (+2.5) | 60 → **67 (3.48% → 3.88%, +0.4 points)** | **4: FAIL (limit +0.2)** |

**Decision: rejected.** Rules 1 to 3 pass, rule 4 (the false-positive guard on the realistic-notes data) fails by 0.2 points, and the protocol needs all five. The mechanism is the one the research named as B's risk: with realistic notes a new "specific" sign appears in healthy customers too, so more cases are opened per customer.
- It was **not** retried with a different threshold or sign set (the protocol allows one attempt).
- The confirmation sets (`n1`, `n2`, `c1`-`c3`) were **not** scored for B, so they stay untouched for any new, separately preregistered idea.
- A fair next idea is B restricted to payroll and complaints (no notes). It would need its own preregistration and fresh data, because the stress development sets have now been looked at.

## What this means
1. **Nothing changes in the product or the mentor demo.** The warning tier's honest numbers are as before (1.7% healthy flagged, about 60% within 90 days, 33% before onset on the loop's holdout).
2. **A cheap early signal from notes or payroll does not survive realistic noise** in this benchmark. The notes artifact is confirmed, and a headcount drop is not separable from a legitimate shrink.
3. **The quiet exits remain unreachable with monthly aggregates and these signs.** This agrees with the research report: more rules on this generator are not the answer.
4. **The most valuable next steps are the ones that don't depend on our own assumptions:** the blind review by outside people (E6), independent Arabic notes, and payer-level or timestamped data (E3, E4).

## Limits
- The new notes and look-alikes were written by the same team as the detector, with base rates we chose (5 to 15% a year). A different base rate, or notes written by others, could move the result. The conclusion is that A is **not robust to these stated assumptions**, not that no early signal exists in real data.
- L17 is a judgement call, reported apart; the result does not depend on it (all variants fail without it).
- Confirmation is 3 datasets (240 declining); intervals are wide (the warning tier's pre-onset coverage is 29.6%, 24.2 to 35.6%).
- The X1 reconstruction differs from the research on one set (see the check above).

## Reproduce
```
python -m washeej.sim.team_generator_v2 team_v2s_c1 --seed 8501 --extended --stress      # c2: 8502, c3: 8503 --noise high
python -m eval.impl_early signs <datasets>; python -m eval.impl_early cases <datasets>
python -m eval.impl_early review --groups v2s --datasets team_v2s_c1 team_v2s_c2 team_v2s_c3 --tag stress_confirmation
```
Results: `data/processed/analysis_results/early_impl/` (`review_*.json`, `b_*.json`).
