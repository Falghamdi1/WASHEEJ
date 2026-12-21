# J1b: the model as an ungated second trigger. Preregistered protocol

**Data:** SYNTHETIC. Committed before any J1b dataset exists. Follows J1 (`06_J1_Results.md`), where the investigation as a gate failed. **No product code is changed**: offline evaluation only, under `tools/radar_compare/j1b/`. One attempt; definitions and the rule below are not changed after any result is seen.

## Question
If the model's alert is shown beside WASHEEJ's own alerts (a union, no gate), and the investigation's reading is shown next to it, does the combination add real early detection over WASHEEJ alone, without a calendar artefact?

## What J1 left open
J1's best case split by customer only. Dev and holdout files shared the same calendar months, so the model probably learned the seasonal calendar (0 of 78 seasonal customers flagged). J1b removes that overlap.

## Data
- **Fresh test files:** `team_v2x_j4`, `j5`, `j6`, seeds 9104, 9105, 9106, 1,000 customers each, 8% declining, standard extended generator, noise moderate, moderate, high. Never scored.
- **Training files:** `dev1-3`, `n1`, `n2`, `j1`, `j2`, `j3` pooled (8,000 customers, prefixed ids). Same information policy as J1 (months not received removed, close reasons withheld, no text annotations, label sheet with only `as_of_month`, `decline_next_90d`, decline-start date; no `scenario_id`, `decline_type`, `root_cause`).
- **Time-disjoint cut (new):** the training workbook is truncated at 2025-12: snapshots and events up to 2025-12, product close dates after 2025-12 removed, **labels only for as-of months up to 2025-09** (a label for month m is known at m+3). The model therefore never sees a month that is scored. The scoring period is 2026-01 onward, one year after the first Ramadan in the data, as in a real deployment.
- **Worst case (reported, not in the rule):** the model trained on Radar's own 2,000-client file, scored the same way.

## Arms (pooled over `j4`-`j6`)
| Arm | Definition |
|---|---|
| W | WASHEEJ warning tier (unchanged) |
| WA | WASHEEJ any RM case (unchanged) |
| M | model alert tier (time-disjoint trained), first month of each episode, retention type |
| **U** | **W union M** (primary): a customer-month is flagged if either fires |
| UA | WA union M (reference) |
| Mx, Ux | M and U with the cross-generator model (reference) |

## Window and metrics
Fires counted from 2026-01-01. Declining customers with known onset at or after 2026-04-01, so the full 3-month pre-onset window lies inside the scoring period. Healthy = S10-S13 and L01-L15; S09 and S14 reported apart. Same code as report 03 (`eval.loop_eval.windows`): pre-onset coverage, healthy flagged, customer-level precision, median lead, per scenario. Descriptive only: for every model alert that WASHEEJ's own detector did not raise, the investigation's concern level (template agent, same construction as J1), to show what "the investigation's reading beside it" would say.

## Decision rule (fixed now, applied once to the pooled sets)
Adopt the model as an **optional, flagged second trigger** (shown only where same-population labelled history exists) only if all hold:
1. U pre-onset coverage is at least W's plus 15 points;
2. U healthy-flagged is at most 3% and at most W's plus 2 points;
3. M flags at most 5% of seasonal (S10) customers (no calendar artefact once the overlap is removed);
4. M flags at most 3% of the healthy customers that W does not flag (the model is not just adding noise);
5. the label-free path is unchanged (alert sets identical to the unchanged engine).
If the rule fails, the model is not adopted in any form and the label-free product stays as is. If it passes, building it (SignalProvider, card, flag, tests per `04_Integration_Proposal.md`) is a separate decision for the user.

## Protection
No change to the detector, tools, diagnosis, gate, agent, model or UI. Radar runs in its own environment and data directory; no Radar code enters the repository.

## Amendment 1 (written after the training run failed, before any J1b result existed)
**Why:** Radar refused to train on the workbook cut at 2025-12 with labels to 2025-09 ("positives in the training period fewer than 8"). It needs at least 6 labelled months with 9 months of history before it can split train from test, and the cut left 3. Nothing was scored: no J1b metric had been computed for any arm.
**Changes (these replace the numbers above; everything else stands):**
- Training workbook cut: snapshots and events up to **2026-03**, product close dates after 2026-03 removed, labels only for as-of months up to **2025-12** (known by 2026-03).
- Scoring period: fires from **2026-04-01**. Declining customers with onset at or after **2026-07-01** (full 3-month pre-onset window inside the scoring period).
- Because that leaves only about 14 qualifying declining customers per file, the fresh test set grows to six files: `j4`-`j9`, seeds 9104-9109, noise moderate, moderate, high, moderate, moderate, high. Training files unchanged.
- The decision rule, arms, metrics and thresholds are unchanged.
**Power note:** about 85 declining customers pooled, so a 15-point coverage difference has a wide interval (roughly ±10 points); a pass is evidence, not proof.

## Amendment 2 (written after the second training failure, still before any J1b result existed)
**Why:** Radar's shipped pipeline failed again on the cut workbook. Its own train/test split needs more labelled months than a 24-month file leaves after its 9-month history floor, and the split puts only the earliest month in training, where almost no declines have started. The model itself is not the problem: the rows with labels (2025-07 to 2025-12, 8,000 customers) contain many positives.
**Change:** the model is trained by our own script (`tools/radar_compare/j1b/train_signal.py`) that **calls Radar's own modules unchanged** (ingestion, validation, feature matrix, NLP stage, target preparation, the "blend" model class). It fits the blend (LightGBM plus logistic regression) on all labelled, sufficient-history rows (as-of months up to 2025-12), and picks the alert threshold exactly as Radar's fallback does when no validation period exists: out-of-fold predictions from 3-fold cross-validation grouped by customer, threshold = maximum F0.5; watch threshold = maximum F1, capped at 0.7 of the alert threshold. The score for a month uses only data up to that month. This is "Radar's model family trained offline under D1", not Radar's pipeline as shipped. Nothing else changes: data, arms, windows, metrics and the decision rule stand.
