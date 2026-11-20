# Phase C results: unchanged WASHEEJ on the harder generator-v2 data

**Data:** SYNTHETIC. The 8% declining share and the noise levels are assumptions. Nothing here is real banking accuracy.

**Reproduce:**
- `python -m washeej.sim.team_generator_v2 <name> --seed <seed> [--noise high]`
- `python -m eval.benchmark_v2 run --datasets <names> --tag <tag>`

**Setup:**
- Protocol and code hashes: `00_Protocol.md`, committed before the holdout was generated.
- Holdout: four datasets, 4,000 customers (320 declining, 3,560 not declining), scored once.
- The hash of the 20 detection-side files was rechecked after the run and is identical. **No WASHEEJ code was changed in Phase C.**

## 1. Headline (holdout, four datasets pooled, 95% intervals)

| System | Declining caught by onset | By onset +3 months | Healthy customers flagged | Precision at 8% declining |
|---|---:|---:|---:|---:|
| **WASHEEJ warning** | 44% (39–50) | 63% (57–68) | **4.3%** (3.7–5.0) | **44%** (39–48) |
| **WASHEEJ any RM case** (Monitor and above) | **68%** (63–73) | 83% (79–87) | 19.4% (18.1–20.7) | 25% (23–28) |
| RM rule: money in −20% | 57% | 79% | 68.6% | 10% |
| RM rule: balance −30% | 38% | 71% | 39.6% | 14% |
| RM rules combined (any of the four) | 69% | 92% | 71.0% | 10% |
| Detector only: level6 | 68% | 83% | 66.0% | 10% |
| Detector only: level6_sector | 70% | 86% | 70.2% | 10% |

Precision here is **measured** at the datasets' own 8% declining share. Nothing is re-weighted.

## 2. Development against holdout (no tuning happened, so this is a stability check)

| | Dev (2 datasets) | Holdout (4 datasets) |
|---|---:|---:|
| WASHEEJ warning, caught by onset | 45% | 44% |
| WASHEEJ warning, by +3 months | 59% | 63% |
| WASHEEJ warning, healthy flagged | 5.6% | 4.3% |
| WASHEEJ warning, precision | 39% | 44% |
| WASHEEJ any RM case, healthy flagged | 21.2% | 19.4% |

The four holdout datasets differ from one another: caught by onset 38–54%, healthy flagged 3.3–6.1%. Noisy-regime data is worse (dataset 3004: 6.1% flagged, 38% precision).

## 3. What changed compared with Phase A

| | Phase A (v1 data, calm) | **Phase C (v2 data, noisy)** |
|---|---:|---:|
| Warning, healthy flagged | 0 of 680 (0%) | **4.3%** |
| Warning, caught by onset | 49% | 44% |
| Warning, precision at 8% declining | 100% (re-weighted from 43%) | **44%** |
| Money-in −20% rule, healthy flagged | 6% | **69%** |

- **The Phase A zero was a product of calm data, not a property of WASHEEJ.** On noisy data it flags 1 healthy customer in 23.
- **The simple rules break down much worse.** On noisy data the money-in rule flags 69% of healthy customers. WASHEEJ's warning is **4 times more precise** (44% against 10%).
- **That still means 56% of warnings are wrong** at an 8% declining share.
- **The quieter tier is not workable on its own.** "Any RM case" flags 19% of healthy customers, 1,084 customers in all. It is only usable as a ranked watch list.

## 4. Where it works and where it does not (holdout)

**Caught by onset, WASHEEJ warning / any RM case:**

| Mechanism | n | Warning | Any RM case |
|---|---:|---:|---:|
| S08 management change | 32 | **100%** | 100% |
| S16 payroll move plus price pressure | 24 | 88% | 100% |
| S01 payroll migration | 36 | 78% | 97% |
| S02 liquidity leakage | 36 | 47% | 97% |
| S03 collections diversion | 36 | 39% | 64% |
| S04 refinancing | 36 | 36% | 36% |
| S15 distress plus leakage | 24 | 29% | 83% |
| S05 service dissatisfaction | 32 | 16% | 72% |
| S07 silent withdrawal | 32 | 9% | 22% |
| S06 price sensitivity | 32 | **3%** | 22% |

**By strength (warning, caught by onset / +3 months):** subtle 33% / 40%, medium 47% / 70%, strong 50% / 75%. A subtle move is mostly missed, as it would be by any rule.

**False warnings by kind of healthy customer** (warning / any RM case, out of the group size):

| Customer | n | Warned | Any case |
|---|---:|---:|---:|
| **L05 cost-cutting layoffs** | 84 | **30 (36%)** | 70 |
| L01 lumpy project payments | 84 | 12 (14%) | 38 |
| S12 channel shift | 84 | 10 (12%) | 51 |
| L06 treasury sweep change | 80 | 9 (11%) | 41 |
| L08 dormant product closed | 80 | 6 (8%) | 12 |
| L11 temporary disruption | 80 | 6 (8%) | 17 |
| L10 resolved complaints | 80 | 5 (6%) | 42 |
| S11 ordinary customers | 2,360 | 54 (2.3%) | 327 |
| others (L02, L03, L04, L07, L09, S10, S13) | | 1–5% | |

## 5. What this tells us to fix (Phase D)

1. **Payroll falling at a steady-revenue company is read as a move away (L05, 36% warned).** The staff cut looks like a payroll migration. This is the biggest single source of false warnings.
2. **Ordinary customers still produce 2.3% warnings and 14% any-RM-case flags,** and they are 2,360 of the 3,560 healthy customers.
3. **The quiet exits are missed:** S06 and S07 are under 10% by onset, S05 16%. Money falls first, and there is little else to confirm it.
4. **Refinancing (S04) is warned only 36% of the time, and not at all earlier than the onset month:** one event, one signal family.

## 6. Limits

- **Dev and holdout are two draws of the same generator.** They show stability, not realism.
- **Seeds differ a lot.** Each dataset has only 80 declining customers, so one dataset moves the rate by about ±6 points.
- **The look-alikes and mechanisms were written by the people who built the detector.** A look-alike the team did not think of is not tested.
- **Blind review is still to do** (`01_Realism.md`).
