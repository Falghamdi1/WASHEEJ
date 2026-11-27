# Program Phase 6: data audit and issue register

**All data are SYNTHETIC.** Nothing here describes a real bank or customer. Branch `p6-data`, 27 Nov 2026.

## How this audit was done

- **Existing results are cited, not rerun.** Phases 1 to 5 already measured before- and after-onset information by source
  (`03` §11, §12), and validation and test have each been scored once.
- **One new measurement: the artifact scan** (`python -m eval.p6_artifact_scan run`, tests in
  `tests/test_p6_artifact_scan.py`).
  - **Data:** v3.1 central **development** data only (`team_v41_central_dev1-3`: 3,000 customers, 240 of them decliners).
  - **What it compares:** every coded value of every event table, healthy customers against decliners.
  - **Its four checks:**
    - an event type found in one role only;
    - a calendar position found in one role only;
    - a step in a rate at onset;
    - payers or payroll branches that always leave entirely.
  - **Acceptance test:** it had to re-find the artifacts already known (`03` §6). It found all five, and the scan's
    thresholds were set so that it would. **The new information is in what else it found and what it did not.**
- **Status of each issue:**
  - **Fixed:** removed in the v3.1 generator, with evidence.
  - **Partly:** reduced, but a gap remains.
  - **Open:** synthetic data can fix it.
  - **Real data only:** no synthetic fix exists. Under D-7 these stay open.

## 1. Issue register

**Original generator (G2) issues** (`01` §5):

| ID | Issue | Source | Status | Evidence | v4 action | Test that proves the fix |
|---|---|---|---|---|---|---|
| I-01 | No counterparties | `01` L1 | Fixed | Transactions carry `counterparty_id` (`04` §3) | Keep | — |
| I-02 | Monthly grain only | `01` L2 | Partly | Generator is event level; **the product engine reads a derived monthly table** (`03` §4) | Keep events as the source; multi-frequency bank renderings | Canonical layer reproduces the monthly view exactly |
| I-03 | All flows derived from one series | `01` L3 | Fixed | Counts are event counts (`02` §1) | Keep | — |
| I-04 | Payroll as one total | `01` L4 | Fixed | `payroll_files` per cycle and branch | Keep | — |
| I-05 | One scenario per customer | `01` L5 | Fixed | About a quarter carry a second pattern (`03` §5) | Keep | — |
| I-06 | Fixed decline share, one calendar | `01` L6 | Partly | Out-of-time calendars (`05`); share fixed per dataset | Vary the base rate across fictional banks | Base rate by bank reported |
| I-07 | No availability time | `01` L7 | Partly | Interactions only; transactions visible on the day (`04` §4) | Feed lags and revisions for all sources | Replay test with late rows |
| I-08 | Onset at the end of the ramp | `01` K1 | Fixed | Onset at a 15% loss of latent share (`02` §4.1) | Keep | — |
| I-09 | Scripted notes for one role | `01` K2 | Fixed | Every note kind used in both roles (`tests/test_generator_v3.py`); text-only AUC 0.53 to 0.58 (`03` §6). The scan finds no interaction type, channel, sentiment or status in one role only (§3) | Keep | Artifact scan |
| I-10 | `employees_count` from future months | `01` K3 | Fixed | As-of value (`02` §2) | Keep | — |
| I-11 | Recovery scripted for every case | `01` K4 | Partly | Recovery drawn with a probability (`02` §5 P13) | Keep | — |
| I-12 | Look-alikes for some families only | `01` K5 | Partly | 12 healthy patterns; **no healthy customer loses a whole payroll branch** (§3) | Healthy branch closures and partial moves | Artifact scan |
| I-13 | One team writes and judges | `01` K6, `03` §15 | **Open** | No reviewer available (D-6) | Assumption register; review pack prepared for later | — |

**Artifacts found in v3.1** (`03` §6, `09` §5):

| ID | Issue | Source | Status | Evidence | v4 action | Test that proves the fix |
|---|---|---|---|---|---|---|
| I-14 | Renewals for healthy customers only | `03` §6 | **Open** | 5.3% of healthy customers, 0 decliners | Renewals in every role at stated rates | Scan: no `one_role` |
| I-15 | Early repayment for decliners only | `03` §6 | **Open** | 9.6% of decliners (all after onset), 0 healthy | Healthy early repayment (cash surplus, refinancing within the bank) | Same |
| I-16 | Own-account transfers on a month's last day for leakers only | `09` §5 | **Open** | 11.7% of decliners (5.8% before onset), 0 healthy | Last-day sweeps as a treasury habit in healthy customers too | Same |
| I-17 | Late payroll files jump at the first payroll loss | `09` §7.1 | **Open, wider than recorded** | Late share after onset 28% to 30% in **P04, P07, P09, P10 and P11**, against 3.0% for healthy files; 2% to 6% before onset | Late files from causes that also hit healthy customers; no step tied to the loss | Scan: no `step` |
| I-18 | Payers leave whole | `10` §8.4 | **Open, wider than recorded** | Of payers losing 20% or more, the share that leave entirely: **0.82 to 0.95 in P01, P07, P08, P09, P11 and P12**, against 0.32 for healthy customers. Close to healthy in P02 to P06 and P10 | Partial redirection of a payer's volume, drawn per payer | Scan: no `whole` |
| I-19 | Payroll branches leave whole | `10` §8.4 | **Open** | 0.41 to 0.56 in P04, P07, P09, P10 and P11; **healthy branches never disappear** | Partial beneficiary moves; healthy branch closures | Same |
| I-20 | A replacement payer's ID carries a suffix | `09` §5 | **Open** (handled in features) | IDs reveal churn replacement | Opaque IDs at generation | Relabelling test |

**Realism gaps** (`04` §4, `05`):

| ID | Issue | Source | Status | Evidence | v4 action | Test that proves the fix |
|---|---|---|---|---|---|---|
| I-21 | Late, revised, duplicated feeds not simulated | `04` §4 | **Open** | Only missing months (`T_feed`) | Five coverage states (`13` §2.3), revisions, duplicates | DQ: each state present; the replay test holds |
| I-22 | Accounts, tickets, company events, external credit only as notes | `04` §4 | **Open** | — | Accounts table (needed for cross-bank keys); others stay as interactions unless an issue needs them | Schema tests |
| I-23 | POS as a daily total | `04` §4 | Open, low priority | — | Unchanged | — |
| I-24 | No calibration to public panels; money-in volatility 0.29 against 0.56 to 0.78 | `04` §4 | **Open** | Panels are not corporate | Calibrate volatility to a stated target range, written before generation | Realism report |
| I-25 | Footprint channels fixed across regimes; no masking confounders | `05` | Open | — | Unchanged in v4: changing them would tune signal strength | — |
| I-26 | Lead-time regimes are assumptions | `02` §4.3 | **Real data only** | No study of attrition lead times found (`03` §2) | Carried over unchanged | — |
| I-27 | Base rates (payer churn, multi-banking, look-alikes) are assumptions | `02` §3, `01` §8 Q2 | **Real data only** | — | Listed in the assumption register | — |
| I-28 | One bank schema | `fieldmap.py` | **Open** | One bilingual workbook | Canonical model, mapping prototype, fictional banks (Workstream 4) | Mapping tests |
| I-29 | Few decliners: about 240 to 320 per regime | `03` §15 | Open | Per-pathway figures are wide | Larger decline samples per split; base rate kept realistic per bank | — |
| I-30 | Outcome a bank would accept is unknown | `01` §8 Q3 | **Real data only** | — | Truth keeps onset, outcome and confirmed outcome separately | — |

## 2. Which signals carry information, and when [M]

This is measured on v3.1, central regime, and it reflects the generator's assumptions:

| Question | Answer | Source |
|---|---|---|
| Before onset, does any source separate decliners from healthy customers? | **No.** Each source alone gives customer AUC 0.49 to 0.53, and leaving any one out gives 0.52 to 0.54 (0.5 = none). A ceiling fitted on the same regime is also 0.53 | `03` §11.1, §11.2 |
| Which indicators cross a healthy 99th percentile for decliners with a 60-day precursor? | Payer count 5.5% against 2.5%; collections 7.7% against 3.8%; statement-request notes 15.4% against 8.6% | `09` §7.1 |
| In the favourable regime? | Weak early information that a central-fitted score cannot use (best 0.54) | `03` §11.1, §11.2 |
| After onset? | Strong: AUC about 0.96. Payers and payroll files carry part of the gain, and about half of it rests on whole moves (I-18, I-19) | `09` §7.5 (AUC); `03` §3, §11.3; `10` §8.4 |
| Why is early warning missed at 60 days? | When a 60-day warning is due, the median decliner has lost 2.5% of the business, inside ordinary monthly variation | `03` §12 |

**Signals that are useful only after onset in this generator:**
- early repayment (I-15);
- the late-payroll step (I-17);
- whole payer and branch losses (I-18, I-19).

Each is also an artifact. **The after-onset gain is therefore partly a property of the generator.**

## 3. Shortcuts and leakage

- **Leakage controls in place and passing [M]** (`03` §6):
  - static attributes alone: AUC 0.52 (limit 0.60);
  - replay test;
  - hidden truth stored apart;
  - availability time on interactions.
- **Shortcuts that remain:** I-14 to I-20.
  - The scan confirms each one, and shows I-17 and I-18 cover more pathways than were recorded.
  - Any feature reading facility events, day of month, file lateness or whole-unit loss can exploit them. Phase 4 already
    excluded or ablated them (`09` §5).
- **Clean in the scan:** no interaction type, channel, sentiment, status, transaction flow, coverage status, or
  first-of-month position is in one role only.
  - Largest gap: "long statement request", in 43% of healthy customers and 66% of decliners (40% before onset). This is a
    designed signal, not a one-role artifact.

## 4. Proposed data categories not supported by evidence

| Category | Evidence | Verdict |
|---|---|---|
| Credit inquiries by other lenders | Lead is a hypothesis (`01` §6.2). Access for a relationship team is not established. Removing them leaves AUC at 0.531 (`03` §11.1) | Keep switchable; **do not add weight** |
| Per-user digital sessions | No study; designed but not built (`04` §4) | Not added in v4 |
| Company events (contracts, acquisitions) | Mostly invisible to a bank; no study | Look-alike cause only, not a signal |
| Facility events | Utilisation leads **default** in published work (Norden & Weber, `03` §2), not attrition; in v3.1 they are artifacts (I-14, I-15) | Keep only after fixing roles |
| RM notes and interactions | Sparsely recorded; one team wrote notes and reader (I-13); text-only AUC 0.53 to 0.58 | Keep, with ablation |
| Counterparty payments, daily balances, payroll files | Support exists for **credit and retail default** (`03` §2), not corporate attrition. No pre-onset gain in this generator | Keep: they explain cases and enable after-onset detection. Earlier warning is not established |

**Adding a category is justified here only by explanation and after-onset value. Earlier warning from it would need real
data (I-26), which are not available (D-7).**

## 5. What this audit cannot answer

- Real lead times and base rates (I-26, I-27, I-30).
- Realism of the scenarios as a banker would judge them (I-13).
- Whether the scan's thresholds miss subtler shortcuts. Passing it is necessary, not sufficient, as `03` §6 already showed.
