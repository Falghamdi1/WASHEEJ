# 02: Architecture and real-time processing

**Data:** SYNTHETIC DATA SIMULATION. Nothing here is connected to any STC Bank system.

## Shape

```
team workbook / generator ──► washeej.team.load ──► public/ (inputs)     hidden/ (answer key, eval only)
                                                        │
                       washeej/live/engine.py  ◄────────┘   day-by-day clock, delivers records by date
                         │  rebuilds TeamContext from DELIVERED records only
                         │  detection → 11 evidence tools → diagnosis → evidence gate → concern layer → case
                         │  every step = typed Event (append-only log, JSONL on save)
                         ▼
               washeej/api/server.py  (FastAPI, one process)
                 REST: /api/overview /cases /cases/{id} /customers /customers/{id} /timeline /evaluation /lab
                 SSE : /api/stream  (events + state counters, replay from Last-Event-ID)
                 static: web/dist (built React app)
                         ▼
               web/ (React + TypeScript + Vite, ECharts, IBM Plex self-hosted): offline after build
app/app.py (Streamlit) is kept working as the fallback RM workspace.
```

## What arrives, and when

The engine never invents daily financial activity.

| Source record | Date in the dataset | When the engine receives it | Shown as |
|---|---|---|---|
| Monthly snapshot row, month M | month M (an aggregate) | day 1 of month M+1 | "Monthly snapshot for M received … (monthly aggregates; not daily activity)" |
| Interaction (Arabic text) | its real `event_date` | that day | "Interaction received (type); read as intent / sentiment" |
| Coverage status, month M (generated sets) | month M | together with the snapshot | data-quality warning if not received |
| Product closure on date D | D | visible from D; before that the product shows as open | – |

The UI labels three dates separately:
- the **dataset date** (what the record describes);
- the **processing date** (the simulated day the engine handled it);
- the engine **event**.

## Guarantees, all tested

- **Nothing is visible before its delivery day.** The detector only ever receives the delivered frames (`tests/test_live_engine.py`).
- **A full chronological run equals the batch run**, alert for alert (196 of 196 on the approved data).
- **Same input, same events.** The event sequence is reproducible, ordered and typed.
- **Predictions use only past months.** The log offset now comes from each series' first six months, so a later month never changes an earlier prediction (`tests/test_phase3_equivalence.py`).
- **The UI shows only engine events.** It never generates an event, and its counters come from the engine's own statistics.

## Speed

| Step | Before | After |
|---|---|---|
| team_v1 load and detection | about 19 s | **2.4 s** (vectorised, identical results) |
| Engine, an ordinary day | – | **about 2 ms** (p50) |
| Engine, a monthly-snapshot day (rebuild + investigations) | – | **2.7 to 4.0 s** at most |
| Full 24-month replay | – | **31 to 43 s** |

## Real-time technology

| Option | Verdict |
|---|---|
| **Server-Sent Events** on FastAPI | **Chosen.** The feed is one-way (server → browser), and EventSource reconnects on its own. `Last-Event-ID` lets a client resume. Controls go over plain POST. It needs no extra service. |
| WebSockets | Works too, but nothing needs browser → server streaming. Kept as an option. |
| Streamlit polling | Every update reruns the page; rejected for the new app. Streamlit stays as the fallback UI. |
| Pusher / Ably | Hosted pub/sub with a cloud dependency, accounts and cost, and data leaves the machine. **Rejected**: breaks the offline, local-first rule. |

**"Bandit" / "Bun"**: you weren't sure which name you'd heard, so here is what each one is.
- **Bun** is a JavaScript runtime, bundler and package manager, an alternative to Node. Not needed: Node 24 and npm are installed.
- **Bandit (Elixir)** is an HTTP and WebSocket server for Phoenix apps. Wrong language stack.
- **Bandit (Python, PyCQA)** is a security linter. **Used.** It found no medium or high issues in the Phase 3 code. Its 3 medium findings are in older files and none is exploitable here:
  - two are `urlopen` calls in `eval/llm_eval.py`, which reaches the local model URL;
  - one is an SQL string built from internal constants in `washeej/metrics/panel.py`.

## Running it

```
# once
.venv\Scripts\python -m washeej.team.load
cd web && npm install && npm run build && cd ..
# every time (offline)
.venv\Scripts\uvicorn washeej.api.server:app --port 8600
#   open http://localhost:8600
#   optional: set WASHEEJ_PRERUN=2026-01-02 to open with 14 months already processed
```

Development: run `npm run dev` inside `web/`. It proxies `/api` to `:8600`.
