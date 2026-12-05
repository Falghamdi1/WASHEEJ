# Program Phase 8a, step 1: harness, starting values, held-out size

**All data are SYNTHETIC.** 29 Nov 2026, branch `p8-agent`. Protocol: `25_Phase8_Protocol.md` section 7, step 1.
**No rule has been designed or changed, and nothing under `washeej/` differs from adde39d.**

Reproduce: `python -m eval.p8_agent cases --split dev`, then `count`.

## 1. Checks

| Check | Result |
|---|---|
| T1: the harness on val1-3 | The case table equals the one behind `12` §6 (16,786 alerts, all columns); the §6.7 figures for renewal, restructuring, treasury and distress are reproduced |
| T2: switch-off reference | Recorded for `team_v1` (200 alerts), `team_v41_central_val1` (5,652) and weekly `dev` (324) in `tests/fixtures/p8_off_fingerprints.json`; re-computed and matched |
| T3: `gate.py` unchanged | Passes |
| T5: nothing under `washeej/` reads hidden files | Covered by `tests/test_simulator_and_separation.py` (not re-run here: no file under `washeej/` changed) |
| Pass rules and guardrails | Coded in `eval/p8_agent.py` (`judge`) and tested before any case was counted |
| Pattern start dates (hidden, re-derived) | Equal the first missing month for all 134 feed-gap customers on development and 112 on validation; the harness now checks this on every run. Added after the first count, which it left unchanged |
| Pairing and validation guards | Switch off and on must be paired on the same alert. Switching a part on over validation needs the frozen commit, no uncommitted change, and allows one judgement per switch |

## 2. Starting values (development, switch off, "after" unit)

| Part | Measure | Start | By scenario |
|---|---|---:|---|
| A | Deterioration verdict on renewal, restructuring, treasury | 147/347 (42%) | renewal 61/129 (47%), restructuring 48/131 (37%), treasury 38/87 (44%) |
| B | Contraction verdict on distress | 25/58 (43%) | - |
| C | Single-product decline: deterioration **and** single-product scope | 23/79 (29%) | P04 payroll 0/35, P05 facility 11/23, P06 POS 12/21 |

To pass, A needs at most 32%, B at least 58%, C at least 44% (the same size of change on held-out data), with the
interval and guardrail conditions of `25` §5.

**What differs from the figures that motivated the phase:**
- **Distress is recognised far more often than "1 of 12" suggested.** That figure used the first alert from nine months
  before onset to two after; read from the onset month to five months later, it is 25 of 58 on development data. The two
  are different units on different datasets, so they are not a before-and-after. Distress is read as deterioration in 1
  of 58; the usual miss is inconclusive (31).
- **Part C is mostly a payroll problem:** no payroll-only decline (P04) is given both a deterioration verdict and
  single-product scope. Step 2 has to separate the two failures (no verdict, or wrong scope). From reading the code (not
  yet measured): `diagnose._scope` returns single-product only for a product-dormancy trigger or POS evidence, with no
  payroll or facility branch. It is shared with the weekly path.

## 3. Held-out size

The sizing rule gives **6 seeds, 72014-72019** (expected cases: A about 694, B about 116, C about 158). Not generated.

## 4. Practical note

Building the case tables with three workers while tests were running ran out of memory. The harness now defaults to one
worker.
