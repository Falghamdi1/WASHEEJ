# 06: Phase 3 change log

**Branch:** `phase3`.

**Baseline:** branch `phase3-baseline`, commit efbcaf8 (Stage 2, 111 tests).

**Now:** 134 tests pass.

## Commits

1. **Phase 3B-0: speed.**
   - Vectorised the monthly baselines and the interaction trigger. Loading team_v1 went from 19 s to 2.4 s with identical alerts.
   - The log offset now uses each series' first six months, so no later month affects an earlier prediction.
   - The Stage 2 code is kept under `tests/reference/`, with equivalence tests against it.
2. **Phase 3C/3D: engine, API and detection upgrade.**
   - `washeej/live/engine.py`, `washeej/api/server.py`, `washeej/team/concern.py`.
   - Failed-transaction evidence and a watch trigger.
   - `eval/phase3_eval.py`, `eval/lab.py`.
   - A new holdout seed, scored once.
3. **Phase 3B/3E: frontend, tests, docs.**
   - The `web/` React app.
   - API end-to-end tests.
   - Fixes from the browser checks.
   - These documents, DESIGN.md, and a Bandit scan.

## Existing files changed

| File | Change |
|---|---|
| `washeej/team/monthly.py` | vectorised `predict_monthly` and `interaction_events`; `service_events` trigger; `WATCH_KINDS`; `offset_from` setting |
| `washeej/team/context.py` | `read_public`, `classify_events`, `TeamContext.from_frames`; adds the service trigger; registers `team_gen_holdout2` |
| `washeej/team/tools.py` | new `service_quality_check`; wording fix when a customer has no e-commerce channel |
| `washeej/sim/team_generator.py` | holdout2 seed (47) and ID bases |
| `pyproject.toml` | fastapi and uvicorn |
| `.gitignore` | Office lock files |

## New

- `washeej/live/engine.py`
- `washeej/api/server.py`
- `washeej/team/concern.py`
- `eval/phase3_eval.py`, `eval/lab.py`
- `web/`: the React app; its `dist/` is built locally
- `tests/test_phase3_equivalence.py`, `tests/test_live_engine.py`, `tests/test_concern.py`, `tests/test_api.py`
- `tests/reference/monthly_reference.py`
- `DESIGN.md`, `.impeccable/design.json`, `.impeccable/surfaces/web-app.md`
- `deliverables/phase3/`

## Unchanged

- **The team's approved workbooks.** The checksum test passes.
- **The [D] decisions:** the four outcomes, the single agent, the evidence gate, the playbook, and the human decision.
- **The weekly ledger pipeline**, and **the Streamlit app**, which still runs as the fallback.
