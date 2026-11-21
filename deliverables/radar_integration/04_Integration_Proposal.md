# WASHEEJ × Corporate Radar: Phase 2 integration proposal

**Data:** SYNTHETIC. Every figure comes from `03_Comparison_Results.md`. Status: **proposal only. Nothing has been implemented.** Branch `integration/corporate-radar` holds the reports and comparison scripts; `main` is untouched.

## 1. Recommendation in one paragraph
**Selective integration (Strategy C) through a narrow, optional signal contract (borrowing Strategy B's boundary, not its separate processes).** Keep WASHEEJ's detector, evidence tools, competing explanations, evidence gate and human-review workflow as the product's core. Add Corporate Radar's supervised score as an *optional second trigger and context item* behind a feature flag, trained offline on labelled history, and let the investigation decide what a model alert means, including that it is probably seasonal or inconclusive. Adopt Radar's best UI patterns (not its code) in a flagged redesign. Keep Radar's app, database, pattern classifier and narratives out. Make no claim that the joint system beats either part until the preregistered joint experiment (section 8) has been run on fresh data.

## 2. Why: what the same-data results prove and reject
| Assumption | Verdict | Evidence |
|---|---|---|
| "Radar's model improves early detection" | **Supported, conditionally** | pre-onset coverage 63% vs 20% (WASHEEJ warning) on Radar's file; 39% vs 19% on WASHEEJ files when it trains on that file's labels |
| "It can replace WASHEEJ's detector" | **Rejected** | transfer test: 21% of healthy customers flagged (vs 1.3%); on 24 months it flags 73% of seasonal customers; its gain needs same-population labelled history and a seasonal cycle |
| "WASHEEJ's investigation adds nothing a model lacks" | **Rejected** | Radar has no competing hypotheses, counter-evidence, gate or abstention on cause; it raised 73% seasonal false alarms that WASHEEJ's calendar check exists to close (to be measured in J1) |
| "WASHEEJ's detector is enough" | **Rejected** | 0% pre-onset on abrupt onsets, 0 to 12% on S03-S07 quiet exits |
| "Selective integration is best" | **Supported** (section 3) | |

## 3. The three strategies, scored (1 = worst, 5 = best; equal weights)
| Criterion | A. Full merge | B. Separate services + integration layer | C. Selective (recommended, with a B-style contract) |
|---|---:|---:|---:|
| Technical feasibility | 2: opposite assumptions (labels vs label-free, cleaning vs refusing loader, SQLite vs files, Arabic-only vs bilingual) | 4 | 5 |
| Integration risk (5 = lowest) | 1: touches the protected core | 3: two deployments, two data contracts, evidence consistency between them | 4: additive, flag-off equals today's product |
| Performance potential | 4 | 4 | 4 (same model, same gain) |
| Maintainability | 2: two code styles, two test cultures (1 script vs 280 tests) | 3 | 4: one codebase, one optional extra |
| Hackathon delivery time | 1 | 3 | 4: small steps, each reversible |
| UI and product quality | 3: merging two UIs | 3: two frontends or a gateway | 5: one redesigned UI, Radar patterns only |
| Demonstrable differentiation | 3 | 4 | 5: "predict, then investigate and refuse to over-claim" |
| **Total (of 35)** | **16** | **24** | **31** |

**Why not B as the primary:** Radar is a batch pipeline (a 2,000-client run takes about 6 minutes and trains on the uploaded file), not an online service; wrapping it needs a job runner, a second database and a second set of language and localization work. What B buys (isolation) is obtained more cheaply by an optional provider with a flag and strict failure handling. **Why not A:** it is the only option that can break the working product, and the transfer test shows the gain is not general enough to justify it.

## 4. Target architecture
```
 data (team schema)  ─► strict loader + 34 checks (unchanged) ─► [optional pre-step: Radar-style documented cleaning for dirty files]
   ─► WASHEEJ baselines and detection (unchanged, label-free) ─────────────┐
   ─► SignalProvider (optional, flag WASHEEJ_SIGNAL=off|radar; default off) ─┤  alert source = "baseline" | "model"
        reads a trained artifact; returns ModelSignal rows for months <= clock ┘
   ─► investigation: 11 evidence tools ─► 8 competing explanations ─► verdict (INCONCLUSIVE allowed)
          ▲ never reads the signal                    the signal appears only as a labelled context item (independent = false)
   ─► concern level (unchanged rules) ─► report ─► evidence gate ─► RM sees: investigation verdict + separate "Model signal" card
   ─► human decision (+ optional valid / false alarm / needs checking) ─► decision log
```
### Contract (read-only, versioned)
`ModelSignal { customer_id, as_of_month, score, probability_calibrated, tier (watch|alert|critical|none), threshold_alert, drivers[{feature, group, contribution}], model_version, trained_until, label_cutoff, status (ok|insufficient_history|unavailable) }`. One row per customer-month, only for months at or before the engine's clock. `Alert` gains optional `source` and `model_signal` (default "baseline", so every existing route and test is unchanged); `/api/cases/{id}` adds `model_signal` only when the flag is on.

### Rules that keep the investigation independent (each is a test)
1. **No circularity.** `diagnose`, the evidence tools and the gate do not import or receive the signal (import-graph test). Changing or removing the signal leaves every diagnosis, verdict and confidence byte-identical (mutation test over all demo cases).
2. **The model's drivers are not independent evidence.** Radar's SHAP drivers and WASHEEJ's tools read the same monthly fields. The signal item is excluded from the evidence-family count and from every concern rule, and the gate allows it to be cited only as "the model's score is X", never as corroboration.
3. **The investigation may disagree.** A model-only alert opens a case whose verdict can be "seasonal", "normal", or INCONCLUSIVE; the UI shows "the investigation does not support the model alert" without softening.
4. **Missing is not zero.** The provider returns `insufficient_history` or `unavailable`, never a score of 0, and the feature code treats months not received as unknown.
5. **No leakage.** The provider only emits scores for months at or before the clock; the artifact's `trained_until` is at least 3 months before the oldest month it scores; Radar's own leakage test is re-run on WASHEEJ data; a future-truncation test proves month-M scores do not change when later rows are deleted.
6. **Failure isolation.** Timeouts, exceptions and a missing `lightgbm` all resolve to "no model signal" and a visible "Model signal unavailable"; the investigation and the rest of the app run unchanged. With the flag off, the product is identical to today's.

### Label policy (decision D1)
The model needs historical outcomes. Safe design: outcomes live in a separate `training_outcomes` table with a `known_at` date, are used only by an offline training script (never at runtime), with a strict as-of cutoff. **Not used:** `scenario_id` (so Radar's pattern classifier and its S01-S09 narratives are dropped), `close_reason`, text annotations, `pricing_index` (not in the team schema), and Radar's `confirmed` suppression from future decline dates. Artifacts carry a manifest (data hash, cutoff, feature list, metrics, thresholds). CLAUDE.md non-negotiable 6 would be amended to say "labels are historical outcomes, never used by the investigation, diagnosis, gate or agent; training-only, with a cutoff".

## 5. Component decisions
| Reuse selectively (with Ahmad's agreement, with attribution) | Preserve (unchanged) | Redesign | Keep independent | Not integrated |
|---|---|---|---|---|
| backward-looking feature matrix code; blend model wrapper; threshold selection (F0.5 on validation); walk-forward training harness; TreeSHAP contributions; matched-budget and small-n evaluation ideas; documented-cleaning stage (optional pre-step) | detection, baselines, evidence tools, diagnosis, evidence gate, concern, playbook, agent, localization, decision log, RM PDF, 280 tests | navigation and overview, case page into tabs, evaluation page (report 02) | Radar's FastAPI + SQLite + JS app stays a separate runnable project, used for training and evaluation reference only | pattern classifier and S-code narratives; `confirmed` suppression; close-reason feature; RM pseudo-label retraining; "what if" simulator (sensitivity is not cause); Radar's Arabic NLP model (see 6) |

## 6. Arabic NLP
Keep WASHEEJ's lexicon reader as primary (precise, explainable, cue words shown). The cross-test shows opposite failure modes: WASHEEJ misses colloquial phrasing (risk recall 25% on Radar's set), Radar over-reads (32% false-risk rate, "asked for a product list" read as exit preparation). Proposal, **not implemented now**: a second reader may add only a low-confidence "possible" tag when the rules are silent, abstains below a confidence floor, and can never create an exit or other-bank flag alone. Adopt only after a blind note set written by someone other than either author. Neither team's number says anything about real Saudi RM notes.

## 7. AI model assessment (what the LLM actually does)
- **Predictive ML:** none in WASHEEJ today. **Deterministic logic:** detection, the 11 tools, the 8 explanations, verdict, confidence, concern, gate. **LLM (local Qwen3 8B, only when `LLM_MODE=local`):** step 1 chooses which evidence tools to read, step 2 rewrites the report under a JSON schema; it may keep the verdict or abstain, never escalate; the gate rechecks every number; any failure falls back to the template. The default demo uses no model.
- **Sufficiency (recorded evidence, `docs/LOCAL_MODELS.md`, 18 cases, so small):** schema-valid 100%, gate pass 94.4% first try and 100% after one re-ask, key-tool recall 1.00, Arabic reports passing the gate 3/3, median 16.6 s per case; it cites counter-evidence in 50% of reports and only 70% of selected tools return evidence. It is sufficient for wording and tool choice. It is **not** the limiting factor for detection or verdicts, which it cannot change by design.
- **Would an external API help?** At most in wording quality, Arabic fluency and tool-selection efficiency; it cannot improve detection or causes. Against it: it reverses the 17 Nov 2026 decision (no cloud model APIs), needs an exception to the loopback-only guard in `washeej/llm/backends.py`, and free tiers commonly allow providers to use submitted content (terms must be checked before any use). **Recommendation: do not retain an external API in the product.**
- **Optional experiment (decision D2):** a benchmark-only `ExternalBackend` implementing the existing `chat()` protocol, off by default, key read server-side from the environment, never sent to the browser, synthetic data only, timeouts and retries with deterministic fallback to the template. Same cases, same prompt, same gate for local and external. Expand to at least 60 cases (including colloquial Arabic notes). Metrics: tool-selection recall and yield, evidence-grounded statements, counter-evidence rate, unsupported claims, INCONCLUSIVE decisions, schema validity, first-try and final gate pass, latency and run-to-run consistency. **Preregistered rule:** retain only if first-try gate pass improves by at least 10 points and unsupported claims do not increase; otherwise stay local. A larger local open-weight model on the same harness is the sovereign alternative if hardware allows (disk was the binding limit).

## 8. Experiments (preregistered before any code is written)
**J1: the joint workflow (the central claim).** Generate three fresh WASHEEJ-generator holdouts (new seeds, standard extended generator; never scored). Train the model on `team_v2x_dev1-3` labels with a strict cutoff (deployment-like, best case for a supervised model). Score fresh files without labels. Arms: WASHEEJ alone; model alone; **model trigger then investigation**; and the cross-generator model (trained on Radar's file) as the worst case. Measure on the same definitions as report 03, plus: (a) share of model-alert seasonal false alarms closed by the investigation's calendar check; (b) share of model alerts on S03-S07 declines that the investigation keeps open (not dismissed as seasonal or normal); (c) INCONCLUSIVE share; (d) WASHEEJ-only tiers unchanged. **Adopt the joint tier only if** it keeps at least the model's pre-onset coverage minus 5 points while flagging at most half of the model alone's healthy customers on 24-month files, and the label-free path is unchanged. Otherwise keep the model as a context item only, or not at all.
**J2: abrupt onsets.** Add an abrupt variant to the WASHEEJ generator (opt-in, default output byte-identical as before) and measure both systems; it is WASHEEJ's clearest gap.
**J3 (later, needs outside people):** blind Arabic note set and blind case review.

## 9. Test and rollback strategy
- **Before step 1:** run the existing 280 tests and store golden outputs of the default engine (46 cases, verdicts, concerns, report text, API payloads). After every step with flags off, outputs must be byte-identical.
- **Flags:** `WASHEEJ_SIGNAL` (default off), `WASHEEJ_UI_V2` (default off), `WASHEEJ_LLM_BACKEND` (default local). Each integration boundary gets tests: contract validation, import graph, verdict invariance, leakage truncation, failure injection (missing library, timeout, corrupt artifact), offline operation, Arabic and English both.
- **Rollback:** every step is one commit on `integration/corporate-radar`; `main` is untouched until the user merges; `git revert` of any step; no data, decision log or run history is written by Radar code (separate data directory, no migration). Radar's code is not copied into the repo until D4.

## 10. Staged plan (each stage independently reversible; stop at any point)
| Stage | What | Acceptance |
|---|---|---|
| S1 | golden snapshot + regression harness | 280 tests pass; snapshot reproducible |
| S2 | `SignalProvider` interface and a null provider; optional `source` fields | all outputs byte-identical with flag off |
| S3 | offline training script, artifact manifest, J1 data and run | J1 decision rule applied once, results recorded whichever way |
| S4 | adapter, "Model signal" card, API field (only if J1 passes or user wants it as context) | verdict-invariance, leakage and failure-injection tests pass |
| S5 | UI v2 behind a flag (report 02) | both languages, key interactions, narrow width; old UI untouched |
| S6 | external LLM benchmark adapter (only if D2) | preregistered rule applied; no key in any browser response |

## 11. Decisions needed from you
| # | Decision | My recommendation |
|---|---|---|
| **D1** | Allow supervised training on historical outcomes under the safe design in section 4, amending CLAUDE.md #6 | yes, with the cutoff, no `scenario_id`, no close reasons |
| **D2** | Allow the external-LLM benchmark (reverses the 17 Nov decision; you supply the key; synthetic data only) | optional; skip unless you want the number |
| **D3** | Distress (S09): keep WASHEEJ's behaviour (warn, then diagnose) or route to a separate credit track as Radar does | keep warning; add a credit-referral recommendation in the playbook |
| **D4** | Ahmad's agreement to reuse his feature and training code (attribution) | ask him; otherwise reimplement from the described method |
| **D5** | UI v2 scope (U1-U9) behind a flag | yes |
| **D6** | Confirm Strategy C with the signal contract | yes |
| **D7** | Demo wording: until J1 is run, say "a supervised signal detects more when labelled history exists; WASHEEJ investigates and refuses to over-claim", with the transfer and seasonal failures stated | yes |

## 12. Risks and limits
- Everything above rests on same-team synthetic generators; the real dataset (120 customers, 24 months) is too small for the supervised model to be validated on it (Radar's own evaluation says "inconclusive").
- J1 may show the joint system adds nothing; that outcome is acceptable and would leave the product as it is.
- The 280-test safety net does not cover the UI visually; UI v2 needs the browser checks listed in report 02.
