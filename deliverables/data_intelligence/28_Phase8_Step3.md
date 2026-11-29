# Program Phase 8a, step 3: the single-product scope rule (Part C)

**All data are SYNTHETIC.** 29 Nov 2026, branch `p8-agent`. Development data only. Protocol `25`; causes `27`.
Part A was dropped by the user on 29 Nov; Part B stopped in step 2.

## 1. The rule (written and committed before it was measured)

On only when `WASHEEJ_AGENT_P8` is `C`, `AC`, `BC` or `ABC` (read on every call; unset or anything else is off).

A **deterioration** verdict whose scope would otherwise be **several products** becomes **single product** when both hold:

1. **One product.** The deterioration evidence from `product_usage_check` points to exactly one product, and it is payroll
   or lending:
   - a payroll headcount fall is payroll;
   - each code in a product-closure item is a product (so a card or e-commerce closure counts as another product);
   - an early full repayment is the closed WCF or asset-finance facility, or "a loan" when neither is recorded as closed.
2. **No relationship-wide sign.** No deterioration "for" item from `transfer_destination_check` (money going to the
   customer's own accounts elsewhere), `engagement_check` (portal use falling) or `inflow_outflow_compare` (money in
   falling while payments hold). Each keeps its existing threshold.

Why: step 2 found no payroll branch in the scope rule, and facility cases raised on balance missed single-product. One
product moving should not by itself send money to other accounts, cut portal use or pull money in down. The
`inflow_outflow_compare` condition was not named in `27` section 5; it was added here, before measuring, as the stricter
reading.

Nothing else changes: the dormancy-trigger and POS branches, a case already called relationship-wide, every other
verdict, and the verdict itself. The thresholds searched in step 2 are not used.

**Weekly path:** the rule reads only the monthly tools' value keys, so the weekly ledger cannot match it.
**T4:** not triggered. No evidence value or text is added; the report's " (single product)" wording and PB-DET-02 exist.

At most **one** revision of this rule on development data, recorded here, so this does not become a second search.

## 2. Result: the rule fails; Part C stops

Development data (`team_v41_central_dev1-3`), switch `C`, commit `f3acd0d`. Reproduce: commands at the top of
`eval/p8_step3.py`. Figures below are in-sample development figures, "after" unit unless said otherwise.

| Part C measure | Off | On | Bar | |
|---|---:|---:|---|---|
| Single-product declines read as deterioration and single product | 23/79 | 45/79 (+27.8 points, 95% interval 17.7 to 38.0) | rise at least 15 | met |
| Wider declines given correct wider scope | 64/154 | 49/154 (**-9.7 points**) | lose at most 5 | **failed** |

No guardrail broke; verdict, concern, primary explanation and breadth were identical on all 16,571 alerts; 362 scopes
changed; gate failures 0; forbidden claims 0. `judge` reports Part C as not passing.

- All 15 wider declines lost (P07 10, P09 5) carry the payroll headcount item: the overlap step 2 found.
- It would also have moved 58 healthy cases to the narrower action PB-DET-02, 42 of them `T_restructure`.

**The one allowed revision was counted and not made.** Both candidates were chosen for a cause the tools already state
(`inflow_outflow_compare`: payments following collections down also fits "the whole relationship moving";
`service_quality_check`: repeated failures often precede a move). The case counts by evidence item had been seen first.

| "After" unit | Single-product gain | Wider loss (limit 5 points: at most 7 cases) |
|---|---:|---:|
| First rule | 22 (27.8 points) | 15 (9.7 points) |
| Plus any money-in item | 17 (21.5) | 8 (5.2) |
| Plus failed transactions | 22 (27.8) | 12 (7.8) |
| Plus both | 17 (21.5) | 8 (5.2) |

None meets the limit, so there is no second rule and **no change is adopted**. The rule and its tests were reverted;
`washeej/` is again identical to adde39d. Validation and the held-out seeds were not used or generated.

**Correction to section 1:** it says a case "already called relationship-wide" is unchanged. No monthly case is ever
called relationship-wide: switch off, the scopes on development data are n/a 14,919, several products 1,268 and single
product 384. `_scope` reads `collections_total`, which no monthly alert code sets. This predates Phase 8
and was not changed.

## 3. Phase 8a outcome

| Part | Outcome |
|---|---|
| A: renewal, restructuring, treasury read as deterioration | Dropped by the user after step 2 |
| B: distress recognition | Stopped in step 2: no usable signal |
| C: single-product scope | Stopped in step 3: wider declines lose too much correct scope |

**No change adopted** (a valid result, `25` section 5). Steps 4 and 5 do not run.
