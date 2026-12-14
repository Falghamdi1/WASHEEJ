# Program Stage 3: product foundation, plan

13 Dec 2026, branch `post-hackathon` (local, not pushed). **SYNTHETIC DATA ONLY.** A prototype, not production ready.

Stage 2 is closed (`15_...`, `12_...`). Its code is pinned by the local tag `stage2-final` (commit `62d5d38`, engine code
hash `c16d776a4916d3e2`); since 13 Dec the two freeze tests check the freeze at that tag (user's choice), so Stage 3
changes to `washeej/` neither trip nor hide them. The sealed-test runner's gate now refuses to run, which is intended:
the sealed test is done. E2 integration is Stage 7 work and needs its own request.

## Decisions taken (13 Dec)
- **P6:** the user approved downloading and installing Docker Desktop (installer 605 MB from desktop.docker.com).
  The user accepts its licence and the Windows administrator prompt in the installer.
- **P8:** a read-only reviewer role (approved 5 Dec).
- Freeze tests checked at the tag (above).

## Slices, each with its acceptance test written first

| # | Slice | Accept when | Needs |
|---|---|---|---|
| a | **Reviewer role** | sees customers and cases within its grants; every write, escalation, local report, contact detail, team, evaluation, lab and admin route refused; role accepted by the database (migration 0002 widens the role check; down restores it) | none |
| b | **Health and readiness** | `/api/health` (process up, no data) and `/api/ready` (engine loaded; database reachable when platform mode is on) without sign-in, revealing no data; one JSON log line per request (method, path, status, duration, user id, never query strings or bodies) | none |
| c | **New tables** (investigations, evidence, alternative explanations, recommendations, risk assessments, model versions, prediction logs). **Done 13 Dec**, migration 0003; evidence reuses `evidence_items`; the six new tables and `evidence_items` are history (add only) | migration up, down, up on SQLite and on PostgreSQL 16 (`pgserver`, already installed); application role cannot rewrite history | none |
| d | **Decisions from JSONL to the database**. **Done 13 Dec**, migration 0004 and `washeej.ops.decisions_import`; the app still writes JSONL (switch later; switched 14 Dec in d873017: platform mode writes the `decisions` table) | one-way import, old file kept untouched, counts and hashes match, rerun imports nothing twice | c |
| e | **Pagination and filters, then routers by domain**. **Done 13 Dec**: opt-in paging, checked filters, `core.py` plus six routers; 49 answers and the route table identical | responses before and after the split identical (snapshot test); limit and offset bounded | a, b |
| f | **Docker**. **Done 13 Dec**: clean clone, build, up, smoke test, down/up persistence passed | `docker compose up` on a clean clone with documented commands passes a smoke test (sign-in, case list, health); data survive `down`/`up` | Docker installed |
| g | **Backup and restore**. **Done 13 Dec**: dump, restore into a new database, 25 tables identical | `pg_dump` then restore into an empty database gives the same row counts and hashes | f |
| h | **Suite on PostgreSQL**. **Done 13 Dec**: `WASHEEJ_TEST_DB=postgresql`; 141 platform and 44 database tests pass on PostgreSQL 16 | the database tests pass on PostgreSQL as well as SQLite | c |

## Rules kept
Engine, detector, diagnosis, gate and agent unchanged; nothing removed; no probability on screen; human decides; the
demo folder (`WASHEEJ_PLATFORM`) and `main` untouched; nothing pushed. The Docker files keep their "written, not yet
run" label until they have been run.
