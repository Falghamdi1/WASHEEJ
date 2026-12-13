"""Stage 3 slice h: the platform tests run on PostgreSQL as well as SQLite. SYNTHETIC DATA.

`tests.ops_fixtures.platform_url` gives SQLite by default and a fresh PostgreSQL 16 database (pgserver, local,
throwaway) when WASHEEJ_TEST_DB=postgresql. The database test files are then run both ways (docs/program/01_Roadmap.md).
This file checks that the switch really selects the database it names.
"""
import pytest
import sqlalchemy as sa

from tests import ops_fixtures as F

pytest.importorskip("sqlalchemy")


def _dialect(url: str) -> str:
    from washeej.ops import db
    e = db.make_engine(url)
    try:
        with e.connect() as c:
            c.execute(sa.text("select 1"))
        return e.dialect.name
    finally:
        e.dispose()


def test_the_switch_selects_the_named_database(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "TEST_DB", "sqlite")
    assert _dialect(F.platform_url(tmp_path)) == "sqlite"
    monkeypatch.setattr(F, "TEST_DB", "postgresql")
    pytest.importorskip("pgserver")
    first, second = F.platform_url(tmp_path), F.platform_url(tmp_path)
    assert first != second and _dialect(first) == _dialect(second) == "postgresql"   # a fresh database each time
    monkeypatch.setattr(F, "TEST_DB", "oracle")
    with pytest.raises(ValueError):
        F.platform_url(tmp_path)


def test_this_run_uses_the_database_it_was_asked_for(tmp_path):
    assert F.TEST_DB in ("sqlite", "postgresql")
    assert _dialect(F.platform_url(tmp_path)) == F.TEST_DB
