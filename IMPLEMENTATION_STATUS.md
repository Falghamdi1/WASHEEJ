# WASHEEJ — Implementation status

> **Outdated (note added 25 Dec 2026).** This file was last updated on 17 Nov 2026 and describes the older weekly version. For the current state and open items, see section 15 of [WASHEEJ_HANDOFF.md](WASHEEJ_HANDOFF.md); for the work since 28 Nov, see [docs/program/01_Roadmap.md](docs/program/01_Roadmap.md). Everything below is kept unchanged as a record.

> **Current status (17 Nov 2026): phases 0 to 7 complete; see the dated updates at the end of this file and docs/VALIDATION.md.** Sections 6.1 to 6.5 below are the 16 Nov handover snapshot, kept for the record; their "not started" items have since been built.

What is done, partial, not started, known issues, and what was deliberately rejected. Status as of 16 Nov 2026.

Labels: **[F]** verified fact · **[D]** decision already made · **[P]** proposal written for the handover, not yet approved · **[A]** untested assumption · **[U]** unknown.
Section numbers (§) match the master handover in `docs/project_record/05_Handover_to_Claude_Code.md`.

## 6. Existing progress

### 6.1 Done and working [F]
- Competition intelligence, challenge matrix, scoring, red team, finalist deep dive, data audit (docs 00–04).
- The real national POS series, saved and checksum-verified.
- Calendar features and two reproducible tests on real data (re-run 16 Nov, identical results).
- **Added 17 Nov:** four real sector series and a per-sector Hijri test; two real foreign datasets (Berka Czech bank, UCI Online Retail II) with monthly panels and decline checks. Results and limits: `docs/data_assessments/`. Data readiness is about 4/10: still no corporate banking client data and no bank-provided relationship-loss label.
- WASHEEJ decks (12 slides) in English and Arabic: PPTX, validated, plus PDF. Speaker notes carry the narration with timecodes.
- Narrated videos: English 3:02, Arabic 4:09. Synthetic voices, original music and SFX, soft subtitle tracks.
- The ElevenLabs narration flow and scripts are prepared (`prompts/narration/`).

### 6.2 Partial
- **The Hijri layer:** it helps average error in event weeks. False flags have not improved. Per-sector retest done on 4 of 17 sectors (17 Nov): event-week error falls in all four, but non-event false decline alerts rise in 3 of 4, and the regression baseline is weak on sector series (same-week-last-year beats it). Not yet fixed.
- **ElevenLabs narration:**
  - Flow `ZggUTdh9vaXUMKFEoKVb` exists in the user's ElevenLabs workspace.
  - Voices chosen: "Ryan – American Documentary Narrator" `GQQpeRnV5mCWTgxKhGo5` (EN) and "Mamdooh Fg" `Rc0jb4oaYXOM4EVr0Jij` (AR, Saudi).
  - Cost estimate: 2,893 + 2,476 credits on a free plan with 10,000.
  - **Both generation attempts failed with "free generations are busy"; nothing was generated or charged.**
  - Free-plan output is non-commercial and requires attribution.

### 6.3 Not started
All of F1–F17: simulator, baselines, detection, diagnosis, agent, gate, report, playbook code, API, UI, benchmark, injection. Also the remaining 13 sectors and a baseline fix for the per-sector Hijri retest, a detector-level run on Online Retail II (basic check done 17 Nov), and banker review of the signals.

### 6.4 Known issues and limitations
- Analysis and video scripts use **hard-coded absolute paths** (`/home/claude/...`). The originals are kept unmodified; adjust paths when you run them.
- `build.js` expects `pos_chart.json` and `timings_*.json` in its own folder.
- Deck slide-3 chart labels repeat ("Jan 24" ×4) because labels are month-level.
- **Arabic typesetting rules that were learnt the hard way** (keep them):
  - After Arabic letters, "%" renders left of the number, so write "%15" style consistently.
  - Avoid en-dash ranges; write «من X إلى Y».
  - Keep the footer Arabic-only.
  - Avoid a sentence-initial bare number followed by other numbers.
- **Licences:**
  - The Arabic Piper voice's training-data licence is unclear (the model card says "see URL").
  - ElevenLabs free-plan output needs attribution.
  - KAPSARC reuse terms were not checked.
- The McKinsey 12–25% figure was read from a search excerpt, not a full page read.
- The shell sandbox could not reach kapsarc, sama, mixkit, huggingface or elevenlabs hosts. The browser and WebFetch could reach public pages.

### 6.5 Rejected or intentionally excluded [D]
- Multi-agent architecture.
- Deep learning.
- Real bank integrations in the MVP.
- Full Arabic UI in the MVP.
- Churn-score framing.
- Autonomous client contact.
- Claims of global novelty.
- Any ROI or return figure.
- Presenting simulation as real performance.
- The name "Corporate Relationship Intelligence (CRI)".
- The 2017 BCG and Backbase figures in the decks.
- Third-party music: Mixkit and YouTube Audio Library were unreachable, so original audio was synthesised instead.
- The other challenges: Urban Compass (fallback only), GEA, accessible journey and others.

## Update 17 Nov 2026 (Claude Code build, phases 0-1)
- Audit and plan: `docs/AUDIT_2026-11-17.md`. All three Hijri scripts and both foreign-data scripts were re-run in a fresh environment and reproduce the saved outputs exactly.
- **Built and tested (19 tests pass):** package `washeej/` with config, product taxonomy and lifecycle (`taxonomy.py`), canonical table contracts and investigation contracts (`schemas.py`), synthetic ledger generator with hidden scenarios and injected defects (`sim/`), validation and quarantine (`ingest/validate.py`), DuckDB weekly panel (`metrics/panel.py`), build pipeline (`pipeline.py`). Details: `docs/SYNTHETIC_LEDGER.md`.
- Tests cover customer isolation, account mapping, duplicates, conflicting IDs, reversals, invalid dates, currency, amounts, taxonomy consistency, zero weeks, never-adopted products, reconciliation, simulator determinism, and simulator/detector separation.
- **Not started:** calendar module, baselines, detector, diagnosis, evidence tools, gate, agent, UI, benchmark.

## Update 17 Nov 2026 (phase 2: detection)
- Calendar module, five customer baselines (lag52, Gregorian-only, lag52+Hijri, pooled sector Gregorian, pooled sector Hijri), persistent-breach and product-dormancy detectors, two-tier alerts. 31 tests pass. Details and results: `docs/DETECTION.md`.
- Real-data re-test with a post-COVID trend: the Hijri layer helps in event weeks in 4 of 5 series; over all weeks it raises equal or fewer false decline alerts than the Gregorian-only model, but in non-event weeks slightly more in 2 of 5 series (corrected 17 Nov after review). Previously this read: no longer raises more false decline alerts than the Gregorian-only model. The 15 Nov "more false alerts" finding was an artefact of the 2020 trend.
- SYNTHETIC dev set (tuned on it): tier "alert" precision 0.938, recall 0.898, false-alert rate 2.5%; lag52 alone 0.877 / 0.907 / 5.3%. Holdout not yet scored.

## Update 17 Nov 2026 (phase 3: diagnosis and gate)
- Seven deterministic evidence tools, scored diagnosis with INCONCLUSIVE, fixed playbook, template report, evidence gate with seven checks. 56 tests pass. Details and results: `docs/DIAGNOSIS.md`.
- SYNTHETIC dev set (tuned on it), corroborated alerts: 64.6% correct verdicts; contraction 21/26, migrations 40/49; product-level decline abstains in 9/18; about 20% confident wrong verdicts. Gate pass rate of template reports 100%.
- Not started: LLM agent (phase 4), UI, holdout benchmark.

## Update 17 Nov 2026 (phase 4: investigation agent)
- One LLM agent (Anthropic tool use) over the seven evidence tools, `submit_report` schema, gate re-ask once then downgrade, template mode default and fallback, seasonal pre-check skips the LLM. CLI `python -m washeej.investigate`. 66 tests pass (agent tested with a scripted mock client). Details: `docs/AGENT.md`.
- Not verified: real model behaviour and cost (no ANTHROPIC_API_KEY in this environment). Run `python -m eval.agent_smoke dev --n 10` once a key is set.

## Update 17 Nov 2026 (phase 4 rework: local open-weight models only)
- Anthropic dependency removed (code, `pyproject.toml`, venv). Agent now talks to a local inference server (Ollama native or a local OpenAI-compatible server such as llama.cpp `llama-server`), with loopback/approved-host and no-cloud-model checks. Two bounded steps: tool selection, then schema-constrained report. Arabic digits and claims handled by the gate. Details: `docs/LOCAL_MODELS.md`.
- Models downloaded (with approval): qwen3:4b, qwen3:8b, qwen3.5:4b, phi4-mini. `OLLAMA_NO_CLOUD=1` set. Evaluation on 18 frozen synthetic cases in progress.

## Update 17 Nov 2026 (phase 5: recommend and measure)
- Weighted revenue-at-risk priority and weekly RM budget, recommendation context with eligibility, append-only RM decision log, outcome tracking after an action. 83 tests pass. Details and dev results: `docs/RECOMMEND_AND_MEASURE.md`.

## Update 17 Nov 2026 (local model selected; phase 6 workstation)
- Local-model evaluation on 18 synthetic cases: **qwen3:8b (Apache-2.0, Q4_K_M, non-thinking) selected**: 100% schema-valid, 100% gate pass after one re-ask (94% first try), 0 ungrounded numbers, 3/3 Arabic, median 16.6 s, 5.9 GB on GPU. qwen3.5:4b, phi4-mini and qwen3:4b-thinking fail the pre-set requirements. Details and failure cases: `docs/LOCAL_MODELS.md`.
- Gate fix: alert window and as-of dates are now accepted as traceable (they come from the detector).
- RM workstation built (`app/app.py`): queue + case dossier, Hijri-aware chart, evidence ledger with IDs, gate stamp, playbook, decision log, EN/AR with RTL. Details: `docs/WORKSTATION.md`.
- Remaining: phase 7 (holdout benchmark run once, offline end-to-end demo runs, red-team review, final docs); git commit not yet made.

## Update 17 Nov 2026 (phase 7: end-to-end validation)
- Holdout benchmark run once at commit a78439c (SYNTHETIC): alert tier precision 0.907, recall 0.831, false-alert rate 3.5% (same-week-last-year alone 0.829 / 0.864 / 7.4%; Gregorian-only 19.5% false alerts); diagnosis 56.5% correct on corroborated alerts (dev 64.6%).
- Two offline end-to-end runs behind a socket guard: zero non-loopback connections, identical template reports, workstation runs headless without exceptions; local model 9 of 10 live cases passed the gate, 1 safely downgraded.
- Red-team review (fresh-context reviewer): 9 must-fix findings fixed (gate sign check, other-bank check on all text, more forbidden phrases, stale docs, overclaims, video hook and labels, McKinsey wording); local-model traffic now bypasses proxies. 91 tests pass.
- Details: `docs/VALIDATION.md`. Decks and video updated with holdout results and the review fixes.
