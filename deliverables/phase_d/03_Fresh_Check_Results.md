# Phase D fresh check: results (scored once)

**Data:** SYNTHETIC. Four new datasets (`team_v2_h4001` to `h4004`, 4,000 customers, 320 declining) scored **once** with the frozen code. Protocol: `02_Fresh_Check_Protocol.md`. The 21-file code hash was rechecked after the run and is identical.

**This is an unpaired comparison** with the Phase C holdout (unchanged code, different datasets from the same generator). Treat differences smaller than the spread between datasets (about 3 to 6 points) as noise.

## Headline (95% intervals)

| | Phase C holdout (before) | **Fresh check (after the Phase D fix)** |
|---|---:|---:|
| **Warning:** healthy customers flagged | 4.3% (3.7–5.0) | **2.6%** (2.1–3.1) |
| **Warning:** precision at 8% declining | 43.8% (39.5–48.3) | **48.5%** (43.7–53.4) |
| **Warning:** declining caught by onset | 44.1% (38.7–49.5) | 43.4% (38.1–48.9) |
| **Warning:** declining caught by +3 months | 62.8% | 57.2% |
| **Warning:** customers flagged | 484 | 404 |
| **Any RM case:** healthy customers flagged | 19.4% | **14.0%** |
| **Any RM case:** caught by onset | 68.4% | 70.0% |
| Money-in rule: healthy flagged / precision | 68.6% / 9.7% | 70.8% / 9.6% |
| level6 detector: healthy flagged / precision | 66.0% / 10.4% | 66.6% / 10.6% |

## What it shows

- **The false-warning drop holds on unseen data.** The intervals do not overlap (4.3% against 2.6%). It matches the direction and size seen on dev.
- **Catches by onset are unchanged. Catches by +3 months are lower** (63% to 57%). The intervals overlap, but this matches the recall cost seen on dev. It is reported as a trade, not ignored.
- **The simple rules and the plain detector behave as before** (about 10% precision). So the datasets are comparable, and the change is in WASHEEJ, not in the data.
- **Steady across the four datasets:**

  | Dataset | Caught by onset | Healthy flagged | Precision |
  |---|---:|---:|---:|
  | h4001 | 42% | 2.1% | 49% |
  | h4002 | 46% | 2.2% | 50% |
  | h4003 | 42% | 2.4% | 49% |
  | h4004 (high noise) | 42% | 3.5% | 46% |

## Still weak (fresh check, warning tier, caught by onset)

| Mechanism | Caught | Mechanism | Caught |
|---|---:|---|---:|
| S08 management change | 100% | S03 collections diversion | 36% |
| S16 payroll move + price | 79% | S04 refinancing | 33% |
| S01 payroll migration | 75% | S05 service dissatisfaction | 9% |
| S15 distress + leakage | 62% | S06 price sensitivity | 6% |
| S02 liquidity leakage | 39% | S07 silent withdrawal | 6% |

- **By strength** (caught by onset / +3 months): subtle 32% / 35%, medium 40% / 54%, strong 54% / 74%.
- **Biggest remaining false-warning source:** cost-cutting look-alikes, 19 of 84 (Phase C: 30). Ordinary customers: 27 of 2,360 (Phase C: 54).

## Conclusion

On this generator, the Phase D change makes warnings **more trustworthy** (fewer false alarms, higher precision) **without catching fewer declining customers by onset**. It does catch fewer of them within three months after onset.

The quiet-exit mechanisms (S05, S06, S07) remain largely undetected by onset. Money falls first in those, and there is little else to corroborate it.

None of this is a measurement on real customers.
