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
