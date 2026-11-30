# وشيج | WASHEEJ — Project handover

**Why is a business client's banking activity dropping?** Washeej answers that for a bank's relationship managers (RMs). For each material drop it returns one of four answers, each with evidence and a recommended next action that a person approves.

| Answer | Right response |
|---|---|
| Seasonal effect (Ramadan, Eid, Hajj, salary cycle, sector season) | No alert |
| Business contraction (money in and out fall together) | Business-health conversation |
| Relationship deterioration (business active, activity moving to another bank) | Evidence-backed RM warning |
| INCONCLUSIVE | List what is missing; re-check |

- **Competition:** AgentX Riyadh, 4th edition (MCIT).
- **Track:** Finance and Business.
- **Challenge:** STC Bank, *Early Detection of Corporate Relationship Decline*.
- **Next dates:** bootcamp 18–20 Nov 2026; first delivery 21 Nov; onsite 28–30 Nov.

> **Data notice.** All client-level data is **synthetic**. One real public dataset (SAMA weekly point-of-sale totals via KAPSARC) is used only to calibrate seasonality. No result in this project describes real banking performance.

![Pipeline](assets/diagrams/washeej_pipeline.png)

## How it works
1. **Learn normal.** For each client and money flow, an expected range from regression with Hijri, salary-cycle and Gregorian features.
2. **Spot a real change.** Activity below the range that persists, not a one-week blip.
3. **Investigate.** One AI agent calls fixed evidence tools and weighs the three explanations, or answers INCONCLUSIVE.
4. **Evidence gate.** Deterministic rules: every number must trace to a tool result. Then a person decides.

## Status (17 Nov 2026)
Working prototype on SYNTHETIC data. Phases 0 to 7 are complete; validation results are in `docs/VALIDATION.md`.
- Synthetic ledger, validation, Hijri-aware baselines, two-tier detection, seven evidence tools, diagnosis with INCONCLUSIVE, evidence gate.
- Local open-weight investigation agent (qwen3:8b on Ollama; no cloud model APIs) with a deterministic template fallback.
- Playbook, weekly RM queue, decision log, outcome tracking. The RM interface is the web app (`web/` + `washeej/api/`) in English and Arabic; the Streamlit workstation in `app/` is **legacy** and no longer part of the demo.
- 91 automated tests; one-time holdout benchmark; two offline end-to-end runs; red-team review.
- Deliverables: `deliverables/presentation/` (EN and AR decks, PPTX and PDF) and `deliverables/launch_video/`.
Not production software: no real bank data, no bank integration, no model approval.

### Run the demo (current interface)
Needs Python 3.11+ and Node. Run from the repository root (Git Bash paths on Windows; use `.venv/bin` on macOS/Linux).
```bash
python -m venv .venv
.venv/Scripts/pip install -e .
.venv/Scripts/python -m washeej.team.load        # builds the synthetic demo dataset (not stored in Git)
(cd web && npm install && npm run build)         # builds the web interface (not stored in Git)
.venv/Scripts/python -m washeej.demo             # then open http://localhost:8601 and use demo access
```
The demo starts with sign-in and one-click demo access, the engine advanced to a fixed date, and outside connections blocked.

### Development
```bash
.venv/Scripts/pip install pytest
.venv/Scripts/python -m washeej.sim.generator dev && .venv/Scripts/python -m washeej.pipeline dev
.venv/Scripts/python -m pytest -q
# server without sign-in, on http://127.0.0.1:8600
WASHEEJ_PRERUN=2026-01-02 .venv/Scripts/uvicorn washeej.api.server:app --port 8600
WASHEEJ_OFFLINE=1 ...                                               # same, and block + count any outside connection ("Where this runs" page)
# legacy, not part of the demo: .venv/Scripts/streamlit run app/app.py   (http://127.0.0.1:8501)
```
Optional local model: install Ollama, `ollama pull qwen3:8b`, set `OLLAMA_NO_CLOUD=1`, then press the local-model button on a case's report tab (or set `WASHEEJ_ARABIC_READER=hybrid` for the Arabic note reader).

## Platform mode (branch `platform-evolution`)
Optional, off unless `DATABASE_URL` is set; without it there is no sign-in or database and the API answers as before.
On this branch the **case page of the default interface is redesigned in both modes** (the classic `?ui=v1` interface
is unchanged). Platform mode adds sign-in against a database,
five roles with backend-enforced scope (portfolio, sector, named customers), case-to-action with escalation and in-app
notifications, restricted company contacts, an audit trail, and PostgreSQL migrations. SYNTHETIC data; a prototype, not
banking-grade security.

### Run the role-based demo (perspective chooser, live simulation lab)
After the steps under "Run the demo" above (dataset and web build):
```bash
.venv/Scripts/pip install -e ".[platform]"
cp deploy/env.example .env                       # then set WASHEEJ_SEED_PASSWORD (at least 10 characters)
.venv/Scripts/python deploy/run_local.py         # then open http://127.0.0.1:8611 and choose "Enter the demo"
```
It listens on this machine only. The perspective entry needs no password and is a demo feature, not authentication.

| Document | What it covers |
|---|---|
| `docs/platform/01_Current_Architecture.md` | What existed before, and inherited faults |
| `docs/platform/02_Design.md` | Architecture, schema, access matrix, workflow |
| `docs/platform/03_Setup_and_Operations.md` | Running it locally, Docker, backup and recovery |
| `docs/platform/04_Status.md` | What was built and tested, what remains |

## Read in this order
| File | What it covers |
|---|---|
| `HACKATHON_CRITERIA.md` | Official challenge text (verbatim), the four criteria, timeline, rules |
| `PRODUCT_REQUIREMENTS.md` | Concept, users, features F1–F17, workflows, decision logic, brand and screens |
| `TECHNICAL_ARCHITECTURE.md` | Stack, components, agent tools, data contracts, gate rules, existing code |
| `DATA_DICTIONARY.md` | Every field in every data file; calendar features; planned ledger schema |
| `DATA_SOURCES.md` | Provenance, real vs synthetic, unsaved data and recovery, analysis results, limits |
| `RESEARCH_AND_REFERENCES.md` | Research summary and the consolidated source register |
| `IMPLEMENTATION_STATUS.md` | Done, partial, not started, known issues, rejected options |
| `ROADMAP.md` | Prioritized build plan for Claude Code, with acceptance tests |
| `CLAUDE.md` | Rules Claude Code must follow in this repo |
| `INVENTORY.md` | Every file, checksums, verification results, what is missing |

## Folder map
```
WASHEEJ_HANDOVER/
├── *.md                      handover documents (above)
├── data/
│   ├── original/             real dataset, byte-identical, read-only
│   └── processed/            derived_from_real/ · synthetic_illustrative/ · analysis_results/
├── assets/                   presentations (PPTX/PDF), slide renders, videos, narration audio,
│                             subtitles, diagrams, reference screenshot, logos note, CRI-era archive
├── prompts/                  project master instructions, user briefs, narration/TTS scripts,
│                             DRAFT agent system prompt
├── code/                     analysis/ · presentation/ · presentation_fonts/ · video/ · synthetic_series/
└── docs/project_record/      research and decision documents 00–05 (verbatim)
```
`docs/project_record/05_Handover_to_Claude_Code.md` is the earlier single-file handover. It uses the previous folder layout: `data/real/` is now `data/original/`, `data/derived/` is now `data/processed/derived_from_real/`, `analysis/` is now `code/analysis/`, `presentation/source/` is now `code/presentation/` and `video/scripts/` is now `code/video/`.

## Setup

### 1. Reproduce the real-data calendar test (Python 3.11+)
```bash
pip install pandas numpy hijridate
python3 -I code/analysis/hijri_test.py  data/original/pos_total_value_weekly.csv
python3 -I code/analysis/hijri_test2.py data/original/pos_total_value_weekly.csv
```
Compare with `data/processed/analysis_results/`. They matched exactly on 16 Nov 2026.

### 2. Rebuild the decks (optional)
Needs Node 18+, `npm i pptxgenjs@4.0.1`, LibreOffice for PDF, and the IBM Plex Sans Arabic font (see `code/presentation_fonts/`).
```bash
mkdir -p /tmp/deck && cp code/presentation/* data/processed/derived_from_real/pos_chart.json /tmp/deck/
cd /tmp/deck && node build.js en WASHEEJ_Explainer_EN.pptx && node build.js ar WASHEEJ_Explainer_AR.pptx
python3 -I post_ar.py WASHEEJ_Explainer_AR.pptx
```
`build.js` reads its inputs from its own folder, which is why the files are copied first.

### 3. Rebuild the videos (optional)
- Needs `ffmpeg`, `pip install sherpa-onnx==1.13.8 piper-tts soundfile numpy`, and the three models listed in `INVENTORY.md` §9.3.
- The scripts in `code/video/` use hard-coded paths from the original workspace (`/home/claude/...`). Copy them and edit the paths first.

### 4. Start building the product
Open this folder in Claude Code and follow `ROADMAP.md`, starting with Phase 0 (repo layout and data contracts). `CLAUDE.md` holds the non-negotiable rules: synthetic data is always labelled, the AI never invents numbers, there is one agent, and the simulator and detector stay separate.

## Data source
SAMA weekly point-of-sale transactions via KAPSARC: https://datasource.kapsarc.org/explore/dataset/point-of-sale-transactions-by-sector-and-city/

## Added 17 Nov 2026: extra real data
- `data/original/pos_selected_sectors_weekly.csv`: 4 SAMA sectors (Restaurants & Café, Hotels, Clothing and Footwear, Gas Stations) plus the national total, same 270 weeks. Per-sector Hijri test output: `data/processed/analysis_results/sector_hijri_test_output.txt`. Run `python3 -I code/analysis/run_sector_hijri.py data/original/pos_selected_sectors_weekly.csv`.
- `data/external/berka_pkdd99/`: real anonymized Czech bank (1993–98), original 8 tables plus monthly per-account panel. Licence not stated.
- `data/external/uci_online_retail_ii/`: real UK wholesaler (2009–11), original workbook plus monthly per-customer panel. CC BY 4.0, cite Chen (2012).
- Read first: `docs/data_assessments/SECTOR_DATA_USEFULNESS.md` and `docs/data_assessments/FOREIGN_DATA_USEFULNESS.md` (what each dataset shows, and its limits). Data readiness today: about 4/10.
- `data/external/` is also read-only; never edit the originals.
