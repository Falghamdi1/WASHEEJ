# Current architecture assessment

Written 29 Nov 2026 from branch `platform-evolution` (off `washeej-next-phases`, adde39d). **All data are SYNTHETIC.**
`[V]` = read in the code or run today. `[R]` = taken from a committed report, not re-run.

> Note, 13 Dec 2026: written before Docker was installed. Docker has since been installed and the Compose stack built, run and
> backed up and restored (program Stage 3 slices f and g; `03_Setup_and_Operations.md`).

## 1. What runs

| Layer | What it is | Where |
|---|---|---|
| Detection | Monthly baselines and a two-tier rule, per customer and measure [V] | `washeej/team/monthly.py`, `washeej/detect.py` |
| Investigation | 11 deterministic evidence tools, rule-based verdict, 8 explanations, concern level [V] | `washeej/team/tools.py`, `diagnose.py`, `team/concern.py` |
| Report and gate | Template report; every figure traced to evidence [V] | `report.py`, `gate.py` |
| Local model | Optional `qwen3:8b` on Ollama rewords a case on demand; verdict and numbers stay deterministic [V] | `agent.py`, `llm/backends.py` |
| Engine | Replays the data day by day; **holds all state in memory** [V] | `live/engine.py` |
| API | One FastAPI process, live events over SSE [V] | `api/server.py` |
| Web | React + Vite; the five-destination interface (`AppV3`) is the default; English and Arabic, right-to-left [V] | `web/src/` |
| Legacy | Weekly ledger path and a Streamlit app; not what the demo serves [V] | `washeej/tools.py`, `app/` |

## 2. State and persistence [V]

- No database. No containers.
- Cases, alerts and investigations live in the engine and are rebuilt on every replay.
- Relationship manager decisions (approve, edit, dismiss) go to an append-only JSONL file per dataset. (Update 14 Dec 2026: with platform mode on, decisions are now written to the `decisions` table, d873017; the JSONL log is used only with platform mode off.)
- Users go to a JSON file with scrypt password hashes.

## 3. Sign-in and access [V]

- `api/auth.py`: **off by default**. When on, every `/api` route needs a session; sessions are signed cookies; sign-in is
  rate limited; state-changing requests from another origin are refused. There is also a passwordless demo session.
- **There is no authorization.** `role` is a label that nothing reads. Any signed-in user sees every customer, case,
  event stream and report, and can record a decision on any case.
- `/api/lab` and `/api/evaluation` return answers derived from ground truth to anyone who can sign in.

## 4. Data available

- Demo dataset `team_v1`: 120 customers, 24 months, 8 relationship managers (`customers.rm_id`) [V].
- Sectors present: food and restaurants 24, retail 19, healthcare 17, construction 17, manufacturing 14, wholesale 8,
  technology 7, logistics 7, real estate 7 [V].
- **Digital engagement already exists, monthly only:** `digital_logins` and `active_users`. `engagement_check` reads
  them as evidence, and a fall in logins can raise a *watch* (never an alert) [V].
- **Does not exist:** session-level records, corporate representatives or contacts, teams, assignments, actions with
  status, notifications, access audit.

## 5. What can be reused

| Need | Reuse |
|---|---|
| Case content | Engine cases, investigations, assessments, the ten checked questions |
| Recommended step | The fixed playbook (`playbook.py`) and its "never" list |
| Decision record | `workflow.DecisionLog` (reasons, report hash) |
| Sign-in | `api/auth.py` (hashing, sessions, rate limit) |
| Routing | `customers.rm_id`, `customers.sector` |
| Case screen | `CaseView.tsx` already leads with what changed, why, and what else could explain it |
| Model comparison | The agent evaluation harness and its figures (`deliverables/data_intelligence/12`) |
| Early-warning comparison | The Program Phase 7 harness and splits |

## 6. Limits and known faults that this work inherits

| # | Fault | Status |
|---|---|---|
| 1 | The calendar check fails on every card-sales alert (`team_v1`: 9 of 200) [R] | Fix built on `p8-agent` behind an off switch; **present on this branch** |
| 2 | A missing data source can be read as zero or as a season [R] | Same |
| 3 | The evidence gate reads about 30 characters before a percentage for a direction word, so a longer sentence with the wrong direction can pass [R] | Open |
| 4 | An Arabic local-model report once stated the opposite direction and passed [R] | Fix on `fix-local-report-gate`, not merged |
| 5 | Monthly cases are never labelled "relationship-wide" [R] | Scope fix on `p8-agent`, not on this branch |
| 6 | `tests/test_api.py` posts "load", which points the decision log back at the real demo file, so the suite can write to it [V] | Open |
| 7 | Detection is precise but not early on the synthetic benchmark; every earlier-warning attempt failed a rule written in advance [R] | Open |

**Local model so far [R]:** on 49 sampled synthetic cases, 86% of drafts passed the gate (below the project's own 90%
selection bar, interval 73 to 93%), median 17 s per case. An earlier 18-case run passed 100% after one retry. The gate
pass rate overstates quality because of fault 3.

## 7. Environment on this machine [V]

Windows 11, 15.7 GB RAM, 8 GB laptop GPU, 15.8 GB disk free, Node 24, Ollama running on loopback. **No Docker and no
PostgreSQL.** Not installed: SQLAlchemy, Alembic, a PostgreSQL driver, LightGBM, CatBoost.

## 8. Constraints that stay

Synthetic data is labelled; no invented figures; the gate is not weakened; one investigation agent; INCONCLUSIVE is
valid; a person decides; nothing contacts a customer; detector and agent never read `hidden/`; local models only
(decided 17 Nov, reconfirmed 29 Nov); `main` is not touched; the working demo keeps working.

## 9. Branches

`platform-evolution` is a separate worktree (`WASHEEJ_PLATFORM`), so the demo folder is not switched or edited.
Program Phase 8 stays on `p8-agent` (unmerged) and is **not** included here; faults 1, 2 and 5 are therefore present.
