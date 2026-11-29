# Platform work: status, test results and limits

29 Nov 2026, branch `platform-evolution` (off `washeej-next-phases`, adde39d). Local commits; not pushed, not merged.
**All data are SYNTHETIC.** A prototype: not banking-grade security and not production ready.

## 1. Decisions taken by the user (29 Nov)

- Download SQLAlchemy, Alembic, psycopg, pgserver, LightGBM (into this worktree's `.venv` only).
- Write the Docker files now, test later.
- Core platform first; the engagement experiment and model evaluation after.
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

Engine, detector, tools, diagnosis, gate and agent: **unchanged**. The classic interface (`?ui=v1`): unchanged.
**The default interface's case page is the new one with platform mode off as well.** Approve, edit and dismiss
decisions stay in the JSONL log; they are not in the database. The scenario lab is refused in platform mode.

## 3. Tested

- Whole suite in this folder: **569 passed, 10 skipped** (skips need large datasets not copied here).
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

**Not tested:** the Dockerfile and Compose themselves; PostgreSQL behind the running application (the browser run used
SQLite); more than one process; load; any browser but the built-in one; the supervisor and analyst screens by eye.

## 4. Not done

- Workstream A (digital engagement data and experiment). The `login_sessions` table exists and is empty.
- Model evaluation (Qwen3, HUMAIN-M3, LightGBM, Jev).
- Raising a new alert by hand (a junior can escalate existing cases only).
- Managing teams and system settings on screen (one team comes from the seed).
- Verifying a contact on screen (seeded as verified).
- "Banking transaction records" are the monthly totals; the team data has no transaction ledger.
- The Phase 8 fixes on `p8-agent` are not in this branch (see `01` section 6).

## 5. Security and architecture concerns

1. **Two file-reading holes in the server that predates this work.** Fixed here, and committed locally on
   `washeej-next-phases` (c850193) and `p8-agent` (c4c8d03). `washeej-next-phases` was pushed with the
   fix. Local `main` has it too (86b89fd). **Still open on `origin/main`**, the repository's main
   branch, until that is pushed.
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
7. The printable report's PDF button is unavailable in platform mode (its headless browser has no identity); printing
   from the page works.
8. The existing `tests/test_api.py` can write to the folder's real decision log.
9. Inherited detection and gate faults listed in `01` section 6 remain.
10. When a step is refused, the server's reason is shown in English even in the Arabic interface. Demo user and
    contact names are English.
