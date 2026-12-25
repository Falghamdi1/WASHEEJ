# Program Stage 4: investigation intelligence, results

**SYNTHETIC DATA ONLY. Fictional customers, not STC Bank data. Nothing here measures a bank or real banking accuracy.**
16 Dec 2026, branch `post-hackathon` (local, not pushed). Protocol `17_Stage4_Protocol.md` (approved 14 Dec, D1-D6 as
recommended; D3 = rule C, the user's choice); freeze note and amendments `17a_Stage4_Freeze.md`. Step-by-step record:
`01_Roadmap.md`, Stage 4 entries 14-16 Dec.

**D1 (16 Dec, after this report was written): the user turned G and E on through deploy config; the code default stays off (§11).** `WASHEEJ_AGENT_S4` unset is byte-identical to the start commit (T1).
Turning any part on is the user's decision (D1). Nothing here claims production readiness.

## 1. Result

| Part | Rule (protocol §6) | Result | Adoptable |
|---|---|---|---|
| G: gate (direction over the clause, measure, near-repeats, verdict-contrary wording) | T3 and T4 on held-out; T2 on held-out model drafts | T3 holds, T4 holds (38,640 of 38,640 templates, English and Arabic), T2 holds on the 98 model-draft attempts the start gate blocked (none passes with G or GE) | **yes** (D1 open) |
| E: evidence types | one type per item, equal to a type computed in `eval/`; identical when nothing is flagged | 394,406 items, 0 mismatches; 2,435 flagged alerts; unflagged alerts 0 report differences. Passed the 17a reading: the `eval/` check is a second implementation, not fully independent (§4) | **yes** (D1 open) |
| M: missing sources never read as zero (F2-F6 plus rule C) | Phase 8b audit on one dataset meets every item, plus rule C's measure | **failed rule g at validation** (ALM-02428, §5); dropped, not retuned, not scored on held-out | no |
| X: explanations | 15-point level bar per explanation | not built: no candidate met the signal check on dev; the user chose "Skip X" (§6) | no |
| Combined G+E (GE) | guardrails, alone and combined | no guardrail broken (§2) | with G and E |

**Stage 4 acceptance (roadmap):**

| Item | Met? |
|---|---|
| A pre-written agent protocol passes on held-out cases | **Partly.** G and E pass; M failed at validation; X was not built. "No change adopted" was a valid result; two parts are adoptable |
| The gate is never loosened | **Yes.** On held-out, T2 rests on the 98 of 256 model-draft attempts the start gate blocked (40 English, 58 Arabic): none passes with G or with GE; and on the T3 sentences the start gate blocks (all still blocked). The 77,280 held-out template reports gave no loosening test: the start gate passes all of them |
| No evidence invented | **Yes**, within what is checked: guardrail 8 (0 gate failures, 0 forbidden claims, 38,640 alerts, every switch); T6 in the test suite; with E, a statement citing an unreliable or tool-error item fails the gate |
| Missing data never read as zero | **Not met.** Part M carried this item and failed. E covers part of it (unreliable months carry no figure and support no claim), but with M off, a feed that did not arrive is still read as zero by some checks (Phase 8b audit, `deliverables/data_intelligence/29_Phase8b_Audit.md`: for example missing interactions give "0 service complaint(s)"). **This is the main reason Stage 4 is not closed as a full pass** |

## 2. Guardrails on held-out (both units, every switch against off)

7 held-out datasets `team_s4h_central_1..7` (seeds 72020-72026), 38,640 alerts. Values come from
`s4_judge_heldout_{G,E,GE}.json`. **Every value is identical with the switch off, G, E and GE (change 0.00 points);
verdict, concern level and primary explanation differ from off on 0 of 38,640 alerts for every switch (case tables).** Values below are therefore one number per row.

| Guardrail | "first" unit: cases, value | "after" unit: cases, value |
|---|---|---|
| 1 decliners at deterioration | 532, 19.2% | 545, 53.0% |
| 2 decliners reaching an RM | 532, 28.6% | 545, 59.3% |
| 3 look-alike P03 deterioration | 60, 30.0% | 59, 78.0% |
| 3 look-alike P04 deterioration | 82, 20.7% | 84, 65.5% |
| 3 look-alike P05 deterioration | 50, 14.0% | 54, 51.9% |
| 3 look-alike P12 deterioration or contraction | 14, 35.7% | 14, 92.9% |
| 4 other healthy and recovery at deterioration | 5,220, 4.4% | 1,542, 11.9% |
| 5 healthy and recovery reaching an RM | 6,118, 10.6% | 2,335, 34.7% |
| 6 healthy contraction without that pattern | 5,735, 0.4% | 2,045, 0.1% |
| 7 distress at deterioration | 130, 1.5% | 138, 0.0% |
| 8 gate failures / forbidden claims (all alerts) | 0 / 0 | 0 / 0 |
| 9 decliners with a non-deterioration primary | 532, 41.9% | 545, 21.5% |
| 10 decliners at the two highest levels | 532, 11.7% | 545, 37.2% |

These are the engine's values on synthetic data; Stage 4 does not change detection, verdicts or concern levels with G or
E, so it neither improves nor worsens them. They are not bank accuracy.

## 3. Part G

- **Held-out templates (GE on):** 38,640 of 38,640 pass the start gate and the new gate, English and Arabic; G1-G4 hits
  0; no template is blocked by the start gate, so templates give no T2 test here; ten-question check passes on all 38,640 alerts with the switch off and with GE.
- **T3:** 30 sentences labelled before any rule was written; with G on all 30 as labelled (start gate 15 of 30). The T3
  tests passed in the suite at the held-out freeze (897 passed, 5 skipped, 0 failed at 66400e7).
- **T2 on held-out model drafts (step 7):** qwen3:8b, 100 alerts of `team_s4h_central_1` (seed 20261214, seasonal
  skipped), English and Arabic, switches off while drafting; 256 attempts including second attempts. The start gate
  reproduces the recorded result on 256 of 256 and blocks 98 of them (40 English, 58 Arabic). **None of the 98 passes
  the new gate, with G or with GE.**
- **Cost on the model drafts:** final drafts passing the gate, of 100:

  | | Start gate | G | GE |
  |---|---|---|---|
  | English | 81 | 80 | 79 |
  | Arabic | 77 | 72 | 70 |

- **Are G's blocks right? (my reading of each draft, not a frozen measure.)** G flags 8 drafts: 4 real errors (a figure
  attached to the wrong measure: ALM-03504, ALM-03374, ALM-04523; an unsupported "improvement" against a deterioration
  verdict: ALM-05134), 3 false (ALM-02817 and ALM-04147: G1 reads a credit-use level, such as 70.1% against a usual
  79.2%, as a change; ALM-01962: G2 misreads "-26.6% and -28.1%, respectively") and 1 arguable (ALM-01960, a
  "respectively" list with a garbled subject). **G1 had no real hit on held-out drafts (0 of 2).** The protocol's T2
  bounds loosening only, not false blocks, so G stays adoptable; the rules were not retuned (frozen).
- On dev (step 2), the rules were revised three times on the step 1 drafts (the first version newly blocked 14 model
  outputs, 11 of them falsely). That is why only the held-out drafts count as evidence.

## 4. Part E

- Types: supporting, contradicting, neutral, missing, unreliable, "unavailable: tool error". **Delayed is not built:** the
  public coverage table (generator v3.1) says only received or missing, so "not yet received" cannot be shown.
- Held-out, all 7 datasets: 394,406 items (contradicting 198,676; neutral 144,570; supporting 38,791; missing 8,268;
  tool error 2,075; unreliable 2,026); product type equals the `eval/` type on every item (0 mismatches). Alerts with an
  unreliable item 367, with a tool error 2,075 (2,435 flagged alerts; 7 have both). Unflagged alerts: 0 report differences, English
  and Arabic; all alerts: 0 verdict or concern differences.
- **Independence:** §6 asks for the expected type computed independently from the public tables, not from the product's
  fields. The `eval/` check takes "missing" and the direction from the item's own fields (`available`, `direction`); only
  "unreliable" and "tool error" come from the public tables and calling each tool (17a §2). So 0 mismatches shows the two
  implementations agree; it is not a fully independent check.
- On the model drafts, E adds 3 blocks (ALM-04241 English and Arabic, ALM-00134 Arabic), each a statement citing an
  unreliable item or the failed calendar check, as built.
- The held-out tool errors are one per alert (2,075 items on 2,075 alerts). On dev1 every tool error was the calendar
  check's KeyError on card-sales alerts, present with the switch off (F1, its fix, stays out under D2); the tool name was
  not rechecked on held-out.

## 5. Part M (dropped)

Validation, Phase 8b audit with M on val2 (795 alerts, 27 source variants): items (a) to (f) met; **(g) failed:**
ALM-02428 is an alert on average balance; with average balance removed (never and stopped), its seasonal evidence and
persistence item become "not received" and its verdict goes from seasonal to deterioration, which rule C does not
withhold. A part that fails is dropped, not retuned, so M was not scored on held-out. On complete data, rule C withheld
nothing (val1-3). Also recorded before the freeze: one new false alarm from F2 on complete dev1 data, and ALM-04530 (a
verdict created when the coverage table itself is removed).

## 6. Part X (not built)

On dev1-3, no candidate met a signal rule that required the in-sample bar, all three left-out folds and all 20 shuffles.
That rule was stricter than the approved protocol, which counts the in-sample bar (doc 27); under it all six have a
signal. The user was told and chose "Skip X, freeze G+E+M". Near misses: payment channel (14.3 points on one fold, bar
15) and refinancing (over 15 on every fold, but costs decliners).

## 7. Reported only (D4): the local model, Parts T and AR

| Step 7, held-out sample | English | Arabic |
|---|---|---|
| Drafts | 100 | 100 |
| Tools chosen, median (range) | 9 (6 to 9) | 9 (6 to 9) |
| Expected-tool recall, pooled | 0.76 | 0.78 |
| Strongest item for the verdict called | 47 of 67 | 50 of 67 |
| Strongest item against the verdict called | 21 of 30 | 23 of 30 |
| Invalid tool calls / fallback / invalid JSON | 0 / 0 / 0 | 0 / 0 / 0 |
| Gate passed (start gate) | 81 | 77 |
| Any G1-G4 hit on the last attempt | 1 | 7 (G1 2, G2 4, G4 1) |
| Same, after my reading removes gate errors | 0 | about 4 |
| Median seconds per draft | 28.7 | 31.9 |

For comparison, step 1 on dev1: gate passed 84 English, 73 Arabic. The G1-G4 shares use the gate's own rules (G on), so
they are the new gate's view, not an independent check. The model is not repeatable and ran once; no human reviewer.
Twelve Arabic drafts beside their English drafts, for the user to read:
`data/processed/analysis_results/program_stage4/s4_step7_ar_reading.md`.

**Part AR, deterministic (pass rule of §4, not in the adoption table):** held-out Arabic templates with GE: gate pass
38,640 of 38,640; en-dash ranges 0; figures that differ from English 0; evidence ids or verdict that differ 0. **"%"
placement not met as written:** 38,152 reports carry a percentage, all as "15%", none as "%15" (protocol and CLAUDE.md
say "%15"). The model's Arabic drafts do the same (76 final reports carry a percentage, all "15%"). The choice is the
user's; it does not block G or E.

## 8. Baselines (rule 7)

Stage 4 does not change detection. Monthly path, held-out totals (7 datasets); lag12 and level6 are its counterparts of
lag-52 and a calendar-blind baseline (17a §4); the monthly path has no Gregorian-only regression.

| Rule | Decliners caught by onset / onset + 3 months (of 560) | Distress (of 140) | Healthy with a fire (of 6,090) |
|---|---|---|---|
| lag12 (same months last year) | 349 / 493 | 86 / 124 | 5,172 |
| level6 (own recent level, no calendar) | 406 / 513 | 99 / 135 | 5,539 |
| level6_sector (WASHEEJ primary) | 431 / 525 | 100 / 138 | 5,550 |

The sector rule catches the most declines and fires on the most healthy customers; **lag12 wins on false alarms.**

## 9. Deviations and amendments

1. `eval/p8b_audit.py` did not compile at the freeze; syntax-only fix efbf9a0 (17a §3), accepted by the user.
2. Amendment for step 6 (17a §4, "Accept, score G, E, GE"): held-out split, GE switch, the verdict-move count fixed to pair
   alerts within a dataset, baselines and AR checks as report fields.
3. Amendment for step 7 (17a §5, "Yes, amend and run"): held-out sampling, replay with G and GE, step 7 scoring, and the
   reading file shows the model's own text for drafts blocked twice.
4. Step 7 was stopped twice by the resource guard (available RAM 5 MB at 196 of 200 drafts; then free disk 2.46 GB after
   the pagefile grew); the user freed disk and the run resumed from the saved drafts. Nothing in the code, sample or
   rules changed.
5. Part X used a signal rule stricter than the approved one (§6).

## 10. Limits

- **Same synthetic world:** held-out seeds 72xxx are the generator's validation split, so held-out has no unseen shapes or
  combinations (those exist only in the test split). A pass shows the rules hold on new draws of this world, not at a
  bank. No expert has reviewed the scenarios.
- **The model ran once** on 100 alerts per language; it is not repeatable at temperature 0. The false-block reading is
  mine, on 8 drafts.
- **E's check is a second implementation**, not fully independent (§4).
- The start gate (switch off) fails every Arabic template report (0 of 22,747 on dev data): it reads «نما» inside «بينما»
  and the Arabic for "a competing offer" contains «منافس». The product gates the English template and translates it, so
  RMs were not affected. The Arabic wording change that lets every template pass sits under G only (`washeej/i18n.py`,
  `s4.on("G")`); with E alone, the start gate still fails the Arabic templates.

## 11. Decisions for the user

1. **D1: decided 16 Dec 2026 by the user: G and E on, through deploy config** (`compose.yaml` app service `WASHEEJ_AGENT_S4: ${WASHEEJ_AGENT_S4:-GE}`, `deploy/run_local.py` default GE, documented in `deploy/env.example`; `WASHEEJ_AGENT_S4=off` turns it off). The code default stays off, so T1 and every switch-off test are unchanged; M and X stay off; `post-hackathon` only (not pushed; `main` and the demo `WASHEEJ_PLATFORM` unchanged). Tests `tests/test_s4_d1_deploy.py`. Not yet run in the Docker stack. Original question: turn G, E or both on in the product. Evidence: §1-4; cost and false blocks of G: §3. E alone leaves the
   start gate failing every Arabic template (no effect on RMs, who see the gated English template translated; §10).
2. **"%" placement: decided 16 Dec 2026 by the user: keep "15%"** (templates and model drafts already write it; CLAUDE.md and PRODUCT.md updated). The older notes (`docs/project_record/05_Handover_to_Claude_Code.md`, `IMPLEMENTATION_STATUS.md`) say that after Arabic letters "%" renders left of the number, so the stored "15%" is what displays as "%15"; this follows from the Unicode bidirectional rules (a number after Arabic letters is an Arabic number, and the "%" after it takes the right-to-left direction). Not checked in a browser here. The Part AR "%" item is read as met: one placement, consistently.
3. **G's false-block patterns:** G1 on level values (no real hit on held-out) and G2 on "respectively" lists. Any change is
   a new version, tested on fresh drafts.
4. **The start gate's «بينما» false blocks** in model drafts (7 of 21 Arabic opposite-direction findings on the step 1
   drafts). Removing them loosens the gate.
5. **Missing data never read as zero:** retry M as a new version (fixing the ALM-02428 case) with fresh seeds, or leave the
   acceptance item open.
6. Open items kept from the freeze: the F2 false alarm on complete data, ALM-04530, the card-sales KeyError (F1, D2).

## 12. Sources

- Commits: protocol approval 90dfedf; G b2f7e3e; E 5d0c304 and the gap fixes; M 0161c0b, 8722880; Part X script f70b69d;
  freeze 932c19e; fix efbf9a0; validation ab8a9fe; held-out freeze 66400e7, results 649628d, 7da51fd; step 7 freeze
  e764e9b, results bea3a76, 4b6e9b7.
- Result files (`data/processed/analysis_results/program_stage4/`; the JSON, JSONL and MD files are in Git since 25 Dec 2026, the parquet tables stay local): `s4_judge_heldout_{G,E,GE}.json`,
  `s4_templates_heldout_GE.json`, `s4_types_heldout_E.json`, `s4_eident_heldout.json`, `s4_baselines_heldout.json`,
  `s4_cases_heldout_{off,G,E,GE}.parquet`, `s4_replay_heldout_{G,GE}.json`, `s4_step7_heldout.json`,
  `s4_sample_drafts_heldout.jsonl`, `s4_step7_ar_reading.md`; freeze records `s4_freeze.json`, `s4_freeze_heldout.json`,
  `s4_freeze_step7.json`.
