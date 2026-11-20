# Phase A: benchmark protocol (written before scoring)

**Data:** SYNTHETIC. Nothing here measures real banking accuracy.
**Frozen:** 20 Nov 2026, detection and investigation code at commit `da803da`. No WASHEEJ rule, threshold or weight is changed during Phase A.

## Questions

1. Does WASHEEJ catch declining customers earlier than the simple rules a bank already has?
2. How many false alarms does each approach raise?
3. What would precision be when declining customers are rare?
4. If an RM can review only K cases a month, how many of those reviews are useful?
5. Which evidence families actually matter?
6. Does the local model behave on the team dataset, not only on the older weekly data?
7. Does anything try to leave the machine?

## Datasets

- **10 new datasets.** Seeds 1001 to 1010, made by the unchanged `washeej/sim/team_generator.py`. Each has 148 fictional customers (1,480 in total).
- **Nothing is tuned on them.**
- **Limitation:** they are new samples from the same generator. They test whether results are stable from sample to sample. They do not test realism; that is Phase C.

## Systems compared

| System | Definition |
|---|---|
| WASHEEJ warning | Concern level Early warning or High priority |
| WASHEEJ any RM case | Monitor or above |
| RM rule: money in | Average of the last 3 months at or below 80% of the average of the 6 months before (10% and 30% drops tested for sensitivity) |
| RM rule: balance | The same test on average balance, with a 30% drop |
| RM rule: credit | Days past due of 30 or more, or limit use of 95% or more |
| RM rule: product closed | Any product closed in the month |
| RM rules combined | Any of the four RM rules |
| Detector only | lag12, level6 and level6_sector (CLAUDE.md rule 7) |

- **The RM-rule thresholds are benchmark assumptions, not STC Bank policy.**
- Every rule only looks at data available up to that month.
- Months that were not received are treated as unknown, not as zero.

## Scoring

- **Groups:**
  - declining: S01 to S08;
  - not declining: S10 to S13;
  - S09 (financial distress) and S14 (recovery) are reported separately.
- **Caught by onset:** the first flag between 6 months before onset and the onset month.
  - "+3 months" extends the window to 3 months after onset.
  - Flags earlier than 6 months before onset are counted as noise on that customer, not as early catches.
- **False alarm:** a non-declining customer flagged at any point in the 24 months.
- **Lead:** how many months earlier WASHEEJ flagged than a reference rule, on customers both caught.
- **Prevalence:** in the generated data, about 43% of customers are declining. Precision is re-expressed for 2%, 5% and 10% declining customers, using `TPR·p / (TPR·p + FPR·(1−p))`. These prevalences are illustrative, not measured.
- **Precision@K (top K reviews a month):**
  - Each month, the K highest-ranked new flags count as reviewed.
  - A review is useful when the customer is S01 to S09 and the month falls between 4 months before and 3 months after onset.
  - Portfolios are resampled at 5% prevalence: all non-declining customers from the 10 seeds, plus randomly drawn S01–S09 customers.
  - 200 draws, with K = 5 and K = 10.
- **Ablation:** remove one evidence family at a time, then re-run diagnosis, gate and concern level. Detection is unchanged.
- **Intervals:** Wilson 95% for proportions, plus the lowest and highest value across seeds.

## Tie-out

The harness reproduces the published Phase 3 holdout2 results exactly, before any benchmark seed was scored:
- warning by onset: 0.453;
- non-declining customers warned: 0.0.

Check it with `python -m eval.benchmark tieout team_gen_holdout2`.
