"""Shared set-up for the platform tests: a seeded database and one real engine run on the SYNTHETIC team data."""
from __future__ import annotations

import functools

import pytest

from washeej import config

HAS_DATA = (config.SYNTH / "team_v1" / "public" / "monthly.parquet").exists()
needs_data = pytest.mark.skipif(not HAS_DATA, reason="team_v1 not loaded")
PASSWORD = "synthetic-demo-pass"          # only ever used for throwaway test databases


@functools.lru_cache(maxsize=1)
def engine_state():
    """One replay of team_v1 to a fixed date (shared: it takes a while)."""
    from washeej.live.engine import Engine
    e = Engine("team_v1")
    e.run_until("2025-12-02")
    return e


def seeded(url: str):
    from washeej.ops import db, seed
    db.upgrade(url)
    engine = db.make_engine(url)
    Session = db.sessions(engine)
    with Session.begin() as s:
        seed.seed(s, "team_v1", PASSWORD)
    return engine, Session


def sqlite_url(tmp_path) -> str:
    return "sqlite:///" + (tmp_path / "platform.db").as_posix()


# ------------------------------------------------------------------------------------------------ Stage 3 slice h
# The platform tests take their database from platform_url(): SQLite by default, or a fresh PostgreSQL 16 database
# (pgserver, local, throwaway) when WASHEEJ_TEST_DB=postgresql. Run both:
#   pytest <files>                               (SQLite)
#   WASHEEJ_TEST_DB=postgresql pytest <files>    (PostgreSQL)
TEST_DB = __import__("os").environ.get("WASHEEJ_TEST_DB", "sqlite").lower()
_PG = {}


def _pg_server():
    if "server" not in _PG:
        import atexit
        import tempfile
        pgserver = pytest.importorskip("pgserver")
        _PG["server"] = pgserver.get_server(tempfile.mkdtemp(prefix="wj_pg_"), cleanup_mode="delete")
        atexit.register(_PG["server"].cleanup)
    return _PG["server"]


def postgres_url(name: str) -> str:
    """A new, empty database on the shared throwaway PostgreSQL server."""
    import sqlalchemy as sa
    from washeej.ops import db
    server = _pg_server()
    _PG["n"] = _PG.get("n", 0) + 1
    name = f"wj_{name[:30]}_{_PG['n']}".lower().replace("-", "_")
    admin = sa.create_engine(db.normalise(server.get_uri()), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(sa.text(f"DROP DATABASE IF EXISTS {name}"))
        c.execute(sa.text(f"CREATE DATABASE {name}"))
    admin.dispose()
    return sa.engine.make_url(server.get_uri()).set(database=name).render_as_string(hide_password=False)


def platform_url(tmp_path) -> str:
    if TEST_DB == "postgresql":
        return postgres_url(__import__("pathlib").Path(tmp_path).name)
    if TEST_DB != "sqlite":
        raise ValueError(f"WASHEEJ_TEST_DB must be sqlite or postgresql, not {TEST_DB}")
    return sqlite_url(tmp_path)
