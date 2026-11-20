# Phase D: detection fixes (plan and acceptance rules)

**Data:** SYNTHETIC. Written before any detection code was changed.

## Why

Two earlier phases found problems in WASHEEJ itself:

| Finding | Source | Size |
|---|---|---|
| Healthy customers get warned once the data is noisy and has benign events | Phase C dev data | 4–7% of non-declining customers get a warning (v1 data: 0%) |
| A real loss of staff at a steady-revenue company is read as a move to another bank | Phase C, look-alike L05 (cost-cutting layoffs) | 23 of 42 warned |
| Money-in evidence pulls some migrations towards "contraction". Removing it raised warnings by onset from 49% to 55% | Phase A ablation, v1 data | +6 points, no extra false alarms |
| Quiet exits and collections diversion are caught late | Phase A and C | S07 16%, S03 34% by onset (v1 data) |
| No ranked score, so a monthly top-K list is only ordered by level | Phase A | Precision@10 62% against 52% for a money-in rule |

## Rules for this phase

1. **Tune on development data only:** `team_v2_dev`, `team_v2_dev_high`. The v1 data (`team_bench_s1001` to `s1010` and `team_gen_*`) is a **regression check**: no fix may lose more than 2 points of recall or add false alarms there.
2. **One change at a time.** Each candidate is run alone, with the 95% interval, against the unchanged code. It is kept only if it helps on both noise regimes and does not hurt the other measures.
3. **No threshold is tuned to the point where it fits the dev seeds.** Changes must have a stated reason, not just a better number.
4. **The four holdout datasets (`team_v2_h3001` to `h3004`) are not used for tuning.** They are the "before" measurement for the unchanged code (Phase C).
5. **Final check on fresh data:** four new datasets, `team_v2_h4001` to `h4004` (seeds 4001 to 4004), generated **before** any scoring of the final code and scored **once**.
6. **Frozen contracts stay:** four outcomes, eight named explanations, the evidence gate, the playbook, the human decides, INCONCLUSIVE is valid, no invented numbers.
7. **Honest reporting:** any fix that costs recall is reported as a trade, with both numbers.

## Candidate fixes (each tested alone)

| # | Candidate | Reason | Risk |
|---|---|---|---|
| D1 | Payroll falls while money in and balance hold steady, and nothing else moves: treat as a smaller workforce, not a move. At most Monitor | L05 false warnings | Hides a real early payroll migration (S01) |
| D2 | Money-in evidence only counts as "contraction" when payments fall with it and payroll or cards are also down | Phase A ablation | Fewer contraction verdicts |
| D3 | Noise-aware gate: a flag needs a fall larger than the customer's own usual spread, in addition to the existing tests | Healthy customers flagged on noisy data | Later warnings for quiet customers |
| D4 | First-year customers: borrow the seasonal pattern from sector peers when there is no same month last year | Seasonal correctly recognised only 43% in year one | Complexity |
| D5 | Lower the level when a customer recovers (two clean months after a warning) | Warned recovery cases (S14) stay open | Hides a slow relapse |
| D6 | A ranked review score (level, breadth, shortfall, confidence) for the monthly top-K list, never shown as a probability | Phase A: top-K only slightly better than the money-in rule | Looks like a probability if mislabelled |

A candidate is dropped, not tuned harder, if it fails rule 2.

## Order of work

1. Finish Phase C (holdout result, notes, commit). Detection code is not touched until then.
2. Error analysis on the dev case tables: which evidence families and rules drive each false warning and each late catch.
3. Run D1 to D6 one at a time on dev; keep the winners.
4. Regression on v1 data. All 150+ tests must still pass.
5. Generate `h4001` to `h4004`, score once, compare with the unchanged code on the same data.
6. Report: what changed, what it cost, and what is still wrong.

## What Phase D will not claim

- Not "more accurate in general". Only: on this generator, with these changes, measured on fresh data.
- Not any real-world precision. The 8% declining share and every noise level are assumptions.
