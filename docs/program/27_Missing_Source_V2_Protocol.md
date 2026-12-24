# Missing source v2: protocol (APPROVED 21 Dec 2026)

**APPROVED by the user on 21 Dec 2026** ("Approve as recommended"): V-D1 to V-D7 as recommended in section 1, on the text of commit `f581b73`, unchanged. From here, sections 5, 6 and 7 are fixed; any change is a dated amendment with the user's approval. Next: tests first (section 8). Turning v2 on, pushing or merging are separate asks.

**Amended 22 Dec 2026, at the development check (section 9), before any validation data exist:** A1 the one allowed revision (C2's against limit for `usage:other`), A2 Arabic text judged with Part G and E on, A3 the V4(c) wording matched to doc 30. Approved by the user ("Approve all three as recommended").

**All data are SYNTHETIC.** Nothing here measures a bank, STC Bank or a real customer. Written 21 Dec 2026 on the local
branch `missing-source-v2` (from `main` = 1e530ea). Audit behind it: `26_Missing_Source_V2_Audit.md`. **Nothing under
`washeej/` has been written for v2, no test exists yet, no seed has been generated and no v2 case has been scored.**
Once approved, the acceptance items (section 5), the split (section 6) and the pass rules (section 7) do not change. A
change after approval is a dated amendment with the user's approval, recorded before the data it would affect exist.

**Goal.** The one Stage 4 acceptance item that failed: *missing data are never read as zero* (a feed that did not
arrive is never read as zero, as a value, or as evidence). Stage 4 Part M carried it and failed validation item (g) on
ALM-02428 (`18_Stage4_Results.md` §5). v2 is a new attempt with new seeds; Part M stays dropped and is not retuned.

**Scope of the claim, fixed now.** The monthly investigation path only (team datasets: tools, diagnosis, report, gate).
Not covered, named in advance: the detector's product-stop rule, which reads a missing value as "not used"
(`29_Phase8b_Audit.md` §4.3; frozen); the weekly ledger; a gap in the middle of the history outside the months a tool
reads; an interaction feed that stops for one customer only (it cannot be told from a quiet customer); a feed that
delivers zeros while the coverage table says "received" (nothing in the data can tell it from real zeros). A pass would
let the item be called met **for the monthly investigation path, within these limits**, not for the whole product.

## 1. Decisions for the user (one recommendation each)

| # | Decision | Recommendation |
|---|---|---|
| V-D1 | The rule that stops a missing source from creating a verdict | **C2, two-sided worst case** (section 2). It is the only candidate that blocks lost rival support, the mechanism that failed Part M, and it adds no new number |
| V-D2 | The coverage table itself absent (ALM-04530; ALM-03419 and ALM-05400 on val2). Without it the product cannot tell a zero from a month not received; it already says so ("reported zeros are taken as observed zeros") | **Named exception**: created verdicts in that variant are allowed, counted and reported. A "no coverage table" trigger would withhold verdicts on every dataset without one (weekly `dev`, the lab and imported datasets). A per-source coverage record is a separate data-contract decision |
| V-D3 | Audit cases whose alert's own measure is the removed source (ALM-02428 was one) | **Counted**, as Part M's frozen rule did. A stopped feed of the measure an alert was raised on is exactly the case the item is about |
| V-D4 | Held-out split | **Val-split seeds 72030-72036** (7 datasets): the Stage 4 harness and role mapping already work there. The limit stays: same synthetic world as development. Alternative: test-split seeds 73015-73021 (unseen shapes and start months from 2027), stronger, but the guardrail harness has not been run on a team test split and would need checking before the freeze |
| V-D5 | Cost of the rule (verdicts withheld when a source is missing) | **Reported, no bar.** Withholding a verdict when a source that could decide it is missing is the intended behaviour; the costs are shown beside A and C on the same rows so you can judge before any turn-on |
| V-D6 | Feed stopped for **one customer** only (not in Part M's audit) | **Included as a third audit mode** (section 4.3), except interactions (named limit) |
| V-D7 | Permissions that approving this protocol gives | Changes under `washeej/` listed in section 3, only behind the new switch; adding those files to `POST_CLOSE_CHANGES` in `tests/test_s8_material.py`; registering the new seeds (section 6) in a new `eval/msv2_seeds.py` and in the allowed set of `tests/test_s2_harness.py` (as was done for Stage 4's held-out seeds on 17 Dec). Turning v2 on in the product, in deploy config or in the demo is **not** included; it is a separate decision after the held-out result |

Unchanged: the evidence gate (never loosened; v2 adds no gate rule), the detector, every threshold (tau 0.3, delta 0.2,
watch 0.4/0.3, scale 1.0) and risk definition, the generator (frozen v3.1), one agent, a person decides, no probability
on screen, local model only. F1 stays off (user, 17 Dec). `WASHEEJ_AGENT_S4` keeps its meaning; `M` stays the frozen,
dropped Part M.

## 2. Candidate rule: C2, two-sided worst case

**Trigger, as Part M.** Only an item a tool marks `missing_source: <check>` because its feed did not arrive (a NaN in a
received month among the months the tool reads, an empty interaction feed, an empty product register). "Short history",
"no baseline" and "too few peers" carry no mark and never trigger it.

**Rule.** Let V be the verdict the existing rule gives (not inconclusive) and K the set of marked checks. For each check
k there are two existing limits, read from the strength expressions in `washeej/team/tools.py` (with their `_clip`
caps), as Part M's table was:
- `AGAINST_AT_MOST[k][h]`: the most k can count against hypothesis h **in total on one alert** (Part M's table,
  unchanged; it already sums items that can occur together, for example the calendar check 0.9 + 0.35);
- `FOR_AT_MOST[k][h]`: the most k can count **for** h in total on one alert, summing every item k can give h at once
  (new table, same method; for example the calendar check for seasonal 0.7 + 0.45, the sector comparison for seasonal
  0.5, the interactions check for deterioration 0.5 + 0.25 + 0.4 + 0.15).

A bound on a single item is not enough: several checks give more than one item to the same hypothesis, and the property
below needs the per-alert total.

Recompute the scores with V's score lowered by the sum of `AGAINST_AT_MOST[k][V]` over K and every other hypothesis's
score raised by the sum of `FOR_AT_MOST[k][h]` over K (same clip to 0..1, same tau and delta, same tier). V stands only
if it is still top with score at least tau and margin at least delta; otherwise the verdict is inconclusive with one
reason line (Part M's line). Scores shown are unchanged.

**Why it closes the Part M gap.** Rule C lowered only V; it never asked whether the missing check could have held up a
rival (doc 31 §2 said so). ALM-02428 is that case (audit §2). **Property:** if every item that differs between the full
data and the reduced data is an unavailable, marked item, and every table entry is a true upper limit, the C2 verdict on
the reduced data is either the full-data verdict or inconclusive (the scores are sums clipped monotonically, so the
full-data scores lie inside the worst-case interval). So a created verdict can then come only from an **unmarked**
difference: a stated value (`states`), an unmarked "short history" (the register case fixed during Part M), or the
coverage table absent (V-D2). The audit measures exactly those.

No number is new or tuned. No other candidate is pre-registered; A (blunt) and C (Part M) are computed on the same rows
for comparison only. **At most one revision** of C2, on development data only, recorded with its reason before the
freeze.

## 3. What is built (only after approval; tests first)

- **New switch `WASHEEJ_MISSING_V2`**: on only when its value is `on` (case ignored); unset, empty or anything else is
  off. Read on every call. A separate variable so the deployed `WASHEEJ_AGENT_S4=GE` value is not touched.
- With v2 on: F2 to F6 and the `missing_source` marks run exactly as under Part M (`_gaps_on`, `_lost_m`, `_no_register`,
  `_missing` and the "not received" wording of money in versus out, own transfers and failed transactions); C2 replaces
  rule C. F1 stays with the Phase 8 switch only. If `M` is also set, v2 output is the same as with v2 alone (tested).
- Files: `washeej/team/tools.py` (the gates read the new switch too), `washeej/missing_source.py` (the `FOR_AT_MOST`
  table and C2), `washeej/diagnose.py` (C2 branch), a new `washeej/missing_v2.py` (the switch), and `washeej/i18n.py`
  only if a new sentence needs Arabic. Any change to `code_hash` makes cached engine scores show as missing (cost, not a
  result).
- `eval/` only: the v2 audit (`eval/p8b_audit.py` gains the stratum and the customer-only mode, section 4), the rule
  simulation (C2 beside A and C), the complete-data check, the guardrail judge (reused from Stage 4), seed guard.

## 4. The audit (the Phase 8b audit, extended)

1. **Sample.** The doc 29 sample (seed 20261129, six alert months spread over the data, up to 135 alerts a month)
   **plus a stratum**: every other alert in the dataset whose full-data verdict (v2 off, `WASHEEJ_AGENT_S4` unset) is seasonal, contraction or
   deterioration, up to 300 drawn by the same seed, seasonal ones first. Lost rival support needs a full-data verdict to
   lose, and dev1's sample had one seasonal verdict against val2's 11 (audit §2.1); the random part already holds many
   inconclusive alerts and alerts on removable measures.
2. **Sources and modes "never" and "stopped"** as in doc 29 (27 variants).
3. **Customer-only stopped** (V-D6): the last four months of the alert customer's own feed missing, peers complete,
   coverage still "received". All sources with a monthly column (not interactions, the register, recorded headcount or
   the coverage table).
4. **Created verdict:** on the same alert, the verdict without the source is neither the full-data verdict nor
   inconclusive. This counts both lost counter-evidence and lost rival support, and counts alerts on their own removed
   measure (V-D3).

## 5. Acceptance items (fixed before any code)

| # | Item |
|---|---|
| V1 | **Switch off identical.** With `WASHEEJ_MISSING_V2` unset: the Stage 4 T1 fingerprints (`team_v1`, `team_v41_central_val1`, weekly `dev`) are unchanged, and the same three datasets give byte-identical output with `WASHEEJ_AGENT_S4` unset **and** with `GE` against the branch start (1e530ea). Gate file pinned. Changed modules read nothing hidden |
| V2 | **Bounds are true limits.** (i) Read from the code: each table entry is the sum of the largest strength of every item its check can give that hypothesis at once, with the source lines cited in the table. (ii) A test over every alert of dev1-3 and val1-3, with and without each source removed: for every alert, check and hypothesis, the **summed** for strengths and the **summed** against strengths are at most the table entries. (iii) A property test on generated evidence sets: removing marked items never makes C2 give a verdict other than the full one or inconclusive |
| V3 | **Constructed cases** (unit tests, written before the code): ALM-02428's pattern (own measure removed, rival support lost) gives inconclusive; the 4 seasonal, 38 arrears and 11 own-transfer patterns of doc 30 give no created verdict; an alert-window month the coverage table marks not received (zeros in the raw table) gives no percentage and a marked item; a complete case gives the same verdict as off |
| V4 | **Audit**, every dataset it runs on, all three modes: (a) control identical; (b) silent 0; (c) `states` only doc 30's named exception (interactions removed, a product-usage closure item listing only non-lending products: payroll, card, POS) [A3]; (d) no tool failure except the card-sales calendar `KeyError` already present with full data and switches off (count reported); (e) gate failures 0; (f) **created verdicts 0**, except coverage table removed (V-D2: named, counted); (g) no case moves to seasonal |
| V5 | **Complete data** (no source removed, v2 on against off): C2 withholds no verdict on an alert whose own months were all received; on alerts where the customer and every sector peer have all months received, verdict, concern, scope, primary explanation and template report (English and Arabic) are identical to off; the peer-flagged group (F2 drops a peer with a month not received from the sector median) is reported on its own: verdict, concern and RM-routing moves by role |
| V6 | **Guardrails** 1 to 8 of `25_Phase8_Protocol.md` §5 and 9, 10 of `17a_Stage4_Freeze.md` §2, both units ("first" and "after"), v2 against off and GE+v2 against GE, unchanged limits. Guardrail 8 (gate failures, forbidden claims) is 0 |
| V7 | **Text.** New sentences carry no figure not in their values; missing items carry none; no "0 X", "no X" or "not rising" claim comes from a missing source; every template report passes the gate in English with v2 on (alone and with GE), and in Arabic with v2 on and GE [A2] |
| V8 | **Costs reported** (V-D5): verdicts withheld by C2 beside A and C, by role and source, on the audit rows; rule firings on complete data |

## 6. Data and seeds

Seeds already used or reserved, from a read-only sweep of every `meta/*.json` in the three worktrees on 21 Dec, the
seed registries (`eval/s2_seeds.py`, `eval/s6_seeds.py`, `eval/s4_agent.py`) and memory: 71001-71003, 72001-72003,
72011-72026 (72014-72019 reserved by Phase 8, never generated), 73011-73014, 81001-81003, 82001-82012 (82010-82012
reserved by Stage 6, unused), 83001-83012 (83009-83012 reserved by Stage 6, unused), 91001-91003, 95001-95999 (proposed
to Ahmad). None is reused.

| Use | Datasets | Status |
|---|---|---|
| Development (design, the one allowed revision) | dev1-3 (71001-71003) and **val1-3 (72011-72013)**, which count as development now: Part M's go / no-go ran on them and ALM-02428 is known | Exist |
| Validation, one go / no-go | `team_msv2_val_1..3`, seeds **72027-72029** (free in the sweep) | Generated only after the freeze |
| Held-out, scored **once** | `team_msv2_h_1..7`, seeds **72030-72036** (V-D4) | Generated only after a validation go |
| Regression only | `team_v1`, weekly `dev` | Exist |

- Generator identity check before generating (val1 regenerated under a new name, tables compared, library versions
  recorded), as in Stage 4. About 63 MB a dataset: 10 datasets, about 0.7 GB; C: has about 14 GB free.
- The audit runs on all three validation datasets and on held-out 1 to 3; complete-data and guardrail checks on all
  validation and held-out datasets. Labels are joined only in `eval/`, after verdicts exist.

## 7. Pass rules

- **Validation (one go / no-go):** V1 to V7 on the three validation datasets. Any failure: v2 is dropped, not retuned,
  and the acceptance item stays open. No held-out data are generated.
- **Held-out (scored once):** V4 on held-out 1 to 3; V5, V6 and V7 on all seven. Pass on every item: the acceptance item
  is met for the monthly investigation path within the limits in the header. Any failure is reported as it is.
- "No change adopted" and "the item stays open" are valid results.

## 8. Order of work (after approval)

1. Tests first (V1 to V3, V7), all failing where the code does not exist yet; commit.
2. Build behind the switch; tests pass; commit.
3. **Development check** (stop point): v2 audit on dev1 and on val2 (ALM-02428), complete data on dev1-3, C2 beside A
   and C on the same rows (V8), guardrails on dev. Report to you; the one allowed revision, if any, happens here.
4. **Freeze:** commit and record file hashes; the validation and held-out commands refuse to run on a changed `washeej/`
   or `eval/` file.
5. Identity check; generate 72027-72029; validation go / no-go.
6. On a go: generate 72030-72036; score once.
7. Report `28_Missing_Source_V2_Results.md`. Turning v2 on is your decision.

**Machine:** one job at a time under `eval.guarded_run`, in the background; Docker's WSL VM off for the full suite.
Part M's audit took about 31 minutes on 752 cases; with the stratum and the third mode, about one to one and a half hours per dataset (estimate).

## 9. Amendments (22 Dec 2026, at the development check)

Made at the section 8 step 3 stop point, before the freeze and before any validation or held-out data exist (seeds
72027-72036 not generated). Approved by the user on 22 Dec 2026: "Approve all three as recommended". Development
check results: SYNTHETIC; dev1-3 and val2 (`msv2_dev_check_report.md` in the session notes; raw outputs under
`data/processed/analysis_results/msv2/`, untracked).

| # | Was | Now | Why |
|---|---|---|---|
| A1 | C2 used rule C's against table, which has no `usage:other` row | C2 has its own against table: rule C's plus `usage:other` {deterioration 0.55, contraction 0.3}. Rule C's table (Part M, `WASHEEJ_AGENT_S4=M`) is unchanged | V2(i) read from the code: without the product register the POS branch of the usage check (tools.py L329, L331 at 1e530ea) cannot give its items, so the table was not a true limit. This is the one allowed revision; the numbers are the code's existing strengths, not tuned |
| A2 | V7: every template report passes the gate in English and Arabic with v2 on, alone and with GE | Arabic is judged only with GE on, the deployed setting; English as before | With S4 unset the Arabic templates already fail the gate with v2 off on every development alert («منافس», and "stated in the opposite direction to the cited evidence" on about 1,900 to 2,100 alerts a dataset); Part G fixes both. **Stated plainly: with S4 unset, v2 adds 16 extra Arabic opposite-direction gate failures (dev1 4, dev2 10, dev3 2)**, on peer-flagged alerts whose sector figure changed when F2 dropped a peer with a month not received; no new failure type. With GE, Arabic passes on every development alert, v2 on and off |
| A3 | V4(c): "the closed card item in product usage" | "a product-usage closure item listing only non-lending products: payroll, card, POS" | Doc 30 §2 names that exception; the short form was narrower than intended. All 19 `states` cases in the development audit (dev1 11, val2 8) are such items (payroll 11, card 5, POS 3) |

Nothing else in sections 5, 6 or 7 changes. Still separate asks: the V2(ii) bounds run, the seed generation code, the
freeze, validation, turning v2 on, pushing or merging.

Nothing is pushed or merged without your separate approval.
