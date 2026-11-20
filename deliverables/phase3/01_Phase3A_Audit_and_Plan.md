# Phase 3A: product and architecture audit, and plan

**Date:** 20 Nov 2026.

**Status:** this is a PROPOSAL. The architectural choices in §8 need your approval before work starts.

**Data:** all of it is SYNTHETIC.

## 1. What works and must be kept

- **The data foundation.**
  - The team workbook loads through `washeej/team/load.py` and passes 34 validation checks.
  - Inputs are kept apart from the hidden truth (labels, scenarios), and a test enforces the split.
  - A reproducible generator produces data in the same format.
- **The pipeline, from detection to decision.** Every stage below is tested.
  - Monthly detection: baselines built only from past months, the existing persistent-breach rule, and alert/watch tiers.
  - Ten evidence tools.
  - A deterministic diagnosis, which can return INCONCLUSIVE.
  - One local investigation agent (qwen3:8b), with a template fallback.
  - The evidence gate.
  - The fixed playbook.
  - An append-only decision log.
  - Outcome tracking.
- **The guarantees.**
  - No future data reaches the evidence tools (tested).
  - A missing month is unknown, never zero (tested).
  - The gate blocks untraceable numbers and competitor claims.
  - 111 tests pass.

## 2. What is weak

### 2.1 UI/UX (Streamlit, `app/app.py`, 512 lines)

| Weakness | Effect |
|---|---|
| One page with 3 tabs. The case dossier is a single tall column: header → hypotheses → chart → ledger → report → action → interactions → outcome → decision | Heavy scrolling; the verdict and the evidence are never on screen together |
| No portfolio overview, customer profile or case list across months | No natural path portfolio → customer → case → action |
| Every click reruns the whole script. A cold start takes **about 25 s** (team_v1 load and detection now **19 s**) | Feels slow; no loading skeletons; state resets on reload |
| Layout is controlled with CSS overrides on Streamlit internals. No real transitions or panel collapse, and limited table interaction | Hard to reach a "premium product" standard |
| Arabic: RTL is CSS on top of Streamlit; template reports stay in English | Usable, but not polished |
| Charts: one Plotly line chart per case; nothing at portfolio level | Little analytical value at the overview level |

### 2.2 Technical limits

- **No chronological engine.** Detection runs once over the whole dataset; it is leakage-safe, but not *processed in time order*.
  - There is no clock, no event stream and no notion of "what the system knew on day X".
  - Real-time monitoring is impossible without one.
- **Speed.** The monthly interaction trigger and the sigma estimation loop row by row (19 s for 120 companies). Both need vectorising before anything can run day by day.
- **No API.** The UI imports the Python package directly. A separate frontend, or live push, needs an HTTP layer.

### 2.3 Detection: what leads and what only confirms

Measured on the Stage 2 holdout: a median of about +61 days after the first visible change. Event-led cases (S05 service, S06 pricing) are never confirmed by onset.

| Indicator | Field(s) in the approved data | Status today | Lead or lag |
|---|---|---|---|
| Payroll headcount through the bank | `payroll_employees` | used | **leading** |
| Transfers to own accounts at other banks | `self_transfer_out_amount` | used (surge trigger) | **leading**; ownership is assumed |
| Active POS terminals | `active_pos_terminals` | used (evidence) | **leading** |
| Digital engagement | `digital_logins`, `active_users` | used (support measure) | **leading**, but noisy |
| Interactions (complaints, offers, exit intent) | `events.text` + date | used (watch trigger) | **leading** |
| Arrears and credit use | `dpd_days`, `utilization_pct` | used (distress) | separates distress |
| **Failed transactions** | `failed_txn_count` | **not used** | **leading** (S05 shows about 3.6× before onset) |
| **Transaction regularity** | `inflow_count`, `outflow_count` | **not used** | candidate leading indicator (fewer payers or payments before the value falls) |
| **Month-end liquidity sweep** | `eom_balance` vs `avg_balance` | **not used** | candidate leading indicator for liquidity moving out |
| **Product breadth** | `active_products` | **not used** | lagging (closures) |
| **Unresolved service problems** | `events.status`, `resolution_days` | partly used | leading |
| Money in, card sales, balance level | `inflow_amount`, `pos/ecom`, `avg_balance` | used (core) | **mostly lagging** (confirms) |
| Collection regularity per payer, counterparty changes | – | **not in the data** | needs payer-level transactions |
| Settlement delays | – | **not in the data** | needs settlement timestamps |
| True daily behaviour | – | **not in the data** | monthly snapshots only; events are daily |

### 2.4 Decision logic

- Four verdicts (seasonal / contraction / deterioration / inconclusive) plus two tiers (alert / watch). Channel shift, temporary disruption, operational problems and incomplete data are handled only as *evidence against*. They are never named as the explanation.
- Suppressed cases (seasonal closures) are not logged as a separate, countable outcome.
- Several co-moving weak signals add up; nothing explicitly rewards *breadth*, meaning independent signal families moving together.

## 3. Proposed product structure

8 sections, with a left navigation rail. Each page gets a layout suited to its purpose.

| Section | Purpose | Layout |
|---|---|---|
| **Overview** | portfolio health at the simulated date | KPI strip; concern-level distribution; early-warning trend; sector × concern heat table; "needs attention" list |
| **Live Monitoring** | watch the engine process data | control bar (play / pause / step / speed / date range / reset); pipeline stage strip; counters; live event feed; data-quality panel |
| **Timeline** | the day-by-day view | calendar strip; for the selected day: records received (labelled *dataset record* vs *processing event*), checks run, detections, cases; compare with the previous period |
| **Cases** | the RM's queue | filterable table (concern, verdict, sector, RM, status), with saved filters; case progression funnel |
| **Case workspace** | investigation in one screen | three columns: *what changed* (chart + measures) · *competing explanations + evidence for/against* · *explanation, missing info, action, decision*. Interactions and outcome sit in collapsible drawers |
| **Customer profile** | the relationship over time | products held; monthly trends of every core measure against its expected band; case history; interactions in Arabic, right to left |
| **Scenario Lab** | controlled scenario runs | pick scenario(s) or customers, run the same engine, compare expected vs detected *after* the run (evaluation only) |
| **Evaluation** | is it getting smarter? | metrics by dataset and version; baselines; lead time; suppression; latency; limitations |

**Visual direction**
- Brand colours (PRODUCT_REQUIREMENTS §7.1): navy and blue.
- Dense, quiet, data-first. No gradients and no glow. Status colour is used only for meaning.
- IBM Plex Sans and IBM Plex Sans Arabic, self-hosted for offline use.
- Tabular numerals; motion at 120–200 ms; skeleton loaders.
- A full right-to-left layout in Arabic.

## 4. Real-time architecture

### 4.1 Options

| Option | Fit | Cost | Offline | Verdict |
|---|---|---|---|---|
| **Server-Sent Events (SSE)** over the new FastAPI backend | One-way, server → browser: exactly what a processing feed is. Auto-reconnect, and `Last-Event-ID` for replay. Controls go over plain HTTP POST | free; standard library in the browser | yes | **recommended** |
| WebSockets | two-way; works, but nothing here needs browser → server streaming | free | yes | fallback if two-way is ever needed |
| Streamlit `st.fragment(run_every=…)` polling | Streamlit already talks over a WebSocket, but each update is a server rerun; limited control | free | yes | only if we stay on Streamlit |
| Pusher / Ably | hosted pub/sub services: a cloud dependency, accounts and cost; data leaves the machine | paid | **no** | rejected: breaks the offline, local-first rule |

### 4.2 "Bandit", "Bun" or similar

You were not sure which name you had heard. These are the real candidates and what each one is for:

- **Bun.** A JavaScript runtime by Oven: an alternative to Node.js, with its own bundler, test runner and package manager, and a built-in WebSocket server.
  - Relevance: it could *build* or *serve* a JS frontend.
  - Not needed here: Node 24 and npm are already installed, and Bun is not.
- **Bandit (Elixir).** An HTTP and WebSocket server for Elixir/Phoenix applications.
  - Relevance: it is real-time-adjacent, but it belongs to a different language stack.
  - Not applicable to this Python project.
- **Bandit (Python).** A security linter by PyCQA that scans Python code for common vulnerabilities.
  - Relevance: nothing to do with real-time.
  - Useful for us as a **security check in CI**. I recommend adding it in Phase 3E.

None of them is needed for real-time updates. SSE on FastAPI covers that.

### 4.3 Recommended architecture

```
washeej/            (unchanged core: detection, tools, diagnosis, agent, gate, playbook)
washeej/sim/engine.py   chronological engine: clock, delivery of records by date, incremental detection, typed event bus
washeej/api/        FastAPI: REST (portfolio, customers, cases, evidence, decisions, evaluation) + SSE /api/stream
web/                React + TypeScript + Vite; built to static files served by FastAPI (offline after build)
app/app.py          Streamlit RM workspace kept working as the fallback (PRODUCT_REQUIREMENTS F11 [D])
```

- uvicorn and starlette are already installed; FastAPI adds one dependency.
- The frontend never invents activity. Every feed item is a typed event emitted by `engine.py` and written to an event log (JSONL), so a run can be replayed exactly.

## 5. Chronological simulation design (no fabricated daily finance)

| Source | Real date in the dataset | When the engine "receives" it |
|---|---|---|
| Monthly snapshot for month M | month M (aggregate) | on processing day 1 of month M+1 (configurable). It is labelled as a *monthly observation*, never split into days |
| Interaction event | its `event_date` (a real day) | on that day |
| Data coverage status | month M | together with the snapshot |

**Each simulated day:**
1. deliver the records due that day;
2. run the checks for the affected customers only (interaction check daily; baseline and breach checks when a snapshot arrives);
3. investigate new candidates;
4. apply the gate;
5. create, update or suppress cases;
6. emit an event for each step.

**Strict rule:** the engine's store holds only records already delivered. The detector cannot see later rows because they are not loaded yet. This is enforced by construction and covered by a test.

**Labels in the UI:**
- the *dataset date* (what the record describes);
- the *processing timestamp* (simulated);
- the *engine event*.

## 6. Detection intelligence plan

Everything below is measured against the Stage 2 numbers before any claim is made.

1. **Concern levels** (new, alongside the verdict): Normal · Contextual change · Monitor · Early warning · High-priority investigation · Inconclusive.
   - These are derived from verdict, evidence breadth, persistence, materiality and data completeness.
   - Each level has a written rule, and every suppression is logged with its reason.
2. **Named alternative explanations.** The engine scores 8 hypotheses:
   - seasonal, contraction, financial distress, channel migration, temporary disruption, operational problem, migration to another provider, incomplete data.
   - They roll up to the four [D] outcomes (§8, question 2). The agent must show evidence for *and* against each one, and say "insufficient" where that is the case.
3. **New leading-indicator evidence** from fields that are present but unused:
   - failed transactions;
   - transaction counts (regularity);
   - month-end sweep;
   - unresolved complaints and resolution time;
   - product breadth.
4. **Multi-signal breadth.** Count the *independent signal families* moving together (money, payroll, cards, liquidity, engagement, service, interactions), each against the customer's own variability.
   - One family alone gives *Monitor* at most.
   - Several families give *Early warning*.
5. **Customer-specific context.**
   - Own seasonality once a year of history exists.
   - Size- and sector-matched peers.
   - Tenure and product mix as context (never as accusations).
6. **Explanation contract.** Every case answers 10 questions, from "what changed" to "what next". Every number comes from an evidence item, and the gate is extended to check the new fields.
7. **Honest measurement.**
   - The Stage 2 holdout has now been seen, so a **new holdout seed** is generated and scored only once, at the end of Phase 3D.
   - New metrics: time from first signal to case, suppressed count, inconclusive rate, processing latency, evidence accuracy (gate first-pass rate and statement grounding).

## 7. Plan, with an acceptance test per phase

| Phase | Work | Acceptance test |
|---|---|---|
| 3A | this audit and plan | approved by you |
| 3B-0 | baseline commit on a branch; vectorise the slow monthly code | same alerts as Stage 2 (golden test); team_v1 load under 5 s |
| 3C | `engine.py` + event log + FastAPI + SSE | the replayed engine produces exactly the batch alerts; no record is visible before its delivery day (test); events stream to the browser |
| 3B | React frontend: 8 sections, responsive, EN/AR RTL | each page renders on team_v1 with no console errors; works offline from the built bundle; Streamlit app still runs |
| 3D | concern levels, 8 hypotheses, new evidence, breadth, suppression log | all prior tests pass; dev-set comparison table; then a single score on the new holdout |
| 3E | Scenario Lab, Evaluation page, Bandit security scan, end-to-end browser test | full demo journey (overview → live → case → action → outcome → evaluation) runs offline |

Order: 3C before 3B, so the UI is built on real engine events from the start.

## 8. Decisions needed before starting

1. **Frontend architecture.** FastAPI + SSE + React (recommended; Streamlit is kept as the fallback), or stay on Streamlit and improve it.
2. **The outcome set.** Keep the four [D] outcomes and show the 8 hypotheses as *named explanations* under them (recommended), or change the [D] outcome set itself.
3. **Baseline.** Commit the current Stage 2 state as a baseline on a new branch before Phase 3 changes anything (recommended).
