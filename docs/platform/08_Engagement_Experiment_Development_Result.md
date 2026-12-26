# Digital engagement experiment: development result

**SYNTHETIC DATA ONLY.** Fictional customers, not STC Bank data. Run on 26 Dec 2026 under the approved protocol, `07_Engagement_Experiment_Protocol.md`.

## Result: not passed. The experiment ends here

**Adding session records to the banking figures did not help the model detect more declining customers.** The gain was **+0.24 points** (537 against 534 of
1,260 decliners; 95% interval −0.48 to +0.95). The rule required at least 3 points.

As the protocol requires, no validation data were generated. Seeds 82013 to 82015 remain unused.

| Rule | Needed | Measured | Met |
|---|---|---|---|
| 1. Extra decliners detected within 60 days of onset, B over A | At least 3 points, interval above 0 | +0.24 (−0.48 to +0.95) | **No** |
| 2. Extra healthy customers warned over today's engine, every bank | At most 0.5 points | A 0.20, C 0.08, D 0.11 | Yes |
| 3a. Gain kept with a poor feed | At least half of the gain | 0.00 of 0.24 | **No** |
| 3b. Extra healthy customers warned with more harmless falls, every bank | At most 1.0 point | A 0.20, C 0.08, D 0.13 | Yes |
| Development only: no single bank and seed cell above 0.5 | 0.5 | 0.52 | **No** |

The common warning allowance was 0.10 points. Both controls passed, so there is no sign of leaked information:

| Control | Limit | Measured |
|---|---|---|
| Swapped session columns, average of 20 repeats | Below 1.0 | −0.77 (range −1.75 to −0.32) |
| Null world, where nobody disengages | Below 1.0 | −0.40 |

## All systems, banks A, C and D pooled

| System | Decliners detected within 60 days (of 1,260) | Warned at least 30 days early | Healthy customers warned at least once (of 11,700) | False warnings per 100 customer-months |
|---|---|---|---|---|
| Today's engine (S0) | 454 | 143 | 5,251 | 1.82 |
| **A: banking figures** | **534** | 144 | 5,261 | 1.83 |
| **B: banking figures and sessions** | **537** | 144 | 5,266 | 1.83 |
| Banking figures and monthly login totals | 535 | 143 | 5,264 | 1.83 |
| Session records only | 467 | 153 | 5,614 | 2.00 |
| Stage 2 model (V2-G) | 554 | 143 | 5,261 | 1.83 |
| Same month last year (lag-12) | 793 | 494 | 10,376 | 8.95 |
| Level against last 6 months | 867 | 542 | 11,179 | 15.80 |
| Same, adjusted for sector | 876 | 553 | 11,190 | 16.01 |
| RM rule: money in down 20% | 1,060 | 891 | 11,548 | 28.53 |
| Any of the four RM rules | 1,116 | 952 | 11,625 | 34.41 |
| Gregorian-only calendar | 335 | 192 | 9,026 | 4.78 |

- Every run in the first six rows includes today's engine's warnings.
- **The three simple detectors and the RM rules detect more decliners and warn earlier**, but they warn 89% to 99% of healthy customers at least once.
- The Gregorian-only calendar detects fewer decliners than today's engine and still warns 77% of healthy customers.
- Session records gave no extra early warning.
- V2-G is shown for reference. It uses the generator's own monthly login columns, which A and B leave out.

## Why it did not help

| Version | Gain of B over A, points | 95% interval |
|---|---|---|
| Null: nobody disengages | −0.40 | −1.11 to +0.40 |
| Weak | −0.32 | −1.03 to +0.48 |
| **Central (decides)** | **+0.24** | −0.48 to +0.95 |
| Strong | −0.63 | −1.51 to +0.24 |
| Central, few harmless falls | −0.40 | −1.19 to +0.32 |
| Strong, few harmless falls | −0.40 | −1.43 to +0.63 |
| Central, poor feed | 0.00 | −0.71 to +0.79 |
| Central, more harmless falls | +0.32 | −0.48 to +1.11 |

- **The model did receive the signal.** From 30 to 120 days after a real fall starts, the median customer's logins are at 72% to 80% of normal.
- **It improves the ranking when disengagement is common.** In the strong world, the ranking score (AUC, where 0.5 is chance and 1 is perfect) rises from 0.81 to 0.84 in bank A, 0.82 to
  0.84 in C and 0.83 to 0.85 in D. In the central world it barely changes.
- **The improvement does not reach the few warnings allowed.** The allowance permits about 12 extra healthy customers out of 11,700, so only the most
  extreme scores raise a warning. In the central world, about 8% of customer-months *without* real disengagement also show logins below 60% of normal.
- Few harmless falls did not rescue the result, so harmless falls alone do not explain it. Week-to-week variation and the strict allowance probably matter too, but this was not tested.
- The whole net gain, 3 customers, is among decliners who really disengaged (113 against 110 of 265). The others are unchanged (424 against 424 of 995). Three customers is too few to separate from chance.
- Without customers who usually have fewer than 3 users: 369 against 367 of 819 decliners, and 3,543 against 3,540 of 7,807 healthy customers warned.
- Healthy customers with a harmless fall: today's engine warned 1,509 of 3,331, A 1,511 and B 1,514.

The ranking scores and login levels in this section were calculated after the result, to check that the null result was not a coding fault. They decide nothing.

## What this means

- Under these assumptions, session records are **not** worth asking a bank for first.
- It does **not** show that session records are useless in a real bank. The behaviour was assumed, and no banker has reviewed the assumptions.
- It says nothing about uses other than extra warnings, for example helping an RM understand a customer who has already been flagged. That was not tested.

## Deviation from the protocol

**Quarter-end term.** The seasonal login pattern was copied from the frozen generator and included its quarter-end rise (up to 3.5% at half strength, outside retail). The protocol lists only Ramadan, Hajj and
summer. It was found after the result. The worlds that the rules use were rebuilt and rescored without it:

| Gain of B over A, points | As run | Without the quarter-end term |
|---|---|---|
| Central | +0.24 (−0.48 to +0.95) | −0.32 (−1.03 to +0.40) |
| Null | −0.40 | −0.48 |
| Poor feed | 0.00 | −0.24 |
| More harmless falls | +0.32 | −0.08 |

One rule changes: the worst single bank and seed cell becomes 0.22, so the development-only cell rule would be met. Rules 1 and 3 still fail, so the experiment still does not pass. The code is kept as it ran. The swapped controls were not repeated.

## Choices the protocol did not spell out

All were fixed in the code before any experiment score existed.

- "Normal" is the median of the 28-day windows, stepped weekly, inside the 26 weeks. At least 8 windows are needed.
- A week counts as received with at least 4 days. The 12-week trend needs at least 8 weeks. Ratios are capped at 20.
- "Days since the last session" counts received days only, so a gap in the feed is not read as inactivity.
- The link to transaction count compares with the customer's own first 12 months.
- When users leave one by one, at least one leaves and at least one stays.
- The 2% rate of the "few harmless falls" version is split 8 to 3 between setup changes and integrated feeds, as in the main version.

## Checks and reproducibility

- The seven checks in protocol section 8 were written before the code and pass. Tests for feed gaps, session rows and the edges of the pass rules were added after the code, before any score. The sample in
  the pattern-rate test was cut from 6,000 to 1,800 customers to save memory. With the seed-guard, Stage 6 and Stage 8 tests, 74 tests pass. The full test suite has not been run with this code.
- With the original columns, the code reproduces the stored Stage 2 scores exactly (largest difference 0.0) and the same counts in all three banks.
- Today's engine was rescored on all nine datasets at code hash `1f0687d2ca1c6c71`.
- The memory guard stopped the run several times. Interrupted parts were rerun from the start. The decision step completed once, after every score existed. Two earlier attempts were stopped before
  they produced a result.
- Later parts ran with one maths-library thread to save memory. The Stage 2 check was repeated with that setting and matched exactly.
- The rule and system figures, all allowances and the SHA-256 of the code are in `data/processed/analysis_results/engagement/dev_results.json`. The ranking scores, login levels and quarter-end
  comparison, with their scripts, are in the `after_result` folder beside it. Commands are at the top of `eval/eng_run.py`.

## Limits

- The result tests the assumptions in protocol section 4, not real behaviour.
- These are development data: the seeds were already used to develop the Stage 2 model.
- The Stage 2 model behind A and B is not switched on in the product, and nothing in the product changed.
- Session records describe staff behaviour at a corporate customer. A real pilot would need the bank's own privacy and legal review first.
