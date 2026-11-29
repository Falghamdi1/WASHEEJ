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

## Docker (written, never run)

`Dockerfile` and `compose.yaml` were written on a machine without Docker, so **neither has been built or started.**
The database setup step they call (`python -m washeej.ops.setup`) is tested against a local PostgreSQL 16.

Fill in `.env` from `deploy/env.example`, then:
```powershell
docker compose up --build
```
The application is published on `127.0.0.1:8600` only; the database is not published. The local model (Ollama) is not
in the containers: reports use the fixed template.

## Database

- Migrations: `washeej/ops/migrations`. Apply with the owner role: `python -m washeej.ops.db upgrade`.
- The application role `washeej_app` has no schema rights and cannot update or delete `audit_log` or `case_events`.
- A new migration: `alembic` autogenerate against the models in `washeej/ops/models.py`, then read the file before
  committing it.

## Backup and recovery (guidance; nothing here is automated or tested)

- Back up with `pg_dump -Fc` run by the owner role, to a location outside the database host. With Compose:
  `docker compose exec db pg_dump -U washeej_owner -Fc washeej > washeej.dump`.
- Restore into an empty database with `pg_restore`, then run `python -m washeej.ops.setup` to restore the application
  role and its rights (roles are not inside a database dump).
- Test a restore before relying on a backup. Keep the audit log for as long as policy requires; nothing here trims it.
- Cases refer to the replayed dataset by name and alert number. Restoring the database without the same data and code
  can leave cases the engine no longer raises; they are hidden, not deleted.

## Before this could be used with real data (not done)

Single sign-on and MFA, password rules and reset, TLS, secrets in a vault, encryption at rest, retention rules, rate
limits beyond sign-in, penetration testing, a second review of the access matrix, and a data protection assessment.
