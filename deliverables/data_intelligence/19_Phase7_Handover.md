# Program Phase 6 → Phase 7 handover

**SYNTHETIC DATA ONLY.** This handover is for review. **Phase 7 has not started**, and it starts only after the Phase 6
data, checks and limits have been reviewed (gate of the Phase 6 brief). Branch `washeej-next-phases`, 27 Nov 2026.

## 1. Usable datasets (generator v4, frozen, `17`)

| Split | Names | Use in Phase 7 |
|---|---|---|
| Development | `p6v4_{a,b,c,d}_{pessimistic,central,favourable}_dev{1,2,3}` | Fit and select freely |
| Validation | `..._val{1,2,3}` (seeds 82001-82003) | Score frozen candidates only; count every use |
| Sealed test | not generated (seeds 83001-83004, banks A-E) | Generate only after one candidate is frozen; score **once** |

- **Banks are data conditions:**
  - A: all sources;
  - B: the monthly table only;
  - C: all sources, account-keyed, more late feeds;
  - D: no payroll files and no notes.
  - E (sealed only): a schema nothing has seen.
- **Every bank also has:**
  - the product's monthly table (`public/`), so today's engine runs unchanged;
  - `events/feed_batches.parquet`, which records when each source-month arrived.
- **v3.1 datasets** (`team_v41_*`) stay as they were. They have known artifacts (`14`) and must not be mixed with v4.

## 2. Labels and ground truth

`hidden/v3_truth_hidden.parquet`. The v3 file name is kept so existing evaluation code can read it. **Only `eval/` reads
`hidden/`, and only after prediction** (CLAUDE.md non-negotiable 6).

| Field | Meaning |
|---|---|
| `role` | decline, healthy, distress, recovery, apart (payroll split by policy) |
| `onset_at` | First day the latent relationship share has fallen 15%: the anchor for every horizon |
| `outcome_at`, `outcome_confirmed_at` | The move is essentially complete; the bank confirms it 14 to 120 days later |
| `driver_at`, `footprint_start_at`, `has_footprint` | When the cause started; whether a precursor exists, and from when |
| `recovery_at` | For recoveries |
| `bank`, `regime`, `scenario_id`, `scenario_secondary`, `variant` | Strata |
| `hidden/v4_observable_hidden.parquet` | First day each component's loss is observable (availability, `18` §1). **Never a feature, never for selection** |

**Scoring rules to pre-register:**
- Distress (P13) is reported both as a correct warning and excluded. The old name "S09" means P13 here.
- A warning on a recovery (R14) is a **false positive**, as are warnings on healthy look-alikes. The old name "S14" means
  R14 here.
- Training labels per horizon (7, 30, 60, 90 days before onset, or before `outcome_confirmed_at`) are allowed under the
  D-3 extension, only for a pre-registered candidate, and never from `scenario_id`.

## 3. What Phase 6 found that Phase 7 must respect

- **Availability** (`18` §1): in central, 4.3% of decliners are observable at least 60 days before onset, and 0% at 90
  days. Money-in pathways are never observable early.
- **Discrimination** (`18` §2): before onset, AUC is 0.45 to 0.52 in central for every bank; after onset it is 0.85 to
  0.93.
- **Residual** (`17` §4): whole-payer loss is still more common in decliners. Report results with and without
  whole-payer indicators (`payer_lost_n`, `payer_lost_share`).
- **A weak residual by assumption:** fewer facility renewals after the driver (0.55 single-indicator AUC, bank A).
- **`first_observable_at` is not a "detectable" flag.** Many decliners that never cross it are detected after onset (`18`
  §1). Stratify by `has_footprint` and `lead_days_planned` instead, and use it only as described.
- **Bank B scores below chance before onset**, cause not established (`18` §2). Check for a shift between seeds before
  trusting results that hold out one seed.
- **Distrust any early-warning gain in central or pessimistic.** First check it against these two residuals and against
  `feed_batches` timing.

## 4. Recommended evaluation protocol (to be written and approved before any score)

1. **Eligible customers and cut-off:** every customer with at least 12 months of history at the observation date. Use
   only rows with `available_at` up to that date (as-of reads, including late and revised rows).
2. **Horizons:** 7 days only for banks A, C and D; 30, 60 and 90 days for all banks (`canon.catalogue.horizons_supported`).
   Report pre-onset and post-onset **separately**, and keep the strict 60-day metric for history.
3. **Candidates, simplest first:** today's engine (reference), a logistic model per horizon, a discrete-time hazard
   model, HistGradientBoosting. CatBoost only after you approve the dependency.
4. **Controls:** identical customers, cut-offs, horizons, truth and data availability for every candidate. Customer-level
   and out-of-time splits, never rows of one customer across splits.
5. **Metrics:**
   - precision, recall, false-positive rate, PR-AUC;
   - Brier score and a reliability curve (no probability on screen, D-2);
   - the lead-time distribution, and the share of business already lost at the first warning;
   - results by bank, regime, pathway, sector and size;
   - recoveries and look-alikes;
   - lag-52 and Gregorian-only baselines beside every figure.
6. **False positives:** a candidate may not exceed the original engine's stress-set false-positive rate by more than 0.5
   points without your approval. The 2% target is reported as a separate objective. The stress set is the v4 healthy,
   look-alike and recovery customers.
7. **Recommendation:** keep today's engine unless a candidate wins under this protocol. Integration is a separate,
   approved step.

## 5. Open decisions for Phase 7

- Approval of the written protocol (§4) before development scoring.
- CatBoost as a new dependency: yes or no.
- Whether the favourable regime counts toward the recommendation, or is reported only. In v3.1 it was reported apart.

## 6. Limits that carry over

- No real data (D-7) and no expert review (D-6).
- Mapping results are partly true by construction (`15` §7).
- The scan cannot prove that no other shortcut exists (`17` §5).
- The local model's blocked drafts are open (`12` §6.5-6.9); they matter for Phase 8.
