# 03: Detection intelligence

**Data:** SYNTHETIC. The code is `washeej/team/concern.py`, `washeej/team/tools.py` and `washeej/team/monthly.py`.

## 1. What stayed (the [D] decisions)

The four outcomes are unchanged: seasonal, contraction, deterioration, inconclusive. So are:
- the deterministic diagnosis;
- the single investigation agent;
- the evidence gate;
- the fixed playbook;
- the rule that a person decides.

Everything new sits **on top** of the diagnosis.

## 2. Leading indicators

Each candidate was measured on the approved data before being added. The table shows the median value against the customer's own baseline in the months before onset.

| Indicator | Field | Result | Status |
|---|---|---|---|
| Payroll headcount | `payroll_employees` | leads (S01: 0.80 → 0.40 over months −3 to −1) | already used |
| Transfers to own accounts elsewhere | `self_transfer_out_amount` | leads (S02: ×16 at −2) | already used (surge trigger) |
| Active POS terminals | `active_pos_terminals` | leads (S03) | already used |
| Digital logins / users | `digital_logins`, `active_users` | leads but noisy | support measure (watch only) |
| **Failed transactions** | `failed_txn_count` | **leads**: S05 at 2.5–4.4× for 4 months | **added**: evidence tool `service_quality_check` + watch trigger |
| Unresolved complaints, resolution time | `events.status`, `resolution_days` | supports S05 | **added** to the service tool |
| Transaction counts (regularity) | `inflow_count` | moves with the amount; no lead | tested, **rejected** |
| Month-end sweep | `eom_balance / avg_balance` | within noise (SD 0.086) | tested, **rejected** |
| Product breadth | `active_products` | lags (closures) | context only |
| Payer regularity, counterparty changes | – | **not in the data** | needs payer-level transactions |
| Settlement delays | – | **not in the data** | needs settlement timestamps |
| True daily behaviour | – | **not in the data** | monthly snapshots only |

## 3. Eight named explanations

Every case scores all eight explanations from the same evidence items:
- **Score:** support minus against, clipped to 0–1. It is an evidence balance, never a probability.
- **Status:** supported (≥ 0.5), possible (≥ 0.25), not supported, or insufficient.

| Explanation | Rolls up to [D] outcome | Main evidence |
|---|---|---|
| Normal seasonality | Seasonal | sector peers in the same months, same months last year, the customer's own words |
| Business contraction | Contraction | money in and operating payments fall together |
| Financial distress | Contraction | arrears, rising credit use, distress messages |
| Activity moving to another provider | Deterioration | transfers to own accounts elsewhere, payroll headcount, cards, early repayment, closures, exit or offer messages, disengagement |
| Operational / service problems | Deterioration | failed transactions, unresolved complaints |
| Channel migration within the bank | no cause established | POS down, e-commerce up, total card sales steady |
| Temporary disruption | no cause established | the latest month back in range |
| Incomplete data | no cause established | months not received |

## 4. Concern levels

These rules are written in `RULES` and shown in the UI for every case.

| Rule | Level | Effect |
|---|---|---|
| R1 incomplete data supported | Inconclusive | listed, not queued |
| R2 seasonal verdict, or seasonality / channel migration / temporary disruption is the strongest explanation while a move away is < 0.3 | **Contextual change** | **suppressed** (no RM case), with the reason logged |
| R3 deterioration, breadth ≥ 3, alert tier, high confidence | **High-priority investigation** | queued first |
| R4 deterioration with breadth ≥ 2, or high confidence on an alert | **Early warning** | queued |
| R5 contraction with distress supported | **Early warning** | business-health review, credit team |
| R6 other deterioration or contraction, or a possible move or service problem | **Monitor** | watch list |
| R7 otherwise | Inconclusive | listed, re-checked next month |
| Cap | – | a watch-tier case is at most Early warning, and breadth 1 on a watch is at most Monitor |

**Breadth** counts *independent signal families* moving away from the bank. There are nine families:
- money in;
- payroll;
- cards;
- liquidity;
- financing;
- products;
- engagement;
- service;
- interactions.

**One metric alone never produces a warning.**

## 5. Explainable investigation: the 10 questions

Every case answers these 10 questions:
1. What changed?
2. When did it start?
3. Which products are affected?
4. How unusual is it?
5. What is the evidence for?
6. What is the evidence against?
7. Which alternatives were considered?
8. What is missing?
9. Why this level?
10. What next?

How the answers are built and checked:
- **Built only** from evidence texts, detector fields and the playbook.
- **Checked** with the evidence gate's own number, date and claim checks. All cases pass (100%).
- **The LLM is not involved.** When the local model writes the report, the existing gate still blocks invented figures or competitor claims. In the demo it blocked an Arabic draft that named «منافس» (competitor).

## 6. Suppression stays traceable

Each suppressed or listed case is still:
- a **case record** with its reason;
- an **engine event** (`case.suppressed`);
- a **row in the evaluation**.

Holdout2 has 26 suppressed cases. Two decline customers had a suppression within 3 months of onset; both were early seasonal-looking dips. They are counted as **wrong suppressions** and reported.
