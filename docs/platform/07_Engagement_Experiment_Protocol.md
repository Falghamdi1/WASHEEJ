# Digital engagement experiment: protocol (APPROVED 26 Dec 2026)

**SYNTHETIC DATA ONLY.** Fictional customers, not STC Bank data. Drafted 25 Dec 2026 from the outline in `02_Design.md` §6.
**APPROVED by the user on 26 Dec 2026** ("Approve as recommended"): decisions EN-D1 to EN-D7 as recommended in section 1. This covers steps 1 to 3 of section 9.
When this was committed, no code, session record, dataset or score existed for the experiment. Sections 3 to 8 are now fixed; any later change is a dated amendment that the user approves before the data it affects are scored.

## 0. Summary

**Question.** If a bank also gave WASHEEJ a record of each customer's online and app sessions, would WASHEEJ detect more
customers moving their business away, beyond what the banking figures already show?

**How it is tested.** The same detection model is run twice on the same fictional customers: once with banking figures
only, once with banking figures plus session records. Both runs may warn only the same small number of extra healthy customers.

**What the result can mean**

| Result | What it supports | What it does not support |
|---|---|---|
| Pass | The method works if real customers behave roughly as assumed in section 4. It is a reason to ask a bank for session records in a pilot | Any claim about real customers, early warning, or adding this to the product |
| Fail | Under these assumptions, session records are not worth asking for first | That session records are useless in a real bank |

**Main limit.** I choose how often, how early and how strongly fictional customers stop using the bank's channels.
Those choices largely decide the answer. So the most useful output is the comparison across the versions in sections 4.2 and 4.3: how common and how
early this behaviour must be before session records help.

**"No gain" is the likelier result.** Harmless drops in online use are far more common than real ones (section 4.2), and earlier results were weak:

| Earlier finding (synthetic) | Source |
|---|---|
| "Logins fall before money" was rejected: 3% of decliners before onset, against 10% of healthy customers | `deliverables/early_detection_research/01_Research_Report.md` §3b, H4 |
| Before onset, engagement alone is close to guessing: AUC 0.521 (central), 0.526 (favourable); 0.5 is guessing | `deliverables/data_intelligence/09_Experiment_Register.md` |
| After onset, removing engagement columns changed the gain unevenly: A +8.5 to +8.9, B +6.1 to +5.3, C +10.7 to +7.8, D +11.8 to +11.7 points | `docs/program/11_Stage2_E2_Model_Comparison.md` §4 |

These tests used monthly login totals; session records have never been tested. The first two used generators older than the current v4.

## 1. Decisions for the user

| # | Decision | Recommendation |
|---|---|---|
| EN-D1 | **Use of outcome labels.** `CLAUDE.md` rule 6 allows a model trained on outcome labels only for approved cases (D1, D-3, S2-0). This experiment needs its own approval | **Extend rule 6 to this protocol on the same terms:** labels in a training-only table, as-of cutoff, manifest, evaluation code only, no probability on screen. The sentence is added to `CLAUDE.md` when the protocol is committed |
| EN-D2 | **The assumptions** in section 4 | **Approve as written, marked as not reviewed by a banker.** A reviewer's comments would be most useful before step 1, so tell me if you would rather wait for one |
| EN-D3 | **Main question** | **Detection within 60 days after decline starts.** Early warning is reported beside it but decides nothing, because any early gain would mostly repeat the timing I assumed |
| EN-D4 | **Banks** | **A, C and D.** Bank B delivers monthly totals only, so both runs would be identical there |
| EN-D5 | **New seeds** | **82013, 82014, 82015** for validation. This also adds them to the allowed list in the guard test `tests/test_s2_harness.py`. Stage 6's reserved seeds (82010 to 82012) stay untouched |
| EN-D6 | **Pass rules** in section 7 | **Approve as written.** Rules 1 and 2 use the existing bars. Rule 3 and the 1.0-point control limit are new |
| EN-D7 | **No sealed test** | **Agree.** The outline limits this to development and validation, so a pass cannot support adding anything to the product |

Approving covers steps 1 to 3 of section 9 (commit the protocol, write tests and code, run development). Generating validation data is a
separate approval. Pushing, merging, or any product change is not included.

## 2. What stays unchanged

- The product: nothing under `washeej/` is edited, so the engine code hash stays `1f0687d2ca1c6c71`.
- The frozen generators, every threshold and risk definition, the evidence gate, and human review.
- Files whose hashes were recorded by Stage 2, Stage 6, Phase 7 or Missing Source V2.
- The empty `login_sessions` table: records are written to files, and no database change is made.
- Existing datasets: their tables are read, never rewritten.

## 3. What is compared

Today's engine is **S0**. Its warnings are always kept; a model can only add to them.

| Run | Model reads | Role |
|---|---|---|
| **S0** | No model | Reference |
| **A** | Banking columns | **Deciding comparison** |
| **B** | Banking columns + session columns (section 5) | **Deciding comparison** |
| B-monthly | Banking columns + monthly login and user totals counted from the same sessions | Reported: are monthly totals enough? |
| S-only | Session columns only | Reported |
| V2-G | The frozen Stage 2 model, with the generator's own monthly logins. It passed its sealed test and is not switched on in the product | Reported |
| Baselines | Lag-12, Gregorian-only, Level-6, Level-6 sector, RM rules | Reported, including where they win |

**B against A decides, not B against S0.** Banking columns alone already added 7.10 points over S0 on held-out development data (V2-G, banks
A to D). Comparing B with S0 would credit that gain to session records.

**Existing monthly logins are removed from A and B.** In the frozen generator, `digital_logins` already falls with the hidden loss of business
in pathways P07, P09 and P11. Leaving it in would leak the answer and spoil the control in section 4.2.
- `logins_ratio` and `users_ratio` are dropped from both runs.
- `failed_ratio` stays in both: it counts failed transactions, not logins.
- S0 is identical in both runs. It still reads the generator's monthly logins, which can raise a watch.
- **Limitation:** the new sessions do not add up to those monthly logins. The two describe different draws for the same customer.

**Model, fixed now:** LightGBM with the frozen V2-G settings and its number of leaves per bank, refitted for A and B on development data. No setting is tuned.
Model and bootstrap seed 20261225; 2,000 resamples.

## 4. Assumptions

**None of these values comes from a bank or a cited study.** They are my choices. Where a value was matched to something in this project, the table says so.
Every range is drawn uniformly unless stated.

### 4.1 The same in every world

| Item | Assumption |
|---|---|
| Users per customer | 2, 4, 8 or 18 by size, as in the frozen generator |
| Normal use | 10 to 20 logins per user per month, as in the frozen generator; week-to-week variation of 0.3 (log scale). 90% fall on Sunday to Thursday |
| Session details | 60% web portal, 40% app. Length is log-normal: median 6 minutes, spread 0.6 (log scale) |
| Low but stable use | 15% of customers, in every role, log in about once a week in total |
| Seasonal use | Follows the sector's Ramadan, Hajj and summer pattern, at half its strength |
| Link to banking activity | Logins move with the customer's own transaction count (elasticity 0.3). This part repeats what banking figures show |
| Harmless fall: change of user setup | 8% of customers a year, every role |
| Harmless fall: switch to an integrated feed | 3% of customers a year, every role. In half, the feed writes one record per working day with channel `feed`; in the other half it leaves no record |
| Unrelated rise in use | 3% of customers a year, every role: 1.2 to 1.8 times normal, reached over 30 to 90 days |
| Shape of any fall | Depth 30% to 80%, over 30 to 90 days. Half are all users fading, half are users leaving one by one. **Identical for harmless falls and real disengagement** |
| Timing and duration | Harmless falls and rises can start on any day. All changes last to the end of the data, with no recovery. If a customer has two, they multiply |
| Distress, recovery, look-alike and payroll-split customers | The harmless patterns above only |
| Decliners who do not disengage | Keep their usual use. This covers "highly engaged while other signals deteriorate" |
| Late records | 5% of customer-days arrive 1 to 10 days late, every role |
| Missing records | 3% of customer-months, every role, plus one feed outage of 1 to 3 days per bank each year |

The two harmless falls add up to 11% of customers a year. That is close to an earlier measurement on older synthetic data, where 3% of healthy customers
showed logins down 30% in a three-month window.

**No pattern belongs to one role.** Every fall, rise, gap and late record occurs in healthy customers too. An earlier note signal appeared in 0% of
healthy customers and had to be written off as a generator artifact.

### 4.2 What differs: how often and when decliners disengage

| World | Decliners who disengage | Start, relative to onset | Use |
|---|---|---|---|
| **Null** | 0% (harmless falls only), and no link to banking activity | None | Control: session records must not help |
| **Weak** | 10% | 0 to 90 days after | Development, reported |
| **Central** | 21% | 60 days before to 60 days after | **Decides** |
| **Strong** | 40% | 120 days before to onset | Development, reported |

- **21%** is the combined share of the three pathways in which the frozen generator already lowers engagement (P07 9%, P09 7%, P11 5%).
- Who disengages is drawn at random among decliners, independent of pathway.

**Why passing is hard.** Counts for banks A, C and D on development data:

| | Customers |
|---|---|
| Decliners who disengage, central world (21% of 1,260) | About 265 |
| Healthy customers with a harmless fall (11% a year of 11,700, over 3 scored years) | About 3,900 |
| Extra decliners needed to pass (3 points) | 38 |
| Extra healthy customers allowed (0.5 points) | 58 |

- In the central world, a fall in online use alone therefore cannot realistically pass. It can help only when it strengthens a weak banking sign.
- V2-G already detects 44% of these decliners (554 of 1,260). Even with no false alerts, disengagement could add at most about 6 points in the weak world, 12 in
  central and 22 in strong.
- Every world may fail. Section 4.3 therefore adds a version with few harmless falls, so the report can show what makes the difference.

### 4.3 Other versions

| Version | Change | Use |
|---|---|---|
| **More harmless falls** | Central, with both harmless rates doubled (22% of customers a year) | Rule 3 |
| **Poor feed** | Central, with 10% of customer-months missing and 15% of customer-days late | Rule 3 |
| **Few harmless falls** | Central and strong, with harmless falls at 2% of customers a year in total | Development, reported. Cannot pass the experiment |

## 5. Session records and columns

**One record per session:** customer, pseudonymous user, start time, minutes, channel, and arrival time (`available_at`). A separate coverage file
says which customer-days were received.

**Columns, fixed now.** All use only records that had arrived by the assessment date. "Normal" is the
customer's own median over the 26 weeks that end where the last 28 days begin. Records with channel `feed` count only in `ses_feed_share`.

| Column | Meaning |
|---|---|
| `ses_logins_ratio` | Logins in the last 28 days against normal |
| `ses_users_ratio` | Active users in the last 28 days against normal |
| `ses_days_ratio` | Days with any session, last 28 days against normal |
| `ses_minutes_ratio` | Total minutes, last 28 days against normal |
| `ses_days_since_last` | Days since the last session, capped at 90 |
| `ses_slope_12w` | Trend of weekly logins over 12 weeks |
| `ses_weeks_below` | Consecutive weeks below 75% of normal |
| `ses_users_lost_n` | Users active in the previous 26 weeks and absent in the last 28 days |
| `ses_top_user_share_chg` | Change in the share of sessions made by the most active user |
| `ses_feed_share` | Share of records with channel `feed`, last 28 days |
| `ses_weeks_received_12` | Weeks of session data received, of the last 12 |

- A day not received is missing, **never zero logins**. Fewer than 14 received days in the last 28 leaves the other columns empty.
- Customers with fewer than 3 usual users keep their columns, and results are also shown without them. Today's engagement check already skips them, because one person
  leaving is not a pattern.

## 6. Data and measures

| Split | Data | Use |
|---|---|---|
| Development | Existing banks A, C, D, central regime, seeds 81001 to 81003: 9 datasets, 1,260 decliners. New session files are added beside them | Fit, set thresholds, all worlds |
| Validation | Seeds **82013 to 82015**, banks A, C, D, central regime: 9 new datasets, 1,260 decliners | One scoring, central world and its two stress versions |

- **Seeds.** 82013 to 82015 appear in no dataset record in the four worktrees and in no seed register (checked 25 Dec 2026). They cover the generator's three validation calendars.
- **Central regime only.** The three regimes reuse the same customers, so they are not independent evidence.
- **Units, labels and timing** follow the Stage 2 protocol: monthly assessment, at least 12 months of history, first-release banking data, onset from the hidden truth
  and used only in evaluation code.
- **Random numbers** use new stream numbers (9000 and above), which the frozen generator does not use, and include the bank, so banks do not share draws. All worlds share the same underlying draws, so they differ only by the assumptions.

**Measures**, each by bank with a 95% interval:
- decliners detected within 30, 60 and 90 days after onset;
- warnings 30 and 60 days before onset, with the chance level beside them;
- healthy customers warned, false alerts per 100 customer-months, precision and lead time;
- customers with a harmless fall who were warned.

"Healthy customers" here means the Stage 2 stress set: healthy, look-alike and recovery customers.

## 7. Rules (fixed before any code)

**Common warning allowance.** A and B use the same allowance: the largest value in the Stage 2 grid (0.50 to 0.05 points) at which **both** meet the Stage 2 margin
rule, mean + 2 SD of the realized increase at most 0.5, over the nine held-out bank and seed cells. If there is none, the experiment stops as "not shown".

**Controls, on development.** One refit can move the gain by about a point by chance, so each control uses 20 repeats. In a repeat, each customer's session columns
are swapped with those of another customer of the same bank and size.
1. **Swapped central world:** the average gain of B over A across 20 repeats must be below 1.0 point.
2. **Null world, not swapped:** the gain must be below 1.0 point, or no higher than the largest of 20 swapped repeats of the null world.

If either fails, something is probably leaking. Work stops until the cause is found and reported.

**Pass rules, central world, banks A, C and D pooled**

| # | Rule |
|---|---|
| 1 | B detects at least **3 points** more decliners than A within 60 days after onset, with the 95% paired interval above 0 |
| 2 | In every bank, B raises the share of healthy customers warned by at most **0.5 points over S0** |
| 3 | With models and thresholds unchanged: under the poor feed, B keeps at least half of its gain over A; with more harmless falls, B stays within **1.0 point over S0** in every bank |

- **Development:** all three rules on held-out seeds, and no single bank and seed cell above 0.5 points at the common allowance. **If any fails, no validation data are generated**
  and the experiment ends with a report.
- **Validation:** the same three rules, scored once.
- The assumptions are not adjusted after a result. A coding error may be fixed; the fix and both results are reported.
- "No gain" is a valid result.

## 8. Checks written before the code

1. The session generator changes no existing file, and the same seed gives the same records.
2. Every pattern in section 4.1 appears in every role at its stated rate, within sampling error.
3. The column code never opens the hidden truth, and no column uses a record that arrived after the assessment date.
4. A missing day gives a missing value, never zero.
5. A and B have identical rows, folds, settings and S0 warnings; they differ only in the session columns.
6. Given the original V2-G columns, the harness reproduces the stored V2-G development scores for banks A, C and D.
7. The seed guard refuses every used or reserved seed.

## 9. Order of work

| Step | Work | Stop point |
|---|---|---|
| 1 | Commit this protocol and the `CLAUDE.md` sentence, before any code | |
| 2 | Write the checks, then the generator (`simgen/engagement.py`) and evaluation code (`eval/eng_*.py`) | |
| 3 | Development: rescore S0, build the worlds, run the controls and rules | **Report to the user** |
| 4 | If development passes: freeze and record file hashes | **Approval to generate validation data** |
| 5 | Generate 82013 to 82015 and score once | |
| 6 | Report both runs, whatever the result | **User decides what follows** |

**Machine**
- One job at a time under `eval.guarded_run`; Docker off; restart Windows before long runs.
- **S0 must be rescored.** Its saved scores belong to earlier code versions. At the recorded rate (36 datasets in 3 h 20 min with 2 workers), 9 datasets take about 50 minutes, once for
  development and once for validation.
- **Disk:** about 0.8 GB for the validation datasets. C: has 19 GB free.
- **Session volume:** about 6 million sessions per dataset at the assumed rates. Columns are built one dataset at a time, and raw sessions are kept for one example only; the rest can be rebuilt from the seed.
- Building the session records has not been timed. The first dataset will be timed before the rest run.

## 10. Limits to state in any report

- The result tests the assumptions in section 4, not real behaviour. No banker has reviewed them.
- Any early-warning gain reflects the assumed start dates.
- The same generator made the development and validation customers, so validation shows repeatability, not realism.
- The Stage 2 model that A and B are based on is not switched on in the product.
- Session records describe staff behaviour at a corporate customer. A real pilot would need the bank's own privacy and legal review before any are shared.
