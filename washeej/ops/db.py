"""Database connection and migrations. The URL comes from the environment; no password is ever written in the code.

  python -m washeej.ops.db upgrade          # apply migrations to DATABASE_URL (use the owner role, not the app role)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

MIGRATIONS = Path(__file__).parent / "migrations"


def normalise(url: str) -> str:
    """postgresql:// -> the psycopg 3 driver this project installs."""
    return "postgresql+psycopg://" + url[len("postgresql://"):] if url.startswith("postgresql://") else url


def make_engine(url: str, foreign_keys: bool = True) -> Engine:
    """foreign_keys=False is for migrations only (env.py), which check every link themselves afterwards."""
    url = normalise(url)
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite" and foreign_keys:      # SQLite does not enforce foreign keys unless asked
        event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    return engine


def sessions(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


def _config(url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    cfg.set_main_option("sqlalchemy.url", normalise(url).replace("%", "%%"))
    return cfg


def upgrade(url: str, revision: str = "head") -> None:
    command.upgrade(_config(url), revision)


def downgrade(url: str, revision: str = "base") -> None:
    command.downgrade(_config(url), revision)


def main(argv: list[str]) -> int:
    url = os.environ.get("DATABASE_URL")
    if not url or argv[:1] not in (["upgrade"], ["downgrade"]):
        print("usage: DATABASE_URL=... python -m washeej.ops.db upgrade|downgrade")
        return 2
    (upgrade if argv[0] == "upgrade" else downgrade)(url)
    print(argv[0], "done")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
