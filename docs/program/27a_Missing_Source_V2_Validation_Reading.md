# 27a. Missing source v2: validation reading rules (SYNTHETIC)

Written 22 Dec 2026 **before any validation job ran** and before any output on `team_msv2_val_1..3` existed (the data were
generated, not read). It fixes how doc 27 section 7 ("V1 to V7 on the three validation datasets; any failure: v2 is
dropped, not retuned") is read on the frozen code. It adds no item and changes no limit; doc 27 sections 5, 7 and 9
(amendments A1-A3) stay as written. Approval: user, 22 Dec 2026, "Approve validation" (relayed).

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
8. `27a_validation/score.py`: reads 1-7 and writes the go / no-go once
   (`analysis_results/msv2/msv2_validation_go.json`, detail beside it).

## How each item is read

| # | Pass on validation when |
|---|---|
| V1 | The V1 tests pass on the frozen code. V1 is defined on `team_v1`, `team_v41_central_val1` and weekly `dev` against the branch start; the validation datasets have no branch-start reference, so V1 is not re-measured on them |
| V2 | The V2 (i) and (iii) tests pass on the frozen code, and the committed V2 (ii) record (dev1-3, val1-3, `bc7b623`) has zero violations. V2 (ii) is defined on development data and the frozen `bounds` command runs on development data only |
| V3 | The V3 constructed-case tests pass on the frozen code |
| V4 | On each of the three datasets, all variants: (a) the audit's control is identical (the command asserts it); (b) silent 0; (c) `states` only with interactions removed, every such item a `product_usage_check` closure item whose named products are only PAYROLL, CARD or POS [A3], and the script's count equals the audit's; (d) the only tool failure is `baseline_calendar_check: KeyError`, present with full data and every switch off on the same rows, and no variant's count exceeds the full-data count (counts reported); (e) gate failures 0; (f) created verdicts 0 except source `coverage_table` (V-D2; listed and counted); (g) no case moves to seasonal, coverage table included |
| V5 | On each dataset the frozen `complete` command's own rule: C2 withholds no verdict where the alert's own months were all received, and on alerts with every sector month received, verdict, concern, scope, primary explanation and both template reports are identical to off. Peer-flagged and own-flagged groups reported, not judged |
| V6 | `judge --split val` with S4 unset and with GE: no broken guardrail (1-10, both units, unchanged limits); guardrail 8: in the v2-on case tables (S4 unset and GE) every product gate passes and forbidden claims are 0 |
| V7 | The V7 text tests pass on the frozen code; in the v2-on case tables no English template report fails the gate (S4 unset and GE); with GE no Arabic template report fails the gate [A2]. With S4 unset the Arabic failures are reported, not judged [A2], with the alerts that newly fail "opposite direction" with v2 on, counted as A2 counted them |
| V8 | Reported, not judged: C2, C and A withheld and created counts per source on the audit rows |

**Go** only if V1 to V7 all pass. Any failure is a no-go: v2 is dropped, not retuned, the acceptance item stays open
and no held-out data are generated. Held-out generation and scoring need a separate approval even after a go.

The scorer was dry-run on development outputs before this file was committed (no validation output existed); it
reproduced the development reading for dev1 and amendment A2's counts (4, 10, 2).
