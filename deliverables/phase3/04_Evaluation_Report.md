# 04: Phase 3 evaluation report

**Data:** SYNTHETIC DATA ONLY. Nothing here is real banking accuracy. Real-world performance cannot be measured without real bank data.

**Reproduce:**
- `python -m eval.phase3_eval team_v1 team_gen_dev team_gen_holdout2 --latency`
- `python -m eval.team_eval team_gen_holdout2`, which gives the Stage 2 metrics on the same data.

## Test design

| Dataset | Role |
|---|---|
| team_v1 (approved workbook) | development: the Phase 3 rules were written while looking at it |
| team_gen_dev (seed 11) | development |
| **team_gen_holdout2 (seed 47, 148 new companies)** | **independent**: generated after the design was frozen (20 Nov 2026, 05:47), scored once |

- **No future data.** Detection is walk-forward and the engine only sees delivered records, so no future data or label reaches it.
- **Nothing is trained.** Separation is by customer and by time.
- **Labels joined last.** Hidden labels are joined only after every case has been investigated and assessed.

## Headline: holdout2, Stage 2 against Phase 3 on the same data

| Measure | Stage 2 definition (verdict only, same detection) | **Phase 3 (concern layer)** |
|---|---:|---:|
| Declining companies warned by the onset month | 56% (deterioration verdict) | **45%** (early warning or high priority) |
| … within 3 months after onset | 78% | **72%** |
| … any RM case by onset, Monitor included | – | **70%** |
| Any open case by onset (flag) | 98% | – |
| Non-declining companies wrongly warned | 1.5% (det. or contraction verdict) | **0%** |
| Non-declining companies with an alert-tier case or RM case | 4.4% (alert tier) | 5.9% (any RM case, incl. Monitor) |
| Warning precision (customers) | 98.6% | **100%** |
| Distress (S09) classed as contraction, never a move | 100% | **100%** |
| Median days before end of onset month (when warned in time) | 59 | **59** |
| Median days from first visible change to warning | +61 | **+62** |
| Evidence gate pass / 10-question check pass | 100% / – | **100% / 100%** |

**Verdict: Phase 3 is not "better at everything", and I am not claiming it is.**
- It removed the false warnings (1.5% → 0%) and made every warning explainable by several independent signal families.
- It costs early warnings (56% → 45% by onset). Single-signal cases, such as a payroll-only move, now start as **Monitor** rather than a warning, because one declining metric alone is no longer enough. That is what you asked for, and the trade is visible here.
- Lead time is unchanged. Monthly data still confirms most moves about 2 months after the first visible change.

## By scenario (holdout2)

| Scenario | Warning by onset | Any RM case | Note |
|---|---:|---:|---|
| S01 payroll migration | 75% | 100% | single-family cases start as Monitor |
| S02 liquidity leakage | 62% | 100% | |
| S03 collections diversion | 12% | 100% | warned after the POS drop completes |
| S04 refinancing | 100% | 100% | |
| S05 service dissatisfaction | 0% | 100% | **named operational problem** in 92% of its cases |
| S06 price sensitivity | 0% | 100% | event-led, then a cliff |
| S07 silent withdrawal | 12% | 100% | often reads as contraction early |
| S08 management change | 100% | 100% | |
| S10 seasonal / S11 stable | 0% | 0% / 5% | |
| S12 channel shift | 0% | 12% | 18 cases suppressed as channel migration |
| S13 feed gap | 0% | 12% | |

## Named-explanation accuracy (holdout2)

This is the share of a scenario's cases whose primary explanation matches the scenario.

| Scenario | Expected | Match |
|---|---|---:|
| S01, S02, S03, S04, S08 | moving to another provider | 80–96% |
| S05 | operational problem / moving | 92% |
| S06 / S07 | moving to another provider | 62% / 67% (S07 is often read as contraction) |
| S09 | financial distress | 97% |
| S12 | channel migration | 95% |
| S10 | seasonal | **43%** (first-year dips have no last year to compare against) |
| S13 | incomplete data | 0% (its 1 case came after the gap and was unrelated) |

## Baselines, detection only (holdout2, CLAUDE.md rule 7)

| Baseline | Recall by onset | +3 months | Non-decline flagged |
|---|---:|---:|---:|
| lag12 (same months last year) | 38% | 73% | 6% |
| level6 (own level, no calendar) | 55% | 78% | 6% |
| level6_sector (WASHEEJ primary) | 56% | 75% | **1.5%** |

The simple `level6` baseline gives the highest +3-month recall. The sector-adjusted primary mainly reduces false flags.

## Processing

| Measure | Value |
|---|---|
| Ordinary engine day, p50 | 1.8 ms |
| Snapshot day, maximum | 3.6 s |
| Full 24-month replay | 42 s |
| Investigation + assessment per case, median | 67 ms |

## Limitations

- **Self-built test data.** The generated data was written alongside the detector, so the holdout tests the logic, not real behaviour.
- **Few companies per scenario.** With 6–8 per scenario, one company moves a rate by 12–17 points.
- **Monthly data limits lead time.** Monthly snapshots cannot show weekly or daily early signs. Payer-level and settlement data would be needed.
- **Arabic labels are not independent.** Arabic results (rules 0.96 after fixes, blind 0.69; qwen3:8b 0.77) rest on labels written by the build.
- **No ranked risk score.** No calibrated probabilities are produced, so PR-AUC and Precision@K are not reported.
