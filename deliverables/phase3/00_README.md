# WASHEEJ Phase 3: real-time engine, detection intelligence and new web app

**Date:** 20 Nov 2026.

**Data:** SYNTHETIC DATA SIMULATION. Fictional companies only. Not connected to STC Bank and not real accuracy.

| # | Document |
|---|---|
| 01 | `01_Phase3A_Audit_and_Plan.md`: audit, options and the plan you approved |
| 02 | `02_Architecture_and_Realtime.md`: the engine, the API, SSE, and the "Bandit / Bun" answer |
| 03 | `03_Detection_Intelligence.md`: leading indicators, 8 explanations, concern levels, suppression, the 10 questions |
| 04 | `04_Evaluation_Report.md`: holdout2 scored once; Stage 2 and Phase 3 on the same data; baselines; latency |
| 05 | `05_Demo_Guide.md`: a 12-minute walkthrough |
| 06 | `06_Change_Log.md`: commits, changed files, and what stayed unchanged |
| – | `screens/`: overview, live monitoring, cases, case workspace, timeline, customer, scenario lab, Arabic RTL, mobile |
| – | `../../DESIGN.md`: the visual system |

## Run it

```
.venv\Scripts\uvicorn washeej.api.server:app --port 8600     # then open http://localhost:8600
```

The first time, build the frontend with `cd web && npm install && npm run build`.

## In one paragraph

WASHEEJ now processes synthetic records in time order:
- monthly snapshots arrive on day 1 of the following month;
- Arabic interactions arrive on their own dates.

It detects on delivered records only, and a full replay equals the batch run. Every step is streamed to a new web app as a real engine event.

Each case scores eight named explanations under the four existing outcomes. It counts independent signal families, gets one of six concern levels from written rules, and logs a reason whenever it is suppressed. It also answers ten questions, every number in which is traced to evidence.

On an independent synthetic holdout:
- **False warnings:** 0% (was 1.5%).
- **Warning precision:** 100%.
- **The cost:** fewer warnings by the onset month, 45% against 56%, because one declining metric alone is no longer enough.
