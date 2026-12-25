# CLAUDE.md — working rules for Washeej

Read `README.md`, then `PRODUCT_REQUIREMENTS.md`, `TECHNICAL_ARCHITECTURE.md` and `ROADMAP.md`. Together with `docs/project_record/05_Handover_to_Claude_Code.md` they are the source of truth for decisions (marked [D]) and proposals (marked [P]). Proposals may be changed; decisions need the user's approval to change.

## Non-negotiables
1. **Synthetic means labelled.** Every chart, table, screen, report and benchmark built on simulated data says "synthetic" visibly. Never describe simulated results as real banking accuracy, lead time or revenue.
2. **No invented numbers.** The LLM never produces a figure. Every number in a report must come from a tool result. The evidence gate enforces this; never weaken or bypass the gate to make a demo pass.
3. **One investigation agent.** Do not turn it into a multi-agent product. Subagents are for *building* the repo, not part of the product.
4. **INCONCLUSIVE is a valid answer.** Never force a verdict.
5. **Human decides.** No automatic client contact. Actions come only from the fixed playbook.
6. **Simulator and detector stay separate.** Modelling, diagnosis and agent code must not read `scenarios_hidden.parquet` or simulator parameters. Only `eval/` joins hidden labels, and only after prediction. **Amendment D1 (approved by the user, 21 Nov 2026):** an optional, flag-gated supervised signal may be trained offline on *historical outcomes* (`decline_next_90d` with its known-at date) held in a training-only table, with a strict as-of cutoff and a manifest. It must never use `scenario_id`, product close reasons, text annotations or future decline dates, and the investigation, diagnosis, gate and agent must never read it as evidence of cause (see `deliverables/radar_integration/04_Integration_Proposal.md`). The label-free path stays the default and must stay byte-identical with the flag off. **Extension D-3 (approved by the user, 27 Nov 2026):** the same rules apply to outcome labels for other horizons (for example 7, 30 and 60 days), only for a pre-registered Program Phase 7 candidate; no probability is shown on the RM screen unless calibrated on real outcomes (D-2), so with synthetic data only, none is shown (`deliverables/data_intelligence/13_Architecture_Review.md` §9). **Extension S2-0 (approved by the user, 6 Dec 2026):** the same terms apply to the candidates pre-registered in the Program Stage 2 protocol (`docs/program/02_Stage2_Protocol.md`): training-only labels, as-of cutoff, manifest, off switch, no probability on screen. **Extension EN-D1 (approved by the user, 26 Dec 2026):** the same terms apply to the models of the digital engagement experiment (`docs/platform/07_Engagement_Experiment_Protocol.md`): labels in a training-only table, as-of cutoff, manifest, evaluation code only (nothing under `washeej/`), no probability on screen.
7. **Report baselines honestly.** Always include lag-52 and Gregorian-only baselines, including where they win.
8. **No ROI claims** and no claim that the idea is globally novel (C3 AI and others exist).

## Data
- `data/external/*/original/` (Berka, UCI Online Retail II) is read-only too. Foreign data is real but not Saudi and not corporate banking: use it to calibrate the synthetic ledger (structure, noise, decline base rate) and for honest side checks. Never present it as STC Bank or Saudi data. Cite UCI (Chen, 2012, CC BY 4.0); Berka licence is not stated, so call it a public research dataset.
- Sector series (`pos_selected_sectors_weekly.csv`) show the calendar effect is sector-specific (Ramadan: restaurants about −36%, clothing about +50%). The synthetic ledger must give each client its sector's seasonal profile. The regression baseline in `hijri_test.py` is weak on sector series (same-week-last-year beats it); fix before relying on sector numbers.
- `data/original/` is read-only. Do not edit, clean or overwrite it. Write derived data to `data/processed/derived_from_real/` and new synthetic data to `data/processed/synthetic/` (create it; keep it separate from `synthetic_illustrative/`).
- `data/original/pos_total_value_weekly.csv`: `d` = week start, `v` = POS value in **thousand SAR** (national total). Drop 2020 weeks for training.
- Calendar features: copy the definitions in `code/analysis/hijri_test.py` (Umm al-Qura via `hijridate`; salary day = 27th is an assumption).
- Pass only pseudonymous IDs and aggregates to the LLM.

## Build defaults
- Python; Parquet + DuckDB; statsmodels/scikit-learn; Streamlit UI; a LOCAL open-weight model for the agent (qwen3:8b on Ollama, see docs/LOCAL_MODELS.md; no cloud model APIs, decided 17 Nov 2026) with `LLM_MODE=template` offline fallback. No deep learning.
- The demo must run offline end to end.
- Every phase in `ROADMAP.md` §10 has an acceptance test. Write the test first, and do not move on until it passes.

## Style
- Brand colours and verdict colours: `PRODUCT_REQUIREMENTS.md` §7.1. Wordmark "WASHEEJ | وشيج". Official logo (supplied by the user, 29 Nov 2026): `assets/brand/washeej_brand_sheet.jpg`; use it through `web/src/Brand.tsx` as the sheet draws it, never redrawn or rearranged (`DESIGN.md`).
- Arabic text: avoid en-dash ranges (write «من X إلى Y»), and keep "%" placement consistent: store "15%" (the sign after the number, as every Arabic template and model draft does); after Arabic letters it displays as "%15". Decided by the user 16 Dec 2026.

## Legacy scripts
`code/analysis/`, `code/presentation/` and `code/video/` are originals kept unmodified. Some use hard-coded `/home/claude/...` paths. Copy them before adapting, and do not edit them in place.
