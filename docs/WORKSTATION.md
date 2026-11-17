# RM workstation (Phase 6, 17 Nov 2026)

Run (offline, local only; Streamlit telemetry off, bound to 127.0.0.1 in `.streamlit/config.toml`):
```bash
.venv/Scripts/streamlit run app/app.py
```
First load takes about 20 s: the baselines are fitted and detection runs on the 400 synthetic customers, then cached.

## Layout (user-locked: queue + case split)
- **Top:** a permanent SYNTHETIC DATA banner, the navy header with the wordmark «WASHEEJ | وشيج» and tagline, and selectors for RM, week (busiest week first) and explanation engine. The engine is either the deterministic template or the local open-weight model, `qwen3:8b` via Ollama. An English / العربية switch flips the whole interface to RTL.
- **Left: the weekly queue**, ranked by weighted revenue at risk, with the budget line ("5 cases a week, k in budget, o over"). Each row shows the assessment in its verdict colour, priority in SAR, and status: open or decided, in or over budget. Seasonal closures are counted under the queue, not listed as work.
- **Right: the case dossier.**
  - A verdict band: chip, customer, sector, size, tier, report headline, confidence, **scope (single product / several products / whole relationship)**, persistence and alert window.
  - The competing explanations as three bars, each with its for / against weights and the decision rule. The interface says these are evidence balances, not probabilities.
  - The evidence gate stamp (passed or blocked, with failures), the writer of the report, and any local-model fallback.
  - The activity chart: collections against the Hijri-aware expected line and band, operating payments, Ramadan and Eid weeks shaded gold, and the alert window shaded.
  - The evidence ledger in three columns, For / Against / Missing. Every item shows its evidence ID, the tool that produced it, and its strength.
  - The investigation report, with each statement tagged fact, assumption or unknown and showing its evidence IDs.
  - The recommended action: playbook steps, the "never" list, affected / adopted / eligible-not-adopted products, and the eligibility note.
  - The decision form (approve, edit action, dismiss, with a reason and a note). Recording a decision writes it to the append-only log with the report fingerprint and opens the next undecided case. An audit-trail expander shows every decision on the case.
- **Other tabs:** Portfolio (the RM's customers and their latest alert) and Validation (synthetic detection benchmark, clearly labelled).

## Verified (desktop 1440×900, in-app browser)
- English and Arabic both render. Arabic switches the interface to RTL, and English data text inside it keeps its own direction.
- Recording a decision appends to `data/processed/synthetic/dev/workspace/decisions.jsonl` with the report hash and moves to the next case.
- Design detector: one flag, Arial as an "overused font". Arial is the brand's pinned font (PRODUCT_REQUIREMENTS §7.1), so it is kept.

## Known limits
- Evidence texts and template reports are English in Arabic mode; the UI says so. Arabic report text comes from the local model.
- No phone layout; the workstation is desktop-first by decision.
- The queue table uses Streamlit's grid, so row styling is limited.
