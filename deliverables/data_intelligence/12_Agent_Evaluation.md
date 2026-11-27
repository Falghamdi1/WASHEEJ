# Phase 4, step 4.5: the investigation agent, evaluated separately

**All data are SYNTHETIC.** Nothing here measures any bank. Protocol: `06_Phase4_Protocol.md` section 7.
**Sections 1 to 5 were written and committed before any case was scored.**

## 1. Scope

- **What:** how the existing investigation of a case performs. The agent is **not changed**. A detection gain (amendment 10)
  implies nothing about the agent, and the reverse.
- **Cases:** the **original engine's** alerts. The after-onset candidate's added warnings are left out: the agent's tools
  read monthly data and cannot see event-level evidence.
- **Data:** `team_v41_central_val1-3` only. Nothing is fitted or tuned, so no validation version is used. Regimes share
  customers; the sealed-test seeds are used up and not touched.
- **One case per customer:** decliners and distress customers, the first alert with a data month from onset-9 to onset+2;
  everyone else, the first alert at any time. Reported for all cases and for those that reach a relationship manager
  (Monitor or above).
- **Every** such case is scored (template mode is deterministic), which replaces the "fixed sample" of protocol 06 with
  per-pathway and per-pattern tables. Strata under 20 cases are marked too small to judge.
- A check that verdict and concern for every alert equal the cached engine output must pass.

## 2. Expected outcome (from the design definitions, `02` section 5)

| Customer | Verdict counted as right | Counted as wrong | Expected named explanation |
|---|---|---|---|
| Decline (P01-P11) | deterioration | contraction, seasonal | activity moving to another provider (P07 also: operational problems) |
| Decline with distress (P12) | deterioration or contraction | seasonal | moving to another provider, or financial distress |
| Distress (P13) | contraction | deterioration, seasonal | financial distress |
| Recovery (R14) | contraction, seasonal | deterioration | none |
| Payroll split | ambiguous by design: reported, not scored | - | none |
| `T_season` | seasonal | deterioration | seasonal |
| `T_contraction` | contraction | deterioration | business contraction |
| `T_channel` | seasonal | deterioration | channel migration |
| `T_service` | none required | deterioration | operational problems |
| `T_shock` | none required | deterioration | temporary disruption |
| `T_feed` (primary or second pattern) | inconclusive | deterioration | incomplete data |
| Other healthy | seasonal | deterioration | none |

- **Inconclusive is an abstention:** reported on its own line, neither right nor wrong (for `T_feed` it is the right answer).
- A healthy customer with a second pattern counts as acceptable if the result fits either pattern.
- **Scope**, only where a deterioration verdict is right: payroll-only (P04), facility-only (P05) and POS-only (P06) should
  be `single_product`; the other pathways `multi_product` or `relationship_wide`.

## 3. Metrics

**True by construction in template mode** (reported, never as achievements): every tool runs; the template report is built
to pass the evidence gate; the playbook action follows from the verdict; the two standard unknowns are always listed.

**Informative:**
1. verdict against section 2, by pathway and pattern;
2. share of decliners and of healthy customers on which it abstains;
3. false deterioration verdicts on healthy customers, by pattern;
4. the expected explanation: rank among the eight and status;
5. whether the ten questions show both supporting and contradicting evidence;
6. share of cases naming missing evidence specific to the case (a tool without data);
7. scope accuracy;
8. pass rate of the ten-question check, and any forbidden claim.

## 4. Secondary: tool selection by the local model

Template mode cannot measure "relevant tools selected". A seeded sample of 2 cases per pathway or pattern is run with the
local `qwen3:8b`. If the model server fails, this is "not measured". Relevant tools, fixed here:

| Scenario | Tools that must be among those selected |
|---|---|
| P01, P02, T_churn | inflow_outflow_compare |
| P03, T_treasury | transfer_destination_check |
| P04, P05, P06, T_restructure, T_renewal, T_channel, payroll split | product_usage_check |
| P07 | service_quality_check, product_usage_check |
| P08 | inflow_outflow_compare, interactions_check |
| P09 | engagement_check |
| P10 | transfer_destination_check, product_usage_check |
| P11 | inflow_outflow_compare |
| P12 | distress_check, transfer_destination_check |
| P13, T_contraction | distress_check, inflow_outflow_compare |
| T_service | service_quality_check |
| T_price, T_mgmt | interactions_check |
| T_season | baseline_calendar_check |
| T_shock | persistence_check |
| H00, R14 | not scored |

## 5. Not claimed

No claim about how an RM would judge a report, about Arabic output quality, or about real customers.

## 6. Results (27 Nov 2026, synthetic central validation data, agent unchanged)

The case table equals the engine's own output for all 16,786 alerts. Reproduce: `python -m eval.agent_eval_v3 cases | score | local`.
2,962 of 3,000 customers had a case; 386 of those cases reach an RM.

### 6.1 What stands out

- **Cases that reach an RM are mostly healthy customers (297 of 386, 77%).** This mostly reflects the base rate (87% of
  customers are healthy) and the engine's detection precision; it is not a property of the investigation. Of those healthy
  cases, 139 are given a deterioration verdict.
- **Correction to how healthy customers read below:** 1303 of 1519 patterned healthy cases (86%) were raised
  **before the benign pattern had even started**, so sections 6.2 and 6.3 say little about how the patterns are handled. See 6.7.
- **When the pattern is there** (post-hoc, 6.7): renewal, restructuring and treasury policy are often called deterioration;
  channel shift, contraction and service trouble are named correctly about half the time.
- **Distress is rarely recognised:** a contraction verdict for 1 of 54; 12 of those cases are at or after onset, of which
  1 is called contraction and 9 are inconclusive.
- **Abstention is the common answer** for decliners (175 of 233), but most of those cases are raised before the onset.

### 6.2 Verdicts (one case per customer)

| Customers | Cases | Right | Abstained | Wrong | Other | Reach an RM |
|---|---:|---:|---:|---:|---:|---:|
| decline | 233 | 52 | 175 | 6 | 0 | 70/233 (30%) |
| distress | 54 | 1 | 48 | 5 | 0 | 9/54 (17%) |
| healthy | 2585 | 124 | 2310 | 139 | 12 | 297/2585 (11%) |
| recovery | 30 | 0 | 30 | 0 | 0 | 3/30 (10%) |
| apart | 60 | - | - | - | - | 7/60 (12%) |

For healthy and recovery customers, "wrong" includes every deterioration verdict. "Right" for healthy is mostly
inconclusive on feed-gap customers, but only 2 of 107 of those cases even overlap the gap:
**that is abstention, not recognition.**

| Decliner cases | Cases | Deterioration | Inconclusive | Reach an RM |
|---|---:|---:|---:|---:|
| Case before the onset month | 163 | 14 | 143 | 25 |
| Case in the onset month or later | 70 | 37 | 32 | 45 |

The unit is the **first** alert in the window, which can be months before onset. A later alert of the same customer may
say more; this evaluation does not measure that.

### 6.3 By pathway and benign pattern

Share given a deterioration verdict (95% interval). For decliners higher is better; for everyone else lower is better.
Strata under 20 cases are too small to judge.
**For healthy patterns this table mostly shows cases raised before the pattern started; use 6.7.**

| Scenario | Cases | Deterioration verdict | Expected explanation leads | Reach an RM |
|---|---:|---:|---:|---:|
| A_split | 60 | 7% [3-16] | n/a | 7/60 (12%) |
| H00 | 1158 | 5% [4-6] | 6/159 (4%) | 123/1158 (11%) |
| P01 | 40 | 8% [3-20] | 5/40 (12%) | 4/40 (10%) |
| P02 (too small) | 10 | 10% [2-40] | 1/10 (10%) | 2/10 (20%) |
| P03 | 25 | 32% [17-52] | 10/25 (40%) | 10/25 (40%) |
| P04 | 36 | 17% [8-32] | 9/36 (25%) | 11/36 (31%) |
| P05 | 20 | 20% [8-42] | 4/20 (20%) | 5/20 (25%) |
| P06 (too small) | 19 | 21% [9-43] | 6/19 (32%) | 5/19 (26%) |
| P07 | 23 | 22% [10-42] | 9/23 (39%) | 9/23 (39%) |
| P08 (too small) | 16 | 19% [7-43] | 5/16 (31%) | 4/16 (25%) |
| P09 (too small) | 17 | 35% [17-59] | 7/17 (41%) | 7/17 (41%) |
| P10 (too small) | 10 | 50% [24-76] | 5/10 (50%) | 5/10 (50%) |
| P11 (too small) | 10 | 40% [17-69] | 6/10 (60%) | 4/10 (40%) |
| P12 (too small) | 7 | 29% [8-64] | 3/7 (43%) | 4/7 (57%) |
| P13 | 54 | 7% [3-18] | 1/54 (2%) | 9/54 (17%) |
| R14 | 30 | 0% [0-11] | n/a | 3/30 (10%) |
| T_channel | 87 | 2% [1-8] | 3/87 (3%) | 8/87 (9%) |
| T_churn | 184 | 7% [4-11] | 3/28 (11%) | 23/184 (12%) |
| T_contraction | 130 | 3% [1-8] | 42/130 (32%) | 10/130 (8%) |
| T_mgmt | 103 | 1% [0-5] | 0/13 (0%) | 6/103 (6%) |
| T_price | 129 | 6% [3-12] | 0/21 (0%) | 18/129 (14%) |
| T_renewal | 142 | 11% [7-18] | 1/17 (6%) | 20/142 (14%) |
| T_restructure | 118 | 4% [2-10] | 0/14 (0%) | 13/118 (11%) |
| T_season | 160 | 4% [2-9] | 5/160 (3%) | 20/160 (12%) |
| T_service | 133 | 9% [5-15] | 14/133 (11%) | 23/133 (17%) |
| T_shock | 111 | 3% [1-8] | 9/111 (8%) | 10/111 (9%) |
| T_treasury | 130 | 8% [5-15] | 0/11 (0%) | 23/130 (18%) |
| feed gap (either pattern, healthy) | 107 | 3% [1-8] | 7/107 (7%) | 9/107 (8%) |

### 6.4 Quality of the investigation

| Measure | All cases | Cases reaching an RM |
|---|---:|---:|
| Shows supporting evidence | 1432/2962 (48%) | 334/386 (87%) |
| Shows contradicting evidence | 2617/2962 (88%) | 317/386 (82%) |
| Shows both | 1146/2962 (39%) | 265/386 (69%) |
| Shows both, when a verdict is given | 170/240 (71%) | 147/212 (69%) |
| Names missing evidence specific to the case | 1588/2962 (54%) | 203/386 (53%) |
| Expected explanation leads, decliners | 70/233 (30%) | 60/70 (86%) |
| Ten-question check passed | 2962/2962 (100%) | 386/386 (100%) |
| Forbidden claims | 0 | 0 |

**Scope** (right deterioration verdicts only): 43/51 (84%). Single-product declines are called single-product in 7/14 (50%); wider declines are called wider in 36/37 (97%).

**True by construction in template mode, not achievements:** evidence gate pass 2962/2962 (100%), action from the playbook 2962/2962 (100%).

### 6.5 Local model (secondary, `qwen3:8b`)

50 sampled cases; 49 used the model (the rest closed as seasonal without a call).

| Measure | Result |
|---|---:|
| All relevant tools selected | 38/49 (78%) |
| Median tools selected (of 11) | 9 |
| Valid report JSON | 49/49 (100%) |
| Draft passed the evidence gate | 42/49 (86%) |
| Kept the deterministic verdict | 48/49 (98%) |
| Median seconds per case | 17 |

- **Tool selection:** the model usually reads 9 of the 11 tools, yet it misses a needed one in 11 of 49 cases. 6 of those 11
  are `P07`, `T_service` and `T_shock` (none of their 2 cases each had all needed tools), which need the service or
  persistence tool. The selected tool names were not saved, so this is by scenario only.
- **Below the selection bar:** `docs/LOCAL_MODELS.md` required a final gate pass of at least 90% and rejected `qwen3.5:4b`
  at 83%. Here `qwen3:8b`, the product default, passes 86% (42 of 49, interval 73-93%). The sample and data differ from
  that test, and the interval includes 90%.
- **Blocked drafts:** the gate blocked 7, and the second attempt rescued none. A re-run of those 7 (to record reasons,
  not part of the pre-registered run) blocked all 7 again, each for a number not in the cited evidence. In the two
  inspected, the model turned a ratio such as 0.74 into "74%". The statement is arithmetically right, but the number is
  not in the evidence, so the gate withholds the report as designed. **The gate should not be loosened.** A fix (the tool also
  giving the percentage, or a prompt rule) is a product change for you to approve; none was made.

### 6.6 Limits

- One synthetic generator; notes and the Arabic reader are by the same team.
- "Expected" outcomes are design definitions written for this evaluation, not an RM's judgement.
- Nothing was changed in the agent in response to these results.

### 6.7 Post-hoc: healthy cases once the pattern exists

**Added after seeing section 6, so it is exploratory. It sits beside the pre-registered reading and does not replace it.**
Reproduce: `python -m eval.agent_eval_posthoc`. Hidden pattern start dates are re-derived for evaluation only
(t0 month equals the first missing month for all 112 feed-gap customers). Unit here: the first alert from the pattern's start month to 5 months later. `T_season` runs throughout
and is not listed.

| Pattern | First cases raised before it started | Cases after start | Deterioration verdict | Expected explanation leads | Reach an RM |
|---|---:|---:|---:|---:|---:|
| T_channel | 82/87 | 87 | 11 (13%) | 48/87 | 21 |
| T_churn | 161/184 | 158 | 16 (10%) | 5/22 | 25 |
| T_contraction | 110/130 | 126 | 9 (7%) | 64/126 | 18 |
| T_mgmt | 92/103 | 57 | 3 (5%) | 2/5 | 6 |
| T_price | 106/129 | 87 | 13 (15%) | 4/11 | 33 |
| T_renewal | 122/142 | 136 | 54 (40%) | 3/15 | 61 |
| T_restructure | 111/118 | 117 | 57 (49%) | 4/14 | 60 |
| T_service | 112/133 | 100 | 14 (14%) | 56/100 | 59 |
| T_shock | 94/111 | 83 | 3 (4%) | 12/83 | 7 |
| T_treasury | 112/130 | 88 | 28 (32%) | 3/8 | 47 |

- "Expected explanation leads" has a smaller denominator where only a second pattern supplies an expected explanation.
- **Feed gap:** only 5 of 112 feed-gap customers have an alert whose 3-month window covers the missing months. All
  5 are inconclusive and name incomplete data. Too few to judge more than that the rule fires.
- **Distress by timing:** before onset, 42 cases, financial distress leads in 0; at or after onset, 12 cases, in 1.

### 6.8 Addendum, 27 Nov 2026: the percentage fix for blocked drafts (post-hoc)

**REVERTED on the user's decision (commit 801dcb5): the change let a false rise pass the gate. The product does not
carry the value. The text below is the record of what was tried.**

**Added after section 6. It does not change the results above.** The user approved the change. Synthetic data only.

**Diagnosis.** On another re-run of the 7 blocked drafts of §6.5, with reasons recorded, 6 were blocked again and 1 passed
with no change (run-to-run variation). All 6 wrote the ratio in the "No rise in transfers to own accounts at other banks"
item as a percentage of the baseline.

**Change.** In `washeej/team/tools.py`, that item now also carries `pct_of_baseline`, only where transfers have **not**
risen (ratio at most 1.1, so a draft can say "no rise" beside 108%; that is the existing rule, not new). Never on a rise.
`washeej/gate.py` is unchanged. On all 5,652 alerts of `team_v41_central_val1`, 3,641 evidence items gained the value and
nothing else differed (verdicts, concern, template reports, evidence text).

**Check** (`python -m eval.agent_pct_check run`, then `report`; only at commit a876e5f, since on later code `run` would
overwrite the saved results without testing the value). "Passed" is the final gate result.

| Cases | Without the percentage | With it |
|---|---:|---:|
| Fresh, English (paired) | 38/60 | 54/60 |
| Fresh, Arabic (paired) | 6/10 | 9/10 |
| The §6.5 cases again (fix designed on these) | 42/49 in §6.5 | 47/49 |

- Paired, English: 19 cases pass only with the percentage, 3 only without. In each pair the run without it came first.
- **Arabic shows no established effect.** The same 10 cases, with the percentage, passed 9/10 in this run and 6/10 when
  run again to read the text (temperature 0, same seed; 3 cases flipped). The table's 9 against 6 is within that variation.
- **These are not an overall pass rate.** The fresh cases were chosen because their evidence carries the new value, so they
  say nothing about the product's rate on a representative sample, which was not re-measured. Do not compare them with the
  90% bar in `docs/LOCAL_MODELS.md`.
- Of the §6.5 cases, 6 of the 7 blocked now pass. `T_contraction` is still blocked (now for naming another bank without
  transfer-destination evidence) and `P11`, which passed before, is blocked for a number not in the evidence. Neither
  failure involves the new percentage.
- English passed reports used the new percentage 42 times, each worded as a level ("74% of the baseline").
- Arabic, re-run, texts read: none of the 6 passed reports wrote the new percentage (they gave the two amounts), and none
  described the unchanged transfers as a rise. Two blocked Arabic drafts, one in each run, were stopped for stating the
  new value "in the opposite direction" (66% and 74%), so Arabic drafts do word the level as a change. Their text was not
  saved.
- All these figures come from single runs of a model that did not repeat on Arabic. The 19-against-3 English pairs are
  large next to that variation; "6 of the 7 blocked now pass" is weaker, since one of the 7 had already passed on a
  re-run without the change.

**Open problem: the change lets a false rise pass the gate. Decided: reverted (801dcb5).**
- The gate's direction check reads the positive level as a rise. Measured on the check function: "Transfers to other
  banks rose 74% against the baseline", "increased by 74%", "are up 74%" and the Arabic «ارتفعت ... بنسبة 74%» and
  «زادت ... %74» all **pass** with the new value and are **blocked** without it, although transfers did not rise.
- This weakens what the gate protects against, although its code is unchanged. A false rise in transfers to other banks
  is close to an unsupported claim that business moved to a competitor.
- None of the 42 English uses, and none of the passed Arabic reports read, said this. That is not a guarantee.
- Pinned in `tests/test_transfer_percent.py` (`test_known_hole_...`).

**Other remaining risks, not fixed.**
- "Fell to 74% of the baseline" is still blocked although correct.
- The weekly path (`washeej/tools.py`) and `failed_txn_ratio` carry the same ratio-as-percent risk; no draft has failed on
  them, and they are unchanged.


### 6.9 Post-hoc: a prompt rule instead of the percentage (prompt v3)

**Result: not adopted. The default stays prompt v2.** Synthetic data only. The rule, its tests and the comparison script were then
**removed on the user's decision**; to reproduce, check out commit 6e98a76 and run `python -m eval.agent_prompt_check run`,
then `report`.

**Change tried.** Version 3 is version 2 plus one rule: a value whose name contains `ratio` is not a percentage; give the
two amounts instead. No new evidence value, and the gate is unchanged. It was opt-in (`WASHEEJ_PROMPT_VERSION=3`).

**Reading fixed before the run:** v3 becomes a candidate default only if, on the fresh English cases and on the §6.5
cases, more cases pass only with v3 than only with v2, and v3 shows no new kind of gate failure.

Each case was run with both versions in one session, alternating which went first.

| Cases | v2 passed | v3 passed | Only v3 | Only v2 |
|---|---:|---:|---:|---:|
| Fresh English (no-rise item present) | 36/60 | 44/60 | 13 | 5 |
| The §6.5 cases (failure found on these) | 42/49 | 39/49 | 2 | 5 |
| Arabic | 7/10 | 6/10 | 1 | 2 |

- **The pre-set condition was not met** on the §6.5 cases, so v3 is not adopted. **The run does not show whether v3 helps
  or harms:** the differing pairs are few (2 against 5, two-sided sign test about 0.45; 13 against 5, about 0.10), and this
  model has changed 3 of 10 results on identical inputs.
- Failures under v3 on the §6.5 cases that v2 did not have there: naming another bank without transfer-destination
  evidence (3, for example "The customer has not moved to another bank"; v2 had this kind on the fresh cases, so it is
  not new to v3) and citing `missing_evidence` as if it were evidence (1, a kind v2 showed nowhere in this run). The gate
  blocked all of them.
- The model follows the rule only partly: on the fresh cases, drafts that write a ratio as a percentage fell from 45 of 85
  to 31 of 76 (counted as a percentage equal to 100 times a ratio value, so approximate).
- Passed reports kept the deterministic verdict in every case, both versions.
- Single run of a model that does not repeat exactly. The fresh cases were chosen for carrying the no-rise item, so none of
  these figures is an overall pass rate.
- **Where this leaves the problem:** unsolved. The local model's blocked drafts are withheld as designed.
