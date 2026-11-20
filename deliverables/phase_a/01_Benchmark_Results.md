# Phase A results: WASHEEJ against what an RM already sees

**Data:** SYNTHETIC ONLY. 10 new datasets (seeds 1001 to 1010) with 1,480 fictional customers: 640 declining, 680 not declining. None of this is real banking accuracy.

**Reproduce:**
- `python -m eval.benchmark generate`
- `python -m eval.benchmark run --ablation`

Results are in `data/processed/analysis_results/phase_a/`. The protocol is in `00_Protocol.md`. It was written, and checked against the published Phase 3 number (0.453 exactly), before any of these seeds was scored. **No WASHEEJ rule was changed.**

## 1. Headline (pooled over 10 seeds, 95% intervals)

| System | Caught by onset | Caught by onset +3 months | Non-declining customers falsely flagged | Precision if 5% decline (point / conservative) |
|---|---:|---:|---:|---:|
| **WASHEEJ warning** | 49% (45–53) | 72% (69–76) | **0 of 680** (0–0.6%) | 100% / 87% |
| **WASHEEJ any RM case** (Monitor and above) | **75%** (71–78) | **94%** (92–96) | 1.2% (0.6–2.3) | 81% / 68% |
| RM rule: money in −20% | 29% (25–32) | 63% (59–66) | 6.0% (4.5–8.1) | 35% / 28% |
| RM rule: money in −10% (sensitivity) | 57% | 66% | 25% | 12% |
| RM rule: money in −30% (sensitivity) | 24% | 63% | 0.7% | 83% / 64% |
| RM rule: balance −30% | 37% | 75% | 2.5% | 61% / 49% |
| RM rule: credit | 0% | 0% | 0% | – (catches distress only) |
| RM rule: product closed | 25% | 85% | 0%* | 100% / 89%* |
| RM rules combined (any of the four) | 54% (50–58) | 100% | 6.2% (4.6–8.2) | 46% / 39% |
| Detector only: level6 | 54% | 75% | 10.4% | 28% / 23% |
| Detector only: level6_sector | 56% | 75% | 6.2% | 39% / 31% |

Notes on the table:
- "Conservative" uses the lower end of the catch-rate interval and the upper end of the false-alarm interval.
- The 5% prevalence is an assumption for illustration, not a measured attrition rate.
- \* **This is a generator artifact, not a finding.** The generator never closes a product for a healthy customer, so "product closed" looks perfectly precise. Real portfolios close products for many ordinary reasons. Phase C must fix this. Until then, WASHEEJ's 0 false alarms also rest on data that is cleaner than reality.

## 2. What the evidence supports, and what it does not

**Supported on this synthetic data:**

1. **WASHEEJ knows when not to warn.**
   - Seasonal customers (S10): the money-in rule and level6 flag 34–38% of them. WASHEEJ flags 0–1%.
   - Across all non-declining customers, the WASHEEJ warning tier raised **0 false alarms out of 680**. The simple rules raised 2.5–25%, depending on the threshold.
2. **WASHEEJ sees mechanisms that money-based rules miss.**
   - **S01 payroll migration:**
     - money-in rule by onset: 0%;
     - WASHEEJ RM case: 100%, about 3 months before the combined rules;
     - WASHEEJ warning: 74%.
   - **S08 management change:** WASHEEJ warning 100% by onset, about 3 months earlier. The money-in rule catches 11%.
   - **S05 service dissatisfaction:** WASHEEJ RM case 94% by onset, about 3 months earlier. The money-in rule catches 11%.
3. **The Monitor tier is earlier than an RM's rules.**
   - Against the money-in rule, on customers both caught: earlier in 57%, same month in 14%, later in 29%; **median 1 month earlier**.
   - It also catches 240 customers the rule never catches, against 37 the other way round.
4. **Ranked review is somewhat better, but not decisively.** With 5% of customers declining and 10 reviews a month, the share of reviews that are useful is:

   | System | Useful reviews | 95% range |
   |---|---:|---:|
   | WASHEEJ any RM case | **62%** | 55–69% |
   | Money-in rule | 52% | 44–60% |
   | Combined rules | 55% | 47–63% |
   | level6 | 50% | 42–57% |

   The ranges overlap. They only reflect resampling of the declining customers, so the true uncertainty is larger.

**Not supported:**

1. **"The WASHEEJ warning comes earlier than the money-in rule."**
   - On customers both caught, the warning is earlier in 39% and later in 47%; median 0 months.
   - The warning tier waits for two or more independent signals. That is what removes the false alarms, and it is what delays the warning.
2. **"WASHEEJ detects before the decline is visible."** Its first warning comes a **median 2 months after the first visible change** (463 customers). Monthly data cannot do better.
3. **Weak scenarios:**
   - **S07 silent withdrawal:** the money-in rule catches 100% by onset; WASHEEJ RM case 21%, later in 79% of joint catches.
   - **S03 collections diversion:** WASHEEJ warning 34% by onset, later in 71%.
   - **S06 price sensitivity:** every system is weak (≤25%).

   In all three, money falls first and there is little else to corroborate it.

## 3. By scenario (caught by onset, pooled)

| Scenario | WASHEEJ warning | WASHEEJ RM case | Money in −20% | Rules combined | level6 |
|---|---:|---:|---:|---:|---:|
| S01 payroll migration | 74% | **100%** | 0% | 0% | 100% |
| S02 liquidity leakage | 62% | **100%** | 0% | 100% (balance) | 1% |
| S03 collections diversion | 34% | 56% | **100%** | 100% | 100% |
| S04 refinancing | 100% | 100% | 0% | 100% (closure) | 0% |
| S05 service dissatisfaction | 5% | **94%** | 11% | 12% | 19% |
| S06 price sensitivity | 1% | 25% | 6% | 6% | 15% |
| S07 silent withdrawal | 16% | 21% | **100%** | 100% | 100% |
| S08 management change | **100%** | 100% | 11% | 12% | 100% |
| S09 distress (any flag) | 100% | 100% | 100% | 100% | 100% |
| S10 seasonal (any flag; lower is better) | **0%** | 1% | 34% | 35% | 38% |
| S14 dip then recovery (any flag) | 99% | 100% | 0% | 0% | 100% |

S14 customers had a real two-month dip that recovered after the RM met them. Whether flagging them is right is a judgement for the bank. We report it rather than score it.

## 4. Which evidence families matter (ablation, WASHEEJ warning)

| Family removed | Caught by onset | +3 months | False alarms |
|---|---:|---:|---:|
| none (full system) | 49% | 72% | 0% |
| **interactions** (Arabic RM notes) | **34%** | 67% | 0% |
| payroll | 40% | 69% | 0% |
| liquidity | 41% | 65% | 0% |
| cards | 43% | **61%** | 0% |
| products | 48% | 67% | 0% |
| financing | 48% | 71% | 0% |
| service | 53% | 75% | 0% |
| engagement | 52% | 76% | 0% |
| money in | **55%** | 77% | 0% |

Findings:
- **Interactions are the most valuable family for early warning.** Removing the reading of Arabic RM notes cuts warnings by onset from 49% to 34%. This is the measured case for investing in Arabic understanding (Phase E).
- **No single family causes the zero false alarms.** Removing any one leaves false alarms at 0%. The protection comes from the requirement for two or more independent signals and the suppression of contextual changes.
- **Removing "money in" *raises* recall,** and removing engagement or service raises it slightly. Money-in evidence pulls some migrations towards "contraction". This is a candidate fix for Phase D. **It is not applied now:** it was found on these seeds, so it must be confirmed on a fresh, frozen holdout before we claim it.

## 5. What this means for the pitch

- **Lead with:** "As many declining customers caught as the bank's simple rules, with almost no false alarms. Seasonal customers are not flagged. Payroll, management and service-led departures surface months before money falls."
- **Do not say:** "detects before deterioration is visible", or "earlier warnings than the bank's rules". The warning tier is not earlier; the Monitor tier is about 1 month earlier, at the median.
- **Always add:** "synthetic data from our own generator". Phase C is needed before any of this means much about real customers.
