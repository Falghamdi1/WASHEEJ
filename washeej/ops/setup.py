"""Prepare a PostgreSQL database for the platform: migrations, the least-privilege application role, demo data.

  DATABASE_URL=<owner url> WASHEEJ_APP_DB_PASSWORD=... WASHEEJ_SEED_PASSWORD=... python -m washeej.ops.setup

Run it with the owner role; the application then connects as `washeej_app`, which cannot change the schema or rewrite
the history tables. Safe to run again.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from sqlalchemy import text

from washeej import config
from washeej.ops import db, seed

ROLES_SQL = Path(__file__).resolve().parent / "roles.sql"


def provision(owner_url: str, app_password: str) -> None:
    from psycopg import sql
    if len(app_password) < 12:
        raise ValueError("WASHEEJ_APP_DB_PASSWORD must have at least 12 characters")
    db.upgrade(owner_url)
    engine = db.make_engine(owner_url)
    with engine.begin() as c:
        exists = c.execute(text("SELECT 1 FROM pg_roles WHERE rolname = 'washeej_app'")).scalar()
        quoted = sql.Literal(app_password).as_string(c.connection.driver_connection)
        for statement in [x.strip() for x in ROLES_SQL.read_text(encoding="utf-8").split(";") if x.strip()]:
            code = "\n".join(line for line in statement.splitlines() if not line.startswith("--"))
            if exists and code.startswith("CREATE ROLE"):
                code = "ALTER ROLE washeej_app LOGIN PASSWORD :app_password"
            c.exec_driver_sql(code.replace(":app_password", quoted).replace("%", "%%"))
    engine.dispose()


def main() -> int:
    url, app_password = os.environ.get("DATABASE_URL"), os.environ.get("WASHEEJ_APP_DB_PASSWORD", "")
    postgres = bool(url) and db.normalise(url).startswith("postgresql")
    if not url or postgres and not app_password:
        print("set DATABASE_URL (owner role) and, for PostgreSQL, WASHEEJ_APP_DB_PASSWORD")
        return 2
    if postgres:
        provision(url, app_password)
        print("migrations applied; application role washeej_app ready")
    else:
        db.upgrade(url)
    print("dataset:", config.SYNTH)
    return seed.main()


if __name__ == "__main__":
    sys.exit(main())
