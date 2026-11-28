# Program Phase 8 protocol: investigation of a case (DRAFT, awaiting approval)

**All data are SYNTHETIC.** Nothing here measures a bank, STC Bank or a real customer. Written 29 Nov 2026, branch
`p8-agent` (off `washeej-next-phases` at adde39d). **No code has been changed and nothing has been scored for this phase.**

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
| Check before the held-out run | `team_v41_central_val1-3` (72001-72003) | Already seen: **not evidence** |
| Held-out, scored **once** | `team_p8h_central_1-6`, seeds 72004-72009 | **Not generated** until the candidate is committed and frozen |

- Same frozen generator v3.1, central regime, default settings, validation calendar. About 0.4 GB in total.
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
would "fix" part A, so abstention is always shown and guarded below.

## 5. Pass rules (held-out, fixed now)

Paired by customer; 95% bootstrap interval, seed 20261129. "Points" are percentage points.

**A part passes** only if:

| Part | Rule |
|---|---|
| A | Deterioration verdicts on renewal, restructuring and treasury cases (pooled) fall by **at least 10 points**, interval excluding zero |
| B | Contraction verdicts on distress cases rise by **at least 15 points**, interval excluding zero. Under 20 cases: not judged, not adopted |
| C | Correct scope on single-product declines rises by **at least 15 points**, interval excluding zero; wider declines lose at most 5 points. Under 20 cases: not judged, not adopted |

**Guardrails** (every part, alone and combined):
1. Decliners given a deterioration verdict: fall by at most **2 points**.
2. Decliners reaching a relationship manager: fall by at most **2 points**.
3. Deterioration verdicts on all other healthy and recovery cases: rise by at most **2 points**.
4. Distress cases given a deterioration verdict: no rise.
5. Forbidden claims 0; gate pass 100% in template mode.

A part that passes its rule but breaks a guardrail is not adopted. If the combined set breaks a guardrail that the
parts do not, nothing combined is adopted. "No change adopted" is a valid result.

## 6. Acceptance tests (written before any rule change)

| # | Test |
|---|---|
| T1 | The new harness reproduces the `12` §6.7 figures on val1-3 exactly |
| T2 | Switch off: verdict, concern, scope and template report of every alert are identical to adde39d (fingerprints for `team_v1` and `team_v41_central_val1` recorded first) |
| T3 | `washeej/gate.py` equals adde39d |
| T4 | Each new evidence value or text: a false direction claim ("transfers rose", "arrears increased") is not let through by it, in English and Arabic, in the style of `tests/test_transfer_percent.py` |
| T5 | The changed modules read nothing under `hidden/` |

**Switch:** environment variable `WASHEEJ_AGENT_P8`, unset means off. New rules use public data only.

## 7. Order of work (8a)

1. Harness, T1 to T3 and T5.
2. Diagnosis on development data: why each weak spot happens, and whether the public data can tell the cases apart at
   all. A part with no usable signal stops here and is reported.
3. Rules and T4, on development data only.
4. Check on val1-3, then freeze (commit, file hashes).
5. Generate the held-out datasets, fingerprint them, score once.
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
