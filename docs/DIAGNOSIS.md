# Diagnosis, evidence tools, playbook and evidence gate (Phase 3, 17 Nov 2026)

Code: `washeej/context.py`, `washeej/tools.py`, `washeej/diagnose.py`, `washeej/playbook.py`, `washeej/report.py`, `washeej/gate.py`, `eval/diagnosis_eval.py`. Tests: `tests/test_diagnosis_gate.py`, `tests/test_end_to_end.py`. 56 tests pass.

## 1. Flow
```
alert -> 7 deterministic evidence tools -> evidence items {hypothesis, for/against, strength, values, text}
      -> diagnosis (score, tau/delta) -> verdict | INCONCLUSIVE, scope, persistence, missing evidence
      -> report (template now; LLM in phase 4) -> evidence gate -> RM (human decides)
```
The diagnosis is deterministic. The report writer explains it but cannot change the verdict: the gate rejects any report whose verdict or confidence differs from the diagnosis.

## 2. Evidence tools
| Tool | What it measures | Supports / contradicts |
|---|---|---|
| `baseline_calendar_check` | triggering measure vs the calendar-aware expected range and vs same-week-last-year; Hijri events in the window | seasonal for/against |
| `inflow_outflow_compare` | money in vs operating payments. A likelihood ratio between "payments fell with collections" and "payments unchanged", using the customer's own historical variability of 8-week payment totals. Also payroll amount | contraction vs deterioration |
| `transfer_destination_check` | weekly transfers to the customer's own accounts at other banks vs prior-year average | deterioration |
| `counterparty_check` | recurring payers absent in the last 4 weeks, and the change from payers who still pay | deterioration (payers lost) / contraction (payers paying less) |
| `product_usage_check` | payroll stopped, POS-only decline, working-capital facility closed early or drawn, trade finance stopped | deterioration / contraction |
| `sector_compare` | customer vs sector-peer median change against expected | seasonal for/against |
| `persistence_check` | weeks below band; whether the last two weeks recovered | temporary vs persistent |

A tool that errors or lacks data returns an item marked `available=False`, which becomes listed missing evidence. One failing tool never stops an investigation (tested).

## 3. Decision rule
- **Score per hypothesis:** score(h) = clip(Σ strength for − Σ strength against, 0, 1). Scores are evidence balances, not probabilities.
- **Corroborated alerts** (both baselines fired): verdict if the top score ≥ 0.3 and leads the next by ≥ 0.2.
- **Watch-tier alerts** (one baseline fired): verdict needs ≥ 0.4 and a lead of ≥ 0.3.
- Otherwise the answer is **INCONCLUSIVE**.
- **Confidence:** high if the lead is ≥ 0.4, medium otherwise.
- **Scope:** single product, several products, or relationship-wide.
- **Persistence:** persistent, temporary, or unknown.
- **Tuning:** the thresholds and strength mappings were set on the SYNTHETIC dev set (grid: scale 0.8–1.2, τ 0.3–0.6, δ 0.15–0.4). The documented start values were τ 0.6, δ 0.2.

## 4. Playbook (`washeej/playbook.py`)
| ID | Verdict | Action |
|---|---|---|
| PB-SEA-01 | seasonal | close; re-check after the event |
| PB-CON-01 | contraction | business-health check-in; request financials; inform credit; not a retention case |
| PB-DET-01 | deterioration, relationship-wide | RM review call; check service, pricing and package fit internally first |
| PB-DET-02 | deterioration, single product | product-level service review; eligibility check before any alternative |
| PB-INC-01 | inconclusive | watch list; collect missing evidence; re-run next week |

Every action forbids automatic customer contact, and forbids offering discounts, waivers or financing without an eligibility check.

## 5. Evidence gate (`washeej/gate.py`)
Blocks a report when:
1. A number or date in the headline or a statement is not found in the cited evidence.
2. A fact cites no evidence, or cites evidence that does not exist.
3. Its verdict or confidence differs from the deterministic diagnosis, or the diagnosis breaks the τ/δ rule.
4. The action is not in the playbook for that verdict.
5. It contains raw identifiers (account, transaction or counterparty IDs, IBANs).
6. It makes a forbidden claim ("competitor", "confirmed attrition", "probability"…), or a fact says money goes to another bank without citing transfer-destination evidence.
7. It belongs to another customer, or the synthetic-data or human-review flag is cleared.

A blocked report is replaced by an INCONCLUSIVE report, and the failures are logged. Tests cover each block.

The gate also caught two real problems during development:
- My own tool texts said "another bank" without transfer evidence.
- The calendar and sector tools gave "seasonal" credit on product-dormancy alerts where collections had not dropped.

## 6. Results: SYNTHETIC dev set, first alert per customer (tuned on this set)
Output: `data/processed/analysis_results/synthetic_diagnosis_dev.txt`. Template reports, gate pass rate 100%.

**Corroborated alerts (n = 113):** 64.6% correct, 67% of true positives right.

| Scenario | n | Right verdict | Wrong verdict | Abstained (inconclusive) |
|---|---|---|---|---|
| contraction | 26 | 21 | 3 (deterioration) | 2 |
| migration_gradual | 23 | 19 | 2 (contraction) | 2 |
| migration_abrupt | 15 | 12 | 0 | 3 |
| migration_partial | 11 | 9 | 1 | 1 |
| product_decline | 18 | 8 | 1 | 9 |
| ambiguous_mixed (expected inconclusive) | 13 | 2 | 11 (8 deterioration, 3 contraction) | — |
| alerted normal / disruption / seasonal-amplified | 7 | 2 | 5 (contraction) | — |

**Watch-tier alerts (n = 113):** 58.4% correct. 53% of alerted negatives were correctly not escalated.

**What this says:**
- **Contraction and migration are separated reasonably well.** 21 of 26 contractions and 40 of 49 migrations get the right verdict.
- **Product-level decline often abstains (9 of 18).** One product's drop gives too little evidence under the current weights. That is the cautious failure mode, not a wrong answer.
- **Ambiguous cases are mostly called deterioration.** These customers really do show sweeps to other banks, so the evidence is not truly balanced. The simulator's "expected inconclusive" label is itself a design assumption.
- **Short dips get called contraction.** At alert time, temporary disruptions and one-off dips look like contraction, because money in and out both fall. The persistence tool only helps once recovery has started.
- **About 20% of corroborated alerts get a confident wrong verdict.** That is the main risk to state to judges; it is why a human always decides and the report shows evidence for and against.

## 7. Open issues
- Strength mappings are hand-set assumptions. Banker review of the signal families has not happened.
- No re-diagnosis after the alert. A weekly re-run would let temporary disruptions resolve to "temporary" and close.
- The seasonal hypothesis rarely wins on corroborated alerts, by construction: both baselines already allow for the calendar.
