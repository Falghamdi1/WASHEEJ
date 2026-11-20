# 06 · Dataset composition, scenario catalogue and ground truth (proposed, not approved)

**Status:** PROPOSAL. These scenarios are **not approved business definitions**. Ahmed (business / banking operations) should validate every row before Stage 2.

All parameters are simulation assumptions unless a source is cited.

## 1. Proposed dataset composition

**Size:** 520 legal entities, held as about 490 relationships.

| Segment | Entities | Weekly business activity (SAR, log-uniform) | Branches | Typical products | Basis |
|---|---|---|---|---|---|
| Micro (incl. certified freelancers) | 140 | 3k–50k | 1 | CASA, IPS transfers, POS / QR (merchants), SADAD | STC terms: clients include "certified freelancers"; POS page targets micro businesses [verified]; activity range is an **assumption** |
| Small | 140 | 50k–200k | 1–2 | + payroll (Mudad / WPS), e-commerce, POS financing | Assumption |
| Medium (SME) | 120 | 200k–1M | 1–5 | + bulk payments, virtual accounts, WCF | Assumption |
| Mid-corporate | 60 | 1M–5M | 3–15 | + API / B2B, SWIFT, capex financing | Assumption |
| Large corporate | 20 | 5M–25M | 5–40 | All applicable | Assumption |
| *of which, in groups* | 12 parents + 28 subsidiaries | — | — | Separate entities linked by `parent_company_id` / `group_id` | LabX-style `corp_group_id` (structural reference) |

**Sectors (11):**
- restaurants & cafés;
- hotels & hospitality;
- clothing & retail;
- fuel stations;
- wholesale & distribution;
- manufacturing;
- construction & building materials;
- professional services;
- healthcare clinics;
- logistics & transport;
- e-commerce.

Seasonality comes from SAMA sector series where available (4 sectors today, up to 17 if pulled). Otherwise it is a damped national shape, **labelled as an assumption**.

**Period:** daily, 2021-07-04 → 2025-06-28, the same window as v1.
- This keeps lag-52 and Hijri baselines comparable.
- The test year is the last 12 months.
- Outcomes are observed up to the data end plus a hidden extension of 180 days, so later outcomes can be labelled without being visible.

**Estimated volume (to be measured, not promised):**

| Record | Estimated rows |
|---|---|
| ledger_events | 3–5M |
| merchant_events (terminal-day rows) | 3–4M |
| batch_items | ~0.8M |
| daily_balances | ~0.9M |
| Context tables | < 50k each |

That is smaller per company than v1 but much richer.

**Datasets and seeds:**

| Dataset | Seed | Use | Positives share |
|---|---|---|---|
| v1-dev / v1-holdout | 101 / 202 | **Frozen** v1 benchmark | as v1 |
| v2-dev | 301 | Generator debugging, detector tuning | ~30% (enriched for power) |
| v2-val | 302 | Model / threshold selection, chronological | ~30% |
| **v2-test** | **303** | **Final holdout, generated once, scored once** after the freeze; includes **unseen variants** (§4) and **2 sectors absent from dev / val** (proposed: professional services, e-commerce) | ~30% |
| v2-prevalence | 304 | Precision at realistic prevalence (~8%, from the Berka base rate) | ~8% |

## 2. Stage model for every scenario

`HEALTHY → EARLY_WARNING (EW) → PROGRESSIVE (PD) → CONFIRMED_OUTCOME (CO)`

Non-deteriorating scenarios stop or reverse. The four hidden dates per scenario instance are:
- `ew_start`
- `pd_start`
- `outcome_effective_at`
- `outcome_confirmed_at`

**Design rule:**
- In EW, the total of each customer's main financial measures stays **inside its normal band**. Only leading levers move (payer hazard, branch files, terminal silence, leakage ratio, service problems).
- Durations and severities are drawn per instance. **No scenario uses a fixed % for a fixed number of weeks.**

## 3. Scenario catalogue (25 types)

**Columns:**

| Column | Meaning |
|---|---|
| Lever(s) | What the generator changes. These are latent mechanisms, not detector features |
| EW / PD / CO | Stage durations or events; ranges drawn per instance |
| Observable evidence | What a correct system could see, and when |
| Expected route | `change_type` / scope / v1 verdict |
| Outcome | `relationship_outcomes.event_type` (hidden) |
| Valid detection window | When an alert counts as correct |

**Negative and normal-behaviour scenarios (S01–S05)**

| ID | Scenario | Applicable to | Lever(s) | EW → PD → CO | Observable evidence | Expected route | Outcome | Valid detection window |
|---|---|---|---|---|---|---|---|---|
| S01 | Healthy stable | All | none | — | Indicators inside bands | no alert | no_event | any alert = false alert |
| S02 | Growing | All | business level +20–60% over 13–52w | — | Indicators ↑ | no alert (growth) | no_event | false alert if alerted |
| S03 | Seasonal (strong) | Sectors with Ramadan / Eid / summer shape | sector shape × 1.5–2.0 | — | Calendar-aligned dips | seasonal | no_event | false alert if alerted |
| S04 | Normal business contraction | All | business level −15–50%; sales, vendor payments, payroll fall together; retention unchanged | ramp 4–20w | All flows ↓ proportionally; leakage ratio flat; may come with a `company_events` headcount_change | business_contraction | no_event (relationship intact) | **change-detection positive, relationship-risk negative** (07 §2) |
| S05 | Temporary disruption → recovery | All | business −40–75% for 1–5w, then full recovery | — | Short deep dip; all families | inconclusive / no action | no_event | false alert if a relationship alert stays open after recovery + 4w |

**Product-level and channel scenarios (S06–S12)**

| ID | Scenario | Applicable to | Lever(s) | EW → PD → CO | Observable evidence | Expected route | Outcome | Valid detection window |
|---|---|---|---|---|---|---|---|---|
| S06 | One product declines, total relationship stable | Multi-product | one product's bank share −40–90% | EW 2–6w → PD 2–10w → CO | That product's indicator ↓; others stable | product_decline / single_product | product_moved_partial or full | [ew_start − 14d, CO) |
| S07 | POS decline compensated by e-commerce **within STC** | POS + ECOM merchants | POS share ↓, ECOM share ↑ by the same amount | — | 8 ↓, 9 ↑, total net sales stable | channel_shift_within_bank | no_event | false alert if a relationship alert is raised; a channel note is OK |
| S08 | Payroll moved for **one branch** | Payroll, ≥ 2 branches | one branch's file stops arriving (EW: late files, 1–3 cycles), then moves | EW 1–3 cycles → CO | 6 by branch: file missing at cut-off; executed count ↓ for that branch only; other branches normal | product_decline / single_product (branch) | product_moved_partial (PAYROLL, branch) | [ew_start, CO) |
| S09 | Gradual payroll decline across branches | Payroll, ≥ 3 branches | branches move one by one over 2–6 cycles | EW (first branch late) → PD → CO | 6 ↓ stepwise; headcount at the company otherwise stable (no company event) | possible_relationship_deterioration | product_moved_full (PAYROLL) | [ew_start, CO) |
| S10 | Reduction in collections from recurring payers | Transfer-collecting firms | payer hazard ↑ for 20–60% of payers, stochastic timing | EW 3–8w → PD 4–16w → CO | 3 (return rate) ↓ **before** 2 (value) leaves band | possible_relationship_deterioration (collections) | product_moved_partial (collections) | [ew_start, CO) |
| S11 | Loss of one major payer | B2B, payer concentration ≥ 20% | top payer stops (switches bank or ends contract; hidden flag) | EW = 1 missed cycle | 3: top payer overdue; 2 ↓ by the payer share | **two variants:** (a) payer switched to the customer's other bank → deterioration; (b) contract ended (`company_events.project_ended`, known later) → contraction | (a) payer_lost / (b) no_event | (a) [ew, CO); (b) negative |
| S12 | Supplier payments decline from normal business change | All | payee pool shrinks with a project end | — | 5 ↓; collections stable; `company_events` known at or after the effect | business_contraction (narrow) | no_event | negative |

**Service and data scenarios (S13–S18)**

| ID | Scenario | Applicable to | Lever(s) | EW → PD → CO | Observable evidence | Expected route | Outcome | Valid detection window |
|---|---|---|---|---|---|---|---|---|
| S13 | Settlement delays → reduced merchant activity | POS / ECOM | `late_settlement_rate` ↑ (no incident), then POS share ↓ | EW 2–6w (delays) → PD 4–12w → CO | 18 ↑ first; then 8 ↓; ticket in 20 | bank_operational_issue → product_decline | product_moved_partial (POS) | [ew_start, CO); **an operations task in EW counts as early** |
| S14 | Complaint precedes service deterioration | All | repeat tickets on one product, then usage ↓ | EW 2–8w → PD → CO | 20 ↑, 21 overdue, then the product indicator ↓ | product_decline | product_moved_partial | [ew_start, CO) |
| S15 | Rising verified own-external transfers | Multi-banked (~35%, v1 assumption) | sweep share of collections ↑ 5% → 40–70%; ownership verified at a random time | EW 4–10w → PD 6–16w → CO | 12 (leakage ratio) ↑ while 2 / 8 are still in band; 1 (balance buffer) ↓ | possible_relationship_deterioration | relationship_lost or product_moved_partial | [ew_start, CO). Before `verified_at`: flows appear as `unknown_external_out` (route: inconclusive with a missing-evidence note) |
| S16 | Channel migration to API | Portal users, medium+ | portal executions → API over 2–8w | — | 16: mix shift, total productive days stable; 6 / 7 stable | channel_shift_within_bank | no_event | negative |
| S17 | Internal transfers between own STC accounts | ≥ 2 accounts | large moves operating → deposit / collection | — | 1 ↓ on one account; 11 explains it; company total stable | internal_reallocation | no_event | negative |
| S18 | Bank service incident affecting many companies | POS / ECOM merchants | `service_incidents` row; settlement delays and failed_auth ↑ across ≥ 10 companies | — | 18 ↑ for many companies at once; recovery after `restored_at` | bank_operational_issue (route to operations, no RM churn alert) | no_event | relationship-risk alert = false alert; an operations flag is correct |

**Multi-product, recovery and uncertainty scenarios (S19–S25)**

| ID | Scenario | Applicable to | Lever(s) | EW → PD → CO | Observable evidence | Expected route | Outcome | Valid detection window |
|---|---|---|---|---|---|---|---|---|
| S19 | Relationship deterioration across several products | Multi-product | S10 + S15 + S08 combined, staggered | EW 4–12w → PD 8–20w → CO | Breadth ≥ 3 families | possible_relationship_deterioration / relationship_wide | relationship_lost | [ew_start, CO) |
| S20 | Product migration without relationship loss | — | customer replaces product A with product B **at STC** (e.g. transfers → virtual accounts; POS → QR) | — | A ↓, B ↑ | channel_shift_within_bank | no_event | negative |
| S21 | Partial relationship loss, other services active | Multi-product | 1–2 products move; payroll and accounts stay | EW → PD → CO | Specific families ↓, others stable | product_decline / multi_product | product_moved_partial | [ew_start, CO) |
| S22 | Recovery after operational intervention | From S13 / S14 | EW occurs; an operations fix (hidden) at a random point in EW / early PD; activity recovers | EW → (fix) → recovery | Same as S13 / S14 until the fix, then normal | early alert correct; outcome recovered | recovered | Alert in EW = correct (**counts as a true early warning; recovery is not credited to the system causally**) |
| S23 | False-positive-looking seasonal event | Seasonal sectors | Hijri event shifts into a new Gregorian month; amplified dip | — | Calendar explains it | seasonal | no_event | negative |
| S24 | Missing or delayed data feed | All | `source_coverage` missing / delayed for 1–14 days on one source | — | Coverage state, **not** zeros | data_issue (route to data owner) | no_event | a relationship alert = false alert |
| S25 | Genuinely uncertain → INCONCLUSIVE | All | mild contraction (10–20%) + mild leakage (10–25%) + ownership never verified | EW → PD (mild) | Mixed, weak evidence | inconclusive | hidden label **unknown** (deliberately unconfirmable) | Scored in abstention metrics only; never as positive or negative |

**Variation:** each instance draws stage durations, severities, ramp shape (linear / logistic / step / two-phase), affected branch or products, and confounders (a coincident Ramadan; a coincident company event). About 15% of positives get a **masking** confounder, such as deterioration starting just before Ramadan.

## 4. Preventing leakage between generator and detector

1. **Mechanisms, not thresholds.**
   - The generator changes latent behaviour: payer hazard rates, per-branch file routing, terminal on/off, sweep policy, product bank-share.
   - It never writes "−30% for 3 weeks".
   - Detectors see only the resulting events.
2. **Independent code ownership.**
   - `washeej/sim/` imports nothing from `detect` / `baselines` / `tools`, and vice versa. This is enforced by an import test.
   - The generator author does not tune detectors on the same day without review (process rule).
3. **Unseen variants in v2-test (seed 303):**
   - 3 ramp shapes are reserved for test only (two-phase, logistic-late, stair-step);
   - 2 sectors appear only in test;
   - S11(a) + S13 combined appears only in test;
   - severity ranges are shifted by ±10%.
4. **Chronological split inside each dataset:**
   - fit baselines to 2024-07-06;
   - tune on dev weeks 2024-07 → 2025-06;
   - validation and test are separate seeds and separate companies (customer-level holdout).
5. **Hidden-file enforcement:**
   - `config.HIDDEN_FILES` is extended with the v2 hidden files;
   - `tests/test_separation.py` is extended to v2 modules;
   - the `asof_view` test proves that no post-T row is readable.
6. **One-shot test:** v2-test is generated after the freeze. Its input checksums are recorded, as for `a78439c`, and the run is scored once.

## 5. Ground-truth definitions (proposed)

| Term | Definition |
|---|---|
| **Relationship-risk positive** | A hidden `relationship_outcomes` row with event_type ∈ {product_moved_partial, product_moved_full, payer_lost, relationship_lost} and `outcome_effective_at` inside the evaluation window |
| **Relationship-risk negative** | The company has `label_state = complete_window_negative`: no positive event through `observed_through ≥ T + 180d` |
| **Unknown** | All other cases (S25, outcomes after the hidden horizon, `followups.verification_state = not_verifiable`). **Excluded from both precision and recall, reported separately** |
| **Change-detection positive** | Any material sustained change: S04, S06–S11, S13–S15, S19, S21. Reported as a second task so contraction is neither rewarded nor punished as "attrition" |
| **Early** | First valid alert at least 30 / 60 / 90 days before `outcome_effective_at` |
| **Valid alert** | Correct company, first raised at or after `ew_start − 14d` (tolerance, a test parameter), state not dismissed as a data issue |
| **Correct product** | The alert / assessment product matches the hidden affected product (or branch). Scored separately |
| **Correct route** | `change_type` matches the expected route column (§3). Scored separately |
| `outcome_confirmed_at` | `effective_at` + 14–120 days. The visible outcome appears only then (via `asof_view`). It feeds `relationship_outcomes` for the UI and must never feed features for earlier dates |
