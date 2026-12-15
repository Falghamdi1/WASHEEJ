# Program Stage 4: freeze note and validation reading rules

**All data are SYNTHETIC.** Written 15 Dec 2026, before the freeze commit and before any validation run. Protocol:
`17_Stage4_Protocol.md` (approved 14 Dec, D1-D6 as recommended; D3 = rule C, chosen by the user 14 Dec).

## 1. What is frozen

- **Parts G, E and M**, behind `WASHEEJ_AGENT_S4` (off by default). **Part X: no explanation added.** The user chose
  "Skip X, freeze G+E+M" on 15 Dec after the dev signal check (roadmap, 15 Dec). That check used a rule stricter than
  the approved protocol (folds and shuffles required as well as the in-sample bar); the user was told.
- **Open items kept as they are by the freeze** (the user was told before choosing):
  1. Part M on complete data: one new false alarm (a healthy customer's verdict inconclusive to deterioration) and one
     concern raised from monitor to early warning, both from F2 (peer-flagged months), not rule C. No new pass line is
     added; guardrails 4 and 5 measure such moves on val and held-out.
  2. ALM-04530: a verdict created when the coverage table itself is removed (no rule can be triggered without a new
     "no coverage table" trigger, which would hit every dataset that has no coverage table).
  3. The start gate's false blocks from «نما» inside «بينما» in model drafts (removing them would loosen the gate).
  4. The calendar check's KeyError on card-sales alerts (present with the switch off; F1, its fix, stays out under D2).
- The frozen files and their SHA-256 are recorded by `python -m eval.s4_agent freeze` in
  `data/processed/analysis_results/program_stage4/s4_freeze.json` (with library versions), at the freeze commit. The
  validation and held-out commands refuse to run if any file under `washeej/` or `eval/` differs from the freeze commit.

## 2. Validation (val1-3) is one go / no-go

A part that fails here is dropped, not retuned. Each switch (G, E, M, and GEM combined) is judged once against off.

**Reading rules, fixed now:**

| Part | Pass on val1-3 |
|---|---|
| G | T4: every template report passes the gate with G, E and M on, English and Arabic, on val1-3. T2 on templates: no template the start gate blocks passes with the switch on. T3 runs in the test suite at the freeze commit. |
| E | Every item has exactly one type, and the product type equals the type from `eval/s4_agent.py expected_types` on every val alert. **That check is a second implementation, not fully independent:** "missing" and the direction come from the item's own fields (`available`, `direction`); "unreliable" and "tool error" come from the public tables and calling each tool. The report says so. Plus "identical when nothing is flagged": with E on, every alert with no unreliable and no tool-error item has the same verdict, concern level and gated English and Arabic template report as switch off; every alert keeps its verdict and concern level. |
| M | The Phase 8b audit with M on **val2** (the first dataset generated after the freeze), every source removed in turn: (a) control identical; (b) silent 0; (c) states only under doc 30's named exception (interactions removed, the closed card item in product usage), any other state fails; (d) no tool failure except the calendar check's KeyError on card-sales alerts that is already there with full data and the switch off (reported with its count); (e) gate failures 0; (f) no case moved to seasonal; (g) rule C's measure: a removed source creates no verdict, **except** removal of the coverage table itself (open item 2), whose created verdicts are named, allowed and reported with their count. Plus, on val1-3 complete data (M on against off), rule C withholds no verdict on an alert whose own months were all received. |

**Guardrails** (every switch, both units, against off): 1 to 8 of `25_Phase8_Protocol.md` §5 as computed by
`eval/p8_agent.py judge`, plus 9 (decliners whose primary explanation rolls up to seasonal, contraction or no cause
established, by `washeej/team/concern.py` `ROLL_UP`, rise by at most 2 points; "insufficient evidence" rolls up to
nothing and does not count) and 10 (decliners at early warning or high priority fall by at most 2 points). A part that
passes its rule but breaks a guardrail is not adopted. If GEM breaks a guardrail that no single part breaks, nothing
combined is adopted.

**Order:** freeze commit; generator identity check (val1 regenerated under a new name with seed 72011, tables compared
frame by frame, library versions recorded); val2 (72012) and val3 (72013) generated; then cases, judgements,
templates, types, the E identity check, the M audit on val2 and M on complete val data, in that order.
