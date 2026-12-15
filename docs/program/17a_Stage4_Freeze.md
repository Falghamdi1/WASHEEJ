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

## 3. Deviation after the freeze (15 Dec 2026): syntax fix in the M audit script

The freeze commit 932c19e added a `--dataset` argument to `eval/p8b_audit.py` with the `global DATASET` line after
the first use of the name, so the file does not compile (Python: "name 'DATASET' is used prior to global
declaration"). The validation chain stopped at the M audit on val2 with exit 1 before any audit work ran. A compile
check of every file under `eval/`, `washeej/` and `tests/` found no other broken file. The tests that import the
script (`tests/test_s4_part_m.py`, and `eval/p8b_rule_sim.py`) were also broken by the freeze commit; the tests run
before the freeze did not cover the edit.

- Fix: `global DATASET` moved to the first line of `main()`. Nothing else changed; the default still reads the module
  constant, so behaviour is the same as intended at the freeze.
- SHA-256 of `eval/p8b_audit.py`: at the freeze `63a378107a1b6ff1be6826066a45b312fb277271262978c8e4a8fcbe4115e9b4`,
  after the fix `87a4ced2603cd9c34d080a7e4d69a6c94f0023bf8519e96240611278a172e739`. `s4_freeze.json` is kept
  unchanged; the fix is a separate commit.
- What ran on the unmodified frozen code: val2 and val3 generation, the case tables for off, G, E, M and GEM, the four
  judgements, the templates with GEM, the E type check and the E identity check (all at commit 932c19e).
- What runs after the fix: the M audit on val2 and M on complete val data. `eval/p8b_audit.py` is a scoring script,
  not product code; no file under `washeej/` changed.
- Check: `tests/test_s4_part_m.py` 10 passed after the fix.
- Consequence: the M result is reported as "audit ran on a scoring script with a syntax-only fix committed after the
  freeze", pending the user's acceptance. The guards in `eval/s4_agent.py` (case tables and judgements on validation)
  now see a code change against the freeze commit; they are not edited, and no validation step that uses them is
  left to run.

## 4. Amendment for step 6 (15 Dec 2026, before any held-out data exist)

User decision after the validation result (G go, E go, M no-go): **"Accept, score G, E, GE"**. This accepts the section 3
fix (efbf9a0) and sets what is scored on held-out.

- **Parts scored:** G and E alone, and G+E combined (switch `GE`), each against switch off. M is not scored (dropped at
  validation). "With every part on" in T4 now means `GE`.
- **Held-out data:** `team_s4h_central_1` to `team_s4h_central_7`, seeds 72020-72026 (the step 1 count), generator v3.1
  as frozen, central regime; each dataset's `meta/v3_config.json` is compared with val2's (only name and seed may differ)
  and every file is hashed once (`s4_heldout_data.json`). A second generator identity check regenerates val1 under a new
  name (`team_v41_central_val1_idcheck2`) before the held-out data are generated.
- **Held-out freeze record:** `s4_freeze_heldout.json`, written at the commit that carries this amendment. It asserts that
  nothing under `washeej/` changed since 932c19e and that no held-out dataset exists yet. Every held-out command refuses
  to run if code under `washeej/` or `eval/` differs from that commit, if the tree is dirty, or if its output exists
  (scored once).
- **Harness changes (eval only, tests first in `tests/test_s4_judge.py`):** split `heldout`; switch `GE`; the verdict-move
  count now pairs alerts within their dataset (the validation `moves` field was wrong, section 2 of the roadmap entry);
  commands `hgen`, `hfinger`, `baselines` (rule 7, report only: lag12 and level6, the monthly path's counterparts of
  lag-52 and a calendar-blind baseline; the monthly path has no Gregorian-only regression); Part AR's deterministic checks
  added to the template run as report fields (no en-dash range; same figures, evidence ids and verdict as English;
  where "%" sits).
- **Held-out measures (step 6):** guardrails 1-10 on both units for G, E and GE against off (if GE breaks a guardrail no
  single part breaks, nothing combined is adopted); T4 and T2 on templates with GE; Part E's type check and "identical
  when nothing is flagged" with E; T3 in the test suite at the held-out freeze commit; baselines beside the results.
  **G is not fully adopted after step 6:** its T2 on held-out model drafts is step 7.
- **Open question for the user (Part AR, step 7):** the protocol writes "%" placement as "%15", but the Arabic catalog
  writes "{p}%" (on team_v1 with GE, all 200 Arabic reports have "15%" and none "%15"). Both placements are counted; the
  reading is the user's.

## 5. Amendment for step 7 (15 Dec 2026, after step 6 was scored, before any held-out draft exists)

**All data are SYNTHETIC.** User, 15 Dec 2026: "Yes, amend and run".

- **Why:** at the held-out freeze (66400e7) the step 1 sample command could draft only on dev1, so step 7 needs a change under
  `eval/`. Nothing under `washeej/` changes; step 6 results are not touched.
- **What changes (eval only, tests first in `tests/test_s4_step7.py`):**
  - `sample --split heldout`: the step 1 sample unchanged in kind (100 alerts, seed 20261214, seasonal skipped, spread
    over verdicts; English then Arabic; switches off while drafting) on `team_s4h_central_1`; every draft saved to
    `s4_sample_drafts_heldout.jsonl`. A stopped run resumes without redrafting any case.
  - `replay --tag heldout` with G and with GE: each attempt through the start-commit gate and the new gate (T2), written once.
  - `step7`: Part T (expected tools defined in `eval/`: tools the model may choose whose items are available and not
    neutral, and the strongest tool for and against the verdict; recall, invalid calls, fallback, gate pass), Part AR on
    the model drafts (share of final drafts hitting each Part G check, Arabic next to English), G's T2 result, and twelve
    Arabic drafts chosen by seed 20261214 for the user to read (`s4_step7_ar_reading.md`).
  - In the reading file, a draft the gate blocked twice is shown as the model's last output with its gate failures (the
    run's final report is then the gate's withheld stub, not the model's text).
  - Step 7 freeze record `s4_freeze_step7.json`: commit, file hashes, n, dataset, switches. Step 7 commands refuse to run
    if code under `washeej/` or `eval/` differs from it or is uncommitted.
- **Rules unchanged:** Parts T and AR on model drafts are reported (D4). **G is adopted only if no held-out draft
  attempt that the start gate blocks passes the new gate** (with G and with GE). The "%" placement question stays the user's.
