# Early detection v3: experiment register (SYNTHETIC data; protocol `00_Protocol.md`)

Original system on development (`team_v2s_dev1`, `dev2`; 160 decliners, 1,726 healthy): early60 6.2%, healthy FP 3.5%, precision 57.0% (S09 counted true).
Acceptance (protocol section 5): A1 early60 +5 points and McNemar p < 0.05; A2 healthy FP at most +0.5 points; A3 precision not more than 3 points lower; A4 no scenario loses more than 10 points of w90 and no look-alike gains more than 5 points of FP rate; A5, A6.

| ID | Change | Tuned on | Result on development | Decision |
|---|---|---|---|---|
| C1 | Extra flags from two or more specific families (headcount, transfers, balance, failed transactions) active in 3 months | dev | Every pair fails A2: best within +0.5 FP gains +0.7 early60. Headcount alone +6.3 early60 at +2.6 FP (L05, L16 look-alikes). With a staff-cut-note exclusion +2.4 FP | Rejected on development; validation not spent |
| C2 | Failed transactions at least 2.5-3x usual two months running plus a complaint note | dev | +2.6 early60 at +0.7 FP | Rejected on development; validation not spent |
| C3-LR | Logistic hazard score (customer-month features, sector-adjusted, no notes), label = onset 60-150 days after the month is available; extra flag at fixed threshold 0.925 | dev (out of fold by dataset) | +3.8 early60 at +0.4 FP | Scored once on validation (below) |
| C3b-LR | C3-LR plus counts of dated RM notes by kind over 4 months; threshold **0.957 fixed before validation** | dev (out of fold by dataset) | +5.0 early60 at +0.0 FP (dev, lr q0.999) | Registered before validation; result below |

## Validation results (`team_v3_val1`–`val3`, seeds 63101–63103, stress; 3,000 customers, 240 decliners, 2,589 healthy; each version scored once)

| | Original | C3-LR (no notes, thr 0.925) | **C3b-LR (notes, thr 0.957)** |
|---|---:|---:|---:|
| early60 (≥60 days) | 3.8% (CI 2.0–7.0) | 12.1% | **10.8%** (CI 7.5–15.4) |
| McNemar (candidate-only / original-only decliners) | n/a | 20 / 0, p < 0.001 | **17 / 0, p = 1.5e-5** |
| early30 / early90 | 13.3% / 1.7% | 24.6% / 5.8% | 22.5% / 3.8% |
| w90 | 55.8% | 57.9% | 57.1% |
| Healthy false positives | 3.4% (88) | **4.2% (109)** | **3.5% (92)** |
| Precision, S09 counted true (without S09) | 59.6% (50.9%) | 56.8% (48.3%) | 59.8% (51.3%) |

| Rule | C3-LR | C3b-LR |
|---|---|---|
| A1 early60 +5 points and p < 0.05 | pass (+8.3) | **pass (+7.1)** |
| A2 healthy FP at most +0.5 points | **fail (+0.8)** | pass (+0.15) |
| A3 precision at most 3 points lower | pass (-2.8) | pass (+0.2) |
| A4 no scenario loses >10 points of w90; no look-alike gains >5 points of FP rate | **fail** (L05 13→22 and L16 6→15) | **fail on one look-alike**: L05 13→16 of 39 (+7.7 points, 3 customers); no scenario loses w90 |
| A5 Phase A regression (v1 data) | not run | not run |
| A6 gate, INCONCLUSIVE path, agent unchanged | not integrated | not integrated (an extra-flag layer outside the product path) |

**Where C3b-LR gains (validation, early60 original → candidate):** S08 4→12 of 24, S01 0→5 of 27, S16 2→6 of 18; no other scenario moves. S02, S03, S04, S05, S06, S07 and S15 stay at 0–2.
**Per dataset (early60):** val1 2.5→6.2%, val2 2.5→12.5%, val3 (high noise) 6.2→13.8%. Healthy FP is unchanged or +0.2 in each.

**Reading** [A]
- C3b-LR is the first candidate to raise early60 significantly without raising false positives: about 17 more decliners warned early out of 240, none lost, precision unchanged.
- It fails A4 strictly, by 3 customers in one look-alike group of 39. The protocol forbids retuning after the result, so C3b-LR is **not accepted**. Whether to waive A4 for this case is the user's decision and would be a post-hoc waiver; it is recorded as such.
- The gain is concentrated in the three scenarios whose mechanism is a payroll move plus scripted notes (S01, S08, S16). Per-scenario n is 18–27, so each of those is ±15–20 points.
- Notes carry part of it: C3-LR without notes finds a similar early60 but costs +0.8 points of false positives, mainly L05 and L16 (staff-cut look-alikes). With notes the same threshold-level false positives are kept down. The notes are the generator's scripted texts, so real-world transfer is untested.
- It does not move the structurally hidden scenarios (S02–S07, S15): there is no signal 60 days ahead in the data (`01_Stage1_Report.md` section 6).
