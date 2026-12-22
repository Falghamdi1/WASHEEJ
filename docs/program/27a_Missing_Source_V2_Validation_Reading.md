# 27a. Missing source v2: validation reading rules (SYNTHETIC)

Written 22 Dec 2026 **before any validation job ran** and before any output on `team_msv2_val_1..3` existed (the data were
generated, not read). It fixes how doc 27 section 7 ("V1 to V7 on the three validation datasets; any failure: v2 is
dropped, not retuned") is read on the frozen code. It adds no item and changes no limit; doc 27 sections 5, 7 and 9
(amendments A1-A3) stay as written.

**Status of these reading rules.** The user approved the validation run ("Approve validation", 22 Dec 2026, relayed),
covering the items and amendments A1-A3 as written. Rows V3 to V8 restate doc 27 on the frozen code; they are not a
separate user approval. A first draft judged V1 and V2 from frozen-code tests and development records only, which
narrowed doc 27 section 7; the user rejected that and chose to measure both on `team_msv2_val_1..3` as section 7 says
("Measure both", 22 Dec 2026, relayed). Rows V1 and V2 below measure on the validation datasets; see "How V1 and V2
are measured".

## Conditions

- Frozen code: commit `82ff7e7` (`tests/fixtures/msv2_freeze.json`). Every job checks first that nothing under
  `washeej/` or `eval/` differs from it or is uncommitted; the scorer checks again.
- One job at a time under `eval.guarded_run`, Docker's WSL VM stopped. Switches as each command sets them;
  `WASHEEJ_AGENT_P8` unset.
- Scored once. A finished result is never rerun. A job that stops for a machine reason (guard stop, crash before writing
  its output) may be restarted unchanged; that is reported. An assertion inside a command (for example the audit
  control) is a result, not a machine stop.
- The analysis scripts in `27a_validation/` read outputs and run the frozen code only; they are outside `washeej/` and
  `eval/` so the freeze is unchanged. Hidden labels are read only by the frozen `judge` (Stage 4's judge), after the
  case tables exist.

## Jobs

1. `val_tests`: `tests/test_msv2.py`, `tests/test_s4_part_m.py`, `tests/test_s8_material.py` on the frozen code.
2. `val_audit_1..3`: `python -m eval.msv2 audit --dataset team_msv2_val_N` (sample, stratum, modes never, stopped and customer).
3. `val_keyerr`: `27a_validation/keyerr_check.py`: tool failures with full data and every switch off, on the same audit rows.
4. `val_states`: `27a_validation/states_check.py`: the text of every `states` item with interactions removed.
5. Case tables, each dataset, v2 off and on, S4 unset and GE (12 jobs): `python -m eval.msv2 cases`.
6. `python -m eval.msv2 complete --dataset team_msv2_val_N` (3 jobs).
7. `python -m eval.msv2 judge --split val --s4 unset` and `--s4 GE`.
8. `27a_validation/v1_val.py --code start` (the branch-start code, from the scratch export of `1e530ea`, checked file
   for file against `1e530ea` just before the job) and `--code frozen` (2 jobs).
9. `27a_validation/bounds_val.py --dataset team_msv2_val_N` (3 jobs).
10. `27a_validation/score.py`: reads 1-9 and writes the go / no-go once
   (`analysis_results/msv2/msv2_validation_go.json`, detail beside it).

## How each item is read

| # | Pass on validation when |
|---|---|
| V1 | The V1 tests pass on the frozen code, and on each of `team_msv2_val_1..3`, with S4 unset and with GE, the Stage 4 T1 fingerprint (alert count, SHA-256, gate passed, questions checked) of the frozen code with `WASHEEJ_MISSING_V2` unset is identical to the branch-start code's (`1e530ea`); both jobs finished (exit 0) and every fingerprint covers at least one alert |
| V2 | The V2 (i) and (iii) tests pass on the frozen code, and on each of `team_msv2_val_1..3` the bounds check (V2 ii, every alert, with and without each source removed) finished (exit 0), made at least one check and found no violation. Tools that changed without a mark are reported, not judged, as in the development record |
| V3 | The V3 constructed-case tests pass on the frozen code |
| V4 | On each of the three datasets, all variants: (a) the audit's control is identical (the command asserts it); (b) silent 0; (c) `states` only with interactions removed, every such item a `product_usage_check` closure item whose named products are only PAYROLL, CARD or POS [A3], and the script's count equals the audit's; (d) the only tool failure is `baseline_calendar_check: KeyError`, present with full data and every switch off on the same rows, and no variant's count exceeds the full-data count (counts reported); (e) gate failures 0; (f) created verdicts 0 except source `coverage_table` (V-D2; listed and counted); (g) no case moves to seasonal, coverage table included |
| V5 | On each dataset the frozen `complete` command's own rule: C2 withholds no verdict where the alert's own months were all received, and on alerts with every sector month received, verdict, concern, scope, primary explanation and both template reports are identical to off. Peer-flagged and own-flagged groups reported, not judged |
| V6 | `judge --split val` with S4 unset and with GE: no broken guardrail (1-10, both units, unchanged limits); guardrail 8: in the v2-on case tables (S4 unset and GE) every product gate passes and forbidden claims are 0 |
| V7 | The V7 text tests pass on the frozen code; in the v2-on case tables no English template report fails the gate (S4 unset and GE); with GE no Arabic template report fails the gate [A2]. With S4 unset the Arabic failures are reported, not judged [A2], with the alerts that newly fail "opposite direction" with v2 on, counted as A2 counted them |
| V8 | Reported, not judged: C2, C and A withheld and created counts per source on the audit rows |

**Go** only if V1 to V7 all pass. Any failure is a no-go: v2 is dropped, not retuned, the acceptance item stays open
and no held-out data are generated. Held-out generation and scoring need a separate approval even after a go.

The scorer was dry-run on development outputs before any validation output existed: it reproduced amendment A2's
counts (4, 10, 2) and dev1's V4 reading, but there the states and full-data failure inputs were hand-made stand-ins.
The two analysis scripts were then run for real on dev1 (development data); that run found a fault in the states
script's product pattern (it also picked up "(s)" from "product(s)"), fixed before any validation run.
After the user chose "Measure both", the V1 and V2 scoring was dry-run on development stand-ins: it passed matching
fingerprints and zero-violation bounds records, and failed a changed fingerprint, an injected violation, a missing bounds
record and a missing job log (a job that did not finish counts as a failure); V3 to V7 read the same as in the first dry
run.

## How V1 and V2 are measured (user: "Measure both")

- **V1:** the branch-start code (`washeej/` and `eval/` exported from `1e530ea` into a scratch folder, data linked) gives
  the Stage 4 T1 fingerprints on `team_msv2_val_1..3` with S4 unset and GE (`v1_val_start.json`); the frozen code with
  `WASHEEJ_MISSING_V2` unset gives `v1_val_frozen.json`; pass when identical.
- **V2 (ii):** the bounds check over every alert of `team_msv2_val_1..3`, with and without each source removed. The
  frozen `bounds` command refuses non-development data, so `bounds_val.py` runs the same frozen function with the
  validation names added to the development list in its own process. V2 (i) and (iii) are code and property tests with
  no dataset; they stay as tests.
- No change under `washeej/` or `eval/`.
- Checked on development data before any validation output existed (22 Dec 2026): `v1_val.py --code start` on
  `team_v41_central_val1` reproduced the committed V1 reference (`tests/fixtures/msv2_off_fingerprints.json`, S4 unset
  and GE) exactly, and `bounds_val.py` on `team_v41_central_dev1` reproduced the committed dev1 bounds record on every
  field except run time (5,600 alerts, 87,424 checks, 0 violations, `states` changed once without a mark).

## Pins

Doc 27a and every file in `27a_validation/` are pinned by SHA-256 in `tests/fixtures/msv2_27a_pins.json`. Every
analysis script and the scorer refuse to run if any differs, and every validation job checks first. The pins can be
rewritten only while no validation output exists; once one exists, these files are never edited.
