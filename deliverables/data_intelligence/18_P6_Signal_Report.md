# Program Phase 6: signal availability and discrimination (generator v4)

**SYNTHETIC DATA ONLY.** Development data only (seeds 81001-81003); validation and test were not read. These figures
describe the generator, not any bank. Reproduce: `python -m eval.p6_signals run` (`eval/p6_signals.py`).

This report keeps two questions apart:

- **Availability:** does a warning sign exist at all, and how early? This comes from hidden truth and is set by the
  generator's assumptions.
- **Discrimination:** can the data a bank observes tell decliners from healthy customers?
  - It is measured on the Phase 4.2 indicators, built only from rows available at the time.
  - It is reported as customer-level AUC, where 0.5 means no information.

## 1. Availability (hidden truth)

`first_observable_at` is the first day a decliner's latent loss in an affected component exceeds twice that customer's
simulated noise (`15` C11). The table gives the share of decliners for which that day falls at least N days before
onset. 1,620 decliners per regime (4 banks × 3 seeds).

| Regime | ≥ 7 days | ≥ 30 days | ≥ 60 days | ≥ 90 days | Never above 2× noise |
|---|---:|---:|---:|---:|---:|
| Pessimistic | 23.1% | 3.9% | 0.0% | 0.0% | 29.2% |
| Central | 30.2% | 19.6% | 4.3% | 0.0% | 29.2% |
| Favourable | 39.6% | 39.4% | 29.3% | 17.3% | 29.2% |

- **It differs by pathway, not by bank:** the four banks lie within 2 points of each other in every regime.
- **"Never above 2× noise" does not mean undetectable.**
  - It means the customer's **aggregate** money-in loss never exceeded twice its money-in noise.
  - Payer-level indicators still detect these customers after onset. For example, P01 is "never" for 54% of its decliners
    yet reaches 0.94 after onset (§3).
  - Phase 7 must not use this field as a "detectable" stratum (`19` §3).
- **Money-in pathways reach the threshold late or never.** P01, P02, P03, P06, P08 and P12 have 0% at 30 days even in the
  favourable regime.
- **Payroll, facility, service and engagement pathways** (P04, P05, P07, P09, P10) carry the early signs. In the
  favourable regime 59% to 73% of them reach the threshold at least 60 days ahead.
- **P11** (abrupt exit) reaches it only at or after onset, by design.
- **Hypothesis, not tested:** the wider volatility of v4 (V-2) makes money-in signs harder to see. No comparison at the
  v3.1 volatility was run.

**The conclusion about early warning rests on discrimination (§2), not on this table.**

## 2. Discrimination (observed data)

**Combined indicators:** logistic, fitted on two seeds and scored on the third; the customer's score is its maximum in
the window. Before onset, "≥ h" uses months whose data were available at least h days before onset, within 6 months of
that point. Healthy customers get a pseudo-onset drawn from the same dataset's decliner onsets.

| Bank (data available) | Regime | Before onset, ≥ 30 days | ≥ 60 days | ≥ 90 days | After onset (0-3 months), NOT early |
|---|---|---:|---:|---:|---:|
| A (all sources) | central | 0.488 | 0.501 | 0.508 | 0.932 |
| A | favourable | 0.563 | 0.542 | 0.526 | 0.926 |
| B (monthly table only) | central | 0.458 | 0.452 | 0.471 | 0.847 |
| B | favourable | 0.553 | 0.516 | 0.472 | 0.841 |
| C (all, account-keyed, late feeds) | central | 0.501 | 0.489 | 0.492 | 0.917 |
| C | favourable | 0.611 | 0.562 | 0.525 | 0.907 |
| D (no payroll files, no notes) | central | 0.510 | 0.515 | 0.503 | 0.923 |
| D | favourable | 0.599 | 0.555 | 0.503 | 0.918 |

The pessimistic regime is within 0.02 of central in every bank (`p6_signals.json`).

**Before onset there is no usable information in central.**
- All values lie between 0.45 and 0.52.
- **Bank B is below chance (0.45 to 0.47; about 3 standard errors at 360 decliners). The cause is not established.**
  - A possible cause is a shift between seeds: the three development seeds start on different calendars.
  - The regimes share one healthy population, so the repeat across regimes is not independent confirmation.
- The favourable regime adds a little, mostly at 30 days (0.55 to 0.61). This matches the availability above.
- v3.1 central gave 0.53 (`03` §11.1). v4 does not change the conclusion.

**After onset, detection stays strong.**
- AUC is 0.91 to 0.93 with event data, and 0.85 with the monthly table only (bank B).
- **On the same customers** (bank A), the monthly-table indicators alone give 0.850 after onset in central (0.847
  favourable), against 0.932 with event data.
  - So event-level sources add about 0.08 AUC after onset in this generator. That is the measured value for Workstream 3.
  - Before onset they add nothing: monthly-only 0.504, all 0.501.
- Bank B's 0.85 is consistent with this, but it is a different population.
- Part of it rests on whole-payer losses, the recorded residual (`17` §4).

**Strongest single indicators** (central; the direction was chosen after looking, so slightly optimistic):

| Bank | Before onset, ≥ 60 days (best four) | After onset (best four) |
|---|---|---|
| A | facility renewals 0.553, payer count 0.542, headcount 0.524, payroll beneficiaries 0.523 | payer count 0.727, money in 0.694, collections 0.693, payroll amount 0.687 |
| B | own transfers 0.530, card sales 0.527, money in 0.520, money out 0.519 | headcount 0.692, payroll amount 0.691, money in 0.683, card sales 0.647 |
| C | own-transfer excess 0.520, payers lost 0.519, payer count 0.518, failed transactions 0.513 | payer count 0.733, collections 0.686, payroll amount 0.686, headcount 0.683 |
| D | balance 0.522, own-transfer excess 0.522, monthly balance 0.521, headcount 0.517 | payer count 0.725, payroll amount 0.680, payers lost 0.678, headcount 0.676 |

**Facility renewals at 0.553 in bank A** reflect an approved assumption: decliners renew with probability 0.7 after the
driver (`15` §5). They are a weak residual, not an artifact in one role only.

## 3. By pathway, sector and size (central, combined, before onset ≥ 60 days)

Decliners of each group are compared with healthy customers. The groups are small (10 to 70 decliners) and **no
confidence intervals were computed**, so differences between groups are not established.

| Bank | Pathways, range | Sectors, range | Sizes (large / medium / micro / small) |
|---|---|---|---|
| A | 0.365 (P08) to 0.615 (P05) | 0.439 to 0.577 | 0.450 / 0.455 / 0.517 / 0.530 |
| B | 0.372 (P02) to 0.611 (P10) | 0.379 to 0.515 | 0.439 / 0.465 / 0.477 / 0.433 |
| C | 0.424 (P08) to 0.572 (P05) | 0.438 to 0.556 | 0.457 / 0.478 / 0.497 / 0.500 |
| D | 0.421 (P12) to 0.650 (P10) | 0.480 to 0.548 | 0.444 / 0.504 / 0.533 / 0.525 |

After onset, by pathway (bank A): 0.86 to 1.00 for every pathway except P06 (card collections), at 0.70.

## 4. What this means for Phase 7

- Do not expect early warning from these data in central or pessimistic. A candidate that "finds" it is more likely
  exploiting something unintended.
- The favourable regime is the only place a small early gain is possible, mainly about 30 days ahead, from payroll,
  facility, service and engagement pathways.
- After-onset detection is the realistic target. Report it **as such**, with and without whole-payer indicators (`17` §4).
- Data condition matters after onset (monthly only: 0.85, event data: about 0.92), not before it.
- All of this is a property of v4's assumptions (`15` §5). Without real data (D-7) nothing here transfers to a bank.
