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
