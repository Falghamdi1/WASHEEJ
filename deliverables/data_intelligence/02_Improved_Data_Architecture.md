# WASHEEJ data intelligence, Phase 2: improved synthetic data architecture

**Date:** 26 Nov 2026. **Status:** APPROVED (D1 to D6, section 10). Nothing here is built; Phase 3 starts after the 28-30 Nov onsite (D6).
**Builds on:**
- `01_Current_Data_Gap_Analysis.md`;
- `docs/data_foundation_v2/` (earlier event-level design, not built);
- the G0 transaction generator (`washeej/sim/generator.py`).

**All data stays SYNTHETIC.** Every distribution below is a generator assumption unless a calibration source is named.

---

## 0. Summary

1. **Generator v3 works at event level** (transactions with counterparties, daily balances, payroll files, facility and credit events, interactions, operating events). It **derives** the team monthly schema through an adapter, so:
   - the current engine, UI and demo run unchanged on the new data;
   - the original system can be scored on old and new data with the same code.
2. **Ground truth separates three dates**, so "early" cannot be made easy by where onset sits:
   - a latent decision or driver date;
   - the **deterioration onset**: the hidden relationship share has fallen by 15%;
   - the outcome date.

   A legacy onset (end of decline) is also kept, to reconcile with today's numbers.
3. **Lead time is a parameter, not a consequence of the scenario design.** Three regimes (pessimistic, central, optimistic) set:
   - how many decliners have **no** observable precursor;
   - how early the rest show one.

   The regimes are frozen before any detector work, and every Phase 4 result is reported per regime. Whether 75% is reachable then reads as: "under regime X, which a real pilot must confirm".
4. **Every signal family has a healthy twin with a stated base rate.** A payer leaving, a sweep, a payroll split, a complaint or a credit inquiry also happens to healthy customers.
5. **Shortcut tests are part of validation.** Phase 3 fails if a classifier can identify decliners from static attributes, note templates or event timing alone.

---

## 1. Design principles

1. **Event-level source of truth.** Daily, weekly and monthly figures are derived, never generated directly. Counts are counts of events, not amount divided by a constant.
2. **Two timestamps on every event:**
   - `occurred_at`;
   - `available_at` (when the bank could see it). Notes and complaints get a recording lag; bureau data a reporting lag; feeds may arrive late.
3. **As-of reads.** Anything derived for date T uses only rows with `available_at ≤ T` (one function, tested), as in `data_foundation_v2` §1.
4. **Hidden truth is physically separate** (`hidden/`). The generator imports nothing from detection code, and detection code imports nothing from the generator. This is enforced by the existing separation test, extended.
5. **Mechanisms, not signatures.** Scenarios change latent behaviour, and observations follow with noise:
   - payer hazard;
   - sweep policy;
   - payroll routing per branch;
   - facility refinancing decision;
   - engagement propensity.

   No scenario writes "−30% for 3 months".
6. **Variation everywhere:** stage durations, severities, ramp shapes (linear, logistic, step, two-phase), affected products and confounders are drawn per customer.
7. **Original artefacts untouched.**
   - G0, G1 and G2 generators and all existing datasets stay as they are.
   - v3 is a new module and writes new dataset names.
   - The v1 hash test stays.

---

## 2. Data model (v3)

| Table | Grain | Key fields | Why it exists | Tier |
|---|---|---|---|---|
| `customers` | Customer, valid-from / valid-to | sector, size band, region, onboard date, service model, RM, **archetype (hidden)** | Static profile | Essential |
| `accounts` | Account | customer, product, open and close dates | Products and channels | Essential |
| `transactions` | One row per transaction | `occurred_at`, `available_at`, account, flow type, amount, **counterparty_id**, **counterparty_bank**, `is_own_account` (with `ownership_known_at`), channel, status | Payer and payee behaviour, own-account flows, frequency and ticket size | Essential |
| `pos_settlements` | Terminal × day | terminal, count, amount, refunds, settlement delay | Card collections at merchant grain, without 10⁸ card rows (`data_foundation_v2` §2) | High value |
| `balances_daily` | Account × day | end-of-day balance | Liquidity buffer, sweeps | High value |
| `payroll_files` | File (pay cycle × branch) | `submitted_at`, due date, beneficiaries, amount, rejected items, split flag | Late, split or missing files; headcount by branch | High value |
| `facilities` / `facility_events` | Facility, event | limit, drawdown, repayment, early repayment, renewal | Refinancing and distress | High value |
| `external_credit_events` | Event | inquiry by another lender, new facility elsewhere, `available_at` (reporting lag), access flag | Credit shopping; refinancing precursor. Access is uncertain, so it can be switched off | High value (switchable) |
| `interactions` | Event | channel, type, text (Arabic or English), `occurred_at`, `recorded_at`, **recording probability** | RM meetings, complaints, requests | High value |
| `service_tickets` | Ticket | product, opened, resolved, severity, bank-wide incident ID | Service-driven exits vs bank incidents | High value |
| `digital_sessions` | User × day | user, logins, transaction types | Per-user disengagement, staff change | Experimental |
| `company_events` | Event (hidden or visible) | contract won or ended, management change, restructuring, acquisition; `visible_at` (may be never) | Main source of healthy look-alikes; agent context | High value |
| `feed_coverage` | Source × day | received, late, partial | Missing data is not decline | Essential |
| **hidden** `truth` | Customer | pathway(s), driver date, onset date, outcome date, legacy onset, regime, healthy-twin flags | Evaluation only | Essential |
| **hidden** `latent_daily` | Customer × day | relationship share index, business activity index | Defines onset; audit only | Essential |

**Derived products**
- **Team monthly schema** (the current 23 `monthly` columns, `products`, `events`, `data_coverage`) via `adapter_v3_to_team`, so the existing engine runs unchanged. Counts become real event counts, and `employees_count` uses data available at the time only (fixes K3).
- **Feature snapshots** for Phase 4 candidates (weekly and monthly, as-of).

**Volume estimate:** about 2.3 million transactions per 400 customers over 4 years (from G0). For 1,000 customers over 4 years that is roughly 6 million rows per dataset, which is fine in Parquet and DuckDB.

---

## 3. Customer diversity model

Each customer draws a **latent profile**. The attributes are correlated, not independent.

| Attribute | Distribution (assumption unless a calibration source is named) | Calibration |
|---|---|---|
| Size (revenue, headcount) | Log-normal by segment; headcount tied to sector labour intensity | Berka (noise only) |
| Sector | 9 sectors; seasonality per sector | SAMA POS weekly series (4 sectors, as in G0); generator shape for the others |
| Payer structure | Number of payers 3–200; Pareto concentration α 0.8–2.0; payment cadence (weekly, monthly, project milestones) | UCI Online Retail II (payer cycles, concentration) |
| Cash-conversion cycle | Days receivable and payable 0–120; balance buffer 0.2–2 months of outflows | Assumption |
| Payroll | Cadence (monthly, biweekly); branches 1–5; payday 25th–28th or 1st | WPS practice [regulation]; G0 |
| Product depth | 1–8 products; probability by size and sector | G0 `SECTOR_PROFILE` |
| Multi-banking | 20–60% of customers use other banks; share of wallet 30–100% | Assumption (no public KSA figure found) |
| Tenure | 0–20 years; sparse history for new customers | G0 |
| Financing need | Working capital 0–2× monthly revenue; seasonal draw pattern | Assumption |
| Engagement style | Digital-first vs RM-led; note-recording propensity of the RM | Assumption |

**Archetypes** (hidden) group these, for example: project contractor, retail merchant, distributor, professional services, manufacturer. Archetypes are reported in breakdowns but never given to the detector.

---

## 4. Ground truth and timelines

### 4.1 Latent state per declining customer
`baseline → [driver] → [precursor footprints] → onset → progression → outcome → (recovery?)`

| Date (hidden) | Definition |
|---|---|
| `driver_at` | The latent cause starts: dissatisfaction, competitor offer, management change, distress, financing need |
| `footprint_at` | First observable precursor. **May not exist.** Probability and lead depend on the regime (§4.3) |
| **`onset_at` (primary)** | First day the hidden **relationship-share index** (this bank's share of the customer's wallet, weighted across the products in scope) falls to 85% or less of its pre-driver level. Defined on the latent series, so it is independent of noisy observations and of any detector |
| `legacy_onset_month` | The month the decline reaches full effect: the G2 definition, kept only to reconcile with old results |
| `outcome_at` | The product or relationship has actually moved (payroll moved, terminals returned, account dormant). Recorded with `outcome_confirmed_at` = outcome + 14–120 days |
| `recovery_at` | Optional: share recovers to 95% or more for 3 months (temporary distress, retained customers) |

**Relation to today's numbers**
- G2's `change_onset_month` ≈ `legacy_onset_month`.
- The new primary onset falls **earlier**, inside the decline, so strict early60 on v3 will be **harder** than on G2 for the same mechanism.
- Phase 4 reports the original engine under both definitions, on the same v3 data, and never compares v3 numbers with G2 numbers directly.

**Decision for review (D1):** confirm `onset_at` as the primary early-detection anchor, with legacy onset reported alongside.

### 4.2 Pathway timing
Every pathway draws:
- driver-to-onset delay (0–9 months);
- ramp shape;
- severity;
- progression length;
- outcome type (full, partial, product only, recovery).

**Abrupt pathways have zero precursor time by construction.**

### 4.3 Lead-time regimes
These are assumptions to be frozen. No source calibrates them; section 8 of `01` lists them as pilot questions.

| Regime | Decliners with no precursor footprint before onset | Precursor lead, when it exists | Footprint channels per decliner |
|---|---:|---|---|
| R-pessimistic | 45% | 0–2 months | 1 |
| R-central | 30% | 0–4 months | 1–2 |
| R-optimistic | 15% | 1–6 months | 1–3 |
| R-favourable (added 26 Nov, see section 10) | 10% | 2–8 months (60–240 days) | 1–3 |

**What a footprint is.** A precursor is an *observable* change that the mechanism emits **before** onset with that regime's probability. Examples:
- the first payers move;
- a payroll file is split;
- a credit inquiry from another lender appears;
- complaints start;
- engagement drops.

It is subject to the same noise as healthy behaviour. A footprint does not guarantee detectability: it may be too small to see.

**Dataset sizes.** Each regime is a separate dataset family with the same population and seeds. That makes 3 × (dev, validation, test).

---

## 5. Scenario library (pathways)

**Two rules apply to every pathway**
- Each declining pathway has at least one **healthy twin** that produces the same observable pattern for a benign reason. Twin base rates are stated, and they are also applied to healthy customers in general (normal churn).
- About 25% of customers carry **two concurrent pathways**, such as decline plus seasonality or decline plus a feed gap (fixes L5).

| # | Pathway | Latent lever | Possible precursors (regime-dependent) | Outcome | Healthy twin(s) and base rate (assumption) |
|---|---|---|---|---|---|
| P1 | Gradual payer migration | Per-payer hazard of redirecting to another bank rises | First payers move; smaller payers first or random | Collections partly or fully moved | Normal payer churn (each payer about 10–20% a year); contract ends (company event, may stay invisible) |
| P2 | Top-payer loss | Main payer redirects | None (abrupt) or one missed cycle | Partial move | Contract ended (twin, 50% of top-payer losses) |
| P3 | Liquidity leakage | Sweep policy to own account elsewhere | Sweeps grow; daily buffer shrinks | Balances moved | Treasury policy (L06-like), tax or zakat payments, investment placement |
| P4 | Payroll migration | Branch payroll files routed to another bank | Late or split files; beneficiaries fall in one branch | Payroll moved | Restructuring (L05), policy split across banks (L17), seasonal labour |
| P5 | Refinancing elsewhere | Financing decision at another lender | Other-lender inquiry (if accessible); limit request; RM note | Facility repaid early | Facility renewal (L12), routine rate shopping (inquiries in about 10% of healthy firms a year) |
| P6 | Collections channel move (POS or e-commerce) | Terminal routing | Settlement complaints; terminals idle | POS moved | Channel shift within the bank (S12), branch closure |
| P7 | Service-driven exit | Dissatisfaction accumulates from tickets | Complaints, unresolved tickets, failed transactions | Partial or full move | Base-rate complaints (about 15% a year); bank-wide incident affecting many firms |
| P8 | Price-driven exit | Competitor offer | Price negotiation notes (recorded with probability) | Partial move | Routine negotiation at renewal |
| P9 | Engagement decay (silent) | Engagement propensity falls | Fewer logins and users; fewer meetings recorded | Gradual full exit | Staff turnover; RM change; holidays |
| P10 | Management change | New CFO reviews banks | Management note (if recorded) | Move or no move | Management change without consequence (twin: 60% of management changes) |
| P11 | Abrupt exit | Decision without precursor | **None** | Full move within 1–2 months | One-off shocks (L11-like) |
| P12 | Distress with leakage | Business weakens and the firm moves liquidity | DPD, utilisation rising, sweeps | Mixed | Distress without leakage (P13) |
| P13 | Temporary distress → recovery | Business shock | DPD, utilisation | **Recovery** (probability 40–70%) or contraction | Disruption (L07, L11) |
| P14 | Healthy contraction | Business shrinks; bank share unchanged | All flows fall together | No relationship loss | (this is the twin) |
| P15 | Seasonal amplification | Stronger sector cycle | Calendar-aligned dips | No loss | (twin for most money-based signals) |

**Reserved for test only** (unseen-variant check, as in `data_foundation_v2` §4):
- two ramp shapes (two-phase, logistic-late);
- one pathway combination (P1 + P7);
- severity ranges shifted by ±10%.

---

## 6. Shortcut prevention, built into Phase 3 validation

| Shortcut | Prevention | Test (must pass) |
|---|---|---|
| Identical signal patterns | Drawn durations, shapes, severities; concurrent pathways | Scenario ID cannot be predicted from per-customer trajectory shape alone above a set ceiling (classifier test, reported) |
| Too-obvious deterioration | Severities overlap twins; abrupt and no-footprint cases exist | Oracle ceiling and indicator scan (as in `eval/early_ceiling.py`) per regime: decliner and twin move rates reported |
| Fixed event timing | Offsets drawn from distributions; dates within months follow business-day patterns | Event-offset histograms per pathway |
| Consistent notes | Shared note pool for healthy and declining customers; recording probability and lag; paraphrase variants | A text-only classifier separates decliners only to the degree the regime intends (reported) |
| Label-revealing fields | No field derived from future months; `employees_count` as-of | Static-attribute classifier for decliner vs healthy is near chance (AUC ≤ 0.60) |
| Future leakage | `available_at` and the as-of function | Replay test: features at T are unchanged when rows after T are deleted |
| Unrealistically stable healthy customers | Healthy churn, twins, shocks, seasonality, feed gaps | Healthy indicator-move rates reported against the decliner rates |
| Template identifiability | Concurrent pathways; reserved test-only variants | Unseen-variant results reported apart |

---

## 7. Data-quality and realism validation (Phase 3 deliverable: a DQ report)

**Must hold before any detector work**
1. **Chronology:** no event before onboarding or after closure; `available_at ≥ occurred_at`; outcome after onset; onset after driver.
2. **Financial consistency:** the daily balance identity holds (opening + inflows − outflows = closing); payroll file total = sum of beneficiaries; facility balance moves with draws and repayments.
3. **Missingness:** feed gaps appear as coverage states, never as zero activity; rates are within configured ranges.
4. **Distributions:**
   - money-in volatility and decline base rate compared with Berka;
   - payer cadence and concentration compared with UCI;
   - sector seasonality compared with SAMA POS.

   All reported with the gap, not forced to match.
5. **Diversity:** coverage of every archetype × sector × size cell above a minimum count; tenure and product-depth spread.
6. **Scenario coverage:** counts per pathway, regime, concurrent combination and twin.
7. **Shortcut tests** (§6).
8. **Adapter fidelity:** the team monthly schema derived from v3 passes the existing 34 validation checks; the original engine runs end to end on it.

---

## 8. Datasets, seeds and splits

| Use | Names | Seeds | When generated |
|---|---|---|---|
| Development | `team_v4_<regime>_dev1`–`dev3` | 71001–71003 | After Phase 3 code review |
| Validation | `team_v4_<regime>_val1`–`val3` | 72001–72003 | After the generator hash is frozen |
| Sealed test | `team_v4_<regime>_test1`–`test4` | 73001–73004 | After the final candidate is frozen; scored once |

**Shape of each dataset**
- 1,000 customers each.
- 48 months, with a start date drawn from three calendar offsets, so out-of-time checks are possible.
- Decline share configurable; 8% default, plus a 3% variant for precision at a lower base rate.
- Event-level tables go in `<dataset>/events/`; the team schema goes in `public/`, `hidden/` and `meta/` as today.
- Seed collisions are checked against every existing manifest.

---

## 9. Phase 3 and Phase 4 plan (after approval)

| Step | Work | Estimate |
|---|---|---|
| 3.1 | Generator v3 core: latent profile, payer and payee pools, transactions, daily balances (reusing G0 code paths) | 1.5 days |
| 3.2 | Payroll files, facilities, external credit events, interactions with lag, company events, feed coverage | 1 day |
| 3.3 | Pathways P1–P15, regimes, twins, concurrent pathways, hidden truth | 1 day |
| 3.4 | Adapter to the team schema; as-of function; separation and replay tests | 0.5 day |
| 3.5 | DQ and realism report with shortcut tests | 0.5 day |
| 4.1 | Original engine on G2 dev and holdout and v3 dev and validation, all regimes; legacy and primary onset | 0.5 day |
| 4.2 | Ablation by data category; candidates (rules, logistic, gradient boosting, discrete-time hazard); agent evaluation | 2 days |
| 5 | `03_Improvement_Results.md` | 0.5 day |

**Total:** about 7–8 working days. With the onsite on 28–30 Nov, I recommend **starting Phase 3 after the event**, and keeping `main` and the demo exactly as they are until then.

---

## 10. Decisions for review

| # | Decision | Recommendation |
|---|---|---|
| D1 | Primary onset = latent relationship-share −15% (`onset_at`); legacy onset reported alongside | Approve |
| D2 | Three lead-time regimes as in §4.3, frozen before detector work; all results reported per regime | Approve, or adjust the numbers now (not later) |
| D3 | Scope of Phase 3: Essential plus High-value items of `01` §7; Experimental items deferred | Approve |
| D4 | External credit events: generate, but run Phase 4 with and without them (access is uncertain) | Approve |
| D5 | Download MBD-mini (~3.4 GB, CC BY 4.0) for calibration | Later, after the onsite |
| D6 | Timing: Phase 3 starts after the onsite | Approve |

**Approved by the user (26 Nov 2026): D1 to D6 as recommended above.** The regime numbers in section 4.3 are therefore frozen. Changing them later needs a new decision, recorded here before any detector work.

**26 Nov 2026, later:** the user said "start phase 3", which overrides the timing in D6. Phase 3 started before the onsite, on `data-intelligence` only; `main` and the demo are unchanged. Built items and deviations are in `04_Data_Quality_Report.md`.

**26 Nov 2026, amendment to D2 (user decision, before any detector run on v3 data):** a fourth regime, R-favourable (10% with no precursor, 60–240 days of lead), so that Phase 4 can tell whether lead time or something else limits early recall. Always-abrupt pathways remain, so about 15–18% of decliners still have no precursor. It is an assumption chosen to make 75% possible in timing; results on it are never quoted without the other three regimes.
