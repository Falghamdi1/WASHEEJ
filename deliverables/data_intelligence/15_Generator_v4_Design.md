# Program Phase 6: generator v4 design, event-data assessment and assumption register

**SYNTHETIC DATA ONLY.** This is a design for approval. **No v4 code has been written and no dataset generated.** Branch
`p6-data`, 27 Nov 2026.

- **Inputs:**
  - the issue register (`14`, IDs I-xx);
  - the Architecture Review (`13`) and its decisions (`13` §9).
- **Binding constraints:**
  - no tuning towards a detection result;
  - difficult and impossible cases stay in;
  - hidden truth is stored apart;
  - `washeej/` and the v3.1 datasets are unchanged.

## 1. Goal and non-goals

**Goal:** remove the known shortcuts (I-14 to I-20) and add the realism the audit found missing, so that Program Phase 7 is
tested on data that does not hand it answers. The data must also degrade the way real feeds do (I-21), and come from banks
that differ (I-28).

**Non-goals, written before any v4 data exist:**
- v4 does **not** aim to make early warning detectable.
  - The four lead-time regimes, footprint probabilities and footprint channels are carried over **unchanged** from v3.1
    (I-25, I-26).
  - Changing them would set the answer to Phase 7's question.
- **Early warning stays impossible by construction for some decliners:**
  - those with no precursor (30% in central);
  - abrupt exits;
  - those whose footprint is below ordinary variation.
- **Removing artifacts will probably lower after-onset detection.** About half the after-onset gain rested on whole moves
  (`10` §8.4). That is the expected and intended cost.

## 2. Changes, each tied to an issue

| # | Change | Issues | What changes in the mechanism (v3.1 → v4) | Target, fixed now; checked by the artifact scan or DQ |
|---|---|---|---|---|
| C1 | Partial payer migration | I-18 | A payer redirects either all of its volume or a drawn share of it, in stages. Healthy payers also change their volume partly (contract size), not only by whole churn | Mechanism checks, not a target share: partial moves occur across the whole range in decliners and healthy customers; leaving entirely is neither certain nor one-role for any pathway; no `whole` flag in the scan |
| C2 | Partial payroll changes | I-19, I-12 | Decliners move a drawn share of a branch's beneficiaries over 1 to 4 cycles. Healthy customers close or downsize branches at a base rate | Partial beneficiary moves across the range; healthy branch closures exist; no `whole` flag |
| C3 | Late payroll files without a step | I-17 | v3.1: late chance 3%, plus 30% as soon as any payroll share is lost (`team_generator_v3.py`, line 422). v4: per-customer lateness propensity plus operational bad months, in every role; a payroll move raises it by a drawn factor of 1 to 2 (an assumption), never as a step | No `step` flag (under 5× healthy after onset) |
| C4 | Facility events in every role | I-14, I-15 | Renewals for any customer with a facility, including decliners before their outcome. Early repayment also from healthy cash surplus and refinancing within the bank | No `one_role` flag on facility events |
| C5 | Month-end sweeps as a treasury habit | I-16 | A share of healthy customers sweep to own accounts elsewhere on the last day of the month | No `one_role` flag on calendar positions |
| C6 | Opaque counterparty IDs | I-20 | Replacement payers get fresh random IDs | Relabelling test |
| C7 | Realistic feeds | I-07, I-21 | `available_at` on every source. Per-source delivery schedule; late batches; revised amounts (restated later, with a revision record); duplicates; partial days; a bank-wide outage | All six coverage states present (`canon/coverage.py`); replay test holds with late and revised rows |
| C8 | Accounts table | I-22, I-28 | 1 to 6 accounts per customer by size; transactions keyed by account | Canonical join test (`canon.mapping.attach_customer`) |
| C9 | Customer-specific volatility | I-24 | Wider spread of money-in volatility across customers. Target range fixed before generation (§5, decision V-2) | Realism report against the range |
| C10 | Temporary liquidity pressure that recovers | look-alikes | New healthy pattern `T_liquidity`: balances and payments dip, then recover within 1 to 3 months, with no relationship loss. Distress (P13) and recovery (R14) are kept | Scan; recovery labelled negative (`13` §5.5) |
| C11 | `first_observable_at` per source | `13` §5.3 | Hidden truth only: the first date a footprint's simulated size exceeds 2 × that customer's simulated noise in the source. Generator quantities only; never used to select or tune | Present for every decliner with a footprint |
| C12 | Fictional banks | I-28, I-06 | **Each bank is its own population:** its own customers, decliner share, available sources and frequency. Each is delivered in its own schema, as in `tests/p6_banks.py`, extended. A: full event level. B: monthly only. C: account-keyed, signed amounts, late feeds. D: no payroll files or interactions. Bank E (unseen schema) is generated only with the sealed test | Mapping tests; per-bank coverage; bank E only at the sealed test |
| C13 | Enough decliners per bank | I-29 | 1,500 customers per bank and dataset. At 6% to 12% that is about 90 to 180 decliners per dataset, or 270 to 540 per bank and split over three seeds (v3.1: 240 per regime and split) | Counts reported per bank |

**Unchanged from v3.1:**
- the onset definition (15% loss of latent share);
- the pathway list P01 to P13 and R14, and the twelve look-alikes;
- the shared note pool;
- the regimes;
- out-of-time calendars;
- test-only variants;
- the separation of hidden truth.

## 3. Event-level and temporal data: assessment (Workstream 3)

Measured statements are synthetic (v3.1). "Explains" means it helps the agent tell causes apart.

| Source | Adds | Realism and limits | Keep in v4 |
|---|---|---|---|
| Transactions with counterparties | Who stops paying; supplier payments continue while collections fall (moving away, not shrinking). After-onset gain [M] (`03` §3) | Whole-payer artifact (I-18). Counterparty bank and ownership of external accounts may be unknown at real banks (`01` §8 Q4) | Yes, with C1, C6 |
| Daily balances | Buffer drain inside the month; sweeps | No information before onset in v3.1 [M] (`03` §11.1). Real banks have them | Yes |
| Payroll files | Late, split or reduced files: an explanation for payroll moves | Step artifact (I-17), whole branches (I-19); access to WPS data must be confirmed (`01` §8 Q4) | Yes, with C2, C3 |
| Facility events | Refinancing and distress | Artifacts I-14, I-15; utilisation leads **default** in published work, not attrition | Yes, with C4 |
| Product usage (POS, digital) | Channel moves; disengagement | Daily POS total only (I-23); digital monthly | Unchanged |
| Interactions and notes | Complaints, price talks, competitor mentions | Recording lag exists. One team wrote notes and reader (I-13); text AUC 0.53 to 0.58 [M] | Unchanged |
| Monthly aggregates | What the product engine reads today | **A derived view** of the event tables in v3.1 and v4. Some banks may deliver only this (bank B) | Derived, plus the monthly-only bank B |

**Conclusion:**
- Event-level data are needed to **explain** a case (who, where, which branch), and they drove the after-onset gain.
- **No event source added information before onset in this generator.** Whether one does in reality is a question for real
  data (I-26), which are not available (D-7).
- v4 keeps events as the source of truth because explanation and after-onset detection need them, not because they were
  shown to warn earlier.

## 4. Datasets and splits (proposed)

| Split | Seeds | Regimes | Status |
|---|---|---|---|
| Development | 81001-81003 | pessimistic, central, favourable | Generated after approval and freeze |
| Validation | 82001-82003 | same | Generated after the freeze |
| Sealed test | 83001-83004 | same, plus bank E | **Not generated** until a Phase 7 candidate is frozen (D-5) |

- **Optimistic is dropped** to save disk (about 31 GB free); it lay between central and favourable in every v3.1 result
  (`03` §12). Decision V-3.
- **Rough size:** each seed produces four banks of 1,500 customers each, about 100 MB per bank (64 MB per 1,000 in v3.1).
  - 4 banks × 3 regimes × 6 development and validation seeds is about 7 GB, against about 31 GB free.
  - The v3.1 datasets stay as they are.

## 5. Assumption register (replaces the domain review step under D-6)

Every value below is an **assumption** unless a source is named. None is calibrated on real corporate data. The full
register is written by the generator into each dataset's `meta/assumptions.json` at freeze.

| Parameter | v4 value | Basis |
|---|---|---|
| Lead-time regimes (share without footprint, lead) | As v3.1: 45/30/10% without footprint; 0-2, 0-4, 2-8 months (pessimistic, central, favourable) | Assumption (`02` §4.3) |
| Onset | 15% loss of latent relationship share | Design (`02` §4.1) |
| Payer redirect | Whole with probability 0.35, otherwise a share drawn U(0.2, 0.9), in 1 to 3 steps | Assumption. Real behaviour is unknown (I-26). Its effect on after-onset detection is unknown, and wholeness is not made uninformative by design |
| Healthy payer volume change | Yearly factor log-normal (sd 0.25), plus churn 10-20% a year | Churn as v3.1 (`02` §5); volume change an assumption |
| Payroll move | Share of a branch's beneficiaries U(0.2, 1.0), over 1 to 4 cycles | Assumption |
| Healthy branch closure or downsizing | 3% of branches a year | Assumption |
| Late payroll file | Customer propensity, mean 3%; bad month 5% a year (late chance 30% that month); payroll move multiplies by U(1, 2) | 3% as measured in v3.1 healthy files (`14` I-17); the rest assumptions |
| Facility renewal | Yearly for every customer with a facility, in all roles; decliners renew until outcome with probability 0.7 | Assumption |
| Early repayment, healthy | 2% of customers with a facility a year | Assumption |
| Month-end sweep habit | 15% of healthy customers; leakers as in v3.1 | Assumption |
| Feed: late batch | 3% of source-months, 1 to 10 days late | Assumption |
| Feed: revision | 1% of source-months, restated 5 to 30 days later | Assumption |
| Feed: duplicates; partial days | 0.5% of rows; 1% of days | Assumption |
| Feed: outage | One per bank a year, 1 to 3 days, all sources | Assumption |
| Accounts per customer | 1 to 6, by size | Assumption |
| Decliner share by bank | A 6%, B 8%, C 10%, D 12% (v3.1: 8%) | Assumption; varied so precision is seen at several base rates (I-06) |
| Money-in volatility | Median, over healthy customers, of the standard deviation of the monthly log change in money in: 0.35 to 0.50 (v3.1: 0.29). **Wording corrected 27 Nov 2026:** an earlier version said "coefficient of variation", but 0.29 and the panels' 0.56 to 0.78 are this measure (`04` §6). Set by `VOL_SCALE` = 0.32: 0.43 on calibration seed 90001 | Assumption; public panels give 0.56 to 0.78 but are not corporate (`04` §4). Decision V-2 |
| `first_observable_at` threshold | Footprint above 2 × the customer's simulated noise | Design; hidden only |
| `T_liquidity` | 4% of healthy customers; dip of 20-50% in balances; recovery in 1 to 3 months | Assumption |

## 6. Tests before any v4 data are used (written first)

1. The artifact scan on v4 development data returns **no** `one_role`, `step` or `whole` flags. The v3.1 scan still finds
   its five artifacts, as a control.
   - **Passing this is partly by construction.** The v4 mechanisms are designed against thresholds chosen to catch the
     v3.1 artifacts, so the scan shows those artifacts are gone. It does not show that no other shortcut exists.
2. Replay test: features at T are unchanged when rows available after T are deleted, including late and revised rows.
3. Static attributes alone: AUC ≤ 0.60. Text alone: reported. Separation tests extended to the v4 module and `canon/`.
4. Every coverage state occurs. A missing month is never zero activity in the canonical view.
5. Banks A to D round-trip through `canon/` to the canonical totals, with no silent wrong critical mapping.
6. `first_observable_at` exists for every decliner with a footprint, and is never earlier than the footprint start.
7. **The v3.1 datasets and the product are unchanged:** hashes of the v3.1 datasets, `git diff data-intelligence --
   washeej` empty, full suite passing.

## 7. Phase 6 deliverables: status

| # | Deliverable | Status |
|---|---|---|
| 1 | Data audit and remaining limitations | **Done:** `14` |
| 2 | Canonical schema implementation | **Prototype done:** `canon/` (catalogue, mapping, coverage). **Limits:** <br>- "No silent wrong critical mapping" holds **by rule**, because every critical field goes to a person; it is not an achievement. <br>- Every fixture header is in the catalogue's name lists, which the same team wrote, so the fixtures test transforms and plumbing, not discovery of an unseen schema (that is bank E). <br>- Value profiling and reconciliation checks (`13` §2.2) are not built yet. |
| 3 | Versioned improved generator and dataset | **Designed here; awaiting approval** |
| 4 | Data-quality and leakage test suite | **Partly:** artifact scan (`eval/p6_artifact_scan.py`), canon tests. v4 tests in §6 after approval |
| 5 | Signal availability and discrimination report | **v3.1 part in `14` §2.** v4 part after generation: availability (`first_observable_at`) and discrimination reported **separately**, by scenario, sector, size, decline type and data condition |
| 6 | Cross-bank mapping prototype | **Done as a prototype:** `canon/` with four bank renderings. Auto-accepted fields are listed in the mapping for a person to sign off. Same limits as row 2 |
| 7 | Independent banking-domain review pack | After v4: blinded timelines, scenario catalogue, assumption register. **No reviewer is available (D-6)** |
| 8 | Phase 7 handover | After v4 |

## 8. Points in the Phase 7 to 9 briefs that conflict with standing decisions (for later; not blocking Phase 6)

- **Phase 8, "test a stronger API model":**
  - conflicts with the local-model-only decision (17 Nov 2026, CLAUDE.md build defaults);
  - a provider interface already exists (`washeej/llm/backends`);
  - any API path needs your explicit decision.
- **Phase 7 scenario names:** "S09 distress" and "S14 recovery" are names from the old generator.
  - On v3.1 and v4 data they correspond to P13 and R14. That correspondence, and the 0.5-point and 2% false-positive rules,
    will be restated for the v4 stress set before scoring.
- **CatBoost** would be a new dependency; HistGradientBoosting is already in scikit-learn.
- **Independent, Arabic and banking-expert review** are not available (D-6). Phases 8 and 9 will report those columns as
  "not reviewed".
- **Phase 9** brings everything into the product.
  - The product engine, `main` and the demo stay untouched until then.
  - Phases 6 to 9 run past the onsite days of 28 to 30 Nov.

## 9. Decisions needed

| # | Decision | Recommendation |
|---|---|---|
| V-1 | Approve changes C1 to C13 and the non-goals (§1, §2) | Yes |
| V-2 | Money-in volatility target: median sd of monthly log change 0.35 to 0.50 (label corrected, see §5) | Yes; it is an assumption either way |
| V-3 | Regimes: pessimistic, central, favourable (drop optimistic) | Yes, for disk space |
| V-4 | Build the v4 module outside `washeej/` (as `canon/` is), so the production code and its score cache are untouched | Yes |
