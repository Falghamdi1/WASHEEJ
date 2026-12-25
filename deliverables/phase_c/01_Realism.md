# Phase C: how realistic is the synthetic data?

**Data:** SYNTHETIC, compared with FOREIGN real data. Berka is Czech retail bank accounts from 1993–98 (licence not stated, so "a public research dataset"). UCI Online Retail II is one UK wholesaler's customers (Chen 2012, CC BY 4.0). **Neither is Saudi or corporate banking.** They show structure, not level.

**Reproduce:**
- `python -m eval.realism stats --out realism_stats.json`
- `python -m eval.realism discriminate --out realism_discriminator.json`

## 1. The problem with v1, measured

Median shape of a healthy customer's monthly money in (series of 12+ months):

| Feature | Berka (real) | UCI (real) | **v1 healthy** | v2 moderate | v2 high |
|---|---:|---:|---:|---:|---:|
| Spread of monthly log change | 0.56 | 0.78 | **0.10** | 0.27 | 0.44 |
| Months with a change over ±30% | 35% | 67% | **0%** | 26% | 48% |
| Months with a change over ±70% | 3% | 37% | **0%** | 0% | 9% |
| Biggest single-month fall (log) | −0.43 | −1.30 | **−0.20** | −0.56 | −0.85 |
| Lowest month as share of mean | 0.06 | 0.00 | **0.84** | 0.61 | 0.45 |
| Lag-1 autocorrelation of changes | −0.36 | −0.48 | −0.51 | **−0.36** | −0.34 |
| Months with no flow | 0% | 17% | 0% | 0% | 0% |

- **v1 was 5 to 8 times calmer** than both real series, and a healthy customer never had a big drop. That is why Phase A showed no false warnings.
- **v2 sits between v1 and the real series.** Its noise has the same persistence as Berka (autocorrelation −0.36).
- **The real series are not corporate bank inflows.** Berka is individuals' accounts. A UCI series is one buyer's orders, while a bank sees the sum over many payers, which smooths the total. So the real panels **cannot fix the right level of noise.** That is why v2 has two regimes, and both are assumptions. Nothing in v2 was fitted to these panels.

## 2. Other v1 weaknesses, and what v2 does

| v1 | v2 |
|---|---|
| About 43% of customers declining | 8% by default (the Berka base rate; an assumption, not an STC Bank figure) |
| Every decline equally strong, linear ramp | Three strengths (subtle 35–55% move, medium, strong), 2–6 month ramps with jitter; subtle versions are partial moves |
| Healthy customers never close a product | Cards and unused facilities close for ordinary reasons; new e-commerce products open |
| No harmless look-alikes | 14: lumpy project payments, a one-off inflow, growth that settles, a surge that normalises, cost-cutting layoffs, a treasury sweep change, late government payment, a dormant product closing, a very noisy customer, resolved complaints, a temporary disruption, amplified seasonality, channel shift, a feed gap |
| Ramadan, Eid and a contractor summer dip only | Plus Hajj, back-to-school, quarter-end invoicing, year-end, quarterly VAT, annual Zakat, Eid and year-end payroll bonus. **These are our assumptions.** |
| 33 sentences (32 distinct texts in a 918-event dataset) | 65 sentences with openers and closers (1,026 distinct texts in a 5,620-event dataset), including benign look-alikes of risk phrases (an unrelated mention of another bank, a negated intention to move, an annual audit statement) |
| IDs ordered by scenario (leaks the answer) | IDs shuffled |
| Two compound mechanisms missing | S15 (distress plus leakage) and S16 (payroll move plus price pressure) |

The v1 generator, workbook and every earlier result are **unchanged**. A test checks the v1 file hash.

## 3. Can a classifier tell real from synthetic? Inconclusive

A gradient-boosted classifier tries to tell real series from synthetic ones (AUC 0.5 = cannot tell, 1.0 = always can). Three views: all features, shape features only (without the volatility itself), and volatility-matched (both sides restricted to similar spread).

| Pair | All features | Shape only | Volatility-matched |
|---|---:|---:|---:|
| Berka vs v1 | 0.998 | 1.000 | 0.983 (only 60 v1 series) |
| Berka vs v2 moderate | 0.998 | 0.998 | 0.996 |
| Berka vs v2 high | 0.996 | 0.997 | 0.997 |
| UCI vs v1 | 1.000 | 0.997 | 0.983 (only 60 v1 series) |
| UCI vs v2 moderate | 0.984 | 0.981 | 0.959 |
| UCI vs v2 high | 0.963 | 0.966 | **0.908** |
| **Berka vs UCI (two real sources)** | 0.992 | 0.988 | 0.947 |

**This test does not show that v2 is realistic.** Even two real data sources are told apart almost perfectly, because they are different kinds of data. The only readable signal is a ranking: against UCI, v2 is harder to tell apart than v1, and v2 with high noise is the hardest (0.91, below the real-vs-real reference of 0.95). That is weak evidence of closer shape, not a pass.

## 4. What would show real realism: the blind review (not done yet)

`blind_review/` holds a pack of 24 anonymous customers: 8 declining (subtle, medium, strong), 8 harmless look-alikes and 8 ordinary ones. Reviewers who did not build the generator answer, for each: declining or not, from which month they would worry, why, and how realistic it looks (1–5, with what looks artificial).

- **Send** `blind_review_pack.html` and `response_sheet.csv` only.
- **Keep** the answer key private. It is on the team's computer only, in `data/processed/analysis_results/blind_review/`, and Git ignores it.
- **Score** with `python -m eval.blind_pack score --responses <folder of returned CSVs>`. It reports reviewer accuracy, agreement, realism ratings, and how WASHEEJ did on the same 24.
- **This is pack 2 (25 Dec 2026).** Pack 1's answer key was in the public repository from 20 Nov 2026, so pack 1 was retired before anyone reviewed it. Pack 2 uses 24 other customers from the same dataset and the same questions. Do not send pack 1 or score answers to it.
- **Limit:** the generator is public too, so someone who rebuilt the dataset could match the charts to its labels. The pack relies on reviewers not looking anything up.
- **Better still:** ask someone who has seen real corporate accounts. Their "looks artificial because…" comments are the most useful result.

## 5. What v2 still is not

- **Still our own design.** Every mechanism, strength range and calendar effect is an assumption written by the same team that built the detector.
- **The noise level is unknown.** It could be calmer than moderate or noisier than high for real corporate inflows.
- **24 monthly snapshots only.** No daily or weekly behaviour, no payer-level detail, no customers who join mid-period.
- **Arabic text is authored, not collected.** Real RM notes are messier.
- **No contagion or sector-wide shocks.** Real portfolios have them.
