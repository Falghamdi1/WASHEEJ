# Setup, running and operations (platform mode)

**All data are SYNTHETIC.** Platform mode adds sign-in, roles, case-to-action and a database. Without `DATABASE_URL`
the application is the same offline demo as before. This is a prototype, not a banking-grade or production system.

## Run locally (tested on Windows)

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\pip install -e ".[platform,dev]"
```
```powershell
python -m washeej.team.load
```
```powershell
cd web; npm install; npm run build; cd ..
```
Copy `deploy/env.example` to `.env`, set `WASHEEJ_SEED_PASSWORD`, then:
```powershell
.venv\Scripts\python deploy\run_local.py
```
Open `http://127.0.0.1:8611`. This uses a SQLite file under `data/platform/`. Set `DATABASE_URL` to use PostgreSQL.

Demonstration accounts, all with the password you set: `admin@`, `supervisor@`, `analyst@`, `junior.food@`,
`junior.logistics@`, `rm001@` to `rm008@`, each `washeej.example`.

## Docker (built and run from a clean clone, 13 Dec 2026)

Tested on Windows 11 with Docker Desktop 29.10.1 (WSL 2), from a fresh `git clone` of the `post-hackathon` branch
(commit 153c188): build 143 s, images 1.5 GB plus 2.1 GB build cache. The build fetches `node:22-slim`,
`python:3.11-slim`, the npm packages of `web/` and the Python packages of `pyproject.toml`; `postgres:16` is fetched
on first start. Program Stage 3 slice f.

1. Copy `deploy/env.example` to `.env` and fill in every value (letters and digits only in the database passwords).
2. Build and start:
```powershell
docker compose build
```
```powershell
docker compose up -d
```
3. Smoke test (health, readiness with the database, refusal without sign-in, case list, work queue, paging):
```powershell
python deploy/smoke_test.py check
```
4. Stop without losing data, and start again (the database lives in the named volume `washeej-db`):
```powershell
docker compose down
```
```powershell
docker compose up -d
```
`python deploy/smoke_test.py write` before `down` and `python deploy/smoke_test.py persist` after `up` check that an
account, the stored cases, an RM decision and an action survive; both passed (14 Dec 2026). On a fresh seed, `write`
moves one case along the real path first (the junior escalates it, the RM accepts it), so it changes that case's status. `docker compose down -v` deletes the volume and all data.

The `setup` service runs once per `up` as the owner role (migrations, the application role, demo data; safe to rerun)
and the application then connects as `washeej_app`. The application is published on `127.0.0.1:8600` only; the
database is not published. The local model (Ollama) is not in the containers: reports use the fixed template, and the
image holds no browser, so the PDF download answers 503 (use the page's Print instead).

## Database

- Migrations: `washeej/ops/migrations`. Apply with the owner role: `python -m washeej.ops.db upgrade`.
- The application role `washeej_app` has no schema rights and cannot update or delete `audit_log` or `case_events`.
- A new migration: `alembic` autogenerate against the models in `washeej/ops/models.py`, then read the file before
  committing it.

## Backup and recovery (backup and restore tested 13 Dec 2026; nothing is scheduled)

With the Compose stack up, from the repository root:
```powershell
python deploy/backup_restore_check.py
```
It backs up with `pg_dump -Fc` as the owner role, writes the file inside the database container and copies it out with
`docker compose cp` to `deploy/backups/` (ignored by git), and records its sha256. It then restores that file into a new,
empty database on the same server (`pg_restore --single-transaction --exit-on-error`) and passes only if every table has
the same row count and the same hash of all its rows as the live database; the restored copy is then dropped. Tested on
the Compose stack (program Stage 3 slice g): 25 tables, 3,699 rows, all identical; backup 187 KB. It also compares what
`washeej_app` may do on each table: the history tables stayed insert-only after the restore. Ten tables were empty
(for example `investigations`, `decisions`, `recommendations`), so for those only the structure and rights were checked.

- Do not back up with `docker compose exec db pg_dump ... > washeej.dump` in Windows PowerShell 5.1: its `>` re-encodes
  the output and corrupts the binary file. Use `pg_dump -f` inside the container and `docker compose cp`, as the check does.
- Copy backups to a location outside the database host.
- **Not tested:** restoring onto a new server. Roles are not inside a database dump: there, create the database, restore,
  then run `python -m washeej.ops.setup` to recreate `washeej_app` and its rights.
- Test a restore before relying on a backup. Keep the audit log for as long as policy requires; nothing here trims it.
- Cases refer to the replayed dataset by name and alert number. Restoring the database without the same data and code
  can leave cases the engine no longer raises; they are hidden, not deleted.

## Before this could be used with real data (not done)

Single sign-on and MFA, password rules and reset, TLS, secrets in a vault, encryption at rest, retention rules, rate
limits beyond sign-in, penetration testing, a second review of the access matrix, and a data protection assessment.
