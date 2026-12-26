# Platform work: status, test results and limits

29 Nov 2026, branch `platform-evolution` (off `washeej-next-phases`, adde39d). Local commits; not pushed, not merged.
**All data are SYNTHETIC.** A prototype: not banking-grade security and not production ready.

## 1. Decisions taken by the user (29 Nov)

- Download SQLAlchemy, Alembic, psycopg, pgserver, LightGBM (into this worktree's `.venv` only).
- Write the Docker files now, test later.
- Core platform first; the engagement experiment and model evaluation after. (Update 26 Dec 2026: the engagement experiment is done, see section 5.)
- RM task types (contact, schedule review, request information, refer, escalate, monitor, close) are added as a closed
  list alongside the playbook. This extends CLAUDE.md rule 5 ("actions come only from the fixed playbook"); the
  playbook still gives the recommended step and the "never" list, and nothing contacts a customer.

## 2. Built

| Item | Where |
|---|---|
| Database tables, migrations, seed data | `washeej/ops/` |
| Roles and scope, enforced on every data route | `washeej/ops/policy.py`, `access.py`, `api/server.py` |
| Case to action: assignment, escalation, actions with status and outcome, notifications, history | `washeej/ops/service.py`, `web.py` |
| Synthetic company representatives, redacted by role, reads audited | `washeej/ops/` |
| Users, roles, grants, audit log screen | `web/src/pages/Admin.tsx` |
| Case page: what happened, why it matters, what to do next; the rest opens on demand | `web/src/v3/CaseV3.tsx` |
| My work and notifications | `web/src/pages/Work.tsx` |
| Dockerfile, Compose, database setup | repository root, `washeej/ops/setup.py` |
| Fix: the page route served any file on the machine | `api/server.py` |
| Official logo (cut from the brand sheet), navy and copper theme, light navigation | `web/src/Brand.tsx`, `tools/brand/`, `web/src/v3/v3.css` |
| Case timeline and "your turn" line; one-click reasons and outcomes; action owner and due date | `web/src/CaseJourney.tsx`, `CaseActions.tsx`, `ops/service.py` |
| PDF report download with sign-in on | `api/auth.py`, `server.py`, `case_report.py` |
| Phone layout: compact header, work list as stacked rows | `web/src/v3/v3.css`, `pages/Work.tsx` |
| Enter the demo without a password and choose a perspective; switch from the top bar | `api/auth.py`, `ops/web.py`, `web/src/v3/Login.tsx` |

Engine, detector, tools, diagnosis, gate and agent: **unchanged**. The classic interface (`?ui=v1`) keeps its pages and
look, with two shared changes from the refinement: the browser-tab icon is now the logo mark, and the printable report
(one page for both interfaces) shows the logo in its header.
**The default interface's case page is the new one with platform mode off as well.** Approve, edit and dismiss
decisions stay in the JSONL log; they are not in the database. (Update 14 Dec 2026: with platform mode on, decisions are now written to the `decisions` table, d873017; the JSONL log is used only with platform mode off.) The scenario lab is refused in platform mode.

## Live simulation lab (29 Nov, branch `live-simulation`)

Live Monitoring now has its own lab engine for analysts and supervisors: any compatible synthetic dataset, replayed record by record, with the unchanged monthly detector. Audit, root cause, architecture, test matrix and limits: [05_Live_Simulation.md](05_Live_Simulation.md).

## 3. Visual refinement (29 Nov)

The interface keeps its structure. The purple palette was replaced by the logo's navy `#0A3A63`, with copper
`#AE7549` for decoration only. The logo is shown as on the brand sheet (mark above "WASHEEJ | وشيج", or the mark
alone when the navigation is collapsed). The classic interface (`?ui=v1`) keeps its own look.

Seen in the built-in browser: sign-in (desktop, 820px, 375px); case page (English and Arabic, 1440px; Arabic 820px and
375px); My work (English admin, Arabic 1440px, 820px, 375px); overview and customers (Arabic); report page (both
languages); administrator users page; junior case page (email and phone withheld); platform mode off (case page,
tour, `?tab=evidence`). Clean reload of case, work and report pages: no console messages. The English and Arabic PDF
downloads returned 5-page PDF files holding both logo images. Not inspected by eye: the PDF pages themselves, the supervisor
and analyst screens, the phone layout of overview, customers and administrator pages after the header change.

## 4. Tested

- Whole suite in this folder: **576 passed, 10 skipped** (skips need large datasets not copied here).
- Database: migrations up, down, up; seed twice gives the same rows; data survives reconnecting; foreign keys and role
  checks; on SQLite and on a local PostgreSQL 16.2. The application role cannot change the schema or rewrite the audit
  log or case history.
- Access: signed out, each role, in and outside scope, lists, event stream, portfolio totals, contacts, restricted
  pages, replay clock, disabled user.
- Workflow: junior escalates to manager, actions to completion, supervisor round trip, illegal steps refused,
  simultaneous requests store a case once.
- Browser, local server, platform mode: sign-in as junior, manager and administrator; escalate, accept, add a contact
  task; English and Arabic case page; administrator page at phone width. No console errors.
- Browser, platform mode off: the guided tour (7 slides), the case page in Arabic, `?tab=` links, no console errors.
- The files the Docker image would copy were rehearsed outside Docker (build data, set up, sign in).

**Since tested (13 Dec 2026, program Stage 3):** the Dockerfile and Compose, built and run from a clean clone, with
PostgreSQL 16 behind the running application (smoke test, data kept across `down` and `up`); backup and restore into a
new database (rows and application-role rights identical). See `03_Setup_and_Operations.md`.

**Not tested:** restoring onto a new server; more than one process; load; any browser but the built-in one; the supervisor and analyst screens by eye.

## 5. Not done

- Workstream A (digital engagement): the experiment ran on synthetic development data on 26 Dec 2026 and **did not pass** (+0.24 points against 3 needed;
  `08_Engagement_Experiment_Development_Result.md`). Nothing was added to the product, and the `login_sessions` table is still empty.
- Model evaluation (Qwen3, HUMAIN-M3, LightGBM, Jev).
- Raising a new alert by hand (a junior can escalate existing cases only).
- Managing teams and system settings on screen (one team comes from the seed).
- Verifying a contact on screen (seeded as verified).
- "Banking transaction records" are the monthly totals; the team data has no transaction ledger.
- The Phase 8 fixes on `p8-agent` are not in this branch (see `01` section 6).

## 6. Security and architecture concerns

1. **Two file-reading holes in the server that predates this work: fixed** on this branch, `p8-agent` (local),
   `washeej-next-phases` and `main` (both pushed). Other branches and any older copy still have them:
   - The page route serves any readable file. It is outside the sign-in guard, so `WASHEEJ_AUTH=on` does not protect
     it; `data/auth/users.json` (password hashes) is readable through it.
   - `/api/lab?dataset=` returns any `.json` file (with sign-in on, to any signed-in user).
   The default `127.0.0.1` binding limits both to this machine. Do not expose an unfixed copy.
2. The live event stream applies the user's scope as it was when the connection opened.
3. `/docs` and `/openapi.json` describe the API to anyone who can reach it (no data).
4. Append-only history is enforced by the database only in PostgreSQL with the application role, not in SQLite.
5. No single sign-on, MFA, password reset or rules, TLS, secrets vault, encryption at rest, retention or penetration
   test. Sign-in rate limiting is per process and in memory.
6. Cases refer to replayed alert numbers. A different dataset, date range or engine version can leave stored cases the
   engine no longer raises; they are hidden.
7. To make the PDF download work with sign-in on, the server gives its own headless browser a **print token**: signed,
   two minutes, one user and one case, that report's page and data only, GET only, loopback only. It is in the URL, so
   it appears in the server access log. A reverse proxy on the same machine would make every request look local and
   remove the loopback protection: block `print_token` at any proxy. The Docker image holds no browser, so PDF
   download is not expected to work there (untested).
8. The existing `tests/test_api.py` can write to the folder's real decision log.
9. Inherited detection and gate faults listed in `01` section 6 remain.
10. When a step is refused, the server's reason is shown in English even in the Arabic interface. Demo user and
    contact names are English.
11. **Demo perspectives are a passwordless way in**, including as administrator. Off unless
   `WASHEEJ_DEMO_PERSPECTIVES=1`; `deploy/run_local.py` sets it (that launcher listens on 127.0.0.1 only; set 0 to turn
   off). Docker and `env.example` do not set it. The server also requires the browser to be on this machine under a local
   name. Never enable it on a host other people can reach, and not behind a reverse proxy.
12. The logo files are cut from a JPEG brand sheet: use them on light surfaces only. Official vector files (full colour,
    one colour, reversed) are needed.
13. Only an action's owner can be chosen; the case reviewer cannot be reassigned from the case page.
