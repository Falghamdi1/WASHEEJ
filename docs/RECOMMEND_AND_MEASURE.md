# Recommend and measure (Phase 5, 17 Nov 2026)

Code: `washeej/workflow.py`. Measurement: `eval/workflow_eval.py`. Tests: `tests/test_workflow.py`. 83 tests pass. Deterministic; no LLM.

## 1. Business priority and weekly budget (F12)
- **Priority = weighted revenue at risk (SAR):** the collections shortfall over the alert window × a verdict weight × a confidence weight × a tier weight.
  - Verdict: deterioration 1.0, contraction 0.7, inconclusive 0.4, seasonal 0.
  - Confidence: high 1.0, medium 0.8, n/a 0.6.
  - Tier: corroborated alert 1.0, watch 0.5.
- **Kept separate on purpose:** priority is a separate number from the anomaly score (statistical magnitude) and the evidence scores (hypothesis support). It answers only "what should this RM look at first?". Raising the anomaly score does not change priority (tested).
- **Weekly budget:** each RM gets a ranked queue with a budget of 5 items a week. Items beyond the budget stay visible but are marked over budget. Seasonal verdicts never enter the queue.
- The weights and the budget are **assumptions** to agree with the bank. A first version used a log scale; it let a SAR 50k deterioration outrank a SAR 500k contraction, so it was replaced with linear SAR.

## 2. Recommendation context
For each investigation the RM sees:
- the playbook action, its steps, and what must never be done;
- the products affected according to the evidence;
- the products the customer has adopted;
- the products it is **eligible for but has not adopted** (from the bank's holding records);
- the status of its financing facilities.

Eligibility is the bank's recorded eligibility only. Any product, pricing or financing discussion still needs the bank's suitability and credit checks. Nothing is offered automatically.

## 3. RM decision log (F13)
- **Decisions:** approve, edit or dismiss. Each needs a reason from a fixed list; a dismissal can be a known seasonal or one-off pattern, a customer already contacted, evidence wrong or stale, a known business reason, or not material.
- **Audit:** each entry records the SHA-256 of the exact report the RM saw, and whether a model or the template wrote it.
- **Storage:** an append-only JSONL file. A later decision on the same alert supersedes the earlier one; nothing is deleted.
- **Tuning signal:** `summary()` gives dismiss rates by verdict and dismissal reasons, the signal a bank would use to re-weight evidence once real outcomes exist.

## 4. Intervention and outcome tracking
- `outcome_after()` compares the weeks after the action with the calendar-aware expected range fitted before the alert.
- Possible results: **recovered** (back within 10% of expected), **stabilised** (shortfall shrank by at least a third), **continued decline**, or **insufficient follow-up** (fewer than 4 weeks).
- This is an observed trajectory, **not proof the action worked**. A single customer has no control group. A causal estimate would need comparable alerted customers with and without the intervention, and enough of them.

## 5. Results: SYNTHETIC dev set (`data/processed/analysis_results/synthetic_workflow_dev.json`)
- **RM workload:** with 8 RMs and 400 customers, the median is 1 queue item per RM per week and the maximum 5. The budget of 5 was never exceeded.
- **8 weeks after an alert, with no intervention** (the simulator models none):

| Scenario | Continued decline | Recovered / stabilised | Insufficient follow-up |
|---|---|---|---|
| contraction | 36 | 0 | 13 |
| migration gradual / abrupt / partial | 69 | 1 | 14 |
| product decline | 25 | 5 | 4 |
| ambiguous mixed | 18 | 0 | 1 |
| operational disruption | 0 | 2 | 0 |
| normal customer (false alert) | 1 | 2 | 2 |

**Reading:**
- Simulated declines keep declining when nothing is done; the simulator models no recovery, so this is a property of the synthetic data, not evidence about real customers. It is the baseline any future intervention would have to beat.
- Temporary disruptions and most false alerts recover. A weekly re-check with `outcome_after` therefore gives the bank a deterministic way to close such alerts. This is not yet automated.

## 6. Not built
- Automatic re-diagnosis after recovery.
- A causal intervention study, which needs real or simulated intervention effects and a comparison group.
- CRM integration.
