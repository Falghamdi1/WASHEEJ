# J1 results: model trigger then investigation

**Data:** SYNTHETIC. Three fresh holdouts (`team_v2x_j1`-`j3`, seeds 9101-9103, 1,000 customers each, never scored before): 240 declining customers with known onset, 2,670 healthy (S10-S13, L01-L15), plus S09 distress (60) and S14 recovery (30) reported apart. Protocol: `05_J1_Protocol.md`, committed before any J1 data existed and not changed afterwards. One scoring run; nothing retuned. Scripts: `tools/radar_compare/j1/`. **No product code was changed.** A dry run of the script on the already-seen `team_v2x_n1` was used only to check the mechanics before the J1 data was scored.

## Decision: **the joint tier is not adopted.** It fails three of the five preregistered conditions.
| Condition (arm JA, pooled) | Result | Pass |
|---|---|:-:|
| 1. pre-onset coverage ≥ model alone minus 5 points | 21.2% vs 54.6% | no |
| 2. healthy flagged ≤ half of the model alone | 0.4% vs 0.7% (half is 0.35%) | no |
| 3. pre-onset coverage ≥ WASHEEJ warning tier plus 10 points | 21.2% vs 22.9% | no |
| 4. healthy flagged ≤ 5% | 0.4% | yes |
| 5. label-free path unchanged | alert sets identical on j1, j2, j3 | yes |

## Pooled results
Model trained on pooled `dev1-3` labels (D1 design: only `decline_next_90d`, as-of month and decline-start date; no `scenario_id`, close reasons or text labels; customer-disjoint, so it has seen the same calendar months for other customers). Radar's own evaluation of that training run: PR-AUC 0.37, ROC-AUC 0.90, precision 26% and recall 67% at its alert threshold on its own test months.

| Arm | pre-onset (n=240) | healthy flagged (of 2,670) | precision | median lead |
|---|---:|---:|---:|---:|
| W: WASHEEJ warning tier | 22.9% [18-29] | 1.4% | 0.77 | 1.0 mo |
| WA: WASHEEJ any RM case | 38.8% [33-45] | 10.7% | 0.39 | 2.0 mo |
| **M: model alone (dev-trained)** | **54.6%** [48-61] | **0.7%** | 0.89 | 2.0 mo |
| JA: model, kept if concern is early warning, high priority or monitor | 21.2% [17-27] | 0.4% | 0.85 | 2.0 mo |
| JB: JA plus inconclusive kept open | 53.8% [47-60] | 0.7% | 0.89 | 2.0 mo |
| Mx: model trained on Radar's own file (worst case) | 30.8% [25-37] | 20.0% | 0.19 | 2.0 mo |
| JAx | 11.7% [8-16] | 1.4% | 0.62 | 2.0 mo |
| JBx | 30.8% [25-37] | 19.3% | 0.20 | 2.0 mo |

**Healthy and other customers flagged:** S10 seasonal (78): W 1.3%, M 0.0%, Mx 11.5%, JAx 1.3%. S11 stable (1,770): W 0.2%, M 0.0%, Mx 17.5%, JAx 0.6%. Look-alikes (822): W 4.0%, M 2.2%, Mx 26.2%. S09 distress (60): W 95%, M 0%. S14 recovery (30): W 97%, M 33%.

**Pre-onset by scenario (n 18 to 27 each, about ±20 points):** the model alone covers the quiet exits: S04 59% (W 0%), S06 71% (W 0%), S07 38% (W 0%), S03 56% (W 19%), S02 63% (W 22%); payroll S01 equal at 63%; management change S08 38% vs 46%.

## Preregistered diagnostics
- **(a) Seasonal false alarms closed by the investigation:** not assessable for the dev-trained model, which raised none (0 of 78). For the cross-generator model the investigation cut S10 from 11.5% to 1.3% and all healthy customers from 20.0% to 1.4%.
- **(b) The model's S03-S07 catches kept by JA:** 24% (16 of 68).
- **(c) Investigated model alerts ending inconclusive:** 54% (all 173 were investigable).
- **(d)** the label-free path is unchanged (identical alert sets).

## What this means
1. **The investigation is not a good validator of model alerts.** It was built to explain alerts raised by WASHEEJ's own baseline breaches. A model alert usually has no such breach (nothing has yet moved beyond the customer's own normal range), so the evidence tools find little, and 54% end inconclusive (not tested here: whether the monitor-or-higher ones are mostly cases WASHEEJ would have flagged anyway). Using the investigation as a gate therefore removes the model's quiet-exit catches (S04 59% to 0%, S06 71% to 12%, S07 38% to 0%).
2. **As a false-alarm filter it works on a badly transferred model** (20.0% to 1.4%), but it filters so hard that coverage falls below WASHEEJ alone.
3. **In its best case the model alone is the strongest arm:** 54.6% pre-onset coverage at 0.7% healthy flagged, against 22.9% at 1.4% for WASHEEJ's warning tier. **This best case is flattered by the customer-disjoint split:** the model has seen other customers' labels over the same calendar months, which probably teaches it the seasonal calendar (0 of 78 seasonal customers flagged, against 73% when it trained on only 6 months of a 24-month file in report 03, and 11.5% with the cross-generator model). A time-disjoint test was not possible on 24-month files (Radar needs at least 9 months of history before it can train or score).
4. **So the supported statement is narrow:** with labelled history from the same population and calendar, a supervised signal finds far more of the quiet exits than WASHEEJ's rules; it should be shown beside the investigation, not gated by it, and it should not be relied on where that history does not exist (such as the real 120-customer dataset).

## What I did not change or decide
- The proposal's rule is applied as written. The model is not adopted as a gated second trigger. Whether to show it as an ungated, clearly labelled context item or second trigger is a new decision with a new preregistered test (J1b, below), not a reinterpretation of this result.
- Radar's thresholds and WASHEEJ's rules were not touched.

## Options (your decision)
- **J1b (new preregistration):** model as an *ungated* second trigger whose alert opens a case showing the investigation's reading beside it ("the investigation could not confirm this: n items unavailable"), on fresh data, with a training/scoring split that limits calendar overlap as far as 24-month files allow. Adoption would need a coverage gain over WASHEEJ alone at a stated healthy-flag ceiling.
- **Shelve the model** for this product and demo, keep the label-free core, and spend the time on the UI redesign (D5). The reports and scripts stay as the evidence and as a future "supervised second signal when history exists" path.

## Limits
- Same-team generators; the model's labels are generator labels; 240 declining customers; per-scenario cells 18 to 27.
- Customer-disjoint (not time-disjoint) training favours the model, most on seasonal customers.
- Model alerts are counted at the first month of each episode; investigation uses the template agent (no LLM) and a baseline row built for that customer-month with `inflow_amount` as the trigger.
