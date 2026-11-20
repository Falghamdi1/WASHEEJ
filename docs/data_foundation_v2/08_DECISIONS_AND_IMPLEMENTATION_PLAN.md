# 08 · Decisions needed, dependencies and implementation plan

**Status:** Stage 1 ends here. **Nothing below starts without explicit team approval**, given per component. Approval of one component does not imply approval of the others.

## 1. Decisions for the team

Each decision has a recommended default.

| # | Decision | Options | Recommended | Who decides |
|---|---|---|---|---|
| Q1 | Scope for the 21 Nov submission | (a) full v2 (not feasible in 2 days); (b) **MVP slice** (§4); (c) keep v1 and present v2 as a design | **(b)**, with the full design shown as the roadmap | Faisal + team |
| Q2 | Approve the logical model (03) and the 4 added records (branches, terminals, products, sources) | approve / amend | Approve, with any field changes noted | Faisal, Randa |
| Q3 | Approve the scenario catalogue (06) as **simulation** definitions | approve per row / amend | Ahmed reviews every row; the MVP uses the 12 marked in §4 | **Ahmed** |
| Q4 | POS grain: terminal-day aggregate, or per-transaction for 10 showcase merchants | aggregate / both | Aggregate (both only if time allows) | Faisal, Dana (drill-down UX) |
| Q5 | Primary success metric | recall ≥ 60d at FPR ≤ v1, or median lead time | Recall at ≥ 60 days before outcome, at FPR ≤ v1 alert tier | Team |
| Q6 | Treat contraction as a separate task (T2), not attrition | yes / no | Yes | Ahmed |
| Q7 | Own-external ownership rule (verification basis, `verified_at`) | as proposed / stricter | As proposed, and flagged as an STC question | Ahmed |
| Q8 | Seeds: 301 / 302 / **303 final** / 304 prevalence; 2 test-only sectors | approve / change | Approve | Randa |
| Q9 | Download MBD-mini (~3.4 GB, CC BY 4.0) for calibration | yes / later | Later (post-hackathon) | Faisal |
| Q10 | Agent read-only record tools (01 §5) in the MVP | yes / later | 2 tools in the MVP (`get_source_records`, `get_coverage`), the rest later | Faisal |
| Q11 | New screens in the MVP | which of the 8 | Company profile (branch × product) + coverage panel + cases (light) | **Dana** |
| Q12 | DQ score weights (07 §1) | approve / change | Approve as an internal method | Randa |

## 2. Questions for STC Bank

These are additions to the review's §11.

1. Is **ownership of external accounts** knowable at the time? (beneficiary-name match, registered own accounts, or nothing)
2. Is payroll available at **branch and beneficiary level**, and is the Mudad/WPS status visible to the bank?
3. Is POS data available at **terminal-day level**, with terminal → branch mapping and the MID?
4. Are **virtual accounts** and **collection reports** used by merchants to identify payers?
5. Which systems carry **tickets, incidents and RM interactions**, and are they timestamped (created / resolved)?
6. What **confirmed outcome** would the bank accept? (payroll moved, terminals returned, account dormancy N days, a client statement)

## 3. Dependencies and interfaces for parallel work

| Owner (from the decks) | Needs from the data foundation | Contract that lets them start now |
|---|---|---|
| **Faisal** (AI architecture and integration) | Indicator snapshots, evidence references, `asof_view`, agent tools | `feature_snapshots` / `evidence_items` schemas (03 §4D); tool signatures (01 §5) |
| **Dana** (UI/UX) | Company → branch → product views, coverage states, case objects | Field lists for company_history, branches, product_enrollments, source_coverage, cases, alerts (03), plus the 7 applicability states (04 §0) for visual design |
| **Randa** (software dev and AI validation) | Generator, validators, tests, evaluation | DQ checks (07 §1), metric definitions (07 §2), seeds (06 §1) |
| **Ahmed** (business strategy and banking ops) | Scenario realism, playbook actions, outcome definitions | Scenario catalogue (06 §3), change types (03 §6), STC questions (§2) |

**Integration contract:**
- **v2→v1 adapter:** the existing detector, tools, agent and UI keep running on v2 data. New capabilities read the v2 tables directly.
- **No breaking change:** no existing function signature changes in the MVP.

## 4. Implementation plan (after approval)

### MVP slice for the hackathon (Q1-b)

| Area | MVP scope |
|---|---|
| Scenarios (12 of 25) | S01, S03, S04, S05, S07, S08, S10, S13, S15, S17, S24, S25 |
| Indicators (10 of 21) | 1, 2, 3, 6, 8, 9, 11, 12, 18, 20 |
| Records | Tier A data records needed by these, plus feature / baseline / risk / evidence / alerts (B) |
| Time | About 2 working days for 2 people. **The estimate is uncertain and must be re-planned after Step 2 below** |

### Phases 1–9

| Phase | Work | Acceptance test (written first) | MVP? |
|---|---|---|---|
| 1 Audit | **Done** (this pack) | — | ✔ |
| 2 Architecture | Freeze approved v2 schemas as pydantic / Arrow contracts in `washeej/v2/schemas.py`; add the `asof_view` function | Schema tests; the `asof_view` leak test on fixtures | ✔ |
| 3 Sources | Pull SAMA sector shapes for new sectors (if Q-approved); write the provenance table | Sector sums match the API totals | Partial (reuse 4 sectors + damped national) |
| 4 Foundation | Ingestion with idempotency keys, corrections and coverage; v2→v1 adapter | Re-ingest = no-op; balances reconcile; adapter output passes v1 `validate` | ✔ |
| 5 Generator v2 | `washeej/sim_v2/`: entities → branches / terminals → enrollments → latent levers → events → coverage gaps → hidden truth; stage model | DQ checks 1–3, 6 (EW in-band ≥ 80%), 9, 10 | ✔ (12 scenarios) |
| 6 Validation | DQ report v2 | All blocking checks pass; report written with numbers | ✔ |
| 7 Detection integration | Indicators → `feature_snapshots`; EWMA / CUSUM + event rules + breadth; `change_type`; agent tools (Q10) | v1 tests still pass (91); new unit tests per indicator (04 validation column) | ✔ (10 indicators) |
| 8 Independent evaluation | v2-dev tune → v2-val select → freeze → **v2-test (303) once**; v2-prevalence | `evaluation_runs` rows; lead-time report with baselines incl. B-v1 and B-balance | ✔ |
| 9 Documentation and demo | Data architecture, dictionary, methodology, scenario catalogue, DQ, evaluation, limits, reproduction; walkthrough: a scenario → early alert → investigation → outcome published later | Offline end-to-end run passes with v2 data (no network) | ✔ |

### After the hackathon

- The remaining 13 scenarios and 11 indicators.
- Cases, tasks and opportunities persistence.
- Notification events.
- Access grants.
- MBD-mini calibration.
- Optional gradient-boosted challenger.
- Real-data mapping layer for STC Bank extracts.

## 5. What this plan will not do

- Replace v1 datasets or results.
- Change detector or agent behaviour before approval.
- Claim any v2 score or performance before measuring it.
- Present synthetic results as STC Bank performance.
