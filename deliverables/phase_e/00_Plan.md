# Phase E: local AI where it pays (plan and rules)

**Data:** SYNTHETIC. Written before any model work in this phase.

## What Phases A and C showed

| Finding | Source |
|---|---|
| Reading Arabic RM notes is the most valuable evidence: removing it cut warnings by onset from 49% to 34% | Phase A ablation |
| The rule-based reader still misreads some benign notes (denials, cost cutting): the cause of part of the false warnings | Phase D analysis |
| qwen3:8b beat the rules on blind Arabic intent (0.77 against 0.69), but only on 48 phrases | Stage 2 |
| qwen3:8b passes the evidence gate in 78% of cases on team data, and only 1 of 3 in Arabic. The rule-based report passes 100% | Phase A |
| "No data leaves the machine" is shown by design and by tests, but nothing in the running product shows it | Phase A |

So the model's job is **reading Arabic notes**, not analysing. Report writing stays on the fixed template by default.

## Work and rules

| # | Work | Rule |
|---|---|---|
| E1 | **Runtime check.** An optional guard that blocks and counts any non-local connection, and a "Where this runs" page: model, weights fingerprint, endpoint, blocked-connection count | Shows only what is measured at runtime. No compliance wording |
| E2 | **Hybrid note reader.** Rules first; the local model reads only notes the rules cannot place; rules are the fallback when the model is off or fails | Judged on (a) the 48-phrase set, (b) a new set of composed notes, (c) the detection result on dev data. Adopted only if (c) improves and (a) does not fall |
| E3 | **Fresh blind-label set** for teammates, so the next comparison is not scored on phrases we wrote | Delivered as a pack. Scoring waits for people |
| E4 | **Report-writing fixes** for the 4 blocked drafts (no identifier digits, evidence IDs only, one Arabic example) | Prompts tuned on dev cases, measured on new cases from a different dataset. The gate is never loosened |
| E5 | **Network-off demo**: the whole flow with every outside connection blocked, local model included | Runs and prints a pass or fail |

## Not in scope

- No cloud model, no API key, no telemetry.
- The model never produces a number. The evidence gate stays as it is.
- No claim of legal compliance. The wording is "built to run inside the bank's environment".
- No change to the four outcomes, the eight explanations, the playbook, or "the human decides".

## Order

1. E1 and the UI panel (no model needed).
2. Wait for Phase D's measurement to finish. The model shares memory with the benchmark, and running both together failed earlier.
3. E2, then E4, then E5.
