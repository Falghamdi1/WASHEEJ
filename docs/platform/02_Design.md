# Proposed architecture, schema and access control

29 Nov 2026. A proposal: nothing here is built until the matching tests exist. **All data are SYNTHETIC.**

> Note, 13 Dec 2026: written before Docker was installed. Docker has since been installed and the Compose stack built, run and
> backed up and restored (program Stage 3 slices f and g; `03_Setup_and_Operations.md`).

## 1. Shape

```
synthetic records -> engine (unchanged: detect, investigate, gate)
                          |  open cases
                          v
        washeej/ops  (new): cases, assignments, escalations, actions, notifications, audit
                          |  one access policy, applied in queries
                          v
        FastAPI: existing routes (filtered) + /api/ops/*  ->  React
                          |
                   PostgreSQL (SQLite for local development)
```

- **The engine, detector, tools, diagnosis and gate do not change.** The new package reads engine cases and never
  writes back into a verdict.
- **Off by default.** With `DATABASE_URL` unset there is no sign-in or database and the API answers as before. The
  redesigned case page (section 5) applies in both modes. Setting it turns on
  "platform mode", which also requires sign-in.
- One process, one database. No queues, no extra services.

## 2. Schema

All tables have `id`, `created_at`; changeable rows also `updated_at`. Foreign keys enforced.

| Table | Main columns | Notes |
|---|---|---|
| `users` | email (unique), name, password_hash, role, active | role is one of five, checked |
| `teams`, `team_members` | name, supervisor_id; (team_id, user_id) unique | |
| `sectors` | code (unique), name_en, name_ar, group | maps the 9 data values to the product's groups |
| `customers` | dataset, customer_ref, name, sector_id, size_band, rm_code | unique (dataset, customer_ref); seeded from public tables |
| `contacts` | customer_id, name, position, department, email, phone, verified_at, verified_by | synthetic only; `.example` addresses |
| `grants` | user_id, kind (`portfolio`, `sector`, `customer`), value | what a user may see |
| `monthly_records` | customer_id, month, figures | the monthly feed; unique (customer_id, month) |
| `login_sessions` | customer_id, user_ref, started_at, minutes, channel, features | synthetic session records (workstream A) |
| `detections` | customer_id, alert_ref, data_month, tier, trigger | unique (dataset, alert_ref) |
| `evidence_items` | detection_id, tool, hypothesis, direction, strength, values (JSON), text, available | as shown to the user |
| `cases` | detection_id, verdict, confidence, concern, status, assignee_id, rm_user_id, report_sha256 | one per detection that reached a person |
| `case_events` | case_id, from_status, to_status, actor_id, note | the full history; append only |
| `escalations` | case_id, from_user, to_user, reason, resolved_at | |
| `actions` | case_id, type, status, owner_id, due_on, notes, outcome, completed_at | |
| `notifications` | user_id, case_id, kind, read_at | inside the application only |
| `audit_log` | actor_id, event, object_type, object_ref, outcome, detail | append only; the application role cannot update or delete |

Indexes: `cases(status, rm_user_id)`, `cases(assignee_id, status)`, `notifications(user_id, read_at)`,
`grants(user_id)`, `monthly_records(customer_id, month)`, `login_sessions(customer_id, started_at)`,
`audit_log(object_type, object_ref, created_at)`.

## 3. Access control

**What a user can see** = the customers covered by their `grants`: a portfolio (an `rm_code`), a sector, or named
customers. No grant, no customers. A supervisor also sees the grants of the people in their teams. A junior sees only
cases assigned to them, within their grants.

| Capability | Admin | Relationship manager | Supervisor | Analyst | Junior |
|---|:-:|:-:|:-:|:-:|:-:|
| Manage users, roles, grants | yes | no | no | no | no |
| Customer profile and investigations in scope | no | yes | yes | read only | assigned cases only |
| Contact name, position, department | no | yes | yes | no | yes |
| Contact email and phone | no | yes | yes | no | **no** |
| Raise and escalate a case | no | yes | yes | no | yes |
| Select and track actions | no | yes | yes | no | no |
| Record approve, edit, dismiss | no | yes | yes | no | no |
| Team activity and outcomes | no | no | own teams | aggregates in scope | no |
| Evaluation page (aggregate results) | yes | no | no | yes | no |
| Scenario lab (every customer against its hidden answer) | no | no | no | no | no |
| Run the replay clock | yes | no | no | no | no |
| Read the audit log | yes | no | no | no | no |

- **The administrator sees no customer records** (least privilege). The audit log they read does contain customer
  identifiers. Say so if an administrator should see customers.
- Approve, edit and dismiss decisions are **not** in the database: they stay in the existing append-only JSONL log. (Update 14 Dec 2026: with platform mode on, decisions are now written to the `decisions` table, d873017; the JSONL log is used only with platform mode off.)
- Enforced in one policy module and applied as a filter in the queries, not in the browser. Every existing route that
  returns customer data goes through it: cases, case detail, decision and local-report posts, customers, overview,
  timeline, the event stream, the printable report and its PDF.
- A case outside the user's scope answers **404**, not 403, so its existence is not confirmed.
- Contact reads, sign-ins, refused requests, grant and role changes and status changes are written to `audit_log`.
- The passwordless demo session is **disabled in platform mode**. Demonstration accounts come from the seed script with
  passwords the operator sets; none are written in the repository.

## 4. Case to action

```
new -> in_review -> escalated -> rm_review -> action_open -> closed
          |                          |  \-> monitoring -> rm_review
          \-> closed (with reason)   \-> with_supervisor -> rm_review
```

- A new case notifies its assignee (a junior if one holds the grant, otherwise the manager). Escalation notifies the
  manager; nothing leaves the application.
- Action types are a **closed list**: contact the customer, schedule a relationship review, request information, refer
  to a department, escalate to a supervisor, continue monitoring, close with an explanation. Each action goes
  planned, in progress, then done (outcome required) or cancelled (reason required).
- **"Contact the customer" records a task a person does.** The system sends nothing.
- The playbook still supplies the recommended step and the "never" list; the list above is how the work is tracked.
  CLAUDE.md says actions come only from the fixed playbook: this adds fixed task types around it, and needs your
  agreement.
- Illegal transitions are refused by the server and tested. Every transition writes `case_events` and `audit_log`.

## 5. Relationship manager screen

First view, in this order, with nothing else competing:
1. **What happened:** one sentence and at most three figures.
2. **Why it matters:** the level, the likely reading, the two strongest pieces of evidence, the strongest evidence
   against, and **what is not known** (never hidden).
3. **What to do next:** the recommended step, the action buttons, the owner and status.

Expandable below: chart, all evidence, the eight explanations, customer messages, the written report, technical detail.
Same visual identity, English and Arabic. The existing classic interface is not changed.

## 6. Digital engagement experiment (workstream A)

- Session records are generated by a **new module**; the frozen generators are not edited.
- Behaviours: stable; declining; seasonal; low but stable; highly engaged while other signals deteriorate; declining
  for a benign reason (a new user setup, a switch to an integrated feed). Missing and late records included.
- The generating assumptions are written **before** any comparison. Because they decide the answer, the result tests
  those assumptions, not real behaviour.
- A (today's detection) against B (plus engagement features): recall by horizon, precision, false-positive rate, lead
  time, and whether engagement adds anything beyond banking measures. Development and validation data only; reserved
  and used seeds are not touched. The detector is not changed.

## 7. Model evaluation (separate from the product)

- Qwen3 8B is the baseline: same cases, prompts and scoring; gate pass reported with its known gap.
- HUMAIN-M3 and Jev: documentation, licence and deployment first; tested only if that permits a **local** run.
- Structured prediction: logistic regression and LightGBM on the Phase 7 splits, early and after-onset results kept
  apart, with calibration. Phase 7's gradient-boosted candidate already failed its sealed test.

## 8. Deployment

- Dockerfile for the application; Compose with PostgreSQL, a named volume, `env_file`, no password in YAML, database
  port not published by default.
- Alembic migrations run by an owner role; the application connects as a role with no schema rights.
- Backup: `pg_dump` on a schedule and a tested restore; stated as documentation, not as a built feature.
- **Docker is not installed here, so the Compose file can be written but not run until it is.**

## 9. Order and acceptance

| Step | Done when |
|---|---|
| 1. Models, migrations, seed | Migrate up and down; seed twice gives the same rows; data survives a restart |
| 2. Access policy | A matrix test: each role, each route, customer inside and outside scope, and signed out |
| 3. Case to action | Junior escalation to manager; every legal and illegal transition; notification delivered |
| 4. Screens | Build passes; checked in English and Arabic in a browser |
| 5. Containers | Compose runs and the app serves from it (needs Docker) |
| 6. Engagement experiment | Assumptions committed first; report with both arms |
| 7. Model evaluation | Report answering the brief's six questions |
| Throughout | With `DATABASE_URL` unset, existing tests and behaviour unchanged |

Not claimed by any of this: banking-grade security or production readiness.
