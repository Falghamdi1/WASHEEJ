# Program Stage 5: RM workflow and case management, plan

16 Dec 2026, branch `post-hackathon` (local, not pushed). **SYNTHETIC DATA ONLY.** A prototype, not production ready.
**Approved by the user on 16 Dec 2026 ("Approve all"): the plan and S5-1 to S5-6 as recommended, including `npm ci` in `WASHEEJ_PROGRAM/web`.**

Roadmap (`01_Roadmap.md`, Stage 5): recommendation records with reason, evidence, owner, priority, status, time and
outcome; a supervisor approval step; a customer view separating product-level from relationship-wide change; resolution
notes; fix the Overview footer and the English refusal messages. **Accept when:** every recommendation has the seven
fields; full history survives restarts; no automatic contact.

Correction to the roadmap's "Now": decisions are no longer JSONL in platform mode (the `decisions` table since 14 Dec,
d873017).

## 1. Where things stand (read from the code, 16 Dec)

- **Engine to database:** `sync_cases` (`washeej/ops/service.py`) stores each new engine case: detection, evidence items,
  a case with verdict, confidence, concern level, assignee, RM and a hash of the report. **It does not store the
  investigation or the playbook recommendation:** the `investigations` and `recommendations` tables (migration 0003)
  exist but nothing writes them.
- **`recommendations` is a history table:** the application role may only add rows (UPDATE and DELETE revoked,
  `washeej/ops/roles.sql`), and each row needs an `investigations` row (unique foreign key). It holds the playbook action
  id, title, next step and `human_review_required` (always true).
- **Actions** (`actions`) already carry owner, status (planned, in progress, done, cancelled), due date, notes, outcome,
  creation and completion time. They do not carry a reason, evidence or a priority, and do not point to a recommendation.
- **RM decision** on the engine's recommendation: approve, edit or dismiss with a reason from a closed list
  (`washeej/workflow.py` `REASONS`), stored in `decisions` (history).
- **Supervisor:** an RM can add the action `escalate_supervisor` (case goes to `with_supervisor`); the supervisor returns
  it. There is no approval step: nothing waits for a supervisor's yes.
- **Closing:** needs an explanation (free text) and no open actions. No structured outcome.
- **Refusals:** 18 raise sites in `washeej/ops/service.py` and 43 `HTTPException` sites in `washeej/ops/web.py` and `washeej/api` give English text; the web turns only 404, 503 and 400 into Arabic
  (`web/src/plain.ts` `errorText`), so most refusals show a generic Arabic line or English.
- **Overview footer:** "Top N of M" takes N from the `attention` list and M from the `review` count, two different lists,
  hence "Top 5 of 4" (`web/src/pages/Overview.tsx:147`).
- **Customer view** (`CustomerView.tsx`): products, monthly series, case history, interactions. It does not show the
  engine's scope (single product, several products, relationship-wide) or past actions and their outcomes together.
- **Web build tools:** `web/node_modules` does not exist in this worktree (the demo folder has 195 MB; it is not used).

## 2. Decisions for the user (one recommendation each)

| # | Decision | Recommendation |
|---|---|---|
| S5-1 | Where the seven fields live | **Fixed facts in the history table, changing state from linked rows.** `sync_cases` also writes one `investigations` row and one `recommendations` row per case (add-only, as designed in 0003), with **reason** (verdict, scope and the playbook rule that chose the action), **evidence** (the case's evidence ids, for and against), **priority** and **time** (created). **Owner, status and outcome** come from the rows that link to it: actions gain a `recommendation_id`, and the RM's approve / edit / dismiss in `decisions`. UPDATE is not granted on `recommendations` (that would weaken a Stage 3 control). Migration 0005 |
| S5-2 | Priority | A closed list taken from the case's concern level, not a new score: `high_priority` -> high, `early_warning` -> medium, everything else that has a case (`monitor`, `contextual_change`, `inconclusive`) -> low. Shown with its source ("from concern level"). An RM cannot change it; they can escalate |
| S5-3 | Cases that exist before 0005 | Backfill once from the stored evidence and case rows: reason, evidence, priority and time are all known for them. Rows marked `backfilled`. If any field cannot be filled, the migration stops and reports it; nothing is invented |
| S5-3 (amendment, approved by the user 16 Dec 2026; replaces the row above) | Cases that exist before 0005 | Found while building slice b: the stored case rows do not hold everything an investigation row needs (scope, persistence, margin, the verdict rule, gate result, the report itself), so a backfill "from the stored rows" would have to invent them. Instead 0005 changes the schema only, and a separate command (`python -m washeej.ops.recommendations backfill <dataset> --until <date> [--dry-run]`) re-derives each old case from the engine and accepts it **only when the re-derived report hashes to the `report_sha256` stored with the case**. Any case not found or not matching is listed and **nothing is written** (all or nothing). Rows are marked `backfilled`; their time is the case's own creation time. This is stricter than the original wording, not looser. It is run on an existing database only in slice g (Docker volume), with a dry run first |
| S5-4 | Supervisor approval: what needs it | **Narrow:** closing a case at `early_warning` or `high_priority`, and the action `refer_department`. The action or closing waits as "awaiting approval"; a supervisor of the RM's team approves or refuses with a note; **the approver must be a different person from the requester**; each step is a case event and an audit line. Nothing else changes |
| S5-4 (implementation note, 16 Dec 2026) | How the wait is stored | The decision is unchanged. The wait is its own add-only record (`approval_requests`, `approval_decisions`, migration 0006), not a new case status: adding a status rebuilds `cases`, which SQLite refuses once other tables point at its rows. While a request waits, nothing else moves the case; the next step is the supervisor's and the recommendation status reads `awaiting_approval`. A gated step is refused when no other supervisor of the team could approve it. The four existing tests that close the `early_warning` case ALM-00020 gain the approval step (roadmap, slice c) |
| S5-5 | Resolution notes | Closing keeps its free-text explanation and adds one outcome from a closed list: `seasonal_or_one_off`, `customer_explained`, `business_contraction_confirmed`, `relationship_kept`, `relationship_reduced`, `no_action_needed`, `other`. Counts by outcome are shown as recorded outcomes only, never as revenue or retention claims (non-negotiable 8) |
| S5-6 | Web build tools | Approve `npm ci` in `WASHEEJ_PROGRAM/web` from the existing `package-lock.json` (about 195 MB of packages from the npm registry, judging by the demo folder; disk is tight, so it runs only with at least 6 GB free). Without it the UI slices cannot be built or checked |

## 3. Slices, each with its acceptance test written first

| # | Slice | Accept when | Needs |
|---|---|---|---|
| a | **Refusals in Arabic and English; Overview footer** | every `WorkflowError`, `Forbidden` and `NotFound` raise and every `HTTPException` a signed-in user can meet carries a stable code; the API returns the code; every code has Arabic and English text in the web catalog; the English detail stays in the audit log; a test fails if a raise has no code or a code lacks either language (no matching on message text). Footer: both numbers from the same list, tested on the case that gave "Top 5 of 4" | S5-6 for the web part |
| b | **Recommendation records** (migration 0005) | 0005 goes up, down and up on SQLite and on PostgreSQL 16; the application role still cannot update or delete history; **every case has one recommendation with all seven fields filled** (reason, evidence, owner, priority, status, time, outcome; outcome may be "open" until the case closes), checked on `team_v1` and on a held-out-free dev dataset; backfill marked and complete | S5-1 to S5-3 |
| c | **Supervisor approval** | the two named cases wait for approval; approval or refusal by a supervisor of the RM's team only; the requester cannot approve their own request; refusal needs a note; each step is a case event and an audit line; every other path behaves exactly as before (existing workflow tests unchanged) | S5-4, b |
| d | **Resolution notes** | closing requires an outcome from the closed list and the explanation; the outcome is stored in the case events (history) and shown in the case and customer views; no screen turns outcomes into money | S5-5, b |
| e | **Customer view: product-level versus relationship-wide** | shows the engine's scope for each case (`single_product`, `multi_product`, `relationship_wide`) and which playbook action that scope chose (PB-DET-02 or PB-DET-01), with the past actions, decisions and outcomes in one place; computes nothing new (every figure comes from stored evidence or engine output); follows `DESIGN.md` and `Brand.tsx`; checked in a preview at desktop and mobile width, Arabic and English | S5-6, b, d |
| f | **No automatic contact** | a test shows `contact_customer` only records an action, and a scan shows no code path in `washeej/` sends mail, SMS or any outbound request about a customer | none |
| g | **History survives restarts; G and E on in Docker** | in the Docker stack: a recommendation, an approval, a refusal and a resolution are recorded, the stack goes `down` and `up`, and all are still there with the same values; the app reports `WASHEEJ_AGENT_S4=GE` and a case report passes the gate. Run only with at least 6 GB free, never while the full suite runs; Docker started by the user | user starts Docker; a-e |

Then the full suite on SQLite and the database tests on PostgreSQL (sequential, guarded), and a results note in the
roadmap.

**API snapshot:** new fields and error codes change answers in `tests/fixtures/s3e_api_snapshot.json`. It is retaken once,
at the end of slice b (and again after a if the error bodies change), from code whose tests pass, and the roadmap lists
which answers changed and why.

## 4. Rules kept

- Engine, detector, diagnosis, gate and agent unchanged; Stage 4 switches as decided (G and E on through deploy config,
  code default off); thresholds and risk definitions unchanged.
- A person decides; nothing contacts a customer; actions come only from the fixed playbook and the existing action list.
- No probability, ROI or retention figure on any screen; synthetic data labelled.
- Out of scope (open Stage 4 items, report 18 §11): G1 on levels and G2 on "respectively" lists, the «بينما» false
  blocks, a retry of Part M, the F2 false alarm, ALM-04530, the card-sales KeyError.
- The demo folder (`WASHEEJ_PLATFORM`) and `main` untouched; nothing pushed.

## 5. Order and size

a (small), b (main piece), c, d, then e (UI), f, g. About two working sessions of build plus test runs; the Docker check
in g depends on disk space and on the user starting Docker.
