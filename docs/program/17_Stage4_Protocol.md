# Program Stage 4 protocol: investigation intelligence

**All data are SYNTHETIC.** Nothing here measures a bank, STC Bank or a real customer. Written 14 Dec 2026 on
`post-hackathon` at 147cf2d. **Approved by the user on 14 Dec 2026 ("Approve"), including D1-D6 as recommended, the pass rules and limits of section 6, before any Stage 4 code was written or case scored.** No harness, test or product code has been written
for Stage 4, and no case has been scored for it. Once approved, the pass rules and limits in section 6 do not change.
A change after approval is an amendment, recorded with its date, before any held-out data exist.

Roadmap scope (`01_Roadmap.md`, Stage 4):
- gate checks direction over the whole clause and rejects repetition;
- evidence typed as supporting, contradicting, neutral, missing, delayed or unreliable;
- explanations added where the data can show them;
- the agent's tool choices measured against the case;
- Arabic report quality.

Accept when: a pre-written agent protocol passes on held-out cases; the gate is never loosened; no evidence is invented;
missing data are never read as zero. P5 (the Phase 8 fixes) is merged, so the dependency is met.

## 1. Decisions for the user (one recommendation each)

| # | Decision | Recommendation |
|---|---|---|
| D1 | All Stage 4 changes under `washeej/` sit behind a new switch `WASHEEJ_AGENT_S4` (unset means off). Its value names the parts that are on (`G`, `E`, `M`, `X`). With the switch off, output is byte-identical to the Stage 4 start commit | Yes. Turning any part on in the product needs a separate approval after the held-out result |
| D2 | F1 (card sales built as POS plus e-commerce, Phase 8b) | Stays off and out of Stage 4. It is not neutral: it adds seasonal verdicts, including on decliners (`30_Phase8b_Build.md`). It remains a separate decision |
| D3 | Missing-source rule. The acceptance item "missing data never read as zero" needs one of the candidates in `31_Phase8b_Missing_Source_Rule.md`: A (blunt), B (veto) or C (worst case). That work was paused by the user on 29 Nov | Rerun the doc 31 simulation in step 3 (about an hour), then bring the three results to you to choose from. No rule is built before you choose. Part M then combines F2 to F6 (without F1) with the chosen rule |
| D4 | Local-model results (tool choice, Arabic quality, gate pass of model drafts) | **Reported, not pass rules.** The model is not repeatable at temperature 0 and there is no human reviewer. The pass rules are deterministic. Arabic quality is defined only as the automated checks of section 5, plus a small sample for you to read |
| D5 | Held-out seeds | Fresh val-block seeds **from 72020 upward**. 72014-72019 were reserved by Phase 8 and never generated (no dataset manifest in this worktree, `WASHEEJ_PLATFORM` or `WASHEEJ_HANDOVER` carries them). `eval/s2_seeds.py` lists them as used, and reusing them would mean editing that list. The number of seeds is set by the rule in section 3, in step 1 |
| D6 | Adding explanations to the eight in `washeej/team/concern.py` (`EXPLANATIONS`, Phase 3). The list is not marked [D] in `PRODUCT_REQUIREMENTS.md`, but it feeds the concern level and routing to an RM | Approve this protocol as the permission to add explanations. Each one is added only where section 4, Part X, allows it, and only behind the switch |

Unchanged: one agent; a person decides; no customer contact; no probability on screen; the detector, thresholds and risk
definitions; the generator (`washeej/sim/team_generator_v3.py`, frozen v3.1); `main` and the demo (`WASHEEJ_PLATFORM`).
Local model only (qwen3:8b on Ollama), with the template fallback.

## 2. Starting point (to be measured in step 1, not assumed)

| Measure | Value |
|---|---|
| Template reports passing the gate: `team_v1`, `team_v41_central_val1`, weekly `dev` | step 1 |
| Adversarial set (section 5, T3) blocked as labelled, current gate | step 1 |
| Local-model drafts passing the gate, English and Arabic, on the step 1 sample | step 1 |
| Seconds per local-model case (sets the sample size) | step 1 |
| Case counts per part on dev1-3 (sets the held-out seed number) | step 1 |

*Values recorded 14 Dec 2026 in `01_Roadmap.md` (step 1 entries, 79b41bd and a6df660); this table is unchanged since approval.*

The 86% gate-pass figure in `00_Baseline_Audit.md` came from 49 cases at an older commit. It is not reused.

**No saved model drafts exist.** The earlier local-model runs (`analysis_results/local_llm_eval/`) kept only pass/fail
fields, not the text. Step 1 therefore runs the model on a fixed sample with the current gate and saves every draft
(raw output, parsed report, gate failures). That frozen corpus is collected before any gate change.

## 3. Data

| Use | Datasets | Status |
|---|---|---|
| Development (design rules, set wording) | `team_v41_central_dev1-3` (seeds 71001-71003) | Exist |
| Go / no-go before held-out | `team_v41_central_val1-3` (72011-72013) | val1 exists; val2 and val3 are regenerated after the generator identity check. **Not evidence**: val1 was already used for fingerprints and for the P5 rule-8 count |
| Held-out, scored **once** | `team_s4h_central_*`, seeds 72020 upward | **Generated only after the freeze** (section 7, step 6) |
| Demo data, regression only | `team_v1`, weekly `dev` | Exist |

- **Number of held-out seeds:** use the Phase 8 rule. Take the fewest seeds from 72020 upward that give an expected count
  of at least 30 cases for every judged part, with at least 6 seeds and at most 12. Counts come from dev1-3 in step 1, and
  the number is committed before any rule is designed. A part whose cases cannot reach 20 within 12 seeds is not judged
  (and not adopted).
- **Generator identity check:** regenerate `team_v41_central_val1` with the frozen v3.1 settings and confirm all tables
  identical. Do this just before generating val2-3 and the held-out datasets, and record library versions.
- The held-out data come from the same generator and assumptions as development. A pass therefore shows the rules
  generalise to new draws of the same synthetic world, **not** to a bank. No expert has reviewed the scenarios (D-6).
- `scenarios_hidden` and labels are joined only in `eval/`, after verdicts are produced (non-negotiable 6).

## 4. Parts

### Part G: the gate (strictly tighter)
1. **Direction over the whole clause.** Today a direction word is read only in the 30 characters before a percentage.
   The doc 30 §4 example shows the gap: «ارتفعت الرواتب عبر البنك بنسبة %60.» passed although payroll fell. The new rule
   reads the clause that contains the number (up to the previous clause boundary) in English and Arabic. Where one
   clause has two numbers, each is tied to its own measure word.
2. **Measure attached to the number.** A percentage must sit next to a measure that matches the cited evidence item, for
   example payroll and not "payments through the bank". This was the ALM-00044 fault.
3. **Repetition.** Rule 8 already rejects word-for-word repeats. This part adds near-repeats: the same statement after
   normalising digits, punctuation and word order.
4. **Verdict-contrary wording.** No statement may describe the relationship as improving, recovering or stable when the
   verdict is deterioration, and the reverse.

The gate only gains rules; none is removed or relaxed. If a template report fails a new rule, the template wording
changes, never the rule.

**Not gate-only.** The text check (`_check_text`) is shared with the ten-question explanation check
(`washeej/team/concern.py:260`), so Part G can change that check's pass flag. It does not compute the concern level, but
Part G is still measured on its own against guardrails 1 to 10, and the ten-question pass rate is reported with the switch
off and on.

### Part E: evidence types
Every evidence item gets exactly one type: supporting, contradicting, neutral, missing, delayed or unreliable.
- The first four map from fields that exist today (`direction`, `available`).
- **Delayed** (a month expected but not yet received by the as-of date) and **unreliable** (a month flagged in
  `public/data_coverage.parquet`; public, not hidden) are added only if the step 2 check shows the public data can mark
  them. A type the data cannot show is not built, and is reported as such.
- Missing, delayed and unreliable items carry no figure and support no claim.
- **A tool failure is not missing data.** With F1 off, the calendar check raises an error on card-sales alerts (Phase 8b).
  Such an item is typed "unavailable: tool error", never "missing", and these alerts are reported separately in Parts E
  and M.
- **Identical when nothing is missing:** if the customer and every sector peer have all sources present and no flagged
  month, every verdict, concern level and report is identical to switch off. Alerts where only a peer has a flagged month
  are the Part M exception below.

### Part M: missing sources never read as zero
F2 to F6 of Phase 8b (built, switch `WASHEEJ_AGENT_P8=D`, off), without F1, plus the missing-source rule chosen under D3,
moved behind `WASHEEJ_AGENT_S4=M`. The Phase 8b audit (`eval/p8b_audit.py`), rerun with every source removed in turn,
must show:
- no `silent` or `states` class;
- no tool or gate failure;
- no case moved to seasonal because counter-evidence disappeared, unless the chosen rule names that as allowed.

**Peer-flagged months are allowed and reported.** F2 drops a sector peer with a flagged month from the median. On dev1
that changed 1,964 alerts where only a peer was flagged (`30_Phase8b_Build.md`, item 2). Those changes are allowed under
M. They are reported as their own group (verdict, concern and RM-routing moves) and count toward every guardrail.

### Part X: explanations
Candidates from the roadmap: product-specific decline, payment-channel change, payer migration, payroll change,
refinancing, recovery. For each one:
1. Name the generator scenarios it should cover. The mapping lives in `eval/` only.
2. In step 2, check on dev1-3 whether the public data can tell those cases apart from their look-alikes, in the Phase 8
   step 2 style.

A candidate with no generator scenario, or no usable signal, **is not built** and is reported.

**Roll-up and signal family, fixed now.** These drive concern and routing, so they are not chosen on dev data.

| Candidate | Rolls up to | Feeds breadth family |
|---|---|---|
| Product-specific decline (one product family moves away, the rest steady) | deterioration | products |
| Payment-channel change: a **refinement** of `channel_migration`, not a new name | no cause established (as `channel_migration` today) | none |
| Payer migration (the client's usual payers stop paying in through the bank) | deterioration | money in |
| Payroll change (payroll leaves the bank while recorded headcount holds) | deterioration | payroll |
| Refinancing with the bank (balance falls with a renewal or restructuring note, no outflow elsewhere) | no cause established | none |
| Recovery (an earlier decline reverses) | no cause established | none |

A payroll fall with falling headcount stays `business_contraction`, as today.
New explanations may change the primary explanation, the concern level and routing to an RM. They may **not** change the
[D] verdict (seasonal, contraction, deterioration or inconclusive) or the tau/delta rule.

### Part T: the agent's tool choices (reported)
Only in local mode, and skipped by the seasonal pre-check.
- For each case, `eval/` defines the expected tools: tools whose items are available and not neutral, and the strongest
  tool for and against the verdict.
- Reported: recall of expected tools, invalid tool calls, the fallback rate (no tool chosen), and gate pass of the
  resulting draft.
- No pass rule (D4).

### Part AR: Arabic report quality
- **Deterministic (pass rule):** the Arabic template report of every held-out alert:
  - passes the gate, including Part G's rules;
  - has no en-dash ranges (written «من X إلى Y»);
  - places "%" consistently ("%15");
  - has the same evidence ids, figures and verdict as the English report.
- **Local model (reported, D4):** on the sample, the share of Arabic drafts with a wrong direction, a number attached to
  the wrong measure, a statement whose explanation disagrees with the verdict, or a repeat (Part G checks 1 to 4, scored
  in `eval/`), next to the same shares in English. Twelve Arabic drafts, chosen by a fixed seed, are given to you to read.
  Nothing beyond these checks is claimed.

## 5. Acceptance tests (written and committed before any rule change)

| # | Test |
|---|---|
| T1 | **Switch off identical:** verdict, concern level, ten-question pass flag, scope, primary explanation and template report (English and Arabic) of every alert on `team_v1`, `team_v41_central_val1` and weekly `dev` match fingerprints recorded at the Stage 4 start commit. The start commit is not adde39d: R1, rule 8 and `report.py` have changed since then |
| T2 | **Gate never loosened:** on a frozen corpus, every report the current gate rejects is still rejected with any part on. The corpus is: the step 1 drafts; template reports on `team_v1`, val1 and weekly `dev`; and the T3 set. Checked by script against `washeej/gate.py` as of the start commit |
| T3 | **Adversarial set**, English and Arabic, each sentence labelled block or pass before any rule is written. It includes: the doc 30 §4 sentence (block); false directions at increasing distance from the number (block); two numbers in one clause moving correctly in opposite directions (pass); near-repeats (block); verdict-contrary wording (block); a correct sentence for each measure (pass) |
| T4 | **Templates pass the gate 100%**, English and Arabic, with every part on: dev1-3, val1-3 and, at the end, held-out |
| T5 | **No hidden reads:** changed modules read nothing under `hidden/` and no simulator parameter |
| T6 | **No figure without a source:** every new sentence carries only figures in its item's values. Missing, delayed and unreliable items carry none. No "0 X", "no X" or "not rising" claim comes from a missing source |
| T7 | **Gate file pinned:** with the switch off, `washeej/gate.py` behaves as at the start commit (the Phase 8 pin test, updated to the new start) |

## 6. Pass rules (held-out, fixed now)

These are paired by customer and use the two units of `25_Phase8_Protocol.md` §5 clarifications ("first" and "after").
The interval is a 95% bootstrap with seed 20261214. "Points" are percentage points.

**A part is adopted only if:**

| Part | Rule |
|---|---|
| G | T3 and T4 hold on held-out data. T2 holds on the step 7 held-out drafts: each is checked against the start-commit gate and the new gate, and none passes the new one while failing the old. No gain bar: this part blocks wrong claims |
| E | Every item has exactly one type. The expected type is computed **independently** in `eval/` from the public tables (received months, `data_coverage` flags, values), not from the product's fields, and matches on every held-out alert. With nothing missing (Part E rule above), output is identical to switch off |
| M | The audit rerun of section 4 on one held-out dataset meets every item. Plus the measures named by the rule chosen under D3 |
| X | Per explanation: on the held-out cases of its mapped scenarios ("after" unit), the share with that explanation as primary rises by **at least 15 points**, with the interval excluding zero. For a new explanation this starts from 0, so it is a **level bar**: at least 15% of its cases. For the payment-channel refinement it is measured against `channel_migration` today, on the same cases. On look-alike scenarios the share rises by **at most 5 points** |

**Guardrails** (every part, alone and combined, on both units): guardrails 1 to 8 of `25_Phase8_Protocol.md` §5,
unchanged. Plus:
- **9.** Decliners whose primary explanation rolls up to a non-deterioration outcome rise by at most 2 points.
- **10.** Concern level on decliners: the share at the two highest levels falls by at most 2 points.

A part that passes its rule but breaks a guardrail is not adopted. If the combined set breaks a guardrail that no single
part breaks, nothing combined is adopted. **"No change adopted" is a valid result.**

**Baselines (rule 7):** lag-52 and Gregorian-only are detection baselines, and Stage 4 does not change detection. Their
fixed-rule results on the held-out datasets are reported beside the results, as in Phase 8.

## 7. Order of work

1. **Harness and starting point** (`eval/s4_agent.py`, tests first):
   - T1 fingerprints at the start commit;
   - the T3 set, labelled;
   - the local-model sample, run with the current gate and saved;
   - dev counts and the held-out seed number.

   Commit all of it.
2. **Part G** on dev, then T2 to T4. It goes first because it is the smallest part, has a known reproducer, and every
   later part is judged through the gate.
3. **Part E and the doc 31 simulation (D3).** Stop and bring the three missing-source results to you. After your choice,
   build Part M.
4. **Part X:** the signal check per candidate on dev, reported. Then rules for the candidates that remain.
5. **Freeze:** commit and record file hashes. Then the val1-3 go / no-go. A part that fails there is dropped, not retuned.
6. **Generator identity check**, generate held-out (72020 upward), fingerprint, score **once**.
7. **Parts T and AR** on the held-out sample with the local model (reported).
8. **Report** (`18_Stage4_Results.md`). Turning any part on in the product is then your decision (D1).

## 8. Limits and costs

- **Machine:** one worker; every scoring and model run under `eval.guarded_run`; Docker Desktop and WSL stopped. Disk is
  about 9.6 GB free; each held-out seed is about 63 MB (Phase 8 figure). The local model's sample size is capped from the
  step 1 timing so that one run stays under 3 hours.
- Any change under `washeej/` changes `early_eval.code_hash`, so cached engine scores (including the Stage 2 caches) do
  not match after it.
- The Phase 8 switch `WASHEEJ_AGENT_P8` stays off throughout. Part M moves the F2 to F6 code behind the new switch rather
  than turning the old one on.
- Nothing is pushed or merged without your instruction.
