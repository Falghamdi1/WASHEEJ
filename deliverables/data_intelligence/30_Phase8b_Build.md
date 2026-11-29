# Program Phase 8b: building the missing-source fixes

**All data are SYNTHETIC.** 29 Nov 2026, branch `p8-agent`. The user approved building F1 to F6 of
`29_Phase8b_Audit.md` behind a switch that is off. Putting any of them on the demo path is **not** approved.

**Switch:** `WASHEEJ_AGENT_P8=D`, read on every call; anything else is off. Changes only in `washeej/team/tools.py` and
Arabic sentences in `washeej/i18n.py`. The gate, the detector and every threshold stay as they are.

## 1. Acceptance (written and committed before the code)

1. **Switch off:** the T2 fingerprints (`team_v1`, `team_v41_central_val1`, weekly `dev`) and the gate file (T3) are
   identical; the changed code reads nothing hidden (T5). Weekly `dev` is also identical with the switch on.
2. **Switch on, all sources present:** every item is identical on every alert of `team_v1` and `dev1`, except card-sales
   alerts (F1) and alerts with a month marked not received in the window (F2, F6). Checked by script.
3. **Switch on, the audit of `29` rerun:** no `silent` or `states` class, no tool failure, no gate failure, and no case
   moves to seasonal in the "stopped" runs, with the exceptions of section 2.
4. **New sentences** carry no figure that is not in their values, are marked unavailable where nothing is claimed, have
   an Arabic sentence, and a template report built with them passes the gate. A false direction claim on a changed item
   is still blocked (T4), in English and Arabic.
5. **F1, F2, F6 on development data** (`dev1-3`): guardrails 1 to 8 of `25` section 5 hold on both units. Verdict
   changes on card-sales alerts are reported by role, moves to seasonal on decliners called out. This is a defect fix:
   there is no gain bar, and development data is the design set, so no improvement is claimed from it.

## 2. Named in advance as not covered

- Verdicts that appear because counter-evidence disappeared (38 arrears cases, 11 own-transfer, 4 failed-transaction in
  the audit): the user's design choice in `29` section 5.
- The detector's product-stop rule (`29` section 4.3), and a per-source coverage record.
- Interactions: the feed is treated as missing only when **no customer at all** has an interaction in the 120 days a tool
  reads. A shorter stop, or one for some customers only, cannot be told from a quiet customer.
- With interactions missing, a `product_usage_check` closure item that lists only non-lending products stays: it does
  not depend on notes, although the audit's marker counts any closure item.

## 3. Rules with the switch on

| Fix | Rule |
|---|---|
| F1 | The calendar check builds card sales as POS plus e-commerce |
| F2 | A window month with an expected value but no received value: no percentage, an unavailable item. Sector peers with such a month leave the median |
| F3 | Arrears missing: no claim that needs them (arrears or no arrears), unless received months already show 30 days or more. Credit use missing: no credit-use figure or "not rising". Digital missing: unavailable |
| F4 | Missing payroll, POS, e-commerce, loan balances, register or recorded headcount: an unavailable item; no channel claim without e-commerce; no "no drop-off"; no crash |
| F5 | Interactions missing: unavailable; no "0 interactions" or "0 complaints"; no repayment or lending-closure claim, because a renewal note cannot be read |
| F6 | Latest month's value missing: persistence unavailable |
