# Missing source v2: audit

**All data are SYNTHETIC.** Fictional customers, not STC Bank data; nothing here measures a bank. Written 21 Dec 2026 on
the local branch `missing-source-v2` (from `main` = 1e530ea). **Nothing under `washeej/` changed.** Every figure names
its switch, code and dataset; figures from different switches are not mixed. The protocol that follows is
`27_Missing_Source_V2_Protocol.md` (draft).

The item: *missing data are never read as zero*. A feed that did not arrive must never be read as zero, as a value or
as evidence. It is the one Stage 4 acceptance item not met (`18_Stage4_Results.md` §1).

## 1. Summary

1. **Part M failed for a reason doc 31 had already named.** Rule C asked only whether a missing check could have
   counted *against the verdict*. It never asked whether the check could have counted *for a rival*. The verdict rule
   is relative: the top score must reach tau **and** lead the second by delta. Losing a rival's support therefore creates
   a verdict just as losing counter-evidence does. ALM-02428 is that case (§2.2, with its numbers).
2. **Unmarked gaps got through twice.** A rule acts only on gaps that are marked. A missing product register read as
   "short history" (found and fixed during the Part M build). A missing coverage table (ALM-04530) was left open by the
   freeze.
3. **Today, with every switch off, the 29 Nov audit reproduces exactly** (26 of 27 variants identical; the 27th differs
   only in a scope label from R1). So every failure class is still there: 217 created verdicts and 65 moves to seasonal
   over 27 removals of 752 dev1 cases (§3). With the deployed G+E the audit is **identical** on every variant: E types months the coverage table marks as not received, but a stopped feed is a NaN in a month the table still calls received.
4. A design must close both channels (lost counter-evidence and lost rival support), mark every gap, leave complete
   data untouched, and be tested on enough alerts of the kind that failed (§4).

## 2. Why Part M failed

### 2.1 The mechanism

`washeej/diagnose.py`: score(h) = clip(support − against, 0, 1); a verdict needs top ≥ tau (0.3) and top − second ≥
delta (0.2). A source that disappears can create a verdict in four ways:

| # | Channel | Example | Rule C (Part M) |
|---|---|---|---|
| 1 | Counter-evidence against the winner disappears | arrears missing: "no sign of strain" goes, 38 inconclusive → contraction | **covered**: subtracts the most the missing check could have counted against the verdict |
| 2 | Support for a rival disappears | ALM-02428: the calendar check's seasonal support goes, deterioration is left ahead | **not covered**: doc 31 §2: "C looks only at lost counter-evidence, not at lost support for a rival verdict" |
| 3 | The missing source is read as a value (`states`) | a stopped POS feed read as −100%, peers too, so "moves with its sector" (seasonal) | covered by F2 to F6 (marks instead of values) |
| 4 | The missing source is not marked | product register read as "short history"; coverage table absent | not covered by any rule: no mark, no trigger |

Rule C's own test (doc 31 §4, dev1, switch D) showed 0 created verdicts. No case of channel 2 showed up among dev1's 752
sampled alerts. Alerts on a removable measure were common there (407 of 752; average balance alone 221), but the
full-data verdicts included only one seasonal, and lost seasonal support is what channel 2 needs most. val2's sample
had 11 seasonal verdicts, and one of them is ALM-02428.

### 2.2 ALM-02428, in numbers

Rerun today (21 Dec, `WASHEEJ_AGENT_S4=M`, val2, code 1e530ea's `washeej/`; `eval/msv2_alm02428.py`, read-only, no hidden label). The
alert is on average balance, tier "alert", as of 2027-04-30.

| | Seasonal: for / against → score | Deterioration: for / against → score | Verdict | Rule C |
|---|---|---|---|---|
| Full data | 1.15 / 0 → 1.0 (calendar check: 0.7 + 0.45) | 0.9 / 0.3 → 0.6 (own transfers 0.9 for; money in steady 0.2 and digital steady 0.1 against) | **seasonal**, margin 0.4 | — |
| Average balance removed (never, and stopped) | 0 / 0 → 0 (calendar and sector "not received") | 0.9 / 0.3 → 0.6 | **deterioration**, margin 0.6 | marks: calendar, sector, persistence. Bound against deterioration: persistence 0.3 → score 0.3 ≥ tau, margin 0.3 ≥ delta: **stands** |

Nothing *against* deterioration was lost except the possible persistence item. What was lost was 1.15 of support for
seasonal, the full-data winner. A two-sided rule would raise seasonal by the most the calendar and sector checks can give
it (0.7 + 0.45 and 0.5), clipped to 1.0, against deterioration's 0.3: inconclusive.

### 2.3 Unmarked gaps (channel 4)

- **Product register removed** (dev1, Part M before 8722880): 5 created verdicts, one of them deterioration → seasonal.
  The calendar, sector and persistence checks said "short history" with no mark. Fixed before the freeze by marking
  "the product register did not arrive".
- **Coverage table removed:** ALM-04530 (dev1), ALM-03419 and ALM-05400 (val2), inconclusive → deterioration. Without
  the table, months not received read as zeros and the product says so ("reported zeros are taken as observed zeros").
  A trigger for "no coverage table" would fire on every dataset without one (weekly `dev`, lab, imported). The user kept
  this open at the freeze (17a §1, item 2); it was the allowed exception of rule (g).

### 2.4 Complete data (no source removed)

F2 drops a sector peer with a month not received from the sector median. Without F2, that peer's month counts as zero in
the median, which is itself a missing month read as zero, for *another* customer's alert. With M on, against off:
dev1 changed items on 2,024 alerts (2,007 only because a peer was flagged), with two moves on healthy customers (one
inconclusive → deterioration, one concern monitor → early warning); val1-3 changed items on 2,191, 1,801 and 1,685
alerts, with **no** verdict or concern move; rule C withheld nothing on any of the four. The Stage 4 protocol had no
acceptance line for this group, so the dev1 false alarm was argued after the fact.

### 2.5 Months the coverage table marks not received

In the raw monthly table these months hold zeros (dev1: 112 customer-months flagged "missing", every value column 0).
They are not read as zero in most places: `TeamContext.upto()` drops them, the long panel makes them NaN, and outcome
tracking drops them too (read from the code, 21 Dec). The one place a zero is counted is the window sum in
`_pred_change` (calendar and sector checks): the expected value of a NaN month is kept and its actual value is skipped,
so the stated change counts it as zero (doc 29 §4.1 item 2). The sector median has the same flaw through peers. F2
fixes both and, under M, marks them, so C2 would act on them. The data-coverage check also counts 0.5 against every
hypothesis when an own month is flagged. A feed that delivers zeros while the table says "received" cannot be told from
real zeros; no rule can catch it, and the protocol names it as a limit.

## 3. What remains today

Phase 8b audit (`eval/p8b_audit.py`, unchanged), dev1, 752 cases, 27 removals, run 21 Dec on this machine with
`washeej/` equal to `main` (checkout `post-hackathon` at bc3fa4e, whose `washeej/` matches 1e530ea; one file,
`washeej/gate_s4.py`, differs only in line endings in that working tree and was not touched). Output
`data/processed/analysis_results/data_intelligence/p8b_audit_S4off.json` (untracked; `_S4GE` for G+E). Counts are cases.
"Created" = verdict without the source is neither the full-data verdict nor inconclusive.

| Source removed | Switch off: what fails | Created verdicts (never / stopped) |
|---|---|---|
| Arrears | distress check silent (292); product usage still says "with no arrears" (29) | 38 / 38, all inconclusive → contraction |
| Own transfers | (marked unavailable) | 12 / 12 (11 → deterioration) |
| Failed transactions | (marked unavailable) | 4 / 4 → deterioration |
| Outflows | (marked unavailable) | 3 / 3 → deterioration |
| POS | product usage silent (53); stopped: sector (47), persistence (47) and calendar (13) state values | 4 / **32 (30 → seasonal)** |
| E-commerce | product usage "no e-commerce channel" (53); stopped: sector (35), persistence (44) | 7 / **32 (28 → seasonal)** |
| Average balance | stopped: calendar, sector, persistence state values (173 each) | 2 / 2, all → seasonal |
| Digital | engagement silent (373); stopped: calendar, sector, persistence (63 each) | 5 (1 → seasonal) / 4 |
| Payroll | product usage silent (25); stopped: calendar, sector, persistence state "−100%" (44 each) | 0 / 0 |
| Interactions | interactions "No recorded interactions" (752); service quality counts complaints as zero (501); product usage (11 states, 15 silent) | 3 / 3 |
| Product register | product usage "0 products held" (707), silent (5) | 5 (1 deterioration → seasonal) |
| Recorded headcount | product usage **crashes** (`ValueError`, 650 calls) | 3 |
| Credit use | distress check "0.0% used" (4) | 0 / 0 |
| Loan balances | product usage silent (4) | 0 / 0 |
| Coverage table | (marked unavailable; zeros taken as observed) | 1 |
| **Total** | silent 1,529, states 4,434 (case × tool); gate failures **0**: the gate checks that a figure comes from a tool, not that the tool had data | **217; 65 to seasonal** |

Also present with every switch off: the card-sales calendar `KeyError` (44 of 752 cases; F1, left off by the user on
17 Dec) and the detector's product-stop signals from a stopped feed (payroll 821, POS 353, loan balances 388 customer ×
product pairs at the last sampled month; frozen, outside the investigation path).

**With G and E on** (`WASHEEJ_AGENT_S4=GE`, the deployed setting, same run otherwise): every variant is identical to
switch off in tool classes, verdict, scope and concern moves, gate result, failures and per-alert verdicts. G checks
wording; E types the coverage table's not-received months and tool errors. Neither sees a feed that stopped while the
coverage table still says "received", so neither changes this audit.

## 4. What a design must handle

| # | Requirement | Evidence |
|---|---|---|
| H1 | **Both channels.** When a source is missing, a verdict stands only if it would still stand had the missing checks gone against it *and* for each rival, as far as their existing strength limits allow | ALM-02428 (§2.2) |
| H2 | **Every gap marked.** Every item that can differ when a source is missing is either marked `missing_source` or unchanged; no "short history", "no peers" or value stands in for a feed that did not arrive | register case, ALM-04530 (§2.3) |
| H3 | **The coverage table itself** needs a decision in advance: allowed exception or new trigger | ALM-04530, ALM-03419, ALM-05400 |
| H4 | **The 4 seasonal, 38 arrears and 11 own-transfer cases** (doc 30, switch D) have one cause, evidence against a verdict disappearing with its source. Rule C's dev1 audit (M on) removed them all: no move to seasonal or contraction. H1 must keep that | §3; roadmap 15 Dec |
| H5 | **Complete data untouched**, except where a peer's month is not received (F2): a pre-written line for that group, with guardrails 4 and 5 counting its moves | §2.4 |
| H6 | **Audit power:** enough alerts with a full-data verdict (seasonal above all) in the audit sample, so channel 2 is exercised before held-out | §2.1 |
| H7 | **Alerts on their own removed measure** counted or excluded, decided in advance | ALM-02428 |
| H8 | **Byte-identical when off**, against both the code default (S4 unset) and the deployed G+E | D1, 16 Dec |
| H9 | **Scope stated:** the detector's product-stop rule, the weekly ledger, mid-history gaps and a one-customer interaction stop are outside, or each is tested | §3; doc 29 §4.4 |

## 5. Limits

The audit removes whole feeds at once, on one development dataset (dev1), one source at a time. dev1 is the dataset the
problem was found on, so these are counts of failure, not evidence about new data. A real feed may fail differently.
The ALM-02428 rerun is a single alert.
