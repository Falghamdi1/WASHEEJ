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

## 4. Results

All figures are on synthetic development data. Reproduce: `python -m eval.p8b_verify`; `WASHEEJ_AGENT_P8=D python -m
eval.p8b_audit` (add `--sources credit_use` for the rerun); `python -m eval.p8_agent cases` and `judge` with
`--split dev --switch D`, then `python -m eval.p8b_dev`.

| Acceptance | Result |
|---|---|
| 1. Switch off identical | **Met.** `team_v1` (200), `val1` (5,652), weekly `dev` (324) identical; weekly also identical with the switch on; gate file unchanged |
| 2. All sources present, only listed alerts change | **Not met as written** (below) |
| 3. Audit rerun | Mostly met. No `silent` class; `states` only the named exception (4); no tool or gate failure. **Not met for seasonal**: 4 cases (below) |
| 4. New sentences | **Met** by `tests/test_p8b.py` |
| 5. F1, F2, F6 on development data | **Met**: no guardrail broken |

**Item 2.** On `dev1` (5,600 alerts) changes are: card-sales alerts (302), own flagged month (3), and **1,964 alerts
where only a sector peer had a flagged month**, which the list left out. F2's peer rule causes them (`sector_compare`
drops that peer). No other alert changed. Verdict moves: 2 card-sales inconclusive to seasonal, 1 peer-flagged
inconclusive to deterioration. `team_v1`: only the 9 card-sales alerts, calendar item only, no verdict or concern move.

**Item 3.** In the stopped runs, cases moving to seasonal fell from 30 (POS) and 28 (e-commerce) to 1 and 0, but 4 cases
still move (POS 1, digital 1, average balance 2). In each, the customer's own message calls the dip seasonal and the
"customer-specific change" evidence against it is gone with the source. Seasonal closes a case, so this matters.
Headcount missing: 33 verdict changes to 0. Arrears missing: the 38 inconclusive-to-contraction moves remain (named in
section 2), and changes in total rise from 44 to 67 because deterioration claims that need arrears are now withheld.

**One revision after the first rerun (credit use).** The first version dropped the "repayments are on time" item when
credit use was missing, and 38 cases moved from inconclusive to contraction. That went further than the rule (no credit
figure, no "not rising"). The item now stays, at the same strength, saying "no sign of arrears". Rerun: no verdict
change with credit use removed. With all sources present nothing differs, since this path needs a missing value.

**Item 5.** Of 16,571 alerts, verdict differs on 14, concern on 14, primary explanation on 39. By role: decliners, 2
inconclusive to seasonal; healthy, 8 inconclusive to seasonal, 2 seasonal to inconclusive, 1 inconclusive to
deterioration; "apart", 1 inconclusive to seasonal. **On the first-case unit one decliner is newly seasonal**, so its
case would close with no action. Development data is the design set: no improvement is claimed.

**Another change in the same folder.** During this work another session applied an uncommitted scope rule (R1, one line
in `washeej/diagnose.py`, approved by the user there). It is not part of Phase 8b and not in these commits. The
item 5 case table ran with it: 35 scopes moved between "several products" and "relationship-wide"; verdicts and concern
do not read scope. The full-data diff and the audit rerun started before it; item 1 used the committed `diagnose.py`.

**Noticed, not changed.** The gate reads only about 30 characters before a percentage for a direction word, so a longer
Arabic phrase can pass with the wrong direction. `product_usage_check` can state an e-commerce change such as
"155398.5%" when the usual level is near zero.
