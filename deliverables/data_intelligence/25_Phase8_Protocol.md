# Program Phase 8 protocol: investigation of a case

**All data are SYNTHETIC.** Nothing here measures a bank, STC Bank or a real customer. Written 29 Nov 2026, branch
`p8-agent` (off `washeej-next-phases` at adde39d). **Approved by the user on 29 Nov 2026**, including the pass rules and
limits of section 5, before any code was changed or any case scored for this phase.

## 1. Decisions already taken (29 Nov 2026, the user)

| Decision | Outcome |
|---|---|
| 8a may change tools and diagnosis | Yes, on this branch only, behind a switch that is off by default. Turning it on needs a separate approval |
| Scope | 8a, then 8b. **8c deferred** (the Phase 7 candidate it served failed its sealed test, `24`) |
| Cloud API model | No. Local model only (17 Nov rule stands) |

Unchanged: `washeej/gate.py` (reference version: adde39d), one agent, a person decides, no customer contact, no
probability on screen, `main` and the demo.

## 2. 8a: what is being fixed

The verdict is rule-based (`washeej/team/tools.py`, `washeej/diagnose.py`); the local model cannot change it. So 8a is
work on the rules, not on the model. Measured weak spots, on `team_v41_central_val1-3` (`12` §6.3 and §6.7):

| Part | Weak spot | Today |
|---|---|---|
| A | Renewal, restructuring, treasury policy read as deterioration (first case after the pattern starts) | 54/136 (40%), 57/117 (49%), 28/88 (32%) |
| B | Distress rarely recognised (at or after onset) | contraction in 1 of 12 |
| C | Single-product declines called wider | single-product in 7 of 14 |

**Not covered:** the local model's blocked drafts (`12` §6.5-6.9), Arabic wording, and the separate fix on
`fix-local-report-gate` (it changes `gate.py`; merging it is its own decision).

## 3. Data

| Use | Datasets | Status |
|---|---|---|
| Development (design and tune the rules) | `team_v41_central_dev1-3` (seeds 71001-71003) | Exist |
| Go / no-go before the held-out run | `team_v41_central_val1-3` (72011-72013) | Already seen: **not evidence** |
| Held-out, scored **once** | `team_p8h_central_*`, seeds 72014 upward (number set by the rule below) | **Not generated** until the candidate is committed and frozen |

- **Number of held-out seeds:** in step 1, with the switch off, count each part's cases per 1,000 customers on dev1-3.
  Take the fewest seeds from 72014 upward that give an expected count of at least 30 for every part, at least 6 and at most
  12. The number is committed before any rule is designed. About 63 MB per seed.
- **Generator:** the frozen v3.1, `n_customers=1000`, `split="val"`, other settings at their defaults. Checked 29 Nov:
  regenerating `team_v41_central_val1` this way (numpy 2.4.6, pandas 3.1.1) gave all 18 tables identical to the saved ones.
  The check is repeated just before the held-out data are generated.
- **val1-3 is go / no-go:** a part that fails its pass rule or a guardrail there is dropped. Rules are not retuned on it.
- The generator and its assumptions are the same as in development, so a pass shows the rules generalise to new draws,
  **not** to a different world or to a bank. No expert has reviewed the scenarios (D-6).
- The v3.1 sealed-test seeds are used up and are not touched.

## 4. Measures

**Unit:** one case per customer.
- Benign patterns: first alert from the pattern's start month to 5 months later (`12` §6.7).
- Distress: first alert from the onset month to 5 months later.
- Decliners, other healthy, recovery: as in `12` §2, plus decliners' first alert from onset to onset+5.

Hidden dates and labels are joined only in `eval/`, after the verdicts are produced. Expected answers are the `12` §2
table, unchanged.

**Reported for the switch off and on, on the same customers:** verdict by pattern and pathway, abstention, share
reaching a relationship manager, expected explanation, scope, forbidden claims, gate pass, ten-question check.

**Baselines (rule 7):** lag-52 and Gregorian-only are detection baselines and 8a does not change detection. Their
fixed-rule results on the held-out datasets are reported beside the results, as in `24`. A rule that always abstains
would "fix" part A: guardrails 1, 2 and 6 stop that from costing real declines, and abstention is always shown.

## 5. Pass rules (held-out, fixed now)

Paired by customer; 95% bootstrap interval, seed 20261129. "Points" are percentage points.

**A part passes** only if:

| Part | Rule |
|---|---|
| A | Deterioration verdicts on renewal, restructuring and treasury cases (pooled) fall by **at least 10 points**, interval excluding zero; none of the three patterns rises |
| B | Contraction verdicts on distress cases rise by **at least 15 points**, interval excluding zero |
| C | Of **all** single-product decline cases (P04-P06), the share with a deterioration verdict **and** single-product scope rises by **at least 15 points**, interval excluding zero; wider declines given correct wider scope lose at most 5 points |

A part with under 20 held-out cases is not judged and not adopted. Part C's measure differs from the "today" figure in
section 2 (its denominator does not depend on the verdict); its starting value is measured in step 1.

**Guardrails** (every part, alone and combined):
1. Decliners (pooled) given a deterioration verdict: fall by at most **2 points**.
2. Decliners reaching a relationship manager: fall by at most **2 points**.
3. **Look-alike declines, each on its own:** P03 (treasury's twin), P04 (restructuring's), P05 (renewal's): deterioration
   verdicts fall by at most **5 points**. P12 (distress's): deterioration-or-contraction verdicts fall by at most 5 points.
4. Deterioration verdicts on all other healthy and recovery cases: rise by at most **2 points**.
5. Healthy and recovery cases reaching a relationship manager: rise by at most **0.5 points**.
6. Contraction verdicts on healthy customers without a contraction pattern: rise by at most **0.5 points**.
7. Distress cases given a deterioration verdict: no rise.
8. Forbidden claims 0; gate pass 100% in template mode.

**Clarifications (29 Nov, added after approval, with the harness, before any case was counted or scored for this
phase).** They fix units the text above left open. Guardrails on both units is the stricter reading; measuring Parts A to
C on the "after" unit only is a choice (requiring both units would have been stricter):
- Two units: **first** (`12` §2: first alert; decliners and distress, first alert from onset-9 to onset+2) and **after**
  (first alert from the pattern or onset month to 5 months later; decliners, distress and patterned healthy only).
- Parts A, B and C are measured on **after**.
- Guardrails 1 to 7 are computed on **both** units and must hold on both. Guardrail 8 covers every alert.
- Guardrail 4's "other" healthy cases exclude those whose main pattern is one of Part A's three.
- Part C's "wider declines" are all decline pathways other than P04-P06; correct means deterioration and not single-product.
- "Points" are shares of the group's cases. The switch's value names the parts that are on (`A`, `B`, `C`, `ABC`).
- A part's rule and every guardrail are coded in `eval/p8_agent.py` (`judge`).

A part that passes its rule but breaks a guardrail is not adopted. If the combined set breaks a guardrail that the
parts do not, nothing combined is adopted. "No change adopted" is a valid result.

## 6. Acceptance tests (written before any rule change)

| # | Test |
|---|---|
| T1 | The new harness reproduces the `12` §6.7 figures on val1-3 exactly |
| T2 | Switch off: verdict, concern, scope and template report of every alert are identical to adde39d. Fingerprints recorded first for `team_v1`, `team_v41_central_val1` and one weekly dataset (`dev`, since `diagnose.py` is shared) |
| T3 | `washeej/gate.py` has the same git blob as at adde39d (line endings normalised) |
| T4 | Each new evidence value or text: a false direction claim ("transfers rose", "arrears increased") is not let through by it, in English and Arabic, in the style of `tests/test_transfer_percent.py` |
| T5 | The changed modules read nothing under `hidden/` |

**Switch:** environment variable `WASHEEJ_AGENT_P8`, unset means off. New rules use public data only.

## 7. Order of work (8a)

1. Harness, T1 to T3 and T5; case counts, starting values and the number of held-out seeds, committed.
2. Diagnosis on development data: why each weak spot happens, and whether the public data can tell the cases apart at
   all. A part with no usable signal stops here and is reported.
3. Rules and T4, on development data only.
4. Freeze (commit, file hashes), then the val1-3 go / no-go.
5. Repeat the generator check, generate the held-out datasets, fingerprint them, score once.
6. Report. Local-model gate pass on a sample is re-measured and reported only (not a pass rule).

## 8. 8b: missing data sources (after 8a)

1. Audit: for each source a tool reads, remove it from a copy of the data and record what each tool says today.
2. Acceptance, written first: with a source removed, each affected tool returns an item marked unavailable; no
   statement or verdict treats the missing source as zero activity; with all sources present the output is unchanged.
3. **Any change under `washeej/` for 8b needs your approval after the audit** (proposed: same switch rule as 8a).

## 9. Limits and costs

- Any edit under `washeej/` changes `early_eval.code_hash` on this branch, so cached engine scores (including the Phase 7
  sealed-test cache, `633f7f1610e9924b`) do not match there.
- Generation and scoring run locally and not during demo slots. The round-2 onsite is 28-30 Nov, closing 1 Dec.
- Nothing is pushed or merged without your instruction.
