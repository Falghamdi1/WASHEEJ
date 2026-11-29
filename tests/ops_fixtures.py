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
