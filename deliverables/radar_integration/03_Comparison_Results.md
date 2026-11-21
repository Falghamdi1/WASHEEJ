# WASHEEJ × Corporate Radar: same-data comparison results

**Data:** SYNTHETIC (two generators written by the two teams). Nothing here measures performance on STC Bank customers. Scripts: `tools/radar_compare/` (`compare_all.py` produced every table below). Nothing in WASHEEJ was changed to produce these numbers.

## How the comparison was made
- **One scorer.** Both systems were scored by the same code (`eval/loop_eval.py`, `windows`) on the same customers and the same hidden truth. Radar's alert episodes (first month of each episode, retention type only) were exported from finished runs and treated as WASHEEJ-style fires.
- **Systems.** WASHEEJ unchanged and label-free (warning tier = high priority + early warning; any RM case adds monitor and inconclusive). Radar as shipped (supervised on the labels in the file, time-split with a 3-month gap, walk-forward retraining; "alert" = its precision-first threshold, "watch" = earlier and looser).
- **Baselines (CLAUDE.md #7) on the same rows:** the bank-style rules (money in -20%; the four rules combined), WASHEEJ's own detector with only the customer's recent level (no calendar, no peers), WASHEEJ's detector with same-months-last-year, and Radar's own fixed-rule baseline built exactly as its `runner.py` does.
- **Windows fixed before scoring.** FULL: fires counted from Radar's first scored month, every declining customer whose onset is known. MATURE (Radar's file only): onsets 2026-04 to 2026-10, fires from 2026-01, mirroring Radar's own test period.
- **Censored customers excluded.** In Radar's file 74 of 500 declining customers start declining after the data ends (onset unknown); they cannot be scored and are excluded for both systems. (A first version of this comparison counted them as misses; it was caught and corrected before this report.)
- **Cap.** Declining customers whose onset is at or before Radar's first scored month cannot earn pre-onset credit from either system (64 of 426 on Radar's file; 38 of 160 on the two WASHEEJ files, 19 in each, because Radar first scores in 2025-12). So the WASHEEJ percentages here are lower than the figures WASHEEJ publishes (about 30% pre-onset on its own loop holdout, where fires are counted over the whole period). They are only comparable with the other rows of the same table.
- **Fairness choices.** On WASHEEJ-generator data Radar got the same information WASHEEJ has: months not received removed, product close reasons withheld, no text annotations. **On Radar's own file Radar kept its close reasons, its text-annotation labels (its language model trains on them), its `pricing_index` field and the file's decline dates; WASHEEJ was given the file without the non-team columns (it refuses them). Result 1 therefore favours Radar.**
- **Metrics that are comparable:** pre-onset coverage (`pre90`: first alert 1 to 3 months before onset) and the share of healthy customers ever flagged. `w30` and `w90` are **not** comparable: Radar stops alerting after the onset month using the file's decline dates (its `confirmed` flag), so a late catch is impossible by construction. Radar's PR-AUC is not comparable either: WASHEEJ produces no continuous score.
- **Intervals** are 95% Wilson intervals. Per-scenario cells have 9 to 82 customers (12 to 18 on the WASHEEJ files), so a scenario cell is roughly ±25 points; do not read differences under 20 points between scenarios.

## Result 1: Radar's own data (2,000 clients, 36 months; in-distribution for Radar, out-of-distribution for WASHEEJ)
| System | pre-onset, all onsets (n=426) | healthy flagged (of 1,420) | precision | median lead | pre-onset, mature (n=128) | healthy flagged | precision | median lead |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| WASHEEJ warning tier | 20.0% [16-24] | 1.0% | 0.96 | 1.0 mo | 24.2% [18-32] | 0.5% | 0.93 | 1.0 mo |
| WASHEEJ any RM case | 35.9% [32-41] | 5.8% | 0.83 | 1.0 mo | 46.1% [38-55] | 3.1% | 0.72 | 1.0 mo |
| *Baseline: bank rule, money in -20%* | 6.1% | 15.9% | 0.55 | 1.0 mo | 13.3% | 11.3% | 0.32 | 1.0 mo |
| *Baseline: bank rules combined* | 12.2% | 20.1% | 0.58 | 1.0 mo | 20.3% | 13.7% | 0.37 | 1.0 mo |
| *Baseline: WASHEEJ detector, own level only* | 31.9% | 27.3% | 0.49 | 1.0 mo | 41.4% | 17.5% | 0.30 | 1.0 mo |
| *Baseline: WASHEEJ detector, same months last year* | 28.6% | 36.4% | 0.41 | 1.0 mo | 42.2% | 20.4% | 0.27 | 1.0 mo |
| *Baseline: Radar fixed rules* | 43.0% | 15.8% | 0.59 | 1.0 mo | 48.4% | 8.0% | 0.49 | 2.0 mo |
| **Radar alert tier** | **63.4%** [59-68] | 3.4% | 0.88 | 2.0 mo | **75.0%** [67-82] | 1.8% | 0.83 | 2.0 mo |
| Radar watch tier | 68.5% | 12.4% | 0.68 | 2.0 mo | 77.3% | 5.9% | 0.59 | 2.0 mo |

**Precision** here is customer-level: of the customers ever flagged, the share that are declining customers (S09 distress customers are left out of both counts). It depends on prevalence (declining customers are 23% of the scored customers here, 8% on the WASHEEJ files), so compare rows within a table only. **Median lead** is months between the alert's as-of month and the onset, among customers first flagged before onset; the numbers of such customers differ by system, so it is a description, not a test. (Radar's own screen reports lead one month shorter by a different convention; see audit section 6.)

Radar's own evaluation of the same file (test months 2026-03 to 2026-07): PR-AUC 0.66, precision 82%, recall 46% at its alert threshold, 76 of 128 declining clients caught, 1.2% of non-declining clients flagged. Consistent with the table.

**Scenario and signal type (pre-onset coverage, all onsets).** Radar's model leads on the quiet exits, WASHEEJ's any-RM tier is competitive on payroll and service:
| | WJ warning | WJ any RM | Radar alert | Radar watch | n |
|---|---:|---:|---:|---:|---:|
| S01 payroll migration | 43% | 67% | 66% | 54% | 67 |
| S02 liquidity leakage | 21% | 52% | 76% | 82% | 66 |
| S03 collections moved | 6% | 18% | 76% | 82% | 50 |
| S04 refinancing | 2% | 6% | 46% | 56% | 50 |
| S05 service dissatisfaction | 17% | 51% | 36% | 60% | 47 |
| S06 price pressure | 2% | 9% | 38% | 53% | 45 |
| S07 silent withdrawal | 7% | 16% | 82% | 79% | 57 |
| S08 management change | 57% | 57% | 77% | 82% | 44 |
| **Abrupt onset** (Radar's variant tag) | **0%** | **0%** | 43% | 59% | 37 |
| Weak signal | 6% | 8% | 51% | 68% | 53 |

Healthy and other customers flagged: S10 seasonal (240): WASHEEJ warning 0.8%, any RM 5.4%, Radar alert 0.0%. S11 stable (1,180): 1.0%, 5.9%, 4.1%. S09 financial distress (80, not a retention decline): WASHEEJ flags 87.5% (it detects the change, its diagnosis then separates distress from migration), Radar alert 1.2% (it routes distress to a separate credit track).

## Result 2: WASHEEJ-generator holdouts `team_v2x_n1`, `n2` (1,000 customers each, 24 months, never scored before)
Pooled: 160 declining customers with known onset, 1,780 healthy. Radar trains on each file's own labels (6 training months, about 110 to 130 positive rows) and first scored in 2025-12.

| System | pre-onset coverage | healthy flagged (of 1,780) | precision | median lead |
|---|---:|---:|---:|---:|
| WASHEEJ warning tier | 18.8% [13-26] | 1.3% | 0.81 | 1.0 mo |
| WASHEEJ any RM case | 33.1% [26-41] | 8.9% | 0.46 | 2.0 mo |
| *Baseline: bank rule, money in -20%* | 17.5% | 54.6% | 0.11 | 2.0 mo |
| *Baseline: bank rules combined* | 25.0% | 57.9% | 0.12 | 2.0 mo |
| *Baseline: WASHEEJ detector, own level only* | 35.0% | 47.1% | 0.14 | 2.0 mo |
| *Baseline: WASHEEJ detector, same months last year* | 16.9% | 52.9% | 0.12 | 2.0 mo |
| *Baseline: Radar fixed rules* | 44.4% | 29.7% | 0.18 | 2.0 mo |
| **Radar alert tier** (trained on the file's own labels) | **39.4%** [32-47] | 3.6% | 0.61 | 2.0 mo |
| Radar watch tier | 44.4% | 9.7% | 0.39 | 2.0 mo |
| **Radar alert tier, TRANSFER** (model trained on Radar's own 2,000-client file; no label from this file used; Radar's own thresholds) | 21.2% [16-28] | **21.3%** | 0.17 | 2.0 mo |
| Radar watch tier, TRANSFER | 26.9% | 34.6% | 0.12 | 2.0 mo |

Radar's own evaluation on these files is weak and it says so: n1 test PR-AUC 0.12 with 28 positive rows (flagged inconclusive, 10% precision), n2 PR-AUC 0.48.

**By scenario (pooled, n = 12 to 18 each, about ±25 points):**
| | WJ warning | WJ any RM | Radar alert | Radar alert TRANSFER |
|---|---:|---:|---:|---:|
| S01 payroll | 33% | 50% | 33% | 33% |
| S02 liquidity | 33% | 61% | 39% | 22% |
| S03 collections | 0% | 11% | 39% | 28% |
| S04 refinancing | 0% | 0% | 28% | 6% |
| S05 service | 6% | 56% | 44% | 12% |
| S06 price pressure | 0% | 12% | 44% | 6% |
| S07 silent withdrawal | 0% | 0% | 31% | 31% |
| S08 management change | 62% | 62% | 62% | 25% |
| S15 distress + leakage | 25% | 33% | 25% | 17% |
| S16 payroll + price | 33% | 50% | 50% | 33% |

**Healthy and other customers flagged:**
| Group (n) | WJ warning | WJ any RM | Radar alert | Radar alert TRANSFER |
|---|---:|---:|---:|---:|
| **S10 seasonal (52)** | **0%** | 1.9% | **73.1%** | 28.8% |
| S11 stable (1,180) | 0.5% | 4.1% | 0.4% | 19.1% |
| Look-alikes L01-L15 (568) | 6.0% | 22.7% | 5.5% | 26.6% |
| S09 distress (40; not a retention decline) | 97.5% | 97.5% | 22.5% | 17.5% |

**By sector, healthy customers flagged by Radar's alert tier:** construction 7.1%, food and restaurants 6.8%, retail 8.8% (the sectors with strong Ramadan and Hajj effects) against 0.5 to 2.3% elsewhere; WASHEEJ warning tier 0.5 to 1.9% in every sector. Pre-onset coverage: Radar alert 26 to 54% across sectors, WASHEEJ warning 11 to 40%. **By size band:** Radar alert 34 to 46%, WASHEEJ warning 12 to 27%; healthy flagged 2.4 to 5.3% against 0.0 to 2.2%.

## What the evidence supports
1. **A supervised model detects more, earlier, and covers the quiet exits that rules over monthly aggregates miss.** On Radar's file its alert tier reaches 63% (75% mature) pre-onset coverage at 3.4% (1.8%) healthy flagged, against 20% (24%) at 1.0% (0.5%) for WASHEEJ's warning tier, and 36% (46%) at 5.8% (3.1%) for the any-RM tier. It is far above every baseline. On WASHEEJ's own generator, trained on 6 months of that file's labels, it is also ahead on S03 to S07 (28 to 44% vs 0 to 12%), a gap the early-detection research could not close with signs.
2. **Part of that gain is generator learning, not transferable signal.** Under the transfer test (model trained on a different file, no label from the scored file, Radar's own thresholds) it flags 21% of healthy customers and covers 21% of decliners: no better than WASHEEJ's any-RM tier on coverage and far worse on false alarms. Radar's gain depends on labelled history from the same population and a seasonal cycle it has seen.
3. **Radar is unsafe on short history and seasonality:** with 24 months it flags 73% of seasonal customers and 7 to 9% of healthy customers in the sectors with strong calendar effects (probably because it had no full seasonal cycle to learn from; not tested). WASHEEJ's calendar and sector baselines keep these at 0 to 2%. On its own 36-month file Radar flags 0% of seasonal customers.
4. **WASHEEJ is clearly better than the naive baselines** (bank rules cover 6 to 25% at 11 to 58% false flags), so its detection is real; it is not better than a supervised model that has labelled history.
5. **Abrupt deterioration** (no leading signal) is invisible to WASHEEJ before the onset (0%) and only partly to Radar (43%): a genuine gap in WASHEEJ's early detection; the WASHEEJ generator has no abrupt tag, so this is measured on Radar's file only.
6. **Distress** is handled in opposite ways: WASHEEJ flags 88 to 98% of S09 and relies on diagnosis; Radar sends them to a credit track and raises 1 to 23% as retention alerts. This is a product decision (proposal, decision D3).
7. **Neither dominates.** The mentor-facing honest statement is: label-free WASHEEJ is safer on small, short, seasonal data (the shape of the real 120-customer dataset); supervised Radar is stronger when there is long labelled history. A joint system should use Radar's score as an additional trigger only where such history exists, and let the investigation decide what the trigger means.
8. **The real hackathon dataset (120 customers, 24 months) is closer to Result 2 than Result 1.** On it Radar's own evaluation says "inconclusive" (28 test positives, 6 train months); its PR-AUC of 0.90 is driven by customers it saw earlier in the same file.

## Not measured, and why
- **Insufficient-history behaviour.** Radar's floor is 9 months of history, WASHEEJ's 6. Every customer in these datasets has the full window, so the behaviour is not exercised; a new-customer test needs a generator change.
- **Abrupt deterioration on the WASHEEJ generator**, because it has no abrupt variant.
- **Row-level PR-AUC for WASHEEJ**, because it produces tiers, not scores.
- **The joint workflow** (Radar trigger, then WASHEEJ investigation). That is the first preregistered experiment in the proposal.

## Limits
- Same-team generators on both sides; each system is in-distribution on one result. Radar's labels are generator labels.
- Radar's models in Result 2 are cold-start (25 to 140 positive rows).
- 160 declining customers pooled for Result 2; 426 for Result 1; intervals are wide.
- Alert-tier pairing is a judgement; operating points differ.
- A first version of this comparison counted customers with an unknown onset as misses; that was found and fixed during this work and the earlier interim tables are superseded by this report.
- **Radar is credited only for the first month of each episode.** An episode that opens more than 6 months before onset and stays open is discarded by `windows()` as too early, while WASHEEJ can re-fire after its 3-month suppression. This works against Radar, so its coverage and lead are if anything understated.
- **Sector and size-band breakdowns exist for Result 2 only.** They were not computed for Radar's file (the data is available; it was left out for time); the per-scenario and per-variant tables carry that file's breakdown.

## Arabic notes: cross-test (each classifier on the other's validation set)
| Classifier (out of its own domain) | Set | Coarse intent accuracy | Risk recall | False-risk rate | Competitor-mention precision / recall |
|---|---|---:|---:|---:|---|
| WASHEEJ lexicon rules | Radar realistic notes (120 usable of 128) | 27% | 25% | 11% | 0.93 / 0.70 |
| Radar TF-IDF model | WASHEEJ validation notes (48) | 62% | 88% | 32% | 0.75 / 1.00 |

Intent taxonomies differ; they were mapped to nine coarse groups (a judgement; mapping in `tools/radar_compare/nlp_score.py`). **They fail in opposite ways:** WASHEEJ's rules are precise and narrow, Radar's model is broad and over-reads (it labelled "the client did not mention any other bank but asked for a list of products and fees" as preparing to exit, which WASHEEJ's rules deliberately do not). Both sets were written by their own authors; neither says anything about real Saudi RM notes.
