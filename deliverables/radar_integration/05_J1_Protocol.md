# J1: model trigger then investigation. Preregistered protocol

**Data:** SYNTHETIC. Committed before any J1 dataset exists. Authorised by D1 (21 Nov 2026). Branch `integration/corporate-radar`; nothing pushed. **No product code is changed by J1**: everything is offline evaluation under `tools/radar_compare/j1/`.
**Rule:** definitions, datasets, arms and the decision rule below are not changed after any J1 result is seen. One attempt; no retuning of Radar's thresholds or WASHEEJ's rules.

## Question
Does using a supervised model's alert as a trigger, and WASHEEJ's investigation as the judge of what that alert means, keep the model's early detection while removing most of its false alarms (especially seasonal ones)?

## Data
Fresh holdouts from the standard extended generator, never scored: `team_v2x_j1`, `j2`, `j3`, seeds 9101, 9102, 9103, 1,000 customers each, 8% declining, noise moderate, moderate, high, 24 months, no `--stress`. Command: `python -m washeej.sim.team_generator_v2 <name> --seed <seed> --extended [--noise high]`.
**Training data for the model:** pooled `team_v2x_dev1-3` (customers prefixed by dataset, 3,000 customers), converted with the same information policy as the earlier comparison: months not received removed, product close reasons withheld, no text annotations. **Under D1 the training workbook's label sheet carries only `decline_next_90d`, `as_of_month` and the decline-start date: `scenario_id`, `decline_type` and `root_cause` are removed**, so neither the pattern classifier nor the distress track can be trained. The production model is the last walk-forward model Radar trains (labels known at least 3 months before the month scored), used with the thresholds Radar chose on its own validation or cross-validation. **Customer-disjoint, not time-disjoint:** dev and holdout files cover the same calendar months, so the model has seen the calendar shape (including seasonal months) of other customers. This favours the model, especially on seasonal customers, and is stated as a limit.
**Worst case (reported, not part of the rule):** the same scoring with the model trained on Radar's own 2,000-client file (cross-generator).

## Arms (all scored on `j1`+`j2`+`j3` pooled)
| Arm | Definition |
|---|---|
| W | WASHEEJ warning tier (unchanged) |
| WA | WASHEEJ any RM case (unchanged) |
| M | model alert tier, episodes' first month, retention type |
| Mx | M with the cross-generator model |
| **JA (primary)** | each M alert is turned into a WASHEEJ alert at that customer-month (its measures taken from the same baseline breach table the detector uses, trigger measure `inflow_amount`) and investigated with the template agent (no LLM) and the concern rules; **kept open if the concern level is early_warning, high_priority or monitor**; otherwise closed |
| JB | JA, plus alerts whose concern is inconclusive stay open (a human must still look) |
| JAx, JBx | the same with Mx |
If no baseline row exists for that customer-month, the alert cannot be investigated and counts as closed (the number is reported).
Fires counted from 2025-12-01 (the first month every system has at least 13 months of history), as in report 03 Result 2. Declining customers with onset at or before that month stay in the denominator. Customers with unknown onset are excluded for all arms.

## Metrics (same code as report 03: `eval.loop_eval.windows`)
Pre-onset coverage (`pre90`), healthy customers flagged (healthy = S10-S13 and look-alikes L01-L15; S09 distress and S14 recovery reported apart), customer-level precision, median lead among pre-onset catches, per scenario, seasonal (S10) flagged, plus: (a) share of M's seasonal (S10) false alarms that the investigation closes; (b) share of M's pre-onset catches on S03-S07 that JA keeps; (c) share of investigated alerts that end inconclusive; (d) W and WA fires and cases byte-identical to the unchanged engine's (the label-free path is untouched).

## Decision rule (fixed now, applied once to the pooled sets, dev-trained model, arm JA)
Adopt the joint tier as a flagged second trigger only if **all** hold:
1. JA pre-onset coverage is at least M's minus 5 points;
2. JA healthy-flagged is at most half of M's;
3. JA pre-onset coverage is at least W's plus 10 points (the joint tier must add coverage over WASHEEJ's strict tier);
4. JA healthy-flagged is at most 5%;
5. (d) holds.
Rules 3 and 4 tighten the proposal's wording and are added before any data exists. If the rule fails, the model is kept, at most, as a context item without a second trigger, or dropped; the label-free product is unchanged either way.

## Protection
No change to the detector, tools, diagnosis, gate, agent, model or UI. Radar runs in its own environment and data directory. Radar code is not copied into the repository (D4 pending).
