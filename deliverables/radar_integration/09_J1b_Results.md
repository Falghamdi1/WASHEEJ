# J1b results: the model as an ungated second trigger

**Data:** SYNTHETIC. Six fresh holdouts (`team_v2x_j4`-`j9`, seeds 9104-9109, 1,000 customers each, never scored before). Protocol `08_J1b_Protocol.md` with its two amendments, all committed before any result existed. One scoring run, nothing retuned. Scripts in `tools/radar_compare/j1b/`; raw output in `09_J1b_output.txt` (its header line still says "j4-j6, from 2026-01"; the code ran fires from 2026-04 and onsets from 2026-07, and the script text is fixed). No product code was changed.

## Decision: **the model is not adopted in any form.** The rule fails 3 of 5 conditions.
| Condition | Result | Pass |
|---|---|:-:|
| 1. U (WASHEEJ warning tier ∪ model) pre-onset coverage ≥ W plus 15 points | 80.4% vs 27.5% | yes |
| 2. U healthy flagged ≤ 3% and ≤ W plus 2 points | 4.6% vs 1.1% | no |
| 3. model flags ≤ 5% of seasonal (S10) customers | **83.3%** | no |
| 4. model flags ≤ 3% of the healthy customers WASHEEJ does not flag | 3.5% | no |
| 5. label-free path unchanged | alert sets identical on all six files | yes |

## Results (pooled; 51 declining customers with onset from 2026-07, 5,340 healthy; fires from 2026-04)
| Arm | pre-onset coverage | healthy flagged | precision | median lead |
|---|---:|---:|---:|---:|
| W: WASHEEJ warning tier | 27.5% [17-41] | 1.1% | 0.29 | 1.5 mo |
| WA: WASHEEJ any RM case | 52.9% [40-66] | 7.9% | 0.08 | 2.0 mo |
| M: model alone, time-disjoint | 76.5% [63-86] | 3.7% | 0.18 | 2.0 mo |
| **U: W ∪ M** | **80.4%** [68-89] | 4.6% | 0.16 | 2.0 mo |
| UA: WA ∪ M | 84.3% | 10.5% | 0.08 | 2.0 mo |
| Mx: cross-generator model (worst case) | 45.1% | 13.1% | 0.04 | 2.0 mo |
| Ux | 54.9% | 13.8% | 0.05 | 2.0 mo |

Precision is low for every arm because the denominators differ from earlier reports (few declining customers in this window against many healthy ones); compare rows only.

**Healthy and other customers flagged:** S10 seasonal (156): W 1.9%, any RM 8.3%, **model 83.3%**, cross-generator model 10.9%. S11 stable (3,540): W 0.3%, model 0.1%, cross-generator 11.7%. Look-alikes (1,644): W 3.0%, model 3.8%. S09 distress (120): W 96.7%, model 3.3%. S14 recovery (60): W 48.3%, model 8.3%.
**Pre-onset by scenario (n 1 to 10, too small to read individually):** the model covers the quiet exits again (S04 83% vs 0%, S06 100% vs 0%, S07 60% vs 0%).
**Descriptive:** of 220 model alerts that WASHEEJ's own detector had not raised, the investigation read 131 as inconclusive, 56 as contextual change, 30 as monitor and 3 as early warning.

## What this means
1. **J1's best case was an artefact.** With the calendar overlap removed (the model never saw a scored month), the model flags 83% of seasonal customers, against 0% in J1. Excluding seasonal customers its false-alarm rate on healthy customers is about 1.3% (65 of roughly 5,180), so the seasonal failure accounts for most of its false alarms.
2. **The detection gain is real in this setup:** 76.5% pre-onset coverage for the model alone, 80.4% for the union, against 27.5% for WASHEEJ's warning tier. It is the quiet exits again.
3. **The cost is seasonal false alarms, which is the one thing WASHEEJ is built to avoid.** A product that sends relationship managers on 83% of its seasonal customers would be worse than the one it adds to.
4. **The preregistered rule forbids adoption**, and I applied it as written. I did not rerun, retune, or relax a condition.

## Deviations (recorded before any result existed)
- Radar's shipped pipeline could not train on the cut workbooks (it needs more labelled months than 24-month files leave). Amendment 1 moved the cut (training data to 2026-03, labels to 2025-12, scoring from 2026-04, onsets from 2026-07) and grew the test set to six files. Amendment 2 replaced the shipped training step with our own script that calls Radar's modules unchanged and uses Radar's cross-validation threshold rule. This is Radar's model family under D1, not Radar's pipeline as shipped.
- Even with six files only 51 declining customers qualify (the power note estimated about 85), so coverage intervals are wide.

## Not tested (ideas, not results)
A joint tier that closes a model alert only when the investigation's *seasonal* check says so, leaving everything else open, might remove most of the seasonal false alarms without the J1 coverage loss. Nothing here tests it. It would need its own preregistration and fresh data, and I do not recommend running it for the hackathon: the label-free core is already stable, and the supervised signal needs labelled same-population history that the real 120-customer dataset does not have.

## Limits
- Same-team generators; labels are generator labels; 51 declining customers; per-scenario cells 1 to 10.
- The seasonal result depends on this generator's seasonal customers, which are built to dip at the calendar's strong months.
- The model was trained on 6 labelled months (2025-07 to 2025-12); a longer history could change it.
